# Late-Arriving Writes, Same-Timestamp Collisions, and Merge Rules

## 1. Core Problems in Specialized Data Stores

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses several NoSQL models: MongoDB for documents, Redis for key-value, Cassandra for wide-column, and Neo4j for graphs. In **specialized stores**—especially time-series storage, event analytics, search indexes, and time-ordered read models—three problems appear simultaneously:

1. Events **arrive late or out of order**: the business occurrence happened before the store received the data.
2. Multiple records share the **same timestamp**: they may be distinct events, retransmitted records, or corrections of the same measurement.
3. The store needs **merge rules** on rewrite: ignore duplicates, update with the newer version, merge fields, append, or retain edit history?

Suppose a temperature sensor sends events:

~~~text
eventId     eventTime UTC              receivedAt UTC            temp
e-101       2026-11-29T08:00:00Z       2026-11-29T08:00:01Z      24.5
e-102       2026-11-29T08:00:10Z       2026-11-29T08:00:11Z      24.7
e-101       2026-11-29T08:00:00Z       2026-11-29T08:02:20Z      24.5  (retry)
e-103       2026-11-29T07:59:40Z       2026-11-29T08:05:00Z      24.3  (late)
e-104       2026-11-29T08:00:10Z       2026-11-29T08:05:01Z      24.8  (same timestamp as e-102)
e-102       2026-11-29T08:00:10Z       2026-11-29T08:06:00Z      24.9  (revision 2)
~~~

If the key is only <code>(deviceId,eventTime)</code>, the system may overwrite <code>e-102</code> with <code>e-104</code> even though they are two independent events. If receipt time is used instead of occurrence time, event <code>e-103</code> lands in the wrong time window. If every delivery is appended, the retry of <code>e-101</code> can be double-counted. If a "last-arrived wins" rule is applied, a late-arriving old revision can overwrite a newer revision.

**A proper design must separate three dimensions:** *business time*, *event identity*, and *version order*. A timestamp is not inherently an event ID; arrival time is not inherently a version.

### 1.1. Learning Objectives

After this lesson, learners can:

- Distinguish event time, ingestion time, processing time, and version update time.
- Identify late-arriving data, out-of-order data, duplicate delivery, duplicate timestamps, and corrections.
- Define identity, idempotency keys, source sequence/version, and conflict-handling policies.
- Write a **deterministic** merge operation independent of arrival order when business rules allow.
- Choose among append-only, conditional upsert, versioned history, or aggregate retraction strategies.
- Understand watermarks/allowed lateness and their impact on time windows.
- Compare limitations of time-series stores, PostgreSQL/TimescaleDB, ClickHouse, Elasticsearch/OpenSearch, and NoSQL read models.
- Design Java ingestion/retry/reconciliation and test with late events, same-time collisions, and concurrent revisions.
- Measure lag, duplicate rates, conflicts, backfills, and aggregate accuracy.
- Establish a contract regarding accepted data, time-accurate data, and how published results are corrected.

### 1.2. Terminology Used Throughout

| Term | Meaning | Example |
|---|---|---|
| Event time | Time the event **occurred** according to the source | 08:00:10 |
| Ingestion time | Time the system received/persisted the event | 08:05:01 |
| Processing time | Time the consumer processed the event | 08:05:04 |
| Source sequence | Ordering emitted by the source **within a defined scope** | sequence=9012 |
| Revision/version | Corrected version of the same logical event | revision=2 |
| Duplicate delivery | Receiving the same logical message again | e-101 received twice |
| Same-timestamp collision | Two distinct logical events sharing the same event time | e-102 and e-104 |
| Correction | A newer version replacing/amending an older version's content | e-102 revision 2 |
| Retraction | Removing the effect of a previously miscomputed entry | Subtracting 24.7 from the old sum |
| Watermark | Heuristic/contract marker of event-time progress | processed up to 07:59 |
| Allowed lateness | Period permitted to admit events after a window logically closes | 10 minutes |
| Canonical view | Single current state produced by merge rules | e-102 rev2 = 24.9 |
| Raw event log | Original records retained for audit/replay | both revisions if retained |

## 2. Four Time Axes That Must Not Be Mixed

An event should have at least:

~~~json
{
  "tenantId": "tenant-a",
  "deviceId": "sensor-17",
  "measurement": "temperature",
  "eventId": "e-103",
  "eventTime": "2026-11-29T07:59:40Z",
  "receivedAt": "2026-11-29T08:05:00Z",
  "revision": 1,
  "value": 24.3,
  "unit": "C"
}
~~~

<code>eventTime</code> determines placement in the temperature chart, hourly summary windows, and historical queries. <code>receivedAt</code> helps measure latency, investigate network issues, and enforce intake rules. <code>processingTime</code> can differ from receivedAt when consumer backlog is large. <code>revision</code> determines which version is valid when an event is corrected.

### 2.1. Timeline

~~~mermaid
sequenceDiagram
    participant D as Device
    participant Q as Queue
    participant J as Java consumer
    participant S as Specialized store
    D->>Q: e-103 eventTime=07:59:40
    Note over Q: Connection lost, message stays in queue
    Q->>J: e-103 at 08:05:00
    J->>S: Store at eventTime=07:59:40
    S-->>J: ACK
~~~

Correctly, the time-series chart places <code>e-103</code> at 07:59:40 (if retention/write policy allows), rather than plotting it as a measurement at 08:05:00 simply because Java just processed it.

### 2.2. Event Time and Ingestion Time Answer Two Different Questions

| Question | Time to Use |
|---|---|
| Average temperature from 07:00–08:00 | Event time |
| How many messages arrived in the last 5 minutes? | Ingestion time |
| How long did processing take after receipt? | Processing minus ingestion |
| Is a backfill causing backlog? | Ingestion/processing lag |
| Which version of 08:00 data was corrected? | Event time + version/change history |
| What dashboard result was previously published? | Requires publication/version time, not just event time |

### 2.3. Fixing Time Must Not Change Identity

A device may experience clock drift or emit timestamps without a timezone. If a timestamp is used as identity, correcting the clock can turn **the same logical event into a different key**. You need a stable <code>eventId</code> or identity based on `sourceId + sourceSequence`, plus a rekey/relocation workflow when `eventTime` is corrected.

### 2.4. UTC and Precision

Java <code>Instant</code> represents an absolute point in time; <code>LocalDateTime</code> **carries no timezone/offset**. Normalize to UTC for storage where appropriate, state precision explicitly (milliseconds, microseconds, nanoseconds), and avoid assuming all engines store the same precision.

Two events with different timestamp strings can still represent the same instant:

~~~text
2026-11-29T08:00:10Z
2026-11-29T15:00:10+07:00
~~~

They are equal instants. Conversely, if micro/nanosecond timestamps are truncated to milliseconds, **two distinct measurements can collapse onto the same timestamp**. Never base uniqueness solely on rounded timestamps.

## 3. Late-Arriving Data and Out-of-Order Data

A **late-arriving event** is an event whose event time is older than current time or older than the watermark at which a workflow already published/processed results. **Out-of-order** means receipt order does not match event-time order or source sequence. The two phenomena are related but not identical.

~~~text
Events by event time:
  A(08:00) -> B(08:01) -> C(08:02)

Order received by consumer:
  C(08:02) -> A(08:00) -> B(08:01)
~~~

If the 08:00 table/chunk is still writable, both A and B can still be placed at their proper event-time positions. However, a summary table that already closed the 08:00–08:01 window may need recomputation.

### 3.1. Common Causes

- IoT sensors going offline and flushing buffered readings later.
- Kafka partition or consumer group rebalances; multiple sources with independent ordering.
- Network retries, upstream queue backlogs, or rate limiting.
- Data replayed from a dead-letter queue.
- Backfills after incidents or schema changes.
- Device clock corrections, timezone changes, or timestamp precision changes.
- Source systems emitting correction events after the original record.
- Multiple pipelines writing to the same canonical store.

Never assume any queue guarantees global ordering across all keys. When an ordering guarantee exists, identify its **scope**: one partition, one device, one order, or the entire stream.

### 3.2. How Is Lateness Measured?

For each event with valid timestamps:

\[
lateness = receivedAt - eventTime
\]

This is a receipt-vs-occurrence offset, not equivalent to processing latency. If <code>lateness &lt; 0</code>, the device may have clock skew or `eventTime` expresses a future time; do not arbitrarily "clamp to 0" without tracking anomalies.

Define <code>processingLag = processedAt - receivedAt</code> to separate consumer bottlenecks from source delay.

### 3.3. "Late Data" Is Not Automatically Bad Data

An event arriving 30 minutes late can still be valid and mandatory to store for reconciliation. Depending on business SLAs, the system may:

- Accept it and update historical records/aggregates.
- Accept the raw event while deferring dashboard updates.
- Route it into a correction/reconciliation workflow.
- Quarantine it for inspection if it exceeds retention bounds or has suspicious values.
- Reject it with a documented reason (e.g., outside the intake contract), with clear audit logging.

A system **should not silently drop** events merely because their timestamp is earlier than the latest received event, unless that is a documented and tested business rule.

## 4. Three "Duplicate" Scenarios to Separate

~~~text
(1) Duplicate delivery:
    id=e-101, time=08:00:00, value=24.5, rev=1
    id=e-101, time=08:00:00, value=24.5, rev=1

(2) Same timestamp, different event:
    id=e-102, time=08:00:10, value=24.7, rev=1
    id=e-104, time=08:00:10, value=24.8, rev=1

(3) Correction of one event:
    id=e-102, time=08:00:10, value=24.7, rev=1
    id=e-102, time=08:00:10, value=24.9, rev=2
~~~

Lumping all three into "last write wins by timestamp" causes data loss or miscounting.

### 4.1. Duplicate Delivery

Two messages share the **same logical event identity** and the same revision/payload. To achieve an exactly-once *effect* in the read model, use an idempotency key or deterministic upsert. At-least-once queues regularly deliver duplicates even when the application consumer behaves correctly.

### 4.2. Same Timestamp, Different Event

Two distinct IDs at the same measurement timestamp can be completely valid: two sensor channels, multiple transactions, multiple readings exceeding timestamp precision, or two sources acting simultaneously. **Keep both** unless the business genuinely defines at most one value per `(tenant,device,measurement,time)`.

### 4.3. Revision of the Same Event

<code>e-102</code> rev2 is a correction of rev1. Policy may retain both versions in the raw store while showing only the highest revision in the canonical view. Do not permanently discard rev1 if compliance/audit or retraction calculations need the previous value.

### 4.4. Business Duplicate vs Byte Duplicate

