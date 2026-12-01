# Reconciliation and Recovery When a Segment of the Change Stream Is Lost

A reservation system stores primary data in NoSQL while maintaining a search index and summary tables via **Change Data Capture (CDC)**. Whenever a booking is created, updated, or deleted, an event stream notifies consumers to update derived datasets. For months, the pipeline runs smoothly. Then a worker crashes while processing event 104. When the worker restarts, change-stream retention has expired for part of the outage window. The consumer resumes seeing event 110 while **missing events 105–109**.

If the system blindly continues with event 110, the search index may miss bookings, revenue figures become wrong, and deleted records keep appearing. Worse still, the CDC dashboard flips back to “running” even though derived data has **drifted from the source**.

This lesson belongs to **Database No SQL → Events and CDC**, focusing on two operational capabilities that complement CDC:

1. **Reconciliation:** determining whether derived datasets still accurately reflect the authoritative source within the committed scope and consistency level.
2. **Gap recovery:** detecting an invalid recovery cursor; choosing between replay, targeted backfill, or snapshot-based projection rebuilds; catching up with live events; and verifying accuracy before exposing results.

A reliable design asks not just “did the consumer receive an event?” but also:

- Which events **might have been missed**?
- Is there evidence of a missing segment or only **lag**?
- Which cursor/offset is durably stored, and under which partition/epoch?
- Can older events still be replayed, or has retention expired?
- Can the source of truth be snapshotted consistently at a change boundary?
- Does a rebuilding consumer avoid overwriting newer data with stale state?
- How do we verify every create, update, delete, and schema change was reflected?
- When can we **cut traffic over to the new projection** without losing availability or breaking business rules?

> **Principle:** CDC is a **change-delivery mechanism**, not automatic proof that every derived system is correct. **Consumer lag** differs from **missing history**. The source of truth may have committed cleanly while read models stay wrong; recovery must rely on version/cursor boundaries, idempotent applies, snapshot capability, and diff verification rather than merely restarting workers or “seeking to latest”.

> **Scope:** Terms such as offset, resume token, shard sequence, oplog, changelog, and checkpoint carry distinct semantics in MongoDB, DynamoDB Streams, Kafka/Connect, Debezium, Redis Streams, and other NoSQL engines. This lesson uses pseudocode and Java 21 to illustrate general patterns; always verify exact contracts, versions, and configurations before operating in production.

## 1. Where does CDC sit in a NoSQL architecture?

A common architecture:

~~~~mermaid
flowchart LR
    API["Java application"] --> SOURCE[("NoSQL source of truth")]
    SOURCE --> CDC["CDC / transaction log"]
    CDC --> RELAY["Connector / relay"]
    RELAY --> BUS[("Stream / broker")]
    BUS --> PROJ["Projector consumer"]
    PROJ --> SEARCH[("Search index")]
    PROJ --> VIEW[("Query read model")]
    PROJ --> METRICS[("Aggregates")]
    RECON["Reconciliation job"] --> SOURCE
    RECON --> SEARCH
    RECON --> VIEW
~~~~

- **NoSQL source:** where business operations commit under transaction or conditional-write contracts.
- **CDC stream:** reflects committed mutations surfaced within the tracked capture scope.
- **Connector/relay:** reads mutations, transforms them, and publishes downstream.
- **Broker:** retains events for consumers subject to broker retention and ordering guarantees.
- **Projector:** transforms events into query-ready views.
- **Checkpoint:** the position the consumer confirms has been durably processed.
- **Reconciliation:** compares source and projection by key, version, hash, or other invariants.
- **Recovery coordinator:** orchestrates replay, backfill, rebuilds, and cutover.

### 1.1. Source of truth vs. derived views

Example booking B-901:

**Source NoSQL:**

~~~~json
{
  "tenantId": "T-42",
  "bookingId": "B-901",
  "version": 18,
  "status": "CANCELLED",
  "amountMinor": 1250000
}
~~~~

**Search projection:**

~~~~json
{
  "tenantId": "T-42",
  "bookingId": "B-901",
  "sourceVersion": 16,
  "status": "CONFIRMED",
  "amountMinor": 1250000
}
~~~~

The projection sits at v16 while the source is already at v18. That is a **discrepancy needing explanation**, though not necessarily an incident if the system publishes a latency SLO and events v17–v18 are queued cleanly. Conversely, if v17–v18 vanished from the stream and checkpoints moved past them, it indicates a **lost history gap needing repair**.

### 1.2. Projections never become the authority automatically

Search indexes, reporting tables, and caches can:
- Miss recent updates.
- Receive duplicate events.
- Receive out-of-order events.
- Lose shards or get reset.
- Contain legacy-schema records.

Never rely on a potentially stale read model to decide:
- Whether a final booking confirmation can proceed.
- Whether a payment has committed.
- Whether recently revoked permissions still hold.
- Whether current balance covers a spend.

Base those decisions on the proper authoritative store defined by business contract.

## 2. Core terms: gap, lag, drift, and replay

| Term | Meaning | Indicators |
| --- | --- | --- |
| **CDC lag** | Consumer trails latest position while needed history remains available | Backlog grows; cursor still valid |
| **Gap / missing segment** | A required span of changes cannot be read or was skipped | Expired resume token, expired retention, meaningful sequence discontinuity |
| **Projection drift** | Read model values mismatch the source at a valid comparison boundary | Version, hash, or field divergence |
| **Lost update in projector** | Event arrived yet apply was skipped or failed | Checkpoint advanced ahead of durable apply |
| **Duplicate delivery** | The same event arrives again | At-least-once replay, retries |
| **Out-of-order delivery** | Events arrive outside expected sequence | Newer version applies before an older one |
| **Backfill** | Reading current source state to repair a slice or keyset | Recomputed from authoritative source |
| **Replay** | Re-reading an intact sequence of retained events | Starting from a valid checkpoint/cursor |
| **Full rebuild** | Rebuilding a read model from source state plus recent changes | Snapshot + stream catch-up |
| **Reconciliation** | Comparing and repairing diffs by explicit rules | Key, version, and hash diffs |
| **Checkpoint** | Durably persisted processing position | Offset/token per stream partition |
| **Watermark** | Progress boundary with explicit semantics | Source commit sequence or per-partition frontier |
| **Tombstone** | Proof that an entity was deleted | Delete event, versioned marker |

### 2.1. Lag recovers via catch-up

If a consumer stops for 10 minutes while the stream retains 24 hours, the checkpoint stays valid. After restart:
- Resume from the last durably processed position.
- Drain the backlog.
- Apply updates idempotently.
- Track catch-up duration.

Consumer lag alone does not mandate a full rebuild.

### 2.2. Gaps may not be recoverable via replay

When a consumer stops beyond retention, the broker or CDC log drops the oldest segment. Resuming from the old cursor fails or skips required events. Jumping blindly to `latest` causes:
- Missing every mutation between the old cursor and `latest`.
- Future events continue applying.
- Historical changes **never reconstruct themselves**.

You must run **reconciliation, backfill, or snapshot rebuild** before declaring recovery complete.

### 2.3. Drift does not always prove a stream gap

Projection drift can stem from:
- Lost CDC events.
- Failed applies followed by advancing checkpoints.
- Transformation bugs.
- Flawed schema migrations.
- Lost data in a search index.
- Duplicate events double-incrementing aggregates.
- Reading source and projection at different points in time.
- Normal eventual propagation lag.

Diagnose root cause first instead of blaming every diff on missing stream segments.

## 3. Ways a change stream loses a segment

### 3.1. Consumer downtime exceeds retention

~~~~text
Source commits: 101 102 103 104 105 106 107 108 109 110
Consumer last durable checkpoint: 104
Oldest retained event after outage: 108
Missing required history: 105 106 107
~~~~

If events 105–107 have no backup copy elsewhere, they can no longer be replayed from the primary stream.

### 3.2. Invalidated cursors

A resume token can become invalid when:
- Required change history was purged.
- Source topology or stream structure changed.
- A collection/table was dropped and recreated per engine semantics.
- The consumer tries resuming past a non-resumable invalidation event.
- A snapshot/backup restore switched lineage or epoch.

Never work around invalidation by forging tokens or guessing sequence increments unless explicitly supported by provider APIs.

### 3.3. False connector success reporting

A relay publishes a batch and saves a checkpoint before broker ACKs prove durability. Improper retry/ACK ordering causes:
- Connector checkpoints to skip unpersisted events.
- Broker to lack the skipped slice.
- Downstream consumers unable to spot missing items without strict per-event sequencing metadata.

### 3.4. Consumer checkpoints before applying

Timeline:

~~~~text
1. Consumer reads event 105.
2. Consumer stores checkpoint=105.
3. Process crashes before updating projection.
4. Restart from after 105.
5. Event 105 never applied.
~~~~

This causes **application-level event loss**, even though the broker still holds the event within retention.

### 3.5. Partial batch apply with full checkpoint advance

A batch of 100 events:
- 80 writes succeed.
- 20 writes fail.
- Consumer commits the offset after the batch.
- 20 entities drift permanently.

Track per-event or per-partition completion properly; never commit the batch checkpoint while required writes failed durability.

### 3.6. Consumer receives events yet misunderstands the schema

If event v3 adds a required field that projector v2 ignores or misparses:
- No stream data was lost.
- The projection still drifts.
- Replaying with the same buggy code reproduces the exact same corruption.

Separate **transformation bugs** from **retention gaps**.

### 3.7. Unreflected deletions

Delete events can be:
- Filtered out erroneously.
- Purged from a compacted topic.
- Dropped as unparseable null payloads.
- Delivered out of order and overwritten by stale updates.

Result: **phantom records** stay visible in Search after source deletion.

## 4. Not every numeric offset is contiguous

Important engineering fact: **a jump between two numeric offsets does not prove required events were lost**.

Depending on broker and consumer behavior:
- Topics contain compacted records.
- Partitions carry transaction/control markers.
- Transactions aborted.
- Consumers apply server-side filters or selectors.
- Shard splits/merges introduce separate sequence domains.
- Intermediate offsets belong to other entities or subscriptions.
- Cluster sequences are not globally dense across writes.

For instance:

~~~~text
Observed offset: 100 -> 104
~~~~

alone does not prove events 101–103 were dropped. Those offsets may hold control markers, filtered entities, or non-contiguous provider allocations.

### 4.1. Strength of evidence

| Evidence | Valid conclusion |
| --- | --- |
| Consumer lag rising | Falling behind; not yet proof of loss |
| Resume API rejects token as expired | Cannot safely resume from old cursor via API |
| Oldest retained position exceeds checkpoint | High risk queued backlog expired |
| Per-key version jumps from 17 to 20 | Intermediate changes or version-allocation semantics need checking |
| Audit ledger lists event IDs 105–109 absent in broker | Concrete basis to investigate a missing segment |
| Source row v20 vs. projection v17 | Drift exists; inspect root cause |
| Source vs. projection hash mismatch at same boundary | Real drift within canonical hash scope |
| Offset jumps 100 to 104 | **Insufficient alone** without contiguity guarantees |

### 4.2. Never invent a global sequence across multiple shards

Each shard or partition owns its own:
- Offsets.
- Leader epochs/generations.
- Ordering guarantees.
- Retention state.
- Split/merge/rebalance lifecycle.

A consumer reaching offset 800 on partition A and 300 on partition B must never collapse `max(800, 300)` into a “global checkpoint 800”.

