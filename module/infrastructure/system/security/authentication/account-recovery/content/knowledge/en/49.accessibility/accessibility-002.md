# Screen reader recovery flow

## 1. Purpose of a screen reader recovery flow

Screen reader users need to know which step they are on, which control is currently selected, whether the previous request has returned a result, and how to proceed when an authentication method is lost. This information must come through page structure, control labels, focus, and status announcements; changing color or showing an icon alone is not enough.

In account recovery, an inaccessible step can cause users to think a code is wrong, press resend repeatedly, or turn to untrusted support channels. The design must simultaneously achieve two goals:

- Users can independently perform permitted actions using a keyboard and assistive technology.
- The server still verifies evidence, enforces attempt limits, validates tokens, and decides recovery authorization.

A screen reader is a way of interacting with the UI, not proof of identity. MFA must not be waived, verification skipped, or a login session granted simply because a user uses assistive mode.

Running example: Lan lost the device containing her passkey, is using a screen reader on another computer, and still has a registered backup method. The flow must help Lan find that method, complete verification, and understand what happens to old sessions and devices.

## 2. Representing the journey as clear steps

Each page or screen needs a primary heading describing the current action. For flows with multiple branches, avoid announcing a fixed total step count when the system does not yet know whether additional verification will be needed.

| State | Content the user needs to receive | Next action |
| --- | --- | --- |
| Start | "Account recovery", identifier information to enter | Submit request |
| Waiting for instructions | Neutral response and how to check the registered channel | Open instructions or choose help |
| Choose method | Valid options at the current stage | Select a method |
| Enter evidence | Code label, format, and validity conditions | Verify |
| Unable to verify yet | Actionable error, expiration status, or attempt limit | Fix code, request new code, or switch branch |
| Reset | Exact information about the password or method about to be replaced | Confirm change |
| Complete | Applied changes and actual session policy | Sign in again or continue per policy |

A pre-verification response can be: "If the information matches an account, instructions will be sent through the registered channel." Do not read out the account holder's name, full email, or list of devices not yet authorized for disclosure. Content hidden with CSS or ARIA labels must follow the same disclosure boundaries as visible content.

## 3. Structuring forms so users can find and understand them

