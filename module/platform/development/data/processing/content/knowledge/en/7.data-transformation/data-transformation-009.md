# Combining Multiple Transformations While Keeping Execution Order Explicit

> **Chapter:** Data Transformation  
> **Module:** DATA_PROCESSING — Design data processing pipelines using normalization, filtering, transformation, grouping, joining, and aggregation on Java Collections and the Stream API; apply across batch, streaming, and distributed processing while accounting for state, time windows, backpressure, errors, and verifiability.

In practice, data rarely undergoes a single transformation. A transaction may flow through **validate structure → parse types → normalize region code → filter cancelled transactions → calculate promotion → assign time window → group → sum → export results**. Every individual step can be right, yet **swapping step order can make the entire pipeline wrong**.

For instance, if policy counts only transactions whose *post-discount* amount is at least 100, a transaction of 105 with a 10% discount yields 94.50 and must be excluded. Filtering by the threshold before applying the discount keeps it instead. Both steps implement their own logic correctly; the bug lies in **composition order**.

This lesson shows how to design ordering as a readable, testable, and observable contract rather than an accidental chain of calls or one long function full of side effects.

## 1. Learning Outcomes

After studying this lesson, you will be able to:

1. Distinguish **logical stage order**, **element encounter order**, and **actual runtime execution order** when using the Java Stream API.
2. Recognize transformations that commute safely versus **non-commutative** pairs such as threshold filtering with discounts, rounding with scaling, or top-N selection with sorting.
3. Design stages with explicit input/output types, preconditions, postconditions, and error policies.
4. Compose `map`, `filter`, `flatMap`, `distinct`, `sorted`, `collect`, and `Function.andThen` with clear semantics; avoid side effects in Streams.
5. Determine the order of parsing, key normalization, deduplication, joining, windowing, grouping, and aggregation in batch and streaming.
6. Verify outputs, replay determinism, and impacts under parallel or distributed execution.

## 2. "Order" Has Three Distinct Meanings

**Stage order** expresses logical dependencies between processing steps:

```text
raw -> parse -> normalize -> transform -> filter -> group -> aggregate -> sink
```

**Encounter order** is the sequence of elements in an ordered source, such as an `ArrayList` or `Stream.of("A", "B", "C")`. Some Stream operations preserve or rely on encounter order; others like collecting into a `HashMap` provide no key iteration order guarantee.

**Execution order** is when the JVM actually runs each callback on elements. In sequential streams, many intermediate operations evaluate lazily element-by-element; in parallel streams, elements can be processed concurrently and interleaved. **A stage diagram is not a promise that the JVM finishes stage A for the entire batch before starting stage B**.

Example:

```java
List<String> result = Stream.of(" a ", "  ", " b ")
    .map(String::strip)
    .filter(s -> !s.isBlank())
    .map(String::toUpperCase)
    .toList();

// result: ["A", "B"]
```

Logically, `strip` precedes `isBlank` and uppercasing. In a sequential stream, however, `" a "` can pass through all three stages before the JVM touches `"  "`. Stateful operations such as `sorted` and `distinct` may buffer elements, so never infer per-element execution timing merely from dot-chain positions in source code.

## 3. Modeling Each Transformation with a Contract

A stage must answer: **what does it take, what does it produce, what may it change, how can it fail, and does it depend on ordering relative to other stages?**

| Stage | Input → Output | Preconditions | Postconditions and Errors |
| --- | --- | --- | --- |
| Validate | `RawEvent → ValidRawEvent` or error branch | Source record present | Separates missing required fields, schema errors, out-of-domain values |
| Parse | `ValidRawEvent → ParsedEvent` | Format, locale, time zone known | Numbers/timestamps strongly typed; parse errors traceable |
| Normalize | `ParsedEvent → CanonicalEvent` | Canonical code table, rule version | Unified region/keys; never guess missing values |
| Enrich/Join | `CanonicalEvent + Reference → EnrichedEvent` | Normalized keys; reference valid at event time | Supplemental entity fields valid for effective time |
| Transform | `EnrichedEvent → CalculatedEvent` | Currency, units, rounding rules clear | Derived fields carry formula and version |
| Filter | `CalculatedEvent → 0 or 1 Event` | Predicate reads already-populated fields | Keeps/drops strictly per business requirement |
| Assign window | `Event → (Key, Window, Event)` | Valid event time | Assigned to proper time window and late-event policy |
| Group/Aggregate | `Stream<Event> → Map<Key, Result>` | Stable keys, defined combiner | Accurate aggregates; never exposes mutable accumulators |
| Sink | `Result → output` | Output matches schema and version contract | Stored/published per idempotency or update requirements |