Same `eventId+revision` with different payloads can be a **conflict**, not a harmless retry. Two different `eventIds` carrying the same source transaction ID can still be a duplicate business operation. Define event identity according to the producer contract, not just a hash of raw JSON bytes.

## 5. Choosing a Logical Key: Timestamp Alone Is Usually Insufficient

Key design determines whether accidental overwrites occur. A solid identity model for telemetry can be:

~~~text
logicalEventKey = (tenantId, sourceId, eventId)
revisionKey     = (logicalEventKey, revision)
timestamp       = eventTime
measurement     = temperature
~~~

If the source does not provide an `eventId`, you can substitute <code>(producerId, sequenceWithinProducer)</code> when the producer genuinely guarantees a unique sequence persistent across restarts. Hashing the payload is a limited option: field additions, JSON key order, canonicalization, or two identical measurements can lead to unintended results.

### 5.1. Keying for One Value per Time Slot

Some businesses specify: "each device has **at most one valid temperature value per minute**". Then the logical key can be:

~~~text
(tenantId, deviceId, metricName, minuteBucket)
~~~

and the merge rule selects the latest version for the **slot**, not per event. However, if the device actually measures ten times per minute and the system must retain every sample, a `minuteBucket` key will lose data. You must choose between *slot state* and *individual event history*.

### 5.2. Keys Must Be Invariant Across Retries

A Java consumer receiving an event twice must derive the **same identity/key**:

~~~text
tenantId: from authenticated producer context
sourceId: authenticated source identifier
eventId: source-assigned and immutable
eventTime: from validated original payload
revision: version of the same logical event
~~~

Do not generate <code>UUID.randomUUID()</code> on every write attempt if the event already has an ID; do not compute buckets using <code>Instant.now()</code> because a retry the next day would move the partition/chunk to a different day.

### 5.3. Multi-Tenant Isolation Is an Authorization Property, Not Just a Key

Adding `tenantId` to the identity prevents logical ID collisions across tenants, but does not by itself prevent cross-tenant queries. Application/IAM/DB permissions must enforce tenant scope on both write and read paths; never trust a self-declared `tenantId` from the user.

## 6. Raw History and Canonical Current State Are Different Products

A reliable design typically separates:

~~~mermaid
flowchart LR
    E["Events from devices/queues"] --> V["Validate + identify"]
    V --> R["Raw immutable history"]
    R --> M["Deterministic merge"]
    M --> C["Canonical per event/slot"]
    C --> A["Aggregates / downsampled views"]
    A --> U["Dashboard API"]
    C --> Q["Reconciliation"]
    R --> Q
~~~

The **Raw store** answers "which messages were actually received, at which revision, and when?". The **Canonical store** answers "what is the current valid value of a logical event or time slot?". **Aggregates** answer "what are the sum, average, and min/max over a window under which policy?".

If you only store the latest record without retaining a way to reconstruct prior data, a correction can leave the system unable to explain why yesterday's dashboard differs from today's. If you only store raw events without query-time deduplication or canonical materialization, each retry can be double-counted.

### 6.1. Three-Layer Pattern

| Layer | Key | Write | Read |
|---|---|---|---|
| Raw ingestion | ingestionId/eventId + revision + metadata | Append, preserve original trace | Audit, replay |
| Canonical events | stable logical event key | Conditional upsert by revision | Validated current data |
| Aggregates | dimension + event-time bucket | Recompute/delta/retraction | Dashboards, alerts |

A small system may combine raw and canonical if it accepts the risk and can replay from Kafka/source. Even then, document source retention and the recovery plan; "having a queue" does not mean it keeps history forever.

### 6.2. Invariants to Write into the Contract

- Each logical event has **at most one canonical revision**.
- Two distinct event IDs sharing a timestamp are preserved if the business allows.
- Higher revision beats lower revision, **regardless of arrival order**.
- Same event ID + same revision + same payload is a no-op.
- Same event ID + same revision with a different payload is a conflict/quarantine or follows a documented tiebreaker, never chosen randomly.
- Each aggregate corresponds to a set of canonical events at a known version/watermark.
- Events past retention have an explicit handling path, never silently erased from audit trails.

## 7. Intake Contract and Message Classification

After parsing/validating, Java should classify by identity/version and business rules:

| Case | Condition | Illustrative Default Action |
|---|---|---|
| New | Key does not exist yet | Insert canonical, append raw |
| Exact duplicate | Same key/revision/payload | Canonical no-op, record dedupe metric |
| New revision | Same key, higher revision | Update canonical; fix aggregates |
| Stale revision | Same key, lower revision | Do not overwrite canonical; store raw if needed |
| Equal revision conflict | Same key/revision, different payload | Quarantine/alert, do not decide by arrival |
| Different ID same timestamp | Different logical key | Store both if schema allows |
| Late in retention | Older `eventTime` but valid | Insert into proper window, reconcile output |
| Too old to retain | Outside retention contract | Reject/quarantine or archive/rebuild |
| Future timestamp | Clock skew beyond threshold | Quarantine or apply dedicated policy |
| Invalid tenant/source | Unauthenticated | Reject, never store under another tenant |

**Note:** this is a sample policy for event history. A store holding *the latest state of a slot* may define different rules, which must be published explicitly and covered by integration tests for every row of the table.

## 8. Merge Rules Must Be Explicit and Deterministic

A merge function for the same logical event can return:

~~~text
merge(existing, incoming) -> outcome
outcome:
  INSERTED
  UPDATED
  DUPLICATE_NOOP
  STALE_IGNORED
  CONFLICT_QUARANTINED
  REJECTED_INVALID
~~~

Suppose the source provides monotonically increasing revisions for the same <code>(tenantId,sourceId,eventId)</code>:

~~~text
existing absent                  -> INSERT
incoming.revision > existing.rev -> UPDATE
incoming.revision < existing.rev -> IGNORE_STALE
incoming.revision = existing.rev:
  normalizedPayload identical    -> DUPLICATE_NOOP
  normalizedPayload differs      -> CONFLICT
~~~

If revisions 3, 1, 2 arrive in random order, the final canonical state is still **revision 3**. If <code>receivedAt</code> were used to pick the latest, a late-arriving revision 1 could overwrite revision 3.

### 8.1. Whole-Record Replacement vs Field-Level Merge

**Whole-record replacement**: a new revision replaces the entire canonical content (except store-managed metadata). Suitable when producers send **full snapshots**.

**Field-level merge**: a message contains a patch of individual fields. You must define:

- Does omitting a field in a patch mean "keep unchanged" or "delete"?
- Does a `null` field mean "delete" or "unknown"?
- If two sources update different fields, is the revision global or per-field?
- If two sources edit the same field, which authority wins?
- Can the patch be applied atomically in storage?

Do not use blind map merges or overwrite all fields with a new payload if the source only sends partial updates.

### 8.2. Who Issues the Version?

| Ordering Field | Advantage | Limitation |
|---|---|---|
| Sequential source revision | Reflects source order | Source must guarantee durability and scope |
| Authority/database version | Single deciding owner | Version must be propagated in the event |
| Event time | Useful for bucketing | Same-timestamp collisions, clock skew, corrections |
| Ingestion time | Easy to record at collector | Receipt order differs from business order |
| Source physical timestamp | Convenient for audit | Clock skew, no total order |
| Source priority + revision | Rules across multiple sources | Requires governance when sources change |
| Payload hash | Detects duplicates/conflicts | Does not express which is newer |

If multiple independent sources do not share a version authority, a **business-correct** order cannot be inferred merely by comparing <code>receivedAt</code>. Ownership priority, reconciliation, vector clocks, or a data-type-appropriate CRDT may be required.

### 8.3. Equal-Revision Conflict

If the same `eventId/revision` has differing payloads, a tie-breaker can yield a **deterministic** outcome (e.g., source priority), though that does not prove the result is more accurate. For safety/financial data, conflicts typically must be quarantined and resolved rather than silently picking the payload with a larger lexical hash.

If the business permits selection by the tuple <code>(domainRevision, sourcePriority, stableOperationId)</code>, document the rule clearly and test by permuting all message orders. Never allow thread execution order or OS timestamps to act as an accidental tie-breaker.

### 8.4. Properties of a Good Merge

- **Idempotent:** <code>merge(merge(state,e),e) = merge(state,e)</code>.
- **Convergent:** replaying the same set of revisions produces the same canonical value.
- **Order independent:** independent of arrival order when version and conflict policies allow.
- **Auditable:** explainable why rev3 was chosen and rev2 was ignored.
- **Bounded:** poison messages do not cause infinite consumer retries.

These properties do not hold automatically if operations add numbers, append to lists, reset TTLs, or overwrite `receivedAt` on every retry. Merge logic and side effects must be designed across the entire workflow.

## 9. Watermarks Track Event-Time Progress, Not System Clocks

In stream processing, a **watermark** represents a progress marker in event time used to decide when a window can emit/finalize results. A common strategy:

\[
W = \max(\text{observed eventTime}) - \Delta
\]

Where <code>Δ</code> is the expected out-of-order bound. This is only **one way to generate watermarks**, not a mandatory rule for all stream processors.

~~~text
max observed eventTime:   08:12:00
out-of-order bound:       00:03:00
watermark:                08:09:00
~~~

An event at 08:05 arriving now is behind the watermark; it may still be stored raw or update the window depending on allowed lateness and retention. A watermark is not itself a command to "delete all older records".

### 9.1. Allowed Lateness Is a Separate Concept

For window `[08:00,08:10)`:

- The processor may emit an initial result when the watermark passes 08:10.
- If allowed lateness is 5 minutes of **event time**, results may still be updated until the watermark passes 08:15, depending on framework semantics.
- An event arriving after the final cutoff can go to a side output/quarantine or a historical correction workflow.

Do not assume Spark, Flink, Kafka Streams, and managed services share identical terminology or post-closure window behavior. Terms like "grace period", "allowed lateness", and "retraction/update mode" vary in semantics by tool and version.

### 9.2. A Silent Source Can Hold Back the Watermark

If the system aggregates watermarks across multiple partitions/sources, an idle source emitting no events can delay window closing. Some processors offer idleness detection, per-partition watermarks, and watermark merging. Define how offline sources are handled instead of falling back to <code>Instant.now()</code> as the watermark for all devices.

### 9.3. Watermarks Are Not Retention

Watermarks serve **event-time window results**. Retention defines how long data/corrections are kept and permitted to be amended. An event arriving after allowed lateness but before the retention cutoff can still be written raw, while finalized aggregates require out-of-band recomputation.

### 9.4. An Illustrative Policy

