# Separating Pure Transformations from Side-Effect Operations

> **Flow Design · DATA_PROCESSING** — In a data pipeline, normalization, filtering, transformation, joining, grouping, and aggregation must produce explainable and verifiable results. An effective design principle is to **separate input-based calculation logic from operations that mutate or depend on the outside world**, such as reading databases, calling APIs, writing files, emitting events, writing logs, or reading the system clock. With Java Collections and the Stream API, this principle reduces rerun bugs and creates a solid foundation for scaling to batch, streaming, or distributed processing.

## 1. Lesson Objectives

After this lesson, you can:

1. Distinguish **pure transformations** from **side effects** using concrete Java examples.
2. Design a flow following the **functional core – imperative shell** pattern: ingest data at the boundary, compute in the core, and write results at the boundary.
3. Write normalization, validation, filtering, joining, and aggregation functions that do not directly depend on real time, network, files, or databases.
4. Identify dangerous side effects inside `map`, `filter`, `peek`, `forEach`, and custom collectors, especially when using `parallelStream()`.
5. Handle errors, state, time windows, retries, and idempotency when taking the pipeline to batch, streaming, or distributed processing.
6. Verify results using fixed datasets, reconciliation equations, and reproducible-input tests.

## 2. What Is a Pure Function?

A function is considered **pure** when, given the same inputs and fixed rules, it **returns the same result**, and calling the function **produces no externally observable effects**.

These two properties are related:

- **Determinism:** the same input data and explicitly passed context yield the same output value.
- **No observable side effects:** does not mutate shared objects, update databases, send messages, write files/logs, or alter global variables.

Examples:

```java
// Pure given stable inputs and immutable BigDecimal.
static BigDecimal applyDiscount(BigDecimal amount, BigDecimal discount) {
    return amount.subtract(discount);
}

// Impure: mutates a shared object.
static void addRevenue(Map<String, BigDecimal> totals,
                       String region, BigDecimal amount) {
    totals.merge(region, amount, BigDecimal::add);
}

// Non-deterministic based solely on parameters: date depends on system clock.
static LocalDate reportDay() {
    return LocalDate.now();
}
```

`applyDiscount` can be called again with the same two `BigDecimal` values and return the exact same value; it does not modify its input objects. `addRevenue` mutates `totals`, which the caller may still be using. `reportDay` reads external time: the same call can return two different dates.

One way to fix a clock-dependent function is to **pass the point in time as data**:

```java
static LocalDate reportDay(Instant now, ZoneId zone) {
    return now.atZone(zone).toLocalDate();
}

// The clock is read at the outer boundary:
Instant capturedNow = Instant.now();
LocalDate day = reportDay(capturedNow, ZoneId.of("Asia/Ho_Chi_Minh"));
```

Here, `Instant.now()` is still an externally dependent operation, yet it occurs at a controllable boundary; the date calculation logic can be tested with a fixed `Instant`.

### Do Not Interpret "Pure" as Forbidding All Local Variables

A function can allocate a new `ArrayList` or `HashMap`, populate the local structure, and return a result while **remaining pure at its interface** if none of that state is shared, parameters are not modified, and no mutable object leaks in a way that could later alter results. For example, Stream API collectors routinely use internal accumulators; that is an implementation detail, not necessarily an external side effect.

Conversely, a function consisting of a single `map(...)` line can still be impure if its lambda logs, reads/writes shared variables, or invokes a network service.

| Expression / Operation | Under What Condition Is It Pure? | Why Care? |
|---|---|---|
| `s -> s.strip().toUpperCase(Locale.ROOT)` | `s` is non-null, `Locale` rule is fixed | Same input produces same string |
| `o -> o.amount().multiply(rate)` | `rate` is passed in as a value, `o` is immutable | Does not read implicitly changing configuration |
| `o -> repository.find(o.customerId())` | Usually **not pure** | Performs I/O; database state can change |
| `o -> cache.get(o.customerId())` | Only if cache is an immutable snapshot treated as input | A mutable cache can change between calls |
| `o -> { counter++; return o; }` | **Not pure** | Mutates an external variable or causes races in parallel |
| `o -> { log.info("{}", o); return o; }` | **Not pure** | Logging is a side effect |
| `o -> new Order(o.id(), o.amount())` | Yes, if fields and construction rules have no hidden state | Allocating a new result object is not itself a side effect |