### 4.3. Checkpoint vectors

~~~~json
{
  "subscription": "booking-to-search",
  "checkpoints": {
    "partition-A": {"offset": 800, "epoch": 11},
    "partition-B": {"offset": 300, "epoch": 7}
  }
}
~~~~

This is an **illustrative metadata structure**, not a token format accepted by every broker. Several systems emit opaque resume tokens rather than comparable integers.

## 5. Techniques for detecting missing changes

### 5.1. Resume errors or checkpoints outside retention

Strong operational signal:
- Consumer holds saved checkpoint C.
- Stream API rejects resuming from C.
- No alternate archive supplies the missing span.

Follow the documented recovery protocol rather than silently seeking to `latest`.

### 5.2. Per-aggregate source versions

Domain aggregates can increment versions per commit:

~~~~text
Booking B-901: v16 -> v17 -> v18 -> v19
~~~~

If the read model sits at v16 and receives v19:
- There is a version skip to evaluate.
- If the projection requires state from every intermediate version, recover v17 and v18.
- If v19 carries a full authoritative aggregate snapshot and the projection upserts state, applying v19 achieves current state, yet **never recovers lost side effects or historical analytics** from v17/v18.

### 5.3. Commit ledgers or immutable event IDs

When the source keeps a durable outbox/event ledger storing:
- `AggregateId`.
- `OperationId`.
- `AggregateVersion`.
- `EventId`.
- Commit timestamp.
- Payload/schema version.

reconciliation can verify which events were published and consumed. Still, if the ledger itself expires past retention, do not assume infinite recovery.

### 5.4. Heartbeats and progress watermarks

Pipelines can emit heartbeat/progress markers to measure:
- Source liveness.
- Connector log reading.
- Consumer progress milestones.
- End-to-end latency.

Heartbeats **never prove all data events applied cleanly** if data and checkpoint paths lack matching invariants.

### 5.5. Row-level checksums and version comparisons

Compare:
- Does the source key exist?
- Is source version ahead of projection version?
- Do canonical projected fields match by digest?
- Are delete markers reflected?

This validates **current state**. It cannot prove intermediate events executed when history drives aggregates or external side effects.

### 5.6. Aggregates and invariant checks

Examples:
- Daily confirmed booking counts.
- Bookings per tenant.
- Sum of `amountMinor` grouped by currency and status.
- List of deleted IDs.
- Stale version ratios.

Aggregate mismatches alert teams to problems without identifying exact broken rows; drill down by partition, tenant, time window, and key.

## 6. Reconciliation requires a valid comparison boundary

While writes keep hitting the source, comparing source and projection at unaligned instants generates **false positives**.

Example:
1. Reconciler reads source v20.
2. Source updates to v21.
3. Projector ingests v21.
4. Reconciler reads projection v21.
5. Comparing source v20 against projection v21 triggers a “mismatch”.

Zero data was lost; the issue is **skewed observation instants**.

### 6.1. Strategies for aligning boundaries

- Point-in-time consistent database snapshot at commit/read timestamp H where supported.
- Aligning CDC high watermark H with projection checkpoint at H.
- Versioned source records compared only once projections reach target versions.
- Range scans backed by snapshot tokens or consistent read modes.
- Briefly pausing writes inside approved maintenance windows when viable.
- Re-checking diffs across a grace window before declaring persistent drift.

### 6.2. A high watermark is not automatically a global clock

Across partitioned streams:
- H may be a **vector of per-partition checkpoints**.
- Unsynchronized wall-clock timestamps do not define a transactionally consistent global snapshot.
- When keys migrate across partitions during resharding, track ownership/epochs explicitly.

### 6.3. Eventual search indexes need visibility windows

Search engines refresh segments periodically. Querying immediately after writing a document:
- May not return the document yet.
- Does not necessarily mean the projection write failed.

Reconcilers must account for target **refresh/visibility semantics** before crying drift, or read through commit-aware paths/checkpoints.

### 6.4. Never hash raw JSON across differing shapes

If the source holds:

~~~~json
{"status":"CONFIRMED","amountMinor":1250000}
~~~~

while projections add derived fields, reorder keys, or reformat dates, raw JSON byte hashes will diverge even when semantics match.

Define a canonical projection transform:

~~~~text
normalize(source business fields)
  -> transform using schema/policy version
  -> canonical serialize
  -> stable digest
~~~~

Then compare using the **same transformation version** as the target.

## 7. Types of discrepancies to reconcile

| Discrepancy | Source | Projection | Typical action |
| --- | --- | --- | --- |
| Missing document | Present | Absent | Backfill/upsert from source |
| Phantom document | Absent/deleted | Present | Versioned delete/tombstone |
| Stale document | v20 | v18 | Replay or replace with v20 state |
| Wrong field | Same version, differing hash | Transform/index bug | Recompute and fix code |
| Duplicate aggregate effect | 1 logical event | Counter incremented twice | Rebuild / deduplication ledger |
| Wrong tenant mapping | Tenant A | Tenant B | Security incident, quarantine |
| Wrong schema | v3 fields | v2 mapping | Reindex post-migration |
| Missing delete | Tombstone v7 | Still searchable | Apply delete or rebuild |
| Out-of-order overwrite | v12 | v10 after late event | Version guard + repair |
| Partial index failure | Accepted by broker | Rejected by target | Retry, DLQ, or rebuild |
| Unverifiable historical effects | Current state matches | Missing audit/event history | Cannot invent history from snapshot |

### 7.1. State reconciliation vs. history reconciliation

If current source holds `quantity=12`:
- You can reconstruct **snapshot `quantity=12`**.
- You cannot infer the sequence `+4, -1, +9` without an event log.

Consequently, for:
- Audits.
- Billing.
- Notifications.
- Financial ledgers.
- Event-time usage metering.

losing intermediate events may be **unrecoverable from a current-state snapshot**. You need durable operation logs, third-party reconciliation, or explicit historical gap disclosures.

### 7.2. Deletes vanish from full snapshots

Scanning live source records sees only surviving entities; deleted keys are absent. To purge phantom records from an existing projection:
- Compare projection key membership against source keys at a valid boundary.
- Or replay retained delete/tombstone ledgers.
- Or rebuild into a fresh empty index/table from source snapshot and cut over.
- Or consume a guaranteed versioned delete feed.

Simply running “upsert all current source rows” into the old target **never deletes phantom records**.

## 8. Choosing a recovery strategy based on severity of loss

| Scenario | History intact? | Recommended approach |
| --- | --- | --- |
| Consumer lag, valid cursor | Yes | Idempotent resume/replay |
| Worker crash after apply, before checkpoint | Yes | Replay from prior checkpoint with dedup |
| Event quarantined in DLQ due to schema | Yes in DLQ/source | Fix transform and replay event |
| Broker holds events, projection missing a slice | Yes | Replay slice with version guard |
| Resume token expired, source rows intact | Missing | Snapshot/backfill + stream cutover |
| Small subset of stale keys | Source state intact | Targeted reconciliation/backfill |
| Target index completely lost | Source state intact | Full rebuild into staging index |
| Source hard-deleted and tombstones lost | Insufficient | Snapshot membership rebuild / compliant backup restore |
| Per-event audit needed, source keeps current state only | Insufficient | Reconcile external durable ledger; disclose gaps |
| Source of truth itself lost/corrupted | No | Source disaster recovery, not merely CDC recovery |

### 8.1. Forbidden recovery shortcuts

Never:
- Seek to `latest` and mark the pipeline healthy.
- Fabricate missing intermediate events from current state as if original events remained.
- Advance checkpoints ahead of durable target applies.
- Replay customer notifications or payment calls like initial live execution.
- Delete the old target before staging rebuilds pass verification.
- Skip deletes because only creates/updates feel urgent.
- Take the maximum offset across partitions as a global checkpoint.

## 9. Replay from an intact checkpoint

When retained streams still hold all needed data:

~~~~text
Durable checkpoint C
       |
       v
Subscribe/resume from C
       |
       v
Read events in source-supported order
       |
       v
Validate schema / dedup / apply idempotently
       |
       v
Commit target updates
       |
       v
Advance durable checkpoint
~~~~

### 9.1. Checkpoint strictly after durable apply

Broken pattern:

~~~~text
read event E
save checkpoint after E
apply target E
~~~~

Crashing between saving the checkpoint and applying E **permanently drops E**.

Safer at-least-once order:

~~~~text
read E
apply target idempotently and durably
save checkpoint after E
~~~~

If a crash hits after apply and before checkpointing, E replays cleanly and idempotency/version guards prevent duplicate effects.

### 9.2. Sharing one DB transaction for checkpoints and targets

When target state and checkpoints live inside one transaction-capable database, committing **projection update + checkpoint** atomically narrows duplicate/loss windows.

Caveats:
- Transaction scope remains bounded.
- External search indexes cannot automatically enlist in a local NoSQL transaction.
- Broker ACKs operate independently.
- External side effects still demand idempotency.

### 9.3. Batch processing

In a batch of 100 events:
- 99 succeed.
- 1 fails.

Never commit the checkpoint past event 100 while required mutations remain unpersisted. Instead:
- Retry with bounded backoff.
- Route to DLQ with tracked reconciliation status.
- Pause the partition ahead of the failing event.
- Use per-key isolation/reordering strictly if business rules permit.

A DLQ item **does not verify projection completeness**; keep explicit alerts and remediation owners.

### 9.4. Lost ACK after apply

If the target commits yet the consumer times out waiting for ACK:
- Retry the event.
- Keep target apply idempotent.
- Never fire duplicate orders, charges, or notifications.
- Never assume a timeout means the target rolled back.

## 10. Key- and version-based idempotent projections

Illustrative envelope:

~~~~json
{
  "eventId": "evt-2026-445-105",
  "sourceId": "booking-service",
  "tenantId": "T-42",
  "aggregateId": "B-901",
  "aggregateVersion": 19,
  "operationId": "OP-901-19",
  "type": "BOOKING_CHANGED",
  "schemaVersion": 3,
  "sourcePartition": "p-2",
  "sourcePosition": "opaque-token-or-offset",
  "payload": {
    "status": "CANCELLED",
    "amountMinor": 1250000
  }
}
~~~~

### 10.1. Full-state upsert

When events carry **complete authoritative state**, enforce:

~~~~text
if incomingVersion > storedVersion:
    replace projected fields with incoming state
else:
    ignore duplicate / older version
~~~~

This blocks stale out-of-order updates from regressing state. Requirements:
- Atomic compare-and-set at the target.
- Authoritative monotonic version assignment.
- Deterministic schema transformation.
- Explicit tombstone/delete handling.
- Never assuming every event is a full snapshot without verifying.

### 10.2. Delta events vs. full-state events

If v19 is:

~~~~json
{"type":"GUEST_COUNT_INCREMENTED","delta":1}
~~~~

you cannot skip v17 and v18, apply v19 alone, and call state accurate. Deltas depend on unbroken sequences.

To repair after a delta gap:
- Read full current state directly from the authoritative source.
- Or recover missing deltas from a durable ledger.
- Or recompute from a pre-gap snapshot plus complete subsequent events.

### 10.3. Exactly-once effect needs clear boundaries

A consumer might receive duplicates yet execute **one logical update** at the target via deduplication. That does not magically extend end-to-end exactly-once across emails, webhooks, payment gateways, caches, and every sibling projection.

