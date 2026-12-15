# Recovery outcome recording

## 1. What does recording a recovery outcome mean?

Recording an account recovery outcome means persisting events and decisions sufficient to explain how far a request progressed, why it stopped there, and which security effects actually occurred.

In flows for recovering passwords, MFA, passkeys, or authenticator devices, a log line like `recovery success` is rarely enough. It does not tell whether:

- The user only verified one channel or met all recovery conditions.
- The token was consumed or merely validated.
- The credential changed successfully or was only scheduled to change.
- Old sessions were revoked per policy or the session service merely received the request.
- A support action was a proposal, approval, or execution.
- The outcome is a committed state or merely what the application intended to do.

The goal of audit is to create a history that can be explained, reconciled, and investigated. Audit neither replaces authoritative business state nor turns an under-evidenced decision into a correct one.

Running example: a user loses the phone holding their MFA, passes supplemental verification, re-enrolls an authentication factor, and triggers policy-mandated session revocation. The system must clearly distinguish each outcome, especially when inter-service calls time out.

## 2. Distinguishing request, attempt, and operation

A simple model has three levels:

| Level | Meaning | Example |
| --- | --- | --- |
| Recovery request | The entire recovery case or workflow | MFA recovery after losing a phone |
| Attempt | One interaction within a step | Entering a verification code a second time |
| Impacting operation | A specific change or job | Changing a credential, revoking sessions, sending a notification |

A single request can contain multiple attempts and multiple operations. One failed attempt does not automatically fail the entire request.

Separate identifiers should be used:

```text
recovery_id   = request identifier
attempt_id    = attempt identifier
operation_id  = business operation identifier
event_id      = audit event identifier
```

A retried operation should remain bound to the same operation ID per idempotency design. Events describing different stages of it still have different event IDs.

Conversely, redelivering the exact same event due to queue retries must keep the same event ID. If each relay attempt generates a new ID, the receiving system struggles to distinguish duplicates from a new business event.

## 3. Separating workflow state from event outcome

State tells where the request currently stands. Outcome tells how a step or operation just turned out.

Example of conceptual states:

```text
PENDING_VERIFICATION
    → PENDING_APPROVAL
    → APPLYING_SECURITY_CHANGES
    → COMPLETED

Other terminal branches:
REJECTED, EXPIRED, CANCELLED
```

Specific state names are system-defined; what matters is that each state has clear entry conditions.

An event can carry an outcome:

| Outcome | Interpretation |
| --- | --- |
| SUCCEEDED | The described effect or step met its success conditions |
| FAILED | Confirmed that the step or operation did not succeed |
| DENIED | Rejected by policy |
| PENDING | Recorded, but conditions are not yet sufficient to conclude |
| UNKNOWN | Not yet determined whether the effect occurred |

Do not use `FAILED` merely because a client timed out. The server or target service may have committed even though the response never reached the client.

For example, `IDENTITY_EVIDENCE_ACCEPTED / SUCCEEDED` only states that evidence was accepted at that step. It does not mean `RECOVERY_COMPLETED`.

Similarly, `SESSION_REVOCATION_REQUESTED / SUCCEEDED` may only confirm a revocation request was saved. If the product requires guaranteeing sessions are no longer accepted before reopening the account, a corresponding enforcement confirmation condition is needed.

## 4. Precisely defining when recovery succeeds

Before recording a completion event, the success contract for that recovery type must be defined.

For MFA recovery, the contract might require:

1. Evidence and verification level satisfy applicable policy.
2. Mandatory approvals and waiting periods have been satisfied.
3. The recovery grant or one-time challenge has been properly consumed.
4. The new authentication factor has been established per workflow.
5. The old factor has been handled per security decision.
6. Sessions within revocation scope have reached the specified invalidation condition.
7. Temporary recovery grants have expired by design.

Not every system chooses the same contract. Some systems allow partial completion and keep the account in a restricted state while other effects continue processing. In that case, state names and audit records must accurately describe what remains.

Do not treat "API returned HTTP 200" as the universal definition of success. An API may return success because it accepted asynchronous work while the work has not yet finished.

Also do not treat successful email dispatch as proof that the account owner has regained control.

## 5. Who acted, and which account was affected?

Audit needs to distinguish actor and subject:

- **Actor** is the party performing the action: requester, support staff, service, or automated job.
- **Subject** is the account affected by recovery.
- **Approver** is the approving party if the workflow includes an approval step.
- **Executor** is the service executing the change if different from the decision maker.

