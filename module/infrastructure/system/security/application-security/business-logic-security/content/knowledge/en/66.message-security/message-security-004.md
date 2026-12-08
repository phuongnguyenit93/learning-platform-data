# Message ordering — Protecting message processing order

## 1. Message ordering can determine business correctness

A system can authenticate the sender, validate schemas, and deduplicate messages, yet still execute business logic incorrectly if messages are processed out of their before-and-after order.

Consider an order with the following event sequence:

~~~text
41. ShippingApproved
42. ShippingAuthorizationRevoked
43. OrderCancelled
~~~

If the warehouse receives `OrderCancelled` first, then receives the older `ShippingApproved` and writes the state as "approved for shipping," the system might ship a cancelled order. An attacker does not necessarily need to forge content; they can replay an old valid event, trigger retries, or exploit error-handling paths that skip a failed message.

**Message ordering** in business logic security is defining authoritative ordering relationships and protecting state transitions against out-of-order, late, missing, duplicate, or replayed messages.

The goal is not to force every message in the entire system through a single queue. The goal is to preserve order where business semantics require it, while verifying current conditions before critical effects.

### End-to-end scenario

The Order service manages shipping authorization for an order. The Warehouse service consumes events to update its read model and prepare fulfillment tasks.

Example rules:

1. Only ship if shipping authorization is still valid at the moment the system accepts starting execution.
2. Stale approval events must not restore revoked permissions or cancelled states.
3. Missing messages must not be skipped by manually advancing the cursor to "unblock the queue."
4. Replaying events to rebuild data must not generate additional shipments.
5. One order's sequence must not be confused with another order's or another tenant's sequence.

In this lesson, numbers 41, 42, and 43 are sequence numbers of the authoritative event stream for a single order—not timestamps, and not inherently equal to the business record's version.

## 2. Distinguishing transport order, processing order, and business order

### 2.1. A message delivered first may not finish first

A broker may preserve ordering within a certain scope, yet the application can still finish processing out of order:

~~~text
Consumer receives:    A → B
Worker starts:        A → B
Worker finishes:      B → A
Database commits:     B → A
~~~

Causes can include parallel workers, differing external call latencies, retries, or routing failed messages onto a separate track.

Therefore, clarify where ordering is guaranteed: at publish time, log append, consumer delivery, processing start, or effect commit. A property at one layer does not automatically carry over to the remaining layers.

### 2.2. Events and commands carry different semantics

| Message type | Meaning | Example | How to evaluate when arriving late |
| --- | --- | --- | --- |
| Event | Records a fact that occurred | Shipping authorization was approved at a point in time | Preserve historical meaning; do not assume it remains current authority |
| Command | Proposes performing an action | Start shipping this order | Check authorization, state, version, and expiration before accepting |
| Snapshot | Describes state at a defined milestone | Order state after sequence 43 | Verify source, consistency point, and cursor initialization |
| Notification | Informs a person or service | Order changed | Does not by itself grant authority to cause an effect |

An event named `ShippingApproved` proves an approval occurred if source and content are valid. It does not prove that the authorization has not been revoked by the time the consumer receives it.

A command sent early likewise has no indefinite right to execute if acceptance conditions have expired.

### 2.3. Global ordering is rarely a real requirement

Two independent orders can be processed in parallel. The ordering scope is typically an aggregate or business stream:

~~~text
(tenantId, aggregateType, aggregateId, streamEpoch)
~~~

For example, one order has its own sequence; another order can progress independently.

If an operation depends on multiple objects—such as order, payment, and inventory—model the coordination conditions explicitly. You cannot compare payment sequence 20 with order sequence 15 and conclude which happened first.

## 3. Threat model and business invariants

### 3.1. Ways ordering gets abused

A user or internal account could:

- Replay an approval event after a revocation event.
- Send an old command after the object has transitioned states.
- Issue concurrent requests so producers write an inconsistent sequence.
- Cause an important message to fail so later messages pass through an error-skip path.
- Emit a message with a huge sequence number to make the consumer skip ahead or allocate a massive buffer.
- Change partition keys or tenants to split events belonging to the same object.
- Use administrative replay operations to re-run already-completed effects.

