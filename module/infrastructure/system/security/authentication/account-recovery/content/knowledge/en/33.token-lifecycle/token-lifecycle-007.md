# Token lifecycle audit

A recovery token can be issued properly yet still become a weakness if the system cannot answer: which case the token served, who authorized issuance, when permission was consumed, why it was revoked, and what happened afterward. When a user reports "I did not request account recovery," a single successful HTTP log line is not enough to reconstruct the sequence of events.

**Token lifecycle audit** is the creation, protection, and reconciliation of evidence regarding a token's lifecycle. In account recovery, that evidence must link authorization decisions to changes in passwords, MFA, passkeys, or authenticator devices, without creating another place where secrets are stored.

This lesson presents an illustrative design. The event names, schemas, states, queries, and operational policies below are proposals to explain design concepts; they are not a universal event taxonomy or compliance standard for every system.

## 1. What questions must the audit answer?

A token lifecycle investigation usually starts from a recovery case or an account change, rather than starting from the token's secret.

| Question | Evidence needed in the design |
| --- | --- |
| Why was the token issued? | Recovery case, purpose, decision, and policy version |
| Which subject is the permission bound to? | Tenant, account reference, and token record |
| Who or which service acted? | Verified actor identity, executing service, request origin |
| How was the token delivered? | Authorized channel reference, delivery attempts, and outcomes |
| Was the token replaced? | Relationship between old record, new record, and replacement reason |
| Was the permission used? | Committed state transition and associated business operation |
| Did anyone try using it after revocation or expiration? | Rejection events, check context, and observation timestamp |
| What access remained after recovery? | Session enforcement outcomes and related authenticator changes |
| Was evidence missing or tampered with? | Collection health, lag, gaps, and integrity controls |

Auditing does not replace authorization checks. The recovery completion API must still read authoritative state and verify the secret, purpose, expiration, and policy at the decision point.

**Failing to find an event in a log search system does not prove a token was never used.** The event may not have been delivered yet, may have failed indexing, or may fall outside the queried time range.

## 2. Distinguishing state, evidence, and metrics

In the illustrative design, three layers have distinct responsibilities:

| Layer | Contents | What is it used for? |
| --- | --- | --- |
| Token state store | Secret verifier, expiration, state, version | Deciding whether the token may execute the current action |
| Audit trail | Structured events about decisions and outcomes | Reconstructing history and explaining changes |
| Metrics | Counts, rates, aggregated latencies | Detecting trends and operating the system |

Do not copy the secret verifier into the audit trail just to "have complete data." Analysts need to know which record was checked and what the outcome was; they do not need the ability to test or use the secret.

Similarly, an increasing `recovery_token_consumed_total` metric does not prove a specific case completed. Metrics also must not use emails, tokens, or case IDs as unbounded-cardinality labels.

If an architecture uses event sourcing, the event store may serve as the primary state source. In that case, explicitly define the authoritative event stream and how state is materialized; never implicitly assign that role to log copies in a SIEM.

## 3. Defining lifecycle milestones to record

OWASP recommends that password reset tokens be generated with a secure random generator, stored securely, single-use, and given an appropriate expiration. These are the properties the audit trail must help explain, though an isolated "issued" event alone does not prove those properties were enforced. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

An illustrative event catalog:

| Event | When is it created? | What must not be inferred from it |
| --- | --- | --- |
| `recovery.request_observed` | Service receives a recovery request | Account exists or requester has been verified |
| `recovery.token_issued` | Token record and issuance decision are durably saved | User has received or read the token |
| `recovery.token_delivery_attempted` | Delivery component makes a send attempt | Provider accepted the send successfully |
| `recovery.token_delivery_accepted` | Provider confirms accepting the send attempt | Token reached the right person or was opened by them |
| `recovery.token_check_rejected` | A verification check is rejected | Token definitely exists or was already consumed |
| `recovery.token_consumed` | Token permission consumed via authoritative state change | All downstream recovery steps are complete |
| `recovery.token_revoked` | Revocation decision has taken effect | All sessions or other token types are blocked |
| `recovery.token_expiry_observed` | Service observed the token is past expiration | Token only just expired at the time the event was written |
| `recovery.token_record_purged` | Record data deleted per retention policy | All traces across all systems have been deleted |