Someone entering a victim's email must not be recorded as the verified victim.

An unverified actor can be represented as:

```text
actor_type = UNAUTHENTICATED_CLAIMANT
authenticated_principal_id = null
subject_binding = RESOLVED_INTERNALLY
```

If the account has not been reliably identified, leave subject empty or use an appropriate controlled reference. Do not infer subject from an unverified client-submitted recovery ID.

For support actions, record the proposer and approver separately. The executing service must not obscure who authorized the action.

Tenant, subject, and recovery purpose must be determined from trusted context and canonical data. They are not fields that a client can freely choose to alter audit meaning.

## 6. Sufficient event schema

The following schema is an illustrative model, not a mandatory standard:

```text
RecoveryAuditEvent
  schema_version
  event_id
  event_type
  occurred_at
  recorded_at
  source_service
  source_instance_ref
  tenant_id
  recovery_id
  attempt_id
  operation_id
  subject_ref
  actor
  stage
  outcome
  reason_code
  state_before
  state_after
  aggregate_version
  policy_version
  evidence_refs
  causal_event_id
  correlation_id
```

Key field groups:

| Group | Question answered |
| --- | --- |
| Event identity and source | Which event, generated by which component? |
| Recovery scope | Which request, tenant, account, and operation? |
| Actor and roles | Who initiated, approved, or executed? |
| Outcome and reason | What was confirmed, and why that outcome? |
| State and version | Which change was committed? |
| Policy and evidence references | Which policy version and dossier was the decision based on? |
| Time and causality | When did the event happen, and which event does it relate to? |

`occurred_at` and `recorded_at` may differ when transport is delayed. Client-sent timestamps should only be secondary metadata if needed; never treat them as the authoritative time of a business change.

`evidence_refs` points to evidence protected in a separate store. Do not embed document images, verification transcripts, or copies of secrets inside the event.

`policy_version` helps explain the policy at decision time. If a risk-scoring component is involved, store the decision reference or version needed per access controls, rather than copying all sensitive features everywhere.

## 7. Example of recording a confirmed outcome

Suppose the system only emits `RECOVERY_COMPLETED` after the new credential commits and mandatory session effects meet policy conditions.

```json
{
  "schema_version": 1,
  "event_id": "evt_8fd2c1",
  "event_type": "RECOVERY_COMPLETED",
  "occurred_at": "2026-11-24T03:10:24Z",
  "recorded_at": "2026-11-24T03:10:25Z",
  "source_service": "account-recovery",
  "tenant_id": "tenant_17",
  "recovery_id": "rec_6c9ab2",
  "operation_id": "op_5e10d8",
  "subject_ref": "subject_42",
  "actor": {
    "type": "RECOVERY_SESSION",
    "principal_ref": "recovery_session_31"
  },
  "stage": "FINALIZATION",
  "outcome": "SUCCEEDED",
  "reason_code": "REQUIRED_EFFECTS_CONFIRMED",
  "state_before": "APPLYING_SECURITY_CHANGES",
  "state_after": "COMPLETED",
  "aggregate_version": 18,
  "policy_version": "mfa-recovery-policy-v7",
  "evidence_refs": [
    "proofing_decision_25",
    "credential_change_73",
    "session_revocation_91"
  ],
  "causal_event_id": "evt_7aa9e0",
  "correlation_id": "corr_83ca19"
}
```

IDs in the example are dummy data containing no tokens. A recovery session's `principal_ref` is also not a reusable cookie or bearer credential.

The event proves the system recorded the conditions in its completion contract. It does not by itself prove every prior identity assessment was accurate; investigations may still need to inspect related evidence and decisions.

If only acceptance of a session revocation request has been confirmed—insufficient for the enforcement condition in the contract above—the appropriate event must be an intermediate event.

## 8. Recording aligned with commit boundaries

A design flaw is logging "success" before the transaction:

```text
Log RECOVERY_COMPLETED
→ update credential
→ transaction rolls back
```

Audit now asserts something that never happened.

The reverse direction is also problematic:

```text
Commit recovery outcome
→ process stops
→ event not yet sent to audit store
```

A durable audit record or outbox within the same transaction domain as the state change can be used:

```text
transaction:
    validateExpectedStateAndVersion()
    applyAllowedTransition()
    persistAuditEvent()
    persistOutboxReference()

commit
```

