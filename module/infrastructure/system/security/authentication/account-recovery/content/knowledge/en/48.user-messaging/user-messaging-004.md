# Security warning wording: writing security warnings in account recovery flows

## 1. Warnings must help users make decisions

When losing a password, MFA, passkey, or authentication device, users often lack information and have difficulty checking what happened. A good warning needs to help them understand the event, know the current impact, and choose an appropriate action.

In the User Messaging chapter of the account recovery module, **security warning wording** is how security warnings are phrased based on events and states the system actually knows. Content is not merely UI copy: it must match permissions, the recovery lifecycle, and server-side processing mechanisms.

Compare:

> Danger! Your account has been hacked. Click immediately to save your account!

with:

> We recorded a request to change your authentication method at 15:20 on 23/11/2026, Vietnam time. This request has not been approved. If you did not make it, open the app and go to Security Center to check.

The second phrasing distinguishes a request from a completed change and provides a concrete handling path. It is appropriate only if the unapproved state and that navigation path are real.

Names such as “Security Center”, “Security Activity”, and “Recovery Help” in this lesson are hypothetical UI components for illustration. When applying, replace them with the product's actual features and navigation paths.

## 2. Distinguishing observed facts, speculation, and conclusions

### 2.1. State what has been observed

The system can know:

- A recovery request was created.
- A code was issued or a sending job was recorded.
- An invalid code entry occurred.
- A new passkey was registered.
- A password change completed.
- A request is pending verification or has expired.

These events do not mean the system knows who performed them.

For example, “There is a request from a previously unrecorded network” does not prove there is an attacker. “An incorrect code was entered” does not prove the password was compromised.

| What the system knows | Appropriate phrasing | Phrasing beyond the evidence |
| --- | --- | --- |
| Recovery request exists | “A recovery request was created” | “Someone took over your account” |
| IP not in eligible history | “Request came from a network not previously recorded” | “A hacker is at this location” |
| Password changed | “Your password was changed” | “Your account is completely safe” |
| Processing revocation of some access rights | “We are processing ending related sessions” | “All devices have been signed out” |
| Verification result ineligible | “Unable to complete with the provided evidence” | “You are impersonating the account owner” |

### 2.2. Warning severity must match impact

You can distinguish:

- **Informational**: a request was received or is pending.
- **Attention needed**: a change occurred that the user needs to recognize.
- **Action needed**: a sensitive change occurred or there are grounds requiring account protection.

Labels and colors are only supportive. Content must clearly state the event and action in text, so users do not have to infer severity from red color or an icon.

Do not give every message an urgent tone. If a code request and replacing all MFA carry the same warning level, users have difficulty spotting situations that need priority.

## 3. Classifying recipients and display contexts

A message appropriate in a registered email may not be appropriate on a public endpoint.

| Context | Content available per corresponding permissions | Risk to avoid |
| --- | --- | --- |
| Public recovery form | General guidance, consistent response | Disclosing account existence or authentication config |
| Screen of a request with appropriate access permission | Status and actions within the request scope | Using recovery permission to read out-of-scope profile data |
| Appropriately authenticated sign-in session | Activity details per user permissions | Treating all old sessions as trustworthy |
| Email, SMS, or push notification | Event to recognize and path to report unauthorized activity | Leaking data on lock screen or compromised channel |
| Support staff | Information needed for the assigned task | Reading authentication secrets or details unnecessary for the caller |