Network faults, worker crashes, and operator mistakes can create the exact same conditions. Sound controls must handle both active attacks and ordinary failures.

### 3.2. Do not regress state due to stale data

For a projection that must apply the full stream in sequence:

~~~text
lastAppliedSequence only increases according to valid applied events.
Do not use an old event to overwrite a newer state.
~~~

However, this does not mean every late-arriving event is dropped. Some late facts still require accounting or adjustment. Distinguish unapplied historical events from already-applied events, and distinguish full-stream projections from additive or adjustment algorithms.

### 3.3. Do not skip prerequisites

If event N requires N-1 to be present, the consumer must not apply N simply because it arrived first. Missing items must be stored, awaited, fetched, or reconciled according to a workflow.

A failed message mid-stream must not turn into permission to continue executing steps that depend on it.

### 3.4. Ordering does not replace state checks

Even after processing 41, then 42, then 43 in order, a consumer might have transiently seen an "approved to ship" state at step 41. That is not enough to trigger an irreversible effect if the Order service has since cancelled the order.

There must be an action-acceptance point serialized with revocation or cancellation. Replicating historical order and authorizing effect execution are two separate concerns to protect.

### 3.5. Do not accept stream identities arbitrarily declared by senders

Sequence, tenant, aggregate ID, and epoch must be bound to an authenticated source and event-emission contract. A `sequence=999999` field in JSON is not proof that it is the latest version.

Consumers must enforce bounds on size, schema, and scope before allocating resources to a message. Do not allow an unauthorized source to spawn thousands of fake streams or unbounded buffers.

## 4. Designing proper identifiers and sequences

An internal envelope might contain:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt_order_0043",
  "eventType": "OrderCancelled",
  "producer": "order-service",
  "tenantId": "tenant_42",
  "aggregateType": "ORDER",
  "aggregateId": "order_781",
  "streamEpoch": "epoch_1",
  "streamSequence": 43,
  "aggregateVersion": 19,
  "occurredAt": "2026-11-22T03:15:00Z",
  "correlationId": "workflow_902",
  "causationId": "cmd_cancel_81"
}
~~~

The fields serve distinct purposes:

| Field | Purpose | Must not substitute for |
| --- | --- | --- |
| `eventId` | Identifies the same event on redelivery | Sequence or business authority |
| `streamSequence` | Order within a defined stream | Order of a different aggregate |
| `aggregateVersion` | Source state version per contract | Event count if one change can emit multiple events |
| `streamEpoch` | Distinguishes stream generations during controlled transitions | Automatic rule to discard all older sequences |
| `occurredAt` | Event timestamp per source | Reliable ordering counter |
| `correlationId` | Traces related workflow steps | Proof that prerequisites are met |
| `causationId` | Causal link per emission model | Authority to execute a new command |

### 4.1. Sequences must be allocated within the business transaction

If two producers can update the same order, sequence allocation must be serialized with state transitions via locks, versions, or an equivalent consistency mechanism.

A common pattern:

~~~text
Within the same transaction:
    Verify command and current state
    → Transition order state
    → Allocate stream sequence
    → Write event to outbox
    → Commit
~~~

An outbox prevents gaps between business commit and publish. The publisher can still redeliver or emit out of order if running concurrently without coordination; sequences help the consumer detect this rather than automatically making transport ordered.

Do not allocate sequences from an uncoordinated counter and assume there will never be gaps when transactions roll back. If the protocol requires gapless sequences, the source must guarantee them or explicitly define how gaps are interpreted.

### 4.2. One aggregate version may correspond to multiple events

A single transaction may mutate an aggregate once yet emit multiple events. If aggregate version is used as a contiguous sequence, the consumer may treat the second event as a duplicate and drop it.

An explicit contract is needed: per-event sequence, a pair of version and in-transaction index, or equivalent packaging. Never guess from field names.

### 4.3. Filtered streams do not necessarily have contiguous numbers

