# Error announcement: accessible error notifications in account recovery

During account recovery, a message saying "An error occurred" is usually not enough for users to proceed. Users need to know which action did not complete, which input needs fixing, and what safe options remain. Screen reader users also need to be informed that the UI has just changed, even when focus remains on the submit button.

Within the scope of SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, **error announcement** is how errors and state changes are conveyed to users through text, HTML semantics, assistive technologies, and focus flow. It relates to password reset requests, code verification, using recovery links, MFA recovery, and choosing alternative methods when a passkey or device is lost.

An appropriate design must simultaneously maintain three properties:

- The user perceives and understands the problem.
- The user has an actionable next step.
- The announcement does not disclose account information or weaken recovery conditions.

## 1. Separating error content from how it is announced

There are two distinct decisions when a request fails.

**What content is permitted to be displayed** depends on the verification state of the flow. For instance, an email format error can be phrased specifically before verification; whether an account has MFA enabled generally should not appear just because someone enters an email.

**How that content is announced** depends on the interaction context. An error on an input field needs to be associated with that field. A background response may need a live region. A step that cannot continue may need to move focus to an explanation section.

The frontend should not turn every internal error code directly into a user message. The server must determine the public outcome category; the UI maps that category to appropriate wording, placement, and actions.

For example, the internal detail "account not found" must not become "This email is not registered," even if that sentence is presented with accessible HTML.

## 2. Writing actionable messages

A helpful message usually answers three questions: what just happened, how it affects the current step, and what the user can do next.

| Situation | Example message | Accompanying action |
| --- | --- | --- |
| Blank email | "Enter an email address to continue." | Link or focus back to email field |
| Malformed email | "Enter an email in the format name@example.com." | Preserve entered data for editing |
| Recovery request accepted | "If the information matches an eligible account, recovery instructions will be sent through the registered channel." | Instructions to check messages and retry options per policy |
| Code not accepted | "Unable to verify this code. Check the code entered or request a new one." | Code input field and request-new-code button |
| Link no longer usable | "Cannot continue with this link. Start a new recovery request." | Restart link |
| Request rate-limited | "You cannot try again right now. Try again after the displayed wait time." | Publicly permitted timestamp or wait duration from server |
| Connection lost | "Could not confirm the request result. Check your connection before trying again." | Controlled retry |

The sentences in the table are design examples, not a mandatory message set for every system. "Code not accepted" may need to combine multiple causes to avoid exposing internal state.

Avoid blaming phrases such as "You entered the wrong code repeatedly" or "You lost your device." Users may have motor, cognitive, or visual impairments, or be under stress from being locked out of their account.

Do not use red color, icons, or sound as the sole indicator. Descriptive error text is required. A decorative icon can be hidden from assistive technologies with `aria-hidden="true"` when adjacent text fully conveys the meaning.

## 3. Choosing announcement mechanisms by situation

### 3.1. Errors tied to an input field

For an error on a single field:

1. Keep the field label clear.
2. Place the message close to the field.
3. Associate the message with the field using `aria-describedby`.
4. Set `aria-invalid="true"` once the data is determined to be invalid.
5. When the error is resolved, remove the invalid state and update description associations.

`aria-describedby` ensures the user receives the description when accessing the field; it is not a mechanism that guarantees every asynchronous change is spoken immediately. Nor does `aria-invalid` provide correction instructions on its own.

Example:

```html
<label for="recovery-email">Email address</label>
<p id="recovery-email-help">
  Enter the email address you use for your account.
</p>
<input
  id="recovery-email"
  name="email"
  type="email"
  autocomplete="email"
  required
  aria-invalid="true"
  aria-describedby="recovery-email-help recovery-email-error"
>
<p id="recovery-email-error">
  Enter an email in the format name@example.com.
</p>
```