| Lateness | Handling | Reason |
|---|---|---|
| Under 30 seconds | Normal online path | Monitor delay |
| 30 seconds to 10 minutes | Late accepted, update windows | May emit corrections |
| 10 minutes to 24 hours | Raw + scheduled recompute | Exceeds online processor grace |
| Over 24 hours | Quarantine/operational review | Depends on retention |
| Future event time past threshold | Clock-skew validation | Do not silently overwrite with receipt time |

These thresholds are **examples only**, not recommended defaults for every business domain.

## 10. Window Aggregation: Late Events and Revisions Change Results

Example: computing average temperature in the minute `[08:00,08:01)`:

~~~text
e-101 rev1: time=08:00:00, value=24.5
e-102 rev1: time=08:00:10, value=24.7

sum=49.2, count=2, avg=24.6
~~~

Arriving later:

~~~text
e-104 rev1: time=08:00:10, value=24.8 (DIFFERENT event from e-102)
e-102 rev2: time=08:00:10, value=24.9 (replaces rev1)
~~~

Correct canonical state:

~~~text
e-101 = 24.5
e-102 = 24.9
e-104 = 24.8

sum=74.2, count=3, avg≈24.733333
~~~

If every received message is blindly added to the window, the retry of `e-101` and both versions of `e-102` will be counted multiple times. When replacing `rev1` with `rev2`, subtract the old contribution and add the new one:

~~~text
sum'   = sum - oldValue + newValue
count' = count   (still the same logical event)
~~~

When adding `e-104`, it is a different event:

~~~text
sum'   = sum + 24.8
count' = count + 1
~~~

### 10.1. Three Ways to Update Aggregates

| Strategy | Approach | Trade-off |
|---|---|---|
| Recompute window | Query canonical events and recompute | Reliable, higher read/CPU cost |
| Delta/retraction | Subtract old, add new | Fast but requires strict idempotency |
| Versioned materialization | Each aggregate has a revision | Strong auditability; adds lifecycle |

Never apply a delta twice if a consumer crashes after updating the aggregate but before checkpointing. With multi-store updates, an outbox and replay/recompute ensure proper recovery.

### 10.2. Which Aggregates Are Hard to Correct?

- **SUM, COUNT:** invertible if the old contribution is known and state updates are safe.
- **AVG:** maintain `sum`/`count`; never compute an unweighted "average of averages".
- **MIN, MAX:** if an extreme value is modified/deleted, extrema usually must be recomputed.
- **Median, percentile:** no simple inverse, especially with approximate sketches.
- **Distinct count:** requires event identity/dedupe and membership retraction mechanisms.
- **Rate/windowed ratio:** a correction in an old bucket can affect multiple downstream results.

### 10.3. Publishing Finality and Revisions

A dashboard value can change after being sent to a client:

~~~json
{
  "windowStart": "2026-11-29T08:00:00Z",
  "windowEnd": "2026-11-29T08:01:00Z",
  "avgTemperature": 24.733333,
  "count": 3,
  "revision": 4,
  "isFinalWithinOnlineGrace": false,
  "updatedAt": "2026-11-29T08:12:03Z"
}
~~~

"Final" may only mean final within the online ingestion window; a historical restatement after a backfill can still happen. If accounting reports require an immutable period close, separate published reports from adjustment entries.

## 11. Corrections Changing `eventTime`: Rekeying / Bucket Relocation Required

Example:

~~~text
e-201 rev1:
  eventTime=08:01:05, value=25.0

e-201 rev2:
  eventTime=07:59:58, value=25.0
  reason=clock-adjustment
~~~

If the store partitions/indexes by `eventTime`, rev2 must move to a different bucket/chunk. Writing rev2 to the new location without removing/handling old rev1 leaves the same logical event present in both windows.

### 11.1. Relocation Procedure

1. Identify the stable logical event ID.
2. Read the current `eventTime`, revision, and old contribution.
3. Check the incoming revision and conflict policy.
4. Update the canonical identity record.
5. Tombstone/delete the projection in the old bucket and write the projection to the new bucket.
6. Recompute old and new aggregates.
7. Write a checkpoint or reconciliation task if the steps are not in a single transaction.
8. Reconcile that the same event identity does not appear twice in the canonical view.

If raw history is immutable, keep both rev1 and rev2 for audit. If the correction falls outside retention, apply archive restore/quarantine/reasoned rejection rather than merely succeeding in the new table and leaving the old dashboard wrong.

### 11.2. Clock Skew and Precision

A device undergoing a clock reset can emit hundreds of events with the same timestamp. If the key relies solely on timestamp, data gets overwritten. Use a stable `eventId`/producer sequence, record clock-skew metrics, and avoid replacing all event times with ingestion times when the business requires an accurate timeline.

## 12. Duplicates Can Originate from Queue/Consumer, Not Only Producers

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant C as Java Consumer
    participant S as Canonical Store
    Q->>C: e-101
    C->>S: Upsert e-101
    S-->>C: Commit OK
    Note over C: Crash before queue ACK
    Q->>C: Redelivery e-101
    C->>S: Upsert e-101
    S-->>C: No-op if idempotent
    C-->>Q: ACK
~~~

**At-least-once delivery** requires **idempotent effect**. A queue/stream processor with internal exactly-once mode does not automatically form a transaction with every external database.

### 12.1. Dedupe Key and Canonical Key Differ

~~~text
dedupeKey    = tenantId + sourceId + eventId + revision
canonicalKey = tenantId + sourceId + eventId
~~~

The dedupe key distinguishes revisions of an event to detect retries of the same revision. The canonical key selects the latest revision. Using the dedupe key as canonical identity turns rev2 into a separate row from rev1 without a step to pick the current version.

### 12.2. ACK/Checkpoint at the Right Boundary

1. Receive and authenticate tenant/source.
2. Validate schema, units, timestamps, and identity.
3. Write raw, apply canonical merge, or write to a transactional outbox.
4. Only ACK/checkpoint once mandatory steps reach a durable outcome per the contract.
5. On timeout, reconcile by stable key; never generate a new ID.
6. Quarantine permanent validation conflicts rather than retrying forever.

If raw/canonical/aggregates reside in three stores, those three writes cannot be treated as one ACID transaction simply because the same Java method calls them. Use outbox, idempotent projectors, and reconciliation.

### 12.3. Dedupe Retention Must Match Replay

Suppose dedupe keys are kept for only 24 hours, but the broker can replay after 7 days: an old event can be recounted. Keep dedupe state across the full replay contract **or** make canonical merge inherently idempotent throughout the entire valid event lifetime.

## 13. Append-Only, Canonical Upsert, and Versioned History

| Model | Data Stored | Best For | Weakness |
|---|---|---|---|
| Raw append-only | Every received message/revision | Audit, replay | Queries require deduplication |
| Canonical upsert | One record per logical event | Fast queries | Does not keep revisions without a raw store |
| Versioned rows | One record per event+revision | Historical corrections | Must select latest at query time |
| Time-slot state | One value per dimension+time slot | Slot-based sensor sampling | Can lose multiple same-timestamp samples |
| Window aggregates | Sum/count/min/max per bucket | Dashboards | Requires updates on late data/corrections |
| Search projection | One document per stable ID | Search/filtering | Refresh lag and index rebuilds |

### 13.1. Append-Only Does Not Automatically Return Canonical Results

Queries must select one revision within the <code>(tenantId,sourceId,eventId)</code> group **before** computing COUNT/SUM; never read all revisions as independent events. If a revision changes `eventTime`, the latest record may move windows. A naive window query filtering only revisions "whose eventTime falls in that window" may fail to exclude stale rev1 if rev2 moved to another window; a canonical identity index or proper filtering condition is needed.

### 13.2. Conditional Upsert Requires Atomicity

Logical pattern:

~~~text
if current missing -> INSERT
else if incoming.rev > current.rev -> UPDATE
else if equal revision and same payload -> NOOP
else -> STALE or CONFLICT
~~~

A Get-then-Put without a conditional write is unsafe under concurrency: a rev3 writer may commit first and a rev2 writer later, rolling back canonical state. Use atomic compare/update, CAS/LWT, versioned append + deterministic reads, or per-key write serialization where needed.

### 13.3. Source of Truth and Recoverability

If MongoDB/SQL stores authoritative history, time-series/search stores can be rebuilt as read models. If the sole source is a short-retention stream, losing raw/canonical data can cause real data loss. Retention, backups, RPO/RTO, and replay must be tested—do not label a table a "projection" and assume it can be rebuilt.

## 14. InfluxDB / Time-Series Engines: Point Collision Does Not Mean Event Duplicate

Time-series databases optimize high-rate writes/reads by measurement, tags, fields, and timestamp. Understand the exact **point identity definition** of the engine/version in use before deciding how to represent event IDs in the schema.

### 14.1. Points in InfluxDB 1.x/2.x Using TSM

In many InfluxDB 1.x/2.x deployments using the TSM storage engine, point identity is defined by **measurement + tag set + timestamp**. When writing a duplicate identity, field sets may be unioned, and fields with the same key take the value from the newer write per engine semantics.

Illustrative line protocol:

~~~text
temperature,tenant=tenant-a,device=sensor-17 value=24.7 <event_time_ns>
temperature,tenant=tenant-a,device=sensor-17 quality="ok" <event_time_ns>
~~~

The two lines share measurement, tags, and timestamp but have **different field keys**. On engines with duplicate-point union semantics, a single logical point can end up containing both <code>value</code> and <code>quality</code>. If both write <code>value</code>, the later write can overwrite the field value; this is not a business revision comparison mechanism.

*Note:* <code>&lt;event_time_ns&gt;</code> in the example is an explanatory placeholder, not a verbatim runnable line protocol line. Timestamp precision and duplicate semantics must be verified against the **exact InfluxDB version/deployment**, especially InfluxDB 3/IOx releases which have different architectures and merge behavior. Do not extrapolate TSM rules to all InfluxDB versions.

### 14.2. Same-Timestamp Events Risk Point Merging

If <code>e-102</code> and <code>e-104</code> share <code>(measurement,device,timestamp)</code>, writing them under the same tags may fail to keep two independent samples as the application expects.

You could add <code>eventId</code> to the tag set to distinguish them, but **tag cardinality** can explode (every event ID creates a distinct series/tag combination), increasing metadata/index cost depending on version. Do not assume "add an `eventId` tag" is a good default for sensors producing billions of events.

Alternatives:

- If the business defines **one value per device/metric/timestamp**, treat it as a *slot merge* with an explicit revision policy.
- If **every event** must be preserved even at identical timestamps, store raw events in a store with a stable event key (e.g., object/event log, SQL, document store) and feed normalized/aggregated metrics into the TSDB.
- If the TSDB version supports a data model with suitable event identity, evaluate schema/index/cardinality and test duplicate semantics before rollout.
- Timestamp precision can be increased when the source genuinely provides higher precision, but **never invent nanoseconds** from arrival order to mask an identity issue.

### 14.3. Choosing Measurements, Tags, and Fields

- **Tags/indexed dimensions:** common query filters with controlled cardinality such as tenant/device/metric group.
- **Fields:** numeric values, quality, small non-routing payloads.
- **Timestamp:** normalized event time, not receipt time when charting measurement times.
- **Event identity/version:** maintained in a raw/canonical layer or where the engine can manage it, without treating point key as event ID.

A <code>tenantId</code> tag does not replace permissions. Enforce tenant isolation, read/write authorization, and avoid secrets/PII in tags.

### 14.4. Out-of-Order Writes into Older Time Ranges

Many TSDBs allow writing samples with past timestamps within supported retention/windows, but storage compaction, shard/chunk lifecycles, downsampling, and retention can make old writes expensive or rejected by policy. A successful write does not prove aggregates were recomputed; continuous tasks/downsampling may require reprocessing or manual correction.

## 15. TimescaleDB/PostgreSQL: Conditional Upsert by Revision

TimescaleDB leverages PostgreSQL semantics for time-partitioned data. One PostgreSQL advantage is **conditional UPSERT** on a unique key; distinguish an ordinary identity table from a time-partitioned hypertable.

### 15.1. Storing Canonical Event Identity in a PostgreSQL Table

SQL example (PostgreSQL-compatible systems):

~~~sql
CREATE TABLE telemetry_canonical (
    tenant_id       text NOT NULL,
    source_id       text NOT NULL,
    event_id        text NOT NULL,
    event_time      timestamptz NOT NULL,
    revision        bigint NOT NULL CHECK (revision > 0),
    temperature_c   numeric(8,3),
    payload_hash    text NOT NULL,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, source_id, event_id)
);
~~~

The unique key **excludes `event_time`**. If a correction updates `eventTime`, the canonical row retains the same identity. This is an **ordinary PostgreSQL table** in the example; do not assume an `event_time`-partitioned hypertable supports the same unique constraint.

Conditional upsert:

~~~sql
INSERT INTO telemetry_canonical (
    tenant_id, source_id, event_id,
    event_time, revision, temperature_c, payload_hash
) VALUES (
    :tenant_id, :source_id, :event_id,
    :event_time, :revision, :temperature_c, :payload_hash
)
ON CONFLICT (tenant_id, source_id, event_id)
DO UPDATE SET
    event_time = EXCLUDED.event_time,
    revision = EXCLUDED.revision,
    temperature_c = EXCLUDED.temperature_c,
    payload_hash = EXCLUDED.payload_hash,
    updated_at = now()
WHERE telemetry_canonical.revision < EXCLUDED.revision
RETURNING event_time, revision, temperature_c;
~~~

The <code>:name</code> tokens here are named-parameter placeholders for a suitable Java library (such as Spring `NamedParameterJdbcTemplate`), **not native PostgreSQL JDBC `PreparedStatement` bind syntax**. For plain JDBC, use positional <code>?</code> markers.

### 15.2. Why Is the WHERE Clause Critical?

Suppose canonical holds rev3:

- incoming rev4 → UPDATE.
- incoming rev2 → no UPDATE, because the condition is false.
- incoming rev3 → no UPDATE. Java must still read/compare hashes to distinguish an exact duplicate from a conflicting payload at the same revision.

An update count of 0 **does not explain why**: it could be a stale revision or an equal-revision duplicate/conflict. Read back by key and compare revision/hash, or use a stored procedure/transaction design returning a clear classification.

### 15.3. Hypertables Have Specific Unique Index Constraints

In TimescaleDB hypertables, unique indexes/constraints generally must include **all partitioning columns**. If a hypertable is partitioned by <code>event_time</code>, do not assume you can create a unique constraint solely on <code>(tenant_id,source_id,event_id)</code> as on a normal table.

Conceptual hypertable key example:

~~~text
PRIMARY KEY (
  tenant_id, source_id, event_time, event_id
)
~~~

This constraint distinguishes the same event ID at **two different event times**; if a correction changes time, both may coexist. Therefore, you often need a separate **identity registry** by stable event ID, or versioned rows + canonical-aware queries alongside relocation/retraction.

Hypertable creation syntax and chunk/compression policies can vary by TimescaleDB version; check the deployed version before running DDL. A sample SQL table does not substitute for integration tests against a real hypertable.

### 15.4. Late Writes and Chunk Policies

Late events can touch old chunks that have been compressed/transitioned or are nearing retention expiration. Mutability and cost vary by engine version and compression policy. Do not arbitrarily adopt a policy of "accept only 1 day of data" just because older chunks are expensive to modify; classify historical corrections, recompute, and maintain audits.

## 16. ClickHouse: Background Merge Is Not Immediate Upsert

ClickHouse excels at large-scale analytical workloads where appends and columnar aggregations are fast. An engine like <code>ReplacingMergeTree</code> can select one version during background merges according to the **sorting key**, especially when a version column is provided.

Conceptual example:

~~~sql
CREATE TABLE telemetry_versions
(
    tenant_id String,
    source_id String,
    event_id String,
    event_time DateTime64(3, 'UTC'),
    revision UInt64,
    temperature_c Float64
)
ENGINE = ReplacingMergeTree(revision)
PARTITION BY toYYYYMM(event_time)
ORDER BY (tenant_id, source_id, event_id);
~~~

**Do not interpret** this as every INSERT immediately deleting the old row. Background merges are asynchronous; queries that do not account for unmerged versions may see multiple rows before a merge runs. ClickHouse provides <code>FINAL</code> or version-aware query strategies like aggregation where appropriate, though <code>FINAL</code> carries costs and semantics dependent on schema/partitions/settings.

### 16.1. ReplacingMergeTree's Sort Key Is the Deduplication Identity

In the example, <code>ORDER BY (tenant_id,source_id,event_id)</code> identifies versions sharing the same logical key within supported merge scope. Changing <code>ORDER BY</code> to <code>(tenant_id,source_id,event_time,event_id)</code> causes a time-changing correction to become a different key and fail to collapse as expected.

However, omitting `event_time` from <code>ORDER BY</code> also affects data locality and query efficiency. Do not copy this schema into production without benchmarking event-time range queries.

### 16.2. Partition Boundaries Can Keep Duplicates Alive Longer

Merges typically operate **within a partition**. If the partition key is the month of `eventTime` and a correction moves an event from October to November, two versions in **different partitions** will not be collapsed automatically by background merges. Design partitioning/dedup, DELETE/tombstones, or custom canonical read logic; do not treat `ReplacingMergeTree` as a global primary-key constraint.

### 16.3. When Immediate Accuracy Is Needed

If an API needs a single canonical value, queries must handle versions and duplicates (e.g., latest-by-revision with tie-break policy), or read from a canonical store with atomic conditional updates. Do not use eventual analytics results as transaction confirmations without a consistency contract.

### 16.4. Historical Corrections and Materialized Views

A materialized aggregate has typically already consumed rev1. Inserting rev2 into the source table does not automatically retract the old contribution in every materialized view. You need a changelog/retraction strategy, versioned aggregate tables, or checkpointed batch recomputation.

## 17. Elasticsearch/OpenSearch: Document ID Differs from Timestamp

Search indexes provide a helpful concept: **document ID**. Setting a stable <code>_id</code> based on <code>(tenantId,sourceId,eventId)</code> ensures two events with the same `eventTime` but different event IDs remain two distinct documents; retries with the same document ID update the same document instead of creating duplicates.

~~~json
{
  "_id": "tenant-a|sensor-17|e-102",
  "_source": {
    "tenantId": "tenant-a",
    "sourceId": "sensor-17",
    "eventId": "e-102",
    "eventTime": "2026-11-29T08:00:10Z",
    "revision": 2,
    "temperatureC": 24.9
  }
}
~~~

This is an illustrative document model, not a complete API request. In Elasticsearch/OpenSearch, **indexing visibility** can lag until refresh, so write acknowledgement and search visibility do not necessarily coincide.

### 17.1. Fixed IDs Alone Do Not Protect Revisions

If a request indexes rev3 and a late rev2 arrives, unconditional writes allow rev2 to become the final state. Use external versioning / optimistic concurrency control supported by the engine/version when a monotonic source version exists, or a serialized projector + reconciliation.

Internal index versions or sequence numbers are not inherently business revisions; understand the exact scope, semantics, and policies supported by the API. Same revision with different payloads remains a conflict to resolve.

### 17.2. Time-Based Indexes and Rekeying

If indexes are partitioned by **eventTime** month, a correction changing `eventTime` can move the document to another index:

~~~text
telemetry-2026-10: _id=tenant-a|sensor-17|e-201
telemetry-2026-11: _id=tenant-a|sensor-17|e-201
~~~

Despite sharing the same <code>_id</code>, two documents can exist across **two different indexes**. Delete/tombstone the old index or reconcile via a stable event registry; queries across aliases spanning multiple indexes can observe duplicates if migration cleanup is missed.

### 17.3. Search Does Not Replace the Authoritative Data Source

Search indexes optimize filtering, full-text search, and aggregations under their own rules. They can be rebuilt from raw sources and should not by default be the sole place storing correction history. Maintain stable IDs, mapping/schema versions, indexing lag metrics, and dead-letter handling.

## 18. Comparing Stores on the Same Duplicate-Timestamp Problem

| Store / Storage Type | Common Logical Identity | What to Check on Time/Revision Collisions |
|---|---|---|
| InfluxDB TSM point model | Measurement + tags + timestamp | Duplicate point fields merge/overwrite by version; tag cardinality |
| TimescaleDB/PostgreSQL | Unique constraint on event ID or time-included key | Hypertable unique restrictions, late chunk writes, CAS |
| ClickHouse ReplacingMergeTree | Sorting key + version within merge scope | Eventual background merges, partition boundaries |
| Elasticsearch/OpenSearch | Index + document ID | External version/OCC, refresh lag, index relocation |
| MongoDB canonical collection | Unique key tenant+source+eventId | Atomic conditional update, indexing, change events |
| Cassandra timeline table | Partition key + clustering columns | Stable eventId in PK; timestamp-based conflict != business revision |
| Redis cache/dedupe | Key namespace + TTL | TTL expiry, atomic commands/conditional scripts, not permanent history |
| Neo4j graph projection | Node/relationship business keys | MERGE + uniqueness + out-of-order version guards |