Prefer semantic HTML elements: headings for titles, `main` for main content, `form` for forms, `label` for input fields, and `button` for actions. Associate labels with `for` and `id`; placeholders are only secondary hints. This is the foundation described in the [W3C WAI tutorial on form labels](https://www.w3.org/WAI/tutorials/forms/labels/).

For method selection, use a radio group with `fieldset` and `legend`, such as "Choose a verification method." Each option's label should state its meaning clearly: "Use a saved backup code" is easier to understand than "Method 2." Only display options permitted by policy at that point.

The following example illustrates entering a six-digit code. The paths and CSRF value are a hypothetical contract; the server must supply real values and handle corresponding security checks.

```html
<main lang="en">
  <h1 id="step-title" tabindex="-1">Enter recovery code</h1>
  <p>The code is 6 digits. You can paste the entire code into one field.</p>

  <section id="error-summary" hidden
           aria-labelledby="error-title" tabindex="-1">
    <h2 id="error-title">Unable to verify code yet</h2>
    <p><a href="#recovery-code">Check the recovery code.</a></p>
  </section>

  <form id="recovery-form" method="post"
        action="/recovery/verify-code">
    <input type="hidden" name="csrfToken"
           value="{{ serverRenderedCsrfToken }}">

    <label for="recovery-code">Recovery code</label>
    <p id="code-help">Enter all 6 digits, including any leading zeros.</p>
    <input id="recovery-code" name="code" type="text"
           inputmode="numeric" autocomplete="one-time-code"
           pattern="[0-9]{6}" maxlength="6" required
           aria-describedby="code-help code-error">
    <p id="code-error" hidden></p>

    <button type="submit">Verify code</button>
    <button type="button" id="resend">Request new code</button>
  </form>

  <p id="recovery-status" role="status" aria-atomic="true"></p>
  <a href="/recovery/other-method">I cannot use this method</a>
</main>
```

Use `type="text"` to preserve leading zeros; `inputmode` only hints at the keypad and does not replace server-side validation. A single input field makes pasting easier than forcing navigation across six separate fields. Do not auto-submit as soon as enough characters are entered; the "Verify code" button gives the user control over when to submit.

## 4. Managing focus on step transitions and errors

Focus is the keyboard interaction point. A screen reader's reading cursor may differ from focus; therefore, calling `focus()` constantly does not guarantee the user understands the UI.

Apply a consistent rule for each type of change:

- When an SPA replaces the entire step after a user action, update the page title and then move focus to the new step's heading once the heading is in the DOM.
- When a submitted form has errors, move focus to the error summary or the invalid field according to the chosen design. The message must indicate how to fix the issue and link to the relevant field.
- When a background change occurs, such as a successful code resend, keep focus on the current control and use a status region to announce it.
- When opening a dialog, place focus inside the dialog; when closing, return focus to the opening control if it still exists.
- When the user goes back a step, preserve appropriate non-sensitive information so they do not have to re-enter everything.

Do not use positive `tabindex` values to force navigation order. `tabindex="-1"` on a heading or error summary allows programmatic focus without adding a permanent Tab stop.

The [W3C WAI guide on form notifications](https://www.w3.org/WAI/tutorials/forms/notifications/) explains announcing results, linking errors to controls, and providing ways to fix them. In this flow, choose an announcement strategy carefully so the same error is not read once by an alert region and then read again due to an immediate focus shift.

## 5. Announcing status without interrupting interaction

Place a `role="status"` region in the page ahead of time and update its content when a result arrives. Announcements should be short and describe the event: "Processed request for a new code. Please check your delivery channel." At stages requiring anti-enumeration protection, keep wording neutral in accordance with the server response contract.

Example handling format errors and background announcements:

```javascript
const form = document.getElementById("recovery-form");
const code = document.getElementById("recovery-code");
const error = document.getElementById("code-error");
const summary = document.getElementById("error-summary");
const status = document.getElementById("recovery-status");

function showCodeFormatError() {
  status.textContent = "";
  error.textContent = "Enter all 6 digits of the recovery code.";
  error.hidden = false;
  code.setAttribute("aria-invalid", "true");
  summary.hidden = false;
  summary.focus();
}

function clearCodeError() {
  code.removeAttribute("aria-invalid");
  error.textContent = "";
  error.hidden = true;
  summary.hidden = true;
}

function announceRequestProcessed() {
  status.textContent =
    "Processed request for a new code. Please check your delivery channel.";
}

form.addEventListener("input", () => clearCodeError());
```

These functions only illustrate UI updates; they do not call APIs, verify codes, or alter recovery authorization. When integrating, only announce results after receiving the corresponding response. Network errors must have their own message, such as "Result not yet received. Please try again"; do not turn a network error into an announcement that a code was sent.

Do not read full codes, new passwords, or tokens through a live region. Do not put `aria-live` on the entire page. If there is a countdown timer, avoid announcing every second; announce at meaningful moments such as when resending becomes available or when the code expires.

While submitting, indicate "Verifying" and block duplicate requests. If using `aria-disabled` to keep focus on the button, the handler must still block activation because this attribute does not disable behavior by itself. The server must independently enforce duplicate-request control and attempt limits, even when JavaScript does not run.

## 6. Expiration, resending codes, and switching methods

Reading content and navigating with assistive technology can take time. The UI needs to explain time limits in easy-to-find text and provide an exit path if the user cannot finish in time.

When a code expires, announce "The code is no longer valid. You can request a new code." Keep paths to other methods and help available; do not simply lock the form and leave users guessing. Rate-limit cases must be distinguished from format errors, while still avoiding disclosure of unauthorized account information.

Expiration and validity are decided by the server. Browser timers only assist display. If policy dictates that a new code invalidates the previous one, explain that after the resend response. Do not automatically extend tokens or waive attempt limits based on detecting a screen reader.

The alternative method button must appear before the user gets stuck. For Lan, who lost her passkey, requiring verification with that same passkey creates an uncompletable loop. The fallback branch must use policy-approved evidence; manual support also needs its own verification process and abuse controls.

The [WCAG 2.2 explanation on accessible authentication](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html) discusses input support mechanisms such as copy, paste, and account recovery during authentication. Do not forbid pasting codes or block password managers. Simply replacing an image CAPTCHA with an audio clip can still leave memorization and transcription barriers.

## 7. Successful recovery and session control

Completion announcements must come from confirmed server results. Distinguish "backup method verified" from "password changed" and "recovery completed"; these three events may occur at different steps.

The final screen needs to state specifically:

- Which password, passkey, or MFA method was changed.
- Whether the current session can continue to be used or requires signing in again.
- Which old sessions and devices were revoked under policy.
- Whether the user needs to register new backup methods.

If session revocation is still in progress, do not announce "all devices have been signed out." If changing a password does not invalidate old passkeys in the current design, do not describe it as having removed all previous access methods.

Single-use recovery tokens must be checked and consumed on the server using appropriate atomic operations. After completion, going back with the browser Back button must not create an opportunity to reuse the token. On the UI side, the old page should direct the user to the current result or an appropriate restart path.

## 8. Illustrative scenario

Lan opens "Account recovery." The page title helps her confirm she is in the right place, the identifier field has a clear label, and the submit button has a descriptive name.

After the initial request, the system returns a neutral message. At the stage where choosing a method is permitted, Lan chooses "Use a saved backup code." The new step has a focused heading, instructions immediately before the input field, and a single field that allows pasting the entire code.

If the code has an invalid format, the error summary receives focus and its link returns Lan to the exact field. If the server reports the code is no longer valid, the system explains how to continue without reading the code back. Resend notifications appear via the status region without pulling focus away from where Lan is working.

After the evidence is accepted, Lan performs the permitted change. The server confirms completion and handles tokens and sessions per policy; the final screen accurately describes the result along with the next sign-in path.

The decisive factor is a journey that can be completed while the user always understands the current state. HTML semantics, focus, and announcements support interaction; evidence, tokens, and session controls determine access.
