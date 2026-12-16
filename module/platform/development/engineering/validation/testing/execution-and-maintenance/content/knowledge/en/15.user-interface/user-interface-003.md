# Managing Resilient Selectors and Avoiding Accidental Layout Dependencies

In automated UI testing, a selector (or locator) is how a test finds an element to read its state or perform an interaction. A good selector helps the test accurately describe the user behavior under verification. A weak selector can cause a test to fail merely because the design team reordered columns, added a wrapper tag, renamed CSS classes, or adjusted spacing between components.

UIs frequently change based on content, screen size, data, language, login state, and how the browser lays out elements. Therefore, tests should not depend on the incidental position of a button or a long DOM path. Locate elements by accessible role and name, form label, meaningful content, or a stable testing attribute agreed upon by the team.

The goal is not to make selectors match at any cost. A selector must pinpoint the right element, reflect the test's intent, and remain stable against UI changes that do not alter behavior. When the UI genuinely changes, the test should detect that change rather than hiding it.

## Learning Outcomes

After this lesson, learners can:

- Explain why positional or DOM-structure-based selectors are often brittle.
- Choose locators by role, accessible name, label, text, or test ID suited to the objective.
- Design consistent and stable `data-testid`/`data-cy` attributes.
- Scope searches to handle repeated buttons or fields.
- Verify a locator matches exactly one element and is actionable.
- Avoid relying on auto-generated CSS classes, absolute XPath, and element indices.
- Wait for UI states conditionally instead of using fixed sleeps.
- Organize locators in Page Objects or component objects for maintainability.
- Investigate selector failures in CI without stripping tests of their ability to catch UI defects.

## 1. Selectors Are Part of the Test Contract

A selector connects the test to the UI. It can rely on several types of information:

- **Semantics:** Roles such as button, link, textbox, checkbox, or heading.
- **Accessible name:** The name recognized by screen-reading assistive technologies and users.
- **Form label:** Labels associated with an input, select, or control.
- **Visible text:** Text of a button, heading, notification, or link.
- **Stable attributes:** `id`, `name`, or dedicated test attributes.
- **DOM structure:** Parent-child relationships, sibling order, or XPath paths.
- **Visual position:** Coordinates, row/column order, or on-screen spacing.

These types of information vary in stability and meaning. Role and accessible name describe how users interact. Test IDs represent an explicit technical contract between the UI and the test suite. DOM structure and position usually reflect implementation details that change easily during redesigns.

A locator should answer the question: "Which element is the test finding and why is that element the target?" If the only explanation is that the element is the fourth `div` inside a deeply nested region, the locator likely depends on layout rather than behavior.

### 1.1. Distinguishing Selector and Locator

In some frameworks, a selector is a CSS or XPath query string; a locator is a query object that can re-evaluate as the DOM changes and often includes built-in waiting mechanisms. Terminology varies across tools, but the shared goal is identifying elements.

Example:

~~~css
button[data-testid="save-changes"]
~~~

This is a CSS selector based on a test ID. In Playwright, it can be written as:

~~~javascript
page.getByTestId("save-changes")
~~~

A semantic locator:

~~~javascript
page.getByRole("button", { name: "Save changes" })
~~~

The second approach describes the target by the role and name users recognize. The first is useful when the UI lacks a sufficiently stable semantic name or when the test needs a dedicated technical hook.

### 1.2. Selectors Must Be Stable by Purpose

There is no single best selector for every case. Choose based on the contract to verify:

- Test verifying a user can find and click the save button: prioritize button role and accessible name.
- Test entering an email address: prioritize the label attached to the field.
- Test selecting a specific order row: find the row by order code or stable test ID, then scope the button inside that row.
- Test checking a technical component with no semantic representation: use an intentional test ID.
- Test verifying item order: locators can find each item by identifier, then assertions check order per the contract.

## 2. Locator Selection Priority Order

A practical convention can prioritize in the following order:

| Priority | Locator Type | When Suitable | Caveats |
|---|---|---|---|
| 1 | Role and accessible name | Buttons, links, headings, dialogs, menus, textboxes, and semantic controls | Needs a clear, unique name within scope |
| 2 | Label or label text | Input fields and labeled controls | Labels must be properly associated with controls |
| 3 | Visible text | Content or messages users actually see | Susceptible to localization or copy changes |
| 4 | Stable test ID | Components lacking suitable semantic locators or needing explicit identification | Must follow conventions and remain stable |
| 5 | Stable ID/name/business attribute | Fields or components with clear application identifiers | Use only if attributes are not randomly generated |
| 6 | Structural CSS/XPath | Cases with no better option | Keep short, meaningful, and scoped |
| 7 | Coordinates or relative position | Certain specialized visual tests | Should not be used to target ordinary functional tests |

This order is a guideline, not a rigid rule. For example, if multiple buttons share the name "Delete", role/name remains a good locator but should be scoped within the corresponding row. If a test checks accessibility, role and accessible name locators are especially valuable because they verify the exact semantics used by screen-reader assistive technologies.

### 2.1. Role and Accessible Name

Role indicates what an element means in the UI. Accessible name indicates what name users identify the element by. Combining both lets tests describe interactions:

~~~javascript
await page.getByRole("button", { name: "Save changes" }).click();
await page.getByRole("link", { name: "View order" }).click();
await expect(page.getByRole("heading", { name: "Order details" })).toBeVisible();
~~~

If a button lacks an accessible name, that may indicate a product accessibility defect. Do not always bypass it with a test ID and ignore the semantic bug. Decide whether the test is verifying functional behavior or checking accessibility itself.

### 2.2. Form Labels

Labels are stable and align closely with how users identify fields:

~~~javascript
await page.getByLabel("Email address").fill("qa@example.test");
await page.getByLabel("Remember me").check();
~~~

Labels must be associated with controls via `for`/`id` attributes or by nesting the control inside the label in valid HTML. Placeholders can assist user input, but they typically disappear once a value is entered and do not replace labels.

### 2.3. Visible Text

Text is appropriate when the content itself is the verification target:

~~~javascript
await page.getByText("Payment completed", { exact: true }).waitFor();
~~~

Avoid matching generic text like "OK" or "More" when a page has many similar elements. Consider scoping within a specific dialog, card, or content region.

Text can also change by language or business content. Tests should fix the locale explicitly or use test IDs for language-independent targets. Do not use test IDs to replace every check on content that users are meant to read.

## 3. Designing Stable Test IDs

When role, label, or text cannot pinpoint an element reliably, teams can add dedicated testing attributes, commonly `data-testid` or `data-cy`.

HTML example:

~~~html
<button type="button" data-testid="save-profile">
  Save profile
</button>

<section data-testid="order-card">
  <span>Order ORD-1042</span>
  <button data-testid="cancel-order">Cancel</button>
</section>
~~~

Test IDs should not encode position such as `button-3`, `right-panel-item-2`, or `first-card`. Names should describe a stable role or action:

- `save-profile`
- `order-card`
- `cancel-order`
- `search-results`
- `checkout-submit`

### 3.1. Naming Conventions

A good convention should:

- Use lowercase and hyphens or one consistent style.
- Describe purpose or component, not coordinates.
- Not contain sequence numbers dependent on displayed data.
- Not change with CSS classes, screen size, or random state.
- Have clear scope to prevent unrelated components from sharing an ID.
- Be reviewed alongside UI changes if tests depend on it.

Avoid names like:

~~~text
div-7
blue-button
left-column
element-2
card-after-banner
~~~

These names describe current structure or styling without stating what role the component plays.

### 3.2. Test IDs Are a Contract Between UI and Tests

Once `data-testid` is added, the team must treat it as an intentional integration point. Changing or removing a test ID can break tests even when users notice no difference. Therefore:

- Add test IDs only when semantic locators are insufficient or unsuitable.
- Preserve names across CSS and layout refactors if functionality is unchanged.
- Remove or rename them when the component or business meaning genuinely changes.
- Review test impact when modifying components.
- Avoid putting test IDs on every DOM node unnecessarily.

