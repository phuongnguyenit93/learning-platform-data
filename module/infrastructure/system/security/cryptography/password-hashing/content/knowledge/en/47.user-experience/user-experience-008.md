# Form Accessibility

Authentication forms are where users must enter, verify, and submit highly sensitive information. If labels are not bound to input fields, errors are indicated solely by color, focus fails to move appropriately, or password managers break, users may be unable to complete sign-in or password changes. These barriers disproportionately impact keyboard users, screen reader users, screen magnification users, touch-device users, and people with motor or cognitive disabilities.

Accessibility for password hashing forms must be considered across account creation, sign-in, password change, and recovery experiences. The UI must help users enter secrets accurately and correct mistakes, while the server enforces verification policies and data protection. Passwords are hashed on the server with an appropriate KDF; accessibility does not change that requirement.

## Learning Objectives

After this lesson, you will be able to:

- Design sign-in and password-creation forms with clear labels, structure, and focus order.
- Support keyboards, screen readers, screen zoom, and password managers.
- Display errors in ways users can perceive, understand, and fix.
- Make show/hide password buttons and strength indicators usable across input modalities.
- Support long passwords, Unicode, paste, and autofill without unintended data alteration.
- Distinguish input errors from KDF verification errors and communicate safely during incidents.
- Test accessibility across registration, sign-in, password change, and reset flows.

## Why Accessibility Matters for Password Authentication

An inaccessible form can cause users to:

- Type into the wrong field because they cannot tell which input has focus.
- Miss errors because messages only change color or appear somewhere not announced.
- Be unable to activate the show password button via keyboard or know its current state.
- Be unable to use a password manager because the page blocks paste or sets wrong `autocomplete` attributes.
- Lose entered values when another field has an error.
- Fail to complete CAPTCHAs or extra verification steps lacking accessible alternatives.
- Be signed out due to session timeout without warning or lose form contents.

In authentication, usability failures can also harm security. When forms create friction, users tend to pick easy-to-type, short, or reused passwords. They may also resort to storing passwords in unsafe places. An accessible interface empowers users to adopt long, unique passwords and password managers.

Accessibility is more than sprinkling ARIA attributes. It requires semantic HTML structure, clear labels, keyboard operation, error announcements perceivable by assistive technologies, and consistent behavior across devices.

## Form Structure and Input Labels

### Bind Labels Directly to Inputs

Every input needs a visible label associated via `for`/`id` attributes or the framework's equivalent. Placeholders are only short hints; never replace labels with placeholders because placeholders disappear while typing and often have low contrast.

Sign-in form example:

~~~html
<form action="/login" method="post">
  <div>
    <label for="login-email">Email or username</label>
    <input
      id="login-email"
      name="identifier"
      type="text"
      autocomplete="username"
      required
    >
  </div>

  <div>
    <label for="login-password">Password</label>
    <input
      id="login-password"
      name="password"
      type="password"
      autocomplete="current-password"
      required
    >
  </div>

  <button type="submit">Sign in</button>
</form>
~~~

If email is the identifier, `type="email"` can be used when aligned with identifier rules. If the system supports both email and username, `type="text"` may fit better. Never enforce client-side validation that rejects identifiers the server considers valid.

Labels should clearly describe the field's purpose. Generic labels like "Information", "Value", or icon-only controls lack context. Functional icons require an accessible name readable by assistive technologies.

### Group Related Fields

Use `fieldset` and `legend` to group fields belonging to the same question or verification step, such as choosing an MFA method or entering a recovery code. Groups need clear names and logical reading order.

~~~html
<fieldset>
  <legend>Choose how to verify your identity</legend>

  <label>
    <input type="radio" name="method" value="authenticator">
    Authenticator app
  </label>

  <label>
    <input type="radio" name="method" value="recovery">
    Recovery code
  </label>
</fieldset>
~~~

Do not wrap every field in one large `fieldset` if it forces screen readers to repeat the legend excessively. Group only when there is a genuine semantic relationship.

### Field Instructions and Requirements

If users need to know formats or rules before typing, place instructions near the label or field and link them to the input via `aria-describedby`. Never hide essential instructions behind hover-only tooltips.

~~~html
<label for="new-password">New password</label>
<p id="password-help">
  Use a long, unique password. You can paste a password from a password manager.
</p>
<input
  id="new-password"
  name="new_password"
  type="password"
  autocomplete="new-password"
  aria-describedby="password-help"
  required
