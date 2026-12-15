# Token activation event

## 1. What does a token activation event represent?

In an account recovery flow, a **token activation event** is an event recording that a token or recovery permission has transitioned into a state where it can be used under server policy. This is the moment an authorization takes effect, so its conditions, scope, and lifetime must be clearly defined.

For example, a token with purpose `RESET_PASSWORD` for account A is activated at 10:00. From that moment, the token holder can request a password reset operation within the granted scope, provided the token has not expired and usage conditions still hold. This event does not by itself prove that the user has changed their password, recovered MFA, or signed in.

In this lesson, `RecoveryTokenActivated` and the states below represent **an illustrative design model**. Event names, schemas, and whether a pending-activation state is needed depend on the system; there is no requirement that every service use these exact names.

Foundational practices still apply: tokens must be generated from a cryptographic random source, be sufficiently unguessable, stored securely, single-use, and have an appropriate lifetime. OWASP also recommends avoiding account changes before receiving a valid token. See [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

## 2. Distinguishing lifecycle milestones

| Milestone | Meaning | What cannot yet be concluded |
| --- | --- | --- |
| Requested | The system received a request to start recovery | The requester is the account owner |
| Issued | The token has been created and bound to a specific request | The token is always immediately valid |
| Delivered | The delivery channel reported accepting or transmitting the message | The account owner received and read the message |
| Activated | The token's permission begins taking effect per policy | The recovery operation has succeeded |
| Presented | A party sent the token to the server | The token is valid or permitted to be used |
| Consumed | The single-use permission was successfully used | The same token can be reused |
| Revoked | The server revoked the permission before natural expiration | An old event can restore that permission |
| Expired | The usage lifetime has ended | A cleanup job must run before the token becomes invalid |

Two common ways to organize this:

**Activate immediately upon issuance.** The server creates the token record in the `ACTIVE` state within the issuance transaction. If events are needed, `Issued` and `Activated` can be recorded in the same transaction. This fits many password reset links, since proving possession of the token happens when the link is used.

**Activate after an additional condition.** The token is created in the `PENDING` state, then transitions to `ACTIVE` only when the system confirms the defined condition—such as completing a separate verification step or a waiting period in a sensitive recovery workflow elapsing. The condition must have server-side evidence and still hold at activation time.

Do not add a `PENDING` state merely to make the flow look more secure. If anyone who knows the token can also activate and use it immediately, that extra step creates no additional identity assurance.

## 3. Conditions permitting activation

An activation decision needs to answer the following questions:

1. Which account, tenant, recovery request, and purpose does the token belong to?
2. Is the recovery request still open, or has it been completed, cancelled, or superseded?
3. Has the required evidence been verified by an authoritative component?
4. Is the evidence bound to this exact request and sufficiently fresh?
5. Is the token still within its activation window and before usage expiration?
6. Have account status, risk posture, or authentication methods changed in a way that invalidates the earlier decision?
7. Is the principal invoking the activation command authorized to perform this state transition?

Do not accept fields like `identityVerified=true`, `riskApproved=true`, or `purpose=RESET_MFA` from the browser and treat them as security decisions. The client may provide inputs; the server must independently verify evidence and retrieve the permission scope from managed records.

It is also necessary to separate **permission to activate** from **permission to use**. The recovery service may be allowed to activate after a valid decision; the user using the token must still prove possession of the token and meet the conditions of the target operation.

### Scope by recovery type

| Token purpose | Permission that may be granted | What to avoid |
| --- | --- | --- |
| Password reset | Allow setting a new password for the bound account | Implicitly disabling MFA or granting a full login session |
| MFA recovery | Allow an approved factor-replacement step | Using a password reset token to remove all factors |
| Replacement passkey registration | Allow starting registration in a verified context | Assuming the token contains or recovers an old passkey's private key |
| Authenticator device recovery | Allow a replacement device setup step per policy | Automatically trusting the device permanently just because of a recovery link |

An activated token is not permission to recover the entire account. Every sensitive operation must check the exact `purpose`, target, and boundaries of the granted permission.

## 4. State model and invariants

The following model applies when there is a deferred activation step:

```text
PENDING -- valid condition --> ACTIVE -- successful use --> CONSUMED
   |                              |
   +---- revoke --> REVOKED <-----+
   |                              |
   +---- expire --> EXPIRED <-----+
```

There are no transitions from `CONSUMED`, `REVOKED`, or `EXPIRED` back to `ACTIVE`. When a user needs to retry after a terminal state, the system evaluates a new request per policy instead of reviving the old token.

Key invariants of the model:

- Activation is valid only from `PENDING`; in immediate-activation flows, the record starts in `ACTIVE`.
- Expiration is checked when receiving the activation command and at usage time.
- Activation must not alter the bound account, purpose, or recovery request.
- Redelivering an event or retrying the same command does not extend the token's lifetime.
- A revoked or consumed token must not be accepted even if a cache or read replica still reflects an older state.
- Each state transition has a monotonically increasing version to detect concurrent updates.

Usability conditions can be expressed as:

```text
usable =
    token_secret_matches
    AND state == ACTIVE
    AND not_before <= authoritative_now
    AND authoritative_now < expires_at
    AND recovery_request_is_current
    AND account_and_purpose_match
    AND required_policy_conditions_still_hold
```

A background job may mark overdue rows as `EXPIRED` for operational convenience. However, the security path must still check `expires_at`; do not rely on when the job runs.

## 5. Designing activation timing and usage lifetime

With deferred activation, distinguish:

- `issued_at`: when the token was created.
- `activation_deadline`: deadline by which activation is allowed.
- `activated_at`: when the activation transaction was recorded.
- `not_before`: earliest time usage is allowed, if policy requires one.
- `expires_at`: deadline for usage.
- `absolute_deadline`: absolute upper bound of the entire recovery permission, if any.

An illustrative policy:

```text
expires_at = min(
    activated_at + allowed_active_lifetime,
    absolute_deadline
)
```

This is a design choice, not a default lifetime for every system. If the lifetime is calculated from issuance, late activation leaves only the remaining time. If the lifetime is calculated from activation, the waiting period must be bounded so a token does not stay in `PENDING` indefinitely.

Example:

```text
10:00  issue PENDING token
10:05  activation deadline
10:03  condition confirmed, token moves to ACTIVE
10:08  usage expires per example policy
10:09  Activated event redelivered due to retry
```

The event arriving at 10:09 still describes what happened at 10:03. It does not open a new usage window.

The server uses a unified time source for security decisions, preferably the same source within a transaction. Never use time from a phone, browser, or the moment a consumer receives a message as the actual activation timestamp.

## 6. Recording activation transactionally

The decision point of activation is **a successful state-transition transaction**, rather than a message being published to a broker.

An illustrative processing flow:

```text
activate(recoveryRequestId, tokenRecordId, commandId):
    BEGIN TRANSACTION

    lock related recovery_request
    lock related token_record
    obtain authoritative_now from chosen time source

    authenticate caller principal and request/token/account bindings
    read commandId result if this is an already-processed retry

    if token is no longer PENDING:
        return previous result only for the exact completed command
        do not create a new activation

    verify request is still open
    verify evidence, policy version, and risk conditions
    verify activation_deadline and expires_at
    verify recovery version has not been superseded

    transition token to ACTIVE
    record activated_at and increment state_version
    record commandId result
    write RecoveryTokenActivated to outbox in the same database

    COMMIT
```

This is pseudocode illustrating transaction boundaries. In implementation, choose locking or conditional updates suited to the database, and define lock ordering to minimize deadlocks.

If evidence is stored in another service, a boolean read earlier does not guarantee it is still valid. A decision object with an explicit identifier, expiration, scope, and version can be used; the activation service checks these attributes according to the designed protocol. Never hold a database transaction open waiting on unbounded chains of network calls.

### Two concurrent activation commands

Suppose commands A and B both read `PENDING`. With proper locking or compare-and-set, only one command commits a valid state transition. The other reads the new outcome and handles it per retry or conflict rules.

Do not implement this as two independent steps:

```text
if token.state == PENDING:
    token.state = ACTIVE
    publish_event()
```

If checking, writing state, and recording the event are not coordinated, two processes can produce two activation outcomes or save state while losing the event.

### Policy keeping only one active permission

If the system allows at most one active permission for a given account and purpose group, the decision must be serialized at that scope—for example, locking the active request record or using an appropriate data constraint. Locking individual tokens alone does not prevent two different tokens from being activated concurrently.

Receiving a public forgot-password request should also not automatically invalidate all of a user's valid permissions or sessions. An attacker could repeat requests to cause disruption. Explicitly decide when a new request actually supersedes an old permission, combined with rate limiting and policy-required evidence.

## 7. What should the event contain?

Events support auditing, notifications, and updating auxiliary views. An illustrative schema:

```json
{
  "eventId": "evt_demo_0081",
  "eventType": "RecoveryTokenActivated",
  "schemaVersion": 1,
  "tokenRecordId": "rt_demo_0042",
  "recoveryRequestId": "rr_demo_0018",
  "accountRef": "acct_internal_027",
  "purpose": "RESET_PASSWORD",
  "activatedAt": "2026-01-01T03:03:00Z",
  "expiresAt": "2026-01-01T03:08:00Z",
  "stateVersion": 2,
  "policyDecisionRef": "pd_demo_0015",
  "correlationId": "corr_demo_0036"
}
```

The IDs in the example are dummy data. `tokenRecordId` is only a record identifier, not a secret capable of changing a password. `accountRef` can still be personally linkable data; restrict read access, usage purpose, and retention period.

Do not place raw tokens, OTP codes, cookies, recovery URLs containing secrets, or full identity verification details into events. OWASP instructs excluding or properly handling sensitive data such as access tokens, passwords, and session identifiers when logging. See [OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Only events from a valid source should be processed by consumers. Topic publish permissions, service authentication, broker access control, and schema validation are part of the trust boundary. A matching `eventType` field in JSON does not prove the event was emitted by the recovery service.

The `RecoveryTokenActivated` event announces a committed state transition. It differs from an `ActivateRecoveryToken` command, which may be rejected. Never let a consumer receive a notification and then write `ACTIVE` into the authoritative state store.

## 8. Outbox, retries, and out-of-order events

A **transactional outbox** is one option for persisting state changes and the intent to emit an event in the same database transaction. A separate process reads the outbox and dispatches events after commit.

A flow may encounter:

```text
database commit ACTIVE + outbox succeeds
publisher sends event successfully
publisher loses connection before recording delivery
publisher resends the same eventId
```

Consumers must tolerate duplicate delivery. For instance, a notification service persists the processed `eventId` atomically along with its internal side effects. If the side effect calls an external provider, an appropriate external idempotency or reconciliation mechanism is needed; merely adding a `processed_events` table does not guarantee an external email is sent exactly once.

Another scenario:

```text
version 2: token ACTIVE
version 3: token REVOKED
consumer receives version 3 before version 2
```

Auxiliary views must not let version 2 overwrite version 3. Version checks, per-aggregate serialization, or re-reading authoritative state when needed can be used. The specific approach depends on the message distribution model.

However, keeping a projection ordered does not eliminate all lag. A projection that has not yet received the revocation event may still show `ACTIVE`. The token usage path must read state with sufficient strength or have revocation synchronization meeting the system's security requirements.

An outbox coordinates the database with event emission. It does not solve cross-service transactions by itself, does not guarantee exactly-once broker delivery, and does not replace authorization decisions.

## 9. Do not treat opening an email as proof of activation

Recovery links may be accessed by anti-phishing scanners, link previewers, or prefetch mechanisms. Therefore, a GET request to a link is not sufficient to conclude that the account owner actively initiated recovery.

Landing page design can:

1. Receive the link over HTTPS and render an appropriate interface.
2. Minimize token exposure via access logs, referrers, analytics, and third-party resources.
3. Require an explicit user action before changing sensitive state.
4. Submit the state-changing action via POST with appropriate request protections.
5. Have the server verify the token and policy conditions before executing.

POST helps express state-changing intent in the application protocol; the POST method itself does not prove identity and does not replace CSRF checks, Origin validation, or session binding where applicable.

If the system exchanges a URL token for a limited recovery session, clearly define whether the exchange consumes the original token. The replacement session needs commensurate protection, a narrow lifetime, and a tight scope; never use the exchange to silently grant a full login session.

In an activate-on-issuance model, opening the link is merely a presentation of the token. There is no need to emit another `Activated` event every time the page reloads.

## 10. Activation does not complete recovery

Once a token is effective, the endpoint performing the target action must still check the single-use permission at the time data is modified.

When the password and token reside in the same database, this can be structured as:

```text
BEGIN TRANSACTION
    lock token and account in defined order
    verify token is ACTIVE, unexpired, matches purpose and current request
    verify token secret presented by the user
    update new password hashed using the system's mechanism
    transition token to CONSUMED
    invalidate related recovery permissions per policy
    record session-handling intent and required notifications
COMMIT
```

If updating the password fails, the transaction rolls back to avoid both losing the token and failing to change the password. If two requests use the token concurrently, serialization must ensure only one succeeds.

When data spans multiple services, design dedicated coordination and failure-recovery mechanisms. Emitting a `Consumed` event onto a broker does not turn multiple distributed changes into an atomic transaction.

Session handling also needs an explicit policy. If session revocation is required, session-using endpoints must enforce that mechanism, such as checking a sufficiently fresh session version or session state. A revocation message still sitting in a queue does not prove all sessions have been invalidated.

For lost MFA, passkeys, or authenticator devices, an activated token only unlocks the approved step. Registering replacement factors, handling compromised factors, and issuing the final session must still follow the policy for that recovery type.

## 11. Scenarios requiring explicit outcome design

| Scenario | Desired outcome in the model |
| --- | --- |
| Activation condition not yet met | Keep `PENDING` or reject per policy; do not grant usage permission |
| Token expired before command processing | Do not activate, even if the command was sent before expiration |
| Retry of an already-succeeded activation command | Return corresponding result; do not extend lifetime or create a new grant |
| Token revoked before activation message reaches consumer | Do not revive token |
| Account completes a different recovery request | Reject old permission if policy marked it superseded |
| Email scanner fetches link | Do not auto-change password or consume final recovery permission |
| Broker temporarily down after commit | Outbox retains pending dispatch; authoritative state remains consistent |
| Forged event matching schema | Reject unauthorized source; schema does not replace authentication |
| Cache still shows `ACTIVE` after revocation | Do not rely solely on stale cache to accept token |
| Password reset token sent to MFA replacement API | Reject due to wrong purpose |
| User clicks resend repeatedly | Limit abuse; do not create infinite extension chains or lock out the user |

These outcomes should be defined prior to implementation so the UI, recovery service, data store, and consumers share the same contract.

## 12. Operational trails and design decisions

Activation audits must contain enough information for traceability: which request, which token record, which purpose, which policy decision, at what timestamp, at what state version, and whether the outcome was accepted or rejected. Recorded data must align with access permissions and contain no recovery secrets.

Useful signals include:

- Repeated rejected activation attempts on the same request.
- Sharp rise in pending tokens that are never activated.
- Outbox backlog causing delayed notifications.
- Activation commands arriving after revocation or completion.
- Large gap between event occurrence time and consumer processing time.
- Consecutive recovery requests targeting the same account or contact channel.

Each signal must be interpreted in context. An unactivated token may reflect a user abandoning the flow; a duplicate event delivery may be a normal retry. Do not automatically treat every anomaly as proof of account takeover.

When deciding whether a token activation event is needed, clearly define: **which permission begins taking effect, which conditions authorize it, which transaction records the fact, and which components may consume the event**. For a simple flow, immediate activation upon issuance may suffice. For a multi-step flow, a pending state and activation event help express the authorization boundary, provided the constraints are enforced on the server.