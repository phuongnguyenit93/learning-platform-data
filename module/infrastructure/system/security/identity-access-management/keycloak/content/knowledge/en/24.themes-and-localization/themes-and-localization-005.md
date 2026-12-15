# Accessibility, keyboard navigation, and clear error messages

## 1. The login page must work across multiple interaction modes

Users may sign in using a keyboard, screen reader, password manager, touch device, or a zoomed browser. An interface that looks clear on a designer's monitor can still be unusable in those contexts.

With Keycloak, requirements do not stop at the username/password form. They also apply to OTP, passkeys, account recovery, required actions, identity provider selection, language selection, and session-expired notices.

A good theme helps users answer:

```text
What step am I on?
What do I need to enter or choose?
Which element currently has focus?
What error occurred and what can I do next?
When is an action processing, completed, or needing a retry?
```

Accessibility does not replace authentication controls. The goal is to help users satisfy the right policy through appropriate interaction methods, not to open paths around policy.

## 2. Preserve semantic form structure

Prefer HTML elements matching their true function:

| Need | Appropriate element or mechanism |
| --- | --- |
| Text input | Input with an associated label |
| Form submission | Submit button |
| In-page action | Button with appropriate type |
| Navigation | Link with a clear destination |
| Language or option selection | Control with standard semantics and interaction |
| Step title | Heading following a logical hierarchy |

Do not replace a button with a `div` plus click handler just for styling convenience. Doing so forces the team to reimplement focus, keyboard interaction, states, and accessible names already built into the native control.

Illustrative structural example:

```html
<label for="username">Email hoặc tên đăng nhập</label>
<input
  id="username"
  name="username"
  type="text"
  autocomplete="username"
  aria-describedby="username-help"
>
<p id="username-help">Dùng thông tin đăng nhập đã được cấp cho bạn.</p>

<button type="submit">Đăng nhập</button>
```

This is a semantic example, not a complete drop-in template. When applying it to Keycloak, keep the dynamic form action, field names, transaction data, and version-specific template conditions.

Do not copy a standalone HTML snippet and drop hidden fields or logic required by the authentication flow.

## 3. Labels must not exist only as placeholders

Placeholders can disappear as soon as the user types and do not replace a clear label. Users need to know what data a field expects even after filling it in.

Labels must be programmatically associated with the right control, such as via a unique `for` and `id` pair. The accessible name should match visible text so screen reader and voice control users do not receive two different names for the same field.

Long instructions belong in descriptive text rather than crammed inside the label. Use descriptive associations like `aria-describedby` when needed and avoid repeating identical text multiple times.

If a field is required, convey that meaning both visually and via attributes appropriate for the current step. Do not mechanically add `required` to a field that does not exist or is unnecessary in a passwordless flow.

Never rely solely on color, an unexplained asterisk, or an icon to convey critical requirements.

## 4. Keyboard order must follow reading and interaction flow

Users must be able to move through the page predictably with Tab and Shift+Tab.

A reasonable order might include:

```text
Language selector if present
Username / identifier
Password
Show or hide password if present
Related options
Sign-in button
Recovery links or alternative options
```

Actual order should match the layout and content of the step. Do not scatter positive `tabindex` values everywhere to force an order different from the DOM; that easily breaks when fields are added or locales change.

Verify that:

- Every necessary action can be performed by keyboard alone.
- Focus does not enter decorative elements or hidden regions.
- There are no keyboard traps preventing users from exiting dropdowns, dialogs, or help panels.
- Enter and Space behave appropriately for each control.
- Pressing Enter inside a form does not send two requests because both native handling and a script execute.

If dialogs are used, manage focus on open, on close, and when returning to the triggering control. Do not let focus drop to the top of the page or onto a nonexistent element without reason.

## 5. Focus must be visible and unobstructed

Do not remove focus indicators simply because the outline does not match the aesthetic design. Keyboard users need to know where they are before pressing Enter or Space.

Illustrative CSS example:

```css
:focus-visible {
  outline: 0.2rem solid #1d4ed8;
  outline-offset: 0.15rem;
}
```

Verify color and thickness against real backgrounds, supported display modes, and error states. This example is not a contrast guarantee for every theme.

Ensure focus is not clipped by `overflow`, covered by a fixed header, or pushed outside the viewport. When the page is zoomed or on a small screen, the focused control must remain findable and usable.

Do not use only a subtle text color shift to indicate focus. If hover triggers a helpful effect, check that keyboard users also receive the necessary information.

Scripts that auto-focus should have a clear purpose. Do not repeatedly force focus back to the first field once the user has intentionally navigated elsewhere.

## 6. Password managers, autofill, and password visibility toggles

A login page should cooperate with password managers rather than obstruct them.

Principles to keep:

