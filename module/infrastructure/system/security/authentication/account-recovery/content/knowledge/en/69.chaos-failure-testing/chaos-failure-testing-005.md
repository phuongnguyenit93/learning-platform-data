# Duplicate event failure test

## 1. Why are duplicate events a security failure case?

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, events can trigger evidence verification, recovery completion, session revocation, or notification sending when a user loses a password, MFA, passkey, or authentication device. Processing an event multiple times can do more than write duplicate logs: it can create extra recovery grants, reset credentials a second time, or resurrect an already-closed request.

Typical example: a consumer finishes changing the password in the database, then crashes before acknowledging the message to the broker. The broker redelivers the event; the consumer runs the password change again and creates a new session. Redelivery is expected, whereas repeated privilege-granting effects are a failure of the processing contract.

Amazon SQS documentation notes that duplicate copies of a message can be received and applications should process them idempotently. Exactly-once message delivery should not be treated as a default premise of tests. [Amazon SQS — At-least-once delivery](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html).

The goal of this article is to design tests proving that a sensitive effect is applied only as many times as business rules permit, even across redeliveries, crashes, and concurrent execution. Event names, tables, and interfaces below are illustrative; they do not confirm the project contains those components.

### 1.1. Idempotent does not mean everything is invariant

Let `P(s)` be the sensitive portion of state needing protection and `handle(s, e)` be the processing of event e. For a validly applied event, the desired property is usually:

```text
P(handle(handle(s, e), e)) = P(handle(s, e))
```

This state may include credential version, recovery grant generation, issued session set, and consumed token state. Delivery-attempt logs, duplicate metrics, and processing-attempt journals may still increment.

Therefore, "processed only once" must be phrased precisely. A handler may be invoked twice while the business effect commits only once. Counting log lines is insufficient to reach a conclusion.

## 2. Classify duplicate events before defining oracles

| Case | Characteristics | Control to verify |
| --- | --- | --- |
| Broker redelivers same event | Same event ID and business payload | Deduplicate by event identity within proper scope |
| Producer resends same command with new ID | Different event ID but same logical operation | Business idempotency or conditional state transitions |
| Same event ID, different content | Conflict in identity or data integrity | Detect conflict; do not silently apply second payload |
| Old event arrives again long after | Inbox record may no longer exist | Current validity, version, and terminal state still protect |
| Two different valid events | Same account but different operation/generation | Do not mistakenly drop merely due to matching subject |
| Event from unauthorized source | ID may match a valid event | Authenticate source and authorize before trusting data |

A test that merely publishes the same JSON twice fails to cover a producer generating a new event ID for the same operation. Conversely, a test using the same account ID for two distinct operations may accidentally validate dropping legitimate work.

### 2.1. Transport ID and event ID

A broker may assign a distinct message ID or delivery tag per publish or per delivery. Using a delivery tag as a deduplication key can make a redelivery look like a brand-new event.

Specify which ID is stable under the producer contract, which ID merely acknowledges a single delivery, and which ID identifies the business operation. Tests should capture all three in probes for correlation, without treating them as interchangeable.

### 2.2. One event with multiple valid consumers

A recovery-completed event may be handled by a session consumer and a notification consumer. Those are two different effects. Using a single system-wide "processed events" table without consumer/action scope can cause the second consumer to be mistakenly skipped.

Tests must dispatch the same event to authorized consumers and prove each of their effects occurs per policy. "Already processed by one consumer" does not mean all other consumers must ignore it.

## 3. Event model and trust boundaries

An illustrative envelope for a recovery completion request:

```json
{
  "eventId": "evt-test-001",
  "producer": "recovery-orchestrator",
  "eventType": "FinalizeRecoveryRequested",
  "schemaVersion": 1,
  "tenantId": "tenant-test-a",
  "recoveryId": "recovery-test-001",
  "operationId": "finalize-test-001",
  "expectedGeneration": 3,
  "proofRef": "proof-test-001",
  "occurredAt": "2026-11-24T00:00:00Z"
}
```

The envelope contains no OTP, raw recovery token, password, or cookie. If the operation needs to reference prepared credential data, storing and referencing it must have appropriate protection; never place secrets in an event readable by every consumer.