>
~~~

If there are multiple instructions, break content into short paragraphs. Users need to hear the label, required status, and instructions without guessing placeholder meanings.

## Keyboard Order and Focus

### Every Function Must Be Keyboard-Accessible

Users must be able to navigate inputs, buttons, links, and controls using `Tab`, `Shift+Tab`, `Enter`, and `Space` following standard browser behavior. Never build controls that work only on hover. Never use positive `tabindex` values to force focus order, as doing so creates unpredictable navigation.

Reading order should place headings and instructions before inputs. Keyboard focus order moves across interactive controls in a logical sequence:

1. Identifier field.
2. Password field.
3. Show/hide password button, if present.
4. Password recovery link.
5. Form submit button.
6. Support links or alternative sign-in options.

Headings and instructions belong in the document reading order, but do not add them to the `Tab` order unless they are interactive controls. Actual order may vary by design, but must never jump over unrelated sections or skip controls.

### Focus Must Be Clearly Visible

Do not remove default focus outlines without providing a replacement focus style with sufficient contrast. Focus rings must be clearly visible on both light and dark backgrounds. Focus must never be hidden behind sticky headers, popups, virtual keyboards, or scroll containers.

~~~css
input:focus-visible,
button:focus-visible,
a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
~~~

This is an illustrative example; actual colors must be verified against your product's backgrounds and themes. Do not rely on subtle background tint changes alone to indicate focus.

### Moving Focus After Form Submission With Errors

If a form has multiple errors, display an error summary at the top of the form and move focus to the summary after the server returns errors. The summary should have a clear heading, a list of links jumping to each invalid field, and a statement that the form was not submitted.

For a single error on the currently focused field, you can keep focus on the field and announce the error via `aria-describedby` or a live region. Do not jump focus constantly on every keystroke or every validation check.

Example:

~~~html
<div id="form-errors" tabindex="-1" aria-labelledby="error-title">
  <h2 id="error-title">Unable to submit form</h2>
  <ul>
    <li><a href="#new-password">New password does not meet requirements.</a></li>
  </ul>
</div>
~~~

After rendering the summary, the app can move focus to that region via the framework's focus mechanism. Do this only after an explicit form submission with errors; never steal focus while the user is reading or typing.

## Designing Accessible Error Messages

### Combine Text, Placement, and State

Do not rely only on red borders or icons to mark invalid fields. Provide a text message placed near the field and programmatically associated with the input.

~~~html
<label for="new-password">New password</label>
<p id="new-password-help">
  Use a long, unique password.
</p>
<input
  id="new-password"
  name="new_password"
  type="password"
  aria-invalid="true"
  aria-describedby="new-password-help new-password-error"
  autocomplete="new-password"
  required
>
<p id="new-password-error">
  The password does not meet the minimum length. Please use a longer passphrase.
</p>
~~~

Set `aria-invalid="true"` only when the field actually has an error. Once the user fixes the input and the error is resolved, update the state and associated error text accordingly.

Messages must clearly state what is wrong and how to fix it. "Invalid" is unhelpful. "The new password does not meet the minimum length. Please use a longer passphrase." gives the user clear next steps.

### Announcing Dynamic Errors

When errors appear after submission without a full page reload, screen readers must be notified. Use `role="alert"` for urgent errors appearing after user action or `aria-live="polite"` for less urgent status updates.

~~~html
<p id="login-error" role="alert">
  The sign-in credentials are incorrect. Please check and try again.
</p>
~~~

Do not place `role="alert"` on updates triggered by every character typed in a password field. If a strength meter announces changes too frequently, screen readers will repeatedly interrupt the user. Announce only meaningful, intentional, and understandable state changes.

Do not reuse an empty live region to fire repeated identical announcements. Test directly with common screen readers because announcement behavior varies across browsers and assistive technologies.

### Do Not Leak Account Status Through Messages

Accessibility does not require exposing whether an account exists. When sign-in fails, non-existent accounts and mismatched passwords should return equivalent public responses.

Example:

> The sign-in credentials are incorrect. Please check your email and password and try again.

Maintain consistency across wording, status codes, response schemas, redirects, and other observable behaviors. Clear messages can still protect account privacy.

For password resets, use wording such as:

> If an account exists for this email address, we will send password reset instructions.

Do not display or read aloud internal states such as account existence, lockout status, unverified state, or hash profile. Assist users through identity-verified support workflows.

