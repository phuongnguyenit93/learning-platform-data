# Verification passed event

## 1. What does this event assert?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a person may need to recover an account due to a lost password, MFA, passkey, or authentication device. A recovery flow typically involves multiple steps: receiving the request, checking evidence, assessing risk, determining granted authority, changing credentials, and handling related sessions.

`VerificationPassed` is an event announcing that **a specific verification step succeeded under the conditions defined at the time of checking**. For example: an unused recovery code was checked and consumed; the requester proved access to a registered mailbox; or a registered authenticator completed an appropriate authentication ceremony.

The event does not by itself assert that the entire recovery process is complete. Nor does it implicitly permit logging in, changing a password, removing MFA, or changing an email address.

A clear business statement might be:

> Verification `verification-615` of transaction `recovery-917` proved control of the designated email channel, under checking policy `channel-check-v4`, at 03:00 UTC.

This statement differs from “this person is the account owner and is authorized to do anything”. A compromised mailbox can also receive a valid code; therefore, the check result must be placed within recovery policy and the action's risk context.

After this lesson, learners should be able to design a clearly scoped event contract, emit events reliably, consume events safely under duplicate or out-of-order delivery, and separate verification results from authority to make account changes.

## 2. Distinguishing events, commands, and recovery authority

These three concepts may coexist in an event-driven system, but they carry different authorities.

| Concept | Example | Meaning |
| --- | --- | --- |
| Command | `VerifyRecoveryCode` | Asks an authoritative component to check a code; outcome may succeed or fail |
| Event | `VerificationPassed` | A verification check was executed successfully and recorded |
| Recovery authority | Limited authority to `RESET_PASSWORD` | Permits a specific action if usage conditions are still satisfied |
| Completion event | `CredentialChanged` or `RecoveryCompleted` per system model | A change or set of completion steps actually met its corresponding conditions |

An event name should describe a fact that has occurred. Do not emit `VerificationPassed` when merely accepting a request or while a verification task is still pending.

A consumer receiving the event can update progress, trigger risk assessment, or create follow-up requests. It should not interpret the event as a command to change credentials if authoritative conditions are missing.

In particular, `eventId` and `verificationId` are identifiers, not capability-bearing secrets. Knowing either identifier must not be enough to call an account reset endpoint.

## 3. Who is allowed to emit the event?

The component that validates evidence and owns verification outcomes is the appropriate place to emit the event. It can be a standalone Verification service or a component inside the Recovery service. Deployment boundaries matter less than clearly defining the authority to conclude.

For instance, if the Verification service owns challenges and checks OTPs, it must record the success outcome after checking the right account, transaction, challenge type, and relevant conditions. An API gateway that merely forwards requests should not emit the event based on a `verified=true` field from the browser.

| Component | Permitted to do | Limitations |
| --- | --- | --- |
| Client | Submit evidence and receive request status | Cannot emit authoritative verification conclusions |
| Verification service | Check evidence, consume challenge when appropriate, store result, and emit event | Does not expand a check result to all recovery actions |
| Recovery service | Attach result to transaction, check remaining requirements, decide next step | Does not bypass current policy because an event is named “passed” |
| Risk service | Use verification result as an assessment input | Does not treat receiving the event as grounds to alter credentials directly |
| Credential service | Execute changes under valid authority and checked state | Does not accept a public event as a password reset token |
| Audit consumer | Record trails according to access permissions | Does not copy secret codes or entire sensitive records into logs |

Producer identity must be protected via infrastructure authentication and authorization or appropriate message verification mechanisms. A JSON field saying `source: verification-service` does not by itself prove the real sender.

## 4. Conditions for emitting `VerificationPassed`

The producer must verify the relevant business conditions before concluding. The set of conditions depends on the evidence type, but generally includes:

- Evidence belongs to the right account, tenant, and recovery transaction.
- The challenge or verification request belongs to the active verification round.
- Evidence matches the bound purpose and action.
- Check timing satisfies validity requirements.
- Attempt limits and revocation state still allow checking.
- Secret or assertion is checked using a procedure appropriate for the evidence type.
- Single-use enforcement is applied when the evidence type requires it.