Specify per-sink guarantees:
- Idempotent upserts.
- `eventId` deduplication ledgers.
- Versioned overwrites.
- Conditional updates.
- Transactional outboxes.
- External operation IDs and reconciliation.

### 10.4. Delete events

~~~~json
{
  "aggregateId": "B-901",
  "aggregateVersion": 20,
  "type": "BOOKING_DELETED",
  "deleted": true
}
~~~~

Tombstone v20 must reject a late-arriving v18 update from resurrecting the record. Stripping versioned delete markers too early invites resurrection.

## 11. Java 21: `ChangeEnvelope` and apply outcomes

Typed envelope model:

~~~~java
public enum ChangeKind {
    UPSERT,
    DELETE
}

public record ChangeEnvelope<K, V>(
        String eventId,
        String sourcePartition,
        String cursor,
        K key,
        long sourceVersion,
        int schemaVersion,
        ChangeKind kind,
        V value
) {
    public ChangeEnvelope {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId");
        }
        if (sourceVersion < 0) {
            throw new IllegalArgumentException("sourceVersion");
        }
    }
}

public enum ApplyResult {
    APPLIED,
    ALREADY_APPLIED,
    STALE_EVENT_REJECTED,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE
}
~~~~

This envelope targets **sources with per-key versions**. Keep `cursor` opaque as a `String`; never parse or increment it manually unless provider APIs permit.

### 11.1. Projection interface

~~~~java
public interface VersionedProjection<K, V> {

    // Atomically compares sourceVersion and writes the
    // corresponding projected state/tombstone.
    ApplyResult apply(ChangeEnvelope<K, V> change);

    // Reads a row including tombstone/version metadata.
    ProjectionSnapshot<V> get(K key);
}

public record ProjectionSnapshot<V>(
        boolean exists,
        boolean deleted,
        long sourceVersion,
        V value
) {}
~~~~

### 11.2. Ordering caveats

If a key routes across different partitions over time, per-partition order alone does not enforce per-key order. Version guards must align with source ownership and resharding rules.

### 11.3. Never substitute `eventId` for `sourceVersion`

An `eventId` may be a random UUID. It works well for deduplication, yet comparing UUIDs never reveals which mutation came later.

### 11.4. Deletes carry versions too

Deleted projection entries should retain tombstone/version metadata throughout the replay horizon. Dropping both data and version metadata lets late stale `UPSERT`s revive old documents.

## 12. Java: projector commit and checkpointing

Minimal processor sketch:

~~~~java
public interface EventSource<E> {
    E readNext(String partition, String checkpoint) throws Exception;
}

public interface DurableCheckpointStore {
    String get(String consumerId, String partition);
    void save(String consumerId, String partition, String cursor);
}

public final class ProjectorRunner<K, V> {
    private final VersionedProjection<K, V> projection;
    private final DurableCheckpointStore checkpoints;

    public ProjectorRunner(
            VersionedProjection<K, V> projection,
            DurableCheckpointStore checkpoints
    ) {
        this.projection = projection;
        this.checkpoints = checkpoints;
    }

    public ApplyResult handle(
            String consumerId,
            ChangeEnvelope<K, V> event
    ) {
        ApplyResult result = projection.apply(event);

        if (result == ApplyResult.APPLIED
                || result == ApplyResult.ALREADY_APPLIED
                || result == ApplyResult.STALE_EVENT_REJECTED) {

            // Checkpoint only after durable, acceptable apply.
            // A real implementation must enforce per-partition
            // ordering and checkpoint ownership/epoch.
            checkpoints.save(
                    consumerId,
                    event.sourcePartition(),
                    event.cursor()
            );
        }

        return result;
    }
}
~~~~

### 12.1. What this snippet omits for production

- Atomic transactions/coupling between target and checkpoint.
- Checkpoint monotonicity checks and partition epoch validation.
- Rebalance handling and zombie-consumer fencing.
- Event ID deduplication ledgers for delta/side-effect streams.
- Schema registry and upcasting.
- Retry, deadline, and DLQ policies.
- Expired-cursor detection.
- Backpressure controls.
- Validating whether rejecting stale events suppresses required side effects.
- Search deletion visibility guarantees.
- Authentication and tenant isolation.

**Advance checkpoints on `STALE_EVENT_REJECTED` only when the contract confirms no extra handling is required.**

### 12.2. Consumer ownership epochs

When partition ownership shifts from consumer A to consumer B:
- A might stall and wake back up.
- B processes newer events.
- A must never overwrite B's newer checkpoint with a stale one.

Use partition generations, ownership leases, fencing tokens, or consumer-group protocols backed by durable compare-and-set.

## 13. Detecting missing history via checkpoints

A checkpoint record should capture:

~~~~json
{
  "consumer": "booking-search-projector",
  "source": "cdc-booking",
  "partitionId": "p-2",
  "ownershipEpoch": 17,
  "checkpointToken": "opaque-provider-cursor",
  "checkpointedAt": "2026-11-14T09:04:00Z",
  "lastAppliedEventId": "evt-104",
  "lastAppliedAggregateVersion": null,
  "schemaPolicyVersion": "booking-projection-v4"
}
~~~~

### 13.1. Keep opaque tokens untouched

A resume token may be binary or opaque. Never:
- Split on colons and increment numbers manually.
- Compare tokens lexicographically to infer order.
- Reuse collection A's token on collection B.
- Mutate tokens across leader epoch shifts.

Interact strictly through supported provider resume/seek APIs.

### 13.2. Retention budget

Let:

\[
R=\text{stream retention window}
\]

\[
O=\text{consumer outage duration}
\]

\[
B=\text{worst-case catch-up time}
\]

Preliminary safety condition:

\[
R > O + B + \text{safety margin}
\]

Yet capacity math alone never replaces engine semantics:
- Retention may depend on byte caps and traffic bursts rather than pure time.
- Oplog windows shrink when write volume spikes.
- Retention can vary per shard.
- Paused connectors accumulate hidden backlog upstream.
- Measure the actual oldest retained cursor dynamically.

### 13.3. Catch-up capacity

Suppose:
- Source produces 20,000 events/s.
- Recovered consumer processes 25,000 events/s.

Ideal **backlog drain rate**:

\[
25.000-20.000=5.000\text{ events/s}
\]

For an 18-million-event backlog:

\[
18.000.000 / 5.000=3.600\text{ s}\approx 1\text{ hour}
\]

Do not divide 18 million by 25,000, because new events continue arriving. Whenever consumer throughput stays at or below source arrival rate, backlogs **never drain** under steady load.

### 13.4. Will retention hold through the entire catch-up?

If the oldest unread event nears retention expiry while net drain rate is low:
- Additional events will expire mid-recovery.
- Scale safe capacity, extend retention where permitted, or pivot immediately to a snapshot rebuild.
- Never wait passively until the cursor fails.

## 14. Recovery with intact history: controlled replay

Practical procedure:

1. Verify retained stream history covers the durable checkpoint.
2. Confirm source namespace, partition identities, and consumer-group ownership.
3. Stop or fence older workers writing to the same projection/checkpoint.
4. Resume the consumer from the valid checkpoint.
5. Apply events idempotently while enforcing required per-key order.
6. Monitor per-partition catch-up and target visibility.
7. Verify samples or full scope against the source.
8. Mark healthy only after verification succeeds.

### 14.1. When replaying already-applied events

Replay may re-deliver event E. If E is a v18 full-state upsert while the target already holds v19:
- Version guards reject E cleanly without regressing state.
- Aggregates do not double-count.
- Notifications do not resend.

If E is a delta `+10`:
- Rely on an `eventId` deduplication ledger or recompute from authoritative state.
- Never “just add again during replay”.

### 14.2. Keep idempotence close to the target

In-memory deduplication vanishes on restart. For durable duplicate protection:
- Store deduplication/version state at the target or commit it atomically with target updates.
- Retain dedup IDs longer than the replay horizon.
- Never purge ledgers while duplicates can still arrive.

## 15. When replay is impossible: rebuilding from snapshot + fresh CDC

Once a history gap opens, **current source snapshot + fresh changes** typically restores current-state read models—provided execution aligns on a **boundary** preventing dropped or overwritten concurrent writes.

~~~~mermaid
flowchart TD
    GAP["Gap unrecoverable"] --> SCOPE["Define affected source/target scope"]
    SCOPE --> BOUND["Establish snapshot/stream boundary"]
    BOUND --> STAGE["Build staging projection from source"]
    STAGE --> TAIL["Apply all changes across boundary"]
    TAIL --> CATCH["Catch up to target watermark"]
    CATCH --> VERIFY{"Reconciliation passes?"}
    VERIFY -->|No| FIX["Repair gaps/transform errors"]
    FIX --> TAIL
    VERIFY -->|Yes| SWITCH["Controlled cutover"]
    SWITCH --> MONITOR["Monitor + rollback plan"]
~~~~

### 15.1. Do not wipe the live target prematurely

When recovering a search index:
- Create a fresh **staging index**.
- Keep the existing index serving traffic under appropriate degraded/freshness notices.
- Backfill source state into staging.
- Replay recent CDC updates into staging.
- Reconcile and verify.
- Swap aliases/routing atomically where supported.
- Keep the old index warm through the rollback window.

Rebuilding directly over a live target causes:
- Items vanishing and reappearing during queries.
- Duplicate entries.
- Mapping/schema errors.
- Repeated production reindex pressure.

### 15.2. Why consistent snapshots are hard

A 2-hour paginated scan:
- Page 1 read at 09:00.
- Final page read at 11:00.
- Live writes mutate the source throughout.

This scan does **not** represent a consistent point-in-time snapshot H. Running a scan first and “starting CDC afterward” loses writes inside the scan window.

### 15.3. Controlled overlap is mandatory

General blueprint:
1. Capture a **valid stream cursor before starting the snapshot**, or take snapshot + stream cursor at one transactionally consistent boundary if supported.
2. Ensure changes from that boundary stay retained long enough to finish.
3. Read a consistent snapshot boundary or follow a provider-proven snapshot+stream algorithm.
4. Populate the staging projection.
5. Replay CDC from the boundary with deduplication, version/order guards, and delete handling.
6. Tail continuously up to the target watermark.
7. Reconcile at the boundary and cut over.

This is a **mental framework**; details remain subtle whenever “pre-scan cursors” interact with non-atomic scans.

### 15.4. Why snapshot-before-stream drops writes

~~~~text
09:00 Start source scan
09:30 Booking B updates v7 -> v8
10:00 Finish source scan
10:01 Start CDC subscription at current head
~~~~

If the scan read Booking B before 09:30, staging holds v7. Update v8 happened prior to subscription start and never replays → staging stays permanently missing v8.

### 15.5. Why stream-before-snapshot still needs version guards

~~~~text
09:00 CDC cursor C captured
09:10 Booking B updated v8 (event captured)
09:30 Snapshot scan reads B v8
10:00 Replay event v8
~~~~

No event was dropped, yet replaying v8 on top of a snapshot that already captured v8 duplicates delta effects. Version guards or exact snapshot boundaries prevent double application.

### 15.6. Ideal consistent snapshot H

When supported natively by the provider:
- Snapshot reflects every key exactly as of H.
- CDC replays strictly mutations **after H**.
- All writes at or before H reside in the snapshot.
- All writes after H replay from CDC.
- H is well-defined across all partitions/shards.