## Show/Hide Password Button

A show password button helps users catch typing errors, particularly on touchscreens or when entering long strings. The button needs a clear accessible name, keyboard operation, and must not submit the form when activated.

~~~html
<label for="login-password">Password</label>
<div class="password-field">
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
  >
  <button
    type="button"
    aria-controls="login-password"
  >
    Show password
  </button>
</div>
~~~

When activated, the application toggles input `type` between `password` and `text` and updates button state/text consistently. Two common approaches exist:

- Use a toggle button with `aria-pressed` and a fixed label like "Show password", where pressed indicates visible.
- Use a dynamic action label such as "Show password" and "Hide password", omitting `aria-pressed` if not following the toggle-button pattern.

Pick one pattern and test with screen readers. Never both rename the button and use `aria-pressed` in ways that create redundant or contradictory announcements.

Keep focus on the button after toggling so users can continue operating smoothly. Never clear input contents when changing `type`. If the button uses an eye icon, ensure it has an accessible name and hide decorative icon graphics from the accessibility tree.

On shared devices, you may auto-mask the password when the user leaves the field or after a reasonable timeout, while avoiding surprising users mid-inspection. When auto-masking, never clear the value or jump focus unexpectedly.

## Supporting Password Managers, Paste, and Autofill

Password managers help users generate and use long, unique passwords. Forms should allow paste and autofill. Never block pasting via JavaScript and never set `autocomplete="off"` on password fields solely to force manual memorization or typing.

Use accurate `autocomplete` tokens:

| Flow | Field | autocomplete |
|---|---|---|
| Sign-in | Username/email | `username` |
| Sign-in | Current password | `current-password` |
| Registration | Username/email | `username` |
| Registration | New password | `new-password` |
| Password change | Current password | `current-password` |
| Password change | New password | `new-password` |
| Password reset | New password | `new-password` |
| OTP verification | One-time code | `one-time-code` |

If a form includes both new password and confirmation fields, both can use `new-password`. However, include a confirmation field only when genuinely necessary; password managers and show-password buttons typically reduce entry errors without forcing double typing.

Avoid obscure `name` or `id` attributes like `field1`/`password2` when descriptive names work. Clear markup and `autocomplete` values help browsers and password managers map fields reliably.

Do not make a password manager mandatory for completing the flow. Users must still be able to enter credentials manually via keyboard or assistive input methods.

## Password Policy and Accessibility

### Explain Policy in Plain Language

When users create or change passwords, state requirements before they submit the form. For example:

- Use a long, unique password for this account.
- Multi-word passphrases are allowed.
- Password managers are supported.
- Do not reuse passwords from other accounts.
- If a password is rejected because it appears in a common or breached password list, choose another password.

Avoid vague notices like "Weak password". When the system rejects an input, explain why at a level users can act upon without leaking internal data.

Do not enforce composition rules like requiring an uppercase letter, digit, and special character without sound justification. Such rules often produce predictable patterns and increase memory burden.

### Do Not Rely on Color Alone for Strength Meters

If you include a strength indicator, pair it with text labels such as "Weak", "Fair", "Good", or specific actionable guidance on how to improve. Never use red/yellow/green colors alone.

A strength meter is not security proof and cannot replace checking against common/breached passwords. Evaluators should avoid false precision or nudging users toward predictable character substitutions.

Do not announce every meter change via a live region on every keystroke. Visual updates can be continuous, while screen-reader announcements occur only at meaningful milestones or after the user leaves the field. Keep improvement tips short and clear.

### Length, Unicode, and Special Characters

Passwords may contain Vietnamese diacritics, non-ASCII characters, emoji, and spaces. The UI should not block valid characters or silently trim, delete, or replace characters.

Length may be measured in Unicode characters or bytes depending on design, provided rules are explicit and consistent across registration, sign-in, password change, and reset. If a maximum limit exists due to libraries or infrastructure, announce it upfront and never truncate silently.

Some bcrypt implementations enforce a 72-byte input limit. With Unicode passwords, byte counts can exceed character counts. If the system uses bcrypt, maintain clear compatibility and migration policies; never let the UI promise lengths longer than the backend actually processes.

If the app normalizes Unicode, apply the exact same rule during hashing and verification. Never change normalization between versions without a compatibility plan. Never normalize on the frontend differently from the server.

### Supporting Users With Motor or Cognitive Disabilities

