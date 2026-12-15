# Recovery initiation notification

## 1. What event does an initiation notification confirm?

A **recovery initiation notification** informs the account owner that the system has recorded a recovery request associated with the account. The request may be to reset a password, regain access after losing MFA, recover after losing a passkey, or replace an authentication device.

The recovery initiation event does not prove who made the request. A stranger who knows the login email can also submit a request. Therefore, the notification must accurately describe what the system knows: that a request has been received, with a specific purpose and timestamp. Do not write “You requested” if the initiator has not been authenticated.

This notification helps users recognize unexpected activity and know how to review or report it. It does not by itself verify identity, approve recovery, change a password, remove MFA, register a passkey, or create a login session.

| Message | Confirmed event | Privileges granted by receiving or reading |
| --- | --- | --- |
| Response on the request page | The system has received input under the public contract | No privileges over the account |
| Initiation notification | A recovery request was recorded within the described scope | No privileges to perform recovery actions |
| Message containing a challenge or continuation link | An evidence-checking mechanism was issued | Only the privileges defined by the challenge policy upon valid verification |
| Completion notification | A specific change has actually completed | Does not by itself grant additional login privileges |

A product may combine the initiation notification and continuation instructions in the same email. In that case, the part containing the token must be designed as a separate security challenge. Do not treat the entire email as an ordinary notification and overlook the token's scope, expiration, and usage controls.

This article uses an illustrative design for an account recovery service. The states, data fields, and orchestration rules below are design recommendations that must be adapted to the product's threat model, not mandatory settings of a specific provider.

## 2. Choosing when to generate the notification

The trigger point must correspond to a persisted internal event. For example: the system has identified the account, accepted a recovery request under policy, and committed the recovery request. If the request creation transaction rolls back, do not send a message saying that the request was created.

The intake flow can distinguish three internal outcomes:

1. No matching account exists or the request is ineligible to create a transaction.
2. A valid transaction exists, but the notification is throttled or coalesced under anti-abuse policy.
3. A valid transaction exists and a notification intent is persisted for processing.

These outcomes do not necessarily need to be exposed differently at an unauthenticated endpoint. A response may be:

> If the information matches an account and the request is eligible, instructions will be sent through a registered channel.

Do not return a masked recipient address, notification ID, or delivery status only on the branch where the account exists. Such differences can become account enumeration signals even when the main message text is identical.

