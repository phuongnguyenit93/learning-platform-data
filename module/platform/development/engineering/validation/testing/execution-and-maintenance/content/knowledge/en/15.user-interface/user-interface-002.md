# Waiting for Stable UI State Using Observable Conditions

UI tests often fail when the test interacts faster than the browser updates the page. A button has appeared but is not yet enabled, a spinner just disappeared but the data has not finished rendering, a modal is running a closing animation, or a list updates after an API returns a response. If a test uses a fixed `sleep` duration, it may pass on a fast machine but fail on CI or under high system load.

**Waiting for a stable UI state** means proceeding to the next step only when a condition meaningful to the test has been observed and sustained as required. The condition may be that an element is visible, a button is enabled, content matches expectations, an overlay has disappeared, the URL has changed, the layout has stopped shifting, or business data has appeared. Wait durations must be bounded; upon timeout, the test must provide evidence to determine the final state.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, waiting on observable conditions makes test results reproducible and traceable across environments. The key is identifying which state proves an action has completed, choosing the right condition to wait for, and recording evidence when that condition does not materialize.

## 1. Why Does the UI Need Waiting?

Browsers and web applications perform many asynchronous tasks: loading resources, calling APIs, updating the DOM, computing layout, running animations, handling events, and re-rendering components. A single test action can trigger this entire chain of work without waiting for the whole chain to finish.

For example, when a user clicks "Save":

1. The browser sends the request.
2. The application displays a spinner and temporarily disables the button.
3. The server saves the data.
4. The response returns to the browser.
5. The application updates state and renders the new content.
6. The spinner disappears, the button is re-enabled, and a success message appears.

If a test only waits for the button to appear, it might interact while the button is still disabled. If it only waits for the spinner to disappear, it might read stale content before the component re-renders. If it only waits for the HTTP response, it might move ahead before the UI update step.

Other common causes include:

- Slow-loading fonts, images, or data changing element sizes and positions.
- SPAs updating the DOM after the route has already changed.
- Debounce/throttle delaying search or validation execution.
- WebSockets or polling updating state after the initial request.
- Menus, dialogs, and tooltips having animations.
- Overlays, toasts, or loading masks blocking interaction for a period of time.
- Virtualized lists rendering only items currently inside the viewport.
- CI runners having different CPU, RAM, or network characteristics than development machines.

## 2. Distinguishing "Present" from "Ready"

An element existing in the DOM does not guarantee a user can interact with it. Readiness must be defined according to the behavior under test.

| State | Meaning | When Useful |
|---|---|---|
| Attached | Element exists in the DOM | Confirming a component was created or a selector found a node. |
| Visible | Element is visible per the tool's rules | Reading content or verifying UI appearance. |
| Enabled | Control is enabled and not disabled | Before clicking or entering input. |
| Editable | Input field can accept data | Before calling fill/type. |
| Receives events | Element can receive pointer events at the interaction point | Avoiding clicks on elements covered by an overlay. |
| Stable | Position/size no longer changes per the tool's criteria | When layout shifts or animations might cause misclicks. |
| Hidden/detached | Element is hidden or removed from the DOM | Confirming a spinner, dialog, or overlay has closed. |
| Correct content/state | Text, attribute, or business state has reached expected value | After saving, searching, filtering, or state transitions. |

"Stable" does not mean all network requests have ended or the entire page has stopped changing. A dashboard may continuously receive new data while the "Create report" button remains ready. Waiting for the exact condition needed by the test is usually more accurate and faster than waiting for the page to become completely idle.

## 3. Choosing Conditions Based on Behavior to Verify

Before writing a wait, describe the target state in a verifiable sentence:

- "After opening the form, the Email field is visible and editable."
- "After saving, the `Saved` message appears and the new profile ID is displayed."
- "After selecting the filter, the list contains only orders with `PENDING` status."
- "When the dialog closes, the overlay no longer blocks buttons behind it."
- "After submitting the request, the URL transitions to the detail page with the matching order code."

