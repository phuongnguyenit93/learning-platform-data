# Mapping One Record to One Record

In a data pipeline, many transformations are performed **per individual record**: renaming fields, converting types, normalizing units, deriving new fields, or converting a source DTO to a canonical data model. When a valid input record produces **exactly one output record**, that transformation is called **one-to-one record mapping**. In Java, the typical operation is `Stream.map(...)`.

In the **Data Transformation** chapter of the **DATA_PROCESSING** module, learners need to distinguish one-to-one mapping from filtering, expanding, grouping, and aggregating; design clear input/output contracts; and use Java Collections and the Stream API for verifiable implementations. Whether data arrives in batches, continuous streams, or distributed processing partitions, the semantics of each mapping must remain consistent to avoid discrepancies and loss of data lineage.

## 1. Definition and Scope

Conceptually, a one-to-one mapping is a function:

\[
f: A \rightarrow B,\qquad \forall x \in A_{\mathrm{valid}},\ f(x)\in B
\]

Each valid input produces **one** output according to the contract. Two different inputs may yield equal output values; "one-to-one" here describes **record cardinality per invocation**, not an assertion that the function is injective in the mathematical sense.

```text
Raw A ------> map --------> Canonical A
Raw B ------> map --------> Canonical B
Raw C ------> map --------> Canonical C

N valid records         --> N result records
```

Common transformations include:

| Mapping Type | Input | Output | What Must Be Specified |
|---|---|---|---|
| Field renaming / projection | `full_name`, `user_id` | `displayName`, `userId` | Which fields are dropped, which must be retained for traceability |
| Type conversion | `"1250"` (string) | `1250L` | Number format and value domain |
| Unit conversion | `1.5 km` | `1500 m` | Factor, unit, precision |
| Text normalization | `"  KH001  "` | `"KH001"` | Whether whitespace is part of the ID |
| Timestamp normalization | `"2026-11-29T09:00:00+07:00"` | `Instant` corresponding to 02:00 UTC | Offset/time zone and point-in-time semantics |
| Derived field creation | `unitPrice`, `quantity` | `lineTotal` | Exact arithmetic, overflow, and rounding rules |
| Structure conversion | `RawOrder` | `CanonicalOrder` | Target schema, types, required fields |

**Not a one-to-one mapping:** `filter` can emit **0 or 1** record; `flatMap` can emit **0 to many**; `groupingBy` or aggregations typically combine **multiple inputs into one result**; joins can multiply row counts. A `map` function can still validate and reject invalid records internally, in which case the error behavior must be explicitly declared rather than assuming every call returns a successful output.

## 2. Write the Mapping Contract Before Writing Code

So two stages can coordinate without guessing data semantics, specify:

1. **Input type:** field names, types, required fields, fields that may be missing or `null`, schema version, and decoding rules.
2. **Output type:** canonical field names, units, precision, valid domain, schema version, fields used for reconciliation.
3. **Conversion rules:** exact calculations, handling of whitespace, letter case, dates/times, and rounding conventions.
4. **Identifiers and ordering:** whether IDs are preserved, whether source keys are included, and whether output order depends on input order.
5. **Cardinality:** one valid record produces exactly one result; whether an invalid record raises an error or is wrapped into a classified result.
6. **Determinism:** the same data and the same configuration/reference table version must produce the same result.
7. **Error policy:** reject invalid fields, report reasons, retry transient errors, handle records with missing fields; never silently substitute default values.
8. **Evolvability:** whether consumers can tolerate a new schema, and whether historical data can be reprocessed with the same rules.

Brief contract example for payments:

| Property | Illustrative Rule |
|---|---|
| Source | `RawOrder(sourceId, orderId, customerId, amountUsd, currency, status, occurredAt)` |
| Target | `CanonicalOrder` with `amountCents: long`, `eventTime: Instant`, and enum status |
| Currency | This example **accepts USD only** and interprets `amountUsd` in USD units |
| Number grammar | Decimal point, at most two digits after the decimal point, no thousands separators |
| Timestamp | `occurredAt` is an ISO-8601 UTC instant with the `Z` suffix |
| Identifiers | Keep `(sourceId, orderId)`; strip leading/trailing whitespace only because the contract permits it |
| Status | Accept only `PAID` or `FAILED`; never guess unknown values |
| Valid record | One `RawOrder` produces exactly one `CanonicalOrder` |
| Invalid record | Report error with a code; do not emit an untrustworthy `CanonicalOrder` |

