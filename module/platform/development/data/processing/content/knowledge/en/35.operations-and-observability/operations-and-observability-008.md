# Deploying New Versions While Accounting for Legacy Schemas and State

## 1. Why Must New Pipeline Deployments Account for Data from Prior Versions?

In **DATA_PROCESSING** systems, a release may change how data is read, normalized, filtered, transformed, joined, grouped, or aggregated using Java Collections and the Stream API. At deployment time, however, the system does not start from a blank slate: old messages remain in brokers, older batches may still be running, published tables and results already exist, and streaming jobs hold state, checkpoints, offsets, and unclosed time windows.

Example: version 1 of a pipeline processes payment events with fields `eventId`, `customerId`, and `amountCents`. Version 2 adds `currency` and changes how revenue totals are stored in state. Simply swapping the JAR and restarting can cause:

- New consumers to reject messages lacking `currency`.
- Streaming jobs to fail reading state snapshots because serializers or state structures changed.
- Already-processed records to be re-counted if offsets initialize wrongly or deduplication state is lost.
- Aggregated outputs to change semantics while downstream still reads under the old contract.
- Code rollback to fail because the old version cannot understand data/state written by the new version.

**Safe deployment** means the new version can inherit valid legacy data, state, and results, or has an explicit, verifiable migration plan and matching recovery path. This is a challenge of **data contracts, pipeline correctness, and operations**, not merely software deployment tooling.

After this lesson, learners can identify compatibility boundaries, build schema and state upgrade plans, choose cutover strategies, verify pre/post-release consistency, and decide when to roll back.

## 2. Inventory Everything the New Version Must Inherit

Before designing a migration, inventory artifacts and data paths of the currently running version:

~~~mermaid
flowchart LR
    A["Sources: files, DB, API, events<br/>legacy data and schema"] --> B["Reader / deserializer"]
    B --> C["Pipeline<br/>normalize → filter → join<br/>aggregate / window"]
    S["State / checkpoints<br/>timers, dedup, watermarks"] <--> C
    C --> D["Writer / serializer"]
    D --> E["Sinks: tables, topics, files<br/>published results"]
    C --> F["Retry / DLQ / logs"]
    E --> G["Downstream consumers"]
~~~

| Component | What to review on upgrade | Common risk |
|---|---|---|
| Input data and backlog events | Schemas, field types, nulls, enums, versions, message history | New parser cannot read legacy data |
| Reference tables and join data | Join keys, type changes, time-effective records | Key mismatches, duplicated joins, or dropped records |
| Intermediate records | Staging files, shuffles, temp formats, uncommitted writes | New job recovers from incompatible artifacts |
| Processing state | Counts, sums, dedup sets, windows, timers, state TTL, serializers | Restore failure or re-counting data |
| Offsets and checkpoints | Read cursors, commit status, snapshot times | Gaps or unintended replays |
| Outputs | Schemas, keys, partitioning, ordering, overwrite/upsert semantics | Downstream breaks or displays mixed output versions |
| Error branches | Retries, dead-letter queues, quarantine | Replayed legacy messages go unrecognized |
| Operations | Throughput, lag, backpressure, alerts, dashboards | Silent wrong results while job reports "healthy" |

Changing a Java record only alters an **in-memory object structure**. It does not guarantee Avro/Protobuf/JSON, table schemas, checkpoint formats, or broker records remain compatible. Each layer carries its own contract and evolution rules.

## 3. Distinguishing Schema Compatibility from Semantic Compatibility

### 3.1. Compatibility Directions

In data exchange:

- **Backward compatibility:** new readers can read data produced by old writers.
- **Forward compatibility:** old readers can read data produced by new writers.
- **Full compatibility:** both directions hold across the published version range.

Tools may phrase these terms from either the writer's or reader's perspective. When designing upgrades, state explicitly **which writer–reader pairs** are permitted to communicate rather than relying solely on a schema registry mode name.