Avoid vague conditions like "wait for page to finish loading" unless you specify which signal proves the application is ready. `document.readyState === 'complete'` only describes browser document and resource loading state; it does not prove business requests, SPA rendering, or background processing have completed.

## 4. Common Waiting Patterns

### Event-Based Waiting

Register a wait for an event or response before triggering the action that produces it. For example, start waiting for the `POST /orders` response, then click the submit button. This avoids missing a response that arrives too quickly before the listener is attached.

### Element-State Waiting

Wait for a locator to reach visible, hidden, attached, detached, enabled, or editable state. Use this when the condition under check resides directly on the UI element.

### Content or Attribute Waiting

Wait for text, value, attribute, class, or ARIA state to reach an expected value. This fits notifications, order statuses, filters, and validation messages.

### Application-Condition Waiting

Wait for a business-meaningful state—for instance, a record with a specific code appearing in a table or a badge changing to `Approved`. This is usually stronger evidence than merely waiting for a spinner to vanish.

### Bounded Time-Based Polling

Poll a condition until it becomes true or times out. Use this when completion timing is unknown upfront, such as updates via WebSocket or background jobs. Polling requires a timeout, an interval, and diagnostic details.

Do not use a single wait type for every situation. Waiting for an API response does not replace checking UI content; waiting for an element to be visible does not prove the data was saved.

## 5. Wait Sequence Before and After an Action

A stable test usually has three parts:

1. **Wait for pre-action conditions:** The right element is visible, enabled, and interactive.
2. **Execute the action:** Click, fill, select, or submit the form once as scripted.
3. **Wait for post-action results:** Verify the response or UI state demonstrating the behavior completed.

```mermaid
flowchart TD
    A[Define target state] --> B[Wait for pre-action condition]
    B --> C{Condition met within timeout?}
    C -->|No| X[Collect evidence and report timeout]
    C -->|Yes| D[Execute action]
    D --> E[Wait for response or state transition]
    E --> F{Expected result appeared?}
    F -->|No| Y[Collect DOM, screenshot, logs, and final state]
    F -->|Yes| G[Compare expected/actual and save evidence]
```

Do not repeat a write action simply because the UI result has not appeared yet. The first request may already have been processed by the server even if the response or rendering is slow. If retrying a non-idempotent action is necessary, check the state first or use an idempotency key per the contract.

## 6. Playwright: Locators and Auto-Wait

Playwright automatically waits for certain actionability conditions before operations like `click()` and `fill()`. For clicks, Playwright checks relevant conditions such as the element being visible, stable, receiving pointer events, and enabled. Therefore, use `Locator` instead of finding an element once and holding its handle for too long.

Example:

```ts
import { test, expect } from '@playwright/test';

test('save profile and display success notification', async ({ page }) => {
  await page.goto('/profiles/new');

  const emailInput = page.getByLabel('Email');
  const saveButton = page.getByRole('button', { name: 'Save' });

  await expect(emailInput).toBeVisible();
  await expect(emailInput).toBeEditable();
  await emailInput.fill('qa-run-8421@example.test');

  await expect(saveButton).toBeEnabled();
  await saveButton.click();

  await expect(page.getByRole('status'))
    .toHaveText('Saved');
  await expect(page.getByTestId('profile-email'))
    .toHaveText('qa-run-8421@example.test');
});
```

Web-first assertions such as `toBeVisible()`, `toHaveText()`, and `toBeEnabled()` automatically retry until the condition is met or times out. Assertion timeouts can be configured in the Playwright config or on specific assertions. The email value in the example is dummy test data only.

Action auto-wait does not replace post-condition assertions. `click()` completing means the click was performed under Playwright's actionability criteria; it does not prove the business save succeeded. The test must still verify the message, record ID, or final state as required.

## 7. Playwright: Waiting for Responses and UI State

When an action triggers a specific request, register the response wait before performing the action:

