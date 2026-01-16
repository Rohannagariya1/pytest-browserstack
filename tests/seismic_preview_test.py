import os
import time
from pathlib import Path

import pytest
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

IFRAME_XPATH = '//iframe[@class="seismic-base-iframe"]'
SPINNER_XPATH = (
    '//div[(contains(@class,"busy-spinner") or contains(@class, "busy-wrapper") or contains(@class,"busy-indicator-spinner") '
    'or contains(@class,"spinner-wrapper") or @class="up-spinner") and not(ancestor::div[contains(@class,"up-firestorm-status")]) '
    'and not(ancestor::div[@class="clv3-search-card-wrapper" or @class="global-busy-indicator ng-isolate-scope"]) '
    'and not(@style="opacity: 0;") or @class="spinner-parent"] '
    '| //*[local-name()="svg" and contains(@class,"Spinner__SpinningSvg")]'
)


def sleep(seconds: float) -> None:
    time.sleep(seconds)


def switch_to_seismic_frame(driver, timeout: int = 20) -> None:
    driver.switch_to.default_content()
    iframe = WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, IFRAME_XPATH))
    )
    driver.switch_to.frame(iframe)


def wait_for_spinner(driver, timeout: int = 5) -> None:
    try:
        spinners = driver.find_elements(By.XPATH, SPINNER_XPATH)
        if spinners:
            WebDriverWait(driver, timeout).until(EC.invisibility_of_element(spinners[0]))
    except Exception:
        pass


def close_active_modal_if_present(driver, attempts: int = 3) -> bool:
    close_selectors = [
        '//div[contains(@class,"Modal")]//button[@aria-label="Close" or contains(@data-testid,"close") or contains(@class,"Close")]',
        '//div[contains(@class,"Modal")]//button[.//span[normalize-space()="Close"] or normalize-space()="Close"]',
    ]
    for _ in range(attempts):
        for selector in close_selectors:
            elements = driver.find_elements(By.XPATH, selector)
            for element in elements:
                try:
                    if element.is_displayed():
                        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', element)
                        element.click()
                        return True
                except Exception:
                    continue
        sleep(1)
    return False


def find_first_visible_element(driver, selectors, timeout: int = 15):
    start = time.time()
    while time.time() - start < timeout:
        for selector in selectors:
            candidates = driver.find_elements(By.XPATH, selector)
            for candidate in candidates:
                try:
                    if candidate.is_displayed():
                        return candidate
                except Exception:
                    continue
        sleep(0.5)
    raise TimeoutError(f"Timed out waiting for selector: {' | '.join(selectors)}")


def locate_preview_trigger(driver, timeout: int = 20):
    preview_selectors = [
        '//*[self::button or self::a][.//span[normalize-space()="Preview"] or normalize-space()="Preview"]',
        '//*[@data-testid="previewButton" or @data-testid="lessonPreviewButton" or @data-testid="lessonHeaderPreviewButton" or @data-testid="lessonPreviewMenuButton" or @data-testid="lessonHeaderPreviewDropdownButton"]',
        '//button[contains(@class,"PreviewButton") or contains(@class,"LessonHeader-preview") or contains(@class,"LessonHeaderPreview")]',
        '//*[@aria-label="Preview" or @aria-label="Preview Lesson" or @aria-label="Preview lesson" or @aria-label="Preview as"]',
        '//*[self::button or self::a][contains(translate(normalize-space(.),"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz"),"preview")]',
    ]
    try:
        return find_first_visible_element(driver, preview_selectors, timeout)
    except TimeoutError as primary_error:
        start = time.time()
        while time.time() - start < timeout:
            fallback_element = driver.execute_script(
                """
                const isVisible = el => {
                  if (!el) return false;
                  const rect = el.getBoundingClientRect();
                  return (el.offsetParent !== null) || (rect && rect.width > 0 && rect.height > 0);
                };
                const matchesPreview = el => {
                  if (!el) return false;
                  const text = (el.textContent || '').trim().toLowerCase();
                  const aria = (el.getAttribute('aria-label') || '').toLowerCase();
                  const testId = (el.getAttribute('data-testid') || '').toLowerCase();
                  return text.includes('preview') || aria.includes('preview') || testId.includes('preview');
                };
                const candidates = Array.from(document.querySelectorAll('button, a, [role="button"], [data-testid]'));
                return candidates.find(el => matchesPreview(el) && isVisible(el)) || null;
                """
            )
            if fallback_element:
                return fallback_element
            sleep(0.5)
        raise TimeoutError(f"Preview trigger not found after fallback search: {primary_error}")