`persistAuditEvent` writes the event matching the actual state transition; the outbox references that event for transport to the central audit store. The outbox itself can serve as the initial durable event record if the design guarantees the required content and storage permissions.

This provides a guarantee within one transaction domain. It does not magically turn changes across credential, session, and email services into a single atomic transaction.

### When audit is temporarily unavailable

Distinguish between the central audit store being disrupted and having no space left to persist a durable trail at the source.

- If the event is durably persisted at the source, it can be forwarded later according to policy and capacity limits.
- If mandatory audit trail persistence fails before a sensitive change, hold or reject the state transition per defined policy.
- If the effect already occurred in another service, an audit write failure must not rewrite history as "did not happen". Reconcile and record the fact upon recovery.
- Do not continue granting broader recovery privileges just to bypass a logging outage.

User-facing messages can maintain an appropriate level of detail; infrastructure causes are logged in a controlled internal channel.

## 9. Unknown outcomes in multi-service systems

Suppose the recovery service calls to replace a credential and times out:

```text
Recovery Service → Credential Service
                ← response lost
```

There are at least two possibilities:

1. Credential Service has not applied the change.
2. Credential Service applied the change, but the response was lost.

At the moment of timeout, the safe conclusion is that the effect is unknown—do not arbitrarily pick failure.

An illustrative event sequence:

```text
CREDENTIAL_CHANGE_REQUESTED
CREDENTIAL_CHANGE_RESULT_UNKNOWN
CREDENTIAL_CHANGE_CONFIRMED
SESSION_REVOCATION_REQUESTED
SESSION_REVOCATION_CONFIRMED
RECOVERY_COMPLETED
```

Use the operation ID to query or retry idempotently. Once authoritative state is reconciled, record a new confirmation event and link it to the original operation.

Do not delete the `RESULT_UNKNOWN` event because it still explains what happened operationally.

If a compensating action must be taken, separately record the compensating action and its outcome. A committed credential change that is subsequently handled is not equivalent to the original transaction never having occurred.

When events span multiple services, it must be clear which source has authority to confirm each effect. An orchestrator worker cannot assert that the session service executed revocation merely because it pushed a message onto a queue.

## 10. Properly recording rejections, expirations, and cancellations

### 10.1. Verification failures

Record the step or attempt level, cause category, and impact on request state. Do not store wrong answers or OTP codes entered by the user.

Example:

```text
event_type = VERIFICATION_ATTEMPT_REJECTED
stage = CHANNEL_VERIFICATION
outcome = DENIED
reason_code = CHALLENGE_NOT_ACCEPTED
request_state_after = PENDING_VERIFICATION
```

More detailed reason codes can be kept in an appropriate internal domain. Do not expose this content in a public API for unauthorized viewers.

### 10.2. Policy rejections

Distinguish automated decisions from manual decisions. Record the policy reference, approver if any, and post-decision state.

Do not store free-form notes containing document details or sensitive speculation in the `reason_code` field. Use classification codes and references to protected dossiers.

### 10.3. Expiration

Separate the policy expiration timestamp from the timestamp when a background job detects and records the expiration event. If recorded late, do not backdate timestamps to pretend the job ran on time.

Whether a challenge has expired is determined by expiry checks at the verification point, independent of when audit receives the event.

### 10.4. Request cancellation

Clearly record who cancelled and whether it has taken effect. "Cancellation request received" differs from "all in-flight operations have stopped".

If an external operation committed before cancellation, history must preserve that effect. Do not record a generic cancellation outcome that misleads readers into thinking no credential ever changed.

## 11. Deduplication and correct history ordering

Audit stores often receive duplicate or out-of-order events. Design so history remains readable.

- Use stable event IDs and idempotent ingestion mechanisms.
- Define the uniqueness scope of event IDs; if only unique per source, include the source identifier.
- Use aggregate versions when ordering state transitions belonging to the same request.
- Preserve causal links between orchestration events and effect confirmations.
- Monitor version gaps or expected events that have not arrived.
- Do not infer final state solely from the event with the highest timestamp.

Versions across two different services do not share a global meaning. Do not compare `version=20` of the session service with `version=18` of the recovery service to conclude global order.

If the same event ID arrives with different content, detect the conflict and investigate. Do not silently overwrite so the later arrival alters history.

History displayed to support can be a human-readable projection. That projection should distinguish actual events, derived data, and states awaiting reconciliation.

