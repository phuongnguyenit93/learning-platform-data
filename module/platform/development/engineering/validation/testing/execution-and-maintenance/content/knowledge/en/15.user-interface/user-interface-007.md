# Managing Downloads, Uploads, Popups, and Multiple Windows

Download, upload, popup, and multi-window flows frequently make UI tests unstable because they alter more than just the current page's DOM. A download produces an artifact outside the page; an upload may open an OS file chooser or trigger background processing; popups and new tabs create additional pages/windows with their own lifecycles; dialogs can block interaction until handled.

Testing these flows reliably requires synchronizing actions with the exact browser events, verifying actual outcomes, and isolating resources per test. A successful click does not prove a file finished downloading, uploaded properly, or that a popup is ready. Tests must verify UI state, file contents, business state, and cleanup.

This article focuses on structuring tests for downloads, uploads, popups, tabs, and multiple windows in browser automation. Examples use Playwright Java and Selenium Java to illustrate common patterns; exact APIs may vary across framework and browser versions.

## 1. Distinguishing Pages, Tabs, Windows, Popups, and Dialogs

Before writing a test, identify what kind of object is being opened. These terms are often used interchangeably, yet their lifecycles and control mechanisms differ.

| Concept | Meaning in Testing |
|---|---|
| Page | A document/browser page managed by the automation framework. |
| Tab | A way the browser displays a page in a tabbed interface. |
| Window | A browser window that can contain one or more tabs depending on the browser. |
| Popup | A new page opened by an action on the current page, commonly via `window.open` or `target=_blank`. |
| JavaScript dialog | An `alert`, `confirm`, or `prompt` invoked by the page; can block the page until handled. |
| Native file chooser | The OS file selection dialog; not a standard DOM dialog. |
| Download | A browser task downloading content into a file; has its own lifecycle and result. |

In Playwright, a `BrowserContext` can manage multiple `Page` instances. A popup opened from a page normally belongs to the same `BrowserContext`. In Selenium, WebDriver switches between windows using window handles. Do not assume a new page always opens in the same tab or that the first handle is the target tab.

### 1.1. Distinguishing JavaScript Dialogs from File Choosers

JavaScript `alert`/`confirm`/`prompt` dialogs have dedicated browser automation events or handlers. A file chooser is a native OS UI. Some frameworks provide APIs to wait for file choosers and attach files, though the most stable approach is typically setting files directly on `input[type=file]`.

Do not use alert handlers to control file choosers. Likewise, do not search for DOM buttons or inputs inside a native OS window as if it were HTML.

## 2. Principles for Synchronizing UI Actions with Browser Events

Many actions require waiting for an event triggered after a click. If a test clicks first and registers a listener afterward, the event may already have fired and been missed.

### 2.1. Register Waits Before Triggering Actions

General pattern:

~~~text
1. Create the wait condition for the event.
2. Trigger the user action.
3. Receive the generated object or event.
4. Wait for completion conditions.
5. Verify the outcome.
~~~

In Playwright, methods such as `waitForDownload`, `waitForPopup`, and `waitForFileChooser` accept an action callback. The framework registers the wait first and then executes the callback.

In Selenium, wait for observable conditions such as a new window handle, new element, or completed file state. Use explicit waits instead of fixed sleeps.

### 2.2. Waiting for the Right Condition

Useful conditions:

- The download event has fired.
- The download is no longer in-flight and the file is saved.
- Upload progress reaches completion.
- The server returns a response and the record holds the expected state.
- The popup opens with the expected URL.
- The new page finishes loading the target elements to inspect.
- The dialog is handled and the page resumes normal operation.

Do not use `document.readyState` as sole proof for applications with asynchronous processing. A page can be loaded while uploads or background data are still running.

### 2.3. Timeouts Must Reflect Behavior

Set separate timeouts for each operation type based on environment characteristics. Uploading large files or downloading across a sandbox may take longer than a standard UI click. Timeouts must be bounded, and when expired, evidence should be collected to classify the failure.

## 3. Designing Download Tests

Downloads typically span multiple phases: user triggers export, server generates file, browser receives response, browser downloads file and writes it to the destination directory.

### 3.1. Verifying Both the Event and File Contents

A solid download test should verify:

- The expected action triggered the download.
- The suggested filename matches expectations.
- The download completed without error.
- The file exists in the test directory.
- File size exceeds 0 if the contract requires content.
- Format and MIME type are appropriate.
- File content contains expected data.
- The file is neither truncated nor an HTML error page masquerading as data.
- The file was created inside the test's isolated directory.

Checking file existence alone is insufficient. The browser may have downloaded an error page or empty file that does not reflect the expected business outcome.

### 3.2. Playwright Java: Waiting for Download Before Clicking

~~~java
import com.microsoft.playwright.Download;
import com.microsoft.playwright.Page;

import java.nio.file.Path;

Download download = page.waitForDownload(() -> {
    page.getByRole(
        AriaRole.BUTTON,
        new Page.GetByRoleOptions().setName("Export report")
    ).click();
});

String suggestedName = download.suggestedFilename();
Path target = testOutputDirectory.resolve(safeFileName(suggestedName));

download.saveAs(target);

assertTrue(Files.exists(target));
assertTrue(Files.size(target) > 0);
~~~

This example illustrates waiting for the download event and saving the file to a test directory. `safeFileName` must be implemented to retain only a valid filename, preventing server-suggested paths from escaping the test directory. In production test code, also verify download failure status, MIME/format, and file content.

Playwright usually saves downloaded files into a framework-managed temporary directory. To keep the file after `BrowserContext` closes, call `saveAs` to a test-owned path before closing the context.

### 3.3. Filenames and Content-Disposition

Filenames may come from the `Content-Disposition` header or the URL. Check:

- Filename matches business rules.
- Extension matches the format.
- Unicode and Vietnamese diacritics are handled cleanly.
- Filename contains no dangerous path characters.
- Filenames do not collide when multiple downloads occur concurrently.
- Filename conventions when exporting by date, user, or filter.

Never concatenate filenames directly from responses into filesystem paths. Strip path separators and traversal segments; resolve the path and confirm it stays within the test directory.

### 3.4. Verifying Format and Data

Depending on file type, use an appropriate parser to inspect contents:

- CSV: headers, row count, encoding, delimiter, quoting, and values.
- JSON: parse into structure, check schema and fields.
- XML: parse safely and verify nodes/namespaces.
- PDF: verify valid file, metadata, or expected text.
- XLSX: open workbook and check sheets/cells.
- ZIP: verify archive opens, expected entries, and checksums.
- Image: verify MIME, dimensions, or content per objective.

Avoid byte-for-byte file comparisons when files contain timestamps, metadata, or unstable record ordering. To verify content, parse and compare meaningful data; to verify immutable artifacts, use defined checksums.

### 3.5. Failed Downloads and Empty Files

Scenarios to test:

- Server returns 4xx/5xx.
- Session expires during download.
- Export permission is denied.
- File is too large or exceeds limits.
- Network disconnects mid-transfer.
- Export job completes with no data.
- Generated file has an invalid format.
- Download is canceled by the user.

Verify the UI displays an appropriate error state and does not report success when the artifact is incomplete. If the system returns a valid empty file when no data matches, the contract must specify this so tests do not assume size must exceed 0.

## 4. Managing Download Directories in CI

Each test or test worker should have its own download directory. Avoid having multiple tests write `report.csv` into a shared folder.

### 4.1. Creating Directories by Run and Test

An example structure:

~~~text
artifacts/
  run-8421/
    test-export-orders/
      orders-2026-12.csv
    test-export-customers/
      customers-2026-12.csv
~~~

Actual paths should be provisioned by the test runner or framework. Do not hardcode a user's `Downloads` folder because it depends on the machine, browser profile, and runner permissions.

### 4.2. Cleaning Up Files After Tests

Cleanup must:

- Delete only directories owned by the current test.
- Wait for parsers and streams to close files before deleting.
- Never delete artifacts before reports or failure evidence are saved.
- Retain failing files under controlled retention when investigation is needed.
- Record which artifacts were retained and why.

On Windows, files can remain locked if streams or workbook handles are left open. Close all streams before cleanup and use try-with-resources for parsers.

### 4.3. Do Not Use Sleep to Wait for Files to Appear

In Selenium or frameworks without direct download events, configure a dedicated download directory and poll completion conditions:

- Browser temporary files no longer exist.
- Target file has appeared.
- File size remains stable across multiple checks.
- File opens cleanly with a parser.
- Content passes assertions.