Default order depends on the problem; the table above is a design framework, **not** a rigid rule for every system. For example, filtering a cancellation flag before parsing saves work **if** policy says cancelled transactions need not be parsed. If auditing every received record is required, validate and record errors before dropping cancelled items.

### Name Stages by Meaning, Not Generic Verbs

A vague name like `normalize` hides ordering assumptions. Prefer `parseAmount`, `canonicalizeRegion`, `convertCurrency`, `applyDiscount`, `roundMoney`, `filterMinimumNetAmount`, and `assignEventTimeWindow`. Readers immediately see which values must exist beforehand and which are created.

Where practical, introduce distinct intermediate types such as `RawSale`, `ParsedSale`, and `CanonicalSale`; the compiler prevents passing unparsed data into numeric functions. When two stages both take and return `CanonicalSale`, document and test their business ordering explicitly.

## 4. When Does Reordering Change Results?

Two transformations `A` and `B` can be swapped only if they share the same domain, same error policy, and satisfy:

\[
A(B(x)) = B(A(x))
\]

across all accepted inputs. This is **commutativity**. It rarely holds across real data processing stages.

### 4.1. Filtering Before vs. After Calculation

Suppose an order has original price 105, a 10% discount, and a rule to "keep orders with **post-discount** amount >= 100."

```text
Right:  105 -> 10% discount = 94.50 -> filter >= 100 -> excluded
Wrong:  105 -> filter >= 100 (kept) -> 10% discount = 94.50 -> kept
```

Because the predicate depends on the post-discount amount, it must run **after** the discount. Conversely, filtering `cancelled == false` can move earlier if cancellation status is independent of downstream calculations and audit rules permit it.

### 4.2. Rounding Before vs. After Calculation

With `BigDecimal("10.005")` and a 10% discount, using `HALF_UP` and rounding the final result to two decimal places:

```text
Round first:    10.005 -> 10.01 -> * 0.90 = 9.009 -> 9.01
Discount first: 10.005 -> * 0.90 = 9.0045 -> round = 9.00
```

Results differ because rounding **does not commute** with multiplication. Specify whether rounding happens per line, per invoice, or only on totals, and pick appropriate currency units. Never substitute `double` for `BigDecimal` when decimal precision is required.

### 4.3. Normalizing Before Comparing or Joining

```text
" hcm " == "HCM"                    -> false
canonicalize(" hcm ") == "HCM"      -> true
```

Region-code joins must use normalized keys on **both sides** under the same rule version. Joining before cleaning drops matches; over-aggressive normalization that merges two distinct IDs causes false joins. Therefore, normalization must preserve identity—never strip leading zeros from identifiers or replace missing values with synthetic keys.

### 4.4. Deduplicating Before vs. After Normalization

Event IDs `" ev-01 "` and `"ev-01"` may refer to the same event under the source contract. Deduplicating on raw strings keeps both. Normalizing the ID per contract first reduces them to one logical ID.

However, **never arbitrarily keep the first record** when duplicate IDs carry conflicting payloads. Policy must dictate reject/quarantine, latest version wins, or resolution via sequence numbers and authoritative sources. Deduplication is **stateful and sensitive to ordering and tie-breaking rules**.

### 4.5. Sorting and Limiting Element Count

```java
List<Integer> scores = List.of(70, 95, 80);

List<Integer> topTwo = scores.stream()
    .sorted(Comparator.reverseOrder())
    .limit(2)
    .toList(); // [95, 80]

List<Integer> firstTwoSorted = scores.stream()
    .limit(2)
    .sorted(Comparator.reverseOrder())
    .toList(); // [95, 70]
```

`sorted().limit(2)` means **pick the 2 highest scores**; `limit(2).sorted()` merely **sorts the first 2 encountered scores**. Both are valid syntax with entirely different business meanings.

### 4.6. Aggregating Before vs. After Filtering Records

For net revenue, define what enters the sum: non-cancelled transactions, converted currencies, applied discounts, or refunds. Summing first and filtering afterward cannot recover the right total from an aggregated row unless the accumulator preserved enough state to subtract exact excluded contributions.

