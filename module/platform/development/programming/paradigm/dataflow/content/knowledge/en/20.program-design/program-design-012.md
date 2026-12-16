# Documenting Assumptions About Data, Time, and Replayability

A dataflow program is correct only when all operators interpret data consistently. Records may omit fields, timestamps may mean event time or processing time, events may arrive late or duplicated, sources may retain data for limited windows, and replays may re-run transformations that previously produced external side effects. If these details live only in the designer's head, they are easily forgotten when swapping connectors, scaling parallelism, evolving schemas, or recovering jobs.

Program design must explicitly document **assumptions** about data, time, and replayability. Every assumption needs a scope, rationale, confirming owner, verification method, and impact if violated. This lets teams separate verified facts from provisional assumptions, know what to test before deployment, and understand why specific window, checkpoint, or retry choices were made.

This lesson belongs to the **Program Design** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on assumption registers; schemas, identity, keys, nulls, and units; event time, processing time, watermarks, and late events; source positions, retention, checkpoints, and replay horizons; operator determinism; side-effect idempotency; build/runtime assumption checks; and testing violated assumptions. The Java 17 example models assumption groups using immutable types and validates them before constructing a graph.

## 1. What Are Assumptions and Why Document Them?

An assumption is a condition the design relies upon that is not yet a proven guarantee. Examples:

- Every order carries a stable `eventId` across producer retries.
- `eventTime` is always represented in UTC.
- The source retains logs for at least 7 days.
- Consumers can reread from committed offsets.
- Events arrive at most 15 minutes late.
- Identical keys always route to the same logical partition.
- Transform functions do not depend on system clocks or randomness.
- Sinks support idempotency keys for replayable operations.

Once a condition is confirmed by a contract, test, or authoritative config, mark it as a **guarantee/constraint** and record the evidence source. If a condition holds only for a specific workload or environment, record its scope. If unknown, mark `UNKNOWN` and specify how to verify it.

### 1.1. Distinguishing Assumptions, Requirements, and Guarantees

| Concept | Meaning | Example |
| --- | --- | --- |
| Assumption | Condition the design tentatively relies on, needing confirmation | Source retains data for at least 7 days |
| Requirement | Condition the system must satisfy | Recover job within 10 minutes |
| Guarantee | Condition committed by a component per contract | Broker allows seeking offsets within retention |
| Observation | Metric measured in a specific environment/period | P99 event lateness last week was 4 minutes |
| Decision | Design choice grounded in the conditions above | Allow 15 minutes for late events |

Never mistake an observation for a guarantee. Seeing no events over 4 minutes late last week does not prove 30-minute lateness cannot happen next week.

Never turn a requirement into an assumption. If the business requires losing zero orders, the design must provide mechanisms to achieve it; you cannot write "assume no messages are lost" to skip recovery.

### 1.2. Assumptions Can Change

Each assumption should include:
- A stable ID for referencing in design docs.
- A verifiable statement.
- Scope: source, tenant, partition, environment, or workload.
- Rationale/evidence.
- Owner responsible for confirmation.
- Verification method and validation deadline.
- Impact if false.
- Status: proposed, verified, rejected, expired, or unknown.

An assumption register should be reviewed whenever schemas, source connectors, retention, timezones, event volumes, replay policies, or sinks change.

## 2. Assumption Registers

Do not bury assumptions inside long narrative paragraphs where they cannot be tracked. List each assumption as a discrete entry.

| ID | Assumption | Rationale | Owner | Verification Method | Impact If False |
| --- | --- | --- | --- | --- | --- |
| DATA-01 | `eventId` is stable across retries | Producer contract | Event producer team | Resend same logical event and compare IDs | Deduplication fails |
| DATA-02 | `amountMinor` uses smallest currency unit | Schema/business contract | Domain owner | Contract tests per currency | Wrong monetary values |
| DATA-03 | `orderId` is a stable key for state partitions | Partitioning contract | Stream owner | Verify key mapping across rescaling | State routed to wrong owner |
| TIME-01 | `eventTime` is a UTC instant | Event schema | Source owner | Inspect serializer and samples | Skewed windows |
| TIME-02 | P99 lateness is under 10 minutes | 30-day metrics | Stream owner | Measure watermark lag | Late events dropped/quarantined |
| REPLAY-01 | Source retention is at least 14 days | Broker configuration | Platform owner | Inspect config per environment | Cannot replay full horizon |
| REPLAY-02 | Checkpoints compatible with restorable graph versions | Runtime/state backend contract | Stream owner | Restore integration tests | State cannot recover |
| REPLAY-03 | Sink accepts idempotency keys | Sink API contract | Sink owner | Send identical key multiple times | Duplicate side effects |

The table above illustrates structure only. Entries become verified system facts only once owners confirm them and evidence is recorded.

### 2.1. Statuses and Confidence