A code sent to a new email address just entered by the requester only proves control of the new email. It does not by itself prove ownership of the existing account. If the system needs to associate an email with an account, that link must be established by an authoritative process.

Similarly, successfully verifying an OTP code does not mean OTP is a phishing-resistant factor, nor does it prove all existing factors are safe. The event must describe the actual result type and scope, avoiding overly broad labels such as `FULLY_TRUSTED_USER`.

## 5. Designing the event contract

A contract can be divided into message identification and business fact payload. The following example is an illustrative self-defined schema, not a mandatory broker standard.

```json
{
  "eventId": "event-7a21",
  "eventType": "VerificationPassed",
  "schemaVersion": 1,
  "source": "verification-service",
  "occurredAt": "2026-11-24T03:00:00Z",
  "correlationId": "recovery-917",
  "causationId": "verify-request-221",
  "data": {
    "tenantId": "tenant-learning-a",
    "accountId": "account-482",
    "recoveryAttemptId": "recovery-917",
    "verificationId": "verification-615",
    "verificationGeneration": 3,
    "challengeId": "challenge-904",
    "evidenceResultId": "evidence-663",
    "evidenceType": "REGISTERED_EMAIL_CONTROL",
    "evidenceScope": "CONTROL_OF_REGISTERED_RECOVERY_CHANNEL",
    "boundAction": "REPLACE_MFA",
    "verificationPolicyVersion": "channel-check-v4",
    "verifiedAt": "2026-11-24T03:00:00Z",
    "evidenceValidUntil": "2026-11-24T03:05:00Z",
    "verificationRecordVersion": 2
  }
}
```

In this example, `boundAction` restricts the context in which the result may be considered. It does not assert that email control is sufficient to replace MFA. The Recovery service must still enforce baseline requirements, risk evaluation, and remaining conditions.

The five-minute lifetime merely illustrates policy defining how long a result may be used. No single lifetime fits every evidence type or every account sensitivity level.

### 5.1. Role of identifiers

| Field | What is it for? | What does it not replace? |
| --- | --- | --- |
| `eventId` | Identifies the event recording, supporting duplicate-processing protection | Authority to perform changes |
| `correlationId` | Links steps of a flow for tracing | Account, tenant, and business scope checks |
| `causationId` | Indicates which request or message led to the event | Authenticating producer identity |
| `recoveryAttemptId` | Binds the result to the right recovery transaction | Concluding that the transaction is still open |
| `verificationId` | Identifies a single check with its own state | Validity of any other checks |
| `evidenceResultId` | References the verified evidence record | That the result is still valid or unrevoked |

Do not check only `correlationId` and skip payload identifiers. A tracing value may be passed through multiple components; authority to act must still rely on trusted data and owned state.

### 5.2. Verification rounds and record versions

`verificationGeneration` represents the verification round managed by the recovery workflow. When a user moves to a new round that invalidates old challenges, the new generation must be created according to explicit rules.

The producer receives the generation through an authoritative context when creating the verification request. It does not take a browser-declared generation to bypass checks. Consumers compare against the round the current transaction still accepts.

`verificationRecordVersion` belongs to the verification record owned by the producer. It is not a global version for all recovery states. Do not compare this `2` directly against a `recoveryStateVersion=8` and conclude the event is stale; the two numbers belong to different scopes.

### 5.3. Occurrence time and usage window

`verifiedAt` describes when the check succeeded. `evidenceValidUntil` expresses the policy limit for using the result. The time the broker delivers the message to a consumer does not make evidence fresher.

Challenge lifetime is the limit for submitting and checking evidence. The usage window after checking may be defined separately. Do not extend the result's validity by reprocessing the event or adding a new interval to the reception time.

Producer and consumer must use server-side time with an agreed convention. If clock skew is tolerated, it must be bounded and explicitly defined; do not turn skew into an uncontrolled extension mechanism.

## 6. Data that should not be in the event

Events can travel through brokers, archives, monitoring systems, replay tools, and multiple consumers. A secret placed into an event can easily end up in unexpected places.

