# Inventorying the Existing Model and Frequently Executed Operations

In **DATA_ORIENTED_PROGRAMMING**, design migration does not start by turning every class into arrays, writing an ECS, or adding SIMD. The starting point is understanding **how data is currently represented, who owns it, which operations actually run, and which operations dominate system cost**. An object-oriented model may fit an admin screen well, yet a query executed millions of times per hour might only need two out of dozens of fields on each object. Conversely, an operation that looks hot on the CPU may account for only a small fraction of total latency because the system is waiting on the database or network.

**Inventorying the existing model and frequently executed operations** is the phase of creating an **evidence-backed map of the current state** before moving to a data-oriented design. That map explicitly records: record types, data contracts, relationships, identity keys, read/write paths, reference lifetimes, query frequencies, memory access patterns, resource bounds, invariants, and testability. The goal is not to criticize the legacy model, but to avoid gut-feel migrations, shifting responsibility boundaries incorrectly, or optimizing something negligible.

This lesson belongs to the **Design Migration** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will inspect a learning-event pipeline, use inventory tables and an operations matrix to identify migration candidates; build a Java 17 example that preserves identical business results between an object model and a columnar data projection; and finally design a safe rollout roadmap backed by evidence for correctness, memory, locality, batch processing, ECS, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

- Catalog the **data sources, record types, keys, relationships, and schema versions** of a specific business scope.
- Specify **ownership, mutability, aliasing, lifetimes, and publication points** for each shared structure.
- Inventory reads, writes, filters, joins, groups, updates, and serialization by **frequency, size, fields used, and load conditions**.
- Distinguish a **frequently executed path (hot path)** from rare operations that have special latency or correctness requirements.
- Build an **operation × data field matrix**, identifying hot/cold fields, sequential scans, random lookups, pointer chasing, and materialization points.
- Interpret evidence from metrics, tracing, JFR/JMC, and benchmarks without treating a single isolated metric as the root cause.
- Identify computations that can move to a **columnar projection or batch processing**, and operations that still require the full domain model.
- Write a Java 17 baseline and a projection variant for **the same logical input and the same output**, while separating projection build cost from the kernel.
- Plan an **incremental migration** with shadow comparison, rollback, schema versioning, and verifiable exit criteria.
- Avoid sweeping model refactors before knowing the benefits, data risks, and impacts on ECS/SIMD/concurrency.

## 2. Separating Three Questions Before Changing Design

Teams often say: "The `LearningEvent` class has many fields; switching everything to SoA will be faster." That statement skips three distinct questions:

1. **What is the correctness problem?** What identity, timestamp, course, duration, and metadata does each event carry? How must duplicate, invalid, or late-arriving events be handled?
2. **What does the workload actually do?** Does the system mainly sum by course, filter by time, render detail pages, update state, or query history? Which fields does each task use?
3. **Where does the cost lie?** DRAM access, object allocation, JSON parsing, map lookups, locks, GC, I/O, network, or building client responses?

A sound design migration must answer all three. Only when the operations, data, and bottlenecks are clear should we evaluate whether changing the data layout can yield a meaningful improvement **while preserving the business contract**.

### Example: Same Data, Multiple Requirements

Suppose a learning event contains:

```text
LearningEvent
├── eventId            : event ID
├── studentId          : learner ID
├── courseId           : course ID
├── occurredAt         : UTC instant
├── durationMs         : duration in milliseconds
└── attributes         : auxiliary attributes (clientType, source...)
```

**Reporting total duration by course** only needs `courseId` and `durationMs`. **Looking up a learner's history** needs `studentId`, `occurredAt`, `eventId`, and possibly `attributes`. **Auditing** needs the raw record, source sender, schema version, and update trail. No single layout is inherently optimal for every task.

## 3. Inventory Scope and Required Deliverables

An inventory pass should be scoped to **one clear business flow**, such as "from event ingestion to summary publication," rather than trying to catalog the entire company in one giant table.

Minimum deliverables:

| Deliverable | Required Content | Used to Decide |
| --- | --- | --- |
| **Entity/record catalog** | Type names, semantics, schemas, types, and fields | What can/cannot change |
| **Source-to-sink diagram** | API, broker, database, cache, files, dashboard | Which boundaries hold versions/ownership |
| **Operations matrix** | Callers, frequency, data read/written, cost | Which operations are priority candidates |
| **Hot/cold field matrix** | Which fields are accessed together | What projections or columns to build |
| **Ownership table** | Who creates, who mutates, who retains, who releases | Preventing aliasing and retention |
| **Correctness baseline** | Golden inputs/outputs, invariants, edge-case errors | Proving behavior remains valid after migration |
| **Performance baseline** | Throughput, p95/p99, CPU, allocation, memory, I/O | Whether there is a data-related bottleneck |
| **Hypotheses/risks log** | Which changes might help, falsification conditions | Avoiding rewrites before measuring |

Creating a **design inventory** is different from merely listing class names from an IDE. A `Batch` class might hold only a single `List<Event>`, but if `Batch` sits in an unbounded queue, **its lifetime and instance count** matter more than its field count.

## 4. Step 1 — Trace the Data Path Before Reading Hot Code

Consider the pipeline:

```mermaid
flowchart LR
    A["HTTP / message broker"] --> B["Decoder + schema validation"]
    B --> C["LearningEvent objects"]
    C --> D["Queue / batch buffer"]
    D --> E["Aggregator"]
    E --> F["Summary store / cache"]
    C --> G["Audit / raw event storage"]
    F --> H["Dashboard / API"]
```

For each arrow, ask:

- **Does the data change shape?** JSON → object, object → numeric arrays, row → summary.
- **Is a copy created?** Deep copy, shallow copy, shared-buffer view, or ownership transfer?
- **Where is the schema validated?** Are large integers, timestamps, `null`, IDs, and units normalized?
- **Is there a queue?** You need to know queued items/batches, retries, and backpressure.
- **Are there external writes?** What are the transaction, checkpoint, durability, and idempotency guarantees of the database/file/broker?
- **How long does the data live?** Must the raw record be retained after the summary is committed?