Choosing "USD", two decimal places, and stripping outer whitespace are **conventions specific to this example**, not defaults applicable to every currency or identifier system. If a source uses EUR, VND, another scale, or a locale-dependent format, a corresponding contract must be established before type conversion.

## 3. Why Separate the Source Model from the Canonical Model?

A common pattern is passing raw `Map<String, Object>` across every stage and letting each step cast types on its own. As a result, the same `amount` field might be interpreted by step A in USD, step B in cents, and step C as a `double`. Java's type system can no longer help catch violations.

Separating source types from canonical types establishes clear boundaries:

```text
CSV / JSON / DB row
      |
      v
RawOrder              (source strings, source schema)
      |
      v
Validate + map        (conversion contract)
      |
      v
CanonicalOrder        (normalized internal types and semantics)
      |
      +--> filter     (business status)
      +--> group      (customer, date)
      +--> join       (keys and reference data)
      +--> aggregate  (total amount in the same currency)
```

If a downstream step receives `CanonicalOrder`, it may rely on the declared invariants (for example `amountCents > 0`, time is an `Instant`), but it must still know **where those invariants are enforced**. Changing types does not automatically guarantee valid data; a `long` can still be negative, and a `String` can still be empty.

**Design rule:** normalize at the read boundary, route invalid data to a separate handling stream, and pass an internal model with stable semantics to downstream transformations.

## 4. Java 17: Mapping with Pure Functions and `Stream.map`

The following example expresses a mapping with an explicit contract. `RawOrder` retains the source string representation; `CanonicalOrder` represents money as integer cents and time as an `Instant`. The `mapOne` function performs no I/O, does not read the system clock, uses no shared state, and does not mutate its input.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

enum OrderStatus { PAID, FAILED }

record RawOrder(
    String sourceId,
    String orderId,
    String customerId,
    String amountUsd,
    String currency,
    String status,
    String occurredAt
) {}

record CanonicalOrder(
    String sourceId,
    String orderId,
    String customerId,
    long amountCents,
    String currency,
    OrderStatus status,
    Instant eventTime
) {}

class OrderMapper {
    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing field: " + field);
        }
        return value.strip();
    }

    static CanonicalOrder mapOne(RawOrder raw) {
        if (raw == null) {
            throw new IllegalArgumentException("RawOrder is null");
        }

        String source = required(raw.sourceId(), "sourceId");
        String orderId = required(raw.orderId(), "orderId");
        String customerId = required(raw.customerId(), "customerId");
        String currency = required(raw.currency(), "currency");
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        // Accept only non-negative numbers with at most two decimal places.
        String amountText = required(raw.amountUsd(), "amountUsd");
        if (!amountText.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("Invalid amount format");
        }
        long cents = new BigDecimal(amountText)
            .movePointRight(2)
            .longValueExact();
        if (cents <= 0) {
            throw new IllegalArgumentException("Non-positive amount");
        }

        // valueOf accepts only exact PAID or FAILED per contract.
        OrderStatus status = OrderStatus.valueOf(
            required(raw.status(), "status")
        );

        String timeText = required(raw.occurredAt(), "occurredAt");
        if (!timeText.endsWith("Z")) {
            throw new IllegalArgumentException("UTC timestamp required");
        }
        Instant eventTime = Instant.parse(timeText);

        return new CanonicalOrder(
            source, orderId, customerId, cents,
            "USD", status, eventTime
        );
    }

    static List<CanonicalOrder> mapAll(List<RawOrder> input) {
        return input.stream()
            .map(OrderMapper::mapOne)
            .toList();
    }
}
```

Example:

```java
List<RawOrder> input = List.of(
    new RawOrder(
        "gateway-A", "ORD-001", " KH01 ",
        "12.50", "USD", "PAID",
        "2026-11-29T02:03:15Z"),
    new RawOrder(
        "gateway-A", "ORD-002", "KH02",
        "8", "USD", "FAILED",
        "2026-11-29T02:04:00Z")
);

