# Old phone number notification

## 1. The role of alerts in account recovery

In the **Phone Number Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, changing a phone number can redirect where sign-in codes, recovery codes, or security alerts are delivered. If an attacker makes the change silently, they can consolidate control before the account owner detects it.

**Old phone number notification** is an alert about an event related to replacing or removing a phone number, sent to the number validly established prior to the change. Its purpose is to help detect and respond to anomalous activity. Sending an alert does not by itself prove the requester has authority to change the number.

For example, Lan registered number A as her security channel. A request proposing to switch to number B appears after Lan's session is stolen. An alert to A can help Lan spot the request before B is activated. However, if A has suffered a SIM swap or been reassigned to someone else, the recipient of the alert may no longer be Lan.

Therefore, a secure design must simultaneously answer three questions: which number is actually the account's old number, what the current holder of that number is permitted to know or do, and how the system handles cases where the alert cannot reach the real owner.

OWASP considers replacing MFA factors a high-risk operation, recommending re-authentication with a registered factor and notification via an out-of-band channel such as email or push. Alerting the old number is one component of a detection design, to be combined with authorization evidence and appropriate independent channels. [OWASP — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 2. Distinguishing alerts, verification, and approval authority

The following three message types may all use SMS, yet serve different purposes:

| Message type | What does it prove or support? | What must not be inferred? |
| --- | --- | --- |
| Alert to old number | A security event occurred that the user should review | The current recipient is definitely the account owner |
| New number verification code | The presenter can receive messages at the new number during that check | They have authority to manage the account being modified |
| Authentication challenge via bound number | Possession evidence according to a policy-accepted mechanism and trust level | All SIM swap or privilege revocation risks have been eliminated |

Do not use the same token for all three purposes. If a product requires approval via the old number, that must be a separate authorization step with conditions, attempt limits, and lost-number handling. A message labeled an "alert" must not silently become proof of approval merely because someone replies to it.

NIST SP 800-63B-4 requires independent notification for events such as account recovery and authenticator binding, along with instructions when the user repudiates the event. This supports fraud detection design; it does not turn delivering a notification into authenticating the recipient. [NIST — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

### Must identify the role of the number being changed

An account may have separate delivery, contact, SMS MFA, and recovery phone numbers. An alert for a delivery number change does not automatically apply to replacing an authenticator; conversely, editing a contact field must not alter the OTP-receiving number without authorization.

The event must state the exact scope, such as `REPLACE_SMS_AUTHENTICATOR` or `CHANGE_RECOVERY_PHONE`. Services using phone numbers must distinguish roles rather than all reading a single `phoneNumber` field and inferring privileges.

Changing a number also does not automatically remove other MFA, delete passkeys, issue new recovery codes, or create a sign-in session. Those effects require corresponding policies and evidence.

## 3. The "old number" must come from authoritative data

### 3.1. Do not let the client choose the alert recipient

Before a change takes effect, the server retrieves the registered channel record from the account and stores a recipient reference or snapshot for the event. Never accept an arbitrary `oldPhoneNumber` field from the client to decide where to send security SMS messages.

A request might look like:

```json
{
  "proposedPhoneNumber": "<new-number-in-supported-format>",
  "reauthenticationProof": "<server-verified-evidence>"
}
```

The server determines the account from the authorized context, resolves the old channel itself, and verifies the evidence itself. Fields such as `oldPhoneVerified=true`, `skipOldNotification=true`, or `recoveryApproved=true` carry no authority merely because the client sends them.

Knowing that number A once appeared in an order or the account's address book is not sufficient to treat A as an established security alert channel.

### 3.2. Snapshot the exact pre-change point

Suppose the system updates `account.phone` from A to B and a worker later reads `account.phone` to send an alert "to the old number." The notification would go to B—potentially the attacker's number.

The event must be bound to the recipient record as of the moment before the change:

```text
PhoneBinding
  bindingId, accountId, role
  normalizedNumber, bindingVersion
  establishedAt, lastVerifiedAt
  status

PhoneChangeEvent
  eventId, changeId, accountId, eventType
  oldBindingId, oldBindingVersion
  oldRecipientSnapshotRef
  occurredAt, dispatchDeadline
```

This is a conceptual model. If only `oldBindingId` is stored, the referenced record must preserve the old destination throughout processing; never mutate the number inside the same record and cause historical events to point to B.

The snapshot may contain encrypted contact data or a reference to a protected store. Never place plaintext numbers in job names, tracking URLs, or log keys.

### 3.3. A snapshot does not mean indefinite sending

A phone number is a destination that can change holders. An alert event needs a dispatch deadline and a policy on whether the destination remains appropriate to receive information.

The worker uses the snapshot to avoid sending to the new number by mistake, while still checking revocation status, reassigned-number reports, and current sending restrictions. If the snapshot is no longer permitted for use, record the suppression reason and select another established channel; never substitute the new number as recipient.

After a number change, a completion alert may be sent within a short transition window to A per policy. This transition alert entitlement does not keep A as a long-term sign-in or recovery code channel.

If A and B normalize to the same destination under valid system rules, recognize this as a no-op request. Do not generate endless alerts merely for whitespace or country-code formatting differences.

## 4. When the old number is no longer trustworthy

### 4.1. SIM swap, porting, and lost devices

An attacker can hijack SMS reception at A without changing the number value in the database. The alert is then delivered to the "right number" yet reaches the wrong person.

NIST notes considering indicators such as SIM changes, device changes, and number porting before using PSTN to deliver out-of-band authentication secrets. These indicators relate to channel trustworthiness; an alert sent over the compromised number itself does not create independent evidence. [NIST SP 800-63B-4 — Authentication Using the PSTN](https://pages.nist.gov/800-63-4/sp800-63b.html).

For alerting flows, security email or push notifications to previously bound devices can be added. A push to a device newly enrolled within the request under consideration does not have the same detection value for the previous owner.

If there are grounds that A is compromised, do not send password reset or sign-in codes to A merely to preserve a familiar workflow. Handle A's authentication privileges under incident procedures; a minimal warning, if policy still allows sending it, must carry no account recovery authority.

### 4.2. Number reassigned by the carrier

A number verified years ago does not guarantee the current holder is the original registrant. An alert could disclose that an individual or account once used the service.

The system should store appropriate statuses such as `ACTIVE`, `SUSPECTED_COMPROMISED`, `RETIRED`, or `REASSIGNMENT_REPORTED`, along with update timestamps and grounds. This is the lesson's model, not a mandatory status list from a standard.

If credible grounds exist that the number was reassigned, stop sending account-disclosing alerts or dispute tokens there. When needing to reach the account owner, use an established independent channel or an appropriate support branch.

Reports of "I no longer use this number" and "this number does not belong to me" both require evaluating source and impact. A public report must not automatically grant authority to change numbers or take over an account; at the same time, the system needs a way to accept reports to reduce misdirected messages.

### 4.3. Losing the old number does not mean losing all recovery capability

If a user can no longer receive SMS at A yet still has a passkey or another bound method meeting policy, that method can be used for the replacement authorization step. Alerts to A must not become the sole mandatory requirement trapping legitimate users.

If they have lost all necessary authentication evidence, an account recovery flow with appropriate evidence is needed. Never accept "I cannot receive the old SMS" and verify only B to transfer the account to B.

Alternative channels must be chosen from established relationships or approved verification procedures. Never take a new email declared by the caller and call it an independent notification.

## 5. When should alerts be sent?

Not every entry of a new number warrants an SMS to the old number. A public caller could try unlimited inputs; if every attempt triggers an alert, a protective feature becomes a harassment tool.

An illustrative policy distinguishes milestones:

| Milestone | What can be sent to the old number? | Key condition |
| --- | --- | --- |
| Unverified public request | Usually no individual alert per call | Prevent outsiders from generating spam or account lockouts |
| Request passed intake authorization | Alert that a number replacement was proposed | Content must not state the change is already complete |
| Request entered waiting period or hold | Necessary updates, frequency-capped | Send only when helpful for response |
| Number change committed successfully | Alert that security number changed | Resolve recipient from old data, not current primary number |
| Request cancelled or closed | Outcome notice if required by policy | Do not restore auth privileges to old number solely because a notice was sent |

These milestones are design choices, not a requirement that every system send all five SMS types. Email or push can be used for some milestones to reduce noise and preserve reliable reachability.

### Send beforehand to give a chance to respond

Alerts become useful while there is still an opportunity to hold or cancel the request before B gains authentication privileges. If the product has a waiting period, clearly define when the wait begins and how alert delivery failures affect completion.

Creating an outbox row does not mean the account owner has been alerted. If policy requires issuing an alert before switching, define the accepted evidence threshold—for example, the provider accepted the notification across an appropriate independent channel set. That threshold still does not prove the user read it.

Do not let delivery errors to A trap every legitimate request forever. Policy needs a fallback to an alternative channel or an authorized exception process. Never drop authorization conditions because "SMS failed too often."

### Send afterward to detect changes that already occurred

Completion alerts must only be issued from committed events. If the number update transaction rolls back, the system must not send an SMS claiming the number changed.

When a request is cancelled very quickly while the initiation alert is still in the queue, the worker must check whether the old message remains appropriate. Outdated initiation alerts can be suppressed and an appropriate outcome sent per policy. Never rewrite the content into a different conclusion while keeping the original event type and trace.

A completion alert to A does not mean A can still receive OTPs. Transition notification eligibility and authentication privileges must remain separated in data and across endpoints using the number.

## 6. Writing helpful content while limiting disclosure

SMS messages can appear on lock screens, shared devices, or the phone of a newly assigned holder. Content should be sufficient for the user to know what to do while avoiding unnecessary account data in the message.

An illustrative initiation alert:

> A request was made to change your security phone number in the app at 14:20 ICT. If you did not request this, open the app yourself and go to Security to review.

An illustrative completion alert:

> Your security phone number was changed at 09:15 ICT. If you did not perform this change, use Security Help inside the official app.

This is illustrative content, not a guarantee that every provider or country supports the exact same delivery format. Service names, languages, and formatting must fit the deployed product and channel.

| Consider including | Avoid unless strictly necessary |
| --- | --- |
| Exact event type and status | Passwords, OTPs, recovery codes, or sign-in links |
| Timestamp with explicit timezone | Full email, username, or list of accounts |
| Instruction to open official app or domain directly | Full new number, transaction data, or personal profile |
| How to report unrecognized activity | Exact location, full IP, or detailed device data |
| Reminder that support never asks for secret codes | Requesting a callback to an arbitrary phone number from the request |

Even the service name can reveal an association with a sensitive organization. Masking the number or omitting the username does not make an SMS anonymous. When the old channel is determined inappropriate, the right choice may be not sending event data over that channel.

Partial new numbers can be shown after the user opens the app and authenticates appropriately. There is no need to cram full details into an SMS for someone to make decisions right on a lock screen.

### Avoid training users to click links and read codes to support

Designs should prioritize instructing users to open the official app directly. If an SMS includes a URL, the origin must come from trusted configuration, use HTTPS, and never allow clients to inject redirect targets.

Do not use unfamiliar shortened domains in a message demanding urgent action. Avoid messages like "reply with OTP to prevent losing your account," as that encourages the exact behavior scammers exploit.

Support staff do not need users to read passwords, OTPs, or recovery codes over the phone to confirm receiving an alert. Lookup event IDs, if present, must never simultaneously act as secrets granting account access.

## 7. What is the alert recipient permitted to do?

### 7.1. Dispute authority must be narrower than recovery authority

The application may offer an "I did not request this change" option. When the user still has a valid authentication method, they sign in or re-authenticate to view and handle the request for the exact account.

If an unauthenticated reporting link is needed, the token must have a single narrow purpose, such as `REPORT_PHONE_CHANGE`, bound to `changeId`, revision, expiration, and unused state. It must not grant a session, remove MFA, reset passwords, set a new number, or view the full profile.

A report can place the request into `HELD` for review. That is a protective response to an indicator; it is not yet a conclusion that the holder of A is the legitimate owner. If the token is allowed to cancel the request directly, you must accept and control the risk of a reassigned-number holder causing denial of service.

Do not use caller ID, SMS sender name, or a single `"NO"` text reply as strong evidence to modify an account. Two-way mechanisms must be evaluated against the actual protocol; a reply string does not inherently carry the context and authority of the exact request.

### 7.2. Preventing automated URL fetching side effects

A URL carrying a reporting token should open a confirmation page. State changes are executed via an intentional action such as `POST`, checking the token and appropriate CSRF protection. Never cancel a request solely because a link scanner performed a `GET`.

Bearer tokens need sufficient entropy from a cryptographic random source, an expiration, single use, and protected storage. Prevent tokens from leaking into logs, analytics, referrers, or unnecessary link-tracking systems.

If reporting succeeds, the page only needs to confirm the dispute was recorded and give next instructions. Never return username, email, full new number, or private data merely because the caller holds a reporting token.

### 7.3. Disputes arriving after the number change completed

Before switching numbers, the system can cancel or hold the request under defined conditions. After the switch commits, a separate incident-handling workflow is required.

Do not allow an old link to automatically restore A as an authenticator. The holder of A could be an attacker, a new subscriber, or someone no longer permitted to manage the account.

If the user reports a takeover after the number change, the system must evaluate related sessions, authenticators, and transactions. Revoking sessions or restricting sensitive operations must follow incident-handling policy, not merely opening a public URL.

Holding a request and verifying the account owner should have separate audit trails. If the holder of A disputes a legitimate request from the real owner, the independent verification branch needs a resolution path; do not let every dispute trap the real owner in an endless wait loop.

## 8. Durable delivery without misdirected or duplicate sends

### 8.1. Recording events alongside the business transaction

One implementation approach uses a transactional outbox: write the number change request or result alongside the notification event in one database transaction, then have a worker send post-commit.

The pseudocode below illustrates accepting a request that already has appropriate evidence; it is not a runnable library:

```text
createPhoneChange(accountId, proposedNumber, proof, idempotencyKey):
    validateInputAndVerifyProofMaterial()

    begin transaction
    account = lockAccount(accountId)
    recheckProofScopeAndSecurityVersion(account, proof)

    existing = findRequestForIdempotencyKey(account.id, idempotencyKey)
    if existing exists:
        requireSameRequestPayload(existing, proposedNumber)
        return existing

    oldBinding = loadCurrentBindingForRole(account, requestedRole)
    requireAuthorizedPhoneChange(account, oldBinding, proof)
    requireRequestAndNotificationBudgets()

    change = createPendingChange(account, proposedNumber, oldBinding.version)
    consumeProofConsistentlyWithRequest(proof, change)

    if oldBinding exists:
        recipientSnapshot = captureOldRecipient(oldBinding)
        createOutboxEventOnce(
            change.id,
            "PHONE_CHANGE_REQUESTED",
            recipientSnapshot,
            dispatchDeadline
        )

    commit
    return change
```

If no valid old number exists for that role, never fabricate a recipient; policy either selects another established channel or records that no old target exists. Return paths must end the transaction and release locks per the program's transaction management.

When the number change completes, the transaction must re-read and re-check the request state, source channel version, valid proofs, and recorded disputes. Write the `PHONE_CHANGE_APPLIED` event alongside the successful update; the event uses the protected old-number reference rather than querying the current number to infer the recipient.

### 8.2. Worker reads event, then checks current policy

```mermaid
flowchart TD
    A[Committed security event] --> B[Read old number snapshot]
    B --> C{Within dispatch deadline and contactable?}
    C -- No --> D[Log suppression reason; consider alt channel]
    C -- Yes --> E{Message still appropriate for current state?}
    E -- No --> F[Suppress stale message per policy]
    E -- Yes --> G[Reserve send budget and stable delivery ID]
    G --> H[Send via provider]
    H --> I[Record outcome per provider contract]
    I --> J[Monitor failures and responses via separate flow]
```

Before sending, the worker must ensure the event belongs to the exact account, role, and recipient version, is not past its deadline, and has not been invalidated by a newer security decision. Never replace A with B merely because using A failed.

Checking and reserving a send slot must be consistent with deduplication. If two workers process simultaneously, they must not both create two new deliveries for one alert merely because both saw an unsent status.

A deduplication key can be based on `eventId + recipientBindingVersion + notificationType`. It is not just `phoneNumber`: the same number can have distinct security events requiring separate alerts.

### 8.3. Timeouts and bounded retries

If the provider supports idempotency, retries for the same delivery use the same ID per their contract. Timeouts can happen after the request was already accepted; blindly creating a new delivery can cause duplicate sends.

If the provider does not support idempotency, the "unknown whether sent" state must be represented and handled per a bounded retry policy. Never claim external side effects are guaranteed exactly-once solely through database transactions.

Set appropriate dispatch deadlines, retry counts, and backoff. An initiation alert stuck for days should not continue being sent as though the event just happened, especially if A was removed or reported reassigned.

A restricted or skipped delivery needs an operational reason. Never mark `DELIVERED` just to clear a queue, and never treat delivery failure as user consent.

## 9. Delivery status is not authorization status

Statuses must be defined according to each provider's contract. An internal model may distinguish:

| Internal state | Meaning in system | Must not be inferred |
| --- | --- | --- |
| `QUEUED` | Job persisted for sending | Provider has received it |
| `RESERVED` | Budget and delivery processing lock acquired | SMS has left the system |
| `PROVIDER_ACCEPTED` | Provider accepted request per contract | User has received or read it |
| `DELIVERY_REPORTED` | Delivery report received from sending infrastructure | Recipient is account owner or consented |
| `FAILED` | Grounded failure at some stage | All account protections can be skipped |
| `UNCERTAIN` | External side effect undetermined | Definitely unsent, so create a new alert |
| `SUPPRESSED` | Not sent per policy, with reason | Alert completed successfully |

An SMS delivery report may only reflect a delivery milestone supported by the provider and carrier. Never name metrics `owner_notified` or `user_approved` if the underlying data is only `provider_accepted`.

Specifically, a delivery callback must never transition a number change request to `APPROVED` or `APPLIED`. Delivering an alert and authorizing an authenticator change are two distinct decisions.

### Verifying callbacks and late data

Webhooks from providers must be authenticated via the mechanism they support, checked for the exact sending account, and mapped to an existing delivery. A `deliveryId` sent by an arbitrary request is not enough to update state.

Deduplicate callbacks using event IDs or equivalent mechanisms. Callbacks can arrive out of order; update logic must follow the provider's state contract rather than simply treating the last arriving event as the latest truth.

A late callback arriving after the request was cancelled can update the delivery's send outcome, yet must not reopen the request. Delivery data serves observability and policy evaluation, never overriding the number-change lifecycle.

If no callback arrives, use timeouts and an uncertain state per design. Never infer the account owner silently consented simply because the system received no error report.

## 10. Anti-spam, anti-harassment, and anti-enumeration

### 10.1. Rate-limit both requests and actual SMS messages

A single request might trigger an initiation alert, a reminder, and a completion notice. Counting only requests can result in actual SMS volume being many times higher than expected.

Separate units should be tracked for:

- Incoming requests and active number-change requests.
- Security events permitted to generate alerts.
- Actual SMS messages per recipient, account, tenant, and service total.
- Send attempts, processed callbacks, and reporting token attempts.

A number shared across multiple accounts needs per-destination budgets to avoid multiplying SMS volume by the number of accounts. However, pooling destination budgets does not mean pooling account privileges or disclosing the list of accounts to the number holder.

Thresholds must reflect the system's traffic, risk, and false-positive impact. This lesson does not prescribe a fixed SMS quota as safe for every product.

API-layer limits do not replace send-layer limits. Worker retries, admin API requests, or a legacy support flow can also generate SMS; they must pass through appropriate sending policies.

### 10.2. Do not let quotas obscure a critical event

An attacker may try to exhaust notification budgets before making a real change. Therefore, when alerts are throttled, the system must log this and evaluate what other independent channels remain usable.

Higher-severity new events can be prioritized, duplicate updates coalesced, or established alternative notification paths used. Priority rules must be decided by the server; clients must never attach `critical=true` to send without limit.

Never remove all quotas simply because a notification is labeled "security." Instead, bound impact and clearly define when a number-change request must be held if policy-required alerts cannot be issued.

When the old number is no longer an allowed destination, never automatically forward all SMS to the new number and claim an independent alert occurred. An alternative destination must be evaluated based on its relationship and trust level.

### 10.3. Do not return private state to outsiders

Public endpoints should not return "this number is currently the MFA number of three accounts" or "alert sent to old number ending in 1234" before authorization to view that information exists.

Even `notificationSuppressed` status, the reason the old number was revoked, or a reassignment report can leak account data. Detailed reason codes serve internal systems; authenticated users receive the information needed to continue per their privileges.

A delivery tracking API must not be publicly accessible merely by knowing `changeId`. Unpredictable IDs help reduce guessing, yet never replace access control checks.

## 11. Two applied examples

### 11.1. Legitimate user replaces number, alert helps catch a mistake

Suppose Lan still has a bound passkey and uses it to re-authenticate. Number A is the recovery channel; Lan proposes B.

| Time | Event | Alert handling |
| --- | --- | --- |
| 14:20 | Valid request saved | Snapshot recipient A from pre-change record and create initiation event |
| 14:21 | Provider accepts alert to A | Record accurate send status; do not assume Lan read it |
| 14:22 | Lan enters verification code sent to B | Record reception capability at B; do not transfer privileges from this step alone |
| 14:25 | Lan realizes she mistyped B | Opens app herself and cancels request using valid authority |
| 14:26 | Old job tries to finalize | Reads cancelled state and stops |
| Later | Creates new request for C | Authorizes, verifies, and emits new event per policy |

If there is a waiting period, it is enforced under the separate number-replacement policy. Receiving an SMS at A does not automatically end the waiting period; clicking nothing does not constitute approval either.

If the request genuinely completes, the completion SMS goes to A based on the snapshot if still permitted. B may receive a notification about activation, yet that is a message in a different role; it does not replace alerting the channel established prior to the request.

### 11.2. Old number has been reassigned to someone else

Minh now holds number A, while Lan's account still has a historical link to A. Minh receives an SMS reporting a proposed number change despite not owning Lan's account.

A flawed design sends an SMS containing the username, full email, and a "recover account now" link. Minh could read private data or use the response path to take over the account.

A lower-impact design uses a minimal message carrying no login secrets or recovery authority. If a dispute token exists, its privilege is bound solely to the event with narrow scope; the system does not conclude Minh is the account owner from presenting the token.

When a reassigned-number report arrives, the system must evaluate and update the alert-receiving relationship per procedure. Do not require Minh to sign in to Lan's account just to report a misdirected message; yet a misdirected report must not become authority to alter account settings without verification.

Lan uses an independent channel or recovery process to prove account management authority. Resolving a conflict between an old binding and the current number holder must stay separate from deciding who controls the account.

This example illustrates an important boundary: the accuracy of a phone number in the database and the identity of the person holding the phone are two distinct attributes.

## 12. Observability and testing in deployment

### 12.1. Record events sufficient to explain decisions

Events should answer: which request an alert belonged to, which old channel version was used, under which policy it was permitted to send, when it was sent, and to what level the outcome is known.

Internal reason codes may include `OLD_CHANNEL_UNAVAILABLE`, `REASSIGNMENT_REPORTED`, `DISPATCH_DEADLINE_EXCEEDED`, `RECIPIENT_BUDGET_EXHAUSTED`, `STALE_EVENT_SUPPRESSED`, and `PROVIDER_OUTCOME_UNKNOWN`.

Logs must not contain OTPs, dispute tokens, recovery codes, or full SMS content unnecessarily. Phone number data and channel history need restricted read access, retention limits, and usage bounds.

Useful metrics include:

- Eligible notification events vs. deliveries actually created.
- Latency from business event to first dispatch attempt.
- Provider acceptance, failure, and uncertain outcome rates.
- Suppressed alerts broken down by reason.
- Valid disputes, handling time, and outcomes of number-change requests.
- Users needing support branches due to lost old numbers or lack of independent channels.

Never use phone numbers, tokens, or individual user IDs as unbounded-cardinality metric labels. Use internal IDs with appropriate access controls for specific investigations.

A high SMS send rate does not prove the detection mechanism is effective. Observe latency, real users' ability to respond, and cases where notifications went to untrusted channels. Collect this data strictly within necessary scope.

### 12.2. Test scenario matrix

The following table lists criteria for the implemented system, not test results already run on a product.

| Scenario | Required outcome |
| --- | --- |
| Client sends `oldPhoneNumber` different from bound number | Cannot control alert recipient |
| Primary number updated from A to B before worker runs | Old alert still resolves A from snapshot, never misdirects to B |
| Channel record edited in place | Historical events do not unintentionally point to new address |
| Unauthenticated public request only | Does not generate personal spam or account lockout effects |
| Only B verified | Insufficient to grant account number-replacement authority |
| A reported reassigned | Handled per recipient policy; no secrets or private data sent to unsuitable target |
| A suffered SIM swap | Do not treat SMS to A as independent proof to rescue the account |
| Cannot receive SMS at A but another valid authenticator remains | Appropriate authorization branch exists; not stuck on old number |
| SMS fails or rejected by provider | Records accurate status, uses fallback branch or holds request per policy |
| Successful delivery report arrives | Does not transition request to approved or completed solely from that report |
| Forged callback or wrong provider account | Does not update delivery or number-change lifecycle |
| Duplicate, late, or out-of-order callbacks | Does not multiply effects or reopen closed requests |
| Two workers process the same alert | Does not create independent deliveries outside deduplication policy |
| Timeout after provider may have accepted | Does not infinitely send new messages or auto-refund all quotas |
| Queue delayed past dispatch deadline | Does not continue sending stale messages as though event just occurred |
| Initiation alert pending while request already cancelled | Evaluates message appropriateness, does not assert wrong state |
| Link scanner opens dispute URL | Does not alter state via `GET` alone |
| Dispute token from request X used for request Y | Rejected due to wrong scope or revision |
| Holder of A presents dispute token | Does not receive session, profile, MFA removal, or password reset authority |
| Dispute arrives concurrently with completion | Consistent decision per authoritative state and transaction |
| Old cancel token used after B took effect | Does not automatically restore A as authenticator |
| One old number shared across multiple accounts | Destination-level limits applied; no account list disclosure |
| SMS budget exhausted | Clear reason and alert handling branch; missing alert is not treated as approval |
| Admin or support API performs number change | Still records events and enforces appropriate notification policy |

Before deployment, explicitly document how the old number is selected, scope of transmitted data, alert deadlines, dispute rights, and conditions for using alternative channels. Policy must also explain the relationship between notifications, waiting periods, authorization evidence, and session handling.

Old phone number notifications serve detection and response for a potentially dangerous change. Protective value comes from choosing an appropriate remaining channel, reporting the exact event, and keeping recipient privileges within necessary bounds—while maintaining a safe recovery path when the old number no longer belongs to the account owner.
