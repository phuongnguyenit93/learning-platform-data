# Accessibility and User Action Feedback

In the **MODEL_VIEW_CONTROLLER (MVC)** architecture, the View is responsible for presenting data and providing interaction points so users can work with the application. A good View helps diverse groups of users understand content, operate via suitable input methods, and perceive the outcome of every action. Consequently, accessibility (often abbreviated as a11y) and action feedback are two essential pillars of View design.

A form may work with a mouse yet fail with a keyboard. An error message may appear in red yet remain invisible to screen reader users. A button may switch into a loading state without indicating whether work is still underway. Cases like these show that a UI must not just display data accurately—it must communicate meaning, state, and outcomes in ways all users can perceive.

In an MVC web application, the View is usually rendered from data provided by the Controller. When a user submits a form, the Controller and business layer process the request and return a View, redirect, or another response. The View must present initial data, validation errors, success outcomes, and interactive states arising throughout that flow. This lesson focuses on designing those presentations to be accessible, clear, and consistent.

## 1. Accessibility Is a Requirement Across the Entire Interaction Flow

Accessibility is more than adding ARIA attributes to HTML. It begins with document structure, HTML element choice, navigation order, label wording, contrast, and how changes are announced. An accessible UI enables users to:

- Understand content and relationships among sections without relying exclusively on color, images, or visual placement.
- Navigate and perform actions using a keyboard or assistive devices.
- Understand the purpose of buttons, links, inputs, and controls.
- Recognize required fields, errors, in-progress work, and operation results.
- Zoom in, adjust display settings, or use assistive technologies without losing essential information.

Accessibility benefits many situations: visually impaired users relying on screen readers, users unable to use a mouse, users with motor or cognitive impairments, small-screen users, or users in bright glare or on slow connections. Clear design and intelligible feedback reduce confusion for everyone.

You can use **WCAG (Web Content Accessibility Guidelines)** as a reference framework. WCAG organizes requirements around four principles commonly abbreviated as POUR:

| Principle | Meaning in the View | Example |
|---|---|---|
| Perceivable | Information must be presented in ways users can perceive | Alternative text for meaningful images, sufficient contrast |
| Operable | Interactive components must be usable | Keyboard navigation, no keyboard traps |
| Understandable | Content and behavior must be predictable | Clear labels, errors explaining how to fix |
| Robust | Content works across browsers and assistive technologies | Semantic HTML, proper ARIA roles |

When targeting compliance, identify the specific WCAG version and conformance level required by the product or contract. The guidelines in this lesson aid design and testing, though they do not by themselves certify compliance for a page.

## 2. Use Semantic HTML Before Adding ARIA

Semantic HTML describes content roles through appropriate elements. Browsers and assistive technologies rely on that structure to provide consistent navigation and cues.

A typical page should define major landmarks:

```html
<body>
  <header>
    <a href="/" aria-label="Home">Application Name</a>
    <nav aria-label="Primary navigation">
      <a href="/orders">Orders</a>
      <a href="/account">Account</a>
    </nav>
  </header>

  <main id="main-content">
    <h1>Order Details</h1>
    <!-- Main page content -->
  </main>

  <footer>
    <p>Support information</p>
  </footer>
</body>
```

Elements like `header`, `nav`, `main`, `footer`, `section`, `article`, `form`, `button`, and headings describe page structure. If multiple navigation regions exist, label each `nav` distinctly so users can tell them apart. A page should have a clear primary heading; subsequent heading levels reflect content hierarchy rather than font size alone.

Choose elements by behavior:

- Use `<a href="...">` to navigate to an address or resource.
- Use `<button type="button">` or `<button type="submit">` to perform an action.
- Use `<label>` linked to an input field.
- Use `<fieldset>` and `<legend>` to group related controls, such as radio options.
- Use `<ul>` or `<ol>` lists when content is genuinely a collection of items.
- Use `<table>` for tabular row/column data with proper row/column headers.

