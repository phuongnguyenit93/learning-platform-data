# Failure message wording — Writing failure messages in account recovery

## 1. An error message is also part of the security flow

When losing a password, MFA, passkey, or authentication device, users often do not know what options remain to regain access to their account. A failure message can help them choose the next step, or drive them to repeat attempts, send secrets to support, and turn to untrusted links.

Messages can also disclose information to unauthorized parties:

- Whether an email is registered to an account.
- Which MFA method an account uses.
- Whether a recovery channel was changed or is on hold.
- Which risk signals the system detected.
- Whether a token exists, is expired, or has been used.

**Failure message wording** is how you express a situation where the flow cannot continue or an outcome cannot yet be confirmed, so that the user understands what to do within the scope of information they are permitted to know.

Three goals must be kept together:

1. Accurately reflect what the system has confirmed.
2. Do not disclose data beyond the recipient's scope.
3. Provide a genuinely actionable next step.

A vague phrase like “An error occurred” often lacks guidance. An overly detailed phrase like “This email has an account but is on hold because MFA was recently changed” can become an information-gathering tool.

## 2. Determine what the recipient is permitted to know before writing

Content should not be chosen solely by technical error code. The same root cause may require different wording at different stages.

| Context | What the system can know | Messaging boundary |
| --- | --- | --- |
| Unverified user enters email to start | Whether the request is well-formed; whether the system can accept it | Do not confirm account existence or configuration |
| User is in a scoped, issued challenge | Which conditions of the current transaction and operation are verified | State only details appropriate to that scope |
| Account owner authenticated sufficiently for an operation | Recipient is permitted to know status related to the operation | Can be more specific while still avoiding secrets or risk rules |
| Support or operations staff | Has internal permissions per role | View reason codes and minimal necessary data, not all content by default |

### 2.1. Having a token does not mean knowing the entire account

A recovery token may allow opening a specific step. It does not automatically grant permission to view all backup emails, passkey lists, or MFA history.

Messages at that step must rely on server-determined permissions. Do not use a client-sent `verified=true` parameter to decide whether to display details.

### 2.2. Do not hide errors unrelated to account data

A blank required field can be described directly:

> Enter an email address to continue.

A malformed address can receive:

> Check the email address format.

These statements describe the data the user just entered and do not require looking up whether an account exists. Collapsing all input errors into “Unable to proceed” can make the UI hard to use without protecting any necessary additional information.

What needs to be distinguished is a form error from an account lookup result or security decision.

## 3. Structure of a helpful message

A simple mental model is:

```text
What is happening
+ Known constraint or consequence, if the recipient is permitted to know
+ Actionable next step
```

Example within an appropriately scoped transaction:

> This link cannot be used to continue. Start a new recovery request.

The first sentence states the status. The second states the action. There is no need to list whether the link was invalid, expired, revoked, or already used if those details are unnecessary for the user's decision.

### 3.1. Use verbs that reflect the exact operation

These operations are not the same:

- Submitting a recovery request.
- Sending instructions to a recovery channel.
- Verifying a code.
- Resetting a password.
- Changing an MFA method.
- Completing recovery.

If only submitting the request failed, do not write “Unable to sign in” or “Unable to change password” as if the system had reached those steps.

Similarly, “Code not accepted” does not mean the entire account is locked. The message should refer to the current attempt or step when that is the actual scope.

### 3.2. The next step must be permitted and available

Suggestions like “Use another method” or “Contact support” are only useful if the system actually has the corresponding path.

Do not offer a shortcut that violates policy, such as asking the user to send an OTP via chat or send a secret key for staff to verify.

If no suitable evidence remains, the system may need to hold or reject the request. The message should still clearly express the status and real handling path, rather than guaranteeing that support will unlock the account.

## 4. Writing messages at the initiation step without leaking accounts

### 4.1. Avoid answers that distinguish existing from non-existing accounts

An example prone to leaking information:

> No account found with this email.

If an email with an account receives “Instructions sent”, the two answers allow an outsider to distinguish the list of registered emails.

A conditional phrasing could be:

> If the information you provided matches an account eligible for recovery, the system will process sending instructions via the registered channel. Please also check your spam folder.

This sentence does not confirm account existence. Also avoid displaying a recovery address pulled from the profile before the recipient is authorized to know it; a partially masked address can still reveal new information.

### 4.2. Do not claim sent or received without grounds

The following states are distinct:

1. The server receives the request.
2. The system accepts the notification sending job.
3. The sending service accepts it for processing.
4. The email or message is delivered to the destination.
5. The user actually sees the content.

Do not use “You have received an email” just because the job was placed in a queue.

If the server cannot yet accept the request due to a general outage, you can use:

> Unable to process your recovery request right now. Please try again later.

