# Recovery event taxonomy — Classifying account recovery events

## 1. Why does recovery need a dedicated event taxonomy?

An account recovery flow can span multiple components: receiving a request, assessing risk, issuing a one-time token, verifying evidence, replacing a password or authentication factor, and handling existing sessions. If everything is recorded only as "recovery success" or "recovery failed", operators cannot tell which step succeeded, which conditions were satisfied, and what changes were actually committed.

A **recovery event taxonomy** is a shared vocabulary and set of rules for classifying those events. It defines the event name, meaning, emission point, related entities, outcome, and permitted accompanying data.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, the taxonomy must cover the loss of a password, MFA, passkey, or authenticator device. It helps answer questions such as:

- Who initiated or performed the action, and to what extent was that identity authenticated?
- Which request, purpose, and account (if identified) does the action belong to?
- Was it an execution request, a policy decision, or a completed change?
- Was the token accepted, rejected, or unable to be verified due to a system error?
- Has the credential changed? Have sessions been invalidated, or was revocation only requested?
- Are there signs of abuse, manual intervention, or process bypass?

OWASP recommends that application logs capture the time, origin, subject, and action; classification attributes should be consistent. This article proposes a taxonomy for recovery based on those operational needs. The event names and illustrative schemas below are design choices, not a mandatory naming set prescribed by OWASP. [Source: OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## 2. An event records a clearly scoped fact

### Distinguishing events, state, technical logs, and alerts

| Concept | Example | Meaning |
| --- | --- | --- |
| Business event | recovery.token.consumed | The token grant has been used according to the identified transaction |
| Current state | Recovery record is CONSUMED | Current result; does not describe the full history |
| Technical log | Database connection timeout | Information for operational diagnostics |
| Detection signal | Multiple tokens rejected within a time window | Conclusion derived from a set of facts |
| Alert | Operations team notified of suspected account takeover | A notification action based on rules |

They can be linked by identifiers, but should not be treated as the same type of record. A timeout error does not prove the token is invalid. An alert does not prove the user is an attacker. A current state row also does not tell who changed it.

An audit event records the result from an authoritative component at the time it occurred. It supports investigation, but does not by itself prove every user claim is true or every automated decision is accurate.

### Do not infer beyond what was observed

The following pairs must be distinguished:

| What is known | What may not be concluded |
| --- | --- |
| HTTP request was received | The account exists or the sender is the account owner |
| Email provider accepted the message | The user received, read, or controls the mailbox |
| Token matches and is unexpired | All conditions to replace MFA or passkey have been met |
| One piece of evidence was accepted | Identity has been fully verified under the entire policy |
| New credential was registered | The old credential has been revoked |
| Session revocation command was durably recorded | All sessions in external services have lost validity |
| Recovery completed | The user has signed in via the standard mechanism |
| High-risk signal | A definitive conclusion of account takeover |

OWASP emphasizes that an MFA recovery flow must not become a way to bypass MFA; the appropriate method depends on the application context. The taxonomy must therefore clearly record the type of evidence and policy decision, rather than using a single generic "verified" label for all situations. [Source: OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

## 3. Designing independent classification dimensions

Not all information should be crammed into the event name. An illustrative model uses the following dimensions:

| Dimension | Question | Example |
| --- | --- | --- |
| event_type | What happened? | recovery.token.rejected |
| purpose | What is the goal of the request? | PASSWORD_RESET, MFA_REPLACEMENT |
| outcome | What is the result of the described operation? | SUCCEEDED, DENIED, FAILED, OBSERVED |
| reason_code | Why did that result occur? | TOKEN_EXPIRED, POLICY_STEP_UP_REQUIRED |
| actor | Who performed the action? | ANONYMOUS, RECOVERY_PRINCIPAL, OPERATOR, SERVICE |
| subject | Which account is affected by the action? | Pseudonymized internal reference |
| resource | Which specific object is involved? | Recovery request, challenge, token reference |
| decision | What is the policy decision, if any? | ALLOW, STEP_UP, DENY, DEFER |
| severity | At what level does the event need attention? | INFO, WARN, ERROR |
| confidence | Confidence level of a detection conclusion | LOW, MEDIUM, HIGH |

The dimensions have distinct meanings:

- **DENIED** means the operation was rejected according to conditions or policy.
- **FAILED** means the operation could not be executed due to a processing or dependency error.
- **OBSERVED** records an observed input or occurrence, without implying authorization.
- **SUCCEEDED** only asserts that the operation stated in `event_type` succeeded.

For example, `recovery.policy.evaluated` with `outcome = SUCCEEDED` and `decision = DENY` makes sense: the policy engine successfully evaluated the rules and reached a deny decision. Conversely, `recovery.credential.changed` with `outcome = DENIED` is a semantically invalid combination; when denied, no "credential changed" event has occurred.

`severity` is also not identical to `outcome`. A normally expired token may only require `INFO`; a storage service error may be `ERROR`; token reuse on a sensitive account may generate a `WARN` or higher signal depending on policy.

`purpose` should be a bounded enum, for example:

~~~text
PASSWORD_RESET
MFA_REPLACEMENT
PASSKEY_REPLACEMENT
AUTHENTICATOR_DEVICE_REPLACEMENT
~~~

`MFA_REPLACEMENT` does not automatically cover every type of passkey or device. The system must clearly define its categories and record `credential_kind` if needed. Do not infer the recovery type from the URL, screen name, or self-reported device type from the user.

## 4. Event catalog by lifecycle

The naming convention in this article is **recovery.<object>.<event>**, using lowercase letters and dots. Names must not contain emails, account IDs, tenant IDs, provider error codes, or user-specific variants.

### Request intake and policy evaluation

| event_type | Emission point | Key distinguishing data |
| --- | --- | --- |
| recovery.request.received | The service received an input request within the scope to record | attempt_id, requested purpose, input source |
| recovery.request.opened | A recovery workflow was actually created and persisted successfully | recovery_id, policy_version, subject if identified |
| recovery.request.rejected | A decision was made to reject opening the workflow | bounded reason_code, policy_version |
| recovery.policy.evaluated | A policy evaluation completed | decision, policy_version, risk_band, evidence_summary |
| recovery.abuse.blocked | An anti-abuse control blocked a specific action | control_id, control scope, reason_code |

`request.received` uses `outcome = OBSERVED`; `request.opened` uses `SUCCEEDED`; `request.rejected` and `abuse.blocked` use `DENIED`. `policy.evaluated` uses `SUCCEEDED` when the evaluation completed, even if `decision = DENY`.

A blocked input may only have an `attempt_id` without a `recovery_id`. Do not create dummy accounts or usable workflows just to populate all audit fields.

If multiple events reflect different stages of the same input, they share the same `attempt_id`. When counting blocked requests, choose one canonical event type or count distinct `attempt_id`s; do not sum every `DENIED` event as the number of attacks.

### Challenges, tokens, and delivery channels

| event_type | Emission point | Must not be interpreted as |
| --- | --- | --- |
| recovery.challenge.created | Challenge has been persisted according to policy | The user has proven control of the channel |
| recovery.token.issued | New token and required metadata have been committed | The token has reached the user |
| recovery.delivery.requested | Delivery request has been durably persisted | The provider has accepted or delivered it |
| recovery.delivery.accepted | Provider confirmed acceptance of the message | The recipient has read the message |
| recovery.delivery.failed | Responsible component confirmed a delivery error | The token is cryptographically invalid |
| recovery.challenge.verified | A specific challenge was checked and accepted | The entire recovery has been approved |
| recovery.challenge.rejected | Challenge was rejected based on conditions | The sender's identity has been definitively determined |
| recovery.token.rejected | Token was rejected due to a specific condition | The service has changed the credential |
| recovery.token.consumed | Consumption of the token grant committed per contract | Signed in or all sessions revoked |

`token.issued` requires a `token_ref` that cannot be used as a bearer credential. Do not log the token into audit. `challenge_id`, `token_ref`, and `recovery_id` are distinct identifiers; one workflow may have multiple challenges or reissued tokens.

If only an infrastructure error occurred and it could not be determined whether the token is valid, do not emit `token.rejected` with reason `TOKEN_INVALID`. You can use `recovery.operation.failed` with `operation = TOKEN_VALIDATION` and `outcome = FAILED`.

If the provider offers reliable destination delivery confirmation, the system can add `delivery.confirmed` with its own semantics. Do not promote `delivery.accepted` to "the user owns the email".

### Identity evidence, approval, and waiting periods

| event_type | Emission point | Attributes to retain |
| --- | --- | --- |
| recovery.evidence.recorded | A piece of evidence has been received or recorded | evidence_ref, evidence_kind, evidence source |
| recovery.evidence.evaluated | Evidence evaluation completed | decision, evaluator_kind, rule_version |
| recovery.review.requested | Manual review request has been saved | case_ref, review_policy |
| recovery.review.decided | Authorized person made a decision | operator_ref, decision, reason_code, approver_ref if needed |
| recovery.hold.started | Workflow entered a mandatory waiting period | not_before, policy_version |
| recovery.hold.released | Exit condition from the waiting period was confirmed | release_basis, actor, timestamp |

Recorded evidence does not mean the evidence is genuine. Approval by an operator also does not automatically elevate verification to a higher assurance level. Concepts like `assurance_level` must be tied to a defined model, not self-assigned by event name.

If exception workflows are supported, `recovery.exception.authorized` can be added. The event must state the exception policy code, permitted scope, and approver; do not use a free-text "admin override" field to obscure control bypasses.

### Account changes, sessions, and workflow completion

| event_type | Emission point | Scope of assertion |
| --- | --- | --- |
| recovery.credential.changed | Credential change committed | Credential type and change kind |
| recovery.authenticator.enrolled | New factor has been bound successfully | New authenticator exists per contract |
| recovery.authenticator.revoked | Old factor has been deactivated successfully | Scope of revoked factors |
| recovery.session_revocation.requested | Revocation command durably persisted | Revocation job has been requested |
| recovery.session_revocation.completed | Authoritative component confirmed completion of revocation scope | Confirmed scope, mechanism, and result |
| recovery.notification.requested | Security notification placed in durable queue | Notification has been requested |
| recovery.flow.completed | Workflow reached completion definition per policy | Required conditions have been met |
| recovery.flow.closed | Workflow closed due to expiry, revocation, cancellation, or other reason | closure_reason; does not default to success |
| recovery.operation.failed | A specific operation could not be executed | operation, dependency_kind, error_class |

`credential.changed` needs a `change_kind` such as `PASSWORD_REPLACED`, without containing the new password, password hash, or recovery codes. For passkeys, an internal `credential_ref` and the completed operation can be recorded without logging excess authentication data.

`session_revocation.completed` must state the scope and mechanism. For example, incrementing `security_epoch` so sessions are no longer accepted at enforcement points that check the epoch is a different mechanism from deleting all physical sessions. Only record what the system actually guarantees.

`flow.completed` is not an alias for "password just changed". If policy additionally requires session revocation or completing new authenticator enrollment, keep the workflow incomplete until those conditions are met. Optional notifications may continue processing afterward, but this distinction must be explicitly documented in the workflow definition.

## 5. Common envelope for correlating events

Each event type uses a stable envelope. Detailed fields may only appear when permitted by the event type.

| Illustrative field | Role and rules |
| --- | --- |
| event_id | Identifier of the emitted fact; remains unchanged when resending the same event |
| event_type | Name registered in the registry |
| schema_version | Payload structure version |
| taxonomy_version | Semantic contract version of the event types |
| occurred_at | Timestamp determined by the authoritative source when the event occurred |
| recorded_at | Timestamp when the event was durably recorded at the source |
| ingested_at | Timestamp when received by the collection system; added by the ingestion side |
| producer | Emitting service, version, and environment |
| tenant_ref | Server-determined tenant scope, if applicable |
| attempt_id | Links a single interaction or execution attempt |
| recovery_id | Links the entire workflow once a workflow exists |
| causation_id | Event or operation that caused the current event, if identifiable |
| actor | Subject type, reference, and authentication context |
| subject_ref | System-identified affected account, may be absent |
| resource | Object kind along with internal reference |
| purpose | Bound recovery goal or unverified requested value |
| outcome | Result of the specific operation described |
| reason_code | Reason within the allowed catalog for the `event_type` |
| policy_version | Policy used for the related decision |
| record_version | Object version when the event is tied to a state change |
| details | Fields specifically permitted for the `event_type` |

Not every field is required for every event. For `request.received`, the `purpose` requested by the caller should be placed under `requested_purpose` or explicitly source-tagged. Once the workflow is opened, the canonical `purpose` comes from server data; do not overwrite it with a new value from a subsequent request.

`trace_id` for technical tracing can be added, but does not replace `recovery_id` or `event_id`. Externally supplied trace values must be validated; they do not prove actions belong to the same trusted subject.

`occurred_at` and `recorded_at` may differ. Clocks between services can also drift, so do not sort solely by timestamp to infer causal order. `record_version` helps correlate changes on an object; multiple events in the same transaction can share the same version while still having distinct `event_id`s.

If strict ordering within a workflow is required, a sequence issued by an authoritative component or an equivalent mechanism must be defined. Do not treat ingestion order at the collector as business order.

### Actor and subject are two distinct concepts

An unauthenticated person may request recovery for an entered identifier. The actor at that moment is `ANONYMOUS`; the entered account is only a claimed target, not the actor's authenticated identity.

When a valid token permits a narrow action, `RECOVERY_PRINCIPAL` with `authentication_context = RECOVERY_RESTRICTED` can be used. That does not mean the principal has a full sign-in session.

In a manual support flow, distinguish the initiator, the approver, and the executing service if all three play a role. Do not record everything as `actor = SYSTEM` and lose operator accountability.

## 6. Example of a token rejection event

The following data is illustrative. References are generated specifically for audit correlation, not real tokens, session cookies, or real identifying information.

~~~json
{
  "event_id": "evt-8b73",
  "event_type": "recovery.token.rejected",
  "schema_version": 1,
  "taxonomy_version": 1,
  "occurred_at": "2026-11-24T03:12:10.245Z",
  "recorded_at": "2026-11-24T03:12:10.251Z",
  "producer": {
    "service": "account-recovery",
    "version": "release-42",
    "environment": "production"
  },
  "tenant_ref": "tenant-ref-17",
  "attempt_id": "attempt-b93",
  "recovery_id": "recovery-6a2",
  "actor": {
    "kind": "ANONYMOUS",
    "authentication_context": "NONE"
  },
  "subject_ref": "acct-ref-a18",
  "resource": {
    "kind": "RECOVERY_TOKEN",
    "ref": "token-ref-c04"
  },
  "purpose": "PASSWORD_RESET",
  "outcome": "DENIED",
  "reason_code": "TOKEN_ALREADY_USED",
  "policy_version": "password-recovery-v5",
  "record_version": 12,
  "details": {
    "verification_method": "EMAIL_LINK"
  }
}
~~~

`TOKEN_ALREADY_USED` may only be recorded when the server actually identifies the corresponding used token. If the input cannot be mapped to a trusted resource, do not fabricate `recovery_id`, `subject_ref`, or `token_ref`.

Do not extract an account ID directly from an unverified token and treat it as an identified account. Any client-claimed field that needs to be recorded must have a separate source label, length limit, and appropriate access control.

An illustrative set of `reason_code` values:

~~~text
TOKEN_INVALID
TOKEN_EXPIRED
TOKEN_ALREADY_USED
TOKEN_REVOKED
PURPOSE_MISMATCH
SECURITY_EPOCH_MISMATCH
ATTEMPT_LIMIT_REACHED
COOLDOWN_ACTIVE
POLICY_STEP_UP_REQUIRED
DEPENDENCY_UNAVAILABLE
~~~

Not every code is allowed on every event type. `DEPENDENCY_UNAVAILABLE` fits `operation.failed`; `TOKEN_ALREADY_USED` fits `token.rejected`. The registry must constrain combinations rather than accepting an uncontrolled shared "enum bag".

Internal reasons may be more detailed than the message returned to the user. OWASP recommends a consistent response for existing and non-existing accounts during a password reset request. Access-restricted audit logs can support investigations, but public APIs, receipts, or requester dashboards must not leak those differences. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

## 7. Illustrative event sequences

### Password reset via one-time link

~~~text
attempt-1:
  recovery.request.received                 OBSERVED
  recovery.policy.evaluated                 SUCCEEDED / ALLOW
  recovery.request.opened                   SUCCEEDED
  recovery.challenge.created               SUCCEEDED
  recovery.token.issued                     SUCCEEDED
  recovery.delivery.requested               SUCCEEDED

delivery-job-1:
  recovery.delivery.accepted                SUCCEEDED

attempt-2, same recovery_id:
  recovery.challenge.verified               SUCCEEDED
  recovery.policy.evaluated                 SUCCEEDED / ALLOW

account-changing transaction:
  recovery.token.consumed                   SUCCEEDED
  recovery.credential.changed               SUCCEEDED
  recovery.session_revocation.requested     SUCCEEDED

session-worker:
  recovery.session_revocation.completed     SUCCEEDED

workflow:
  recovery.flow.completed                   SUCCEEDED
  recovery.notification.requested           SUCCEEDED
~~~

This is a design where policy requires confirmation of session control before closing the workflow. Another system might commit epoch invalidation directly inside the credential-changing transaction and record that mechanism directly.

`token.consumed` and `credential.changed` in the example originate from the same transaction. The collector may receive them out of display order, so do not interpret them as two independent transactions.

`challenge.verified` prior to the transaction does not authorize skipping re-validation of the one-time grant in the completion transaction. If the grant is revoked or the epoch changes in between, the credential change must be rejected and emit an event matching the actual outcome.

A subsequent attempt to reuse the token produces `token.rejected / TOKEN_ALREADY_USED`. It does not emit another `credential.changed` or `flow.completed`.

### MFA recovery with manual review

Another flow may pass through `evidence.recorded`, `evidence.evaluated`, `review.requested`, `review.decided`, `hold.started`, and `hold.released` before allowing enrollment of a new factor.

Operator approval is a separate event. Enrolling the new authenticator and revoking the old authenticator are also two separate events, emitted only when each respective operation completes.

If the authenticator provider returns a timeout and it is unknown whether enrollment succeeded, record `operation.failed` with an undetermined operation outcome. Reconcile using `operation_ref` before retrying; do not infer "not enrolled" solely from the timeout and do not speculatively emit `enrolled`.

For passkeys, it is also necessary to distinguish starting the registration ceremony, verifying the registration result, and successfully persisting the new credential. The recovery taxonomy does not replace passkey protocol verification.

## 8. When may a success event be emitted?

An event name is an assertion. The emission point must align with the commit boundary or confirmation from the authoritative component.

Pseudocode for a password replacement operation might look like:

~~~text
begin transaction
    lock account and recovery grant
    validate purpose, proof, expiry, limits and current security epoch
    consume grant once
    replace password credential
    apply required local session invalidation policy
    append outbox events with stable event_id:
        recovery.token.consumed
        recovery.credential.changed
        appropriate session-control events
commit

relay committed outbox records to audit collection
~~~

Simply calling a logger before commit can produce a success event for a transaction that ultimately rolls back. Simply sending an event after commit over an unreliable network call can lose the trail if the process crashes in between.

The outbox in the example keeps the business change and the event emission intent in the same transaction. The relay may deliver multiple times, so consumers must deduplicate by `event_id`. Resending the same event must not generate a new `event_id` or change `occurred_at`.

A new business attempt is a new event with an appropriate `attempt_id` and `event_id`. Do not drop it just because `recovery_id` matches the previous attempt. Conversely, an HTTP retry returning the result of the same idempotent operation must not be counted as a new credential change.

Audit events do not themselves become a source of authorization. Handlers must decide based on authoritative business state; do not permit recovery merely because a `challenge.verified` event was read from the log store.

If the central audit store is temporarily unavailable, policy must define a durable buffering mechanism and backlog limits. For sensitive actions, it may require failing the commit if the local audit outbox cannot be written; there is no need to couple the business transaction directly to the availability of a remote collector. Do not change `FAILED` to `SUCCEEDED` to hide audit errors.

## 9. Which data must not enter the taxonomy payload?

A good taxonomy must specify permitted data, rather than merely providing an arbitrary `details` field.

In this article's design, normal audit payloads exclude the following categories:

| Data category | Replacement for correlation |
| --- | --- |
| Raw recovery token, OTP, backup code | Independent `token_ref` or `challenge_id` |
| Reset URL containing bearer token, request body containing secrets | Normalized endpoint name or operation type |
| Password, password hash, MFA seed, private key | `credential_kind` and `change_kind` |
| Session cookie, access token, refresh token | Separate audit reference if needed |
| Full identity dossier or document images | `evidence_ref` in a separate access-controlled store |
| Full email or phone number | `channel_kind` and minimum necessary reference |
| Free-text from users or providers | Standardized `reason_code` and `error_ref` to a protected diagnostic channel |

OWASP identifies items such as access tokens, passwords, keys, and sensitive personal data as information that generally should be excluded or sanitized before logging. The specific restrictions in the table are proposed rules for the recovery audit in this article. [Source: OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Do not replace a raw OTP with an OTP hash and assume it is no longer sensitive: a small code space can allow offline guessing. Also do not use the digest used for token verification as the default audit identifier; a separate `token_ref` avoids exposing additional verifier-related material.

If requests sharing an identifier need to be linked before an account exists, a keyed pseudonymization mechanism bound to the tenant and purpose scope can be used. Retention of linkage and key rotation must be managed; this is not absolute anonymization. Unkeyed hashes of email addresses are easily guessed against lists.

IP addresses, device details, and account references can still be sensitive or linkable data. Collect only what is necessary for the defined investigative purpose, and restrict read access and retention duration.

All fields from untrusted sources require length limits, enum validation, and structured encoding. Avoid string concatenation for logs where newlines or delimiters could turn input into a forged audit record.

## 10. The registry is the contract for each event type

An illustrative registry entry might describe:

~~~yaml
eventType: recovery.token.rejected
taxonomyVersion: 1
description: Token rejected after checking applicability conditions.
allowedOutcomes:
  - DENIED
requiredFields:
  - event_id
  - occurred_at
  - recorded_at
  - producer
  - attempt_id
  - actor
  - outcome
  - reason_code
allowedReasonCodes:
  - TOKEN_INVALID
  - TOKEN_EXPIRED
  - TOKEN_ALREADY_USED
  - TOKEN_REVOKED
  - PURPOSE_MISMATCH
  - SECURITY_EPOCH_MISMATCH
  - ATTEMPT_LIMIT_REACHED
  - COOLDOWN_ACTIVE
optionalFields:
  - tenant_ref
  - recovery_id
  - subject_ref
  - resource
  - purpose
  - policy_version
  - record_version
allowedDetailFields:
  - verification_method
dataClassification: SECURITY_RESTRICTED
~~~

In a complete registry, `actor`, `producer`, and nested objects also have their own schemas and field rules. Do not merely validate a few top-level fields and allow `details` to hold arbitrary data.

Each event type needs an owner for its semantics and emission point. The credential service is authoritative for asserting a credential changed; the email delivery service has no authority to assert identity proofing completed.

If the same fact is observed by both the API and a worker, choose the canonical emission point for the primary record. The other component can emit a different event with a clear role or only a technical log; do not create two records both meaning "credential changed once".

An input or event that fails schema validation must be handled per error policy. Do not dump the entire sensitive payload into a dead-letter log for debugging convenience. Minimal metadata and an `error_ref` can be kept in a controlled channel.

## 11. Versioning and extending the taxonomy

Event names need to keep stable meanings over time.

Adding an optional field can be compatible with older consumers if the contract allows ignoring unknown fields. Changing `delivery.accepted` from meaning "provider accepted message" to "recipient read message" is a semantic change and requires a new event type or an explicitly managed new contract version.

A consumer encountering an unsupported `event_type` or `taxonomy_version` must not automatically map it to a familiar success event. It can retain the uninterpreted record and report a compatibility error without leaking the payload.

`reason_code` must also be managed. Do not use exception message strings as reason codes because they are unstable, easily proliferate in cardinality, and may contain sensitive data.

Adding a new recovery type typically extends `purpose` and permitted details. Only create a new `event_type` when there is a distinct business fact, such as authorizing an exception or confirming revocation of a factor kind with distinct semantics. Do not create four copies of every event just because there are four entry channels.

## 12. Using the taxonomy for investigation and abuse detection

Some conceptual queries:

| Objective | Facts to correlate | What to avoid |
| --- | --- | --- |
| Detect grant reuse | `token.rejected` with `TOKEN_ALREADY_USED` by `token_ref` | Counting relay redeliveries as multiple attempts |
| Detect token guessing | Multiple `attempt_id`s receiving `token.rejected` within a window | Labeling all infrastructure errors as invalid tokens |
| Detect help desk abuse | `review.decided` or `exception.authorized` by `operator_ref` | Treating the service executor as the approver |
| Find sessions still valid after recovery | `credential.changed`, revocation request, and scope confirmation | Treating `requested` as `completed` |
| Investigate outages | `operation.failed` by `dependency_kind` and service version | Concluding it is an account takeover |
| Track abandoned workflows | `request.opened` missing completion events after a reasonable period | Treating missing logs as definitive proof of non-completion |

Detection signals should carry `rule_id`, `rule_version`, time window, count, and `confidence`. A name like "suspected token reuse" reflects certainty better than directly assigning `account_takeover_confirmed` from a single rejection.

The absence of an event may be due to collection delay, version mismatch, or data loss. Investigations need to cross-check business state and pipeline health before drawing conclusions.

Do not arbitrarily sample credential changes, grant consumptions, manual approvals, or critical revocations. For high-volume abusive inputs, dedicated aggregation can be designed to protect resources, provided it explicitly records the window, count, scope, and that details were omitted. An aggregated record must not masquerade as a single attempt.

A taxonomy is useful when the event name tells the reader **what happened**, the envelope tells **who and which object were involved**, and `outcome` plus `reason_code` explain **the result within the exact scope of the operation**. Assertions about recovery grants, credential state, and sessions must always rest on facts confirmed by an authoritative component.