**Principle:** lossy operations (`filter`, `distinct`, `groupBy`, `aggregate`, `round`, `limit`) must be placed after any step that relies on the information they discard; if reordered for performance, prove output equivalence.

## 5. Representing Dependencies as a Graph

As stages grow, a linear list can obscure independent branches and error paths:

```mermaid
flowchart TD
    A["Raw sale + source metadata"] --> B["Validate / Parse"]
    B -->|Valid| C["Normalize ID & region"]
    B -->|Invalid| E["Quarantine + reason"]
    C --> D["Deduplicate by canonical ID"]
    D --> F["Enrich as of event time"]
    F --> G["Compute amount / discount / rounding"]
    G --> H["Filter by net amount condition"]
    H --> I["Assign event-time window"]
    I --> J["Group & aggregate"]
    J --> K["Publish snapshot results"]
    A --> L["Total received metric"]
    E --> M["Error / monitoring metrics"]
    K --> N["Output metrics"]
```

Edges represent logical **happens-before** dependencies, not a requirement that every branch run sequentially. For example, counting raw received records can run alongside parsing if raw counts do not depend on parse outcomes.

The graph highlights:

- **Semantic enrichment points:** parsing yields typed numbers/timestamps; normalization yields canonical keys; enrichment adds reference data; transform produces post-discount amounts.
- **Information-loss points:** filtering drops records; distinct drops duplicates; aggregation collapses individual transactions; rounding drops fractional precision.
- **Stateful points:** deduplication remembers IDs; joins need reference tables; windows hold window state and late-data policies.
- **Error-emission points:** each stage defines whether to fail the batch, isolate records, perform bounded retries, or route to an error stream.

## 6. Java 17: Example Pipeline with Explicit Order and Types

Suppose a system receives transactions with `eventId`, `region`, `amount`, `eventTime`, and `cancelled`. Requirements: drop cancelled transactions; accept only non-negative amounts formatted with up to two decimals; normalize region codes; apply a 10% discount to all accepted transactions; round post-discount amounts to two decimals; sum by **region and 5-minute event-time window**.

