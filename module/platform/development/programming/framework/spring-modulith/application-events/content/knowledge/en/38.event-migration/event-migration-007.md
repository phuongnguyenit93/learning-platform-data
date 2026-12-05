# Before-and-After Reconciliation

Event migrations often change one or more parts of a communication flow: producers update event contracts, consumers move to new listeners, integration events are externalized through a different broker, or projections are rebuilt from event history. After switching over, merely seeing the new consumer run without errors is not enough to conclude that data and business behavior remain correct. Before-and-after state reconciliation is required to catch missing events, duplicate processing, out-of-order application, altered payloads, or diverging business outcomes.

Before-and-after reconciliation is the process of comparing data, events, and business invariants in the old source against outcomes produced by the new flow. This process requires a deterministic data anchor, a canonical normalization strategy for comparison, acceptance thresholds for discrepancies, and a workflow for resolving mismatched records. In Spring Modulith, application events coordinate modules and the Event Publication Registry tracks publications to listeners; the registry supports reliable delivery but does not perform data reconciliation across versions on its own.

## Objectives

After this lesson, you will be able to:

- Identify authoritative data sources and reconciliation scope before migration.
- Capture a consistent baseline and define watermarks for comparison while the system stays live.
- Run shadow consumers or dual-runs without duplicating business side effects.
- Compare event counts, event IDs, payloads, and business results by partition.
- Canonicalize data before computing checksums or running detailed comparisons.
- Classify discrepancies, resolve missing/duplicate/out-of-order events, and track remediation.
- Define cutover, rollback, and migration closure criteria.
- Combine reconciliation with the Event Publication Registry, inbox/idempotency, and observability.

## 1. What does reconciliation prove?

An event migration can succeed at the infrastructure level yet still be wrong at the business level. A new broker receiving all messages does not mean the new consumer built the right projection. A new consumer deserializing payloads does not mean all legacy events converted accurately. Equal event counts on both sides do not prove both sets share identical identities or meanings.

Reconciliation must answer at least four questions:

1. **Coverage:** were all events or aggregates within the migration scope processed by the new flow?
2. **Uniqueness:** were any events dropped or applied multiple times?
3. **Equivalence:** are post-processing data and business state equivalent to expected outcomes?
4. **Traceability:** can every discrepancy be traced back to an event ID, aggregate, consumer, schema version, and processing attempt?

For example, the system migrates `OrderProjectionV1` to `OrderProjectionV2`. Both consumers may receive 10,000 events, yet V2 drops an address-update event and applies a refund event twice. Totals match because one duplicated event offsets one missing event. Therefore, count checks must accompany event-ID set checks and business invariant checks.

## 2. Selecting the source of truth and comparison scope

Before comparing, determine which data is the authoritative source. In an event-driven flow, multiple copies may exist: aggregates in databases, event stores, broker logs, projections, and consumer state tables. Not every copy is a source of truth.

| Subject | Possible comparison source | Question |
|---|---|---|
| Emitted events | Event store, outbox, or source log with stable identifiers | Which events did the producer emit? |
| Delivered events | Broker offsets/queue metadata and consumer inbox | Which events did the consumer receive? |
| Internal publications | Event Publication Registry | Which listeners completed or remain incomplete? |
| Projections | Old and new projection tables at the same watermark | Do both processing paths yield the same state? |
| Financial/inventory business state | Authoritative ledger or aggregate | Are totals, quantities, and statuses conserved? |

Do not treat an old projection as the source of truth if that projection already had bugs or became stale. Reconcile both outcomes against an authoritative source or business-approved invariants. If no complete historical source exists, document the limitation and define what can only be reconciled by current snapshot.

Scope should be explicit: which event types, tenants, time windows, aggregates, schema versions, and consumers. Avoid running a single unpartitioned system-wide comparison; when discrepancies arise, they will be hard to isolate and fix.

## 3. Establishing a baseline before migration

A baseline is a snapshot of state captured before the new flow begins producing results. It provides an anchor for post-migration comparison. A solid baseline requires a clear timestamp or watermark, scope definition, and repeatable capture method.

Baseline metadata typically includes:

- `migrationId`: identifier for a migration run.
- `scope`: event types, tenants, partitions, or aggregates in scope.
- `capturedAt`: when the baseline was taken.
- `sourceWatermark`: sequence, event offset, or high-water mark at the source.
- `schemaVersion`: contract version used to read the data.
- `recordCount`: number of events/aggregates in scope.
- `digest`: aggregate checksum or hash over canonicalized data.
- `status`: snapshot state and completion time.

Example migration control record:

```text
MigrationCheckpoint
  migrationId
  scopeKey
  sourceWatermark
  baselineCapturedAt
  baselineCount
  baselineDigest
  targetWatermark
  targetCount
  targetDigest
  reconciliationStatus
  mismatchCount
  updatedAt
```

Do not capture a baseline using multiple separate queries while data mutates without snapshot isolation or a watermark. If the start of the snapshot is read at 10:00 and the end at 10:05, the two halves reflect different points in time. Use snapshot isolation, consistent reads, event sequences, or CDC to establish a repeatable cut point.

## 4. Watermarks while the system continues receiving events

During migrations running concurrently with production traffic, data continues changing. Comparing two tables at the same wall-clock time does not guarantee they reflect the same set of events because the two consumers have different latencies.

A watermark marks the boundary of events created or processed. Depending on the system, a watermark may be:

- A monotonically increasing aggregate or event-store sequence.
- Recorded Kafka partition offsets.
- The highest committed outbox ID at snapshot time.
- A CDC log position or transaction log sequence number.
- A timestamp paired with a stable ordering identifier if the source lacks sequences.

Prefer strictly ordered sequences/offsets over bare timestamps. Clocks across instances can skew; multiple events can share a timestamp; retried events can reach consumers after newer ones.

One structured approach is locking watermark `W0`, then reconciling all events with sequences up to `W0`. Newer events flow as a delta stream. Once the new consumer catches up to a new watermark `W1`, lock the next delta interval and compare again. This avoids halting producers for extended periods.

```mermaid
flowchart TD
    A[Select migration scope] --> B[Capture baseline at watermark W0]
    B --> C[Run new consumer in shadow mode]
    C --> D[Reconcile snapshot up to W0]
    D --> E[Reconcile delta W0 to W1]
    E --> F{Discrepancy within threshold?}
    F -->|No| G[Classify and fix discrepancies]
    G --> E
    F -->|Yes| H[Lock next watermark]
    H --> I[Ready for cutover?]
```

Watermarks are meaningful only if every event in scope can be mapped to its sequence/offset. If events originate from multiple producers without global ordering, use per-partition or per-aggregate watermarks instead of inventing a nonexistent system-wide sequence number.

## 5. Choosing a reconcilable migration strategy

Common strategies include:

| Strategy | How it works | What to reconcile |
|---|---|---|
| Shadow consumer | New consumer reads copies of events without external side effects | Compare projections/computed outputs against old consumer |
| Dual publish | Producer emits both old and new contracts | Compare event IDs, payload mappings, and counts across both streams |
| Dual consume | Two consumers process the same event source | Compare output state and prevent duplicate side effects |
| Replay | Replay event history into the new consumer | Compare rebuilt state against baseline or source of truth |
| Per-partition cutover | Move one tenant/partition/aggregate at a time to the new flow | Reconcile each partition individually before advancing |

Shadow consumers are generally the safest way to evaluate new logic because they compute outputs without sending emails, charging payments, releasing stock, or calling external systems. If a shadow consumer writes its own projection, use a separate database/schema or namespace to avoid overwriting production data.

Dual publish lets old and new consumers coexist, though producers must not perform two unguarded writes. If writing the old event succeeds and the new event fails, the streams diverge. A transactional outbox or shared transaction covering source data and both publications helps keep both records atomic within database limits.

Dual consume does not mean both consumers may perform the same side effect. If both send notifications or invoke payment providers, users receive two notices or double charges. During shadow phases, disable side effects or enforce tightly scoped idempotency keys.

## 6. Canonicalizing data before comparison

Two payloads may represent identical business data yet differ byte-for-byte due to JSON field order, timestamp formatting, decimal scale, or null representation. Hashing raw payloads directly causes false positives. Conversely, over-aggressive normalization can mask real business differences.

Define a canonical representation per event or aggregate type:

- Sort fields and collections deterministically when order carries no meaning.
- Normalize timestamps to UTC and a uniform precision.
- Normalize decimals according to defined scale/currency rules; avoid floating point for money.
- Distinguish absent fields, `null`, default values, and empty strings if the contract treats them differently.
- Normalize enum aliases or status codes only when they are genuinely equivalent.
- Exclude non-business operational fields such as `processedAt`, hostname, or trace ID.
- Retain event ID, aggregate ID, sequence, and schema version in reconciliation reports.

For example, `occurredAt` values `2026-11-25T10:00:00Z` and `2026-11-25T17:00:00+07:00` represent the same instant. Normalize both to UTC instants before comparing. However, never ignore `currency` simply because `amount` values match.

Canonicalization rules must be versioned. Changing normalization rules mid-migration can make old and new digests incomparable. Store `canonicalizationVersion` alongside baselines and digests.

## 7. Multi-level reconciliation

Do not start by comparing every single payload across a huge dataset. Progress from summary levels down to granular details to isolate discrepancies efficiently.

| Level | Check | Detects |
|---|---|---|
| Overview | Event counts, aggregate counts, totals by event type | Large-scale drops or inflation |
| Partition/tenant | Counts and digests by tenant, partition, date, or event type | Isolates diverging subsets |
| Identity | Compare sets of event IDs and aggregate IDs | Missing events, unexpected events, duplicates |
| Payload | Compare canonical payloads or business fields | Bad mappings, lost fields, unit shifts |
| State | Compare projections and aggregate state at the same watermark | Consumer producing different outputs |
| Invariant | Monetary totals, quantities, balances, terminal states | Business bugs even when payloads look valid |

For instance, daily event counts match, yet `COMPLETED` order counts differ. Then compare by order ID and status. A migration might emit the right count of events while misassigning events to the wrong tenant; system-wide totals still match. Therefore, partition reconciliation along meaningful dimensions such as tenant, event type, and aggregate.

## 8. Checking for missing, duplicate, and out-of-order events

Stable event IDs are the key to comparing two streams. For a given scope and watermark, discrepancies fall into:

- **Missing:** present in source, absent in target.
- **Unexpected:** present in target, outside source or locked scope.
- **Duplicate:** a single event ID recorded or applied multiple times.
- **Payload mismatch:** identical event ID with differing canonical content.
- **Out of order:** aggregate sequences applied in the wrong order.
- **Late arrival:** valid event arriving after the expected processing watermark.

Do not immediately lump `late arrival` with `missing`. An event may be queued or retrying. Cross-check consumer lag, broker offsets, publication status, and processing times. Declare an event missing only after the scope passes its wait window and all delivery paths have been checked.

Example SQL comparing event IDs across two staging tables:

```sql
SELECT old.event_id, 'MISSING_IN_NEW' AS mismatch_type
FROM old_event_snapshot old
LEFT JOIN new_event_snapshot new
  ON new.event_id = old.event_id
WHERE new.event_id IS NULL

UNION ALL

SELECT new.event_id, 'UNEXPECTED_IN_NEW' AS mismatch_type
FROM new_event_snapshot new
LEFT JOIN old_event_snapshot old
  ON old.event_id = new.event_id
WHERE old.event_id IS NULL;
```

Table names and syntax are general examples; adapt them to your database and snapshot storage. Before comparing, both sets must share the same `migrationId`, scope, watermark, and filter criteria.

To detect duplicates, count occurrences by event ID:

```sql
SELECT event_id, COUNT(*) AS occurrences
FROM new_event_snapshot
GROUP BY event_id
HAVING COUNT(*) > 1;
```

If the same event ID appears multiple times yet was applied only once thanks to an inbox/deduplication, distinguish duplicate delivery from duplicate business effect. Repeated delivery can be normal at-least-once behavior; repeated business effect is the defect to prevent.

## 9. Reconciling payloads and business outcomes

Once event IDs align, compare canonicalized payloads. Compute digests per event or partition batch to pinpoint diverging slices quickly. When digests differ, pull the affected event IDs to compare field-by-field and diagnose root cause.

Digests are only a discrepancy detector. They do not tell which field broke and do not replace business checks. For financial data, compare currency totals, transaction counts, and ledger states. For inventory, compare quantities per SKU/warehouse and active reservations. For orders, compare statuses, line items, totals, and payment/shipment links.