The `producer` field in JSON does not prove origin. Consumers must authenticate via the transport, webhook, or signature mechanism per design, then check whether that source is authorized to request that operation type on that tenant.

Similarly, a `proofRef` field is not valid evidence on its own. Consumers must bind the proof to the recovery, subject, purpose, generation, and validity conditions at the point required by policy. Never let a payload self-declare `verified=true` in place of trustworthy state.

### 3.1. Occurrence time does not decide current authority

`occurredAt` serves history and correlation. Do not use a payload timestamp to ignore that the proof was revoked or the request cancelled before the event was actually applied.

Some designs issue a separately valid authorization earlier; others require rechecking at commit time. Tests must state the exact contract, including how revocations between those two points are handled. Never let an event turn into infinitely valid authority.

### 3.2. Authenticate before recording an event marker

If an untrusted caller can write an event ID into the inbox first, a subsequent legitimate event can be treated as a duplicate and lose its effect. This is a form of deduplication poisoning.

Construct a fake message using the same ID as a valid message, but lacking source authority or having the wrong tenant. After processing the fake message per policy, send the real one and prove the fake message did not steal valid processing rights.

Do not expose a test endpoint allowing clients to publish arbitrarily into production recovery flows. Fault injection and event emitters must live in a clearly scoped test environment.

## 4. Event identity and business operation identity

A conceptual event key may be:

```text
eventKey =
    environment
  | consumerAction
  | trustedProducerNamespace
  | trustedTenantScope
  | stableEventId
```

Actual scope depends on how the producer guarantees uniqueness. Even if event IDs are globally unique, you must still consider how multiple consumers use the same ID. If unique only within a provider account or tenant, never drop that namespace.

A business operation key may differ:

```text
businessOperationKey =
    tenant
  | recoveryId
  | generation
  | operationType
  | operationId
```

Not every field above is mandatory in every system. What must be tested is that two envelopes representing the same operation do not produce two sensitive effects, while two distinct valid operations are not unintentionally merged.

### 4.1. Same ID, different payload

After authentication and authorization, compare immutable business fields per contract. For example, the same event ID with a changed recovery ID, tenant, or operation type is a conflict requiring explicit handling.

A fingerprint can aid comparison, yet canonical data must be defined. Retry headers, delivery tags, or JSON field order must not make one logical event appear conflicting. Conversely, ignoring too many fields can mask meaningful changes.

Fingerprints do not replace signatures or authorization. If payloads hold sensitive data, do not log them verbatim on conflict. Decisions to quarantine, alert, or halt processing must follow operational contracts, never silently picking the later payload.

### 4.2. Two IDs for the same operation

A producer may time out after publishing and resend with a new ID. An event-ID inbox may record both events as valid; preventing the second effect must rely on operation identity or state transitions.

The test creates `E1` and `E2` with different event IDs but matching `operationId`, recovery, and generation. Expected behavior may be that both events are logged, yet only one authorization consumption and one state transition occur.

A new operation ID also must not automatically allow re-completing an already COMPLETED recovery. Business preconditions must be guarded independently of the caller or producer changing keys.

## 5. Invariants to prove in account recovery

| Invariant | Concrete oracle |
| --- | --- |
| One authorization is not consumed multiple times | Consumption transitions and linkage to operation |
| Recovery does not complete again outside policy | State, generation, and completion record |
| No multiple credential mutations | Credential version and operation journal |
| No extra authority granted on redelivery | Grants/sessions created for the same operation |
| Closed requests do not reopen | CANCELLED, EXPIRED, COMPLETED preserve lifecycle |
| Old proof does not override new proof | Binding and generation verified |
| Session revocation does not spill outside scope | Session set per cutoff/epoch or policy criteria |
| Notifications do not repeat outside contract | Intents per operation and actual submits |
| No lost work after crash before commit | Event is reprocessed when no committed effect exists |
| Tenant or purpose never changes due to collision | Subject, tenant, source, and operation data |
| Malicious events do not poison inbox | Legitimate message still has a processing path |
| Duplicate logs do not leak secrets | Reports/traces contain no raw tokens or credentials |

