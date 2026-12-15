# Recovery form simplicity — Designing a simple recovery form

When losing a password, a phone containing MFA, or a device with a passkey, users are often both anxious and lacking information. A form that requests too much data makes it hard for them to know where to start, which data is truly necessary, and whether they are providing information to the right place.

In the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module, a **simple form** is a form that asks for just enough information for the current decision, explains the next action, and preserves identity verification conditions. Having fewer fields is a means; the ability to complete recovery safely is the goal.

The screens, endpoints, and messages in this article are illustrative design options and need to be combined with the product's recovery policy.

## 1. What should be simplified?

Complexity can be viewed through four sources:

| Source of complexity | Example | Handling direction |
| --- | --- | --- |
| Input data | Asking for email, phone number, full name, and date of birth right from the start | Only require the identifier that the system actually supports at that step |
| Decisions | Showing every method and advanced option at the same time | Present choices matching the state and the level of information allowed to be disclosed |
| Content | Long instructions with many internal terms | State the purpose, required input data, and next action |
| State | Unresponsive button, unclear whether the request has been submitted | Clearly display processing, accepted, or what needs to be fixed |

A three-field form can still be hard to use if the labels are ambiguous. A multi-step flow can still be easy to follow if each step has a clear purpose and does not force the user to redo work unnecessarily.

What needs to be reduced is work that does not help complete the decision. Controls such as evidence verification, attempt limits, or risk evaluation still need to be enforced by the system.

### Example: an overloaded initial form

Suppose the “Account recovery” page requires:

- Account email.
- Phone number.
- Full name.
- Date of birth.
- Old password.
- New password.
- Photo of an identity document.
- New email to use.

The user does not yet know whether they need to change their email, and losing their password is the very reason they opened the page. Collecting everything at once also increases the amount of sensitive data the system must handle.

Each field can be analyzed with the question: **Which decision does the system need this data to make right now?**

| Field | Problem if asked at the first step | Recommended placement |
| --- | --- | --- |
| Account email | Useful if this is a supported identifier | Keep at the intake step |
| Phone number | May not be registered or may no longer be usable | Ask only in the branch where it is actually needed |
| Old password | The user may have forgotten it | Do not turn it into a prerequisite for starting password recovery |
| New password | No authorization to reset yet | Ask after eligibility is met |
| Photo of identity document | Collects sensitive data before the need is clear | Use only in an authorized verification workflow |
| New email | Has not proven control over the account or the new channel | Separate into a verified change |
| Date of birth, full name | Does not by itself prove ownership | Do not use as a shortcut for granting access |

## 2. Splitting the journey by decision

One way to organize it is:

```mermaid
flowchart TD
    A["Receive identifier"] --> B["Generic notice and next guidance"]
    B --> C["Present recovery evidence"]
    C --> D{"Server evaluates"}
    D -->|Insufficient or invalid| E["Explain and offer next action"]
    E --> C
    D -->|Eligible for change| F["Reset permitted credential/info"]
    F --> G["Result notice and sign-in step"]
    B --> H["No suitable channel left"]
    H --> I["Verification support flow"]
    I --> D
```

Each step has one primary responsibility:

1. **Intake:** identify the information the user wants to use to start the request.
2. **Verification:** collect appropriate evidence and wait for the server to evaluate.
3. **Change:** perform only operations within the granted authorization.
4. **Completion:** indicate which change succeeded and what the user needs to do next.

The diagram does not force everyone onto the same branch. Someone who lost their password but still has their email differs from someone who lost both their MFA device and their recovery channel.

Do not write “Only one step left” if the system might require additional verification. When the number of screens is not known in advance, you can use a stage name like “Verify access” instead of a misleading step counter.

Splitting the UI also does not create authorization. A user opening the password reset screen URL directly must still meet the conditions on the backend.

## 3. The first step only asks for data to start

In this example, the product allows starting with the account email. The first screen includes:

- Heading “Account recovery”.
- One short explanatory sentence.
- One clearly labeled email field.
- One request submission button.
- Help and back-to-sign-in links.

Do not write “Email or phone number” if the backend only accepts email. If the product supports multiple identifiers, the label and instructions must accurately reflect that input set.

### HTML example

```html
<main>
  <h1>Account recovery</h1>

  <p id="request-help">
    Enter your account email to get started. If the information matches,
    you will receive instructions via your registered channel.
  </p>

  <form action="/account-recovery/request"
        method="post"
        aria-describedby="request-help">
    <input type="hidden"
           name="_csrf"
           value="{{CSRF_TOKEN}}">

    <label for="account-email">
      Account email (required)
    </label>
    <input id="account-email"
           name="email"
           type="email"
           autocomplete="username"
           autocapitalize="none"
           spellcheck="false"
           required>

    <button type="submit">Get recovery instructions</button>
  </form>

  <p>
    <a href="/account-recovery/help">
      I can no longer use my sign-in method
    </a>
  </p>
  <p><a href="/login">Back to sign in</a></p>
</main>
```