Example inventory invariant:

```text
availableQuantity
+ reservedQuantity
+ allocatedQuantity
== totalTrackedQuantity
```

Example payment invariant:

```text
capturedAmount - refundedAmount == netSettledAmount
```

Formulas must reflect your actual domain model; do not apply illustrative invariants blindly if your system uses intermediate states, multi-currency accounting, or different ledger rules. Let domain owners define invariants and acceptable tolerances.

## 10. Reconciling when two consumers have different latencies

Old and new consumers may process the same events at different speeds. Comparing projections right after publishing often flags false mismatches because one side has not caught up. Before comparing, confirm both consumers processed up to the same watermark or identical set of event IDs.

A workflow:

1. Pick source watermark `W`.
2. Wait for the old consumer to process up to `W`.
3. Wait for the new consumer to process up to `W`.
4. Verify no events in scope `<= W` remain in-flight or retrying.
5. Snapshot projections of both consumers.
6. Canonicalize and compare snapshots.

With Kafka, watermarks can be per-partition offsets; for queues lacking global offsets, use event IDs and consumer inboxes/checkpoints. Within Spring Modulith internals, combine listener publication status with consumer-persisted business checkpoints. Never infer a consumer has caught up merely from the absence of exceptions in logs.

When listeners run asynchronously via `@ApplicationModuleListener`, producer commit time does not mean listeners have finished. The Event Publication Registry reports incomplete publications when persistence is configured, yet business checkpoints must still record which sequence the consumer applied.

## 11. Running a safe shadow run

Shadow runs let the new consumer process live data while computing results solely for comparison. It must not perform externally visible side effects or mutate primary data sources.

Isolation measures:

- Use a dedicated schema/database or separate projection tables for the shadow consumer.
- Disable sending emails, push notifications, payments, shipments, and external write commands.
- Never grant production write credentials if the consumer only needs read access.
- Tag telemetry with `migrationId`, `consumerVersion`, and `shadow=true`.
- Keep identical input events and identical watermarks when comparing.
- Clean up shadow data per policy once the migration closes.

If the new consumer calls an internal module with side effects, mock or swap only that side-effect adapter; do not mock the logic being reconciled. The goal is running real mapping and business computations while isolating disallowed effects.

## 12. Controlled discrepancy resolution workflow

Every mismatch needs a category code, severity, owner, and resolution state. Never patch a production projection directly just to make two tables match. First determine which source is right and why they diverged.

| Discrepancy type | Possible causes | Resolution path |
|---|---|---|
| Missing event | Consumer lag, bad routing, failed publication | Check queues/registry, replay missing events |
| Duplicate delivery | Normal retry or redelivery | Verify inbox/idempotency; ensure zero duplicate side effects |
| Duplicate effect | Non-idempotent handler or broken deduplication | Halt affected flow, reconcile impact, remediate via business process |
| Payload mismatch | Incorrect mapping/schema conversion | Fix adapter/upcaster and run controlled replay |
| Ordering mismatch | Concurrent listeners or missing sequence checks | Restore per-aggregate ordering and recompute projection |
| Business invariant mismatch | New logic differs from old or source data flawed | Domain owner decides authoritative outcome and adjustment |
| Late event | Backlog or prolonged retries | Advance watermark and rerun delta reconciliation |

A reconciliation record should store `migrationId`, `eventId` or `aggregateId`, mismatch type, old value digest, new value digest, `detectedAt`, owner, resolution, replay reference, and `resolvedAt`. Omit full sensitive payloads when digests and identifiers suffice for investigation.

Corrections should happen via audited commands or compensating events with idempotency keys and authorization checks. Never directly update another module's internal tables to force alignment; let the owning module perform changes through its public API or contract.

## 13. Cutover and rollback based on reconciliation results

Cutover shifts primary processing to the new consumer or event contract. Never cut over solely because deployment succeeded. Require quantitative criteria and an observation window.

Example criteria:

- All partitions in scope reconciled up to the agreed watermark.
- Zero unexplained missing events.
- Zero duplicate business effects.
- Critical business invariants match strictly or fall within domain-approved tolerances.
- Payload mismatch and deserialization error rates are zero or within justified, approved thresholds.
- New consumer meets target latency, throughput, and error-rate SLOs.
- Plans exist to drain old backlogs and DLQs after cutover.
- Rollback or forward-fix paths are defined if post-cutover drift emerges.