@pytest.mark.seismic
@pytest.mark.browserstack
def test_seismic_preview_flow(selenium, tmp_path: Path):
    driver = selenium
    wait = WebDriverWait(driver, 20)

    driver.get("https://afstagingwest1auto13.seismic.com/apps/learning/content")

    username_xpath = '//input[@id="loginModalInput" or @id="loginModalPrimaryInput"]'
    password_xpath = '//input[@id="loginModalSecondaryInput" or @type="password"]'
    login_btn_xpath = '//button[(@class="modalActionButton" and text()="LOGIN") or (@class="loginModalFormButton" and text()="Log in")]'

    username_input = wait.until(EC.element_to_be_clickable((By.XPATH, username_xpath)))
    username_input.click()
    username_input.send_keys("learning-auto-admin")

    password_input = wait.until(EC.element_to_be_clickable((By.XPATH, password_xpath)))
    password_input.click()
    password_input.send_keys("bgh!guc5pyz!BEG5ubt")

    login_btn = wait.until(EC.element_to_be_clickable((By.XPATH, login_btn_xpath)))
    ActionChains(driver).move_to_element(login_btn).perform()
    login_btn.click()

    # Single iteration kept for now; adjust loop count if needed.
    for _ in range(1):
        sleep(5)
        driver.get("https://afstagingwest1auto13.seismic.com/apps/learning/content")
        switch_to_seismic_frame(driver)

        search_bar_xpath = '//input[contains(@class, "trk_input_readiness_content-search-bar")]'
        wait.until(EC.presence_of_element_located((By.XPATH, search_bar_xpath)))

        wait_for_spinner(driver, 10)

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        content_root_xpath = '//div[contains(@id, "ContentIndexRoot-react-component")]'
        wait.until(EC.presence_of_element_located((By.XPATH, content_root_xpath)))

        # Additional frame refresh cycles mirroring the JS flow.
        for _ in range(2):
            driver.switch_to.default_content()
            switch_to_seismic_frame(driver)
            wait.until(EC.presence_of_element_located((By.XPATH, search_bar_xpath)))
            wait_for_spinner(driver, 5)

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        navbar_xpath = '//*[contains(@class, "navbar-default") or contains(@class,"MuiToolbar-root MuiToolbar-gutters MuiToolbar-regular")]'
        wait.until(EC.presence_of_element_located((By.XPATH, navbar_xpath)))

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        main_nav_link_xpath = f"{navbar_xpath}//a[contains(@class, 'trk_button_readiness_content-main-nav')]"
        wait.until(EC.presence_of_element_located((By.XPATH, main_nav_link_xpath)))

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        wait.until(EC.presence_of_element_located((By.XPATH, content_root_xpath)))

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        new_buttons_container_xpath = '//div[@class="Index-newButtonsContainer"]'
        new_buttons_container = wait.until(EC.element_to_be_clickable((By.XPATH, new_buttons_container_xpath)))
        new_buttons_container.click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        action_list_item_xpath = '(//ul[@class="ActionList"]//li[contains(@class, "ActionList-item")])[1]'
        first_action_list_item = wait.until(EC.element_to_be_clickable((By.XPATH, action_list_item_xpath)))
        first_action_list_item.click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)

        lesson_modal_body_xpath = '//div[@class="LessonCreationModal-body"]'
        wait.until(EC.presence_of_element_located((By.XPATH, lesson_modal_body_xpath)))

        lesson_title_xpath = f"{lesson_modal_body_xpath}//input[@id='title']"
        lesson_title_input = wait.until(EC.element_to_be_clickable((By.XPATH, lesson_title_xpath)))
        lesson_title_input.clear()
        lesson_title_input.send_keys("Automated PreviewAsAdmin_07_16_29_858490")

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        lesson_description_xpath = f"{lesson_modal_body_xpath}//*[@id='description']"
        lesson_description_input = wait.until(EC.element_to_be_clickable((By.XPATH, lesson_description_xpath)))
        lesson_description_input.clear()
        lesson_description_input.send_keys("This is a Automated test lesson")

        create_lesson_button_xpath = f"{lesson_modal_body_xpath}//button[@type='submit']"
        create_lesson_button = wait.until(EC.element_to_be_clickable((By.XPATH, create_lesson_button_xpath)))
        create_lesson_button.click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        wait_for_spinner(driver, 10)

        editor_root_xpath = '//div[@class="Editor"]'
        wait.until(EC.presence_of_element_located((By.XPATH, editor_root_xpath)))

        add_sibling_button_xpath = '//div[@class="AddSibling "]'
        wait.until(EC.presence_of_element_located((By.XPATH, add_sibling_button_xpath)))

        section_title_textarea_xpath = '//textarea[contains(@class, "Editor-sectionTitle")]'
        section_title_textarea = wait.until(EC.element_to_be_clickable((By.XPATH, section_title_textarea_xpath)))
        section_title_textarea.click()
        wait.until(EC.visibility_of(section_title_textarea))
        section_title_textarea.clear()
        section_title_textarea.send_keys("Automated Lesson")

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        editor_elements_xpath = '//div[@class="Editor-elements"]/div[@id]'
        wait.until(EC.presence_of_all_elements_located((By.XPATH, editor_elements_xpath)))

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        first_editor_text_xpath = '((//div[@class="Editor-elements"]/div[@id])[1])//div[@role="text"]'
        first_editor_text = wait.until(EC.element_to_be_clickable((By.XPATH, first_editor_text_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center", inline: "nearest"});', first_editor_text)
        sleep(1)
        first_editor_text.click()
        first_editor_text.send_keys(Keys.BACKSPACE)
        first_editor_text.send_keys("This is a test body")

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        second_add_sibling_xpath = '((//div[@class="AddSibling "])[2])'
        second_add_sibling = wait.until(EC.element_to_be_clickable((By.XPATH, second_add_sibling_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', second_add_sibling)
        sleep(1)
        second_add_sibling.click()

        add_image_option_xpath = '//div[@class="AddSibling active"]/*[contains(@class, "NewDropDown-list")]//li[contains(@class, "add-image-element")]'
        add_image_option = wait.until(EC.element_to_be_clickable((By.XPATH, add_image_option_xpath)))
        add_image_option.click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        second_uploader_xpath = '((//div[@class="Editor-elements"]/div[@id])[2])//div[@class="seismic-learning-universal-uploader"]'
        second_uploader = wait.until(EC.presence_of_element_located((By.XPATH, second_uploader_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', second_uploader)
        wait.until(EC.visibility_of(second_uploader))

        browse_library_button_xpath = '//button[@data-testid="browseLibraryButton"]'
        browse_library_button = wait.until(EC.element_to_be_clickable((By.XPATH, browse_library_button_xpath)))
        browse_library_button.click()

        library_search_input_xpath = '//div[contains(@class,"ImageLibraryPicker")]//input[@type="search"]'
        library_search_input = wait.until(EC.element_to_be_clickable((By.XPATH, library_search_input_xpath)))
        library_search_input.click()
        library_search_input.send_keys(Keys.CONTROL, 'a')
        library_search_input.send_keys(Keys.COMMAND, 'a')
        library_search_input.send_keys(Keys.BACKSPACE)
        library_search_input.send_keys('giraffe')

        image_thumb_xpath = (
            '//div[contains(@class,"ImageLibraryPicker")]//div[contains(@class,"LoadableState") and contains(@style,"opacity: 1")]//*[@class="Image"]'
        )
        wait.until(lambda d: len(d.find_elements(By.XPATH, image_thumb_xpath)) > 0)
        image_thumbs = driver.find_elements(By.XPATH, image_thumb_xpath)
        wait.until(EC.visibility_of(image_thumbs[0]))
        image_thumbs[0].click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        second_caption_xpath = '((//div[@class="Editor-elements"]/div[@id])[2])//div[@class="EditorElement-footer EditorElement-footer--caption"]/textarea'
        second_caption_textarea = wait.until(EC.element_to_be_clickable((By.XPATH, second_caption_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', second_caption_textarea)
        wait.until(EC.visibility_of(second_caption_textarea))
        second_caption_textarea.clear()
        second_caption_textarea.send_keys("This is a cute giraffe")

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        wait_for_spinner(driver)

        third_add_sibling_button = WebDriverWait(driver, 20).until(
            lambda d: d.execute_script(
                """
                const buttons = Array.from(document.querySelectorAll('div.AddSibling'));
                const visibleButtons = buttons.filter(btn => btn.offsetParent !== null);
                return visibleButtons[2] || null;
                """
            )
        )
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', third_add_sibling_button)
        WebDriverWait(driver, 15).until(EC.element_to_be_clickable(third_add_sibling_button))
        third_add_sibling_button.click()
        sleep(5)

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        add_flipcard_option_xpath = '//div[@class="AddSibling active"]/*[contains(@class, "NewDropDown-list")]//li[contains(@class, "add-flipcard-element")]'
        add_flipcard_option = wait.until(EC.element_to_be_clickable((By.XPATH, add_flipcard_option_xpath)))
        add_flipcard_option.click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        wait.until(lambda d: len(d.find_elements(By.XPATH, editor_elements_xpath)) >= 3)

        flipcard_front_text_xpath = '((//div[@class="Editor-elements"]/div[@id])[3])//div[@class="FlipcardElement-front"]//div[@role="text"]'
        flipcard_front_text = wait.until(EC.element_to_be_clickable((By.XPATH, flipcard_front_text_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', flipcard_front_text)
        sleep(1)
        flipcard_front_text.click()
        flipcard_front_text.send_keys(Keys.COMMAND, 'a')
        flipcard_front_text.send_keys(Keys.CONTROL, 'a')
        flipcard_front_text.send_keys(Keys.BACKSPACE)
        flipcard_front_text.send_keys('Who is the #1 Sales Enablement Solution?')

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        flipcard_back_text_xpath = '((//div[@class="Editor-elements"]/div[@id])[3])//div[@class="FlipcardElement-back"]//div[@role="text"]'
        flipcard_back_text = wait.until(EC.element_to_be_clickable((By.XPATH, flipcard_back_text_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', flipcard_back_text)
        sleep(1)
        flipcard_back_text.click()
        flipcard_back_text.send_keys(Keys.COMMAND, 'a')
        flipcard_back_text.send_keys(Keys.CONTROL, 'a')
        flipcard_back_text.send_keys(Keys.BACKSPACE)
        flipcard_back_text.send_keys('Seismic')

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        third_uploader_xpath = '((//div[@class="Editor-elements"]/div[@id])[3])//div[@class="EditorElement-body"]//div[@class="seismic-learning-universal-uploader"]'
        third_uploader = wait.until(EC.presence_of_element_located((By.XPATH, third_uploader_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', third_uploader)
        wait.until(EC.visibility_of(third_uploader))

        third_browse_library_button = third_uploader.find_element(By.XPATH, './/button[@data-testid="browseLibraryButton"]')
        wait.until(EC.visibility_of(third_browse_library_button))
        third_browse_library_button.click()

        flipcard_search_input_xpath = '//div[contains(@class,"ImageLibraryPicker")]//input[@type="search"]'
        flipcard_search_input = wait.until(EC.element_to_be_clickable((By.XPATH, flipcard_search_input_xpath)))
        flipcard_search_input.click()
        flipcard_search_input.send_keys(Keys.COMMAND, 'a')
        flipcard_search_input.send_keys(Keys.CONTROL, 'a')
        flipcard_search_input.send_keys(Keys.BACKSPACE)
        flipcard_search_input.send_keys('giraffe.png')

        flipcard_image_thumb_xpath = (
            '//div[contains(@class,"ImageLibraryPicker")]/div//div[@class="LoadableState " and contains(@style,"opacity: 1")]//*[@class="Image"]'
        )
        wait.until(lambda d: len(d.find_elements(By.XPATH, flipcard_image_thumb_xpath)) > 0)
        flipcard_thumbs = driver.find_elements(By.XPATH, flipcard_image_thumb_xpath)
        wait.until(EC.visibility_of(flipcard_thumbs[0]))
        flipcard_thumbs[0].click()

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        flipcard_footer_uploader_xpath = '((//div[@class="Editor-elements"]/div[@id])[3])//div[@class="EditorElement-footer"]//div[@class="seismic-learning-universal-uploader"]'
        flipcard_footer_uploader = wait.until(EC.presence_of_element_located((By.XPATH, flipcard_footer_uploader_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', flipcard_footer_uploader)
        wait.until(EC.visibility_of(flipcard_footer_uploader))

        flipcard_file_input_xpath = './/input[@data-testid="uuc-file-input"]'
        flipcard_file_input = WebDriverWait(driver, 10).until(
            lambda d: flipcard_footer_uploader.find_element(By.XPATH, flipcard_file_input_xpath)
        )

        upload_file_path = tmp_path / 'sj_sharks.jpg'
        upload_file_path.write_bytes(b"\xff\xd8\xff\xd9")
        flipcard_file_input.send_keys(str(upload_file_path))

        upload_modal_button_xpath = '//div[@class="Modal-container"]//button[@class="Button"]'
        upload_modal_button = wait.until(EC.element_to_be_clickable((By.XPATH, upload_modal_button_xpath)))
        upload_modal_button.click()

        wait_for_spinner(driver)
        sleep(5)

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)

        publish_button_xpath = '//button[(.//span[normalize-space()="Publish"]) or normalize-space()="Publish"]'
        publish_button = wait.until(EC.element_to_be_clickable((By.XPATH, publish_button_xpath)))
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', publish_button)
        sleep(1)
        ActionChains(driver).move_to_element(publish_button).perform()
        publish_button.click()

        driver.execute_script('browserstack_executor: {"action":"annotate","arguments":{"data":"Publish initiated","level":"info"}}')

        publish_modal_confirm_xpath = '//div[contains(@class,"Modal")]//button[.//span[normalize-space()="Publish"] or normalize-space()="Publish"]'
        confirm_buttons = driver.find_elements(By.XPATH, publish_modal_confirm_xpath)
        if confirm_buttons:
            confirm_button = confirm_buttons[0]
            wait.until(EC.visibility_of(confirm_button))
            confirm_button.click()

        wait_for_spinner(driver)
        close_active_modal_if_present(driver, 4)

        driver.switch_to.default_content()
        switch_to_seismic_frame(driver)
        wait_for_spinner(driver)
        driver.execute_script('window.scrollTo(0, 0);')

        published_toast_xpath = '//*[contains(@class,"Toast")]//span[contains(translate(normalize-space(),"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz"),"published")]'
        WebDriverWait(driver, 15).until(
            lambda d: len(d.find_elements(By.XPATH, published_toast_xpath)) == 0
        )

        preview_trigger = locate_preview_trigger(driver, 25)
        WebDriverWait(driver, 5).until(lambda d: preview_trigger.is_displayed())
        driver.execute_script('arguments[0].scrollIntoView({block: "center"});', preview_trigger)
        sleep(1)
        try:
            preview_trigger.click()
        except Exception:
            driver.execute_script('arguments[0].click();', preview_trigger)

        parent_window_handle = driver.current_window_handle
        WebDriverWait(driver, 20).until(lambda d: len(d.window_handles) > 1)
        all_handles = driver.window_handles
        preview_handle = next(handle for handle in all_handles if handle != parent_window_handle)
        driver.switch_to.window(preview_handle)

        WebDriverWait(driver, 20).until(
            lambda d: (
                len(d.find_elements(By.XPATH, IFRAME_XPATH)) > 0
                and not d.switch_to.frame(d.find_elements(By.XPATH, IFRAME_XPATH)[0])
            )
        )

        preview_body_xpath = '//*[contains(text(),"This is a test body")]'
        wait.until(EC.presence_of_element_located((By.XPATH, preview_body_xpath)))

        driver.execute_script('browserstack_executor: {"action":"annotate","arguments":{"data":"Preview verified","level":"info"}}')

        driver.switch_to.default_content()
        driver.close()
        driver.switch_to.window(parent_window_handle)
        switch_to_seismic_frame(driver)

        driver.execute_script('browserstack_executor: {"action":"setSessionStatus","arguments":{"status":"passed","reason":"Lesson published and previewed"}}')