If a consumer only subscribes to `OrderCancelled`, it will not receive events 41 and 42. It must not be required to wait for every number in a stream it is not granted in full.

Options include receiving the full required stream, using a dedicated sequence for the filtered feed, receiving well-defined watermarks, or reading current state from the source. Choose up front in the design; do not turn every gap into a security error that stalls forever.

## 5. Consumer applying a full stream in order

This section assumes the consumer receives a full stream with contiguous sequences per contract. Filtered feeds must use an appropriate mechanism as noted earlier.

### 5.1. Minimum data

The consumer typically needs:

~~~text
StreamCursor:
    consumerName, tenantId, aggregateId, streamEpoch
    lastAppliedSequence, projectionVersion

Inbox:
    eventId, streamIdentity, streamSequence
    payloadFingerprint, processingState
    payload or durable reference to payload

GapRecord:
    streamIdentity, expectedSequence, firstObservedAt
    bufferedCount, recoveryState
~~~

Useful constraints include uniqueness by event ID within source scope and uniqueness by stream identity plus sequence. Define event ID scope rather than assuming all producers use globally unique IDs.

If the same sequence arrives with a different event ID or content, do not treat it as a normal redelivery. There may be a source bug, misrouting, or data tampering; halt progression on that stream and reconcile evidence.

### 5.2. Three sequence cases

Given `lastAppliedSequence = 40`:

| Received message | Classification | Handling |
| --- | --- | --- |
| Sequence 41 | Next item | Apply if identity, schema, and conditions are valid |
| Sequence 43 | Gap present | Buffer durably, locate 41 and 42; do not advance projection to 43 yet |
| Sequence 39 or 40 | Old or redelivery | Reconcile against applied evidence; do not overwrite newer state |

If an old message lacks identification evidence because inbox records were purged, handle per reconciliation and retention policy. Never automatically assume arbitrary content with a low sequence number is a valid duplicate.

### 5.3. Pseudocode for the transaction boundary

The following is Java-style pseudocode for updating a local projection without shipping goods or calling external systems.

~~~java
HandleResult handleOrderEvent(RawMessage raw) {
    VerifiedEvent event = ingress.verifySourceSchemaAndScope(raw);

    HandleResult result = transaction.execute(() -> {
        StreamCursor cursor = cursors.lockFor(event.streamIdentity());
        lineage.requireExpectedEpoch(cursor, event);

        // Deduplicate by event and detect same-sequence conflicts.
        InboxRecord record = inbox.receiveOrLoadAndVerify(event);

        if (record.isApplied()) {
            return HandleResult.alreadyApplied();
        }

        long expected = cursor.lastAppliedSequence() + 1;

        if (event.streamSequence() < expected) {
            return reconciliation.recordUnverifiedOldEvent(record, cursor);
        }

        if (event.streamSequence() > expected) {
            if (!gapPolicy.canBuffer(cursor, event)) {
                return quarantine.recordGapOverflow(record, cursor);
            }
            inbox.markBuffered(record);
            gaps.recordMissingRange(cursor, event);
            return HandleResult.durablyBuffered();
        }

        // Update data only within the same database transaction.
        projection.applyNext(event);
        inbox.markApplied(record);
        cursor.advanceTo(event.streamSequence());

        // Wake buffered-stream drainer after commit.
        outbox.append(DrainBufferedStreamRequested.forCursor(cursor));
        return HandleResult.applied();
    });

    // Acknowledge to broker only when the corresponding work is durably stored.
    return result;
}
~~~

Helpers must handle unique conflicts, locks, and concurrent records properly for the database. If a conflict is detected and the transaction rolls back, quarantine evidence or alerts must be persisted through an appropriate error-handling path; do not assume logs inside a rolled-back transaction survive.

Consumers must acknowledge a message only after applying it or handing off responsibility to a durable buffer, reconciliation queue, or quarantine store that has a continuation mechanism. Keeping messages only in RAM and acknowledging risks losing prerequisites on process crash.

### 5.4. "Received" differs from "applied"

Message 43 may already be stored in the inbox yet not applied. When 41 and 42 arrive, the drainer must proceed to process 43.