Never assume every NoSQL scanner or CDC connector supports exact H natively; you may need connector-specific protocols, maintenance windows, or staged migrations.

## 16. Rebuild algorithm when sources lack global snapshots

Without global snapshot H support, use **overlapping scan + versioned replay** under strict invariants:

1. Start capturing the change stream from valid cursor C before scanning, preserving continuity.
2. Scan source keys and write current `sourceVersion` into staging.
3. Replay all captured events from C with per-key idempotence, version guards, and delete handling.
4. Ensure creates and deletes occurring across scanned ranges are captured reliably.
5. Prevent older replayed events from overwriting or deleting newer scanned versions.
6. If any stream gap occurs mid-capture, **restart or switch recovery methods**—never skip to `latest`.
7. Once caught up past the frontier, reconcile slices and cut over.

### 16.1. Why overlap works only with rich event semantics

Suppose the scan sees v8 while replay delivers delta v7:
- A raw “increment +1” event gives no clue whether the snapshot already includes v7.
- You need deduplication ledgers, versioned transitions, or authoritative full-state refreshes.
- Deletes and updates must block stale resurrections.

### 16.2. Concurrent scans and deletes across pages

During a multi-page scan, a key may:
- Be deleted before the scanner reaches it.
- Be deleted right after the scanner reads it.
- Be created after the scanner passed its key range.
- Migrate partitions mid-scan.

Your capture-and-replay pipeline or post-scan reconciliation must handle all four cases prior to cutover; otherwise require paused writes, consistent snapshots, or provider-native export tooling.

### 16.3. Never treat scan and stream as independent stages

This requires an **atomic snapshot+stream handshake**. Evaluate your database and connector's exact guarantees instead of applying a naive recipe blindly.

## 17. Targeted backfill instead of full rebuild

If only 2,000 keys out of 100 million drifted, a full rebuild wastes capacity. Run a targeted repair:

~~~~text
Identify affected tenant/key range/shard
  -> obtain authoritative source state/version
  -> compare target
  -> conditional upsert/delete
  -> verify after catch-up
~~~~

### 17.1. When targeted repair suffices

- You hold a complete, trustworthy list of impacted keys.
- The projection stores current-state fields only.
- Delete semantics are recoverable.
- Current transform logic is bug-free.
- No new stream gaps occur during repair.
- Version guards prevent stale target overwrites.

### 17.2. When targeted repair fails

- The set of lost keys is unknown.
- Creates/deletes disappeared with no key ledger.
- Incremental delta aggregates cannot be derived from current rows.
- Legacy schema/mapping corrupted the entire projection.
- A search index lost more than one isolated shard.
- Source hard deletes left no tombstones, hiding membership.
- External side effects depend on missing event history.

In these cases, run a broader rebuild or consult authoritative archives and ledgers.

### 17.3. Repairs race with live writers

During targeted backfill:
- Live projectors update target records concurrently.
- The repair reader may fetch a slightly older source version.
- A slow repair write arriving afterward could overwrite fresher state.

Always execute version-checked conditional writes or build into staging rather than issuing blind PUTs.

## 18. Reconciliation by key, version, and canonical content

Source row:

~~~~json
{
  "key": "T42#B901",
  "sourceVersion": 20,
  "deleted": false,
  "businessPayload": {
    "status": "CANCELLED",
    "amountMinor": 1250000
  }
}
~~~~

Projection row:

~~~~json
{
  "key": "T42#B901",
  "sourceVersion": 18,
  "deleted": false,
  "businessPayload": {
    "status": "CONFIRMED",
    "amountMinor": 1250000
  }
}
~~~~

The diff shows:
- Key exists in both stores.
- Source version is newer.
- Status differs.
- Target needs upsert/repair.

### 18.1. Never compare `sourceVersion` alone

Two records can share an identical version yet hold differing fields due to:
- Transform bugs.
- Schema migrations.
- Manual target edits.
- Target storage corruption.

Combine **version + canonical digest** at a valid boundary.

### 18.2. Canonical digests

Standardize hashing rules upfront:
- Exact subset of projected fields.
- Canonical field ordering.
- Unicode normalization.
- Null vs. missing handling.
- Decimal precision and currency units.
- Date/time zone normalization.
- Schema/transform version tag.
- Explicit deletion state.

Example:

~~~~text
canonicalPayload =
  "status=CANCELLED|amountMinor=1250000|currency=VND"

digest = SHA-256(canonicalPayload)
~~~~

Avoid storing raw PII inside reconciliation logs when key-scoped digests work; note that low-entropy values remain guessable, so never equate hashes with strong anonymization.

### 18.3. Limits of hashing

- Differing hashes prove payload divergence within canonicalization scope.
- Matching hashes carry negligible collision probability under SHA-256, yet both sides could share the same transform bug.
- Hashes do not verify every system-wide business invariant.
- Version and digest policies must evolve cleanly with schema versions.

## 19. Range, bucket, and Merkle-tree reconciliation

At hundreds of millions of rows, scanning and comparing every row continuously is too expensive.

Hierarchical approach:

1. Partition the keyspace into deterministic ranges or buckets by tenant, shard, or prefix.
2. Compute per-bucket counts and digests at the same logical boundary.
3. Compare source buckets against target buckets.
4. Flag mismatching buckets only.
5. Recurse down to individual keys inside flagged buckets.
6. Repair mismatched keys.
7. Re-verify fixed buckets.

### 19.1. Why row counts alone fail

Source and target may both hold 1,000,000 rows while:
- Source has B and lacks A.
- Target has A and lacks B.

Counts match perfectly; membership digests and value digests expose the swap.

### 19.2. Merkle-tree intuition

~~~~mermaid
flowchart TD
    ROOT["Root digest"] --> L["Bucket 0-49 digest"]
    ROOT --> R["Bucket 50-99 digest"]
    L --> L1["0-24"]
    L --> L2["25-49"]
    R --> R1["50-74"]
    R --> R2["75-99"]
~~~~

When roots differ:
- Compare child digests.
- Descend only into diverging subtrees.
- Dramatically cut row transfers when drift is localized.

### 19.3. Preconditions for Merkle reconciliation

- Identical key partitioning.
- Identical sort order.
- Identical canonical projection rules.
- Compatible snapshot boundary.
- Consistent delete/missing-key semantics.
- Matching hash policy version.

If source and target keep mutating unsynchronized during scans, Merkle mismatches reflect **clock skew**, not necessarily lost history.

### 19.4. Range scans can overload production NoSQL

- Full table scans compete for disk I/O and CPU against live writes.
- Secondary-index queries exhibit eventual lag.
- Pagination tokens expire and may lack snapshot consistency.
- Hot partitions amplify contention.
- Large tenants require isolated quotas.

Enforce **read budgets, rate limits, and shard-aware schedules** on reconcilers.

## 20. Deletes, tombstones, and phantom records

Suppose a delete event dropped:

~~~~text
Source:
  B-901: deleted at version 20

Target:
  B-901: CONFIRMED at version 19
~~~~

When rebuilding from current source snapshots:
- B-901 no longer appears in the source.
- An empty staging index never adds B-901.
- An in-place repair upserting only surviving source keys leaves B-901 stranded as a phantom.

### 20.1. Removing phantom records

- Scan target keys, confirm authoritative source absence at boundary, and delete confirmed phantoms.
- Or replay a retained delete/tombstone ledger.
- Or diff sorted keysets at a consistent boundary.
- Or rebuild from empty into staging and cut over cleanly.
- Or maintain an authoritative deletion registry where required.

### 20.2. Tombstones prevent resurrection

If the target sees:
1. DELETE v20.
2. Late UPSERT v19.

B-901 must never reappear from v19. Keep tombstone/version watermarks long enough to reject stale arrivals.

### 20.3. Tombstone garbage collection

Retention must exceed:
- Maximum CDC replay horizon.
- Offline consumer horizons.
- Source repairs and backup restores.
- Out-of-order delivery jitter.
- Long-running rebuilds/reindexes.
- Privacy erasure deadlines.

Purging tombstones too soon lets stale replays revive deleted entities.

### 20.4. Privacy deletion differs from audit retention

Reconciliation favors keeping history, while privacy regulations require removing personal data. Balance both:
- Purge personal payloads at source and projections.
- Scrub caches, search indexes, and backups per policy.
- Retain only minimal permitted audit metadata.
- Prevent unredacted backups from reintroducing scrubbed PII.

## 21. Aggregates: is a current-state rebuild enough?

Suppose revenue metrics track events:
- `BookingConfirmed`: `+1,250,000`.
- `BookingCancelled`: `-1,250,000`.
- `BookingRefunded`: accounting adjustment.

If `BookingCancelled` drops:
- Current source booking shows `CANCELLED`.
- You can recompute a **current count by booking status**.
- You cannot reconstruct exact event-time financial ledgers or historical notifications once transition history vanishes.

### 21.1. State-derived aggregates

Example: “total bookings currently CONFIRMED”:
- Scan current authoritative bookings.
- Aggregate by tenant/region.
- Tail CDC to stay fresh.

### 21.2. Event-derived aggregates

Example: “hourly count of `CONFIRMED → CANCELLED` transitions”:
- Depends on transition history and timestamps.
- Current status alone is insufficient.
- Requires durable event/audit stores or explicit incomplete-history disclosures.

### 21.3. Ledgers and payments

A missing payment event **must never be re-executed as a new provider charge**. That causes double charges.

Rely on:
- Reconciling payment provider transaction IDs.
- Authoritative source operation ledgers.
- Idempotency keys.
- Formal adjustment/reversal workflows.
- Third-party statement reconciliation.

### 21.4. Notifications

Rebuilding search indexes must never resend 6-month-old “Booking confirmed” emails. Separate:
- Projection replay and backfill.
- Live business side effects.
- User notifications.

Replay modes should suppress external side effects and isolate state recomputation cleanly.

## 22. Kafka: offsets, retention, compaction, and recovery

Kafka commonly serves as the CDC/outbox transport. Core mechanics:

### 22.1. Offsets belong to partitions

Inside a multi-partition topic:
- Each partition maintains independent offsets.
- Consumer groups coordinate assignments.
- Rebalances shift partition ownership.
- Committed broker offsets never guarantee external sink writes succeeded unless explicitly paired.

Never treat `max(offset)` across a topic as a global sequence.

### 22.2. Retention

Kafka purges segments based on retention policies and disk caps. Consumers lagging past retention lose access to expired slices.

Monitor:
- Earliest retained offset per partition.
- Committed consumer position.
- Production rate vs. catch-up drain rate.
- Time-to-retention-expiry headroom.

### 22.3. Log compaction

Compacted topics keep latest values per key rather than full transition history. They work for **keyed state recovery** in some designs, never as an **immutable transition audit log**.

### 22.4. Kafka tombstones

In compacted topics, keyed records with `value=null` act as deletion tombstones under broker/connector rules. Tombstone retention (`delete.retention.ms`) is bounded; overly slow consumers can miss tombstones and fail safe in-place rebuilds.

### 22.5. Scope of Kafka transactions

Kafka transactions bind topic writes and offset commits atomically within Kafka, yet never pull an external NoSQL search write into the same transaction. Target idempotence and reconciliation remain essential.

### 22.6. Partition reassignments and leader epochs

Recovery must honor partition leader epochs and offset APIs. Never mix offsets across partitions or interpret leader elections as event loss while history remains intact.

