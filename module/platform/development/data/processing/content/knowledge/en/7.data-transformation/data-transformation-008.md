# Applying Shared Transformation Functions Across Multiple Stages

A data processing pipeline often encounters the same business semantics along multiple paths: orders read from files in batch jobs, received from APIs in online processing, and replayed from queues during incident recovery. If each stage writes its own code to normalize codes, convert money, or interpret timestamps, the same record can yield different outcomes. That inconsistency propagates into filtering, grouping, joining, and aggregation; by reconciliation time, pinpointing where numbers diverged becomes difficult.

In the **Data Transformation** chapter of the **DATA_PROCESSING** module, this lesson guides you in building **shared transformation functions with explicit contracts**, composing them into record transformations, and applying them safely across stages. These concepts connect directly to Java Collections and the Stream API, batch, streaming, and distributed pipelines, as well as state, time windows, backpressure, errors, and output verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a single-field transformation function, a record transformation function, and a pipeline stage.
2. Design reusable functions with clear inputs/outputs, null rules, error behavior, types, and versioning.
3. Use `Function<T, R>`, method references, `map`, `andThen`, and `compose` to chain functions in Java.
4. Apply the exact same transformers across batch, live event streams, and replays without altering data semantics.
5. Draw clean boundaries between pure functions and I/O access, reference lookups, or stateful operations.
6. Verify outputs after each stage, catching numeric drift, dropped records, duplicates, and version changes.

## 2. Why Should Multiple Stages Share a Function?

Suppose an order carries these fields:

| Source Field | Sample Input | Desired Output |
|---|---|---|
| `orderId` | `" O-001 "` | `"O-001"` |
| `sourceSystem` | `" pos "` | `"POS"` |
| `categoryAlias` | `" dt "` | `"DT"`; after lookup becomes `"PHONE"` |
| `amount` | `"12.50"` | `1250` minor currency units |
| `occurredAt` | `"2026-11-29T01:00:00Z"` | Java `Instant` |

The same record may travel three paths:

- **Batch:** read daily order files, normalize, and aggregate revenue.
- **Streaming:** receive live events, normalize, enrich with catalog data, and update windowed metrics.
- **Replay/reconciliation:** reread data or logs after an incident to compare outputs.

If batch uses `trim()` while streaming strips whitespace differently, category codes may fail to join. If one path converts money with `double` and rounds while another uses `BigDecimal`, totals can diverge. If one path uses the host time zone while another uses UTC, time windows partition differently.

Centralizing transformation rules into **a reusable contract-backed function** ensures all paths interpret data identically. However, share code only when **semantics genuinely match**. For example, category codes might be case-insensitive whereas another system's auth tokens or identifiers are case-sensitive; never force both through the same uppercasing helper.

## 3. Three Levels of Transformation

| Level | Example | Input → Output | Reusability |
|---|---|---|---|
| Field transformation | `normalizeCategoryAlias` | `String → String` | Multiple sources and stages needing the same alias rule |
| Record transformation | `cleanOrder` | `RawOrder → CleanOrder` | Batch and streaming sharing a normalized schema |
| Context-enriched transformation | `classifyOrder` | `CleanOrder + MappingSnapshot → ClassifiedOrder` | Multiple jobs sharing a pinned mapping table version |

A pipeline is a **sequence of stages**, combining pure transformation functions with non-pure steps: reading sources, writing sinks, partitioning, checkpointing, or calling services. Never cram all of these into one mega-function merely to have a single call site.

### Pure Functions vs. Functions with Side Effects

A **pure function** depends solely on its arguments, mutates no shared data, and performs no I/O. Given identical inputs and immutable configuration, it yields identical outputs. String normalization or converting monetary strings to minor units fits this model cleanly.

By contrast, a function that transforms data while also querying a database, writing audit logs, incrementing mutable counters, or calling remote APIs has side effects. During replays, parallel runs, or retries, side effects can fire extra times and yield unpredictable results. Separate **fetching reference data** from **mapping records against that reference data**.

## 4. Contract of a Shared Transformation Function

Before sharing a function across stages, document:

| Component | Questions to Answer |
|---|---|
| Input and output types | Does it take a string, record, or object? What type does it return? |
| Business meaning | Is money in major units, cents, or decimals? Are codes case-sensitive? |
| Normalization rules | May it strip whitespace, uppercase, or normalize Unicode? |
| Nulls and empty data | Reject, return a tagged error, or substitute an approved default? |
| Invalid data | Throw an exception, return a `Result`, route to error stream, or skip with metrics? |
| Determinism | Does it depend on host time zone, wall clock, default locale, or mutable mapping tables? |
| Concurrency safety | Is any mutable state shared across threads or workers? |
| Versioning | When rules or mappings change, can historical outputs be reproduced? |
| Verification | Which test cases and invariants prove correctness? |

Example contract for currency parsing:

> Input is a non-negative decimal string using a dot separator with at most two fractional digits; output is a `long` representing minor units scaled by 100. Thousands separators, scientific notation, empty strings, negatives, and `long` overflows are rejected. Invalid data produces an explicit error and is never silently rounded.

This contract is **illustrative for a hypothetical currency with two decimal places**. Not every currency uses two decimal places. Production systems must declare scaling factors, units, and rounding rules per business requirement.

### Do Not Confuse "Shared" with "Applied to Every Field"

A `normalizeCode(String)` helper that uppercases text fits `sourceSystem` and category aliases **if** both are case-insensitive. Never apply it blindly to emails, personal names, passwords, case-sensitive SKU codes, or values whose diacritics matter. Share the **contract** first, then share the **implementation**.

## 5. Organizing a Pipeline from Small Functions

```mermaid
flowchart TD
    A[File, API, or message] --> B[Read and decode source]
    B --> C[cleanOrder: normalize fields]
    C --> D[Validate data and business rules]
    D --> E[classifyOrder: lookup catalog snapshot]
    E --> F{Valid record?}
    F -->|Yes| G[Filter and route]
    F -->|No| H[Error stream and metrics]
    G --> I[GroupBy, join, aggregate by window]
    I --> J[Write outputs and checkpoint]
    E -. uses mappingVersion .-> K[Validated mapping snapshot]
```

**The main reuse points** are field normalizers, record mappers, and snapshot-backed lookups. Source reading and sink writing vary across files, message brokers, and databases; do not force them into one shared implementation. Once transformed, filtering, grouping, and joining operate on strongly typed canonical records instead of repeatedly re-parsing raw strings.

## 6. Java 17+: Complete Example Reusable Across Stages