## 3. Why Separate Calculation from I/O?

Consider a revenue-reporting feature: the application loads orders from a database, normalizes statuses, filters `PAID` orders, joins region from customer data, groups by day and region, and writes a report.

If calculation logic both queries the database and writes report rows inside lambdas, the same calculation can be affected by network errors, a reference record changing mid-run, retry counts, or thread ordering. It becomes very hard to determine whether a rerun will produce **the same result** or duplicate writes.

A more controllable structure:

```mermaid
flowchart LR
    S[("Sources: file, DB, events")] --> A["Ingestion boundary<br/>read + snapshot + metadata"]
    A --> V["Pure core<br/>normalize + validate"]
    V --> F["Pure core<br/>filter + transform"]
    F --> J["Pure core<br/>join on snapshot"]
    J --> G["Pure core<br/>group + aggregate"]
    G --> C["Results + rejection reasons<br/>+ reconciliation info"]
    C --> W["Write boundary<br/>DB, file, topic, report"]
    V --> E["Error list with codes"]
    E --> W
```

This pattern is commonly called **functional core – imperative shell**:

- **Functional core:** functions that take data plus explicit policy and return new data; they do not fetch sources or write outputs themselves.
- **Imperative shell:** receives events, queries databases, loads configs, manages transactions, reads clocks, calls APIs, writes outputs, emits notifications, and orchestrates reruns.

Separating boundaries does not mean eliminating side effects; without read/write steps, a real pipeline cannot produce useful reports. The goal is to **place side effects at explicit boundaries**, reduce external dependency points, and ensure calculation logic can run against in-memory sample data.

## 4. Common Side Effects in Pipelines

| Side Effect | Example | Risk in Pipeline | Where to Place It |
|---|---|---|---|
| Reading external sources | JDBC, HTTP, file, message broker | Data changes between reads; timeouts | Read adapter at boundary |
| Writing external systems | `INSERT`, file upload, emit event | Duplicate writes on retry; partial writes on error | Write adapter, transactional/idempotent sink |
| Logging / metrics | `logger.info(...)`, increment counter | Call order/count distorted by lazy execution and retries | Record in orchestration layer or derive from result metrics |
| Reading the clock | `Instant.now()` | Cannot reproduce day/window selection | Capture timestamp once at boundary and pass in |
| Generating random values | `UUID.randomUUID()`, `Math.random()` | Retries generate different IDs, breaking deduplication | Generate/receive IDs at boundary, pass as input |
| Mutating shared data | `sharedMap.merge(...)` inside `map` | Race conditions, unstable results | Use local accumulators / proper collectors |
| Reading dynamic config | `System.getenv(...)`, dynamic feature flags | Same record evaluated under different rules across runs | Snapshot config/version as run parameter |
| External calls during join | One HTTP request per row | N+1 requests, rate limits, inconsistent results | Capture reference snapshot or enrich via controlled adapter |

Some side effects are necessary, such as logging errors or emitting downstream events after processing. What matters is that core functions return **results containing enough information** for the outer layer to execute those actions under a unified policy.

## 5. Designing Data Contracts for an Example

Problem: calculate **paid order count and revenue by day and region**. Source data consists of order ID, customer ID, string amount, status, and date. A reference table provides each customer's region.

To focus on isolating side effects, the example uses an immutable input collection, an immutable customer map, and explicit rules:

1. Normalize order ID, customer ID, and status via `strip()` and `toUpperCase(Locale.ROOT)`.
2. Dates are ISO `yyyy-MM-dd`; amounts are positive integer VND values represented as `BigDecimal`.
3. Validate types and valid domains before filtering. Invalid records become **rejected results with reason codes** rather than being silently dropped.
4. Keep only `PAID` orders; valid `CANCELLED` orders are filtered out by business rules, not treated as data errors.
5. Use an **inner join** on `customerId`, requiring each customer to have one region in the snapshot; records missing a reference are counted separately.
6. Group by `(day, region)` and sum revenue; `orderId` is assumed unique in this sample set. Real data requires dedicated deduplication/versioning policies.