The code below can be placed directly into `OrderedTransformDemo.java` and run on Java 17. To focus on stage ordering, the example **assumes upstream already deduplicated events**. In production, add a deduplication stage and dedicated error/recovery policies before aggregating.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class OrderedTransformDemo {
    record RawSale(
        String eventId,
        String regionRaw,
        String amountRaw,
        String eventTimeRaw,
        boolean cancelled
    ) {}

    record ParsedSale(
        String eventId,
        String regionRaw,
        BigDecimal amount,
        Instant eventTime
    ) {}

    record Sale(
        String eventId,
        String region,
        BigDecimal amount,
        Instant eventTime
    ) {}

    record WindowKey(String region, Instant windowStart) {}

    // Stage 1: parse strings to typed values; errors must route to
    // ingestion/quarantine boundaries in production systems.
    static ParsedSale parse(RawSale raw) {
        Objects.requireNonNull(raw, "raw");

        String id = Objects.requireNonNull(
            raw.eventId(), "eventId").strip();
        String region = Objects.requireNonNull(
            raw.regionRaw(), "regionRaw").strip();
        String amount = Objects.requireNonNull(
            raw.amountRaw(), "amountRaw").strip();
        String time = Objects.requireNonNull(
            raw.eventTimeRaw(), "eventTimeRaw").strip();

        if (id.isBlank() || region.isBlank()) {
            throw new IllegalArgumentException("Blank eventId/region");
        }
        if (!amount.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount: " + amount);
        }

        return new ParsedSale(
            id,
            region,
            new BigDecimal(amount),
            Instant.parse(time)
        );
    }

    // Stage 2: turn raw region text into canonical key.
    static Sale canonicalizeRegion(ParsedSale input) {
        String key = input.regionRaw().toUpperCase(Locale.ROOT);

        String canonical = switch (key) {
            case "HCM", "TP.HCM" -> "HCM";
            case "HN", "HA NOI" -> "HN";
            default -> throw new IllegalArgumentException(
                "Unknown region: " + input.regionRaw());
        };

        return new Sale(
            input.eventId(), canonical,
            input.amount(), input.eventTime()
        );
    }

    // Stage 3: use parsed amount; round after discount.
    static Sale applyTenPercentDiscount(Sale sale) {
        BigDecimal net = sale.amount()
            .multiply(new BigDecimal("0.90"))
            .setScale(2, RoundingMode.HALF_UP);

        return new Sale(
            sale.eventId(), sale.region(), net, sale.eventTime()
        );
    }

    // Stage 4: assign window by event time, not processing time.
    static WindowKey fiveMinuteWindow(Sale sale) {
        long startSecond =
            Math.floorDiv(sale.eventTime().getEpochSecond(), 300L) * 300L;

        return new WindowKey(
            sale.region(),
            Instant.ofEpochSecond(startSecond)
        );
    }

    static Map<WindowKey, BigDecimal> run(List<RawSale> input) {
        Objects.requireNonNull(input, "input");

        Map<WindowKey, BigDecimal> working = input.stream()
            .filter(raw -> !raw.cancelled())
            .map(OrderedTransformDemo::parse)
            .map(OrderedTransformDemo::canonicalizeRegion)
            .map(OrderedTransformDemo::applyTenPercentDiscount)
            .collect(Collectors.groupingBy(
                OrderedTransformDemo::fiveMinuteWindow,
                Collectors.reducing(
                    BigDecimal.ZERO, Sale::amount, BigDecimal::add
                )
            ));

        return Map.copyOf(working);
    }

    public static void main(String[] args) {
        List<RawSale> source = List.of(
            new RawSale(
                "e-1", " hcm ", "100.00",
                "2026-11-29T01:01:00Z", false
            ),
            new RawSale(
                "e-2", "HN", "50.00",
                "2026-11-29T01:03:00Z", false
            ),
            new RawSale(
                "e-3", "HCM", "200.00",
                "2026-11-29T01:06:00Z", true
            ),
            new RawSale(
                "e-4", "TP.HCM", "20.00",
                "2026-11-29T01:04:00Z", false
            )
        );

        Map<WindowKey, BigDecimal> result = run(source);

        WindowKey hcm = new WindowKey(
            "HCM", Instant.parse("2026-11-29T01:00:00Z"));
        WindowKey hn = new WindowKey(
            "HN", Instant.parse("2026-11-29T01:00:00Z"));

        // HCM = 100 * 0.90 + 20 * 0.90 = 108.00.
        // HN  = 50 * 0.90 = 45.00.
        if (result.size() != 2
                || result.get(hcm).compareTo(new BigDecimal("108.00")) != 0
                || result.get(hn).compareTo(new BigDecimal("45.00")) != 0) {
            throw new AssertionError("Wrong grouped totals: " + result);
        }

        System.out.println("HCM: " + result.get(hcm));
        System.out.println("HN: " + result.get(hn));
    }
}
```

Expected output:

```text
HCM: 108.00
HN: 45.00
```

### Why Does This Order Matter?

1. `filter(raw -> !raw.cancelled())` runs before parsing because **the example requirement** drops cancelled transactions completely. In production, if all received transactions must be audited, validate and record raw entries before this filter.
2. `parse` validates and converts amounts and event times to `BigDecimal` and `Instant` before any calculation; later stages never guess locale, units, or time zones.
3. `canonicalizeRegion` unifies aliases `" hcm "` / `"TP.HCM"` to `HCM` before grouping; HCM totals are not split across formatting variants.
4. `applyTenPercentDiscount` returns a new `Sale` without mutating parsed data or inputs, rounding per this example's policy **before summing**.
5. `fiveMinuteWindow` computes window start using epoch seconds and `Math.floorDiv`, avoiding truncation skew before 1970; the timestamp is source **event time**, not `Instant.now()`.
6. `groupingBy` and `reducing` sum accurately by `(region, windowStart)`; the accumulator stays internal to `collect`, and `Map.copyOf` prevents leaking a mutable map.
7. Assertions look up specific keys because `Map.copyOf` iteration order is **not guaranteed**. Numeric equality uses `BigDecimal.compareTo` so assertions check numeric value independent of scale.

This example uses a uniform discount and non-negative amounts. Adding tax, tiered discounts, refunds, FX conversion, or rounding-remainder allocation requires adding stages and arithmetic rules matching business requirements; never infer formulas purely from code order.

### Using Intermediate Types to Prevent Swapped Stages

`ParsedSale` still carries raw region text; `canonicalizeRegion` returns `Sale` with the canonical code. Consequently, the compiler rejects passing `RawSale` directly to `applyTenPercentDiscount`. Types prevent part of stage-ordering bugs; for steps both taking and returning `Sale`, contract reviews and tests remain essential.

## 7. Composing Functions with `Function`, `compose`, and `andThen`

For **pure functions**, Java can express pipelines via function composition:

```java
import java.util.function.Function;
import java.util.function.UnaryOperator;