Delivery outcomes like bounces or delivery receipts, if available, are separate events following provider semantics. An email opened by link-scanning software is not proof that the user read or approved recovery.

### Terminal states and usage conditions

A simple model can use `ACTIVE`, `CONSUMED`, and `REVOKED`, while computing expiration from `expiresAt`:

```text
Eligible for usage evaluation =
    state == ACTIVE
    and trustedNow < expiresAt
    and matching tenant, case, purpose
    and valid secret
    and policy conditions satisfied
```

A row still showing `state=ACTIVE` after `expiresAt` has no usage permission. Never wait for a job to mark the row `EXPIRED` before blocking the token.

If the system stores `EXPIRED` as an explicit state, the audit must distinguish when permission expired from when the job updated the record. Both representations require consistent semantics.

## 4. Designing correlation identifiers without secrets

A request is a single interaction. A case can span multiple requests, multiple deliveries, and multiple tokens.

In this example:

- `requestRef`: links activities belonging to the same request.
- `caseRef`: links activities belonging to the same recovery case.
- `tokenRecordRef`: internal identifier of a token record, generated independently of the secret.
- `deliveryAttemptRef`: distinguishes delivery attempts.
- `operationRef`: links a business operation and its durable outcome.
- `eventId`: identifier of an event, preserved across replays.
- `causationRef`: points to the operation or event that directly led to the current event.

Do not use raw tokens, partial tokens, or hashes of short codes as correlation keys. An unkeyed hash of a short OTP can still be brute-forced across the entire value space.

A random reference is not an access grant. History-reading APIs must still enforce permissions by tenant, account, case, and role; knowing `caseRef` must not allow viewing identity verification evidence.

### Redelivery and new issuance

If resending the same token is permitted by policy, keep `tokenRecordRef` and create a new `deliveryAttemptRef`. If generating a new secret, create a new token record and record the replacement relationship when one actually exists.

Example:

```text
case rc_A
  token tr_1: ISSUED -> delivery d_1 -> delivery d_2 -> REVOKED
  token tr_2: ISSUED, replaces=tr_1 -> delivery d_3 -> CONSUMED
```

Record `replaces=tr_1` only when the design actually replaces that token. If policy permits two concurrent tokens, accurately record two active permissions instead of fabricating a replacement link for display convenience.

## 5. A structured audit record

OWASP recommends that logs capture when, where, who, and what happened, while avoiding directly logging access tokens, passwords, session identifiers, and cryptographic secrets. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

A token consumption event in the illustrative design:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_example_019",
  "eventType": "recovery.token_consumed",
  "eventClass": "STATE_TRANSITION",
  "occurredAt": "2026-11-23T04:10:30.120Z",
  "recordedAt": "2026-11-23T04:10:31.400Z",
  "producer": "account-recovery-service",
  "producerVersion": "release_example",
  "tenantRef": "tenant_example",
  "accountRef": "acct_example",
  "caseRef": "rc_example",
  "tokenRecordRef": "tr_example",
  "requestRef": "req_example",
  "operationRef": "op_example",
  "actor": {
    "kind": "RECOVERY_CLAIMANT",
    "verifiedContextRef": "ctx_example",
    "assuranceBasis": "POLICY_EVIDENCE_ACCEPTED"
  },
  "executor": "service_account_recovery",
  "purpose": "PASSWORD_RESET",
  "policyVersion": "recovery_policy_example",
  "transition": {
    "from": "ACTIVE",
    "to": "CONSUMED",
    "version": 4
  },
  "outcome": "COMMITTED",
  "reasonCode": "PASSWORD_CHANGE_COMMITTED"
}
```

All values above are dummy data. `verifiedContextRef` points to an access-controlled context; it contains no ID images, verification answers, or secrets.

Distinguish **the identity claimant**, **the party holding appropriate evidence**, and **the executing service**. A request submitting Mai's email must not record `actor=Mai` as if Mai had been authenticated.

`PASSWORD_RESET` also does not mean that party is eligible to remove MFA or register a new passkey. Audits must preserve the exact scope of evidence and actual permissions granted.

### Which fields should be written only when truly known?

For a token that fails to map to a valid record, there may be no `accountRef`, `caseRef`, or `tokenRecordRef`. Never infer an account from a client-supplied string and log it as a verified conclusion.

`reasonCode` should come from a finite server-selected set of codes. Never copy raw exceptions, header values, or request bodies into this field.

## 6. Binding events to commit outcomes

This is the easiest way to corrupt history:

```text
Log "token_consumed"
    -> update password
    -> transaction rolls back