| Communication pair | What to verify | Example |
|---|---|---|
| Writer v1 → Reader v1 | Legacy system keeps working properly | Existing data reads identically |
| Writer v1 → Reader v2 | New reader handles legacy backlog | Added fields have valid defaults |
| Writer v2 → Reader v1 | Old consumer works once producer upgrades | Old reader ignores extra fields **if codec/contract allows** |
| Writer v2 → Reader v2 | New path works properly | Values, validation, and new semantics are accurate |

Example event schemas (using JSON to illustrate **content**, not assuming JSON shares Avro or Protobuf compatibility rules). Version v1 payload:

~~~json
{
  "eventId": "e-101",
  "customerId": "c-7",
  "amountCents": 1250
}
~~~

Version v2 payload:

~~~json
{
  "schemaVersion": 2,
  "eventId": "e-102",
  "customerId": "c-7",
  "amountCents": 850,
  "currency": "USD"
}
~~~

Reader v2 can default `currency = "USD"` for v1 records only if the source contract guarantees **all v1 events were in USD**. If historical data spans multiple currencies, a convenient default will silently corrupt totals.

### 3.2. Change Types and Desired Behavior

| Change | Risk | Recommended rollout |
|---|---|---|
| Add optional field | Old consumers may reject unknown fields | Verify codecs/readers; supply meaningful defaults |
| Rename a field | Old/new readers fail to find expected name | Keep aliases or dual-read both names during transition |
| Change type `long` → `String` | Decoding, sorting, math may break | Add new field, migrate with validation, deprecate old field over time |
| Change currency/time units | Data parses yet values are wrong | Add unit/version fields and verified conversions |
| Change partition or join key | State placement, join results, idempotency shift | Migrate keys/state and replay-test |
| Add/modify enum | Old readers fail on new values | Handle unknown values or deploy consumers before producers |
| Remove field | Downstream or historical data still needs it | Measure usage, announce deprecation, contract only when safe |
| Change output schema | Downstream consumers break | Versioned dual-publish or compatibility adapters |

**Structural compatibility does not guarantee result compatibility.** A new field may keep identical types yet alter filtering rules, window timestamps, rounding, or duplicate tie-breaking. In data processing pipelines, verify the **business contract** too.

### 3.3. Using Expand–Migrate–Contract

For incrementally deployable changes:

1. **Expand:** readers/consumers accept both v1 and v2; target schemas accept the new field while old consumers keep working.
2. **Migrate:** deploy readers first, then writers/producers emit v2; verify backlog, state, and downstream while both versions coexist.
3. **Contract:** retire v1 reading/writing and remove aliases only after backlogs drain, replay windows expire, consumers migrate, and no legacy data remains to serve.

Systems with multiple downstream consumers must review **every affected consumer** before altering writers. Schema registries block certain structural breaks yet cannot catch all semantic shifts or state dependencies.

## 4. Legacy State: Harder to Upgrade Than Source Code

A pure Java batch pipeline can often just reread historical data with new code. **Streaming or incremental** pipelines must usually resume from persisted state:

- Running totals, counters, group/join results, lookup tables, and materialized views.
- Key sets tracked for deduplication/idempotency.
- Per-key/window state, event-time timers, and pending triggers.
- Checkpoints/savepoints, source offsets, state TTLs, and recovery metadata.
- Published outputs that sinks will update or append to.

### 4.1. Three Layers to Distinguish

**Logical state schema:** meaning of fields stored in state (e.g., `count` and `sumCents`; or adding `currency`).

**Physical serializer:** how state encodes to bytes. Changing a Java record, class name, codec library, or serializer can render old bytes unreadable even when logical fields match.

**Operator/partition identity:** state binds to operator IDs, key serializers, partitions, and topology. Renaming an operator or changing key partitioning can prevent frameworks from mapping state without dedicated migration.

Moving from v1 to v2 may thus require **a legacy state reader and a migration step**; changing in-memory object types alone is insufficient. Verify restore, rescale, and serializer evolution capabilities against your exact engine and version.