Rollback does not always mean rolling data backward. If the new consumer executed external side effects, stopping it does not undo them. Know which events were applied, the last checkpoint, and which side effects require compensation. In many cases, a forward-fix or controlled replay is safer than blind data rollback.

When cutting over by partition, transition only partitions meeting criteria. Maintain visibility into consumer versions by tenant/partition so you know which slices still use the old flow versus the new flow.

## 14. Role of Spring Modulith in reconciliation

Spring Modulith structures application events across modules and tracks listener publications. Relevant components include:

| Component | Role in migration/reconciliation |
|---|---|
| `ApplicationEventPublisher` | Publishes application events from producer modules |
| `@ApplicationModuleListener` | Handles events asynchronously per Spring Modulith module/transaction semantics |
| Event Publication Registry | Tracks publications to listeners and incomplete publications |
| `IncompleteEventPublications` | Finds and resubmits incomplete publications per recovery policy |
| Integration DTO/externalization | Maintains contracts and mappings at broker boundaries |
| Inbox/idempotency store | Tracks applied events in consumers to block duplicate effects |
| Reconciliation checkpoint | Tracks watermarks and before/after comparison results |

The registry is not a business audit ledger and cannot tell whether two projections are equivalent. A listener may complete its publication while writing wrong data; publication status alone will not catch domain bugs. Conversely, a projection may be accurate while the registry still shows an incomplete publication for a different listener. Combine publication status, consumer checkpoints, and business invariants.

When events are externalized, verify each hop separately: application event created, externalizer emitted message per adapter semantics, broker accepted it, consumer applied it, and outcomes reconciled. Never treat completion at an earlier hop as proof a later hop succeeded.

## 15. Example checkpoint and reconciliation result models

You can define application types to persist progress:

```java
import java.time.Instant;

public record ReconciliationCheckpoint(
    String migrationId,
    String scopeKey,
    long sourceWatermark,
    long oldConsumerWatermark,
    long newConsumerWatermark,
    Instant capturedAt
) {}

public record ReconciliationResult(
    String migrationId,
    String scopeKey,
    long comparedCount,
    long missingCount,
    long unexpectedCount,
    long duplicateCount,
    long payloadMismatchCount,
    long invariantMismatchCount,
    String status
) {}
```

These records are illustrative application-defined models, not built-in Spring Modulith APIs. A reconciliation service can:

1. Load locked checkpoints.
2. Confirm both old and new consumers reached the watermark.
3. Fetch per-partition data within the same scope.
4. Normalize data per the canonicalization version.
5. Compute counts, digests, and compare event IDs.
6. Compare projections and domain invariants.
7. Save results alongside mismatch details.
8. Mark the scope `READY_FOR_CUTOVER` only when all criteria pass.

Example migration states:

| State | Meaning |
|---|---|
| `BASELINED` | Source snapshot locked |
| `SHADOW_RUNNING` | New consumer processing input copies |
| `RECONCILING` | Comparing at watermark |
| `MISMATCH_FOUND` | Unresolved discrepancies exist |
| `READY_FOR_CUTOVER` | Cutover criteria met |
| `CUTOVER` | New flow is the primary path |
| `ROLLBACK_REQUIRED` | Issue found requiring planned revert or forward-fix |
| `COMPLETED` | Migration and post-cutover verification complete |

Every state transition needs an accountable owner or automated workflow, timestamp, watermark, and evidence. Never let a job auto-transition `MISMATCH_FOUND` to `READY_FOR_CUTOVER` merely because a subsequent run checked a different slice without errors.

## 16. Testing the reconciliation process

Tests should cover matching data, diverging data, and data mutating during reconciliation:

| Scenario | What to verify |
|---|---|
| Both consumers process same event set | Counts, IDs, and canonical payloads match |
| One event missing in new consumer | Mismatch classified as `MISSING` |
| Event delivered twice | Duplicate delivery distinguished from duplicate effect |
| Same event ID, different payload | Payload conflict detected |
| New consumer lags behind | Not marked missing before reaching watermark |
| Event arrives late after snapshot | Captured in delta reconciliation |
| Per-aggregate out-of-order | Sequence/invariant detects invalid state |
| Canonicalization changes | Digests are versioned and incompatible rules are not compared |
| Shadow consumer triggers side effect | Test catches it or test double blocks real side effects |
| Replay after mapping fix | New outcomes match invariants without duplicate effects |
| Rollback after partial cutover | Checkpoints identify affected partitions and applied side effects |
| Incomplete Event Publication Registry entries | Migration not marked complete while required publications remain pending |

