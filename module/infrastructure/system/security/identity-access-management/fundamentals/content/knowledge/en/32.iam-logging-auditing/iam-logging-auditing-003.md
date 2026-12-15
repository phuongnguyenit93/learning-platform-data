# MFA event

## 1. What is an MFA event?

An **MFA event** is a record describing an event related to multi-factor authentication: registering an authenticator, creating a challenge, sending a verification request, checking an attempt, denying a push, expiration, recovery, or revoking an authentication method.

In IAM logging and auditing, the goal is not to record the secret the user entered. The goal is to know which step occurred, with which subject and account, what the outcome was, where the evidence came from, and which authentication transaction the event belongs to.

For example, the log line `MFA success` does not indicate whether success occurred when sending the OTP, checking the code, or completing the entire login. Without clear semantics, dashboards might report a successful login when the user has not been granted a session.

Logging needs to cover both successful and failed authentication outcomes to support detection and investigation. OWASP considers these outcomes important application security events. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

This lesson focuses on how to design and use MFA records. The event names and schemas below are self-constructed examples for explanation, not mandatory names for every IdP or MFA product.

## 2. Distinguishing levels of success

An MFA flow has multiple steps, and each step can succeed independently of the others.

| Record or state | What has been confirmed | What cannot be inferred yet |
|---|---|---|
| Challenge created | The server initiated a verification request | The user received or completed the request |
| Provider accepted delivery | The provider accepted the request to send a message or push | The message reached the device or the user read it |
| Notification confirmed delivered | The delivery source reported delivery status per its capability | The user authenticated successfully |
| An attempt verified | The verifier accepted the attempt's evidence per the corresponding mechanism | The entire login transaction completed |
| Challenge completed | The challenge transitioned to a valid terminal state | All login or step-up conditions are satisfied |
| Authentication transaction completed | The system confirmed all required steps for that transaction | The user has permission on all resources |
| Session issued | The application created a session per verified context | All subsequent business requests will be allowed |

A valid OTP may appear in a transaction that is subsequently denied because the account was locked. Conversely, a completed login where an export operation is denied may be a business authorization decision, not an MFA failure.

Event names, outcome fields, and dashboards must preserve these distinctions. Do not use a single `mfaSuccess=true` flag to represent every state from sending a code to accessing a resource.

## 3. Event categories to model

### 3.1. Authenticator lifecycle

Events of interest include starting enrollment, confirming authenticator binding to an account, changing methods, replacing a device, revocation, and recovery.