- Field names and semantics aligned with Keycloak's flows.
- Appropriate `autocomplete` attributes, such as username and current-password on login steps.
- Password creation or change flows use semantics suited to a new password.
- Never block pasting just to force manual typing.
- Never use scripts that clear autofilled values or submit the form before the user can review it.

If a show-password toggle exists, use a button that does not automatically submit the form. It must have an accessible name describing the action, such as “Show password” when masked and “Hide password” when visible.

Never announce the password value in a live region, tooltip, label, or log. Announce only the necessary state.

If adopting a stateful toggle pattern like `aria-pressed`, keep the label and state consistent with that interaction model. Do not mix conflicting labels and states that leave users unsure what the button will do.

Theme changes should not break attributes that the parent uses to support autofill or browser-integrated authentication.

## 7. Distinguish input errors from authentication errors

Messages must be clear enough for users to fix mistakes without revealing information that policy intends to keep private.

| Situation | Appropriate conceptual message |
| --- | --- |
| Required field left blank | “Enter your email or username.” |
| Address does not match required format | Explain the required format |
| Invalid credentials | Generic message per policy, without indicating whether the account exists |
| OTP rejected | State code is invalid or expired according to flow |
| Authentication session expired | Explain that restarting is required and offer a clear action |
| Temporary infrastructure failure | State completion is currently unavailable; do not falsely claim wrong password |

Never turn a generic message into “Email exists but password is wrong” just to sound more specific. Themes must preserve the security semantics of errors.

For account recovery, messages may need to avoid disclosing whether an address is registered. Both backend and UI must uphold that policy together; changing copy alone will not prevent leaks through other data or behavior.

Never expose stack traces, internal system names, tokens, or transaction data in user-facing messages.

## 8. Associate errors with the right fields and summarize when needed

When a field has an error, provide both a visual indicator and a programmatic association.

Illustrative example for a blank-field error:

```html
<label for="username">Email hoặc tên đăng nhập</label>
<input
  id="username"
  name="username"
  type="text"
  autocomplete="username"
  aria-invalid="true"
  aria-describedby="username-help username-error"
>
<p id="username-help">Dùng thông tin đăng nhập đã được cấp cho bạn.</p>
<p id="username-error">Nhập email hoặc tên đăng nhập.</p>
```

Set error states only when backed by a validation step; do not mark every field invalid as soon as the page opens.

For multi-field or form-wide errors, an error summary region can be provided. It should state the issue and how to continue, and offer links or mechanisms to jump to the relevant fields when appropriate.

For generic credential errors, do not attach an unauthorized interpretation such as “username right, password wrong.” Keep the error at form level and link it to the credential group in a tested manner.

After fixing and resubmitting, update error states consistently. Do not leave stale messages read aloud as current errors after a step has succeeded.

## 9. Notify screen readers without repetition or focus hijacking

Several mechanisms exist: headings, field-associated descriptions, moving focus to an error summary, and live regions. You do not need to apply all of them simultaneously to a single message.

For example:

- On a newly rendered error page, moving focus sensibly to the heading or a focusable summary region can work well.
- For in-page status updates without navigation, an appropriate live region can be used.
- For field errors, descriptive associations allow users to re-hear the error when entering the field.

`role=alert` or assertive announcements can interrupt ongoing speech. Do not use them for every hint, every keystroke, or every color change.

If you both move focus to an error region and trigger the same content across multiple live regions, users may hear duplicates. Test with real screen readers, not merely by inspecting ARIA attributes in the DOM.

A region with `tabindex=-1` can receive programmatic focus without adding a stop to normal Tab order. Its use should tie to a meaningful state transition rather than stealing focus on every render.

Keep error copy understandable when heard in isolation. “This value is invalid” is usually less helpful than a phrase naming the relevant field or step without exposing sensitive details.

## 10. Loading states, submission, and preventing duplicate actions

While a form is processing, users need to know their request has been sent. An unnamed spinner or animation-only state is insufficient across all interaction modes.

Use a clear status such as “Signing in” paired with appropriate semantic attributes. If using `aria-busy`, apply it to the updating region and reset it upon completion.

Temporarily preventing duplicate submissions must preserve predictable focus behavior. Do not remove a focused button from the DOM and strand the user's focus. If disabling a control, check how its state is announced and how recovery works on error.

Never infinitely auto-retry login when the server rejects credentials. That can cause load, lock accounts, or create an endless loop.

When a request fails due to network issues or session expiration, explain the next step. Do not leave the page stuck in a loading state with no information or valid way back.

If decorative motion exists, honor platform reduced-motion preferences. Progress information must still be intelligible when animations do not run.

## 11. MFA, timeouts, and additional authentication steps

Each authentication step needs context-specific labels, instructions, and messages.

For numeric OTPs, a text input with an appropriate `inputmode` can avoid numeric-input issues like spinners or stripped leading zeros. Use numeric hints only when the actual method requires digits; do not apply them to all recovery code types.