Test ID attributes must not be treated as a security mechanism. Their values appear in HTML sent to the browser and must never contain secrets.

### 3.3. Choosing One Unified Attribute

Playwright defaults to `data-testid`, though another attribute can be configured. Cypress projects commonly use `data-cy`. The key is choosing one consistent convention and configuring it explicitly in the framework, avoiding different conventions on different pages without reason.

## 4. Fragile Selectors to Avoid

A selector may work today while depending on non-contractual details. Common failure-prone patterns:

| Fragile Selector | Why It Breaks Easily | Better Alternative |
|---|---|---|
| `div:nth-child(4)` | Adding or reordering elements shifts positions | Role/name or test ID |
| `body > div > main > section > div > button` | Adding any DOM wrapper breaks the selector | Semantic locator or scoping from a stable region |
| `.css-1a2b3c` | Class hashes may regenerate per build | `data-testid` or stable attribute |
| `.mt-4.bg-blue-500` | Style classes may change during redesigns | Role/name or test ID |
| `//html/body/div[2]/div[1]/button[3]` | Absolute XPath depends on the entire DOM tree | Meaningful relative XPath or another locator |
| `button[3]` | Depends on list position | Find by name or scope within container |
| `button:nth-of-type(2)` | Adding another button of the same type shifts indices | Identify button by purpose |
| `//button[contains(@class,'active')]` | State classes may be unstable or duplicated | Check appropriate role, name, and state |

### 4.1. Auto-Generated CSS Classes

CSS modules, CSS-in-JS, or build tools may generate hashed classes. These hashes can change across builds, import order changes, or style edits. Tailwind utility classes are often more stable than hashes in some projects, yet they still describe styling and can change when designs change.

If a class is not a contract the team commits to maintaining, do not use it as a functional locator. Classes are better suited for targeted visual or style checks with clear intent.

### 4.2. Absolute XPath and Long DOM Paths

An XPath like `/html/body/div[1]/main/div[2]/button[1]` depends on many DOM levels and element ordering. Adding layout wrappers, banners, or new components can invalidate the path.

If XPath must be used, prefer short expressions based on meaningful attributes or semantic relationships. Even so, role, label, and test ID are usually more readable than XPath in UI tests.

### 4.3. Coordinate-Based Selectors

Clicking at `x=420, y=280` can fail when windows resize, fonts load at different timings, or banners appear. Coordinates may suit canvas testing, maps, or visual interactions lacking DOM semantics; they should not be the default choice for standard HTML buttons and fields.

## 5. Scoping Searches to Select the Right Element

Many pages have multiple buttons with the same name—for example, every order row has a "Cancel" button. A role/name locator may match multiple elements. Instead of picking the second button, identify the container of the target record and locate the button inside it.

Playwright example:

~~~javascript
const orderRow = page
  .getByRole("row")
  .filter({ hasText: "ORD-1042" });

await orderRow
  .getByRole("button", { name: "Cancel" })
  .click();
~~~

If the list uses cards instead of a table:

~~~javascript
const orderCard = page
  .getByTestId("order-card")
  .filter({ hasText: "ORD-1042" });

await orderCard
  .getByRole("button", { name: "Cancel" })
  .click();
~~~

The container is identified by business data; the button inside is identified by semantics. This is far more resilient than finding the third button on the entire page.

### 5.1. Verifying Uniqueness

A locator used for interaction must pinpoint the right element. In Playwright, actions such as `click` generally require the locator to match exactly one element and raise an error if multiple matches exist. Count can be checked during investigation:

~~~javascript
const saveButton = page.getByRole("button", { name: "Save" });
await expect(saveButton).toHaveCount(1);
await saveButton.click();
~~~

If multiple elements share the same name, scope the search or make names clearer. Avoid using `first()`, `last()`, or `nth()` merely to bypass ambiguous locator errors. Only use indices when position truly belongs to the contract, such as verifying tab order.

### 5.2. Using Meaningful Containers

A container should represent a business region or a component with a clear role:

- Delete confirmation dialog.
- Product card.
- Order row.
- Shipping address form.
- Account menu.

Avoid scoping through a pure layout wrapper chain like `div > div > div`. If a container lacks semantics or a stable attribute, add a test ID to the responsible component.

## 6. Dynamic Data, Lists, and Arbitrary Layouts

Content and layout can vary across runs. For example, product lists sorted by relevance, injected ads, paginated cards, or cards reflowing by screen size.

Tests must distinguish:

- Is ordering a business rule?
- Can components appear or disappear depending on data?
- Does the locator identify the record by a stable key?
- Is the test assuming an element is always at a fixed position?

If a list does not guarantee order, locate items by ID or business content. If ordering is a feature, assertions must check the exact prescribed order.

### 6.1. Do Not Use Indices to Select Business Records

Weak example:

~~~javascript
await page.getByTestId("order-row").nth(2).click();
~~~

Better example:

~~~javascript
const targetOrder = page
  .getByTestId("order-row")
  .filter({ hasText: "ORD-1042" });

await targetOrder.click();
~~~

The example above assumes the row container is clickable. If the action resides on a button inside the row, locate the button inside the container.

### 6.2. Random Content and Timestamps

Do not match a notification containing a timestamp or random code using a fixed string if the test is not verifying that exact value. Extract the value, validate its format, or verify state via a clear criterion.

If a test requires a specific record, create data with a unique test-controlled code. Do not rely on the "latest record" in a shared environment if the query or UI has no deterministic ordering.

### 6.3. Responsive Layouts

An element may appear in a desktop menu or a mobile menu depending on viewport. Avoid picking by position or selectors tied to a specific DOM branch when the product has two valid presentations.

Set an explicit viewport for the test and choose locators based on the semantics of the visible state. If both versions exist in the DOM with one hidden, locators must verify visibility and target the active region.

### 6.4. Virtualized Lists

Virtualized lists render only a subset of items into the DOM. An off-screen item may not yet exist in the DOM even though it exists in the data. Do not increase timeouts indefinitely waiting for an unrendered node.

Scroll the container or use the UI's search/pagination controls to bring the target record into the rendered viewport, then locate it by record ID or test ID. Tests should mirror actions a user can perform.

## 7. Waiting for UI State Instead of Fixed Durations

Even a stable selector can fail if a test interacts before the element is ready. UIs can render asynchronously, load data, transition states, or run animations.

Do not use fixed sleeps as the primary synchronization mechanism:

~~~javascript
await page.waitForTimeout(3000);
await page.getByRole("button", { name: "Save" }).click();
~~~

Fast machines wait unnecessarily; slow machines may still not be ready after three seconds. Instead, wait for a specific state:

~~~javascript
const saveButton = page.getByRole("button", { name: "Save" });
await expect(saveButton).toBeVisible();
await expect(saveButton).toBeEnabled();
await saveButton.click();

await expect(
  page.getByRole("status")
).toHaveText("Changes saved");
~~~

Playwright automatically waits for certain usability conditions before actions, and its assertions have built-in retry logic. Still, tests should wait for meaningful business states such as a dialog closing, a message appearing, or data updating.

### 7.1. Waiting for the Right Condition

Depending on the goal, you can wait for:

- Element visible.
- Element enabled.
- Dialog appearing or disappearing.
- Loading indicator disappearing.
- Status content updating.
- URL transitioning to the target page.
- A specific response completing if that response is a precondition for the behavior.

Do not mechanically wait for `networkidle` on pages with polling, analytics, or long-lived connections. Wait for conditions directly tied to the action under test.

### 7.2. Selenium Explicit Wait

In Selenium, use `WebDriverWait` and expected conditions instead of `Thread.sleep`:

~~~java
By saveButton = By.cssSelector("[data-testid='save-profile']");

WebElement button = new WebDriverWait(driver, Duration.ofSeconds(10))
    .until(ExpectedConditions.elementToBeClickable(saveButton));

button.click();
~~~

