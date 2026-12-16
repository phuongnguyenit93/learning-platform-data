# Keeping Strongly Typed APIs While Changing Internal Representations

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **public API contracts** from **internal data representations**, understanding why preserving an API does not require freezing internal implementation details.
2. Design strongly typed Java APIs using `record`, `interface`, `Optional`, domain value types, and task-oriented methods instead of leaking `Object`, `Map<String,Object>`, or internal pointers.
3. Migrate an object-based **Array of Structures (AoS)** store to a primitive-array **Structure of Arrays (SoA)** store while preserving all observable behavior.
4. Protect **invariants, validation, identity, ordering, snapshots, and ownership** when changing layouts, adding indexes, or optimizing hot paths on the JVM.
5. Understand the boundaries of `record`, `final`, generics, `List.copyOf`, boxing, bytecode/JIT, garbage collection, and the Java Memory Model; avoid mistaking type-level immutability for deep freezing of all data.
6. Distinguish **source compatibility**, **binary compatibility**, **behavioral compatibility**, and **schema/serialization compatibility**.
7. Implement and verify two Java 17 implementations of **the same typed interface**, complete with batch updates, ID lookups, statistics scans, and regression checks.
8. Measure representation-change gains on **representative workloads**, accounting for array/index construction, allocations, GC, cache locality, memory bandwidth, and maintenance cost.

---

## 1. A Good API Never Forces Callers to Know Where Data Lives

Suppose a sensor-monitoring system calls:

```java
SensorView view = catalog.find(new SensorId("S-42"))
    .orElseThrow();
```

Callers need to know:

- `SensorId` is a valid identifier.
- `find` might not locate the sensor.
- `SensorView` provides the reading, temperature unit, enabled state, and version.
- The method enforces explicit error, access, and consistency policies.

Callers do **not** need to know whether temperatures live in:

- A `Sensor` object holding multiple fields.
- A `SensorRow[]` array.
- Columns `double[] temperatureC`, `double[] thresholdC`, and `byte[] enabled`.
- An ECS chunk/archetype.
- A direct buffer, compressed structure, or file-backed snapshot.

As the system scales from hundreds to millions of sensors, the implementation may need a different memory layout. If the public API exposed internal structures, every layout change would ripple through business logic, clients, serialization, and tests across the codebase.

**Core idea:** publish **data semantics and operations**, hide **storage mechanics**.

This aligns with **Data-Oriented Programming (DOP)**: explicit data contracts, processing separated from hidden behavior, and tightly managed mutable state. It also supports **Data-Oriented Design (DOD)**: allowing transitions from AoS to SoA, indexing, batching, or SIMD whenever real access patterns demonstrate benefits.

### 1.1. APIs and Implementations Can Evolve Independently

```mermaid
flowchart LR
    A["Application / use case"] --> B["Typed API<br/>SensorCatalog"]
    B --> C["Row-backed<br/>AoS implementation"]
    B --> D["Column-backed<br/>SoA implementation"]
    B --> E["Another implementation<br/>later"]
    C --> F["Private storage"]
    D --> G["Private primitive arrays"]
    E --> H["Private chunks/index"]
```

This diagram does not mean the API calls all three backends at runtime. Typically, the system selects **one implementation** via a factory, dependency injection, or configuration. Interface callers work strictly against **one stable contract**.

### 1.2. Strong Typing Does Not Automatically Optimize Every Task

A clean typed API can return `List<SensorView>` for interactive screens. Yet a hot loop scanning 10 million temperatures could slow down if every pass allocates 10 million `SensorView` objects.

Thus, we balance **two distinct concerns**:

1. **Domain-level API**: expressive, easy to test, safe to consume.
2. **Internal hot path**: reads only needed columns/bytes, minimal allocations, good locality.

Never compromise public contracts just to skip a couple of assignments in a loop. Instead, expose **purpose-built operations** such as `scanStatistics()` or a dedicated batch interface.

## 2. Before Changing Layout, Identify Every Part of the Contract

An "unchanged API" means something only when we know exactly which observable behaviors must remain intact.

| Contract Category | Example | Consequence if Accidentally Changed |
|---|---|---|
| **Data types** | `SensorId`, `SensorView`, `Optional<SensorView>` | Callers need casts/edits; loses static checking |
| **Units / value domain** | °C, temperature within allowed range | Wrong alerts even though code compiles |
| **Identity** | Unique IDs independent of array slots | Wrong sensor matched after reorder/compact |
| **Presence / absence** | Missing ID returns `Optional.empty()` | Turns into `null` or unexpected exception |
| **Ordering** | Listed in initialization order | Output order changes after swap-remove |
| **Batch semantics** | Validate entire batch before writing | Partial updates committed when batch fails |
| **Version / snapshot** | Version increments once per successful batch | Readers see half-written batch or stale cache |
| **Arithmetic** | Alert condition `temperature > threshold`, not `>=` | Edge alerts differ at boundary |
| **Precision / tolerance** | Floating-point results per defined policy | Regressions when reduction order changes |
| **Thread safety** | API calls synchronized per catalog instance | Data races after switching to mutable arrays |
| **Serialization** | DTO preserves field names, units, structure | Breaks JSON/DB clients |
| **Errors** | Validation failure vs. missing ID errors | Callers retry wrongly or mask bugs |

Switching from objects to primitive arrays is a **representation change**, safe only if observable behavior upholds the contract—or if any contract change is **explicitly versioned and communicated**.

### 2.1. A Contract Is More Than Method Signatures

Two implementations can share the exact same declaration:

```java
List<SensorView> snapshot();
```

yet one returns mutable objects while the other returns immutable data; one preserves order while the other scrambles it; one returns a live view while the other returns a point-in-time snapshot.

**Identical signatures do not guarantee behavioral compatibility.** The Java compiler cannot verify every business invariant.

### 2.2. Evaluate from the Consumer's Perspective, Not Just Fields

To govern an API, ask:

- Why do consumers call this method?
- Do consumers retain results across multiple frames or requests?
- Are consumers permitted to mutate returned values?
- Do consumers rely on consistent versions or timestamps across reads?
- Do consumers depend on iteration order or object identity (`==`)?
- Do consumers serialize records to JSON or transmit them over the network?
- Do consumers run within the same process/JVM?

Many bugs during layout optimization come from **inspecting only implementation code without checking how consumers use the API**.

## 3. Anti-Pattern: Exposing Internal Structures as API

### 3.1. Returning Raw Internal Arrays "To Avoid Copying"

```java
public double[] temperatures() {
    return internalTemperatures; // Leaks mutable buffer.
}
```

Any caller can now write:

```java
catalog.temperatures()[0] = Double.NaN;
```

They just bypassed validation, versioning, permissions, and the invariant aligning this column with other columns. Later, if migrating to chunked storage, you cannot even return "one single array" under the old semantics without breaking the contract.

**Never expose internal mutable arrays** unless you genuinely intend to transfer ownership and accept the consequences.

### 3.2. Exposing Dense Indexes as Business Identifiers

```java
int index = catalog.indexOf(new SensorId("S-42"));
double temperature = temperatures[index];
```

This couples callers to **internal ID → slot mapping rules**. Inserts, deletes, or sorts shift slots. Business IDs must remain independent of physical memory locations.

If a high-performance handle API is truly required, define an **explicit handle type** with clear lifecycle, generation/version checks, and invalidation rules. Never pretend an internal array slot is a permanent domain ID.

### 3.3. Returning `Map<String,Object>` for "Flexibility"

```java
Map<String, Object> reading = catalog.read("S-42");
double t = (Double) reading.get("temperature");
```

This pushes field-name and type errors from compile time to runtime. It may suit **dynamic JSON/ingress adapters**, yet should not be the default for a **core API** with a known schema.

In core code, prefer:

```java
record SensorView(
    SensorId id,
    double temperatureC,
    double thresholdC,
    boolean enabled,
    long version
) {}
```

Fields have explicit names, types, and units; refactoring catches mismatches early.

## 4. Designing Public Models: Value Types, Interfaces, and Purposeful Reads

### 4.1. Using Records as Value Carriers

Since Java 16, `record` provides a concise way to declare data carriers with components exposed via canonical constructor, accessors, `equals`, `hashCode`, and `toString`.

```java
public record SensorId(String value) {
    public SensorId {
        if (value == null ||
            value.isBlank() ||
            value.length() > 64 ||
            !value.equals(value.trim())) {
            throw new IllegalArgumentException(
                "Invalid SensorId"
            );
        }
    }
}

public record SensorView(
    SensorId id,
    double temperatureC,
    double thresholdC,
    boolean enabled,
    long version
) {}
```

These are **domain value types and DTOs**. An ID is not just an arbitrary `String`; `temperatureC` makes the °C unit explicit.

### 4.2. Records Do Not Make All Data Deeply Immutable

Records generate `final` fields, yet if a record holds a mutable array:

```java
record BadSnapshot(double[] temperatures) {}

double[] buffer = {20, 25};
BadSnapshot snapshot = new BadSnapshot(buffer);

buffer[0] = 999;
System.out.println(snapshot.temperatures()[0]); // 999
```

There is no automatic deep copy. Even if the constructor clones the array, the accessor must also defensively copy if callers must not mutate it.

```java
import java.util.Arrays;

record DefensiveSnapshot(double[] temperatures) {
    DefensiveSnapshot {
        temperatures = temperatures.clone();
    }

    @Override
    public double[] temperatures() {
        return temperatures.clone();
    }
}
```