Do not put the following into `VerificationPassed` merely for consumer convenience:

- OTPs, plaintext backup codes, or passwords.
- Recovery tokens, full reset links, or session cookies.
- Private keys and authenticator secrets.
- Identity document images, biometric data, or full identity verification records.
- Emails, phone numbers, or personal details unnecessary for consumption.

Instead, use internal identifiers and references to results protected by the owning service. Consumers needing more data must be granted appropriately scoped read access, rather than sending full profiles to every consumer.

Even account IDs and recovery history can be sensitive when combined with other data. Restrict subscribe permissions, retention times, and searchability. Transport encryption does not replace access control inside the broker or event store.

## 7. Reliable event emission via transactional outbox

A common mistake is writing a successful result to the database and publishing right afterward. If the service stops between the two steps, the result exists without an event. If publishing before committing, consumers may see success even though the transaction later rolls back.

The transactional outbox bridges the gap between data changes and publishing intent within the same transaction boundary.

```mermaid
sequenceDiagram
    participant U as Requester
    participant V as Verification service
    participant D as Verification database
    participant O as Outbox publisher
    participant B as Broker
    participant R as Recovery consumer
    U->>V: Submit evidence
    V->>D: Open transaction and check state
    V->>D: Consume challenge or code if applicable
    V->>D: Save verification result and outbox record
    D-->>V: Commit succeeded
    V-->>U: Verified, processing next step
    O->>D: Read unpublished events
    O->>B: Publish VerificationPassed
    B-->>O: Acknowledge receipt
    O->>D: Record published state
    B->>R: Deliver event, possibly redelivered
```

Pseudocode for transaction boundaries:

```text
verify(request):
    transaction:
        verification = lockVerification(request.verificationId)
        requireExpectedAccountTenantAttemptAndGeneration(request, verification)
        requireVerificationStillAcceptsEvidence(verification)
        requireLimitsAndChallengeLifetimeAllowChecking(verification)

        result = checkEvidenceUsingAuthoritativeVerifier(request, verification)
        requireResultPassed(result)

        consumeSingleUseMaterialWhenRequired(verification)
        evidence = persistImmutableEvidenceResult(result, verification)
        transitionVerificationToPassed(verification, evidence.id)
        insertOutboxEventWithStableId(verification, evidence)

    return verificationStatusWithoutSecrets()
```

The pseudocode only describes success logic in a suitable data domain. If checking requires calling an external service, avoid holding locks for long while waiting on the network. Structure the external check and conditional finalization so state is re-checked and single-use authority cannot be applied twice.

A valid challenge must not yield two different success results from two concurrent requests. Locking, conditional updates, and appropriate unique constraints on state and evidence relationships can be used.

If the same request is retried after succeeding, the producer should return the recorded result or handle it per the idempotency contract. Do not create an additional business event just because the earlier HTTP response was lost. If republishing the same outbox record, preserve `eventId`.

The outbox does not guarantee exactly-once delivery. The publisher may succeed in sending and crash before recording the published state, causing the same event to be sent again. Consumers must still guard against duplicate processing.

## 8. How does a consumer process an event?

A consumption pipeline may consist of: source authentication, schema validation, transaction lookup, deduplication, business condition checks, recording progress, and creating follow-up tasks. Simply receiving a message successfully is not enough to perform these steps safely.

### 8.1. Inbox and state update in the same transaction

```text
onVerificationPassed(event, authenticatedProducer):
    requireProducerAllowedForEventType(authenticatedProducer, event.eventType)
    requireSupportedSchemaAndRequiredFields(event)

    transaction:
        inboxEntry = insertInboxIfAbsent(consumerScope, event.eventId, payloadDigest)
        if inboxEntry.alreadyExists:
            requireSamePayloadAsPreviouslyRecorded(event, inboxEntry)
            keepPreviousOutcomeWithoutRepeatingEffects()
        else:
            attempt = lockRecoveryAttempt(event.data.recoveryAttemptId)
            requireMatchingTenantAccountAndBoundAction(event, attempt)

            if attempt.isTerminal:
                recordIgnoredOutcome("ATTEMPT_ALREADY_CLOSED")
            else if not attempt.acceptsGeneration(event.data.verificationGeneration):
                recordIgnoredOutcome("STALE_VERIFICATION_GENERATION")
            else if evidenceCannotBeUsedUnderCurrentConditions(event, attempt):
                recordNonProgressingOutcome("EVIDENCE_NOT_USABLE")
            else:
                attachEvidenceOnce(attempt, event.data.evidenceResultId)
                advanceOnlyThePermittedRecoveryStep(attempt)
                writeNextActionToLocalOutboxIfNeeded(attempt)
                recordAppliedOutcome()

    acknowledgeBrokerMessage()
```