Record types:

| Type | Key Fields | Role |
|---|---|---|
| `RawOrder` | `orderId, customerId, amountText, statusText, dayText` | Represents unverified input data |
| `CleanOrder` | `orderId, customerId, amount, status, day` | Represents only normalized and validated records |
| `Sale` | `day, region, amount` | Record enriched with region |
| `GroupKey` | `day, region` | Aggregation key |
| `Totals` | `count, revenue` | Aggregated value |
| `Report` | Counters, error list, and group totals | Calculation output with reconciliation evidence |

Output definitions must be exact: **revenue is the sum of amounts from valid `PAID` orders that matched a region in the reference snapshot**. If business rules require keeping orders without a region in an `UNKNOWN` group, update the contract, example, and reconciliation figures accordingly.

## 6. Java 17 Practice: Calculation Core Without Direct I/O

The example below runs standalone on Java 17+. Sample data is prepared in `main`. `parse`, `enrich`, `summarize`, and `calculate` compute solely from their parameters. Printing results lives separately in `publish` to highlight the side-effect boundary.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class PureFlowDemo {
    record RawOrder(String orderId, String customerId, String amountText,
                    String statusText, String dayText) {}

    enum Status { PAID, CANCELLED }

    record CleanOrder(String orderId, String customerId,
                      BigDecimal amount, Status status, LocalDate day) {}

    record Sale(LocalDate day, String region, BigDecimal amount) {}
    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(CleanOrder order) implements ParseResult {}
    record Rejected(String orderId, String reason) implements ParseResult {}

    // Report is a value result; do not expose mutable collections outside.
    record Report(
        int received, int valid, int paid, int included,
        List<Rejected> rejected,
        List<String> unmatchedOrderIds,
        Map<GroupKey, Totals> totals
    ) {
        Report {
            rejected = List.copyOf(rejected);
            unmatchedOrderIds = List.copyOf(unmatchedOrderIds);
            totals = Map.copyOf(totals);
        }
    }

    // Core: explicit normalization without relying on machine default Locale.
    static String normalize(String value) {
        return value == null
            ? null
            : value.strip().toUpperCase(Locale.ROOT);
    }

    // Core: parse data and return errors as data values.
    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String id = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String statusText = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(statusText) && !"CANCELLED".equals(statusText))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null)
            return new Rejected(id, "MISSING_AMOUNT");

        // Demo contract: positive integer VND without separators.
        String amountText = raw.amountText().strip();
        if (!amountText.matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");
        BigDecimal amount = new BigDecimal(amountText);
        if (amount.signum() <= 0)
            return new Rejected(id, "INVALID_AMOUNT");

        if (raw.dayText() == null || raw.dayText().isBlank())
            return new Rejected(id, "MISSING_DAY");

        try {
            LocalDate day = LocalDate.parse(raw.dayText().strip());
            Status status = Status.valueOf(statusText);
            return new Accepted(
                new CleanOrder(id, customerId, amount, status, day));
        } catch (DateTimeParseException ex) {
            return new Rejected(id, "INVALID_DAY");
        }
    }

    // Core: join against immutable snapshot passed as parameter.
    static Optional<Sale> enrich(
        CleanOrder order, Map<String, String> regionByCustomer
    ) {
        return Optional.ofNullable(
            regionByCustomer.get(order.customerId())
        ).map(region -> new Sale(order.day(), region, order.amount()));
    }

    // Core: Collector builds local state, never mutating external shared Maps.
    static Map<GroupKey, Totals> summarize(List<Sale> sales) {
        return sales.stream().collect(
            Collectors.groupingBy(
                sale -> new GroupKey(sale.day(), sale.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    sale -> new Totals(1L, sale.amount()),
                    (left, right) -> new Totals(
                        left.count() + right.count(),
                        left.revenue().add(right.revenue()))
                )
            )
        );
    }

    // Core orchestrator: intermediate structures never escape as mutable.
    static Report calculate(
        List<RawOrder> source,
        Map<String, String> regionByCustomer
    ) {
        List<ParseResult> parsed = source.stream()
            .map(PureFlowDemo::parse)
            .toList();

        List<Rejected> rejected = parsed.stream()
            .filter(value -> value instanceof Rejected)
            .map(value -> (Rejected) value)
            .toList();

        List<CleanOrder> valid = parsed.stream()
            .filter(value -> value instanceof Accepted)
            .map(value -> ((Accepted) value).order())
            .toList();

        List<CleanOrder> paid = valid.stream()
            .filter(order -> order.status() == Status.PAID)
            .toList();

        List<String> unmatched = paid.stream()
            .filter(order -> !regionByCustomer.containsKey(order.customerId()))
            .map(CleanOrder::orderId)
            .toList();

        List<Sale> joined = paid.stream()
            .flatMap(order -> enrich(order, regionByCustomer).stream())
            .toList();

        return new Report(
            source.size(), valid.size(), paid.size(), joined.size(),
            rejected, unmatched, summarize(joined));
    }

    // Side-effect boundary: console output, logs, or DB writes can be swapped here.
    static void publish(Report result) {
        System.out.printf(
            "input=%d valid=%d invalid=%d paid=%d joined=%d unmatched=%d groups=%d%n",
            result.received(),
            result.valid(),
            result.rejected().size(),
            result.paid(),
            result.included(),
            result.unmatchedOrderIds().size(),
            result.totals().size());

        result.totals().entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | %d | %s%n",
                entry.getKey().day(),
                entry.getKey().region(),
                entry.getValue().count(),
                entry.getValue().revenue().toPlainString()));

        result.rejected().forEach(item ->
            System.out.printf("REJECT %s: %s%n",
                item.orderId(), item.reason()));
        result.unmatchedOrderIds().forEach(id ->
            System.out.println("UNMATCHED " + id));
    }

    public static void main(String[] args) {
        // Input boundary: replace with JDBC, CSV, or message source adapter as needed.
        List<RawOrder> snapshot = List.of(
            new RawOrder("O-101", " C01 ", "120000", " paid ", "2026-11-01"),
            new RawOrder("O-102", "C02", "80000", "PAID", "2026-11-01"),
            new RawOrder("O-103", "C01", "50000", "CANCELLED", "2026-11-01"),
            new RawOrder("O-104", "C99", "45000", "PAID", "2026-11-01"),
            new RawOrder("O-105", "C02", "abc", "PAID", "2026-11-01"),
            new RawOrder(" O-106 ", "c01", "30000", "PAID", "2026-11-01")
        );
        Map<String, String> regions = Map.of(
            "C01", "Bắc",
            "C02", "Nam"
        );

        Report result = calculate(snapshot, regions);
        publish(result);  // Side effects confined to the output boundary.
    }
}
```

**Expected output:**

```text
input=6 valid=5 invalid=1 paid=4 joined=3 unmatched=1 groups=2
2026-11-01 | Bắc | 2 | 150000
2026-11-01 | Nam | 1 | 80000
REJECT O-105: INVALID_AMOUNT
UNMATCHED O-104
```

Count reconciliation:

```text
input = invalid + valid
      = 1 + 5 = 6