**Trade-off:** cloning an entire array on every getter call can be expensive. On hot paths, prefer **operation/batch APIs with explicit ownership** rather than an array getter that either leaks data or clones constantly.

### 4.3. Interfaces Hide Storage Layout

A domain-level interface can expose:

```java
public interface SensorCatalog {
    Optional<SensorView> find(SensorId id);
    List<SensorView> snapshot();
    Statistics scanStatistics();
    BatchReceipt applyBatch(List<SensorUpdate> updates);
    long version();
}
```

The API focuses on *what callers accomplish*, never forcing callers to know whether data lives in `ArrayList`, `HashMap`, or `double[]`.

`find` returns `Optional` instead of `null` because "ID not found" is an expected outcome. `applyBatch` defines clear failure semantics (either throwing documented exceptions or returning a result type); pick one style and apply it consistently.

### 4.4. Preserving Strong Types with Purpose-Built Projections

If a task only needs to count sensors above threshold, it does not need `List<SensorView>`:

```java
Statistics stats = catalog.scanStatistics();
```

The implementation can scan primitive columns and return **a single result record**. This bridges **typed APIs** and **data locality**: the interface hides storage details while still supporting hot access patterns efficiently.

Avoid adding hundreds of tiny methods upfront as premature optimization. Add specialized projections only when **concrete use cases and measurements** justify them.

## 5. Moving from AoS to SoA Without Callers Knowing

Suppose there are \(N\) sensors with ID, temperature, threshold, and enabled status.

### 5.1. AoS: One Record Object per Element

```text
rows[0] -> { id=S-1, temp=31, threshold=35, enabled=true  }
rows[1] -> { id=S-2, temp=40, threshold=38, enabled=true  }
rows[2] -> { id=S-3, temp=25, threshold=30, enabled=false }
...
```

In Java, `SensorRow[]` holds **references to objects** rather than guaranteeing contiguous C-style struct layout in heap memory.

AoS advantages:

- Intuitive for reading/writing a complete entity.
- Easy to add per-record fields.
- Fewer cross-column index-alignment invariants.
- Reasonable when most operations touch most fields of a record.

Trade-off when scanning only two numeric fields: the CPU may chase references across scattered objects, depending on heap layout, JIT, and GC.

### 5.2. SoA: Each Hot Field in Its Own Column

```text
ids:       [ S-1, S-2, S-3, ... ]
temp:      [ 31,  40,  25,  ... ]  double[]
threshold: [ 35,  38,  30,  ... ]  double[]
enabled:   [  1,   1,   0,  ... ]  byte[]
```

A statistics scan reads `temp[i]`, `threshold[i]`, and `enabled[i]` sequentially without allocating a `SensorView` object per sensor.

### 5.3. Different Layouts, Identical Contract

```mermaid
flowchart LR
    C["SensorCatalog<br/>typed contract"] --> A["RowCatalog"]
    C --> B["ColumnCatalog"]
    A --> AR["SensorRow[] + index"]
    B --> BS["double[] temp<br/>double[] threshold<br/>byte[] enabled<br/>SensorId[] IDs<br/>index"]
    AR --> V["SensorView<br/>snapshot"]
    BS --> V
```

What must **stay invariant**:

- Every ID retains identical meaning.
- Identical temperature and threshold validation rules.
- Identical listing order if promised by the API.
- Identical alert rule `enabled && temp > threshold`.
- Identical missing-ID and duplicate-batch detection.
- Identical versioning and update rules.
- Callers never gain write access to internal buffers.

### 5.4. The Cost of SoA

| Potential Benefit | Trade-Offs and Risks |
|---|---|
| Contiguous numeric column scans | All columns must keep matching length and ID mapping |
| Fewer objects and indirections | Insertions, deletions, and reorders become more complex |
| Better prefetch/cache/SIMD potential | Must verify hotspots and whether compiler actually vectorizes |
| Separates hot and cold data | Must keep metadata/indexes synchronized |
| Computes aggregates without allocating millions of DTOs | Reading all fields for one ID requires gathering across columns |
| Reduces GC pressure in certain workloads | Large buffers still occupy heap/RSS and require lifecycle management |

**Never assume SoA is automatically faster.** If 90% of calls look up one ID and read all fields, or datasets are small with frequent inserts/deletes, AoS can be simpler and plenty fast.

## 6. Choosing APIs by Access Pattern Rather Than Class Structure

A sensor catalog typically has distinct access paths:

| Operation | Access Pattern | Suggested Typed API |
|---|---|---|
| View details for one ID | Sparse lookup | `Optional<SensorView> find(SensorId)` |
| Dashboard alert counts | Dense scan | `Statistics scanStatistics()` |
| Ingest device readings | Sparse keyed batch update | `BatchReceipt applyBatch(List<SensorUpdate>)` |
| Export all sensors | Full traversal producing output | `List<SensorView> snapshot()` |
| Query historical logs | I/O, time filtering | Dedicated paginated query/repository |
| Find sensors by location | Spatial / indexed query | Dedicated spatial API if required |

A **typed interface** does not force every task through `List<SensorView>`. Design APIs around **business access patterns**, decoupled from internal storage.

### 6.1. Why Not Optimize by Returning Internal Arrays?

Because `scanStatistics()` returns `Statistics`, the SoA implementation can run:

```java
for (int i = 0; i < temperatures.length; i++) {
    if (enabled[i] == 0) continue;
    ...
}
```

without allocating a `double[]` copy or letting callers read the whole array directly. If the API forced returning `double[]` for callers to sum manually, swapping layouts later would break callers and expose slot ordering.

### 6.2. Designing Specialized Typed Batch Views When Genuinely Needed

A CPU-bound system may need to process millions of data points in a batch without allocating millions of records.

Possible designs:

- Parameterized typed aggregate operations.
- A `forEachBatch` taking a consumer with strictly defined **lifetime and access rights**.
- A versioned, bounded immutable/read-only buffer view.
- A streaming cursor with sequential-only guarantees.
- A dedicated snapshot exposing read-only `DoubleBuffer`s where appropriate.

Each option expands the **public contract surface**: a view might outlive a buffer version change, a callback might trigger reentrancy, or a read-only buffer might still alias a mutable source. Never publish a "zero-copy API" before locking down ownership and lifecycle rules.

## 7. Case Study: Two Java 17 Implementations of the Same Contract

We will build a simulated catalog with these rules:

1. Every sensor has a unique `SensorId`, independent of array slots.
2. Temperatures and thresholds are in °C; illustrative valid domain is −100 to 300, inclusive.
3. Each batch update supplies an ID and a new temperature; **duplicate IDs within one batch are rejected**.
4. If a batch contains an unknown ID or invalid element, **zero updates are applied**.
5. An empty batch is a no-op and **does not increment version**.
6. A successful non-empty batch **increments version once**.
7. `find` returns `Optional`; `snapshot` returns a list in initialization order.
8. Statistics count only `enabled` sensors; an alert fires strictly when `temperatureC > thresholdC` (not equal).
9. Callers never see internal mutable arrays; methods on a catalog instance are **synchronized at the instance level**.
10. No database/network I/O, and no adding/removing sensors after construction in this example.

**Intentionally bounded scope:** this demonstrates implementation substitutability, not a production sensor platform. Network inputs need authentication, byte/rate limits, and device-specific floating-point rules. Persistence across restarts and multi-process concurrency belong at separate layers.

### 7.1. Demo File Structure

Code blocks from Sections `8` through `11` form **one file** named `TypedCatalogDemo.java`. It runs on Java 17 or newer (using `record`) with zero external dependencies.

```text
TypedCatalogDemo.java
  public class TypedCatalogDemo
    - SensorId, Definition, Reading, View, Statistics, Receipt
    - Catalog (typed interface)
    - shared validation helpers
    - RowCatalog (AoS)
    - ColumnCatalog (SoA)
    - main: contract checks
```

For step-by-step learning, the next sections present the public API first followed by the two implementations. Combine the Java blocks in order without needing extra libraries.

## 8. Declaring the Strongly Typed API and Shared Validation Logic

### 8.1. Value Types and Contract