## 23. MongoDB Change Streams and resume tokens

MongoDB Change Streams emit committed mutations across supported collections, databases, or deployments, backed by the oplog and cluster topology rules.

### 23.1. Resume tokens

Each change event carries an opaque resume token persisted per checkpoint policy.

On restart:
- Open the stream with the proper resume option.
- Continue past the saved token if still valid.
- Apply mutations idempotently.

**Never parse resume tokens to fabricate offsets.**

### 23.2. Oplog retention window

Resumability spans only retained oplog history. Once a saved token falls behind the oldest oplog entry, resuming fails—and retrying the exact same expired token accomplishes nothing.

Maintain:
- Oplog and change-stream lag alerts.
- Low downtime recovery procedures.
- Sufficient oplog sizing headroom.
- Snapshot/backfill recovery plans.

### 23.3. Invalidate events

Drops, renames, or stream invalidations follow distinct rules. APIs distinguish options like `resumeAfter` vs. `startAfter` across invalidations. Handle exact error codes and token types explicitly rather than collapsing all errors into “cursor expired”.

### 23.4. `fullDocument` and update events

Updates omit full state unless lookup options are configured. Requesting current document post-update **does not automatically return the exact historic post-image under concurrent updates**; check engine semantics and enable pre/post-images or versioned source state where needed.

### 23.5. Snapshot + Change Stream

Running a full collection scan and opening a change stream **afterward** drops writes inside the gap. Use a verified snapshot/resume boundary protocol suited to your MongoDB version and topology.

### 23.6. Reconciliation

If MongoDB holds B-901 at v20 while Search holds v18:
- Read authoritative MongoDB state.
- Recompute search fields.
- Execute conditional upsert at the target.
- For deleted documents, scan target membership or replay tombstone ledgers to purge phantoms.

Never trust an eventually consistent search index to validate authoritative source state.

## 24. DynamoDB Streams: shards, retention, and snapshot rebuilds

DynamoDB Streams organizes records into shards with sequence IDs/iterators and bounded service retention. Because stream retention is relatively short compared to multi-day outage risks, check current service limits carefully.

### 24.1. Stream view types

Configured view types emit:
- Keys only.
- New image.
- Old image.
- New and old images.

Whether a projection rebuilds from **one stream record alone** depends on the chosen view type and projection design. Keys-only streams force source lookups during which source items may have mutated further.

### 24.2. Shard ordering

- Ordering holds per partition key within shard lineage per service contract.
- Shards split and expire over time.
- Never treat a single shard sequence number as a global total order.
- Checkpoint per shard alongside parent/child lineage.

### 24.3. Retention expiry

Once downtime outlasts stream retention:
- Expired iterators cannot recover dropped events.
- Export/scan the table into a fresh projection using a valid change-capture overlap.
- Current-state projections remain rebuildable.
- Complete transition history requires an outbox or durable archive.

### 24.4. DynamoDB Global Tables

Multi-region replication introduces distinct conflict and ordering semantics. Never assume one region's stream preserves a single global order across concurrent regional writes. Align reconciliation with **regional authority and replication rules**.

### 24.5. DynamoDB GSIs differ from CDC projections

GSIs carry independent eventual-consistency contracts. Never cite GSI lag as proof that base-table writes rolled back or stream events disappeared.

## 25. Debezium and connector-based CDC

Debezium tails database change logs and emits structured change events to Kafka or similar platforms. Though often associated with relational logs, its offset, snapshot, and recovery concepts apply directly across NoSQL CDC.

### 25.1. Connector offsets

Connectors persist:
- Source log positions.
- Snapshot state.
- Partition identifiers.
- Schema metadata.
- Transaction boundary metadata.

Advance offsets strictly alongside durability guarantees; if connector offsets outrun durable broker writes, downstream misses events permanently.

### 25.2. Snapshot modes

Connectors support modes such as:
- Initial snapshots.
- Incremental snapshots.
- Recovery snapshots when logs expire.
- Schema-only or no-snapshot modes depending on connector.

Never assume resetting offsets blindly yields an exactly-once consistent snapshot. Consult exact connector semantics.

### 25.3. Schema history

Connectors often depend on persisted schema history to decode older events. Losing schema history causes:
- Older payloads failing to decode.
- Replaying broker topics alone failing to suffice.
- Needing connector schema-history recovery or a full rebuild.

### 25.4. Transaction metadata

When source transactions modify multiple entities, event streams may carry transaction boundary markers (connector-dependent). Determine whether projections require transactionally consistent snapshots rather than assuming single-document independence.

## 26. Redis Streams, Cassandra CDC, and HBase

### 26.1. Redis Streams

Redis Streams provide stream IDs, consumer groups, and Pending Entries Lists (PEL). Note:
- Pending entries represent delivered, un-ACKed messages.
- `XACK`, `XCLAIM`, and retries can trigger duplicate deliveries.
- `XTRIM` / `MAXLEN` trimming can evict entries despite slow consumers.
- Gaps in stream IDs do not prove lost domain events unless continuity is enforced.
- Redis Streams are not infinite audit stores; configure persistence, replication, and trimming carefully.

Once entries are trimmed with no backup ledger, consumers cannot `XCLAIM` lost data—backfill/rebuild from the source.

### 26.2. Cassandra CDC

Cassandra CDC exposes commit-log segments governed by node/connector settings. Verify:
- CDC-enabled tables.
- Commit-log and CDC directory storage budgets.
- Disk saturation and retention behavior.
- Consumer acknowledgments.
- Partition/clustering order semantics.
- Replay and backfill constraints.

Never assume CDC files live indefinitely or carry a cluster-wide global sequence.

### 26.3. HBase/WAL replication

HBase WAL replication brings its own operational rules:
- WAL retention and replication lag.
- Region splits and moves.
- Row-key ordering.
- Deployment-specific snapshot/recovery tools.

Recovery must respect region lifecycles and durable checkpoints rather than blindly bumping offsets.

### 26.4. Elasticsearch/OpenSearch sinks

Search targets exhibit:
- Refresh and visibility delays.
- Partial failures inside HTTP 200 bulk responses.
- Mapping/type rejections.
- External document versioning options.
- Alias-based staging cutovers.

An HTTP 200 bulk response can hide **per-item failures**; never commit the batch checkpoint when required document updates failed.

## 27. Stateful reconciliation and recovery workflows

A recovery coordinator can track explicit states:

~~~~text
DETECTED
   |
   v
SCOPED
   |
   v
PAUSED_OR_FENCED
   |
   +----> REPLAYING
   |         |
   |         v
   |       VERIFYING
   |
   +----> SNAPSHOTTING
             |
             v
           CATCHING_UP
             |
             v
           VERIFYING
             |
             v
        READY_FOR_CUTOVER
             |
             v
           CUTOVER
             |
             v
           MONITORING
             |
             v
           COMPLETE
~~~~

Failure/halt states:
- `BLOCKED_SOURCE_UNAVAILABLE`.
- `BLOCKED_HISTORY_EXPIRED`.
- `INVALID_SCHEMA`.
- `RECONCILIATION_MISMATCH`.
- `ROLLBACK_REQUIRED`.
- `MANUAL_INTERVENTION_REQUIRED`.

### 27.1. Recovery operation IDs

Every recovery run should carry structured tracking metadata:

~~~~json
{
  "recoveryId": "REC-2026-445",
  "projection": "booking-search-v4",
  "scope": {
    "tenants": ["T-42"],
    "sourcePartitions": ["p-2"]
  },
  "mode": "SNAPSHOT_AND_TAIL",
  "state": "CATCHING_UP",
  "snapshotBoundary": "provider-specific",
  "tailCheckpoints": {
    "p-2": "opaque-cursor"
  },
  "policyVersion": "booking-projection-v4",
  "startedAt": "2026-11-14T09:05:00Z"
}
~~~~

A stable `recoveryId` enables:
- Resuming cleanly across coordinator restarts.
- Preventing two rebuild jobs from cutting over simultaneously.
- Auditing operator decisions.
- Tagging metrics and staging resources.
- Executing rollbacks cleanly if cutover degrades.

### 27.2. Fencing stale workers

If two writers touch a projection concurrently:
- Old worker is still flushing event v17.
- New rebuild already advanced to v20.
- Old worker overwrites target with v17.

Prevent this with:
- Isolated staging targets.
- Target-side `sourceVersion` CAS.
- Consumer group ownership epochs.
- Explicit worker shutdown/fencing.
- Cutover barriers.

Never just `kill -9` a worker and pray no in-flight async writes remain in transit.

## 28. Cutting over to the rebuilt projection

### 28.1. Cutover prerequisites

Minimum checks:
- Staging snapshot completed across full defined scope.
- CDC tail has zero unresolved gaps.
- Per-partition checkpoints caught up to target watermark.
- Reconciliation at the comparison boundary passed thresholds.
- Delete and phantom handling passed verification.
- Schema/transform version matches contract.
- Search index refreshes/visibility confirmed.
- Rollback and routing reversal paths exist.
- Staging latency and capacity handle production load.

### 28.2. Alias/route switches

For targets supporting atomic aliases/routing:
- Keep the old index serving reads during rebuild.
- Populate and tail the new staging index.
- Reconcile and verify.
- Swap the read alias.
- Ensure live CDC consumers continue feeding the new index.
- Retain the old index through the rollback window.

An alias swap can be atomic for reads yet **is not automatically atomic with consumer checkpoints**; coordinate writer transitions so no cutover writes drop.

### 28.3. Bridging final tail lag

Options at handoff:
- Tail until lag falls below SLO.
- Synchronize at boundary H.
- Apply a brief controlled quiesce to swap cleanly.
- Dual-write idempotently during transition.

Never declare zero lag just because coarse document counts momentarily match.

### 28.4. Rollback

If post-cutover mapping or query errors surface:
- Route reads back to the old target if still valid and reasonably fresh.
- Never roll back to a badly stale old target without degraded-freshness banners or safeguards.
- Keep a path to replay recent updates to the old target during the rollback window.
- Retain staging metadata and checkpoints until stabilization passes.

## 29. Reconciling under live production load

### 29.1. Read budgets

Full source scans can:
- Overheat partitions.
- Spike compaction and GC.
- Amplify disk I/O and read latency.
- Breach primary API p99 SLOs.

Protect sources with:
- Per-region and per-shard rate limits.
- Adaptive concurrency.
- Auto-pause triggers on source saturation.
- Off-peak scheduling.
- Sampling and changed-range prioritization.
- Isolated read replicas only when consistency permits.

### 29.2. Backfill write budgets

Bulk indexing into search targets can:
- Trigger heavy segment merges.
- Spike search query p99.
- Delay refresh visibility.
- Exhaust JVM heap.
- Return partial bulk errors.

Use bounded batches, exponential backoff, per-item failure accounting, and verification.

### 29.3. Tenant fairness

Prevent one massive tenant from starving the recovery queue. Allocate capacity via:
- Business-criticality tiers.
- Per-tenant quotas.
- Oldest-drift prioritization.
- Regional fault-domain isolation.
- Contractual SLA tiers.

### 29.4. Reconciliation must never trigger a secondary incident

Never let a reconciliation scan saturate source read pools and starve live CDC connectors into falling further behind. Watch feedback loops across:
- Source CPU/IO.
- Backlog growth rate.
- Read p99 latency.
- Index write throughput.
- Error budgets.