Do not use a single `seen=true` flag to skip any message already in the inbox. Distinguish at least the semantics of `RECEIVED`, `BUFFERED`, `APPLIED`, and `QUARANTINED` per the system model.

Similarly, broker acknowledgment does not mean a business effect has completed.

### 5.5. Cursor, projection, and inbox must stay consistent

If you update the projection and crash before saving the cursor, retries may re-apply it. If you advance the cursor before updating the projection, retries may skip unfinished work.

When data resides in the same database, place event application, inbox status, cursor, and related outbox records in the same transaction. Concurrent consumers on the same stream must be serialized via locks or conditional updates.

Bound how many events are drained in one batch so a large stream does not hold resources too long. After committing, continue in small batches from the current cursor.

## 6. Gaps, buffering, and stream recovery

### 6.1. Do not wait forever and do not skip sequences manually

When 43 arrives while waiting for 41, record the gap detection time, buffered message count, and recovery status.

Policy may:

1. Wait briefly within normal delivery latency.
2. Request the source to re-emit missing items or read from the authoritative log.
3. Once thresholds are exceeded, move the stream into a state needing intervention and raise an alert.
4. Keep independent streams progressing within resource limits.
5. Recover via controlled replay or snapshot.

Never edit `lastAppliedSequence = 42` just to let event 43 run. That action falsely asserts that 41 and 42 were processed without evidence.

### 6.2. Dead-lettering does not erase dependencies

If event 42 fails schema parsing and moves to a dead-letter queue, event 43 may still depend on it. Moving a bad message out of the queue does not fulfill its prerequisites.

Track which stream is blocked, who investigates, whether a decoder fix is possible, or how to fetch authoritative state. Never configure a blanket "skip poison message" option across all events in a strictly ordered workflow.

### 6.3. Bounding buffered resources

Buffers must be bounded by message count, total bytes, sequence distance, and wait age, with appropriate quotas per tenant or stream.

An event with a far-future sequence must not cause the consumer to allocate memory proportional to the entire gap. Record missing ranges compactly and quarantine items exceeding thresholds.

Apply backpressure or throttle problematic sources while preserving processing capacity for independent streams. Never let one broken order block every order across the system if business rules do not require global ordering.

### 6.4. Reinitializing from a snapshot

A snapshot used for recovery must specify:

- Trusted source and stream identity.
- Exact high-watermark corresponding to the state.
- Epoch and schema version.
- How snapshot and watermark consistency is ensured.
- How subsequent events after that point are resumed.

If state comes from one point in time while the watermark comes from another, the consumer may miss events absent from the state or apply events twice.

Loading a snapshot to rebuild a projection does not mean re-executing all historical side effects. Incomplete external obligations must be reconciled through dedicated effect records.

## 7. Correct order still requires action acceptance at the authoritative source

### 7.1. A historical projection is not a current license

Suppose the consumer buffered event 43 and is applying 41 to fill the gap. After step 41, the projection temporarily shows "approved for shipping."

If every transition into that projection state called the carrier, the system might ship an order that the source has already cancelled. Even before seeing 43, the consumer cannot prove no revocation has already committed at the source.

Therefore, never wire a historical replay step directly to an irreversible effect. An event may trigger a processing proposal; authority to cause the effect must be accepted against current conditions.

### 7.2. Serializing shipping acceptance with order cancellation

A design might place a `reserveDispatch` operation on the Order service:

~~~text
Within an authoritative transaction:
    Lock or verify order version
    → Check shipping authorization is still valid
    → Check not cancelled, and no existing dispatch for the same entitlement
    → Create unique reservation/effect intent
    → Transition to DISPATCH_RESERVED
    → Write outbox
    → Commit
~~~

A command generated from an older approval can carry an expected version. If the source has revoked or cancelled, the command no longer satisfies conditions and must be rejected or re-evaluated.

Both cancellation and dispatch acceptance must obey the same consistency boundary. When both run concurrently:

- If cancellation commits first, the dispatch reservation must fail.
- If the dispatch reservation commits first, a subsequent cancellation request must follow stage-specific policy, such as `CANCEL_REQUESTED`, halting dispatch, or controlled compensation.

Never promise that state changes after an external command has been sent will instantaneously revoke every effect. Define the point of no return and what "cancellation succeeded" means clearly.

### 7.3. Do not hold transactions across network calls to simulate atomicity

Reservations and outbox entries can commit locally; workers then call the carrier using a stable effect key. Never hold database locks across a network call and treat it as a joint transaction with an external system.

If the call times out after possibly creating a shipment, treat the outcome as unknown and reconcile. Do not create a new reservation or effect key simply because a message was redelivered.

### 7.4. Expired status must be checked at the point of use

For time-limited access or entitlements, enforce expiration on the server before accepting usage. A delayed expiration event must not extend access merely because a projection has not caught up yet.

Event ordering helps synchronize state; necessary protective checks must still reside where entitlement consumption is decided.

## 8. Causal relationships across multiple aggregates

The Payment service may emit `PaymentCaptured`, while the Order service manages shipping eligibility. Both streams have independent sequences.

Do not solve this by merging timestamps from both services and sorting them. Define explicit evidence and coordination conditions, such as:

~~~text
Allow transitioning order to READY_TO_SHIP when:
    payment is verified for the right order, tenant, and currency
    AND amount satisfies policy
    AND inventory is validly reserved if required by business rules
    AND order has not been cancelled
    AND approval decision remains valid
~~~

The Order service can store evidence references and use a saga or workflow with explicit states. Early-arriving messages are stored pending or re-evaluated once prerequisites appear.

`correlationId` only helps locate related messages. It does not prove a payment belongs to the right customer, covers the right amount, or has not been reversed.

When a late event invalidates an earlier conclusion, transition state or run authorized compensating workflows. Never erase old facts to make history look as if it had always arrived in order.

## 9. Choosing an ordering strategy based on data semantics

Not every consumer needs the same algorithm.

| Strategy | Appropriate when | Conditions to uphold |
| --- | --- | --- |
| Contiguous stream application | State transitions depend on order and consumer gets the full stream | Contract sequences, gap buffering, transactional cursor |
| Latest-snapshot acceptance | Only complete current state is needed | Authoritative version, self-contained snapshot, no dropped standalone obligations |
| Commutative updates | Outcome is order-independent across valid elements | Each element has a deduplication ID; related invariants are also protected |
| Command with expected version | Authoritative source decides a state transition | Verify authorization, version, preconditions, and idempotency within one boundary |
| Prerequisite-waiting workflow | Process depends on multiple independent streams | Object-matched evidence, waiting states, timeouts, and explicit compensation |

### 9.1. When can stale updates be dropped?

If each message is a complete snapshot of a display profile, carries a monotonically increasing version from the source, and contains no standalone side-effect obligation, the consumer may keep only the latest snapshot.

This differs from delta events such as "subtract 100 units" followed by "add 20 units." Dropping an older event just because a higher version was seen can corrupt balances.

Deletion tombstones also require corresponding version semantics. A late-arriving stale snapshot must never resurrect a deleted object or revoked permission.

### 9.2. Commutativity does not mean dropping all controls

Summing independent entries may be order-independent, yet you still must prevent double-counting. If business rules forbid negative balances or enforce point-in-time limits, the fact that final additions commute is not enough to skip sequential checks where transactions are accepted.

Use this strategy only when you can clearly explain what is order-independent and which invariants are enforced at other layers.

### 9.3. Do not use timestamps as the default tie-breaker

Clocks across machines can skew. An event may be created earlier yet published later, or record a fact late that occurred earlier. Clients can also self-declare timestamps.

Separate occurrence time, source recording time, and consumer receipt time. "Highest timestamp wins" is valid only when it is an explicitly designed data policy backed by trustworthy clocks.

Never use receipt time as the order of approvals, revocations, or ledger postings.

### 9.4. Old events can still be facts requiring processing

A late-confirmed payment result can still create a reconciliation obligation. Do not discard it merely because it exceeded a TTL intended for action-requesting commands.