This block starts `TypedCatalogDemo.java` and opens the top-level class; **do not close the outer class brace yet**, as subsequent sections add nested members inside it.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class TypedCatalogDemo {
    private TypedCatalogDemo() {}

    public record SensorId(String value) {
        public SensorId {
            if (value == null ||
                value.isBlank() ||
                value.length() > 64 ||
                !value.equals(value.trim())) {
                throw new IllegalArgumentException(
                    "Invalid SensorId"
                );
            }
        }
    }

    private static void checkTemperature(double celsius) {
        if (!Double.isFinite(celsius) ||
            celsius < -100.0 ||
            celsius > 300.0) {
            throw new IllegalArgumentException(
                "Temperature outside [-100, 300] C"
            );
        }
    }

    public record Definition(
        SensorId id,
        double temperatureC,
        double thresholdC,
        boolean enabled
    ) {
        public Definition {
            Objects.requireNonNull(id, "id");
            checkTemperature(temperatureC);
            checkTemperature(thresholdC);
        }
    }

    public record Reading(
        SensorId id,
        double temperatureC
    ) {
        public Reading {
            Objects.requireNonNull(id, "id");
            checkTemperature(temperatureC);
        }
    }

    public record View(
        SensorId id,
        double temperatureC,
        double thresholdC,
        boolean enabled,
        long version
    ) {}

    public record Statistics(
        long version,
        int sensorCount,
        int enabledCount,
        int alertCount,
        double sumEnabledTemperatureC
    ) {}

    public record Receipt(
        long version,
        int updatedCount
    ) {}

    public interface Catalog {
        Optional<View> find(SensorId id);
        List<View> snapshot();
        Statistics scanStatistics();
        Receipt applyBatch(List<Reading> readings);
        long version();
    }

    private record SlotChange(int slot, double temperatureC) {}

    // Validate all changes before mutating any column or row.
    private static List<SlotChange> prepareBatch(
        List<Reading> input,
        Map<SensorId, Integer> indexById
    ) {
        Objects.requireNonNull(input, "input");
        List<Reading> snapshot = List.copyOf(input);

        Set<SensorId> seen = new HashSet<>();
        List<SlotChange> changes =
            new ArrayList<>(snapshot.size());

        for (Reading reading : snapshot) {
            if (!seen.add(reading.id())) {
                throw new IllegalArgumentException(
                    "Duplicate ID in batch: " +
                    reading.id().value()
                );
            }

            Integer slot = indexById.get(reading.id());
            if (slot == null) {
                throw new NoSuchElementException(
                    "Unknown sensor: " + reading.id().value()
                );
            }

            changes.add(new SlotChange(
                slot,
                reading.temperatureC()
            ));
        }

        return changes;
    }

    private static List<Definition> checkedDefinitions(
        List<Definition> input
    ) {
        Objects.requireNonNull(input, "input");
        List<Definition> definitions = List.copyOf(input);

        Set<SensorId> seen = new HashSet<>();
        for (Definition definition : definitions) {
            if (!seen.add(definition.id())) {
                throw new IllegalArgumentException(
                    "Duplicate SensorId: " + definition.id().value()
                );
            }
        }

        return definitions;
    }
```

**Notable API design choices:**

- `SensorId` is a value object; two IDs with the same string are equal by record `equals`, not object address.
- `Definition` and `Reading` validate upon construction; JSON inputs must be parsed/validated before invoking constructors.
- `View`, `Statistics`, and `Receipt` are public value outputs with zero mutable arrays.
- `Catalog` describes **operations**, mentioning nothing about AoS, SoA, primitive arrays, or index structures.
- `prepareBatch` shares a single validation algorithm across both implementations, reducing the risk of "new backend accepts a batch the old backend rejected."
- `List.copyOf(input)` does not make a list concurrently mutated by another thread atomic. The API assumes inputs stay stable during the call or are already synchronized by callers.
- `List.copyOf` also rejects `null` elements; document that contract explicitly (throwing `NullPointerException`).

### 8.2. Why Exceptions Instead of Returning `boolean`?

The example picks a clear policy:

- `IllegalArgumentException` for out-of-domain values or duplicate IDs.
- `NoSuchElementException` for missing target IDs in a batch.
- `NullPointerException` for required non-null arguments/elements.
- `IllegalStateException` if `version` cannot increment further.
- `Optional.empty()` for `find` misses: expected read outcome, not a batch error.

Another module might use an explicit `Result<T, Error>` or sealed hierarchy. What matters is **consistency**, never altering exceptions callers rely on solely because storage layout changed.

If an API already published specific exceptions, switching to a `Result` type is a **breaking API change** requiring migration/versioning, not an "internal refactor."

## 9. AoS Implementation: One Internal `Row` Object per Sensor

This is the straightforward object-per-sensor baseline. Place this code **inside `TypedCatalogDemo`** right after Section 8's block.

```java
    private static final class RowCatalog implements Catalog {
        private static final class Row {
            final SensorId id;
            double temperatureC;
            final double thresholdC;
            final boolean enabled;

            Row(Definition definition) {
                id = definition.id();
                temperatureC = definition.temperatureC();
                thresholdC = definition.thresholdC();
                enabled = definition.enabled();
            }

            View toView(long version) {
                return new View(
                    id,
                    temperatureC,
                    thresholdC,
                    enabled,
                    version
                );
            }
        }

        private final Row[] rows;
        private final Map<SensorId, Integer> indexById;
        private long version;

        RowCatalog(List<Definition> initial) {
            List<Definition> definitions =
                checkedDefinitions(initial);

            rows = new Row[definitions.size()];
            indexById = new HashMap<>();

            for (int i = 0; i < definitions.size(); i++) {
                Definition definition = definitions.get(i);
                rows[i] = new Row(definition);
                indexById.put(definition.id(), i);
            }
        }

        @Override
        public synchronized Optional<View> find(SensorId id) {
            Objects.requireNonNull(id, "id");
            Integer slot = indexById.get(id);

            return slot == null
                ? Optional.empty()
                : Optional.of(rows[slot].toView(version));
        }

        @Override
        public synchronized List<View> snapshot() {
            List<View> views = new ArrayList<>(rows.length);

            for (Row row : rows) {
                views.add(row.toView(version));
            }

            return List.copyOf(views);
        }

        @Override
        public synchronized Statistics scanStatistics() {
            int enabledCount = 0;
            int alertCount = 0;
            double sum = 0.0;

            for (Row row : rows) {
                if (!row.enabled) continue;

                enabledCount++;
                sum += row.temperatureC;

                if (row.temperatureC > row.thresholdC) {
                    alertCount++;
                }
            }

            return new Statistics(
                version,
                rows.length,
                enabledCount,
                alertCount,
                sum
            );
        }

        @Override
        public synchronized Receipt applyBatch(
            List<Reading> readings
        ) {
            List<SlotChange> changes =
                prepareBatch(readings, indexById);

            if (changes.isEmpty()) {
                return new Receipt(version, 0);
            }
            if (version == Long.MAX_VALUE) {
                throw new IllegalStateException(
                    "Version cannot increment further"
                );
            }

            // Post-validation: no external callbacks invoked.
            for (SlotChange change : changes) {
                rows[change.slot()].temperatureC =
                    change.temperatureC();
            }

            version++;
            return new Receipt(version, changes.size());
        }

        @Override
        public synchronized long version() {
            return version;
        }
    }
```

In `RowCatalog`, `indexById` serves only keyed lookups/updates. `scanStatistics` does not hash per element; it scans `rows` in initialization order. This provides a fair baseline to compare against `ColumnCatalog`.

**Ownership protection:** `Row` is private and never returned outward. `View` is freshly created with immutable primitives and `SensorId`. Callers cannot directly mutate `Row.temperatureC`.

**Concurrency protection:** every method reading or writing state is `synchronized` on the same instance. This ensures readers cannot interleave mid-batch inside `applyBatch` on **the same Catalog object**. It does not turn in-memory updates into database transactions or synchronize separate Catalog instances.

## 10. SoA Implementation: Swapping Storage Without Changing Public Signatures

Now we replace `Row` objects with primitive columns:

- `SensorId[] ids` preserves ordering and identity.
- `double[] temperaturesC` stores temperatures updated by batches.
- `double[] thresholdsC` stores thresholds.
- `byte[] enabled` stores status as `0` or `1`.
- `Map<SensorId,Integer>` resolves slots during sparse updates.

Every public call still satisfies `Catalog` from Section 8; place this block **inside `TypedCatalogDemo`**.

```java
    private static final class ColumnCatalog implements Catalog {
        private final SensorId[] ids;
        private final double[] temperaturesC;
        private final double[] thresholdsC;
        private final byte[] enabled;
        private final Map<SensorId, Integer> indexById;
        private long version;

        ColumnCatalog(List<Definition> initial) {
            List<Definition> definitions =
                checkedDefinitions(initial);

            int n = definitions.size();
            ids = new SensorId[n];
            temperaturesC = new double[n];
            thresholdsC = new double[n];
            enabled = new byte[n];
            indexById = new HashMap<>();

            for (int i = 0; i < n; i++) {
                Definition definition = definitions.get(i);

                ids[i] = definition.id();
                temperaturesC[i] = definition.temperatureC();
                thresholdsC[i] = definition.thresholdC();
                enabled[i] = (byte) (definition.enabled() ? 1 : 0);

                indexById.put(definition.id(), i);
            }
        }

        private View viewAt(int slot) {
            return new View(
                ids[slot],
                temperaturesC[slot],
                thresholdsC[slot],
                enabled[slot] != 0,
                version
            );
        }

        @Override
        public synchronized Optional<View> find(SensorId id) {
            Objects.requireNonNull(id, "id");
            Integer slot = indexById.get(id);

            return slot == null
                ? Optional.empty()
                : Optional.of(viewAt(slot));
        }

        @Override
        public synchronized List<View> snapshot() {
            List<View> views = new ArrayList<>(ids.length);

            for (int i = 0; i < ids.length; i++) {
                views.add(viewAt(i));
            }

            return List.copyOf(views);
        }

        @Override
        public synchronized Statistics scanStatistics() {
            int enabledCount = 0;
            int alertCount = 0;
            double sum = 0.0;

            // Hot path: no View allocation, no Map.get per element.
            for (int i = 0; i < temperaturesC.length; i++) {
                if (enabled[i] == 0) continue;

                enabledCount++;
                double temperatureC = temperaturesC[i];
                sum += temperatureC;

                if (temperatureC > thresholdsC[i]) {
                    alertCount++;
                }
            }

            return new Statistics(
                version,
                ids.length,
                enabledCount,
                alertCount,
                sum
            );
        }

        @Override
        public synchronized Receipt applyBatch(
            List<Reading> readings
        ) {
            List<SlotChange> changes =
                prepareBatch(readings, indexById);

            if (changes.isEmpty()) {
                return new Receipt(version, 0);
            }
            if (version == Long.MAX_VALUE) {
                throw new IllegalStateException(
                    "Version cannot increment further"
                );
            }

            // Internal ownership: mutate only the temperature column.
            for (SlotChange change : changes) {
                temperaturesC[change.slot()] =
                    change.temperatureC();
            }

            version++;
            return new Receipt(version, changes.size());
        }

        @Override
        public synchronized long version() {
            return version;
        }
    }
```

### 10.1. What Actually Changed?

| Detail | `RowCatalog` | `ColumnCatalog` |
|---|---|---|
| Temperature storage | Field inside `Row` object | `double[] temperaturesC` |
| Threshold storage | Field inside `Row` object | `double[] thresholdsC` |
| Enabled storage | `boolean` inside `Row` | `byte[] enabled` |
| ID lookup map | `Map<SensorId,Integer>` | Same |
| Batch validation | Shared `prepareBatch` | Same |
| Versioning & local atomicity | Check then update `Row` | Check then update column |
| Reading one ID | Build `View` from `Row` | Build `View` from columns |
| Reading full snapshot | Build `View` list | Build `View` list |
| Hot statistics scan | Traverse `Row` objects | Traverse primitive arrays |
| Public interface | `Catalog` | **Unchanged** |

We did **not turn every API into `double[]`**. We changed **only the internal storage representation** and gave the scan path a specialized loop.

### 10.2. New Invariants Introduced by SoA

The Row implementation had minimal cross-column risk. The Column implementation must maintain:

\[
|ids|=|temperaturesC|=|thresholdsC|=|enabled|=N.
\]

For every slot \(i\) in `[0, N)`:

\[
indexById.get(ids[i])=i.
\]

And `ids[i]` identifies **the exact same sensor** for the temperature, threshold, and enabled state at index `i`.

If deletions are added later via `swap-remove`, moving the last element into the deleted slot must update **all columns and the Map together**; swapping only `temperaturesC` would pair sensor A's temperature with sensor B's threshold.

The demo intentionally **omits post-construction creates/deletes** to focus on swapping representations behind a stable contract. Adding/removing sensors changes **API semantics and storage costs**, requiring dedicated design.

### 10.3. Why `byte[]` Instead of `boolean[]`?

`boolean[]` can also store enabled flags. `byte[]` expresses 0/1 markers explicitly with 8-bit element semantics, convenient when interoperating with certain binary/columnar formats. Still:

- Never deduce exact heap object/array header layout from payload bytes alone.
- A bitset can save more space when \(N\) is huge, at the cost of bit operations.
- `enabled[i] != 0` vs. `enabled[i] == 1` behave differently if a buffer ever receives `2`; the demo assigns only 0/1 and keeps the buffer private.
- Benchmark per workload rather than assuming `byte[]` always beats `boolean[]`.

## 11. Completing the Demo: Typed Factories and Equivalence Checks

This final code block belongs inside `TypedCatalogDemo` and closes the class with the final `}`.

```java
    public static Catalog rowCatalog(List<Definition> definitions) {
        return new RowCatalog(definitions);
    }

    public static Catalog columnCatalog(List<Definition> definitions) {
        return new ColumnCatalog(definitions);
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void requireEquivalent(
        Catalog left,
        Catalog right
    ) {
        require(
            left.version() == right.version(),
            "Versions differ"
        );
        require(
            left.snapshot().equals(right.snapshot()),
            "Snapshots differ"
        );
        require(
            left.scanStatistics().equals(
                right.scanStatistics()
            ),
            "Statistics differ"
        );
    }

    public static void main(String[] args) {
        SensorId a = new SensorId("S-1");
        SensorId b = new SensorId("S-2");
        SensorId c = new SensorId("S-3");

        List<Definition> initial = List.of(
            new Definition(a, 31, 35, true),
            new Definition(b, 40, 38, true),
            new Definition(c, 41, 40, false)
        );

        Catalog rows = rowCatalog(initial);
        Catalog columns = columnCatalog(initial);

        requireEquivalent(rows, columns);

        List<View> oldSnapshot = rows.snapshot();
        require(
            rows.scanStatistics().alertCount() == 1,
            "Initially only S-2 should alert"
        );

        List<Reading> updates = List.of(
            new Reading(a, 37),
            new Reading(b, 36)
        );

        Receipt receiptA = rows.applyBatch(updates);
        Receipt receiptB = columns.applyBatch(updates);

        require(
            receiptA.equals(receiptB),
            "Receipts differ between backends"
        );
        requireEquivalent(rows, columns);

        require(
            rows.scanStatistics().alertCount() == 1,
            "After update only S-1 should alert"
        );
        require(
            rows.find(a).orElseThrow().temperatureC() == 37,
            "ID lookup returned wrong value"
        );
        require(
            oldSnapshot.get(0).temperatureC() == 31,
            "Old snapshot was mutated"
        );
        require(
            rows.applyBatch(List.of()).version() == 1,
            "Empty batch must preserve version"
        );

        List<View> beforeFailedBatch = rows.snapshot();
        long versionBefore = rows.version();

        try {
            rows.applyBatch(List.of(
                new Reading(a, 50),
                new Reading(new SensorId("missing"), 20)
            ));

            throw new AssertionError(
                "Batch with unknown ID must be rejected"
            );
        } catch (NoSuchElementException expected) {
            // Contract: never commit a partial batch.
        }

        require(
            rows.version() == versionBefore,
            "Version changed despite failed batch"
        );
        require(
            rows.snapshot().equals(beforeFailedBatch),
            "State changed despite failed batch"
        );

        require(
            rows.find(new SensorId("missing")).isEmpty(),
            "Missing find must return Optional.empty"
        );

        System.out.println("Typed API conformance: PASS");
        System.out.println(columns.scanStatistics());
    }
}
```

### 11.1. Running the Demo

Place the Java blocks from Sections 8, 9, 10, and 11 sequentially into `TypedCatalogDemo.java`, then in a JDK 17+ environment:

```bash
javac --release 17 TypedCatalogDemo.java
java TypedCatalogDemo
```

This lesson **does not claim to have run** compilation or tests on your machine. Commands are provided for self-verification.

### 11.2. Why Compare Using Record `equals`?

`View` and `Statistics` are Java records with value fields, so comparing via `equals` checks **published content** rather than object address.

`Double.equals` and default record floating-point semantics have nuances: `NaN` and signed zero require explicit rules if inputs permit them; the demo rejects `NaN`/`Infinity` during validation. If later introducing a parallel reduction with a different accumulation order, `sumEnabledTemperatureC` could differ in low-order bits while staying within business tolerance.

**Equivalence checks must follow the contract**, rather than picking an arbitrary comparison rule and treating it as domain truth.

### 11.3. Failed Batches Must Not Cause Partial Updates

For batch `[S-1 → 50, missing → 20]`, flawed code might update `S-1` before noticing the missing ID. Both implementations run `prepareBatch` prior to mutating state, so failure occurs in the **validate/resolve** phase. This ensures atomicity **within a single synchronized JVM object**, not across databases or exactly-once external publishing.

### 11.4. What This Demo Test Does Not Prove

- That both backends have equal speed.
- Zero bugs under arbitrary random inputs.
- That storage can swap while readers hold live buffers.
- That an arbitrary implementation is automatically thread-safe.
- That `View` JSON serialization stays identical across all framework versions.
- That database transactions share identical semantics.

Add property-based tests, integration tests, profiling, and load measurements.

## 12. The Value of "Strong Typing" on the JVM: What Does the Compiler Help With?

### 12.1. Compile-Time Type Checking

`Catalog` declares `find(SensorId)`. If a caller passes a `String`:

```java
// Fails to compile without a String overload:
catalog.find("S-1");
```

Mistakes are caught early. With `Map<String,Object>`, a caller can mistype a key or cast to the wrong type without the compiler noticing.

### 12.2. Generics Use Type Erasure

`List<View>` is generic in source code, yet Java generics primarily rely on **type erasure** in bytecode. Implications:

- Generics do not automatically eliminate boxing or object allocations.
- You cannot write `new T[100]` as a direct primitive array.
- Changing generic signatures might leave bytecode descriptors compatible while breaking **source compilation** or causing runtime `ClassCastException`s.
- Raw types and unchecked casts defeat type guarantees.

```java
// Anti-example: raw type bypasses generic checks.
List raw = new ArrayList();
raw.add("not a View");