OWASP recommends consistent responses for existing and non-existing accounts in password reset request steps, while avoiding response time differences that leak information. [Source: OWASP — Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Example on a public form:

> If the information you provided matches a supported recovery method, you will receive instructions through your registered channel. Check your inbox and spam folder.

This sentence does not confirm account existence and does not claim the system successfully delivered an email. It must be used consistently alongside appropriate API behavior and presentation.

Do not add another message below such as “This account has not registered MFA” or “We sent to a***@example.com” if the viewer is not yet authorized to know that information. A generic response line does not compensate for leaks elsewhere.

## 4. Structure of an actionable warning

An account event warning can be designed in five parts:

1. **Event**: what action was requested or occurred.
2. **Timestamp**: time with clear timezone when correlation is needed.
3. **Impact**: what changed, what is still pending.
4. **Recognition branch**: whether the recipient performed it or not.
5. **Action**: concrete next step in the product or official support channel.

Template:

```text
Subject:
[Recognizable event]

Body:
[Event] was recorded at [time and timezone].
[Confirmed impact or status].

If you did this:
[Appropriate action, or state no further action needed].

If you did not do this:
[Actual handling path].
[Guidance on protecting codes or secrets, if relevant].
```

Not every message needs all five parts. SMS may need to be shorter; a confirmation screen may already display the time elsewhere. However, shortening must not erase the distinction between a pending request and a completed change.

NIST SP 800-63B-4 views account notifications as a way to help users detect fraud and requires clear instructions, including contact information, when the recipient repudiates the event. [Source: NIST — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

A warning that says “if this wasn't you” without a usable handling path fails to fulfill this goal.

## 5. Phrasing for recovery requests and codes

### 5.1. Request created but account not yet changed

In a channel authorized to receive event information:

> An account recovery request was created at 15:20 on 23/11/2026, Vietnam time. This request has not changed your password or authentication methods. If you did not make it, open the app and check Security Activity.

The phrase “has not changed” is used only when the system has determined the exact scope and state at notification time. Do not use a generic template if the same event type can be emitted after changes have completed.

If the product lacks a security activity page for locked-out users, it must provide an accessible recovery support path that does not require the method they lost.

### 5.2. Codes are only for user-initiated actions

Example message containing a code:

```text
Verification code for your recovery request: [code].

Enter this code only in the official recovery flow you actively opened.
Do not read or send this code to anyone else, including someone claiming to be support.
Code valid until [time, timezone].
```

Do not write “never enter this code anywhere”, because users need to enter the code in the legitimate UI. Distinguish entering it in the official flow from sending it to someone contacting them.

Expiration must come from server data. Do not hardcode “10 minutes” in a template if policy or send time makes that inaccurate.

A code appearing in a message is a secret for the corresponding step. Instructions must not tell users to take a screenshot of the code and send it to support for verification.

### 5.3. When the recipient did not request a code

You can use:

> If you did not request this code, do not enter or share it. Receiving a code does not mean your account has been recovered. If requests keep appearing or you see unrecognized changes, use Recovery Help on the official app or website.

This sentence is appropriate only when issuing a code truly has not itself completed recovery. It does not claim there is no other risk and does not replace notifications for a change that already occurred.

“You can ignore this code” may fit in a narrow context. However, do not use “just ignore it” for all types of warnings, especially when a password or MFA has been changed.

## 6. Phrasing for completed changes

### 6.1. Password changed

Example:

> Your account password was changed at 15:28 on 23/11/2026, Vietnam time. If you made this change, sign in with your new password via the official app or website. If you did not, open Recovery Help and select “I did not make this change”.

Add information such as “previous sessions have ended” only when the backend confirms it within the exact scope. Changing a password does not by itself prove all refresh tokens, API keys, or delegated permissions have been invalidated.

If the system is still executing related protective steps, content must accurately reflect what is processing and current limitations. Do not send “all measures completed” just because the job was queued.

### 6.2. Authentication method changed

Example:

> A new authentication method was added to your account at 15:31 on 23/11/2026, Vietnam time. If you did not add this method, check Security Center or use Recovery Help if you cannot sign in.

If the system knows the specific authenticator replaced, it can describe it with a controlled label containing no secrets. Do not put private keys, TOTP seeds, backup codes, or confidential data into notifications.

Do not assert “all old passkeys were deleted” if only one credential was revoked. Distinctions between passkey, device, and sign-in session must also be maintained accurately per product data.

### 6.3. Do not instruct canceling a completed event

A “Cancel request” button makes sense only when a cancelable request still exists. After a change completes, the appropriate action may be reporting an unauthorized event or starting a protection flow.

Content should name the exact action:

| State | Potentially suitable label |
| --- | --- |
| Request pending and cancelable | “Cancel recovery request” |
| Change completed | “Report change not made by me” |
| User needs more details | “View security activity” |
| Unable to sign in | “Open recovery help” |

Reporting an unauthorized change does not mean the system immediately reverts everything. If verification is still needed, the post-action message must state that clearly.

## 7. Wait times, expiration, and retry limits

### 7.1. Pending does not guarantee approval

An appropriate message:

> Your request is pending evaluation. You cannot change your authentication method at this step yet. View status in Recovery Help. We will notify you when there is an outcome or more information is needed.

Promise “will notify” only if the product has a corresponding durable notification process. If there is an expected time, distinguish an estimate from a guaranteed timestamp.

Do not write:

> Wait 24 hours and your account will be unlocked.

if the elapsed time only makes the request eligible for re-evaluation. Waiting long does not itself create additional proof of ownership.

You can write accurately to the mechanism:

> You can check the next step starting at 09:00 on 24/11/2026, Vietnam time. We still need to verify conditions before approval.

This is a phrasing example, not a rule that every product must wait until that milestone.

### 7.2. Code no longer usable

Example on a screen authorized to handle the request:

> This code can no longer be used. Request a new code from the official recovery flow and follow the current instructions.

Depending on viewer permissions and disclosure policy, the system may clearly state “expired” or “already used”. There is no need to expose every internal cause to someone who has not proven authority over the request.

Do not write “Your code is wrong” if the system only knows the code is no longer valid due to expiration. Misstating the cause can lead users to retry unnecessarily.

### 7.3. Retry limit reached

Example:

> You have tried multiple times. Try again after the displayed time or use another supported recovery option.

If displaying a retry time, the value must match the server's decision. Do not use a locally running timer and re-enable the button while the backend still rejects requests.

The message should also not declare “account is locked” if only one method or one request is limited. The restriction scope must be phrased accurately so users do not assume all access paths are lost.

## 8. The “not me” branch must have real actions

A warning is not just for users to read. It needs to connect to a workflow that receives reports and protects the account.

### 8.1. Provide a reachable path when users lose access

Example:

> If you did not make this change, independently open the official app or website and go to Recovery Help. If you can still sign in, you can check Security Activity in account settings.

This phrasing offers two paths: still having a usable session and no longer being able to sign in. Saying only “sign in and change your password” when the password itself was changed without authorization leaves the user unable to comply.

Support contact information must be a channel controlled and maintained by the product. Do not write “contact us immediately” without telling them how to make contact.

### 8.2. State clearly what the report button does

If clicking the button only submits a report:

> We received your report. This report has not completed verifying account ownership. Follow the next steps in Recovery Help.

If the system already applied a specific protective measure, state that exact measure. Do not turn “report received” into “all strangers blocked”.

Button names should not promise actions the system does not perform:

| Misleading label | Choice matching actual behavior |
| --- | --- |
| “Save account now” | “Report unauthorized activity” |
| “Sign out hacker” when actor is unverified | “View and end sign-in sessions” if feature truly exists |
| “Undo all” when only pending request is canceled | “Cancel pending request” |
| “Confirm safe” when only marking as read | “I recognize this activity” |

### 8.3. Wording must not replace backend controls

A link in a notification must not be used to make sensitive changes via GET just because the button says “Protect account”. Link previewers or scanners may access it before the user.

Report and cancellation flows must check corresponding permissions, purpose, and state. A narrowly scoped report link must not automatically become permission to change all authentication credentials.

Abuse must also be considered: someone knowing only a victim's email address should not be able to easily use the report feature to arbitrarily lock the account. Protective processes must be based on evidence and policies commensurate with the impact.

## 9. Writing warnings that do not look like phishing lures

### 9.1. Guide users to find official channels themselves

A safe notification can give users the option to open the app themselves or type a known website address. Users should not have to trust every link in a message just to take protective steps.

If links are used, target domains and presentation must be controlled. Do not encourage users to trust a message simply because it has a logo, sender name, or “verified” label. Those cues can be copied.

Do not use URL shorteners for sensitive actions if they prevent recipients from recognizing the destination. Do not put an address taken from user input into a support button without validation.

### 9.2. Do not create false urgency

Avoid patterns such as:

- “You will permanently lose your account in 5 minutes” when no such rule exists.
- “Transfer money to verify ownership.”
- “Send the OTP so we can stop the hacker.”
- “Install remote control software to fix immediately.”
- “Do not contact other channels, only follow this message.”

Official content should precisely identify supported actions and never ask users to hand secrets to a person contacting them. Warnings about consequences need factual grounds, not pressure to click a button.

### 9.3. Do not blame the user

Replace:

> You carelessly lost your MFA.

with:

> If you can no longer use this authentication method, choose a supported recovery option.

Replace:

> You entered wrong too many times so we suspect you.

with:

> This method is temporarily limited after multiple attempts. Check the retry time or choose another supported option.

A calm tone helps users focus on action. It does not require the system to disclose risk scores, blocking thresholds, or internal detection rules.

## 10. Protecting data within the notification itself

### 10.1. Include only details that help recognize the event

Time, action type, and device info at an appropriate level may be needed. There is no need to include every detail from logs.

Data that typically should not appear in general warnings includes:

- Passwords or new passwords.
- TOTP seeds, private keys, or backup codes.
- Session tokens or refresh tokens.
- Full ID document numbers, addresses, or verification files.
- Internal investigation notes or detailed risk scores.

A notification containing a recovery code or link has a separate secret-delivery purpose. Do not reuse that template as a general warning and let tokens leak to unintended channels.

### 10.2. Network location is not proven physical location

If showing location inferred from IP, describe it as an approximate location. Avoid writing “this person is at address…” when the system only has network geolocation data.

Device names can also be set by the user or client. Do not allow a label like “Support: send OTP to number…” to become a trusted instruction in the notification.

Dynamic data must be escaped or encoded appropriately for HTML, URL, and text contexts. Translating templates does not eliminate injection risks from input variables.

### 10.3. Lock screens need fewer details than in-app screens

A push notification might simply say:

> Account security update available. Open the app to view details.

Once the user enters the appropriate authorized context, the UI displays the specific event. The degree of reduction depends on product design and alerting needs, but one should not assume everyone holding a device should read recovery details.

Alert channels also need to be chosen based on account policy and incident status. Good wording cannot fix sending alerts only to an address just changed by an attacker.

## 11. Time, language, and accessibility

### 11.1. Keep timestamps clear

“Just now” or “today” easily causes confusion when emails arrive late or users change timezones. For sensitive events, use specific date, time, and timezone.

Example:

```text
15:20 on 23/11/2026, Vietnam time (UTC+7)
```

If displaying local time per user, a consistent conversion rule is needed while keeping canonical timestamps in event data. Do not use the browser clock as the source of truth for when a password change occurred.

### 11.2. Translate meaning while preserving security semantics

The following terms cannot be swapped arbitrarily:

| Meaning | Must preserve in translation |
| --- | --- |
| Requested | Request exists, approval not confirmed |
| Pending | Conditions or processing steps remain incomplete |
| Approved | Approved within a scope, not necessarily applied yet |
| Completed | Corresponding action completed |
| Revoked | Permission or method within scope revoked |
| Reported | Report received, incident not yet confirmed verified |

Do not translate “request received” as “account recovered”. Do not change “additional verification may be required” to “you will definitely be approved”.

Verification codes, reference codes, and links must not be altered by translation. For code entry screens, instructions must be consistent on accepted characters and display format.

### 11.3. Make actions readable for users

Use short sentences, one primary action, and meaningful button names. Do not rely solely on uppercase text, color, sound, or icons.

Warning screens need a logical reading order and status announcements perceivable by assistive technologies. Do not disorient users when errors appear away from the field being operated on.

If there is a time limit, users need to know how to request a new step or switch to a supported option. Pressuring countdowns without a path forward will increase user errors.

## 12. Keeping content synchronized with backend state

An accurate message template can still become wrong if the wrong event is selected or it is sent too late.

### 12.1. Separate event types from freeform paragraphs

A message contract can be built as follows:

```json
{
  "eventId": "sec_evt_804",
  "eventType": "RECOVERY_REQUEST_CREATED",
  "occurredAt": "2026-11-23T08:20:00Z",
  "requestRef": "rr_48a",
  "audience": "REGISTERED_NOTIFICATION_CHANNEL",
  "templateKey": "recovery.request.created.vi",
  "templateVersion": 3,
  "allowedActions": [
    "VIEW_CURRENT_STATUS",
    "REPORT_UNRECOGNIZED_REQUEST"
  ]
}
```

This is an illustrative schema. Fields must be generated and controlled by the server; clients must not self-select a higher-privilege audience or a template asserting success.

Templates should be chosen by event, state, and recipient permissions. Do not let a technical error string or freeform note go straight to user notifications.

### 12.2. Distinguish event history from current state

Suppose a request is created at 15:20 and canceled at 15:22, yet the creation email arrives at 15:25.

The sentence:

> Your request is currently pending approval.

may already be false.

A sentence describing history:

> A recovery request was created at 15:20 on 23/11/2026, Vietnam time. Open Recovery Help to view the current status.

preserves the meaning of the event. If a template must state current status, the system must have a way to fetch the appropriate current status before sending and handle stale messages.

It is impossible to guarantee a notification will always describe the present once it reaches a device. Therefore, content should establish the event time and direct users to where the latest status can be viewed.

### 12.3. Do not use delivery status as recovery status

Notification `QUEUED`, `SENT`, or `DELIVERED` differs from recovery `APPROVED` or `COMPLETED`.

- Placing an email in a queue does not mean the user received it.
- Provider accepting the job does not prove successful delivery.
- Successful delivery does not prove the account owner read it.
- The user reading the warning does not prove they approved the change.

“Sent”, “verified”, and “completed” messages need separate sources of truth. Do not alter business state just to match pre-written copy.

## 13. End-to-end example: unrecognized MFA change request

Ha lost her phone, though she still has one recovery option. While she is handling it, the system records another request to change her authentication method.

### Phase 1: New request

Notification to an authorized channel:

> A request to change your authentication method was created at 15:20 on 23/11/2026, Vietnam time. If you do not recognize this request, independently open the official app or website and go to Recovery Help to check.

Do not conclude there is a hacker, do not disclose risk scores, and do not ask Ha to send an OTP to staff.

### Phase 2: Ha reports she did not make it

If the system has only just received the report:

> We received your report about the unrecognized request. Follow the instructions in Recovery Help. We will only confirm protective measures once the corresponding step has been executed.

In a real product, promised notifications or next steps must match existing workflows. Do not use this phrasing as a substitute for a process that does not exist.

### Phase 3: Request canceled

Upon successful cancellation:

> The recovery request at 15:20 has been canceled. That request can no longer proceed. Check other activity if you still see unrecognized changes.

Confirm only the scope of the canceled request; do not declare the entire account definitely safe.

### Phase 4: If the change already completed before the report

The system must use a different template:

> The authentication method change completed before we received your report. Continue the account protection workflow in Recovery Help. Submitting a report does not automatically revert the change.

The two situations cannot share the same “request canceled” notification. Phrasing must follow actual state and remaining available handling authority.

## 14. Common wording mistakes

| Mistake | Consequence | Fix per principle |
| --- | --- | --- |
| Calling a new request “account compromised” | Causes panic and overstates evidence | Describe the event, separate from actor speculation |
| Saying “ignore” for a completed change | Users miss needed protective steps | Provide a branch to report unauthorized activity |
| Promising “all signed out” when only queued | Creates false sense of security | Confirm only verified effects |
| “Undo” button only sends a report | Users think the change was reversed | Name the exact action and explain the result |
| Showing recovery address on public form | Reveals account existence or configuration | Generic response in unprivileged context |
| Asking to contact support with no usable path | Locked-out users get stuck | Point to accessible official channels |
| Presenting IP as exact physical location | Users misunderstand certainty | State approximate location and limits |
| Using device name as instructions | User-supplied data can inject content | Display as sanitized label, not as directive |
| Countdown mismatches backend | Users retry and still get blocked | Derive timestamps from server state |
| Translating “received” as “completed” | Alters security semantics | Preserve state distinctions in all languages |
| Delayed email still says “currently pending” | Stale info misleads actions | Record event time and link to view current state |
| Warnings via color or icon only | Hard for users to recognize severity | Write out event and action clearly in text |

## 15. Questions for self-reflection

1. The system records a request from a new network. Why can we not yet write “an attacker is signing in”?
2. How must public notifications and notifications to an authorized account channel differ?
3. When is “if this wasn't you, you can ignore this” appropriate, and when is it dangerous?
4. What meaning does a “Cancel request” button have once a change has already completed?
5. Why can email delivery status not be used as recovery approval status?
6. If a warning arrives late after a request was canceled, what content remains accurate?
7. What path does someone who can no longer sign in need to report an unauthorized change?
8. What dynamic data can make a legitimate warning look like a phishing lure?

A trustworthy security warning needs to state accurately what the system knows, describe the scope of impact properly, and guide users to actionable steps. Copy, server state, and handling paths must all express the same truth.