### 18.1. Choosing Technology by Data Ownership

A practical strategy in a Java system might look like:

~~~mermaid
flowchart TD
    A["Producer events"] --> B["Durable event log / outbox"]
    B --> C["Canonical identity store"]
    C --> D["Time-series measurements"]
    C --> E["Analytics ClickHouse"]
    C --> F["Search projection"]
    C --> G["Redis cache"]
    C --> H["Neo4j graph read model"]
~~~

Not every system needs all components. The goal of the diagram is: one identity/revision contract applies consistently, while each projection obeys its store's semantics and can be verified/rebuilt.

### 18.2. Difference Between "Same Key" and "Same Timestamp"

A database enforcing uniqueness on document ID/primary key does not automatically consider two same-timestamp records duplicates. Conversely, a TSDB whose point identity relies on `timestamp+tags` can merge multiple logical events if the schema lacks event identity. Do not transfer rules from Engine A to Engine B merely because both handle "time-series data".

### 18.3. Version Is Part of the Solution

Duplicate handling, indexing, compaction, LWT/upsert, compression policies, and query visibility vary by engine, version, and deployment. Before promoting a policy to production, run integration tests on the **actual target version**, rather than treating an SQL/line protocol snippet from another version as a guarantee.

## 19. Java Event Contract: Normalize Before Writing

An ingestion pipeline must establish the schema from the source. Java 17 example:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record TelemetryEvent(
        String tenantId,
        String sourceId,
        String eventId,
        Instant eventTime,
        long revision,
        BigDecimal temperatureC,
        String payloadHash,
        Instant receivedAt
) {}
~~~

Fields serve distinct roles:

- <code>tenantId</code>/<code>sourceId</code>/<code>eventId</code>: namespaced logical event identity.
- <code>eventTime</code>: timeline placement, subject to contract-governed corrections.
- <code>revision</code>: version sequence **issued by the authoritative producer**.
- <code>temperatureC</code>: unit-normalized value.
- <code>payloadHash</code>: fingerprint **of canonicalized content**, used to detect equal-version conflicts.
- <code>receivedAt</code>: collector receipt time; never acts as revision.

### 19.1. Validation and Clock Skew

~~~java
import java.time.Duration;
import java.time.Instant;

static void validate(TelemetryEvent e, Instant now) {
    if (e == null ||
        e.tenantId() == null || e.tenantId().isBlank() ||
        e.sourceId() == null || e.sourceId().isBlank() ||
        e.eventId() == null || e.eventId().isBlank() ||
        e.eventTime() == null || e.revision() <= 0 ||
        e.temperatureC() == null ||
        e.payloadHash() == null || e.payloadHash().isBlank()) {
        throw new IllegalArgumentException(
                "Missing required telemetry fields");
    }

    // Example policy, not a universal limit.
    if (e.eventTime().isAfter(now.plus(Duration.ofMinutes(5)))) {
        throw new IllegalArgumentException(
                "Event time is too far in future");
    }
}
~~~

Do not block all old events in the schema validator; legitimate backfills may require older history. Lateness acceptance is a **business policy**, separate from input validation.

### 19.2. Canonical Payload Hash Must Be Stable

Hashes should be computed from **normalized content**: units, scale, UTC timestamp, field names/value types, and deterministic map-key ordering. Do not hash <code>receivedAt</code>, trace IDs, or raw JSON property order and then treat retries with different hashes as new logical events.

For temperature, `24.50` and `24.5` may represent the same measurement depending on business precision; pick a rounding/scale policy before hashing. If original precision carries legal weight, retain the raw source representation in audit storage.

### 19.3. Source ID Must Come from an Authenticated Source

Do not allow a device to claim another device's `sourceId`, even if the `tenantId` string in the event is valid. Verify credentials/certificates/IAM and bind producer identity to tenant/source at the ingestion boundary.

### 19.4. Complete Schema Metadata

~~~text
eventId       stable
eventTime     UTC, explicit precision
revision      monotonic per eventId/entity
measurement   metric + unit + schemaVersion
value         typed
sourceId      authenticated producer identity
receivedAt    server-generated metadata
operation     INSERT / CORRECT / RETRACT if applicable
~~~

This is a sample contract; a data source may lack revisions, in which case a dedicated ordering strategy is required—never assign `currentTimeMillis` as a business version.

## 20. Java Conditional Merge: PostgreSQL Canonical Store Example

One way to demonstrate atomic conditional updates is with the PostgreSQL table <code>telemetry_canonical</code> from Section 15. Java uses <code>NamedParameterJdbcTemplate</code> (Spring JDBC), with separate projectors added if history/TSDB is needed. PostgreSQL is **one implementation example**, not an implication that all specialized stores use SQL.

### 20.1. Merge Outcomes

~~~java
public enum MergeOutcome {
    APPLIED,
    DUPLICATE_NOOP,
    STALE_IGNORED,
    CONFLICT_QUARANTINED
}
~~~

<code>APPLIED</code> in the example covers either INSERT or UPDATE, because the affected-row count does not distinguish them without `RETURNING` or extra metadata.

### 20.2. Atomic Upsert by Revision

~~~sql
INSERT INTO telemetry_canonical (
    tenant_id, source_id, event_id,
    event_time, revision, temperature_c, payload_hash
) VALUES (
    :tenantId, :sourceId, :eventId,
    :eventTime, :revision, :temperatureC, :payloadHash
)
ON CONFLICT (tenant_id, source_id, event_id)
DO UPDATE SET
    event_time = EXCLUDED.event_time,
    revision = EXCLUDED.revision,
    temperature_c = EXCLUDED.temperature_c,
    payload_hash = EXCLUDED.payload_hash,
    updated_at = now()
WHERE telemetry_canonical.revision < EXCLUDED.revision;
~~~

The <code>:name</code> placeholders are handled by Spring's named-parameter layer; plain JDBC uses positional <code>?</code>. The condition on the UPSERT ensures an older revision cannot overwrite a higher revision under races where unconditional Get-then-Put would fail.

### 20.3. Minimal Java Repository

~~~java
import java.time.Instant;
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public final class CanonicalTelemetryRepository {
    private final NamedParameterJdbcTemplate db;

    public CanonicalTelemetryRepository(
            NamedParameterJdbcTemplate db) {
        this.db = db;
    }

    private static final String UPSERT = """
        INSERT INTO telemetry_canonical (
            tenant_id, source_id, event_id,
            event_time, revision, temperature_c, payload_hash
        ) VALUES (
            :tenantId, :sourceId, :eventId,
            :eventTime, :revision, :temperatureC, :payloadHash
        )
        ON CONFLICT (tenant_id, source_id, event_id)
        DO UPDATE SET
            event_time = EXCLUDED.event_time,
            revision = EXCLUDED.revision,
            temperature_c = EXCLUDED.temperature_c,
            payload_hash = EXCLUDED.payload_hash,
            updated_at = now()
        WHERE telemetry_canonical.revision < EXCLUDED.revision
        """;

    private static final String READ_CURRENT = """
        SELECT revision, payload_hash
        FROM telemetry_canonical
        WHERE tenant_id = :tenantId
          AND source_id = :sourceId
          AND event_id = :eventId
        """;

    public MergeOutcome merge(TelemetryEvent e) {
        validate(e, Instant.now());

        var params = new MapSqlParameterSource()
                .addValue("tenantId", e.tenantId())
                .addValue("sourceId", e.sourceId())
                .addValue("eventId", e.eventId())
                .addValue("eventTime", e.eventTime())
                .addValue("revision", e.revision())
                .addValue("temperatureC", e.temperatureC())
                .addValue("payloadHash", e.payloadHash());

        int changed = db.update(UPSERT, params);
        if (changed == 1) {
            return MergeOutcome.APPLIED;
        }

        List<CurrentVersion> rows = db.query(
                READ_CURRENT, params,
                (rs, rowNum) -> new CurrentVersion(
                    rs.getLong("revision"),
                    rs.getString("payload_hash")));

        if (rows.size() != 1) {
            throw new IllegalStateException(
                    "Canonical row changed; reconcile/retry");
        }
        var current = rows.get(0);

        if (e.revision() < current.revision()) {
            return MergeOutcome.STALE_IGNORED;
        }
        if (e.revision() == current.revision()) {
            return e.payloadHash().equals(current.payloadHash())
                    ? MergeOutcome.DUPLICATE_NOOP
                    : MergeOutcome.CONFLICT_QUARANTINED;
        }
        throw new IllegalStateException(
                "Concurrent change; bounded retry required");
    }

    private record CurrentVersion(
            long revision, String payloadHash) {}
}
~~~

The snippet assumes <code>validate</code> from the previous section is in accessible scope when implemented; if placed in another class, call the defined validator/service.

### 20.4. Race in Classification After UPSERT

Once the UPSERT is rejected because it did not beat the current revision, another writer can advance the revision before Java reads back the row for classification. The readback reflects state at the `SELECT` timestamp, not necessarily the state at the moment the UPSERT was rejected.

If the business requires **strictly linearizable duplicate/conflict classification** per attempt, design appropriate transaction isolation/locking or stored procedure/`RETURNING` logic and test concurrency. The canonical invariant **never roll back revision** must hold first.

### 20.5. Fixing `eventTime` Requires an Outbox for Projections

The code above updates the identity row, but **does not yet fix aggregates** or delete the time-series sample in the old bucket. In production:

1. Write the canonical update and outbox correction task in the same database transaction where possible.
2. Projectors process old/new event-time buckets, removing the old contribution and adding the new one.
3. An idempotent correction ID prevents applying a delta twice.
4. Recompute/reconcile periodically against canonical state.
5. Never assume a Spring PostgreSQL transaction can roll back ClickHouse, Redis, or search writes.

### 20.6. Do Not Substitute a Java Map Merge for CAS

Even if you call <code>Map.putAll</code> followed by PutItem/UpdateOne, revision comparison must execute inside an atomic backend conditional update or locked transaction; comparing in the JVM and issuing an unconditional write lets concurrent writers overwrite each other.

## 21. Java Pipeline: Queue ACK and Transaction Boundaries

A processing flow diagram:

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Authenticate source + tenant"]
    B --> C["Validate schema/time/identity"]
    C --> D["Raw append + conditional canonical merge"]
    D --> E{"Conflict?"}
    E -->|Yes| F["Durable quarantine + alert"]
    E -->|No| G["Commit canonical + outbox"]
    G --> H["ACK queue offset"]
    H --> I["Async projections: TSDB, analytics, search"]
    I --> J["Checkpoint + reconciliation"]
