# Recovery event ordering: preserving order in account recovery flows

## 1. Why is event ordering a security issue?

A recovery flow can pass through many components: intake, challenge issuance, message delivery, evidence verification, approval, credential changes, and session control. Components often communicate via events to reduce coupling and process asynchronously.

However, events can arrive late, be redelivered, be processed concurrently, or appear at consumers in an order different from business changes. If a consumer treats “the message just received” as “the latest state”, old evidence could be used after the flow was canceled.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may lose a password, MFA, passkey, or authentication device. **Recovery event ordering** is defining and preserving the before-and-after relationships necessary for components to interpret the recovery process accurately while preventing stale tasks from overriding current security decisions.

For example, challenge C1 is replaced by C2. A late verification event for C1 must not make C1 valid again. Similarly, an approval event arriving after the flow was canceled must not allow removing MFA.

Two requirements must be distinguished:

```text
Read history accurately:
  Understand changes that occurred per the business source's contract.

Execute current actions accurately:
  Only produce side effects when authority, evidence, and current state still permit.
```

A consumer that builds history accurately can still cause harm if it reacts to every historical event by resending emails or re-executing resets.

## 2. Different types of ordering

| Order type | Question it answers | Limitations |
| --- | --- | --- |
| Business order | Which change was accepted earlier on the same object? | Depends on the authoritative write gate |
| Commit order | Which transaction was durably stored first in a defined scope? | Does not create a shared order across databases |
| Publish order | Which record did the producer or relay send first? | Can differ from commit order with multiple publishers |
| Broker order | Which record comes first within the same partition or guaranteed group? | Does not necessarily span all partitions, topics, and regions |
| Receive order | Which message did the consumer read first? | Does not guarantee tasks finish in that order |
| Completion order | Which task or external call finished first? | Easily inverted by thread pools, retries, or timeouts |
| Causal relationship | Which event or decision was a precondition for a later action? | Cannot be fully inferred from timestamps alone |

A consumer reading E1 then E2 and handing them to two independent threads can finish E2 before E1. Preserving read order is insufficient if updates to the same state are not serialized or version-checked.

`occurredAt`, `publishedAt`, and `receivedAt` help explain latency, but do not replace business sequence numbers. Clocks can drift, two events can share the same time resolution, and redelivery can happen long after origination.

Unique event IDs also do not imply ordering by default. A UUID or time-prefixed ID can help lookup, but may only be used for business ordering if the contract genuinely guarantees that within the required scope.

## 3. Choosing ordering scope by what invariant needs protection

Not every platform event needs a global total order. Choose serialization units based on business invariants.

| Invariant to protect | Scope likely needed |
| --- | --- |
| A flow does not revert from canceled back to awaiting verification | Tenant and recovery ID |
| Old challenge does not replace new challenge | Flow, challenge ID, and generation |
| Two flows for the same account do not share one reset authority | Authentication subject and concurrency control at credential change gate |
| Old sessions do not become valid again after revocation | Subject or session scope plus security epoch |
| Tenant A staff cannot act on B's identity | Tenant scope, authority, and authorized resources |

For example, a stream key can be used:

```text
streamId = (tenantId, recoveryId)
```

This key helps order changes within one flow. It does not by itself resolve the same principal having two concurrent recovery flows. The credential-changing gate still needs to check credential version, operation ID, or a concurrency rule tailored to that principal.

A platform-wide principal may belong to multiple tenants. Sequence numbers in tenant A's flow do not grant A authority to change passwords globally, and cannot be compared directly with sequence numbers of a flow in B to pick a “winner”. The authoritative authentication source must enforce global constraints.

## 4. Contract for a versioned stream

This lesson uses one business stream per recovery flow. The illustrative convention is **each accepted state transition emits exactly one stream event**, and `streamVersion` increments contiguously from the prior version.

```json
{
  "eventId": "event_71cd",
  "eventType": "recovery.challenge.verified",
  "schemaVersion": 1,
  "producer": "recovery-service",
  "tenantId": "tenant_a",
  "streamId": "recovery_284b",
  "streamVersion": 33,
  "occurredAt": "2026-11-24T04:00:00Z",
  "correlationId": "correlation_781e",
  "causationId": "command_verify_19ac",
  "data": {
    "challengeId": "challenge_c2",
    "challengeGeneration": 2,
    "purpose": "MFA_RECOVERY",
    "decisionReference": "decision_417c"
  }
}
```

This is a self-proposed contract to explain the mechanism, not a mandatory standard schema for every product. The payload contains no tokens, OTPs, backup codes, cookies, or raw verification documents.