// Unsafe: bad cast surfaces later when reading.
List<TypedCatalogDemo.View> views = raw;
```

**Never use unchecked casts to papering over layout boundaries.** If data arrives from dynamic schemas, parse it into domain types in an adapter.

### 12.3. `List<Double>` Differs from `double[]`

With one million values:

- `List<Double>` may hold references to `Double` objects; boxing and JIT behavior determine actual overhead.
- `double[]` holds indexed primitive values, enabling uniform numeric scans and generally reducing indirection.
- Both remain subject to bounds checks, GC, caches, and JIT.

Changing a public API from `List<Double>` to `double[]` **is not a pure implementation change**. It alters return types, mutability, nullability, and lifecycle. Keep arrays **private** or design dedicated typed batch views.

### 12.4. `var` Remains Statically Typed

`var` performs local-variable type inference, not dynamic typing:

```java
var catalog = TypedCatalogDemo.columnCatalog(initial);
// Compiler still knows the static type is TypedCatalogDemo.Catalog.
```

Strong typing comes from **declared contracts and domain types**, not how many times a type name is spelled out.

### 12.5. Sealed Types and Result Types

For domain states with a closed set of variants, Java 17 supports sealed types:

```java
sealed interface LookupResult
    permits Found, Missing {}

record Found(String id, double temperatureC)
    implements LookupResult {}

record Missing(String id)
    implements LookupResult {}