~~~

This is an example architecture with a canonical authority. If the source of truth is MongoDB `Order` + outbox, the canonical stage can be MongoDB and other stages are projections; **do not assume PostgreSQL must be added** just because Section 20 uses Spring JDBC.

### 21.1. Failure Points and Recovery Paths

| Failure Point | Possible Consequence | Recovery |
|---|---|---|
| Before raw append | Message not yet persisted | Redelivery |
| Raw committed, crash before canonical | Raw exists, canonical missing | Replay from raw |
| Canonical committed, before queue ACK | Message redelivered | Conditional merge no-op |
| Canonical committed, TSDB not yet updated | Stale chart | Outbox/projector lag |
| TSDB written, checkpoint not persisted | Projector repeats write | Understand point collision/idempotency |
| Aggregate delta added, ACK lost | Risk of double-counting | Correction ID dedupe/recompute |
| Search reindexed new bucket, old index not deleted | Two documents with same logical ID | Relocation job + reconciliation |
| Source retention expired | Unable to replay fully | Snapshot/backup or SLA-defined data loss |

### 21.2. Every Projection Must Be Idempotent per Engine

Event <code>e-102 rev2</code> may require:

- **Time-series:** update point by slot policy or write versioned sample; do not treat timestamp as event ID.
- **ClickHouse:** append version; aggregate queries must compute latest-by-version or read from a merged canonical view.
- **Search:** use stable document ID and version guards, with logic to delete the document from the old time index if `eventTime` changed.
- **MongoDB:** conditional update by business revision, unique compound index.
- **Cassandra:** primary key includes stable event ID or clustering tie-breaker; timestamp-based conflict does not equal revision-based ordering.
- **Redis:** versioned/TTL cache values; do not let a rev1 projector overwrite rev3.
- **Neo4j:** `MERGE` by stable node identity, version guards for mutable state; never increment counters on every retry.

Having an `eventId` in the queue is not enough: each projector must apply `eventId` properly in its keys, conditions, and operations.

### 21.3. Backpressure and Lane Separation

When receiving 100,000 old events for a tenant, do not spawn 100,000 futures and push them directly onto storage connections. Use bounded concurrency, separate capacity budgets for online vs backfill traffic, backend-appropriate batch sizes, deadlines, and checkpoints. Monitor retries/throttling so repair traffic never degrades online SLAs.

### 21.4. Queue Ordering Is Scoped

A broker may preserve order **within a partition**, not across an entire tenant or cluster. If revisions of the same logical event land on different partitions, they can reach different consumers; conditional merges must still protect the canonical version. Partition keys by source/entity reduce races, though duplicates still require handling.

### 21.5. ACK and "Exactly Once"

ACKing the broker **after** a durable canonical commit prevents event loss but leaves a crash window that triggers redelivery. Correctness requires an idempotent merge. Do not claim an exactly-once effect across MongoDB/Redis/Cassandra/Neo4j simply because a broker supports transactional producers or stream processing within its own boundary.

## 22. Querying Event-Time Windows After Corrections

If raw/history retains multiple revisions, **select the canonical revision before filtering by `eventTime`**. PostgreSQL example with a hypothetical history table <code>telemetry_event_versions</code>:

~~~sql
WITH latest AS (
    SELECT DISTINCT ON (
        tenant_id, source_id, event_id
    )
        tenant_id, source_id, event_id,
        event_time, revision, temperature_c
    FROM telemetry_event_versions
    ORDER BY
        tenant_id, source_id, event_id,
        revision DESC
)
SELECT
    date_trunc('minute', event_time) AS minute_start,
    count(*) AS sample_count,
    avg(temperature_c) AS avg_temperature_c
FROM latest
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY 1
ORDER BY 1;
~~~

The SQL uses Java framework named parameters, not positional JDBC placeholders. Running the example requires creating the history table and indexes separately; this is not the table created in Section 15.

### 22.1. Why Filter `eventTime` After `latest`?

If `e-201` rev1 was at 08:01 and rev2 corrected it to 07:59, a query that filters `[08:00,08:10)` first **excludes rev2** and selects rev1 as the current record—incorrect. Select the highest revision of each logical event first, then filter by the chosen version's `eventTime`.

**Trade-off:** selecting `latest` across the entire raw history can be very expensive. Production usually materializes a canonical table indexed by `(tenant, source, eventTime)` or a dedicated projection, rather than scanning full history on every dashboard refresh.

### 22.2. One Value per Slot vs Multiple Samples at the Same Timestamp

If the business wants only one value per <code>(device,metric,minuteBucket)</code>, define a slot-state merge. If the business wants every sample, two events with different IDs at the same timestamp must both be kept; a <code>GROUP BY timestamp</code> picking <code>max(value)</code> cannot substitute for event identity.

### 22.3. Stable Ordering for Pagination

When listing samples in time order, sort by tuple `(eventTime, sourceId, eventId)` to distinguish multiple events sharing a timestamp. A cursor using only timestamp can skip subsequent elements at the same timestamp. If historical corrections shift `eventTime` between pages, the cursor is not an immutable snapshot; define a watermark/snapshot/version contract where needed.

## 23. Late Writes Meet Retention, Compression, and Backfills

### 23.1. Retention Cutoff Is a Business Decision

Suppose raw events are retained for 30 days while dashboards retain 365 days. A correction arriving after 45 days may require restoring raw data from archive, adjusting historical aggregates via a dedicated workflow, or rejecting/quarantining per contract. Never allow an "ACKed" write at the canonical layer to silently skip updating downstream reports without status or alerting.

### 23.2. Storage Lifecycles Differ by Engine

- **Time-series DB:** old shards/time ranges may already be downsampled or purged by retention.
- **TimescaleDB:** old chunks may be compressed/governed by different policies; updates/deletes carry version-dependent costs or restrictions.
- **ClickHouse:** partitions/merges/materialized views do not automatically infer retractions of old revisions.
- **Search:** monthly indexes may be archived; corrections require reindexing and deleting the old document.
- **Cassandra:** TTL/tombstones/compaction affect historical read/write paths and repairs.
- **MongoDB:** TTL indexes, archive policies, and write/read model consistency must align.

A successful write in one store does not prove all materialized views are synchronized.

### 23.3. A Verifiable Backfill Workflow

1. Freeze schema, identity, and revision contracts for the backfill.
2. Identify the historical source with a reliable checkpoint/snapshot.
3. Attach operation IDs and `schemaVersion` to every batch.
4. Route through the **same conditional merge rules** as the online path.
5. Limit concurrency/capacity so fresh requests are not starved.
6. Ensure newer online revisions beat older backfill revisions, never relying on arrival order.
7. Enqueue recomputation for all affected event-time buckets.
8. Reconcile distinct event IDs/revision hashes, counts, and aggregate checksums by tenant/source/day.
9. Declare backfill complete only once DLQ/conflicts are triaged and projections meet convergence targets.

### 23.4. Rebuilds Must Be Repeatable

If the pipeline keeps raw history long enough, replaying in different orders must yield the **same canonical state** and aggregates (within numerical rounding policy). If projectors have non-idempotent side effects, results will diverge; that is a contract bug, not merely a performance issue.

## 24. Observability: Measure Data Quality, Not Just Write Speed

| Metric | What It Reflects | Warning Signal |
|---|---|---|
| Event lateness p50/p95/p99 | Source → collector delay | P99 exceeds SLA |
| Processing lag | Collector → consumer backlog | Underprovisioned/overloaded consumer |
| Duplicate delivery rate | Rate of repeated event/revision receipts | Producer/retry bug |
| Equal-revision conflict rate | Same key/version, differing hash | Data contract violated |
| Stale revisions ignored | Out-of-order revisions | Source/queue/consumer changes |
| Future timestamp anomalies | Clock skew | Device clock reset |
| Late-after-watermark count | Exceeding event-time progress | Rising window corrections |
| Rejected-after-retention count | Data unplaceable in history | Data-loss risk |
| Aggregate revisions/retractions | Amending published dashboards | Rising restatements |
| Projection lag | Canonical → TSDB/search/analytics | Users reading stale views |
| Reconciliation mismatches | Source vs projection drift | Correctness SLO unmet |
| DLQ age | Unresolved conflicts | Approaching replay retention limit |
| Hot old buckets | Backfill hammering old chunks | I/O/compaction/throttling |

### 24.1. Never Use Individual `eventId`s as Metric Labels

`eventId`, full timestamps, and `customerId` have massive cardinality. Do not emit per-value metric labels that explode cardinality. Use histograms/counters by operation, tenant tier, source group, or error class; store event details in an access-controlled audit store.

### 24.2. Auditing Merge Decisions

An audit record can store:

~~~text
operationId, tenantId, sourceId, eventId
incomingRevision / previousRevision
incomingHash / previousHash
mergeOutcome
eventTimeBefore / eventTimeAfter
receivedAt / processedAt
sourceSchemaVersion
recomputeTaskId / projectionCheckpoint
~~~

Do not log raw PII, credentials, or unnecessary payloads. Apply encryption/retention and access controls to sensitive metadata.

### 24.3. Defining a Data Correctness SLO

A pipeline writing in 10 ms while dropping 5% of events due to same-timestamp collisions has **incorrect data**. SLOs should reflect missing ID rates, canonical conflicts, aggregate mismatches, maximum time to process late corrections, and rebuildability from raw logs. Recovery tests must verify **data correctness**, not just a health endpoint.

## 25. Testing Merge Logic via Pure Functions and Arrival Permutations

A stronger test than "INSERT threw no exception" proves: **permuting revision arrival order yields the same canonical state**.

### 25.1. Pure Merge Function in the Domain Layer

Suppose <code>payloadHash</code> is computed from a normalized payload. Minimal Java 17 model:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

record EventRevision(
        String eventId,
        long revision,
        Instant eventTime,
        BigDecimal value,
        String payloadHash
) {}

enum Decision {
    INSERT, UPDATE, DUPLICATE, STALE, CONFLICT
}

record MergeResult(
        EventRevision current,
        Decision decision
) {}

static MergeResult merge(
        EventRevision current,
        EventRevision incoming) {

    if (incoming == null || incoming.revision() <= 0) {
        throw new IllegalArgumentException("Invalid revision");
    }
    if (current == null) {
        return new MergeResult(incoming, Decision.INSERT);
    }
    if (!current.eventId().equals(incoming.eventId())) {
        throw new IllegalArgumentException(
                "Cannot merge different event IDs");
    }

    if (incoming.revision() > current.revision()) {
        return new MergeResult(incoming, Decision.UPDATE);
    }
    if (incoming.revision() < current.revision()) {
        return new MergeResult(current, Decision.STALE);
    }
    if (current.payloadHash().equals(
            incoming.payloadHash())) {
        return new MergeResult(current, Decision.DUPLICATE);
    }
    return new MergeResult(current, Decision.CONFLICT);
}
~~~

