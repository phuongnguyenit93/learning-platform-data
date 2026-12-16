# Completing the Capstone Problem with a Correctness Report and Tradeoff Analysis

## Objectives of the Capstone Hands-On Lab

This is the **capstone hands-on lab** of the **Hands-On Labs** chapter in the **DATA_ORIENTED_PROGRAMMING** module. You will take an end-to-end data pipeline from an **input contract** to **two physical representations**, build a **differential verification suite**, measure **actual costs**, and submit a **correctness report and tradeoff analysis**.

By the end of the lab, learners will be able to:

1. Translate a business specification into **data types, invariants, error rules, formulas, and golden fixtures**.
2. Build an easy-to-verify row-oriented **reference implementation** (*Array of Structures*, AoS) and a **columnar** representation (*Structure of Arrays*, SoA) preserving identical observable results.
3. Separate **processing** from **representation**, restrict mutable state, and establish a **single version publication point** per batch.
4. Guarantee **all-or-nothing batches** across invalid inputs, missing IDs, duplicate IDs, and optimistic version conflicts.
5. Test from hand-calculated fixtures through **differential testing, property/metamorphic tests, boundary cases, and snapshot lifetimes**.
6. Measure **compute scans, batch updates, lookups, snapshot materialization, build/conversion, CPU/allocation/GC, and end-to-end latency** independently where the environment allows.
7. Explain why **SoA, data locality, chunking, ECS, batching, SIMD, or concurrency** can help yet **do not automatically run faster** on every workload.
8. Write reports anchored in **evidence, metrics, units, limitations, regressions, and design choices**, without fabricating benchmark figures.
9. Chart a path from an in-memory demo to production with **I/O boundaries, idempotency, schema/versioning, observability, rollback, and ownership**.
10. Distinguish **executed and verified** results from **theoretically expected outcomes**.

This guide is a **self-directed implementation and reporting lab**. The Java 17 code below forms a complete single-file reference skeleton; commands and printed output represent **instructions and expectations**, not proof that they were compiled/executed while authoring this document.

---

## 1. Context: Cold-Storage Sensor Monitoring System

An operations center monitors thousands of cold-storage temperature sensors. Each sensor carries:

- A **stable ID**.
- Latest temperature.
- Dedicated alert threshold.
- A flag controlling inclusion in reporting.

Periodically, the service receives a batch of **readings** updating temperatures. Users issue two query kinds:

1. **Aggregate scan:** count of monitored sensors, sum of temperatures, and count exceeding thresholds.
2. **Sparse lookup by ID:** temperature and threshold for a specific sensor.

Initially, the team used `List<Sensor>` and scanned records. An optimization proposal wants to move the hot path to `int[]`, `boolean[]`, and `Map<ID,slot>`.

However, the proposal is acceptable only if it proves:

- Identical IDs, temperatures, and promised output ordering.
- Zero lost readings or misassigned temperatures when reordering data.
- Identical threshold comparison rule.
- Failed batches **never partially commit**.
- Old snapshots remain unmutated across commits.
- Optimistic versions never get overwritten by concurrent writers.
- Performance benchmarks account for build/copy/conversion costs per target workload.

This problem exemplifies **data-oriented thinking**: data contracts precede object layouts, cache locality, ECS, or SIMD.

## 2. Data Contract: Written Before Any Loop

We use units of **0.1 °C** (*deci-degree Celsius*, abbreviated `deciC`), stored as `int`. For instance, `253 deciC = 25.3 °C`.

### 2.1. `Sensor` Type

| Field | Type | Invariant |
|---|---|---|
| `id` | `int` | Positive, unique within a Store |
| `tempDeciC` | `int` | Between −400 and 1250 (−40.0 °C to 125.0 °C) |
| `limitDeciC` | `int` | Same temperature domain; alert threshold |
| `enabled` | `boolean` | Whether included in statistics/alerts |

These limits are **lab specifications**, not universal physical limits for all sensors.

### 2.2. `Reading` Type

| Field | Type | Invariant |
|---|---|---|
| `id` | `int` | Positive, must exist in the Store |
| `newTempDeciC` | `int` | Within valid temperature bounds |

A batch must not contain **the same ID multiple times**. That rule keeps semantics unambiguous rather than being dictated by the SoA algorithm. Real pipelines accepting multiple readings per ID must specify timestamps/last-write-wins or sequence policies explicitly.

### 2.3. `enabled` Rule

`enabled=false` means only **excluded from metrics and alerts**. By the lab contract, a reading can still update the stored temperature of a disabled sensor; if re-enabled in a future system version, having its latest reading remains useful.

Note that this demo provides **no commands to alter `enabled`, `limit`, or create/delete Sensors**; those stay fixed post-construction. An extension section covers adding structural commands.

### 2.4. Alert Rule

A sensor is in alert state when:

\[
enabled(s) \land tempDeciC(s) > limitDeciC(s).
\]

Strict `>` matters. When temperature **equals** the limit, **no alert triggers** here. Changing it to `>=` is a **business contract change**, not an internal optimization.

### 2.5. Metrics

We compute:

\[
totalSensors=|S|.
\]

\[
enabledSensors=\sum_{s\in S}[s.enabled].
\]

\[
alertSensors=\sum_{s\in S}[s.enabled\land s.temp>s.limit].
\]

\[
sumEnabledTempDeciC=
\sum_{\substack{s\in S\\s.enabled}}s.tempDeciC.
\]

Bracket `[predicate]` evaluates to 1 if true, else 0.

**Use `long` for counters/temperature sums** and `Math.addExact` in the demo. With `N` bounded by Java array limits and temperatures in −400..1250, real sums sit far below `long` bounds, yet checked arithmetic states clearly that silent overflow is forbidden.

### 2.6. Ordering and Identity

- `snapshot().sensors()` preserves **initial input order**.
- `get(id)` looks up by **ID**, never arbitrary slot numbers.
- Both RowStore and ColumnStore must keep snapshot ordering in this lab.
- Internal slots/indices may optimize freely, **without changing promised API ordering**.

### 2.7. Versioning and Commit Contract

```text
applyBatch(expectedVersion, readings)

PRE:
  expectedVersion >= 0
  readings non-null, no null element
  each Reading valid; each id exists
  no duplicate id in one batch
  expectedVersion == currentVersion

POST on success:
  all readings applied atomically in batch order
  no unrelated Sensor changed
  version += 1 for a nonempty successful batch
  old snapshots still immutable

POST on empty successful batch:
  version unchanged, state unchanged

POST on error:
  no partial commit; version/state unchanged
```

If two writers pass the same expected version, **at most one** commits a nonempty batch against the same Store instance. The losing writer sees a conflict and must re-read state or follow retry policy without blindly overwriting.

### 2.8. Validity Scope

This lab manages **a single in-memory Store in one JVM**. It does not guarantee:

- Database ACID transactions.
- Crash or restart durability.
- Exactly-once broker message delivery.
- Multi-instance distributed consistency.
- Authentication, authorization, or tenant isolation.
- Network retries or external stream ordering.

This boundary matters for your **correctness report**: claim only what the design and tests actually protect.

## 3. Golden Dataset: Independent Hand-Calculated Expectations

Initialize four sensors with **deliberately non-ascending IDs**:

| Input pos | ID | Temp (deciC) | Limit (deciC) | Enabled | Alert? |
|---:|---:|---:|---:|---|---|
| 0 | 41 | 250 | 300 | true | No |
| 1 | 7 | 420 | 400 | true | Yes |
| 2 | 99 | −50 | 150 | false | No |
| 3 | 12 | 180 | 200 | true | No |

Initial metrics:

\[
total=4,\quad enabled=3,\quad alerts=1.
\]

\[
sumEnabledTemp=250+420+180=850\ \mathrm{deciC}.
\]

**Batch A** at version 0:

```text
Reading(id=41, newTempDeciC=310)
Reading(id=12, newTempDeciC=201)
Reading(id=99, newTempDeciC=900)
```

After batch:

| ID | New Temp | Alert? |
|---:|---:|---|
| 41 | 310 | Yes (310 > 300) |
| 7 | 420 | Yes (420 > 400) |
| 99 | 900 | No — disabled |
| 12 | 201 | Yes (201 > 200) |

Expected metrics:

\[
total=4,\quad enabled=3,\quad alerts=3.
\]

\[
sumEnabledTemp=310+420+201=931\ \mathrm{deciC}.
\]

Snapshot after Batch A has **version 1**. A snapshot taken at version 0 must still hold 250, 420, −50, 180.

### 3.1. Failing Batch for Rollback Verification

**Batch B** begins with a valid reading and ends with a non-existent ID:

```text
Reading(id=41, newTempDeciC=350)
Reading(id=999, newTempDeciC=100)
```

When applied at `expectedVersion=1`:

- Must throw for missing ID 999.
- **ID 41 must still equal 310**, not 350.
- Version stays 1.
- Metrics stay (4,3,3,931).
- Zero emitted events, callbacks, or I/O in the demo.

A test asserting only the exception type **without checking post-failure state** fails to prove atomicity.

### 3.2. Other Boundary Cases

| Case | Expected |
|---|---|
| Sensor.temp equals limit | No alert |
| Disabled sensor despite high temp | Excluded from enabled/alert/sum |
| Duplicate Reading ID in batch | Reject whole batch |
| Missing Reading ID | Reject whole batch |
| Reading temp out of bounds | Reject on Reading construction |
| Empty batch, right version | No-op, version unchanged |
| Empty batch, wrong version | Conflict (version checked before no-op) |
| Negative expected version | Reject |
| Reader keeps snapshot across updates | Old snapshot unchanged |
| Concurrent writers same version | Zero lost updates |
| N=0 | Metrics (0,0,0,0) |
| N=1 | Scan/lookup/alert accurate |
| N near chunk/SIMD width | Zero skipped tail elements |

## 4. Required Capstone Deliverables

Do not submit merely one runnable file. Learners prepare an **evidence package**:

| Deliverable | Minimum Content |
|---|---|
| **1. Specification** | Schema, units, invariants, error/ordering/version contracts |
| **2. Reference** | Readable, independent Row/AoS implementation |
| **3. Optimized candidate** | SoA column arrays and ID→slot mapping |
| **4. Tests** | Golden, differential, invalid/duplicate/rollback, snapshot lifetime |
| **5. Benchmark protocol** | JDK/CPU/GC/heap, input sizes, warm-up, repeats, measured operations |
| **6. Measurement table** | Real measurements, units, sample count/variance, resources, zero fabrication |
| **7. Tradeoff analysis** | Read/scan/update/build/snapshot, memory/GC, complexity, correctness |
| **8. Recommendation** | Representation pick per workload, risks, SLAs, maintainability |
| **9. Evidence** | Build/test commands, PASS/FAIL, bugs & repros if any |

Combine everything into a **Markdown report** or learner-managed document. Filenames, repos, and folder structure adapt to your learning setup; this lab requires no modifications outside your own project.

### 4.1. Anti-"Decorative Numbers" Rules

- If you have not run a benchmark, write **"Not measured"** — never write `SoA is 2.8× faster` as fact.
- If populating an illustrative table, label it **"illustrative example, not real measurements"**.
- If you ran only `N=4`, do not claim millions of sensors are optimized.
- If single-process tests passed, do not claim "multi-process exactly-once proven".
- If an SoA benchmark calls only `metrics()` while RowStore serializes JSON, **the comparison is unfair**.

## 5. Checkpoint Execution Plan

| Checkpoint | Work | Gate Criteria |
|---|---|---|
| C0 | Lock schema/behavior, hand-calculate golden values | Expectations independently reviewable |
| C1 | Build RowStore baseline | Golden and rollback tests PASS |
| C2 | Build ColumnStore | Matching contract, exposes no mutable arrays |
| C3 | Run differential and metamorphic tests | Zero mismatches in tested domain |
| C4 | Test concurrency/snapshots/versions | Zero tearing or lost updates |
| C5 | Measure representative workloads | Covers build, compute, snapshot, update |
| C6 | Analyze tradeoffs | States benefits, costs, and limits |
| C7 | Write and critique report | Never mixes "expected" with "measured" |

Using SIMD or ECS in the sample code is not mandatory to pass. Those are **extension branches with dedicated tradeoffs and tests**; the primary goal remains **accurate data and honest conclusions**.

## 6. Access-Pattern Analysis Before Layout Optimization

### 6.1. Operations to Support

| Operation | Access Pattern | Performance Question |
|---|---|---|
| `metrics()` | Full sequential scan | Cache locality, branching, vectorization |
| `get(id)` | Sparse single-ID lookup | Hash/index cost, indirection |
| `snapshot()` | Return full record list for API | Materialization, copying, allocation |
| `applyBatch` | Sparse updates committed per version | COW/copy cost, validation, CAS |
| `Store(...)` | Initial construction | Build/index/conversion time |
| Serialize snapshot | Touch all fields | Conversion/output cost |
| Concurrent readers | Read without mutating | Safe publication, memory footprint |
| Competing writers | Multiple candidates from one version | CAS conflicts, wasted rebuilds |

### 6.2. AoS: Data Close to Business Structure

```text
Sensor(id=41, temp=250, limit=300, enabled=T)
Sensor(id=7,  temp=420, limit=400, enabled=T)
Sensor(id=99, temp=-50, limit=150, enabled=F)
Sensor(id=12, temp=180, limit=200, enabled=T)
```

Strengths: explicit typing, easy debugging, natural for record snapshots, clean immutability. Potential weaknesses: object headers/references, pointer chasing, locality when scanning few fields, GC pressure.

### 6.3. SoA: Data Close to Access Pattern

```text
ids[]:     [41, 7, 99, 12]
temps[]:   [250, 420, -50, 180]
limits[]:  [300, 400, 150, 200]
enabled[]: [T, T, F, T]
idToSlot:  {41->0, 7->1, 99->2, 12->3}
```