This example uses immutable `record`s to separate raw, clean, and classified schemas. The lookup table keys by `(sourceSystem, categoryAlias)` so identical aliases from two sources can carry different meanings. Transformation functions perform **no I/O** and never mutate inputs.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class SharedTransformDemo {
    record RawOrder(
            String orderId,
            String sourceSystem,
            String categoryAlias,
            String amountText,
            String occurredAt
    ) {}

    record CleanOrder(
            String orderId,
            String sourceSystem,
            String categoryAlias,
            long amountCents,
            Instant occurredAt
    ) {}

    record ClassifiedOrder(
            String orderId,
            String categoryCode,
            long amountCents,
            Instant occurredAt
    ) {}

    record LookupKey(String sourceSystem, String categoryAlias) {}

    static String requiredId(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        return raw.strip();
    }

    // Use only for fields where the contract allows stripping outer
    // whitespace and treats letter case as insignificant.
    static String normalizeCode(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Code must not be blank");
        }
        return raw.strip().toUpperCase(Locale.ROOT);
    }

    // Input: decimal money string, at most 2 fractional digits.
    // Example "12.50" -> 1250. No silent rounding.
    static long parseCents(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing amount");
        }
        String value = raw.strip();
        if (!value.matches("\\d+(?:\\.\\d{1,2})?")) {
            throw new IllegalArgumentException(
                    "Invalid amount format: " + value);
        }
        try {
            return new BigDecimal(value)
                    .movePointRight(2)
                    .longValueExact();
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Amount exceeds long range: " + value, ex);
        }
    }

    // Contract: ISO-8601 instant with explicit offset/UTC designator.
    static Instant parseOccurredAt(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing occurredAt");
        }
        try {
            return Instant.parse(raw.strip());
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    "Invalid timestamp: " + raw, ex);
        }
    }

    // Convert raw record to clean schema by reusing field helpers.
    static CleanOrder cleanOrder(RawOrder raw) {
        return new CleanOrder(
                requiredId(raw.orderId()),
                normalizeCode(raw.sourceSystem()),
                normalizeCode(raw.categoryAlias()),
                parseCents(raw.amountText()),
                parseOccurredAt(raw.occurredAt())
        );
    }

    // Mapping is passed in rather than hitting a DB or hidden state.
    static ClassifiedOrder classifyOrder(
            CleanOrder clean,
            Map<LookupKey, String> mapping
    ) {
        LookupKey key = new LookupKey(
                clean.sourceSystem(), clean.categoryAlias());
        String categoryCode = mapping.get(key);
        if (categoryCode == null) {
            throw new IllegalArgumentException(
                    "Missing category mapping for " + key);
        }
        return new ClassifiedOrder(
                clean.orderId(), categoryCode,
                clean.amountCents(), clean.occurredAt()
        );
    }

    // Reuse the same transformer across multiple input datasets.
    static Map<String, Long> totalByCategory(
            List<RawOrder> orders,
            Function<RawOrder, ClassifiedOrder> transformer
    ) {
        return orders.stream()
                .map(transformer)
                .collect(Collectors.toMap(
                        ClassifiedOrder::categoryCode,
                        ClassifiedOrder::amountCents,
                        (a, b) -> Math.addExact(a, b),
                        TreeMap::new
                ));
    }

    public static void main(String[] args) {
        // Reference snapshot already normalized and checked for
        // LookupKey uniqueness during configuration loading.
        Map<LookupKey, String> mapping = Map.of(
                new LookupKey("POS", "DT"), "PHONE",
                new LookupKey("CRM", "01"), "PHONE",
                new LookupKey("POS", "MT"), "LAPTOP"
        );

        Function<RawOrder, CleanOrder> clean =
                SharedTransformDemo::cleanOrder;
        Function<CleanOrder, ClassifiedOrder> classify =
                order -> classifyOrder(order, mapping);
        Function<RawOrder, ClassifiedOrder> sharedTransformer =
                clean.andThen(classify);

        List<RawOrder> online = List.of(
                new RawOrder("O-1", " pos ", " dt ",
                        "12.50", "2026-11-29T01:00:00Z"),
                new RawOrder("O-2", "crm", "01",
                        "7.25", "2026-11-29T01:02:00Z")
        );
        List<RawOrder> replay = List.of(
                new RawOrder("O-3", "POS", "DT",
                        "1.10", "2026-11-29T01:10:00Z"),
                new RawOrder("O-4", "POS", "mt",
                        "3.00", "2026-11-29T01:12:00Z")
        );

        System.out.println(totalByCategory(online, sharedTransformer));
        System.out.println(totalByCategory(replay, sharedTransformer));
    }
}
```

Expected output:

```text
{PHONE=1975}
{LAPTOP=300, PHONE=110}
```

Both `online` and `replay` use **the exact same `sharedTransformer`**, so `pos`, `POS`, ` dt `, and `DT` follow identical rules. Monetary amounts convert to minor units before aggregation; `Math.addExact()` catches `long` overflow instead of silently wrapping around. `TreeMap` merely stabilizes display order in this example; business results do not depend on map ordering.

**Intentional limitation of this example:** it uses a **fail-fast** policy on invalid records or missing mappings; a single exception aborts the current aggregation. Production systems must define invalid-record policies, count errors, and preserve bad records for reconciliation. The example uses a static validated mapping table; production code needs processes to load, validate, and version mappings.

### Why Split Into Three Functions?

- `normalizeCode`, `parseCents`, and `parseOccurredAt` have standalone contracts usable wherever data arrives in those formats.
- `cleanOrder` composes field helpers into a schema transition, letting any pipeline rely on the `CleanOrder` type.
- `classifyOrder` enriches semantics from a lookup table; passing the table in allows re-running an older batch with its historical snapshot.

If a job only computes revenue by source, it can call `cleanOrder` without `classifyOrder`. If a report breaks down by category, compose `classifyOrder` as well. Fine-grained splitting enables targeted reuse without forcing every stream through unnecessary work.

## 7. Composing Functions with `Function`, `map`, `compose`, and `andThen`

In Java:

```java
Function<String, String> strip = String::strip;
Function<String, String> upper =
        value -> value.toUpperCase(Locale.ROOT);