Common statuses include:
- `PROPOSED`: raised by the designer, not yet confirmed.
- `VERIFIED`: backed by evidence within the documented scope.
- `REJECTED`: verification proved the assumption false.
- `EXPIRED`: evidence is stale or the environment changed.
- `UNKNOWN`: insufficient information to conclude.

If a critical assumption stays `UNKNOWN`, decide whether to block deployment or adopt a safe fallback. Never silently treat unknown as true.

### 2.2. Impact Severity

Classifying impact helps prioritize verification:
- Critical: falsehood can cause data loss, duplicate charges, wrong ledgers, or unrecoverable restores.
- High: falsehood alters window outputs, ordering, or completeness.
- Medium: falsehood changes performance/cost compared to estimates.
- Low: falsehood affects only metadata or observational convenience.

For example, source retention and event identity are usually critical; compression ratios may be medium if they do not affect semantics.

## 3. Documenting Schema and Data Shape Assumptions

Each input port should document schema and field interpretation.

| Group | Questions |
| --- | --- |
| Fields | Which fields are required, optional, or nullable? |
| Types | Integer, decimal, string, timestamp, or bytes? |
| Units | Cents, VND, milliseconds, bytes, or percentages? |
| Identity | What is the event ID or business key? |
| Keys | Which fields partition/group the data? |
| Uniqueness | Are keys globally unique or scoped to tenant/partition? |
| Encoding | JSON, Avro, Protobuf, Parquet, or another format? |
| Evolution | How are added fields or type changes handled? |
| Invalid data | Reject, quarantine, default, or fail task? |

### 3.1. Required, Nullable, and Default

These three concepts are not interchangeable:
- Required: the field must exist in the record/schema contract.
- Nullable: the field may be present with a `null` value.
- Default: readers may supply a value when the field is absent per schema/version rules.

For instance, `customerId` can be required and non-null; `middleName` can be optional and nullable. If an optimizer or serializer turns `null` into an empty string, equality and deduplication logic can change.

### 3.2. Units and Precision

Type `long` does not tell you whether a value represents cents, VND, or milliseconds. Type `double` does not guarantee exact decimal arithmetic for money.

Document explicitly:
- Units and scale.
- Rounding mode.
- Valid value domain.
- Overflow behavior.
- Timezone/epoch unit.
- Casting and serialization rules.

For example, numeric timestamps can be epoch seconds, milliseconds, or microseconds. Misinterpreting the unit places events into windows off by factors of thousands.

### 3.3. Identity and Deduplication

Distinguish:
- `eventId`: identifies one logical event.
- `entityId`: identifies the business entity.
- `partitionKey`: selects processing placement.
- `sequence`: orders events within an entity/partition.
- `attemptId`: identifies one execution/retry attempt.

Never use `attemptId` as a dedup key because every retry generates a new ID. Event IDs must stay stable across producer retries, broker redeliveries, checkpoint restores, and DLQ replays.

If no global event ID exists, you can form a composite key like `(topic, partition, offset)` within that specific source log. Such a composite key does not inherently identify the event if it is republished to another topic or backfilled from a new source.

## 4. Assumptions About Keys, Partitioning, and Ordering

Dataflows process concurrently, yet stateful operations usually rely on relationships between keys and state owners.

Document:
- Which fields form the key.
- Whether keys can be null.
- Whether hashing/partitioning algorithms remain stable across deployments.
- Whether partition counts can change.
- Whether identical keys always map to the same logical state shard.
- Within what scope ordering is guaranteed.
- How sequence gaps and duplicates are handled.

### 4.1. Ordering Is Not the Same as Event Time

Two events can arrive in a different order than their business timestamps. For example, an order update with sequence 12 arrives before sequence 11 due to a network retry. A larger timestamp does not prove an event is newer if source clocks are unsynchronized.

When business rules require per-entity order, use domain-issued sequences/versions. Event time handles windows, while sequences govern state transition ordering.

### 4.2. Partition Counts and Key Migration

Increasing partition counts can hash keys to different partitions. If state is partition-bound, migration or restore plans are needed. The assumption "every customer stays on the same partition" holds only while partitioning strategies and partition counts remain unchanged, or when the runtime uses stable virtual partitions.

## 5. Documenting Time Assumptions

In stream processing, time has multiple meanings. Failing to specify the time domain causes operators to interpret the same field differently.

### 5.1. Three Kinds of Timestamps

- Event time: when the event occurred in the domain/source.
- Ingestion time: when the system received the event.
- Processing time: when an operator processes the event.

For instance, a device creates an event at 10:00, the gateway ingests it at 10:03, and the stream worker processes it at 10:04. All three timestamps are valid in their own contexts.

Every port/operator must specify which timestamp drives:
- Window assignment.
- Watermarks.
- Timeouts.
- SLAs.
- Ordering.
- Auditing.
- Retention.

Never silently substitute processing time for event time when events arrive late; that alters the meaning of outputs.

### 5.2. Timezone and Clock Assumptions