Wait limits should reflect SLAs and environment characteristics. On timeout, save screenshots, DOM snapshots, or logs needed for investigation. Do not raise timeouts indefinitely to mask a wrong selector or an unreachable UI state.

### 7.3. Cypress Retries

Cypress automatically retries queries and assertions in a command chain until the condition passes or times out. Example:

~~~javascript
cy.get('[data-cy="save-profile"]')
  .should("be.visible")
  .and("be.enabled")
  .click();

cy.get('[role="status"]')
  .should("contain.text", "Changes saved");
~~~

Avoid inserting `cy.wait(3000)` when you can wait on UI state or a meaningful response. If waiting on a network request is necessary, alias the specific request and verify both the response and subsequent UI state.

## 8. Selector Examples in Popular Frameworks

### 8.1. Playwright

Playwright supports locators by role, label, placeholder, text, test ID, CSS, and XPath. Semantic locators should be prioritized:

~~~javascript
await page.getByLabel("Email address").fill("qa@example.test");
await page.getByRole("button", { name: "Continue" }).click();
await expect(page.getByRole("heading", { name: "Review order" }))
  .toBeVisible();
~~~

When a test ID is needed:

~~~javascript
await page.getByTestId("checkout-submit").click();
~~~

If the project uses the `data-cy` attribute:

~~~javascript
// playwright.config.js
export default defineConfig({
  use: {
    testIdAttribute: "data-cy"
  }
});
~~~

The configuration option should be set in the project's Playwright config. Once `testIdAttribute` is changed, `getByTestId` queries by the configured attribute.

### 8.2. Selenium WebDriver

Selenium commonly uses `By.id`, `By.name`, `By.cssSelector`, `By.xpath`, or equivalent locators:

~~~java
By email = By.id("email");
By save = By.cssSelector("[data-testid='save-profile']");

driver.findElement(email).sendKeys("qa@example.test");

new WebDriverWait(driver, Duration.ofSeconds(10))
    .until(ExpectedConditions.elementToBeClickable(save))
    .click();
~~~

If using XPath, base it on stable attributes or meaningful text:

~~~java
By save = By.xpath("//button[@data-testid='save-profile']");
~~~

Avoid absolute XPaths based on indices. Selenium does not provide a `getByRole` API like Playwright in core WebDriver; if accessibility semantics need verification, use dedicated accessibility libraries or tools.

### 8.3. Cypress

Cypress can use `data-cy` or integrate Cypress Testing Library to query by role and label:

~~~javascript
cy.get('[data-cy="save-profile"]').click();
~~~

With Cypress Testing Library:

~~~javascript
cy.findByRole("button", { name: "Save profile" }).click();
cy.findByLabelText("Email address").type("qa@example.test");
~~~

If the project uses Testing Library, semantic locators keep tests close to how users interact. Otherwise, `data-cy` provides a clear and maintainable hook.

## 9. Organizing Locators with Page Objects and Component Objects

When multiple tests share a page or component, group related locators and behaviors into a class or module with clear responsibility. This lets locators be updated in one place when the UI changes.

Playwright Page Object example:

~~~javascript
export class ProfilePage {
  constructor(page) {
    this.page = page;
    this.emailInput = page.getByLabel("Email address");
    this.saveButton = page.getByRole("button", { name: "Save profile" });
    this.statusMessage = page.getByRole("status");
  }

  async updateEmail(email) {
    await this.emailInput.fill(email);
    await this.saveButton.click();
  }
}
~~~

The test focuses on the scenario:

~~~javascript
const profile = new ProfilePage(page);
await profile.updateEmail("qa@example.test");
await expect(profile.statusMessage).toHaveText("Profile updated");
~~~

### 9.1. Page Objects Should Not Obscure Intent

Page Objects are useful when they express user behaviors like `updateEmail`, `submitOrder`, or `openSettings`. Avoid building wrapper classes that merely forward every locator or generic helpers that obscure which element the test is interacting with.

Shared locators should live near the component that owns them. If a Cancel button belongs to each `OrderRow`, an `OrderRow` component object can expose the cancel behavior rather than giving the page an ambiguous global locator.