valid = notPaid + paid
      = 1 + 4 = 5

paid = unmatched + joined
     = 1 + 3 = 4

SUM(report.count) = joined = 3
SUM(report.revenue) = 150000 + 80000 = 230000
```

The four valid `PAID` orders before joining total `275000`; the `45000` difference is order `O-104` missing a reference customer. The core also returns `unmatchedOrderIds` so the outer layer can record and handle it; returning only `Map<GroupKey, Totals>` would make the cause of the discrepancy hard to trace.

### What Makes This Example Pure?

- `normalize` and `parse` take input values, return new results, and neither log nor mutate original records.
- `enrich` reads `regionByCustomer` frozen in `Map.of(...)`; the same `CleanOrder` and reference map yield the same result.
- `summarize` produces a new map of groups; the collector's internal accumulator does not mutate caller-owned data.
- `calculate` merely orchestrates transformations; `Report` copies result lists/maps into unmodifiable structures through its API.
- `publish` holds explicit side effects. To write to a database instead of printing to the console, swap the outer adapter without modifying `parse` or `summarize`.

**Scope of guarantee:** `calculate` is pure only as long as inputs are not mutated during computation. `List.of` and `Map.of` enforce this in the example. With mutable `List`/`Map` from other libraries, the read adapter should create an **immutable snapshot** or guarantee exclusive ownership before calling the core. `Report` contains immutable element types (`BigDecimal`, `LocalDate`, `String`), so copying the `Map`/`List` suffices for the sample; if elements inside were mutable, appropriate deep copying would be required.

## 7. Moving a Side-Effect-Heavy Pipeline to Proper Boundaries

Consider a problematic implementation:

```java
// Anti-pattern illustration. Do not use in production.
List<Order> orders = repository.findAll().stream()
    .filter(o -> {
        metrics.increment("seen");
        return o.isPaid();
    })
    .map(o -> {
        Customer customer = customerApi.fetch(o.customerId());
        auditRepository.save("processing " + o.id());
        return o.withRegion(customer.region());
    })
    .toList();