Document explicitly:
- Whether timestamps carry timezones or are local wall-clock times.
- Where timestamps normalize to UTC.
- Clock sources and maximum acceptable skew.
- How leap seconds or daylight saving time are handled if relevant.
- How missing or malformed timestamps are handled.
- Whether future timestamps past a threshold are rejected, clamped, or quarantined.

If a source sends local time without a timezone, you cannot reliably reconstruct the exact instant merely by assuming consumers run in the same timezone.

### 5.3. Watermarks and Event Lateness

A watermark estimates event-time progress so the runtime knows when a window likely has sufficient data to emit/finalize results. It is not an absolute proof that no older event will ever arrive.

Document:
- Watermark strategy: bounded out-of-orderness, punctuated, or source-provided.
- Maximum/observed lateness.
- Window allowed lateness.
- Late event policy: update results, side output, quarantine, or drop.
- Idle partition behavior.
- Watermark alignment across multiple inputs.
- State retention after window close.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant W as Window operator
    participant O as Output

    S->>W: Event time 10:02
    S->>W: Event time 10:05
    S->>W: Event time 10:03 (late)
    W->>W: Watermark advances to 10:04
    W->>O: Emit/update window 10:00-10:05
    Note over W: Events older than watermark follow late-event policy
~~~

### 5.4. Window Assumptions

For tumbling, sliding, or session windows, specify:
- Window size and slide/gap.
- Timezone/alignment.
- Inclusivity of start/end boundaries.
- Allowed lateness.
- Triggers and early firings.
- Late update/retraction semantics.
- State cleanup time.

For example, a 5-minute window can be defined as `[10:00, 10:05)`. An event at exactly `10:05` belongs to the next window under start-inclusive/end-exclusive rules. These boundaries must align across sources, operators, and sinks.

## 6. Assumptions About Data Sources and Read Positions

Replay is possible only if the source retains data and allows reading from identifiable positions.

Document:
- Source type: append-only log, CDC, database snapshot, file, API, or socket.
- Source identity and partition topology.
- Offset/sequence semantics.
- Time-based or size-based retention.
- Compaction/deletion behavior.
- Whether seeking/rereading is supported.
- Snapshot boundaries and changelog boundaries.
- Credentials/permissions needed for restore.
- Whether sources can truncate, reset, or alter partitions.

### 6.1. Offsets Are Not Always Record Counts

Broker offsets can advance even when some positions yield no consumer-visible records due to compaction or transaction markers. Database CDC may use log sequence numbers; file sources may use file path + row group + row index.

Do not assume offsets are contiguous counts of business events. Document semantics and how positions compare.

### 6.2. Retention and Replay Horizons

The replay horizon is the maximum span the system expects to reread data. It can exceed retry timeouts because recovery may need:
- Restoring from older checkpoints.
- Rebuilding state after corruption.
- Backfilling after logic bugs.
- Replaying DLQs.
- Rerunning after schema migrations.
- Investigations/audits.

Source retention must cover the recovery plan. Needing a 14-day replay when the source retains only 7 days breaks recovery guarantees even if the job runs smoothly during normal operation.

## 7. Checkpoints, Snapshots, and Recoverability

Checkpoints persist a consistent point of source progress and operator state. On restore, the runtime recovers both state and matching input positions.

A checkpoint may contain:
- Source offsets/positions.
- Keyed/operator state.
- Window state, timers, and watermarks.
- Pending sink transaction metadata.
- Graph/operator IDs.
- Schema/state versions.
- Processing epoch or checkpoint ID.

### 7.1. Checkpoint Compatibility Assumptions

Document explicitly:
- Are checkpoints compatible with newer graph versions?
- Do operator IDs remain stable?
- How do state serializers/schema versions change?
- Is there a migration path?
- Can checkpoints restore under different parallelism?
- Are snapshots stored durably and replicated?
- How long are checkpoints retained?
- Who is permitted to delete old checkpoints?

Never assume new code can automatically read old state. Field changes, key partition changes, or serializer changes may require migrations.

### 7.2. Consistent Source Positions and State

If state updates through event 120 while checkpointed source offset is only 119, restoring may replay event 120. If checkpointed offset reached 120 while state only updated through 119, restoring may lose event 120. Protocols must capture state and source positions at the same consistent cut or rely on equivalent transactional/replay semantics.

### 7.3. External Sinks on Restore

Stream runtime checkpoints do not roll back external side effects. If a job already sent HTTP requests or wrote to databases before restoring an older checkpoint, inputs may be reprocessed.

Document whether sinks are:
- Transactional with checkpoints.
- Idempotent by event/operation key.
- Protected by inbox/outbox.
- Guarded by sequence/version checks.
- Dependent on reconciliation/compensation.

## 8. Determinism and Replayability

A graph reading the exact same inputs can emit different outputs if operators depend on values that vary across runs.