- Make buttons, links, and hit targets large enough for touch interaction.
- Avoid requiring drag-and-drop or timed precision gestures.
- Avoid forcing re-entry of already supplied information unnecessarily.
- Break instructions into short steps using direct language.
- Never auto-redirect before users have time to read messages.
- Allow adequate time to complete verification; if a session expires, state so clearly and guide users to restart.
- When CAPTCHAs or challenges are needed, provide accessible alternatives that do not rely exclusively on sight or hearing.

## Designing per Authentication Flow

### Sign-In

Sign-in forms need labels for identifier and password, `username`/`current-password` autocomplete, a clearly named submit button, and a password recovery link. Never force users to type emails in a specific casing if the server handles casing differently.

On authentication failure, display a generic error. When rate-limited, explain that the user needs to wait and retry; if a real `Retry-After` duration is available, the UI may present the wait time. Do not display remaining attempt counters if security policy forbids it.

If the KDF times out, workers are busy, or the verifier cannot be read, display a temporary service error. Never claim the password is wrong when verification did not finish. Request IDs can help support investigate without asking users for passwords.

### Registration

Clearly display new-password requirements, allow password managers and paste, and place errors beside the relevant field. If an identifier is already taken and the product prevents account enumeration, keep the public response consistent with an eligible registration.

When email verification is used, guide users to check their inbox and spam folder without exposing internal account state to unauthenticated callers.

### Password Change

Require the current password when policy mandates re-authentication. Use `current-password` and `new-password` autocomplete values. Clearly distinguish the current-password field from the new-password field.

Upon success, the message must describe the actual result: whether the password updated, whether other sessions were revoked, and whether the user must sign in again on other devices. Never claim other sessions were signed out if the system only updated the hash without revoking sessions.

### Password Reset

Reset-request responses must be identical for registered and unregistered addresses. Reset links must be time-limited and single-use. Reset forms use `new-password` autocomplete, labels, and accessible error messages.

If a token is invalid or expired, instruct users to request a new link. Never include tokens in analytics URLs, logs, or message bodies. Post-reset session revocation messages must match actual system behavior.

### MFA and Recovery Codes

OTP inputs need clear labels, paste support, and `autocomplete="one-time-code"` when appropriate. Do not force digit-by-digit entry across separate boxes if doing so breaks autofill, paste, or screen readers. If using multi-box inputs, ensure they behave as one unified logical field.

Do not rely solely on visual countdown timers to warn of code expiration. Provide text status and allow requesting a new code within limits. Recovery options need clear instructions without revealing unregistered methods on unverified accounts.

## Form Submission States and Preventing Data Loss

While submitting, the button may show "Processing…" and prevent duplicate submissions. However, announce that status via text or a live region without unexpectedly stealing focus.

If a request fails due to network or transient service errors, retain non-sensitive fields like email when appropriate. For passwords, clear or handle values per security policy and memory retention rules; never persist or restore passwords from local storage, session storage, or URLs.

Never leave submit buttons disabled indefinitely if a request stalls. Provide timeouts and clear retry states. Prevent duplicate submissions of reset or password-change actions without proper idempotency or safeguards.

If a session expires while the user is filling out a form, clearly inform them they must sign in again. Never redirect silently and wipe form input. When feasible, preserve non-sensitive inputs and let users resume safely after re-authenticating.

## Contrast, Zoom, and Responsive Layout

Error messages, labels, help text, and focus outlines must maintain adequate contrast against backgrounds. Avoid faint, hard-to-read placeholders. Test across light/dark themes and hover, focus, disabled, and invalid states.

Forms should remain functional at 200% zoom and in narrow viewports without requiring horizontal scrolling for normal content. On mobile, virtual keyboards must not obscure the active input or submit button. Long error messages must wrap cleanly without clipping or overlapping modals.

Do not use tiny error indicators. Keep spacing between inputs and messages clear so users know which field an error belongs to. With multiple fields, keep visual order aligned with DOM order.

When using a sign-in modal, trap focus inside the modal while open, provide an accessible dialog name, allow closing via keyboard per design, and return focus to the trigger control on close. Never auto-open modals on page load without user intent.

## Do Not Turn Security Challenges Into Insurmountable Barriers

Visual or audio CAPTCHAs can be inaccessible to some users. If a system requires an extra challenge due to sign-in risk, provide alternatives such as registered-device verification, passkeys, MFA, or an identity-verified support flow.