You do not need to open the entire repository to answer immediately. Inspect **the chosen task scope**, cross-reference current contract documentation with system observations, and expand only when real dependencies appear.

## 5. Step 2 — Inventory Record Shapes and Contracts

A sample table:

| Field | Logical Type | Current Representation | Invariants to Preserve | Expected Usage Frequency |
| --- | --- | --- | --- | --- |
| `eventId` | ID, not used in math | `String` | Non-empty, stable identifier | Audit, dedup |
| `studentId` | Learner ID | `String` | Do not strip leading zeros, privacy protection | Individual lookup |
| `courseId` | Grouping/join key | `String` | Canonical ID, same comparison domain | **Very high** during grouping |
| `occurredAt` | UTC instant | `Instant` | Do not confuse event time with receive time | Range/day filtering |
| `durationMs` | Non-negative integer | `long` | Millisecond unit, overflow policy | **Very high** during summing |
| `attributes` | Keyed metadata | `Map<String,String>` | May be missing; do not guess `clientType` | Audit, secondary analysis |

Entries like "Very high" in the table are **scenario hypotheses**, not production measurements. When investigating a real system, replace them with measured frequencies and execution paths.

### Record What Is Not Expressible in the Type

A declaration `long durationMs` does not tell you:

- Are negative values rejected or are they valid adjustments?
- When summing billions of events, is `long` summed with `Math.addExact`, `BigInteger`, or is wraparound accepted?
- Are timestamps grouped into days by **UTC** or by the learner's timezone?
- If an event with the same `eventId` is delivered twice, is it counted twice?
- Does `attributes` contain sensitive data that must be kept out of caches/profiles/logs?

**Hidden invariants in legacy code are part of the model to inventory.** If you migrate to primitive tables while dropping validation or deduplication, you have changed business behavior rather than just layout.

## 6. Step 3 — Inventory Relationships and Identity Keys

The data model may represent these relationships:

```text
Student 1 ── N LearningEvent N ── 1 Course
                       │
                       └── N metadata attributes
```

Relevant questions:

1. Can a `studentId` change or be reused?
2. If a `courseId` is deleted, do historical events still hold a valid reference?
3. Do you need to join with the `Course` table in every computation or only at display time?
4. Do you need a snapshot of the course title **at event time** or the current course title?
5. Is `attributes` a schema-bound map or free-form data? Are specific keys frequently filtered?
6. When normalized into multiple tables, do join keys share the same indexing and equality definition?

For example, "course title" changes often; if you inline the title into every event to avoid a join, you must consider **point-in-time historical data** and update policies. Denormalization is not purely a speed optimization: it changes synchronization responsibilities and data lifecycles.

### Distinguish Logical Keys from Physical Positions

In an array, `i = 15` is only **the current row position**, not a durable record ID. During sorting, compaction, swap-remove, or archetype transitions, positions can change. Keep an `eventId → row` mapping or a validated handle if other components need to locate a record. Never replace a contracted ID with a raw integer index simply because array indexing is faster.

## 7. Step 4 — Inventory Mutability and Aliasing

A pipeline may hold multiple references to the same data:

```text
Decoder → List<Event> → BatchQueue → Aggregator
                   └→ DebugRegistry
                   └→ Listener callback
```

If `Event` holds a `byte[]`, a mutable `Map`, or a `ByteBuffer` view, you must identify who is allowed to write at each stage:

| Structure | Where Created? | Write Owner | Who Still Holds References? | When Dropped/Closed |
| --- | --- | --- | --- | --- |
| Byte receive buffer | I/O decoder | Decoder | Parser, sometimes views | After parse/copy or handoff |
| Validated event | Decoder | Nobody, if immutable | Queue, aggregator, audit | After commit/retention policy |
| Batch buffer | Batch builder | Owning worker | Queue, consumer | After ACK and lease release |
| Partial summary map | Worker | Only that worker | Reducer after publication | After merge |
| Summary cache | Query service | Cache owner | Dashboard/API | TTL, max bytes, invalidation |
| ECS chunk | World/allocator | System with write access | Readers per phase/version | When no lease/snapshot remains |

A data-oriented design often permits **mutation within a single-owner zone** for performance, while requiring **immutable values or synchronized handoffs** at boundaries between phases.

Do not treat `record`, `final`, or `readonly` as proof of deep immutability if they contain mutable objects, arrays, or buffers. During the inventory, trace **actual reference paths** and check whether callers or consumers can mutate the data.

## 8. Step 5 — Inventory All Read and Write Operations

List **each operation by its output promise**, not merely by method name. One service might call `process()` for several distinct tasks.

| Operation | Input/Output | Access Pattern | Fields Needed | Write Impact |
| --- | --- | --- | --- | --- |
| Validate event | Raw event → valid/error event | Once per stream item | Most required fields | Creates normalized record |
| Total duration by course | N events → U groups | Scan + hash group | `courseId`, `durationMs` | Updates partial summary |
| Filter by date range | Events → subset | Scan or range index | `occurredAt` | No input writes |
| Look up event details | ID → event | Index lookup | `eventId`, metadata | No input writes |
| Audit and replay | Snapshot/log → records | Sequential, ordered read | ID, timestamp, full payload to reconstruct | Writes audit/projection |
| Persist summary to DB | U groups → stored rows | Batch upsert | Group key, count, sum, version | Transaction/idempotency |
| Render dashboard | Summary → response | Lookup + serialize | Subset of result columns | Does not mutate cache snapshot |
| Error/retry handling | Job → new job/rollback | Queue and metadata | Offset, ID, status | Updates job state |

**Do not forget writes and maintenance operations:** cache invalidation, schema migration, compaction, retention deletion, corrections from late events, reindexing, and rollback may be rare, yet they determine correctness.

### Three Questions for Every Operation

- What is the actual frequency in **calls/second** and **rows per call**?
- Does the operation **read sequentially**, access randomly, join by key, or traverse a reference graph?
- Which invariants must the result satisfy, and who can observe or write while the operation runs?

Without answers to these three questions, replacing `List<Event>` with `long[]` is merely changing storage syntax.