| Field | Purpose | Must not be inferred |
| --- | --- | --- |
| `eventId` | Identifies the same logical event on redelivery | Newer ID always has higher authority |
| `streamId` and `tenantId` | Defines ordering scope | Stream ID grants read or reset permission |
| `streamVersion` | Contiguous order per this stream's contract | Comparable against version of a different stream |
| `schemaVersion` | Version of message representation | Business occurrence order |
| `challengeGeneration` | Distinguishes challenge generations | Always equals `streamVersion` |
| `causationId` | Links to recorded cause | Proves all causal conditions were met on its own |
| `decisionReference` | References a business decision | That the decision remains valid forever |
| `occurredAt` | Records business time | Sole basis for overwriting state |

If one state transition emits multiple events, do not arbitrarily assign the same version while still requiring consumers to receive one event per version. Use a dedicated per-event sequence or `(aggregateVersion, eventIndex)` with a complete contract. Consumers must know how many records to expect and when a transition is considered fully received.

A stream filtered by event type can also become non-contiguous. A consumer subscribing only to `ChallengeVerified` cannot demand every version number appear. Algorithms waiting for the next consecutive version apply only when the consumer is guaranteed the full stream or has a corresponding baseline and gap-filling protocol.

## 5. Assigning sequence numbers at the authoritative write source

Versions must be assigned atomically with business changes. Do not compute `MAX(version) + 1` outside a transaction or let each instance increment an in-memory counter.

A conceptual transaction might execute:

```text
BEGIN
  Load recovery in the right tenant at version V.
  Verify command, evidence, state, purpose, and current authority.
  Update state conditionally while version is still V.
  Assign new version V + 1.
  Write event with streamVersion V + 1 to the outbox.
COMMIT
```

If two concurrent commands both read V, locking or optimistic concurrency must ensure they do not accept two conflicting transitions. The losing command must reload state and re-evaluate, rather than merely grabbing the next number and continuing its intended action.

A unique constraint on `(tenant_id, stream_id, stream_version)` helps detect two events contending for the same slot. It complements serializing updates; a unique constraint alone without business checks can still accept a wrong action at another version.

[AWS Prescriptive Guidance on transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) describes writing business changes and outbox records in one transaction and notes ordering and duplicate delivery concerns. Applied to the example, a rollback must prevent both the recovery change and its event from appearing as a succeeded outcome.

An outbox does not automatically make all relays publish in version order. If worker A is sending V=33 while worker B sends V=34 faster, the broker can still receive 34 before 33. You can serialize relays per stream or let consumers detect gaps; state the chosen option and its limits explicitly instead of just saying “we used an outbox”.

## 6. Within what scope do brokers support ordering?