Checking stable size alone does not prove the file is valid. Check format and contents. Polling must have a deadline and report an error if the file does not complete.

## 5. Designing Upload Tests

Uploads involve selecting files, sending requests, server processing, and updating UI state. The file chooser is only one part of the flow.

### 5.1. Checkpoints to Verify

- The right file was selected.
- File name, type, and size are recognized.
- UI displays the filename or preview properly.
- Both client-side and server-side validations work.
- Upload progress reflects accurate state.
- Server returns success or error outcomes.
- Created resources can be read back or downloaded.
- Files are stored under the right owner/namespace.
- Retries do not create duplicate records.
- Temporary files are cleaned up.

### 5.2. Playwright Java: Setting Files on Input

~~~java
Path uploadFile = testDataDirectory.resolve("sample-invoice.pdf");

page.locator("input[type='file']").setInputFiles(uploadFile);

assertTrue(
    page.getByText("sample-invoice.pdf").isVisible()
);

page.getByRole(
    AriaRole.BUTTON,
    new Page.GetByRoleOptions().setName("Upload")
).click();

assertTrue(
    page.getByText("Upload complete").isVisible()
);
~~~

This assigns the file directly to the HTML input without interacting with a native dialog. Selectors should rely on stable labels, roles, or test IDs. If the page auto-uploads immediately upon file selection, do not click the upload button again.

### 5.3. Selenium Java: `sendKeys` on File Input

~~~java
Path uploadFile = testDataDirectory.resolve("sample-invoice.pdf");

WebElement fileInput = driver.findElement(
    By.cssSelector("input[type='file']")
);

fileInput.sendKeys(uploadFile.toAbsolutePath().toString());

wait.until(
    ExpectedConditions.visibilityOfElementLocated(
        By.cssSelector("[data-testid='upload-complete']")
    )
);
~~~

Selenium sends the absolute path to `input[type='file']`. This is usually far more reliable than automating the OS file picker. If the input is hidden, use interaction methods supported by the app or browser automation policy; do not arbitrarily alter production DOM behavior just to make tests pass.

### 5.4. File Chooser Events

If the application creates the file input only after clicking a button or invokes the file chooser API, Playwright can wait for the file chooser before triggering:

~~~java
FileChooser chooser = page.waitForFileChooser(() -> {
    page.getByRole(
        AriaRole.BUTTON,
        new Page.GetByRoleOptions().setName("Choose file")
    ).click();
});

chooser.setFiles(uploadFile);
~~~

Register the wait before clicking so the event is not missed. For multiple files, use the framework's `setFiles` API per contract and verify displayed count, order, and filenames.

## 6. Testing Upload Validation

Upload validation usually exists on both client and server. Tests checking only browser alerts may miss cases where the server receives files directly via API or client-side validation is bypassed.

### 6.1. Test Cases by File Type

| Case | Expectation to Verify |
|---|---|
| Supported format | Upload succeeds and file is usable. |
| Unsupported extension | Error displayed and server does not create a valid resource. |
| MIME type mismatches content | Server rejects or handles per policy. |
| Empty file | Outcome follows contract, no crash. |
| Oversized file | Rejected with clear error message. |
| Unicode filename | Name displays and stores properly. |
| Duplicate filename | Clear replace, version, or reject rule applied. |
| Corrupted file | Parser/server reports controlled error. |
| Multiple files | Count limits and individual file statuses are accurate. |

Do not rely solely on file extensions. The server must validate file contents and types per policy because client-provided extensions and MIME types can be spoofed.

### 6.2. Sizes and Boundaries

Test boundaries:

- Minimum supported file size.
- Just below the size limit.
- Exact size limit.
- Slightly above the size limit.
- Multiple files with large combined size.
- Upload interrupted mid-transfer.

Read limits from application configuration or contracts. Do not invent arbitrary thresholds and treat them as product requirements.

### 6.3. Verifying Contents After Upload

After the UI reports success, verify the resource via read API or by re-downloading if suitable. Compare checksums when byte-level preservation is required; if the server transforms the file, inspect content and metadata per contract.

Verify access controls: the uploader can read their own file; other users can read only when policy permits. Test data must use separate namespaces and owners.

### 6.4. Large, Chunked, and Resumable Uploads

