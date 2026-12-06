# Reducing Copying, Object Allocation, and Intermediate Representations

> **Chapter:** Algorithms and Resources  
> **Module:** DATA_PROCESSING  
> **Focus:** Designing data processing flows with minimal unnecessary allocation and copying while preserving business contracts, correctness, error observability, and resource bounds across batch, streaming, and distributed execution.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **data copying**, **object allocation**, **boxing**, **materialization**, and **retaining references that extend object lifetimes**.
2. Pinpoint sources of intermediate data in a **read → normalize → filter → transform → deduplicate → group → aggregate** pipeline.
3. Choose appropriately among **single-pass loops**, **lazy Stream API pipelines**, **collectors**, **primitive streams**, **views**, and **reusable buffers**.
4. Optimize grouping by storing **compact accumulators** instead of retaining full lists of records per group.
5. Recognize the risks of **zero-copy/shared buffers**, mutable data, caching/pooling, parallel streams, backpressure, and state retention.
6. Write a **Java 17 example using Collections and the Stream API** comparing a version with multiple intermediate lists against a single-pass version, verifying they produce **identical results**.
7. Measure and evaluate changes via **allocation rate, live set, GC, CPU, throughput, latency, and reconciliation**, rather than guessing.

## 1. Why Do Allocation and Copying Matter?

A system handling a few hundred records rarely notices creating an extra `List` or small object. Yet when a source emits **millions of events**, creating multiple extra objects **per** record can:

- Increase bytes allocated on the heap and garbage generation rate.
- Increase garbage collection (GC) cost, memory pressure, and latency spikes.
- Enlarge the live set when lists or copies persist across stages.
- Inflate bytes transferred across workers, shuffled over the network, serialized, and deserialized.
- Waste time converting between representations without adding business value.
- Lengthen queues and trigger **backpressure** when downstream falls behind.

For example, given 1 million transactions, if one transformation step allocates an extra 80-byte object **per** transaction, those objects alone represent roughly **80 MB of assumed object data**. This **is not a fixed JVM constant**: actual size varies with class layout, alignment, compressed references, strings, and data structures.

**The core point is not "allocate as few objects as possible at any cost," but eliminating allocations and copies that contribute neither to the output nor to safety.** A defensive copy that prevents source data from mutating can be well worth its cost; removing it blindly can introduce subtle bugs.

### 1.1. Sample Pipeline

~~~mermaid
flowchart LR
    A["Input data"] --> B["Decode / normalize"]
    B --> C["Validate"]
    C --> D["Dedup + business filter"]
    D --> E["Compute contribution"]
    E --> F["Group / aggregate"]
    F --> G["Reconcile + sink"]
    C -->|Contract violation| H["Quarantine"]
    D -->|Replay / out of scope| I["Count + reason"]
~~~

What we want to reduce is **unnecessary intermediate data between these stages**, while **never reducing visibility into how each record was routed**. An optimization that causes invalid events to vanish without a trace is a broken optimization.

## 2. Four Frequently Confused Costs

| Concept | Java Example | Primary Cost | What to Check |
| --- | --- | --- | --- |
| **Object allocation** | `new Sale(...)`, `new ArrayList<>()` | Heap, metadata, GC | Is the object needed or avoidable? |
| **Data copying** | `Arrays.copyOf`, `new ArrayList<>(old)` | Memory read/write, copy footprint | Is independent data ownership required? |
| **Materialization** | `.toList()`, `.collect(toList())` | Holding the entire stage result | Can downstream process immediately without staging? |
| **Intermediate representations** | JSON → `Map<String,Object>` → DTO → record | Parse/convert, boxing, object graphs | Can you decode directly into minimal typed fields? |
| **Long-lived references** | Caches, `subList`, callbacks holding buffers | Inflates live memory set | How long does the backing object stay referenced? |

**Allocation is not copying.** `new ArrayList<>(size)` allocates an array without copying elements. `new ArrayList<>(existingList)` creates a new list structure and copies **element references**, without deep-copying individual objects. Creating a `record` copies field values into a new instance without deep-copying referenced mutable objects.

### 2.1. Allocated Memory vs Live Memory

Two distinct quantities:

- **Allocated bytes:** total memory allocated over a period, including short-lived objects already dead.
- **Live set / retained memory:** memory occupied by objects still reachable from GC roots at a point in time.

A pipeline creating many short-lived objects can have a high **allocation rate/GC** with a tiny live set. Conversely, a cache holding every event since the start of the day can have a **lower allocation rate yet a continuously growing live set**, risking out-of-memory errors.

Thus, merely counting fewer `new` keywords in source code **does not prove** better heap usage or speed. The JIT compiler may eliminate some allocations via **escape analysis/scalar replacement** depending on the JVM and case; such optimizations **cannot be assumed guaranteed** everywhere.

## 3. Identifying Unnecessary Intermediate Representations

A readable approach with multiple materialization points:

~~~java
List<Event> normalized = input.stream()
    .map(this::normalize)
    .toList();

List<Event> valid = normalized.stream()
    .filter(this::isValid)
    .toList();

List<Event> selected = valid.stream()
    .filter(this::isSelected)
    .toList();

List<Long> amounts = selected.stream()
    .map(e -> Math.multiplyExact(
        e.quantity(), e.unitPriceVnd()))
    .toList();

long total = amounts.stream()
    .reduce(0L, Math::addExact);
~~~

This is an **illustrative snippet**; methods and types are application-defined. Each `.toList()` materializes a collection at a stage boundary. That can be useful when inspecting intermediate results, reusing outputs, or enforcing explicit batch boundaries, yet it is not always necessary.

### 3.1. The Stream API Can Process Lazily

~~~java
long total = input.stream()
    .map(this::normalize)
    .filter(this::isValid)
    .filter(this::isSelected)
    .mapToLong(e -> Math.multiplyExact(
        e.quantity(), e.unitPriceVnd()))
    .reduce(0L, Math::addExact);
~~~

`map()` and `filter()` are **lazy intermediate operations**: in most sequential pipelines, each element flows through all stages before the next element begins. Three `map/filter` calls do not allocate three intermediate `List` instances.

However, **do not assume every Stream holds no state**:

- `sorted()` typically buffers many or all elements to sort them.
- `distinct()` holds state tracking previously seen elements.
- `groupingBy(..., toList())` retains elements inside each group.
- `toList()` and `collect(toList())` materialize the output.
- `limit()` in ordered parallel pipelines can incur coordination overhead unlike sequential execution.

**Never remove validation, deduplication, or error routing just to write a shorter Stream chain.** The snippet above deliberately omits duplicate/conflict/quarantine handling, so it is **not a drop-in replacement** for a production revenue pipeline with those requirements.

### 3.2. Fusion and Single-Pass Traversal

**Fusion** combines compatible steps to avoid:

1. Writing temporary results into intermediate lists.
2. Re-reading those lists in subsequent stages.
3. Allocating objects solely to pass values between adjacent steps.

A single loop can run **normalize → validate → dedup → filter → aggregate** per record and discard temporary values immediately. Yet fusion must preserve:

- **Identical business evaluation order** whenever order affects outcomes.
- **Identical error policies**, reason codes, and reconciliation.
- **Identical replay/conflict behavior**.
- **Identical numeric types and overflow checks**.
- **Identical aggregate definitions**, including on empty input.

There is no rule saying all steps **must** be fused. When a stage needs a fixed snapshot, sorting, repartitioning, join state, or isolated transactional quarantine, a materialization boundary can be essential.

## 4. Early Filtering and Projection: Cutting CPU, Heap, and Network

In large pipelines, **filter pushdown** and **projection pushdown** often yield larger savings than micro-optimizing a few `new` calls.

### 4.1. Projection Pushdown

Suppose a source record has 35 fields, yet an SKU report only needs:

~~~text
eventId, sku, quantity, unitPriceVnd, eventType, occurredAt
~~~

If the connector/source supports it, read only those columns:

~~~sql
SELECT event_id, sku, quantity, unit_price_vnd,
       event_type, occurred_at
FROM sale_events;
~~~

**Benefits:** cuts bytes read, parsed, serialized, and transferred across stages; constructs fewer object fields.

**Boundary:** Never drop fields required for:

- Deduplication and conflict detection.
- Verifying status, currency, units, or business rules.
- Handling updates/deletes needing before-images.
- Audit lineage or quarantine mandated by contract.

Reading fewer columns is valid only if omitted columns **have zero effect** on decisions or audit obligations.

### 4.2. Filter Pushdown

If the source supports filtering `eventType='SALE'` and only those events are needed, pushing the filter close to the source trims downstream volume.

Yet if the contract requires **source-wide reconciliation** or classifying every event as `SELECTED / OUT_OF_SCOPE / INVALID / DUPLICATE`, pushing a filter down to drop out-of-scope records makes downstream counters **fail to match original input totals**. Distinguish:

- **The source contractually emits only eligible records** and reports counts within that scope.
- **The source emits everything**, and the pipeline classifies and records reasons/reconciliation itself.

In particular, filtering before validation can cause malformed records to skip quarantine. Reorder stages only with **proof of semantic equivalence** under the contract.

### 4.3. Keep Selected Records or Keep Only State?

If the final goal is `count/sum` per SKU, there is no need to retain `List<Sale>` for every SKU. Retain:

~~~text
Map<SKU, (count, totalUnits, totalRevenue)>
~~~

Accumulator count grows with **group key count K**, not accepted record count N. Still, if exact deduplication is required across the batch, you may need a **Set/Map of U unique event IDs**. Never claim a pipeline requiring full-history deduplication uses **O(K) total memory** merely because the final aggregation map is small.

## 5. Choosing Minimal Yet Semantically Sound Data Representations

| Representation | When Useful | Risks |
| --- | --- | --- |
| **Typed `record`** | Clear contract, shallow field immutability, readable code | Still incurs object overhead; arrays inside records are not deep-immutable |
| **`Map<String,Object>` for every record** | Dynamic data, unstable schemas | Map lookup/casting, boxing, heavy per-entry overhead |
| **Primitive `long/int`** | Counts, quantities, money minor units, validated timestamps | Overflow, unit mismatches, cannot represent null directly |
| **`LongStream`/`IntStream`** | Sums/comparisons over primitives | Cannot replace complex grouping; `sum()` does not check overflow |
| **`BigInteger`/`BigDecimal`** | Huge ranges, exact decimal money | More allocation/arithmetic cost; must standardize scale |
| **Primitive arrays** | Fixed schemas, vectorized/batched processing | Complex index/length management, column misalignment bugs |
| **Columnar batches** | Narrow column reads, large scans/aggregates, SIMD/vectorization | Row/column conversion cost; not suited to all algorithms |
| **ByteBuffer/views** | Cutting buffer copies at clean boundaries | Shared lifetime, mutation, thread-safety, ownership |

### 5.1. Avoiding Boxing in Heavy Arithmetic

~~~java
List<Long> boxed = List.of(100L, 200L, 300L);
long resultA = boxed.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

long[] primitive = {100L, 200L, 300L};
long resultB = Arrays.stream(primitive)
    .reduce(0L, Math::addExact);
~~~

When data is already in `long[]`, primitive streams avoid allocating a `Long` wrapper for **every value** just to sum. Do not blindly convert every `List<Long>` into a primitive array: the conversion itself allocates and copies data; evaluate where data originates and how often it is used.

**Caution:** `LongStream.sum()` does not check overflow by default; use `reduce(0L, Math::addExact)` when integer overflow detection is required. If valid totals can exceed `long`, pick a wider type instead of dropping checks.

### 5.2. Avoiding Dynamic Object Trees When Unnecessary

A generic parsing chain:

~~~text
JSON bytes → Map<String,Object> → DTO → normalized record → aggregate
~~~

Can often be replaced with:

~~~text
JSON bytes → validated typed fields → aggregate
~~~

**Do this only when the parser/connector supports it and the contract is clear.** A typed representation must still enforce schema, nulls, numeric bounds, encodings, and required fields. Never resort to unchecked raw-byte indexing solely to dodge allocating a `Map`.

On huge CSV inputs, numbers can be parsed straight into `long` from bounded character slices rather than allocating substrings—provided you handle negative signs, empty values, overflow, and quotes/escapes properly. One misparsed number is far worse than spending a few extra MB of RAM.

## 6. Views, Copies, Zero-Copy, and Memory Ownership

**Zero-copy** usually refers to **avoiding one or more byte copies** across a boundary. It is not a guarantee that the entire pipeline allocates zero objects, uses zero CPU, or performs zero copies inside drivers, kernels, serializers, or networks.