Potential strengths: sequential primitive scans, fewer objects per entity, natural batch/array operations. Weaknesses: keeping columns and indices synchronized, materializing DTOs for snapshots, expensive copy-on-write on large batches.

### 6.4. Never Assume One Layout Wins Every Operation

For sparse `get(id)`, both can share a HashMap index. For `snapshot()` returning `List<Sensor>`, AoS may convert less. For repeated `metrics()`, primitive columns have better memory density prospects. Under frequent updates, copy/snapshot design dominates.

**Performance hypotheses must be tied to workloads.** This lab equips you to test those pros and cons on equal footing.

## 7. Architectural Rules Before Implementation

1. **Input contract** at the boundary: accept valid `Sensor`/`Reading` only.
2. **Immutable published state**: readers can hold snapshots across subsequent commits.
3. **Single publication point**: never publish columns individually.
4. **Stable identity**: ID→slot mappings never leak through public APIs.
5. **Reference and optimized implementations** share the spec rather than deriving expectations from each other.
6. **Pure transforms** over snapshots never call DB, clock, or network.
7. **Stage all changes** prior to publication.
8. **Version checks at commit**, not solely before starting I/O.
9. **Validation/batch conflicts** create zero partial state.
10. **Correctness gate** must PASS before benchmark results inform decisions.

### 7.1. Visualizing the Data Pipeline

```mermaid
flowchart TD
    A["Input Sensors + Readings"] --> B["Validate typed contract"]
    B --> C["Capture State version v"]
    C --> D{"Expected version matches?"}
    D -->|No| E["Reject conflict"]
    D -->|Yes| F["Build candidate in isolation"]
    F --> G{"All readings valid?"}
    G -->|No| H["Reject; old State unchanged"]
    G -->|Yes| I["Compute derived metrics"]
    I --> J["Atomic CAS State v->v+1"]
    J -->|Success| K["Readers see complete new snapshot"]
    J -->|Conflict| E
```

## 8. Lab Setup

### 8.1. Tools

- **JDK 17 or newer**, providing `javac` and `java`.
- Code editor.
- Benchmarking tools; **JMH** fits JVM microbenchmarks when external dependencies are allowed, though not required for core demo code.
- Optional profiling/GC tools: JFR/JMC, GC logs, OS metrics.
- Git/test runner/CI per your environment.

Neither Gradle nor Maven is required for the single-file lab; learners compile directly on their machines.

### 8.2. Code Assembly Rules

Reference code from **sections 9–13** assembles sequentially into **one file** `CapstoneSensorLab.java`. One `public class` opens in section 9 and closes after `main` in section 13.

Standalone `java` blocks in **counter-examples, extensions, or advanced benchmarks** outside that sequence are **independent**, not pasted directly into the main class.

### 8.3. Scope of Numbers

Zero benchmarks were executed while writing this guide. Unfilled result tables are **templates for you to execute and populate**, not empirical findings.

## 9. Java 17 — Shared Contracts, Reference Metrics, and Validation

### 9.1. Imports, Main Class, and Limits

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class CapstoneSensorLab {
    private CapstoneSensorLab() {}

    private static final int MIN_TEMP = -400;
    private static final int MAX_TEMP = 1_250;

    private static void requireTemperature(int deciC) {
        if (deciC < MIN_TEMP || deciC > MAX_TEMP) {
            throw new IllegalArgumentException(
                "Temperature outside lab range: " + deciC
            );
        }
    }
```

### 9.2. Domain Records

```java
    public record Sensor(
        int id,
        int tempDeciC,
        int limitDeciC,
        boolean enabled
    ) {
        public Sensor {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Sensor ID must be positive"
                );
            }
            requireTemperature(tempDeciC);
            requireTemperature(limitDeciC);
        }
    }

    public record Reading(
        int id,
        int newTempDeciC
    ) {
        public Reading {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Reading ID must be positive"
                );
            }
            requireTemperature(newTempDeciC);
        }
    }

    public record Metrics(
        long totalSensors,
        long enabledSensors,
        long alertSensors,
        long sumEnabledTempDeciC
    ) {}

    public record Snapshot(
        long version,
        List<Sensor> sensors,
        Metrics metrics
    ) {
        public Snapshot {
            if (version < 0) {
                throw new IllegalArgumentException(
                    "Version must not be negative"
                );
            }
            sensors = List.copyOf(
                Objects.requireNonNull(sensors)
            );
            Objects.requireNonNull(metrics);
        }
    }
```

**Immutability notes:**

- `Sensor` and `Reading` hold primitives only: record values carry zero mutable aliases.
- `Metrics` is a value record with no setters.
- `Snapshot` copies list membership via `List.copyOf`, and `Sensor` elements are immutable.
- If a record ever holds `byte[]`, `List<MutableEntity>`, or mutable `Map`, records are **not deeply immutable**. Changing payloads requires explicit defensive copies/ownership.

### 9.3. Shared Observation Interface

```java
    public interface Store {
        Snapshot snapshot();

        Metrics metrics();

        Optional<Sensor> get(int id);

        void applyBatch(
            long expectedVersion,
            List<Reading> readings
        );
    }
```

The observation surface is **identical** across both implementations. Callers never obtain internal `int[]` references from `ColumnStore` to mutate behind its back.

To compare layouts fairly, all methods share identical semantics, though implementation costs differ: `snapshot()` returning a full record list must materialize fresh objects in SoA.

### 9.4. Building the ID→Slot Index Once

```java
    private static Map<Integer, Integer> makeIndex(
        List<Sensor> sensors
    ) {
        Map<Integer, Integer> index = new HashMap<>();

        for (int i = 0; i < sensors.size(); i++) {
            Sensor sensor = sensors.get(i);

            Integer previous =
                index.putIfAbsent(sensor.id(), i);

            if (previous != null) {
                throw new IllegalArgumentException(
                    "Duplicate Sensor ID: " + sensor.id()
                );
            }
        }

        return Map.copyOf(index);
    }
```

Even though both backends share the **identity-uniqueness** helper, metric oracles still compare against **hand-calculated expectations**. Testing solely by diffing two implementations sharing helpers misses shared bugs. Section 12 and 15 checks never derive golden outputs from either Store.

### 9.5. Reference Record-Based Metrics Calculation

```java
    private static Metrics metricsRows(
        List<Sensor> sensors
    ) {
        long enabled = 0L;
        long alerts = 0L;
        long sum = 0L;

        for (Sensor sensor : sensors) {
            if (!sensor.enabled()) {
                continue;
            }

            enabled = Math.addExact(enabled, 1L);
            sum = Math.addExact(
                sum, sensor.tempDeciC()
            );

            if (sensor.tempDeciC()
                    > sensor.limitDeciC()) {
                alerts = Math.addExact(alerts, 1L);
            }
        }

        return new Metrics(
            sensors.size(),
            enabled,
            alerts,
            sum
        );
    }
```

Here, `metricsRows` is straightforward to read. Because RowStore invokes it directly, **golden fixtures must be derived independently**; comparing RowStore against ColumnStore alone is necessary yet insufficient.

### 9.6. Normalizing Input Batches

```java
    private static List<Reading> checkedBatch(
        List<Reading> input
    ) {
        return List.copyOf(
            Objects.requireNonNull(input, "readings")
        );
    }

    private static void checkExpectedVersion(
        long actual,
        long expected
    ) {
        if (expected < 0) {
            throw new IllegalArgumentException(
                "Negative expected version"
            );
        }
        if (actual != expected) {
            throw new ConcurrentModificationException(
                "Expected version=" + expected
                    + ", current=" + actual
            );
        }
    }
```

`List.copyOf` rejects null elements. Copying at the boundary prevents callers from mutating the list **after copying completes**. If a caller mutates concurrently during the copy itself, thread-ownership rules still apply; `List.copyOf` is not a concurrency lock.

## 10. RowStore — Row-Oriented Reference (AoS)

### 10.1. Immutable State and Publication Point

Instead of mutating records in place, RowStore maintains an `AtomicReference` pointing to an immutable list plus version.

```java
    private record RowState(
        long version,
        List<Sensor> sensors
    ) {
        private RowState {
            sensors = List.copyOf(sensors);
        }
    }

    public static final class RowStore
        implements Store {

        private final Map<Integer, Integer> indexById;
        private final AtomicReference<RowState> current;

        public RowStore(List<Sensor> input) {
            List<Sensor> initial = List.copyOf(
                Objects.requireNonNull(input, "input")
            );

            indexById = makeIndex(initial);
            current = new AtomicReference<>(
                new RowState(0L, initial)
            );
        }

        @Override
        public Snapshot snapshot() {
            RowState state = current.get();
            return new Snapshot(
                state.version(),
                state.sensors(),
                metricsRows(state.sensors())
            );
        }

        @Override
        public Metrics metrics() {
            RowState state = current.get();
            return metricsRows(state.sensors());
        }

        @Override
        public Optional<Sensor> get(int id) {
            Integer slot = indexById.get(id);

            if (slot == null) {
                return Optional.empty();
            }

            RowState state = current.get();
            return Optional.of(
                state.sensors().get(slot)
            );
        }
```

### 10.2. Applying Batches in Isolated Candidate Storage

```java
        @Override
        public void applyBatch(
            long expectedVersion,
            List<Reading> readings
        ) {
            List<Reading> batch =
                checkedBatch(readings);

            RowState before = current.get();

            checkExpectedVersion(
                before.version(), expectedVersion
            );

            if (batch.isEmpty()) {
                return;
            }

            if (before.version() == Long.MAX_VALUE) {
                throw new ArithmeticException(
                    "Version overflow"
                );
            }

            ArrayList<Sensor> candidate =
                new ArrayList<>(before.sensors());

            Set<Integer> seen = new HashSet<>();

            for (Reading reading : batch) {
                if (!seen.add(reading.id())) {
                    throw new IllegalArgumentException(
                        "Duplicate Reading ID in batch: "
                            + reading.id()
                    );
                }

                Integer slot =
                    indexById.get(reading.id());

                if (slot == null) {
                    throw new IllegalArgumentException(
                        "Missing Sensor ID: "
                            + reading.id()
                    );
                }

                Sensor old = candidate.get(slot);

                candidate.set(
                    slot,
                    new Sensor(
                        old.id(),
                        reading.newTempDeciC(),
                        old.limitDeciC(),
                        old.enabled()
                    )
                );
            }

            RowState after = new RowState(
                before.version() + 1L,
                candidate
            );

            if (!current.compareAndSet(
                before, after
            )) {
                throw new ConcurrentModificationException(
                    "Another writer committed first"
                );
            }
        }
    }
