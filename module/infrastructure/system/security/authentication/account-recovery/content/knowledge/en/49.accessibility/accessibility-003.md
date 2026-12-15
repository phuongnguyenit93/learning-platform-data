# Visible focus treatment in account recovery flows

## 1. Why must focus be visible?

When a user recovers an account using a keyboard, they need to know exactly which element the next action will affect. After pressing `Tab`, are they on the email input, the send code button, the change verification method link, or the confirm new password button? If the UI does not display this position, a page might still accept keystrokes, yet the user cannot operate it with confidence.

**Visible focus treatment** is how the UI clearly indicates the element currently receiving focus, typically with a border, surrounding ring, or equivalent geometric indicator. It is an interactive state, not a decorative effect.

In the account recovery module, this issue is especially critical because users may have lost their password, MFA, passkey, or authentication device. They must read instructions, switch among multiple methods, and enter sensitive data while under pressure. A clear focus indicator helps reduce mistakes, such as resending codes repeatedly or selecting the wrong verification method.

Visible focus supports keyboard users, assistive technology users with corresponding navigation actions, and low-vision users. It does not replace field labels, logical navigation order, or text error feedback.

## 2. Distinguishing focus from other states

Focus is the current target for keyboard interaction. For standard buttons and links, pressing `Tab` to move to an element is different from activating the element with the appropriate key.

| State | Meaning | Example in account recovery |
| --- | --- | --- |
| Focus | Element currently receiving keyboard interaction | The "Send recovery code" button has a focus ring |
| Hover | Pointer is resting over the element | Mouse passes over the "Try another way" link |
| Selected or checked | Current selection of a component | Radio "Use backup code" is selected |
| Invalid | Input data has an error that needs handling | Recovery code field is missing data |
| Disabled | Element currently does not allow interaction | Resend button is disabled per UI state |

A field can be simultaneously **invalid and focused**. In that case, the user must recognize both pieces of information: which field is receiving keystrokes and why the input has not been accepted. Do not use the same single color change to represent both error and focus.

With radio groups, arrow keys can change the selection per native component behavior. Therefore, "do not auto-submit requests on focus" does not mean removing standard keyboard interactions from controls.

## 3. Placing focus indicators on the right elements

Interactive elements in the recovery flow need an easily recognizable focus indicator:

- Input fields for account identifier, verification code, backup code, and new password.
- Continue, resend code, confirm, and back buttons.
- Help links or change verification method links.
- Show-password checkboxes and recovery method options.
- Dialog close buttons, expand-instruction buttons, and custom controls if genuinely needed.

Prefer native HTML elements such as `button`, `a`, `input`, `select`, and `textarea`. These elements provide better keyboard behavior and semantics than a `div` with a click handler. Adding a focus ring to a `div` does not automatically turn it into a complete button.

Do not add `tabindex="0"` to every heading, explanatory paragraph, or icon. That makes the `Tab` path long and unpredictable. A new step's heading can use `tabindex="-1"` to receive programmatic focus without becoming a permanent stop in the Tab order.

## 4. A simple and predictable CSS pattern

You can start by keeping focus visible for all interactions in the recovery area, including when users click with a mouse. This is a valid and easy-to-maintain UI choice.

```css
.recovery {
  --recovery-surface: #ffffff;
  --recovery-text: #172554;
  --recovery-focus: #1745b8;

  color: var(--recovery-text);
  background: var(--recovery-surface);
}

.recovery :where(
  a[href], button, input, select, textarea, [tabindex]
):focus {
  outline: 3px solid var(--recovery-focus);
  outline-offset: 3px;
}

/* Emphasize further when the browser determines visible focus is needed. */
.recovery :where(
  a[href], button, input, select, textarea, [tabindex]
):focus-visible {
  outline-width: 4px;
}

.recovery :where(input, select, textarea, button, a[href], [tabindex]) {
  scroll-margin-block: 7rem;
}

.recovery[data-theme="dark"] {
  --recovery-surface: #0f172a;
  --recovery-text: #f8fafc;
  --recovery-focus: #facc15;
}

@media (forced-colors: active) {
  .recovery :where(
    a[href], button, input, select, textarea, [tabindex]
  ):focus {
    outline: 3px solid Highlight;
    outline-offset: 3px;
  }
}
```