## 30. Telemetry required before a gap ever strikes

| Metric | Question answered |
| --- | --- |
| Per-partition consumer lag | Is consumption falling behind? |
| Oldest available cursor vs. checkpoint | How close is retention expiry? |
| Time-to-history-expiry | How long until resume fails? |
| Connector source/publish lag | Where are events stalling? |
| Checkpoint age | How long since the last durable checkpoint? |
| Events received / applied / failed | Are applies silently dropping? |
| Duplicate delivery rate | Are retries or rebalances spiking? |
| DLQ size and oldest message age | How long have poison events sat unresolved? |
| Schema decode failures | Are incompatible shapes arriving? |
| Per-key `sourceVersion` lag | How stale are projection views? |
| Count/hash drift per bucket | Which slices diverged? |
| Missing target rows | Were creates/updates dropped? |
| Phantom target rows | Were deletes missed? |
| Stale overwrite rejections | Are out-of-order replays being blocked? |
| Recovery snapshot progress | What % of backfill is finished? |
| Tail catch-up net rate | Is backlog shrinking or growing? |
| Reconciliation mismatch rate | Did the rebuild stay accurate? |
| Search visibility lag | Are written docs actually searchable yet? |
| Cutover verification failures | Is staging truly ready? |
| External side-effect replay attempts | Are notifications/charges being suppressed? |
| Resource utilization vs. budget | Are source or sink saturating? |
| Data freshness SLO | Is user-visible staleness within contract? |

### 30.1. Measure lag across every hop

~~~~text
NoSQL committed
  -> CDC extracted
  -> connector published
  -> broker stored
  -> consumer read
  -> target write durable
  -> search visible
  -> query sees update
~~~~

Monitoring only broker consumer lag misses target mapping errors that corrupt read models even while offsets keep advancing.

### 30.2. Data correctness SLOs

Alongside latency:
- Maximum allowable source–projection drift.
- Source-commit-to-searchable time.
- Max age of unresolved mismatches.
- Phantom record count.
- % of deletions propagated within SLO.
- Rebuild RTO after stream expiry.
- RPO of audit/event-history pipelines.

### 30.3. Never confuse zero lag with correctness

A consumer sitting at the latest offset can still be wrong due to:
- Dropped events ahead of committed checkpoints.
- Flawed schema transforms.
- Partial sink write failures.
- Earlier unrecovered CDC gaps.

**Zero offset lag does not prove zero drift.**

## 31. Example: bucketed hash reconciliation

Suppose tenant T-42 owns 1 million bookings split into 256 deterministic hash buckets by `bookingId`:

~~~~text
bucket = stableHash(tenantId + bookingId) mod 256
~~~~

Each bucket tracks:
- Source count.
- Target count.
- Aggregate canonical digest.
- Snapshot boundary/watermark.
- Last reconciliation timestamp.

### 31.1. Fast targeted drill-down

If 255 buckets match in count and digest while bucket 17 mismatches:
- Scan bucket 17 deeply.
- Diff source vs. target keysets.
- Compare versions and per-key digests.
- Repair diverging keys.
- Re-verify bucket 17.

### 31.2. Detecting phantom deletes

Bucket 17 reports 10,000 source keys and 10,001 target keys:
- Might indicate 1 phantom record.
- Or 10,001 could reflect a brand-new insert captured after the source snapshot boundary.
- Confirm phantom status only at aligned boundaries after target catch-up.

### 31.3. Stable hashing

Never use randomized runtime hashes (such as unseeded JVM `hashCode`) whose mapping shifts across restarts. Fix canonical key encoding, hash function, and bucket count under a versioned reconciliation policy.

### 31.4. Changing bucket counts

When migrating from 256 to 512 buckets:
- Comparing 512 source buckets against 256 target buckets generates false diffs.
- Version the partitioning layout and recompute buckets consistently on both sides.

## 32. Java 21: repair decision classifier model

Assume **two snapshots were read at a compatible boundary**:

~~~~java
public record ReconcileRow<K>(
        K key,
        long version,
        boolean deleted,
        String canonicalDigest
) {}

public enum DiffKind {
    MATCH,
    MISSING_TARGET,
    PHANTOM_TARGET,
    STALE_TARGET,
    TARGET_AHEAD_OR_INCOMPARABLE,
    PAYLOAD_MISMATCH
}

public final class Reconciler {
    private Reconciler() {}

    public static <K> DiffKind compare(
            ReconcileRow<K> source,
            ReconcileRow<K> target
    ) {
        if (source == null && target == null) {
            return DiffKind.MATCH;
        }
        if (source != null && target == null) {
            return DiffKind.MISSING_TARGET;
        }
        if (source == null) {
            return DiffKind.PHANTOM_TARGET;
        }
        if (target.version() < source.version()) {
            return DiffKind.STALE_TARGET;
        }
        if (target.version() > source.version()) {
            return DiffKind.TARGET_AHEAD_OR_INCOMPARABLE;
        }
        if (target.deleted() != source.deleted()) {
            return DiffKind.PAYLOAD_MISMATCH;
        }
        if (!java.util.Objects.equals(
                target.canonicalDigest(),
                source.canonicalDigest())) {
            return DiffKind.PAYLOAD_MISMATCH;
        }
        return DiffKind.MATCH;
    }
}
~~~~

### 32.1. Scope and limits of this classifier

- `source == null` does not prove deletion unless scan scope and completeness hold.
- Target ahead of source may stem from boundary skew rather than corruption.
- Numeric version checks hold only when the source enforces monotonic versions within that domain.
- Deleted records may carry explicit tombstones rather than `null`.
- Both digests must use the exact same canonicalization rules.
- This is strictly a **diff classifier**, not a full repair engine.
- It never replaces snapshot boundary guarantees or transactional consistency.
- Never leak target credentials or tenant PII into raw reconciliation logs.

### 32.2. Decouple repair workers from classifiers

Action mapping:
- `MATCH` → no-op.
- `MISSING_TARGET` → version-guarded upsert of current source state.
- `STALE_TARGET` → upsert newer source state.
- `PHANTOM_TARGET` → verify authoritative absence, then apply versioned delete.
- `PAYLOAD_MISMATCH` → recompute transform and reindex.
- `TARGET_AHEAD_OR_INCOMPARABLE` → re-read and cross-check; never blindly overwrite.

Never auto-delete or overwrite based solely on a single diff taken across unaligned eventually consistent reads.

## 33. Schema evolution during recovery

A single rebuild may touch:
- Source schema v5.
- Historical event schemas v1, v2, and v3.
- Target index mapping v4.

Replaying historical events blindly through only the newest decoder causes:
- Unknown fields dropped silently.
- Broken type conversions.
- Shifted timestamp or currency precision.
- Misread delete semantics.
- Unhandled legacy event types.

### 33.1. Schema version in envelopes

~~~~json
{
  "eventId": "evt-105",
  "schemaVersion": 2,
  "aggregateVersion": 19,
  "type": "BOOKING_CHANGED",
  "payload": {"amount": "12500.00"}
}
~~~~

If v3 switches to `amountMinor` (`long`), maintain:
- Versioned decoders.
- Deterministic upcasters.
- Strict field validation.
- Aligned canonical digests.
- Golden historical replay tests.
- Policy/transform version tracking.

### 33.2. Current-state rebuild vs. historical replay

When the source already stores v5 documents, a current-state rebuild can transform v5 records directly. By contrast, regenerating v2 event-time reports still requires legacy schema semantics to interpret old events accurately.

### 33.3. Transformation policy versions

Even with unchanged schemas, business transforms evolve:
- Status mappings.
- Revenue recognition rules.
- Publicly searchable attributes.

Replaying under a new policy version intentionally produces updated output. Reconcile strictly within matching **policy versions** rather than misdiagnosing intentional rule changes as event loss.

## 34. Multi-region setups, partitions, and failovers

Three-region system (VN / EU / US):
- Each region runs local CDC.
- Cross-region replication is asynchronous.
- Failovers shift source ownership.
- Identical events can appear across regions.

### 34.1. Never mix tokens across regions

A MongoDB resume token from one deployment is not portable to another. Kafka partition offsets in EU have no 1:1 correspondence with VN offsets.

Track explicitly:
- Source cluster/region identity.
- Partition/shard identity.
- Epoch/generation.
- Cursor/token semantics.
- Global business version where a single authority assigns it.

### 34.2. Duplicate deliveries during failover

Event E may emit from both region A and region B during failover. Consumers must enforce:
- `eventId`/`operationId` deduplication.
- Per-aggregate version guards.
- Zero double-counting on aggregates.
- Respect for active ownership/authority per failover protocol.

### 34.3. Concurrent multi-region writes

When two regions mutate the same key without global total order:
- Current-state projections need explicit conflict-resolution rules.
- Identical scalar version numbers can collide.
- Reconciliation must honor authoritative winners or sibling models.
- Never blindly pick “whichever message arrived last”.

### 34.4. Resharding

When shards split or merge:
- Cursor lifecycles reset/branch.
- Consumer partition assignments move.
- Ordering domains split or merge.
- Checkpoints must transition using provider-supported parent/child protocols.

Do not misclassify every offset jump post-reshard as lost data, yet never ignore shard-handoff lineage gaps required by the API.

## 35. End-to-end scenario: recovering after losing a segment

Setup:
- Source NoSQL holds 10 million bookings.
- Pipeline: Source → CDC → broker → search index.
- Consumer stopped for 30 hours.
- Stream retention covers only recent hours, dropping mutations from early in the outage.
- Source receives 5,000 live writes/s.
- Search index lacks recent creates, updates, and deletes.
- Live customer search stays active.

### 35.1. Initial triage

Verify:
- Last durable checkpoint C.
- Current oldest retained cursor.
- Exact partitions missing history.
- Search index checkpoint/version.
- Whether an outbox ledger or secondary archive exists.
- Data classes and business impact.
- Whether degraded-freshness indicators are permitted.

### 35.2. Refuse to seek to `latest`

Seeking to `latest` and resuming means:
- Subsequent updates process normally.
- Entities changed solely inside the lost slice remain permanently wrong.
- Deleted bookings remain searchable forever.

Execute a proper recovery plan instead.

### 35.3. Protect live production

- Block booking confirmation flows from trusting Search read models.
- Display degraded freshness notices in UI if appropriate.
- Keep authoritative writes flowing cleanly at the source.
- Cap recovery read/write rate budgets.
- Guard source p99 and customer traffic.

### 35.4. Build the staging projection

- Provision a new search index with verified mappings.
- Establish a safe snapshot+stream capture boundary.
- Scan source records into staging via throttled pagination/checkpoints.
- Tail versioned CDC events across and after the boundary.
- Ensure creates and deletes during scanning are captured cleanly.

### 35.5. Verify completeness

- Reconcile key membership and counts by tenant/range at a valid boundary.
- Compare `sourceVersion` and canonical digests.
- Check for phantom records.
- Confirm search refresh visibility.
- Confirm per-partition CDC catch-up.
- Run representative business queries.
- Verify tenant authorization filters.

### 35.6. Cut over

- Run canary queries against staging.
- Swap read alias/routing.
- Continue tailing live CDC without interruption.
- Monitor p99 latency, errors, drift, and lag.
- Retain the old index temporarily for policy rollback.

### 35.7. Post-incident follow-up

