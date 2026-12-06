# Avoid Mutating the Source or Relying on peek Side Effects

A **DATA_PROCESSING** pipeline reads sales events, normalizes category codes, filters heartbeats, deduplicates, joins reference tables, and groups revenue. The Java Stream API makes steps like `filter`, `map`, `flatMap`, `distinct`, and `collect` concise. However, seemingly valid code can still produce wrong results or lose data if functions passed to a Stream **mutate the source collection**, alter elements used by other steps, or rely on `peek` always running to log, increment counters, or write to a database.

For example, a developer writes:

```java
long count = sales.stream()
    .peek(sale -> writeSaleToDatabase(sale))
    .count();
```

At a glance, they may think "all `sale` items were written before returning the count". Yet `peek` is an **intermediate operation intended mainly for observation**, not a promise that every element will trigger a side effect. On a sized source whose pipeline does not change element count, `count()` can compute the result directly without **ever executing `peek`**. Even when the callback runs, writing to a database there lacks proper commits, idempotency, or retries.

Another dangerous example:

```java
List<String> categories = new ArrayList<>(
    List.of("PHONE", "BOOK", "LAPTOP"));

// WRONG: adding to the source itself while traversing its Stream.
categories.stream().forEach(categories::add);
```

Such structural interference violates Stream **non-interference** rules and can cause `ConcurrentModificationException` or unreliable behavior. This lesson teaches how to write Java 17 pipelines whose transforms and aggregations have **clear semantics**, while logging, metrics, audits, quarantine, and publishing sit at **proper boundaries**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **Stream sources**, intermediate operations, terminal operations, and **lazy evaluation**.
2. Understand **non-interference** and **statelessness** contracts for lambda/behavioral parameters.
3. Identify bugs caused by `add/remove/clear/sort` on the source collection or mutating keys/elements while a Stream traverses them.
4. Explain why `peek` must never be used to count transactions, perform mandatory side effects, write audits, commit offsets, or invoke APIs.
5. Analyze `count()` optimizations, short-circuiting (`findFirst`/`anyMatch`/`limit`), and `parallel()` impacts.
6. Structure pipelines with `filter`, `map`, `mapToLong`, `collect`, and immutable results to avoid unnecessary state and side effects.
7. Design ID-based deduplication, `SUM/COUNT` grouping, bad-record handling, and output publication without external mutable state inside Stream lambdas.
8. Distinguish terminal operations having **intentional** side effects from **once-after-commit business effects**.
9. Apply these rules to batch, streaming, distributed processing, windows, backpressure, and retries.
10. Build tests verifying an unchanged source, accurate totals, independence from callback counts, and safe parallel execution.

## 2. The Stream API Is a Declarative Processing Model, Not a Loop with Guaranteed Side Effects

A Stream typically has three parts:

```text
Source
  -> Intermediate operations (lazy)
  -> Terminal operation
  -> Result / completion
```

Example:

```java
Map<String, Long> totals = sales.stream()
    .filter(sale -> sale.valid())
    .map(sale -> normalize(sale))
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountCents)));
```

This illustrative snippet assumes `Sale` has `valid` and `normalize` defined in a concrete program. `filter` and `map` are intermediate operations; `collect` is the terminal operation. Only when the terminal triggers does the Stream evaluate, yet **there is no guarantee that each intermediate lambda runs exactly once for every source element**.

### 2.1. Roles Table

| Operation type | Examples | Role | What you must not assume |
|---|---|---|---|
| Source | `list.stream()`, `Arrays.stream(array)` | Supplies elements | That the source may be mutated freely during traversal |
| Stateless intermediate | `filter`, `map`, `mapToLong` | Describes transformation | That lambdas run immediately when declared |
| Stateful intermediate | `sorted`, `distinct` | Needs coordination/state | That every element flows simply one-by-one |
| Intermediate observer | `peek` | Aids debugging/observation | That it always runs completely and once per item |
| Short-circuiting | `limit`, `findFirst`, `anyMatch` | May stop early | That all elements are visited |
| Aggregating terminal | `collect`, `toList`, `reduce` | Builds a result | That it forms a transaction with an external sink |
| Side-effecting terminal | `forEach`, `forEachOrdered` | Executes actions on traversal | That actions are durably/exactly-once committed across crashes |

### 2.2. Lazy Execution in Action

```java
Stream<String> pipeline = List.of("A", "B", "C").stream()
    .map(s -> {
        System.out.println("mapping " + s);
        return s.toLowerCase(Locale.ROOT);
    });

// No terminal operation yet: typically no "mapping" line prints.
List<String> result = pipeline.toList();
```

The takeaway is not to encourage `println` inside `map`, but to separate **declaring a plan** from **executing the plan**. A Stream **cannot be reused** after a terminal operation; open a fresh Stream from the source or retain the materialized result for further processing.

## 3. Non-Interference Contract: Never Interfere with the Traversed Source

For sources **not supporting concurrent modification**, behavioral parameters must generally be **non-interfering**: never modify the source while the pipeline runs. For an ordinary `ArrayList`, `HashSet`, or `HashMap`, never add, remove, or alter structure via callbacks of that Stream.

### 3.1. Anti-Pattern: Adding to the Source Inside `forEach`

```java
List<String> source = new ArrayList<>(
        List.of("PHONE", "BOOK", "LAPTOP"));

// WRONG — mutating the structure of the very collection being traversed:
source.stream().forEach(source::add);
```

An exception may arise from fail-fast iterators/spliterators, yet **fail-fast must never be relied upon to catch every interference**. The root bug is violating the source contract, leaving results untrustworthy.

**Right approach:** create a separate destination collection and replace the source only **after** traversal completes.

```java
List<String> expanded = source.stream()
        .map(s -> s + "_NORMALIZED")
        .toList();                 // Java 17: unmodifiable list.

// If a mutable list is genuinely needed downstream:
List<String> mutableOutput = new ArrayList<>(expanded);
```

### 3.2. Anti-Pattern: Removing from the Source Inside `filter`

```java
List<String> rows = new ArrayList<>(
        List.of("PHONE", "", "BOOK"));

// WRONG: filter predicate mutates the source collection.
List<String> kept = rows.stream()
        .filter(s -> {
            if (s.isBlank()) {
                rows.remove(s);
                return false;
            }
            return true;
        })
        .toList();
```

Although the intent was "drop blank entries", the lambda both **filters** and **mutates the source**. Pick **one clear style**:

```java
// 1. Produce a new result without modifying the source:
List<String> valid = rows.stream()
        .filter(s -> !s.isBlank())
        .toList();

// 2. If intentionally mutating a List before/after Stream work:
List<String> mutable = new ArrayList<>(rows);
mutable.removeIf(String::isBlank);
// Only create a Stream from mutable after removeIf finishes.
```

`removeIf` is the right API for removing collection entries **as its own explicit step**. Never call it on a collection while a Stream over that collection is traversing it.

### 3.3. Mutating Element Values in the Source Is Also Dangerous

Not only `add`/`remove` causes trouble. If elements are mutable objects:

```java
class MutableSale {
    String category;
    long cents;
}

// DANGEROUS: mutating source elements in place:
sales.stream().peek(s -> s.category =
        s.category.trim().toUpperCase(Locale.ROOT)).count();
```

This code has **two flaws**:

1. `peek` may be skipped, leaving some records normalized and others untouched.
2. Mutating objects read by other stages/workers causes races, alters grouping keys, or breaks collector/comparator assumptions.

**Safer approach:** produce an immutable normalized representation:

```java
record Sale(String eventId, String category, long amountCents) {}

List<Sale> normalized = rawSales.stream()
        .map(r -> new Sale(
                r.eventId(),
                r.category().trim().toUpperCase(Locale.ROOT),
                r.amountCents()))
        .toList();
```

Snippets in this section assume `rawSales` exposes matching accessors. The full runnable example in Section 11 defines all types completely.

### 3.4. Mutating Keys After Insertion into a Map/Set

When a key sits in a `HashMap` or `HashSet`, mutating fields used in `equals`/`hashCode` after insertion breaks lookups/deduplication even outside Streams.

```text
key hash at insert: A
mutate key
key hash at lookup: B
=> Stored entry may become unreachable
```

For event-ID deduplication, category/currency grouping, or product-ID joins, use **immutable keys** such as a normalized `String` or `record GroupKey(...)`. If normalization logic changes, version it via `logicVersion` instead of mutating already-committed keys.

## 4. Stateless Lambdas: Results Must Not Depend on Changing External State

A stateless lambda produces the same output for identical input given fixed logic and pinned reference data.

```java
// Good: predicate inspects only the event, mutating no state.
.filter(event -> "SALE".equals(event.kind()))

// Good: creates a normalized object without mutating source element.
.map(event -> normalize(event))
```

By contrast:

```java
AtomicInteger seen = new AtomicInteger();

// WRONG if you want the exact "first 100 events" in source order:
List<Event> firstHundred = events.parallelStream()
    .filter(e -> seen.incrementAndGet() <= 100)
    .toList();
```

Even though `AtomicInteger` avoids lost counter increments, `filter` invocation order in a parallel Stream **is not input encounter order**. Results depend on thread scheduling rather than properties of the event itself. For the first 100 ordered events, use `events.stream().limit(100).toList()` or a contractual partitioning/numbering scheme.

### 4.1. Thread-Safe Does Not Mean Stateless

`AtomicInteger`, `ConcurrentHashMap`, or `synchronized` protect operations from low-level data races, yet **do not make logic schedule-independent**. When a predicate decides based on how many times it has been invoked, optimizations, short-circuiting, or parallelism alter semantics.

### 4.2. Cases Where Mutable State Is Legitimate

Not all state is wrong. Collectors legitimately use **collector-owned mutable accumulation containers** and valid combiners. Hash-based `groupingBy` maintains Map state. Real streaming pipelines maintain keyed state for windows, joins, and deduplication.

The difference is:

- **Hidden state outside Stream lambdas:** hard to verify call counts, order, concurrency, and retries.
- **State managed by a contractual collector/reducer:** supplier/accumulator/combiner/finisher obey defined rules and expose the result at the terminal.
- **Transactional or state-backend state:** governed by checkpoints, versions, source offsets, and commit protocols.

The goal is **explicit state ownership and lifecycle control**, not banning every mutable structure in Java.

## 5. `peek` Is for Observation, Not Guaranteed Side Effects

`Stream.peek` returns a Stream with the same elements and attaches an action run as elements pass through **if the pipeline actually traverses them**. It suits inspecting pipeline values while debugging—for example, viewing data between two transforms.

```java
List<String> result = List.of(" a ", " b ").stream()
    .map(String::trim)
    .peek(v -> System.out.println("debug normalized=" + v))
    .map(String::toUpperCase)
    .toList();
```

This is purely local debugging. `println` is not business output; production code should use structured logging, avoid leaking PII/secrets, and recognize that `peek` logs may be omitted by pipeline optimizations.

### 5.1. Why Should `peek` Never Perform Mandatory Validation?

```java
// WRONG: validation sits inside peek while count only needs size.
long n = rows.stream()
        .peek(this::validateRequiredFields)
        .count();
```

To validate every record, use operations and terminals whose semantics require traversal:

```java
// Build validated collection; validation runs in map because
// map's output must actually be constructed.
List<ValidatedRow> checked = rows.stream()
        .map(this::validateAndConvert)
        .toList();

long n = checked.size();
```

Or use an explicit loop/dedicated validator for mandatory data checks. **Do not merely rename `peek` to `map` while leaving side effects whose return values are unused**; the JVM may still optimize away intermediate steps that do not affect the terminal result in certain cases.

### 5.2. `peek` Is Not Where You Commit Offsets, Send Emails, or Add Revenue

```java
// WRONG: mandatory effects hidden in intermediate operations.
List<Sale> output = input.stream()
    .peek(sale -> broker.ack(sale.eventId()))
    .peek(sale -> database.addRevenue(sale.amountCents()))
    .filter(this::isAccepted)
    .toList();
```

Problems include:

- ACKing before knowing whether the event passes acceptance and whether the sink committed.
- Recording revenue for an event later rejected by `filter`.
- Retries/replays repeating the effect and double-counting.
- Terminal operations that stop early skipping callbacks.
- No atomic transaction across broker and database.

**Solution:** use the Stream to **build and validate output data**, then publish/commit in a step backed by idempotency/transactions. If a per-event effect is required, attach a stable ID and enforce deduplication in the sink so replays never re-apply it.

## 6. Key Example: `count()` May Skip Calling `peek`

Java Streams may optimize when element count can be derived from the source and intermediate steps preserve cardinality. On a sized `List`:

```java
List<Integer> numbers = List.of(10, 20, 30);
AtomicInteger peekCalls = new AtomicInteger();

long counted = numbers.stream()
        .peek(n -> peekCalls.incrementAndGet())
        .count();

System.out.println("count=" + counted);
System.out.println("peekCalls=" + peekCalls.get());
```

`count` is **3**. In common Java 17 implementations, `peekCalls` can be **0** because the engine computes the count directly from source size without visiting elements. **Never write tests or business logic requiring `peekCalls == 3`.** Side-effect elision optimizations are explicitly permitted by the Stream specification.

### 6.1. Why Seeing `peek` Logs Once Proves Nothing

Today a `filter` may force traversal, so logs appear for every event. Tomorrow removing `filter`, changing the terminal to `count`, or switching the source from an iterator to a `SIZED` list can make logs disappear. **Count semantics stay right**, while hidden side effects have zero guarantee.

### 6.2. Optimization Also Affects Side-Effecting `map`

```java
long count = orders.stream()
        .map(order -> {
            externalAudit(order); // WRONG: relies on side effect.
            return order;
        })
        .count();
```

Renaming `peek` to `map` **solves nothing**. If `map` does not alter cardinality and the engine knows the size, the mapper need not run. When auditing is mandatory, write via an audit transaction/sink with verifiable commit evidence and clear source lineage.

### 6.3. `forEach` Executes Actions, Yet Creates No Transaction