This function illustrates the rules; it does **not** replace database CAS, raw history management, or event relocation. In real applications, identity is the tuple <code>(tenantId,sourceId,eventId)</code> rather than just `eventId`; check nulls and compute normalized hashes per contract.

### 25.2. Property-Based Testing Across Permutations

For three revisions of `e-102`:

~~~text
rev1: value=24.7, hash=h1
rev2: value=24.9, hash=h2
rev3: value=25.1, hash=h3
~~~

All six permutations:

~~~text
1 2 3
1 3 2
2 1 3
2 3 1
3 1 2
3 2 1
~~~

must all end at canonical revision 3, `value=25.1`, assuming valid revisions and no conflicts. Duplicate each message 1–3 times at random positions; the final result must remain identical.

Two distinct event IDs sharing a timestamp must flow through **two separate canonical identities**, never merged as the same event.

### 25.3. Invariants to Assert

~~~text
For each (tenantId, sourceId, eventId):
  canonicalRevision = max(accepted revisions)
  canonicalPayload = content of canonicalRevision
  repeat same revision/hash -> no state change
  lower revision after higher -> no state change
  same revision, different hash -> explicit conflict
  time correction -> old slot no longer contributes
~~~

If revisions are issued by multiple independent sources without a single authority, do not take <code>max(revision)</code> across incomparable numbers; apply owner/priority rules per source namespace.

### 25.4. Race Testing Against a Real Backend

A sequential pure function does not prove the store behaves safely under concurrency. Have two threads write rev2 and rev3 for the same event ID using a barrier to collide simultaneously, repeating many times; canonical must always retain rev3. Two threads writing the same revision with different hashes must trigger conflict detection per policy rather than letting random commit order pick a winner silently.

## 26. Failure and Fault-Injection Matrix

| Scenario | Fault / Input | Invariant |
|---|---|---|
| Redelivery | e101 rev1 received three times | Single canonical event; count does not triple |
| Out-of-order | rev3, rev1, rev2 | Canonical rev3 |
| Equal-version conflict | e102 rev2, two hashes | Quarantined or explicit tie policy |
| Same timestamp distinct IDs | e102 and e104 both at 08:00:10 | Two events retained if domain allows |
| Precision collapse | Multiple nanos truncated to same ms | Distinct IDs still preserved |
| Late in retention | 07:59 received at 08:05 | Placed in proper event-time bucket |
| Late after watermark | Window already emitted online result | Correction/recompute |
| Beyond retention | Old chunk purged | Not ACKed as fully applied |
| EventTime correction | rev2 moves buckets | Old retracted, new added |
| Future clock skew | Timestamp exceeds threshold | Validated/quarantined |
| Crash before raw commit | Message not yet durable | Redelivery |
| Crash after canonical commit | ACK not yet sent | Merge retry is a no-op |
| Crash after aggregate delta | Not yet checkpointed | Correction ID dedupe/recompute |
| Search index relocation incomplete | Old index not yet deleted | Reconciliation deletes old entry |
| ClickHouse merge pending | Raw query sees multiple versions | Canonical query does not double-count |
| TSDB point collision | Same measurement+tags+time | Slot policy or raw store preserves events |
| Network timeout | Outcome unknown | Stable key/readback/bounded retry |
| Replay after dedupe TTL | Dedupe cache expired | Canonical state stays idempotent |
| Concurrent rev2/rev3 | Database race | CAS never rolls back state |
| Hot historical bucket | Backfill targeting same time range | Bounded load |
| Schema migration | Source V1/V2 coexist | Version-aware normalization |
| Cross-tenant input | Spoofed tenantId | Auth context blocks |

### 26.1. Testing in an Isolated Environment

1. Consumer commits canonical state, then simulates a crash before queue ACK.
2. Broker redelivers the event; assert duplicate no-op and unchanged aggregates.
3. Send rev3 before rev2 concurrently from two threads.
4. Apply a correction changing `eventTime` of a sample already counted in a window.
5. Stop the search projector after canonical commit, restart it, and replay the outbox.
6. Write a late event into a compressed/archived time bucket and verify real engine semantics.
7. Increase concurrency and test bounded backpressure.
8. Reconcile the full set of distinct event IDs/revisions and aggregates.

Never intentionally sever connections or delete data in production to demonstrate lesson exercises.

### 26.2. Correctness and Performance Are Two Sets of Evidence

Integration tests with a few hundred events prove basic rules, not throughput at millions of samples/hour. A 100,000 writes/s benchmark does not prove duplicates and corrections are accurate. You need unit/property tests, backend concurrency tests, fault-injection tests, and performance tests on representative workloads.

### 26.3. Using an Independent Oracle

On a small test set, use Java to build an expected canonical map by highest revision, then group by event time and compare against materialized aggregates. Test with duplicate timestamps, multiple timezones, bucket-moving events, late windows, equal-revision conflicts, and two tenants sharing the same event ID.

## 27. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Using `receivedAt` instead of `eventTime` | Wrong charts and windows | Store both, query by purpose |
| Timestamp as event ID | Simultaneous events lost | Stable source ID / event ID |
| Rounding to ms and treating as unique | Precision collisions | Tie-breaker ID |
| Last arrival wins | Stale revision overwrites | Version authority / CAS |
| Overwriting on equal revision with differing hash | Conflicts hidden | Validate/quarantine |
| Appending all messages then running raw `COUNT` | Double-counted duplicates | Canonical dedupe before aggregation |
| Hashing raw JSON as identity | Metadata/key order changes hash | Canonical hash and source ID |
| Hashing payload instead of event ID everywhere | Distinct identical-content events merged | Producer-issued identity |
| Using `eventId` as an InfluxDB tag unmeasured | Tag cardinality explosion | Raw store + TSDB slot/aggregate |
| Applying one engine's duplicate point rule to all versions | Unintended merging/data loss | Test exact version/storage engine |
| Assuming `ReplacingMergeTree` dedupes immediately | Queries read multiple revisions | Version-aware queries / materialization |
| Partitioning by time then changing time without deleting old | Same event in two buckets | Relocation/retraction |
| Unconditional read-current-then-put | Lost updates under concurrency | Atomic conditional upsert |
| Retrying increments | Double counting | Operation ID dedupe / recompute |
| Using wall clock as global watermark | Breaks on offline sources / clock skew | Scoped event-time watermarks |
| Silently dropping late events without audit | Silent data loss | Quarantine/repair SLA |
| Treating "final" as permanently immutable | Historical restatements break contracts | Explicit finality levels |
| Dedupe TTL shorter than replay window | Old events recounted | Dedupe retention / canonical identity |
| ACKing before durable canonical commit | Crash loses event | ACK after commit |
| Multi-store dual-write treated as one transaction | Partial failure | Outbox/idempotent projections |
| Backfill skipping revision checks | Overwrites newer online state | Share the same merge rules |
| Comparing only row counts during reconciliation | Missing/duplicate rows cancel out | Distinct IDs/revisions/hashes |
| Measuring only write latency | Data correctness goes unchecked | Correctness SLO |
| Putting event IDs or PII in metric labels | Cardinality explosion and privacy risk | Low-cardinality metrics + secure audit logs |

### 27.1. Twelve Design Questions Before Implementation

1. What forms a logical event identity?
2. Can two distinct events share the same timestamp?
3. Who issues revisions, and is revision monotonic per event or per slot?
4. Is an equal-version differing payload a conflict or resolved by source priority?
5. Do producers send full snapshots or patches?
6. Can `eventTime` be corrected, and which indexes require relocation?
7. How long is lateness accepted?
8. At which stage are watermarks/grace applied?
9. Do old windows need recomputation or retraction?
10. Does dedupe retention cover the full replay window?
11. How long does the source of truth retain raw history?
12. Can you prove that permuting receipt order yields the same state?

## 28. Case Study: Factory Telemetry with Retransmissions and Clock Fixes

**Context:** A factory has 5,000 sensors. Each sensor sends one sample every 5 seconds; during network outages, devices buffer and retransmit later. Occasionally firmware emits multiple readings with the same timestamp, and upon clock synchronization, the source emits corrections for inaccurate timestamps.

~~~text
5,000 sensors
× 12 samples/minute
× 60 minutes/hour
× 24 hours/day
= 86,400,000 logical samples/day
~~~

This is the **expected** sample volume if all sensors operate continuously. It excludes duplicates/corrections and does not mean every sample must be kept raw in a TSDB forever.

### 28.1. Naive Model That Easily Loses Data

~~~text
measurement = temperature
tags = tenantId, deviceId
timestamp = eventTime rounded to seconds
field = temperatureC
~~~

If two samples share the same timestamp on the same device, an engine using `measurement+tags+timestamp` identity can collapse them into one point. If a correction arrives later, old values can be overwritten by arrival order without checking revisions. Dashboards seeing "write succeeded" may still be missing logical events.

### 28.2. Auditable Model

~~~text
Raw event:
  tenant, sourceId, eventId, revision,
  eventTime, receivedAt, normalizedValue, rawPayload

Canonical identity:
  key = tenant + sourceId + eventId
  value = highest accepted revision

Time-series projection:
  explicit slot semantics or sample semantics
  event-time placement, correction workflow

Aggregate:
  key = tenant + sourceId + metric + minute
  sum, count, min, max, revision, recompute status
~~~

Raw payloads do not need to be retained indefinitely. Agree on retention, source of truth, backup/replay, and the window allowed for restating metrics.

### 28.3. Test Timeline

| Ingest Time | Message | Expectation |
|---|---|---|
| 08:00:01 | e101 rev1, time=08:00:00, 24.5 | Insert |
| 08:00:11 | e102 rev1, time=08:00:10, 24.7 | Insert |
| 08:02:20 | e101 rev1 repeated | Duplicate no-op |
| 08:05:00 | e103 rev1, time=07:59:40, 24.3 | Late, placed in 07:59 window |
| 08:05:01 | e104 rev1, time=08:00:10, 24.8 | Same timestamp, different event |
| 08:06:00 | e102 rev2, time=08:00:10, 24.9 | Replace e102, update aggregate |
| 08:07:00 | e102 rev1 repeated | Ignore stale |
| 08:08:00 | e102 rev2 but different hash | Conflict surfaced |
| 08:09:00 | e103 rev2 moves time to 08:00:01 | Relocate and recompute both windows |