Common sources of non-determinism include:
- `System.currentTimeMillis()` or `Instant.now()` inside transforms.
- Unseeded randomness.
- Unordered collection iteration orders.
- External APIs returning mutating data.
- Unversioned/unsnapshotted reference table lookups.
- Host locales/timezones.
- Floating-point aggregation under varying parallel orderings.
- Non-deterministic tie-breaking in sorting/top-N.

### 8.1. Pure Transformations

A pure transform depends solely on inputs and declared configs/versions. Identical inputs and versions produce identical outputs.

If current time is needed, pass clocks/timestamps as versioned inputs or record timestamps at the source. If randomness is needed, seed deterministically from event IDs or record random draws in inputs. If reference data is needed, attach version/snapshot IDs.

### 8.2. External Lookups

Suppose a transform calls `getCustomerTier(customerId)` against an external service. The first run returns `GOLD`; a replay returns `PLATINUM`. Even with identical input events, outputs differ.

Ways to handle this:
- Attach reference-data snapshots/versions to events.
- Maintain versioned caches with long enough retention.
- Enrich events at ingestion and persist the result.
- Record lookup results into state/changelogs for replay reuse.
- Accept non-determinism while documenting semantics and correction procedures.

### 8.3. Floating-Point and Parallel Aggregation

Floating-point addition is non-associative due to rounding. Changing partitions/parallelism can alter addition order and final sums. For financial or high-precision metrics, use decimal/fixed-point arithmetic or aggregate algorithms with documented, bounded tolerances.

## 9. Replay Modes and Policies

No single replay mode suits every scenario.

| Mode | Starting Point | Purpose | Risks |
| --- | --- | --- | --- |
| Restore checkpoint | Latest valid checkpoint | Failure recovery | Requires checkpoint/state compatibility |
| Resume committed offset | Committed offset | Resume consumer | State must align with offset |
| Replay from timestamp | Event/ingestion time | Backfill a data range | Timestamps do not always uniquely identify positions |
| Replay from beginning | Start of retained source | Rebuild state | High cost, duplicate side effects |
| Replay selected partitions | Specific partitions/ranges | Fix a data slice | Can create cross-partition discrepancies |
| DLQ replay | Quarantined events | Reprocess after bug fix | Preserves event identity and ordering |

### 9.1. Replay Does Not Automatically Mean State Reset

Replaying all inputs into already-populated state can double-count aggregates. Choose a strategy:
- Restore a state snapshot prior to the replay range.
- Rebuild into a fresh namespace/version and swap.
- Use a dedup ledger to skip already-applied events.
- Run corrections/upserts keyed by event version.
- Deliberately clear/reset state before full replay.

Never replay from the beginning against live production state without accounting for each event's prior effects.

### 9.2. Replay Ranges and Offset Boundaries

Clarify whether offset boundaries are inclusive or exclusive. For instance, `nextOffset=121` in a checkpoint means the first unprocessed position; do not confuse it with `lastProcessedOffset=120`.

Across multiple partitions, a replay position is a vector of offsets rather than a single scalar. Store source identities and partition mappings alongside checkpoints.

### 9.3. Replays and Schema Versions

Old events may be deserialized using newer schemas. Specify:
- How reader schemas maintain compatibility.
- Whether field defaults are applied.
- Which transform version runs during replay.
- Whether outputs record `graphVersion`/`schemaVersion`.
- Whether backfills target new sink/table versions.

Replaying with new code against old state can mix semantics from two versions.

## 10. Side-Effect, Idempotency, and Deduplication Assumptions

Safe replay requires knowing whether side effects can occur multiple times.

Document for each sink/action:
- Logical operation ID.
- Idempotency key and scope.
- Dedup storage and retention.
- Atomicity between dedup markers and business updates.
- Transaction/checkpoint integration.
- Handling of timeouts/ambiguous outcomes.
- Compensation/reconciliation.
- Behavior when identical keys arrive with differing payloads.

For example, keys might be `(jobId, partitionId, eventId, operationVersion)`. When an operation changes semantics, `operationVersion` distinguishes new-version effects from old-version effects, though migration policies are still needed to avoid executing the same business action twice.

Dedup retention must outlast the maximum possible replay horizon. If the source keeps 30 days for replay while markers expire after 7 days, replaying day 20 can duplicate effects.

## 11. An Assumption Manifest in Design

You can version an assumption register alongside the graph or design documentation. Example YAML:

~~~yaml
program: order-enrichment
graphVersion: 3

data:
  schema:
    id: order-event
    version: 2
    compatibility: backward
  requiredFields:
    - eventId
    - orderId
    - customerId
    - amountMinor
    - currency
    - eventTime
  nullableFields:
    - couponCode
  identity:
    eventId: stable-across-producer-retries
    entityKey: orderId
  numeric:
    amountMinor:
      unit: minor-currency-unit
      precision: integer
  invalidRecordPolicy: quarantine

