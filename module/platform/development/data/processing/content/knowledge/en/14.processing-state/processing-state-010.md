# Preventing Shared Mutable State Across Processing Runs

> **Chapter:** Processing State  
> **Module:** DATA_PROCESSING — Designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, load throttling, errors, and result verification.

A program calculating regional revenue runs once with 100 transactions and returns the right result. When run again with 10 new transactions, it returns the revenue of **all 110 transactions**. The bug might not lie in the money formula or `groupingBy`, but in a `static Map` reused across both executions. Worse still when two jobs run concurrently: each job can observe the other's updates or even trigger data races.

In DATA_PROCESSING, **mutable state** is not inherently wrong. Counters, temporary hash tables, accumulators, keyed state, and windows are essential tools. Risk arises when that state **is shared beyond a single run's ownership boundary**, mutated by multiple threads without a synchronization contract, or outlives its permitted business lifecycle.

**Core principle:** every processing run must have an explicit state ownership boundary. Mutating state **inside a controlled boundary** is fine, yet never leak mutable objects outward or share one accumulator across runs when independent results are expected.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish transient per-element, per-run, per-key, per-window, and long-lived application state.
2. Spot state-sharing bugs caused by `static` fields, singletons, caches, shared accumulators, `ThreadLocal`, and closures capturing mutable variables.
3. Design Java stages taking explicit inputs, owning local accumulators, and returning immutable snapshots.
4. Use `Stream.map`, `filter`, `collect`, `groupingBy`, and custom `Collector`s without misusing side effects or a shared mutable identity.
5. Distinguish **thread safety** from **run isolation** and **replay determinism**.
6. Apply ownership boundaries across batch, keyed state, event-time windows, TTL, checkpoints, retries, and distributed execution.
7. Verify that independent runs, concurrent runs, replays, and multi-partition jobs never cross-contaminate counts or totals.

## 2. "State" Spans Multiple Lifecycles

State is any retained information that influences subsequent operations: running totals, seen event IDs, reference tables, grouping maps, watermarks, cached results, or pointers to the latest version.

| Ownership Scope | Example | Intended Lifetime | Risk if Misused |
| --- | --- | --- | --- |
| **Single element** | Temp variables while parsing amount, normalizing region | Duration of one record transform | Reusing mutable objects lets later records overwrite earlier ones |
| **Single run / batch** | `Map<Region, SummaryAcc>` for one job | From run start until result return | Subsequent jobs inherit stale numbers; concurrent runs contaminate each other |
| **Single key** (*keyed state*) | `seenEventIds` for one customer/order | Per key's retention and checkpoint rules | Distinct keys share state; cross-entity dedup errors |
| **Time window** | Revenue accumulator for `(region, windowStart)` | Until window closes and lateness expires | One window leaks into another; double-counting on late events |
| **Stateful session** | User login session or shopping cart | Per session ID and business TTL | Mixing data across sessions or tenants |
| **Application-wide** | Immutable rule tables, versioned configs | Lifetime of config/snapshot version | Mid-flight mutations make identical inputs yield different results |
| **Durable storage** | Changelogs, checkpoints, state DB, progress watermarks | Across restarts per system contract | Recovery inconsistent with published outputs |

**Not all application-wide state must be banned.** A `static final Map` built via `Map.of` holding immutable values that never mutate within a config version can be shared safely. What must be avoided is **allowing one processing run to mutate state affecting another run outside the contract**.

For instance, the same `BigDecimal` instance can be referenced by many records because `BigDecimal` is immutable; conversely, one `ArrayList` or `HashMap` can be mutated from multiple places, so ownership or defensive copying is mandatory.

## 3. Identifying Common Failure Patterns

### 3.1. `static` Fields Holding Accumulators

```java
// Bad pattern: every call shares one mutable map.
static final Map<String, BigDecimal> TOTAL_BY_REGION =
    new HashMap<>();

static void processSale(Sale sale) {
    TOTAL_BY_REGION.merge(
        sale.region(), sale.amount(), BigDecimal::add
    );
}
```

The `final` keyword prevents reassigning `TOTAL_BY_REGION` to another map; it **does not prevent mutating map contents**. After run 1, data lingers in the map. Run 2 adds onto stale entries. With multiple threads, `HashMap` is not even thread-safe for concurrent writes.

A "quick fix" like calling `TOTAL_BY_REGION.clear()` before each run merely hides the bug in sequential runs. If run B calls `clear()` while run A is mid-summation, A's data gets wiped. Because **the ownership boundary is wrong**, adding `clear` cannot establish isolation.

### 3.2. Singleton Services Retaining Previous Request State

```java
class ReportService {
    private final Map<String, Long> counts = new HashMap<>();

    Map<String, Long> process(List<Sale> sales) {
        for (Sale sale : sales) {
            counts.merge(sale.region(), 1L, Long::sum);
        }
        return counts;
    }
}
```

If `ReportService` is reused across a server or dependency-injection container, every `process` call shares `counts`. Returning `counts` directly also lets callers mutate the service's internal state, creating bidirectional ownership bugs.

**Fix:** move the accumulator into a local variable inside `process` and return an immutable copy. If a service genuinely must maintain cross-request state, design it explicitly as keyed stateful storage with transactions, synchronization, and retention—never an accidental request accumulator stuck in a field.