If using platform one-time-code autofill capabilities, keep proper attributes and verify on supported devices. Never block pasting on the assumption that manual typing makes MFA safer.

For WebAuthn or passkeys, preserve the components and browser flows the parent requires. Do not replace native security prompts with a decorative dialog that misleads users about the step being performed.

When codes or sessions have expirations:

- Clearly state when expiration occurs and how to restart.
- Do not rely on color or a running countdown timer as the sole cue.
- Do not continuously announce remaining seconds via a live region, causing noise.
- Offer extension or alternative options only when policy and protocol allow it.

Do not promise that a UI action can extend server-side OTP or session lifetimes when the system does not support it.

## 12. Language, sizing, and contrast

A theme must declare the page language matching the effective locale and preserve text structure so assistive technologies read accurately.

For Vietnamese, verify diacritics, line wrapping, label lengths, and alerts. Do not fix container heights sized only for English phrases, clipping longer descriptions.

Conditions to examine:

| Context | What to preserve |
| --- | --- |
| Browser zoom | Content does not overlap and controls are not lost |
| Small screens | Forms and errors remain readable and operable |
| Increased text size | Labels and buttons are not clipped |
| High-contrast or dark modes if supported | Text, borders, and focus remain distinguishable |
| Different writing-direction locales if supported | Ordering and layout remain intact |
| Long content | Critical guidance is not truncated with ellipsis and no way to view it |

Error colors must combine with text or meaningful icons; do not merely turn a border red. Check contrast using tools suited to your product's target standard against real backgrounds and states.

Interactive targets must be easy to select with adequate spacing, especially on touch devices. Never shrink language switchers or account recovery buttons until users cannot operate them reliably.

## 13. IdP selection, links, and image assets

An IdP login button needs a clear accessible name, such as “Sign in with Acme account,” rather than an unlabeled logo alone.

If an icon is purely decorative and equivalent text already exists, mark it so screen readers do not announce duplicate content. If an image conveys information absent from text, provide an appropriate alternative.

Help, terms, or recovery links need text describing their destination or action. Avoid multiple links all labeled “Click here” without context.

If opening a new window or tab, convey that behavior in the design so users do not lose orientation. URLs must be controlled destinations and never injected from untrusted data.

Language dropdowns or IdP selectors must operate via keyboard. Menus that only open on hover exclude many interaction modes.

## 14. Apply changes in Keycloak via minimal overrides

Prefer keeping the parent's semantic markup and announcement mechanisms when they meet requirements. Modify only truly necessary CSS, messages, or fragments.

When editing templates:

1. Start from the exact source of the deployed version.
2. Preserve the form contract and transaction data.
3. Verify labels, IDs, and descriptive associations are neither duplicated nor lost.
4. Preserve template escaping and safe content-handling mechanisms.
5. Test all screens sharing that fragment.
6. Document changes for comparison during upgrades.

Do not add ARIA to paper over broken HTML structure before checking if the right native element can be used. Do not override a control's role to another role just to silence automated scanner warnings.

A parent upgrade may improve accessibility in templates or scripts. Fully copied files will not automatically receive those improvements; compare and retest thoroughly.

## 15. Combine automated tools with real manual testing

Automated tools can catch issues such as missing labels, invalid markup, or color problems. They do not prove the entire login flow can be completed by keyboard or screen reader.

A basic manual script:

```text
Open the page without a mouse
Move through every control using Tab and Shift+Tab
Submit the form with missing input
Locate and understand the error message
Correct input and resubmit
Complete MFA or the next step
Verify focus and announcements on success or session expiration
```

Repeat with platform-appropriate screen readers and supported locales. Test rejected logins, upstream IdP errors, and account recovery as well.

Representative matrix:

| Test case | Desired outcome |
| --- | --- |
| Keyboard only | Complete supported flows without getting trapped |
| Focus across every control | Indicator is clear and unobstructed |
| Screen reader enters field | Announces name, instructions, and contextual errors |
| Invalid credentials | Clear notice without enabling account enumeration against policy |
| Multiple input errors | Clear way to identify and reach fields needing fixes |
| Loading then network error | Status announced; never spins indefinitely |
| Expired OTP | Clear path to continue without watching a clock |
| Password manager or paste | No artificial obstruction |
| Zoom, small screen, or long text | Content and buttons remain usable |
| Switch locale or IdP | Does not lose focus, labels, or context |
| Parent upgrade | Relevant checks are re-executed |

Save evidence without passwords, OTPs, tokens, or unnecessary real user data. When filing bugs, describe the steps, device or assistive technology, actual result, and expected behavior so the team can reproduce them.

An accessible authentication interface helps users understand and complete the exact steps the system requires. Semantic structure, stable focus, and contextual error messages must hold across all authentication methods, not just on the initial login page.