List<CanonicalOrder> output = OrderMapper.mapAll(input);
// output.size() == 2
// output.get(0).amountCents() == 1250
// output.get(0).customerId().equals("KH01")
// output.get(0).eventTime()
//   .equals(Instant.parse("2026-11-29T02:03:15Z"))
// output.get(1).amountCents() == 800
```

### Key Points in the Example

- **`map` preserves cardinality:** given two valid inputs, `mapAll` produces two `CanonicalOrder` instances. The `FAILED` status is still mapped, because keeping only successful payments is the responsibility of a subsequent `filter`.
- **Avoid binary floating-point for money:** `BigDecimal` constructed from a string and `longValueExact()` verify that the value can be converted accurately to `long`. If the `long` range overflows, the mapping fails with a clear signal.
- **Do not strip separators by guesswork:** `"12,50"` is rejected because the contract accepts only a decimal point. Sources using another locale require a parsing layer with an explicitly declared locale.
- **Do not convert instants to local dates:** `Instant.parse` preserves the absolute point in time. Converting to a `LocalDate` in a business time zone is a separate transformation with its own contract.
- **Identity:** `sourceId` and `orderId` are preserved; no random ID is generated. Calling `strip()` on IDs is permitted **only because the example defines that rule**.
- **One-to-one does not mean always succeeding:** if a row is invalid, the terminal operation throws an exception and does not produce a complete result list. The next section describes how errors are classified in production pipelines.

Java `record`s help represent structured data with `final` fields and explicit accessors. However, a `record` is only **shallowly** immutable: if it holds a `List` or mutable object, defensive copying or immutable types are needed. In this example, all output components use immutable types or primitives.

## 5. Error Contracts: From "One Output per Record" to "One Classified Result per Record"

A stream `map(OrderMapper::mapOne)` that encounters an invalid record throws an exception, halting list computation and forcing the caller to decide whether to roll back or retry. This suits cases where the entire batch must be atomic or invalid data is unacceptable. If the requirement is to **continue processing the remaining records**, each input can be mapped to **a classified result object**:

```text
RawOrder A --> mapWithResult --> Mapped(CanonicalOrder A)
RawOrder B --> mapWithResult --> Invalid("INVALID_AMOUNT_FORMAT")
RawOrder C --> mapWithResult --> Mapped(CanonicalOrder C)

3 inputs --> 3 MappingResult
             -> 2 canonical records + 1 error record
```

A Java 17 model continuing from the types in the previous section:

```java
import java.time.format.DateTimeParseException;
import java.util.List;

sealed interface MappingResult permits Mapped, Invalid {}

record Mapped(CanonicalOrder value) implements MappingResult {}
record Invalid(String sourceId, String orderId, String reason)
    implements MappingResult {}

class OrderMappingResults {
    static MappingResult mapWithResult(RawOrder raw) {
        try {
            return new Mapped(OrderMapper.mapOne(raw));
        } catch (IllegalArgumentException
                 | ArithmeticException
                 | DateTimeParseException ex) {
            String source = raw == null ? null : raw.sourceId();
            String id = raw == null ? null : raw.orderId();
            return new Invalid(source, id, ex.getClass().getSimpleName());
        }
    }

    static List<MappingResult> classifyAll(List<RawOrder> input) {
        return input.stream()
            .map(OrderMappingResults::mapWithResult)
            .toList();
    }
}
```

This function preserves the `1 RawOrder -> 1 MappingResult` cardinality for expected caught errors. **The cardinality of the success channel** will be less than or equal to the input count, because the remainder is routed to the error channel. When splitting branches:

```java
List<MappingResult> results =
    OrderMappingResults.classifyAll(input);

List<CanonicalOrder> accepted = results.stream()
    .filter(Mapped.class::isInstance)
    .map(Mapped.class::cast)
    .map(Mapped::value)
    .toList();

List<Invalid> rejected = results.stream()
    .filter(Invalid.class::isInstance)
    .map(Invalid.class::cast)
    .toList();