With Kafka, for example, you can use a record key based on tenant and recovery so events of the same flow go to the same partition under an agreed partitioning strategy. [Apache Kafka: Introduction](https://kafka.apache.org/41/getting-started/introduction/) describes read order within the same topic-partition following write order into that partition.

This does not create business ordering if the relay already sent out of order before the broker received it. Nor does it create shared ordering across two topics, two partitions, or a call to an external session service.

Design points to decide include:

- Which producers have authority to write the stream and follow the same partition selection rule.
- How relays coordinate when reading the outbox concurrently.
- How consumers preserve completion order for the same key when running in parallel.
- How rebalances, retries, and in-flight tasks are handled after partition ownership changes.
- How constraints are preserved when changing partition counts, hashing strategies, or topics.

Changing key mapping can put old and new events of the same flow into two partitions during transition. Plan drains, barriers, or consumer version mechanisms sufficient to handle it; do not assume a key stays in the same place across all infrastructure changes.

Keeping per-flow ordering allows different flows to run in parallel. There is no need to halt recovery for all tenants merely because one stream is missing an event.

## 7. Out-of-order event example

Suppose a consumer already has a valid baseline up to version 30. The business source accepts the following sequence:

| Version | Event | Meaning in example |
| --- | --- | --- |
| 31 | `ChallengeIssued(C1, generation=1)` | C1 awaiting evidence |
| 32 | `ChallengeReplaced(C1, C2, generation=2)` | Replaced C1 and issued C2 in the same transition |
| 33 | `ChallengeVerified(C2)` | Evidence for C2 accepted |
| 34 | `RecoveryCancelled` | Flow canceled before non-cancelable credential change step |

The example policy allows cancellation after verification if the non-cancelable credential change step has not started per contract. Event 32 contains enough data to describe the challenge-replacement transition; there is no gap between “drop C1” and “not yet created C2” hidden under the same version.

The consumer receives in order:

```text
34 -> 32 -> 33 -> 31 -> 33 (redelivered)
```

With a “last arrived overwrites prior” approach, the final state could become `CHALLENGE_VERIFIED`, even though the business source canceled the flow. If advancing the cursor to 34 immediately upon seeing it and dropping all smaller events, a consumer building incremental history also loses necessary transitions.

For a projection needing complete history, the consumer can hold 34, 32, and 33 in pending state. Upon receiving 31, it applies 31, 32, 33, 34 in order, then recognizes the redelivery of 33 needs no further application.

While the projection lags, the reset gate must still read or check the authoritative authority source and see the flow was canceled. Do not let history-building lag delay the effectiveness of authority revocation.

## 8. Consumer: separating received, pending, and applied

A consumer needing a contiguous stream can store separately:

```text
projection_cursor
  consumer_name, tenant_id, stream_id, last_applied_version

consumer_event
  consumer_name, tenant_id, stream_id, event_id, stream_version
  payload_identity, processing_state
  processing_state = PENDING | APPLIED | QUARANTINED

recovery_projection
  tenant_id, stream_id, projected_state, projected_version
```

`payload_identity` is information for comparing events under a stable, schema-aware rule. If using digests, define canonicalization; do not arbitrarily compare raw JSON strings whose property order may differ.

Conceptual algorithm for a projection-building consumer:

```text
1. Verify emitter, read permission, tenant, schema, and event structure.

2. Inside a local transaction, lock the cursor for the exact consumer and stream.

3. If the same event ID already exists:
     Compare identity and content per contract.
     If APPLIED: do not apply again.
     If PENDING: keep eligible to apply once gaps close.
     If conflicting: quarantine and report integrity error.

4. If version > lastApplied + 1:
     Persist PENDING durably with an appropriate unique constraint.
     Do not advance cursor past missing versions.

5. If version = lastApplied + 1:
     Validate state transition per projection contract.
     Update projection, mark APPLIED, and advance cursor in the same transaction.
     Continue with consecutive existing PENDING events within processing bounds.

6. If version <= lastApplied:
     Do not overwrite projection with stale state.
     Classify as stale, duplicate, or conflict based on stored history
     and verified baseline.

7. Commit persisted data before ACKing or committing the corresponding offset.
```

An event saved as `PENDING` has not yet been executed in business terms. Do not use a `processed_event` table with only a boolean true flag that permanently skips an event waiting on a prior version.

If ACKing after saving pending, the pending store and cursor must have durability and proper recovery; they are no longer disposable caches. If checkpointing by shared partition offset, only commit past records that have been durably saved or handled safely per the consumer's strategy, avoiding dropping an unfinished task.

Cursor locking must also cover initial cursor creation. Two workers must not simultaneously create inconsistent initial states. New consumers need a clearly defined baseline; do not default to version 0 if the source only retains history starting from version 100.

## 9. Java example: classifying event position

The snippet below only illustrates distinguishing old versions, next versions, and gaps within the same stream. It is not a full consumer and does not replace transactions or authorization.

```java
import java.util.Objects;
import java.util.UUID;

record RecoveryStream(UUID tenantId, UUID recoveryId) {
    RecoveryStream {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(recoveryId, "recoveryId");
    }
}

enum EventPosition {
    BEHIND_OR_DUPLICATE,
    NEXT,
    GAP
}

final class RecoveryEventOrder {
    static EventPosition classify(
            RecoveryStream expectedStream,
            RecoveryStream eventStream,
            long lastAppliedVersion,
            long eventVersion) {

        Objects.requireNonNull(expectedStream, "expectedStream");
        Objects.requireNonNull(eventStream, "eventStream");

        if (!expectedStream.equals(eventStream)) {
            throw new IllegalArgumentException("Different recovery stream");
        }
        if (lastAppliedVersion < 0 || eventVersion < 1) {
            throw new IllegalArgumentException("Invalid stream version");
        }
        if (eventVersion <= lastAppliedVersion) {
            return EventPosition.BEHIND_OR_DUPLICATE;
        }
        if (eventVersion == lastAppliedVersion + 1) {
            return EventPosition.NEXT;
        }
        return EventPosition.GAP;
    }
}
```

With `lastAppliedVersion=30`, version 31 is `NEXT`, and version 34 is `GAP`. After applying up to 34, version 33 falls under `BEHIND_OR_DUPLICATE`.

The last result name intentionally avoids asserting “duplicate”. Two different events sharing a version can indicate a source bug or spoofing. Consumers must compare stored event ID, source, and content; comparing version numbers alone only tells us not to overwrite current state with that entry.

Tenant checking here compares values between two objects. `expectedStream` must still come from a server-authorized scope; if both come from client declarations, comparing them proves no access permission.

## 10. Handling gaps and poison messages

A gap does not necessarily prove an event was lost. Causes may include relay lag, retries routed to another topic, missing event-type subscriptions, unreadable schemas, or history past retention.

Do not buffer pending events unboundedly in memory. Cap event count, data size, version distance, and wait time per stream and globally. An untrusted source sending an enormous `streamVersion` must not make the system allocate memory to materialize every missing slot.

Recovery paths can include:

- Reading the missing event range from an authorized historical source.
- Asking the relay to check unpublished records or uncertain send results.
- Fixing schemas or subscription configs, then re-feeding events per procedure.
- Fetching an authoritative snapshot if the goal is solely a current-state projection.
- Quarantining the broken stream while allowing independent streams to keep processing.

Do not arbitrarily skip version 32 just to let 33 run if the projection needs every transition. If event 32 involved replacing a challenge or revoking authority, skipping it can corrupt interpretation of later events.

A consumer keeping only current state may use a different strategy: snapshots instead of replaying every event. Snapshots must hold state and version from one consistent read, belonging to the right tenant and authoritative source. Installing a snapshot also needs concurrency protection so an old snapshot does not overwrite state that has progressed further.

Installing a snapshot up to version 34 does not mean side effects from 31 to 34 were executed. Email delivery, credential changes, or session revocations must have their own operation ledgers and outcomes.

## 11. Ordering across recovery, credentials, and sessions

Services may own separate streams. `recoveryVersion=34`, `credentialVersion=12`, and `sessionEpoch=18` are not three numbers in a shared sequence. You cannot take the highest number to conclude which task finished first.

An illustrative dependency chain:

```mermaid
flowchart LR
    A[Recovery decision accepted] --> B[Credential change command with operation ID]
    B --> C[Credential changed at authoritative source]
    C --> D[Apply session policy for new security epoch]
    D --> E[Confirm completion conditions per policy]
```

Each arrow is a business condition requiring confirmation, not just a desired order on a dashboard. Decisions can carry recovery ID, challenge generation, action scope, approved plan version or digest, and execution deadline.

The credential service must check that the operation is still permitted and handle deduplication right where credentials change. An approval event emitted in order can still arrive after authority expired or was revoked.

Checking authority at the recovery service and calling credentials remotely creates a race window if revocation and execution reside in two independent transactions. For sensitive tasks, use a decision point capable of serializing execution authority against revocation, or a claim/commit protocol with explicit state and outcomes. Merely “re-reading before calling” does not eliminate distributed races.

If an operation has begun a step that cannot be canceled per contract, a cancellation request may need to transition to awaiting results or post-action remediation. Do not return `CANCELLED` meaning “certainly no credentials changed” when another service can still commit the received task.

For sessions, a revocation epoch only takes effect when session verification actually enforces it. If gateways use stale caches, emitting `SessionsRevocationRequested` does not prove all old sessions were rejected. Contracts must state how epochs are checked, delay bounds, and conditions allowing completion reporting.

Services can coordinate via operation IDs and receipts indicating durably saved results. `correlationId` aids tracing, but multiple logs sharing a correlation ID do not replace business receipts or proof of current authority.

## 12. Monotonic rules and their boundaries

Some security data can be designed to move in only one direction, simplifying stale-event handling. For example, a security epoch for the right subject and authority must not decrease when receiving old notices again.

```text
localRevocationEpoch = max(localRevocationEpoch, incomingEpoch)
```

This formula only fits when epochs belong to one authoritative numeric domain, the event source is authenticated, and semantics are genuinely an increasing revocation watermark. It does not replace session verification and is unsuitable for merging two independent epoch domains.

Do not apply the same formula to all recovery states. `CANCELLED`, `VERIFIED`, and `COMPLETED` are business states, not numbers that can be ranked and maxed. State transitions must be governed by the state machine and current authority.

Other useful constraints include:

| Constraint | Meaning |
| --- | --- |
| Superseded challenge cannot regain validity from old event | Challenge generation must match current data upon verification |
| Consumed single-use authority cannot be reissued by replay | Consumption is persisted and concurrency-protected at the execution gate |
| Revoked policy cannot be restored merely by redelivered approval | Historical event does not alter current decision |
| Projection does not regress version on stale delivery | State and cursor updates are conditional and consistent |

These constraints must be enforced at the service owning business logic. A read-model table can support UIs, but should not be the sole source granting reset authority if it has uncontrolled lag.

## 13. Multi-region, failover, and stale write authority

With multiple regions or writers, per-region counters can produce two events with the same version but different contents. Using timestamps to pick a winner does not solve cases where both already caused side effects.

Decide who holds write authority for a stream at a given time and under what conditions ownership transfers. Use storage with appropriate consistency guarantees or a fenced ownership protocol enforced at the write target.

A `writerTerm` can help identify writer generations, but only has value when the database or execution gate rejects writers that lost authority. Putting `writerTerm` into JSON while still letting old writers commit provides no fencing.

During failover, do not reset stream versions to 1 and implicitly treat old events as belonging to a different flow. If the model has stream incarnations or new write epochs, contracts and consumers must explicitly define the relationship with prior history.

While write authority or current state cannot be established for a sensitive authorization task, hold or reject the task per policy. Do not increase availability by letting one region accept resets from approval data that may have been revoked in the other region.

## 14. Replay and operations must not revive stale authority

Replaying to rebuild projections means re-reading historical facts. Replaying to re-execute actions is a different business decision.

History-building consumers may need to apply old `ChallengeIssued` events to display a timeline. Delivery consumers must check current challenges and lifetimes; they must not resend expired tokens merely because events are being read during a data rebuild.

Separate permissions and replay paths for projections from side-effecting consumers. Operational tasks must specify target, tenant scope, stream, baseline version, and result reconciliation. There is no “replay all” button implicitly authorized to re-reset all accounts.

DLQs can break ordering: event 32 is quarantined while 33 keeps going to consumers. Reintroducing 32 must coordinate with pending items and cursors; do not arbitrarily push a copy into the topic and consider the stream healed.

Useful metrics include gap age, waiting streams, received-but-unapplied versions, version conflict errors, and session policy enforcement latency. Do not look solely at consumer lag and conclude security state is synchronized.

Audit logs can keep event ID, tenant, recovery ID, version, generation, consumer type, and skip/quarantine reason. Do not add tokens, OTPs, or secret payloads to logs when investigating ordering issues. These identifiers also need appropriate access control, retention, and lookup controls.

## 15. End-to-end walkthrough and target outcomes

Linh loses her MFA device. The system opens a recovery flow and issues C1. After re-issuance conditions are accepted, C2 replaces C1. Linh proves control of C2, then notices anomalies in the initial request and cancels the flow before credential change.

The business source saves changes as versions 31 through 34. Relays and consumers hit network errors, so the read model receives 34 first, then 32, 33, and finally 31. The read model holds events missing predecessors, then reconstructs exact history and ends in `CANCELLED`.

While the read model lags, the credential service does not use a “verified” UI row to remove MFA. The execution gate checks authoritative authority and rejects the canceled flow's operation under the active execution protocol.

A late C1 delivery job also does not reactivate C1. The verification service checks challenge generation, state, lifetime, purpose, and attempt limits. A late-arriving email is only a delivery issue; it does not recreate valid evidence.

If there is another recovery flow for the same principal, the credential gate resolves contention at the authentication-subject scope. It does not treat a higher version of an arbitrary recovery stream as the winning authority.

| Fragile design | Consequence | Handling principle |
| --- | --- | --- |
| Last-arriving event always wins | Canceled flow reverts to verified | Apply per version contract and authoritative state |
| Larger timestamp means newer decision | Clock skew flips decisions | Use scoped ordering with explicit causal relationships |
| Advance cursor immediately on high version | Drops intermediate changes | Hold pending or use purpose-built snapshots |
| Mark PENDING as processed | Events never apply once gaps fill | Separate receive, wait, apply, and quarantine |
| Ordered broker means thread pool is ordered | Later task finishes before earlier task | Serialize by key or check concurrency at write site |
| Two streams have comparable versions | Picks wrong authority across services or tenants | Use operation, dependencies, and scoped authority |
| Snapshot proves all side effects done | Reports completed while credentials or sessions unhandled | Reconcile operations and receipts separately |
| History replay allowed to re-trigger all effects | Sends old codes or re-executes resets | Separate projections from live business execution |

Good ordering helps components tell the same history. Recovery safety further requires every sensitive action to verify current authority, exact evidence generation, and account scope right where data actually changes or sessions are accepted.