```

The problem is not just code length:

- `filter` increments a metric; if the stream never runs a terminal operation, the metric never increments. If the pipeline is rerun, the metric increments again.
- Each `map` performs I/O; a network error on one customer can abort the entire pipeline or produce inconsistent results if customer info changes mid-run.
- `auditRepository.save` sits inside a lambda, causing side effects mid-transformation; on retries or parallel execution, write ordering and counts are hard to control.
- `findAll` can load too much data; reporting logic is tightly coupled to the source and fetch mechanism.
- Unit tests must stand up repositories, APIs, and audit sinks even when testing only filtering logic.

A more controllable separation:

```text
Application service / Adapter (with I/O)
    1. Read order snapshot and customer reference data
    2. Record sourceVersion, contractVersion, run timestamp
    3. Call calculate(snapshot, referenceSnapshot) [pure core]
    4. Validate metrics and publication policy
    5. Write report + error rows by deterministic key/version
    6. Record metrics/logs and mark job complete
```

You can design an ingestion layer for JDBC, S3, API, or Kafka that returns a `BatchInput` containing `records`, `referenceSnapshot`, and `metadata`. The core accepts that object or its fields as **explicit inputs**, never calling adapters directly.

In a real application, steps 1–6 do not automatically form a single transaction. You must explicitly define the "completed" condition, rerun behavior on failure, and reconciliation strategy when one system is updated while another has not yet received results.

## 8. Stream API: Lambdas and Side Effects

### 8.1. `map`, `filter`, and `flatMap` Should Describe Data, Not Control I/O

Operators like `map`, `filter`, `flatMap`, `sorted`, and `groupingBy` express logic cleanly when lambdas do not depend on shared state. A good example:

```java
List<String> normalized = source.stream()
    .filter(Objects::nonNull)
    .map(String::strip)
    .filter(value -> !value.isBlank())
    .map(value -> value.toUpperCase(Locale.ROOT))
    .toList();
```

Conversely, mutating an external variable to collect results is risky:

```java
// Anti-pattern: mutating a shared List inside a pipeline.
List<String> bad = new ArrayList<>();
source.parallelStream()
    .filter(Objects::nonNull)
    .forEach(value -> bad.add(value.strip())); // race and unstable behavior
```

`ArrayList` is not safe for concurrent writes from multiple threads. Even with a synchronized collection, the code still relies on side effects and execution order, inviting performance issues. When the goal is building a list, use `map(...).toList()` or an appropriate `collect(...)`.

### 8.2. `peek` Is Not Where Business Logic Belongs

`peek` is typically used for observation/debugging, but the Stream API is **lazy** and optimizations can cause `peek` invocation counts to deviate from user expectations if the terminal operation does not need to traverse elements. For example:

```java
// Anti-pattern: do not use peek to write audits, debit money, or increment counters.
long count = source.stream()
    .peek(order -> auditRepository.save(order.id()))
    .count();