If the product supports multipart/chunked uploads, additionally test:

- Chunks arrive completely and in order or assemble by offset.
- Duplicate chunks do not duplicate data.
- Connection drop followed by resume from checkpoint.
- Upload session expiration.
- A chunk with a corrupted checksum.
- User cancels upload.
- Server cleans up incomplete upload parts.
- Final file matches expected checksum and size.

Do not simulate resume by re-sending the entire file when the goal is verifying the chunk/resume protocol.

## 7. Progress, Completion, and Asynchronous Upload States

An upload may be accepted before server processing completes. The UI might display Uploading, Processing, Scanning, or Ready.

### 7.1. Do Not Confuse Request Completion with File Readiness

An HTTP response may only confirm bytes were received. The server may still:

- Scan for malware.
- Decompress or transcode.
- Generate thumbnails.
- Extract metadata.
- Push the file to object storage.
- Update search indices.
- Await policy approval.

Tests must wait for the terminal state per contract, such as `READY` or `REJECTED`. Waiting solely for a progress bar to vanish may catch the file while background processing is still running.

### 7.2. Meaningful Progress Checks

Progress bars may reflect bytes sent, bytes acknowledged by the server, or processing stages. Identify semantics before asserting. Do not assert exact percentages if browser/network timing causes uneven updates; instead verify initial state, forward progression, and terminal state.

### 7.3. Avoiding Races Between Upload and Follow-Up Actions

If a test clicks Save or opens the file immediately after selection, the action may execute before upload completion. Wait for completion state and verify resource ID/metadata before proceeding.

## 8. Dialogs: `alert`, `confirm`, `prompt`, and `beforeunload`

JavaScript dialogs can block the page. If a test does not register a handler, the browser automation framework may auto-dismiss the dialog or behave differently depending on the framework.

### 8.1. Registering Handlers Before Triggering

Playwright Java example:

~~~java
page.onDialog(dialog -> {
    assertEquals("Delete this file?", dialog.message());
    dialog.accept();
});

page.getByRole(
    AriaRole.BUTTON,
    new Page.GetByRoleOptions().setName("Delete")
).click();
~~~

Register the listener before clicking so dialogs are not missed. For `confirm`, accept or dismiss depending on the scenario. For `prompt`, verify the message and pass input per your version's dialog API.

### 8.2. Testing Both Accept and Dismiss Branches

For destructive actions, tests must verify:

- Accept executes the action and updates state.
- Dismiss does not execute the action.
- The dialog has the expected message.
- The page remains functional after the dialog closes.
- No unexpected side effects occur.

Do not assert only that the dialog appeared. Verify the resulting business outcome for each choice.

### 8.3. `beforeunload`

`beforeunload` may trigger when leaving a page with unsaved changes. Browsers may restrict dialog text and vary presentation by version. Tests should verify user-observable behavior, such as staying on the page when canceling or leaving when confirming.

Do not depend on exact text of browser-native `beforeunload` prompts when browsers do not expose stable copy.

### 8.4. Native Dialogs Differ from DOM Modals

An HTML modal built by the application is a DOM element; interact with it using locators, roles, and the accessibility tree. JavaScript `alert`/`confirm`/`prompt` are browser dialogs. File choosers are native OS UI. Use the right API for each kind.

## 9. Popups and New Tabs with Playwright

Popups are usually opened by clicking a link or button. Wait for the popup event in the same action to avoid races.

### 9.1. Waiting for Popup Before Clicking

~~~java
Page popup = page.waitForPopup(() -> {
    page.getByRole(
        AriaRole.LINK,
        new Page.GetByRoleOptions().setName("Open invoice")
    ).click();
});

popup.waitForLoadState();
assertTrue(popup.url().contains("/invoice/"));
assertTrue(popup.getByRole(
    AriaRole.HEADING,
    new Page.GetByRoleOptions().setName("Invoice details")
).isVisible());
~~~

This example waits for a popup spawned from the current page. In real code, wait for a specific load state or locator rather than defaulting to `networkidle`, as apps may keep long-lived connections or background requests open.

### 9.2. Popups and New Pages in `BrowserContext`

Listen for new pages created in `BrowserContext` when the action does not necessarily open the popup directly from the current page. Once receiving the `Page`, verify its URL, opener relationship if needed, and page content.