### 6.1. Reference Copies vs Views

~~~java
List<String> source = new ArrayList<>(
    List.of("PEN", "BOOK", "USB")
);

List<String> copiedReferences = new ArrayList<>(source);
List<String> view = source.subList(0, 2);
~~~

`copiedReferences` owns an independent list structure while referencing **the same String objects**. `view` is a window into the **backing list**, sharing lifetime and mutations with the source; on implementations like `ArrayList`, holding a sublist can keep the entire backing array alive.

**Never return a view into mutable upstream data** if downstream needs an immutable snapshot across operations. A defensive copy can be a mandatory safety boundary.

### 6.2. `ByteBuffer.slice()` Creates a Shared-Storage View

~~~java
ByteBuffer parent = ByteBuffer.wrap(
    new byte[] {10, 20, 30, 40}
);
parent.position(1);
parent.limit(3);

ByteBuffer view = parent.slice();
view.put(0, (byte) 99);

if (parent.get(1) != 99) {
    throw new IllegalStateException("NOT_SHARED_STORAGE");
}
~~~

This creates a view over the slice holding bytes 20 and 30, so writing via `view` mutates bytes inside `parent`'s backing storage. To run standalone, include `import java.nio.ByteBuffer;`.

**This shows both the upside and danger of zero-copy**:

- Upside: avoids copying all bytes to create a sub-region view.
- Risk: downstream may observe data overwritten by upstream.
- Risk: the parent buffer may stay pinned in memory longer while views live.
- Risk: sharing across threads without ownership/synchronization causes race conditions.

`asReadOnlyBuffer()` blocks writes **through that view**, yet does not stop another owner from mutating the backing storage. Define explicit ownership contracts, especially for **pooled/reused** buffers.

### 6.3. Avoid Assumptions About `String.substring()` or `Arrays.copyOf()`

Never claim every "slice/substring" API is zero-copy. Storage behavior depends on **type, Java version, and implementation**. For example, `Arrays.copyOf(...)` explicitly copies, whereas `ByteBuffer.slice()` shares backing storage.

If an output string must outlive a huge parse buffer, **allocating the needed string/copy** can be the right call. Base optimizations on measured data lifetimes, not line-counting heuristics.

## 7. Buffer Reuse and Object Pooling: Not Always Better

A buffer can be reused across records:

~~~java
StringBuilder builder = new StringBuilder(256);
for (Event event : events) {
    builder.setLength(0);
    builder.append(event.eventId())
           .append(',')
           .append(event.sku());
    emit(builder.toString());
}
~~~

This is a **sequential illustration**. `StringBuilder` reuses its character buffer, yet **`toString()` still allocates a String** for publication. That may be necessary: `emit()` might consume outputs asynchronously, making passing a mutable builder unsafe.

**Never share a mutable `StringBuilder` across threads** without synchronization/ownership. If occasional records are huge, a retained oversized builder keeps its expanded capacity forever, inflating the live set even when typical records are tiny. Enforce capacity bounds, trim, or replace when needed.

### 7.1. Object Pooling Can Backfire

Putting every DTO into a custom object pool does not automatically beat letting the GC reclaim short-lived objects:

| Potential Benefit | Cost / Risk |
| --- | --- |
| Cuts allocations of large buffers or costly-to-init objects | Acquire/release lifecycle and state reset overhead |
| Caps concurrent in-flight buffers | Blocks when pool empties, causing backpressure |
| Avoids repeatedly allocating specialized memory regions | Pool leaks, use-after-release bugs |
| Bounds off-heap footprint | Hard-to-reason ownership, races, and lifetimes |

Pooling fits **large buffers, connections, or expensive-to-construct resources**. For small, short-lived Java objects, modern JVMs already optimize allocation heavily; introduce pooling only when benchmarks prove real gains on your target workload.

### 7.2. Strings, Formatting, and Logging

On a pipeline's hot path, calling `String.format(...)`, `String.split(...)`, compiling regexes/serializers, or logging payloads for **every record** can allocate more than the core math itself. Instead:

- Construct error messages **only when errors actually occur** via lazy formatting where supported.
- Avoid logging full sensitive records or high-cardinality values.
- Reuse parser configs and compiled thread-safe `Pattern` instances.
- Watch error rates: optimizing the happy path accomplishes little if 40% of records hit an object-heavy quarantine path.

Never strip error codes or lineage to boost throughput. Log controlled metadata sufficient for **reconciliation and reprocessing**.

## 8. Practice Scenario: Two Ways to Compute the Same Report

**Business requirements:** from a batch of sales events parsed into Java, compute revenue, event count, and total units by SKU. Additionally:

1. Normalize `sku` via `trim()` and `toUpperCase(Locale.ROOT)`.
2. Verify `eventId` is non-blank; SKU must be `PEN`, `BOOK`, or `USB`.
3. Require `quantity > 0`, `unitPriceVnd > 0`, and line amount fits in `long`.
4. Deduplicate replays by `eventId` and **normalized payload**; flag conflicts when the same ID carries a different payload.
5. Valid events with `reportable=false` are counted as **FILTERED**, excluded from the report.
6. Only `ACCEPTED` events are summed via `Math.addExact`.
7. Reconcile all deliveries: `ACCEPTED + FILTERED + INVALID + DUPLICATE + CONFLICT`.

**Scope:** illustrates a **bounded batch** with batch-wide unique event IDs. Production sources and sinks may require composite keys `(source,eventId)`, cross-batch dedup state, checkpoints, adjustments/refunds, and retry policies.

### 8.1. Dataset of 13 Deliveries