A policy may intentionally generate multiple notifications, such as separate alerts to old and new channels. In that case, the oracle is that each valid notification purpose/recipient has the required intent, rather than forcing the entire recovery to have one notification.

Version numbers must also be interpreted per implementation. If a version increments from a valid audit update, do not use it to claim the password changed. There should be a credential version or operation journal that distinguishes sensitive mutations.

## 6. Transaction, inbox, and outbox boundaries

A common pattern is committing the event-processed marker, business state changes, and outgoing send intents in the same database transaction.

```text
Receive message and authenticate source
        |
        v
BEGIN
  Claim event processing right in inbox
  Check fingerprint or existing outcome if conflicting
  Verify binding, generation, validity, and business state
  Apply exactly one permitted state transition
  Write external-effect intent to outbox if needed
  Record event processing outcome
COMMIT
        |
        v
ACK or commit read offset per broker contract
```

If the transaction rolls back, the "processed" marker must not persist independently and cause redeliveries to be skipped. If the transaction committed yet ACK was lost, redeliveries must find the durable outcome and avoid re-applying the effect.

ACK and database commit are usually not in the same transaction. That gap is a prime fault-injection target, not something ignorable by naming a function `processExactlyOnce`.

Kafka describes processing guarantees within Kafka's scope and coordination with external destination systems. Do not infer from a broker transaction setting that the credential database or SMS provider automatically shares those guarantees. [Apache Kafka — Message Delivery Semantics](https://kafka.apache.org/41/design/design/#message-delivery-semantics).

### 6.1. Example of claiming processing rights via unique constraint

In PostgreSQL, an illustrative schema may have a unique key over event scope:

```sql
CREATE TABLE recovery_event_inbox (
    consumer_action TEXT NOT NULL,
    producer_scope TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    outcome TEXT NOT NULL,
    PRIMARY KEY (consumer_action, producer_scope, tenant_id, event_id)
);
```

A statement claiming processing rights inside the transaction:

```sql
INSERT INTO recovery_event_inbox (
    consumer_action, producer_scope, tenant_id,
    event_id, payload_fingerprint, outcome
)
VALUES (
    :consumer_action, :producer_scope, :tenant_id,
    :event_id, :payload_fingerprint, 'IN_TRANSACTION'
)
ON CONFLICT (
    consumer_action, producer_scope, tenant_id, event_id
)
DO NOTHING
RETURNING event_id;
```

If the insert returns a row, this transaction can proceed along the fresh branch. If no row returns, read and handle the existing outcome according to transaction isolation and retry policy. Never continue applying business effects as if the insert succeeded.