### 9.2. Avoiding Scattered Duplicate Selectors

When a locator is duplicated across many tests, UI changes can require edits in many places and risk omissions. Centralizing stable locators in Page Objects or component objects improves control. However, avoid premature abstraction for a locator used only once with no shared behavior.

## 10. Accessibility and Locator Resilience

Role and accessible name locators encourage UIs to have proper semantics. For example, an element styled like a button that is just a `div` with a click handler may not be recognized as a button and may not support keyboard interaction properly.

A test using:

~~~javascript
page.getByRole("button", { name: "Submit order" })
~~~

can detect when a button loses its role or accessible name. This is an added benefit of semantic locators.

However, not every test must use roles. A technical component without corresponding semantics may require a test ID. Avoid adding fake roles solely so tests can find elements; semantics must reflect actual functionality.

### 10.1. Accessible Names Can Vary by Locale

If tests run across multiple languages, accessible names may be localized. There are two approaches:

- Fix the test locale when the goal is verifying a specific flow.
- Run tests per locale when the goal is verifying localization.

Test IDs help locate the right component independently of language, though tests still need to verify translated content where required.

### 10.2. Do Not Use Test IDs to Mask Accessibility Defects

If a button lacks an accessible name, adding `data-testid` lets the test click it but does not fix the issue for assistive-technology users. Maintain separate tests or accessibility checks to ensure UI semantics are correct.

## 11. Complex Components: Iframes, Shadow DOM, and Menus

Some components do not live in the standard DOM tree or appear only after interaction.

### 11.1. Iframes

Content inside an iframe has its own document. Locators on the parent page do not automatically match elements inside the frame. In Playwright, use `frameLocator`:

~~~javascript
const paymentFrame = page.frameLocator('iframe[title="Secure payment"]');
await paymentFrame.getByLabel("Card number").fill("4111111111111111");
~~~

In Selenium, switch context with `switchTo().frame(...)` before finding elements. Afterward, return to `defaultContent` when needed.

Iframes should have a title or stable identifier. Avoid selecting iframes by index when a page contains multiple frames.

### 11.2. Shadow DOM

Web components may use shadow roots. Standard Playwright locators pierce open shadow DOM in many cases; XPath does not pierce shadow roots. Closed shadow roots have different access restrictions and must be tested via public APIs or the external UI.

In Selenium, `shadowRoot` can be accessed via the appropriate WebDriver API to find elements inside. Avoid depending on component internals when verification is possible via role, label, or public interaction APIs.

### 11.3. Menus and Popovers

Menus are often rendered only after opening. The sequence should be:

1. Locate the menu trigger button by role/name.
2. Click the button.
3. Wait for the menu or menuitem to appear.
4. Locate the item by name inside the menu.
5. Perform the action and verify the menu closes or state updates.

Do not locate menuitems with positional selectors when menu items vary by permissions or configuration.

## 12. Diagnosing When a Locator Fails to Find an Element

When a selector fails, do not rush to add sleeps or raise timeouts. Identify the cause:

1. **Locator is no longer valid:** The name, label, or test ID changed.
2. **Element has not rendered yet:** Data or component is still loading.
3. **Element is not visible:** Currently on another tab, menu not open, or wrong viewport.
4. **Multiple duplicate matches:** Locator lacks scope.
5. **Element is inside an iframe/shadow DOM:** Test is querying the wrong context.
6. **Data does not exist:** Fixture or data-creation API failed.
7. **Element was replaced:** Framework re-rendered the node after the test held an old `WebElement`.
8. **Parallel test interference:** Shared data or state was modified by another test.

Collect:

- Screenshot at the time of failure.
- DOM snapshot or relevant HTML.
- URL, viewport, and locale.
- Locator used and match count.
- Related console logs and network requests.
- Fixture data and backend state.
- Trace or video if supported by the framework.

If a locator matches multiple elements, scope by a business container. If it matches none, inspect the DOM and data before editing the selector.

## 13. Workflow for Designing and Reviewing Selectors