Function<String, String> normalizeA = strip.andThen(upper);
Function<String, String> normalizeB = upper.compose(strip);
```

Both are equivalent under the illustrative contract:

```text
normalizeA(x) = upper(strip(x))
normalizeB(x) = upper(strip(x))
```

- `a.andThen(b)` runs `a` **first**, then `b`.
- `b.compose(a)` runs `a` **first**, then `b`.
- `stream.map(f)` applies `f` to **each element**; it does not filter out bad records by itself.
- `stream.filter(predicate)` retains matching elements, changing record count.
- `stream.flatMap(f)` is used when **one input element produces zero, one, or many output elements**.

For `RawOrder → CleanOrder → ClassifiedOrder`, order matters: you cannot look up a clean `LookupKey` before normalizing source and alias. Under multi-threaded execution, functions invoked inside `map` must avoid mutating shared state or depending on unguaranteed execution order.

### Reusing via Method References

Both approaches below invoke the exact same rules:

```java
List<CleanOrder> cleanA =
        online.stream().map(SharedTransformDemo::cleanOrder).toList();

Function<RawOrder, CleanOrder> clean =
        SharedTransformDemo::cleanOrder;
List<CleanOrder> cleanB =
        online.stream().map(clean).toList();
```

Choose the second style when passing transformers as parameters or assembling `andThen` chains. When used at a single call site, a direct method reference is usually clearer. Avoid over-engineering generic wrapper classes for trivial calls.

## 8. Sharing Functions Across Different Stages

| Usage Point | Reusable Function | Data After Conversion |
|---|---|---|
| Batch file reader | `cleanOrder` | Clean schema ready for filter, join, aggregate |
| Streaming event consumer | `cleanOrder` | Validated event with canonical timestamp |
| Reconciliation/replay | `cleanOrder` with same version | Comparable output matching prior run |
| Catalog join | `normalizeCode` then `classifyOrder` | Canonical catalog key |
| Time window assignment | `parseOccurredAt`, or `Instant` already in `CleanOrder` | Avoids re-parsing timestamp strings |
| Revenue aggregation | `parseCents` at ingress; use `long` downstream | No repeated parsing inside `groupBy` |
| Data validation | Share parser across valid/invalid test suites | Consistent validation behavior |

**Avoid parsing multiple times:** once a record becomes `CleanOrder`, downstream stages should consume the typed `amountCents` and `occurredAt`. Re-parsing raw strings at later steps wastes CPU and risks applying mismatched rule versions.

### Pipeline Context and Dependency Injection

Not every transformation takes a single argument. Catalog classification, FX conversion, or business calendars require extra context:

```java
// Snapshot supplied before processing; no DB queries inside the mapper.
Function<CleanOrder, ClassifiedOrder> classify =
        order -> SharedTransformDemo.classifyOrder(order, mapping);
```

When `mapping` is an immutable snapshot, the lambda remains deterministic for a given record. If the lambda reads a `HashMap` mutated concurrently by another thread, records in the same batch can diverge and hit race conditions. Load and validate snapshots upfront, then publish an immutable version to the pipeline.

## 9. Handling Errors at Transformation Boundaries

Shared functions need an **error policy**, because an uncaught exception inside `map` aborts the terminal operation. For large batches or continuous streams, halting everything over one missing code is often unacceptable, while silently dropping records loses data.

Three common contract styles:

| Design Pattern | Behavior | When It Fits |
|---|---|---|
| Fail-fast via exception | Stops processing on first error | Inputs must be clean; misconfigurations must halt immediately |
| Tagged result type | `Success<T>` or `Failure(code, reason, raw)` | Must keep processing and reconcile every error record |
| Pipeline error routing | Routes bad records to quarantine/DLQ, metrics, logs | Streaming must not stall a partition over one bad record |

A result contract can be modeled as:

```java
sealed interface TransformResult<T>
        permits TransformSuccess, TransformFailure {}

record TransformSuccess<T>(T value)
        implements TransformResult<T> {}

record TransformFailure<T>(String errorCode, String description)
        implements TransformResult<T> {}