Functions named `require` represent mandatory checks. Wrong account, wrong source, or invalid structure must be handled per error or quarantine policy; do not change them into “verified” just to prevent messages from getting stuck.

`consumerScope` distinguishes logical consumers. Both an Audit consumer and a Recovery consumer may need to process the same `eventId`; deduplication of one consumer must not accidentally block the other.

The inbox and progress update must commit together within the transaction boundary owned by the consumer. If “processed” is recorded first and the process stops before updating the transaction, redelivery may be skipped even though the business effect does not exist.

If the consumer commits and stops before acknowledging, redelivery will see the inbox entry and avoid repeating the effect. This protects a local side effect against broker redelivery; it does not guarantee the entire distributed system runs exactly once.

### 8.2. When reading from the authoritative service is needed

Some consumers can rely on immutable results protected in the event; others must look up `evidenceResultId` to check revocation status or data omitted from the payload.

If network calls are needed, avoid holding database transactions or locks for long durations. You can read first and finalize conditionally, or move the transaction to a pending-verification state. Either way, handle state changes occurring between reading and writing.

For the final credential change, valid conditions must still be checked at the point of execution. A read result from the Verification service a few minutes ago does not prevent an account from having just received a protective flag or having recovery authority revoked.

## 9. Handling redelivery, late arrival, and out-of-order events

### 9.1. Same event delivered multiple times

Deduplicating by `eventId` guards against redelivery of the same message. Additionally, enforce business constraints such as attaching a given `evidenceResultId` to a transaction at most once, so a producer bug generating two different event IDs cannot make one piece of evidence count as two independent pieces of evidence.

If the same `eventId` has a different payload, that is not a normal redelivery. Record the conflict and investigate or quarantine, rather than silently treating the new version as valid.

Inbox retention must be designed alongside event replay and retention windows. When deduplication records expire, business invariants such as terminal states, unique evidence relationships, and consumed authority must still protect the system. Do not rely solely on a short-lived deduplication cache.

### 9.2. Event arrives after its usage window expired

An OTP may be checked on time at the producer, while the event is delayed due to broker or consumer overload. The verification outcome remains a historical fact; whether that outcome can be used to advance recovery is a separate question.

Consumers must check validity per policy, optionally record that the event was received without advancing the transaction, and request the appropriate next step. Do not rewrite `verifiedAt` to the current time or automatically extend evidence during replay.

### 9.3. Event from an old round arrives after a new round

The user requests a new code or switches methods. If the workflow specifies that old rounds become invalid, a `VerificationPassed` from an old round must not advance the transaction afterward.

Not every code resend must create a new round; that is a decision of the challenge model. What is required is an explicit rule on which challenges and rounds remain accepted, rather than guessing based on whichever message arrives later.

### 9.4. Event arrives after transaction cancellation or completion

A transaction canceled by the account owner or already completed must remain in a terminal state. Consumers may record late events for tracing, but must not reopen the transaction, reissue authority, or send another reset link.

If there is a race between cancellation and success processing, both operations must contend on the same authoritative state or via corresponding conditional mechanisms. Checking “not canceled yet” at the start of a handler is insufficient if it later overwrites the canceled state without re-checking.

### 9.5. Broker ordering does not replace business checks

Routing by transaction key can help maintain ordering within what the infrastructure supports. However, multiple producers, multiple event types, retries, and replays can still produce complex temporal relationships.