- Why did the consumer stay down 30 hours?
- Why was retention undersized?
- Were time-to-expiry alerts missing?
- Did any unrecoverable historical gaps remain, and were stakeholders notified?
- Update runbooks and schedule gap-recovery drills.
- Record actual RTO and RPO achieved.

## 36. Retries, backoff, and ambiguous timeouts

A CDC target write can time out after the target already committed it. Treating every timeout as a confirmed failure and retrying blindly risks:
- Duplicate writes.
- Safe absorption under proper versioned upserts.
- Double-counting in incremental aggregates without `eventId` dedup.
- Duplicate external notifications without dedicated idempotency.

### 36.1. Failure classification

| Error | Handling |
| --- | --- |
| Transient network timeout | Bounded retry/backoff + idempotence |
| Target rate limit | Honor Retry-After / admission control |
| Expired source cursor | Stop retrying token; trigger gap recovery |
| Unknown schema | Quarantine; deploy fix/upcaster |
| Permission denied | Fix credentials/roles; never spin endlessly |
| Permanently invalid record | DLQ + tracked reconciliation |
| Checkpoint conflict / rebalance | Fence old worker / reassign partition |
| Invalid snapshot boundary | Restart capture/rebuild protocol |
| Target version newer than event | Dedup / version guard; skip overwrite |
| Ambiguous delete/absence | Verify against authoritative source before deleting |

### 36.2. Retries require deadlines

When an event stalls persistently:
- Never block a partition silently without alerts.
- Never skip blindly just to advance checkpoints.
- Route to DLQ/quarantine per contract.
- Assign clear remediation owners and SLAs.
- Monitor oldest failing event age and impact.

### 36.3. Never conflate retry, replay, and rebuild

**Retry:** re-attempting one failed operation or event.

**Replay:** re-processing retained history from a checkpoint or ledger.

**Rebuild:** reconstructing a projection from source state plus subsequent changes.

Each carries distinct cost, correctness preconditions, and blast radius.

## 37. Fault injection and gap-recovery verification

| Scenario | Fault injected | Expected outcome |
| --- | --- | --- |
| Crash after target write, before checkpoint | Kill between write and checkpoint | Replay applies idempotently; zero duplicate effects |
| Crash after checkpoint, before target apply | Simulate anti-pattern | Test catches dropped event and drift |
| Consumer offline within retention | Short pause | Resumes and catches up cleanly |
| Consumer offline past retention | Extended pause | Fails loudly; refuses blind seek-to-latest |
| Invalid resume token | Supply expired token | Transitions cleanly into recovery workflow |
| Connector partial batch publish | Drop one broker ACK | Connector never checkpoints past unpersisted event |
| Out-of-order events | Deliver v20 before v19 | Target refuses version regression |
| Duplicate events | Deliver same `eventId` 3× | Single logical effect |
| Lost delete | Drop delete v20 | Reconciliation flags phantom record |
| Snapshot scan under live writes | Create/update/delete mid-scan | No mutations missed across pages |
| Rebuild without snapshot boundary | Start stream after scan | Test exposes race and rejects method |
| Staging tail gap | Drop event mid-rebuild | Cutover blocked automatically |
| Zombie old worker | Unpause old worker post-failover | Fencing/version guard blocks stale write |
| Search bulk partial failure | Fail one item mapping | Batch stays un-checkpointed |
| Mixed v1/v3 schemas | Inject legacy event shapes | Upcasters/quarantine behave accurately |
| Same counts, swapped keys | Swap keys A and B | Digest/membership diff detects mismatch |
| Hard delete + stale target | Absent at source, present at target | Boundary check purges phantom |
| Current state matches, audit missing | Drop intermediate transitions | Refuses claiming full historical audit recovery |
| Region failover | Switch stream authority | Token/epoch handoff stays clean |
| Negative net catch-up | Arrival ≥ processing rate | Alert fires; triggers scaling/rebuild |
| Connector lag approaching expiry | Shrink retention margin | Alerts fire prior to gap |
| Privacy erasure | Restore old backup | Scrubbed PII does not resurrect |

### 37.1. What test reports must record

- Source events and commit boundary.
- Durable checkpoints before and after recovery.
- Oldest retained stream position.
- Partition, shard, and epoch metadata.
- Target versions and canonical row digests.
- Event apply/audit trail.
- Recovery state transitions.
- Missing and phantom keys detected.
- Search visibility checks.
- End-to-end freshness achieved.
- Invariant checks.
- Measured time-to-recover.

### 37.2. Never verify merely that consumers report `RUNNING`

A passing test proves:
- Zero missing required state.
- All deletes reflected.
- Zero stale overwrites.
- Zero duplicate business side effects.
- Valid per-partition progress.
- Passing boundary reconciliation.
- Correct API query responses and tenant isolation.

## 38. Runbook when a CDC segment is lost

### Step 1 — Stop assuming “it’s just lag”

- Inspect subscription/resume error details.
- Compare checkpoints against oldest retained stream positions.
- Inspect connector offsets, broker retention, and DLQs.
- Scope affected partitions, tenants, and tables.

### Step 2 — Preserve evidence

- Snapshot existing checkpoint tokens/metadata untouched.
- Capture error classes and timestamps.
- Record source/sink deployment versions.
- Keep raw PII and secrets out of public incident tickets.
- Preserve logs/archives within authorized retention.

### Step 3 — Assess business impact

- Are search results stale or missing?
- Are financial/operational reports skewed?
- Are privacy/delete requests unreflected?
- Do customer-facing booking APIs depend on the projection?
- Was event-derived audit or billing history lost?
- Must high-risk features degrade or lock down temporarily?

### Step 4 — Choose replay or rebuild

- Full history intact → controlled replay from checkpoint.
- Localized key drift with intact source → targeted backfill.
- Broad history loss on a current-state projection → staging snapshot + CDC tail.
- Lost event-time history where source keeps current state only → reconcile external ledgers and disclose recovery limits.

### Step 5 — Establish the boundary

- Set provider-supported stream capture and snapshot frontiers.
- Prevent fresh gaps while rebuilding.
- Fence legacy writers.
- Enforce source/sink rate budgets.
- Track execution under a formal `recoveryId`.

### Step 6 — Execute

- Backfill source state through canonical transforms.
- Apply tail CDC updates idempotently.
- Propagate deletes and tombstones.
- Monitor all partitions continuously.
- Quarantine schema/target failures.
- Never checkpoint prior to durable apply.

### Step 7 — Verify

- Key counts and membership.
- Versions and canonical digests.
- Phantom/delete verification.
- Aggregate invariants.
- Per-partition watermarks.
- Search visibility refresh.
- Tenant access isolation.
- Event-derived history coverage.

### Step 8 — Cut over

- Canary validation.
- Controlled alias/routing swap.
- Uninterrupted live CDC tailing.
- Active rollback path.
- Monitor p99, drift, lag, and errors.

### Step 9 — Close out

- Mark `recoveryId` COMPLETE strictly post-verification.
- Document any permanently unrecoverable historical gaps.
- Conduct a blameless postmortem.
- Fix retention budgets, alerts, checkpoints, or connectors.
- Schedule regular gap-recovery drills.

## 39. Common misconceptions

1. **“Consumer lag means events are lost.”** Lag recovers normally while retention holds.
2. **“Consumer at `latest` means data is right.”** Earlier events might have been skipped or dropped.
3. **“Any numeric offset jump proves lost events.”** Often false under compaction, control records, or filtering.
4. **“One global max offset represents all partitions.”** Each partition tracks an independent checkpoint.
5. **“Resume tokens can be incremented like integers.”** Many tokens are strictly opaque.
6. **“Keep retrying an expired cursor and it will eventually succeed.”** Purged history never comes back.
7. **“Seek to `latest` is a fast recovery fix.”** Resumes future traffic while abandoning missed history.
8. **“Restarting the connector recreates expired retention events.”** False.
9. **“Checkpointing before apply prevents duplicates.”** It risks silent data loss instead.
10. **“Checkpointing after apply guarantees exactly-once.”** Crashes can still redeliver; idempotence is required.
11. **“Broker transactions cover external search indexes.”** Separate transactional boundaries.
12. **“Moving failing events to DLQ means the projection is healthy.”** DLQ items require repair and reconciliation.
13. **“A full-state v20 event needs all prior versions to update a current-state projection.”** Often unnecessary when v20 holds full authoritative state.
14. **“A v20 delta event can safely skip v17–v19.”** Generally false.
15. **“A current-state snapshot reconstructs full audit history.”** Intermediate transitions are gone.
16. **“Notifications can replay just like projection upserts.”** Resends duplicate user messages.
17. **“Rebuilding current financial balances equals recovering the ledger.”** False.
18. **“Scanning the source first and subscribing to CDC afterward is safe.”** Drops writes made during the scan.
19. **“Capturing the stream before scanning suffices on every engine.”** Still requires valid snapshot/version/delete protocols.
20. **“A multi-page scan automatically yields consistent snapshot H.”** Not without point-in-time read consistency.
21. **“Comparing source and target right away always yields true diffs.”** Unaligned timing and refresh lag cause false positives.
22. **“Differing raw JSON hashes prove wrong state.”** Formatting, field order, or extra derived fields differ.
23. **“Equal row counts prove projections are accurate.”** Swapped keys or missing+extra rows cancel out.
24. **“Matching projection versions guarantee accurate fields.”** Transformation bugs can occur at the same version.
25. **“Matching hashes prove every global business invariant.”** Hashes cover only canonicalized fields.
26. **“Upserting all surviving source rows fixes deletes.”** Phantom records remain stranded at the target.
27. **“Deleting from the target requires no tombstone.”** Late stale replays resurrect records.
28. **“Keeping tombstones forever costs nothing.”** Costs storage, compaction, and privacy exposure.
29. **“Sufficient retention at recovery start guarantees completion.”** Catch-up lag may outrun remaining retention.
30. **“Consumer rate 25k vs. source 20k drains backlog at 25k/s.”** Net catch-up is only 5k/s.
31. **“Compacted topics retain every historical transition.”** They retain latest values per key, pruning history.
32. **“Kafka offset 800 on partition A and 300 on B make global offset 800.”** False.
33. **“MongoDB resume tokens are portable and hand-editable.”** False.
34. **“Change Stream `fullDocument` lookup always returns the exact post-image at that event.”** Concurrent writes can shift it.
35. **“DynamoDB Streams can act as a permanent unlimited audit log.”** Retention is bounded.
36. **“Redis Streams pending entries survive stream trimming.”** Trimmed entries lose payload availability.
37. **“Schema replay only needs the newest decoder.”** Old events need versioned decoders/upcasters.
38. **“Bulk HTTP 200 means every indexed item succeeded.”** Per-item errors can sit inside the response body.
39. **“Switching an alias atomically coordinates consumer checkpoints.”** Requires explicit transition coordination.
40. **“In-place rebuilds are always safer than staging rebuilds.”** Exposes partial/broken views to users.
41. **“Full scans have zero impact on production NoSQL.”** Consumes CPU, IOPS, and read capacity.
42. **“Any read replica is fresh enough for reconciliation.”** Consistency contracts vary.
43. **“Replaying old events can re-confirm bookings.”** Dangerous duplicate business side effects.
44. **“Versioned upserts solve multi-leader conflicts automatically.”** Requires explicit conflict resolution/authority.
45. **“Recovery is COMPLETE as soon as the job finishes.”** Requires boundary reconciliation.
46. **“Every data fix requires replaying all events.”** Targeted state repairs suffice when semantics allow.
47. **“Every diff indicates a lost CDC event.”** Could stem from refresh lag, schemas, or transform bugs.
48. **“Intact source snapshots keep GDPR erasures safe.”** Restoring old backups can resurrect erased PII.
49. **“Gap recovery never happens, so no need to rehearse.”** Retention limits and outages make drills essential.
50. **“Monitoring one consumer-lag metric is enough.”** Requires end-to-end freshness and reconciliation.