In tests, use deterministic event ID fixtures and fixed watermarks. Test snapshot/delta using mutations occurring between two captures. For asynchronous consumers, wait for checkpoints to reach the watermark rather than using sleeps. For external side effects, use mock adapters to verify shadow mode triggers zero real calls.

## 17. Migration observability and reporting

Migration dashboards should display both progress and data quality:

- Source and target event counts by event type, tenant, and partition.
- Watermarks of producer, old consumer, and new consumer.
- Consumer lag and age of unprocessed events.
- Missing, unexpected, duplicate, payload mismatch, and invariant mismatch counts.
- Mismatch resolution rate and mean time to resolution.
- Incomplete publications in the Event Publication Registry.
- Replayed/redriven event counts and deduplicated side effects.
- Latency, throughput, error rates, and DLQ counts during shadow/cutover.
- Consumer versions and traffic percentage shifted to the new flow.

Logs should include `migrationId`, scope/partition, event ID, aggregate ID, schema version, watermark, consumer version, and mismatch type. Never place high-cardinality event IDs or aggregate IDs in metric labels; keep them in logs/traces or detail tables for investigation.

Final reports should document reconciled scope, final watermark, compared record count, mismatches by category, approved exceptions, approver, and cutover timestamp. A "100% matched" figure means little without knowing which dataset, normalization rules, and watermark were used.

## 18. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Comparing total event counts only | One missing and one duplicate event cancel out | Compare event IDs, partitions, and payloads |
| Capturing snapshots without watermarks | Both sides reflect different points in time | Use consistent snapshots and ordered watermarks |
| Comparing raw JSON bytes | False mismatches from serialization differences | Canonicalize using versioned rules |
| Ignoring fields as "unimportant" | Masks real business differences | Exclude only explicitly defined operational fields |
| Shadow consumer triggers side effects | Sends emails or charges payments twice | Isolate side effects and access permissions |
| Dual publish via two independent writes | One stream succeeds while the other fails | Use a transactional outbox or appropriate shared transaction |
| Treating publication registry as reconciliation | Listeners complete while writing wrong data | Compare projections and invariants independently |
| Mutating another module's tables directly | Breaks boundaries and loses auditability | Use the owning module's API/commands |
| Cutting over before new consumer catches up | Lost events or corrupted state | Wait for watermarks and quantitative criteria |
| Rolling back without checking side effects | External effects persist or repeat | Rely on checkpoints, idempotency, and compensation |

## 19. Before-and-after reconciliation workflow

```mermaid
flowchart TD
    A[Inventory producers, consumers, and event contracts] --> B[Lock source of truth and scope]
    B --> C[Capture baseline and watermark W0]
    C --> D[Run isolated shadow or dual-run]
    D --> E[Wait for both sides to reach same watermark]
    E --> F[Canonicalize and compare counts/IDs/payloads/state]
    F --> G{Any mismatch?}
    G -->|Yes| H[Classify, investigate, and fix/replay]
    H --> E
    G -->|No| I[Verify invariants and cutover criteria]
    I --> J{Criteria met?}
    J -->|No| H
    J -->|Yes| K[Cut over verified scope]
    K --> L[Run delta and post-cutover reconciliation]
    L --> M[Close migration and archive evidence]
```

Before-and-after reconciliation turns migration into an evidence-based process. Lock the source of truth, baseline, and watermarks; run the new flow in an isolated scope; compare event IDs, canonicalized payloads, state, and business invariants; resolve each mismatch with an audit trail; and only then cut over. Afterward, keep running delta reconciliation and retain decoder/replay support long enough. Spring Modulith handles event delivery and publication tracking, while checkpoints, comparisons, and discrepancy acceptance rules must be tailored to your application's business logic.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html#_event_publication_registry)
- [Apache Kafka — Message Delivery Semantics](https://kafka.apache.org/documentation/#semantics)
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