```ts
const responsePromise = page.waitForResponse(response =>
  response.url().endsWith('/api/profiles') &&
  response.request().method() === 'POST'
);

await page.getByRole('button', { name: 'Save' }).click();

const response = await responsePromise;
expect(response.status()).toBe(201);

await expect(page.getByRole('status')).toHaveText('Saved');
```

The response predicate should be specific enough to avoid catching another request to the same endpoint. If the application fires multiple concurrent `POST /api/profiles` requests, filter further by payload, query, header, or correlation ID.

A `201` response only verifies the API response against the contract. Subsequent UI assertions remain necessary when testing UI behavior. If the API returns `202 Accepted`, wait separately for the final processing state rather than assuming the background work finished immediately.

## 8. Playwright: Waiting for Locators, URLs, and Content

You can wait for a specific locator state:

```ts
const spinner = page.getByTestId('loading-indicator');
const resultList = page.getByRole('list', { name: 'Search results' });

await expect(spinner).toBeHidden();
await expect(resultList).toBeVisible();
await expect(resultList.getByRole('listitem')).toHaveCount(3);
```

If an action navigates, wait for the target URL or heading:

```ts
await page.getByRole('link', { name: 'Order details' }).click();

await expect(page).toHaveURL(/\/orders\/[^/]+$/);
await expect(page.getByRole('heading', { name: 'Order details' }))
  .toBeVisible();
```

Waiting solely for a spinner to hide can be insufficient if the spinner is not rendered in some branches or disappears before new content renders. Combining it with assertions on the actual output confirms the application reached the required state.

## 9. Playwright: Waiting for Asynchronous Application State

Some UIs update after the server finishes a background job or receives a message. In such cases, `expect.poll` can check an observable value via API or UI:

```ts
await expect.poll(async () => {
  return await page.getByTestId('order-status').textContent();
}, {
  timeout: 15_000,
  intervals: [200, 500, 1_000]
}).toBe('CONFIRMED');
```

The example uses Playwright Test. The 15-second timeout and intervals are illustrative; base them on contracts/SLOs and test environment speed. If polling a status API, filter by the unique ID of the test run and verify a valid response. Do not poll a broad endpoint that might return data from another run.

With events or WebSockets, you can wait for a specific signal before inspecting the UI. However, if the goal is to verify what the user sees, the final assertion should still read the UI rather than stopping once the event arrives.

## 10. Why Should You Not Rely on `networkidle`?

`networkidle` is commonly understood as the browser having no active network requests for a short period. This is not a general-purpose condition proving the application is ready.

Modern applications may maintain WebSockets, analytics, long polling, telemetry, or continuous background requests. A page might never reach network idle even when the UI is usable. Conversely, the network might pause momentarily right before a timer or callback begins updating the UI.

Playwright supports load states such as `domcontentloaded`, `load`, and `networkidle`, which should be chosen by purpose:

- `domcontentloaded`: The HTML document has been parsed.
- `load`: The page `load` event has fired.
- `networkidle`: The network reaches Playwright's defined idle condition over the relevant duration.

For SPAs, wait for specific locators, content, URLs, or business states. Use load states as navigation milestones when needed, not as sole proof that the application has finished processing.

## 11. Selenium: Explicit Wait with WebDriverWait

Selenium provides `WebDriverWait` to wait for a condition based on browser state. This is usually a better choice than calling `Thread.sleep()`.

Java example:

```java
WebDriverWait wait = new WebDriverWait(driver, Duration.ofSeconds(10));

By saveButton = By.id("save-profile");
By successMessage = By.cssSelector("[role='status']");

WebElement email = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("email"))
);
email.sendKeys("qa-run-8421@example.test");

WebElement button = wait.until(
    ExpectedConditions.elementToBeClickable(saveButton)
);
button.click();

String message = wait.until(
    ExpectedConditions.visibilityOfElementLocated(successMessage)
).getText();

assertEquals("Saved", message);
```

`visibilityOfElementLocated` waits until the element is found and visible. `elementToBeClickable` typically checks that the element is visible and enabled; it does not guarantee that all custom application animations or overlays have ended. If the application has an overlay, wait for the overlay to disappear or for an appropriate interactive condition before clicking.