`{{CSRF_TOKEN}}` is a server-template placeholder and must be replaced with a valid value and escaped appropriately for its context. This sample does not implement the backend, send emails, or verify tokens.

A native form preserves keyboard submission behavior without needing to build a fake button. If JavaScript is used to enhance feedback, behavior when scripts or connectivity fail still needs to be defined.

`type="email"` assists with format checking in the browser; it does not prove that the email has an account or belongs to the person entering it. Server-side validation remains mandatory, and the set of supported formats needs to be consistent across layers.

### Labels and instructions

Labels must remain visible while the user is typing. Placeholders such as “Enter email…” disappear once a value is entered, so they are unsuitable as a replacement for the entire label.

WCAG 3.3.2 requires providing labels or instructions when user input is needed. The information should be sufficient to understand what to enter while avoiding making the page hard to read with unnecessary explanations. [W3C: Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html)

In the design of this article, only add format examples if users truly need them. Longer explanations can be placed on a help page, but essential information for the current step must be easy to find right at the form.

## 4. One primary action and clear exit paths

The primary button should describe the immediate outcome the user is requesting:

| Step | Helpful label | Misleading label |
| --- | --- | --- |
| Start request | Get recovery instructions | Complete |
| Submit code to check | Verify code | Sign in now |
| Change password when authorized | Save new password | Continue without clear purpose |
| Request resend | Resend instructions | Create account |
| Finish | Go to sign in | Close without clarity on destination |

Do not place two buttons of equal prominence with different effects, such as “Send code” and “Verify code”, when the user has not yet received a code. Ordering and state should help identify the current action.

Exit paths also need to be clear:

- Go back to the method selection step if possible.
- Return to sign in.
- Open help when a device or contact channel is lost.
- Cancel the request if the workflow supports it.

“Back” must not silently send a new request. “Cancel” in the UI also does not automatically mean the token has been revoked; if revocation is needed, the backend must handle it according to the corresponding contract.

Avoid adding unrelated options such as newsletter sign-ups, surveys, or profile updates at the moment the user is trying to regain access.

## 5. Acceptance messages must be truthful

A common mistake is using the phrase “An email has been sent to your account” right when the user clicks the button, even though the server has not confirmed that.

Generic message sample:

```text
Request received.

If the information matches, you will receive instructions via your registered channel.
You can check your spam folder or view recovery help options.
```

This notice distinguishes **request acceptance** from **confirming account existence** and **email delivery success**.

OWASP recommends consistent responses for existing and non-existent accounts, while also addressing enumeration risks through response timing and excessive requests. [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Illustrative API option for a syntactically valid request:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "state": "REQUEST_ACCEPTED",
  "messageKey": "recovery.request.accepted",
  "nextActions": [
    "VIEW_HELP",
    "BACK_TO_LOGIN"
  ]
}
```

`202` in the example only describes that the request was accepted for processing. It does not prove that a message was sent, verification succeeded, or recovery permission was granted.

Consistency needs to cover multiple UI signals:

- Heading and message content.
- Steps shown or hidden.
- Fields marked with errors.
- Focus position after submission.
- Next actions offered.
- Publicly observable metadata or status codes.

For example, having the same message text while an existing account displays a partially masked phone number can still leak information. Before appropriate evidence is provided, only offer generic options that are allowed to be public.

A generic notice does not mean removing all help. Users still need to know whether they should wait, check their contact channel, or choose another support path.

## 6. Reduce errors with timely guidance

A simple form must also handle cases where the user enters invalid input.

| Situation | Recommended message | Next action |
| --- | --- | --- |
| Email left blank | Enter your account email | Focus the required field |
| Email format not supported | Enter an email in a valid format | Keep the value for editing |
| Connection lost | No response received yet. Check your connection before trying again | Allow retry based on actual state |
| Request rate-limited | You are sending too many requests. Please try again later | Show wait info if available and appropriate help |
| Code not accepted | The code is invalid or no longer usable | Try again or choose another method |
| Transaction no longer usable | This request is no longer valid | Start a new request per policy |

Format errors can be stated specifically because they do not require querying whether an account exists. Avoid turning “account not found” into an email field error at a public step.

WCAG 3.3.1 requires automatically detected input errors to be identified and described in text. Simply turning a border red or reloading the form without explanation does not help the user understand the error. [W3C: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)

### Example of a field in an error state

The following snippet illustrates the rendered state when the email format is invalid; it is not the default state of the form:

```html
<label for="account-email">Account email (required)</label>