```

In a finite processing pass **without replays and without self-duplication**, the classification invariant is:

\[
\operatorname{count}(\text{input}) =
\operatorname{count}(\text{accepted}) +
\operatorname{count}(\text{rejected})
\]

In production implementations, `reason` should be a stable error code (such as `INVALID_AMOUNT_FORMAT`, `INVALID_TIMESTAMP`, `UNSUPPORTED_CURRENCY`) rather than relying solely on the exception class name. You can also attach the field name, protected raw value, `sourceId`, `orderId`, schema version, and trace ID for investigation. The example above uses the exception name as a placeholder code for brevity, so it is **not yet** a complete error contract. Infrastructure errors or unexpected programming bugs must fail the stage or trigger appropriate retries; never catch every `Exception` and treat all of them as bad data.

If writing the error branch fails after upstream progress has already been acknowledged, record lineage can be lost. Therefore, in streaming, the guarantee that "every record is classified" also requires dual-branch writing, proper checkpoint/acknowledgment coordination, and replay capability.

## 6. Distinguishing `map` from Neighboring Transformations

| Stream API Operation | Outputs per Input | Example | When to Use |
|---|---|---|---|
| `map` | One, if the function succeeds | `RawOrder -> CanonicalOrder` | Convert model, types, or units per record |
| `filter` | Zero or one | Keep only `status == PAID` | Exclude by predicate without creating new records |
| `flatMap` | Zero to many | One order to many line items | Split records, emit child elements |
| `mapMulti` | Zero to many | Emit multiple elements via a consumer | Mapping that emits a variable number of elements |
| `distinct` | Can shrink the entire set | Remove equal elements | Deduplicate by `equals/hashCode`; requires exact business key |
| `collect(groupingBy)` | Many in, one aggregate value per group | Total amount per customer | Group / requires state across multiple records |
| `reduce` | Many in, one combined result | Sum of `amountCents` | Aggregate with an appropriate combiner |

Example chaining steps with distinct responsibilities:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> paidCentsByCustomer = input.stream()
    .map(OrderMapper::mapOne)                     // 1 -> 1
    .filter(o -> o.status() == OrderStatus.PAID)  // 1 -> 0 or 1
    .collect(Collectors.groupingBy(
        CanonicalOrder::customerId,
        Collectors.reducing(
            0L, CanonicalOrder::amountCents, Math::addExact
        )
    ));
```

**Preconditions for the aggregation example:** the input list must already follow the error policy; counted orders must not contain business duplicates; all must use USD; customer keys must already be normalized; and source data must fall within the reporting scope. `map` does not deduplicate records, does not close time windows, and does not determine whether an order is finalized.

Within a pipeline, it is possible to **merge consecutive mapping steps**:

```java
var canonical = rawOrders.stream()
    .map(OrderMapper::mapOne)
    .map(o -> new CanonicalOrder(
        o.sourceId(), o.orderId(), o.customerId(),
        o.amountCents(), o.currency(), o.status(), o.eventTime()
    ))
    .toList();
```

The second step intentionally creates an identical copy and **adds no new semantics**; such a step should be removed. When splitting a mapping function into multiple steps, each step should have a clear purpose (e.g., source parsing, identifier normalization, enrichment from a reference table). Functions may be composed to reduce operations and object allocation overhead, provided it does not obscure contract boundaries that need to be tested.

## 7. Preserving Purity, Reproducibility, and Ordering

Mappings are easiest to test and parallelize when they are **deterministic functions**: the same source values and the same fixed configuration version produce the same target values.

### Operations to Avoid Inside a `map` Function

```java
// Avoid: result depends on execution time.
var mapped = input.stream()
    .map(raw -> new Object[] { raw.orderId(), Instant.now() })
    .toList();

// Avoid: accumulating side effects in a shared list.
List<CanonicalOrder> shared = new java.util.ArrayList<>();
input.parallelStream()
    .map(OrderMapper::mapOne)
    .forEach(shared::add); // unsafe with ArrayList
```