If the request has been accepted per the system's exact semantics, that can be confirmed; do not imply further that recovery has succeeded.

### 4.3. Identical wording alone is not enough to prevent enumeration

Two responses with the same message but different status codes, data fields, headers, or redirect behaviors can still leak lookup results.

For example, avoid an `accountFound: false` field alongside neutral wording. Similarly, a detailed wait time appearing only for existing accounts can become a signal.

Latency must also be considered at the design level. Editing wording alone will not resolve all timing or notification-sending differences.

The key point is that the displayed message and the response contract must both respect the information boundary. Do not treat neutral wording as proof that the entire endpoint is secure.

## 5. Message table for failure categories

The examples below must be placed in the right context. They are not universal replies for every endpoint.

| Situation | Sample message | Next step or condition |
| --- | --- | --- |
| Missing required data | “Enter an email address to continue.” | Direct the user to the field to fix |
| Malformed data | “Check the email address format.” | Allow editing data without disclosing lookup results |
| Link cannot continue | “This link cannot be used to continue. Start a new recovery request.” | Suggest creating a new one only when the flow actually supports it |
| Code not accepted | “Unable to verify with this code. Check the code or choose another recovery method.” | Show only eligible alternatives permitted for disclosure |
| Resent too soon in an identified transaction | “Cannot resend right now. Please wait until the displayed time.” | The time must come from server policy and be permitted to display |
| Insufficient grounds to continue | “Unable to complete recovery with this verification method.” | Include a real next handling path if one remains |
| Temporary error before making changes | “Unable to process this step right now. Please try again later.” | Do not imply credentials were changed |
| Outcome undetermined after interruption | “Unable to confirm the result right now.” | Point to a controlled status-check mechanism, if available |

### 5.1. Should “wrong”, “expired”, and “used” be separated?

They can be separated when the recipient is authorized to know the state and the distinction helps them choose a different step. For example, an identified transaction can indicate that a new code must be requested instead of re-entering the old one.

On a public surface, a combined message may be more appropriate to avoid confirming token existence or lifecycle.

The decision should not rely solely on the backend having three error codes. Consider the recipient, transaction scope, and practical benefit of disclosing details.

### 5.2. Do not expose methods not yet permitted to be known

The sentence “Use the remaining passkey on your computer” can disclose account configuration if the system has not verified the viewer.

An alternative option should only be offered when there are grounds to display it. A generic label like “View other recovery options” can be used to lead to an appropriately access-controlled step, instead of immediately exposing the list of methods.

## 6. Messages about attempt limits and wait times

### 6.1. Speak to current operability, avoid threats

Misleading phrasing:

> You have caused your account to be locked.

If the system is only holding a transaction or pausing code delivery, this sentence misstates the consequence and can panic the user.

A better-scoped phrasing:

> Cannot retry in this request yet. You can continue after the displayed time.

Display a timestamp only when the recipient is permitted to know it and the server actually determines that milestone. If the system has no reliable timestamp, do not invent “try again in 15 minutes”.

### 6.2. Do not turn message content into a description of anti-abuse logic

Details such as remaining attempts on an unverified account, which signal just triggered, or risk score can help outsiders probe.

Internally, the system may need this data for explainability and operations. Users typically only need to know when the action can be performed and which valid options remain.

### 6.3. Starting over does not automatically restore all attempt budgets

If a message instructs creating a new request, the backend must still enforce appropriate anti-abuse policies. Guidance text must not turn into a promise that creating a new transaction bypasses all wait times or account limits.

Likewise, a browser countdown is only a display mechanism. The decision of whether to allow a retry must be enforced by the server.

## 7. Distinguishing confirmed failure from undetermined outcome

A browser timeout does not by itself prove the operation failed on the server.

For example:

```text
1. The server changes the password and consumes the token successfully.
2. The response is interrupted on its way back to the browser.
3. The browser only sees a timeout.
```

If the UI writes “Password was not changed”, the system is asserting something unknown. If the user resubmits and then gets “Invalid token”, they may mistakenly think the first attempt did not succeed.

### 7.1. Messages must reflect the certainty of the outcome

Three categories can be distinguished:

| Known state | What can be stated | Appropriate action |
| --- | --- | --- |
| No change made and failure confirmed | Unable to perform the requested step | Allow retry per flow conditions |
| Change completed and recipient permitted to view | Confirm the exact operation completed | Move to the permitted next step |
| Unable to confirm outcome from current state | Unable to confirm the result | Check status or use a designed safe handling path |

If the product has an access-controlled transaction status page, a message might be:

> Unable to confirm the result right now. Check your request status before retrying.

Do not create a public lookup endpoint by email just to support this sentence. Permission to view status must still be bound to the transaction and authorized party.

If the product does not yet have a status-check mechanism, wording must rely on the real handling path. Do not display a non-working button or instruct users to repeat indefinitely.