Avoid using a `<div>` or `<span>` with a click handler in place of a button or link just for styling convenience. Native interactive elements already support keyboard handling, focus, roles, and familiar behavior. When using the right semantic element, extra ARIA is rarely needed to recreate built-in roles.

**ARIA adds semantics when HTML falls short; ARIA does not automatically add behavior.** Adding `role="button"` to a non-interactive element still leaves the developer responsible for focusability, Enter/Space key handling, disabled state, and related behavior. Prefer native HTML to reduce bugs.

## 3. Labels, Instructions, and Accessible Names

Every control needs an accessible name describing its purpose. Screen reader users frequently navigate via lists of buttons, links, or form inputs; repeated labels like “Click here” or “Read more” lack context.

### Labeling Form Inputs

```html
<div class="form-field">
  <label for="email">Email address</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required
    aria-describedby="email-help">
  <p id="email-help">Use an email you can access to receive notifications.</p>
</div>
```

A label's `for` attribute must match the field's `id`. Placeholders do not replace labels: placeholder text disappears when typing, often has low contrast, and is not consistently announced as a label by assistive tools. Supplemental instructions can be linked via `aria-describedby`.

For option groups, use `fieldset` and `legend`:

```html
<fieldset>
  <legend>Receipt delivery method</legend>

  <label>
    <input type="radio" name="receipt" value="email">
    By email
  </label>

  <label>
    <input type="radio" name="receipt" value="paper">
    Paper copy
  </label>
</fieldset>
```

For icon-only buttons, supply a meaningful accessible name. If a button contains visible text, that text should generally serve as its primary name. Avoid setting an `aria-label` that differs from visible text, as voice-control users may struggle to activate the button by its visible label.

### Labels Are Not Just Decoration

A field labeled “Code” might mean order code, customer code, or verification code. Be specific. Indicate required fields via text or symbols with an explanation—not color alone. State length or format constraints upfront before submission so users can prepare valid input.

## 4. Keyboard Support and Focus Management

All functionality operable via mouse must have equivalent keyboard operability, barring specific exceptions permitted by standards. Users commonly use `Tab` and `Shift+Tab` to move across controls, `Enter` to activate links or submit forms, and `Space` to activate buttons or toggle controls depending on element type.

Core principles:

- Every interactive element must be keyboard focusable in a logical order.
- Focus order should follow natural reading order and workflow.
- Focus must always remain visible; never remove outlines without providing a sufficiently distinct visual alternative.
- Never create a keyboard trap preventing users from leaving a region.
- Avoid positive `tabindex` values to force focus order; fix DOM order instead and use `tabindex="0"` or `-1` only for specific reasons.
- Disabled elements must have consistent state and behavior; if users need to know why a control is disabled, explain it in text near the control.

Example focus indicator:

```css
:focus-visible {
  outline: 3px solid #155eef;
  outline-offset: 3px;
}

button:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}
```

Never disable outlines globally with `outline: none` without a replacement indicator. Check contrast of focus rings against both backgrounds and adjacent elements; do not rely on overly subtle color shifts.

### Focus After Navigation and Content Updates

When navigating to a new page via full page load, browsers typically reset focus to the top of the document. A clear main heading helps users recognize the new page. In apps updating content with JavaScript without reloading, manage focus intentionally so users know where new content appeared.

For example, after opening a dialog:

1. Move focus to an appropriate element inside the dialog.
2. Keep focus within the dialog while open if it is a modal dialog.
3. Allow closing via keyboard, typically the Escape key if aligned with product behavior.
4. When closed, return focus to the control that opened the dialog.

After form submission returns errors, you can move focus to the error summary heading or the first invalid field, depending on page layout. After an async background action, do not abruptly steal focus if the user is working elsewhere; use a status region to announce results where appropriate.

## 5. Color, Contrast, and Non-Text Content

Color can help categorize state, but must never be the sole means of conveying information. For example, instead of only outlining an invalid field in red, display “Invalid email” and link that error to the input. Instead of using green alone for success, add a label like “Saved”.