```

A closed result hierarchy beats magic `"status"` strings. Still, do not replace every `Optional<T>` with a sealed hierarchy when the use case is simply "present or absent."

## 13. Java Memory Model: New Layouts Still Need Proper Synchronization

When converting `Row` objects to primitive arrays, testing single-threaded equivalence is never enough.

### 13.1. What Does `synchronized` Protect in the Demo?

`find`, `snapshot`, `scanStatistics`, `applyBatch`, and `version` are all `synchronized` on **the same instance**:

- One thread holds the instance monitor while executing any of those methods.
- Unlocking and subsequent locking on the same monitor establish a **happens-before** relationship under the Java Memory Model.
- Readers using the API observe all writes committed by prior synchronized calls.
- `scanStatistics` cannot interleave with `applyBatch`'s commit loop on the same instance.

Even though `ColumnCatalog` holds multiple mutable arrays, callers observe consistent states **as long as all valid access goes through the synchronized API**.

### 13.2. `volatile` on `version` Alone Is Insufficient

`volatile long version` provides visibility, yet does not turn **a multi-column update sequence** into an atomic transaction for unsynchronized readers.

```text
Writer:
  temperature[0] = 30
  temperature[1] = 31
  version = 12

Unsynchronized reader:
  reads temperature[0]
  reads temperature[1]
  reads version
```

Readers can observe torn values without a proper snapshot protocol. Use owner locks, immutable snapshots/copy-on-write, a proven versioned-read protocol, or dedicated concurrent structures.

### 13.3. `final` Does Not Forbid Mutation Behind a Reference

```java
final double[] temperatures = {10, 20};
temperatures[0] = 30; // Legal.
```

`final` prevents reassigning the field/reference in Java; it does not freeze array contents. Several other APIs are similarly misunderstood:

- `Collections.unmodifiableList(list)` blocks writes through the view, yet the underlying list can still mutate.
- `List.copyOf(list)` creates an unmodifiable list, yet only copies membership references.
- `record` creates `final` fields, yet a record containing mutable arrays/maps still aliases them.
- `AtomicInteger` on one field does not protect cross-field invariants.
- `ConcurrentHashMap` does not make bulk updates across multiple collections atomic.

### 13.4. Snapshots Across Storage Mutations

If a request holds a `List<View>` returned by `snapshot`, subsequent updates must never **silently mutate** that old snapshot. The demo creates fresh records with immutable fields, upholding snapshot semantics.

Conversely, calling `snapshot()` over millions of sensors allocates many objects/GC work. When needed, add projections, pagination, or lifetime-bounded batch views—never return writable internal arrays from getters.

## 14. API Compatibility Has at Least Four Layers

### 14.1. Source Compatibility

Can existing clients **recompile** cleanly against the new API?

Changing `Optional<View> find(SensorId)` to a `View find(SensorId)` returning `null` breaks source compatibility and "not found" semantics. Changing generic bounds, overloads, visibility, or checked exceptions can also break source callers.

### 14.2. Binary Compatibility

Can already-compiled `.class`/`.jar` clients run against the new library? The JVM links methods by descriptor and class/interface types. Changing public signatures can trigger `NoSuchMethodError`, `AbstractMethodError`, or `IncompatibleClassChangeError` at runtime.

Changing `private Row[]` to `private double[]` **normally preserves binary compatibility** when public descriptors remain intact, though frameworks relying on reflection, serialization, or bytecode weaving still need integration tests.

### 14.3. Behavioral Compatibility

Two builds may compile cleanly while behaving differently:

- `find` used to return `Optional.empty()`, now throws.
- `snapshot` used to preserve initialization order, now iterates in `HashMap` order.
- Batches used to be all-or-nothing, now leave partial writes on failure.
- Alert thresholds used `>`, now use `>=`.
- `version` incremented once per batch, now increments per reading.
- Old snapshots became live views.
- Reduction reordered floating-point additions beyond contract tolerance.

These bugs are **harder to spot than compile errors** because code keeps running.

### 14.4. Schema / Serialization Compatibility

A Java record is not automatically a public JSON schema. Adapters and frameworks map records to JSON, Avro, Protobuf, JDBC, or caches using their own rules.

```json
{
  "sensorId": "S-42",
  "temperatureC": 37.5,
  "thresholdC": 40.0,
  "enabled": true,
  "version": 12
}
```

Renaming a field to unitless `temperature` breaks JSON clients even if Java's `Catalog` interface stayed identical. Use typed DTOs/mappers at boundaries and run schema tests between producers and consumers.

### 14.5. Compatibility Matrix

| Change | Source | Binary | Behavioral | Schema |
|---|---|---|---|---|
| `private Row[]` → `private double[]` | Usually preserved | Usually preserved | **Must test** | Usually no direct impact |
| `Optional<View>` → `View` | Breaks | Can break | Breaks absence semantics | Adapter-dependent |
| Changing `snapshot()` order | May preserve | May preserve | **Can break** | Can alter serialized outputs |
| Renaming JSON field | Java may preserve | Java may preserve | Clients see mismatch | **Breaks** unless versioned |
| Adding public component to `View` record | Old constructors/patterns can break | Canonical constructor changes | `equals` & `toString` change | Can break |
| Adding abstract method to interface | Old source impls miss method | Runtime errors on invocation | Runtime-dependent | Not necessarily |
| Adding `default` method | Less disruptive, check conflicts | Test existing impls | May add semantics | Does not change automatically |
| Changing public `int` → `long` | Callers may need edits | Descriptor changes | Value domain changes | May change |

Never deduce detailed binary compatibility solely from a summary table; verify exact APIs, bytecode, Java version, and real consumers.

## 15. Records Are Convenient, Yet Public APIs Must Still Be Maintained

### 15.1. Record Components Are Part of the Public Contract

```java
public record TemperatureReading(
    SensorId id,
    double temperatureC
) {}
```

Callers may depend on the constructor, accessors, `equals`, `hashCode`, record reflection, and serialization. Adding an `observedAt` component changes constructor arity and value equality. **Never treat that as a private layout change.**

### 15.2. When DTOs Need Easier Evolution

Consider:

- Interfaces with stable accessors/operations and private implementations.
- Immutable classes with builders/factories supporting explicit defaults.
- Versioned DTOs at HTTP/messaging boundaries.
- Request objects with optional fields and explicit missing/default policies.

No technique waives versioning responsibilities. You do not need to revert the entire core to `Map<String,Object>` just for "flexibility."

### 15.3. Identity and Equality Differ

`record` suits value objects like `SensorId` or `View` where value equality is desired. Yet a sensor keeps the same `SensorId` even when temperature changes; an old `View` differing from a new `View` **does not mean two different physical devices**.

- Use `SensorId` for identity.
- Use `View` for a versioned value snapshot.
- Never use array indexes or `System.identityHashCode` as business IDs.

## 16. Serialization and Off-Heap Boundaries

### 16.1. Private Layout Is Not a Persistent Schema

If a system serializes raw internal Java object graphs and later changes layouts, old stored data becomes unreadable. Durable storage formats should define:

- Schema and version.
- Units and value domains.
- Rules for optional, missing, and default fields.
- Data size and integrity validation.
- Migration from older versions.
- Round-trip and compatibility tests.

Never serialize internal Row/SoA memory bytes directly as a long-term contract without an explicitly designed format.

### 16.2. `ByteBuffer` and Direct Memory

An implementation may use `ByteBuffer.allocateDirect(...)` or JDK-appropriate native memory APIs to trim copies at I/O boundaries. You must specify:

- Endianness.
- Alignment, offsets, and field widths.
- Valid read/write bounds.
- Ownership and cleanup lifecycles.
- Thread confinement and snapshot publication.
- Logical count vs. physical capacity.
- Resizing or buffer reuse while readers remain active.

`asReadOnlyBuffer()` blocks writes **through that view**, yet still exposes writes made through writable aliases sharing the same backing storage. It is **not an immutable snapshot**.

### 16.3. Native Memory APIs Depend on JDK Version

Off-heap / Foreign Function & Memory APIs evolved across JDK releases. Exact syntax, preview vs. final status, and lifetime rules depend on the target JDK. This lesson uses **Java 17 + primitive heap arrays** to stay focused on contracts without native dependencies.

### 16.4. Zero-Copy Has Its Own Costs

Avoiding copies can cut bandwidth and GC, yet increases risks:

- Writer mutates source while consumer reads.
- Buffer gets reused before async work finishes.
- Consumer retains a view past the backing memory's lifetime.
- Byte order or layout mismatches schema.
- Ownership and synchronization complexity outweighs copy costs.

A small defensive copy at a typed API boundary is often wiser than a fragile zero-copy interface.

## 17. JVM Runtime: Do Not Confuse Data Types with Physical Layout

### 17.1. The JVM Can Optimize Objects, Without Guarantees

The JIT may inline, apply escape analysis, or scalar-replace under suitable conditions. GC may relocate objects. Never assert:

- All records live on the stack.
- All `Row` allocations are eliminated.
- `SensorRow[]` stores contiguous C-style structs.
- Records automatically emit SIMD.
- Using `double[]` guarantees every loop vectorizes.
- A laptop microbenchmark reflects production performance.

Verify these on your exact VM, flags, and workloads.

### 17.2. Object Layout Depends on Configuration

Object size on HotSpot depends on headers, alignment, reference encoding, field types, GC, and architecture. Never budget production capacity from a rule like "Row is always 24 bytes" without measuring.

### 17.3. SoA Payload Is Easy to Estimate, Yet Is Not RSS

With \(N\) sensors:

- `double[] temperaturesC`: \(8N\) payload bytes.
- `double[] thresholdsC`: \(8N\) payload bytes.
- `byte[] enabled`: \(N\) payload bytes.

\[
8N+8N+N=17N\text{ bytes}.
\]

For \(N=200,000\), these three columns hold ~**3,400,000 bytes (3.4 MB decimal) of payload**. This excludes `SensorId[]`, `String`s, `Map`, headers, alignment, DTO snapshots, batch buffers, heap/GC overhead, and JVM metadata. Never equate RSS with `17N`.

### 17.4. Measure Along Real Access Paths

SoA's `scanStatistics()` reads only hot columns. If `Row` carried huge cold metadata, SoA avoids touching it during scans.

However, `find(ID)` reading every field of one record can favor AoS; frequent inserts/deletes make SoA harder to manage. **Choose layouts based on read/scan/update ratios and empirical data**, not the slogan "SoA is always faster."

## 18. Hot-Path Methods: Keeping Typed APIs While Avoiding Materializing Every Object

To scan \(N\) sensors every second, calling `snapshot()` and counting alerts allocates \(N\) `View` records:

```java
long alerts = catalog.snapshot().stream()
    .filter(View::enabled)
    .filter(v -> v.temperatureC() > v.thresholdC())
    .count();