Do not use `occurredAt` as an absolute ordering key across the entire system. When versions or ordering are needed, explicitly state their ownership scope and generation mechanism. Consumers still check verification round, validity, and terminal state even when messages usually arrive in order.

## 10. From verification passed to recovery authority

A progression model can separate the following states:

```mermaid
stateDiagram-v2
    [*] --> AwaitingEvidence
    AwaitingEvidence --> EvidenceAccepted: Valid VerificationPassed in context
    EvidenceAccepted --> AwaitingAdditionalEvidence: Requirements still missing
    AwaitingAdditionalEvidence --> EvidenceAccepted: Valid additional result received
    EvidenceAccepted --> RiskReview: Evaluate current conditions
    RiskReview --> ReviewRequired: Review needed
    RiskReview --> RecoveryAuthorized: All conditions met
    ReviewRequired --> RecoveryAuthorized: Eligible case approved
    RecoveryAuthorized --> CredentialChanged: Execute scoped single-use authority
    CredentialChanged --> RecoveryCompleted: Remaining completion conditions met
    AwaitingEvidence --> Closed: Canceled or expired
    EvidenceAccepted --> Closed: Canceled or no longer valid
    RiskReview --> Closed: Not allowed to continue
    RecoveryAuthorized --> Closed: Authority revoked or expired
    RecoveryCompleted --> [*]
    Closed --> [*]
```

The diagram is only an illustrative model. What matters is not collapsing `EvidenceAccepted`, `RecoveryAuthorized`, and `RecoveryCompleted` into a single state.

Only when sufficient evidence and risk conditions are satisfied may the Recovery service grant limited authority for the exact account, tenant, action, and change content. This authority requires an expiration, a revocation mechanism, and single-use enforcement per policy.

The Credential service verifies authority at the time of the change, coordinates consumption of the authority, and updates state via an appropriate mechanism. It does not merely check that a `VerificationPassed` existed earlier in history.

After the change, handling sessions, refresh tokens, trusted devices, and notifications also requires actual results. If a mandatory session revocation step is failing, do not announce “all sessions revoked” merely because a message was placed into a queue.

## 11. Retries, quarantine, and replay

Not every error should be retried the same way.

| Scenario | Applicable handling | What must be preserved |
| --- | --- | --- |
| Database temporarily unavailable | Bounded retry with appropriate backoff | Do not acknowledge as if the update committed |
| Additional verification service times out | Wait or retry per policy | Do not turn missing data into verification success |
| Unsupported schema or missing required fields | Quarantine, alert, and handle compatibility | Do not strip binding fields just to continue |
| Wrong account, tenant, or producer | Reject and record signal for investigation | Do not update the target transaction |
| Transaction canceled or evidence expired | Record non-progressing outcome per policy | Do not retry infinitely hoping the event becomes valid again |
| Same event already applied | Return recorded outcome and acknowledge | Do not produce additional effects |

A dead-letter queue is a holding area for unprocessed messages, not a certification that they are safe to replay at any time. Redrive tools must preserve historical facts, audit the operation, and re-run checks for validity and current state.

If a read model needs to be rebuilt for analytics, separate the rebuild consumer from consumers with side effects like sending notifications, granting authority, or changing credentials. Replaying history for statistics must not trigger a new account recovery.

When the same old event is fed back into business processing, deduplication and state invariants must still hold. Do not clear the inbox just to “let it re-run” without assessing impact and security conditions.

## 12. Schema and policy evolution

Event schema and verification policy are two independent axes of change. `schemaVersion` tells how to interpret structure; `verificationPolicyVersion` tells which rules were used when checking evidence.

Adding an optional field does not necessarily change the business conclusion. Conversely, changing the meaning of `evidenceScope` or making one evidence type sufficient for more actions is a major semantic change, even if the JSON still parses.

Consumers need controlled handling for unfamiliar enums or scopes. Do not map a new evidence type to the “strongest” category for compatibility. If binding fields cannot be understood, do not proceed with sensitive actions.

Current policy may differ from policy at verification time. Do not assume all old evidence is invalid, nor assume it is always sufficient. Explicit compatibility rules are needed to determine what requirements a past result still satisfies, and whether supplementation or re-verification is required.