## 9. Step 6 — Measure Hotness by Frequency, Cost, and Impact

"Frequently executed" does not mean "highest CPU cost," and "highest CPU cost" does not mean "most important."

| Hypothetical Task | Frequency | Cost per Call | Impact |
| --- | --- | --- | --- |
| Sum duration in batch | Very high | Medium | May account for significant total CPU/GC |
| Look up one event by ID | High | Low with proper index | Critical for API latency |
| Generate monthly report | Low | Very high | May exceed memory/I/O budget |
| Audit failed events | Low | Moderate | Critical for correctness/security |
| Schema migration | Rare | Large | Risk of data loss and rollback |

A rough estimate:

```text
CPU_work_per_second ≈ calls_per_second × CPU_time_per_call
```

However, a call's **wall time** can include waiting on the database, queues, GC, or I/O. To find CPU hotspots, use CPU profiling/CPU time; to find latency causes, correlate tracing, queue time, and I/O. Do not multiply per-call p95 by frequency and call it CPU usage.

### Do Not Ignore Tail Latency and Batch Size

An operation running only a few times per minute while holding a lock for 2 seconds can ruin p99 across many requests. A rare batch job scanning billions of rows can be a higher-value candidate than a frequent loop taking only microseconds.

When prioritizing, weigh: **frequency × cost**, impact on SLOs, peak memory, correctness, operational cost, and **the ability to isolate a safe change**.

## 10. Step 7 — Build an Operation × Field Matrix

The following matrix is based on the example, where **●** means always/frequently needed and **○** means occasionally needed:

| Operation | `eventId` | `studentId` | `courseId` | `occurredAt` | `durationMs` | `attributes` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Input validation | ● | ● | ● | ● | ● | ○ |
| Total by course |  |  | ● |  | ● |  |
| Total by day/course |  |  | ● | ● | ● |  |
| Learner history lookup | ● | ● | ○ | ● | ○ | ○ |
| Detailed audit | ● | ● | ● | ● | ● | ● |
| Dashboard summary |  |  | ● | ○ | ● |  |

The matrix reveals **a small group of hot fields** serving frequently executed scans. A projection-based design could separate:

```text
Raw/Canonical Event Store (full contracted data)
             │
             ├── CourseDurationColumns(courseId, durationMs)
             │         └── GROUP BY courseId
             │
             └── StudentHistoryIndex(studentId, occurredAt, eventId...)
                       └── History queries
```

Benefit: each task touches only the data it needs. Risk: projections carry **build cost, storage footprint, revisions, invalidation, and reconciliation testing**. If a new projection is built on every computation and used for a single pass, total cost can be worse than scanning the existing objects.

**Do not create one projection per function** out of habit. Group tasks with similar access patterns and measure data reuse count before introducing extra copies.

## 11. Step 8 — Classify Access Patterns and Memory Costs

Typical access patterns:

| Pattern | Example | Candidate Structure | What Must Be Checked |
| --- | --- | --- | --- |
| Sequential single-column scan | Sum `durationMs` | `long[]`, `LongBuffer`, contiguous column | Numeric range, locality, conversion cost |
| Multi-column row scan | `x[i] += vx[i] * dt` | SoA or ECS archetype/chunk | All columns aligned per entity/row |
| Single-record lookup by ID | Event detail | Key → row map/index | Stable ID, cardinality |
| Time-range filter | Events by day/month | Range/time index or partition | Timezone, late events, pruning |
| Relational join | Event → Course/Student | Hash join/index or normalized records | Consistency and snapshots |
| Group by key | Total by course | Local hash aggregate, partial merge | Memory per group count, skew |
| Deep graph traversal | Objects with many references | Projection/flattened read fields | Nulls, aliasing, correctness |
| Frequent structural updates | Add/remove components | Sparse set or archetype depending on workload | Swap-remove, migration, handles |

Primitive arrays usually keep element payloads contiguous, aiding locality during scans. In Java, `Event[]` or `List<Event>` holds **references to separate objects**; it does not guarantee objects lie contiguously in memory like a C struct array. However, this **does not automatically prove** primitive arrays are faster: the loop may be dominated by hash lookups, branching, I/O, or distinct group count.

**Locality** is a hypothesis about memory access patterns. When changing data layout, verify correctness, bandwidth, cache misses, and materialization cost—do not judge by source code length alone.

## 12. Step 9 — Inventory Write Paths and Consistency

A failed migration path often starts by asking only "is the read query faster?" and forgetting how **source data is updated**.

Consider a per-course summary table computed from events:

```text
Validated event
  → apply dedup rules
  → add to course total
  → write to summary store
  → emit dashboard update signal
```

You must document:

- **Source of truth:** raw event log, transactional table, or attested snapshot?
- **Write ordering:** can late events or related events arrive out of order?
- **Replayability:** can retries double-count the summary?
- **Commit mechanism:** do the summary write and checkpoint share a transaction or idempotency token?
- **Projection freshness:** how much lag behind the source can the dashboard tolerate?
- **Desynchronization recovery:** which source snapshot/log do we rebuild from?
- **Write ownership:** a single accumulator owner, or multiple workers requiring locks/atomics/merges?

If you migrate from an object model to columnar tables without defining **how the projection is updated**, the system may look fast in a benchmark yet serve stale numbers once new events arrive.

## 13. Step 10 — Identify What Data Can Be Dropped vs. Must Be Kept

Reducing the number of fields processed on the hot path **does not mean deleting fields from the whole system**. Partition them into:

1. **Hot fields:** needed on every scan; can be materialized in compact columns.
2. **Cold fields:** used for auditing, debugging, and detail views; can stay in the source or another projection.
3. **Derived fields:** recomputable from the source, subject to recomputation cost and formula versioning.
4. **Migration-only fields:** needed temporarily for reconciliation, rollback, or reading legacy data.
5. **Sensitive data:** can be excluded from computation batches when not required.

For example, `courseId` can be dictionary-encoded from `String` to `int courseIndex` to reduce string comparisons in the hot loop. However, if batches use **different dictionaries**, index `7` does not automatically refer to the same course. You need a `dictionaryVersion`, mapping, and join/merge plan.