### 4.2. Preserving Business Invariants During State Evolution

Suppose v1 state holds `sumCents` and `count`, while v2 adds `currency` and `stateVersion`.

| Invariant | Why it matters |
|---|---|
| Totals and counts stay unchanged across migration | Prevents sudden spikes/drops in reports |
| Never change units without converting values | 100 cents differs from 100 whole currency units |
| Keys map one-to-one or follow explicit merge/split rules | Prevents lost state when changing partition/join keys |
| Dedup horizon still covers replay window | Prevents double-counting records after restart |
| Event-time timers and watermarks follow engine semantics | Prevents prematurely closing or reopening windows |
| Offsets/checkpoints align with sink commits | Prevents "lost" or "doubled" outputs |

**Not all state changes can be migrated automatically.** If v2 introduces an aggregation not derivable from v1 state, you may need to rebuild state from historical data or run in parallel—requiring replay retention, compute capacity, and time.

### 4.3. Checkpoints, Savepoints, and Cutover Points

Before stopping the old version, determine:

1. Which recovery point is complete and holds the exact state/offsets to keep?
2. How far has the sink committed? Do source checkpoints match what is visible at the sink?
3. Is the snapshot format directly readable by v2, or is a state migration job required?
4. Can v1 restart from that exact snapshot if needed? If not, keep a **verified, protected v1 snapshot** before migrating.
5. Are there in-flight items, open windows, retries, or pending outputs needing special handling?

Depending on the framework, checkpoints may be taken automatically for fault recovery while savepoints/snapshots support planned upgrades. Never treat terminology as universal guarantees: retention, topology edits, and compatibility depend on the concrete engine and serializer.

## 5. Choosing a Rollout Strategy Based on Compatibility

| Strategy | When appropriate | What must be protected |
|---|---|---|
| Rolling upgrade | V1/v2 coexist reading data; compatible state and protocols | Consumer–producer overlap, commits, and state ownership |
| Stop–snapshot–migrate–start | Serializer/topology changes need explicit state conversion | Consistent snapshot/offset/sink cutover, acceptable downtime |
| Blue–green | Isolated environments allowing verification before traffic cutover | Only one side publishes authoritative output; prevent double writes |
| Shadow / dual-run | Compare outputs on identical inputs without altering primary sink | Separate shadow sink, identical logical inputs, clear comparison criteria |
| Rebuild state from history | Legacy state unmigratable yet replayable history exists | Replay horizon, compute cost, correctness, and idempotency |

Rolling upgrades for stateless web services are usually simpler than upgrading stateful streaming jobs. **Never run two jobs writing the same keys to one sink without fencing, versioning, or idempotency.** Two producers both incrementing totals can double data even while both jobs report "running cleanly."

### A Typical Safe Rollout Sequence

~~~mermaid
flowchart TD
    A["Inventory schemas / state / downstream"] --> B["Deploy reader compatible with v1 and v2"]
    B --> C["Verifiable snapshot / backup"]
    C --> D["Shadow test and test state migration"]
    D --> E{"Meets correctness + SLO?"}
    E -- "No" --> F["Fix adapter / migration"]
    F --> D
    E -- "Yes" --> G["Stop or fence legacy writer"]
    G --> H["Restore/migrate state + offsets"]
    H --> I["Activate new writer / cutover"]
    I --> J["Monitor output, lag, checkpoints"]
    J --> K{"Passes post-deploy gates?"}
    K -- "No" --> L["Stop publishing, execute rollback plan"]
    K -- "Yes" --> M["Keep compatibility across replay window"]
~~~

Exact ordering depends on producer/consumer roles and migration mechanics, yet two rules never change: **remain able to read legacy backlog** and **enforce a single authoritative publication path** at cutover.

## 6. Java 17 Example: Upgrading v1 Events and State to v2