Command deadlines can limit when execution is accepted. Retention and handling of historical events must be designed separately. If a late fact triggers an adjustment, use an audited adjustment workflow instead of trying to splice it into the past and replay every effect.

## 10. Routing, parallelism, and stream generations

### 10.1. Keep the same object within the same coordination domain

Routing keys generally need to be derived from stable identifiers such as tenant and aggregate. Users must not be allowed to arbitrarily change routing keys to send two events of the same order down uncoordinated paths.

Check the relationship between routing metadata and the envelope. A `producer` field in JSON does not replace connection identity or source authentication mechanisms.

When relying on broker guarantees, understand their actual scope: producer settings, partitions, consumer delivery semantics, and behavior during retries or rebalancing. Never infer "same topic" means global ordering.

### 10.2. Sequential within a stream, parallel across streams

Multiple orders can be distributed across many workers while allowing only one worker to update a given order's cursor at a time.

In-memory locks only protect within a single process. If multiple machines can process a stream, use locks, versions, or coordination at an authoritative store.

When an old worker continues after its lease expires, fencing tokens or conditional updates prevent stale writes at the verifying store. If external calls are made, control external effects separately; internal ordering does not stop a request already sent.

### 10.3. Epochs are not a button to wipe history

A migration may change numbering or switch emitters. If sequences restart, generation identifiers and an authoritative transition process are required.

The consumer must not accept a new epoch simply because a message has a newer timestamp. It must know which generations are permitted, initial state, handoff watermarks, and how in-flight older messages are handled.

Late records from an older epoch must not overwrite state in a newer epoch. Nor may a new epoch be used to re-run entitlements or transactions that already caused effects; business keys may need to persist across multiple technical generations.

### 10.4. Retention and recovery affect ordering evidence

If the inbox, source log, or cursor are purged out of sync, the consumer may lose the ability to distinguish duplicates from unprocessed events.

Retention policies must align with replay windows, reconciliation, and recovery timeframes. Minimal evidence or trusted snapshots may be kept, but never purge the final layer proving an effect already executed.

After restoring an old backup, never assume a low cursor means subsequent effects have not happened. External systems may already have completed shipments or payments. Reconcile effect records and downstream evidence before allowing replay to trigger effects.

## 11. Logic-attack test scenarios

Tests should control delivery order, commit timing, retries, gaps, and state at the authoritative source.

| Scenario | Trigger | Outcome to prove |
| --- | --- | --- |
| Revocation arrives before approval | Deliver 42 then 41 in full stream | Stale approval does not restore current permission |
| Cancellation arrives before missing events | Deliver 43, 41, 42 | Properly buffered and drained; no dispatch created from intermediate historical state |
| Duplicate event | Redeliver same event ID and content | Projection or effect not applied again |
| Same sequence, different content | Emit two conflicting events for same slot | Stream quarantined or halted; neither chosen arbitrarily |
| Sequence far ahead | Send number much larger than cursor | Cursor does not jump and buffer does not grow unbounded |
| Missing mid-stream event | Hold 42 while delivering 43 | Dependent flow waits and recovers; prerequisite not assumed complete |
| Mid-stream event dead-lettered | Make 42 fail schema validation | 43 cannot bypass dependency via blanket skip option |
| Filtered feed receives subset of events | Do not subscribe to 41 and 42 | Contiguous algorithm not misapplied; proper feed mechanism used |
| Two consumers on same stream | Both read cursor 40 concurrently | Only one valid update; cursor and projection stay aligned |
| Parallel completion out of order | Let 42 finish before 41 | Commit controls prevent out-of-order application |
| Crash mid-update | Stop after updating projection before cursor | Transaction keeps all or rolls back; retry does not double-apply |
| Crash after saving buffer | Acknowledge then kill process | Durable buffer survives and processing continues |
| Replay to rebuild projection | Replay full history in recovery environment | Rebuild does not re-send shipping or payment commands |
| Command using old approval | Source cancelled while consumer lags | Source rejects reservation based on current state or version |
| Cancel races with dispatch acceptance | Two requests enter acceptance boundary concurrently | Outcome follows commit order and effect-point policy |
| Multiple aggregates | Payment arrives before Order or vice versa | Workflow verifies prerequisites; never compares cross-domain sequences |
| Altered tenant or routing key | Envelope and route mismatch | Does not update out-of-scope stream or create spoofed privileged stream |
| Old-epoch event | Redelivered after generation switch | Does not regress state or recreate entitlements |
| Unauthorized new epoch | Send arbitrary epoch to reset cursor | Blocked per authoritative lineage |
| Skewed timestamp | Feed old event with larger timestamp | Does not win solely via timestamp |
| Late-arriving financial fact | Valid fact past typical command deadline | Properly reconciled per obligation; not dropped by misapplied TTL |
| Inconsistent snapshot | State and watermark misaligned | Rejected as a trusted initialization point |
| Old DB restore | Cursor lower than already-executed external effects | No blind replay; reconciliation runs before effects |
| One stalled stream | Introduce long gap on one order | Does not exhaust resources or block independent streams |