```

This illustrates **type structure**. In production, attach record identifiers, raw values, or input references for investigation. Never collapse all failures into free-form text if downstream metrics aggregate by error code.

Flow structure:

```text
raw record
  -> validate/convert
       -> Success(clean record) -> filter -> join -> aggregate -> sink
       -> Failure(code, context) -> quarantine + error metrics
```

Record counts must be **reconciled**, for example:

```text
input = success + rejected
```

This holds at a one-input-to-one-outcome boundary. If earlier steps filtered or deduplicated, or one record expands into multiple rows, adjust invariants to match actual semantics. When writing success and error branches concurrently, coordinate progress acks and retries to prevent lost or duplicated records.

### Exceptions Are Not Free Control Flow

Exceptions suit severe errors or rare failures. Over millions of rows with several percent malformed codes, throwing an exception per bad record adds heavy overhead and clutters logs. A `TransformResult` with explicit status codes works much better. Still, let programming bugs, conflicting mapping configs, and invariant violations fail loudly—never convert every `Exception` into "bad data" and press on.

## 10. Determinism, Idempotence, and Transformation Order

To make replays and reconciliations trustworthy, shared functions should be **deterministic**:

- Use `Locale.ROOT` or a contract-specified locale rather than the host's default locale.
- Parse timestamps to `Instant`/`ZonedDateTime` consistently; specify time zones for offset-less strings.
- Use `BigDecimal` or integer minor units for exact arithmetic; avoid `double` for money.
- Never call `Instant.now()`, random generators, external APIs, or read mutable config inside pure functions when reproducibility is needed; pass context explicitly as arguments.
- Record rule versions and reference snapshot versions whenever they influence output.

### Idempotence Applies Only When the Contract Permits

An alias normalizer can be designed so that:

```text
normalizeCode(normalizeCode(x)) = normalizeCode(x)
```

Yet not all transformations are idempotent. For example, `amountInCents = amountDecimal * 100` must never run twice on values already converted to cents—which is why post-conversion records should use distinct types from raw inputs. Similarly, incrementing an aggregate counter has side effects; rerunning without idempotency keys or deduplication inflates counts.

### Transformation Order Can Alter Results

For example, when calculating revenue for category `PHONE` only:

```text
Wrong: filter rawCategory == "PHONE" -> misses "DT", "dt"
Right: normalize alias -> lookup canonical code -> filter categoryCode == "PHONE"
```

Parse and validate monetary values **before** aggregating. Resolve `eventTime` **before** assigning windows. Never reorder `map` and `filter` casually as if independent; check whether the predicate inspects raw or transformed fields.

## 11. Batch, Streaming, and Distributed Processing

### 11.1. Batch

Batch jobs process bounded scopes, making it straightforward to:

1. Pin source code version, transformation rules, and mapping snapshots.
2. Stream inputs in chunks; transform and process/write valid records.
3. Tally input count, error count, output count, and monetary totals before/after.
4. Persist run metadata so reruns can match historical logic or intentionally upgrade versions.

In the Java example, `List<RawOrder>` is a small illustrative input. For large datasets, use streaming readers/iterators, close I/O resources cleanly, and avoid collecting all records into a `List`. Note that aggregate `Map`s still consume memory proportional to group count even when reading incrementally.

### 11.2. Streaming

In continuous streams, transformation functions may run thousands of times per second right before partitioning or state updates. If one worker runs a new mapping and another runs an old mapping, identical source codes resolve to different canonical keys, fragmenting windowed `groupBy` aggregations.

Define explicit version cutover points (e.g., batch boundary, checkpoint, or event time), snapshot distribution, and late-event rules. **Changing logic or mapping tables** may require migrating or recomputing existing state; updating the ingress mapper alone does not rewrite keys already stored in state.

Shared pure functions do not create **exactly-once** processing on their own. When a consumer replays events after failure, pure transformations safely reproduce identical **values**, while sink writes and aggregate updates still require idempotency, checkpointing, or transactions.

### 11.3. Distributed Execution

Across multiple partitions/workers:

- Function and reference versions must match across all workers for a given processing run.
- Prefer immutable records and functions free of shared mutable state, especially with Java `parallelStream()`.
- Ensure dependencies distribute/initialize cleanly on workers; avoid capturing DB connections, I/O streams, or non-serializable objects inside closures shipped over the network.
- If remote lookups per record are unavoidable, add caching, rate limits, timeouts, and backpressure so mappers do not become I/O bottlenecks.
- Watch for post-normalization skew: collapsing multiple aliases into one canonical code can create hot keys during partitioning or grouping.

Using Java's Stream API inside one JVM differs fundamentally from distributed stream processing engines. Pure transformation functions can be shared semantically or packaged as libraries, while consumer lifecycle, checkpoints, and state remain managed by the execution engine.

## 12. Designing a Shared Transformation Library

In `DATA_PROCESSING`, responsibilities can be organized into cohesive modules:

| Component | Responsibility | Avoid Including |
|---|---|---|
| `CodeNormalization` | Contract-based code normalization per field type | DB queries, mutating mapping tables |
| `MoneyParsing` | Convert money strings to exact types | Reading live FX rates or silent unit changes |
| `TimeParsing` | Parse timestamps, validate time zone/offset | Calling system clock in pure parsing |
| `RecordTransformers` | Compose field helpers into clean records | Source I/O or sink write logic |
| `MappingResolver` | Lookup via passed-in snapshot | Unversioned mutable global caches |
| `PipelineOrchestrator` | Wire reader, transformer, error route, aggregator, sink | Duplicating normalization rules |

A small program does not require six separate classes. Group code by **rate of change and business contract**: helpers used in one place can live together; rules shared across jobs deserve clear names, tests, and version tracking.

### Choosing the Right Functional Interface

Java provides:

- `Function<T,R>`: converts `T` to `R`.
- `UnaryOperator<T>`: special case where input and output share type `T`.
- `Predicate<T>`: filtering condition returning `boolean`.
- `BiFunction<T,U,R>`: requires two inputs, such as record and configuration.
- Method reference: reuses an existing method with a matching signature.

Do not wrap every call in a `Function` object when a direct method call is clearer. When context is needed, bind an **immutable snapshot** in a lambda or pass a dependency-injected transformer class. Distinguish "shared code" from shared **mutable runtime state**.

### Shared APIs Must Evolve Under Control

Changing `parseCents()` from rejecting >2 decimals to auto-rounding can alter historical revenue. Changing `normalizeCode()` to strip diacritics can merge distinct keys. Such changes require:

1. Writing and publishing the updated contract.
2. Adding unit tests for typical and boundary cases.
3. Assessing downstream effects on lookups, joins, partition keys, and state.
4. Deciding whether to retain old versions for replays or migrate persisted data.
5. Monitoring quality metrics before and after rollout.

Never assume a change is backward-compatible simply because it lives in a "shared library."

## 13. Performance and Observability

Shared functions are **not guaranteed** to be faster or slower than duplicated ones. Measure costs per stage:

| Measurement Point | Useful Metrics | Meaning |
|---|---|---|
| Parse/normalize | Per-record duration, allocations, CPU | Detects redundant parsing or costly string ops |
| Mapping/lookup | Cache hit/miss, latency, unmapped code count | Pinpoints lookup bottlenecks and code quality |
| Error route | Error rate by code, source, version | Separates config mistakes from bad source data |
| Group/aggregate | Key count, partition skew, state size | Alias collapsing may introduce hot keys |
| Pipeline end-to-end | Throughput, p95/p99 latency, queue lag | Identifies congestion and backpressure |
| Reconciliation | Input, accepted, rejected, output, money sums | Detects dropped, duplicated, or drifted records |

For linear per-record transformations, CPU scales roughly with record count times per-record cost. Avoid re-parsing or re-normalizing keys downstream when clean typed fields already exist. Conversely, avoid caching unbounded high-cardinality keys indefinitely in memory.

When functions look up external data, measure **I/O wait** separately from transformation CPU. When downstream sinks slow down, throttle in-flight records instead of buffering unbounded queues just because the mapper runs fast.

## 14. Verifying Transformation Correctness

### Contract-Based Testing

| Input / Scenario | Expected Result |
|---|---|
| `" dt "`, `"Dt"`, `"DT"` under uppercase contract | Identical key `"DT"` |
| `null` or blank string on required field | Explicit error, no arbitrary default code |
| `"12.50"` | `1250` minor units |
| `"12.345"`, `"1,000"`, negative numbers | Rejected per example contract |
| Monetary value exceeding `long` | Caught cleanly without silent wrap-around |
| ISO-8601 timestamp with `Z` | Parsed into matching `Instant` |
| Timestamp missing time zone | Rejected if contract requires an absolute instant |
| POS/`DT` and CRM/`01` | Both yield `PHONE` per illustrative snapshot |
| Unmapped alias | Mapping error or rejected status per policy |
| Two batches with same function and mapping version | Identical records yield equal transformed outputs |
| Replay with duplicate `eventId` | Downstream output deduplicates if business requires |

### Invariants to Preserve

In pipelines emitting one success or one error per input record:

```text
count(input) = count(success) + count(rejected)
```

For single-currency monetary aggregation, verify totals over accepted records:

```text
sum(amountCents across valid records)
  = sum(amountCents across aggregated groups)