When an ingestion timestamp is needed for monitoring, generate or pass `ingestedAt` **at a processing boundary with an explicit contract**, rather than replacing the event's `eventTime`. When a new identifier is needed, design a stable key derived from the record and source or document the ID generation strategy; calling `UUID.randomUUID()` inside `map` causes replays to produce different IDs, which easily breaks sink idempotency.

Regarding **ordering**, a sequential Stream over a `List` has an encounter order, and `map` preserves the stream's element order. `toList()` preserves encounter order **if the stream is ordered**. With a `HashSet`, the source has no defined order; with `unordered()` or distributed execution across multiple partitions, global ordering is not guaranteed. `parallelStream().map(...).toList()` can still return results in the encounter order of an ordered source, but side effects inside `map` can execute interleaved; prefer pure functions and avoid relying on execution timing.

**Laziness warning:** `map` is an intermediate operation. It runs only when a terminal operation such as `toList()`, `count()`, or `forEach()` is invoked, and certain optimizations may skip invoking the mapper when a terminal operation does not need the mapped value. Do not place database writes, required counter increments, or message sends inside `map` expecting them to run merely upon pipeline construction.

## 8. Correctness of Common Conversions

### Numeric Conversion and Missing Values

Numbers from CSV/API sources may contain locale-specific grouping separators. Do not pass money directly to `Double.parseDouble` or strip commas via `replace(",", "")` without knowing whether `1,234` means 1234 or 1.234. Units must be bound in the contract; if the same quantity appears in both `m` and `km`, convert to a single canonical unit before comparing or aggregating.

`null`, an empty string, `0`, and malformed data have different meanings. For example, an order missing `amountUsd` must **not** be defaulted to `0` and treated as a valid payment unless the contract allows it. An `Optional` or a classified result can express missing information, but `Optional` should not be treated as an automatic business rule.

### Time Conversion

`Instant` represents an absolute point in time; `LocalDate` represents a calendar date; `LocalDateTime` is insufficient to identify an absolute instant without a time zone. If a source sends `2026-11-29T09:03:15+07:00`, that instant equals `2026-11-29T02:03:15Z`. You can parse via `OffsetDateTime.parse(raw).toInstant()` when the source **guarantees an offset**. For timestamps containing only local date/time, you must know the `ZoneId` and the rules for handling ambiguous or nonexistent local times caused by daylight saving transitions.

### Key Normalization

Operations like `strip()`, `toUpperCase(Locale.ROOT)`, or Unicode NFC may be necessary, but apply them only if the identifier contract allows it. Personal names should not be turned into join keys automatically, because case and diacritics can distinguish two entities. When `map` produces keys for grouping or joining, all producers must apply the same normalization rules and rule version.

### Transformations Depending on Reference Data

If a mapping needs `productId -> category` from a reference table, the function no longer depends solely on the input record. To make results reproducible, you can pass an immutable snapshot of the reference table at a specific version or perform the join/enrichment in a stage with its own contract. For historical data, product prices or categories may need to be looked up as of `eventTime`; applying the current table to all historical events can alter past results.

## 9. Batch, Streaming, and Distributed Processing

### Batch over Bounded Datasets

Patterns like `input.stream().map(...).toList()` suit datasets that fit in memory. For large files, read in pages/chunks, apply the pure mapper, and write outputs in batches. **Batch size must never alter the mapped result** of the same record. When an error occurs in a mid-run batch, decide whether to publish all results or roll back, and ensure reruns do not create duplicate records in the sink.

### Continuous Streaming

A pure record mapping can emit immediately upon receiving an event, usually without holding cross-record state. However, sources may deliver duplicates or replay events after failures. A pure mapping ensures **replays yield the same value**, but it does not guarantee the system avoids duplicate writes; offset commits, checkpoint recovery, and sink idempotency are pipeline-level responsibilities.

One-to-one mapping **does not solve** event-time windows, watermarks, late events, windowed joins, or distributed state on its own. Those steps have their own contracts. If the sink is slow, the system must provide backpressure and bounded buffers; `java.util.stream.Stream` itself is not a streaming engine with those built-in mechanisms.

### Distributed Multi-Worker Execution