```

Calling `peek` cannot serve as a contract that every record was reliably audited. Executing side effects must live separately in the orchestration layer with explicit success/failure tracking.

### 8.3. `forEach` Is a Terminal Operation That Can Have Side Effects

`forEach` fits when the explicit intent is performing an action, such as printing results in `publish`. However, `forEach` order on a parallel stream is not guaranteed; `forEachOrdered` preserves encounter order when defined, yet reduces parallelism benefits and still does not provide transactions or safe retries.

If you only want to **build a new result**, prefer `map`, `filter`, `reduce`, and `collect` to express data transformations. If you need to **write externally**, gather results or build commands so the outer layer coordinates writes under clear completion policies.

### 8.4. Collectors Need Proper Associative Operations

`reduce(identity, accumulator, combiner)` may run over multiple data partitions. For results to stay accurate when splitting data, `identity` must be a true identity element and the combining operation must be **associative**.

For the revenue report:

- `identity = (0, 0)`;
- combine `(countA, sumA)` and `(countB, sumB)` by component-wise addition;
- `BigDecimal.add` and count addition over valid rules are associative across groups; `long` counts still require overflow assessment at massive scale.

Do not use a shared mutable `Totals` as an identity and mutate it across threads. Moreover, subtraction or per-step rounding is generally not associative; distributed aggregation requires designing consistent combiners and rounding rules.

## 9. Separating Calculation Does Not Mean Ignoring Errors

In the example, `parse` does not call `logger.error` or push records to a dead-letter queue. Instead, it returns `Accepted` or `Rejected` with a reason code. This is **error as data**.

| Core Result | Meaning | Outer Layer Action |
|---|---|---|
| `Accepted(CleanOrder)` | Normalized and validated | Eligible for filtering/joining |
| `Rejected(orderId, reason)` | Missing/invalid structure or domain | Write error set, count by code; enable fix and reprocess |
| `unmatchedOrderIds` | Valid record missing reference | Re-lookup, quarantine, or map to `UNKNOWN` per contract |
| `Report.totals` | Aggregated data | Check invariants then write to sink |
| Counters | Stage processing evidence | Emit metrics, alerts, and reconcile |

**Not every error should become `Rejected`**. Database connection failure, network timeouts, or full disks are **operational/I/O errors** belonging to adapters. The outer layer must decide bounded retries, backoff, circuit breakers, dead-lettering, or halting the job. Conversely, a malformed amount `"abc"` should not be retried indefinitely: the same input will keep failing until corrected.

When a single record has multiple errors, the contract must choose whether to return the **first error** or a **list of all errors**. The `parse` sample above returns the first error to stay concise; production pipelines can return a list of error codes when detailed reconciliation is required.

## 10. Batch: Same Calculation, Different Runs

In **batch**, an application typically processes a bounded dataset and publishes results upon completion.

Suppose a monthly reporting job receives:

```text
BatchInput {
  sourceSnapshotId
  referenceSnapshotId
  contractVersion
  reportingPeriod
  orders
  customerRegions
}
```

The calculation core receives only snapshots and policies to produce a report. When the job fails before writing the report, it can recompute over the same `BatchInput` and expect **the same values**. However, this holds only if snapshots are genuinely immutable and no rule depends on external mutable state.

**Writing output remains a side effect:**

- If reports are written using `INSERT` every time, reruns can create duplicate rows for the same `(day, region)`.
- Write by unique key `(snapshotId, day, region)` or `(reportVersion, day, region)` using `UPSERT` or controlled overwrite.
- If reports are served to users, define when all partitions/days have finished writing before flipping status to "ready".
- If error streams target a separate sink, account for partial writes and post-failure reconciliation.

Isolating the core makes **recomputation** easier, while **idempotency** of writes remains the responsibility of adapters and output contracts.

### When Data Exceeds Memory

The example uses multiple intermediate `List`s for clarity. Over millions of records, loading all data onto the heap is unnecessary. You can stream/page through records, filter and partially aggregate chunks, and combine `Totals` by key. If the number of groups is still huge, use out-of-core storage/state or a suitable batch engine.

Boundary separation still applies: input I/O **reads the next chunk**, core **transforms the chunk + updates explicitly passed calculation state**, and output I/O **writes results/checkpoints**. Avoid hiding I/O inside lambdas so resource limits and retries can be coordinated externally.

## 11. Streaming: Make State an Explicit Input and Output

In continuous event-processing systems, you cannot wait for "all data" to return a single complete `Report`. State must be retained per key and window; for example, revenue by `(region, windowStart)`.

The **pure core** mindset still helps. Instead of functions mutating a global state store directly, express state transitions:

```text
transition(currentState, event, explicitPolicy)
    -> { nextState, outputs, errors }