time:
  eventTimeField: eventTime
  timeZone: UTC
  timestampUnit: ISO-8601-instant
  watermark:
    strategy: bounded-out-of-orderness
    maximumOutOfOrderness: PT10M
  allowedLateness: PT15M
  lateEventPolicy: side-output
  futureTimestampTolerance: PT2M

replay:
  source:
    kind: partitioned-log
    position: next-offset-per-partition
    retention: P14D
  checkpoint:
    required: true
    storage: durable
    compatibility: versioned
  maximumReplayHorizon: P7D
  deduplication:
    key: [consumerName, eventId, operationVersion]
    retention: P14D
  transform:
    deterministic: true
    referenceDataVersioned: true
  sink:
    delivery: at-least-once
    effect: idempotent
    idempotencyKey: [eventId, operationVersion]

assumptions:
  - id: TIME-01
    statement: eventTime is an ISO-8601 instant in UTC
    status: verified
    owner: event-platform
    evidence: producer-schema-v2
    validation: schema-contract-test
    impactIfFalse: window assignment changes
  - id: REPLAY-01
    statement: source retains all partitions for at least 14 days
    status: proposed
    owner: platform-operations
    evidence: pending
    validation: inspect-retention-in-each-environment
    impactIfFalse: requested replay range may be unavailable
  - id: REPLAY-02
    statement: checkpoint state can be restored by the supported graph versions
    status: proposed
    owner: stream-platform
    evidence: pending
    validation: restore-integration-test
    impactIfFalse: recovery requires state migration or rebuild
  - id: REPLAY-03
    statement: sink accepts a stable idempotency key for replayed effects
    status: proposed
    owner: sink-owner
    evidence: pending
    validation: repeat-the-same-operation-key
    impactIfFalse: replay can duplicate external effects
~~~

This is an example manifest shape, not a drop-in config for every runtime. Field names and duration syntax should match your project's tooling.

### 11.1. Linking Assumptions to Decisions

Decision records should point back to assumption IDs:

| Decision | Dependent Assumptions | If Assumption Is Disproved |
| --- | --- | --- |
| 5-minute window, 15-minute lateness | TIME-01, TIME-02 | Increase lateness or route late events to corrections |
| Restore from checkpoint | REPLAY-02 | Rebuild state or migrate snapshots |
| 7-day replay | REPLAY-01 | Use another archive/backfill source |
| At-least-once sink | DATA-01, REPLAY-03 | Add inbox/idempotency or transactions |
| Per-order state partitioning | DATA-03 | Repartition/migrate state |

When an assumption's status changes, review all dependent decisions. Do not merely edit one line in the manifest while leaving old window/replay policies untouched.

## 12. Java 17: Modeling and Validating Assumptions Before Running

The example below groups data, time, and replay assumptions into immutable records. The validator checks key invariants:
- Event identity and keys must be declared.
- Time domain and lateness must be valid.
- Replay horizon cannot exceed source retention.
- Dedup retention must cover the replay horizon whenever side effects can be retried.
- Non-idempotent side effects require a protection strategy.

~~~java
import java.time.Duration;
import java.time.ZoneId;
import java.util.Objects;
import java.util.Set;

public final class ProgramAssumptions {
    public enum TimeDomain {
        EVENT_TIME,
        INGESTION_TIME,
        PROCESSING_TIME
    }

    public enum LateEventPolicy {
        UPDATE_WINDOW,
        SIDE_OUTPUT,
        QUARANTINE,
        DROP
    }

    public enum SideEffectSafety {
        PURE,
        IDEMPOTENT,
        DEDUPLICATED,
        NON_IDEMPOTENT
    }

    public record DataAssumptions(
        String schemaId,
        int schemaVersion,
        Set<String> requiredFields,
        Set<String> nullableFields,
        Set<String> keyFields,
        String eventIdField,
        String timestampField
    ) {
        public DataAssumptions {
            Objects.requireNonNull(schemaId);
            requiredFields = Set.copyOf(requiredFields);
            nullableFields = Set.copyOf(nullableFields);
            keyFields = Set.copyOf(keyFields);
            Objects.requireNonNull(eventIdField);
            Objects.requireNonNull(timestampField);

            if (schemaId.isBlank() || schemaVersion < 1) {
                throw new IllegalArgumentException("Invalid schema identity");
            }
            if (requiredFields.isEmpty() || keyFields.isEmpty()) {
                throw new IllegalArgumentException(
                    "Required fields and key fields must be declared"
                );
            }
            if (!requiredFields.contains(eventIdField)
                    || !requiredFields.contains(timestampField)) {
                throw new IllegalArgumentException(
                    "Event ID and timestamp must be required fields"
                );
            }
            if (!requiredFields.containsAll(keyFields)
                    || eventIdField.isBlank()
                    || timestampField.isBlank()) {
                throw new IllegalArgumentException(
                    "Key, event ID and timestamp fields must be valid and required"
                );
            }
            if (nullableFields.contains(eventIdField)
                    || !java.util.Collections.disjoint(nullableFields, keyFields)) {
                throw new IllegalArgumentException(
                    "Event ID and key fields must be non-null"
                );
            }
        }
    }