For normal text, WCAG 2.2 Level AA requires a minimum contrast ratio of 4.5:1; large text has a 3:1 threshold. UI components and graphical indicators needed to recognize states or controls also carry contrast requirements. Verify contrast across backgrounds, hover, focus, disabled states, and themes.

Images require appropriate alternative text:

- Informative images need `alt` describing their meaning in context.
- Decorative images should use `alt=""` so assistive technologies skip them.
- Functional images, such as an icon submit button, need an accessible name describing the action.
- Complex charts need summaries and equivalent data, such as a data table.

Do not place essential information solely inside CSS backgrounds or undescribed images. Text must scale when zoomed and not clip or overlap when letter spacing, line height, or viewport size changes.

## 6. Action Feedback: What Do Users Need to Know?

After a user performs an action, the UI needs to answer three questions:

1. **Did the system receive the action?** Users need confirmation that a click or submit registered.
2. **What is the current state of the operation?** If processing takes time, indicate loading, saving, or waiting.
3. **What is the outcome and what comes next?** Notices should confirm success, explain errors, or guide next steps.

A common set of states in the View:

| State | Meaning | Appropriate feedback |
|---|---|---|
| Idle/Ready | Ready for interaction | Clear controls and instructions |
| Submitting | Request is being sent | Show processing state, prevent unintended duplicate submits |
| Loading | Loading data | Progress indicator or loading region |
| Success | Operation completed | Confirm outcome and update related data |
| Validation error | Input is invalid | Identify invalid fields and how to fix |
| Business error | Action disallowed by business rules | Explain why and offer valid next actions |
| Network/server error | Could not complete due to system error | Clear message, guide retry or support contact |
| Empty | No data to display | Explain empty state and suggest appropriate action |

Not every action needs a spinner. A very fast operation may just need confirmation upon completion. Long operations should give progress cues without noisy rapid updates. Messages should be concise, specific, and placed near related content when that preserves context.

## 7. Announcing Status Changes to Assistive Technologies

When content changes without moving focus, screen reader users may miss new notices. ARIA live regions announce updates appropriately.

### Success and Non-Urgent Information

```html
<p id="save-status" role="status" aria-live="polite" aria-atomic="true">
  Changes saved.
</p>
```

`role="status"` fits non-urgent status messages; updates are normally announced when assistive technologies reach a convenient pause. The live region should already exist in the DOM before text changes so screen readers detect updates. Avoid removing and recreating the live region simultaneously with setting text, which causes some assistive tools to miss announcements.

### Critical Errors Needing Immediate Attention

```html
<div role="alert">
  Unable to save changes. Please try again.
</div>
```

`role="alert"` represents a high-priority announcement typically spoken immediately. Do not use it for routine info or every minor field error on a form, as it interrupts users. For forms with multiple errors, an error summary with a heading and linked list is usually much more helpful than firing consecutive alerts.

Use `aria-live="polite"` and `aria-live="assertive"` intentionally. Placing multiple assertive regions on one page causes noise. Do not wrap entire pages or large lists in live regions whenever a single item updates.

### Loading State

```html
<section aria-busy="true" aria-describedby="orders-loading">
  <p id="orders-loading" role="status">Loading order list…</p>
  <div id="orders-content">
    <!-- Content will update once loaded -->
  </div>
</section>
```

`aria-busy="true"` notifies assistive technologies that a region is updating. Upon completion, switch it to `false` and update the content area. Set it only during real loading states; never leave it stuck on `true` if a request errors out.

## 8. Form Design and Error Presentation

Forms are one of the clearest intersections between the View and the MVC request flow. The View provides input fields and guidance; the Controller receives requests; validation and business layers check data; then the View presents results.

### Example Form with Labels and Linked Errors

```html
<form action="/account/profile" method="post">
  <div class="form-field">
    <label for="display-name">Display name</label>
    <input
      id="display-name"
      name="displayName"
      type="text"
      autocomplete="nickname"
      required
      aria-describedby="display-name-error">
    <p id="display-name-error" class="field-error">
      Please enter a display name.
    </p>
  </div>

  <button type="submit">Save profile</button>
</form>
```