### 3.3. Closures Capturing Mutable Collections

```java
// Wrong: shared mutation via lambda, especially with parallelStream.
List<String> ids = new ArrayList<>();

events.parallelStream()
    .forEach(event -> ids.add(event.eventId()));
```

`ArrayList` is unsafe for concurrent adds; furthermore, even with `Collections.synchronizedList`, the stream causes external side effects and produces non-deterministic order. If `ids` lives outside the method or persists across calls, it also leaks across runs.

Usually a better choice:

```java
List<String> ids = events.parallelStream()
    .map(Event::eventId)
    .toList();
```

Here the Stream manages collection internally without a callback-mutated variable. Java 16+'s `toList()` returns an unmodifiable list.

### 3.4. Caches Disguised as Processing State

A reference-table cache can be shared across jobs when read-only and explicitly versioned. However, if an enrichment job both reads and mutates the cache per incoming event, other jobs can observe half-updated versions.

Separate **published configuration/reference snapshots** from **per-job accumulators**. Build and validate reference snapshots completely before swapping an immutable reference at version boundaries; never mutate maps concurrently read by workers.

## 4. Thread-Safe Does Not Mean Isolated Across Runs

A `ConcurrentHashMap` or `AtomicLong` prevents certain low-level races on individual operations, yet does not stop two jobs from mixing their data inside the same variable.

| Property | Question | Example |
| --- | --- | --- |
| **Thread safety** | When two threads act concurrently, do structures stay valid and obey sync contracts? | `ConcurrentHashMap.merge` updates one key safely |
| **Run isolation** | Are two calls `process(A)` and `process(B)` independent in inputs and accumulators? | Each call creates fresh maps/collectors |
| **Determinism** | Same inputs, rules, and reference version—regardless of task completion order—yield identical results? | `BigDecimal` addition, canonical keys, deterministic comparators |
| **Idempotency** | Does retrying the same effect avoid inflating outputs? | `eventId` dedup, keyed sink upserts |
| **Durability** | Does crash/restart recover committed state? | Coordinated checkpoints, transactions, or consistency protocols |

**A program can be thread-safe yet wrong for the business.** A shared `AtomicLong total` across 10 requests still sums all 10 requests together, even though every increment is atomic and loses zero updates.

Likewise, wrapping `process` in `synchronized` stops two threads from running on the object concurrently, yet **does not clear the previous run's numbers**. Synchronization arbitrates access; deciding who owns state and when its lifecycle ends is a design problem.

## 5. Ownership Model: Immutable Inputs, Local Accumulators, Snapshot Outputs

An easily testable design separates three zones:

```mermaid
flowchart TD
    A["Immutable input / snapshot for run A"] --> B["Run A: parse → normalize → filter"]
    B --> C["Accumulator A: private mutable state"]
    C --> D["Result A: immutable snapshot"]
    E["Immutable input / snapshot for run B"] --> F["Run B: parse → normalize → filter"]
    F --> G["Accumulator B: private mutable state"]
    G --> H["Result B: immutable snapshot"]
    R["Read-only versioned reference snapshot"] --> B
    R --> F
    D --> I["Consumers / sink"]
    H --> I
```

From the diagram:

1. Input `List` must have a clean ownership boundary. If callers might mutate the list mid-run, `List.copyOf(input)` snapshots list structure, though **it does not deep-copy** elements.
2. Each `run(...)` call receives a **fresh accumulator**. Never borrow an accumulator from a previous run or retain a mutable collection accessible to callers.
3. All mutations occur inside the owned accumulator. Once complete, convert to immutable data types before returning.
4. Outputs should carry `ruleVersion`, `referenceVersion`, windows, and reconciliation counts/metrics, without exposing internal maps to caller edits.
5. Sharing **immutable reference snapshots** is valid; sharing **active revenue-summing maps** across independent runs is wrong.

### Pure Functions and Local Mutable State

A stage like `canonicalizeRegion(String)` should ideally be pure: identical input and rule version always produce the same output with zero external mutation.

Conversely, `aggregate` may use a `HashMap` and mutable accumulators for performance. That is completely acceptable when state is created **inside the invocation**, never shared across invocations, and never exposed afterward. **You do not need every object immutable at every nanosecond**; ownership boundaries and snapshot publication are what matter.

## 6. Java 17: Each Run Owns Its Own Accumulator

The example below processes sales events by region and 5-minute window. Two batches can run sequentially or concurrently without mixing counts or revenue.

Assumptions:

- `Event` is already parsed, normalized, and input-validated; timestamps are `Instant`, amounts are non-negative `BigDecimal` in a single currency.
- `eventId` is unique within each normalized batch; retries/revisions must be deduplicated at an earlier stage before summing.
- Every `run` creates its own `SummaryAcc` instances and returns a `Report` of immutable `Summary` objects.
- Five-minute windows are half-open intervals in **UTC event time**; processing time never substitutes for event time.
- Uses `Math.addExact` to catch `long` count overflows instead of silent wraparound.
- Code focuses on **state isolation**, not streaming engines or end-to-end exactly-once checkpoints/sinks.