```

### 10.3. Why Doesn't RowStore Partially Update?

- `candidate` is a fresh list; `before.sensors()` never mutates.
- If a later reading lacks an ID, the method throws before building/publishing `after`.
- If a batch repeats an ID, the whole batch is rejected.
- `AtomicReference.compareAndSet` swaps **one single reference** only after `candidate` completes.
- Readers retaining an old `RowState` continue seeing the old list.
- Another writer may win CAS; the loser throws conflict without overwriting.

This provides atomicity **local to one in-memory Store**, not distributed transactions.

### 10.4. Why Doesn't Every Batch Rebuild the Index?

Because the lab contract **forbids creating/deleting Sensors or altering IDs**, `id→slot` remains invariant across all versions. When extending to `create/delete/swap-remove`, you must update or version the index accordingly.

### 10.5. Preliminary Complexity

| Operation | RowStore (model) |
|---|---|
| Construction | `O(N)` copy + index |
| `metrics()` | `O(N)` record scan |
| `get(id)` | Average `O(1)` hash lookup |
| `snapshot()` | `O(N)` metrics scan; list data ready |
| Batch k readings | `O(N+k)` list copy and updates |
| Memory | `N` objects + references + index + retained snapshots |

These are algorithmic estimates ignoring GC/JIT/hash collisions. `List.copyOf` on already-immutable lists may elide copying membership; never assume copy vs. zero-copy without inspecting runtime behavior.

## 11. ColumnStore — Columnar SoA Without Exposing Mutable Arrays

### 11.1. Separating Immutable Metadata from Changing Data

In this lab, `id`, `limit`, and `enabled` **never change** after construction. ColumnStore therefore splits:

- Permanent metadata: `ids[]`, `limits[]`, `enabled[]`, and `indexById`.
- Versioned data: an `int[] temperatures` array copied **on write** per batch.
- An `AtomicReference<ColumnVersion>` publishing version + temperature array atomically together.

There is no need to clone metadata on updates because nothing modifies them and no array escapes the public API.

### 11.2. State, Constructor, and Index

```java
    private static final class ColumnVersion {
        private final long version;
        private final int[] temperatures;

        private ColumnVersion(
            long version,
            int[] temperatures
        ) {
            this.version = version;
            this.temperatures = temperatures;
        }
    }

    public static final class ColumnStore
        implements Store {

        private final int[] ids;
        private final int[] limits;
        private final boolean[] enabled;
        private final Map<Integer, Integer> indexById;

        private final AtomicReference<ColumnVersion>
            current;

        public ColumnStore(List<Sensor> input) {
            List<Sensor> initial = List.copyOf(
                Objects.requireNonNull(input, "input")
            );

            indexById = makeIndex(initial);

            int n = initial.size();

            ids = new int[n];
            limits = new int[n];
            enabled = new boolean[n];

            int[] temperatures = new int[n];

            for (int i = 0; i < n; i++) {
                Sensor sensor = initial.get(i);

                ids[i] = sensor.id();
                limits[i] = sensor.limitDeciC();
                enabled[i] = sensor.enabled();
                temperatures[i] = sensor.tempDeciC();
            }

            // Arrays never escape outside the Store.
            current = new AtomicReference<>(
                new ColumnVersion(
                    0L, temperatures
                )
            );
        }
```

**Ownership contract:** post-construction, `ids`, `limits`, and `enabled` are never modified. Each `temperatures` array belongs solely to one candidate batch prior to publication and is never mutated afterward. All arrays remain `private` with zero array getters.

This relies on ownership discipline, **not a Java feature freezing array elements**.

### 11.3. Scanning Metrics Directly Over Primitive Columns

```java
        private Metrics metricsOf(
            int[] temperatures
        ) {
            long enabledCount = 0L;
            long alertCount = 0L;
            long sum = 0L;

            for (int i = 0; i < ids.length; i++) {
                if (!enabled[i]) {
                    continue;
                }

                enabledCount = Math.addExact(
                    enabledCount, 1L
                );

                sum = Math.addExact(
                    sum, temperatures[i]
                );

                if (temperatures[i] > limits[i]) {
                    alertCount = Math.addExact(
                        alertCount, 1L
                    );
                }
            }

            return new Metrics(
                ids.length,
                enabledCount,
                alertCount,
                sum
            );
        }

        @Override
        public Metrics metrics() {
            ColumnVersion state = current.get();
            return metricsOf(state.temperatures);
        }
```

The method scans `temperatures`, `limits`, and `enabled` sequentially. This favors scan locality, **without guaranteeing JVM auto-vectorization** due to branching, checked arithmetic, and safety checks.

Important: never loop over padded `capacity` if using padded arrays later. Loop strictly over **logical sensor count**; padding slots are not Sensors.

### 11.4. Snapshots and Lookups by ID

```java
        @Override
        public Snapshot snapshot() {
            ColumnVersion state = current.get();
            ArrayList<Sensor> sensors =
                new ArrayList<>(ids.length);

            for (int i = 0; i < ids.length; i++) {
                sensors.add(new Sensor(
                    ids[i],
                    state.temperatures[i],
                    limits[i],
                    enabled[i]
                ));
            }

            return new Snapshot(
                state.version,
                sensors,
                metricsOf(state.temperatures)
            );
        }

        @Override
        public Optional<Sensor> get(int id) {
            Integer slot = indexById.get(id);

            if (slot == null) {
                return Optional.empty();
            }

            ColumnVersion state = current.get();

            return Optional.of(new Sensor(
                ids[slot],
                state.temperatures[slot],
                limits[slot],
                enabled[slot]
            ));
        }
```

Tradeoffs are clear:

- `metrics()` avoids allocating any new `Sensor` objects.
- `snapshot()` must materialize a complete `ArrayList<Sensor>`.
- `get(id)` constructs one `Sensor` record from columns.
- Both metrics and the sensor list within **one `snapshot()` call** read the **exact same `ColumnVersion` state**.
- Calling `metrics()` and then `snapshot()` separately while a writer commits may observe **two distinct versions**. Call `snapshot()` once when a consistent whole view is required.

### 11.5. Batch Updates via Copy-on-Write Temperatures

```java
        @Override
        public void applyBatch(
            long expectedVersion,
            List<Reading> readings
        ) {
            List<Reading> batch =
                checkedBatch(readings);

            ColumnVersion before = current.get();

            checkExpectedVersion(
                before.version, expectedVersion
            );

            if (batch.isEmpty()) {
                return;
            }

            if (before.version == Long.MAX_VALUE) {
                throw new ArithmeticException(
                    "Version overflow"
                );
            }

            int[] candidate =
                before.temperatures.clone();

            Set<Integer> seen = new HashSet<>();

            for (Reading reading : batch) {
                if (!seen.add(reading.id())) {
                    throw new IllegalArgumentException(
                        "Duplicate Reading ID in batch: "
                            + reading.id()
                    );
                }

                Integer slot =
                    indexById.get(reading.id());

                if (slot == null) {
                    throw new IllegalArgumentException(
                        "Missing Sensor ID: "
                            + reading.id()
                    );
                }

                candidate[slot] =
                    reading.newTempDeciC();
            }

            ColumnVersion after =
                new ColumnVersion(
                    before.version + 1L,
                    candidate
                );

            // Publish version + temperatures
            // in ONE atomic operation.
            if (!current.compareAndSet(
                before, after
            )) {
                throw new ConcurrentModificationException(
                    "Another writer committed first"
                );
            }
        }
    }
```

### 11.6. Why Doesn't SoA Tear Within Lab Constraints?

Consider an unsafe alternative:

```text
temperature[slot41] = 310       // version still 0?
temperature[slot12] = 201
temperature[slot99] = 900
version++
```

Mutating an array shared with readers leaks partial batches. Instead, this implementation:

1. Clones `before.temperatures`.
2. Applies all updates onto the **private candidate**.
3. Validates every command.
4. Publishes `ColumnVersion(version+1, candidate)` atomically via CAS.
5. Never mutates published candidates afterward.

Readers holding `before` continue seeing the **complete older temperature array**. That consistency is deliberately engineered, not a free side effect of SoA.

### 11.7. Complexity and Locality

| Operation | ColumnStore (model) |
|---|---|
| Construction | `O(N)` allocate/copy 4 arrays + index |
| `metrics()` | `O(N)` primitive scan |
| `get(id)` | Average `O(1)` + allocate one `Sensor` |
| `snapshot()` | `O(N)` materialize records + metrics scan |
| Batch k readings | `O(N+k)` clone temperatures + updates |
| Memory | 4 arrays + index, plus candidate/snapshots |

SoA can shrink live data footprint for large `N` compared to `N` Java objects, yet `snapshot()` allocates `N` new objects at once. End-to-end tuning depends on whether clients call `metrics` often or pull full `snapshot`s often, not scan speed alone.

## 12. Contract Testing: Running One Golden Suite Across Two Layouts

With two implementations, we must never say "both agree, so both are right". If both checked `>=` instead of `>`, **both would share the same bug**. The test suite needs:

1. **Hand-calculated golden expectations** (section 3).
2. **Contract tests** executed per Store.
3. **Differential tests** executing identical traces on both.
4. **Boundary and failure tests** verifying zero partial mutation.
5. **Snapshot/version tests** before and after commits.

### 12.1. Assertion Helpers

```java
    private static void equal(
        Object expected,
        Object actual,
        String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                label
                + "\nExpected: " + expected
                + "\nActual:   " + actual
            );
        }
    }

    private static void require(
        boolean condition,
        String label
    ) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    private static void expectThrows(
        Class<? extends RuntimeException> type,
        Runnable action
    ) {
        try {
            action.run();
        } catch (RuntimeException caught) {
            if (type.isInstance(caught)) {
                return;
            }
            throw new AssertionError(
                "Wrong exception: " + caught,
                caught
            );
        }

        throw new AssertionError(
            "Missing exception: " + type.getSimpleName()
        );
    }
```

### 12.2. Independent Fixtures and Expectations

```java
    private static List<Sensor> initialSensors() {
        return List.of(
            new Sensor(41, 250, 300, true),
            new Sensor(7, 420, 400, true),
            new Sensor(99, -50, 150, false),
            new Sensor(12, 180, 200, true)
        );
    }

    private static List<Sensor> afterBatchA() {
        return List.of(
            new Sensor(41, 310, 300, true),
            new Sensor(7, 420, 400, true),
            new Sensor(99, 900, 150, false),
            new Sensor(12, 201, 200, true)
        );
    }

    private static Snapshot initialGolden() {
        return new Snapshot(
            0L,
            initialSensors(),
            new Metrics(4L, 3L, 1L, 850L)
        );
    }

    private static Snapshot batchAGolden() {
        return new Snapshot(
            1L,
            afterBatchA(),
            new Metrics(4L, 3L, 3L, 931L)
        );
    }

    private static List<Reading> batchA() {
        return List.of(
            new Reading(41, 310),
            new Reading(12, 201),
            new Reading(99, 900)
        );
    }
```

Expected sums `850` and `931` are computed **directly from the temperature table and enabled rule**, never by calling `metricsRows` or `ColumnStore.metricsOf`.

### 12.3. Golden, Lookup, and Stale Snapshot Checks

```java
    private static void testGolden(
        String name,
        Store store
    ) {
        Snapshot before = store.snapshot();

        equal(initialGolden(), before,
            name + ": initial golden");
        equal(before.metrics(), store.metrics(),
            name + ": initial metrics");
        equal(
            Optional.of(
                new Sensor(41, 250, 300, true)
            ),
            store.get(41),
            name + ": initial get(41)"
        );

        equal(
            Optional.empty(),
            store.get(999),
            name + ": missing get"
        );

        store.applyBatch(0L, batchA());

        Snapshot after = store.snapshot();

        equal(batchAGolden(), after,
            name + ": batch A golden");
        equal(after.metrics(), store.metrics(),
            name + ": after metrics");

        equal(
            Optional.of(
                new Sensor(99, 900, 150, false)
            ),
            store.get(99),
            name + ": disabled updated"
        );

        // Identical contents and exact input order.
        equal(afterBatchA(), after.sensors(),
            name + ": order/data");

        // Old view/snapshot must never mutate.
        equal(initialGolden(), before,
            name + ": previous snapshot changed");

        // Returned list must disallow mutation.
        expectThrows(
            UnsupportedOperationException.class,
            () -> before.sensors().clear()
        );

        // Successful empty batch is a no-op.
        store.applyBatch(1L, List.of());
        equal(batchAGolden(), store.snapshot(),
            name + ": empty batch no-op");

        // Wrong-version empty batch still conflicts.
        expectThrows(
            ConcurrentModificationException.class,
            () -> store.applyBatch(0L, List.of())
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": wrong-version empty changed state");

        // Failing batch: first reading valid, second missing.
        expectThrows(
            IllegalArgumentException.class,
            () -> store.applyBatch(1L, List.of(
                new Reading(41, 350),
                new Reading(999, 100)
            ))
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": missing ID partially committed");

        // Duplicate ID: reject rather than last-write-wins.
        expectThrows(
            IllegalArgumentException.class,
            () -> store.applyBatch(1L, List.of(
                new Reading(41, 350),
                new Reading(41, 360)
            ))
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": duplicate partially committed");

        // Stale writer must be rejected.
        expectThrows(
            ConcurrentModificationException.class,
            () -> store.applyBatch(
                0L, List.of(new Reading(7, 401))
            )
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": stale writer changed state");

        // Constructor validation on inputs.
        expectThrows(
            IllegalArgumentException.class,
            () -> new Reading(7, 1_251)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new Sensor(0, 100, 200, true)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new Reading(7, -401)
        );

        System.out.println(name + " golden: PASS");
    }
```

These checks assert **post-error state**, not exception types alone. A backend could throw the expected exception while having already modified entries if it mutated arrays/records before validation finished.

### 12.4. Boundaries: N=0, N=1, and Equality Thresholds

```java
    private static void testBoundaries(
        String name,
        java.util.function.Function<
            List<Sensor>, Store
        > factory
    ) {
        Store empty = factory.apply(List.of());

        equal(
            new Snapshot(
                0L, List.of(),
                new Metrics(0, 0, 0, 0)
            ),
            empty.snapshot(),
            name + ": empty state"
        );

        empty.applyBatch(0L, List.of());

        equal(0L, empty.snapshot().version(),
            name + ": empty no-op version");

        Store one = factory.apply(
            List.of(new Sensor(
                11, 300, 300, true
            ))
        );

        equal(
            new Metrics(1, 1, 0, 300),
            one.metrics(),
            name + ": equality is not alert"
        );

        one.applyBatch(
            0L,
            List.of(new Reading(11, 301))
        );

        equal(
            new Metrics(1, 1, 1, 301),
            one.metrics(),
            name + ": crossing threshold"
        );

        Store disabled = factory.apply(
            List.of(new Sensor(
                12, 1_200, 100, false
            ))
        );

        equal(
            new Metrics(1, 0, 0, 0),
            disabled.metrics(),
            name + ": disabled excluded"
        );

        disabled.applyBatch(
            0L, List.of(new Reading(12, 1_100))
        );

        equal(
            new Metrics(1, 0, 0, 0),
            disabled.metrics(),
            name + ": disabled update excluded"
        );

        expectThrows(
            IllegalArgumentException.class,
            () -> factory.apply(List.of(
                new Sensor(1, 100, 200, true),
                new Sensor(1, 110, 200, false)
            ))
        );

        Store negativeVersion = factory.apply(
            initialSensors()
        );

        expectThrows(
            IllegalArgumentException.class,
            () -> negativeVersion.applyBatch(
                -1L, List.of()
            )
        );

        equal(0L, negativeVersion.snapshot().version(),
            name + ": negative version state changed");

        System.out.println(name + " boundaries: PASS");
    }
```

### 12.5. How Are Both Stores Tested Independently?

Call pattern (integrated inside `main` in section 13):

```java
testGolden(
    "RowStore", new RowStore(initialSensors())
);
testGolden(
    "ColumnStore", new ColumnStore(initialSensors())
);