This snippet illustrates markup when a field has an error; in actual templates, render `aria-invalid="true"` and the error element only when a corresponding error exists. Avoid unconditionally linking an empty error element if doing so creates confusing screen reader announcements.

### Error Summary at the Top of the Form

When multiple errors exist, an error summary helps users see the error count and jump straight to fields needing fixes:

```html
<div class="error-summary" role="alert" tabindex="-1" id="error-summary">
  <h2>Unable to save form</h2>
  <p>Please check the following 2 fields:</p>
  <ul>
    <li><a href="#display-name">Display name: this field is required.</a></li>
    <li><a href="#email">Email: email address format is invalid.</a></li>
  </ul>
</div>
```

Links in the summary move focus straight to each field via fragment IDs. If you need to focus the summary immediately after the server returns an error page, a small JavaScript snippet can focus the element with `tabindex="-1"`; run it only in an error context and avoid unexpected focus hijacking. In some flows, focusing the first invalid field fits better. Test with keyboards and screen readers.

On an invalid field, you can use:

```html
<label for="email">Email address</label>
<input
  id="email"
  name="email"
  type="email"
  value="example"
  aria-invalid="true"
  aria-describedby="email-help email-error">
<p id="email-help">Example: name@example.com</p>
<p id="email-error" class="field-error">
  Please enter a valid email address.
</p>
```

`aria-invalid="true"` indicates the current value is invalid. `aria-describedby` links both guidance and error text so users receive full context. Do not rely on a red border alone.

### Distinguishing Input Errors from Business Errors

Format issues, required fields, and length limits usually attach to specific fields. Business errors may apply to the whole action, e.g., “Paid orders cannot be cancelled”. Present business errors prominently, explain why, and suggest valid alternatives if available.

Never put stack traces, SQL queries, internal class names, tokens, or sensitive data into user messages. Server-side technical logs can record operational details under data-protection policies; the View should receive only safe, helpful notices.

Preserve valid input values when returning an error form so users do not have to re-enter everything. However, never reflect untrusted input into HTML without context-appropriate escaping. For sensitive fields like passwords or verification codes, do not echo values back in error responses.

## 9. Feedback for Asynchronous Actions

When using fetch/AJAX for partial updates, the View must manage interactive browser state and sync with server outcomes. The example below illustrates a save button:

```html
<button id="save-button" type="button">Save changes</button>
<p id="save-status" role="status" aria-live="polite"></p>

<script>
  const button = document.querySelector("#save-button");
  const status = document.querySelector("#save-status");

  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = "Saving…";
    status.textContent = "Saving changes.";

    try {
      const response = await fetch("/account/profile", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ displayName: "An" })
      });

      if (!response.ok) {
        throw new Error("save_failed");
      }

      status.textContent = "Changes saved.";
    } catch (error) {
      status.textContent = "Unable to save changes. Please try again.";
    } finally {
      button.disabled = false;
      button.textContent = "Save changes";
    }
  });
</script>
```

This illustrates the feedback mechanism, not production-ready code. Real applications must send actual form data, handle authentication, include CSRF protection if using session cookies, inspect the response body, and show field validation errors. Avoid hardcoding sample user payloads into requests.

Notes when designing async interactions:

- Update status immediately when a request begins so users know the action registered.
- Guard against duplicate submissions on non-idempotent actions; disable controls only for an appropriate span and always restore them in both success and failure branches.
- Avoid changing a button's label for too long or losing its accessible name. You can keep the button text unchanged and announce progress in a separate status region.
- Once an action finishes and updates content, announce results via a suitable live region.
- On failure, keep user-entered data and offer retry or correction paths.
- When updating a large region, consider `aria-busy` and populate live regions only with essential info.

With traditional POST forms and server rendering, many states are expressed via HTML responses, redirects, and flash messages. JavaScript is not needed for every interaction. Progressive enhancement ensures core functionality works even if JavaScript fails or is disabled.