`forEach` is a **terminal operation designed to execute an action** on traversed elements:

```java
validatedRows.forEach(row -> logResultForReview(row));
```

However:

- On parallel Streams, action order and worker threads are unspecified.
- Any callback may throw after earlier callbacks have already caused external effects.
- Re-running after a crash can reprocess the same rows.
- Calling HTTP/DB inside `forEach` confers neither atomicity nor exactly-once semantics.

`forEachOrdered` respects encounter order on ordered streams at potential performance cost, yet **does not solve retries, commits, or idempotency**.

## 7. Short-Circuiting: Not Every Element Gets Processed

`anyMatch`, `allMatch`, `noneMatch`, `findFirst`, `findAny`, and `limit` can stop early once satisfied:

```java
boolean foundInvalid = sales.stream()
        .anyMatch(sale -> !isValid(sale));
```

Once one invalid record is found, checking the rest is unnecessary to return `true`. That is right for `anyMatch`, yet wrong for "writing an audit row for **every** record".

| Terminal/Operation | Can inspect fewer than all inputs? | Meaning |
|---|---|---|
| `findFirst` | Yes | Finds first element in encounter order |
| `findAny` | Yes | Picks any element; useful in parallel |
| `anyMatch` | Yes | Stops on first match |
| `allMatch` | Yes | Stops on first failure |
| `limit(n)` | Yes | Only needs leading prefix per order rules |
| `takeWhile` | Yes | Stops at boundary condition on ordered stream |
| `count` | May skip traversal entirely | When size is known and optimization is valid |

### 7.1. Measurement Mistake

```java
AtomicInteger validatedCount = new AtomicInteger();

boolean hasError = events.stream()
        .peek(e -> validatedCount.incrementAndGet())
        .anyMatch(this::invalid);
```

`validatedCount` reflects only **a partial evaluation path** (and shifts under optimizations/parallelism), not total source events or validated events. Count committed sets via ledger/state or a full pipeline with explicit result boundaries.

### 7.2. Taking the First N Events Differs from Picking Arbitrarily

`limit(100)` on an ordered stream takes the encounter-order prefix. Switching to `unordered()` or `findAny` for parallel speedup drops the source-position guarantee. If business rules want "the 100 earliest transactions by event time", sort or select with an explicit comparator/tie-breaker; read/broker offset order is not automatically cluster-wide event-time order.

## 8. Principles for Designing Low-Side-Effect Pipelines

An auditable pipeline separates into three stages:

```mermaid
flowchart LR
    A[Raw immutable source] --> B[Filter & normalize pure functions]
    B --> C[Collect / dedup / aggregate]
    C --> D[Validated immutable result]
    D --> E[Explicit transactional commit]
    E --> F[Published snapshot / audit]
    B -.-> G[Best-effort debug logs]
    E -.-> H[Commit metrics & tracing]
```

**Stage 1 — Normalization and validation:** transform raw data into validated representations, ideally immutable records. Return typed errors or stop/quarantine per contract on validation failures without mutating raw input.

**Stage 2 — Computation:** deduplicate by proper ID, join by key/version, group with valid merge collectors, and produce outputs by group/currency/time. Avoid external side effects inside lambdas.

**Stage 3 — Commit and publish:** persist results + progress/markers per protocol; when staging, swap the publication pointer only after validation/quality gates pass. Logs/metrics/traces aid observability without replacing commits.

### 8.1. You Do Not Always Need Three Intermediate Lists

```java
List<Event> accepted = raw.stream()
        .filter(this::isSaleOrCorrection)
        .map(this::validateAndNormalize)
        .toList();
```

That can be clean for small snapshots. For huge batches, holding an entire `List` in RAM may not scale; process in chunks, partial aggregates, or bounded iterator passes. **Separation of concerns does not require materializing every stage.**

### 8.2. Pure Functions Simplify Replay

If `normalize(raw)` depends solely on `raw` and a pinned `mappingVersion`, retrying the same input yields identical output. If lambdas call `Instant.now()`, `random()`, or an unversioned exchange-rate API, replay outputs can drift. That must be **explicitly specified** whenever deterministic output and deduplication are needed.

## 9. Deduplication: Avoid Placing `Set.add` Inside `filter`

A common pattern:

```java
Set<String> seen = new HashSet<>();

List<Event> unique = events.stream()
        .filter(event -> seen.add(event.eventId()))
        .toList();
```

In a single **sequential** pass this may seem to work, yet the predicate **mutates external state** and has several bugs:

- `parallelStream` with `HashSet` is not thread-safe: races, lost updates, and corruption.
- `ConcurrentHashMap.newKeySet()` prevents structural races, yet "which copy wins" for duplicate IDs depends on scheduling; differing payloads corrupt results.
- Callbacks may be optimized, skipped, or short-circuited depending on the terminal operation.
- `seen` disappears on restart and cannot deduplicate across checkpoints/replays.
- If two inputs share an ID yet differ in payload, `seen.add` **silently ignores the conflict**.

### 9.1. Collector Building an Event-ID Map

For a bounded batch with stable identities:

```java
Map<String, Event> uniqueById = normalized.stream()
    .collect(Collectors.toMap(
        Event::eventId,
        Function.identity(),
        (oldValue, newValue) -> {
            if (!oldValue.equals(newValue)) {
                throw new IllegalStateException(
                        "Same ID but conflicting payload");
            }
            return oldValue;
        },
        LinkedHashMap::new
    ));
```

Strengths:

- Accumulation state lives inside **the collector**, not hidden in a `filter` predicate.
- Duplicate-ID policy is explicit: keep identical duplicates, fail on conflicting payloads.
- Matches a sequential baseline and hands a clean map to downstream steps.

**Limitation:** this collector deduplicates only within the current in-JVM batch; it provides no persistence, exactly-once guarantee, or cross-chunk state. Large datasets require durable deduplication state, ID partitioning, or sink transactions.

### 9.2. Do Not Confuse Event ID with Business Key

`orderId = O-9` can legitimately have both an `OrderCreated` event and an `OrderCorrected` event. Never deduplicate both together solely because they share `orderId`. Under broker redelivery, deduplicate by contractual **eventId/revision/source identity**, not by `category` or `orderId` alone.

## 10. Grouping and Aggregating with the Right Collector

Once valid events are deduplicated, `SUM/COUNT` by `(currency, category)` can use a collector with valid state and merge logic:

```java
record GroupKey(String currency, String category) {}
record Stats(long count, long sumCents) {
    Stats plus(Stats other) {
        return new Stats(
                Math.addExact(count, other.count()),
                Math.addExact(sumCents, other.sumCents()));
    }
}

Map<GroupKey, Stats> totals = uniqueEvents.stream()
    .collect(Collectors.toMap(
        e -> new GroupKey(e.currency(), e.category()),
        e -> new Stats(1L, e.amountCents()),
        Stats::plus
    ));
```

Here `Stats::plus` expresses pure state merging rather than calling databases or mutating external objects. `Math.addExact` catches `long` overflow instead of wrapping silently.