## 40. Exercise: CDC recovery for a three-region reservation platform

System profile:
- Java 21 services.
- NoSQL Bookings source store.
- Partitioned CDC relay to a message broker.
- Search index, booking counts, and analytics projections.
- 5,000 source writes/s.
- Consumer max processing rate: 8,000 events/s when healthy.
- Consumer outage lasted 6 hours.
- Stream retention is finite, and several partitions hold less than 6 hours of history.
- Several delete events and price updates fell inside the expired gap.
- One user had permissions revoked during the outage.
- Search remains live in degraded mode.
- A staging index can be provisioned, while a full current-state snapshot takes 2 hours.

### Part A — Distinguishing lag from gaps

1. Under what condition would the 6-hour outage cause lag only?
2. When does a saved checkpoint become invalid?
3. Why does a jump in numeric offsets not prove missing events?
4. Across what scope must earliest retained positions be checked?
5. Why should you refuse seeking to `latest` to close the incident?

### Part B — Net catch-up math

Given:
- Source rate: 5,000 events/s.
- Recovered consumer rate: 8,000 events/s.
- Backlog: 18 million events.

Calculate:
- Net catch-up drain rate.
- Minimum idealized time to clear backlog under steady rates.
- Why retention must outlast the entire catch-up duration, not just the outage.

**Hint:** Net rate is 3,000 events/s; 18 million / 3,000 = 6,000 s (~100 minutes).

### Part C — Checkpoint crash

Timeline:
- Read event E.
- Persist checkpoint after E.
- Crash before updating target.

1. What went wrong?
2. If you swap the order to apply-then-checkpoint, what new risk appears?
3. What idempotency or transaction guards are required?
4. During a consumer rebalance, how do you fence the stale owner?

### Part D — Snapshot + CDC boundary

Scan runs from 09:00 to 11:00:
- Booking B updates at 09:30.
- Source scanner read B at 09:10.
- Consumer starts CDC subscription only at 11:01.

1. Which event is lost?
2. Why does stream-before-scan still require overlap/version guards?
3. How would a globally consistent snapshot H solve this?
4. If the provider lacks global snapshot H, what protocol applies?
5. What happens if retention expires mid-staging rebuild?

### Part E — Missing deletes

Source deleted B-901:
- Search still returns B-901.

1. Why does upserting all surviving source rows fail to purge the phantom?
2. How do membership scans or tombstone ledgers fix it?
3. How do versioned deletes block stale update resurrection?
4. What privacy erasure risks arise when restoring old backups?

### Part F — Reconciliation

Given:

~~~~text
Source:
  A v10 status=CONFIRMED
  B v20 status=CANCELLED
  C deleted v7
  D v5 status=CONFIRMED

Target:
  A v10 status=CONFIRMED
  B v18 status=CONFIRMED
  C v6 status=CONFIRMED
  E v2 status=PENDING
~~~~

1. Classify A, B, C, D, and E.
2. Which rows require upserting?
3. Which rows require delete/tombstone?
4. If source and target are read across mismatched boundaries, what false diffs could appear?
5. Would comparing record counts alone catch these issues?

### Part G — Bucketed hashing

1. Partition keys into 256 deterministic buckets.
2. Compute counts/digests under the same canonical transform version.
3. When bucket 17 mismatches, outline drill-down steps.
4. Why does snapshot boundary alignment still matter?
5. How must canonicalization normalize decimals, time zones, and nulls?

### Part H — Engine-specific recovery

Compare:
- MongoDB Change Streams: resume tokens and oplog windows.
- DynamoDB Streams: shard sequences and retention.
- Kafka: partition offsets, compaction, and tombstones.
- Redis Streams: consumer groups, PEL, and trimming.
- Debezium: connector offsets, snapshots, and schema history.
- Search sinks: per-item bulk failures, refresh, and aliases.

For each, answer:
1. What constitutes a valid checkpoint?
2. How do you detect expired history?
3. What are the replay semantics?
4. When is snapshot/backfill required?
5. How to protect target from stale/duplicate writes?

### Part I — Event-derived vs. state-derived projections

Suppose you need:
- Count of bookings currently CONFIRMED.
- Hourly count of bookings transitioning `CONFIRMED → CANCELLED`.
- A financial adjustment ledger.
- Search index results.

Which can rebuild from current-state source alone, and which require historical events or durable ledgers?

### Part J — Multi-region

1. Why cannot VN tokens be applied blindly in EU?
2. During region failover, why are source identity and epoch needed?
3. If the same event emits from two regions, how do you deduplicate it?
4. If two regions generate concurrent versions with the same number, is a scalar version guard enough?
5. How does resharding impact checkpoints?

### Part K — Recovery orchestration

Design a state machine covering:
- `DETECTED`.
- `SCOPED`.
- `FENCED`.
- `REPLAYING` or `SNAPSHOTTING`.
- `CATCHING_UP`.
- `VERIFYING`.
- `READY_FOR_CUTOVER`.
- `CUTOVER`.
- `MONITORING`.
- `COMPLETE`.

For each state define:
- Inputs.
- Persisted state/checkpoint.
- Failure handling.
- Owner/operator.
- Metrics.
- Transition guards.

### Part L — Fault injection

Design at least 12 tests covering:
1. Worker crash after checkpoint, before target write.
2. Crash after target write, before checkpoint.
3. Retention expired.
4. Invalid resume token.
5. Broker partial batch publish.
6. Poison schema event.
7. Out-of-order v20 followed by v19.
8. Duplicate delta event.
9. Missing delete.
10. Snapshot scan concurrent with creates/updates/deletes.
11. Search bulk partial failure.
12. Zombie worker after rebalance.
13. Region failover.
14. Premature tombstone GC.
15. Rebuild attempting to replay user notifications.
16. Index alias swap while live tail continues.

Specify expected source/target state, checkpoints, drift assertions, SLOs, and pass/fail evidence.

### Part M — Design critique

A teammate proposes:

> “If CDC loses three hours, just reset the consumer offset to `latest` to resume, then run a full source scan upserting all records into the live search index. No deletes are needed because non-existent records won't emit events. Comparing raw JSON hashes is fine; once record counts match, declare recovery done. And replay historical events into the email/payment consumers too so nothing gets missed.”

Analyze all flaws:
- Lost history.
- Snapshot/stream gap.
- Phantom deletes.
- Races with live projectors.
- Non-canonical hashes.
- False-positive count matches.
- Duplicate business side effects.
- Missing consistent boundary.
- Absence of staging, cutover, and rollback.
- Lack of retention, catch-up, and correctness telemetry.

### Solution outline

A sound recovery plan:
- Halts any blind skip-history action.
- Scopes missing partitions and business impact.
- Replays if retained history exists; otherwise uses **consistent snapshot + CDC tail**.
- Builds into an isolated staging projection.
- Enforces versioned upserts/deletes, `eventId` dedup, and `sourceWatermark`.
- Reconciles key membership, versions, digests, and aggregates at aligned boundaries.
- Cuts over only after checkpoints, visibility, and correctness pass verification.
- Never replays email/payment side effects as projection writes.
- Tracks time-to-retention-expiry, drift, recovery RTO/RPO, and post-cutover health.
- Discloses any non-reconstructible historical transitions when sources hold current state only.

## 41. Pre-production operations checklist

1. **Are authoritative sources and every derived projection explicitly mapped?**
2. **Does every stream/partition store durable checkpoints and owner epochs?**
3. **Do checkpoints advance strictly after required target effects are durable?**
4. **Are idempotent applies and `eventId`/version deduplication enforced?**
5. **Do version guards block out-of-order stale overwrites?**
6. **Are deletes and tombstones applied and retained through the required horizon?**
7. **Is earliest retained position compared continuously against checkpoints?**
8. **Do alerts fire before backlog nears retention expiry?**
9. **Is required catch-up throughput measured and provisioned?**
10. **Do consumer restarts resume via provider-supported token APIs?**
11. **Are opaque resume tokens left unparsed and unmutated?**
12. **Do monitoring and errors separate invalid cursors, poison events, and connection lag?**
13. **Does DLQ handling define clear owners and reprocessing SLAs?**
14. **Do runbooks cover replaying intact retained history?**
15. **Do recovery plans cover scenarios where log history expired?**
16. **Is the snapshot+stream boundary verified against your exact database/connector?**
17. **Are creates, updates, and deletes inside scan windows covered cleanly?**
18. **Are snapshot pagination and read consistency semantics verified?**
19. **Are staging projections and controlled cutovers used for large rebuilds?**
20. **Are stale workers fenced cleanly to block zombie writes?**
21. **Are per-partition watermarks and catch-up gates defined?**
22. **Are targeted key/range repairs supported where appropriate?**
23. **Does reconciliation verify counts, membership, versions, and canonical digests?**
24. **Do comparisons enforce identical schema/transform policy versions?**
25. **Are teams barred from trusting row counts or raw JSON hashes alone?**
26. **Are phantom target records from missed deletes actively purged?**
27. **Does tombstone retention cover the full replay horizon?**
28. **Are current-state rebuilds distinguished clearly from historical event recovery?**
29. **Are accidental external side effects blocked during replay?**
30. **Do financial/audit pipelines maintain separate ledgers if CDC loses history?**
31. **Are source scan and backfill read/write budgets rate-limited?**
32. **Do bulk search sinks handle per-item failures cleanly?**
33. **Is search refresh visibility verified post-write?**
34. **Are read correctness, authorization, and tenant isolation tested?**
35. **Do recoveries maintain a `recoveryId`, audit trail, and rollback plan?**
36. **Are SLOs set for drift, retention risk, projection lag, and rebuild RTO?**
37. **Do fault-injection tests exercise retention expiry, snapshot races, dropped deletes, and rebalances?**
38. **Are multi-region source identities, epochs, and shard lifecycles handled?**
39. **Do privacy erasures and backup restores block resurrecting deleted PII?**
40. **Is `COMPLETE` marked strictly after reconciliation succeeds at a valid boundary?**

**Conclusion:** In NoSQL architectures built on **events and CDC**, consumers can stay healthy-looking after an outage while **read models silently drift from the source** if any slice of history was skipped or expired past retention. Always separate **recoverable lag** from **unreplayable history gaps**, advance checkpoints strictly after durable applies, guard against duplicates and out-of-order replays using **`eventId` and `sourceVersion`**, and reconcile **key membership, deletes, versions, and canonical contents** at an aligned comparison boundary. When history survives, controlled replay is shortest; when history expires, use a **gap-free source snapshot paired with CDC tailing**, typically inside a staging projection verified before cutover. Never pretend current snapshots recover lost **historical side effects or audit events**, and never seek to `latest` and declare health. Validate with **retention-risk telemetry, checkpoint lag, source–projection drift checks, phantom-delete detection, fault injection, recovery RTO drills, and business invariants**—so “recovered” is an evidence-backed conclusion, not merely a running worker process.