In this example, `:focus` is the baseline. `:focus-visible` only increases emphasis; the UI still shows a focus outline when this rule does not apply. The sizes and colors above are illustrative values that must match actual backgrounds, components, and layouts.

`outline` is convenient because it does not occupy space in layout flow like adding a new border. If using a border for focus, reserve the corresponding thickness so buttons or inputs do not shift when the user presses `Tab`.

`outline-offset` creates spacing between the indicator and the control's border. This gap keeps the focus ring from blending into a normal border. However, it also places the focus ring farther from the element; containers must have enough room so the outline is not clipped.

`scroll-margin-block` adds padding when an element is scrolled into view in browsers that support it. A value of `7rem` does not automatically guarantee clearing every sticky header; actual header height, scroll containers, and screen size still determine the result.

## 5. Using `:focus-visible` with knowledge of browser behavior

`:focus` matches whenever an element has focus. `:focus-visible` also depends on how the browser determines when a focus indicator should be shown. It is not an exact flag meaning "the user just pressed Tab." For instance, a text input field may need an indicator when clicked because the user is about to type with the keyboard.

If a product chooses to show focus rings only in certain situations via `:focus-visible`, design both fallback behavior and programmatic focus cases. Do not remove outlines globally and assume every path already has a replacement indicator.

In particular, avoid the following rule if no complete replacement mechanism exists:

```css
/* Example to avoid: removes the default indicator on all elements. */
*:focus {
  outline: none;
}
```

A nice hover effect does not compensate for a missing focus indicator. Similarly, changing only a button's text color is usually not clear enough for users to recognize their navigation position, especially when multiple buttons share similar colors.

## 6. Keeping focus visible in real layouts

A clearly colored focus ring can still disappear because of layout:

| Situation | What happens | How to handle |
| --- | --- | --- |
| Card uses `overflow: hidden` | Outer outline on button is clipped | Reserve padding or adjust clipping region appropriately |
| Sticky header or action bar | Focused control is covered | Add scroll margin and arrange content area to avoid overlays |
| Button group placed tightly together | Unclear which button the focus ring surrounds | Increase spacing and keep indicator close to the element |
| Light, dark, or state-changing backgrounds | A single indicator color blends into the background | Use theme-aware focus colors or design multi-layered high-contrast outlines |
| Using `box-shadow` only | Indicator may disappear in forced-colors mode | Keep a visible outline that works with system colors |
| Focus appears only via animation | User has to wait to locate the target | Show indicator immediately; animation is only supplementary |

Do not rely on color alone to distinguish states. Ring shape, thickness, spacing, and stable positioning all help users locate focus. For links inside a paragraph, the indicator must identify the link receiving keystrokes without obscuring adjacent text.

When zooming the UI, buttons may wrap onto new lines and dialogs may become scrollable regions. Focus must remain recognizable in that layout. Do not fix the height of an error block so that content and indicators are clipped outside.

## 7. Example: recovery code entry step

The example below illustrates the input field structure and error summary region. The code in the field is user-entered data; verification, attempt limits, and recovery authorization belong to the server.