### 10.1. Requirements for Combiners/Reducers

In parallel collectors/reductions, the combining rule must satisfy:

- **Associativity** over the numeric range and logic chosen (e.g., non-overflowing integer addition).
- **Valid identity** (zero for COUNT/SUM).
- **Order independence** when results must be schedule-independent; if non-commutative, check encounter order and collector contracts.
- No mutation of another accumulator's state outside contract.
- No external API calls inside accumulators producing irreversible side effects.

### 10.2. AVG Is Not the Average of Local AVGs

If group A has `sum=100, count=2` and B has `sum=900, count=9`:

```text
Correct AVG = (100 + 900) / (2 + 9) = 1000/11
```

Never take `(50 + 100) / 2 = 75`. When combining partial aggregates across Streams, chunks, or workers, propagate `(sum, count)` and divide only at final output.

### 10.3. Distinct, Top-K, and Median Require Dedicated State

`COUNT(DISTINCT)` cannot sum partition distinct counts when partitions overlap. `median`/quantiles need sorting or mergeable sketches. `top-k` needs a comparator/tie-breaker and adequate candidate sets. Never dump items into a mutable global list inside `peek` and assume aggregation is sound.

## 11. Runnable Java 17 Example: Normalize, Deduplicate, and SUM/COUNT Without Mutating the Source

This example models a finite single-JVM batch with eight input rows:

- Six valid revenue events with distinct IDs, including a `CORRECTION` carrying a negative delta assumed verified upstream.
- One heartbeat to exclude from the report.
- One redelivery of `E-03` with identical ID and payload.

Contract:

1. Never mutate `List<RawEvent>` or any `RawEvent`.
2. Normalize `category`/`currency` with `Locale.ROOT`, creating immutable `Event` records.
3. Exclude heartbeats by declared event kind rather than dropping via exception swallowing.
4. Duplicate `eventId` with identical canonical payload counts once; duplicate ID with conflicting payload causes STOP.
5. `SUM/COUNT` per `(currency, category)` uses `long` and `Math.addExact`, never mixing currencies.
6. Outputs are frozen with `Map.copyOf`; no database, broker, or physical commit exists in the demo.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class NonInterferingStreamDemo {
    record RawEvent(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record Event(
            String eventId,
            String kind,
            String currency,
            String category,
            long amountCents
    ) {}

    record GroupKey(String currency, String category) {}

    record Stats(long count, long sumCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(sumCents, other.sumCents()));
        }
    }

    record Report(
            int rawRecords,
            int normalizedRecords,
            int uniqueEvents,
            int duplicateAttempts,
            Map<GroupKey, Stats> totals
    ) {
        Report {
            totals = Map.copyOf(totals);
        }
    }

    static String normalizeText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    static Event validateAndNormalize(RawEvent raw) {
        if (raw == null
                || raw.eventId() == null
                || raw.eventId().isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        String kind = normalizeText(raw.kind(), "kind");
        if (!kind.equals("SALE") && !kind.equals("CORRECTION")) {
            throw new IllegalArgumentException(
                    "Unexpected kind: " + kind);
        }

        String currency = normalizeText(raw.currency(), "currency");
        String category = normalizeText(raw.category(), "category");
        if (kind.equals("SALE") && raw.amountCents() < 0L) {
            throw new IllegalArgumentException(
                    "Negative SALE outside contract");
        }

        return new Event(
                raw.eventId().strip(),
                kind,
                currency,
                category,
                raw.amountCents());
    }

    static Report process(List<RawEvent> raw) {
        // Stage 1: pure functions; never mutates raw/source.
        List<Event> normalized = raw.stream()
                .filter(e -> e != null
                        && !"HEARTBEAT".equalsIgnoreCase(e.kind()))
                .map(NonInterferingStreamDemo::validateAndNormalize)
                .toList();

        // Stage 2: collector owns map keyed by event identity.
        Map<String, Event> uniqueById = normalized.stream()
                .collect(Collectors.toMap(
                        Event::eventId,
                        Function.identity(),
                        (older, newer) -> {
                            if (!older.equals(newer)) {
                                throw new IllegalStateException(
                                        "Conflicting eventId: "
                                        + older.eventId());
                            }
                            return older;
                        },
                        LinkedHashMap::new
                ));

        // Stage 3: partial accumulator managed by collector.
        Map<GroupKey, Stats> totals = uniqueById.values().stream()
                .collect(Collectors.toMap(
                        e -> new GroupKey(e.currency(), e.category()),
                        e -> new Stats(1L, e.amountCents()),
                        Stats::plus,
                        LinkedHashMap::new
                ));

        return new Report(
                raw.size(),
                normalized.size(),
                uniqueById.size(),
                normalized.size() - uniqueById.size(),
                totals);
    }

    static long checkedTotal(Map<GroupKey, Stats> totals) {
        return totals.values().stream()
                .mapToLong(Stats::sumCents)
                .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
                new RawEvent("E-01", "SALE", "usd",
                        " PHONE ", 1200L),
                new RawEvent("E-02", "SALE", "USD",
                        "BOOK", 500L),
                new RawEvent("H-01", "HEARTBEAT", "-",
                        "-", 0L),
                new RawEvent("E-03", "SALE", "USD",
                        "PHONE", 300L),
                new RawEvent("E-04", "SALE", "USD",
                        "LAPTOP", 2500L),
                new RawEvent("E-05", "CORRECTION", "USD",
                        "PHONE", -100L),
                new RawEvent("E-03", "SALE", "USD",
                        "PHONE", 300L),
                new RawEvent("E-06", "SALE", "USD",
                        "book", 200L)
        );

        // Shallow copy suffices since RawEvent holds only
        // primitive fields and immutable Strings.
        List<RawEvent> before = List.copyOf(source);
        Report report = process(source);

        if (!source.equals(before)) {
            throw new AssertionError("Source was modified");
        }
        if (report.rawRecords() != 8
                || report.normalizedRecords() != 7
                || report.uniqueEvents() != 6
                || report.duplicateAttempts() != 1
                || checkedTotal(report.totals()) != 4600L) {
            throw new AssertionError("Unexpected report");
        }

        Comparator<GroupKey> keyOrder =
                Comparator.comparing(GroupKey::currency)
                        .thenComparing(GroupKey::category);
        Map<GroupKey, Stats> ordered = new TreeMap<>(keyOrder);
        ordered.putAll(report.totals());

        System.out.println("sourceUnchanged="
                + source.equals(before));
        System.out.println("rawRecords=" + report.rawRecords());
        System.out.println("normalizedRecords="
                + report.normalizedRecords());
        System.out.println("uniqueEvents="
                + report.uniqueEvents());
        System.out.println("duplicateAttempts="
                + report.duplicateAttempts());
        System.out.println("totalCents="
                + checkedTotal(report.totals()));
        ordered.forEach((key, stats) ->
                System.out.println(
                        key.currency() + "/" + key.category()
                        + " count=" + stats.count()
                        + " cents=" + stats.sumCents()));

        // Demo can also create an INDEPENDENT mutable copy:
        List<RawEvent> independentCopy =
                new ArrayList<>(source);
        independentCopy.removeIf(e ->
                "HEARTBEAT".equalsIgnoreCase(e.kind()));
        System.out.println("independentCopySize="
                + independentCopy.size());
        System.out.println("originalSize=" + source.size());
    }
}
```

Expected output:

```text
sourceUnchanged=true
rawRecords=8
normalizedRecords=7
uniqueEvents=6
duplicateAttempts=1
totalCents=4600
USD/BOOK count=2 cents=700
USD/LAPTOP count=1 cents=2500
USD/PHONE count=3 cents=1400
independentCopySize=7
originalSize=8
```

Total `700 + 2500 + 1400 = 4600` cents. Input `RawEvent` items are never mutated; `map` produces new `Event` instances and `toList` creates an unmodifiable result in Java 17. `Collectors.toMap` supplies internal collector state to deduplicate and group, so the program **never relies on `peek` or external counters** to compute revenue.

### 11.1. Why Has This Code No Hidden Side Effects?

- `filter` only checks whether heartbeats belong in the sale/correction stream; it never deletes from `source`.
- `validateAndNormalize` validates input and **returns a new record**, leaving raw intact.
- Deduplication lives in the collector merge function, returning one of two values or throwing on conflict.
- `Stats::plus` returns a new value without writing to a global map or database.
- `Report` holds an immutable map of immutable `record`s; consumers cannot alter totals via the map API.
- `main` prints **only after terminal completion**, never publishing from `peek`.

### 11.2. Demo Limitations

1. This is a **single-JVM batch**, without Kafka/source offsets, checkpoints, transactions, distributed shuffles, or real publication.
2. Deduplication applies only within one `process` call; crash/restart replay requires durable deduplication state or idempotent sinks.
3. On huge inputs, materializing all of `normalized` in RAM is suboptimal; chunk inputs or use an explicitly scoped aggregating collector.
4. Negative `CORRECTION` events are assumed upstream-verified deltas; production needs revisions, links to prior facts, and retraction policies.
5. IDs and categories are assumed well-formed per contract. Conflicting payloads for the same ID trigger STOP; fix the source or model revisions explicitly.
6. `Math.addExact` catches overflow; if totals exceed `long`, switch to `BigInteger`/`BigDecimal` or a contract-appropriate numeric model.
7. `Map.copyOf` freezes map structure rather than deep-cloning mutable elements; this demo is safe because keys/values are immutable records.
8. A Stream never creates **exactly-once effects** at external sinks; never mark outputs `"FINAL"` before verifying source completeness and commits.
9. The code uses Java 17's unmodifiable `toList`, unlike `Collectors.toList` which makes no list-type or mutability guarantee.
10. Throughput, heap, and GC are unmeasured; output correctness does not prove this collector layout is optimal for production scale.

## 12. Comparing `map`, `peek`, `forEach`, and Explicit Named Steps

| Construct | Primary semantics | Appropriate for mandatory business effects? |
|---|---|---|
| `map(x -> f(x))` | Converts each input to an output used downstream | **Appropriate for creating values**, not hiding DB writes |
| `filter(x -> p(x))` | Selects inputs matching predicate | Predicate must be stateless/non-interfering |
| `peek(x -> debug(x))` | Observes elements when traversal occurs | **No** |
| `forEach(x -> action(x))` | Terminal expressly intended to run actions | Only when actions obey safety protocols |
| `collect(collector)` | Accumulates per collector contract | Suitable for collector-managed mutable state |
| `reduce(identity, accumulator)` | Combines via defined operator | Requires valid identity and associativity |
| Explicit `for` loop | Full control over steps and failure points | Often clearer for I/O, transactions, and complex error flows |

There is no rule saying "all data processing must use Streams". When polling brokers, calling databases, ACKing, flushing batches, and managing backpressure, an explicit loop or state machine is often far easier to get right than chaining `peek` calls.

### 12.1. When Is Debugging with `peek` Fine?

In test/dev environments:

```java
List<String> cleaned = input.stream()
        .map(String::trim)
        .peek(s -> debugLogger.fine("normalized=" + s))
        .filter(s -> !s.isBlank())
        .toList();