    public record TimeAssumptions(
        TimeDomain domain,
        Duration maximumOutOfOrderness,
        Duration allowedLateness,
        LateEventPolicy lateEventPolicy,
        String timeZone
    ) {
        public TimeAssumptions {
            Objects.requireNonNull(domain);
            Objects.requireNonNull(maximumOutOfOrderness);
            Objects.requireNonNull(allowedLateness);
            Objects.requireNonNull(lateEventPolicy);
            Objects.requireNonNull(timeZone);

            if (maximumOutOfOrderness.isNegative()
                    || allowedLateness.isNegative()
                    || timeZone.isBlank()) {
                throw new IllegalArgumentException("Invalid time assumptions");
            }
            ZoneId.of(timeZone);
        }
    }

    public record ReplayAssumptions(
        Duration sourceRetention,
        Duration maximumReplayHorizon,
        Duration dedupeRetention,
        boolean checkpointRequired,
        boolean transformDeterministic,
        boolean nonDeterminismAccepted,
        SideEffectSafety sideEffectSafety
    ) {
        public ReplayAssumptions {
            Objects.requireNonNull(sourceRetention);
            Objects.requireNonNull(maximumReplayHorizon);
            Objects.requireNonNull(dedupeRetention);
            Objects.requireNonNull(sideEffectSafety);

            if (sourceRetention.isNegative()
                    || maximumReplayHorizon.isNegative()
                    || dedupeRetention.isNegative()) {
                throw new IllegalArgumentException(
                    "Replay durations must be non-negative"
                );
            }
        }
    }

    public record Assumptions(
        DataAssumptions data,
        TimeAssumptions time,
        ReplayAssumptions replay
    ) {
        public Assumptions {
            Objects.requireNonNull(data);
            Objects.requireNonNull(time);
            Objects.requireNonNull(replay);
        }
    }

    public static void validate(Assumptions assumptions) {
        ReplayAssumptions replay = assumptions.replay();

        if (replay.maximumReplayHorizon()
                .compareTo(replay.sourceRetention()) > 0) {
            throw new IllegalArgumentException(
                "Replay horizon exceeds source retention"
            );
        }

        boolean replayCanRepeatEffects =
            replay.maximumReplayHorizon().compareTo(Duration.ZERO) > 0;

        if (replayCanRepeatEffects
                && replay.sideEffectSafety() == SideEffectSafety.NON_IDEMPOTENT) {
            throw new IllegalArgumentException(
                "Replayable non-idempotent effects need an idempotent or deduplicated strategy"
            );
        }

        if (replayCanRepeatEffects
                && !replay.transformDeterministic()
                && !replay.nonDeterminismAccepted()) {
            throw new IllegalArgumentException(
                "Non-deterministic replay must be explicitly accepted"
            );
        }

        if (replay.sideEffectSafety() == SideEffectSafety.DEDUPLICATED
                && replay.dedupeRetention()
                    .compareTo(replay.maximumReplayHorizon()) < 0) {
            throw new IllegalArgumentException(
                "Dedupe retention is shorter than replay horizon"
            );
        }

        if (assumptions.time().domain() == TimeDomain.EVENT_TIME
                && (assumptions.data().timestampField().isBlank()
                    || assumptions.data().nullableFields()
                        .contains(assumptions.data().timestampField()))) {
            throw new IllegalArgumentException(
                "Event-time processing requires a non-null timestamp field"
            );
        }
    }

    public static void main(String[] args) {
        DataAssumptions data = new DataAssumptions(
            "order-event",
            2,
            Set.of(
                "eventId", "orderId", "amountMinor",
                "currency", "eventTime"
            ),
            Set.of(),
            Set.of("orderId"),
            "eventId",
            "eventTime"
        );

        TimeAssumptions time = new TimeAssumptions(
            TimeDomain.EVENT_TIME,
            Duration.ofMinutes(10),
            Duration.ofMinutes(15),
            LateEventPolicy.SIDE_OUTPUT,
            "UTC"
        );

        ReplayAssumptions replay = new ReplayAssumptions(
            Duration.ofDays(14),
            Duration.ofDays(7),
            Duration.ofDays(14),
            true,
            true,
            false,
            SideEffectSafety.DEDUPLICATED
        );

        Assumptions assumptions = new Assumptions(data, time, replay);
        validate(assumptions);

        System.out.println("Assumptions validated for order-event v2");
    }
}
~~~

### 12.1. What Does the Validator Check?

The validator cannot prove that the broker truly retains 14 days of logs or that producers always emit stable event IDs. It validates internal consistency among declared parameters.

`nonDeterminismAccepted` forces designers to confirm explicitly that replays may yield different outputs when transforms rely on clocks, randomness, or unsnapshotted reference data. If a transform is non-deterministic while reproducible replay outputs are expected, the validator must reject the configuration.