```

The trail then claims a change that never took effect.

The reverse is also problematic:

```text
Commit password and token state
    -> call logging system
    -> lose connection before event is persisted
```

The change is real, but the evidence is lost.

### One approach: transactional outbox

In the example, the business change, token consumption, and outbox record sit within the same local transaction:

```mermaid
sequenceDiagram
    participant R as Recovery API
    participant D as Authoritative Database
    participant O as Outbox Relay
    participant A as Audit Store
    R->>D: Begin transaction
    R->>D: Verify and lock related state
    R->>D: Change password and consume token
    R->>D: Write outbox event in same transaction
    R->>D: Commit
    D-->>R: Commit confirmed
    O->>D: Read committed event
    O->>A: Send stable eventId
    A-->>O: Confirm durable persistence
    O->>D: Mark as dispatched
```

Events observing rejected requests can take a separate write path. They must not be labeled `STATE_TRANSITION/COMMITTED` when no state transition occurred.

The outbox in the example contains only safe audit data. If a token delivery job needs to pass a secret to a provider, the delivery payload must be protected separately with its own retention period; never stuff secrets into the audit outbox.

### Preventing double consumption of the same permission

The pseudo-SQL below illustrates only the state-update constraint, not the full verification logic:

```sql
UPDATE recovery_token
SET state = 'CONSUMED',
    consumed_at = :trusted_now,
    version = version + 1
WHERE token_record_ref = :token_record_ref
  AND tenant_ref = :tenant_ref
  AND case_ref = :case_ref
  AND purpose = :expected_purpose
  AND state = 'ACTIVE'
  AND expires_at > :trusted_now
  AND version = :expected_version;