// Using records and static helpers from OrderedTransformDemo.
Function<ParsedSale, Sale> normalize =
    OrderedTransformDemo::canonicalizeRegion;
UnaryOperator<Sale> discount =
    OrderedTransformDemo::applyTenPercentDiscount;

Function<ParsedSale, Sale> normalizeThenDiscount =
    normalize.andThen(discount);

// Equivalent:
Function<ParsedSale, Sale> sameOrder =
    discount.compose(normalize);
```

- `f.andThen(g)` means **run `f` first, then `g`**: `g(f(x))`.
- `f.compose(g)` means **run `g` first, then `f`**: `f(g(x))`.
- Type-safe composition **does not guarantee** business validity; choose names reflecting order and keep functions free of side effects.

Named business stages can compose into a pipeline readable left-to-right:

```java
Function<ParsedSale, Sale> transform =
    ((Function<ParsedSale, Sale>)
        OrderedTransformDemo::canonicalizeRegion)
    .andThen(OrderedTransformDemo::applyTenPercentDiscount);
```

Composition helps share processing blocks across batch and streaming or configure controlled transformation chains. Avoid long anonymous `andThen` chains that obscure stage names, versions, and error handling: readability remains paramount.

## 8. Stream API: Logical Pipeline vs. Execution Behavior

### 8.1. Lazy Evaluation and Terminal Operations

`map`, `filter`, `flatMap`, and `sorted` are *intermediate operations*. They usually do not process elements when declared. `toList`, `collect`, `count`, `reduce`, and `forEach` are *terminal operations* that trigger evaluation.

```java
Stream<String> pipeline = List.of(" a ", " b ").stream()
    .map(String::strip);       // Does not necessarily process elements yet.

List<String> result = pipeline.toList(); // Terminal operation.
```

Once consumed by a terminal operation, a stream cannot be reused; create a fresh stream from the data source to run again. Also avoid placing side effects in `map` or `peek` to observe execution order: the JVM may optimize away intermediate steps in some cases (e.g., `count` on a known-size source).

### 8.2. `map`, `filter`, and `flatMap`

- `map(f)` produces one output per element passing through (one-to-one).
- `filter(p)` keeps or drops an element (one-to-zero/one).
- `flatMap(f)` produces 0, 1, or many elements from one element (one-to-many).

Example of an order containing multiple line items:

```java
record Order(String id, List<String> skus) {}

List<String> allSkus = List.of(
    new Order("o1", List.of("A", "B")),
    new Order("o2", List.of("C"))
).stream()
    .flatMap(order -> order.skus().stream())
    .toList(); // [A, B, C]
```

To carry `orderId` on each SKU for lineage, build a record holding both fields **before flattening**, rather than emitting bare SKUs without origin information.

### 8.3. `distinct`, `sorted`, `limit`, and `skip` Are Order-Sensitive

`distinct` uses `equals` to detect duplicates; records give convenient value equality, whereas business deduplication by `eventId` needs dedicated logic and conflict resolution.

`sorted` needs deterministic comparators. On ties, add a secondary stable tie-breaker (such as `eventId`) so top-N queries remain reproducible.

`limit` and `skip` depend on encounter order; on unordered streams, "the first N records" has no stable meaning. Never use `limit` to select "the latest" without `sorted` or an explicit source ordering contract.

### 8.4. Parallel Streams and Side Effects

`parallelStream()` executes concurrently across threads; **callback invocation order is never guaranteed**, even when a terminal operation preserves encounter order in the final collection. Never mutate shared accumulators like this:

```java
// Wrong in parallel execution: shared mutation.
List<BigDecimal> amounts = List.of(
    new BigDecimal("10.00"), new BigDecimal("20.00"));

BigDecimal[] sum = { BigDecimal.ZERO };
amounts.parallelStream()
    .forEach(value -> sum[0] = sum[0].add(value));