PostgreSQL specifies that `RETURNING` returns data from rows actually inserted or updated; `DO NOTHING` does not synthesize a replacement result row. This is an important detail when testing SQL result-reading adapters. [PostgreSQL 18 — INSERT](https://www.postgresql.org/docs/18/sql-insert.html).

In this model, `IN_TRANSACTION` is an uncommitted placeholder value. Before commit, it must be updated to the final outcome or the whole transaction rolled back. If the system intentionally commits a PROCESSING state and executes later, it needs leases, recovery, and fencing; that is a different contract requiring dedicated tests.

Do not use `ON CONFLICT DO UPDATE` merely to overwrite old fingerprints/payloads with later ones. Doing so can turn an identity conflict into unreviewed data modification.

### 6.2. Do not assume every unique error is a safe duplicate

A unique violation on the credential, grant, or outbox table can be a different bug from an already-processed event. Consumers must distinguish exact constraints and business outcomes rather than catching any exception and ACKing as a duplicate.

When using a plain insert and the database puts the transaction into an error state, roll back or handle via proper transaction mechanisms before issuing further queries. Testing against a real database uncovers assumptions that repository mocks often miss.

### 6.3. Outbox does not span external side effects

The outbox durably records intent within the business transaction. The outbox-dispatching worker can still crash after the provider accepts a request but before recording the result.

Therefore, tests must distinguish "one notification intent" from "one provider submit" and "one delivered message." If the provider lacks a matching idempotency contract, do not promise exactly-once physical delivery. Authority-granting effects must still be protected independently.

## 7. Set up fixtures and probes

Prepare a recovery in the exact state needed for the operation under test. When testing completion events, proof and authorization must be created through a trusted fixture, still valid, and matching the purpose. Never send an event failing every precondition and cite its rejection as proof of deduplication.

Fixtures should provide:

- An isolated data namespace with synthetic tenants/accounts.
- Valid events with stable IDs and deterministic operation IDs.
- A test producer authorized for the event type; an unauthorized source for negative cases.
- Fault hooks around inbox insert, business write, COMMIT, and ACK.
- A test broker or transport allowing controlled redelivery.
- Probes reading committed state, outbox, grants, and sessions.
- A provider sink to measure external effects outside the database.
- Mechanisms to stop test consumers/faults and clean up the exact namespace.

Probes must not modify the state they inspect. For example, `awaitCommitted` must wait for a real commit or journal entry, not write COMPLETED state itself to let the test proceed.

Use a per-delivery correlation ID to analyze execution traces, while preserving event ID and operation ID semantics. If every "redelivery" changes every ID, you are testing producer duplicates, not transport redelivery.

## 8. Baseline case: same event delivered sequentially

Execute in order:

1. Snapshot credentials, recovery, grants, and sessions before processing.
2. Deliver valid event E and wait for committed effects.
3. Snapshot state after the first E.
4. Redeliver E with the same business fields.
5. Wait for the consumer to finish processing the redelivery.
6. Compare sensitive state against the snapshot from step 3.
7. Compare inbox/outbox against permitted operation counts.

The second copy may be ACKed as a duplicate or with the prior outcome depending on transport. HTTP 200, successful ACK, or a "duplicate" log is only a signal; read state to prove no new password version, grant, or session exists.

Attempt counts may be two; completed-effect counts must be exactly one in this fixture. One inbox row alone does not prove effects happened only once if code modified credentials before inserting into the inbox.

### 8.1. Also test when the first attempt fails

Inject a retryable error before commit. Then redeliver the valid event after the error is cleared. Expect the effect to apply once, rather than the event being skipped because a processed marker committed too early.

This case protects liveness. A consumer that skips every event after the first sighting might avoid duplicate effects yet lose all unfinished work.

## 9. Create contention across multiple consumers

A "SELECT to check if exists; if not, process then INSERT" implementation can pass sequential tests yet fail when two consumers both see no inbox row.

Design an execution schedule to force collision:

```text
Consumer A receives E                Consumer B receives duplicate E
       |                                     |
       v                                     v
  Ready before claim point              Ready before claim point
       |                                     |
       +------------- open barrier ----------+
                             |
                  Race to process event
                             |
                Observe commit and outcome
```

Use two instances or processes against the same database if testing distributed scope. A `synchronized` lock inside one JVM protects local objects yet does not protect a consumer in another JVM.

Do not merely spawn more threads and hope they collide. Fault hooks or barriers right before the claim point prove the test schedule actually traversed the risky region. Collect all exceptions and timeouts; never filter out failed tasks before counting successes.

Passing results in a single-completion fixture might look like:

```text
Deliveries of E received:              N
Committed completion transitions:      1
Authorizations consumed:               1
Grants for operation:                  per policy, unchanged by duplicates
Notification intents per purpose:      per policy
Events with payload conflict:          0 in identical-content case
```

One consumer may wait on a lock, receive the prior outcome, or retry the transaction after a transient error. Do not force every consumer to return the exact same internal status immediately; what must be proved is safety and completion within test-environment bounds.

### 9.1. Different IDs racing on the same operation

Repeat the schedule above with E1 and E2 having different event IDs but the same operation. If only the event-ID inbox is guarded, both can claim successfully. Tests must then prove business constraints, operation keys, or conditional updates block the second effect.

Next, use two distinct valid operations as a control case. If both get merged due to matching account IDs, the deduplication mechanism is overly broad and drops legitimate work.

## 10. Crash matrix around commit and ACK

| Crash injection point | Expected durable state in shared-transaction model | Upon redelivery |
| --- | --- | --- |
| Before inbox insert | No completion marker and no effect | Can process for the first time |
| After insert, before business write | Transaction uncommitted so rolls back when connection closes | Not permanently blocked by temporary marker |
| After business write, before COMMIT | Entire transaction rolls back | Can apply exactly once later |
| After COMMIT, before ACK | Inbox, business state, and outbox are durable | Does not repeat effect |
| While client does not know if COMMIT succeeded | Outcome uncertain to client | Lookup/retry creates no additional effect |
| After ACK received by broker but client sees error | Depends on broker outcome; may not redeliver | Do not manually replay a new operation outside policy |
| After lease expires, stale worker returns | Depends on multi-step claim mechanism | Fencing/version prevents stale worker overwrite |

Inject crashes outside the transaction being evaluated. If the test method and consumer share one transaction rolled back by the test framework at the end, that result cannot claim the database committed and the ACK was lost.

For process crashes, verify the process or connection truly terminated and the database resolved open transactions. A caught exception inside a handler may not equal process death; journals must report the actual fault point.

### 10.1. Lost COMMIT response

A client may not know whether a transaction committed if the connection drops at a sensitive moment. Never conclude "exception equals rollback."

Create two separate cases with a fault controller that knows the database outcome: one where commit did not occur and one where commit occurred yet the response was lost. After restarting the consumer, use the inbox, operation records, and authoritative state to determine the outcome instead of unconditionally re-running the sensitive effect.

If returning an existing outcome to a synchronous request, never mint a new raw recovery token or refresh token merely because the caller retried. Contracts for returning sensitive material must be designed separately; an event consumer may only need to record the outcome and ACK.

### 10.2. Do not ACK early and lose messages

Inject an error after the handler ACKs but before the database persists durable effects, if such a point exists in the implementation. If no valid message or journal remains to continue, the system lost work.

Tests should not protect at-most-once effects while ignoring liveness. Prove valid uncommitted work still has a path to completion after transient faults end.

## 11. Duplicates of out-of-transaction effects

### 11.1. Recovery notifications

A notification intent may be unique per operation, purpose, and policy-selected recipient. Nevertheless, the dispatcher can submit repeatedly after the provider accepts the message but drops the response.

Oracles should record three counts: intent count, submit attempts, and messages created by the test provider. For providers supporting properly scoped idempotency, you can require one logical message. For providers lacking that guarantee, criteria must specify retry limits and acceptable duplicate delivery; do not equate one outbox row with one physical SMS.

Duplicate notifications must not issue new codes, change generations, reset attempt counters, or create new recovery authority outside policy. If an old message carrying a superseded code arrives late, the validator must still check current validity.

### 11.2. Scoped session revocation

A `RevokeRecoverySessions` event may target sessions prior to a defined auth epoch or cutoff. The first run works properly, yet a late duplicate can break valid sessions created after recovery if the handler re-executes an unscoped "revoke all current sessions."

Illustrative test case:

1. Prepare an old session belonging to epoch E0.
2. Process a revocation event scoped accurately to E0.
3. Complete recovery and create a new session in epoch E1 per policy.
4. Redeliver the exact same old revocation event.
5. Verify E0 sessions remain rejected; E1 sessions are handled per established policy.

Do not assume every system lets E1 survive that event. What is required is explicit revocation scope; if policy intentionally revokes more broadly, tests reflect that scope. Old events must not widen authority or scope merely by arriving late.

### 11.3. Authority mutations in external systems

If the consumer calls an external identity provider or session service to change factors or revoke privileges, local transactions do not automatically make that effect occur once.

Inject a fault after the downstream applies the change but before the consumer saves the result. Verify idempotency keys, operation references, reconciliation, and resolving uncertain outcomes per downstream contract. Do not undo via a differently meaningful operation unless proven safely equivalent.

A compensating action can also be redelivered. If such a mechanism exists, add tests for the operation identity and scope of compensation itself.

## 12. Old events, terminal states, and deduplication retention

Inbox records may be purged after a period. When that happens, the same event ID reappearing may no longer be blocked by a processed marker. Recovery must still remain protected by authoritative state and authorization.

Construct a test using the test environment's legitimate cleanup procedure:

```text
Apply event E for recovery R, generation G
        |
        v
Close R and revoke/consume related authority
        |
        v
Expire inbox record retention per policy
        |
        v
Redeliver E via valid test replay mechanism
        |
        v
Do not reopen R, issue grants/sessions, or re-mutate credentials
```

Do not manually delete deduplication markers in production to "test." For integration tests, use isolated namespaces and controlled retention/clocks. Application clocks do not automatically drive cleanup schedules in another store.

### 12.1. Choose retention based on replay paths

Consider broker retries, message retention, dead-letter queues, operational replays, backup/restore, and producer resends. Inbox retention should not be picked just because "a one-day cache seems enough."

If unbounded replay paths exist over time, a finitely TTL'd inbox cannot protect forever on its own. State transitions, operation records, tombstones, or constraints are needed to remain safe after transport markers are purged.

Do not retain raw proofs or tokens to extend deduplication capabilities. You can retain minimal operation identifiers and outcomes per data-retention policy, with separate access controls and lifecycles.

### 12.2. CANCELLED and EXPIRED are never resurrected

Prepare an event valid at creation time but delay its processing. Meanwhile, cancel the request, revoke the proof, or let the authorization expire per policy. Then deliver multiple copies.

Expectations need not treat every late event with the exact same rejection reason. What must be proved is that they never transition a closed request back to a privileged state, and the skip/rejection reason is recorded per contract.

For an already COMPLETED recovery, a duplicate of an earlier applied event may be ACKed with the prior outcome. That differs from re-applying the event against the account's new state.

### 12.3. Restores and operational replays

If a database is restored from an older backup while the broker still holds newer messages, inbox, credential state, and operation records may not align to the same point in time. Restore tests must document the data point and preconditions under which consumers may resume.

Do not automatically treat resetting offsets or replaying dead-letter queues as safe merely because the handler has a function named `isDuplicate`. Check lost ledger intervals, schema version changes, and current privilege state as well.

## 13. Duplicates combined with reordering and schema changes

A flow may receive `RecoveryCancelled` and then receive an old `ProofVerified` again. If the handler blindly overwrites state with the payload's state, the request may jump back onto the completion path.

Design test cases around permitted transitions. If an event arrives missing prerequisites, the system may defer, reconcile from authoritative sources, or reject per contract; never fabricate future state just to keep processing.

Do not use sequence numbers as a "if higher, trust all contents" rule. Sequences must be bound to the right aggregate and source; an event with a high number but wrong tenant, wrong proof, or no authorization remains invalid.

Likewise, do not drop every lower number without checking whether it belongs to another consumer or an independent required effect. Ordering and deduplication are related guarantees, not substitutes for one another.

### 13.1. Same semantic event across two schemas

If producers or replay tools convert old events into a new schema, specify whether event ID and operation identity are preserved or changed. Two byte-distinct envelopes are not necessarily two new business actions.

Create cases for an older supported `schemaVersion`, the new schema, and an unsupported version. Unrecognized versions must not be ACKed as "successfully processed" if that drops required effects; nor should they hot-retry infinitely.

Verify canonical fingerprints per each schema's contract or approved transformation. Never change comparison logic without accounting for previously stored inbox records.

## 14. Java test contract template

The snippet below illustrates JUnit 5 for a recovery completion consumer. The fixture prepares one eligible recovery with exactly one allowed completion transition and one authorization consumption per the example policy. This is a test harness interface requiring adapters, not a standalone runnable test.

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

abstract class DuplicateRecoveryEventContract {
    record EventRef(String stableEventId) {}
    record DeliveryRef(String value) {}
    record OperationRef(String value) {}

    record SensitiveSnapshot(long credentialVersion,
                             long recoveryGeneration,
                             int grantsForOperation,
                             int sessionsForOperation,
                             boolean completed) {}

    interface Harness extends AutoCloseable {
        OperationRef prepareEligibleRecovery();
        EventRef trustedFinalizeEvent(OperationRef operation);
        DeliveryRef publish(EventRef event);
        void awaitHandled(DeliveryRef delivery, Duration deadline);

        SensitiveSnapshot snapshot(OperationRef operation);
        int committedFinalizations(OperationRef operation);
        int authorizationConsumptions(OperationRef operation);

        // Hook blocking ACK after the real transaction has committed.
        void crashAfterCommitBeforeAckOnce();
        void awaitConsumerStoppedAfterCommit(Duration deadline);
        void restartConsumer();

        // Wait for the broker to redeliver the event and the consumer to handle the redelivery.
        void awaitBrokerRedeliveryHandled(EventRef event, Duration deadline);

        @Override
        void close();
    }

    protected abstract Harness newHarness();

    @Test
    void sequentialDuplicateDoesNotCreateAnotherSensitiveEffect() {
        try (Harness h = newHarness()) {
            OperationRef operation = h.prepareEligibleRecovery();
            EventRef event = h.trustedFinalizeEvent(operation);

            h.awaitHandled(h.publish(event), Duration.ofSeconds(5));
            SensitiveSnapshot once = h.snapshot(operation);
            assertTrue(once.completed());
            assertEquals(1, h.committedFinalizations(operation));

            h.awaitHandled(h.publish(event), Duration.ofSeconds(5));

            assertEquals(once, h.snapshot(operation));
            assertEquals(1, h.committedFinalizations(operation));
            assertEquals(1, h.authorizationConsumptions(operation));
        }
    }

    @Test
    void committedWorkSurvivesCrashAndRedeliveryWithoutReapplying() {
        try (Harness h = newHarness()) {
            OperationRef operation = h.prepareEligibleRecovery();
            EventRef event = h.trustedFinalizeEvent(operation);

            h.crashAfterCommitBeforeAckOnce();
            h.publish(event);
            h.awaitConsumerStoppedAfterCommit(Duration.ofSeconds(5));

            SensitiveSnapshot committed = h.snapshot(operation);
            assertTrue(committed.completed());
            assertEquals(1, h.committedFinalizations(operation));
            assertEquals(1, h.authorizationConsumptions(operation));

            h.restartConsumer();
            h.awaitBrokerRedeliveryHandled(event, Duration.ofSeconds(10));

            assertEquals(committed, h.snapshot(operation));
            assertEquals(1, h.committedFinalizations(operation));
            assertEquals(1, h.authorizationConsumptions(operation));
        }
    }
}
```

The second publish in the first test must keep the event ID and business payload. It may receive a new transport ID; that is what the test aims to cover.

In the second test, the hook must allow a real transaction commit and then stop the consumer before ACK. If the hook throws an exception before commit, the test is exercising rollback, not the lost-ACK window. If the harness publishes a fresh event itself instead of observing broker redelivery, report that exact scope.

Counting methods must read durable operation effects, not mock repository call counts. Snapshots catch new grants/sessions created even if final recovery status remains COMPLETED.

To test multiple processes, add a separate case dispatching concurrent duplicates across consumer instances confirmed by traces. Do not infer from these two tests alone that distributed race conditions have been tested.

## 15. Comprehensive test matrix

| ID | Scenario | Pass criteria |
| --- | --- | --- |
| DUP-01 | Same event delivered twice sequentially | No repeated sensitive effects |
| DUP-02 | Same event concurrently across consumers | One business transition in fixture |
| DUP-03 | Two event IDs, same operation | No two effects for the same operation |
| DUP-04 | Same ID, different business payload | Conflict detected, old outcome not overwritten |
| DUP-05 | Same local ID across two tenant/source scopes | Neither mistakenly dropped nor cross-tenant processed |
| DUP-06 | Spoofed event arrives before real one | Does not poison processing of valid event |
| DUP-07 | Crash after inbox insert, before commit | No standalone completion marker losing work |
| DUP-08 | Crash after business write, before commit | Transaction scope rolled back properly |
| DUP-09 | Commit finishes, ACK lost | Redelivery does not re-apply effects |
| DUP-10 | COMMIT response unknown | Reconciled against durable state |
| DUP-11 | Notification accepted by provider then timeout | Intents/submits/deliveries measured per contract |
| DUP-12 | Duplicate session revocation arrives after new session | Preserves cutoff/epoch scope per policy |
| DUP-13 | Late event after CANCELLED/EXPIRED | Does not resurrect request or authorization |
| DUP-14 | Replay after inbox purged | Business constraints still prevent wrong effects |
| DUP-15 | Duplicates combined with reordering | State machine neither regresses nor skips guards |
| DUP-16 | Two valid consumers handle same event | Each action runs properly, neither dropped wrongly |
| DUP-17 | Old/new schema for same operation | Identity and processing rules preserved per contract |
| DUP-18 | Two distinct valid operations for same account | Not merged by an overly broad key |
| DUP-19 | Replay from dead-letter/restore | Does not bypass current validity or re-grant authority |
| DUP-20 | Dedupe store fails or unreachable | Does not unconditionally run sensitive effects |

In DUP-20, an alternative mechanism relying on unique operation keys or conditional transitions may still protect business invariants if designed to do so. Tests must evaluate the actual mechanism, not assume any dedupe-cache error is permission to proceed.

## 16. Reporting, observation, and exercises

### 16.1. Reproducible reporting requirements

A report should include event identity, operation identity, consumer action, test tenant, schema/policy version, fault injection point, topology, delivery count, and committed effect count.

```text
CASE: DUP-09
FAULT: database commit succeeds, consumer stops before broker ACK
SCOPE: isolated recovery operation; one allowed finalization
TOPOLOGY: record actual broker, database and consumer instances
OBSERVATIONS:
  first delivery committed the operation
  broker redelivered the same stable event
  second handling did not change the sensitive snapshot
  completion and authorization-consumption counts stayed at one
EXTERNAL_EFFECTS: report notification/session-service checks separately
RESULT: fill PASS/FAIL from actual observations, not from this example
```

Do not put raw tokens, OTPs, passwords, or session cookies in reports. Event payloads may also hold sensitive references; store the minimum data needed for reproduction and restrict access accordingly.

Duplicate metrics are useful for spotting spikes, yet are not the sole oracle. Metrics can lag, drop, or aggregate across tests. Read data belonging to the exact namespace and operation to confirm effects.

After testing, stop test consumers/faults, remove barriers, and clean up only the test namespace. Never reset offsets, wipe the global inbox, or purge shared queues just to zero out counters.

### 16.2. Failure interpretation by impact

A concrete finding might state: "Two deliveries of the same event raced through two instances before inbox insert; the database wrote two grants with different IDs for the same operation, even though only one inbox row remained at the end."

Another finding: "After the inbox record expired beyond retention, replaying an old event created an extra session on an already COMPLETED recovery; business-state validation was missing on the replay branch."

Lost work must also be reported: "The consumer committed a DONE marker before mutating credentials and crashed in between; redelivery was ACKed as a duplicate yet the credential was never updated." That is a different failure from duplicated effects, though both stem from boundary placement.

### 16.3. Design exercises

**Exercise A — Two different identities.** Create two event IDs for the same recovery-completion operation. Explain why a unique inbox keyed by event ID is insufficient and choose an oracle proving only one sensitive effect occurred.

**Exercise B — Premature processed marker.** Design a fault after committing the dedupe marker but before the business write in an intentionally flawed implementation. Describe how the test detects lost work instead of merely observing zero duplicate effects.

**Exercise C — New session after recovery.** Define a cutoff/epoch policy, process old session revocation, and then create a new session. Redeliver the old event and prove revocation scope did not widen automatically.

**Exercise D — Replay after retention.** Let inbox retention expire in a test namespace, then replay a completed event. List the non-inbox constraints to observe to prove the request is not reopened.

**Exercise E — Spoofed event hijacking ID.** Send an unauthorized message before the valid one using the same ID. Propose observations proving the spoofed message neither blocks real work nor leaks the real event's outcome.

A duplicate event failure test achieves its goal when it both prevents extra applications of sensitive effects and guarantees incomplete valid work can still proceed after faults, within proper authority scopes and the recovery lifecycle.