<input id="account-email"
       name="email"
       type="email"
       value="{{ESCAPED_SUBMITTED_EMAIL}}"
       autocomplete="username"
       aria-invalid="true"
       aria-describedby="email-help email-error"
       required>

<p id="email-help">Use the email you registered with the service.</p>
<p id="email-error">
  Check the email format, for example ten@example.com.
</p>
```

The retained value must be escaped for the HTML attribute context. Once the error is resolved, remove the `aria-invalid` state and the old message according to the new result.

If there are multiple errors, a summary area with links to each field can help with orientation. For a single field, avoid creating multiple layers of dialogs or messages repeating the same content.

General instructions and field-level instructions should be arranged so users receive them while interacting. `aria-describedby` can associate the appropriate explanation with the control. [W3C WAI: Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/)

## 7. Retain information that needs fixing, do not retain secrets unnecessarily

Forcing users to re-enter their email after every network error increases effort without increasing verification evidence.

Within the same transaction, the entered identifier can be retained so the user can edit or confirm it. However, that does not mean all data needs to be stored persistently.

| Data | Handling in the illustrative design |
| --- | --- |
| Newly entered email | Can be kept within the current form scope, avoid placing it in the URL |
| Currently selected method | Keep if the transaction state still allows it |
| Sent one-time code | Do not store in persistent storage to auto-fill next time |
| New password | Do not log, send to analytics, or save as a draft |
| Photo of identity document | Handle only in branches with a separate need and policy |
| Recovery token | Do not send to behavioral analytics tools or arbitrary support logs |

WCAG 3.3.7 addresses requiring re-entry of information in the same process, while providing exceptions such as security requirements or data that is no longer valid. This criterion should not be cited to automatically copy all secrets. [W3C: Redundant Entry](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html)

For example, requiring confirmation of a new password needs to be evaluated based on the product's design and policy. Do not conclude that every confirmation step is redundant just because it increases the number of input boxes.

When a user switches to recovering a different account, information specific to the previous transaction must be clearly separated. Do not automatically attach an existing code or evidence to a new identifier.

## 8. Only show options matching the permitted level of information

Progressive disclosure is providing details at the moment the user needs them. For recovery, this approach must be tied to information disclosure boundaries.

It can be divided into three groups:

| Context | Information to present |
| --- | --- |
| No suitable evidence yet | General recovery paths and minimum data for intake |
| Server-authorized transaction context present | Options permitted for that specific transaction |
| Eligible for a specific change | Form to perform that change and related consequences |

For example, at a public step, a link “I lost my authenticator device” can open general guidance. It should not automatically query and disclose all authenticators registered to the just-entered email.

At an authorized step, options need understandable names:

- Use a backup code.
- Use another accessible method.
- Continue the verification support flow.

Do not use internal jargon such as “fallback assurance channel” as the sole label. If “backup code” needs explanation, use one sentence describing where the user might have saved the code, and do not ask them to send the code to support staff in an ordinary chat.

A displayed option also does not guarantee the user will be accepted. The server still has to evaluate evidence, risk, and state.

## 9. Verification forms also need to be concise and easy to correct

After the intake step, the user may have to enter a one-time code or a backup code. The goal is to let them put the right evidence in the right place.

Helpful decisions:

- Labels must distinguish a code sent via a contact channel from a saved backup code.
- State the required format when it affects input capability.
- Allow pasting the entire code and using appropriate autofill mechanisms.
- Do not automatically turn entering enough characters into a submit action if the user has not initiated it.
- Do not record code contents in telemetry events.
- Provide a path to choose another method when the current method is no longer usable.

A single code input box is usually easier to paste into and edit than multiple auto-advancing boxes. If multiple boxes are used due to design requirements, pasting, deleting, editing in the middle of the string, labeling, and assistive technology must all be handled completely.

Do not use a numeric-only input for all code types. Backup codes may contain letters, separators, or leading zeros depending on the product's contract. Only normalize what the format permits; do not automatically alter secret contents using rules meant for emails.

Avoid having a form simultaneously ask for “SMS code”, “Authenticator code”, and “Backup code” when policy only needs one selected branch. If multiple independent pieces of evidence are truly required, explain each step instead of bundling every code type onto one undifferentiated screen.

## 10. Processing, resending, and expiration

An unresponsive button easily causes users to click multiple times. The page needs to show that it is processing while maintaining orientation.

| State | What the user should know | UI behavior |
| --- | --- | --- |
| Ready | Can enter input and submit | Show primary action clearly |
| Processing | Request is being sent or awaiting response | Announce state, prevent duplicate submissions in the client |
| Accepted | What the next action is | Show appropriate generic instructions |
| Resend available | An action to request new instructions exists | Clearly labeled button, do not auto-send |
| Waiting required | Why they cannot try further yet | Show wait info allowed to be disclosed |
| Expired | Need to start over or choose another branch | Keep explanation and continuation path |

If `disabled` is used while waiting, consider its impact on focus. If `aria-disabled` is used, remember that this attribute does not automatically block clicks or submits; the program still needs to handle them.

Preventing duplicate submits on the client is a UI convenience. It does not replace rate limiting, transaction controls, or abuse prevention on the server.

When a request encounters a network error, do not rush to assert that the request was never processed. The server might have accepted it while the response failed to reach the browser. The phrase “No response received yet” accurately describes what the page knows.

Do not make the user re-enter all information just because a resend request is not yet allowed. At the same time, do not automatically generate new codes in a loop when the cooldown timer ends.

## 11. Resetting and completing within proper scope

Once eligible, the form should only collect information for the permitted change.

| Purpose | Form content that may be needed |
| --- | --- |
| Password reset | New password and appropriate confirmation mechanism |
| Re-enroll MFA method | New method instructions and registration proof step |
| Recover when passkey is lost | Permitted verification branch, then set up an appropriate method |
| Change contact channel | Verify authorization to change and validate the new channel per policy |

Do not bundle changing the password, changing the email, disabling MFA, and revoking all devices into a single “Complete” button without clearly stating the consequences.

In the new password form:

- Communicate required policy before or at the time of entry.
- Support password managers and pasting.
- Use autocomplete semantics appropriate for a new password.
- If there is a show-password button, it must be keyboard-operable and must not accidentally submit.
- Do not add marketing questions or profile updates.

The result screen needs to state accurately what was completed. For example:

```text
Password updated.