```

Use a reduction free of shared mutable state instead:

```java
BigDecimal total = amounts.parallelStream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);
```

For parallel `reduce` or `collect`, combining functions must satisfy API contracts, specifically **associativity** and the **identity** element. Exact `BigDecimal` addition satisfies value associativity, whereas `double` addition can introduce rounding differences depending on chunking. Order-sensitive combinations (like ordered string concatenation or picking "the latest record") need tailored policies and collectors.

`forEachOrdered` runs the action in encounter order on ordered streams, yet it does not make arbitrary side effects thread-safe or transactional across external systems. At scale or in distributed pipelines, prefer side-effect-free transformations and idempotent sinks.

## 9. Ordering Among Filter, Join, Group, and Aggregate

### When Can a Filter Be Pushed Earlier?

Pushing filters earlier reduces element counts entering costly stages like joins or text parsing. Do so only when the predicate:

1. Reads only **already-present** fields whose meaning is unaffected by bypassed stages.
2. Does not discard records needed for earlier error tracking, metrics, or audits.
3. Does not alter the semantics of joins, grouping, or sampling/limits per business rules.
4. Does not change meaningful error behavior or exception handling in the pipeline.

For example, filtering `isActive` before region normalization preserves the same kept records if active status is already authoritative. Filtering `netAmount >= 100` before `calculateNetAmount`, however, is semantically wrong.

### Joins Need Normalized Keys and Effective Time

Joining orders with customer profiles generally requires:

```text
parse key -> canonicalize key -> validate -> join by key + valid time
   -> derive customer attributes -> filter by derived attributes