| Row | ID | SKU | Qty | Unit Price VND | Reportable | Classification |
| ---: | --- | --- | ---: | ---: | --- | --- |
| R-01 | E-01 | ` pen ` | 2 | 5,000 | Yes | ACCEPTED |
| R-02 | E-02 | BOOK | 1 | 20,000 | Yes | ACCEPTED |
| R-03 | E-03 | PEN | 3 | 5,000 | Yes | ACCEPTED |
| R-04 | E-04 | BOOK | 2 | 20,000 | Yes | ACCEPTED |
| R-05 | E-05 | USB | 1 | 75,000 | Yes | ACCEPTED |
| R-06 | E-06 | PEN | 1 | 5,000 | Yes | ACCEPTED |
| R-07 | E-02 | BOOK | 1 | 20,000 | Yes | DUPLICATE of R-02 |
| R-08 | E-07 | PEN | **0** | 5,000 | Yes | INVALID_QUANTITY |
| R-09 | E-08 | BOOK | 1 | **−2** | Yes | INVALID_PRICE |
| R-10 | E-09 | BOOK | 1 | 20,000 | No | FILTERED |
| R-11 | E-10 | USB | 2 | 75,000 | No | FILTERED |
| R-12 | E-01 | PEN | **4** | 5,000 | Yes | CONFLICT with R-01 |
| R-13 | E-11 | BOOK | 3 | 20,000 | Yes | ACCEPTED |

**Expected counts:**

| Branch | Deliveries |
| --- | ---: |
| ACCEPTED | **7** |
| FILTERED | **2** |
| INVALID | **2** |
| DUPLICATE | **1** |
| CONFLICT | **1** |
| **INPUT** | **13** |

Reconciliation:

\[
13=7+2+2+1+1
\]

Totals by SKU:

| SKU | Accepted Events | Total Units | Total Revenue |
| --- | ---: | ---: | ---: |
| BOOK | 3 | 6 | **120,000 VND** |
| PEN | 3 | 6 | **30,000 VND** |
| USB | 1 | 1 | **75,000 VND** |
| **Total** | **7** | **13** | **225,000 VND** |

In the code below, both implementations must produce **the exact same results**, even though one builds intermediate lists/records while the other avoids most of those representations.

## 9. Java 17: Materialized Version vs One-Pass Version

The complete code below intentionally keeps identical business logic to compare **allocated data structures**, without claiming an unmeasured speedup percentage.

**Version A – materialized:**

~~~text
input
→ normalized List (new Event per item)
→ valid List
→ dedup Map + unique List
→ selected List
→ Map<SKU, Metric record> via Stream collector
~~~

**Version B – one-pass:**

~~~text
input → normalize into local variables
      → validate / check dedup Map
      → increment branch counter
      → update MutableMetric per SKU
      → freeze Metric results for output
~~~

### 9.1. Complete Program