You can sign in with your new password.
If you did not make this change, open the account protection guide.
```

If the system has handled compromised sessions or authenticators, explain the relevant outcome according to actual policy. Do not claim “All devices have been signed out” if the backend has not confirmed that.

A path to sign in helps the user understand the next step. Completion state of the form does not by itself create a fully privileged sign-in session.

## 12. Provide a support path when unable to proceed

A form with few fields that only works if the old phone is still available still does not help someone who lost their phone.

Help links should describe the situation accurately, such as:

- I can no longer access my registered email.
- I lost my authenticator device.
- I cannot find my backup codes.
- I did not receive instructions.

These paths can lead to appropriate documentation or support workflows. That does not mean every situation leads to immediate access granting.

If manual verification is needed, the page needs to explain:

1. Which data will be requested and why.
2. How to provide the data through an appropriate channel.
3. Which state the request is in.
4. What the user should do while waiting.
5. How the outcome notification will be received.

Do not promise a completion time if the system has no basis for it. Do not offer a “new email” field and then treat that value as a verified ownership channel.

Support staff also need a controlled process. An urgent story or a hard-to-use form does not automatically lower verification requirements.

## 13. Measuring simplicity through completion capability

Field count is a design indicator, not sufficient to conclude quality. Aggregate data types like the following can be examined after the product is deployed:

| Metric | Question it helps answer | Interpretation note |
| --- | --- | --- |
| Error rate by field | Which field is confusing or hard to enter? | Do not log entered values to measure errors |
| Resend count | Are users lacking feedback or having trouble receiving instructions? | May also stem from abuse |
| Rate of switching to help | Does the current branch fit lost-method situations? | Switching to help is not always a failure |
| Completion rate by branch | Which branch is causing friction? | Do not optimize by removing security conditions |
| Time to next step | Are users waiting on network, contact channel, or interaction? | Do not use a single threshold for all cases |
| Re-entry rate for the same field | Is the form losing data that needed correction? | Only measure necessary events, avoid storing content |

Do not log OTP codes, passwords, tokens, identity document images, or full recovery links into analytics. Connect experience metrics with abuse signals according to the product's privacy design; looking only at completion rate can lead to wrong conclusions.

Scenarios that help clarify form requirements include: a user who only remembers their email, a user who lost their MFA device, a user pasting a code with leading zeros, a user hitting a network error after submitting, and a user needing to switch to verification support. For each scenario, the form needs to show **what is being requested, why it is needed, and what can be done next**.

A simple recovery form produces little wasted effort, just enough information, and understandable step transitions. Authorization to modify the account must still come from evidence and system policy.