```

This is logically right, yet **repeatedly converts internal storage into DTOs** on every scan. `ColumnCatalog.scanStatistics()` reads primitive arrays and allocates **one** `Statistics` at the end.

### 18.1. You Do Not Need Per-Element Getters

A good typed API brings operations **close to the data**:

```java
Statistics stats = catalog.scanStatistics();
```

That does not mean stuffing all business logic into storage classes. Distinguish:

- **Generic data scans** over columns, like contracted count/min/max/sum.
- **Business rules** like authorization, order placement, alert dispatch, and transactions.
- **I/O** like SQL, HTTP, Kafka, and files with their own timeouts and failure boundaries.

A pure scan can take a strategy/function invoked internally without leaking buffers. Never invoke an unpredictable I/O callback inside a locked scan loop and call it an optimization.

### 18.2. Should You Expose Public Iterators or Streams?

An API:

```java
Stream<View> stream();
```

looks convenient, yet requires specifying:

- Does the stream read a **stable snapshot** or live state?
- Must callers close resources afterward?
- Can `.parallel()` run thread-safely?
- If a consumer short-circuits, when are buffers/locks released?
- Does it allocate per-element DTOs or expose references into mutable buffers?
- Is traversal order guaranteed?

Returning a stream directly over mutable storage without clear snapshot/ownership invites lifetime bugs. **Pagination or immutable snapshots** are easier to maintain at the cost of allocation. For genuine hot paths, design specialized typed batch accessors with explicit versioning and ownership.

### 18.3. Lifetime-Bounded Typed Batch Views

Example specialized API for trusted internal callers:

```java
interface SensorBatchReader extends AutoCloseable {
    int size();
    SensorId idAt(int position);
    double temperatureCAt(int position);
    double thresholdCAt(int position);
    boolean enabledAt(int position);
    long version();

    @Override
    void close();
}
```

This is an **interface proposal**, not implemented in the demo. Even with typed methods, exposing `position` adds contract obligations:

- Indexes are valid only within the **reader's lifetime**.
- The reader may need to hold a snapshot or lock.
- Positions must never be retained as business IDs.
- Iterators/buffers must not be used after `close()`.
- If chunked storage is adopted later, accessors must preserve identical semantics.

**Strong typing must pair with clear lifecycles.** Having `double` and `int` in method signatures is not enough.

### 18.4. Batch APIs vs. Entity APIs

| Task | Better-Fitting API | Reason |
|---|---|---|
| Single-sensor screen | `find(SensorId)` | Sparse lookup, clear value |
| Catalog-wide statistics | `scanStatistics()` | Avoids allocating millions of `View`s |
| Multi-row JSON export | Streaming/paginated DTOs | Bounds memory |
| Independent CPU-bound math | Ownership-bounded typed batch/chunk | Locality, low allocation |
| Updating 50 IDs | `applyBatch(List<Reading>)` | Validates all IDs, commits atomically |
| Multi-table transaction | Typed repository/use case | Storage atomicity |
| Schemaless dynamic data | Parse/adapter then convert | Keeps core free of raw Maps |

## 19. Separating Cold Data from Scan Paths Without Breaking APIs

Suppose originally each `Row` also held:

```java
record SensorMetadata(
    String displayName,
    String building,
    String installationNote
) {}
```

`scanStatistics()` never needs this metadata. A refactored implementation can split:

```text
Hot:
  temperaturesC[], thresholdsC[], enabled[]

Cold:
  metadataById: Map<SensorId, SensorMetadata>

Lookup:
  indexById: Map<SensorId, Integer>
  ids[]
```

When `find(id)` is called, an adapter assembles the needed fields into a typed DTO. When statistics run, metadata is untouched.

However, if the public `View` DTO already contained `displayName`, you cannot drop the field and call it "just a new layout." The API must still return accurate values or publish a versioned projection.

### 19.1. Costs of Multiple Representations

Sometimes one fact appears in two indexes to serve two access patterns:

- `Map<ID,slot>` serves sparse updates.
- `double[]` serves dense scans.
- `Map<ID,Metadata>` serves detail lookups.

This is not "pointless duplication" if each index has a clear role and single source of truth. Still, you must:

- Designate a **canonical source of truth**.
- Update/delete both in lockstep at the same version.
- Never allow two mutable copies to drift independently without a protocol.
- Support rebuilding derived indexes after loading or crashes.
- Account for peak RAM while multiple representations coexist.

### 19.2. Index Maintenance on Structural Edits

If sensor deletion is supported:

```text
ids:        [A, B, C, D]
temps:      [1, 2, 3, 4]
indexById:  A→0, B→1, C→2, D→3
```

Swap-removing B with D:

```text
ids:        [A, D, C]
temps:      [1, 4, 3]
indexById:  A→0, D→1, C→2
```

Forgetting to swap another column, or leaving D's index as `3`, pairs data with **the wrong ID**. That is why storage belongs inside one owning component rather than letting external callers manipulate arrays and Maps directly.

## 20. Benchmarking: Change Representations on Evidence, Not Slogans

### 20.1. A Falsifiable Hypothesis

For example:

> "Scanning 200,000 sensors per second is dominated by scattered object reads and DTO allocations. Switching to primitive columns and direct scans can reduce CPU time and GC without exceeding our peak RSS budget."

This hypothesis requires **before-and-after empirical measurements**, not the blanket claim "primitive arrays are always faster."

### 20.2. Separating Three Cost Terms

Let:

- \(T_b\): time to build representation/indexes.
- \(T_q\): time for one query/scan.
- \(Q\): number of scans across the representation's lifetime.

Simplified total model:

\[
T_{\mathrm{total}} = T_b + Q \cdot T_q + T_{\mathrm{updates}}.
\]

Building SoA once and scanning thousands of times amortizes build cost. Parsing a small list per request, building SoA, and scanning once can make `T_b` exceed any `T_q` savings.

### 20.3. Illustrative Break-Even Calculation

Suppose:

| Component | AoS | SoA |
|---|---:|---:|
| Build data/index | 5 ms | 18 ms |
| Single scan | 2 ms | 0.8 ms |
| Batch updates | Omitted in example | Omitted in example |

SoA wins when:

\[
18+0.8Q < 5+2Q
\Rightarrow 13 < 1.2Q
\Rightarrow Q>10.83.
\]

Since \(Q\) is an integer, this model suggests SoA achieves lower total time from **11 scans onward**.

**These are illustrative numbers to teach decision modeling**, not executed benchmarks. Real `T_q` depends on `N`, caches, JIT, heap, and concurrency; updates, snapshot exports, and GC must also be measured.

### 20.4. JMH: Java Benchmark Harness with Prepared Data

JMH handles warm-up, forks, and measurement control. The code below **requires JMH dependencies and build configuration** and will not compile on a bare JDK alone.

```java
import java.util.ArrayList;
import java.util.List;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class CatalogLayoutBenchmark {
    @Param({"100", "10000", "200000"})
    public int count;

    private TypedCatalogDemo.Catalog rows;
    private TypedCatalogDemo.Catalog columns;

    @Setup
    public void setup() {
        List<TypedCatalogDemo.Definition> definitions =
            new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            definitions.add(
                new TypedCatalogDemo.Definition(
                    new TypedCatalogDemo.SensorId("S-" + i),
                    20 + (i % 40),
                    50,
                    i % 3 != 0
                )
            );
        }

        rows = TypedCatalogDemo.rowCatalog(definitions);
        columns = TypedCatalogDemo.columnCatalog(definitions);
    }

    @Benchmark
    public TypedCatalogDemo.Statistics rowScan() {
        return rows.scanStatistics();
    }

    @Benchmark
    public TypedCatalogDemo.Statistics columnScan() {
        return columns.scanStatistics();
    }
}
```

### 20.5. Interpreting Benchmark Results in Context

- `@Setup` builds both catalogs **outside the timed scan**. This tests scanning pre-populated data, **not build + scan combined**.
- `Scope.Thread` gives each JMH thread private state, avoiding cross-thread contention; production may have multiple requests hitting **one shared catalog**. Contention requires a separate benchmark.
- Both methods return `Statistics` so the harness consumes results.
- `scanStatistics()` still uses `synchronized`, so both implementations pay monitor overhead.
- Input data must share the **exact same distribution** for fairness.
- Run sufficient warm-up/measurement iterations, independent forks, and sizes exceeding CPU caches.
- To measure snapshot DTO cost, benchmark `snapshot()`; to measure lookups, benchmark `find()` with matching hit/miss ratios.
- JMH microbenchmarks never replace end-to-end load tests when requests involve DBs, networks, and serialization.

### 20.6. Metrics to Track

| Metric | Question |
|---|---|
| **CPU time / operation** | Does the new layout cut real compute time? |
| **Allocation rate** | Did intermediate object/array churn drop? |
| **GC pauses / frequency** | Did collector pressure decline? |
| **Peak heap/RSS** | How much RAM do columns, indexes, and snapshots use together? |
| **Memory bandwidth / cache misses** | Does the scan path benefit from locality? |
| **Lookup p50/p95** | Did `Map` lookups and `View` assembly slow down? |
| **Batch update cost** | Are validation, dedup, lookup, and commit fast enough? |
| **Tail latency under concurrency** | Do locks, GC, or request bursts hurt p99? |
| **Correctness** | Are outputs, ordering, versions, and error semantics preserved? |
| **Build/migration cost** | Does representation conversion pay off? |

### 20.7. Never "Speed Up" by Skipping Work

An SoA benchmark skipping `enabled=false` sensors is fair if AoS skips them too. However, if the SoA version skips batch validation, versioning, or unknown-ID errors, any speedup comes from **doing less work**.

**Benchmarks are meaningful only after passing contract tests.**

## 21. Safely Rolling Out a Layout Change in a Live System

### 21.1. Step 1 — Capture the Existing Contract

Document:

- Public interfaces/classes, constructors/factories, exceptions.
- Value domains, units, absent/null semantics.
- Result ordering, identity, and equality.
- Snapshot vs. live view, versioning.
- Thread safety and ownership.
- JSON/database/message schemas.
- Supported edge-case inputs.

A test suite codifying observable behavior is a **migration asset**, not merely tests for the legacy implementation.

### 21.2. Step 2 — Introduce a Typed Adapter Before Swapping Storage

If existing code directly reads:

```java
legacySensorList.get(index).temperatureC;
```

first introduce a `SensorCatalog` adapter **backed by the legacy implementation**, and migrate consumers onto the typed API. Once callers no longer touch raw fields or slots, swap the backend safely.

```mermaid
flowchart LR
    A["Legacy consumers"] --> B["Typed Catalog API"]
    B --> C["Legacy Row backend"]
    B --> D["New Column backend"]
    C --> T["Contract test suite"]
    D --> T