Save as **AllocationAwarePipelineDemo.java** and run on **Java 17 or higher**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class AllocationAwarePipelineDemo {
    record Event(
        String eventId,
        String sku,
        long quantity,
        long unitPriceVnd,
        boolean reportable
    ) {}

    record Payload(
        String sku,
        long quantity,
        long unitPriceVnd,
        boolean reportable
    ) {}

    record Metric(long events, long units, long revenueVnd) {
        static Metric from(Event e) {
            return new Metric(
                1L, e.quantity(),
                Math.multiplyExact(e.quantity(), e.unitPriceVnd())
            );
        }

        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(events, other.events),
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd)
            );
        }
    }

    record Report(
        long input,
        long accepted,
        long filtered,
        long invalid,
        long duplicate,
        long conflict,
        Map<String, Metric> bySku
    ) {
        long totalRevenue() {
            return bySku.values().stream()
                .map(Metric::revenueVnd)
                .reduce(0L, Math::addExact);
        }
    }

    static String canonicalId(String id) {
        return id == null ? null : id.trim();
    }

    static String canonicalSku(String sku) {
        return sku == null ? null :
            sku.trim().toUpperCase(Locale.ROOT);
    }

    static Event normalize(Event e) {
        return new Event(
            canonicalId(e.eventId()),
            canonicalSku(e.sku()),
            e.quantity(), e.unitPriceVnd(), e.reportable()
        );
    }

    static String validationError(
        String id, String sku, long qty, long price
    ) {
        if (id == null || id.isBlank()) return "MISSING_ID";
        if (sku == null ||
            !(sku.equals("PEN") || sku.equals("BOOK")
                || sku.equals("USB"))) {
            return "INVALID_SKU";
        }
        if (qty <= 0L) return "INVALID_QUANTITY";
        if (price <= 0L) return "INVALID_PRICE";
        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            return "AMOUNT_OVERFLOW";
        }
        return null;
    }

    static Payload payload(Event e) {
        return new Payload(
            e.sku(), e.quantity(),
            e.unitPriceVnd(), e.reportable()
        );
    }

    // A: illustrates multiple intermediate lists and objects.
    static Report materialized(List<Event> input) {
        List<Event> normalized = input.stream()
            .map(AllocationAwarePipelineDemo::normalize)
            .toList();

        List<Event> valid = new ArrayList<>();
        long invalid = 0L;
        for (Event e : normalized) {
            if (validationError(
                    e.eventId(), e.sku(),
                    e.quantity(), e.unitPriceVnd()) != null) {
                invalid++;
            } else {
                valid.add(e);
            }
        }

        Map<String, Payload> firstById = new HashMap<>();
        List<Event> unique = new ArrayList<>();
        long duplicate = 0L;
        long conflict = 0L;
        for (Event e : valid) {
            Payload proposed = payload(e);
            Payload first = firstById.putIfAbsent(
                e.eventId(), proposed
            );
            if (first == null) unique.add(e);
            else if (first.equals(proposed)) duplicate++;
            else conflict++;
        }

        List<Event> selected = unique.stream()
            .filter(Event::reportable)
            .toList();
        long filtered = unique.size() - selected.size();

        Map<String, Metric> bySku = selected.stream()
            .collect(Collectors.toMap(
                Event::sku,
                Metric::from,
                Metric::plus,
                TreeMap::new
            ));
        return new Report(
            input.size(), selected.size(), filtered,
            invalid, duplicate, conflict, bySku
        );
    }

    // Mutable state owned by a SINGLE execution thread.
    static final class MutableMetric {
        private long events;
        private long units;
        private long revenueVnd;

        void add(long quantity, long unitPriceVnd) {
            // Compute all new values before mutating state.
            long amount = Math.multiplyExact(
                quantity, unitPriceVnd
            );
            long nextEvents = Math.addExact(events, 1L);
            long nextUnits = Math.addExact(units, quantity);
            long nextRevenue = Math.addExact(
                revenueVnd, amount
            );
            events = nextEvents;
            units = nextUnits;
            revenueVnd = nextRevenue;
        }

        Metric snapshot() {
            return new Metric(events, units, revenueVnd);
        }
    }

    // B: avoids normalized Event objects and valid/unique/selected lists.
    static Report onePass(List<Event> input) {
        Map<String, Payload> firstById = new HashMap<>();
        Map<String, MutableMetric> stateBySku =
            new HashMap<>();

        long accepted = 0L;
        long filtered = 0L;
        long invalid = 0L;
        long duplicate = 0L;
        long conflict = 0L;

        for (Event raw : input) {
            String id = canonicalId(raw.eventId());
            String sku = canonicalSku(raw.sku());
            long quantity = raw.quantity();
            long price = raw.unitPriceVnd();
            boolean reportable = raw.reportable();

            if (validationError(
                    id, sku, quantity, price) != null) {
                invalid++;
                continue;
            }

            // Avoid allocating a new Payload when the key already exists.
            Payload first = firstById.get(id);
            if (first != null) {
                if (first.sku().equals(sku)
                    && first.quantity() == quantity
                    && first.unitPriceVnd() == price
                    && first.reportable() == reportable) {
                    duplicate++;
                } else {
                    conflict++;
                }
                continue;
            }

            firstById.put(
                id, new Payload(
                    sku, quantity, price, reportable)
            );
            if (!reportable) {
                filtered++;
                continue;
            }

            MutableMetric state = stateBySku.get(sku);
            if (state == null) {
                state = new MutableMetric();
                stateBySku.put(sku, state);
            }
            state.add(quantity, price);
            accepted++;
        }

        // Materialize ONLY the final result per SKU, not per N.
        Map<String, Metric> bySku = new TreeMap<>();
        stateBySku.forEach((sku, state) ->
            bySku.put(sku, state.snapshot()));
        return new Report(
            input.size(), accepted, filtered, invalid,
            duplicate, conflict, bySku
        );
    }

    static Event e(
        String id, String sku, long quantity,
        long unitPrice, boolean reportable
    ) {
        return new Event(
            id, sku, quantity, unitPrice, reportable
        );
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            e("E-01", " pen ", 2, 5_000, true),
            e("E-02", "BOOK", 1, 20_000, true),
            e("E-03", "PEN", 3, 5_000, true),
            e("E-04", "BOOK", 2, 20_000, true),
            e("E-05", "USB", 1, 75_000, true),
            e("E-06", "PEN", 1, 5_000, true),
            e("E-02", "BOOK", 1, 20_000, true),
            e("E-07", "PEN", 0, 5_000, true),
            e("E-08", "BOOK", 1, -2, true),
            e("E-09", "BOOK", 1, 20_000, false),
            e("E-10", "USB", 2, 75_000, false),
            e("E-01", "PEN", 4, 5_000, true),
            e("E-11", "BOOK", 3, 20_000, true)
        );

        Report baseline = materialized(input);
        Report fused = onePass(input);

        if (!baseline.equals(fused)
            || baseline.input() !=
                baseline.accepted() + baseline.filtered()
                + baseline.invalid() + baseline.duplicate()
                + baseline.conflict()
            || baseline.input() != 13L
            || baseline.accepted() != 7L
            || baseline.filtered() != 2L
            || baseline.invalid() != 2L
            || baseline.duplicate() != 1L
            || baseline.conflict() != 1L
            || !new Metric(3, 6, 120_000)
                .equals(baseline.bySku().get("BOOK"))
            || !new Metric(3, 6, 30_000)
                .equals(baseline.bySku().get("PEN"))
            || !new Metric(1, 1, 75_000)
                .equals(baseline.bySku().get("USB"))
            || baseline.totalRevenue() != 225_000L) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED"
            );
        }

        System.out.printf(
            Locale.ROOT,
            "input=%d accepted=%d filtered=%d"
                + " invalid=%d duplicate=%d conflict=%d%n",
            baseline.input(), baseline.accepted(),
            baseline.filtered(), baseline.invalid(),
            baseline.duplicate(), baseline.conflict()
        );
        baseline.bySku().forEach((sku, metric) ->
            System.out.printf(
                Locale.ROOT,
                "%s events=%d units=%d revenueVnd=%d%n",
                sku, metric.events(),
                metric.units(), metric.revenueVnd()
            )
        );
        System.out.println(
            "grandTotalVnd=" + baseline.totalRevenue()
        );
        System.out.println("baselineEqualsFused=true");
    }
}
~~~

Run:

~~~bash
javac AllocationAwarePipelineDemo.java
java AllocationAwarePipelineDemo
~~~

Expected output:

~~~text
input=13 accepted=7 filtered=2 invalid=2 duplicate=1 conflict=1
BOOK events=3 units=6 revenueVnd=120000
PEN events=3 units=6 revenueVnd=30000
USB events=1 units=1 revenueVnd=75000
grandTotalVnd=225000
baselineEqualsFused=true
~~~

### 9.2. Why Is One-Pass Structurally More Economical?

| Component | Materialized | One-Pass |
| --- | --- | --- |
| New normalized `Event` | Allocates **one record per input** | Uses local variables; no normalized record |
| Valid `List<Event>` | Yes | No |
| Unique `List<Event>` | Yes | No |
| Selected `List<Event>` | Yes | No |
| `Payload` for dedup | Allocated before `putIfAbsent`, even on duplicates | Allocated only for new IDs |
| Group state | Immutable `Metric` per event plus merge outputs | One `MutableMetric` per SKU |
| Final output | `Map<SKU,Metric>` | Also `Map<SKU,Metric>` |
| Overflow checks | `Math.multiplyExact/addExact` | Same policy |
| Output invariant | 13 = 7 + 2 + 2 + 1 + 1 | Identical invariant |

**Notable point:** One-pass **still needs** `Map<eventId,Payload>` for exact batch-wide deduplication. Optimization cannot eliminate state mandated by the contract.

If \(N\) is source record count, \(U\) is unique valid ID count, and \(K\) is SKU count:

- Materialized holds intermediate lists whose references scale **with \(N\)**; dedup state holds **\(O(U)\)** entries; aggregation holds **\(O(K)\)**.
- One-pass drops the intermediate lists, yet still holds **\(O(U+K)\)** state.
- In the demo, **the `input` list already sits in RAM**, so total program memory still includes **\(O(N)\)** in **both versions**. One-pass shines when streaming **record-by-record from an external source** instead of preloading everything.