Examples:
- If replay horizon is 7 days while source retention is only 3 days, the config is invalid.
- If replayable effects are non-idempotent, a dedup or transaction strategy is required.
- If dedup markers last only 2 days while replay horizon is 7 days, old replays can duplicate effects.
- If transforms are non-deterministic, replay must explicitly accept potential output changes; otherwise the validator rejects the config.

Assumptions about live system behavior must be verified via connector contracts, configuration inspections, integration tests, and runtime metrics.

### 12.2. Build-Time and Runtime Validation

Build-time:
- Are schemas/versions valid?
- Are required fields and keys declared?
- Does the time domain have a matching strategy?
- Does the replay horizon fit within retention?
- Do sink guarantees meet the delivery contract?

Runtime:
- Does source retention/config match the current environment?
- Do timestamps exceed skew tolerances?
- Are event IDs empty or reused across distinct payloads?
- Does watermark lag exceed assumptions?
- Are checkpoint ages and restore compatibility within bounds?
- Does the dedup store still have adequate retention/quota?

## 13. When Assumptions Are Violated

A violated assumption must trigger an explicit action. Not every violation should crash the job, yet never silently proceed with wrong results.

| Violated Assumption | Symptom | Appropriate Action |
| --- | --- | --- |
| Unstable event ID | One logical event gets multiple IDs | Stop dedup-dependent path, quarantine, and fix producer |
| Missing required field | Schema validation error | Reject/quarantine or fail per policy |
| Wrong timestamp timezone | Events land in wrong windows | Quarantine, fix parser, or run controlled replay |
| Lateness exceeds threshold | Late events surge | Side output, correction, or adjust policy |
| Source retention shorter than replay horizon | Old offsets gone | Halt restore plan, locate archive/backfill source |
| Incompatible checkpoint | Restore serializer/version fails | Run migration or rebuild state |
| Unversioned reference data | Replays yield different outputs | Snapshot/version lookups or run corrections |
| Dedup retention expired | Replaying old events | Stop replay range or use long-term ledger |
| Sink idempotency not working | Duplicate effects | Pause consumer, reconcile, and fix sink contract |
| Partition mapping changed | Keyed state scattered | Run checkpointed repartition/migration |

### 13.1. Safe Fallbacks

For critical assumptions, fallbacks can include:
- Pausing sources or stopping tasks.
- Quarantining records.
- Routing to side outputs.
- Substituting processing time for event time only if business permits and degraded mode is explicitly logged.
- Replaying from archives.
- Rebuilding into a fresh state namespace.
- Disabling non-idempotent side effects until reconciliation completes.

Never pick dropping as the default fallback when requirements demand completeness.

### 13.2. Assumption Drift

Verified assumptions can expire when:
- Source connectors are swapped.
- Retention configs change.
- Schema registries change compatibility modes.
- Timezone/clock configs change.
- Parallelism or partition counts change.
- Sinks upgrade providers/API versions.
- Job graphs or state serializers change.

Therefore, review the assumption register upon change events, not only when first drafting design docs.

## 14. Testing Assumptions with Evidence

Each assumption needs an appropriate verification method.

### 14.1. Contract Tests

Verify producer/consumer agreement on schemas:
- Required/nullable fields.
- Units and precision.
- Event ID stability.
- Schema evolution.
- Timestamp encoding.
- Key semantics.

### 14.2. Integration Tests

Verify real connector behavior:
- Source seeking from old offsets.
- Source retention and partition discovery.
- Checkpoint restoration.
- Sink idempotency.
- Transaction commit/abort.
- Watermarks and late events.
- Cancellation and backpressure.

### 14.3. Fault-Injection Tests

Deliberately stop workers at key points:
- After reading but before state updates.
- After state updates but before checkpoint commits.
- After sink commits but before source ACKs.
- Mid-checkpoint restoration.
- During source partition reassignments.
- When the dedup store loses connectivity.

Verify invariants after restarts, not only that the process came back up.

### 14.4. Production Observation

Metrics can corroborate assumptions over observed windows:
- Event lateness histograms.
- Missing/null field rates.
- Duplicate event rates.
- Source retention headroom.
- Checkpoint ages/restore durations.
- Dedup hit rates and marker ages.
- Replay volumes.
- Sink commit conflicts.
- Clock skew.

Observations detect drift, but do not replace contracts for conditions that must be guaranteed.

## 15. Pre-Deployment Review Checklist

**Data**
- What are the schema ID/version?
- Are required, nullable, and default fields distinguished?
- Are units, precision, and encoding documented?
- Are event identities and entity keys stable?
- How are duplicates and sequence gaps handled?
- Does schema evolution have compatibility rules?

**Time**
- Which timestamp is event time?
- How are timezones/units/clock skew defined?
- What is the watermark strategy?
- What are maximum out-of-orderness and allowed lateness?
- Are late events updated, side-outputted, quarantined, or dropped?
- Are window boundaries and state cleanup defined?