```html
<section class="recovery" aria-labelledby="recovery-title">
  <h1 id="recovery-title" tabindex="-1">Enter recovery code</h1>

  <p id="recovery-instruction">
    Enter the code from the recovery method you selected.
  </p>

  <section
    id="recovery-errors"
    tabindex="-1"
    aria-labelledby="recovery-errors-title"
    hidden
  >
    <h2 id="recovery-errors-title">Unable to continue</h2>
    <ul>
      <li>
        <a href="#recovery-code" id="recovery-code-error-link">
          <span id="recovery-error-summary-text"></span>
        </a>
      </li>
    </ul>
  </section>

  <form method="post" action="/account-recovery/verify-code">
    <!-- Request protection and transaction binding provided by the server. -->
    <label for="recovery-code">Recovery code</label>
    <p id="recovery-code-hint">
      You can paste the entire code into this field.
    </p>
    <input
      id="recovery-code"
      name="recoveryCode"
      type="text"
      aria-describedby="recovery-code-hint"
      required
    >
    <p id="recovery-code-error" hidden></p>

    <button type="submit">Verify code</button>
    <a href="/account-recovery/methods">Try another method</a>
  </form>

  <p id="recovery-status" role="status"></p>
</section>
```

Not every recovery code consists solely of digits. A `type="text"` field does not strip leading zeros and can hold alphanumeric backup codes or separators per system format. If a specific step accepts only numeric OTPs, consider `inputmode="numeric"` and `autocomplete="one-time-code"` suited to the code type and platform; do not apply the same configuration to every recovery secret.

A single shared input field also lets users paste the entire code. If splitting a code across multiple fields, the product must additionally handle focus order, backspace deletion, paste behavior, and accessible naming for each field. Do not automatically move focus to the confirm button and trigger it just because enough characters were entered.

The IDs in the example are fixed UI identifiers. Do not place token values, backup codes, or sensitive account identifiers inside IDs, button accessible names, or focus announcements.

## 8. Focus and error announcements need coordination

After a failed form submission, highlighting a field in red is not enough. Users need a clear error message and a starting point to understand the problem.

Two common approaches exist: move focus to the first invalid field, or move focus to an error summary with links to fields. The choice should be consistent with the step's structure and error count. For an error summary, `tabindex="-1"` enables programmatic focus without adding a permanent Tab stop.

Example error display function for the HTML structure above:

```javascript
function showRecoveryCodeError(message) {
  const input = document.getElementById('recovery-code');
  const error = document.getElementById('recovery-code-error');
  const summary = document.getElementById('recovery-errors');
  const summaryText = document.getElementById(
    'recovery-error-summary-text'
  );

  error.textContent = message;
  error.hidden = false;
  summaryText.textContent = message;

  input.setAttribute('aria-invalid', 'true');
  input.setAttribute(
    'aria-describedby',
    'recovery-code-hint recovery-code-error'
  );

  summary.hidden = false;
  summary.focus();
}

document.getElementById('recovery-code-error-link')
  .addEventListener('click', (event) => {
    event.preventDefault();
    document.getElementById('recovery-code').focus();
  });
```

This function is called after the application has received and processed the corresponding check result; it does not perform code verification. Use `textContent` to display text, avoiding inserting messages into `innerHTML` arbitrarily.

When the error is resolved, the application must update `aria-invalid`, description associations, and corresponding error regions. Do not leave stale messages describing a field that has already been accepted in another step.

The summary region above does not also use `role="alert"`: setting focus and firing an urgent alert simultaneously can create duplicate spoken announcements. Asynchronous announcements that do not require moving position, such as "Code resend request processed," can go into a `role="status"` region without stealing focus from the active input field.

## 9. Managing focus across step transitions

In multi-step interfaces or applications that swap content in place, the currently focused element may be removed from the DOM. Without specifying the next target, the user's interaction position becomes confusing even if the CSS indicator is correct.

| Event | Logical focus target or behavior |
| --- | --- |
| Successfully advancing to method selection step | Heading of the new step once content is ready |
| Form submitted with errors | Error summary or first invalid field per consistent design |
| Resending code while remaining on the same step | Keep current interaction position; update status message |
| Token expired and restart required | Heading or message explaining the new state, with clear action |
| Opening instruction dialog | Meaningful target inside dialog per dialog behavior |
| Closing dialog | Return focus to the element that opened the dialog if still usable |
| Completing recovery | Confirmation heading and next action instructions |