Storing **indices** instead of IDs can shrink memory in a projection, yet the system still needs logical IDs for linking, auditing, and rebuilding. **Representation changes must not lose identity.**

## 14. Java 17: Current Model and One Hot Operation

To illustrate the inventory technique, we use a Java 17 record model. It carries enough data for multiple tasks, while course-level aggregation reads only `courseId` and `durationMs`.

Goals of the example:

- Generate **a deterministic ordered dataset of events** reused across both variants.
- Validate IDs, timestamps, durations, and defensively copy attributes at the event construction boundary.
- Keep an equivalent `Map.merge` algorithm for per-course aggregation.
- Create a **columnar projection** holding only the two hot fields and recompute the result.
- Compare results by **logical value**; do not claim speedup numbers since no benchmark is executed here.
- Show that **auditing** still requires the full model, so the source cannot simply be discarded after creating a projection.

### Standalone Java 17 Program

Save as `ModelInventoryDemo.java`:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ModelInventoryDemo {
    // Current model: a record with multiple fields.
    record StudyEvent(
        String eventId,
        String studentId,
        String courseId,
        Instant occurredAt,
        long durationMs,
        Map<String, String> attributes
    ) {
        StudyEvent {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(studentId, "studentId");
            Objects.requireNonNull(courseId, "courseId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(attributes, "attributes");
            if (eventId.isBlank() || studentId.isBlank() ||
                courseId.isBlank() || durationMs < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
            // Copy Map structure; String keys/values are immutable.
            attributes = Map.copyOf(attributes);
        }
    }

    record Summary(long count, long totalDurationMs) {}

    // Private projection for the hot computation; arrays have a single owner.
    static final class CourseDurationColumns {
        private final String[] courseIds;
        private final long[] durationsMs;

        private CourseDurationColumns(
            String[] courseIds, long[] durationsMs
        ) {
            if (courseIds.length != durationsMs.length) {
                throw new IllegalArgumentException("Row count mismatch");
            }
            this.courseIds = courseIds;
            this.durationsMs = durationsMs;
        }
    }

    static Summary add(Summary a, Summary b) {
        return new Summary(
            Math.addExact(a.count(), b.count()),
            Math.addExact(a.totalDurationMs(), b.totalDurationMs())
        );
    }

    // Baseline: iterate objects, reading only courseId and durationMs.
    static Map<String, Summary> aggregateObjects(
        List<StudyEvent> events
    ) {
        Map<String, Summary> result = new HashMap<>();
        for (StudyEvent event : events) {
            result.merge(
                event.courseId(),
                new Summary(1L, event.durationMs()),
                ModelInventoryDemo::add
            );
        }
        return Map.copyOf(result);
    }

    // Representation conversion: do not measure this cost as the kernel.
    static CourseDurationColumns projectHotFields(
        List<StudyEvent> events
    ) {
        String[] courseIds = new String[events.size()];
        long[] durationsMs = new long[events.size()];
        for (int i = 0; i < events.size(); i++) {
            StudyEvent event = events.get(i);
            courseIds[i] = event.courseId();
            durationsMs[i] = event.durationMs();
        }
        return new CourseDurationColumns(courseIds, durationsMs);
    }

    // Logically identical aggregation, reading two columns instead of Event.
    static Map<String, Summary> aggregateColumns(
        CourseDurationColumns columns
    ) {
        Map<String, Summary> result = new HashMap<>();
        for (int i = 0; i < columns.durationsMs.length; i++) {
            result.merge(
                columns.courseIds[i],
                new Summary(1L, columns.durationsMs[i]),
                ModelInventoryDemo::add
            );
        }
        return Map.copyOf(result);
    }

    // "Cold" operation: still needs attributes from each record.
    static long countWebEvents(List<StudyEvent> events) {
        long count = 0L;
        for (StudyEvent event : events) {
            if ("web".equals(event.attributes().get("clientType"))) {
                count = Math.addExact(count, 1L);
            }
        }
        return count;
    }

    public static void main(String[] args) {
        List<StudyEvent> builder = new ArrayList<>();
        Instant start = Instant.parse("2025-06-15T10:20:30Z");
        for (int i = 0; i < 12_000; i++) {
            builder.add(new StudyEvent(
                "EV-" + i,
                "ST-" + (i % 321),
                "CO-" + (i % 47),
                start.plusSeconds(i % 3600),
                (i * 17L) % 5000L,
                Map.of("clientType", i % 3 == 0 ? "web" : "mobile")
            ));
        }
        List<StudyEvent> events = List.copyOf(builder);

        Map<String, Summary> baseline = aggregateObjects(events);
        CourseDurationColumns columns = projectHotFields(events);
        Map<String, Summary> projected = aggregateColumns(columns);

        if (!baseline.equals(projected)) {
            throw new AssertionError("Projection produced wrong GROUP BY / SUM");
        }
        if (baseline.values().stream()
                .mapToLong(Summary::count).sum() != events.size()) {
            throw new AssertionError("Missing or double-counted rows");
        }
        long webCount = countWebEvents(events);
        System.out.printf(
            "events=%d groups=%d webEvents=%d equivalent=%b%n",
            events.size(), baseline.size(), webCount,
            baseline.equals(projected)
        );
    }
}
```

You can run it yourself on JDK 17:

```text
javac ModelInventoryDemo.java
java ModelInventoryDemo
```

This is a **practice code example**, not an experiment executed during lesson authoring. Equality of the two maps verifies certain invariants on the **illustrative dataset**; property tests and edge cases are still required before adopting a change in production.

## 15. Reading the Example: What Changed and What Did Not?

The baseline path has the shape:

```text
List<StudyEvent>
  → event reference
  → courseId + durationMs
  → Map<courseId, Summary>
```

The projection path:

```text
List<StudyEvent>
  → selective copy of two fields into columns
  → courseIds[i] + durationsMs[i]
  → Map<courseId, Summary>
```

**What stayed the same:** one full scan over all events during aggregation, the same acceptance criteria for every row, the same `courseId` key, the same overflow-checked addition, and the same `Map<String,Summary>` output.

**What changed:** adding the **`projectHotFields`** phase, adding two arrays, and having the kernel read two columns instead of dereferencing objects. Therefore, this is a **representation-migration candidate**, not proof that a small loop change alone yields a specific speedup.

**Points to note:**

1. `String[] courseIds` still holds references to Strings; the example **does not convert all data into contiguous integers**. To optimize further, you could test an `int[] courseCode` dictionary, which is a separate experiment.
2. `long[] durationsMs` holds contiguous primitive data; pure single-column math can exploit locality. However, `Map.merge` and allocating a `Summary` per step may still dominate cost.
3. The arrays inside `CourseDurationColumns` are **mutable**. The example keeps them private to a single owner and does not expose raw arrays via the API. If multiple consumers are allowed to hold snapshots, you need defensive copies or an explicit handoff/lease contract.
4. `Map.copyOf` on `attributes` preserves immutable String values in the example; do not infer that `Map.copyOf` deep-copies arbitrary objects.
5. `countWebEvents` still reads metadata; if you migrate entirely to the two columns, this audit capability loses its data. **A projection supplements workloads** and does not necessarily replace the source of truth.

### Equal Output Does Not Prove Equal Cost

If `projectHotFields` incurs substantial cost per batch while `aggregateColumns` uses it only once, total time may **increase**. If a projection is built once and scanned across dozens of systems/queries, preparation cost can be amortized. Measure all three phases: **conversion**, **kernel**, and **end-to-end**.

## 16. Write Invariant Tests Before Comparing Timings

In the example, `baseline.equals(projected)` is a useful check because `Summary` is a record of primitive values and `Map.equals` compares key/value pairs independent of map iteration order. Still, additional cases are needed:

| Case | Expectation |
| --- | --- |
| 0 events | Both results are empty |
| 1 event with duration 0 | Count 1, total 0 |
| Multiple events with same key | Exact count and sum |
| Multiple interleaved keys | No key mixing |
| Reordered input data | Resulting maps have equal values |
| `durationMs = Long.MAX_VALUE` plus 1 | Both paths report overflow per contract |
| `courseId` differing in letter case | Not implicitly merged if schema is case-sensitive |
| Events with duplicate IDs | Dedup contract decides accept/reject before aggregation |
| Timestamps near UTC midnight | If grouped by day, both apply the same day rule |
| `attributes` mutated after creating Event | Published data copy remains unchanged |
| Very large row count | Row count preserved between projection and output |
| Projection reused after source revision changed | Stale results are not mistaken for fresh data |

### An Important Property

```text
For all valid input datasets D:
  aggregateObjects(D)
    ==
  aggregateColumns(projectHotFields(D))
```

Every dataset must be **validated against the same schema** before entering either path. If dedup/filter/timezone logic exists, both approaches must apply it identically or receive data normalized **by the same preprocessing step**. Never let one side run full validation while the other skips it for optimization.

### Two Different Kinds of Tests

- **Golden/contract tests:** verify numbers match business rules, rather than both algorithms returning the same wrong answer.
- **Differential tests:** given the same valid input, compare baseline and candidate across varied datasets, sizes, and orderings.

With differential tests alone, both implementations could share the same rounding or double-counting bug. Keep a simple independent oracle for small datasets, test duplicate/invalid sources, and only then compare the fast path.

## 17. Step 11 — Measure the Baseline Before Guessing Bottlenecks

Every migration evaluation needs **pre-change measurements**, especially for frequently executed tasks:

| Metric | What It Measures | Why It Matters |
| --- | --- | --- |
| `calls/s`, `rows/s` | Completed invocations and records | Shows frequency and scale |
| Mean/p95/p99 latency | Response/commit duration | Whether slow/waiting steps affect SLOs |
| CPU time / samples | Heavily executed code paths | Suggests hotspots to inspect |
| Allocation bytes/op | Objects/buffers created per operation | GC pressure and memory bandwidth |
| Live heap / peak RSS | Active and peak memory usage | Budgets and retention risk |
| GC pause/time | GC impact in the same window | Separates allocation from other issues |
| I/O and network | Bytes read/written, round trips, wait time | Sometimes dominates the kernel |
| Cardinality and skew | Distinct key count / hot keys | Drives map/group cost |
| Queue depth / in-flight | Backpressure, concurrency | Queued data can pin RAM |
| Errors and correctness | Rejected/duplicate/late events | Optimizations must not skip required work |

**Java Flight Recorder (JFR)**, JDK Mission Control, tracing, application metrics, and benchmarks play different roles:

- JFR **allocation samples** help locate object allocation sites, without directly proving leaks.
- JFR **execution samples** suggest CPU hotspots, not exact percentages of request wall time.
- GC events and heap trends reveal pauses/live set within the corresponding window.
- Distributed tracing and I/O metrics identify time spent waiting on queues, databases, and networks.
- **JMH** is better suited than a standalone `System.nanoTime()` loop for repeatable Java kernel measurements under controlled conditions.

Do not turn on all heavy profilers simultaneously: pick the tool that answers your hypothesis and record the configuration to understand overhead/sampling. Production recordings/heap dumps may contain sensitive data, so follow operational policies.

## 18. Step 12 — Classify the Problem: CPU, Memory, or I/O?

Before modifying layout, run a diagnostic check:

```mermaid
flowchart TD
    A["Measured symptom observed"] --> B{"Where is time spent?"}
    B -->|"CPU + memory access"| C["Inspect access pattern, layout, branching, SIMD"]
    B -->|"Allocation/GC"| D["Inspect intermediate objects, scope, retention, pooling"]
    B -->|"I/O/network"| E["Inspect indexes, partitions, batching, request count"]
    B -->|"Lock/queue"| F["Inspect ownership, backpressure, contention"]
    C --> G["Choose single-factor experiment"]
    D --> G
    E --> G
    F --> G
    G --> H["Correctness tests + controlled benchmark"]
```

If `SELECT ... WHERE course_id = ?` performs a full table scan due to a missing index, converting `Event` to SoA in the service layer will **not** reduce database I/O. If an `ArrayList<Event>` in RAM is scanned thousands of times, a columnar projection may be worth testing.

**The choice of optimization depends on where the work actually happens**, not on which technology name is trendy.

## 19. Conversion Cost and Break-Even Point

Suppose the source is already in form A (`List<StudyEvent>`) and the same data is used `K` times. Let:

- `C_A`: time for one computation pass on A.
- `C_B`: time for one computation pass on projection B.
- `P`: cost of building projection B from A.
- `K`: number of passes using the projection before the data's lifetime ends.

Ignoring other costs:

```text
T_A(K) = K × C_A
T_B(K) = P + K × C_B
```

B wins on time if:

```text
P + K × C_B < K × C_A
K > P / (C_A - C_B), where C_B < C_A
```

**Numerical example only to illustrate the math, not a benchmark result:** if building the projection costs `P = 20 ms`, each pass on A takes `5 ms`, and each pass on B takes `2 ms`, then the number of passes needed for B to **actually be faster** is `K > 20 / (5 - 2) ≈ 6.67`, i.e., at least 7 passes in this simple model.

In practice, `P`, `C_A`, and `C_B` also depend on dataset size, JIT, GC, caches, background load, and retained memory. If B pushes peak RSS over budget, a paper time saving is not enough to choose it. Measure **conversion, kernel, end-to-end, peak memory, and data lifetime**.

## 20. Step 13 — Choose the Smallest Verifiable Change

After inventorying, there are multiple levels of migration:

| Level | Action | Usually Useful When | Risk/Cost |
| --- | --- | --- | --- |
| **0. Do not migrate** | Keep model, add metrics/tests | No significant bottleneck exists | Lowest risk |
| **1. Extract computation** | Turn into pure function without hidden state | Hard to test or side effects mixed into loop | Changes call contract |
| **2. Eliminate redundant materialization** | Stream/iterator or compact result | Intermediate objects used only once | Lifetime management, lazy errors |
| **3. Hot-field projection** | `courseId[]`, `durationMs[]` | Many scans using few fields | Copy cost, versioning, memory |
| **4. Dictionary/typed columns** | Encoded `int[]` keys, numeric `long[]` | String/hash operations are major cost | Dictionary mapping, null mask |
| **5. ECS/chunk layout** | Group by component, batch systems | Many entities sharing update patterns | Structural changes, scheduling |
| **6. Change distribution** | Partition/partial aggregation, parallelism | Shuffle/skew/queue bottleneck | Idempotency, data races, recovery |
| **7. SIMD/vectorization** | Vector kernel if contract permits | Homogeneous numeric math hot enough | Tail/mask, overflow, portability |

Not every project needs to reach level 7. Separating a side effect, adding an index, or switching from an unbounded cache to a budgeted cache sometimes delivers larger gains than rewriting the entire object graph.

**Prefer changes with low reversal cost**, clear evidence, and direct comparability against the baseline.

## 21. Phased Migration: Two Paths in Parallel, One Source of Truth

A safe rollout roadmap for a projection:

```text
Phase 0: Lock down contract and baseline
Phase 1: Build projection from active data
Phase 2: Shadow computation — run new path, compare with old path
Phase 3: Enable reads from projection in narrow scope / feature flag
Phase 4: Monitor performance, correctness, and rollback triggers
Phase 5: Expand rollout or revert to old path
Phase 6: Remove old path only when no dependencies remain
```

Diagram:

```mermaid
flowchart LR
    A["Validated source snapshot"] --> B["Baseline result"]
    A --> C["Build projection"]
    C --> D["Candidate result"]
    B --> E["Differential comparator"]
    D --> E
    E --> F{"Same contract and beneficial?"}
    F -->|"Not yet"| G["Keep baseline / investigate"]
    F -->|"Yes"| H["Controlled rollout"]
```

**Shadow mode** must be designed to **avoid double side effects**. If both branches add to the summary table or send payment notifications, the system will cause business duplicates. During shadow execution, the candidate branch computes in memory only or writes to a **separate comparison store**; only one branch is permitted to commit official results.

If the source mutates while both branches run, both must use **the same snapshot/revision**. If the baseline reads before a new event arrives and the candidate reads after it, a mismatch is not an algorithm bug.

## 22. Snapshots, Late Data, and Schemas During Migration

In real systems, layout changes happen alongside live moving data. Define:

| Concern | How to Inventory | Safe Migration Condition |
| --- | --- | --- |
| **Schema version** | Which `LearningEvent` versions are stored? | Every version has a valid decoder/upcaster |
| **Dataset revision** | Which snapshot is being processed? | Baseline/candidate use the same revision |
| **Event offset** | Up to which message has processing reached? | Checkpoints and retry rules exist |
| **Rule version** | Which formula governs aggregation, dedup, timezone? | Both branches use the same rule version |
| **Late events** | Events arriving after report publication? | Correction/rebuild policy exists |
| **Ownership** | Who holds raw buffers/chunks? | No reuse while consumers hold references |
| **Rollback** | Can old code still read new data? | Maintain compatible schemas or fallback path |

Do not confuse **schemaVersion** with **app release** or **snapshot revision**: an application may read several legacy schemas within one release, and a dataset may change daily without changing its schema. When building a projection, store enough metadata to reconstruct it from the source: `schemaId`, `sourceRevision`, `projectionVersion`, and `ruleVersion` where applicable.

When migrating billions of records, use a batched pipeline with checkpoints and reconciliation; do not assume a single `Map`/array can hold all data in RAM. If the number of aggregation keys is large, use external sorting, spilling, or partitioning; **a small batch size does not bound the memory of the grouping table**.

## 23. Parallelization: Inventory Read/Write Rights Before Splitting Workers

If multiple workers process different batches, answer:

1. Do workers **only read** shared columns or also write into shared buffers?
2. Does each worker have its **own partial accumulator** or share one `Map`?
3. Where are identical group keys merged, and with which associative operation?
4. Can two workers update the same entity/component?
5. Where is the **barrier/commit** allowing readers to see the new snapshot?
6. If a task is canceled, when are buffers/leases returned to the pool?
7. Can retries double-count partials or overwrite newer results?

A clear ownership pattern:

```text
Worker A: read batch A → partial summary A (written only by A)
Worker B: read batch B → partial summary B (written only by B)
                    ↓
Reducer : merge partials by key, verify idempotency
                    ↓
Publish : new result snapshot, immutable for readers
```

This is generally safer than having multiple workers mutate an ordinary `HashMap` without synchronization. For integers, `Math.addExact` checks overflow; for floats, merge order can change rounding error, so precision policies must be defined before parallelizing.

**Do not call a speedup gained by adding workers proof of a better layout:** concurrency, scheduling, memory bandwidth, and possibly the distribution algorithm all changed at the same time.

## 24. ECS, SoA, and SIMD: Candidates Driven by the Operations Matrix

If the inventory reveals systems commonly running in the form:

```text
for each entity having Position and Velocity:
    position[i] += velocity[i] * dt
```

then separating columns `posX[]`, `posY[]`, `velX[]`, `velY[]` for the same entity set can reduce pointer chasing and favor sequential scans. This is where an **archetype/chunk** or SoA layout can serve multiple systems. Still, inventory further:

- Which systems **read** and which **write** each component?
- Are there structural changes adding/removing components every frame?
- Which entities are typically processed **together**, and what is the query match ratio?
- Is index `i` still valid after swap-remove or chunk migration?
- Must an old version be retained for rendering, replay, or rollback?
- Do too many in-flight batches per frame inflate peak memory?

**ECS is not a mandatory destination** for every data-oriented application. For SQL aggregations or JSON-processing servers, a simple array projection may suffice. Archetype storage fits when combining multiple component sets across systems with clear patterns; structural-change cost, queries, and consistency must also be measured.

**SIMD** requires a kernel with uniform arithmetic operations, sufficient data volume, accurate masking/tail handling, and suitable numeric types. Casting large 64-bit integers to `float[]` purely to vectorize can break correctness; check precision and overflow. Software that runs fast while returning wrong answers is not a successful optimization.

## 25. Decision Record: Prioritizing by Evidence and Risk

After inventorying, write a short **decision record** for each proposed change:

| Item | Questions to Answer |
| --- | --- |
| **Target operation** | Which operation, how often called, at what sizes/distributions? |
| **Data contract** | Keys, units, nulls, precision, ordering, and edge-case errors? |
| **Current state** | Existing layout/ownership/relations and execution path? |
| **Observed bottleneck** | CPU, allocation, GC, I/O, locks, memory, tail latency? |
| **Hypothesis** | Which single factor changes and what outcome is predicted? |
| **Smallest candidate** | Projection, index, batch, cache, or ECS, and why? |
| **Correctness oracle** | Golden tests, differential tests, replay, invariants? |
| **Measurement plan** | N, seed, concurrency, JDK, kernel/end-to-end scope? |
| **Data risks** | Versioning, consistency, ownership, rollback, retention? |
| **Decision criteria** | SLOs, peak memory, CPU, operational cost, complexity? |

Example of a **valid conclusion prior to measurement**:

> "The operations matrix suggests 80% of scans use only `courseId` and `durationMs` (to be verified with telemetry). Propose testing a two-column projection, keeping the baseline as an oracle and separately measuring projection build, kernel, and end-to-end costs. Do not conclude the projection is faster before benchmarking."

The 80% figure here is an **illustrative proposal hypothesis**, not an actual statistic from any real system.

## 26. Test Suite and Migration Acceptance Criteria

A candidate should be adopted only when it meets **both correctness and non-functional requirements** as defined:

| Category | Tests | Expectation |
| --- | --- | --- |
| Schema/units | ms vs s; UTC timestamps; IDs with leading zeros | Data meaning unchanged |
| Types/domains | 0, large numbers, overflow, `null`, type errors | Identical error policy |
| Group/key | Many keys, interleaved keys, Unicode IDs per schema | No key mixing, exact totals |
| Input order | Shuffled identical events | Equivalent grouped results |
| Duplicate/retry | Same `eventId` multiple times | Dedup per contract, no double count |
| Concurrency | Multiple workers, cancel, retry | No data races or stale buffer retention |
| Snapshot | Source revision changes mid-run | Version/watermark enforced, no mixed revisions |
| Ownership | Caller/consumer mutates buffer or view | Published snapshot unaffected |
| ECS indexing | Swap-remove/chunk move/handle reuse | Never reads the wrong entity |
| Batch boundaries | N=0, 1, B-1, B, B+1 | No dropped or double-counted items |
| End-to-end | From input to commit/response | Same figures, durability, and latency |
| Operations | Feature-flag toggle, rollback | Revert to baseline without data loss |

**Acceptance criteria are not just "Candidate is 20% faster in a microbenchmark."** They can include:

- Identical outputs on golden tests and shadow data (within approved tolerances).
- Stay within peak memory/GC budgets and do not push p99 over SLO.
- Observability and alerts exist for stale projections or invalid records.
- Cutover and toggle follow plan while preserving ability to read legacy data.
- Total operational cost and implementation complexity are acceptable.

If the candidate fails these criteria, **keeping the baseline** is a sound engineering decision.

## 27. Common Pitfalls

1. **Rewriting the entire model before knowing the workload:** unused fields get optimized while the hot path does not improve.
2. **Listing only classes/fields while ignoring reads/writes and lifetimes:** the catalog cannot tell where the cost is.
3. **Calling an operation "hot" just because the code looks complex:** frequency, CPU, latency, and measured data are required.
4. **Equating wall time with CPU time:** waiting on I/O or locks is not fixed by changing array layout.
5. **Comparing two algorithms on different datasets:** conclusions cannot be attributed cleanly.
6. **Treating the current object model as an absolute business contract:** some fields are technical legacy; separate logical meaning from implementation details.
7. **Changing units/numeric types when creating columns without validating:** precision loss or overflow can occur.
8. **Using physical indices in place of logical IDs:** sorting, compaction, or ECS swap-remove can move positions.
9. **Testing results only on one small dataset:** edge cases, nulls, duplicates, and concurrency remain uncovered.
10. **Assuming projections are free:** build, copy, memory, rebuild, and invalidation costs can outweigh kernel gains.
11. **Deleting cold fields from the source because the hot path skips them:** auditing, replay, and detail views lose information.
12. **Letting both shadow paths write real outputs:** causes double counting and unwanted side effects.
13. **Comparing results read from two different revisions:** discrepancies do not prove a bug.
14. **Changing schemas without keeping compatible readers:** rollback/replay of historical data can fail.
15. **Creating unbounded caches/projections with no lifetime:** memory retention grows with every job.
16. **Assigning a hot key to one reducer and assuming even distribution:** skew still bottlenecks one shard.
17. **Reading `Event[]` in Java as an inline struct array:** reference arrays do not guarantee contiguous objects.
18. **Assuming SoA is always faster for every task:** full-object reads, joins, and updates have different patterns.
19. **Measuring the new kernel while forgetting materialization cost on the real path:** end-to-end gain can be zero.
20. **Using SIMD or parallelism before clarifying ownership:** results can be corrupted by aliasing/data races.
21. **Attributing every difference to cache locality:** JIT, GC, CPU throttling, hashing, or different work amounts may be responsible.
22. **Increasing worker count at the same time as changing layout and calling it a layout comparison:** multiple independent variables changed.
23. **Having no rollback criteria:** defects are discovered only after new data has replaced old data.
24. **Forgetting rare but critical operations:** auditing, retention, migration, and correctness still require the full model.
25. **Choosing a prettier design over one suited to the workload:** the point of migration is measurable outcomes and clear contracts.

## 28. Practice Exercises

An education platform receives **80 million learning events/day**. The system currently uses `LearningEvent` objects with over 30 fields and several metadata `Map`s. Data arrives via an API, is written to a log, processed in batches, and served in reports. The team wants to move to columnar data and is considering ECS to cut allocations. Operations include:

- Total duration by `(courseId, dayUTC)`.
- Looking up a single learner's history.
- Building dashboards and auditing failed events.
- Updating results when late events arrive.
- Replaying logs to reconstruct summaries.

Complete the following:

1. **Bound the inventory scope** from data ingestion to summary commit. List at least six components/data paths and their write mechanisms.
2. Build a **schema inventory** for `eventId`, `studentId`, `courseId`, `occurredAt`, `durationMs`, and `attributes`; record domain, unit, nullability, uniqueness, schema version, and ownership state.
3. Diagram the Student–Event–Course relationships and indicate which fields belong in an index lookup versus preserved in historical records.
4. Create a **reference ownership table** for input buffers, Events, batches, partial maps, summary caches, and output snapshots. Specify release points.
5. Build an **operation × field matrix** for the five operations. Identify a hot column set scanned across multiple operations; identify cold fields that must not be deleted from the source.
6. Formulate hypotheses for CPU, allocation, GC, I/O, and queues. Pick metrics from application telemetry, tracing, JFR/JMC, and JMH to verify each hypothesis.
7. For an 80-million-row/day table, explain why `GROUP BY` may require memory proportional to **the number of distinct groups**, not just batch row count. Propose suitable partial aggregation or spilling.
8. Write a baseline computing `sum(durationMs)` by course and a projection containing the hot columns. Show that both use the same logical input, types/units, and overflow rules.
9. Design measurements for **projection build**, **kernel**, and **end-to-end**. Estimate the reuse count condition at which the projection can break even.
10. If adding an `int[] courseIndex` dictionary, propose mechanisms for version mapping, null masks, and ID checks after merging batches.
11. Design shadow mode on a fixed `sourceRevision`; ensure only one branch is allowed to write real summaries and that late/retry data does not skew comparisons.
12. Draft an `expand → compare → cutover → rollback` strategy while both v1 and v2 schemas exist and one consumer runs only monthly.
13. For an ECS system processing `Position`/`Velocity`, build a read/write ownership matrix and invariants for row indices/handle generations when entities are moved.
14. State the conditions for an SoA kernel to be attractive for SIMD, mask/tail tests, and risks of converting large integers to floats.
15. Write a **decision record** covering goal, baseline, smallest change, test oracle, metrics, acceptance thresholds, and rollback plan. If measurements do not exist yet, state **no evidence yet** rather than inventing gains.

### Reusable Short Inventory Sheet

```text
Program/operation: _____________________________________
Source of truth & schema version: ______________________
Input/Output & arithmetic units: _______________________
Hot fields per operation: ______________________________
Cold fields that must be kept: _________________________
Relations, IDs, indexes, dictionaries: _________________
Write owner / read consumers / release timing: _________
Frequency, N/batch, key count U, concurrency: __________
Measured hotspot: CPU / alloc / GC / I/O / lock / queue
Baseline correctness: PASS / FAIL / not checked
Baseline performance: [not measured]
Smallest candidate & hypothesis: _______________________
Conversion cost / reuse count: _________________________
Output comparison on same revision: PASS / FAIL / not checked
Cutover / rollback conditions: _________________________
```

**Self-check:** if a query uses only two fields of a 30-field object, that gives you **a projection hypothesis**, not proof that the other 28 fields should be deleted. If the projection is used only once, you must include its build cost. If a report is slow due to database I/O, check indexes/partitions before blaming object layout. And if a candidate is fast while altering timestamps, IDs, uniqueness, buffer ownership, or retry behavior, it is **not** an equivalent migration.

**Key takeaway:** the first step of **design migration** is an evidence-based inventory of **the existing model, invariants, relationships, ownership, and frequently executed operations**. Build an operation–field matrix to see which data belongs together; measure frequency, CPU, I/O, allocations, memory, and latency before choosing a path. You can preserve the full source of truth while creating small projections for hot paths, or adopt batch/SoA/ECS/SIMD when the access pattern genuinely fits. **Preserving the data contract, comparing against the baseline, measuring both conversion and end-to-end cost, and rolling out incrementally with rollback** is how you transition to data-oriented programming under control.