```

When debugging with `peek`:

- Never treat `peek` as proof that every record passed through.
- Never log raw payloads containing PII/secrets.
- Never rely on log ordering in parallel streams.
- Never replace business audits or committed metrics with debug logs.
- If logging has side effects, turning it off or swapping observation tools must **never change business results**.

### 12.2. When Side Effects Are the Main Goal

For writing prepared outputs:

```java
for (ValidatedOutput output : outputs) {
    sink.upsert(output.idempotencyKey(), output);
}
```

This is **illustrative pseudocode** representing real `ValidatedOutput`/`sink` types. An explicit loop makes I/O boundaries visible, yet **does not automatically make multiple upserts atomic**: you still need idempotency, transactions/manifests, indeterminate-error handling, source progress, and contractual retries.

## 13. Which Side Effects Are Acceptable?

Do not misread this lesson as banning all side effects in Java programs. Side effects are the purpose of applications: sending responses, writing databases, publishing snapshots, emitting telemetry. What matters is **placing them at boundaries with the right semantics and guarantees**.

| Side effect | Where it belongs | Safe to rely on `peek`? |
|---|---|---|
| Durable revenue updates | Transactions/sinks keyed by event ID | No |
| Committed audit logs | Same transaction or outbox/ledger | No |
| Source offset ACK/commit | After durable effect/quarantine/skip | No |
| Quarantine/DLQ writes | Durable sink with identity & replay policy | No |
| Attempt debug counts | Logger/metrics at attempt boundaries | Do not rely on `peek` |
| Stage latency measurement | Wrappers around operations or instrumentation | Do not use `peek` as proof |
| Printing final summary | After terminal completes with output ready | Unnecessary |
| Publishing snapshots | After quality gates and atomic swap | No |

### 13.1. Callback Execution Count Differs from Committed Effect Count

```text
Attempt 1:
  read E-17 -> map -> write sink COMMIT
  source ACK lost

Attempt 2:
  reread E-17 -> map -> sink sees E-17 already committed
  skip duplicate effect