The example below illustrates the **logical conversion** after v1 data has already been decoded by an appropriate reader. It assumes the legacy contract guaranteed all v1 transactions were in USD. Without that guarantee, obtain currency from external metadata or raise an error; never blindly assign USD.

`VersionedPipelineMigration.java` runs standalone on Java 17 with zero external libraries:

~~~java
import java.util.Objects;

public class VersionedPipelineMigration {
    record EventV1(String eventId, String customerId, long amountCents) {}

    record EventV2(
            int schemaVersion,
            String eventId,
            String customerId,
            long amountCents,
            String currency
    ) {}

    record AggregateStateV1(long eventCount, long totalCents) {}

    record AggregateStateV2(
            int stateVersion,
            long eventCount,
            long totalCents,
            String currency
    ) {}

    private static final int CURRENT_VERSION = 2;
    private static final String LEGACY_CURRENCY = "USD";

    static EventV2 upgradeEvent(Object decodedEvent) {
        if (decodedEvent instanceof EventV2 v2) {
            validateEvent(v2);
            return v2; // Re-running conversion does not alter values.
        }
        if (decodedEvent instanceof EventV1 v1) {
            EventV2 upgraded = new EventV2(
                    CURRENT_VERSION, v1.eventId(), v1.customerId(),
                    v1.amountCents(), LEGACY_CURRENCY);
            validateEvent(upgraded);
            return upgraded;
        }
        throw new IllegalArgumentException("Unsupported event version");
    }

    static AggregateStateV2 upgradeState(Object decodedState) {
        if (decodedState instanceof AggregateStateV2 v2) {
            validateState(v2);
            return v2;
        }
        if (decodedState instanceof AggregateStateV1 v1) {
            AggregateStateV2 upgraded = new AggregateStateV2(
                    CURRENT_VERSION, v1.eventCount(),
                    v1.totalCents(), LEGACY_CURRENCY);
            validateState(upgraded);
            return upgraded;
        }
        throw new IllegalArgumentException("Unsupported state version");
    }