```

There is no need to rewrite hundreds of consumers and storage simultaneously in one giant change. Each step has its own verification scope.

### 21.3. Step 3 — Run Shared Contract Tests

Run the exact same suite with **identical inputs and expectations** against:

- `RowCatalog`.
- `ColumnCatalog`.
- Any future backend.

Use a `Supplier<Catalog>` factory to reuse all tests cleanly. Test far more than happy-path requests.

### 21.4. Step 4 — Compare Outputs Over Representative Workloads

Choose a representative dataset and command sequence:

```text
Init 100,000 records
  -> 50 batch updates
  -> 10,000 random lookups
  -> 10,000 full scans
  -> 1,000 snapshot exports
  -> failing batch at the end
  -> duplicate / null / boundary IDs
```

After each significant step, compare **public outputs** and versions; verify older snapshots remain unmutated. If the domain allows floating-point tolerance, specify tolerance explicitly beforehand.

### 21.5. Step 5 — Roll Out with Rollback Capability

An operational rollout plan can include:

1. Build and index the new representation from the authoritative data source.
2. Verify consistency and snapshot versions.
3. Select the backend via config/factory at service startup.
4. Roll out gradually under load limits while monitoring metrics.
5. Keep a clean rollback path to the proven implementation.
6. Halt or revert if correctness, latency, or memory breaches budgets.

In distributed systems, running two representations concurrently demands **an explicit source of truth and update protocol**. Never just "write to both Maps" and assume they stay synchronized.

### 21.6. Watch Peak Memory While Dual Representations Coexist

During migration, peak RAM can spike because:

- Old rows remain held by active readers.
- New columns are already allocated.
- Indexes and DTO snapshots for both exist simultaneously.
- GC has not yet reclaimed old objects.
- Update backlogs accumulate during rebuilds.

Measure **peak heap/RSS during migration**, not just steady-state memory afterward.

## 22. Expanded Testing: From Small Examples to Property and Concurrency Tests

### 22.1. Mandatory Test Matrix

| Case | Expectation Across Both Backends |
|---|---|
| Empty init | `snapshot().isEmpty()`, count=0, version=0 |
| Single sensor | Lookup, scan, and snapshot match |
| Duplicate ID on init | Rejected before catalog is published |
| ID with leading/trailing whitespace | Rejected per `SensorId` contract |
| `NaN` / `Infinity` temperature | Rejected at constructor/adapter |
| Temperature −100 or 300 | Accepted per example domain |
| Out-of-range temperature | Rejected |
| `find` unknown ID | `Optional.empty()` |
| `find` null ID | `NullPointerException` per demo |
| Empty batch | Version unchanged, `updatedCount=0` |
| Single valid-ID batch | Only that sensor updates, version +1 |
| Multi-ID batch | Exact values updated, version +1 |
| Batch with duplicate ID | Zero updates applied |
| Batch with unknown ID at end | Zero updates applied |
| Batch with null element | Rejected before commit |
| Disabled sensor above threshold | Not counted as alert |
| Temperature equal to threshold | Not counted as alert |
| Old snapshot after update | Old values and version preserved |
| Arbitrary ID lookup after update | Independent of internal slot |
| Concurrent callers on one instance | Never observe partial batches via synchronized API |

### 22.2. Property-Based Testing

Randomly generate:

- `N` from 0 up to test limits.
- Unique `SensorId`s.
- Temperatures and thresholds within valid ranges.
- Mixed enabled/disabled ratios.
- Valid, duplicate, and unknown batch IDs.
- Interleaved update/lookup/scan/snapshot sequences.

After each command, compare **both backends** against a simple reference model. Verify invariants:

\[
\forall id:\ find_{\text{Row}}(id)=find_{\text{Column}}(id).
\]

\[
Statistics_{\text{Row}}=Statistics_{\text{Column}}
\]

under the defined numeric comparison policy.

Never compare **counts alone**: two distinct sensor sets can share the same `alertCount`. Compare IDs, versions, and values where needed.

### 22.3. Snapshot Immutability Tests

A public snapshot must not merely be accurate when created. Verify:

1. Capture `snapshotOld`.
2. Call `applyBatch` multiple times.
3. Re-read `snapshotOld`.
4. Assert every `View` retains old values and version.
5. Attempt `add`/`remove` on the list and verify rejection per contract.
6. If future DTOs contain arrays or maps, verify aliasing/deep-copy protection.

### 22.4. Concurrency Testing Means More Than Launching Two Threads

For the demo's `synchronized` model, test multiple concurrent readers/writers and confirm no torn versions or half-applied batches surface through the API. Even so, passing 100 runs does not prove **freedom from data races** in other implementations.

Use stress tests, appropriate JVM diagnostic tools, checkable invariants, and explicit ownership models. Moving to `volatile`, lock-free structures, or `VarHandle` requires a far higher proof bar.

## 23. Common Mistakes When Changing Layout While Preserving APIs

| Mistake | Consequence | Prevention |
|---|---|---|
| Returning internal `double[]` | Callers mutate without validation | Typed snapshot/aggregate APIs, encapsulation |
| Replacing `Optional` with `null` | Alters absence semantics | Keep return types and contracts |
| Switching `Map` lookup to full array scan | Lookup p95 degrades | Retain ID index when workload needs it |
| Using array index as domain ID | Reordering misidentifies entities | Value object `SensorId` |
| Changing order via swap-remove | Exports return wrong order | Preserve order or version contract change |
| Copying List while keeping mutable payloads | Old snapshots mutate | Deep copies / proper ownership |
| Record holding `double[]` called immutable | Leaks mutable alias | Defensive copy or operational APIs |
| Changing float reduction order | Breaks bitwise results | Explicit precision/tolerance contract |
| Using only `volatile version` | Readers observe half-written batches | Proper locking, snapshots, or versioned read protocol |
| Incrementing version per reading | Breaks batch atomicity | Increment once on batch commit |
| Writing values before validating whole batch | Partial state on errors | Prepare/validate before committing |
| Altering public record types/constructors | Breaks source/binary consumers | Version APIs/DTOs, compatibility tests |
| Exposing concrete implementation class | Callers couple to layout | Factory returning interface |
| Serializing internal object graphs | Painful schema migration | Versioned DTO/storage schemas |
| Using raw/unchecked generics for "flexibility" | Runtime cast failures | Typed adapters/parsers |
| Assuming fixed heap object layout | Inaccurate memory estimates | Measure on target JVM/config |
| Measuring only SoA scan without build cost | Wrong workload decision | Measure build+scan+update+GC |
| Changing layout when DB-bound | Negligible latency impact | Trace full requests, optimize I/O first |
| Adding SIMD without result verification | Can alter precision/overflow | Reference tests and profilers |
| Deploying new backend without rollback | Production risk | Feature toggles, metrics, canaries |
| Running dual backends with no source of truth | Silent divergence | Versioning, journaling/replay, reconciliation |
| Sharing writable buffers across API | Races and stale snapshots | Clear ownership, immutable read models |

## 24. Practice Exercises

### Exercise 1 — Decoupling API from Storage

A service exposes `ArrayList<SensorRow> getAllRows()`, and clients read and mutate `Row` fields directly.

**Task:** Propose a typed replacement interface and two implementations with different layouts. List at least three compatibility hazards.

**Hint:** `Optional<View> find(ID)`, `List<View> snapshot()`, and `Statistics scan()`; evaluate aliasing, ordering, and validation.

### Exercise 2 — Typed Value Objects

An API passes `String deviceId` in 12 places. Bugs arise from blank IDs, surrounding whitespace, and mix-ups with user IDs.

**Task:** Design a validated `DeviceId` record, explaining both its benefits and its limits.

**Hint:** domain types prevent mixing with `UserId` at compile time; records do not automatically freeze nested mutable payloads.

### Exercise 3 — Analyzing AoS and SoA

There are 200,000 sensors: every second, temperature/threshold/enabled are scanned; once per minute, one ID's details are queried.

**Task:** Propose hot/cold layouts, indexing, and APIs that avoid returning internal buffers.

**Hint:** primitive columns for scans, `Map<ID,slot>` for lookups, typed DTOs for detail output.

### Exercise 4 — Payload Math

Each sensor has two `double`s and one `byte` in SoA.

**Task:** Compute the payload of those three columns for \(N=200{,}000\). List at least five memory consumers outside that payload.

**Hint:** 3,400,000 bytes, excluding IDs, `HashMap`, headers, snapshots, GC, and batch buffers.

### Exercise 5 — Batch Failing on the Final Item

A batch has 99 valid IDs followed by an unregistered 100th ID. Legacy code already updated the first 99.

**Task:** Refactor to validate/resolve everything before committing. Explain why `synchronized` alone fails to protect against partial mutation when writes happen too early.

**Hint:** `synchronized` blocks concurrent readers, yet still leaves **corrupted state after the exception**.

### Exercise 6 — Snapshot Aliasing

A `record Snapshot(double[] data)` stores the passed array and returns it directly from its accessor.

**Task:** Add anti-aliasing defense in both constructor and accessor; analyze costs if called frequently.

**Hint:** `clone()` on both sides; hot paths should consider a different API.

### Exercise 7 — Java/JVM Compatibility

A library changes a public method from `List<Double> read()` to `double[] read()`.

**Task:** Analyze source, binary, and behavioral compatibility. Propose how to keep the legacy API while adding a high-performance read path without breaking callers.

**Hint:** retain the old method and add a lifetime-bounded typed batch view/projection or versioned interface.

### Exercise 8 — Record API Evolution

A public record `Reading(ID, value)` changes to `Reading(ID, value, observedAt)`.

**Task:** Identify impacts on constructors, equality, reflection, and serialization. Propose a migration path.

**Hint:** versioned DTOs, overloads/factories where appropriate, consumer contract tests.

### Exercise 9 — Java Memory Model

A writer updates `temperature[0]`, `temperature[1]`, and then writes `volatile version`. A reader reads both values without locking.

**Task:** Why can the reader observe torn state? Propose a snapshot/ownership protocol.

**Hint:** visibility on one variable does not provide atomic multi-field reads.

### Exercise 10 — Index Mapping

After deleting an element mid-`ids[]` and compacting arrays, `indexById` was left un-updated.

**Task:** Describe a scenario where lookups return wrong data and propose how to update or rebuild the mapping.

**Hint:** ID is identity; index is a mutable physical slot.

### Exercise 11 — Comparing Break-Even Performance

SoA build takes 18 ms and AoS build takes 5 ms; an SoA scan takes 0.8 ms/pass while AoS takes 2 ms/pass.

**Task:** Find the minimum integer scan count for SoA total time to be lower, ignoring other costs.

**Hint:** \(18+0.8Q<5+2Q\) ⇒ \(Q\ge11\).

### Exercise 12 — Finding the True Bottleneck

A request takes 125 ms: 95 ms waiting on SQL, 20 ms serializing, and 10 ms doing numeric math on `ArrayList`.

**Task:** Compute the end-to-end gain if numeric math speeds up 2x. What should you investigate first?

**Hint:** 125 → 120 ms (4% latency drop); SQL and serialization are higher priorities.

### Exercise 13 — Binary vs. Behavioral Compatibility

A library keeps all public descriptors identical while changing `snapshot()` order from initialization order to hash-map iteration order.

**Task:** Callers compile and run, yet what business bugs can appear? How do you test compatibility?

**Hint:** sorted exports, stable UIs, deterministic replay; explicitly test order when contracted.

### Exercise 14 — Fair JMH Comparison

Team A measures AoS using `snapshot().stream().filter().count()`; Team B measures SoA using `scanStatistics()`.

**Task:** Is this comparison fair? Which two scenarios should be compared to isolate causes?

**Hint:** those use two different API paths; compare identical tasks and isolate DTO/snapshot allocation costs to understand causes.

### Exercise 15 — Dual-Representation Rollout

During an upgrade, a service maintains both Row and Column stores simultaneously.

**Task:** Propose source of truth, update flow, reconciliation, and rollback. Which metrics matter when peak RAM rises?

**Hint:** versioned snapshots or event-log protocols; never write to two uncoordinated mutable stores.

### Exercise 16 — Streaming Views and Ownership

An API hands out `DoubleBuffer.asReadOnlyBuffer()` while another worker mutates the backing buffer.

**Task:** Why isn't a read-only view an immutable snapshot? Propose two safe policies.

**Hint:** defensive copies/snapshots or read-only leases/locks prohibiting reuse while readers remain active.

### Exercise 17 — Financial Records

A team wants to replace `BigDecimal` with `double[]` to sum monetary totals faster.

**Task:** Explain why this cannot be treated as a behavior-preserving layout change. Propose suitable numeric types and contracts.

**Hint:** decimal or integer minor currency units, rounding, overflow, and auditability outweigh SIMD.

### Exercise 18 — ECS and Domain Identity

An ECS stores entities at dense indexes and lets consumers keep those indexes as durable IDs. After swap-remove, consumers look up the wrong entity.

**Task:** Design typed handles/IDs tracking lifecycle, generation, and mapping while keeping domain IDs stable.

**Hint:** separate `EntityHandle(slot, generation)` from `DomainId`.

## 25. Checklist Before Changing Internal Representations

1. **Is the public contract strongly typed?** No leaked mutable arrays, internal indexes, layouts, or raw Maps.
2. **Are all consumers inventoried?** Java clients, JSON, reflection, persistence, tests, and out-of-process integrations?
3. **Are units and domains explicit?** Nullability, `NaN`, overflow, signed zero, time units, and encodings?
4. **Is identity decoupled from slot?** Do IDs stay constant across sort/swap/compact?
5. **Is output order promised?** If so, does the new representation preserve it?
6. **Are snapshots values or live views?** Can any alias mutate old snapshots?
7. **What synchronization is needed?** Locks, immutable snapshots, versions, ownership, reader-writer protocols?
8. **Are batches all-or-nothing?** Validate every element before mutating?
9. **Are API errors preserved?** `Optional`/exceptions/results and null handling?
10. **Are indexes aligned with columns?** Same `N`, exact `ID → slot` mapping?
11. **Is serialization decoupled from storage?** Schema versions, mappers, compatibility tests?
12. **Have shared contract tests passed on both backends?**
13. **Do reference implementations and property tests exist?** Boundaries, duplicate IDs, failed batches, stale snapshots?
14. **Do you have hot-path measurements?** Scans, lookups, updates, allocations, GC, cache/bandwidth?
15. **Are build and conversion costs included?** Used once or thousands of times?
16. **Is peak migration RAM bounded?** Dual representations and retained snapshots?
17. **Is there a rollback plan?** Can you revert quickly if regressions appear?
18. **Do gains justify complexity?** If `N` is small or requests are DB-bound, keep code simple.

## 26. Key Takeaways

- **Typed APIs describe data meaning and operations**, while arrays, objects, chunks, indexes, and off-heap memory are implementation details.
- **AoS → SoA need not be a breaking change** when public interfaces, identity, ordering, errors, versions, snapshots, and serialization contracts are protected.
- **Java records clarify data shapes**, yet do not deep-freeze arrays/maps or waive public DTO versioning.
- **Primitive arrays can cut boxing and indirection** on numeric scans, though real benefits depend on workload, JIT, GC, caches, and build costs.
- **Use purpose-built projections and operations** like `scanStatistics()` so hot loops avoid constructing millions of DTOs just because row-level APIs exist.
- **Keep mutable buffers private**, manage ownership, generation/index mappings, and batch commits; exposing live views makes future layout changes far harder.
- **The Java Memory Model still applies**: `final`/`volatile` alone do not ensure multi-field snapshot consistency; locking or publication protocols must be sound.
- **Source, binary, behavioral, and schema compatibility are independent axes**. Compiling cleanly does not mean business behavior stayed identical.
- **Change layouts based on evidence**: measure build, update, scan, snapshot, GC, RSS, p95/p99, and multi-request concurrency.
- **Incremental migration with contract tests and rollback** enables rolling out new representations without forcing every consumer to change alongside them.

When designing Java/JVM systems with Data-Oriented Programming, ask **"which data must API callers know and what operations are permitted?"** before asking **"should data sit in objects, primitive arrays, or chunks?"**. A strongly typed interface, verifiable invariants, and strict ownership boundaries allow evolving layouts to improve locality, batching, or SIMD without leaking complexity into business rules. **Keeping an API stable means preserving its observable contract, not merely keeping method names**; verify every optimization with tests and real workload measurements.