**Replay**
- How long does the source retain data?
- Can offsets/positions be sought?
- What is the replay horizon?
- Which state and source positions are in checkpoints?
- Are checkpoints compatible with new graph/schema versions?
- Are transforms deterministic?
- Is reference data versioned/snapshotted?
- Do sinks have transactions or idempotency?
- Does dedup retention cover the replay horizon?
- Can replays run against live production state?

**Assumption Governance**
- Does every assumption have an owner and evidence?
- Do unknown critical assumptions have verification plans?
- Which decisions depend on each assumption?
- What is the fallback when an assumption fails?
- Which changes invalidate an assumption?

## 16. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Writing "event time is reliable" with no evidence | Windows break when clocks drift | Define timezone/skew and measure in practice |
| Treating observations as guarantees | Design breaks when workloads shift | Document evidence and scope explicitly |
| Omitting units | Wrong money, timestamps, or counters | Specify units/scale in schemas |
| Using entity ID as event ID | Distinct updates get erroneously deduplicated | Separate event identity from entity identity |
| Assuming sources retain data forever | Cannot replay when needed | Compare retention against replay horizons |
| Replaying against live state | Aggregates or side effects double-count | Restore snapshots, deduplicate, or rebuild namespaces |
| Silently replacing event time with processing time | Window outputs shift | Document time domains and degraded-mode policies |
| Transforms making unversioned external lookups | Replays produce different results | Snapshot/version reference data |
| Dedup markers shorter than replay horizons | Duplicate effects after backfills | Extend retention or use durable ledgers |
| Unversioned checkpoints/state | Restores fail after deploys | Serializer/schema compatibility and migrations |
| Assumptions without owners | Nobody verifies when things change | Assign owners and validation deadlines |
| Treating unknown as true | Bugs surface only in production | Block, use fallbacks, or explicitly accept risk |

## 17. Self-Practice Exercises

**Exercise 1 — Distinguishing Assumptions and Guarantees.**

A dashboard shows P99 event lateness was 3 minutes over 30 days. Can we document a guarantee that every event arrives at most 3 minutes late?

*Hint:* No. That is an observation over a past window; a source contract or policy is required to make a guarantee. Choose a larger allowed lateness and document the rationale.

**Exercise 2 — Replay Horizons.**

A job requires up to 10 days of replay. Source retention is 7 days while an archive keeps 30 days. What should the design specify?

*Hint:* The 10-day replay horizon exceeds source retention; specify the archive as the replay source for older data and test offset/schema compatibility.

**Exercise 3 — Identity.**

Two distinct events share the same `orderId` yet have different event IDs. Should we deduplicate by `orderId` alone?

*Hint:* No, if they are two valid updates for the same order. Use event ID or `(orderId, sequence)` depending on semantics.

**Exercise 4 — Time Domains.**

An event has event time 09:00, ingestion time 09:08, and processing time 09:09. Which field should business windows grouped by event occurrence time use?

*Hint:* Event time, with defined timezone and lateness policies.

**Exercise 5 — Checkpoint Boundaries.**

A checkpoint stores `nextOffset=121`. Which position should be read first after restore?

*Hint:* Offset 121; 120 was the last processed offset if the source uses contiguous offsets per declared semantics.

**Exercise 6 — Non-Deterministic Transforms.**

An operator calls `Instant.now()` to attach `processedAt`. Replays produce fresh timestamps. Is this a bug?

*Hint:* Depends on the contract. If reproducible outputs are required, timestamps must be passed as inputs or saved at the source. If `processedAt` is a processing observation, document that it changes across replays.

**Exercise 7 — Dedup Retention.**

The source allows 14-day replays while dedup markers expire after 5 days. What is the risk and mitigation?

*Hint:* Old replays can recreate side effects. Extend retention, use a durable ledger, or bound replay horizons by policy.

**Exercise 8 — Refuted Assumptions.**

Producers start emitting local timestamps without timezones when the contract assumed UTC instants. How should this be handled?

*Hint:* Quarantine or halt time-dependent paths, verify producer timezones, fix serializers, and replay only once reliable conversion rules exist.

## Conclusion

Assumptions about data, time, and replay are an integral part of dataflow program design. They govern how schemas are interpreted, how events are identified, when windows close, how far back sources can be reread, which checkpoints can restore under which graph versions, and whether side effects remain safe when rerun.

Record each assumption with a scope, evidence, owner, verification method, status, and impact if false. Separate assumptions from requirements, guarantees, and observations; verify critical assumptions at build-time, in integration tests, and at runtime; and link them directly to decisions on windows, partitions, checkpoints, and sinks. Whenever an assumption changes, review every dependent decision and choose deliberate fallbacks. That way, graphs not only run accurately on today's data, they also remain grounded for recovery, replay, and safe evolution.