**Never assume one-pass is always faster:** a multi-branch loop involves `HashMap` lookups and different locality, while Stream collectors can be heavily optimized by JIT. Always **benchmark** on your actual workload, data, and JVM version before claiming speedup figures.

### 9.3. One Crucial Difference: Ownership of Mutable State

`MutableMetric` in one-pass **must be updated by a single thread**. Never use it as-is inside:

~~~java
input.parallelStream().forEach(e -> {
    // NEVER mutate a shared HashMap<String, MutableMetric>
    // across multiple threads without proper synchronization design.
});
~~~

In parallel execution, you can:

- Use **partition/thread-local** accumulators and merge with an associative combiner.
- Use a collector with proper **supplier, accumulator, and combiner** without sharing mutable containers improperly.
- Keep keyed state owned by one worker per key, or use a synchronized state backend.

**Never sacrifice concurrency correctness for fewer allocations.** Optimizations are valid only when merges, replay counts, and sinks remain accurate.

## 10. Complexity and Resource Costs to Evaluate

| Operation | Typical Cost | Points to Watch |
| --- | --- | --- |
| Scan \(N\) events | \(O(N)\) | Plus parsing and I/O read cost |
| `HashMap.get/put` | Near \(O(1)\) average | Depends on hashes, load factor, collisions, resizing |
| `TreeMap.get/put` | \(O(\log K)\) | Maintains key order, node overhead |
| Hold full `List<Event>` | \(O(N)\) references + objects | Can inflate live set |
| Compact aggregate by SKU | \(O(K)\) state | Hot keys can still bottleneck |
| Exact dedup by event ID | \(O(U)\) state | Unbounded streams need retention/persistent state |
| Sort \(N\) events | \(O(N\log N)\) time | Often needs temporary buffers and retained data |
| Top-k via heap | \(O(k)\) state, typically \(O(N\log k)\) | Keys, tie-breakers, and ordering must be fixed |
| Reserialize entire object graph | Proportional to bytes & structure | Can dominate CPU/network |

Never treat **Big-O** as a real runtime measurement. Two \(O(N)\) approaches can differ vastly in **scan passes, bytes copied, object types, branch prediction, cache locality, and GC behavior**.

### 10.1. Resizing `HashMap` and `ArrayList`

`ArrayList` and `HashMap` resize capacity as elements grow, triggering allocation/copying/rehashing. When you have a **reliable size estimate**, pre-sizing capacity cuts resizing overhead:

~~~java
List<Event> batch = new ArrayList<>(expectedBatchSize);
Map<String, Payload> dedup = new HashMap<>(estimatedUniqueKeys);
~~~

`estimatedUniqueKeys` is a **capacity hint**, not a guarantee of actual count or exact bucket count. Over-sizing for a distant worst-case peak wastes heap and initialization cost on typically small workloads.

In streaming, an unexpiring dedup table still grows with new IDs. Pre-sizing does not solve **long-term memory bounds**.

## 11. Optimizing Shuffle, Joins, and Serialization

Cutting allocations inside one JVM is not enough if a distributed pipeline ships bloated payloads over the network.

### 11.1. Shrink Bytes Before Shuffling

Suppose a pipeline computes total revenue by SKU:

~~~text
Raw events → parse/validate/dedup → (sku, amount)
                                    ↓
                                 shuffle
                                    ↓
                             group / aggregate
~~~

Shuffling only **the needed SKU key and amount** instead of the entire raw JSON payload cuts network bytes. When the merge is associative and partitions do not overlap, **partial aggregation** before shuffling reduces traffic further:

~~~text
Worker A: (PEN, 10,000), (PEN, 15,000) → (PEN, 25,000)
Worker B: (PEN,  5,000), (BOOK,20,000) → (PEN,5,000),(BOOK,20,000)
Fan-in: PEN=30,000, BOOK=20,000
~~~

**Conditions:** identical VND unit, identical window/rule version, properly scoped deduplication, and an invariant-preserving merge. Never partially aggregate before a join or filter that alters which records contribute, unless proven semantically equivalent.

### 11.2. Joins and Intermediate Representations

When joining orders with a product catalog:

- Keep only reference columns actually needed by the join and downstream output.
- Avoid **joining into bloated full objects** only to project away most columns right afterward.
- If using a lookup cache, define version/TTL rules and staleness boundaries.
- When keys repeat across sources, separate join keys from event dedup keys.
- In batch hash joins, keeping the small side in memory cuts shuffle, yet underestimating its size can cause OOM.

### 11.3. Serialization Can Erase Local Gains

A compact Java object does not mean small network messages if the serializer adds verbose metadata, field names, schema headers, framing, or re-encodes repeatedly. Pick a format that:

- Has explicit schemas and compatible versioning.
- Carries no unused fields.
- Distinguishes null, missing, and delete/tombstone markers.
- Balances CPU, GC, and byte footprint.
- Preserves precision on money, timestamps, and IDs.

**Size optimization must never silently alter data definitions**: truncating monetary decimals, casting timestamps, or dropping before-images breaks downstream accuracy even if throughput jumps.

## 12. Batch, Streaming, and Distributed Execution

### 12.1. Bounded Batch

In batch jobs, balance speed and memory by:

1. Reading in appropriately sized chunks, avoiding loading everything upfront.
2. Parsing only needed fields while preserving error lineage.
3. Combining compatible operations in a single pass.
4. Accumulating per key instead of retaining per-group lists when only counts/sums are needed.
5. Setting buffer/memory budgets and disk spill for sorts/joins when supported.
6. Reconciling input, accepted, filtered, invalid, duplicate, conflict, and aggregated totals.

A batch needing **exact final results** may fail fast on integer overflow or missing critical data. Never discard bad records just to boost throughput metrics and emit incomplete totals.

### 12.2. Continuous Streaming

Streaming has an **unbounded source**, so "low allocation per record" is not enough. Bound both **concurrent in-flight records** and **retained state**:

| Question | Design Decision Needed |
| --- | --- |
| **Source read** | How many messages/batches, max buffer size? |
| **Decoding** | Which buffers can be reused and when has downstream finished reading? |
| **Deduplication** | How long are keys kept, by event time or processing time? |
| **Windows** | Tumbling/sliding/session, max open windows, allowed lateness? |
| **State** | Key count, state size, tiered RAM/disk backend? |
| **Backpressure** | How are queues, throttling, or source pauses handled when downstream lags? |
| **Retries** | Can replays arrive past the state retention horizon? |
| **Checkpoints** | Are state, offsets, and sinks recovered consistently? |