```

The secret must be verified beforehand using an appropriate mechanism. Business conditions that can change concurrently must also be protected within the transaction or an equivalent mechanism.

Only when exactly one row is updated and the entire transaction commits does the consumption event carry `COMMITTED` semantics. If changing the password fails, the token update and outbox entry must roll back with it in this model.

If a token is consumed in exchange for a narrow recovery grant, the event must accurately describe `TOKEN_EXCHANGED_FOR_GRANT`. Changing the password afterward is a separate operation and separate piece of evidence.

## 7. Tolerating duplicate delivery, distinguishing order and time

The outbox relay may send an event successfully and crash before recording acknowledgment. Upon restart, the same event is sent again.

In this design:

1. `eventId` is generated and persisted with the outbox record, never regenerated per retry.
2. The audit store enforces a unique constraint on `eventId`.
3. If the same ID arrives with different content, the system flags an anomaly rather than silently overwriting.
4. Downstream tasks must also guard against duplicate processing per their contracts.

Duplicate delivery does not mean the token was used twice. Conversely, two events with different IDs both asserting a consumption must be reconciled against the operation and version.

### Never order all history solely by timestamp

In the illustrative schema:

| Field | Meaning |
| --- | --- |
| `occurredAt` | Time the producer recorded the event per server clock |
| `recordedAt` | Time the audit store received and persisted the event |
| `expiresAt` | Permission deadline stored when issuing the token |
| `effectiveAt` if any | Effective time per semantics of a specific decision |
| `transition.version` | State transition sequence of the same record |

Server clocks must be managed; timestamps are not absolute proof of commit order across multiple machines. Browser-supplied time is merely declarative data unless backed by a trusted basis.

Version reconciles **state transitions of the same token**, not a continuous counter of all requests. Between two versions there may be multiple submissions, failed checks, or queries that did not change state.

A token that expired at 04:20 but was observed by a job at 04:27 must be explained using both timestamps. Never record false history implying permission remained valid during the seven minutes waiting for the job.

## 8. State audit does not mean full recovery audit is complete

An event sequence might look like:

```text
token_consumed: COMMITTED
password_changed: COMMITTED
session_invalidation_requested: QUEUED
notification_requested: QUEUED
```

This sequence does not prove old sessions have been blocked or the user has been notified.

NIST SP 800-63B-4 requires notifying the subscriber or designated party when account recovery occurs, within the applicable scope of the guidance. System designs must therefore distinguish a request to send a notification from the recorded delivery outcome, avoiding using one generic event to represent all stages. [NIST SP 800-63B-4, Account Recovery Notification](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

For sessions, a `session_invalidation_effective` event should mean only that the defined enforcement condition has been reached. If using session epochs, know whether access checkpoints actually enforce the new epoch; auditing does not turn an enqueued message into an access-blocking guarantee.

Similarly, revoking a token due to suspected secret compromise does not automatically revoke passkeys, refresh tokens, or other recovery codes. Evidence must specify exact scope and targets.

### Support or administrative actions

If support staff revoke a token or authorize starting a recovery step, link:

- Staff identity and executing service.
- Ticket or approval decision with separate access controls.
- Permission scope, coded reason, and policy version.
- Actual outcome of the change.

An existing ticket does not mean the request was approved. Never let an actor self-declare `approved=true` in a request and treat it as evidence.

## 9. Controlling what data enters the audit trail

In this model, producers construct events from an allowlist of fields. Sensitive data is stripped before the event leaves the processing component, rather than relying on filters at the search store.

Exclude from audits:

- Tokens, OTPs, recovery codes, or links containing secrets.
- Cookies, Authorization headers, recovery grants, or passwords.
- Secret verifiers taken from the token store.
- Document contents, face photos, or verification answers.
- Full request/response bodies saved "just in case."

Encrypting the entire log store does not make copying secrets into logs a data-minimizing design. Users with log-read permissions can still view the contents after decryption.

### Indirect data must also be evaluated

Email addresses, phone numbers, IP addresses, and User-Agents can aid investigations while also increasing personal linkability. In this example, prefer internal references to separately governed data; retain extra signals only with a clear purpose and appropriate access controls.

Do not treat pseudonymization as absolute anonymity. `accountRef` can still link back to an individual through other systems.

Client-controlled fields must have length limits and proper serialization. A string containing newlines must not forge additional events or break structure. Audit viewer UIs must also encode content upon rendering.

Secret filtering must cover reverse proxies, tracing, APM, exception reporters, and provider error payloads. Keeping the core service from logging tokens is insufficient if URLs containing tokens are copied into access logs.

## 10. Protecting the pipeline and evidence retention

Three roles can be organized in the illustrative design:

| Role | Appropriate permissions |
| --- | --- |
| Producer | Emit events of authorized types and tenants; cannot read arbitrary history |
| Authorized investigator | Read case scope; cannot modify or issue tokens |
| Retention administrator | Execute retention under controlled mechanisms; cannot unilaterally approve business changes |

OWASP notes that logs must be protected against unauthorized access, modification, and deletion, with the ability to detect tampering. [OWASP Logging Cheat Sheet, Protection](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#protection)

In the example, applications lack permission to modify or delete received audit records. Historical adjustments are expressed through supplemental referencing events rather than silently editing old rows.

If using signatures, hash chains, or immutable storage, state clearly what they protect. A signature shows data was signed by a key; it does not prove the producer was uncompromised or that all events were collected. Hash chains also have limits if an attacker can alter both the data and the anchor point.

### Retention separated from token TTL

A token losing validity does not mean investigative trails should be deleted immediately. Conversely, investigative needs do not justify keeping all data forever.

NIST SP 800-63B-4 provides guidance on records retention policies and privacy/security risk assessments when retaining data beyond mandatory requirements. There is no universal retention period derivable from token TTL. [NIST SP 800-63B-4, Records Retention Policy](https://pages.nist.gov/800-63-4/sp800-63b.html#records-retention-policy)

In the design, separately specify retention periods for token records, dispatched outbox entries, detailed audits, identity-linking data, and backups. Investigative legal holds must have defined scope and accountable owners.

## 11. When the audit pipeline fails

A system should not count only recovery errors while ignoring that the audit trail itself is losing data.

Suggested operational signals:

| Signal | Issue to investigate |
| --- | --- |
| Age of oldest undispatched outbox event | Audit store or relay may be disrupted |
| Rate of schema-rejected events | Producer and consumer contracts may have drifted |
| Duplicate event ID with different payload | Producer bug or sign of tampering |
| Missing state transition version within an adequate latency window | Possible lost or out-of-order evidence |
| Committed operations without reconciled events | Gap between primary store and audit |
| Policy changes without an associated decision | Possible bypass of control paths |
| Excessive attempts on a terminal token | Replay, buggy client, or probing activity |

Signals are investigative leads, not definitive proof of attack. For instance, delayed events may explain a temporary gap.

### Degradation policies must be defined in advance

In the outbox approach, a temporary outage of the central audit store does not necessarily block every request if evidence remains durably persisted locally within storage budgets.

If mandatory evidence for a sensitive change cannot be persisted, the design may reject that change before commit. This must be an explicit risk decision, not a logger arbitrarily throwing an exception.

Never turn a committed operation into "not executed" merely because the event has not yet appeared in a search index. When commit status is unclear, verify against the authoritative source before describing the outcome.

For junk request traffic, cap logging costs and clearly document what is aggregated or sampled. Never silently sample authoritative state-transition events while continuing to claim complete auditing.

## 12. Reconstructing a case from a safe trail

Suppose Lan reports her password changed even though she never requested it. An authorized investigator starts from the account, scoped by tenant and time window, then navigates to the relevant recovery case.

An illustrative timeline:

| Time | Evidence |
| --- | --- |
| 04:00 | Policy P authorizes issuing token `tr_A` for case `rc_L` |
| 04:01 | Provider accepts delivery attempt `d_1` |
| 04:03 | A check is rejected with no state change |
| 04:05 | `tr_A` is revoked due to replacement decision |
| 04:05 | `tr_B` is issued, linked to `tr_A` |
| 04:07 | Operation `op_L` commits password change and consumes `tr_B` |
| 04:07 | Relay resends event for `op_L`; audit store recognizes duplicate ID |
| 04:08 | Session enforcement outcome recorded per system mechanism |
| 04:09 | A new request using `tr_A` is rejected because it was revoked |

From this table, one can determine which token caused the change, which requests were failed attempts, and which event was a duplicate delivery. One cannot yet conclude Lan was the actor merely because the token went to one of her contact addresses.

Further investigation examines the recovery basis, origin of the replacement decision, contact channel changes, and related access logs. That evidence is read under separate permissions, without asking Lan to send the token she holds.

An illustrative query on an audit projection:

```sql
SELECT event_id, event_type, occurred_at, recorded_at,
       token_record_ref, operation_ref,
       transition_version, outcome