Do not rely on `pages().get(1)` as a fixed assumption. Page ordering can vary in parallel runs or when apps open multiple pages.

### 9.3. Closing Popups and Returning to the Original Page

After verification, close the popup if owned by the test. Verify the original page stays open with accurate state. If popups open external links, do not depend on unstable third-party services; use route mocking or controlled test environments when appropriate.

## 10. Multiple Windows with Selenium

Selenium uses window handles to identify the active window. After triggering a window open, compare handle sets before and after to identify the new handle.

### 10.1. Switching to a New Window

~~~java
Set<String> handlesBefore = driver.getWindowHandles();

driver.findElement(By.id("open-report")).click();

wait.until(d -> d.getWindowHandles().size() > handlesBefore.size());

Set<String> newHandles = new HashSet<>(driver.getWindowHandles());
newHandles.removeAll(handlesBefore);

assertEquals(1, newHandles.size());

String popupHandle = newHandles.iterator().next();
driver.switchTo().window(popupHandle);

wait.until(ExpectedConditions.urlContains("/report"));
assertTrue(driver.getTitle().contains("Report"));
~~~

Do not assume the new handle is the last element in the collection. Window handles do not guarantee tab order.

### 10.2. Returning to the Original Window

~~~java
driver.close();
driver.switchTo().window(originalHandle);

wait.until(ExpectedConditions.visibilityOfElementLocated(
    By.id("main-dashboard")
));
~~~

Call `close()` only when focused on a test-owned window. Closing the last remaining window can terminate the WebDriver session or leave no window to switch back to. Manage original and popup handles explicitly.

### 10.3. When Applications Open Multiple Windows

If one action opens multiple pages, identify each page by URL, title, content, or dedicated marker. Never pick a handle arbitrarily. Tests must verify the expected window count, content of each window, and clean up all windows created by the scenario.

## 11. Multiple Pages and Contexts in Playwright

Playwright `BrowserContext` isolates cookies, `localStorage`, and `sessionStorage` across contexts. `Page` instances inside the same context share context state according to browser rules.

### 11.1. Dedicated Context per Test

Each test should use its own `BrowserContext` when isolation is needed. Popups belong to the opener page and usually share its context, sharing login/session state as browsers naturally do.

To test two users or two independent login sessions, create two contexts rather than merely two pages in one context.

### 11.2. Managing Page Lists

You can inspect open page counts in a context, but identify pages via specific markers. A page can close unexpectedly when a user flow finishes or redirects. Check `page.isClosed` before subsequent interactions and capture the final URL on failure.

### 11.3. Page Lifecycle and Cleanup

Close pages created by the test, then close the context in teardown. Do not close a shared fixture's base page if the test does not own it. If a page still has an active download, complete handling and save the artifact before closing the context.

## 12. Multi-File Uploads and Downloads

UIs supporting multiple files may have dedicated rules for ordering, limits, per-file errors, and retries.

### 12.1. Multi-File Uploads

Verify:

- File count limits per policy.
- Each file reports its own status.
- Whether a single failing file cancels the entire batch.
- Duplicate filenames are handled consistently.
- Display order follows the contract.
- Canceling one file does not impact others.
- Retries apply only to failed files if supported by design.

Use a dedicated file set per test and attach identifiers to each file. Do not assert only total successful file count when you need to know exactly which file failed.

### 12.2. Multi-File Downloads

When clicking multiple exports sequentially, wait for each download event and save under unique names. Avoid races writing to the same filename. If the app bundles multiple files into a ZIP, inspect the archive and entry list rather than only verifying the ZIP file exists.

### 12.3. Concurrency Limits

Concurrent uploads/downloads can exhaust connections, disk, or memory. Tune worker counts to runner resources and application limits. When testing concurrency, record task counts and individual outcomes for analysis.

## 13. Security and File Access Permissions

Uploads and downloads represent a critical security surface. UI tests should cover authorization rules and filename/content handling.

### 13.1. Uploads

Cases to consider:

- Spoofed extensions.
- MIME types mismatched against magic bytes.
- Oversized files.
- Filenames containing path separators or control characters.
- Archives containing path traversal entries.
- Archive bombs or decompression exceeding limits.
- Malicious files handled by malware scanners.
- Users lacking upload permission for the target resource.
- Duplicate uploads or overwriting existing files.