    static AggregateStateV2 addEvent(
            AggregateStateV2 current, EventV2 event) {
        validateState(current);
        validateEvent(event);
        if (!Objects.equals(current.currency(), event.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }

        // Simple demo: assumes upstream already deduped events.
        return new AggregateStateV2(
                CURRENT_VERSION,
                Math.addExact(current.eventCount(), 1),
                Math.addExact(current.totalCents(), event.amountCents()),
                current.currency());
    }

    private static void validateEvent(EventV2 event) {
        if (event.schemaVersion() != CURRENT_VERSION
                || event.eventId() == null || event.eventId().isBlank()
                || event.customerId() == null
                || event.customerId().isBlank()
                || event.currency() == null
                || event.currency().isBlank()) {
            throw new IllegalArgumentException("Invalid event");
        }
    }

    private static void validateState(AggregateStateV2 state) {
        if (state.stateVersion() != CURRENT_VERSION
                || state.eventCount() < 0
                || state.currency() == null
                || state.currency().isBlank()) {
            throw new IllegalArgumentException("Invalid state");
        }
    }

    public static void main(String[] args) {
        // Simulate objects already decoded under v1 schema.
        AggregateStateV1 oldState = new AggregateStateV1(3, 1_000);
        EventV1 oldEvent = new EventV1("e-4", "customer-7", 250);

        AggregateStateV2 restored = upgradeState(oldState);
        EventV2 normalizedEvent = upgradeEvent(oldEvent);
        AggregateStateV2 next = addEvent(restored, normalizedEvent);

        if (next.eventCount() != 4 || next.totalCents() != 1_250
                || !"USD".equals(next.currency())) {
            throw new AssertionError("Migration changed the result");
        }
        if (!upgradeState(restored).equals(restored)) {
            throw new AssertionError("Migration is not idempotent");
        }

        System.out.println("Migrated state: " + next);
    }
}
~~~

### What the Example Proves and Does Not Prove

The code uses `instanceof` to handle two object types **after decoding**; it does not decode legacy snapshot bytes from Kafka, databases, or framework checkpoints. Real systems need v1 readers/schemas/serializers, migration into the v2 model, and matching writers. If old serializers are removed, the new program may crash before ever reaching `upgradeState`.

`addEvent` intentionally handles only accumulation. It assumes upstream **deduplicated** by `eventId` and output commits are coordinated. Idempotent `upgradeState` calls alone do not make the pipeline *exactly-once*: guarantees must hold across sources, checkpoints, state, and sinks.

When a new version changes keys, currencies, window definitions, or aggregation rules, design matching conversions and broader tests. If state holds windows, account for watermarks, timers, late events, and TTLs in addition to totals; never load old state and treat it as a freshly started window.

### What Should Migration Tests Cover?

| Test case | Expectation |
|---|---|
| v1 event missing new fields | Reader/migration produces outcome matching v1 contract |
| Valid v2 event | Preserves data, clear schema version |
| v1 state snapshot | Accurately restores counts, sums, keys, and units |
| v2 state snapshot | Unchanged when conversion runs again |
| Unknown version or corrupt payload | Fails cleanly rather than silently applying wrong defaults |
| Incompatible currency/key | Does not mis-sum; routes to error handling |
| Event replay across cutover | No duplicate outputs when dedup/state restores |
| Unclosed windows and late events | Results follow event-time/allowed-lateness policies |
| Restore from real checkpoint | Real serializers, operator IDs, and offsets are compatible |
| Rollback | Can reload saved snapshot and handle outputs per plan |

With Java Collections/Stream API, run v1 and v2 fixtures through the normalized pipeline and compare outputs. For stateful streaming, add integration tests inside the real framework to verify restores and commit timing.

## 7. A Verifiable Deployment Procedure

### Phase A — Prepare and Block Risky Changes

**1. Record versions and scope:** code version, schema versions, serializers, job state, state backend, partition keys, input offsets, output schemas, and all affected consumers.

**2. Classify the change:** processing code only; compatible field addition; semantic change; type change; key/topology change; or incompatible state migration. Each carries distinct risk and testing requirements.

**3. Capture baseline:** record input volumes, per-key totals, error counts, latency, lag, state size, checkpoint duration, retry rates, output checksums, and business metrics prior to deployment.

**4. Create recovery point:** confirm required snapshots/checkpoints and output versions are saved, accessible, protected from expiry, and **restore-tested** in an isolated environment. A file path alone never proves a snapshot restores cleanly.

**5. Prepare rollback and cutover plan:** define decision owners, stop criteria, how old writers close, how new writers stay isolated, and how data/offsets recover if needed.

### Phase B — Test Compatibility and Migration

**6. Contract tests:** execute the v1/v2 writer and v1/v2 reader matrix for all pairs actually needing support. Validate schemas, defaults, unknown fields, and edge values.

**7. Replay tests:** pass historical fixtures through normalize/filter/join/aggregate and check expected outputs plus invariants on counts, monetary totals, keys, and uniqueness.

**8. State restoration:** restore a v1 snapshot in a test environment, run migration, then process a known event sequence. Verify timers, state TTLs, dedup, watermarks, and output updates.

**9. Shadow run where appropriate:** run v2 on the same logical input as v1 while writing to an **isolated test sink**. Compare by window and key; for delayed streams, compare only once windows qualify as complete. Define acceptable tolerances upfront.

### Phase C — Cutover

**10. Prevent overlapping writes:** stop the old writer or use fencing tokens/generation IDs so the sink rejects superseded writers; confirm older requests/transactions finished or were handled per contract.

**11. Record transition milestone:** store snapshots/offsets, schema version, job ID, timestamp, and sink generation. With transactional sinks, use corresponding commit mechanics; never assume checkpoints and database writes across two systems are automatically atomic.

**12. Launch v2:** restore/migrate from the chosen checkpoint or perform a controlled replay; verify the new reader handles legacy backlog. Enable authoritative publication only after all gates pass.

**13. Observe canary window:** verify outputs, lag, error rates, checkpoint success, and tail latency. For batches, compare outputs by run ID/version and ensure only one run is published as "current."

### Phase D — Finalize

**14. Retain compatibility path:** keep v1 reading capability while legacy data, retries, retention, or replay needs persist; never delete serializers/migration scripts the instant v2 starts running smoothly.

**15. Retire legacy path conditionally:** only after proving no legacy writers/readers remain and recovery no longer depends on them should you remove aliases, delete old code, tighten schema policy, and continue long-term monitoring.

## 8. Rollback: Reverting Code Does Not Necessarily Revert State

Suppose v2 wrote state with a new serializer, changed keys, and emitted outputs under version 2. When a total discrepancy appears, simply redeploying the v1 JAR can leave v1 **unable to read v2 checkpoints**. Even if v1 restarts from its old v1 checkpoint, events already handled by v2 may replay and create duplicate outputs.

A practical rollback plan must specify:

1. **Halt publication:** disable the v2 writer or revoke publish rights via fencing; preserve logs and metadata for investigation.
2. **Choose recovery point:** identify a restorable v1 snapshot and aligned offset/sink boundary.
3. **Handle v2 outputs:** with versioned tables/outputs, switch the active pointer back to the old version; if overwriting a single table, execute prepared restoration or compensating updates.
4. **Reprocess the delta:** replay from a safe offset and protect the sink with proper keys/idempotency/transactions. Never let old and new jobs concurrently write to the same total.
5. **Verify:** check counts, totals, error records, committed offsets, lag, and downstream views before reopening traffic.

**Rollback is not automatically the inverse of migration.** If the new version wrote data v1 cannot represent or historical inputs expired past replay retention, only a *roll-forward fix* (deploying a patched v2) or custom recovery may be viable. Know this boundary **before** cutover.

### Writer Fencing Example

If the sink stores `activeGeneration = 12` while v1 writes under generation 12, cutover can transfer write authority to generation 13 for v2. Every publish operation must be checked by the sink within the same consistency boundary as the write; stale v1 writers are then rejected once authority shifts. A client-side config flag that the sink never enforces will not stop in-flight network requests or unstopped legacy workers.

For versioned output tables, an alternative is writing `output_version=v2-candidate` and flipping the `current_version` pointer only after data verification. This pattern works especially well for batches and re-materializable views.

## 9. Post-Deployment Operational Observability

A job reporting **RUNNING** does not guarantee accurate output. Track both system health and data correctness.

| Signal | What it catches | Response if anomalous |
|---|---|---|
| Decode / schema errors by version | Legacy messages or new format unreadable | Pause new writer, inspect adapters and schemas |
| Restore/migration failures | Incompatible state serializer or operator mapping | Halt cutover, verify restore from safe snapshot |
| Input, filtered, invalid, DLQ records | Abnormal drop or error rate | Compare v1/v2 by reason code |
| Output counts, checksums, per-key sums | Data mismatch while job stays running | Block publish / roll back per agreed criteria |
| Consumer lag, queue depth, watermark lag | Growing backlog and unclosing windows | Inspect throughput, skew, backpressure |
| Checkpoint duration/success | Risk of lost progress and slow restores | Inspect state size, I/O, and resources |
| State bytes, TTL evictions, dedup hits | State bloat or premature eviction | Check key serializers, windows, and TTLs |
| CPU, heap, GC, p95/p99 latency | Performance regression on deploy | Compare under matching workloads and resource limits |
| Sink retries, duplicate/rejected writes | Double writes or generation conflicts | Check fencing, idempotency, commits |
| Downstream consumer errors | Downstream not yet compatible | Pause contract phase, coordinate consumer upgrades |

Metrics need version labels like `service_version`, `schema_version`, and `job_generation` to distinguish v1/v2. Avoid high-cardinality IDs (such as event IDs or customer IDs) in metric labels; put granular details into bounded, access-controlled traces/logs.

**Illustrative gate criteria:** during shadow testing, per-key totals diverge zero beyond documented rounding rules, decode errors do not climb, lag stays within SLO, and checkpoints succeed continuously. Real thresholds derive from baselines and system SLAs; great p95 latency never compensates for lost data.

### Short Runbook When Discrepancy Is Detected

~~~text
Detect error / checksum mismatch / lag exceeding threshold
    ↓
Identify involved version, runId, offsets, and checkpoints
    ↓
Pause new writer or revoke publication rights
    ↓
Preserve reconciliation evidence, inspect input → state → output
    ↓
Decide rollback vs. roll-forward fix based on restore capability
    ↓
Recover/replay per plan and verify results
    ↓
Re-enable publication, continue monitoring during stabilization window
~~~

During investigation, avoid logging sensitive raw payloads and never manually alter offsets/checkpoints without understanding their link to sink commits. Document decisions alongside evidence so future upgrades further reduce risk.

## 10. Practice Scenario: Upgrading a Revenue Aggregation Stream

Suppose v1 ingests payments with `eventId`, `customerId`, and `amountCents`, computing per-customer totals over 5-minute windows. Legacy v1 consumers still exist, v1 checkpoints store sums and dedup state, and events can arrive up to 2 minutes late. V2 adds `currency`, introduces a per-currency output, and changes the state serializer.

Build a deployment plan answering:

1. Can v1 consumers read v2 events? How does reader v2 handle v1 backlog if all v1 transactions were USD? What if legacy sources did not guarantee USD?
2. Which fields must v1 snapshots retain to accurately restore totals, dedup state, windows, timers, and processed positions?
3. Does changing the key from `customerId` to `(customerId, currency)` split one legacy state entry into multiple new entries? If so, what historical data is needed to do this accurately?
4. How do you shadow-run v2 on identical inputs without writing twice to the authoritative revenue table?
5. At which milestone may writer v1 stop and writer v2 begin? How are source offsets bound to committed outputs?
6. Before rolling back v2, what must be checked regarding v2 checkpoints, new outputs, v1 snapshots, and replayable data?
7. Which metrics must be compared between v1 and v2 to prove both data correctness and operational health?

A strong plan includes a **rollout sequence diagram**, **compatibility matrix**, **state restore proof**, **single-publication strategy**, and **explicit stop/rollback criteria**.

## 11. Pre-Release Checklist

- [ ] Inventoried input schemas, intermediate formats, output schemas, downstream consumers, state, checkpoints, offsets, retries, and DLQs.
- [ ] Identified which v1/v2 writer–reader pairs coexist and tested both structural and semantic compatibility.
- [ ] Identified changes to types, units, keys, partitions, windows, dedup, and state TTLs.
- [ ] Built legacy state readers/serializers, tested migration against real snapshots or planned source-based rebuilds.
- [ ] Established recoverable snapshot/offset/sink cutover points; restore-tested in isolation.
- [ ] Ran historical fixtures and replay tests across normalization, filtering, joins, grouping, aggregation, and output.
- [ ] Shadow/canary runs cause zero side effects on authoritative outputs; only authorized writers publish.
- [ ] Established baselines and gates for correctness, decode errors, lag, watermarks, checkpoints, retries, CPU/memory, and latency.
- [ ] Prepared rollback covering code, state, offsets, outputs, and safe boundaries; identified roll-forward-only cases.
- [ ] Retained legacy compatibility across backlogs/replays/downstream until safe to contract old schemas.

Deploying a new pipeline version means **continuing an already-running processing history**. By versioning schemas, state, and outputs together; testing restores/replays before cutover; controlling write authority; and monitoring post-deploy data quality, systems can evolve Java logic, batch/streaming topologies, or partitioning strategies while safeguarding both historical and live data correctness.