For example, email control verification under an older version may remain a valid historical fact, while new policy no longer allows using that fact alone to replace MFA. Consumers record the old fact and enforce current execution conditions per defined transition rules.

## 13. End-to-end scenario: lost phone and MFA replacement

Lan loses the phone containing her OTP app. She still has access to her registered recovery email on her computer. The flow starts a transaction to replace MFA, with the current verification round being `3`.

1. The Verification service creates a challenge bound to Lan, the tenant, the transaction, and round `3`.
2. Lan submits the email code. The service validates it, consumes the challenge, and writes the result alongside an outbox record in a transaction.
3. `VerificationPassed` is emitted with scope `CONTROL_OF_REGISTERED_RECOVERY_CHANNEL` and bound action `REPLACE_MFA`.
4. The Recovery consumer checks origin, deduplicates, and attaches the result to the open transaction. It has not removed the old MFA yet.
5. Policy requires additional evidence because the recovery email was changed recently. The Risk service or policy component returns the corresponding requirement.
6. If Lan provides a valid backup code or completes an approved review process, the transaction can advance to a state authorized to replace MFA.
7. The system finishes enrolling the new factor, executes the change using the single-use authority, handles required sessions, and sends notifications per policy.

Suppose the broker redelivers the event in step 3 after step 7 completes. The inbox and terminal state prevent the consumer from granting additional authority. If the event only arrives after Lan has canceled the transaction, the consumer does not reopen the transaction.

Suppose an attacker sends a forged event-like JSON with `source` matching the service name. Infrastructure producer and consumer authentication must prevent using that message as evidence. Checking field names in the payload is insufficient for this goal.

## 14. Observability and testing

Logs should help answer: who emitted the result, which transaction it belongs to, whether the consumer applied or skipped it and why, and whether follow-up tasks completed. You can log `eventId`, transaction ID, evidence type, and processing outcome; do not log raw secrets.

Useful metrics include latency from `verifiedAt` to application, age of unpublished outbox records, duplicate deliveries, rate of evidence arriving after expiration, quarantined events, and transactions waiting too long for the next step.

The count of `VerificationPassed` events is not the count of recovered accounts. One transaction may need multiple pieces of evidence, and may fail to complete even when individual steps succeeded.

| Test | Outcome to observe |
| --- | --- |
| Verification transaction rolls back | No committed success result or outbox event |
| Commit completes then publisher stops | Event remains in outbox to be emitted later |
| Publish completes before marking published | Duplicate delivery possible; consumer does not duplicate effects |
| Two requests concurrently use one single-use code | Only one success result produced per code rules |
| Consumer stops after commit before acknowledge | Redelivery produces no extra progression or authority |
| Two event IDs point to the same evidence | Evidence is not counted twice |
| Same event ID has different payloads | Conflict detected and new content not applied arbitrarily |
| Wrong tenant, account, or action | Transaction or credentials unmodified |
| Stale round, expired, or canceled transaction event | Receipt traced but does not advance illegally |
| Account owner cancels while consumer processes | Conditional update preserves defined race-resolution rules |
| Valid evidence but missing risk requirement | Does not grant credential change authority prematurely |
| Replay for report rebuilding | Produces no unexpected authority, notifications, or credential changes |

Tests should focus on local atomicity, business constraints, and actual side effects. The broker accepting a message or a handler returning success does not by itself prove the entire recovery flow is safe.

## 15. Practice exercise

Design a `VerificationPassed` contract for using a backup code to recover an account with lost MFA. Specify the producer, allowed data in the event, evidence scope, bound action, lifetime, and what result is stored immutably.

Next, describe the producer transaction and consumer transaction. Detail how the system behaves if it stops at each point: before commit, after commit before publish, after publish before marking sent, and after consumer commit before acknowledge.

Finally, feed that event into three different states: transaction waiting on the matching verification round, transaction already moved to a new round, and transaction already canceled. A design meeting the goal must accurately record the historical fact without turning an old verification result into new recovery authority.