FROM recovery_audit_projection
WHERE tenant_ref = :authorized_tenant
  AND case_ref = :authorized_case
  AND occurred_at >= :from_time
  AND occurred_at < :to_time
ORDER BY occurred_at, recorded_at, event_id;
```

This ordering aids reading history; it does not prove absolute causal order. When conflicts arise, reconcile versions of the same token, causation links, operation outcomes, and collection lag.

Absence of a consumption event in this query means only that no event was seen in the projection and read window. Conclusions about state must be verified against the authoritative source.

## 13. Invariants to preserve in audit design

The following invariants help evaluate a specific design analytically:

1. Every event asserting a committed state transition originates from a corresponding authoritative change.
2. A single-use token never produces two successful new actions from the same consumed permission.
3. A token delivery event must never imply the user proved their identity.
4. Audit data contains no secrets sufficient to reuse or test recovery permissions.
5. Redelivered events keep the same identifier; new operations receive separate identifiers and authorizations.
6. Time-based expiration does not depend on whether a job has written an event.
7. Token revocation and session enforcement require evidence matching their exact scopes.
8. Gaps, lag, and data limitations are stated explicitly when drawing conclusions.

An audit trail is useful when it explains a security decision using evidence with clear provenance, semantics, and scope. Logging more lines does not by itself create a trustworthy history; what matters is that those lines accurately describe granted permissions, effective changes, and what the system does not yet know.