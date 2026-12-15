# Contact change notification

## 1. Why does changing contact information need dedicated notifications?

A **contact change notification** is a security notification sent when an account's email address, phone number, or notification address is requested to be changed, has changed, or has a pending change canceled. In recovery, these addresses can be where tokens are delivered or where account takeover is detected.

Suppose an attacker hijacks a session and changes the recovery email from the account owner's address to their own. If the system only sends a notification to the current email after updating, the notification may go straight to the attacker. The account owner is not alerted via their previously configured channel.

Therefore, the design needs to answer four questions:

1. Are we notifying about a request or a change that has taken effect?
2. Which channels must receive it, and at what point are they determined?
3. What can the recipient do if they do not recognize the change?
4. How does delivery failure affect the workflow?

Notifications help detect and respond to unusual changes. They do not replace identity verification or authorization requirements for changing contact information.

## 2. Distinguishing notification, verification, and approval

Three functions often appear together in emails, yet have distinct meanings:

| Function | Question resolved | What it does not prove by itself |
| --- | --- | --- |
| Notification | Was the recipient informed that an event occurred? | Does not prove they read it or agreed |
| New channel verification | Does the person acting control the new address? | Does not prove they are authorized to change the account's address |
| Change approval | Have the requirements for the operation been met? | Cannot be inferred solely from the provider accepting an email send |

For example, entering a code sent to a new email proves a degree of control over that email. An attacker also controls their own email, so verifying the new channel does not automatically grant permission to change someone else's recovery channel.

OWASP describes an email change flow with a pending state, appropriate authentication checks, and different content for the current address versus the proposed address. Verification details also depend on whether the account has MFA. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address)

The states, message templates, and architectures below are illustrative design models. When applying a specific standard or policy, the specific requirements of that standard or policy must be upheld.

## 3. Clearly identifying what type of information is changing

Not every phone number or email carries the same privileges:

| Data type | Example | Consequence of changing |
| --- | --- | --- |
| General contact info | Newsletter email | May affect communications only |
| Sign-in identifier | Email used to sign in | May change how the account is accessed |
| Recovery address | Email receiving recovery links | May change the path for re-granting privileges |
| Security notification address | Email or push channel receiving alerts | May cause the account owner to lose the ability to detect changes |
| Channel serving an authenticator | Phone number used in an authentication method | May relate to enrolling or replacing an authenticator |

One email field might serve multiple roles. If so, the UI and policy must explain which roles the change affects.

A “update contact information” operation must not silently replace an authentication method without applying the corresponding requirements. If the user has lost their password, MFA, passkey, or device, granting permission to change a channel must rely on an authorized recovery workflow.