After revision 2 of `e102`, before `e103` moves:

~~~text
Window 08:00:
  e101 = 24.5
  e102 = 24.9
  e104 = 24.8
  sum = 74.2
  count = 3
  avg ≈ 24.733333

Window 07:59:
  e103 = 24.3
  count = 1
~~~

After `e103` has `eventTime` corrected to `08:00:01`, assuming value remains `24.3`:

~~~text
Window 08:00:
  sum = 74.2 + 24.3 = 98.5
  count = 4
  avg = 24.625

Window 07:59:
  e103 absent
  count = 0
~~~

Adding `e103` to the 08:00 window without subtracting it from 07:59 causes total sample counts across windows to be wrong. If the source sends another distinct `e105` sharing `e103`'s timestamp, it remains an independent event unless the business uses time-slot state.

### 28.4. Choosing Just-Enough Technology

An architecture that *can* fit:

- Event log/source transactions keeping originals sufficiently for replay.
- Identity registry or canonical collection using stable event keys and CAS versions.
- TSDB storing data per clearly designed event-time slot/sample semantics.
- ClickHouse/warehouse for analytics with version-aware queries or canonical materialization.
- Search index for search; Redis cache where beneficial; Neo4j only when graph relationships are needed.
- Java projector using outbox/checkpoint/reconciliation, verified via fault injection.

Deploying multiple stores is not mandatory if one TSDB and raw backup already meet requirements. Every new component must solve a concrete access pattern or resilience need.

## 29. Lab Exercise: Build Verifiable Late-Event Ingestion

**Goal:** build a Java service or CLI handling telemetry, proving no same-timestamp events are lost, retries are not double-counted, and newer revisions are never overwritten by older ones.

### Part A — Define the Event Contract

Example input:

~~~json
{
  "tenantId": "tenant-a",
  "sourceId": "sensor-17",
  "eventId": "e-102",
  "eventTime": "2026-11-29T08:00:10Z",
  "revision": 2,
  "measurement": "temperature",
  "value": 24.9,
  "unit": "C",
  "schemaVersion": 1
}
~~~

Require validation for required fields, UTC/timezone/precision, unit, revision, size bounds, and tenant/source authorization. Compute a normalized-content hash, proving two JSON documents with different property ordering but identical business content yield the same hash. Same event ID/revision with differing normalized payloads must report a conflict.

### Part B — Build `CanonicalEventStore`

~~~java
interface CanonicalEventStore {
    MergeOutcome apply(TelemetryEvent event);

    java.util.Optional<TelemetryEvent> findCurrent(
            String tenantId,
            String sourceId,
            String eventId);
}
~~~

Implementation requirements:

1. Missing key → insert.
2. Higher revision → update.
3. Lower revision → ignore stale.
4. Same revision/same hash → duplicate no-op.
5. Same revision/different hash → conflict/quarantine.
6. Different event IDs/same timestamp → preserve both.
7. `eventTime` correction → emit relocation + recompute task.
8. Never use `receivedAt` to pick the winner.
9. Under concurrency, rev3 never rolls back to rev2.
10. Write audit logs with operation ID/outcome without leaking raw PII.

### Part C — Window Aggregation

Create minute buckets by **UTC event time**:

~~~text
windowKey =
  tenant + sourceId + measurement + floorToMinute(eventTime)
~~~

Implement recomputation from canonical events for SUM/COUNT/AVG, then MIN/MAX. Prove:

- `rev1→rev2` of the same event does not increment count.
- Another event ID at the same timestamp increments count.
- Duplicate deliveries do not change aggregates.
- If the previous MAX is amended, extrema are recomputed or supported by an appropriate structure.
- When an event changes buckets, the old bucket decrements and the new bucket increments.
- When querying from raw versions, select the latest revision **before** filtering `eventTime`.

### Part D — Watermark, Grace, and Retention

Choose lab policies:

~~~text
outOfOrderBound = 3 minutes
onlineGrace = 5 minutes
historicalCorrectionWindow = 30 days
futureClockTolerance = 5 minutes
~~~

Answer:

- With `max eventTime=08:12`, what is the illustrative watermark?
- When the watermark passes `08:10`, what result can window `[08:00,08:10)` emit?
- How does an event arriving after the watermark but within grace update results?
- After grace but before retention, which correction/recompute path is used?
- If one source goes offline for 30 minutes, how is the pipeline-wide watermark affected?
- If a correction exceeds 30 days, how are quarantine/archive and error reporting handled?

These thresholds are for learning purposes only, not production recommendations.

### Part E — Verify at Least Two Storage Targets

| Backend | Experiment | What to Prove |
|---|---|---|
| Specific InfluxDB version | Two writes sharing measurement/tags/time | Duplicate point semantics, tag cardinality |
| PostgreSQL/TimescaleDB | Concurrent conditional UPSERT rev2/rev3 | CAS/uniqueness, relocation |
| ClickHouse | Append revisions, query before/after merge | Version-aware reads, `FINAL`/partition limits |
| Elasticsearch/OpenSearch | Same ID across two time indexes | Refresh lag, OCC, and old-index cleanup |
| Cassandra | Two events same time, different eventId | Composite primary key does not drop rows |
| MongoDB | Unique event ID and revision-aware update | No rollback by stale revision |
| Redis | Versioned cache/dedupe TTL | TTL does not replace canonical identity |

You do not need to include all backends in one lab. Pick those with realistic roles and compare them on the same event set and expected outcomes.

### Part F — Replay / Fault Injection

1. Generate 1,000 logical events across multiple tenants/sources.
2. Randomly duplicate 20% of messages.
3. Shuffle receipt order of 30% of messages.
4. Generate higher revisions for 10% of events.
5. Select 5% of events and shift `eventTime` across buckets.
6. Inject three equal-version conflicting payloads.
7. Simulate a crash after canonical commit before queue ACK.
8. Replay the entire dataset twice in different orders.
9. Compare distinct IDs, revisions, hashes, and aggregates against an oracle.
10. Report metrics: lateness histogram, duplicates, stale, conflicts, projection lag, and mismatches.

### Part G — Report and Pass Criteria

| Category | Evidence |
|---|---|
| Identity | Tenant/source/eventId independent of timestamp |
| Time semantics | Event time vs receivedAt vs processing time |
| Duplicates | No-op retries, same-time distinct events |
| Revisions | Conditional updates do not roll back under concurrency |
| Conflicts | Equal-revision differing hashes surfaced |
| Watermark | Online grace and late policy |
| Aggregates | SUM/COUNT/AVG, old/new bucket relocation |
| Storage | Version-specific duplicate/index/retention semantics |
| Java | Validation, conditional merge, ACK timing, bounded retries |
| Recovery | Rebuild, replay, audit, and reconciliation |
| Security | Source authentication and tenant scoping |
| Performance | Throughput, p95/p99, hot buckets, and capacity |

**Pass criteria:** regardless of valid receipt order, the merged set of events/revisions converges to the same canonical state; events with different IDs sharing a timestamp are not lost; corrections update both old and new windows; out-of-retention errors and conflicts are detected; backend integration tests and reconciliation evidence are provided.

## 30. Self-Assessment Questions

1. How does event time differ from `receivedAt` and processing time?
2. Which timestamp should a chart of measurement times group by?
3. Why isn't a late-arriving event invalid data by default?
4. How does out-of-order differ from late arrival?
5. Does a queue preserving order within a partition guarantee global ordering?
6. What can negative lateness indicate?
7. Are two messages with the same timestamp necessarily the same logical event?
8. How does duplicate delivery differ from a revision correction?
9. Why shouldn't timestamps be used as event IDs?
10. What kind of collision can losing micro/nanosecond precision cause?
11. When is keying by `(device,metric,minuteBucket)` valid?
12. How does a raw revision key differ from a canonical key?
13. Why must a normalized hash exclude `receivedAt`?
14. How should equal-revision differing hashes be handled?
15. Are revisions issued by two independent sources always comparable?
16. How can last-arrival-wins allow a stale revision to win?
17. How is idempotency of a merge function formally stated?
18. What convergence property is expected when replaying all permutations?
19. Is a watermark a progress marker or a promise that older events will never arrive?
20. How is a bounded-out-of-orderness watermark calculated?
21. How do allowed lateness and retention differ?
22. How can an idle source delay window closure?
23. Does a `rev1→rev2` correction of the same event increase count?
24. Does an event with a different ID at the same timestamp increase count?
25. When can SUM be updated by delta; what state does AVG need?
26. Why might amending a previous MAX value require recomputation?
27. Is a "final" result within online grace permanently immutable?
28. Which buckets are affected by a correction changing `eventTime`?
29. If time partition is part of the uniqueness key, what happens during rekeying?
30. What components make up InfluxDB TSM point identity?
31. Why can making `eventId` a tag cause high cardinality?
32. Which race does PostgreSQL conditional UPSERT protect against?
33. Which hypertable unique-index restrictions matter?
34. Does `ReplacingMergeTree` deduplicate immediately after each INSERT?
35. How do partition boundaries affect background merges?
36. Can the same document ID across two time-based indexes exist as two documents?
37. Is an internal search index version automatically a business revision?
38. Can ACKing the queue after database commit still produce duplicates?
39. Does an exactly-once broker imply exactly-once external effects?
40. How must dedupe TTL compare to replay retention?
41. Should backfills use the same conditional merge rules as the online path?
42. If projections lag, which source should an API requiring the latest data read?
43. Why must the latest revision be selected before filtering `eventTime`?
44. Why can a timestamp-only cursor skip records?
45. Which metrics help detect stale conflicts and missing IDs?
46. Why shouldn't `eventId` become a metric label?
47. What bugs do message-shuffling and duplication tests uncover?
48. Does a unit test of a pure function prove CAS under concurrency?
49. Once raw history passes retention, can all data still be rebuilt?
50. What criteria distinguish a fast write system from a **correct** write system?

**Conclusion:** In specialized stores and time-processing pipelines, **event time**, **ingestion time**, **logical event identity**, and **business revision** are independent dimensions. Late events must still land in their proper windows; two events with distinct IDs at the same timestamp must not silently merge; revisions of the same event ID must be selected by **explicit merge rules**, not random network arrival order. Time-series, analytics, and search engines differ in duplicate semantics, partition/index lifecycles, and consistency, so Java ingestion must standardize identity, conditional merges or versioned history, watermark/retention policies, retraction/recomputation, idempotent retries, and reconciliation. System quality is judged not solely by throughput, but by the ability to **recover and prove data correctness** when messages arrive late, duplicated, or out of order.
