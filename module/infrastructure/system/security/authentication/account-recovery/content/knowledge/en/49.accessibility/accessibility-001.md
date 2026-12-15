# Keyboard recovery flow — Account recovery with a keyboard

An account recovery flow is only usable when the user can complete the entire journey: opening the help page, choosing a method they can still use, receiving and entering evidence, handling errors, resetting credentials, and returning to sign in. A "Continue" button that can receive the Tab key is only one part of that journey.

In the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module, this lesson focuses on how to design that journey for users who have lost their password, MFA, passkey, or authentication device. The examples and conventions below are illustrative design options; they must be combined with each system's identity verification policy.

## 1. Objectives and boundaries

After this lesson, you will be able to:

- Describe the path using Tab, Shift+Tab, and Enter through each recovery step.
- Choose focus placement when switching steps, when errors occur, or when a request completes.
- Design code entry, resending, expiration, and choosing another method without forcing the user to use a mouse.
- Distinguish UI convenience from server-side security decisions.

A **keyboard flow** is the interaction path across interactive elements using a keyboard interface. It also benefits assistive technologies that generate keyboard-equivalent actions. WCAG 2.1.1 sets the requirement for operating functionality through a keyboard, without requiring specific keystroke timings. [W3C: Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)

There are two layers to distinguish:

| Layer | Examples | Responsibility |
| --- | --- | --- |
| On-page controls | Selecting backup codes, entering email, submitting forms | Provide usable HTML elements and focus paths |
| Off-page authentication | Operating system dialogs, presence gestures on a security key | Explain the requirement, allow going back, and provide an appropriate recovery branch if the method is no longer usable |

A web page cannot use JavaScript to bypass the presence requirement of an authenticator. When the user no longer has an appropriate device, the "I cannot use this method" button must lead to a verification process already authorized by the system. Selecting that button alone is not proof of account ownership.

## 2. Building the journey before writing key handlers

Suppose Lan lost the phone containing her MFA app and is using a computer with a keyboard. The following flow shows the decisions that must appear clearly:

```mermaid
flowchart TD
    A["Open recovery page"] --> B["Enter account identifier"]
    B --> C["Generic acknowledgment message"]
    C --> D["Open instructions via appropriate channel"]
    D --> E["Choose still-usable evidence"]
    E --> F["Submit evidence for server verification"]
    F -->|Not yet accepted| G["Explain error and allow continuing"]
    G --> E
    F -->|Eligible under policy| H["Reset permitted credentials"]
    H --> I["Announce result and proceed to sign in"]
    E --> J["No suitable method remaining"]
    J --> K["Identity verification support workflow"]
```

The diagram illustrates product states; it does not mean the system must display the account's MFA list as soon as someone enters an email. Before appropriate evidence is provided, the page should only show general option paths that the user can take.

For each screen, explicitly document four pieces of information:

1. What does the user need to understand before acting?
2. What are the first and last interactive elements?
3. Which action advances the step, goes back, or cancels?
4. After each outcome, from which position does the user continue?

For example, at the backup code entry step, a logical order is: instructions → code input → verify button → choose another method button → support link. Instructions are content to read; they do not need to become a separate Tab stop.

## 3. Focus order and keyboard behavior

Focus order must preserve meaning and operability. For standard forms, the DOM should be ordered according to the reading and action sequence; reordering visual display with CSS easily creates a confusing Tab path. This is how to apply the principle of [W3C: Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html).

| Element | Preferred implementation | Required behavior |
| --- | --- | --- |
| Navigate to another page | `<a href="…">` | Tab to link, Enter opens destination |
| Submit data for verification | `<button type="submit">` inside `<form>` | Submit via button or form submission via Enter |
| Expand explanation section | `<button type="button">` | Activatable with Enter or Space |
| Choose one method in a group | Radios inside `<fieldset>` with `<legend>` | Use native keyboard behavior of radio groups |
| Start of new step content | Heading with `tabindex="-1"` when needed | Receives programmatic focus without adding a Tab stop |
| Inactive region | `hidden`, or appropriate inertness mechanism | Prevent users from Tabbing into buttons from an old step |

Implementation conventions for this lesson:

- Avoid positive `tabindex` values such as `1`, `2`, `3`. When adding a "Resend" button, a manual index sequence easily breaks.
- Do not turn a `<div>` into a button solely with `onclick`. Native buttons already provide much of the needed behavior.
- Do not intercept Tab across the entire page. Complex components can manage keys within their own scope.
- Do not automatically advance a step when the user merely focuses an option.
- Do not capture Enter at the `document` level to call a verification API. That behavior can accidentally submit forms or cause difficulties when typing with an input method editor (IME).
- "Back", "Resend", and "Show password" buttons inside a form must declare `type="button"` if they are not submit actions.