Save as `IsolatedProcessingStateDemo.java` and run with Java 17+:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class IsolatedProcessingStateDemo {
    record Event(
        String eventId,
        String region,
        Instant eventTime,
        BigDecimal amount
    ) {
        Event {
            eventId = Objects.requireNonNull(
                eventId, "eventId").strip();
            region = Objects.requireNonNull(
                region, "region").strip().toUpperCase(Locale.ROOT);
            Objects.requireNonNull(eventTime, "eventTime");
            Objects.requireNonNull(amount, "amount");

            if (eventId.isBlank()
                    || !Set.of("HCM", "HN").contains(region)
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record WindowKey(String region, Instant start) {
        WindowKey {
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(start, "start");
        }
    }

    // Result object holds only immutable values.
    record Summary(long count, BigDecimal amountTotal) {
        Summary {
            Objects.requireNonNull(amountTotal, "amountTotal");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }
    }

    record Report(
        Map<WindowKey, Summary> byWindow,
        int acceptedEventCount
    ) {
        Report {
            // Copy map to avoid exposing collector's mutable map.
            byWindow = Map.copyOf(
                Objects.requireNonNull(byWindow, "byWindow"));
            if (acceptedEventCount < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }
    }

    // Used only inside Collectors; never store in a static field.
    static final class SummaryAcc {
        private long count;
        private BigDecimal amountTotal = BigDecimal.ZERO;

        void add(Event event) {
            count = Math.addExact(count, 1L);
            amountTotal = amountTotal.add(event.amount());
        }

        SummaryAcc merge(SummaryAcc other) {
            // Two separate accumulators supplied by collector.
            count = Math.addExact(count, other.count);
            amountTotal = amountTotal.add(other.amountTotal);
            return this;
        }

        Summary snapshot() {
            return new Summary(count, amountTotal);
        }
    }

    static WindowKey keyOf(Event event) {
        long seconds = event.eventTime().getEpochSecond();
        long windowStart =
            Math.floorDiv(seconds, 300L) * 300L;

        return new WindowKey(
            event.region(), Instant.ofEpochSecond(windowStart));
    }

    static Report run(List<Event> input, boolean parallel) {
        // Structural snapshot of input. Event records hold only
        // immutable String, Instant, BigDecimal fields.
        List<Event> events = List.copyOf(
            Objects.requireNonNull(input, "input"));

        Stream<Event> source = parallel
            ? events.parallelStream()
            : events.stream();

        Map<WindowKey, Summary> grouped = source.collect(
            Collectors.groupingBy(
                IsolatedProcessingStateDemo::keyOf,
                Collector.of(
                    SummaryAcc::new,
                    SummaryAcc::add,
                    SummaryAcc::merge,
                    SummaryAcc::snapshot
                )
            )
        );

        return new Report(grouped, events.size());
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void checkSummary(
        Report report, WindowKey key,
        long expectedCount, String expectedAmount
    ) {
        Summary summary = report.byWindow().get(key);
        check(summary != null, "Missing window: " + key);
        check(summary.count() == expectedCount,
            "Wrong count for " + key);
        check(summary.amountTotal().compareTo(
                new BigDecimal(expectedAmount)) == 0,
            "Wrong total for " + key);
    }

    public static void main(String[] args) throws Exception {
        List<Event> firstBatch = List.of(
            new Event("e1", " hcm ",
                Instant.parse("2026-11-29T01:01:00Z"),
                new BigDecimal("100.00")),
            new Event("e2", "HCM",
                Instant.parse("2026-11-29T01:02:00Z"),
                new BigDecimal("50.00")),
            new Event("e3", "HN",
                Instant.parse("2026-11-29T01:03:00Z"),
                new BigDecimal("20.00"))
        );

        List<Event> secondBatch = List.of(
            new Event("e4", "HCM",
                Instant.parse("2026-11-29T01:06:00Z"),
                new BigDecimal("7.00")),
            new Event("e5", "HCM",
                Instant.parse("2026-11-29T01:07:00Z"),
                new BigDecimal("3.00"))
        );

        WindowKey firstHcm = new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:00:00Z"));
        WindowKey firstHn = new WindowKey(
            "HN", Instant.parse("2026-11-29T01:00:00Z"));
        WindowKey secondHcm = new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:05:00Z"));

        // Run sequentially multiple times.
        Report a1 = run(firstBatch, false);
        Report b1 = run(secondBatch, false);
        Report a2 = run(firstBatch, false);

        check(a1.equals(a2), "First run leaked mutable state");
        check(a1.acceptedEventCount() == 3, "Wrong run A count");
        check(b1.acceptedEventCount() == 2, "Wrong run B count");
        checkSummary(a1, firstHcm, 2L, "150.00");
        checkSummary(a1, firstHn, 1L, "20.00");
        checkSummary(b1, secondHcm, 2L, "10.00");
        check(!b1.byWindow().containsKey(firstHcm),
            "Run B contains state from run A");

        // Stream can collect in parallel because supplier creates
        // fresh SummaryAcc instances; combiner merges validly.
        Report aParallel = run(firstBatch, true);
        check(a1.equals(aParallel),
            "Sequential/parallel results differ");

        // Concurrent runs still own separate collectors.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<Callable<Report>> tasks = List.of(
                () -> run(firstBatch, true),
                () -> run(secondBatch, true)
            );
            List<Future<Report>> results = pool.invokeAll(tasks);
            check(results.get(0).get().equals(a1),
                "Concurrent run A was contaminated");
            check(results.get(1).get().equals(b1),
                "Concurrent run B was contaminated");
        } finally {
            pool.shutdown();
        }

        // Snapshot result cannot be mutated by caller.
        try {
            a1.byWindow().clear();
            throw new AssertionError("Report map must be immutable");
        } catch (UnsupportedOperationException expected) {
            // Snapshot policy works.
        }

        System.out.println(
            "Run A HCM: " + a1.byWindow().get(firstHcm));
        System.out.println(
            "Run B HCM: " + b1.byWindow().get(secondHcm));
        System.out.println("Isolation: PASS");
    }
}
```

Semantic output:

```text
Run A HCM: Summary[count=2, amountTotal=150.00]
Run B HCM: Summary[count=2, amountTotal=10.00]
Isolation: PASS
```

### Why Does This Example Isolate Runs Cleanly?

1. Each `run` builds a fresh `Stream` from input. No `static` mutable variable or singleton field survives after return.
2. `Collector.of(SummaryAcc::new, ...)` invokes the supplier to allocate **new accumulators** during collection. `SummaryAcc` is mutable yet never handed to callers or other runs.
3. `groupingBy` builds per-`WindowKey` groups fresh for each collection. `merge` sums counts and amounts; both are associative under the demo's assumptions.
4. `SummaryAcc.snapshot()` converts into an immutable `Summary`. `Report` copies the map via `Map.copyOf`, so published results hold zero references to mutable accumulators.
5. `Event` is a record of immutable fields. `List.copyOf` copying only list structure **is sufficient here**, though not universally sufficient for mutable element types.
6. Using `events.parallelStream()` needs no shared mutable map. Note this relies on a **properly structured parallel collector**, which does not mean every computation yields identical display ordering or identical speed in parallel.
7. Both batches share region HCM yet **differ in windows and run scopes**. Batch B's results inherit zero accumulator state from batch A.

**Limitations:** no dedup/revision stage, no external source reads, no checkpoints, and no crash recovery. The example tests function-level isolation, not end-to-end exactly-once guarantees.

## 7. Stream API: State Accumulation Patterns to Avoid

### 7.1. Never Reuse One Mutable Accumulator as `reduce` Identity

```java
// Violates reduce contract with mutable identity.
// Parallel streams readily expose the bug as branches
// share the same identity object.
List<String> sharedIdentity = new ArrayList<>();

List<String> result = events.parallelStream()
    .reduce(
        sharedIdentity,
        (acc, event) -> {
            acc.add(event.eventId());
            return acc;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

`reduce(identity, accumulator, combiner)` requires contract-compliant combining, and **the identity must never serve as a shared mutable container**. On parallel streams, tasks reference and mutate the same identity, duplicating items or causing races.

To build a list, use `map(...).toList()`, or `collect` with a supplier creating fresh collections:

```java
List<String> ids = events.parallelStream()
    .map(Event::id)
    .collect(Collectors.toList());
```

`Collectors.toList()` makes no guarantee about the concrete type or immutability of the returned list; in Java 17, `toList()` is a clean choice when an unmodifiable result suffices.

### 7.2. Collector Suppliers Must Create **New** Instances, Not Return a Shared One

```java
SummaryAcc oneSharedAcc = new SummaryAcc();

// Wrong: every accumulator initialization gets the same object.
Collector<Event, SummaryAcc, Summary> badCollector =
    Collector.of(
        () -> oneSharedAcc,
        SummaryAcc::add,
        SummaryAcc::merge,
        SummaryAcc::snapshot
    );

// Right: each supplier call creates a fresh object.
Collector<Event, SummaryAcc, Summary> goodCollector =
    Collector.of(
        SummaryAcc::new,
        SummaryAcc::add,
        SummaryAcc::merge,
        SummaryAcc::snapshot
    );
```

**A `Collector` itself can be reused as a pure definition** if its supplier creates fresh instances and its functions neither read nor mutate external mutable state. It is the *accumulator instance* that must remain scoped. Do not view `static final` collector declarations as inherently wrong; check whether they capture mutable objects.

### 7.3. `forEach` and `peek` Are Not Reliable State Mechanisms

`peek` is primarily for observation/debugging. Under pipeline optimizations, never rely on `peek` side effects to update core data; intermediate operations may not run if a terminal operation short-circuits or omits elements differently than you expect.

`forEach` on parallel streams invokes callbacks in non-deterministic order. `forEachOrdered` enforces encounter order on ordered streams, yet **does not create database transactions** and cannot isolate a shared accumulator across runs.

### 7.4. Never Mistake `groupingByConcurrent` for "Everything Is Safe"

`groupingByConcurrent` uses a concurrent map and can speed up unordered accumulation. That does not permit user-supplied functions to read/write unprotected global variables. Moreover, if downstream requires encounter-ordered lists or non-associative logic, pick another collector and explicit output sorting.

## 8. Immutable Snapshots Do Not Mean "Deep Freeze"

Another bug occurs when returning `Map<String, List<MutableRow>>`:

```java
Map<String, List<MutableRow>> groups = ...;
Map<String, List<MutableRow>> readOnly = Map.copyOf(groups);
```

`Map.copyOf` protects only the **outer map structure**. Inner lists and `MutableRow` objects remain mutable; consumers can still see results change after a job completes.

For meaningful snapshots:

- Use `record`s/DTOs with immutable fields for result elements.
- Copy each inner list via `List.copyOf` or an immutable structure before copying the outer map.
- If elements contain `byte[]`, `Date`, `StringBuilder`, mutable `List`s, or arrays, defensively copy in constructors/getters per contract.
- Never publish internal accumulator references to consumers, even via a `final` field.

Example with immutable records:

```java
record ItemView(String id, BigDecimal amount) {}

Map<String, List<ItemView>> snapshot =
    sourceGroups.entrySet().stream()
        .collect(Collectors.toUnmodifiableMap(
            Map.Entry::getKey,
            entry -> List.copyOf(entry.getValue())
        ));
```

This assumes `sourceGroups` holds immutable, non-`null` `ItemView` instances. `toUnmodifiableMap` rejects `null` keys/values; `List.copyOf` also rejects `null` elements. That is a sound policy for pre-validated data, provided dirty records route to an explicit error branch.

### Ownership Contracts Across Stage Boundaries

| Boundary | Pass Downstream | Avoid |
| --- | --- | --- |
| Read → Normalize | Raw DTO/snapshot with clear ownership | Letting downstream mutate a source buffer reused by the producer |
| Normalize → Filter | Immutable canonical DTO | Calling `setRegion` on a shared original object |
| Filter → Group | Immutable record with stable key | HashMap keys mutable after insertion |
| Group → Aggregate | Scoped collector/accumulator | One `static SummaryAcc` shared across groups |
| Aggregate → Sink | Immutable snapshot, version, and lineage | Handing internal accumulator maps to the sink to edit |
| Retry/Replay → Aggregate | Event with ID/version, contracted dedup | Re-adding onto old state without idempotency |

Stream stages typically execute *lazily* and interleave element-by-element; ownership boundaries must hold even when stages do not process whole batches sequentially as diagrams suggest.

## 9. Which States Are **Allowed** to Persist Across Runs?

Some business needs **intentionally** keep long-lived state, such as:

- Real-time regional revenue from start of day through now.
- Processed ID lists for deduplication within a retention horizon.
- Login session or shopping cart state keyed by session ID.
- Aggregations for unclosed time windows.
- Shared reference tables pinned by version.

The problem is not longevity itself, but whether **business scope is explicitly defined and controlled**.

| Intentional State | Key Scope | Updated When | Evicted or Closed When |
| --- | --- | --- | --- |
| Windowed revenue | `(region, windowStart)` | Valid event in window; justified corrections | After publishing and allowed lateness/retention expiry |
| Deduplication | `(tenantId, eventId)` or `(eventId, revision)` | Event arrivals, retries, corrections | Per TTL/retention policy; document boundaries |
| Customer profile at event time | `(customerId, validFrom)` | Effective-dated reference updates | Per history and audit requirements |
| Session | `sessionId` | Events in same session | When session closes or TTL expires |
| Batch job | `runId` or run-local variables | Events within that batch only | Run finishes and accumulators release |
| Config/reference snapshot | `referenceVersion` | Built and published atomically | Once no consumer uses that version |

**Never use a global variable relying on a convention** like "we'll clear it before every request" to represent these scopes. Express scopes through types, keys, versions, contexts, and code/framework-managed lifecycles.

## 10. Batch: Preventing Cross-Run and Retry Leakage

For finite batches, the structure is usually clean:

```text
runId + immutable input + ruleVersion + referenceVersion
            ↓
validate → normalize → filter → group/aggregate
            ↓
       private accumulator
            ↓
 immutable report + metrics + runId
            ↓
     release temporary state
```

An isolated job design requires:

1. **Creating accumulators inside the run**, never storing them in static/singleton fields across runs.
2. **Pinning the input snapshot** or input boundary; if sources mutate mid-run, define source isolation/transaction semantics.
3. **Pinning rule/reference versions** for the whole run, or tagging versions per record when mid-run changes are intentional.
4. **Never mutating shared input objects.** Reusing one mutable raw DTO across lines can fill a result list with references all pointing to the last line!
5. **Returning result snapshots** and releasing buffers/accumulators when the run exits—including failure paths. In Java, try-with-resources handles closeable resources cleanly.
6. **Retrying from consistent points.** If a run fails after writing half a report and reruns, never add new numbers onto the partial report unless sinks support upserts/idempotency.
7. **Distinguishing runs from data versions.** Two `runId`s may process the same dataset; comparing outputs requires version metadata and controlled side effects.

If a user clicks "rerun report," the new run's accumulators must start from the aggregation's identity element—not values displayed from the previous attempt.

### Bugs from Reused Objects While Reading Files

Some reader libraries reuse buffers to cut allocations. Appending the same mutable object repeatedly to a list leaves multiple elements pointing at one instance. Parsing each line into a fresh immutable `record` at the read boundary isolates each record and prevents the bug.

This relates to **aliasing**: two variables pointing at the same mutable object. In data processing, aliasing allows normalization mutations to corrupt raw audit records.

## 11. Streaming: Keyed State, Windows, Checkpoints, and TTL

Unlike batch, streaming normally **requires** state spanning multiple events. You cannot start from an empty map per event when computing running counts. Instead, state must be **partitioned by exact key, window, and validity duration**—rather than one JVM-wide `static Map`.

```mermaid
flowchart LR
    A["Event + eventId + eventTime"] --> B["Validate / normalize"]
    B --> C["Partition/keyBy(region)"]
    C --> D["Event-time window"]
    D --> E["Keyed state (region, window)"]
    E --> F["Update accumulator"]
    F --> G["Checkpoint / emit snapshot"]
    G --> H["Sink upsert/retraction"]
    I["Watermark / allowed lateness"] --> E
    I --> G
    J["TTL / cleanup"] --> E
```

### 11.1. Keyed State Is Shared Only Within the Exact Key

For HCM and HN, events must update two independent accumulators. If an HCM record touches HN state through a shared `currentAccumulator` variable, results cross-contaminate even under sequential execution.

In streaming frameworks, engines manage and checkpoint keyed state; a single Java operator instance may process millions of events. Thus **never equate one operator instance with one business key**. Use the framework's keyed state API, or manage per-key maps with explicit isolation and concurrency controls.

### 11.2. Window State and Event Time

One region spans many windows; state must at least distinguish `(region, windowStart)` for 5-minute window totals.

Example:

```text
HCM / [01:00, 01:05):   amountTotal = 150
HCM / [01:05, 01:10):   amountTotal = 10
HN  / [01:00, 01:05):   amountTotal = 20
```

Never keep one `HCM` accumulator and call it the *current window* if events can arrive late. An event with event time 01:04 arriving after a 01:07 event still belongs to the 01:00 window if allowed lateness permits.

### 11.3. TTL and State Cleanup

Keeping all state forever exhausts memory. Base retention/TTL on:

- Maximum accepted lateness for late events.
- Retry and dedup-ID policies.
- Watermarks and window closing rules.
- Backfill, historical correction, and reconciliation requirements.
- Resource budgets, key skew, and open window volumes.

**TTL is not proof an event will never return.** Once dedup state expires, replayed events may be treated as new. If permanent duplicate prevention is required, pair with durable storage, sink unique keys, or document accepted boundaries.

### 11.4. Checkpointed State Must Match Source Progress and Sinks

Dangerous scenarios:

1. Operator updates `seenEventIds`, then crashes before writing results to the sink.
2. Or sink receives new amounts/totals while the state checkpoint fails.
3. On restart, the same message replays and yields unexpected outcomes.

Neither `ConcurrentHashMap` nor `synchronized` solves this fully. You need coordinated checkpoints/transactions aligned across source offsets, operator state, and sinks. **End-to-end exactly-once** holds only when the full path honors the contract—not merely because one stage uses a local collector.

### 11.5. Corrections and Subtracting Old Contributions

If `eventId=E1` previously added 100 to HCM 01:00, and a new revision changes it to 120 in HN 01:05, a sound stateful engine must:

```text
HCM / 01:00: subtract 100
HN  / 01:05: add 120
```

Never add 120 to the new state while leaving 100 inside the old state. Track prior contributions by event ID/version or use changelogs/retractions to compute exact deltas. Long-lived state is fine, **yet only shared across events belonging to the same tracked entity/scope**—never across unrelated runs.

### 11.6. Backpressure and Open State Volume

When arrival rates exceed processing capacity, **backpressure** lengthens queues, stalls watermarks, and keeps windows open in state longer than expected. Putting a counter inside a global mutable map cannot handle the load and makes state cleanup and ownership harder. Track `processing lag`, `event-time lag`, active keys, unclosed windows, checkpoint size, and cleanup rates. Local per-key pre-aggregation, scaling capacity, or throttling sources can help while preserving event uniqueness, window keys, and late-data contracts.

## 12. Distributed: Per-Partition Isolation Fails If Rules or Merges Are Wrong

In distributed execution, each worker maintains local accumulators, then the engine merges results by key.

Example HCM sum across three partitions:

```text
Partition 0: (count=2, amount=100)
Partition 1: (count=1, amount=50)
Partition 2: (count=0, amount=0)

Merge:       (count=3, amount=150)
```

Designs must satisfy:

1. **No mutable accumulator shared across processes**; each worker owns its state or uses a transactionally consistent store.
2. **Associative merge:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)` semantically. `BigDecimal` addition works if units match and intermediate groups do not round differently.
3. **True identity element:** empty summary with count 0, amount 0.
4. **Consistent, canonical group keys** across partitions. One node using `" hcm "` and another `"HCM"` splits into two groups without identical canonicalization.
5. **Independence from task completion order** when picking winners, top-K, or "latest values"; enforce deterministic sequences/tie-breakers.
6. **Prevent double-counting retries** at source–state–sink boundaries. An event routed to two workers during rebalancing must not contribute twice if uniqueness is contracted.
7. **Consistent rule/reference versions**: two workers running two rule versions over the same event type produce skewed results even with spotless per-worker state.

Some aggregates cannot merge from displayed scalars alone. **Averages** need `(sum, count)`; **standard deviation** needs proper statistical accumulators; **top-K** needs candidate sets and a global comparator; **distinct counts** need dedup structures or defined approximations. Never average per-partition `double average`s when partition sizes differ.

### Key Skew and Hotspots

If 90% of events hit one region, the partition holding that hot state bottlenecks. Local pre-aggregation before merging works when safe, or technical sub-key splitting combined under explicit rules. Load-splitting must never turn one event into multiple contributions or route corrections for the same ID to uncoordinated accumulators.

## 13. Things That Look "Local" Yet Still Leak State

### `ThreadLocal` Is Not `RunLocal`

`ThreadLocal` scopes values per **thread**. In a thread pool, one thread can serve run A and then run B; `ThreadLocal` state leaks unless `remove()`d or explicitly reset.

```java
static final ThreadLocal<List<String>> IDS =
    ThreadLocal.withInitial(ArrayList::new);

void process(String id) {
    IDS.get().add(id);
}
```

This code does not guarantee a fresh list per run. On pooled server threads, `ThreadLocal` also risks pinning large objects longer than needed. When `ThreadLocal` is mandatory for contexts like trace IDs, initialize and `remove()` inside `try/finally`; for result accumulators, pass run contexts explicitly or use local collectors instead of abusing thread-local state.

### Object Pools and Reused Buffers

A pooled `StringBuilder` or `byte[]` may be reused across parsed lines. Passing that buffer directly into a result DTO lets consumers observe data mutating once the buffer returns to the pool. Enforce ownership: when borrowed, who may mutate, when snapshots copy bytes, and drop references before returning to the pool.

### Mutable Config Variables in Closures

A lambda may capture a reference to a mutable configuration map:

```java
Map<String, String> aliases = mutableAliases;

Function<String, String> normalize =
    value -> aliases.getOrDefault(value, value);
```

Even if `aliases` is never reassigned, **the map's contents can still mutate**. Two runs on identical inputs yield different outputs if aliases change mid-flight. When reproducibility is needed, pass versioned immutable snapshots into each run.

### Cross-Tenant Shared State

Beyond batches and requests: a global map keyed solely by `eventId` can mix identical IDs across two tenants. For persistent state, include full identity scopes such as `(tenantId, eventId)`, paired with appropriate retention and access controls. Missing namespaces are data-isolation bugs, not mere counting bugs.

## 14. Optimizations and Trade-Offs

| Approach | Strength | Limitation |
| --- | --- | --- |
| Pure `map` + immutable DTO | Easy to understand, test, parallelize | Higher object allocation rate |
| Collector with **local** mutable accumulator | Fast, clean grouping/aggregation | Needs valid combiner; never expose accumulator |
| Shared immutable reference snapshot | Avoids copying lookup tables per event | Requires version management and atomic swaps |
| `ConcurrentHashMap` for intentional state | Concurrent per-key updates | Provides no run isolation; compound ops may need txns |
| Actor / keyed operator state | Partitioned by key with controlled mutations | Needs checkpoints, state TTL, rebalance handling |
| Copy-on-write snapshot | Consistent reads while producer swaps versions | Memory overhead / snapshot copy cost |
| Per-run large map | Simple isolation | High RAM cost if many runs execute concurrently |
| Persisted state / changelog | Crash-recoverable, auditable | Consistency, replay, and retention complexity |

The goal is not banning mutation outright. A private `SummaryAcc` allocates less than instantiating a fresh `Summary` on every event. The goal is **confining mutation behind clear ownership**, using safe structures, and converting to immutable snapshots before sharing.

Performance-wise, track active runs, key/window counts, state bytes, allocations, GC, throughput, processing latency, checkpoint duration, backlogs, and late-event rates. One global lock may be thread-safe while serializing all jobs; per-run private collectors usually eliminate batch accumulator locking altogether.

## 15. Error Handling and State Cleanup

A run may fail during parsing, normalization, lookup, or aggregation. When accumulators live in global fields, mid-run failures leave partial data poisoning the next run. When state is method-owned, an escaping exception prevents consumers from seeing local data unless a reference was prematurely published.

Explicitly decide:

- **Fail-fast vs. quarantine:** does one bad record halt the batch or route to a side output while processing continues?
- **Partial results:** if partial outputs reached the sink, do retries upsert, overwrite, version, or roll back?
- **Cancellation:** on job cancel, temporary state must free; external resources close via `try/finally` or `try-with-resources`.
- **Timeouts:** timed-out requests may leave background tasks mutating shared state; enforce lifecycle cancellation and block writes past completion deadlines.
- **Checkpoints:** does saved state match source offsets and committed sink outputs?
- **Metrics:** received, succeeded, failed, duplicate, and correction counts need well-defined denominators/stage boundaries.

Never "fix" parse errors by fabricating `0` amounts and summing them; that makes outputs look clean while hiding data bugs. Error states and data lineage must also be properly versioned and recorded.

## 16. Verifying Zero State Leakage

Correctness on a single run does not prove isolation. Test **sequentially and concurrently** with varied inputs.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Run A twice | `run(A) → run(A)` | Identical outputs; no double-accumulation |
| Interleaved runs | `run(A) → run(B) → run(A)` | Second run A matches first run A |
| Parallel runs | A and B execute on concurrent threads | Each output reflects only its own input |
| Shared keys across runs | Both A and B contain region HCM | A's totals never mix with B's |
| Same input, seq vs. parallel | `stream()` and `parallelStream()` | Matching per-key totals and counts |
| Unmodifiable output | Caller calls `clear()/put()` on result map | Fails; snapshot stays intact |
| Input mutated post-snapshot | Caller edits original list (if API allows) | Snapshotted run preserves input structure |
| Mutable elements | Input objects hold lists/arrays | Defensively copied or explicitly not deep-immutable |
| Collector supplier | Multiple supplier invocations | Returns independent accumulators |
| Exception exit | Run fails mid-way, followed by new run | Next run sees zero leftover data |
| Thread pool reuse | Two jobs share one pool thread | Zero state carried over via `ThreadLocal` |
| Multiple windows per key | HCM at 01:00 and 01:05 | Two distinct accumulators |
| Late event | 01:04 event arrives after 01:07 | Updates 01:00 window per policy |
| Duplicate/retry | Same `eventId` replayed | Counted once under dedup contract |
| Correction | Edits amount/region/window | Delta/retraction applied exactly once |
| Checkpoint recovery | Crash before/after sink write | Recovers per published delivery semantics |
| Partition shuffle | Permute input splits/merges | Identical per-key totals when merge is valid |
| Rule version change | Same input, different snapshot | Version-tagged outputs; never mixes two policies |

### Invariants for Batch Aggregation

For valid, deduplicated inputs where each event belongs to exactly one window:

\[
\sum_{\text{key}} \operatorname{count}(\text{key}) = N_{\text{events}}.
\]

With uniform currency and exact addition:

\[
\sum_{\text{key}} \operatorname{amountTotal}(\text{key})
= \sum_{\text{event}} \operatorname{amount}(\text{event}).
\]

These two invariants catch dropped or duplicated contributions. However, with `filter`, `flatMap`, one-to-many joins, duplicates, or corrections, evaluate at the **exact boundary** and agree explicitly on what `N` counts.

### Property-Based and Stress Tests

Generate multiple A/B batches with overlapping keys and:

1. Compute baselines sequentially with local state.
2. Permute inputs, run in parallel, and execute concurrent runs.
3. Compare sets of `(key, count, amountTotal)`, ignoring `HashMap` iteration order.
4. Inject errors and cancellations across parse, collect, and sink phases.
5. Verify no accumulators outlive runs and caller edits cannot mutate outputs.
6. Run replays with identical sources, reference versions, and rule versions.

Stress tests uncover races, yet **never prove every possible schedule**. Architectures free of cross-run shared mutation remain the primary defense; tests serve as verification.

## 17. Practice Exercise

A system reads multi-tenant orders and computes net revenue by region and 5-minute event-time window. A Java service currently holds these fields in a singleton:

```java
class AggregationService {
    private final Map<String, BigDecimal> totals = new HashMap<>();
    private final Set<String> seenEventIds = new HashSet<>();
    private final List<String> errors = new ArrayList<>();
}
```

It serves multiple batch requests alongside a streaming job. Late data, retries with identical event IDs, and corrections changing amounts or regions occur. After one job failed, other requests occasionally observed inflated revenue.

Redesign it:

1. List at least **five hazards** of keeping those three mutable collections on a singleton: cross-run leakage, cross-tenant leakage, races, partial results, and caller output mutation.
2. Classify which state must be **per-run**, **per-tenant/key**, **per-window**, and **durable**. Specify lifecycles and TTLs.
3. Write immutable Java `record` inputs, a local mutable `SummaryAcc`, an immutable `Summary`, and a contract-compliant collector (`supplier`/`accumulator`/`combiner`/`finisher`).
4. Diagram `read → validate → normalize → dedup/resolve → groupBy(windowKey) → aggregate → snapshot → sink`, annotating data ownership on every edge.
5. Explain why swapping `HashMap` for `ConcurrentHashMap` or adding `synchronized` **fails to stop** inheriting state from prior runs.
6. Propose checkpoint, retry, and sink upsert/retraction strategies when an event moves regions from HCM to HN.
7. Design how to share versioned immutable reference tables across runs without letting one run mutate another run's map.
8. Write at least eight tests: A/B interleaving, running the same input twice, parallel execution, deep/shallow snapshots, late events, dedup, exception cleanup, and checkpoint recovery.

**Completion criteria:** a reviewer can identify **who owns each accumulator, how long it lives, whether it can be mutated concurrently, what outputs are published, and why replays never double-count contributions**.

## Key Takeaways

**Mutable state is safe only with explicit ownership boundaries and lifecycles.** With Java Collections and the Stream API, keep transforms as pure as practical, allocate fresh accumulators per run/group/window, avoid mutable globals and side-effecting closures, and emit immutable snapshots before sharing. `final`, `ConcurrentHashMap`, `synchronized`, and `ThreadLocal` do not by themselves guarantee isolation across runs.

In DATA_PROCESSING, long-lived state remains necessary for deduplication, streaming, windows, and checkpoints—yet it must be partitioned by exact keys, bound to event time/TTL/versions, and paired with retry and correction handling at sinks. **Never accidentally sharing mutable state** is foundational for filtering, grouping, joining, aggregating, and distributed processing to yield trustworthy, verifiable, and reproducible results.