A reused buffer is safe only when the receiver **no longer holds references** when the buffer is overwritten. In asynchronous pipelines, use reference counting/ownership, defensive copies, or buffer pools with explicit release contracts.

### 12.3. Distributed and Network Costs

Across multiple workers:

- Early projection and filtering before shuffle cut network bytes.
- Partial aggregation cuts fan-in rows when combiners are valid.
- Each worker must bound **peak memory**, not cluster averages.
- Hot keys and partition skew can bottleneck one worker even with ample cluster RAM.
- Unsynchronized shared mutable state causes races and corrupted totals.
- Partition rebalancing requires state migration; never wipe dedup state just to save RAM if replays can slip through.
- Checkpointing, state serialization, and replication consume resources too; cutting hot-path objects can shift pressure onto state backends or the network.

**Do not eliminate copying everywhere**: copying across process or thread boundaries isolates ownership and failure domains. Sometimes a well-placed copy is both safer and faster than synchronizing shared mutable objects.

## 13. Measure Rather Than Guess: Profiling Performance and Correctness

### 13.1. Set Concrete Measurement Goals

Any optimization should answer:

- By how much did **bytes allocated per event** drop?
- Did **peak heap / live set** drop, or only transient short-lived objects?
- How did **throughput (events/s)** and **end-to-end p95/p99 latency** change?
- Did **GC pause time**, GC frequency, or CPU usage drop?
- Did lookup, branch, contention, or serialization costs rise elsewhere?
- Under traffic spikes, do **backpressure** and memory budgets remain stable?
- Are business outputs and error classifications **identical to the baseline**?

### 13.2. JVM Tools and Verification Techniques

| Tool / Technique | What It Observes | Notes |
| --- | --- | --- |
| **JDK Flight Recorder (JFR)** | Allocation hotspots, CPU, GC, object stats per enabled events | Requires proper config; recording adds slight overhead |
| **JVM GC logs** | GC frequency, pause duration, pre/post-GC heap usage | Does not directly identify business causes |
| **Heap dump / profiler** | Retained objects, GC root reference chains | Can be large and contain sensitive data |
| **JMH benchmark** | Throughput, average/sample time, allocations with suitable profilers | Needs warm-up, forks, dead-code-elimination guards |
| **End-to-end load test** | Lag, p95/p99, network, backpressure, sink | Reflects full connector/state/sink behavior |
| **Differential/property tests** | Equivalence between two implementations | Not a benchmark, yet mandatory before optimizing |

Example command enabling JFR on a **real Java application** per environment policy:

~~~bash
java -XX:StartFlightRecording=filename=processing.jfr,dumponexit=true -jar processing-app.jar
~~~

This is an **illustrative command**; this lesson does not require running or generating JFR files. Profile only in authorized environments on appropriate data, and never expose heap dumps holding sensitive payloads.

### 13.3. Fair Comparisons

To compare materialized vs one-pass fairly:

1. Use the exact same dataset, schema, group count, error rate, duplicate rate, and payload sizes.
2. Use the exact same JDK, GC, heap settings, CPU, and source/sink.
3. Warm up sufficiently so JIT optimizations stabilize.
4. Run multiple independent trials capturing both throughput and latency distributions—never a single timing run.
5. Do not include input setup in one side's timing while excluding it from the other when measuring the algorithm alone.
6. Prevent dead-code elimination from optimizing away unused computation.
7. Verify **output reconciliation before and after every benchmark**.

Success may mean lower **allocation rate / GC pauses** at constant throughput; not every improvement shows up in wall-clock time on tiny batches.

## 14. Common Optimization Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Calling `.toList()` after every `map/filter` | Creates multiple intermediate lists | Chain lazily or fuse loops when semantics allow |
| Using `groupingBy(..., toList())` just to compute `sum` | Retains every record inside each group | Aggregate directly per key |
| Carrying full JSON object trees through the pipeline | Extra parsing, boxing, memory retention | Push down projections / decode typed fields per contract |
| Using `List<Long>` for numeric arrays already in `long[]` | Boxing and object overhead | Primitive arrays/streams when suitable |
| Constructing `new Random/Pattern/formatter` on the hot path | Needless cost or broken behavior | Reuse safe, properly scoped configurations |
| Allocating `new StringBuilder()` per record | Excessive short-lived buffers | Reuse with strict ownership and capacity caps |
| Sharing mutable objects across threads | Races and corrupted state | Partition-local state or proper synchronization |
| Reusing buffers before async sinks finish reading | Mutated payloads, corrupted output | Ownership, defensive copies, or release protocols |
| Caching `subList` of a giant list | Pins the whole backing array alive | Copy only the needed slice when lifetime is long |
| Adopting zero-copy assuming "always faster" | Shared lifetimes, pinning, GC/race bugs | Measure bytes copied vs ownership risk |
| Massively over-sizing hash tables | Wastes heap | Measure cardinality and cap capacities |
| Switching monetary `long` to `double` to shrink objects | Financial rounding inaccuracies | Keep minor units or decimals per contract |
| Skipping validation/quarantine to "save allocations" | Bad data leaks in or vanishes | Keep classification; optimize error object construction |
| Using `parallelStream` updating a shared `HashMap` | Not thread-safe | Proper collectors or partitioned state |
| Using `Math.addExact` on sums after unguarded `int * int` | Silent overflow in intermediate multiply | `Math.multiplyExact` on widened types |
| Counting only allocated objects | Misses live set, network, CPU, GC | Measure multi-dimensionally end-to-end |

## 15. Equivalence Testing Contract During Optimization

**Resource optimization must preserve business outputs** unless a contract change is approved. A test suite should cover:

| Scenario | What Must Hold |
| --- | --- |
| Empty input | No divide-by-zero; counts/totals follow contract |
| Single valid record | Identical SKU and amount in both implementations |
| Interleaved SKUs | No cross-key state mixing |
| Identical ID and payload | Duplicates never inflate aggregates |
| Same ID, different payload | Conflict flagged; never arbitrarily overwrites |
| Null/missing/unknown SKU | Invalid with matching reason |
| Negative or zero quantity/price | Excluded from report |
| Multiply or sum exceeding `long` | Both detect overflow; never publish wrapped totals |
| Valid out-of-scope record | FILTERED; counters remain accounted for |
| Reordering independent events | Identical final aggregates |
| Reordering conflicting IDs | Explicit conflict/version policy; never assume order-independence |
| Rerun after crash | Idempotent state/sink; no double effects |
| Asynchronous buffer writes | Never mutates buffers before release |
| Late events in streaming | Honors windows and revision policy |
| Repartitioning in distributed mode | Merges accurately by key without losing state |