## 12. Selenium: FluentWait and Custom Conditions

`FluentWait` lets you configure the timeout, polling interval, and exception types to ignore while waiting. It is useful when a custom observable condition is needed—for example, a loading state disappearing and a new result appearing.

```java
Wait<WebDriver> wait = new FluentWait<>(driver)
    .withTimeout(Duration.ofSeconds(12))
    .pollingEvery(Duration.ofMillis(250))
    .ignoring(NoSuchElementException.class);

WebElement result = wait.until(webDriver -> {
    WebElement element = webDriver.findElement(
        By.cssSelector("[data-testid='order-status']")
    );

    if (element.isDisplayed() && "CONFIRMED".equals(element.getText())) {
        return element;
    }
    return null;
});
```

This example illustrates a custom condition. Ignore only expected exceptions during the waiting phase; do not ignore all exceptions, as doing so can mask selector errors, session failures, or application bugs. On timeout, record the final condition and the most recent exception.

## 13. Selenium: Stale Elements and DOM Replacement

In SPAs, frameworks can replace DOM nodes after state updates. A previously found `WebElement` can become stale if the test continues using it.

Common causes:

- Component re-rendering after a response.
- A list being replaced by a new set of nodes.
- A modal closing and reopening.
- Navigation changing the document or frame.

When the DOM can change, store `By` locators and look up the fresh element inside wait conditions rather than holding an old `WebElement` too long. Selenium provides `ExpectedConditions.stalenessOf(element)` to wait for an old element to leave the DOM and `refreshed(...)` to re-evaluate a condition when an element is re-rendered.

```java
WebElement oldResult = driver.findElement(By.id("search-results"));
driver.findElement(By.id("search-button")).click();

wait.until(ExpectedConditions.stalenessOf(oldResult));

WebElement newResult = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("search-results"))
);
assertTrue(newResult.getText().contains("New results"));
```

Waiting solely for staleness does not prove the new content is ready; the example continues waiting for the new element and checks its text. Do not catch `StaleElementReferenceException` and continue operating on the same old element.

## 14. Selenium: Avoid Mixing Implicit Wait and Explicit Wait

Implicit wait is the default duration WebDriver waits when locating an element. Explicit wait waits for a specific condition. Mixing the two mechanisms means every `findElement` inside an explicit wait can consume the implicit wait, pushing actual durations far beyond the expected timeout.

For suites needing explicit wait conditions, set implicit wait to 0 or do not use implicit wait, then use `WebDriverWait`/`FluentWait` for each state to check. Maintain a consistent strategy so timeouts remain meaningful and easy to diagnose.

Do not configure a very long implicit wait to "fix" element-not-found errors. Doing so slows down every locator lookup and can mask real causes such as wrong selectors, wrong UI modules, or unspecified conditions.

## 15. Waiting for Overlays, Spinners, and Animations

Overlays and spinners often block interactions while the application processes. Waiting solely for the target element to be visible may not suffice if an overlay still sits on top.

A suitable sequence:

1. Confirm the action triggered the expected request or loading state.
2. Wait for the spinner/overlay to disappear using a specific locator.
3. Wait for the target element to be enabled and interactive.
4. Perform the click/fill.
5. Wait for post-action results.

Playwright auto-wait verifies click actionability, including whether the element receives events. Still, if an application's overlay is not properly reflected in hit-testing or uses custom animations, asserting on the overlay remains useful. Selenium typically requires explicit waits for overlays to hide and controls to become clickable.

Do not wait for every animation on the page if only one dialog affects the test. If animations cause layout shifts, animations can be reduced in controlled test configurations, though some appropriate checks should remain to catch real interaction defects.

## 16. Waiting for Layout Stability and Non-Shifting Elements

An element may be visible and enabled while its position is still shifting due to late-loading images/fonts, appearing banners, or animations. Clicking by coordinates may hit the wrong element.