Every worker must use **the same schema, mapping rules, and reference version** so that a given record produces equivalent results on every partition. If `map` changes a partitioning key (such as normalizing `customerId`), choose the appropriate **output key** when redistributing data before a group or join. Never assume output order across multiple workers matches input order without an explicit ordering rule.

Low-cost per-record mapping functions can often be parallelized record by record. However, `parallelStream` is not automatically faster: task-splitting overhead, GC, element count, and source structure affect throughput. When each record requires an API/DB call, evaluate concurrency limits, timeouts, retries, and separate side effects from pure transformations for verifiability.

## 10. Testing Mapping Contracts and Invariants

| Test | Input | Expected Result |
|---|---|---|
| Canonical record | `"12.50" USD`, `PAID`, UTC instant | One `CanonicalOrder` with `1250` cents |
| Integer string | `"8" USD` | `800` cents, without losing unit scale |
| Missing field | `customerId=null` or empty string | Report error, do not synthesize dummy ID |
| Invalid grammar | `"12,50"`, `"12.345"`, `"abc"` | Reject without silent rounding or locale guessing |
| Numeric domain | `"0"`, number exceeding `long` after conversion | Reject or signal overflow |
| Foreign currency | `currency="EUR"` | Reject under a USD-only contract |
| Unknown enum | `status="UNKNOWN"` | Report error; do not convert to `FAILED` |
| Invalid timestamp | Date missing `Z` or malformed timestamp | Reject according to time contract |
| Identity preservation | Two sources with the same `orderId` | Do not lose `sourceId` |
| Determinism | Call mapper twice with the same input | Both outputs are equal |
| Cardinality invariant | N valid records | N outputs; with error classification, `accepted + rejected = N` |
| Batch-size invariance | Run the same data in batches of 1, 100, 500 | Mapped result per ID remains unchanged |
| Replay | Resend the same record | Mapped value unchanged; sink applies idempotent policy |
| Distributed execution | Same record processed on two workers with same version | Equivalent mapped values per contract |

Example of direct assertions in Java (using the types defined in Section 4):

```java
RawOrder row = new RawOrder(
    "gateway-A", "ORD-001", " KH01 ",
    "12.50", "USD", "PAID", "2026-11-29T02:03:15Z"
);

CanonicalOrder first = OrderMapper.mapOne(row);
CanonicalOrder second = OrderMapper.mapOne(row);

if (!first.equals(second)) {
    throw new AssertionError("Mapping must be deterministic");
}
if (first.amountCents() != 1250L) {
    throw new AssertionError("Amount conversion is incorrect");
}
if (!"gateway-A".equals(first.sourceId())
        || !"ORD-001".equals(first.orderId())) {
    throw new AssertionError("Source identity was lost");
}
```

In practice, supplement tests based on the table above with invalid cases and measure `input_count`, `mapped_count`, `rejected_count{reason}`, and `mapping_latency`. In streaming with replays, distinguish **processing attempts** from **unique events**; the balance equation `accepted + rejected = unique_input` does not hold if counters on each branch measure different scopes.

## 11. Checklist When Designing a `map` Step

Before wiring a mapper into a pipeline, ask yourself:

1. Does the function genuinely operate on **one record** and produce **one successful result**? Are there cases that need `filter`, `flatMap`, or grouping?
2. Do the input and output have clearly defined schemas, units, timestamps, keys, and required fields?
3. Does the output retain enough `sourceId`, `recordId`, and timestamp metadata for traceability and deduplication?
4. Could any type conversion lose precision, silently round, overflow, or guess a locale?
5. How are invalid records reported? If processing continues, is there a classified result and a stable error channel for every input?
6. Does it depend on the system clock, randomness, global variables, network calls, or unversioned reference tables?
7. Will rerunning the same data on another worker or with a different batch size produce the same values?
8. Do downstream consumers know that `map` **does not deduplicate**, does not close windows, and does not guarantee sink commits?

One-to-one mapping is a foundational building block of a data pipeline: it transforms **one source record** into **one record with clear structure and semantics**. A good mapper preserves identity, uses exact types and units, avoids uncontrolled side effects, classifies errors transparently, and provides invariants that downstream filtering, joining, grouping, and aggregation steps can rely on.