The Tab path should be short and meaningful. Putting `tabindex="0"` on every paragraph forces users through dozens of stops before reaching the input field.

## 4. Focus must be visible and not obscured

Users who look at the screen without using a mouse need to know the current point of interaction. The focus indicator must remain visible long enough to track position. [W3C: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)

CSS example:

```css
:focus {
  outline: 3px solid #174ea6;
  outline-offset: 3px;
}

input,
button,
a,
[tabindex="-1"] {
  scroll-margin-block: 6rem;
}

@media (forced-colors: active) {
  :focus {
    outline-color: Highlight;
  }
}
```

`6rem` is an illustrative margin for a specific layout and must be adjusted based on the actual header and banners. Do not remove the default outline when no replacement indicator exists.

WCAG 2.4.11 at the minimum level requires that an element receiving keyboard focus is not entirely hidden by author-created content. Designs should aim to keep the entire active element clearly visible. [W3C: Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)

On a recovery page, components prone to obscuring focus include cookie banners, sticky support bars, and error banners at the bottom of the screen. Adding scroll margin does not solve every layout; avoid placing the verify button directly behind an overlay.

## 5. Event-based focus rules

Do not call `focus()` after every render. A status update might appear while the user is reading instructions or moving to a support link.

| Event | Recommended design behavior |
| --- | --- |
| Opening a new page | Provide clear title and heading; do not auto-open dialogs or steal focus into an input field |
| User actively advances a step on the same page | Move focus to the new step's heading or an appropriate starting position |
| Submit with multiple field errors | Move focus to the error summary, with links to each field |
| Single invalid field in a short step | May keep or move focus to that field, associating the error via `aria-describedby` |
| Code resend succeeds | Keep focus on the resend button and announce the status |
| Background response arrives after user moved to another area | Announce appropriately; avoid stealing focus back |
| Closing a modal help section | Return focus to the button that opened it if that button still exists |
| Code expires | Explain and provide the next action; do not auto-trigger "Resend" |

When switching steps, make the target content visible before focusing it. Do not attempt to focus a heading that is still `hidden`. When going back, you can return the user to the field they were editing; do not restore old secret codes merely to preserve the screen's appearance.

### Distinguishing focus from announcements