Playwright performs a `stable` check during actionability: the element's bounding box must remain unchanged across at least two consecutive frames before certain actions run. This is Playwright's technical definition, not a guarantee that the entire page has stabilized.

In Selenium, there is no universal `ExpectedCondition` equivalent for all layouts. Use semantic locators and WebDriver clicks rather than coordinates; if geometry must be checked, measure the bounding rectangle via JavaScript across consecutive polls and proceed only when differences fall within a defined threshold. Account for device scale, animations, and font rendering to avoid overly strict thresholds.

Do not write a "stability" helper based on a single bounding box reading. Observe multiple samples over a bounded period while identifying which element actually matters to the test.

## 17. Waiting for Data After Search, Filtering, and Debounce

Search fields often use debouncing to reduce request counts. When a test enters keywords, the request may only be sent after a delay; results may update after the response.

Tests should wait for results with clear indicators:

- URL/query parameters contain the expected keyword if that is part of the navigation contract.
- The corresponding search request has completed if API verification is needed.
- The loading indicator disappears.
- Results display the matching keyword or record ID.
- An empty state appears when there are no results.

Do not wait a fixed number of milliseconds after typing. Wait for the content or state transition under test. With virtualized results, you may need to scroll to the item container before the locator can find the rendered node.

## 18. Waiting for Dialogs, Menus, and Closed States

Dialogs and menus can close via click, the Escape key, item selection, or outside actions. Tests need to verify closing outcomes via accessibility and the DOM.

Playwright example:

```ts
const dialog = page.getByRole('dialog', { name: 'Confirm deletion' });
await expect(dialog).toBeVisible();

await dialog.getByRole('button', { name: 'Cancel' }).click();

await expect(dialog).toBeHidden();
await expect(page.getByRole('button', { name: 'Create new' }))
  .toBeEnabled();
```

A hidden dialog does not guarantee its overlay has left the DOM or stopped intercepting clicks. If the application keeps a separate backdrop, verify the backdrop is hidden/detached or confirm the next action can receive interaction. Waiting on locators by role/accessibility reduces test coupling to internal CSS structure.

## 19. Timeouts: Selecting Reasonable Limits and Hierarchy

Timeouts that are too short cause tests to fail under normal environment fluctuations. Timeouts that are too long delay feedback and mask real bugs. Define timeouts according to the condition type and contract.

| Wait Type | Basis for Setting Timeout |
|---|---|
| Locator/actionability | Normal component render and interaction time in the test environment |
| API response | API/SLO timeout and test objective |
| Navigation | Environment navigation time, distinct from SPA content rendering time |
| Background job | SLA/SLO or acceptance criteria for background work |
| Animation | Designed animation duration plus a reasonable runner margin |
| Overall test | Time budget for setup, actions, waits, and cleanup |

An individual assertion timeout should not exceed the overall test timeout in a way that causes failures to report only at the suite level without time left to collect evidence. Default timeouts can be set in config and overridden for justified operations. Record actual timeout values in reports or test configuration.

When a condition times out, do not immediately increase the timeout. First inspect the final state: was the selector right, was the request sent, what was the response, was an overlay present, did the DOM change, and was the runner overloaded?

## 20. Distinguishing Product Timeouts from Test Timeouts

UI wait timeouts and application timeouts are separate limits:

- **Application timeout:** The limit the product waits for a server, dependency, or business operation.
- **Navigation/request timeout:** The limit browser automation waits for navigation or a network response.
- **Assertion/wait timeout:** The limit a test waits for a UI state.
- **Test timeout:** The total time limit for a test case.
- **CI job timeout:** The pipeline/runner limit.

If a test times out at 10 seconds while the product is permitted 30 seconds to process, the test may report a false failure. Conversely, if a test waits 2 minutes when the requirement says the result must appear within 5 seconds, the test is masking an SLO violation. Limits must align with test objectives.

## 21. Handling Failures When Wait Conditions Are Not Met