testBoundaries("RowStore", RowStore::new);
testBoundaries("ColumnStore", ColumnStore::new);
```

Both Stores receive **independent fixtures** sharing zero mutable state, and both check against hand-calculated expectations.

### 12.6. Differential Testing with a Fixed Random Seed

Below is a runnable version using `SplittableRandom` with a fixed seed and sparse IDs. Bounds stay light for lab runs without claiming exhaustive verification:

```java
    private static void testDifferential(
        long seed
    ) {
        java.util.SplittableRandom random =
            new java.util.SplittableRandom(seed);

        for (int trial = 0; trial < 80; trial++) {
            int n = random.nextInt(0, 130);

            List<Sensor> source = new ArrayList<>();

            for (int i = 0; i < n; i++) {
                source.add(new Sensor(
                    1_001 + 17 * i,
                    random.nextInt(-400, 1_251),
                    random.nextInt(-400, 1_251),
                    random.nextBoolean()
                ));
            }

            Store rows = new RowStore(source);
            Store columns = new ColumnStore(source);

            for (int step = 0; step < 25; step++) {
                long expectedVersion =
                    rows.snapshot().version();

                int maxBatch = Math.min(n, 8);
                int count = random.nextInt(
                    0, maxBatch + 1
                );

                Set<Integer> selected =
                    new HashSet<>();

                List<Reading> batch = new ArrayList<>();

                while (batch.size() < count) {
                    int index = random.nextInt(n);
                    int id = source.get(index).id();

                    if (selected.add(id)) {
                        batch.add(new Reading(
                            id,
                            random.nextInt(-400, 1_251)
                        ));
                    }
                }

                rows.applyBatch(
                    expectedVersion, batch
                );
                columns.applyBatch(
                    expectedVersion, batch
                );

                Snapshot left = rows.snapshot();
                Snapshot right = columns.snapshot();

                equal(left, right,
                    "Differential seed=" + seed
                    + " trial=" + trial
                    + " step=" + step);

                equal(rows.metrics(), columns.metrics(),
                    "Differential metrics mismatch");

                for (Sensor sensor : left.sensors()) {
                    equal(
                        rows.get(sensor.id()),
                        columns.get(sensor.id()),
                        "Differential ID=" + sensor.id()
                    );
                }
            }
        }

        System.out.println(
            "Differential seed=" + seed + ": PASS"
        );
    }