### 7.2. Resubmission handling must accompany the wording

A UI that instructs “Retry” needs to know whether resending is safe and whether it will duplicate sensitive changes.

On the server side, recognizing the same operation and returning the appropriate status can help avoid regenerating credentials, consuming multiple privileges, or generating duplicate support requests. Message text cannot replace this consistency mechanism.

If the operation already completed, a retry error should not cause the UI to ignore the confirmed completion state and keep asserting failure.

## 8. Expressing recovery holds or rejections

### 8.1. Do not accuse the user based on a risk signal

A sentence like:

> You were flagged for fraud because you used an unfamiliar device.

can both misdescribe the situation and disclose the evaluator's rules. A legitimate account owner after losing a device is very likely using a new device.

A state-based phrasing:

> Unable to complete recovery with this verification method.

If an appropriate next step exists, add that action. If none exists, describe the real limitation without promising that simply submitting more information guarantees acceptance.

### 8.2. Distinguish pending review from rejected

“Request is under review” should appear only when there truly is an intake and processing workflow.

Do not use this phrase to hide a concluded decision or an incident where no job was created. Users could wait indefinitely believing their case is still being processed.

Similarly, do not promise “We will respond within one hour” if the system lacks a corresponding SLA and a way to notify when it cannot be met.

When a reliable timestamp exists, it can be displayed in an appropriate local time and explain whether that timestamp is when to retry or when an update is expected. Those two milestones do not have the same meaning.

### 8.3. Explain just enough for authorized users

After appropriate verification, some general reasons can help users understand why an extra step is needed—for example, that the selected method is no longer eligible for this operation.

However, do not expose risk scores, thresholds, lists of signals, or ways to bypass blocking conditions. Distinguish explaining flow state from detailing how the system detects abuse.

## 9. End-to-end example: a user loses a phone and encounters multiple errors

Suppose Lan loses the phone with her MFA app. The product has a recovery flow with a link sent via an eligible channel and, in some cases, a pre-registered backup method.

### Step 1: Entering a malformed email

Message:

> Check the email address format.

The UI places the content next to the relevant field, allows editing data, and does not look up the account to decide format errors.

### Step 2: Submitting a request with a validly formatted address

The public surface uses a conditional message. It does not confirm whether an account exists for that address and does not automatically display a phone number pulled from the profile.

If the system cannot accept the request due to a general outage, the message says it cannot process the request right now instead of claiming instructions were sent.

### Step 3: Opening an unusable link

Message:

> This link cannot be used to continue. Start a new recovery request.

This sentence does not publicly distinguish every token cause. Creating a new request remains subject to the system's anti-abuse limits.

### Step 4: Failing to complete additional verification

Message within transaction scope:

> Unable to verify with this method. You can view other recovery options.

Use the second sentence only if the product has an appropriate option permitted for display. Do not suggest sending OTPs, secret keys, or recovery codes to support staff.

### Step 5: Interruption after submitting the final change

The UI does not yet have a certain result, so it does not write “Recovery failed” as a final conclusion. If an access-controlled status mechanism exists, it directs Lan there.

Once the server confirms the change is complete, the UI displays the corresponding result and the next sign-in or authentication step per design. It does not grant extra permissions just to make the message convenient.

The example shows that “safe” does not mean every step must use the exact same sentence. Each message reflects the data permitted for disclosure and the certainty level of the current stage.

## 10. Separating internal reasons from public content

### 10.1. One reason can map to multiple messages by context

Example internal description:

```text
internalReason: RECOVERY_CONTACT_RECENTLY_CHANGED
transactionState: ADDITIONAL_VERIFICATION_REQUIRED
allowedDisclosure: SCOPED_RECOVERY
publicMessageKey: RECOVERY_CANNOT_CONTINUE_WITH_THIS_METHOD
allowedActions:
  - VIEW_ELIGIBLE_ALTERNATIVES
```

The internal reason helps the decision engine and authorized personnel understand the situation. Public content states only what the user needs to continue.

Key names in the example are internal design data; the reason code name itself should not be turned into displayed text.

### 10.2. Server decides scope, client renders per contract

Illustrative pseudocode:

```text
buildRecoveryFailure(result, serverVerifiedContext):
    disclosure = determineAllowedDisclosure(serverVerifiedContext)

    messageKey = selectMessage(
        result.publicOutcomeClass,
        disclosure
    )

    actions = selectAllowedActions(
        result.transactionState,
        serverVerifiedContext
    )

    return {
        messageKey,
        safeParametersFor(messageKey, disclosure),
        actions
    }
```

Display parameters need an allowlist. Do not put the raw exception, profile data, or reason object into the response and expect the UI to use only part of it.

A support reference code can help with tracing without exposing the reason. That code should not be a token with recovery privileges and must not allow looking up profiles via a public page.