Never make puzzles relying solely on color, drag-and-drop, audio recognition, or overly tight time limits the sole verification path. Challenges need clear instructions, error feedback, and controlled retry options.

Rate limiting should also avoid hard-locking accounts based on a single source. Legitimate users can be locked out if someone intentionally exhausts attempt limits. Messages should explain safe ways to continue without exposing detailed anti-abuse thresholds.

## Testing Accessibility for Password Forms

Do not rely solely on automated scanners. Combine code audits, keyboard testing, screen reader testing, zoom testing, and user testing where possible.

### Testing Matrix

| Scenario | How to Test | Expectation |
|---|---|---|
| Field labels | Navigate each input with a screen reader | Correct label, field type, and required state announced |
| Password instructions | Focus the new-password field | Instructions linked via `aria-describedby` are announced |
| Validation errors | Submit form with invalid data | Errors announced, bound to the right field, and actionable |
| Keyboard navigation | Use only `Tab`, `Shift+Tab`, `Enter`, `Space` | Every control reachable in logical order |
| Focus after error | Submit form with multiple errors | Focus moves to summary or error field as designed |
| Show/hide button | Activate via keyboard and screen reader | Accurate name/state, focus retained, value intact |
| Password manager | Autofill username and password | Populates matching fields via `autocomplete` |
| Paste | Paste a long password | Not blocked or unexpectedly altered |
| Unicode | Enter Vietnamese diacritics, emoji, and spaces | Server creates and verifies using identical rules |
| Zoom/reflow | Zoom to 200% and test narrow viewports | No lost content or broken functionality |
| Contrast | Inspect labels, errors, focus, and disabled states | Text and states have sufficient distinction |
| Screen reader live region | Submit form and receive dynamic error | Message read once at the right time |
| Timeout/session expiry | Let session expire while form is open | Clear notice and next steps shown |
| Rate limit | Submit repeatedly in test environment | Clear wait message without leaking account existence |
| KDF internal error | Simulate timeout or malformed verifier | Not confused with wrong password and never skips verification |

### Manual Keyboard Testing

A simple walkthrough:

1. Load the page without touching the mouse.
2. Press `Tab` to step through every control.
3. Verify focus indicators on every input, button, and link.
4. Use `Shift+Tab` to move backward.
5. Enter data and submit using `Enter` or `Space` as appropriate.
6. Trigger validation errors and inspect focus, messages, and field links.
7. Toggle show/hide password via keyboard.
8. Verify password manager or paste works where supported.
9. Open/close modals or challenges and confirm focus is managed properly.

### Screen Reader Testing

Test at minimum on browser and assistive technology pairings suited to target platforms—for example, NVDA with Firefox/Chrome on Windows, VoiceOver with Safari on macOS/iOS, and TalkBack with Chrome on Android.

Listen specifically for:

- Form name and headings.
- Labels, instructions, and required states.
- Errors after submission.
- Show/hide password button state.
- Rate-limit or service-error messages.
- Submission status and success outcome.
- Links to invalid fields and focus location after activation.

Results can vary across versions. Record OS, browser, screen reader version, and reproduction steps so developers can fix the root cause.

## Example: Accessible Password Change Form With Errors

The following example illustrates a new-password field with a label, instructions, error message, `autocomplete`, and show/hide button. JavaScript demonstrates display toggling only; security validation must still run on the server.

~~~html
<form id="change-password" action="/password/change" method="post">
  <div>
    <label for="current-password">Current password</label>
    <input
      id="current-password"
      name="current_password"
      type="password"
      autocomplete="current-password"
      required
    >
  </div>

  <div>
    <label for="new-password">New password</label>
    <p id="new-password-help">
      Use a long, unique password. You can paste from a password manager.
    </p>
    <input
      id="new-password"
      name="new_password"
      type="password"
      autocomplete="new-password"
      aria-describedby="new-password-help new-password-error"
      required
    >
    <p id="new-password-error" hidden></p>
    <button
      type="button"
      id="toggle-new-password"
      aria-controls="new-password"
    >
      Show password
    </button>
  </div>

  <button type="submit">Update password</button>
  <p id="form-status" aria-live="polite"></p>
</form>
~~~

JavaScript example:

~~~javascript
const passwordInput = document.getElementById("new-password");
const toggleButton = document.getElementById("toggle-new-password");