## 10. Empty, Disabled, and Unavailable States

An empty state should never be an unexplained void. If a user has no orders yet, the View can explain “You have no orders yet” and offer a next step like “Create order”. If filters yield nothing, tell users no matches were found and offer a way to clear filters.

For disabled controls, explain why when it is not obvious:

```html
<p id="cancel-help">
  Paid orders cannot be cancelled from this screen.
</p>
<button type="button" disabled aria-describedby="cancel-help">
  Cancel order
</button>
```

`disabled` removes a control from standard keyboard focus order. If users need to focus the control to understand why it is unavailable, consider `aria-disabled="true"` on an element that stays focusable, provided the app suppresses activation and handles keyboard input properly. Use this only for clear UX reasons; never swap `disabled` for `aria-disabled` and forget to block the action.

Do not silently vanish controls without explanation if users need to understand why an action is unavailable. Conversely, avoid cluttering the UI with too many disabled buttons; render only relevant actions and explain restrictions where appropriate.

## 11. Security and Content Safety in the View

The View frequently displays data from users, databases, or external systems. Handle that data safely for each output context:

- Escape data placed into HTML content so unwanted scripts or markup cannot run.
- Never concatenate user input into HTML attributes, URLs, JavaScript, or CSS without context-aware encoding/validation.
- Use template engines with default escaping and avoid raw HTML rendering APIs unless sanitized by a trusted filter.
- Never place secrets, access tokens, internal details, or unnecessary personal data in HTML, `data-*` attributes, comments, or error messages.
- Use CSRF protection for state-changing requests under cookie/session authentication; tokens must be sent and verified on the server per framework mechanisms.
- Use appropriate HTTP methods and enforce authorization on the server. Hiding buttons or skipping links does not protect endpoints.

Accessibility and security intersect. For example, error messages must not leak internal data; accessible names must not reveal private details; user-provided content must be both safely escaped and presented with enough context.

## 12. Applying This in Server-Rendered MVC Applications

In server-rendered applications, the Controller normally takes results from an application service and puts data into a View Model or framework Model. The View template uses those fields to generate HTML.

Example ViewModel:

```java
record ProfileFormView(
        String displayName,
        String email,
        List<String> fieldErrors,
        String pageMessage,
        boolean canEdit
) {}
```

The Controller prepares enough data for the View to render initial or error states. When validation fails, the response re-renders the form with valid fields preserved and mapped errors. When an operation succeeds, Post/Redirect/Get prevents duplicate submissions on refresh; flash messages provide brief feedback for the next request.

Example flow:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as Controller
    participant Service as Application Service
    participant View as View Template

    User->>Browser: Submit form
    Browser->>Controller: POST /profile
    Controller->>Controller: Bind and validate
    alt Input errors exist
        Controller->>View: ViewModel + field errors
        View-->>Browser: Re-render form with linked errors
    else Valid
        Controller->>Service: Update profile
        Service-->>Controller: Result
        Controller-->>Browser: Redirect + flash message
        Browser->>Controller: GET /profile
        Controller->>View: Updated ViewModel + notice
        View-->>Browser: Updated page
    end