When a wait times out, collect evidence before closing the browser or test context:

- Current URL and navigation history if available.
- Full-page and component-area screenshots.
- Final DOM snapshot or locator state.
- Text, attributes, and enabled/visible state of the target element.
- Related requests/responses, status codes, and timings.
- Browser console errors and page errors.
- Playwright trace or WebDriver logs.
- Timestamp, test ID, run ID, build, browser version, and viewport.
- Wait condition, timeout, polling interval, and evaluation count.

Do not store cookies, access tokens, passwords, or real personal data in artifacts. Screenshots and DOM snapshots can contain sensitive information; use test accounts/data and apply redaction per environment policy.

## 22. Root Cause Analysis of Failed UI Waits

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| Locator not found | Wrong selector, component not rendered, wrong frame/shadow root, or wrong route | DOM snapshot, URL, locator count, and console logs |
| Element visible but click times out | Element covered by overlay, disabled, animating, or shifting position | Screenshot, overlay state, bounding box, and actionability log |
| Spinner hidden but stale data | Multi-step UI update or spinner does not represent final state | Response, record ID, text, and app state |
| Test reads text too early | Missing wait for render/async state | Before/after DOM, response timing, and assertion trace |
| Stale element | DOM node replaced after rerender/navigation | Locator strategy, rerender timing, and DOM snapshot |
| Test passes locally, fails on CI | Differences in speed, viewport, fonts, browser version, CPU/network, or data | Trace, video, screenshot, runner metrics, and build metadata |
| Wait times out intermittently | Race condition, slow dependency, unstable selector, or unsuitable timeout | Timing distribution, logs by run ID, and final condition |
| Click submits form twice | Retrying action on slow response or repeated click | Network log, request ID, record count, and idempotency behavior |

Classify the failure before fixing it. A wrong selector requires fixing the locator; an overlay requires waiting for overlay state; a slow API requires investigating dependencies/SLOs; a UI failing to update despite a successful response may be a product defect. A wait timeout does not automatically prove the bug lies in the test or in the application.

## 23. Retries and Flaky Test Prevention

Some frameworks support retrying an entire test on failure. Retries can help gather signals on flakiness, but they are not a fix for UI synchronization.

Principles:

- Prefer web-first assertions and condition-based explicit waits.
- Do not retry clicks, submits, or write actions without knowing whether the first attempt was processed.
- Only retry idempotent actions or actions with prior state verification.
- Do not use full-test retries to turn unstable results into passes without preserving the first failure.
- Clearly record retry attempts, final states, and artifacts for each attempt.
- Identify root causes: selectors, overlays, network, state leakage, data, animations, or environment.

With Playwright, retries can be enabled at the project/CI level to collect flake data, provided reports show that the test failed on earlier attempts. With Selenium, build explicit waits and idempotent conditions rather than wrapping every action in a generic retry loop.

## 24. Organizing Maintainable Wait Helpers

When multiple tests repeat the same condition, encapsulate waits into page objects or component objects. Helpers should describe business/UI states rather than generic names like `waitForPage()`.

Example:

```ts
class OrderPage {
  constructor(private readonly page: Page) {}

  async waitUntilOrderIsConfirmed(orderId: string) {
    await expect(this.page.getByTestId('order-id')).toHaveText(orderId);
    await expect(this.page.getByTestId('order-status'))
      .toHaveText('CONFIRMED');
  }
}
```

This helper clearly states the target state. In a large project, locators can be scoped to the corresponding card/order row to avoid matching multiple orders. Avoid creating an all-encompassing wait helper with confusing boolean flags; helpers should be small and reflect a meaningful condition.

Do not hide timeouts or swallow exceptions inside helpers. On timeout, errors must report the locator/condition, deadline, and observed state so readers can investigate.

## 25. End-to-End Example: Searching for an Order in an SPA

Suppose an order management page has a debounced search box that sends an API request and renders a result list. The test needs to locate an order with code `ORD-8421-17`.

**Precondition**