### 10.3. The UI must not infer causes when data is missing

Do not map every network error to “Code expired”. A network error only indicates that the UI did not receive the corresponding result.

Similarly, do not display “Account locked” just because an HTTP code shared across multiple situations was received. The contract needs to distinguish the public outcome classes the UI is permitted to express.

Internal logs can retain reason codes, states, and transaction IDs under appropriate access controls. Do not log tokens, OTPs, recovery codes, or literal authentication credentials to explain a failure message.

## 11. Writing for stressed users across many device types

### 11.1. Keep a calm and non-blaming tone

Phrases like “You entered wrong too many times” or “You triggered suspicion” emphasize blame rather than the needed action.

You can focus on the state:

> Unable to verify this code yet. Check the code before continuing.

Or, when waiting is required:

> Cannot retry right now. Please wait until the displayed time.

There is no need to apologize repeatedly or offer unsubstantiated reassurance like “Your account is definitely safe” when the system has not established that.

### 11.2. Support reading and interaction

A message must be understandable through text, not solely through red color or an icon.

Some helpful design requirements:

- Associate the error with the exact input field when it is a field error.
- Allow keyboard and assistive technology users to perceive new messages at the right time.
- Keep messages visible long enough to read and act upon.
- Use specific button labels like “Start new request” instead of just “OK”.
- Avoid re-announcing a countdown timer every second in a disruptive way.
- Do not automatically clear all entered data when only one field needs correction.

Authentication secrets must still follow the flow's specific handling rules. Retaining input does not mean saving OTPs, tokens, or passwords in logs, analytics, or support notes.

### 11.3. Translations must preserve security meaning

A translation can inadvertently turn a conditional statement into a definite assertion:

- Original sentence: “If the request is eligible, instructions will be processed for delivery.”
- Mistranslated meaning: “The account exists and the email has been sent.”

Keep meanings stable: conditionality, scope, certainty level, pending state, and permitted actions.

Wait times should be displayed in an easy-to-understand format and appropriate timezone. A message saying “try again at 08:00” without context can cause users to misunderstand the date or hour.

Terms like “sign in”, “reset password”, “change MFA”, and “account recovery” also need consistent usage; they are not interchangeable names for the same operation.

## 12. Keeping messaging consistent across channels

A UI with neutral wording while email, SMS, or support conversations disclose other information can still break the privacy boundary.

Identify the audience and purpose of each channel:

- Public response for the person submitting the request.
- Instructions sent to a channel chosen per policy.
- Security alerts for authorized recipients.
- Handling details for staff assigned the case.

These contents do not have to be identical, because permitted knowledge may differ. However, they must all reflect the same true state.

For example, if a transaction is only awaiting verification, a channel should not say “recovery completed”. If no review workflow has been created, support staff should also not say “your case is being processed” just because the UI uses that phrase.

Action paths in messages need to go into the product's official flow. Do not instruct users to provide secrets via another channel to bypass a UI error.

When messages still cause users to retry repeatedly or contact the wrong place, aggregate metrics on drop-off steps, repeat attempts, and support demand can be reviewed to improve wording. Tracking does not need to collect full codes users enter or sensitive transaction contents.

## 13. Common wording mistakes

| Mistake | Consequence | Wording or design direction |
| --- | --- | --- |
| “No account with this email” at the public step | Reveals account existence | Use a conditional response matching intake status |
| “Email delivered to inbox” when only queued | Claims beyond known data | Confirm only actual status |
| “Account locked” when only a transaction is held | Causes misunderstanding and panic | State the exact scope of the restricted operation |
| Displaying exceptions or reason codes | Leaks internal info and confuses users | Map to public outcome classes |
| “Try again in 15 minutes” not backed by the server | Creates unreliable guidance | Use a real permitted timestamp or guide without inventing time |
| “Fraud detected due to unfamiliar device” | False accusation and leaks risk signals | State the status of the verification method |
| Every timeout says the operation failed | Wrong when the change actually completed | Distinguish undetermined outcome from confirmed failure |
| “Contact support to unlock immediately” when no such capability exists | Creates false expectations and paths | Describe only available support along with real limits |
| Neutral wording while payload contains account state | Security boundary is still broken | Align content with the response contract |
| Showing only color or a fast-disappearing toast | Hard for users to notice and fix errors | Provide clear text, context, and action |

## 14. Key takeaways

A good failure message states what the system actually knows, at the level the recipient is permitted to know, and directs them to the next valid step. It does not need to disclose detailed security reasons to be helpful.

Distinguish input errors, decisions not to proceed, temporary limits, system outages, and undetermined outcomes. Wording must align with transaction scope, API contracts, and server state; if these parts are inconsistent, even easy-to-understand text can leak information or lead users down the wrong path.