```

Joining historical transactions against current customer state without effective time can produce wrong answers even when keys match cleanly. In streaming, joins also involve state, TTL, watermarks, and late-arriving counterparts; unmatched-record handling must be specified as policy.

### Group/Aggregate Must Not Erase Lineage Prematurely

Before grouping, ensure all key fields are canonicalized. Before aggregating, verify all factors affecting amounts (units, exchange rates, discounts, taxes, refunds, rounding) have been applied in the right order.

When record counts and error counts are both required, emit metrics at appropriate boundaries or track counts in the accumulator. Once collapsed into a single sum, you can no longer tell how many transactions were dropped, corrected, or defaulted.

### Deciding Order for Independent Operations

If two formatting steps touch independent fields and are pure functions, their order can swap:

```text
trim(region) and normalize(customerName)
```

By contrast, parsing an amount and converting currency can be **mutually dependent**: `100` means very different things in JPY versus USD. Reordering is safe only with identical reference data, identical error semantics, and mathematically equivalent results across all valid values.

## 10. Ordering in Batch, Streaming, and Distributed Processing

### 10.1. Batch: Pin Inputs and Rule Versions

Batch runs over bounded record sets. Record `batchId`, schema version, canonicalization version, reference/FX tables, and rounding rules. Stage ordering should be explicit in code and pipeline metadata. When versions change, compare old vs. new outputs and explain every discrepancy.

Fixed inputs **alone do not guarantee** reproducibility: if an aggregation picks an arbitrary first item from a `HashMap` or an unordered source, outputs can vary. When rules require "the latest record," specify timestamp plus an explicit tie-breaker.

### 10.2. Streaming: Two Clocks and Arrival Order

In streaming, events involve two timestamps:

- **Event time:** when the event actually occurred at the source, after parsing and time zone resolution.
- **Processing time:** when the system ingests/processes it, influenced by network delays, backlogs, backpressure, and retries.

Assigning windows before parsing event time—or replacing event time with processing time—places late events into the wrong window. Typically needed:

```text
decode -> validate -> parse eventTime -> normalize key
-> deduplicate by eventId -> enrich as of eventTime
-> derive -> assign window -> aggregate -> publish/update
```

Exact ordering among dedup, enrich, and windowing depends on unique keys, versioning needs, and state design. Retries carrying the same `eventId` must never be counted twice simply because they arrive at different processing times.

Watermarks and allowed lateness decide when window outputs are considered ready to emit. If late events still arrive afterward, define **drop/quarantine**, **update/upsert**, or **retraction + new result** policies. Never silently overwrite emitted objects in a way that tricks consumers into thinking values never changed.

### 10.3. Distributed Execution: Global Order Rarely Exists

Pipelines partitioned by `customerId` or `region` maintain local per-key order at best, not global system order. Operators process different partitions concurrently. Never rely on log order or `HashMap` iteration order for business semantics.

Distinguish:

- **Per-key ordering:** each key can use sequence numbers/event time and late-arrival resolution for deterministic rules.
- **Associative combiners:** aggregating across partitions requires combiners yielding accurate results regardless of grouping splits.
- **Reference data versions:** the same event processed on two nodes must use compatible policies, especially during replays.
- **Delivery guarantees:** at-least-once can redeliver; exactly-once requires coordinating operator/state/sink boundaries rather than a single Stream call.
- **Backpressure:** slow processing increases lag, making "latest" lookups by processing time drift even further from event-time truth.

At scale, stages may be fused or pushed down to cut data movement, but only after proving semantic equivalence and checking race/state conditions.

## 11. Error Handling Order Is Also a Contract

A concise pipeline like `stream.map(parse).map(normalize).collect(...)` aborts the terminal operation on the first exception. That suits **fail-fast** batches, yet fails when valid records must continue while invalid ones are retained.

Options to specify:

| Policy | Mechanism | Impact on Order |
| --- | --- | --- |
| Fail-fast | Halts job on error and reports cause | Must define which stages are fatal |
| Per-record quarantine | Invalid records route to separate stream with raw data and `stageId` | Must not filter records silently before auditable error capture |
| Retry | Re-runs transient-error step up to defined limit | Retries must not duplicate side effects or aggregates |
| Fallback | Substitutes a contracted fallback value | If fallback is a guess, flag it; may alter downstream filters/groups |
| Backfill | Reprocesses after data or rules are fixed | Must track version and stage progress |

Each stage can return `Result<T, Error>` or a success/error record to route outcomes explicitly. On parse failures, preserve `rawEventId`, `stageId`, `ruleVersion`, reason, and source input rather than turning errors into `null` and letting `filter` drop them.

Stages with side effects (DB writes, queue sends, HTTP calls) must address rollback/compensation, idempotency keys, and commit timing. Sequence those actions under a transactional contract rather than scattering them inside `peek`.

## 12. Verifying Ordering with Examples and Invariants

A good test proves stage order actually matters, rather than merely asserting the pipeline returns a non-empty list.

| Scenario | Test Data | What to Verify |
| --- | --- | --- |
| Filter after discount | Base price 105, 10% off, filter `net >= 100` | Excluded because net is 94.50 |
| Rounding | Price 10.005, 10% off, round `HALF_UP` after discount | 9.00, distinct from 9.01 if rounded first |
| Normalize before group | `" hcm "` and `"TP.HCM"` | Same HCM group |
| Normalize before dedup | IDs `" e-1 "` and `"e-1"` | Same logical key; payload conflict handled per policy |
| `sorted` before `limit` | `[70, 95, 80]` | Top 2 = `[95, 80]` |
| Cancel before aggregate | Cancelled transaction of 200 | Excluded from totals per cancellation rule |
| Event-time windows | Events `01:04:59Z` and `01:05:00Z` | Two distinct 5-minute windows |
| Replay | Same input + same reference table + version | Identical key and value results |
| Parallel execution | Sum of many transactions in one region | No error from shared mutation |
| Invalid data | Malformed amount string | Fail-fast or quarantine per contract, never silently 0 |

### Testing Window Boundaries and Sample Output

Using `OrderedTransformDemo`:

```java
OrderedTransformDemo.Sale atBoundary =
    new OrderedTransformDemo.Sale(
        "e-9", "HCM", new BigDecimal("1.00"),
        Instant.parse("2026-11-29T01:05:00Z")
    );

OrderedTransformDemo.WindowKey key =
    OrderedTransformDemo.fiveMinuteWindow(atBoundary);