- The test user is logged in and authorized to view orders.
- Test data contains a unique order code.
- The page is currently on the order management module.
- Viewport and browser are fixed in test configuration.

**Playwright Execution**

```ts
const search = page.getByRole('searchbox', { name: 'Search orders' });
const result = page.getByRole('row', { name: /ORD-8421-17/ });

await expect(search).toBeVisible();
await search.fill('ORD-8421-17');

await expect(result).toBeVisible({ timeout: 10_000 });
await expect(result).toContainText('ORD-8421-17');
await expect(result.getByTestId('order-status')).toHaveText('PENDING');
```

The 10-second timeout is an example; use thresholds matching the contract and environment. If results can be paginated or virtualized, the test must wait for the right request/page and scroll to the appropriate render region before inspecting the row.

**When the Test Times Out**

1. Check whether the search request was sent after debouncing.
2. Check the response status and whether the payload includes the order ID.
3. Check whether the row locator matches the right table and order code.
4. Check whether a loading overlay, empty state, or API error appeared.
5. Save screenshot, DOM, console, network logs, and timestamps.

If the API returns the right result but the row does not appear, the bug may lie in UI mapping/rendering/filtering. If the request was not sent, check the event handler/debounce. If the API returns empty because data was not seeded properly, that is a precondition or test data failure. Evidence distinguishes these causes.

## 26. Anti-Patterns to Avoid

- **Using `Thread.sleep` or `waitForTimeout` as primary synchronization:** Fixed durations do not reflect application state.
- **Waiting for `document.readyState` and assuming an SPA is ready:** Document load does not mean business requests and rendering have completed.
- **Waiting for `networkidle` on every page:** Background connections can prevent this state from ever occurring or render it irrelevant to the condition under test.
- **Waiting only for element attached:** A DOM node may still be hidden or disabled.
- **Waiting only for spinner hidden:** New content may not be rendered yet.
- **Holding stale WebElements across rerenders:** Causes stale element errors.
- **Mixing implicit and explicit waits:** Makes timeouts unpredictable.
- **Increasing timeouts to mask wrong selectors:** Tests become slower without becoming more stable.
- **Retrying write operations:** Can create duplicate records/transactions.
- **Checking only API responses in UI tests:** Misses rendering bugs or control state issues.
- **Checking only toast messages:** Does not prove the final content or state is correct.
- **Discarding first-failure artifacts:** Loses evidence about flakiness.
- **Using coordinate-based or brittle CSS selectors:** Breaks easily when layout changes.

## 27. Checklist for Waiting on Stable UI State

**Before Acting**

- [ ] Identify a stable semantic locator by role, label, or test ID.
- [ ] Identify required state: attached, visible, enabled, editable, or receives events.
- [ ] Verify overlays/loading states do not block interaction.
- [ ] Wait for responses/events before acting if listener registration is needed to avoid missing them.
- [ ] Timeouts are justified and do not exceed the overall test budget.

**After Acting**

- [ ] Wait for a specific outcome state, not just action completion.
- [ ] Verify expected text, value, URL, row, badge, or business state.
- [ ] For asynchronous processing, use bounded polling with a finite timeout.
- [ ] On DOM rerenders, re-query locators and do not reuse stale elements.
- [ ] Do not retry write actions before verifying the first attempt's state.

**On Timeout**

- [ ] Record the wait condition, timeout, and final state.
- [ ] Save screenshot, DOM/trace, console, and network evidence.
- [ ] Link test ID, run ID, build, browser, and viewport.
- [ ] Distinguish selector, setup, network, application, and environment errors.
- [ ] Redact tokens, cookies, passwords, and sensitive data from artifacts.

Waiting for stable UI state using observable conditions keeps tests aligned with what users actually see and interact with. Select the right condition for each step, leverage Playwright's auto-wait and web-first assertions or Selenium's explicit waits, set finite timeouts, and save evidence when waits fail. By avoiding fixed durations to guess state, suites become less flaky, faster, and easier to analyze in CI/CD.