```

`map` ran twice across two attempts, yet revenue was added only once thanks to the sink. Putting `total += amount` in `peek` and assuming "Streams run once" ignores the pipeline's fault model.

### 13.2. Define Metrics Precisely

Distinguish:

```text
read_attempts_total
validated_records_total
committed_unique_event_count
sink_retry_attempts_total
published_result_revisions_total
```

`read_attempts_total` climbs on replay; `committed_unique_event_count` must come from durable state/ledgers if treated as authoritative. Calling `AtomicLong.incrementAndGet()` inside `peek` does not turn a metric into a transactional ledger.

## 14. Failures and Recovery: Never Emit Partial Output Inside `peek`

A `map` step can throw `NumberFormatException`, `ArithmeticException`, or a contract error. If `peek` already wrote 100 rows to the database, an exception on row 101 leaves 100 dangling side effects with no final result. When the job retries from the beginning, those rows can be written again.

### 14.1. Error Classification

| Failure | Typical right behavior | Impact on Stream |
|---|---|---|
| Valid heartbeat/control record | Filter/skip per contract | Pure predicate |
| Missing event ID/amount | STOP or durable quarantine | Never default `amount = 0` silently |
| Unsupported source schema version | STOP pipeline/partition | Never guess conversions |
| Duplicate ID with identical payload | Scope-appropriate deduplication | Collector/ledger |
| Duplicate ID with differing payload | STOP/conflict | Never silently keep first |
| `long` overflow in SUM | STOP or verified wider numeric type | `Math.addExact` |
| DB/network timeout | Bounded idempotent I/O retry | Never misclassify valid data as bad records |
| Too-late record for window | Side output/retraction per policy | Never drop casually via predicate |

### 14.2. When Validation Cannot Load Everything at Once

Large streams can run in bounded chunks:

```text
Read bounded chunk
  -> validate + normalize
  -> collect partial results
  -> commit output + progress + quarantine decisions
  -> read next chunk
```

If a chunk fails, **never** ACK offsets up to the chunk end just because some `peek` callbacks fired. Depending on protocol, roll back the whole chunk or commit only an accurately tracked completed prefix.

### 14.3. STOP/SKIP/QUARANTINE Does Not Belong in Exception-Swallowing

```java
// WRONG:
stream.map(row -> {
    try {
        return parse(row);
    } catch (Exception ignored) {
        return null;
    }
}).filter(Objects::nonNull).toList();
```

This **silently drops records** whenever contracts forbid silent skips. Return a typed `ValidationResult` or persist invalid records to durable quarantine **outside the pure pipeline** under transaction/progress policies. Never rely on `peek` to "deliver everything to the DLQ", because callbacks lack full coverage guarantees and DLQ writes do not share a transaction with the source.

## 15. Finite Batches: Avoid Mutating Sources and Preserve Work-Unit Boundaries

In batch jobs, the source may be a file snapshot, partition, or materialized object list:

```text
Read immutable source snapshot
  -> stateless normalize/filter
  -> dedup/join/partial aggregate
  -> verify checksum/count/sum
  -> commit work unit output
```

If a unit already committed yet the worker retries:

- Attempt logs may increment twice.
- `List<RawEvent>` is reread; pure normalization reproduces the same output under pinned logic/reference versions.
- The manifest accepts only one committed attempt per unit.
- Final output merges each unit exactly once.

### 15.1. Do Not Sort a Shared Source Directly While Downstream Reads It

`Collections.sort(source)` mutates the element order of a list shared by other stages. When sorting is needed:

```java
List<Sale> sorted = source.stream()
        .sorted(Comparator.comparingLong(Sale::amountCents))
        .toList();
```

`sorted` incurs state/memory cost yet leaves `source` untouched. If in-place sorting is needed to save memory, do it **as a standalone step** under exclusive ownership before creating Streams, with no concurrent readers.

### 15.2. Snapshots and Replay

Pure lambdas reproduce identical outputs only when inputs and reference data are pinned. Calling a live FX-rate API inside `map` can yield different totals tomorrow on replay. Pin `referenceVersion`, source snapshots, logic versions, and event times per contract.

## 16. Streaming: The Stream API Differs from Continuous Event-Stream Processing

`java.util.stream.Stream` is an abstraction for traversing and transforming sequences; it **does not supply** broker offsets, watermarks, checkpoints, keyed state, backpressure, exactly-once semantics, or distributed shuffles. You can build a Stream over an infinite supplier, yet the Java Stream API does not operate as a distributed stream-processing runtime.

Inside streaming engines, non-interference and statelessness still guide **per-record transforms**:

```text
Kafka/Flink-style source
 -> pure parse/normalize/map
 -> keyed state/window/join
 -> checkpoint + sink protocol
```

### 16.1. Window State Is Contractual State, Not a `peek` Hack

A keyed window needs sums/counts, timers, watermarks, and allowed lateness. Never create a global `HashMap`, mutate it inside `peek`, and treat it as checkpointed keyed state. On crash:

- In-memory Java maps vanish.
- Replayed sources re-invoke callbacks.
- Window state and timers must restore consistently with source positions.
- Late events can produce new revisions per policy.

### 16.2. Never Assume "One Event = One Lambda Call"

Between broker redeliveries, mapper retries, watermark triggers, and window emissions, an event can trigger multiple evaluations or output revisions; callback counts cannot govern business effects. Output keys `(groupKey, windowStart, windowEnd, logicVersion)` and revisions belong in state/sink management.

### 16.3. Backpressure Does Not Live in `peek`

If the sink is slower than the source, calling `peek(e -> sendAsync(e))` creates unbounded `Future`s/requests. Pipelines need explicit caps on in-flight records and bytes, controlled pause/poll, timeouts, retry budgets, and durable buffering when needed. Stream callbacks cannot substitute for end-to-end backpressure.

## 17. Parallel Streams: Interaction with Ordering and State

`parallelStream()` splits work across tasks. Certain collectors perform well on large CPU-bound workloads, yet side-effect dependencies fail quickly.

### 17.1. Shared Mutable Accumulators

```java
long[] total = {0L};
events.parallelStream().forEach(e -> {
    total[0] += e.amountCents(); // WRONG: data race.
});
```

Do not patch this by adding coarse `synchronized` blocks: locking can serialize the pipeline while still failing on replay/external commits. For `SUM`:

```java
long total = events.parallelStream()
        .mapToLong(Event::amountCents)
        .reduce(0L, Math::addExact);
```

Caveat: `Math.addExact` fails on overflow; merge order may vary, yet non-overflowing integer addition produces identical results. For `double`, rounding depends on merge order, requiring an explicit error budget and precision contract.

### 17.2. Log Print Order Is Not Input Order

`parallelStream().forEach` does not preserve encounter order. `forEachOrdered` enforces encounter order on ordered sources at a possible performance cost. **Never infer** transaction commit order or cluster-wide event time from log output order.

### 17.3. Collectors and Parallel Safety

`Collectors.toMap` creates isolated map accumulators per task and merges per contract in parallel; never share one external `HashMap` across lambdas. When using `toConcurrentMap` or `groupingByConcurrent`, understand their ordering, combiner, and thread-safety semantics instead of assuming input order stays intact.

### 17.4. Callbacks May Run on Different Threads

A logger/tracer storing context in `ThreadLocal` on the caller thread may not automatically propagate context to parallel worker pools. Handle trace propagation through explicit instrumentation/context passing rather than assuming same-thread execution.

## 18. Distributed Processing: Pure Transforms and Shuffles Do Not Replace Commit Protocols

Java Streams normally run inside one JVM; distributed pipelines span multiple processes/partitions, serialization, and key-based shuffles.

```mermaid
flowchart LR
    A[Source partition A] --> P1[Pure normalize/filter]
    B[Source partition B] --> P2[Pure normalize/filter]
    P1 --> S[Shuffle by group key]
    P2 --> S
    S --> R[Partition-local reduce]
    R --> V[Validate / dedup attempt]
    V --> C[Commit + publish]