When there are multiple errors, a summary at the top of the form helps users grasp the scope of issues and jump back to each field. For a form with only one invalid field after submission, moving focus to that field can also be a reasonable choice. The [W3C WAI](https://www.w3.org/WAI/tutorials/forms/notifications/) form guide demonstrates combining error descriptions and focus with input fields.

### 3.2. Status updates that do not need to interrupt interaction

Use `role="status"` for information such as processing progress or request acceptance results. This role has `polite` live region semantics: assistive technologies can announce updates at an appropriate pause rather than interrupting what is currently being read. According to [WAI-ARIA 1.2, status role](https://www.w3.org/TR/wai-aria-1.2/#status), status updates should not automatically move focus into this region.

```html
<p id="recovery-status" role="status" aria-atomic="true"></p>
```

Creating an empty status region when building the UI and then updating its content provides a stable announcement point. Avoid repeatedly creating and destroying live regions on every render.

Text must remain available long enough for the user to read it again. A toast that disappears after a few seconds should not be the only place containing an error or the next step.

### 3.3. Announcements needing immediate attention

`role="alert"` is reserved for important information requiring immediate attention, such as when the open recovery step has just been invalidated and the user must stop their current action. This role has an `assertive` announcement level; it does not manage focus on its own. See [WAI-ARIA 1.2, alert role](https://www.w3.org/TR/wai-aria-1.2/#alert).

Do not use alerts for every character typed, every format check, or every countdown second. Rapid-fire alerts can prevent users from hearing the full information they need.

If a dialog forces a user choice, that is a separate interaction pattern with an accessible name, initial focus, and keyboard navigation. Putting `role="alert"` on a container holding buttons does not automatically produce proper dialog behavior.

### 3.4. Focus and live regions must coordinate

You can choose one of two approaches for a primary update:

- **Keep focus, announce via live region:** appropriate when the user can continue from their current position.
- **Move focus intentionally:** appropriate after submitting a form with errors or when the current step is no longer available.

If focus has already been moved to the error summary heading, do not simultaneously repeat that exact content through an alert region. Duplicate reading can confuse users into thinking there are more errors or cause them to miss the required action.

Do not move focus while the user is merely typing or when a delayed background response arrives. Focus shifts must correspond to actions and states the user is actively interacting with.

## 4. Maintaining security boundaries across all announcement channels

Before account control is verified, announcements can become an account enumeration tool if they differ based on existence, lock status, MFA methods, or registered devices.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent responses for existing and nonexistent accounts, while avoiding response timing differences that could be used to enumerate accounts.

Apply this principle to both visible text and content received by assistive technologies. Two visually identical screens can still leak information if one has `aria-label="Account not found"` or adds a hint for a specific MFA method.

In a secure recovery design:

- Do not include full email addresses, phone numbers, recovery codes, tokens, or URLs containing tokens in announcement regions.
- Do not display stack traces, provider names, or internal error codes that can distinguish account states.
- Do not claim "Email sent" if the UI only knows the request was accepted.
- Only present alternative method choices permitted by the current step's policy.
- Do not treat clicking "I cannot read the code" as sufficient evidence to bypass verification.

Accessibility changes how users receive instructions and perform actions. The conditions proving control over an account are still governed by the recovery mechanism.

Neutral wording alone is not enough to prevent account enumeration. HTTP status codes, response structures, and server-side behavior must be designed alongside policy; the frontend cannot fix an API that exposes sensitive reasons publicly.

## 5. UI announcement implementation pattern

The example below specifically illustrates presenting and announcing errors for an email field. The code sends no network requests and performs no identity verification. The application's API layer can invoke these presentation helpers after receiving a server-determined public outcome.

```html
<form id="recovery-form" novalidate>
  <section id="error-summary" hidden>
    <h2 id="error-heading" tabindex="-1">Email address needs checking</h2>
    <p><a id="email-error-link" href="#recovery-email"></a></p>
  </section>

  <label for="recovery-email">Email address</label>
  <p id="email-help">Enter the email you use for your account.</p>
  <input
    id="recovery-email"
    name="email"
    type="email"
    autocomplete="email"
    required
    aria-describedby="email-help"
  >
  <p id="email-error" hidden></p>

  <button type="submit">Continue recovery</button>
</form>

<p id="recovery-status" role="status" aria-atomic="true"></p>

<section id="recovery-problem" hidden>
  <h2 id="recovery-problem-heading" tabindex="-1"></h2>
  <p id="recovery-problem-detail"></p>
</section>
```

```javascript
const form = document.querySelector("#recovery-form");
const email = document.querySelector("#recovery-email");
const inlineError = document.querySelector("#email-error");
const summary = document.querySelector("#error-summary");
const errorHeading = document.querySelector("#error-heading");
const errorLink = document.querySelector("#email-error-link");
const statusRegion = document.querySelector("#recovery-status");
const problem = document.querySelector("#recovery-problem");
const problemHeading = document.querySelector("#recovery-problem-heading");
const problemDetail = document.querySelector("#recovery-problem-detail");

function clearEmailError() {
  email.removeAttribute("aria-invalid");
  email.setAttribute("aria-describedby", "email-help");
  inlineError.hidden = true;
  inlineError.textContent = "";
  summary.hidden = true;
}

function showEmailError(message) {
  statusRegion.textContent = "";
  inlineError.textContent = message;
  inlineError.hidden = false;
  email.setAttribute("aria-invalid", "true");
  email.setAttribute("aria-describedby", "email-help email-error");

  errorLink.textContent = message;
  summary.hidden = false;
  errorHeading.focus();
}

function showAcceptedRequest() {
  problem.hidden = true;
  statusRegion.textContent =
    "If the information matches an eligible account, " +
    "recovery instructions will be sent through the registered channel.";
}

function showBlockingProblem(title, detail, moveFocus) {
  statusRegion.textContent = "";
  problemHeading.textContent = title;
  problemDetail.textContent = detail;
  problem.hidden = false;

  if (moveFocus) {
    problemHeading.focus();
  } else {
    statusRegion.textContent = title + ". " + detail;
  }
}

errorLink.addEventListener("click", (event) => {
  event.preventDefault();
  email.focus();
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  clearEmailError();

  if (email.validity.valueMissing) {
    showEmailError("Enter an email address to continue.");
    return;
  }

  if (email.validity.typeMismatch) {
    showEmailError("Enter an email in the format name@example.com.");
    return;
  }

  // Integration point with the application's API layer.
  // Only call showAcceptedRequest when the server confirms acceptance.
  // showBlockingProblem accepts selected public-safe wording.
});
```

The error summary does not have `role="alert"` because the example explicitly moves focus to the heading. Users can read the message and use the link to jump back to the field. Detailed errors are still described when the field receives focus.

`textContent` inserts wording into the DOM as plain text. Do not inject messages from the server directly using `innerHTML`. Avoiding HTML injection does not replace a policy for choosing what content may be made public.

The `moveFocus` parameter is a decision for the interaction orchestration layer. It should only be true when the result still belongs to the current operation and moving the user to the error section is appropriate. This example does not provide a mechanism for determining that in an application with multiple concurrent requests.

## 6. Handling asynchronous states

### Late-arriving responses

Suppose the user submits email A, then edits it to email B and submits again. The result for A arrives after the result for B. If the UI announces A's message or shifts focus based on A, the user may follow instructions for the wrong context.

The orchestration layer should tag each request with an identifier for the attempt and recovery step. Before updating the UI, match the result against the active attempt. An outdated response must not overwrite the content of a new step.

Canceling waiting in the browser does not prove the server operation was canceled. On timeout, the message should state that the result could not be confirmed yet, while applying the system's retry policy to prevent unintended duplicate requests.

### Repeated submissions of the same error

If the exact same error string is reassigned to a live region, do not assume every browser and screen reader combination will read it again. For errors after submission, a focusable summary provides a clear return point.

At the same time, do not append random periods or meaningless strings just to force a screen reader to speak. Output must preserve its meaning and remain readable through normal navigation.

### Processing state

You can display "Processing request" and block duplicate submissions in the action handler. Avoid replacing the entire form with a spinner that causes the focus position to disappear. When a button is disabled, the design must preserve a logical navigation order and provide clear completion feedback.

Data that needs correction should not be cleared on a network error. However, secret codes, tokens, or sensitive data must follow the current step's retention policy and must not be stored in logs or notification history.

## 7. Countdowns, expiration, and alternative methods

Resend cooldown and code validity lifetime are two different concepts. Messages must clarify which one is being referenced, avoiding contextless phrases like "Timed out."

Do not put a timer changing every second inside a live region. Display the timer as regular text, and announce once at meaningful milestones such as "You can request a new code." When a code is no longer accepted, explain how to get a new one; the server remains the authority on validity and expiration.

If the user lost their device or cannot use a method:

- Clearly explain which options the "Use another method" link leads to.
- Keep button names and instructions specific enough to distinguish "Enter backup code" from "Request new code."
- Provide recovery options designed for keyboard and assistive technology use.
- If routing to human support, state how to begin and what information may be provided; do not ask users to send passwords or verification codes to staff.

Do not extend tokens automatically or lower verification requirements simply because a user needs more time to read messages. If the system supports starting over, the UI needs to make that choice clear.

## 8. Progression of a realistic scenario

A screen reader user is recovering an account after losing their phone:

1. The user submits a form with a malformed email. Focus moves to the summary heading, then the link returns them to the field with the error description.
2. After fixing the email and submitting, the status region announces the acceptance result with neutral phrasing. Focus is not pulled away from the ongoing interaction.
3. At the accessible code-entry step, the code is rejected. The UI keeps a message near the field, guiding them to check the code or request a new one per policy.
4. When choosing an alternative method, the UI presents options authorized by the system. It does not disclose additional devices or phone numbers based solely on the entered email.
5. If the user switches steps before an old response arrives, that response does not overwrite content or raise an out-of-context error announcement.

In this progression, accessibility lies in the user always knowing where they are and what they can do next. Security lies in every announcement and option matching the flow's actual verification level.

## 9. Decisions to keep consistent

| Decision | How to apply |
| --- | --- |
| Field error vs. step-wide error | Attach field errors to the input; explain step-wide errors in a separate region |
| Keep focus vs. move focus | Choose based on the current action; avoid speaking the same content twice |
| Routine vs. urgent announcement | Use `status` for routine updates; reserve `alert` for cases requiring immediate attention |
| What content may be made public | Determined by verification state and server policy |
| How the user proceeds next | Keep buttons, links, and specific guidance in readable persistent content |
| Which result is still valid | Match against the current request and step before updating the UI |

Error announcement must be designed as part of the account recovery interaction protocol: publicly permissible content, error placement, reading mechanism, and next action must align at every step.