```

When re-rendering a form, the Controller should translate validation or business errors into presentable info rather than passing internal exceptions straight into the View. The View handles rendering labels, guidance, error states, and notices. It never decides on its own whether a request is valid or a business change was committed.

## 13. Testing Accessibility and Action Feedback

Automated checks catch many structural bugs, but cannot replace keyboard testing and checking with assistive technologies. Combine multiple testing layers:

| Testing level | Focus | Example |
|---|---|---|
| HTML/template checks | Semantic structure, labels, headings, alt text | Every input has an accessible name; page has `main` and proper headings |
| Accessibility automation | Common WCAG issues | Missing labels, invalid roles, contrast flagged by tooling |
| Keyboard testing | Focus order and operability | Forms can be submitted, dialogs opened/closed, and focus escapes regions |
| Screen reader testing | Name, role, state, and announcements | Field errors and save notices are announced properly |
| Visual testing | Contrast, zoom, reflow, focus indicators | Content does not clip at 200% zoom or narrow viewports |
| MVC/controller tests | Mapping errors and outcomes to ViewModel | Validation errors attach to fields; success includes a notice |
| End-to-end tests | Full user journey | Submit invalid form, fix input, save successfully, and observe feedback |

A practical manual checklist:

1. Navigate the entire page using only a keyboard; verify focus order and focus indicators.
2. Test `Tab`, `Shift+Tab`, `Enter`, `Space`, and `Escape` on matching elements.
3. Disable CSS or inspect document outline to confirm content remains logical and ordered.
4. Zoom the page and confirm no content is lost or forces awkward horizontal scrolling.
5. Check contrast on text, buttons, focus rings, errors, and disabled states.
6. Test with a screen reader across headings, navigation landmarks, labels, errors, and status updates.
7. Submit forms with missing/invalid data, business errors, and simulated network errors; verify each response.
8. Verify loading states always terminate whether requests succeed or fail.

Automated tools like axe or Lighthouse help scan pages, yet high scores do not mean every flow is accessible. A page with valid ARIA attributes can still suffer confusing focus order or overly verbose notices. Testing with real users and assistive tools supplies vital validation.

## 14. Common Design Mistakes

### Using Color Alone to Convey Errors or Success

Users unable to distinguish colors or using screen readers miss the meaning. Combine color with labels, named icons, and text notices.

### Using Placeholders Instead of Labels

Placeholders disappear while typing and are not durable labels. Use visible labels, adding placeholders only when examples truly help.

### Using `div` as a Button

Such elements lack built-in keyboard behavior and roles. Use proper `button` or `a` elements.

### Visual-Only Notifications

Success or error notices get added to the DOM without being announced. Pick live regions with suitable priority and test with screen readers.

### Using `alert` for Every Update

Continuous assertive announcements interrupt users while reading. Reserve `role="alert"` for truly urgent situations; use `role="status"` for routine updates.

### Losing Focus After Content Updates

Users lose their place or jump back to the top of the page. Keep focus stable, or move focus deliberately when context shifts significantly.

### Testing Only with a Mouse

Tab order, focus, keyboard, and dialog bugs slip through. Include keyboard checks in verification workflows.

### Showing Success Before Server Confirmation

The UI may report “Saved” while the transaction failed. Show confirmed success only after receiving server confirmation; if using optimistic UI, clearly indicate pending state and handle rollback.

## 15. Workflow for Designing an Accessible Interaction

When adding an action to the View, follow these steps:

1. **Define the goal:** does the user want to view, navigate, submit data, or change state?
2. **Choose the right HTML element:** links for navigation, buttons for actions, labels for inputs, appropriate headings and landmarks.
3. **Design names and guidance:** does the control have a clear accessible name, and do users know expected formats and consequences?
4. **Design keyboard and focus behavior:** is focus order logical, is focus visible, and do dialogs return focus properly?
5. **Define states:** which of idle, loading, success, validation error, business error, network error, and empty states need presentation?
6. **Design notices:** which states need live regions, at what priority, and are messages concise and safe?
7. **Connect to MVC:** the Controller supplies ViewModels and errors; the business layer confirms results; the View presents prepared info.
8. **Test:** verify with keyboard, screen reader, contrast checks, zoom, and success/failure request flows.

## Conclusion

A View is accessible when its structure and controls are semantic, labels are clear, keyboard navigation works, focus is easy to track, and content does not rely on a single sense. Good user feedback clearly indicates whether an action was received, is in progress, or has completed, while explaining errors and next steps concretely.

In MVC, the Controller and business layer decide whether requests are valid and changes succeeded; the ViewModel carries required data to the View; the View renders outcomes using semantic HTML and fitting interactive states. Preserving this boundary ensures UI notices reflect real system outcomes while delivering an accessible, consistent, and dependable experience.