A `role="status"` region helps assistive technologies perceive changes without moving focus. This is the purpose of [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Use the two mechanisms by purpose:

- **User-requested step change:** the new heading provides context orientation.
- **In-place feedback:** messages such as "Processing" or "You can resend now" usually do not need to steal focus.

Do not simultaneously focus content and announce that entire content again via a live region. That approach easily creates duplicate announcements and makes it harder for users to know what just happened.

## 6. Example: submitting a recovery request

The example below illustrates the form, processing state, and transition to an acceptance notice. It does not implement sending email or verifying accounts.

Assumed API contract:

- `POST /account-recovery/request` receives form data.
- The server returns `202` for any syntactically valid request accepted by the system, regardless of whether the account exists.
- Rate-limiting policy is enforced on the server and does not let responses reveal whether an account exists.
- The CSRF token is rendered by a server template; the placeholder string in the example must be replaced with a valid value and escaped appropriately.

```html
<main>
  <h1>Account recovery</h1>

  <form id="request-form"
        action="/account-recovery/request"
        method="post"
        aria-labelledby="request-title">
    <h2 id="request-title">Get recovery instructions</h2>

    <input type="hidden"
           name="_csrf"
           value="{{CSRF_TOKEN}}">

    <label for="recovery-email">Account email</label>
    <p id="email-help">
      Enter the email you used. We will provide next steps
      if the information matches.
    </p>
    <input id="recovery-email"
           name="email"
           type="email"
           autocomplete="username"
           aria-describedby="email-help"
           required>

    <button id="send-request" type="submit">
      Get instructions
    </button>
  </form>

  <section id="accepted-panel"
           aria-labelledby="accepted-title"
           hidden>
    <h2 id="accepted-title" tabindex="-1">
      Request received
    </h2>
    <p>
      If the information matches, you will receive instructions through your registered channel.
      You can also view recovery help options.
    </p>
    <a href="/account-recovery/help">View recovery help</a>
    <a href="/login">Back to sign in</a>
  </section>

  <p id="request-status" role="status" aria-atomic="true"></p>
</main>

<script>
  const form = document.querySelector("#request-form");
  const sendButton = document.querySelector("#send-request");
  const acceptedPanel = document.querySelector("#accepted-panel");
  const acceptedTitle = document.querySelector("#accepted-title");
  const status = document.querySelector("#request-status");
  let pending = false;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (pending || !form.reportValidity()) {
      return;
    }

    pending = true;
    form.setAttribute("aria-busy", "true");
    sendButton.setAttribute("aria-disabled", "true");
    status.textContent = "Processing request.";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        credentials: "same-origin",
        headers: { Accept: "application/json" }
      });

      if (response.status !== 202) {
        status.textContent = response.status === 429
          ? "You are sending too many requests. Please try again later."
          : "Unable to accept the request yet. Please try again.";
        return;
      }

      const focusWasInForm = form.contains(document.activeElement);

      acceptedPanel.hidden = false;
      form.hidden = true;

      if (focusWasInForm) {
        status.textContent = "";
        acceptedTitle.focus();
      } else {
        status.textContent = "Request received.";
      }
    } catch {
      status.textContent =
        "No response received. Check your connection before trying again.";
    } finally {
      pending = false;
      form.removeAttribute("aria-busy");
      sendButton.removeAttribute("aria-disabled");
    }
  });
</script>
```

The example keeps the button in the focus order using `aria-disabled` instead of using the `disabled` attribute while waiting for a response. **`aria-disabled` only describes state; it does not block actions on its own.** The `pending` variable is what prevents duplicate submissions in this browser. The server must still handle deduplication and anti-abuse independently.

The status region sits outside the form that has `aria-busy` so status announcements do not depend on a busy region. Focus movement only occurs if current focus is still inside the submitted form. If the user has moved elsewhere, the code does not pull them back.

If JavaScript does not run, the server must return an HTML page with a usable title, heading, and response content. A JSON-only endpoint does not provide that fallback. A project can use a separate HTML route or content negotiation.

Do not render arbitrary error messages from the backend directly with `innerHTML`. The messages displayed in the example are application-controlled strings.

## 7. Entering OTP and backup codes

A single input field usually helps users paste the full code, fix mistakes, and move the cursor more easily than six boxes with auto-advance focus logic. If designing multiple boxes, the implementation team must handle pasting, deletion, mid-string editing, labels, and assistive technologies; visual decoration should not alter user control.

Example for a **six-digit one-time numeric code in a hypothetical product**:

```html
<label for="verification-code">Verification code</label>
<p id="code-help">
  Enter or paste all 6 digits, including leading zeros.
</p>
<input id="verification-code"
       name="code"
       type="text"
       inputmode="numeric"
       autocomplete="one-time-code"
       pattern="[0-9]{6}"
       maxlength="6"
       aria-describedby="code-help"
       required>
<button type="submit">Verify code</button>
```

The six-digit length here is an assumption of the example, not a recommendation for all recovery codes. Format and length must match the evidence type issued by the server.

Key decisions to keep clear:

- `type="text"` preserves leading zeros; `inputmode="numeric"` only suggests a numeric keypad and does not validate data.
- Alphanumeric backup codes do not use the same numeric-only constraint. Update labels and instructions to match the exact code type.
- Allow copy, paste, and appropriate autofill mechanisms; do not record codes in analytics, keyboard event logs, or support messages.
- Entering the full length does not mean the user has consented to submit. The verify button keeps submission control with the user.
- Format errors can be explained directly at the field. Whether a code is valid, expired, or already used must come from the server.

WCAG 3.3.8 also addresses authentication using alternative information for account recovery. Supporting paste and password managers can reduce memorization and transcription demands. Do not assume that "can be typed on a keyboard" solves all authentication barriers. [W3C: Accessible Authentication](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)

## 8. Errors must lead to the next action

A message saying "An error occurred" does not tell the user what to fix. For format errors, be specific: "Enter all 6 digits." For secret verification outcomes, the application can use a generic message: "The code is invalid or can no longer be used. You can try again or choose another method."

When using an error summary:

1. Include a heading such as "Information needs checking".
2. List links to the fields that need fixing.
3. Set `aria-invalid="true"` on invalid fields.
4. Associate the error text with `aria-describedby` alongside related instructions.
5. Clear the error state when the field is corrected or when an appropriate new verification result arrives.

Using red color alone to indicate an error makes information hard to perceive. Clear text associated with the right field is needed.

Do not reveal identity through focus branching. For example, an existing account advances to the MFA step while a nonexistent account stays on the email field: even if the message text is identical, the page structure reveals a difference. In this lesson's approach, the identifier submission phase uses the same public UI state; personalized information only appears in an authorized context.

## 9. Expiration and resending without creating a race

Users may need to switch windows to retrieve a code, open a password manager, or operate the computer via assistive tools. Designing a screen that starts an urgent countdown the moment it appears creates an extra barrier.

Distinguish between:

| Time type | Meaning | Design decision |
| --- | --- | --- |
| UI display duration | User is reading or filling out a form | Give enough time and consider appropriate adjustment mechanisms |
| Recovery secret lifetime | Window in which the token or code is accepted by the server | Server validates; UI does not extend it on its own |
| Resend cooldown | Limits issuing new requests | Display and explain; the server remains the decision authority |

WCAG 2.2.1 specifies ways to handle time limits and several exceptions. Do not assume every security-related timeout falls under the "essential" exception; each limit must be evaluated individually. Adding a resend button alone does not prove compliance with this criterion. [W3C: Timing Adjustable](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html)

Product approach for the example:

- If displaying a timer, use server timestamps for display; do not rely on the user's system clock to make decisions.
- Do not have a live region announce every second. Announce meaningful transitions, such as when resending becomes available or when the code is no longer usable.
- On expiration, preserve explanatory context and provide a button to request a new code or choose another branch.
- Resending is an explicit user action, not a background loop.
- If resending invalidates the old code, announce "Use the latest code" after the corresponding result.
- If the user switches methods while a request is in flight, ignore the stale response in the UI. The server must still bind requests to the correct transaction.
- If extending the form-filling session is allowed, doing so does not automatically extend the validity of the secret code.

"You can try again" must reflect actual capability under policy, not a promise that every resend request will be accepted immediately.

## 10. Modals, CAPTCHA, and support paths

A sequential recovery page is usually easier to follow than multiple nested modals. If using a modal to explain a method:

- When opened, move focus to an appropriate position inside the dialog.
- Keep Tab and Shift+Tab within the open modal.
- Provide a close button and Escape key behavior.
- When closed, return focus to the trigger element or a sensible position if that element has disappeared.

These are the behaviors in [W3C APG: Modal Dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/). Keeping focus inside a modal with a way to close it differs from trapping the user in an inescapable region.

If the system uses an anti-abuse challenge, users need an operable interaction path. A drag-and-drop or image-selection challenge does not become usable merely by adding ARIA labels. Support channels must also have an accessible path; a "Call support" link may not suffice for users who cannot use voice calls.

In the module's design, the support branch routes the request into a controlled verification workflow. Staff must not bypass evidence merely because a user reports operational difficulties. The product must prepare accessible options that still meet the required assurance level.

## 11. Keeping security boundaries throughout the journey

At the foundational layer, OWASP recommends consistent acceptance responses, protection against excessive requests, and random, single-use recovery secrets with expiration. These decisions belong to the server. [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

For the UI in this lesson, the contract between frontend and backend can be expressed as follows:

| UI action | What the UI can do | What the UI must not conclude on its own |
| --- | --- | --- |
| User submits email | Report acceptance or appropriate technical error | The account belongs to the sender |
| User selects backup code | Show the corresponding form | The user has passed MFA |
| User enters full code | Allow submitting verification request | The code is correct or unused |
| User clicks "Need more time" | Ask the server to process timing policy | The token has been extended |
| Show new credential setup step | Guide the permitted action | All account changes are allowed |
| Show completion result | Explain status and next sign-in step | A JavaScript variable has created a login session |

Modifying DOM content, Tabbing past a step, or calling APIs directly must not alter authorization conditions. If the backend rejects a state transition, the frontend must display that result in a way that allows continuing action.

For accounts suspected of compromise, the ending must also handle sessions and compromised methods according to system policy. The screen should explain the relevant outcomes so users do not assume changing one password automatically resolves every risk.

## 12. Scenarios to clarify the design

The following scenarios serve as examples for discussing requirements when building the flow:

| Scenario | Expected behavior |
| --- | --- |
| User navigates by Tab from start to end | Can find all required actions, see focus, and have a way back |
| Enters malformed email and presses Enter | Guided to fix the field; does not submit invalid request |
| Presses submit repeatedly on slow network | Clear busy state; does not spawn a flood of tasks just because UI received multiple keystrokes |
| Moves to help link while waiting | Background response does not steal focus back |
| Pastes code starting with 0 | Value does not lose leading zero; can be reviewed before submitting |
| Code expires while user is reading instructions | Informed and given a path to request a new code; not pushed to an unclear step |
| No longer has MFA device | Can open alternative branch by keyboard and continue according to verification policy |
| Opens then closes help modal | Focus returns to a meaningful position |
| Response from old step arrives after switching methods | Does not overwrite current screen or authorize the wrong transaction |
| Completes recovery | Understands which changes took effect and what the next action is |

A good flow helps users always answer three questions: **Where am I? What is the system waiting for? What can I do next?** The keyboard path, response content, and server state must consistently answer those questions together.