toggleButton.addEventListener("click", () => {
  const willShow = passwordInput.type === "password";

  passwordInput.type = willShow ? "text" : "password";
  toggleButton.textContent = willShow ? "Hide password" : "Show password";
});
~~~

The example uses dynamic action labels: "Show password" and "Hide password", so `aria-pressed` is omitted. If using a toggle-button pattern instead, keep the name fixed and update `aria-pressed` rather than renaming it. Never mix both patterns inconsistently.

When the server returns validation errors, the client can populate `new-password-error`, remove `hidden`, and set `aria-invalid="true"`. Once fixed, remove `aria-invalid` and clear the error text. Never put password values into `form-status`, logs, or analytics.

## Common Accessibility Mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Using placeholders instead of labels | Users lose field context when typing or using screen readers | Use directly bound `<label>` elements |
| Blocking paste | Hinders password managers and motor-impaired users | Allow paste and autofill |
| Setting `autocomplete="off"` on passwords | Prevents password managers from recognizing fields | Use `current-password` or `new-password` |
| Indicating errors only via border color | Colorblind and screen reader users miss errors | Add text messages and `aria-describedby` |
| Icon-only show password button | Lacks clear accessible name | Add accessible name and state |
| Show password button defaults to submit | Clicking submits the form accidentally | Set `type="button"` |
| Positive `tabindex` values | Unpredictable focus order | Preserve natural DOM order |
| Removing focus outlines | Keyboard users lose track of position | Design high-contrast focus indicators |
| Dynamic errors not announced | Screen reader users do not know submission failed | Use purposeful error summaries or live regions |
| Clearing passwords on any error | Forces re-entry and encourages weaker secrets | Handle sensitive fields per policy; keep valid non-sensitive fields |
| CAPTCHA with no accessible alternative | Users cannot complete authentication | Provide alternative verification methods |
| Testing accessibility with scanners alone | Misses focus, messaging, and real interaction bugs | Combine automation, keyboard, screen reader, and user testing |

## Pre-Release Checklist

- [ ] Every field has a visible label properly bound to its input.
- [ ] Instructions and errors are linked via appropriate accessibility attributes.
- [ ] Every flow can be completed using keyboard alone.
- [ ] Focus indicators are clearly visible and unobscured.
- [ ] Focus after errors is managed deliberately.
- [ ] Errors are communicated via text, not solely by color or icons.
- [ ] Show/hide password buttons have accurate names, state, and keyboard behavior.
- [ ] Password managers, paste, and `autocomplete` are supported.
- [ ] Long passwords, Unicode, and whitespace are handled consistently.
- [ ] Sign-in errors do not leak whether an account exists.
- [ ] KDF errors are distinguished from password mismatches.
- [ ] Passwords, hashes, salts, peppers, and tokens are never logged or displayed.
- [ ] Forms remain usable under zoom and narrow viewports.
- [ ] Messages are compatible with screen readers and localization.
- [ ] CAPTCHAs and challenges offer accessible alternatives.
- [ ] Registration, sign-in, password change, and reset flows are tested on target devices.

## Self-Check

**1. Why can't a placeholder replace a label?**

Placeholders typically disappear on input, often have low contrast, and do not provide a persistent label for users. Labels must be directly bound to fields so users and assistive technologies understand input purpose.

**2. Which autocomplete values should be used for sign-in passwords vs. new passwords?**

Use `current-password` for existing passwords and `new-password` for passwords being created or changed. For identifiers, use `username`; for OTP codes, `one-time-code` can be used.

**3. When displaying errors, why shouldn't you only turn the input border red?**

Color alone cannot convey errors to all users. Text content bound to the field and announced to screen readers is required.

**4. What characteristics must a show password button have?**

A clear accessible name, keyboard operability, `type="button"`, consistent state updates, and preserved focus. Changing input `type` must keep the entered value intact.

**5. Why must paste and password managers be allowed?**

They help users adopt long, unique passwords, reduce typing errors, and assist users with motor impairments. Blocking paste increases friction without improving password hashing security.

**6. If the KDF times out, what message is appropriate?**

A temporary service unavailability or busy message with guidance to try again. A timeout does not prove the password is wrong and must never lead to bypassing verification.

**7. Should you announce "account does not exist" to screen reader users for extra clarity?**

No. Account privacy must be protected for all users. Use the same generic response for non-existent accounts and wrong passwords, while providing helpful next steps such as recovery links.