Use the following workflow for each new test:

1. Identify the user behavior to verify.
2. Identify the target element and its semantics.
3. Choose role/name, label, or text if suitable.
4. If a technical identifier is needed, propose a stably named test ID.
5. Identify a container to scope repeated elements.
6. Verify the locator matches exactly one element.
7. Wait for visibility and interactivity using explicit conditions.
8. Perform the action and verify the business outcome.
9. Run the test under controlled viewports and data.
10. Review whether the selector unnecessarily depends on style classes, indices, or DOM structure.

Decision flowchart:

~~~mermaid
flowchart TD
    A["Identify element to interact with"] --> B{"Suitable role and accessible name?"}
    B -->|Yes| C["Use role/name locator"]
    B -->|No| D{"Stable label or text?"}
    D -->|Yes| E["Use label/text locator"]
    D -->|No| F{"Stable test ID?"}
    F -->|Yes| G["Use test ID"]
    F -->|No| H["Add intentional test attribute"]
    C --> I{"Locator unique within scope?"}
    E --> I
    G --> I
    H --> I
    I -->|No| J["Scope within meaningful container"]
    J --> I
    I -->|Yes| K["Wait for proper state and interact"]
~~~

## 14. Common Mistakes

- **Selecting elements with `nth-child` or `nth()`:** Ties tests to incidental order rather than element identity.
- **Using auto-generated CSS classes:** Builds or style refactors break locators.
- **Using absolute XPath:** Adding wrappers or DOM edits breaks tests.
- **Using overly generic text:** Multiple elements share the name, making locators ambiguous.
- **Using placeholders instead of labels:** Placeholders can vanish and do not replace accessible labels.
- **Adding test IDs to every node:** Creates unnecessary technical contracts.
- **Using test IDs to bypass accessibility errors:** Tests work while the UI still lacks semantics.
- **Scoping by layout wrappers:** Layout changes invalidate paths.
- **Clicking by coordinates:** Depends on viewport, fonts, animations, and banner positions.
- **Using fixed sleeps:** Slows down tests and still fails to guarantee readiness.
- **Picking the first element to silence duplicate locators:** Hides ambiguity instead of resolving it.
- **Sorting or filtering results in tests to mask product discrepancies:** Loses defect detection when order or content is contractual.
- **Sharing data across tests:** Other tests can modify or delete target elements.
- **Holding old `WebElement` instances across DOM rerenders:** Elements go stale even when selectors remain valid.

## Resilient Selector Management Checklist

- [ ] Locators reflect test behavior or intent.
- [ ] Role and accessible name are prioritized for appropriate interactive elements.
- [ ] Form controls have properly associated labels.
- [ ] Text locators are used only when text content itself is the target.
- [ ] Test IDs follow naming conventions and do not depend on position/style.
- [ ] Auto-generated CSS classes are not used as functional locators.
- [ ] Absolute XPaths or long nested DOM chains are avoided.
- [ ] Indices are avoided unless ordering is a contract under test.
- [ ] Locators are scoped inside business containers when elements repeat.
- [ ] Locators match the exact target element to interact with.
- [ ] Viewport, locale, and test data are controlled.
- [ ] Dynamic and virtualized lists are located by business keys.
- [ ] Pagination or sorting is verified against actual contracts.
- [ ] Tests wait for specific UI states instead of fixed sleeps.
- [ ] Iframes and shadow DOM are handled in the proper context.
- [ ] Screenshots, DOM snapshots, and traces are saved when investigation is needed.
- [ ] Page Objects/component objects centralize shared locators without hiding intent.
- [ ] Test IDs do not replace accessibility checks.

## Conclusion

Resilient selectors rely on semantics, labels, and intentional identifiers rather than incidental positions or DOM structure. Prioritize role/accessible name, labels, and appropriate text; use stable test IDs when technical hooks are needed; scope inside meaningful containers to distinguish repeated elements. Combining unique locators, controlled data, and specific state waits reduces flaky tests when CSS, display order, or layout changes, while preserving the ability to detect changes that genuinely affect users.