For applications swapping content in place, a small helper can be used after the target step has rendered and become visible:

```javascript
function focusRecoveryStepTitle(titleId) {
  const title = document.getElementById(titleId);
  if (!title) return;

  // The title is rendered with tabindex="-1" and has :focus styling.
  title.focus();
}
```

The target must be visible and not inside an interaction-disabled region. In a framework, call this when DOM updates have completed according to the framework's lifecycle; do not rely on an arbitrary `setTimeout` delay to guess when rendering finishes.

Do not re-run title focusing after every keystroke or every component re-render. That pulls users out of the field they are typing in. Focus movement must correspond to a meaningful transition, such as navigating to a new step.

`tabindex="-1"` only solves programmatic focusability. It does not automatically provide dialog semantics, modal focus containment, or focus restoration when closing a modal; those behaviors must be fully designed if a dialog is present.

## 10. Focus order, wait times, and resend actions

Tab order should follow DOM structure and reading flow: identifier or code, primary action, then secondary actions in the appropriate context. Avoid positive `tabindex` numbers to patch an out-of-order layout, because subsequent edits easily create an inconsistent keyboard path.

During a step with a resend cooldown, do not move focus every second with the countdown. Nor should the entire remaining time be pushed into a live region every second. Users need to read and enter the code without constant UI interruptions.

If a button is replaced, hidden, or disabled while holding focus, proactively determine the next state and target. Do not rely on browsers automatically preserving or moving focus identically across every device combination.

`aria-disabled="true"` only describes state; it does not prevent clicks, keyboard activation, or network requests by itself. Conversely, having a disabled button in the UI does not replace server-side resend limits and code attempt limits.

If the system uses a CAPTCHA or an additional verification step, focus indicators and keyboard paths must remain meaningful on that step as well. Do not trade away accessibility by removing verification requirements; provide an interaction method consistent with the defined recovery policy.

## 11. Boundary between accessibility and recovery security

Focus treatment helps users operate controls accurately. Permission to change a password, replace MFA, revoke sessions, or bind a new passkey must still rely on server-side verification decisions and transaction state.

Keep the following boundaries in recovery flow design:

- **Receiving focus does not trigger requests.** Moving to the "Send code" button must not automatically send a code or modify account state.
- **UI announcements must not leak secrets.** Do not put verification codes, tokens, or backup codes into live regions to describe a focused field.
- **Public responses must align with anti-enumeration policy.** Focus placement and messaging at the request submission step should not inadvertently create two distinguishable flows for existing and nonexistent accounts.
- **Help paths do not open a bypass around verification.** The "I lost my device" link leads to a designed recovery option, without turning focus state into proof of identity.
- **UI completion does not imply a full session exists.** Only display steps and actions consistent with the actual recovery outcome, including instructions to sign in again if policy requires it.

A small focus change can make a big difference in usability, but it must not alter the meaning of single-use tokens, attempt counts, or authorization conditions.

## 12. Applied scenario

Suppose a user lost their phone containing their MFA app and chooses to use a backup code. They open the recovery page, `Tab` to the code field, paste the code, and activate "Verify code."

A design with clear focus treatment will exhibit these characteristics:

1. When the code field receives focus, the surrounding ring appears immediately and is not clipped by the card.
2. When moving to the verify button, the ring follows the button accurately; the code field retains its own error state if applicable.
3. If the code cannot be used, the error summary receives focus with a safe message and a link back to the field.
4. If the user chooses to resend or change methods, the action occurs only when they activate the control.
5. When advancing to the new password step, the new step heading receives focus once content is ready.
6. In dark themes or forced-colors mode, the indicator retains a clearly recognizable shape.

When designing a new recovery step, simultaneously define **which element receives focus, which indicator signals that position, and which events permit moving focus**. These three decisions must align with the HTML structure, error responses, and actual recovery state.