NIST SP 800-63B describes maintaining records of authenticators bound to an account and the timing of important lifecycle changes. This shows auditing should not focus solely on entering codes during login. [NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

Example event names:

```text
MFA_ENROLLMENT_STARTED
MFA_AUTHENTICATOR_BOUND
MFA_AUTHENTICATOR_REVOKED
MFA_RECOVERY_STARTED
MFA_RECOVERY_COMPLETED
```

Starting enrollment does not mean the authenticator has been successfully bound. Generating backup codes also differs from using a backup code; neither needs to log the code values.

### 3.2. Challenge, delivery, and attempts

An illustrative taxonomy:

| Event type | When logged | Useful data |
|---|---|---|
| `MFA_CHALLENGE_CREATED` | Challenge validly created | Transaction, method, purpose, expiration |
| `MFA_DELIVERY_ACCEPTED` | Provider accepts send request | Challenge reference, provider, non-secret reference ID |
| `MFA_ATTEMPT_RESULT` | Verification attempt yields an outcome | Attempt reference, method, outcome, and reason code |
| `MFA_ATTEMPT_THROTTLED` | An attempt blocked before verification | Throttle scope and necessary internal reason |
| `MFA_CHALLENGE_CLOSED` | Challenge ends | Success, user denied, expired, or canceled |

Entering a wrong code once may only decrement the remaining attempts while the challenge stays active. Therefore, the outcome of an attempt should not automatically be interpreted as the terminal state of the challenge.

Throttling also does not prove the caller entered a wrong code: if the verifier has not checked the code, the event must reflect that the attempt was rate-limited rather than asserting invalid credentials.

### 3.3. Transaction outcome and session issuance

Separate events such as `AUTHENTICATION_TRANSACTION_COMPLETED`, `AUTHENTICATION_TRANSACTION_DENIED`, and `SESSION_CREATED` can be used to describe the outcome of the entire flow.

If MFA serves a sensitive operation within an existing session, the purpose must indicate `STEP_UP` with an appropriate action reference rather than counting it as a new login.

Method identification must also have clear semantics. A generic name `OTP` may be insufficient to distinguish time-based codes, SMS codes, or other methods supported by the system. Furthermore, two steps entering the same type of secret do not automatically prove two independent factors were used.

## 4. Identifiers and context for linking events

An investigation often needs to link events emitted across the application, IdP, MFA service, and session issuance system. Relying solely on email and close timestamps easily mismatches concurrent transactions.

Identifiers should have distinct responsibilities:

| Field | Role |
|---|---|
| `eventId` | Identify an emitted event for tracking and deduplication |
| `authenticationTransactionId` | Link steps of the same login or step-up transaction |
| `challengeRef` | Identify a challenge using an internal reference permitted in audits |
| `attemptRef` | Distinguish attempts within a challenge |
| `requestId` or `traceId` | Trace a technical request or processing chain |
| `authenticatorRef` | Reference an authenticator without logging its secret |
| `sessionRef` | Link a session using an audit-only value not usable directly to authenticate |

An audit reference must not be a bearer credential. If an ID or URL can be used to complete a challenge, download a credential, or resume a session, do not put the raw value in logs just because it is called an "ID".

If session linkage is needed, a surrogate reference or protected derived value per system design can be used. Do not record full session cookies or access tokens in the log.

### Actor and affected account

For a user's verification attempt, the actor and target account may be the same subject within a previously authenticated context. For an administrative MFA reset, the actor is the administrator or executing workload, while the target account is the person whose authenticator is changed.

If acting on behalf of a user, preserve both the real executor and the represented person according to the system's model. Do not log every action as if the target account owner performed it themselves.

Before identity is verified, a presented username is only candidate information. Do not assign an authenticated actor to every request merely because a matching account was found in the directory. A protected presented identifier can be kept separate from the authenticated subject.

### Tenant and data provenance

The tenant must come from the verified context of the flow. A self-declared `tenantId` sent by the client is insufficient to route logs into a store viewable by that tenant's administrator.

For identities federated across multiple sources, sufficient issuer or directory context is needed to avoid merging identical `subjectId` strings from two different systems.

IP and device information must also be logged with provenance and appropriate trust levels. A client-declared header must not be turned into proof that an operation came from a managed device.

## 5. Example of a structured MFA event

The following example describes a TOTP attempt accepted by the verifier during a login transaction. The caller has passed the initial authentication step; this event does not claim the entire transaction is complete.

```json
{
  "schemaVersion": 1,
  "eventId": "event-7204",
  "eventType": "MFA_ATTEMPT_RESULT",
  "occurredAt": "2026-06-01T09:15:20Z",
  "receivedAt": "2026-06-01T09:15:21Z",
  "source": {
    "service": "mfa-verifier",
    "environment": "production"
  },
  "tenantId": "tenant-an-phu",
  "actor": {
    "kind": "USER",
    "subjectId": "user-lan",
    "identityContext": "PRIMARY_AUTHENTICATED"
  },
  "authenticationTransactionId": "auth-tx-508",
  "challengeRef": "audit-challenge-31",
  "attemptRef": "attempt-2",
  "authenticatorRef": "authenticator-19",
  "method": "TOTP",
  "purpose": "LOGIN",
  "outcome": "SUCCESS",
  "reasonCode": "FACTOR_VERIFIED",
  "requestId": "request-816"
}
```

This schema contains no OTP, TOTP secret, enrollment QR code, cookie, or token. The references are illustrative data for auditing, not credentials usable for access.

`PRIMARY_AUTHENTICATED` in the example only describes the context the system confirmed in the previous step. It does not automatically mean all MFA conditions, login policies, or business permissions have been satisfied.

Systems using external IdPs may receive method or authentication level info in protocol responses. Use only information verified according to the trust model of the protocol and issuer; do not take a client-sent `mfa=true` flag as audit evidence.

Comparable fields such as event type, outcome, method, and reason code should be normalized. The provider's event type name can be kept if needed for traceability, without storing the entire raw payload containing sensitive data.

## 6. Secrets and data to exclude from logs

OTPs are authentication secrets. OWASP advises against logging OTP values; a code having a short lifetime does not make it publicly permissible data. [OWASP Multifactor Authentication Cheat Sheet — OTP Handling](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#one-time-password-otp-handling-and-storage).

Data to avoid logging directly includes:

- Passwords, OTPs, backup codes, and recovery codes.
- TOTP generation secrets, enrollment URIs, or QR contents containing secrets.
- Private keys and credentials used to call MFA providers.
- Access tokens, refresh tokens, session cookies, and usable authentication links.
- Unfiltered full authentication requests or responses.
- Raw biometric data or device info unnecessary for audit purposes.

For authenticators performing local biometric checks, the server may only know the outcome or relevant protocol attributes it actually verifies. Do not infer or collect the biometric type the user used if the system lacks evidence and a valid need.

Email addresses, phone numbers, IPs, and device names can aid investigations but also need to be minimized, masked, or read-restricted. Do not put those values into every record if an internal identifier suffices for the purpose.

OWASP also notes restricting direct logging of tokens, passwords, session identifiers, and sensitive data in application logs. [OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

### Log injection and externally supplied data

Device names, user agents, or provider messages may contain unexpected characters. Concatenating them directly into log lines lets input break structure or forge fake records in log reading UIs.

Use structured log serializers, type and length checks, and output-appropriate encoding. An allowlist of permitted fields is safer than dumping an entire object and trying to redact secrets afterward.

Secret masking must cover debug logs, exceptions, tracing, dead-letter queues, and support tools. Turning off the OTP field in the main audit is not fully effective if the request body still appears in traces.

## 7. Challenge state, duplicate events, and chronological order

An illustrative flow might look like:

```text
Initial authentication succeeds
        ↓
MFA_CHALLENGE_CREATED
        ↓
MFA_DELIVERY_ACCEPTED if the method requires sending
        ↓
One or more MFA_ATTEMPT_RESULT
        ↓
MFA_CHALLENGE_CLOSED
        ↓
Evaluate remaining transaction conditions
        ↓
AUTHENTICATION_TRANSACTION_COMPLETED or DENIED
        ↓
SESSION_CREATED if the flow requires issuing a session and is allowed
```

Not every method has a message-sending step, and one transaction can have multiple challenges. The schema needs to represent this relationship instead of assuming every transaction has exactly one MFA line.

### Occurred time differs from received time

`occurredAt` represents when the event occurred according to the source. `receivedAt` represents when the receiving component ingested the event. A newly arrived webhook may describe an event that occurred earlier.

Systems need clear timezone formatting and clock-skew monitoring. Ordering by receive time is insufficient to assert causal order across all services. State versions, source sequence numbers, or causal links per the supported model may be needed.

Do not let a late-arriving "pending" notification revert a completed challenge state back to pending. At the same time, logs should preserve the late arrival without rewriting old history to make it look like it always arrived in order.

### Duplicate events differ from new attempts

Providers or queues may redeliver the same event. Using a stable `eventId` within the source scope helps recognize duplicates from retries, but do not merge all events with the same account and outcome into a single event.

Two mistyped codes are genuinely two distinct attempts. Conversely, three copies of the same notification must not cause dashboards to count three failures or three user push denials.

Deduplication needs to be combined with source authentication and format validation. A self-declared event ID from an untrusted source is not enough to allow overwriting or discarding another valid event.

Authoritative authentication state must be managed at the component enforcing authentication. Asynchronous log stores should not become the sole place counting OTP attempts or deciding whether a challenge has been used, because events can be delayed, duplicated, or missing.

## 8. MFA method changes are privileged events

Binding a new authenticator, disabling MFA, or resetting a method can alter how an account is controlled in subsequent logins. These actions need commensurate observability, not just a "profile updated" line.

An administrative event must show who requested the change, which account was affected, change type, outcome, and workflow basis such as a ticket or approval if any. If admin Huy resets MFA for Lan, distinguish Huy from Lan and from the service account applying the change.

Log only old and new authenticator references and the change type when needed; do not log before or after secrets. If generating recovery codes, the audit can log the generation and quantity per policy without logging the code values.

Notifying the account owner is a separate control from internal auditing. NIST describes independent notifications for certain events such as authenticator binding and account recovery. [NIST — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

A notification delivery record only proves the sending step per the system's actual state. Do not treat provider acceptance of the message as proof that the account owner knows about and agrees with the change.

If policy permits a recovery mechanism or exception that reduces MFA requirements, clearly record the purpose and scope of the exception. Do not lump exception usage with normal MFA completion in reports.

## 9. Detecting anomalies from MFA event chains

A single event is rarely enough to conclude an attack. A user may mistype a code, lose connectivity, or miss a notification. Detection value comes from combining frequency, history, context, and subsequent outcomes.

| Observed pattern | Investigative question | What must not be concluded automatically |
|---|---|---|
| Multiple challenges or pushes in a short time | Is there notification abuse or an application retry bug? | Every dispatch corresponds to a different login |
| User denies multiple pushes then one succeeds | Which transaction, method, and source did the success belong to? | The success is definitely an attacker or definitely legitimate |
| Multiple invalid OTPs for the same account | Guessing, device clock drift, or user error? | Every failure is credential stuffing |
| New authenticator bound followed by privileged activity | Who bound it, via which flow, were required approvals/notifications present? | A new binding by itself proves account takeover |
| MFA recovery followed by login from unusual context | How are the recovery flow and login related? | A valid recovery always makes all subsequent access safe |
| Sharp rise in provider errors | Is a dependency disrupted? | Users are simultaneously mistyping codes |

Alert thresholds should be based on method type, scale, and normal system behavior. Do not merely change the log level of every OTP error to critical alert and expect high-quality investigative signals.

Some data such as detailed reason codes can be used internally but should not be returned in full to unauthenticated clients if doing so leaks account states or control mechanisms.

Alerting and enforcement must also be separated. A SIEM rule firing an alert does not mean the session has been revoked. If the system responds automatically, it must know which component has authority to apply the action, the blast radius, and audit evidence of the response action itself.

## 10. Logging pipeline and audit protection

An illustrative pipeline:

```text
MFA service or IdP
        ↓
Structured event, containing only permitted fields
        ↓
Ingestion with source authentication and secure transport
        ↓
Schema validation, normalization, and deduplication
        ↓
Protected audit store + indexes for investigation
        ↓
Dashboards, detection, and response workflows
```

If receiving webhooks, verify the source per the mechanism supported by the provider and apply appropriate replay protection. Do not trust a self-asserted `outcome=SUCCESS` webhook as proof of user authentication without verifying source and relationship to the active transaction.

Schemas should have versioning and clear evolution rules. If an unrecognized new outcome field value arrives, do not convert it to `FAILURE` or `SUCCESS` just to keep dashboards running. Preserve unrecognized states and detect compatibility errors without distorting security semantics.

### Durable logging and state reconciliation

For sensitive authenticator changes, an audit record or durable outbox can accompany the state-changing transaction. Then the system ships events to centralized storage with retries and backlog monitoring.

A state change succeeding and the process crashing before sending the log can lose evidence if only calling a network logger post-commit. Conversely, an emitted change-request event does not prove the change completed. Model intent and outcome at the right moments.

If the pipeline can deliver events multiple times, consumers must be designed to tolerate duplicates. Do not claim exactly-once processing system-wide solely because one component has a unique key on event ID.

### Read/write permissions and tenant scope

Audit viewing permissions should be granted by role. Support staff may need to see outcomes and reference codes, but do not necessarily need full source data or bulk log exports.

Tenant administrators must only view data within their granted scope. Search, exports, and dashboards must enforce tenant boundaries; a UI filter does not replace server-side authorization.

MFA administrators should not arbitrarily modify or delete audit trails of their own changes. Combine restricted write operations, independent copies, controlled storage, and appropriate tamper-detection mechanisms.

A hash chain supports tamper detection only when the relevant anchors and administrative permissions are properly protected by design. It does not by itself prove the source content is truthful or guarantee an entire history segment cannot be deleted without cross-reference evidence.

### When logging encounters errors

Policies are needed for schema errors, full queues, unavailable storage, and log volume overflow. Do not let logging errors leak credentials in exceptions or switch to dumping requests for debugging.

For privileged changes requiring durable auditing, the design may prevent completing the change when mandatory evidence cannot be recorded. For high-volume authentication traffic, bounded buffers, data-loss monitoring, and appropriate operating modes are needed. Do not blindly apply the same rule to every event and sensitivity level.

If events must be aggregated or capped to protect the system, clearly define which evidence is retained and track how many events were dropped. Accidental sampling can lose the very failure chains or authenticator changes needed for investigation.

## 11. Scenario: valid code but no login session

Lan starts logging into An Phu's application. Initial authentication succeeds and the system creates a TOTP challenge. While Lan enters the code, Lan's account is disabled through an administrative process.

| Logical order | Event | Meaning |
|---|---|---|
| 1 | `MFA_CHALLENGE_CREATED` | Challenge exists in transaction `auth-tx-508` |
| 2 | `MFA_ATTEMPT_RESULT`, outcome `SUCCESS` | Verifier accepts the attempt's evidence |
| 3 | `MFA_CHALLENGE_CLOSED`, reason verified | Challenge completes per authoritative state |
| 4 | `AUTHENTICATION_TRANSACTION_DENIED`, reason account disabled | Transaction could not complete as a login |
| 5 | No corresponding session issuance event; system state confirms no session created | Application did not issue a session for this transaction |

A dashboard counting every `MFA_ATTEMPT_RESULT=SUCCESS` as a login success will report inaccurately. Investigators must trace by transaction ID, check the transaction outcome, and reconcile with session issuance state.

Merely not finding `SESSION_CREATED` in logs also does not prove no session exists: the event may be delayed or lost. In this scenario, conclusions must rely additionally on authoritative state and pipeline completeness.

If the account is re-enabled later, a new transaction must be processed under current policy. Do not use an old verification event as evidence for a different challenge or purpose.

## 12. Metrics and self-check questions

Separate metrics such as challenge count, attempt count, completed challenges, successful authentication transactions, and created sessions. Each metric has a different unit and denominator.

Useful operational metrics also include time from emission to ingestion, duplicate rate, schema-invalid events, backlog, state mismatches, and transactions missing expected event sequences.

When calculating MFA success rates, state clearly whether measuring by attempt, challenge, or transaction. Multiple wrong attempts before a successful challenge do not carry the same meaning as multiple independent failed login transactions.

Scenarios to test include wrong code followed by right code, expired challenge, user-denied push, provider timeout, duplicate or late webhooks, account locked mid-flow, authenticator change by admin account, and disrupted audit pipeline.

Self-check questions:

1. Why does `MFA_DELIVERY_ACCEPTED` not prove the user received the message or authenticated successfully?
2. Why do an attempt, a challenge, and a login transaction need different identifiers?
3. What data must be excluded from audits even when debug logging is only enabled temporarily?
4. Why must three duplicate webhooks not be counted as three user push denials?
5. What additional evidence is needed before concluding no session exists solely because no session issuance event appears in the log store?

An MFA event is valuable when it describes the right step, the right subject, and the right outcome, and correlates with actual authentication state. Semantically accurate, protected, and secret-free auditing aids investigation without turning the logging system into another credential store.