effectful adapter:
    1. Read event and current state
    2. Call transition(...)
    3. Persist nextState + read progress per engine mechanism
    4. Emit outputs to appropriate sinks
```

A minimal example using immutable state as a value:

```java
record RevenueState(long count, BigDecimal amount) {}

static RevenueState addPaid(RevenueState state, BigDecimal payment) {
    return new RevenueState(
        state.count() + 1,
        state.amount().add(payment));
}
```

`addPaid` takes state and payment, returning a new state without knowing whether state lives in a `HashMap`, RocksDB, a database, or a streaming engine backend. The outer layer must ensure that on event replay, state is restored accurately and not double-counted.

### Event Time and Windows

For each event, know:

- **Event time:** when the business event occurred, usually stored in a field like `occurredAt`.
- **Processing time:** when the engine processes it, which can differ from event time.
- **Window:** time interval grouping events, e.g., `[10:00, 10:05)`.
- **Watermark / late-event policy:** rules determining when a window is ready to publish and how late arrivals are handled.

To keep the core reproducible, pass `occurredAt`, window policies, and necessary time-progress info via **explicit parameters or control events**. Never let an aggregation function call `LocalDateTime.now()` per element to assign windows.

An event occurring at `09:59` but arriving at `10:07` still belongs to its corresponding event-time window if the contract allows it. Policies for updating an already-emitted window must be explicit: drop, emit a correction, or retract the old value.

### Deduplication, Replay, and Checkpoints

Separating pure logic alone does not solve every streaming challenge:

- When a source provides **at-least-once** delivery, an event can be re-read after failure; define a deduplication key (`eventId` or `orderId + version`).
- Deduplication state can grow unboundedly; pick retention/TTL based on source characteristics and replay windows.
- A paid event later refunded may require **retraction** or a compensating entry. Simply filtering `PAID` and summing is insufficient.
- Checkpoints and read offsets must align with state and sinks; **exactly-once** is meaningful only across connectors, engines, and sinks that genuinely support it.

When the pure core emits "commands to write", writing can still fail. Transactional sinks, outbox patterns, sink deduplication, or idempotency keys may be needed to protect outputs. An output command with a stable ID is far safer to retry than generating a new UUID on every retry.

## 12. Distributed, Parallel, and Correct Execution

`parallelStream()` runs inside one JVM; distributed engines spread work across multiple processes/machines. In both cases, pure transformations reduce contention risks because each record can be processed independently.

However, aggregating accurately across partitions still requires:

1. **Proper partition keys:** all records for the same `(day, region)` are routed or combined in the right place.
2. **Valid combiners:** `(count, revenue)` has an identity and associativity; independent of arbitrary arrival order.
3. **Consistent reference snapshots:** when joining with a customer table, workers must use versions aligned on time/version.
4. **Retry and rewrite management:** rerunning a partition must not inflate published numbers.
5. **Monitoring skew and resources:** a region with excessive orders can create a hot spot; group/state counts can grow rapidly.
6. **Clear limits and failure policies:** failure of a source or sink must never be disguised as a "valid empty list".

**Purity is a property of logic**, whereas distribution, checkpointing, backpressure, scheduling, and commit protocols are properties of the runtime system. Good designs require both layers.

## 13. Verification: Same Inputs Must Yield Same Outputs

Because the core does not depend on databases, HTTP, or clocks, it can be tested directly with `List.of(...)` and `Map.of(...)`. This supports **unit tests**, golden dataset checks, and cross-checks between batch and streaming.

| What to Verify | How to Test on Core | Risk Caught |
|---|---|---|
| Normalization | `" c01 " -> "C01"`, fixed locale | Join failures from formatting differences |
| Validation | `amountText="abc" -> INVALID_AMOUNT` | Invalid rows summed or silently dropped |
| Filtering | `CANCELLED` excluded from revenue | Mixing invalid and business-excluded statuses |
| Join | `C99` appears in `unmatchedOrderIds` | Silent loss of orders after join |
| Aggregation | Bắc `150000`, Nam `80000` | Wrong counts/sums, wrong group keys |
| Determinism | Calling `calculate` twice on same snapshot gives equal results | Hidden state or clock dependency |
| Input immutability | Objects in input `List`/`Map` remain unchanged afterward | Unexpected mutation |
| Reruns | Writing same report twice does not multiply rows | Sink lacks idempotency |
| Parallel/distributed | Compare outputs across shuffled order and valid partitioning | Order-dependent reducers or shared state |

A quick check in Java without external infrastructure:

```java
Report once = PureFlowDemo.calculate(snapshot, regions);
Report twice = PureFlowDemo.calculate(snapshot, regions);