## 12. Minimizing sensitive data in outcome records

Recovery audits often touch high-value data. Overly verbose logs can become a more convenient target for stealing secrets than the authentication system itself.

Do not log:

- New or old passwords.
- Recovery tokens, cookies, authorization headers, or URLs containing secrets.
- OTPs, recovery codes, and MFA secrets.
- Private keys, seed data, or passkey key material.
- Document images or full identity verification contents.
- Verbatim request and response payloads if they contain the fields above.

Record internal references instead of sensitive contents whenever possible. References still require access controls because they can link to real accounts.

Hashing emails or phone numbers does not automatically make data anonymous. The value space may be guessable; an adversary with data and the hash method can attempt correlation. If controlled linkability is required, consider internal identifiers or keyed mechanisms per threat model, alongside access and lifecycle policies.

User-supplied content must be properly encoded or escaped at display time, length-limited, and prevented from injecting control strings into log structures. Prefer typed fields and explicit value catalogs.

## 13. Trusted sources and protecting history

Events about credential changes must come from sources authorized to confirm those changes. Do not accept `outcome=SUCCEEDED` submitted by a client as business truth.

Role-based access separation is required:

| Role | Appropriate permissions |
| --- | --- |
| Event-producing service | Emit events within its assigned domain |
| Relay | Read queue and forward, without altering decisions |
| Support | Read necessary portions of history per authorization |
| Security investigation | Controlled expanded access with audit trail |
| Storage operations | Manage infrastructure with restrictions on reading and modifying data |

The recovery service account should not have the ability to arbitrarily delete all audit records after creating events.

Tamper-evident storage, hash chains, signatures, or independent checkpoints can be added to detect tampering. These mechanisms require key models, trust anchors, and practical operations.

A hash chain stored entirely in the same store that an adversary can rewrite does not by itself prove history has not been altered. A valid signature also only indicates the holder of the key signed the content, not that the identity decision inside the content was accurate.

Correcting erroneous data should create a correction event with appropriate references and permissions. Retaining history does not mean keeping all personal data indefinitely; corresponding retention, deletion, and copy-handling policies are required.

## 14. Reading an outcome sequence for investigation

A timeline might unfold as follows:

| Causal order | Event | Meaning |
| --- | --- | --- |
| 1 | RECOVERY_REQUEST_CREATED | A request was created |
| 2 | VERIFICATION_ATTEMPT_REJECTED | One attempt failed; request remains open |
| 3 | IDENTITY_EVIDENCE_ACCEPTED | Evidence step met conditions |
| 4 | RECOVERY_APPROVED | Policy permitted the specified changes |
| 5 | CREDENTIAL_CHANGE_RESULT_UNKNOWN | Outcome unknown due to lost response |
| 6 | CREDENTIAL_CHANGE_CONFIRMED | Reconciliation confirmed credential changed |
| 7 | SESSION_REVOCATION_CONFIRMED | Mandatory revocation condition met |
| 8 | RECOVERY_COMPLETED | Request completion contract satisfied |

When reading this sequence, an investigator should be able to answer:

- Who requested and what verification level did the actor have at each point?
- Which policy and evidence was the approval decision based on?
- Which changes actually occurred?
- Why were there waiting gaps between steps?
- Are any sessions or temporary recovery grants still valid?
- Are there any missing, duplicate, or conflicting events?

Do not ignore a failed attempt just because the request later succeeded. It could be a normal typo or an important signal when correlated with other activity.

## 15. Recording mistakes that lead to wrong conclusions

**Logging success before commit.** History may assert a change that was rolled back.

**Equating timeout with failure.** Retries may execute a second effect when the first had already completed.

**Equating channel verification with full identity proofing.** Receiving a code does not automatically grant authority to bypass MFA or replace a passkey.

**Recording the account owner as actor as soon as they enter a username.** History attributes an unverified person's actions to the victim.

**Using "session revoked" when only a revocation request was sent.** Readers may assume sessions have already lost validity.

**Relying solely on application logs without durable state-bound trails.** Process crashes can leave changes behind without expected evidence.

**Overwriting unknown-outcome events.** Information needed to explain retries, reconciliation, and outage duration is lost.

**Putting secrets into audit for easy support lookup.** Audit becomes a source of leaked recovery grants and authentication secrets.

A useful outcome record must state accurately what was confirmed, keep the scope of the result clear, correlate actors and evidence, and protect the secrets of the recovery flow itself.