```

The same principles hold:

- Transform stages **must not mutate source snapshots**.
- Key hashing and normalization must agree across workers.
- Never use `peek` side effects as shuffle/commit markers.
- Mapper retries can emit duplicate partials; reducers must accept only **committed attempts** or deduplicate by source identity.
- Join fan-out can emit more rows than source events; never trust a `peek` counter for true cardinality.
- Scaling workers in/out requires managing keyed state, timers, checkpoints, and ownership/fencing.

A `parallelStream` inside one JVM **is not** a distributed system. Never extrapolate `parallelStream` benchmarks to cluster-wide network shuffles, disk spills, or source replays.

## 19. When Is an Explicit Loop Clearer Than a Stream?

Streams excel at:

- Transforming one collection/snapshot into a new result.
- Filtering and normalizing with straightforward functions.
- Computing `SUM/COUNT/MIN/MAX` or grouping via proper collectors.
- Selecting/sorting by comparators.
- Writing easy-to-test pure transformations.

Loops or state machines are often clearer when:

- Polling brokers and ACKing transactionally.
- Handling per-record `STOP/SKIP/QUARANTINE` errors with durable markers.
- Enforcing backpressure, retry timeouts, circuit breakers, and bounded in-flight work.
- Committing contiguous prefixes of source offsets.
- Writing multiple sinks with outbox/inbox protocols.
- Managing locks, leases, fencing, or checkpoints.

Nothing forces every data task into a Stream. **Pick the tool matching semantic boundaries** rather than disguising external orchestration inside long chains of `peek`.

## 20. Testing Non-Interference and Side Effects

### 20.1. Verify the Source Remains Unchanged

On a list of immutable records:

```java
List<RawEvent> before = List.copyOf(source);
Report result = process(source);
if (!source.equals(before)) {
    throw new AssertionError("Source mutated");
}
```

For mutable elements, `List.copyOf` is only a **shallow copy** and does not protect nested fields. For deep verification, snapshot immutable DTOs or compare key fields before and after.

### 20.2. Verify Results Under Order Changes

Run the same dataset under:

- Original order.
- Reversed or shuffled order (when business logic is order-independent).
- Chunked splits merged from partials.
- `stream()` vs. `parallelStream()` when collectors allow.

`SUM/COUNT` per key and currency must match within non-overflowing `long` bounds. For order-dependent calculations such as `FIRST/LAST`, enforce defined comparators and tie-breakers.

### 20.3. Test Duplicates and Payload Conflicts

Repeat identical event IDs/payloads; deduplication must leave one business effect. Repeat the same ID with a different payload; the pipeline must raise a conflict or apply explicit revision/correction rules. Using `Set.add` inside `filter` can hide bugs unless test orderings and schedules vary enough.

### 20.4. Verify Zero Dependency on `peek`

Disable debug code in `peek`, swap `toList` for another appropriate terminal, or run `count()` on a `SIZED` source. Business outputs must remain **unchanged** when debug callbacks do not run. Never assert "`peek` ran exactly N times" to validate commit logic.

### 20.5. Test Consequences of Late Exceptions

Put a bad `amount` or `Math.addExact` overflow on the 100th record:

- Source stays unmutated.
- Zero half-published external side effects occur.
- Unit-committed batches roll back or abort prior to publishing.
- When quarantine is permitted, bad records persist durably with reason codes and source offsets before ACKing.

## 21. Fault-Point Test Matrix

| Scenario | Pitfall when abusing `peek` | What must hold |
|---|---|---|
| `stream().peek(write).count()` on List | `write` may never execute | Never write via `peek` |
| `findFirst` on large source | Only a few items traversed | Never use to audit full source |
| Predicate calls `seen.add` | State/parallel race | Deduplicate inside collector/ledger |
| `forEach(source::add)` | Mutates traversed source | Separate target collection |
| `peek(s -> s.setCategory(...))` | Mutates source objects | `map` to immutable records |
| `parallelStream` writing `long[]` | Data race | Valid primitive reduce/collector |
| `peek` calling external API | Retries/partial effects | Explicit I/O + idempotency |
| Sink commit followed by lost ACK | Reprocessing | Dedup/transaction avoids double count |
| Mapper shuffle retry | Repeated partial | Attempt marker/fencing |
| Watermark/window updates | Multiple revisions | Never sum full-value UPSERT snapshots |
| Async DLQ uncommitted | ACK loses bad event | Durable quarantine before advancing |
| `processed_total` metric in `peek` | Misses skips or counts retries | Separate explicit metric boundaries |

## 22. Common Mistakes

1. **Calling `save`/`send`/`ack` in `peek`.** No guarantee callbacks run fully or transactionally.
2. **Believing `count()` always traverses all elements.** Sized sources can optimize traversal away.
3. **Changing `peek` to `map` while keeping unused side effects.** Still lacks an exactly-once effect contract.
4. **Calling `source.add/remove/clear` in a lambda over `source`.** Violates non-interference.
5. **Mutating objects/keys already inside `groupingBy`/dedup/`sorted`.** Corrupts identity, hashes, and comparators.
6. **Using `HashSet.add` in `filter` as durable deduplication.** No checkpoints; unsafe in parallel.
7. **Assuming `AtomicInteger` makes a stateful predicate stateless.** Scheduling/order still alters outputs.
8. **Counting records via `peek` logs.** Debug logs can drop or repeat.
9. **Assuming `forEachOrdered` gives exactly-once semantics.** Ordering is not durable commit.
10. **Updating a shared `HashMap` inside `parallelStream().forEach`.** Data races and lost updates.
11. **Reusing a Stream after a terminal operation.** Streams are single-use.
12. **Swapping `findFirst` for `findAny` when first position matters.** Loses encounter-order guarantee.
13. **Adding `unordered()` for speed despite ordering contracts.** Can pick wrong records.
14. **Assuming `Stream.toList` is mutable.** Since Java 16, it returns an unmodifiable list.
15. **Assuming every intermediate Stream step allocates a `List`.** Many steps fuse lazily; only stateful ones buffer.
16. **Expecting Java Streams to supply backpressure, Kafka checkpoints, or watermarks.** Those belong to runtime protocols.
17. **Handling errors via `catch(Exception) -> null` then filtering.** Silently drops transactions.
18. **Counting heartbeats/quarantine rows as zero revenue outside contract.** Corrupts business metrics.
19. **Confusing `orderId` with `eventId` during deduplication.** Drops legitimate corrections.
20. **Computing AVG by averaging partial AVGs.** Fails to combine sums and counts.
21. **Using `double` for money as an optimization.** Introduces representation and rounding drift.
22. **Omitting reference/schema versions on replay.** Pure mappers change output if external lookups shift.
23. **Treating debug logs as commit proof.** Logs can flush before rollback or disappear after commit.
24. **Spawning unbounded async requests in `peek` for throughput.** Causes backlog and OOM.
25. **Testing only sequential happy paths.** Hides races, replays, and short-circuit skips.
26. **Treating callback execution as proof a record is `FINAL`.** Completeness, quality gates, and commits are separate.

## 23. Practice Exercises

**Exercise 1 — Lazy evaluation.** Create a Stream with a `map` that prints logs, without adding a terminal operation. What happens? After `toList`, why should logs never be a business completion criterion?

**Exercise 2 — Non-interference.** Identify the bug in `list.stream().forEach(list::add)`. Write two safe alternatives: creating a new list or modifying the list prior to opening a Stream.

**Exercise 3 — Filter side effects.** A predicate removes blank elements directly from the source inside `filter`. Fix it using a standalone `removeIf` or `filter(...).toList()`, and explain the mutability difference.

**Exercise 4 — Mutating objects.** Using `peek` to call `sale.setCategory("PHONE")`: why is this dangerous even if no `ConcurrentModificationException` occurs? Rewrite using immutable records.

**Exercise 5 — `count()` and `peek`.** On `List.of(1, 2, 3)`, increment an `AtomicInteger` inside `peek` and call `count()`. Should you expect `counter == 3`? Explain the `SIZED` optimization.

**Exercise 6 — Side-effecting `map`.** If `map` invokes an audit API and returns the element unchanged while the terminal is `count()`, what can go wrong? Propose the right audit boundary.

**Exercise 7 — Short-circuiting.** When `anyMatch` hits a bad record immediately, did `peek`/`map` run across all records? Why can't it validate the whole source?

**Exercise 8 — Ordering.** Compare `findFirst`, `findAny`, and `limit` on ordered/parallel Streams. When does switching for optimization alter business semantics?

**Exercise 9 — Statelessness.** Does `filter(e -> counter.incrementAndGet() <= 100)` on a parallel Stream return the first 100 events in source order? How should you rewrite it?

**Exercise 10 — Deduplication.** Why is `filter(e -> seen.add(e.id()))` hazardous in parallel and across replays? Write `Collectors.toMap` to retain one event per ID and detect conflicts.

**Exercise 11 — Business key.** Two events share `orderId`, one being a valid correction. Why is deduplicating by `orderId` wrong? Identify the proper event ID/revision fields.

**Exercise 12 — Collector.** Write `Collectors.toMap` for `SUM/COUNT` per `(currency, category)` with `Math.addExact`. Why must the merge function never call a database?

**Exercise 13 — AVG.** Two mappers report `sum=100, count=2` and `sum=900, count=9`. Compute the true AVG and explain why averaging the two averages fails.

**Exercise 14 — Java demo.** Run `NonInterferingStreamDemo` and verify `rawRecords=8`, `normalizedRecords=7`, `uniqueEvents=6`, `duplicateAttempts=1`, `totalCents=4600`.

**Exercise 15 — Unchanged source.** Add an assertion verifying the source matches its initial snapshot. When elements are mutable objects, why is `List.copyOf` insufficient to catch field mutations?

**Exercise 16 — Conflict.** Change the replayed `E-03` amount in the demo to `400` cents. What exception is expected? Why must you not arbitrarily pick first or last?

**Exercise 17 — Parallel aggregation.** Run the same events with `parallelStream` for primitive `SUM`. Compare against the sequential baseline and state the associativity/overflow conditions.

**Exercise 18 — `forEach`.** Explain the difference between `forEach` and `forEachOrdered`, and why neither provides an exactly-once transaction for HTTP/DB calls.

**Exercise 19 — Batch commit.** A job stages 100 results and row 101 fails parsing. If the first 100 rows already wrote to the DB in `peek`, what risk occurs on retry? Design an atomic unit or committed-prefix protocol.

**Exercise 20 — Streaming.** A continuous source feeds windowed aggregates with watermarks and allowed lateness. Why can't `Stream.peek` updating a global `HashMap` replace checkpointed keyed state?

**Exercise 21 — Retries.** Event `E-17` commits to the sink before the ACK drops. On replay, which `map`/log operations may rerun, and what must happen to the business effect?

**Exercise 22 — Metrics.** Is a `processed_total` counter inside `peek` reliable for counting unique committed records? Design metrics separating attempts, accepted, committed, and published counts.

**Exercise 23 — Quarantine.** A record missing `amount` gets caught, turned into `null`, and filtered away. What went wrong? Diagram a `STOP/SKIP/QUARANTINE` flow with durable progress.

**Exercise 24 — Backpressure.** A `peek` lambda fires async API calls per event without awaiting results. Analyze memory and premature-commit risks; propose bounded in-flight bytes/requests.

**Exercise 25 — Distributed shuffle.** A mapper restarts and sends the same partial `SUM` twice. Why is an associative collector alone insufficient for a correct grand total? What ID/commit protocol is needed?

**Exercise 26 — Testing.** Design tests running identical inputs in reversed order, parallel, with duplicates, overflow, conflicts, crash after sink commit, and validation failures. State invariants across results, currencies, windows, and sources.

**Exercise 27 — Code review.** Spot three bugs in:

```java
AtomicInteger count = new AtomicInteger();
List<Sale> result = source.parallelStream()
    .peek(x -> source.remove(x))
    .filter(x -> count.incrementAndGet() < 100)
    .peek(x -> database.insert(x))
    .toList();