if (!once.equals(twice)) {
    throw new AssertionError("Pure core produced different results");
}
```

This assumes `snapshot` and `regions` are immutable data, and `Report` plus nested values implement value equality. This check **does not prove the entire system is pure**; it only detects certain violations on a concrete dataset. Add boundary cases, precision tests, version/snapshot checks, and adapter tests under I/O failures.

### Operational Reconciliation

After writing results, also record:

- `input_count`, `invalid_count`, `filtered_count`, `unmatched_count`, `included_count`.
- `SUM(output.count)` and `SUM(output.revenue)` to reconcile against the accepted set.
- `sourceSnapshotId`, `referenceSnapshotId`, `contractVersion`, `runId`, or source event versions.
- Retry counts, read/write errors, latency, lag, state size, and checkpoint duration where applicable.
- Status markers distinguishing **computed**, **written**, and **published**; these three states do not automatically coincide.

Keeping **core** metrics (inputs, outputs, filtered records) separate from **I/O** metrics (retries, network errors, commit status) speeds up root-cause analysis when reports look wrong.

## 14. When Not to Force Everything into Pure Functions?

Some requirements demand external interaction: querying reference data too large to snapshot in RAM, sending instant alerts, updating a state store, or calling a payment service. Do not pretend these are pure computations.

Instead:

- Define clear **adapter interfaces** for reading/writing along with timeout, retry, and idempotency policies.
- Keep separable transformations as functions taking explicit parameters.
- Choose boundaries suited to resources: process in chunks or event-by-event rather than forcing the entire dataset into memory.
- Consider pushing `WHERE`, `JOIN`, and `GROUP BY` down to the database when appropriate; **querying and reading snapshots** are I/O, while reporting logic still needs clear contracts and reconciliation checks.
- For streaming state, separate the **state transition function** from the **state storage mechanism**, making rules testable even when engines use complex checkpoints or state backends.

The goal is an understandable design suited to data volume, not maximizing the number of functions labeled "pure".

## 15. Self-Practice Exercises

1. Why does `map(order -> { repository.save(order); return order; })` introduce risks on reruns or when switching to `parallelStream()`? Move `save` to an appropriate boundary.
2. Write a pure `businessDate(Instant occurredAt, ZoneId zone)` function. Explain the difference between passing `Instant` in versus calling `Instant.now()` inside the function.
3. Explain why using `peek` to write audit records can cause missing audit entries even when the terminal operation returns the expected count.
4. Using the sample dataset, explain the equation `6 = 1 invalid + 1 notPaid + 1 unmatched + 3 included` and how results change if switching from inner join to an `UNKNOWN` group.
5. An application wraps a `Map` via `Map.copyOf`, but the map values are mutable objects. Is deep immutability guaranteed? What needs to change?
6. A `PAID` stream is reprocessed after a crash. Is the pure `addPaid` core enough to prevent double-counting? What states and guarantees are needed in the outer layer?
7. When computing `AVG` across multiple workers, why must you carry `(sum, count)` rather than averaging worker averages? What condition makes combining valid?
8. Redesign a flow with three side effects: reading customer via API, writing to a database, and emitting a Kafka event. Specify the core's explicit inputs, computed outputs, idempotency keys, and commit/emit ordering considerations.

**Takeaway:** In `DATA_PROCESSING`, place **normalization, validation, filtering, transformation, joining, and aggregation** in functions with explicit data inputs and outputs; place **I/O, logging, clocks, retries, and commits** at coordinated boundaries. This separation makes reasoning and verification on Java Collections/Stream API straightforward while preserving business logic when moving to batch, streaming, or distributed processing—where state, windows, backpressure, failures, and reruns must also be addressed.