Use harmless test files and approved fixtures. Never introduce real malware into pipelines; for antivirus checks, use safe test signatures supported by the scanner vendor.

### 13.2. Downloads

Verify authorization for:

- File owner.
- Same-tenant user.
- Cross-tenant user.
- User with revoked permissions.
- Expired download links.
- Expired or mis-scoped signed URLs.

Do not check only whether the Download button is hidden. Call the endpoint directly in security tests or inspect responses to verify server-side authorization enforcement.

### 13.3. Filenames and Path Traversal

The server must sanitize filenames and store files under system-controlled storage keys. Never use client-provided filenames directly as paths. Test strings containing `../`, slashes, backslashes, slash-like Unicode characters, and OS-reserved filenames.

When verifying downloads, confirm files are written only inside the test's artifact directory. Normalize paths and assert the resolved path remains under the provisioned root.

## 14. Handling Flakiness and Common Failures

### 14.1. Click Succeeds with No Download

Causes may include an unregistered handler, disabled button, unfinished export job, popup blocker, or server error response. Wait for the download event before clicking and capture response/console/network evidence on timeout.

### 14.2. Empty or Truncated Download

The test may be reading the file before download finishes, the browser may still be writing a temp file, or the server stream broke. Use download lifecycle events, `saveAs`, and verify with parsers/checksums after completion.

### 14.3. Upload Does Not Receive File

Verify the locator targets the right `input[type=file]`, the file path exists, and the runner has read permissions. If the input renders dynamically after an interaction, wait for the input or wait for the file chooser event before setting files.

### 14.4. Popup Not Found

The popup event may have been missed, the browser opened a new tab in the context, the popup was blocked, or the action did not spawn a page. Register waits before clicking; listen to context page events when suitable; inspect page counts and console/network logs.

### 14.5. Selecting the Wrong Window Handle

Do not rely on handle order. Diff handle sets before and after, and identify windows by URL, title, or content.

### 14.6. Dialog Hangs the Test

Register dialog handlers before acting. Verify messages and accept/dismiss per scenario. If the framework auto-dismisses when no listener exists, the test may silently take an unintended branch.

### 14.7. Cleanup Destroys Evidence

Do not delete download or upload fixtures before assertions and artifact capture finish. On failure, save screenshots, traces, and required metadata before teardown.

## 15. Organizing Test Data, Artifacts, and CI

Test files must come from clear, stable sources. Do not depend on personal developer files or pre-existing `Downloads` folders.

### 15.1. Managing Upload Fixtures

Fixtures should be versioned or generated during test setup. Record:

- Fixture name and revision.
- Size.
- Expected MIME type.
- Checksum if needed.
- Whether test content is sensitive.
- Fixture purpose: valid, empty, oversized, malformed, or Unicode.

For large files, generate temporary files deterministically during test setup rather than committing huge artifacts. Generators must be deterministic when tests compare checksums or contents.

### 15.2. Artifacts on Test Failure

Save:

- Before/after screenshots.
- Browser traces and console logs.
- Redacted network request/response metadata.
- Downloaded file or checksum.
- Upload response/resource ID.
- Popup URL, title, and window handles.
- Stage durations.
- Cleanup status.

Do not store tokens, cookies, sensitive payloads, or real user files in artifacts. Apply retention and access controls per CI policy.

### 15.3. Headless Mode and Browser Versions

Download behavior, dialogs, and popups can vary by browser/version or policies. Pin browser and automation framework versions in CI, run smoke tests on official configurations, and log browser name/version alongside OS/platform.

If the product supports multiple browsers, run the required matrix. Do not infer cross-browser compatibility from a single Chromium run.

### 15.4. Filesystem Permissions and Disk Capacity

CI runners require write permissions for artifact directories and adequate disk space. Monitor disk usage for large downloads. Use job-isolated temporary directories and avoid writing into workspaces shared across pipelines.

## 16. Test Structure and Teardown Template

A file-operation test can be structured into phases:

~~~text
Arrange
  - Create isolated browser context.
  - Create unique test namespace.
  - Prepare upload fixture and download directory.
  - Register download/dialog/popup wait as needed.

Act
  - Select/upload file or click export.
  - Trigger popup or handle dialog.
  - Wait for browser event and application completion.