```

Filters, deduplication, and many-to-many joins alter row counts; place invariants at the **proper boundary** to avoid false conclusions. If a catalog join matches multiple mapping rows, doubling money is a lookup design bug when business logic allows only one canonical code per key.

### Testing Version Upgrades

When upgrading rules:

1. Run representative sample datasets through both old and new versions.
2. Compare accepted/error counts, canonical codes, monetary sums, and time windows.
3. Document every differing record and its root cause.
4. Decide whether backfills, state migrations, or retaining old versions for history are needed.
5. Roll out the new version only after confirming business diffs are expected and approved.

This validates **data behavior**; clean compilation alone never proves data correctness.

## 15. Common Mistakes

1. **Duplicating transformation logic across jobs.** Over time, copies diverge despite sharing field names.
2. **Using one normalizer for every code type.** Some identifiers are case-, diacritic-, or leading-zero-sensitive.
3. **Using `double` and rounding after aggregating money.** Binary floating-point error distorts results.
4. **Returning default values on parse failures silently.** Bad records silently turn into `0` or `UNKNOWN`.
5. **Querying the DB inside every `map` call.** Causes N+1 requests, latency coupling, and overload.
6. **Letting mappers mutate shared state.** Breaks `parallelStream`, retries, and distributed workers.
7. **Mixing mapping versions inside one batch.** Prevents reproducing historical outputs from a snapshot.
8. **Re-parsing raw strings downstream.** Wastes CPU and risks diverging parser rules across steps.
9. **Assuming pure functions guarantee pipeline-wide exactly-once.** Sinks and state still need commits and deduplication.
10. **Testing only valid examples.** Misses nulls, overflows, locales, zone-less timestamps, and unmapped codes.

## 16. Questions and Practice Exercises

**Exercise 1 — Extracting functions.** A pipeline currently has a `processOrder()` method that parses money, maps category codes, queries a database, and writes reports. Propose boundaries separating shared pure functions from I/O steps so both batch and streaming can reuse them.

**Exercise 2 — Contract mismatch.** A record has `categoryAlias` and `apiToken`. A team proposes applying `toUpperCase(Locale.ROOT)` to both. Explain why that works for aliases yet breaks tokens.

**Exercise 3 — Transformation order.** Inputs contain `"DT"` and `"PHONE"`, both mapping to `PHONE`. Compare filtering `rawCode == "PHONE"` before lookup versus `canonicalCode == "PHONE"` after lookup.

**Exercise 4 — Error handling.** Out of 10,000 records, 20 have unmapped category codes, 5 have invalid amounts, and 3 have invalid timestamps. Design a `TransformResult` that records clear statuses, avoids double-counting records with multiple errors, and state the row reconciliation invariant.

**Exercise 5 — Replay.** The category mapping table updates the next day. The old order set is replayed to verify totals. What version metadata must be retained for functions, mappings, and source inputs so results remain comparable?

**Exercise 6 — Distributed rollout.** Two workers processing the same time window run different versions of key normalization. What happens to `groupBy` by category, and how would you roll out versions and migrate state?

## 17. Key Takeaway

Shared transformation functions ensure all stages **enforce a single data contract**, from ingestion through filtering, joining, grouping, aggregation, and reconciliation. To use them safely in DATA_PROCESSING, keep functions small with explicit types and error rules, avoid mutable state and hidden I/O, pass reference data as versioned snapshots, and share field transformations only where business semantics match. Finally, verify with valid/invalid records, count and value invariants, and pre/post-upgrade diffs; sharing code only succeeds when business outcomes stay consistent.