The [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent responses, limiting timing differences, and preventing excessive automated requests. This is the basis for separating the public response from the internal sending decision in this example.

Asynchronous processing decouples delivery time from the HTTP request, but does not by itself guarantee that both branches take the same amount of time. Avoid easily distinguishable fast-exit paths and avoid exposing lookup results in other public fields.

## 3. Recipients must come from a trusted source

The security notification recipient address must be selected from account data and policies controlled by the server. A “new contact email” field entered by the person undergoing recovery is not yet eligible to replace the account owner's notification channel.

For example, someone enters the victim's email to open a request, then provides their own address as the “result notification email.” If the system sends all alerts to the new address, the requester can both control the flow and hide the activity from the account owner.

A reference to a verified contact version can be stored, such as a registered email address or security channel. This reference should clearly reflect which policy selected it and at what time.

| Scenario | Handling that must be defined |
| --- | --- |
| Account has a verified security email | Select the contact according to policy; do not take an arbitrary address from the request |
| User reports a lost phone | Do not assume SMS to that phone is an accessible channel |
| Device containing a passkey is lost | Another registered alert channel may be used; the alert channel does not by itself become evidence replacing the passkey |
| No available receiving channel remains | Record the limitation and apply an appropriate recovery branch; do not automatically relax verification conditions |
| Contact changes while the job is pending | Re-evaluate the contact version and policy; do not automatically redirect the job to the new address |

Selecting the contact at event creation time and checking before sending are two different tasks. Storing the selected version helps explain the initial decision. Re-checking helps avoid sending to a revoked contact. If policy requires sending alerts to both the old and new addresses when changing a contact, represent them as separate send intents with clear reasons.

Do not retroactively modify the recipient history of an already-sent notification to make it look like the current account configuration.

## 4. Content must be clear and disclose minimal data

The notification should let the recipient know the event, timestamp, requested action, and how to review it safely. Product name and tone must be consistent so users can easily recognize it.

A plain notification email template might be:

~~~text
Subject: Account recovery request recorded

The system has recorded an access recovery request
associated with your account.

Recorded at: 2026-11-24, 14:30 (UTC+07:00)
Request details: Access recovery after losing authentication device

This notification records the initiation of a request;
it does not confirm that recovery has completed.

If you are making this request, please continue following the instructions
in the official app or recovery page you already opened.

If you do not recognize this activity, please open the app directly
or type the official website address to check the Security section
and report the unwanted request.

Support staff will never ask you to send your password,
verification codes, or backup codes to handle this notification.
~~~

This is a template for a notification without a challenge. If the user is signed out, the referenced page must provide a support path suitable for that state; do not force them through a feature accessible only after recovery is already finished.

Do not write “your password is still safe” or “no changes have been made to your account” based solely on the request creation time. When the email arrives late, other events may already have occurred. Content should tie to the observed event rather than asserting an unchecked current state.

Do not include in a plain notification:

- Passwords, OTPs, backup codes, cookies, private keys, or verification dossier contents.
- Internal conclusions about evidence trustworthiness, risk scores, or detailed approval reasons.
- Device names, locations, or IPs self-reported by the client but presented as verified facts.
- Full email addresses, phone numbers, or personal identifiers when the purpose is only to recognize the event.

If an estimated location from the network is shown, express the appropriate level of certainty and consider privacy. Do not use that location to conclude who opened the request. For lock-screen push notifications, content should be shorter and less detailed than the security page after authorization checks.

## 5. Review links must not become unintended privilege-granting paths

A plain notification may point to a security page on a preconfigured domain. This page must check permissions before disclosing transactions or performing actions. Knowing a request ID or clicking a detail link does not by itself prove account ownership.

Some useful design rules:

- Build URLs from a server-managed official origin; do not concatenate domains from request input.
- Do not use URL shorteners or domains that make it hard for the recipient to recognize the service.
- Do not allow navigation parameters to redirect to an arbitrary address.
- Do not place an account-modifying action directly on a GET request just because the user opened the message.
- Do not let email preview bots or link scanners accidentally approve, cancel, or consume recovery privileges.

If the product needs a “Not me” button, define the permissions of that button. A capability that only allows reporting a specific request must be restricted to that exact purpose; it must not change the password, sign out all devices, or disable MFA. The design can open a confirmation page and apply additional checks before sensitive impacts.

Do not automatically lock the account or revoke all sessions solely because an unauthenticated person submitted a recovery request. A high-impact protective action needs its own grounds and policy; otherwise, the alert feature can be turned into a denial-of-service tool.

## 6. Preventing notification flooding while preserving security signals

Initiation notifications can be abused to flood mailboxes, cause annoyance, or train users to ignore an important alert that arrives later. Limiting at the IP level is insufficient if the attack source is distributed; limiting solely by account is also insufficient to protect the entire sending infrastructure.

A control model may combine:

| Scope | Purpose |
| --- | --- |
| Request source | Limit automation and anomalous traffic |
| Target account or contact | Limit the number of notifications a victim must receive |
| Tenant and system-wide | Protect budget, queue capacity, and providers |
| Notification type | Separate initiation policy from approvals, factor changes, and completion |
| Specific request | Coalesce unnecessary resend requests |

Cooldowns and budgets must be defined per product. There is no single number suitable for all lost-password, MFA, and passkey flows. In a multi-instance system, budget consumption decisions need proper concurrency control; checking locally and updating later can allow multiple workers to exceed the limit simultaneously.

Distinguish **technical deduplication** from **business-level rate reduction**:

- The same event delivered to a worker twice: use a stable identifier so two new send intents are not created.
- Two different requests targeting the same account: those are two events, even if policy may coalesce or throttle notifications to the recipient.

When an alert is throttled, retain a minimal internal audit trail of the decision and reason. A summary can be displayed in the security area when the user has access. Do not drop all subsequent alerts just because an attack source has exhausted the initiation notification budget.

Specifically, notifications that MFA was replaced or that the account was recovered need their own policy. Sharing one cooldown across all message types can let a burst of spam requests obscure higher-impact events.

## 7. Persisting send intent alongside the initiation event

The design must handle the gap between committing the recovery request and calling the email or SMS provider. Sending before commit can produce a notification for a nonexistent request; sending after commit without persisting the job can lose the notification if the process stops.

A transactional outbox can be used: in the same transaction as the request, save the event and the forwarding intent. After commit, a worker picks up the job and performs delivery. The outbox avoids making the provider call part of the database transaction.

[AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) describes how to handle this dual-write problem and notes that relays can duplicate messages, so consumers must be able to recognize duplicates.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant D as Database
    participant W as Notification Worker
    participant P as Provider
    U->>R: Submit recovery request
    R->>R: Apply intake policy
    R->>D: Commit request and notification intent
    R-->>U: Consistent public response
    W->>D: Claim committed job
    W->>W: Check contact, policy, and send deadline
    W->>P: Send with stable delivery identifier
    P-->>W: Acceptance result or error
    W->>D: Persist delivery result
~~~

The diagram depicts the branch where a valid request exists and sending is permitted. It does not require creating a real notification for every input that does not match an account. For branches where sending is throttled, an internal decision can be stored instead of a delivery job.

If the notification is a mandatory control for a recovery branch, define the condition for the workflow to proceed: persisted send intent, provider acceptance, or another condition. Do not let delivery status implicitly become a recovery approval decision.

## 8. Data contract of a notification

An illustrative envelope may carry only references and data needed for the template:

~~~json
{
  "notificationId": "2ab43612-31be-4f37-9561-c92d7122908f",
  "sourceEventId": "907f2c54-b887-42cf-9449-064bc572ed43",
  "type": "RECOVERY_INITIATED",
  "requestId": "551aff05-b6be-49b6-a3b7-a42177d53239",
  "subjectAccountId": "b28bf766-2a43-4ba9-972a-2bb408158401",
  "recipientContactRef": "contact-42-version-3",
  "channel": "EMAIL",
  "locale": "en",
  "templateVersion": "recovery-initiated-v1",
  "policyVersion": "recovery-notification-v2",
  "occurredAt": "2026-11-24T07:30:00Z",
  "sendBefore": "2026-11-24T08:00:00Z",
  "variables": {
    "purposeLabel": "Access recovery after losing authentication device"
  }
}
~~~

The 30-minute send deadline in the data above is only an example of notification freshness. It is not the expiration of a recovery token or a waiting period before replacing MFA. Each kind of deadline must have its own meaning.

Meaning of the field groups:

- **Origin:** source event and request link the notification to the committed event.
- **Destination:** contact reference selects the exact version without placing the recipient address in every intermediate message.
- **Reproducibility:** template version, locale, and policy explain the selected content.
- **Freshness:** event timestamp and send deadline help identify stale jobs.
- **Presentation data:** contains only variables allowed by the template; do not serialize the entire recovery request.

Internal references remain data requiring access control. Do not return the raw envelope to unauthenticated callers or put it in public URLs. The final provider may need the actual address to deliver; using a contact reference only reduces copying scope, not the responsibility to protect that address.

Templates and action labels must be chosen from server-controlled values. Any user-originated content must be properly encoded when rendering HTML, and must never be injected directly into email headers.

## 9. Delivery status must have its own semantics

A job can be managed through the following states:

| Status | What the system knows |
| --- | --- |
| PENDING | Job has been saved and not yet claimed by a worker |
| LEASED | A worker holds processing rights for a limited time |
| PROVIDER_ACCEPTED | Provider accepted the send request |
| DELIVERY_REPORTED | A delivery report exists with provider-defined semantics |
| RETRY_WAIT | A transient error occurred that is eligible for retry |
| DELIVERY_UNKNOWN | Unknown whether the provider received or sent the message |
| FAILED | Job terminated under error-handling policy |
| SUPPRESSED | Policy intentionally chose not to send |
| EXPIRED | No longer appropriate to send because the deadline passed |

Provider acceptance does not mean the user received or read the message. A successful delivery report also does not prove the reader is the account owner. Delivery status must not be used as sufficient evidence to reset a password or replace MFA.

A difficult case is a timeout after sending: the provider may have received the message while the worker failed to persist the result. Marking it “not sent” and resending immediately can create a duplicate. If the provider supports idempotency, use the same identifier for the same send intent across retries, strictly following their supported contract and retention window. If a reconciliation API exists, use it to resolve unknown states.

Without cross-system deduplication, accept the possibility of duplicate sends and set a bounded retry policy. Do not claim emails are delivered exactly once merely because the notification table has a unique constraint.

Workers with leases need safe claiming and result-saving mechanisms when leases expire. A stale worker must not overwrite the result of a newer processing attempt just because it resumed after a timeout. A lease version can be used to guard updates, while still requiring mechanisms to handle external side effects.

## 10. Late jobs and requests whose state has changed

Before sending, the worker needs to know whether the notification is still appropriate. An initiation job may be processed after the request has already been canceled, expired, or completed. If it literally sends “continue recovery now,” the recipient may mistakenly believe the request is still active.

Policy must distinguish two purposes:

1. **Time-sensitive instructions:** useful only while the request remains eligible to continue; once expired, do not send stale instructions.
2. **Alerts about an event that occurred:** may still need to be sent afterward, but must state the event time clearly and avoid asserting the current state.

Do not automatically change a notification type from “initiation” to “completion” merely by reading the latest state. A completion notification must be driven by the corresponding completion event. If an old job needs to be superseded, record that decision so it is explainable why a message was not delivered.

Pre-send checks do not completely eliminate races with changes occurring immediately afterward. Therefore, content should remain accurate even when read late; every action path must re-verify state and permissions at the time of use.

## 11. Relationship to MFA, passkeys, and sessions

Losing a device can simultaneously eliminate both the alert channel and the authentication method. This is a scenario that must be anticipated in design, not a reason to treat any email as sufficient evidence replacing all factors.

The [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) specifically discusses resetting and changing MFA factors. When applying this article's notification ideas to MFA or passkeys, preserve the verification requirements of those flows.

An existing session on another device can help the user view alerts. However, permission to view, permission to report, and permission to authorize sensitive actions must be checked separately. A signed-in session does not inherently satisfy recent-authentication requirements or factor-replacement approval policies.

Receiving, reading, or dismissing an initiation alert must never automatically:

- Grant a full session to the person performing recovery.
- Elevate the authentication level of an existing session.
- Revoke all sessions of the account owner.
- Confirm a new device as trusted.

If a stronger response is needed upon detecting signs of takeover, that is an account-protection decision with its own grounds and must be recorded with an appropriate event.

## 12. Applied scenario

An account has a verified security email and has lost the phone containing its MFA app. The user opens a recovery request. Around the same time, another source generates multiple requests against the same account.

Handling in the illustrative design:

1. The intake endpoint returns no public differences that confirm account existence or disclose the security email.
2. Eligible requests are persisted together with the event and notification intent; intake does not yet alter MFA or create a new session.
3. The recipient is selected from the verified security email. A new contact email entered in the request does not automatically replace the alert destination.
4. Per-account and per-source policies throttle repeated initiation messages; abuse audit trails remain stored where authorized access applies.
5. The worker sends the first notification but encounters a timeout. The job is handled as an unknown outcome rather than assuming the message was definitely not sent.
6. If an initiation notification arrives late, its content still describes the initiation timestamp. The review page checks the current state instead of trusting stale email text.
7. If MFA is later actually replaced, the completion event generates its own alert under the factor-change policy; the initiation message budget does not suppress this alert.

At every step, keep three conclusions separate: **whether the request started**, **how far the notification has been processed**, and **whether the recovery action has been authorized or completed**. Only the corresponding facts may be used to update each conclusion.