Assert
  - Verify UI state.
  - Verify server-side resource state.
  - Verify file metadata and content.
  - Verify popup URL/content and original page state.

Capture
  - Save screenshot, trace and relevant metadata on failure.
  - Preserve artifact needed for diagnosis.

Cleanup
  - Close owned popup pages.
  - Close browser context.
  - Remove temporary files and namespace.
  - Retain failure evidence under policy.
~~~

### 16.1. Teardown Must Tolerate Failed Tests

If setup creates a directory before upload starts, teardown must still run safely. If a popup never opened, cleanup must not assume a popup handle exists. If a download failed, do not attempt to parse a nonexistent file.

Use null-safe cleanup or resource wrappers. Ensure teardown does not swallow the original failure; if cleanup also fails, log both errors and the affected resources.

### 16.2. Separating Browser Resources from Application Resources

`BrowserContext`/`Page` are browser resources. Uploaded objects, export jobs, and server-side temp files are application resources. Closing the browser does not automatically delete uploaded objects. Cleanup must invoke application APIs or fixture hooks to delete test-owned server resources.

## 17. Suggested Test Matrix

| Group | Representative Scenarios | Primary Assertions |
|---|---|---|
| Download | Valid file, empty export, export failure. | Event, filename, format, content, and UI state. |
| Download | Large file or interrupted transfer. | Timeout, cancel/error state, corrupted file not treated as success. |
| Upload | Valid file and multiple files. | File received, accurate server state and metadata. |
| Upload | Invalid type, oversized, empty/corrupted. | Validation and controlled errors. |
| Upload | Disconnection, retry, or resume. | No duplicates, matching final checksum. |
| Dialog | `alert`, `confirm` accept/dismiss, `prompt`. | Dialog message, business branch, and page state. |
| Popup | New tab, external link, blocked popup. | Right page, URL/content, and cleanup. |
| Multi-window | Two or more concurrent windows. | Right handle selected, accurate data per window. |
| Security | Upload/download permissions, filename traversal. | Server enforces authorization and safe paths. |
| CI | Headless, multiple workers, full disk, or browser updates. | Artifacts, isolation, timeouts, and failure evidence. |

Not every case must run on every pull request. Pick fast smoke coverage for PRs, run full validation and browser matrices on schedule, and trigger security/resilience cases on relevant changes.

## 18. Operational Checklist

### Before Running

- [ ] Browser and automation framework versions are pinned.
- [ ] Each test has an isolated `BrowserContext` or window state.
- [ ] Upload fixtures have revisions, MIME types, and checksums when needed.
- [ ] Separate download directory per test/run.
- [ ] Filesystem has write permissions and sufficient capacity.
- [ ] Event waits are registered before triggering actions.
- [ ] Timeouts and deadlines match file sizes and environment.
- [ ] Test data contains no sensitive information.

### During Execution

- [ ] Download events are awaited and files saved before closing context.
- [ ] Files are verified for content/format, not existence alone.
- [ ] Uploads wait for final server state per contract.
- [ ] Dialogs are handled with intentional accept/dismiss branches.
- [ ] Popups/new pages are identified by URL or markers, not indices.
- [ ] Original window handle is saved before switching windows.
- [ ] Every operation carries run/test IDs and artifact metadata.
- [ ] Polling uses condition-based waits instead of fixed sleeps.

### After Execution

- [ ] Test-created popups and pages are closed.
- [ ] Browser contexts are closed according to ownership.
- [ ] Server-side upload/export resources are cleaned up.
- [ ] Temporary files are removed once needed artifacts are saved.
- [ ] Failure screenshots/traces/downloads are retained per policy.
- [ ] Cleanup failures are logged separately.
- [ ] No leftover files or windows contaminate subsequent tests.

## Conclusion

Downloads, uploads, popups, and multiple windows must be tested as flows with distinct lifecycles. Tests must wait for the right browser events, verify application states and artifact contents, manage page/window handles explicitly, and clean up both browser and server resources.

In CI/CD, file directories must be isolated per test, browser versions and filesystem permissions controlled, and traces, screenshots, and evidence files saved selectively. When operations are synchronized using events and condition-based waits with bounded deadlines, isolated data, and contract-based assertions, UI tests become less flaky and results remain reproducible and traceable on failure.