NIST SP 800-63B-4 considers independent notification part of fraud detection for account events, including recovery. Section 4.6 specifies notification addresses and guidance for when the recipient repudiates the event. [NIST SP 800-63B-4, Section 4.6](https://pages.nist.gov/800-63-4/sp800-63b.html#account-notifications)

## 4. Selecting recipients from pre-change context

A common mistake:

```text
update account.email = newEmail
send notification to account.email
```

After the update line, the system no longer uses the old address for alerts. If a worker processing later reads the current email, the problem remains even when notifications are generated asynchronously.

One design approach is recording recipient roles bound to the event:

```text
changeId
accountVersionBefore
previousNotificationRecipientRefs
proposedContactRef
eventType
occurredAt
policyVersion
```

Each `RecipientRef` must point to protected recipient data appropriate to the event, not merely to a “current email” attribute that can be overwritten before sending.

Distinguish:

- **Previously configured channel:** appropriate for alerting about a change involving it.
- **Proposed new channel:** needs to receive verification content or appropriate details about that proposal.
- **Other independent notification channels:** used according to policy and applicable requirements.

If the old channel was reported lost or compromised, do not treat access to it as sufficient evidence to restore privileges. Notifications to that channel must also not contain recovery secrets. A handling path with appropriate evidence and an independent channel is needed.

Do not automatically restore an old address just because it is in history: that address may have been abandoned, compromised, or changed for a valid security reason.

## 5. Notifying by change state

An illustrative flow might include:

```mermaid
stateDiagram-v2
    [*] --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> VERIFIED: Verify new channel
    VERIFIED --> PENDING_POLICY: Policy conditions remain
    PENDING_POLICY --> EFFECTIVE: Eligible to complete
    PENDING_VERIFICATION --> CANCELED: Cancel request
    PENDING_VERIFICATION --> EXPIRED: Expired
    VERIFIED --> CANCELED: Cancel request
    PENDING_POLICY --> CANCELED: Cancel request
    EFFECTIVE --> [*]
    CANCELED --> [*]
    EXPIRED --> [*]
```

This model can be simplified if the system has no policy waiting period. State names and counts are examples, not a standard requirement.

| Event | What must be stated clearly | What to avoid |
| --- | --- | --- |
| Change proposal received | A request exists; the address is not yet effective | Writing “changed successfully” |
| New channel verified | Channel verified; other conditions may remain | Equating channel verification with full approval |
| Change takes effect | What changed and since when | Vague statements without clear status |
| Request canceled or expired | The proposal is no longer continuing | Claiming all sessions or privileges were restored |
| Unauthorized report received | Report received and next step | Promising the account is safe before handling finishes |

If there is a waiting period, clearly notify the effective timestamp and timezone. Do not treat a fixed number of hours as a standard for all accounts. Wait duration is determined by policy and does not itself replace required evidence.

## 6. Minimum notification content

A useful notification typically includes:

- Clear service name.
- Type of change and current status.
- Event timestamp with timezone.
- Reduced-detail information to recognize the change when needed.
- Next step if the recipient is the requester.
- Handling path if the recipient did not make the change.
- How to independently access the official app or site.

Avoid putting passwords, OTPs from other sessions, recovery codes, ID document images, or full details of other contact channels into notifications.

Device names or IP-inferred locations have only contextual value. If used, avoid describing them as definite proof of who acted. In many cases, timestamp and operation type are enough for users to recognize.

Partially masked emails or phone numbers can still be private data. Include them only when the recipient needs them to understand the event and is already authorized to receive that information.

## 7. Notification template for the old channel

Example when the proposal is still pending:

```text
Subject: Request to change recovery email

We received a request to change the recovery email
for your account at 21:15 on 23/11/2026 (UTC+7).

This change is not yet in effect.

If you made this request, continue the steps in the app.
If you did not make it, open the app or visit the official
site and select Security to report an unauthorized change.

Never share passwords, OTPs, or recovery codes with anyone
contacting you claiming to be support staff.
```

The timestamp above is illustrative data only. Actual content must pull the exact time and state of the event.

If the system provides a direct reporting link, explain the link's exact function. Do not label it “recover account” when it only submits a report for review.

Once the change has taken effect, the notification template must update its status sentence, for example:

```text
Your recovery email was changed at 21:20 on 23/11/2026 (UTC+7).

If you did not make this change, start the account protection
workflow via the official app or site.
```

Do not keep “is not yet in effect” from the old template after the transaction has completed.

## 8. Verification template for the new channel

The recipient on the new channel could be someone else if the address was mistyped. Notifications should limit information about the old account:

```text
Subject: Verify proposed email address

This address was just proposed as a security contact email
on our service.

If you are performing this action in the app,
use the verification step provided to continue.

Verifying this address does not mean all changes have taken effect.

If you did not perform this action, do not proceed with verification.
You can use the instructions on the official site to report a misdirected email.
```

If the notification contains a verification code or link, that secret must be dedicated solely to verifying the new channel for that exact transaction. Do not reuse a single token to simultaneously sign in, remove MFA, and change the recovery address.

Do not send the new channel the full old address, old phone number, or security history before appropriate disclosure grounds exist. Controlling a new address does not automatically grant permission to view data of the account proposed for linking.

## 9. The “I did not make this change” link

This feature has security value, yet can also become a faulty privilege-granting path.

A reporting link should have a clear scope, such as:

```text
REPORT_UNRECOGNIZED_CONTACT_CHANGE
```

It can open an intake UI for reports and appropriate handling steps. It should not automatically grant a full session or let whoever holds the link change all authentication methods.

If allowing a pending proposal to be paused using a capability in the notification, define:

- Which exact transaction the capability binds to.
- Expiration and usage state.
- Permitted scope of pausing.
- How to prevent replay, abuse, and concurrent race conditions.
- Evidence required for long-term privilege changes.

In particular, do not automatically revert the email to the old address and sign the user in just because they clicked the link. An old mailbox or forwarded email may be in someone else's hands.

### 9.1. Do not perform sensitive operations with GET alone

Email scanners may access links before the user. Opening the page should display minimal information and require an active action in the next step, with appropriate server-side checks.

By HTTP semantics, GET is a safe method primarily intended for reading. Therefore, do not bind approving an address change, canceling a change, or granting account privileges directly to GET. [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)

Using POST does not solve everything on its own: capability, state, purpose, and CSRF protection when using session cookies still need verification.

### 9.2. Do not treat a report as account owner verification

Someone with the link can report suspicion. The workflow needs to separate receiving that signal from concluding who owns the account and who gets privileges re-granted.

Temporary protective measures must have a clear scope and policy to balance takeover risk against disruption risk.

## 10. Tying notification delivery to data transactions

If a change saves successfully but the process stops before sending email, the alert can be lost. If sent before saving and the transaction fails, the user receives a notification about a change that never took effect.

An illustrative architecture is the **transactional outbox**:

```text
Within the same data transaction:
    check permissions and account version
    write change state
    write notification event with recipient context
commit

Sending worker:
    read outbox event
    select template matching event type
    resolve recipients from protected context
    send via provider
    record delivery status
```

Outbox events must reflect committed state. If only a proposal was created, the event is `CONTACT_CHANGE_REQUESTED`; only once effective is the event `CONTACT_CHANGE_EFFECTIVE`.

An illustrative schema:

```json
{
  "eventId": "opaque-event-reference",
  "changeId": "opaque-change-reference",
  "eventType": "CONTACT_CHANGE_EFFECTIVE",
  "accountVersion": 18,
  "recipientRoles": [
    "PREVIOUS_NOTIFICATION_CHANNEL",
    "VERIFIED_NEW_CHANNEL"
  ],
  "templateVersion": "contact-change-example-v1",
  "occurredAt": "2026-11-23T14:20:00Z"
}
```

The example shows only recipient roles. Real systems need protected references or snapshots to identify the exact addresses. Do not write tokens, secret-bearing URLs, or full contact information into operational logs when tracing events.

## 11. Retries, duplicates, and late-arriving events

A worker might send successfully and crash before marking completion. On restart, it can send duplicates. Therefore, mechanisms are needed to limit resends per event, recipient role, and channel.

If the provider supports idempotency keys, a key per logical send can be used. However, do not promise “exactly-once delivery” merely because of a queue or a database flag.

Points to clarify:

| Situation | Design handling |
| --- | --- |
| Provider temporarily fails | Bounded retries and monitoring |
| Address cannot receive mail | Log error, use appropriate workflow or alternative channel |
| Subsequent change occurs before send | Preserve exact event context and avoid stale links |
| User already canceled the proposal | Do not keep sending emails asserting the proposal is pending as if uncanceled |
| Duplicate send of the same event | Use event ID and consistent content |
| Multiple consecutive changes | Track versions so actions are not applied to the wrong transaction |

If an old email arrives late, content should include the event timestamp so the user understands the sequence. Action links must check current state, rather than relying only on the state recorded when the notification was created.

Do not redirect an old event's recipient to the current address just to “update delivery details”; doing so can cause alerts through the pre-change configured channel to be lost.

## 12. Distinguishing delivery status from security status

The following states are not synonymous:

```text
OUTBOX_RECORDED
    ≠ PROVIDER_ACCEPTED
    ≠ DELIVERY_REPORTED
    ≠ USER_READ
    ≠ USER_APPROVED
```

A provider accepting a send request does not guarantee the user received it. An email open signal can also be generated by software or privacy protection mechanisms. Do not treat it as proof of approval.

If receiving a notification is a workflow requirement, that condition must be defined precisely. A requirement needing active confirmation cannot be satisfied solely by successful delivery status.

For persistent failures, the system needs clear behavior: keep the proposal pending, switch to another permitted channel, or escalate to support handling. Do not automatically relax recovery requirements because an email failed to deliver.

The UI should state only what is known. For example, “processing notification delivery” differs from “account owner has been notified and agreed”.

## 13. Privacy, anti-abuse, and support paths

Security notifications can still reveal which service an account uses or that a contact method recently changed. Therefore:

- Do not put sensitive data in subjects or previews unless necessary.
- Send only content appropriate to the recipient's role.
- Use clear official domains and access paths; avoid hard-to-recognize shortened links.
- Never ask users to reply to emails with passwords or OTPs.
- Rate-limit change initiation and resends to prevent harassment.
- Do not turn marketing opt-outs into an arbitrary switch to disable necessary security alerts.

Before verification, a public form should not confirm account existence or list old channels via on-screen messages. Sending alerts must be tied to qualifying events, not every time an outsider enters an email.

People who no longer have access to the old channel need a support path based on an appropriate recovery workflow. Do not require them to endlessly verify with the very channel they lost. At the same time, do not let support staff bypass requirements just because a caller reads out the old email correctly.

## 14. Common design mistakes

| Mistake | Consequence | Better design direction |
| --- | --- | --- |
| Sending only to the new email | Account owner may never know | Determine notification channels before and after change |
| Verifying the new email is enough to change recovery | Attackers only need to control their own email | Check authorization to change and separate evidence |
| Proposal email says “changed successfully” | Users misunderstand state | Select template based on committed event |
| Worker reads current email at send time | May send alert to the wrong person | Preserve event's recipient context |
| GET on self-cancel or approval links | Scanners can trigger unintended operations | Open a safe page, separate checked actions |
| Unauthorized-report link grants full session | Notification becomes a takeover path | Scope capability to purpose |
| Immediately restoring old address | May restore a compromised channel | Verify and apply recovery policy |
| Provider acceptance equals user consent | Grants privileges on non-existent evidence | Separate delivery state and approval |
| Retries create multiple emails or actions | Causes confusion, abuse | Deduplicate and check versions |
| Delivery error bypasses checks | Lowers recovery assurance | Maintain requirements and provide appropriate branch |

## 15. Principles to apply

Contact change notifications must reflect accurate state, reach the right recipient roles, and provide handling steps users can take safely. A verified new channel does not by itself prove authority to replace an old channel; a sent notification also does not by itself prove the recipient agreed.

Bind notifications to data events, protect recipient context, and restrict privileges of action links. By doing so, notifications support detecting unauthorized changes during recovery without creating an extra out-of-policy privilege-granting path.