### 15.1. Useful Invariants

For the 13 deliveries in the example:

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}
\]

\[
13=7+2+2+1+1
\]

And for the 7 accepted events:

\[
\operatorname{sum}(\mathrm{lineAmount})
=\operatorname{sum}(\mathrm{revenueBySku})
=225000\ \text{VND}
\]

**Comparison preconditions:** both versions must receive identical inputs, identical normalization, identical order of validation/dedup/filter checks, identical `eventId` uniqueness scope, identical overflow policies, and identical rule versions.

### 15.2. What Was Measured vs Not Measured?

The Java program above **verifies output equivalence**, yet **does not measure**:

- Actual bytes allocated after JIT optimizations.
- Runtime over one million events.
- GC rate, safepoint frequency, and pause times.
- Effects of out-of-RAM inputs, disk I/O, or network.
- Dedup state cost as unique IDs scale.
- Multi-threaded or distributed efficiency.

Therefore, never claim "50% faster," "80% less RAM," or "zero allocation" solely by reading code. Correctness can be proved with invariants, but **performance must be measured**.

## 16. Self-Check

### Questions

1. Why does `.map().filter().toList()` usually materialize less than `.map().toList()` followed by `.filter().toList()`?
2. Does `new ArrayList<>(existingList)` deep-copy each object inside the list?
3. What memory risk arises if a cache keeps `subList(0,10)` of a one-million-element list?
4. Why does `ByteBuffer.slice()` avoid copying yet still risk data corruption?
5. If a pipeline only needs `sum` by SKU, why can `groupingBy(..., toList())` use far more memory than `Map<SKU,Accumulator>`?
6. For the 13 sample deliveries, what are the counts of accepted, filtered, invalid, duplicate, and conflict?
7. What are the total revenues in VND for PEN, BOOK, and USB respectively?
8. Can a one-pass optimization omit `Map<eventId,Payload>` when exact batch-wide deduplication is required?
9. Why is mutating a shared `MutableMetric` inside `parallelStream().forEach()` unsafe?
10. Why does `LongStream.sum()` not fully replace `reduce(0L, Math::addExact)` when overflow detection is required?
11. How can projection pushdown become dangerous if it drops columns needed to detect event ID conflicts?
12. A buffer is reused immediately after calling `sendAsync(buffer)`. When can corruption occur?
13. If the one-pass version creates fewer objects in source code, can we claim it is faster on every JVM?
14. Which metrics should you inspect if an optimization raises throughput yet worsens p99 latency?
15. Why are `count` and `sum` insufficient if the pipeline also tracks `min/max` with DELETE support?
16. When partially aggregating before a shuffle, what conditions guarantee merged totals across workers remain accurate?

### Suggested Answers

1. Because `map/filter` are lazy, streaming elements across steps without creating intermediate lists; only the final `.toList()` materializes the result.
2. **No.** It allocates a new list container, while element references still point to the exact same objects.
3. The view retains a reference to the backing list/array, preventing a huge backing region from being garbage-collected.
4. Because view and parent share backing storage; if upstream overwrites the buffer before downstream finishes reading, downstream sees corrupted bytes.
5. `toList()` retains every element per group, whereas an accumulator holds only fixed summary state per key.
6. **7 ACCEPTED, 2 FILTERED, 2 INVALID, 1 DUPLICATE, 1 CONFLICT**, totaling 13.
7. **PEN=30,000**, **BOOK=120,000**, **USB=75,000**, grand total **225,000 VND**.
8. **No**, unless replaced by an equivalent exact dedup mechanism; exact ID-scoped dedup must store or look up state.
9. Because an unsynchronized `HashMap` and mutable state suffer lost updates or invariant corruption when concurrent threads write to the same key.
10. Because `sum()` silently wraps on integer overflow, whereas `Math.addExact` throws on overflow.
11. Two records with the same ID and differing dropped fields could be misclassified as identical replays or vanish; keep all columns required by the contract.
12. While the async send is still in flight and the serializer/network reads that buffer. Use ownership/release tracking or defensive copying.
13. **No.** JIT, locality, branching, GC, I/O, and dataset size all matter; benchmark on the target workload.
14. Measure **allocation bytes/event, live set, GC pauses, p95/p99 latency, throughput, CPU, and lag/backpressure**, alongside result reconciliation.
15. Because deleting the record holding the current min/max leaves insufficient information to determine the next extremum without extra state or recomputation.
16. Partials must share identical key/window/version/unit definitions, cover non-overlapping deliveries, use an associative merge, and have retry-safe sinks.

## Key Takeaways

- **Reducing intermediate representations** cuts scans, reference copies, temporary objects, and live memory, yet **must never change pipeline semantics**.
- **The Stream API does not materialize after every `map/filter`**; `toList`, `sorted`, `distinct`, collectors, and state boundaries drive most retention costs.
- **Projection/filter pushdown and partial aggregation** often save far more bytes than object-level micro-tuning, provided validation, dedup, and business rules stay intact.
- **Per-key accumulators** save memory over keeping all elements when only `count/sum` is needed, while exact deduplication still carries state proportional to unique event keys.
- **Zero-copy is controlled data sharing**, not zero allocation; views, buffer pools, and mutable state all demand strict ownership, lifetime, and thread-safety contracts.
- **Batch, streaming, and distributed execution** carry distinct cost profiles: heap, GC, state, checkpoints, network, shuffle, backpressure, and retries.
- **Never claim faster execution or lower RAM without measuring**; run end-to-end benchmarks and reconcile results before and after every optimization.

In **DATA_PROCESSING**, the ultimate goal is not allocating the fewest objects—it is building a pipeline that is **data-accurate, result-correct, recoverable, and resource-bounded**. Eliminate only copies, allocations, and intermediate representations that **are unnecessary for contracts, safety, or verifiability** across normalization, filtering, transformation, joining, grouping, and aggregation.