if (!key.windowStart().equals(
        Instant.parse("2026-11-29T01:05:00Z"))) {
    throw new AssertionError("Event assigned to wrong window");
}
```

Add `01:04:59.999Z` belonging to the `01:00Z` window. When outputs are `Map`s, compare by key and value rather than arbitrary iteration order.

### Useful Invariants

1. **Canonicalization invariant:** `canonicalize(canonicalize(x)) = canonicalize(x)` for all valid inputs when input/output share the domain and rules are idempotent.
2. **Post-filter count invariant:** kept + dropped + error counts must equal inputs entering that boundary; remember `flatMap` can expand row counts.
3. **Total invariant:** without filters/discounts/duplicates, sum of group totals equals sum of all valid amounts under compatible rounding rules.
4. **Deduplication invariant:** replaying an identical ID and payload never increases totals; duplicate IDs with differing payloads trigger a traceable decision.
5. **Lineage invariant:** every aggregated output links back to rule version, window, and contributing input key set per retention policy.

These invariants catch ordering bugs even as input volumes change or pipelines are parallelized.

## 13. Optimizing Performance Without Changing Semantics

Common optimizations to evaluate:

| Optimization | When Safe | When Caution Is Needed |
| --- | --- | --- |
| Push filter earlier | Predicate independent of skipped stages; no lost audit records | Predicate depends on derived values, side effects, or error ordering |
| Fuse multiple `map` calls | Pure functions with clear sequence and equivalent error handling | Fusing hides per-stage metrics or alters exception behavior |
| Use `parallelStream` | No shared mutation; associative combiners | Stateful joins, event order, picking "first/last record" |
| Push projection before join | Drops only columns unused by keys, rules, audits, and errors | Dropped column needed for conditions or lineage |
| Local pre-aggregation then merge | Associative aggregates carrying full sufficient state | Averages cannot merge from group averages alone; need `(sum, count)` |
| Cache reference data | Versioned cache with clear effective times | "Latest value" makes replays time-dependent |
| Larger batches/partitions | Reduces overhead where latency allows | Increases latency, RAM usage, or error blast radius |

For example, group averages cannot be combined by averaging two group averages when group sizes differ. The proper accumulator is `(sum, count)`, computing `sum / count` at the end. That is a direct consequence of **ordering and grouping splits** in distributed aggregation.

Measure throughput, p95/p99 latency, allocation/GC, state size, and error rates before and after optimization. Accept an optimization only when semantic tests produce identical valid outputs; higher speed never compensates for wrong reports.

## 14. Checklist Template for New Pipeline Design

Before adding or moving a stage, verify:

1. Have inputs been parsed, normalized, and validated for required semantics?
2. Does this step alter record counts, keys, amounts, timestamps, units, or ordering?
3. Do filter predicates inspect **pre-transformation** or **post-transformation** values?
4. Does the stage require state, reference tables, versioning, or event time?
5. Does the stage throw errors, guess defaults, call external systems, or lose information?
6. Will outputs remain identical under parallel runs, partitioning, or replays?
7. Do boundary tests demonstrate breakage if two sensitive stages are swapped?
8. Do outputs and metrics carry enough lineage to explain why any record was kept, dropped, or adjusted?

If any ordering question remains unanswered, document the contract before optimizing or refactoring the pipeline.

## 15. Practice Exercises

A system ingests order data from two differently structured sources:

- Source A sends `region = " TP.HCM "`, `amount = "105.00"`, ISO-8601 timestamp with offset, and `cancelled = false`.
- Source B sends `region = "HCM"`, amounts in a different currency unit, `eventTime` that may arrive late, and duplicate `eventId` deliveries.
- Business policy requires applying a 10% promotional discount, rounding to two decimals, keeping orders with **net amount >= 100**, and aggregating by region and 5-minute event-time window.

Tasks:

1. Draw a stage diagram from ingest to sink, annotating inputs/outputs and preconditions per stage.
2. Identify at least three pairs of stages that **cannot be reordered** without changing results. Explain using a concrete record.
3. Design `RawOrder`, `ParsedOrder`, and `CalculatedOrder` types so Java prevents certain out-of-order calls.
4. Propose policies for ambiguous locale/currency amounts, zone-less event times, duplicate IDs, and late reference data.
5. Compute the outcome for `amount = 105.00` under the 10% discount then `net >= 100` filter; explain why filtering beforehand is wrong.
6. Propose how to merge results across partitions while accurately counting both rejected and retained records.
7. Write at least five tests covering top-N, window boundaries, replays, duplicate events, and non-commutative arithmetic.

**Completion criteria:** a reviewer reading your diagram and stage contracts can tell exactly which operations must precede others, which are independent, where errors route, and why results stay accurate from batch to streaming/distributed execution.

## Key Takeaway

**Transformation order is part of the business requirements**, not merely how API calls are chained. In DATA_PROCESSING, model stages with explicit inputs, outputs, and conditions; parse before arithmetic; normalize keys before joins/groups; place filters where their inspected values exist; and define when rounding, deduplication, windowing, and aggregation occur. Java Collections and the Stream API express pipelines cleanly, yet laziness, encounter order, parallel execution, and state require explicit contracts and tests. A well-engineered pipeline must **make its order readable, prove its results, and reproduce them on rerun**.