Transaction and concurrency tests must use the system's real database. Transport simulators should allow redelivery, reordering, delays, and fault injection at deterministic points.

After each scenario, inspect cursor, inbox, buffer, projection, source state, and actual effect count. A correct final projection is insufficient if the system shipped once erroneously along the way.

## 12. Observability and handling out-of-order streams

### 12.1. Useful metrics

Track at least the following groups:

- Count of out-of-order deliveries, redeliveries, and identity conflicts.
- Count of streams currently with gaps, oldest gap age, and buffered item count.
- Time from event receipt to application, by tenant and business type.
- Count of messages needing reconciliation, quarantined, or in dead-letter queues.
- Count of commands rejected due to stale version or revoked permissions.
- Count of epoch switches, snapshot loads, and administrative replays.
- Discrepancies between source state, projections, and external effects.

Many out-of-order messages do not by themselves prove an attack; they can be normal transport behavior. Conversely, same-sequence content conflicts or repeated attempts to reset epochs warrant risk-based investigation.

Logs must correlate verified source, tenant, aggregate, epoch, sequence, event ID, correlation ID, and handling decision. Do not log tokens or unnecessary sensitive data.

### 12.2. Controlled recovery workflow

When a stream is blocked or shows signs of misordering:

1. Identify the exact stream and blast radius; restrict risky actions on that stream if needed.
2. Verify the feed contract: full or filtered, and how sequences are allocated.
3. Inspect source logs, outbox, broker, inbox, and dead-letter queues for missing items or conflicts.
4. Verify current state and existing effects, especially in external systems.
5. Replay missing items or load a consistent snapshot via an authorized workflow.
6. Resume draining with the same sequence and invariant checks as the normal path.
7. Record the operator, reason, recovery point, and outcome evidence.

Never manually edit cursors just to turn dashboards green. If skipping data is permitted by business policy, there must be a documented decision, an explanation of the resulting state, and handling of related obligations. It is no longer a harmless technical edit.

## 13. Walking through the 43 → 41 → 42 example

Suppose the projection is at sequence 40, while the Order service has already committed order cancellation at 43.

1. The consumer receives 43, authenticates the source, and persists it as `BUFFERED`. Cursor remains 40.
2. The consumer receives 41, applies it to the projection in a transaction, and advances the cursor to 41.
3. If this step generates a shipping-preparation proposal, that proposal must go through the authoritative acceptance source. Since Order service has already cancelled, it denies the reservation.
4. The consumer receives 42, applies the revocation, and advances the cursor to 42.
5. The drainer picks up buffered 43, applies the cancellation, and advances the cursor to 43.
6. A later duplicate of 41 is reconciled as an already-applied event; it does not overwrite the cancelled state.
7. A subsequent projection rebuild also generates no additional shipping commands.

The defense combines two layers: the projection advances per the stream's contract, while new effects are accepted only when current conditions permit. Ordering, idempotency, object-level authorization, and state machines work together so a message valid in the past never becomes permission to do the wrong business action in the present.