```

**What this test broadens coverage over:**

- `N=0..129`, covering sizes not divisible by common vector/chunk widths.
- Sparse IDs avoiding `id==slot`.
- Mixed `enabled` true/false across negative and positive temperatures.
- Multi-ID updates in orders differing from input order.
- Identical sequences and expected versions across both implementations.

**What it does not prove:**

- Does not fuzz event reordering or random duplicate-invalid batches (covered separately).
- Generates no create/delete/limit changes (unsupported in this demo).
- Does not prove thread safety across diverse interleavings.
- Both Stores could still share a bug, so retain golden/manual invariants.
- Does not stress memory pressure or throughput at millions of `N`.
- Does not replace production schema or authorization tests.

When failures happen, record **seed, trial, step, `N`, batch, and minimal reproducer**. Never swap to a new seed to hide an old failure.

## 13. Concurrency Smoke Test, Exploratory Harness, and `main`

### 13.1. Two Writers With the Same Expected Version: Who Commits?

We race two threads attempting to update `Sensor 41` from version 0. Expected:

- **Exactly one** commit succeeds.
- One writer catches an optimistic conflict.
- Final version equals 1.
- Sensor 41 holds **one of the two batch temperatures**, uncorrupted.
- Earlier snapshot remains immutable.
- Metrics match the winning temperature accurately.

```java
    private static void concurrentAttempt(
        Store store,
        int temperature,
        java.util.concurrent.CountDownLatch ready,
        java.util.concurrent.CountDownLatch go,
        java.util.concurrent.atomic.AtomicInteger success,
        java.util.concurrent.atomic.AtomicInteger conflict,
        AtomicReference<Throwable> unexpected
    ) {
        ready.countDown();

        try {
            boolean started = go.await(
                5, java.util.concurrent.TimeUnit.SECONDS
            );

            if (!started) {
                throw new AssertionError(
                    "Start latch timeout"
                );
            }

            store.applyBatch(
                0L,
                List.of(new Reading(41, temperature))
            );

            success.incrementAndGet();
        } catch (ConcurrentModificationException e) {
            conflict.incrementAndGet();
        } catch (Throwable failure) {
            unexpected.compareAndSet(null, failure);

            if (failure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void testConcurrentCAS(
        String name,
        Store store
    ) throws InterruptedException {
        Snapshot original = store.snapshot();

        var ready =
            new java.util.concurrent.CountDownLatch(2);
        var go =
            new java.util.concurrent.CountDownLatch(1);

        var success =
            new java.util.concurrent.atomic.AtomicInteger();
        var conflict =
            new java.util.concurrent.atomic.AtomicInteger();

        AtomicReference<Throwable> unexpected =
            new AtomicReference<>();

        Thread a = new Thread(
            () -> concurrentAttempt(
                store, 315, ready, go,
                success, conflict, unexpected
            ),
            name + "-writer-A"
        );

        Thread b = new Thread(
            () -> concurrentAttempt(
                store, 340, ready, go,
                success, conflict, unexpected
            ),
            name + "-writer-B"
        );

        a.start();
        b.start();

        boolean bothReady;

        try {
            bothReady = ready.await(
                5, java.util.concurrent.TimeUnit.SECONDS
            );
        } finally {
            // Release workers so they never hang on timeout.
            go.countDown();
        }

        a.join(5_000L);
        b.join(5_000L);

        if (a.isAlive() || b.isAlive()) {
            a.interrupt();
            b.interrupt();

            throw new AssertionError(
                name + ": workers failed to finish"
            );
        }

        require(bothReady,
            name + ": workers not ready");

        if (unexpected.get() != null) {
            throw new AssertionError(
                name + ": worker failure",
                unexpected.get()
            );
        }

        equal(1, success.get(),
            name + ": successful commits");
        equal(1, conflict.get(),
            name + ": conflict count");

        Snapshot after = store.snapshot();

        equal(1L, after.version(),
            name + ": CAS version");

        int temp = after.sensors().get(0).tempDeciC();

        require(temp == 315 || temp == 340,
            name + ": mixed/wrong result");

        equal(
            new Metrics(
                4L,
                3L,
                2L,
                850L - 250L + temp
            ),
            after.metrics(),
            name + ": winner metrics"
        );

        equal(initialGolden(), original,
            name + ": old snapshot changed");

        System.out.println(
            name + " concurrent CAS: PASS"
        );
    }
```

**Limitations:** this test coordinates only one targeted race; it is not formal verification across arbitrary interleavings. CI should add stress tests, model-based concurrency tests, and fault-injection mid-compute/commit. Even if OS scheduling avoids contention, invariants still enforce one winner and one conflict when both pass `expectedVersion=0` with nonempty batches.

### 13.2. An Exploratory Measurement That Does Not Replace JMH

To verify initially that both backends can be timed on equal `N`, add:

```java
    private static volatile long checksumSink;

    private static long timeMetricsNanos(
        Store store,
        int repetitions
    ) {
        long checksum = 0L;
        long started = System.nanoTime();

        for (int i = 0; i < repetitions; i++) {
            Metrics result = store.metrics();

            checksum = Math.addExact(
                checksum,
                result.alertSensors()
                    + result.sumEnabledTempDeciC()
            );
        }

        long elapsed = System.nanoTime() - started;

        checksumSink = checksum;
        return elapsed;
    }

    private static void exploratoryBenchmark() {
        int n = 100_000;

        List<Sensor> source =
            new ArrayList<>(n);

        for (int i = 0; i < n; i++) {
            source.add(new Sensor(
                i + 1,
                i % 801 - 400,
                100,
                i % 3 != 0
            ));
        }

        Store row = new RowStore(source);
        Store column = new ColumnStore(source);

        equal(row.metrics(), column.metrics(),
            "Benchmark input mismatch");

        // Exploratory warm-up, not JMH.
        timeMetricsNanos(row, 150);
        timeMetricsNanos(column, 150);

        int repeats = 1_000;

        long rowNs = timeMetricsNanos(
            row, repeats
        );

        long columnNs = timeMetricsNanos(
            column, repeats
        );

        System.out.printf(
            java.util.Locale.ROOT,
            "Exploratory only, N=%d, repeats=%d%n",
            n, repeats
        );

        System.out.printf(
            java.util.Locale.ROOT,
            "Row metrics %.6f ms/op%n",
            rowNs / 1_000_000.0 / repeats
        );

        System.out.printf(
            java.util.Locale.ROOT,
            "Column metrics %.6f ms/op%n",
            columnNs / 1_000_000.0 / repeats
        );

        System.out.println(
            "Checksum sink = " + checksumSink
        );
    }
```

This is an **exploratory measurement**, not a controlled benchmark:

- Fixed Row-then-Column ordering suffers JIT/GC/cache/thermal order effects.
- `checksumSink` makes outputs observable, yet does not rule out all JIT optimizations.
- Measuring `metrics()` excludes `snapshot()`, `applyBatch()`, and build time.
- A single pass offers no p95/p99 distribution or confidence intervals.
- `Math.addExact` inside the checksum loop adds overhead, though identically for both layouts.
- Synthetic `N=100,000` and distribution may differ from real production traffic.
- Outputs must match exact metrics/correctness; otherwise timings are meaningless.

For reliable JVM microbenchmarks, prefer **JMH with multiple forks, warm-up, and measurement iterations**, blackholing outputs and publishing the full test environment.

### 13.3. `main` Method, File Assembly, and Run Commands

```java
    public static void main(String[] args)
        throws InterruptedException {

        testGolden(
            "RowStore",
            new RowStore(initialSensors())
        );

        testGolden(
            "ColumnStore",
            new ColumnStore(initialSensors())
        );

        testBoundaries(
            "RowStore", RowStore::new
        );

        testBoundaries(
            "ColumnStore", ColumnStore::new
        );

        testDifferential(20261213L);

        testConcurrentCAS(
            "RowStore",
            new RowStore(initialSensors())
        );

        testConcurrentCAS(
            "ColumnStore",
            new ColumnStore(initialSensors())
        );

        if (args.length > 0
                && "--bench".equals(args[0])) {
            exploratoryBenchmark();
        }

        System.out.println(
            "Capstone correctness tests: PASS"
        );
    }
}
```

Assemble the **Java implementation blocks** in order:

1. **9.1–9.6**: imports, domain records, interface, index, metrics, helpers.
2. **10.1–10.2**: `RowState` and `RowStore`.
3. **11.2–11.5**: `ColumnVersion` and `ColumnStore`.
4. **12.1–12.4, 12.6**: assertions, fixtures, golden/boundary/differential tests.
5. **13.1–13.3**: CAS test, exploratory benchmark, and `main` closing the class.

**Do not** paste the illustrative snippet from **12.5** loose inside the class; it is already invoked inside `main`. Pseudocode, Mermaid diagrams, and discussion snippets do not go inside the executable file.

Test command on JDK 17+:

```bash
javac --release 17 CapstoneSensorLab.java
java CapstoneSensorLab
```

If all assertions pass, the program is **expected** to print PASS lines for RowStore, ColumnStore, differential, and concurrent CAS, ending with:

```text
Capstone correctness tests: PASS
```

To run the optional exploratory metrics scan:

```bash
java CapstoneSensorLab --bench
```

**No concrete timing values are guaranteed beforehand.** Numbers depend on hardware, JVM, heap, JIT, OS, GC, thermal state, and workload.

### 13.4. If Tests Fail to Compile or Do Not PASS

Record:

- JDK vendor/version and compiler/runtime output.
- Relevant code snippet and lines.
- Run configuration and test inputs.
- Expected vs. actual values.
- Whether failure is a compile error, invariant mismatch, unexpected exception, timeout, or resource limit.
- Fix the defect and re-run **the entire correctness suite** before benchmarking.
- Never alter golden expectations to match buggy optimized code unless specs changed.

A report documenting a **genuine FAIL and its root fix** demonstrates stronger engineering rigor than an unverified PASS claim.

## 14. Re-Verifying Correctness Before Collecting Performance Numbers

A fast data structure matters only if it preserves the **business contract**. Before benchmarking, prepare an evidence table:

| Condition | Golden Expectation | Evidence to Record |
|---|---|---|
| Initial N=4 | Metrics (4,3,1,850) | PASS/FAIL from both Stores |
| Batch A | Metrics (4,3,3,931) | Full Snapshot equality |
| Disabled update | ID 99 stores 900 yet excluded | Lookup + metrics |
| Equal threshold | Temp=limit triggers no alert | Boundary test |
| Duplicate readings | Batch fails, version unchanged | State-after-error equality |
| Unknown ID late in batch | Zero partial commits | Pre/post snapshot |
| Empty batch | Version unchanged | Version check |
| Stale writer | Conflict, no overwrite | Post-conflict snapshot |
| N=0 and N=1 | Zero out-of-bounds failures | Golden metrics |
| Reader keeps old snapshot | Data unchanged | Old Snapshot equality |
| Two writers same `expectedVersion` | Exactly one batch commits | CAS smoke test |
| Random traces | Row/Column match identically | Seed/trial/step |

Fill the evidence column with **real execution outputs**. Never write PASS simply because sample code looks right.

### 14.1. Multi-Layered Test Evidence

**Layer 1 — Golden.** Hand-calculated expectations independent of RowStore and ColumnStore.

**Layer 2 — Differential.** Identical inputs and traces asserting equality across full snapshots, metrics, and ID lookups.

**Layer 3 — Property/metamorphic.** Contract invariants: disabled updates preserve metrics, empty batches preserve version.

**Layer 4 — Failure injection.** Unknown ID at tail of batch, duplicate readings, invalid inputs, stale revisions.

**Layer 5 — Concurrency.** Contending commits on one version and reading old snapshots across updates.

**Layer 6 — Production extensions.** When adding DB, message queues, CDC, or networking, test transactions, retries, durability, idempotency, and backpressure — never extrapolate those from layers 1–5.

### 14.2. Never Use the Row Implementation Alone to Define "Truth"

A submission can fall into this trap:

```java
Snapshot expected = new RowStore(input).snapshot();
assertEquals(expected, columnStore.snapshot());
```

If RowStore wrongly alerts on `>=` against specification, the test still PASSES.

A sounder verification structure:

```text
SPEC (temp > limit, enabled only)
  ↓
GOLDEN independent expected
  ↙                       ↘
RowStore test          ColumnStore test
  ↘                       ↙
       Differential tests
```

Keep golden sets independent, and derive property-based tests from the **contract** rather than from the optimized implementation itself.

### 14.3. Mutation Testing With Deliberate Bugs

Try introducing one single-line mutation in your **working copy**:

| Mutation | Bug | Which Test Must Fail? |
|---|---|---|
| `temp > limit` → `temp >= limit` | Alerts on equality | Boundary equality |
| Remove `if (!enabled[i]) continue` | Disabled sensors counted | Initial / disabled |
| `indexById` returns wrong slot | Temperature assigned to wrong ID | Golden ID/order |
| Mutate `before.temperatures` directly | Old snapshot mutates | Lifetime test |
| Accept duplicate ID | Last-write-wins violates contract | Duplicate failure test |
| Publish before full validation | Partial commit | Late-batch unknown ID |
| Skip incrementing version | Version/conflict contract breaks | Batch A golden |
| Use `set` instead of CAS | Lost updates | Concurrent writer test |
| Skip final element in scan | Tail bug | N=1, N=W+1 |
| Return internal mutable array | Caller bypasses invariants | Ownership tests |

Revert mutations afterward; the goal is proving **your tests actually catch the defects they exist to catch**, not shipping bugs.

## 15. Designing Workloads to Compare RowStore vs. ColumnStore Fairly

### 15.1. No Single Benchmark Represents Every Use Case

Construct a **workload matrix** instead of citing one millisecond figure:

| Workload | `N` | Write Rate | Reads | Target Question |
|---|---:|---|---|---|
| A — Small control | 4–128 | Low | Lookup + snapshot | Measure wrapper/baseline overhead |
| B — Scan-heavy | 10,000–1,000,000 | Very low | Repeated `metrics()` | Locality / CPU |
| C — Sparse lookup | 100,000 | Low | Random `get(id)` | Index / object allocation |
| D — Update-heavy | 100,000 | High | Batches of 1–100 readings | COW/copy cost & conflicts |
| E — Snapshot-heavy | 100,000 | Low | Full `snapshot()` | Materialization / GC |
| F — Mixed | 100,000 | Medium | 70% metrics, 20% get, 10% update | End-to-end profile |
| G — Large footprint | 1,000,000+ if RAM permits | Per workload | Scans / batches | Peak RSS / GC / cache |

**Listed `N` values and percentages are suggested configurations**, not empirical outcomes or SLAs. On memory-tight machines, reduce `N` and state bounds explicitly.

### 15.2. Input Diversity

Vary systematically:

- Enabled ratio: 0%, 10%, 50%, 90%, 100%.
- Alert ratio: near 0%, near 50%, near 100%.
- Input ID order: ascending, reversed, shuffled, sparse IDs.
- Batch sizes: 0, 1, 3, 8, 64, 1024 or fractions of `N`.
- Lookup hit/miss ratios: 100%, 50%, 0%.
- `N` around `W-1`, `W`, `W+1`, where `W` is any hypothetical chunk/vector width.
- Cache fit: working sets inside vs. exceeding LLC where observable.
- Concurrent reader/writer counts and contention levels.
- Snapshot retention: how long readers hold older snapshots.

A dataset containing only `enabled=true` flatters branch/loop heuristics artificially and misrepresents production.

### 15.3. Random Datasets Must Carry Reproducible Seeds

Document:

```text
dataset_seed: 20261213
n: 100000
temperature_range_deciC: [-400,1250]
enabled_ratio: 0.70
threshold_distribution: ...
id_distribution: sparse/shuffled
batch_size: 64
lookup_hit_rate: 0.80
```

A timing table lacking seeds and distributions cannot be reproduced across code edits.

### 15.4. Identical Work and Identical Semantics

When timing `metrics()`:

- RowStore and ColumnStore scan the **exact same sensor set**.
- Identical enabled filters, threshold checks, and checked integer math.
- Never measure `RowStore.snapshot()` and report it as "Row metrics".
- Never let one backend cache metrics while the other scans every call, unless **explicitly comparing caching strategies** including invalidation/maintenance costs.
- Assert exact equality of outputs before timing.
- Never strip validation out of one update path for speed.
- Never measure differing version histories on the two stores.

### 15.5. Warm-Up, Forks, and JIT

On the JVM:

- Class loading, JIT tiering, inlining, and escape analysis make early runs noisy.
- GC state and heap occupancy alter later passes.
- CPU clocks, thermals, and OS scheduling introduce variance.
- A fixed execution order favors one variant systematically.
- Run multiple independent forks under JMH.
- Never capture one `System.nanoTime()` delta and declare "proof SoA is 3× faster".

**JMH** fits JVM microbenchmarking well; production decisions still require end-to-end load tests.

## 16. Designing Benchmarks Per Operation — What to Measure and Avoid

### 16.1. `metrics()` Microbenchmark

Measure:

- Average time/op or distribution across measurement iterations.
- CPU time/op where tooling supports it.
- Throughput in scans/s.
- Allocation bytes/op.
- Branch/cache metrics if profiler supports hardware counters.

Consume outputs reliably (e.g. JMH `Blackhole`) so JIT cannot elide unobserved work.

**Never** print to the console per iteration: logging I/O overwhelms the computation.

### 16.2. `get(id)` Benchmark

Separate:

- Present IDs (hits).
- Absent IDs (misses).
- Sequential IDs favoring locality.
- Uniformly random sparse IDs.
- Hot-skewed IDs queried repeatedly.
- Lookups across advancing versions.

RowStore can return an existing stored `Sensor` reference, whereas ColumnStore constructs a fresh `Sensor` record. Measure **allocation/op and GC pressure** alongside latency.

Calling SoA slow based on a single `Map` lookup can overlook ColumnStore's value on scan-heavy workloads elsewhere.

### 16.3. `snapshot()` Benchmark

Shared API, yet different internals:

- RowStore already holds its immutable `List<Sensor>`.
- ColumnStore must reconstruct the `Sensor` list from arrays.
- Both compute `Metrics` per `Snapshot` contract.
- Callers may serialize, filter, or retain snapshots long-term.

Decompose costs:

\[
T_{\text{snapshot}} =
T_{\text{materialize}}
+T_{\text{metrics}}
+T_{\text{copy/validation}}
+T_{\text{publication overhead}}.
\]

This is a conceptual decomposition model, not a claim that terms add strictly independently in every implementation.

### 16.4. `applyBatch(k)` Benchmark

Every measured invocation must supply the **current `expectedVersion`**. Passing `0` repeatedly makes iteration 1 commit while every subsequent iteration throws conflict — **no longer benchmarking valid updates**.

A proper harness should:

1. Build a valid Store.
2. Prepare distinct ID batches per step.
3. Call `applyBatch(v, batch)`.
4. Advance expected version to `v+1`.
5. Continue or reset cleanly per independent iteration.
6. Monitor commit success vs. conflict rates.
7. Include array cloning, candidate build, and CAS inside timed paths.

If resetting the Store each time, distinguish **update-only** timings from **build+update** timings.

### 16.5. Construction / Build Benchmark

Measure latency and allocations to:

- Validate input `Sensor`s.
- Copy input list.
- Construct `idToSlot`.
- Allocate primitive arrays.
- Populate columns.
- Wrap `AtomicReference` and initial state.

If production receives AoS DTOs from JSON/DB, ColumnStore pays conversion costs. If inputs arrive columnar directly from storage, build cost shifts. Reports must state **exact data shapes at the boundary**.

### 16.6. End-to-End Benchmark

If the real service runs:

```text
HTTP -> decode -> validate -> applyBatch
     -> metrics/get/snapshot -> serialize -> send response
```

array scanning is only one segment. Measure end-to-end p50/p95/p99 and throughput while profiling CPU, GC, locks, and I/O. Faster `metrics()` paired with slower JSON response serialization might yield zero SLA gain.

## 17. Memory, CPU, GC, and Measurement Limits

### 17.1. Metrics to Keep Distinct

| Metric | Question Answered |
|---|---|
| Heap used post warm-up/GC | Which objects stay live? |
| Allocation bytes/op | How many temporary objects/bytes per call? |
| Peak heap / RSS | Does it stay inside memory budgets? |
| GC count / pauses | Do collections disturb latency? |
| Process CPU time | Total CPU consumed across all threads |
| Thread CPU time | CPU spent by the specific benchmark thread |
| Wall elapsed time | How long does the caller wait? |
| Cache misses / memory bandwidth | Is performance limited by memory locality? |
| Lock contention | Are threads bottlenecked on owners/commits? |
| CAS conflicts | How many candidate builds get discarded? |
| Snapshot age / retention | Are old snapshots pinning extra RAM? |

### 17.2. Never Equate "Fewer Objects" With "Less RAM" Unmeasured

AoS incurs object headers and pointers; SoA uses primitive arrays. Total process memory still includes:

- `HashMap` `idToSlot`.
- Retained snapshots/versions.
- Array capacities and padding.
- Object headers, alignment, and compressed oops.
- Thread stacks, metaspace, and JIT code cache.
- JVM heap vs. OS process RSS.
- Transient buffers during snapshot materialization.
- GC live-set overhead.

Real footprint never reduces to a fixed formula `N × primitive bytes` across all JVMs.

### 17.3. GC Time Is Not Request Latency Percentage

GC cycles run concurrent phases alongside mutators. JVM-wide GC MXBean totals do not tell you how long individual requests paused. Correlate pause events with request traces on a unified clock to diagnose tail latency.

### 17.4. CPU Time Differs From Wall Time

A batch update can burn 20 ms of CPU while taking 50 ms wall time due to scheduling or locks. Conversely, four workers across four cores can burn 80 CPU-ms inside 25 ms wall time.

Never add multi-thread `CPU-ms` and compare directly against single-request `wall-ms` without accounting for concurrency.

### 17.5. Container and VM Limits

When running inside containers, document CPU quotas/`cpuset`, heap flags, memory limits, and potential throttling. Host CPU% differs from container quota utilization; identical benchmarks behave differently across environments.

## 18. Predicting Tradeoffs With a Cost Model

You cannot know numbers before measuring, yet you can construct an explanatory model.

### 18.1. Workload Total-Time Model

Let:

- `B`: Store build count.
- `Q`: metrics scan count.
- `G`: sparse lookup count.
- `U`: batch update count.
- `S`: full snapshot count.

A simple additive model:

\[
T_{\mathrm{total}}
\approx
B T_{\mathrm{build}}
+Q T_{\mathrm{metrics}}
+G T_{\mathrm{get}}
+U T_{\mathrm{update}}
+S T_{\mathrm{snapshot}}
+T_{\mathrm{GC/queue/other}}.
\]

Concurrent stages can overlap, so this serves as an **additive work model** rather than exact elapsed wall time.

### 18.2. Scan-Heavy Scenarios

When `Q` is large while `U` and `S` are low, ColumnStore repeatedly scanning contiguous primitives fits well. Still check:

- Does memory locality actually improve?
- Does JVM JIT already optimize the AoS loop heavily?
- Does working set fit within LLC?
- Are `enabled` branches predictable?
- Do high `disabled` ratios let sparse skips shine?
- Do unused fields pollute cache lines?
- Do exact counts/sums stay identical?

### 18.3. Snapshot-Heavy Scenarios

When every request returns a **full `Sensor` DTO list**, SoA pays record materialization every time. That cost can outweigh scan savings. Options to explore:

- Return minimal API projections only.
- Streaming/chunked serialization.
- Columnar wire formats when consumers actually support them.
- Caching immutable snapshots per version.
- Zero-copy views when ownership and lifetimes permit.
- Never omit fields needed for authorization or validation.

### 18.4. Update-Heavy Scenarios

Both RowStore and ColumnStore copy `O(N)` per nonempty batch even when updating **1 sensor**. At huge `N` and high `U`, that dominates.

Post-lab directions:

- Single-writer owner with staged read/compute/commit phases.
- Chunked copy-on-write cloning only affected chunks.
- Persistent data structures with structural sharing.
- Incremental metrics/index maintenance while preserving invariants.
- Coalescing readings into larger batches to amortize copies.
- Frame-based double buffering when latency budgets permit.

Each approach increases implementation, ownership, and concurrency testing complexity.

### 18.5. Amdahl: Fast Scans Alone Seldom Make Fast Services

**Illustrative** 200 ms request breakdown:

- Metrics scan: 20 ms.
- Decode/DB/network/serialization: 180 ms.

If a layout change speeds metrics 4×, Amdahl's sequential model yields:

\[
T_{\mathrm{new}}=180+\frac{20}{4}=185\ \mathrm{ms}.
\]

Latency drops 15 ms — **7.5%**, not 75%. Still, cutting CPU/op can relieve queueing non-linearly if CPUs were saturated; hence always measure end-to-end rather than relying on formulas alone.

## 19. Mandatory Methodology and Rigor in Benchmark Reports

A report needs fewer tables if advanced tooling is absent, yet **every reported number must trace to exact tools and reproducible conditions**.

### 19.1. Environment Log Template

```text
Date/time:                     <fill in actual>
Code revision/hash:            <commit>
JDK vendor/version:            <java -version>
OS/architecture:               <OS, x86_64/aarch64...>
CPU model/cores:               <from environment>
Container CPU quota:           <if applicable>
JVM heap/GC flags:             <from command line>
Dataset N:                     <n>
Dataset seed:                  <seed>
Enabled/alert distribution:    <distribution>
Batch size / hit rate:         <values>
Tool:                          JMH / exploratory / load test
Warm-up / forks / iterations:  <config>
Concurrent readers/writers:    <count>
Measurement unit:              ns/op, ms/op, bytes/op...
```

Placeholders exist to be filled in, not mistaken for sample results.

### 19.2. Measurements Table — Blank Until Executed

| Measurement | RowStore | ColumnStore | Unit | Notes |
|---|---|---|---|---|
| Build N=... | Not measured | Not measured | ms | Same List input |
| Metrics scan N=... | Not measured | Not measured | ns/op | Same expectations |
| Get hit | Not measured | Not measured | ns/op | ID distribution |
| Get miss | Not measured | Not measured | ns/op | Miss ratio |
| Snapshot N=... | Not measured | Not measured | ms/op | Full DTO list |
| Apply batch k=1 | Not measured | Not measured | ms/op | Valid version |
| Apply batch k=64 | Not measured | Not measured | ms/op | Same IDs |
| Allocation metrics | Not measured | Not measured | bytes/op | JFR/JMH profiler |
| Allocation snapshot | Not measured | Not measured | bytes/op | N objects? |
| Peak retained memory | Not measured | Not measured | MiB | Versions |
| p99 end-to-end | Not measured | Not measured | ms | Load model |
| Error/mismatch rate | Not measured | Not measured | % | Count/samples |

**Never replace "Not measured" with unlabelled guesses.** If you timed only `metrics()`, keep other rows "Not measured" and scope conclusions accordingly.

### 19.3. Computing Speedup Ratios Properly

If `Row metrics = 100 µs/op` and `Column metrics = 70 µs/op` in a **hypothetical example**, speedup is:

\[
\mathrm{speedup}=\frac{100}{70}\approx1.43\times.
\]

Time reduction is:

\[
\mathrm{timeReduction}
=\frac{100-70}{100}=30\%.
\]

**1.43× faster does not mean 43% lower time**. Both expressions must state identical operations, datasets, and units; noisy samples demand confidence intervals and repeat runs.

### 19.4. p95/p99 Do Not Sum Linearly

If stage A has p99 = 10 ms and DB stage B has p99 = 100 ms, request p99 is not automatically 110 ms. Measure the true end-to-end distribution across concurrent and critical paths.

### 19.5. Testable Acceptance Thresholds

Example **learner-defined criteria** (not verified SLAs):

- Correctness: **0 mismatches** across all golden and differential runs.
- Error atomicity: **100% of failure cases** preserve state/version per contract.
- Peak memory: stays within host/test caps.
- p99 latency: stays inside self-assigned budget.
- CPU/op: conclude improvement only when effect size exceeds measurement noise reproducibly.
- Maintainability: evaluate concrete complexity, invariant surface, and debuggability rather than vague aesthetics like "clean code".

## 20. Extension A: Adding ECS and Dynamic Structure

The baseline only updates temperatures without create/delete. When learning goals cover **Entity–Component–System (ECS)**, extend cleanly after existing tests PASS.

### 20.1. Moving to Component Storage

```text
Entity: SensorId + generation

Components:
  Temperature { deciC }
  AlertLimit  { deciC }
  Monitoring  { enabled }
  Location    { warehouseId }    // cold metadata

Systems:
  ReadingApplySystem
  AlertDetectionSystem
  MetricsReductionSystem
  SnapshotExportSystem
```

**Do not** maintain a second mutable `Sensor` object graph without an explicit update protocol. An ECS treats archetype/chunk storage as authoritative while `idToLocation` acts as a derived index.

### 20.2. Structural Commands Requiring New Contracts

If supporting:

```text
Create(id, limit, enabled, initialTemp)
Delete(id, expectedGeneration)
SetLimit(id, newLimit)
SetEnabled(id, bool)
ApplyReading(id, temperature)
```

you must specify:

- Duplicate Create ID: error or upsert?
- Missing Delete ID: no-op or error?
- Recreating an ID after deletion: how do handles/generations behave?
- Batch containing Create→Reading on one ID: sequential apply or reject?
- Does `SetEnabled(false)` shift metrics in the same commit?
- If `SetLimit` drops below current temperature, does alert count rise immediately?
- Does an error on the last command roll back prior structural commands?
- Do readers holding prior snapshots still see deleted entities?

Never bolt these commands onto the immutable `indexById` from the base lab unchanged.

### 20.3. Swap-Remove Must Relocate All Columns Together

```text
Before:
  ids:      [41, 7, 99, 12]
  temps:    [310, 420, 900, 201]
  limits:   [300, 400, 150, 200]
  enabled:  [T, T, F, T]
  idToSlot: 41->0, 7->1, 99->2, 12->3
```

Deleting ID 7 via swap-remove moves tail ID 12 into slot 1:

```text
After:
  ids:      [41, 12, 99]
  temps:    [310, 201, 900]
  limits:   [300, 200, 150]
  enabled:  [T, T, F]
  idToSlot: 41->0, 12->1, 99->2
```

Moving `ids` and `temps` while forgetting `limits` saddles ID 12 with ID 7's threshold of 400. Tests must verify **ID→all components**, not just sensor totals.

### 20.4. Structural Mutation Is a Phase Boundary

A safe flow:

1. Systems read versioned state for the frame.
2. Record structural requests in a command buffer.
3. Validate command ordering, IDs, and generations.
4. Compute/update components inside candidate buffers.
5. Rebuild/update indices.
6. Commit at a barrier.
7. Publish the new version.
8. Invalidate handles/views per policy.

"Fast" paths mutating arrays while readers actively scan invite subtle race conditions. Add concurrency and snapshot-lifetime tests before declaring an ECS variant equivalent.

### 20.5. Tradeoffs to Record

- Does scanning hot component columns actually run faster?
- What is the create/delete/archetype-migration cost?
- Do cache misses climb when entities fragment across chunks?
- What memory overhead do sparse indices and generations add?
- What is snapshot export cost?
- How complex are scheduler read/write dependency rules?
- Does the workload actually churn entity membership often?

ECS is rarely warranted for a fixed sensor set with two simple operations.

## 21. Extension B: SIMD and Chunk Processing

### 21.1. When Worth Testing?

`metrics()` scanning independent arrays is a plausible SIMD candidate. Yet the code uses:

- Branch `if (!enabled[i])`.
- Comparison `temperatures[i] > limits[i]`.
- Exact `long` sums.
- Masks and counters.

The JIT may partially auto-vectorize depending on JDK and CPU, yet **merely storing data in arrays guarantees nothing**. Where supported, inspect generated assembly/profiles or explore the Java Vector API **if incubator modules suit your toolchain**, backed by dedicated tests.

The core lab **does not require the Vector API**, whose support and stability vary across JDK releases.

### 21.2. Scalar Reference Before Vectorizing

Preserve the baseline contract:

```text
for i in [0, logicalCount):
  if enabled[i]:
    enabledCount += 1
    sum += temperature[i]
    if temperature[i] > limit[i]:
      alertCount += 1
```

Any SIMD/chunk variant must preserve:

- Exact `logicalCount`.
- Enabled masking.
- Strict greater-than comparison.
- Proper sign handling for negative/positive values.
- Exact aggregate outputs.
- Zero reads/writes past logical bounds.
- Zero padding entries counted as real sensors.

### 21.3. Tail Tests Across Sizes

Suppose vector width `W=8`:

| `N` | Case |
|---:|---|
| 0 | Empty path |
| 1 | Less than one vector |
| 7 | Tail of length `W−1` |
| 8 | Exactly one vector |
| 9 | One vector + tail 1 |
| 15 | Just under two vectors |
| 16 | Two full vectors |
| 17 | Two vectors + tail 1 |
| 37 | Multiple vectors + uneven tail |

If unrolling four vectors per iteration, also test `4W−1`, `4W`, and `4W+1`.

### 21.4. Guard Values and Padding

An aligned implementation might round capacity up to a multiple of vector width:

```text
logicalCount = 17
allocatedCapacity = 24

[0..16] = real sensor data
[17..23] = padding, never included in metrics
```

Never test padding solely with zeros: zero padding leaves sums unchanged while still masking broken enabled/alert count bugs. Put safe non-zero canary sentinels (within domain or distinct patterns) in tail padding to catch loops stepping past `logicalCount`.

### 21.5. SIMD Does Not Fix Concurrency Consistency

A vector load reading `temperature[]` from version 5 alongside `limits[]` concurrently modified for version 6 yields torn results regardless of perfect vector arithmetic.

Establish ownership or snapshot/version boundaries **before** vectorizing. Never drop barriers for SIMD.

### 21.6. SIMD Claims Must Be Measured

Before stating "SIMD beats scalar", verify:

- Identical inputs, masks, and `logicalCount`.
- Golden/differential PASS including `N=0` and tails.
- Documented JDK/CPU/VM flags.
- Check whether scalar code already auto-vectorized.
- End-to-end timing if conversions or exports apply.
- Allocations, memory bandwidth, and workload p95/p99.

For small `N`, setup and masking overhead can exceed scalar speed.

## 22. Extension C: Batching and Chunking to Cut Whole-Array Copies

In baseline code, updating **1 sensor** clones all `N` temperatures (ColumnStore) or copies `N` references (RowStore).

### 22.1. Partitioning Into Chunks

```text
SensorIndex:
  global idToLocation:
    41 -> (chunk=0, offset=0)
    7  -> (chunk=0, offset=1)
    ...

Chunk state:
  temperatures[0..C)
  limits[0..C)
  enabled[0..C)

Top-level State(version, ChunkReferences[])
```

When a batch touches few sensors, clone only **affected chunks**, sharing immutable references to untouched chunks.

### 22.2. Chunk-Level Invariants

- Every ID maps to exactly one `(chunk, offset)`.
- Metadata and temperature arrays share exact logical length per chunk.
- Every chunk referenced by `State(version)` belongs to that consistent snapshot.
- A batch touching two chunks must publish **atomically via one top-level State swap**.
- Chunks shared across versions **never mutate in-place** post-publication.
- The final chunk maintains its true logical length without counting padding.

### 22.3. Copy-Cost Math

With `N=1,000,000` and chunk size `C=1,024`:

- Full-cloning `int[N]` copies ~4 MB raw payload before overhead.
- If a batch edits 3 sensors in 3 distinct chunks, cloning three `int[C]` chunks copies \(3\times1024\times4=12,288\) bytes of raw temperature payload.

**This is theoretical payload arithmetic**, not a benchmark, excluding metadata, top-level references, allocations, GC, sparse indices, load factor, and workflow differences. Updates scattered across nearly every chunk lose this copy savings.

### 22.4. Batching Within a Version Cuts Overhead

When 1,000 readings arrive closely together:

- Committing 1,000 single-reading batches allocates 1,000 candidates/versions.
- Committing one batch of 1,000 (when SLAs and duplicate rules allow) amortizes copies and CAS.
- Large batches trade higher wait latency, wider failure blast radius, and higher peak memory.
- With duplicate IDs across readings, define last-write-wins, timestamps, or rejection per contract.

**Tuning batch size balances throughput, latency, and correctness** rather than picking "bigger is always better".

## 23. Extension D: Parallel Processing and Ownership

### 23.1. When Should Metrics Scans Split Across Workers?

When metrics scans saturate CPU at large `N`, partition sensors across chunks:

```text
worker 1: metrics for range [0, a)
worker 2: metrics for range [a, b)
worker 3: metrics for range [b, N)

merge:
  total = sum total_i
  enabled = sum enabled_i
  alerts = sum alerts_i
  sumTemp = sum tempSum_i
```

Because counters and sums use exact non-overflowing integers, merge results are order-independent. Switching to floating-point averages lets reduction order/FMA alter low bits, demanding a precision contract.

### 23.2. Parallelism Needs No Shared Output Writers

Each worker returns its own immutable `Metrics` or thread-local accumulator. The coordinator merges afterward and publishes one result. Workers updating a shared `long total` unsynchronized suffer lost updates.

### 23.3. Schedulers and Worker Pools Also Carry Costs

- Task dispatch and queueing.
- Thread wake-ups and context switches.
- Memory-bandwidth contention.
- False sharing across adjacent accumulators.
- Merge and barrier synchronization.
- Cancellation and timeouts.
- Error propagation.
- Thread CPU time vs. wall time.

For small `N`, parallel scans often trail single-thread execution; for huge `N`, memory-bandwidth saturation stops additional threads from scaling.

### 23.4. Testing Worker Failures

If any worker encounters invalid data or overflow, reject all outputs under all-or-nothing contracts. Never let the coordinator publish partial chunks before verifying overall success.

Never use `Thread.sleep(10)` to "wait for workers"; use `Future.get`, joins/barriers, or proper synchronization.

### 23.5. Capturing One Shared Snapshot Before Fan-Out

Every worker must receive the **exact same immutable `State_v`** or pinned version token. If each worker calls `store.snapshot()` independently mid-flight, merged metrics mix inconsistent versions.

## 24. Boundaries with I/O, Databases, and Event Streams

The pure in-memory compute pipeline forms the core. Serving real production traffic adds external boundaries:

```mermaid
flowchart TD
    A["HTTP / MQTT / queue messages"] --> B["Decode + validate schema"]
    B --> C["Normalize ID, unit, timestamp"]
    C --> D["Deduplicate / order by source sequence"]
    D --> E["Load authoritative version"]
    E --> F["Pure batch transform / candidate"]
    F --> G["Validate + atomic commit"]
    G --> H["Durable state + outbox"]
    H --> I["Publish / response / read model"]
    I --> J["Metrics, tracing, reconciliation"]
```

### 24.1. Idempotency on Re-Delivered Readings

Brokers can deliver messages twice. The demo's `applyBatch` retains neither event IDs nor durable checkpoints, so it does not guarantee exactly-once processing. Resubmitting the same batch under an **old `expectedVersion`** fails with conflict rather than behaving like an idempotent API returning the original commit receipt.

Production adds:

- Event/batch IDs and source partition/offset tracking.
- Storage-level deduplication.
- Persisting applied markers/checkpoints within the commit transaction or equivalent.
- Restart recovery paths.
- Out-of-order handling and stale-timestamp rules.
- Late arrivals, clock skew, and missing readings.

### 24.2. Multi-Process Concurrency

In-JVM `AtomicReference` cannot enforce optimistic locks across multiple service instances. With a database:

- Use transactional conditional version checks verifying affected row counts.
- Pick isolation levels guarding against write skew and lost updates.
- Design retry/backoff/idempotency carefully.
- Track conflict rates and timeouts.
- Never serve stale replica reads when commands demand the latest authoritative version.

### 24.3. Outbox and Alert Notifications

When emitting alert events downstream, never fire events prior to database commit assuming consistency holds. A standard transactional outbox:

- Persist new state and alert outbox entries within one DB transaction.
- Relay publishes after commit.
- Downstream consumers handle duplicates safely.
- Every event carries identity, version, and schema version.
- Scope any "exactly-once" claims carefully rather than assuming end-to-end magic from an outbox alone.

### 24.4. Authorization and Tenant Isolation

When sensors belong to multiple tenants/warehouses:

- Sensor IDs may be unique only within a tenant namespace.
- `get(id)` must enforce tenant authorization checks.
- Cache keys and read models must include tenant scope.
- Field projections must never drop fields needed for permission checks.
- Golden tests must prove cross-tenant sensors are never leaked.
- Scrub sensitive raw readings from shared logs.

A fast SoA scan bypassing tenant filters is **not semantically equivalent**.

## 25. Interpreting Unflattering Benchmark Outcomes

### 25.1. RowStore Wins `snapshot()`

Suppose real measurements show RowStore constructing full snapshots faster than ColumnStore. That makes **complete sense** because RowStore keeps `List<Sensor>` ready while ColumnStore allocates a fresh list of records.

Never "massage benchmarks to force SoA to win". Instead:

1. Verify identical outputs and semantics.
2. Profile allocations and object materialization.
3. Measure actual full-snapshot call share in production traffic.
4. Evaluate minimal API projections or columnar wire responses.
5. Document clearly which workloads favor RowStore.

### 25.2. ColumnStore Wins Scans Yet Loses Updates

When temperature scans speed up yet copy-on-write arrays hurt small-`k` updates:

- Evaluate larger batch coalescing if latency allows.
- Evaluate chunked copy-on-write.
- Evaluate single-writer in-place updates paired with immutable/read snapshots if ownership permits.
- Measure total throughput and p99 under realistic read/write mixes.
- Preserve versioning and atomicity contracts throughout.

That does not mean "SoA failed"; it defines **which access pattern pays which cost**.

### 25.3. Neither Backend Meets SLOs

If API p99 waits mostly on the database, speeding up CPU array scans changes little. Decompose wall time into parse/queue/compute/DB/serialize/GC using profilers and tracing before complicating memory layouts.

### 25.4. Results Flip Across Machines

Differences commonly stem from:

- CPU microarchitecture, cache hierarchy, memory bandwidth.
- JVM build and JIT flags.
- Heap sizing and GC policies.
- Container CPU quotas and thermals.
- Input sizes and distributions.
- Run ordering, warm-up, and ambient noise.

Log hardware/runtime context, repeat runs, inspect variance, and never cherry-pick a single favorable run.

### 25.5. Slower Can Still Be the Better Engineering Pick

RowStore can rightfully win despite slightly slower scans when:

- Code is simpler to review and maintain.
- Full snapshots dominate workload traffic.
- Operational complexity stays lower.
- Fewer index/column invariants can break.
- CPU scanning is not the production bottleneck.

Sound engineering balances **correctness, runtime cost, maintenance cost, testability, and future workload evolution**.

## 26. Final Report Template: Correctness and Tradeoffs

Learners can copy this **report structure** into their final submission. Fixture expectations are **hand-calculated truths**, while PASS statuses and benchmark numbers must be populated **only after actually executing tests and benchmarks**.

### 26.1. Executive Summary

```text
Project:                  Cold Sensor Batch Processing
Scope:                    Single-JVM in-memory lab
Compared approaches:      RowStore (AoS), ColumnStore (SoA)
Business metric:          threshold exceedance, enabled only
Correctness status:       <PASS/FAIL/NOT RUN>
Target workload:          <N, scans/s, lookups/s, batches/s>
Preferred design:         <Row/Column/hybrid/undecided>
Reason:                   <measured facts + complexity>
Unverified assumptions:   <list>
Rollback plan:            <how to return to baseline>
```

Never mark "PASS" solely because reference code reads cleanly; archive real run logs and verification markers.

### 26.2. Scope and Assumptions

Record key assumptions:

1. Sensors carry unique positive IDs; initial input order is preserved in snapshots.
2. Temperatures and limits are integer `deciC` within `[−400,1250]`.
3. `enabled=false` excludes aggregates while still storing temperature updates.
4. Alerts trigger strictly on `temp > limit`.
5. Batches carry distinct existing IDs applied all-or-nothing.
6. Empty valid batches leave version unchanged; nonempty valid commits bump version by 1.
7. Storage lives purely inside one JVM without crash durability.
8. Sensor membership, limits, and enabled flags remain fixed post-construction.
9. Dataset sources and concurrency parameters used in benchmarks.
10. Unverified areas: DB, serialization, auth, network, ECS structural updates, SIMD.

**Assumptions are part of the result**, not minor footnotes to skip.

### 26.3. Defining "Correct"

State at minimum:

\[
\mathrm{Rows}(v)=\mathrm{Columns}(v)
\]

across all contracted observations:

- Snapshot version.
- Sensor list in exact input order.
- Every field of every Sensor keyed by ID.
- Metrics matching the same version.
- `get` hit/miss results.
- Errors and preserved post-error state.

Byte-for-byte internal memory equality is neither needed nor desired — reshaping layout is the entire experiment.

### 26.4. Golden Results Table

| State | total | enabled | alerts | sumEnabledTempDeciC | Version |
|---|---:|---:|---:|---:|---:|
| Initial — hand-calculated | 4 | 3 | 1 | 850 | 0 |
| Post Batch A — hand-calculated | 4 | 3 | 3 | 931 | 1 |
| Post failing Batch B — must stay unchanged | 4 | 3 | 3 | 931 | 1 |

For **actual runs**, add fields:

```text
RowStore actual:          <fill post-test>
ColumnStore actual:       <fill post-test>
Status:                   <PASS/FAIL/NOT RUN>
Evidence:                 <command output / CI artifact>
```

### 26.5. Executed Test Matrix

| Test | RowStore | ColumnStore | Evidence |
|---|---|---|---|
| Initial golden | Not run | Not run | ... |
| Batch A golden | Not run | Not run | ... |
| Duplicate ID in init | Not run | Not run | ... |
| Duplicate reading IDs | Not run | Not run | ... |
| Unknown ID late in batch | Not run | Not run | ... |
| Invalid temperature | Not run | Not run | ... |
| Empty batch & version | Not run | Not run | ... |
| Old snapshot unchanged | Not run | Not run | ... |
| Negative/stale version | Not run | Not run | ... |
| Equality threshold | Not run | Not run | ... |
| Disabled update | Not run | Not run | ... |
| N=0/N=1 | Not run | Not run | ... |
| Seeded differential | Not run | Not run | ... |
| Two-writer CAS | Not run | Not run | ... |

Post-execution, fill PASS/FAIL alongside seeds, commands, and runtime details. If any case FAILS, **do not conclude the new layout preserves behavior**.

### 26.6. Performance Results (Fill With Measured Data Only)

```text
Workload ID:  <scan-heavy / lookup-heavy / mixed>
N:            <value>
Seed:         <value>
JDK & flags:  <value>
Hardware:     <value>

Operation       Row         Column      Unit    Samples
build           <...>       <...>       ms      <...>
metrics         <...>       <...>       ns/op   <...>
get-hit         <...>       <...>       ns/op   <...>
snapshot        <...>       <...>       ms/op   <...>
batch-update    <...>       <...>       ms/op   <...>
alloc           <...>       <...>       B/op    <...>
p99 API         <...>       <...>       ms      <...>

Variance/uncertainty:  <method and results>
Profiler findings:     <CPU, GC, cache, lock>
Observed regressions:  <if any>
```

### 26.7. Design Tradeoff Matrix

Claims requiring **evidence**:

| Criterion | RowStore | ColumnStore | Post-Measurement Conclusion |
|---|---|---|---|
| Code reviewability | Fewer arrays/mappings | More slot/array invariants | Cite concrete examples |
| Scan memory locality | Pointer chasing across objects | Contiguous primitives | Measure; do not guess speed |
| Sparse `get` | Returns stored `Sensor` | Map lookup + materializes `Sensor` | Measure hits and misses |
| Full `snapshot` | List already ready | Allocates fresh `Sensor` list | Measure allocations |
| Batch update | Copies list + updated records | Clones `temps` array | Measure across batch sizes |
| Snapshot lifetime | Immutable list | Private arrays + state ref | Verify with lifetime tests |
| Concurrent commits | Single-reference CAS | Single-reference CAS | Verify conflict tests |
| Structural create/delete | Unsupported | Unsupported | Document scope limit |
| SIMD pathway | May need packing | Primitive columns fit closely | Test only if warranted |
| GC / RSS | Object wrappers retained | Candidate/DTO allocations | Profile live heap/alloc |
| Maintenance | Fixed index invariant | Column ownership discipline | Assess complexity |

### 26.8. Reasoning Behind Design Selection

Illustrative phrasing **before empirical measurements exist**:

> For scan-heavy workloads with infrequent full snapshots, ColumnStore is a strong candidate to evaluate further because `metrics()` traverses contiguous primitive arrays. However, because batch updates clone the full temperatures array and `snapshot()` materializes record objects, we should adopt ColumnStore only if full benchmarks and tests confirm gains outweigh copy, GC, and maintenance costs. If workloads primarily return `Sensor` lists or DTO snapshots, RowStore may remain the better fit.

Once real numbers arrive, replace tentative phrasing with **scoped conclusions backed by evidence**, for example:

```text
For N=..., workload mix=..., JDK=...:
- metrics CPU: ...
- batch update p95: ...
- snapshot allocation: ...
- end-to-end p99: ...
- correctness test cases: ... PASS / ... FAIL
- practical choice: ...
- limitations: ...
```

Never extrapolate one machine, one seed, and one scan into "SoA always beats AoS".

### 26.9. Limitations Stated Honestly

At minimum include:

- Demo excludes databases and external messaging.
- In-JVM CAS does not enforce multi-process consistency.
- Exploratory timings lack JMH statistical controls.
- Synthetic inputs differ from real production distributions unless sampled.
- Unimplemented extensions (ECS/SIMD/serialization) remain unmeasured.
- GC, JIT, and container CPU quotas shift observed performance.
- Array immutability relies on private encapsulation and post-publish discipline.
- Lacks durability or persisted historical snapshots.

### 26.10. Next Steps

Organize clearly:

- **Required for correctness:** missing tests or open defects.
- **Required measurements before deciding:** API p99, build/snapshot allocations, lock/CAS contention.
- **Candidate optimizations if justified:** chunked COW, batch coalescing, columnar projections, caching.
- **Only when product requirements demand:** ECS membership changes, SIMD, distributed projections, event dedup.

## 27. Capstone Self-Grading Rubric

Use this **100-point** rubric for evidence-based review:

| Criterion | Weight | Mastery Criteria |
|---|---:|---|
| **Contracts & golden fixtures** | 20 | Clear schemas, units, filters, overflow, version/order rules; independent oracles |
| **Two equivalent backends** | 20 | Row/Column share identical public semantics, expose no mutable internals |
| **Correctness & failure tests** | 20 | Evidence across golden, differential, boundaries, atomicity, snapshots, CAS |
| **Methodical benchmarking** | 15 | Matched workloads, warm-up/forks, explicit units/seeds/conditions; zero fabrication |
| **Tradeoff analysis** | 15 | Quantifies scan/get/update/snapshot/build/memory/GC and complexity |
| **Reproducible report** | 10 | Explicit JDK, seeds, commands, results, limits, failures, and decision rationale |
| **Total** | **100** | |

### 27.1. Mandatory Blockers Before Completion

Regardless of score, **correctness fails** if:

- Golden expectations were generated from the optimized implementation itself.
- Two backends produce differing outputs without investigation.
- Failing batches can leave partial mutations while claimed atomic.
- Reports list predicted PASS results without real execution.
- Benchmarks compare mismatched operations.
- IDs are lost, thresholds drift, disabled filters break, or sums silently overflow.

### 27.2. Distinguishing Three Levels of Claims

**Built:** code compiles/exists with documented contracts.

**Tested in environment X:** logs, seeds, JDK details, and PASS outputs exist for stated inputs.

**Proven production-ready:** verified against real traffic, SLOs, failure recovery, security, durability, rollout/rollback, and operations — **never extrapolated from an in-memory capstone**.

### 27.3. Analyzing a Genuine FAIL Can Earn High Marks

If you discover ColumnStore skipping tail elements at `N=17`, document:

- Input `N=17` and seed.
- Expected vs. actual values and affected IDs.
- Exact loop-bound bug line.
- Fix plus regression test.
- Re-verification across `N=0,1,7,8,9,15,16,17...`
- Impact on pre/post-fix benchmark conclusions.

Honest diagnosis far surpasses hiding a FAIL or tweaking expectations to match buggy code.

## 28. Common Capstone Mistakes

| Mistake | Why Serious | Detection / Fix |
|---|---|---|
| Silently using float °C instead of integer deciC | Unit/rounding errors | Typed units and golden fixtures |
| Changing `>` to `>=` | False alerts at exact threshold | Equality boundary test |
| Dropping enabled filter | Corrupts alerts and sums | Disabled fixture |
| Treating ID as direct array slot | Breaks on sparse/reordered IDs | Fixtures like ID=41,7,99,12 |
| Skipping initial duplicate-ID checks | Silently overwrites index slots | Duplicate init fixture |
| Allowing last-write-wins on duplicate batch IDs | Breaks batch contract | Duplicate batch test |
| Mutating published candidate arrays directly | Corrupts retained snapshots | Snapshot lifetime test |
| Updating columns across separate volatiles | Readers see torn data/versions | Atomic version State reference |
| Bumping version prior to validation | Failed batch alters version | Post-error version checks |
| Overwriting blindly on stale CAS retry | Lost updates | Concurrency CAS test |
| Comparing Stores via scalar sums only | Swapped IDs can preserve sums | Full snapshot & ID lookups |
| Deriving expectations from RowStore | Both Stores share bugs silently | Independent hand golden |
| Benchmarking while tests fail | Fast wrong answers | Correctness gate |
| Timing scans only and claiming whole-app wins | Hides snapshot/update/build costs | Full operation matrix |
| Charging conversion cost to one side unevenly | Unfair comparison | Matched boundary inputs |
| Calling metrics then snapshot across versions | Version-skew mismatches | Single `Snapshot` read |
| Calling `List.copyOf` deep immutability | Nested mutable objects alias | Ownership tests |
| Using `Thread.sleep` as synchronization | Flaky race ordering | Latches/joins/atomics |
| Calling one loop trial "p99" | Lacks distribution | Multi-sample distributions |
| Ignoring GC/materialization costs | Misses true p99 driver | Allocation/GC profiling |
| Passing illustrative numbers off as real results | Misleading reporting | Label "Not measured" / assumptions |
| Adding structural edits without updating indices | Stale slots / generations | ECS ID-mapping tests |
| Testing SIMD only on multiples of width | Hides tail bugs | Test `N=W±1` |
| Fanning workers without pinning shared state | Mixed-version reductions | Shared snapshot / barriers |
| Calling single-JVM CAS a distributed lock | Overstates guarantees | Explicit failure boundaries |
| Optimizing CPU loops while DB I/O dominates | Negligible SLA effect | Tracing / CPU / GC profiling |
| Ramping traffic without rollback | Slow incident recovery | Feature flags / canaries |

### 28.1. Protocol When Any Assertion Fails

1. Halt benchmarking and performance claims immediately.
2. Record minimal failing inputs and expected output.
3. Verify expectations against spec or hand arithmetic.
4. Reproduce separately on RowStore and ColumnStore.
5. Check ID mappings, version guards, immutable aliases, and loop bounds.
6. Check for accidental cross-snapshot version skew.
7. Fix the implementation — **never weaken specs to make tests green**.
8. Add a regression test and re-run the entire suite.
9. Re-run benchmarks only after PASS if the fix touched hot paths.

### 28.2. Separating Algorithmic Bugs from Measurement Flaws

Code can be correct while benchmarks are flawed, or benchmarks solid while code computes wrong answers. Keep both axes distinct:

```text
Correctness FAIL + fast benchmark:
  Unacceptable.

Correctness PASS + unreliable benchmark:
  Correct behavior proven; performance remains undecided.

Correctness PASS + reliable benchmark:
  Sound basis for selection within measured workload.

Correctness FAIL + unreliable benchmark:
  Fix both before drawing conclusions.
```

## 29. Final Pre-Submission Checklist

### 29.1. Data and API Contracts

- [ ] Schema, units, and valid ranges tabulated.
- [ ] ID uniqueness and output ordering defined.
- [ ] Metrics formulas and strict `temp > limit` rule documented.
- [ ] `enabled=false` and readings on disabled Sensors specified.
- [ ] Error handling, duplicate-ID batches, and empty batches pinned down.
- [ ] Version increments and stale-writer conflicts defined.
- [ ] Retained snapshots guaranteed immutable.
- [ ] Zero mutable internal arrays or indices exposed via API.

### 29.2. Correctness

- [ ] Golden initial metrics (4,3,1,850) verified independently.
- [ ] Golden Batch A (4,3,3,931) verified independently.
- [ ] Full Sensor values checked per ID and order.
- [ ] Late-batch unknown ID leaves state unchanged.
- [ ] Duplicate IDs, invalid values, and boundary equality tested.
- [ ] `N=0`, `N=1`, and version checks tested.
- [ ] Disabled updates leave metrics unchanged.
- [ ] Old snapshots verified immutable across one and multiple commits.
- [ ] Seeded differential tests match across both implementations.
- [ ] Concurrent CAS conflict tests recorded with evidence.
- [ ] Zero claims of having run unexecuted/unimplemented checks.

### 29.3. Performance Evaluation

- [ ] Workload mixes described explicitly.
- [ ] Input sizes, seeds, enabled ratios, and ID distributions recorded.
- [ ] JDK, CPU, heap, GC, and container quotas recorded.
- [ ] Warm-up, forks/repeats, and measurement units stated.
- [ ] Row/Column equivalence verified prior to timing.
- [ ] Build/index and snapshot materialization costs considered.
- [ ] Batch updates timed with valid advancing expected versions.
- [ ] Allocation/GC/memory data cited if making claims about them.
- [ ] Never sum stage p99s linearly to infer API p99.
- [ ] Never substitute estimates where "Not measured" belongs.
- [ ] Speedup ratios computed with proper formulas and variance notes.

### 29.4. Reporting and Extensions

- [ ] Tradeoff matrix covers scan/get/update/snapshot/memory.
- [ ] Rationale given for picking Row, Column, hybrid, or undecided.
- [ ] Limitations and counterexample cases included.
- [ ] Failure reproduction steps, seeds, and versions preserved.
- [ ] Rollout/rollback plan documented before production integration.
- [ ] If adding ECS, ID/slot/generation and structural commits verified.
- [ ] If adding SIMD, tails/masks/`logicalCount` tested cleanly.
- [ ] If adding parallelism, workers share one immutable snapshot.
- [ ] If adding DB/queues, transactional idempotency designed.
- [ ] Report exposes no restricted sensitive data.

## 30. Advanced Follow-Up Exercises Post-Capstone

### Exercise 1 — Sweep Across Enabled Ratios

Build three datasets with 0%, 50%, and 100% enabled sensors (matching `N`, logged distinct seeds).

**Requirement:** compare Row/Column metrics, verify exact counts/sums, and test whether branch mix shifts scan latency.

**Hint:** draw conclusions only after repeated trials; 0% enabled still reports accurate `totalSensors`.

### Exercise 2 — Vary Lookup Hit/Miss Ratios

Build lookup streams at 0%, 50%, and 100% hit rates, holding op count and key distribution steady.

**Requirement:** analyze index lookup cost, DTO materialization, and `bytes/op`. Should ColumnStore `get` keep allocating records?

### Exercise 3 — Retain 10 Historical Snapshots

Call `applyBatch` 10 times, holding each `Snapshot` (or `RowState`/`ColumnVersion` in test APIs) simultaneously.

**Requirement:** verify snapshot lifetimes and measure retained heap/GC at large `N`. Avoid bypassing production visibility outside dedicated test instrumentation.

### Exercise 4 — Batch Size vs. Version Commit Cost

Apply 1,024 valid updates across three batching strategies:

- 1,024 commits of 1 reading each.
- 16 commits of 64 readings each.
- 1 commit of 1,024 readings.

**Requirement:** measure CPU, allocations, elapsed wall time, p95 batch time, and commit overhead; verify all yield identical final Sensor data (versions differ by contract).

### Exercise 5 — Chunked Copy-on-Write

Replace `temperatures.clone()` with chunk arrays of size `C=128` or `1024`.

**Requirement:** keep top-level version publication, ID mapping, and snapshot export intact; test first/middle/last chunks; measure cloned bytes and CPU.

### Exercise 6 — Full Snapshot vs. Projected Output

Compare returning full `Sensor` records against returning only `{id, temp, alert}`.

**Requirement:** evaluate materialization savings while ensuring projections never drop fields needed for authorization or contracts.

### Exercise 7 — Add `SetEnabled` Command

Add a command toggling sensor reporting. A single batch may contain both `Reading` and `SetEnabled` for one ID.

**Requirement:** define clear ordering/validation rules; metrics must match new versions; add tests for duplicate operations and partial commits.

### Exercise 8 — Swap-Remove and Generational Handles

Add `DeleteSensor`/`InsertSensor` with slot reuse. Implement `(slot,generation)` handles if needed.

**Requirement:** stale handles must never resolve to newly created Sensors; preserve snapshot ordering by domain ID and verify index consistency.

### Exercise 9 — Faulty Worker in Parallel Metrics

Split scan into 4 chunks and inject an error before worker 4 finishes.

**Requirement:** coordinator must reject the whole computation under all-or-nothing contracts; define cancellation and barrier policies.

### Exercise 10 — Vector Tail `W=8`

Create `N=7,8,9,15,16,17,37` placing an enabled alerting sensor at the very last element.

**Requirement:** prove no tail lanes drop, padding stays excluded, and exact metrics match scalar truth.

### Exercise 11 — CPU Time vs. Wall Time

Contrast a CPU-bound `metrics()` loop against an HTTP ingestion path waiting on network calls.

**Requirement:** measure CPU vs. wall elapsed (or trace) and explain why optimizing CPU loops barely moves HTTP p99 when I/O dominates.

### Exercise 12 — Adversarial Design Review

Write two competing arguments:

- "Pick ColumnStore for scan-heavy workloads."
- "Keep RowStore for snapshot-heavy workloads."

**Requirement:** each argument must state assumptions, measurements needed, correctness risks, and the threshold workload that flips the decision.

## 31. Decision Flow: How to Act on Lab Findings

```mermaid
flowchart TD
    A["Golden & differential tests"] --> B{"Correctness PASS?"}
    B -->|No| C["Fix bugs; keep reference/golden intact"]
    B -->|Yes| D["Profile and measure workload mix"]
    D --> E{"Primary hot path?"}
    E -->|Sequential scans| F["Evaluate SoA / chunks / SIMD"]
    E -->|Sparse lookups| G["Evaluate indices / access patterns"]
    E -->|Snapshot/export| H["Evaluate AoS / projected outputs"]
    E -->|Update/commit| I["Evaluate batching / COW / ownership"]
    E -->|I/O/queue/GC| J["Diagnose dependencies / pipeline"]
    F --> K["Measure full workload & tradeoffs"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Meets SLOs, memory & maintainability?"}
    L -->|No| M["Keep baseline or redesign & re-measure"]
    L -->|Yes| N["Select design & document limits/rollback"]
```

### 31.1. Never Optimize Because of a Buzzword

- **SoA** helps scan throughput; costs index sync, DTO materialization, and copy management.
- **AoS** keeps data close to domain shape; convenient for full records and snapshots.
- **ECS** organizes systems/components; adds structural-change, mapping, and scheduler complexity.
- **SIMD** scales compatible arithmetic kernels; raises tail/masking/numeric complexity.
- **Batching** amortizes per-commit overhead; raises waiting latency, blast radius, and peak RAM.
- **Concurrency** increases throughput; complicates ownership, race freedom, and commit conflicts.
- **Immutability/snapshots** simplify reasoning and safety; can raise memory pressure if over-cloned.

Pick based on **access patterns, complexity, correctness, maintenance cost, and real measurements**.

### 31.2. Even Without Benchmarks, Conclusions Must Stay Calibrated

If you lack access to a profiler or dedicated benchmark server, a solid submission still delivers:

- Contract-faithful reference code.
- A verified SoA candidate passing all implemented tests.
- Golden/boundary/differential evidence.
- A data-structure tradeoff analysis grounded in mechanics.
- A measurements table marked **"Not measured"**.
- A concrete measurement plan for an appropriate host.
- Decision: **"insufficient empirical evidence yet to deploy the optimization"**.

That is an engineering-grade conclusion so long as nothing is fabricated.

## 32. Capstone Lab Summary

This capstone guided you through a complete engineering loop:

1. **Understand the problem and data spec:** Sensor IDs, `deciC` integers, `enabled`, thresholds, and alert logic.
2. **Write independent golden expectations:** pre/post-batch metrics, ID-ordered snapshots, and boundary thresholds.
3. **Implement the AoS reference:** transparent semantics, versioned state, isolated candidate staging.
4. **Implement SoA:** primitive columns, ID index, copy-on-write temperatures, single atomic CAS publication.
5. **Prove equivalence within test scope:** golden, differential, invalid batches, snapshot lifetimes, no-ops, and CAS conflicts.
6. **Design fair workload benchmarks:** scan/get/update/snapshot/build, documented seeds/versions, proper warm-up.
7. **Evaluate tradeoffs:** CPU, allocation/GC, memory, locality, concurrency, maintainability, and conversion costs.
8. **Critique results:** if measured gains do not clear noise — or correctness remains unproven — do not prematurely rewrite architecture.
9. **Report with evidence:** configs, commands, PASS/FAIL statuses, real timings, scope conditions, and limitations.
10. **Extend responsibly when warranted:** ECS structural updates, chunked COW, SIMD, parallelism, and durable storage/CDC with matching consistency guarantees.

**Key takeaway:** Data-Oriented Programming is neither "replace every class with arrays" nor "use low-level tricks to chase microbenchmarks". Its goal is putting **explicit data contracts and clean transformations** at the center, taming uncontrolled mutation, and choosing layouts and access patterns **fitted to measured workloads**.

A truly complete capstone does more than run code. It answers:

- **By what definition is it correct?**
- **Which cases were tested, and where is the evidence?**
- **At which boundaries could it still fail?**
- **Which operations did optimization actually help, and at what cost?**
- **When is keeping the simpler baseline wiser?**
- **When rolling out to production, how will regressions be caught and rolled back?**

When your report answers those questions using **independent expectations, actual test runs, and reproducible measurements**, you have completed the capstone in the true spirit of **DATA_ORIENTED_PROGRAMMING**: **correctness is non-negotiable, performance is a hypothesis requiring proof, and every tradeoff is stated openly.**