```

Rewrite it following `immutable snapshot -> pure filter/map -> collector/result -> explicit commit`.

### Hint for Exercise 14

```text
Input source        : 8 records
Excluded heartbeat  : 1
Normalized records  : 7
Redelivered E-03    : 1
Unique business IDs : 6

PHONE  = 1200 + 300 - 100 = 1400 cents
BOOK   = 500 + 200        = 700 cents
LAPTOP = 2500             = 2500 cents
TOTAL  = 4600 cents
```

### Hint for Exercise 27

There are at least three independent flaws:

1. `source.remove(x)` interferes with the traversed source, especially dangerous in parallel Streams.
2. `count.incrementAndGet() < 100` makes the predicate schedule-dependent rather than picking a deterministic prefix.
3. `database.insert(x)` inside `peek` lacks guaranteed execution, safe commit, and retry idempotency.

Fixing only one of the three lines while leaving the other two still fails to produce a reliable pipeline.

## 24. Key Takeaways

**Never mutate the source being traversed by a Stream, and never depend on `peek` side effects for business correctness.** The Stream API favors **non-interfering** and largely **stateless** functions; intermediate operations are lazy, work may be skipped or spread across threads, and short-circuiting visits only part of the input. `peek` is handy for debugging, not a boundary for commits, audits, ACKs, or publishing.

In **DATA_PROCESSING**, separate **pure transformations** (`filter/map/normalize`), **contractual collector/state accumulation** (`dedup/groupBy/SUM/COUNT`), and **external side effects** via explicit transactions, idempotency, and publish protocols. In batch, never mutate source snapshots mid-read; in streaming, keyed state and checkpoints belong to the runtime; in distributed pipelines, retries and shuffles need attempt identities and commit markers; in parallel Streams, avoid uncontrolled shared mutable state. Finally, assert source immutability, exact reconciliation by event ID/currency/window, and invariance when debug `peek` calls are removed. **A trustworthy pipeline is right because of its data, pure transforms, and commit protocol—not because an observation callback happened to run.**
