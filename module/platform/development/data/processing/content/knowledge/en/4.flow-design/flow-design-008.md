# Keeping Data Contracts Explicit Between Stages

A pipeline can consist of multiple independent steps: reading data, validation, normalization, filtering, transformation, joining, grouping, aggregation, and writing results. If one step changes how a data field is interpreted without the next step knowing, the pipeline can still run and produce **wrong results that look valid**. For example, step A emits `amount=1250` meaning **cents**, while step B reads it as **dollars** and sums it; or A emits UTC timestamps while B extracts dates in local time without a shared rule.

In the **Flow Design** chapter of **DATA_PROCESSING**, keeping contracts explicit means every stage must declare **what it accepts, what it guarantees on success, what it emits, and how it handles invalid inputs**. Those rules govern batch pipelines using Java Collections/Stream API, stateful/windowed streaming systems, and distributed setups with multiple producers and consumers.

## 1. What Is a Data Contract Between Two Stages?

Consider two consecutive stages:

```text
             contract C1                 contract C2
Source -----> [A: normalize] ----------> [B: aggregate] -----> Data warehouse
                  |                            |
             invalid data                processing errors
```

**The contract of A's output is the input precondition B is entitled to rely on.** Specifically, A does not merely emit a JSON payload or Java record—it commits to the semantics and operational behavior of those fields. B must verify that the assumptions it needs are guaranteed by A.

A stage can be expressed as a conditional transformation:

```text
Stage: InputContract -> OutputContract + ErrorContract

Precondition:
  Input satisfies the schema, semantics, and conditions accepted by the stage.

Postcondition:
  On success, output satisfies all published invariants.

On failure:
  Emit an error result with a reason, or fail under an observable policy.
```

One input does not always yield one output. `filter` can produce 0 or 1 record; `flatMap` can produce 0..n; `join` can produce multiple matches per key; `aggregate` can produce one summary from many records; a sink may return nothing. **Output cardinality is also part of the contract.**

### Four Layers of a Contract

| Layer | Key Question | Example |
|---|---|---|
| **Schema** | Which fields exist, their types, optional vs. required? | `eventId: String`, `amountCents: long`, `occurredAt: Instant` |
| **Semantic** | What do values mean, valid domains, units/timezones? | `amountCents > 0`, event time in UTC, case-sensitive IDs |
| **Behavior** | How does the stage filter, adjust, expand, group, or join? | Each valid event yields one canonical record; errors go to rejected channel |
| **Operational** | Ordering, duplicates, latency, retries, checkpoints, compatibility? | Records may replay; sink upserts by key; supported schema version is 2 |

Schema validation alone is only one layer. Valid JSON with `amountCents=12` is still semantically broken if the producer suddenly switches to major currency units, or if `eventTime` shifts from occurrence time to ingestion time.

## 2. Document Contracts Before Connecting Stages

For **every boundary between two stages**, agree on these attributes:

| Attribute | Questions to Align |
|---|---|
| Identity and scope | Is `eventId` globally unique or unique only within `sourceId`? Which keys drive joins/grouping? |
| Types and requiredness | Which fields are mandatory? How do `null`, empty string, `0`, and missing field differ? |
| Units and precision | Currency, weight, ratio units; integer cents vs. `BigDecimal`; rounding rules? |
| Time | Event-time, processing-time, or business-date? UTC, offset, or local timezone? |
| Valid domains | Are negative numbers allowed? Which status codes exist? Are unknown values permitted? |
| Output cardinality | 1:1, 0:1, 1:n, or n:1? Can updates emit for the same key? |
| State and ordering | Does it rely on event order or prior seen records? When does state expire? |
| Delivery guarantees | Can the same event arrive again? Can duplicates emit? Can results be revised/retracted? |
| Errors | Are bad inputs rejected, quarantined, retried, or fatal to the whole batch? |
| Versioning | How do producers evolve schemas? Which consumers still rely on old fields? |
| Observability & lineage | How are in/out/error counts tracked? Which IDs link logs across stages? |

Contracts must have **clear ownership**: producers are responsible for upholding what they publish; consumers declare the assumptions they require; both validate changes that could affect each other. If schemas are managed centrally, store contracts alongside deployment versions, valid/invalid sample fixtures, and CI checks.

Never reduce expectations to "clean data." A verifiable contract states: "`amountCents` is a positive `long`; `eventTime` is an `Instant`; `customerId` is non-blank; bad records go to `rejected` with an error code; no silent rounding."

## 3. End-to-End Example: Payment Processing Flow

Suppose a system aggregates **total successful payment amount per customer per five-minute window**. Source data arrives as text and needs normalization before calculation.

```text
Payment source
    |
    v
[1. Decode + validate] ---> [Rejected records]
    |
    v
[2. Normalize] ----------> [Rejected records]
    |
    v
[3. Deduplicate] --------> [Duplicate events / metrics]
    |
    v
[4. Filter success]
    |
    v
[5. Group + event-time window]
    |
    v
[6. Upsert result] ------> [Retry / dead-letter / alarm]
    |
    v
Reporting store
```

In practice, decode, validate, and normalize may be combined into one operator; the boxes above **separate contract responsibilities** for easier design, testing, and operations.

Example JSON input:

```json
{
  "schemaVersion": 1,
  "sourceId": "gateway-A",
  "eventId": "evt-001",
  "customerId": "KH01",
  "amountUsd": "125.50",
  "currency": "USD",
  "status": "SUCCESS",
  "occurredAt": "2026-11-29T02:03:15Z"
}
```

This is an **illustrative contract**: `amountUsd` is a decimal string using a dot separator, no thousands separators, and at most two fractional digits; `currency` is `USD`; `occurredAt` is ISO-8601 UTC ending with `Z`. By this convention, `125.50 USD` is represented internally as `12550 cents`. Using two decimal places is confirmed **specifically for USD in this example**; never assume all currencies share the same decimal scale or rounding rules. `schemaVersion` is checked at decode time; the Java example below starts from an object already decoded for the right version.

An intermediate contract can be defined as:

```text
CanonicalPayment V1
  key:      (sourceId, eventId)
  fields:   sourceId: non-blank String
            eventId: non-blank String
            customerId: non-blank String
            amountCents: positive long
            currency: "USD"
            status: SUCCESS | FAILED
            eventTime: Instant
  meaning:  amountCents is transaction cents, not whole USD
  order:    no global ordering guaranteed
  replay:   same (sourceId, eventId) may be replayed
  invalid:  emit error with code, do not emit CanonicalPayment
```

A record with `eventId=evt-001` from two different sources might not represent the same transaction. Therefore, the deduplication key is **the pair `(sourceId, eventId)`** unless sources guarantee globally unique IDs.

### Commitment Matrix at Every Boundary

| Stage | Acceptance Condition | Permitted Output | Invariants and Errors |
|---|---|---|---|
| Decode | JSON row matching supported schema | `RawPayment` or parse error | Malformed JSON never reaches normalize |
| Validate + normalize | `RawPayment` with ID, timestamp, amount, status | `CanonicalPayment` or `RejectedPayment` | Positive `amountCents`; explicit `eventTime`; no silent rounding |
| Deduplicate | `CanonicalPayment` with stable key | One representative per key within state scope | Duplicates never double-count money; differing payloads need conflict policy |
| Filter | Status within known domain | Only `SUCCESS` events | `FAILED` events do not contribute revenue |
| Group + window | Normalized, policy-deduplicated records | `(customerId, windowStart, windowEnd, totalCents, revision)` | Never sum mixed currencies; `[start, end)` UTC event-time windows |
| Upsert sink | Result key + version/value | Report row or write ack | Retries never double totals; old versions never overwrite newer ones |

**When transitioning between stages, carry forward data needed by later stages.** If normalization drops `sourceId` before deduplication, same-ID events from two sources may be conflated. If `eventTime` is dropped before windowing, downstream cannot assign event-time windows. If aggregation drops `windowStart`, the sink lacks the key to update the right report row.

## 4. Defining Testable Invariants, Preconditions, and Postconditions

### 4.1. Structural and Semantic Invariants

A payment-cleaning stage can commit to:

- Every `CanonicalPayment` has non-blank `sourceId`, `eventId`, and `customerId`.
- `amountCents` lies in `1..Long.MAX_VALUE`; no negative values or inaccurately represented amounts are emitted.
- `eventTime` is an `Instant` parsed strictly from UTC, with no guessed timezone.
- `currency` in this example is strictly `USD`; other currencies must go through a dedicated conversion contract or be rejected.
- Every input `RawPayment` maps to **exactly one** classification result: `Accepted` or `Rejected`.

These invariants can be expressed via data types, validating constructors, and tests. **Java types alone cannot replace business constraints**: a `long` can be negative, a `String` can be blank, and an `Instant` does not tell whether a timestamp is transaction time or ingestion time.

### 4.2. Count and Data-Loss Invariants

If validation routes every input into one of two exclusive channels:

```text
count(input) = count(accepted) + count(rejected)
```

This invariant holds for a **non-duplicating** classification step in a bounded run. In streaming with replays or at-least-once delivery, counters must specify whether they count **delivery attempts** or **unique events**, and align on the exact checkpoint boundary before balancing.

For filtering, a similar balance holds only if filtered-out records are measured:

```text
count(valid) = count(kept) + count(filtered_out)
```

For joins and `flatMap`, **never** assume output count equals input count. Publish cardinality rules explaining why one input can yield 0, 1, or many outputs.

### 4.3. Arithmetic Invariants

If monetary totals use `long` cents, addition must detect overflow, e.g., `Math.addExact`. If using `BigDecimal`, specify decimal scale and rounding. If handling multiple currencies, group by currency or convert via a contracted rate; never add `USD` and `EUR` directly.

In particular, changing write batch size from 100 to 1000 **must not alter business totals** for the same valid events. If results change, batches are mistakenly acting as business boundaries, or retry logic is duplicating/dropping records.

## 5. Java 17: Expressing Boundaries with Explicit Types

In Java Collections/Stream API, keeping **raw input types** separate from **normalized types** is very effective. Downstream stages accept `CanonicalPayment` instead of repeatedly parsing amount or timestamp strings.

The example below intentionally uses `USD` and amounts in **cents**. `amountUsd` must use dot-separated decimal digits with at most two decimal places; missing fields, wrong units, invalid timestamps, or `long` overflow are classified as errors:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;

record RawPayment(
    String sourceId,
    String eventId,
    String customerId,
    String amountUsd,
    String currency,
    String status,
    String occurredAt
) {}

record CanonicalPayment(
    String sourceId,
    String eventId,
    String customerId,
    long amountCents,
    String currency,
    String status,
    Instant eventTime
) {}

sealed interface ValidationResult permits Accepted, Rejected {}
record Accepted(CanonicalPayment payment) implements ValidationResult {}
record Rejected(String eventId, String errorCode) implements ValidationResult {}

class PaymentNormalizer {
    private static boolean present(String text) {
        return text != null && !text.isBlank();
    }

    static ValidationResult normalize(RawPayment raw) {
        if (raw == null) {
            return new Rejected(null, "NULL_INPUT");
        }

        String id = raw.eventId();
        if (!present(raw.sourceId()) || !present(id)
                || !present(raw.customerId()) || !present(raw.amountUsd())
                || !present(raw.currency()) || !present(raw.status())
                || !present(raw.occurredAt())) {
            return new Rejected(id, "MISSING_FIELD");
        }

        // This contract accepts USD only; other currencies are handled separately.
        if (!"USD".equals(raw.currency())) {
            return new Rejected(id, "UNSUPPORTED_CURRENCY");
        }
        if (!"SUCCESS".equals(raw.status())
                && !"FAILED".equals(raw.status())) {
            return new Rejected(id, "INVALID_STATUS");
        }

        String numericText = raw.amountUsd().strip();
        if (!numericText.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            return new Rejected(id, "INVALID_AMOUNT_FORMAT");
        }
        String timeText = raw.occurredAt().strip();
        if (!timeText.endsWith("Z")) {
            return new Rejected(id, "UTC_TIME_REQUIRED");
        }

        try {
            long cents = new BigDecimal(numericText)
                .movePointRight(2)
                .longValueExact();
            Instant eventTime = Instant.parse(timeText);
            if (cents <= 0) {
                return new Rejected(id, "NON_POSITIVE_AMOUNT");
            }
            return new Accepted(new CanonicalPayment(
                raw.sourceId().strip(),
                id.strip(),
                raw.customerId().strip(),
                cents, "USD", raw.status(), eventTime
            ));
        } catch (ArithmeticException | DateTimeParseException ex) {
            return new Rejected(id, "INVALID_AMOUNT_OR_TIME");
        }
    }

    static List<ValidationResult> normalizeAll(List<RawPayment> input) {
        return input.stream().map(PaymentNormalizer::normalize).toList();
    }
}
```

**Reading the contract from the code:**

1. `RawPayment` retains text and source details; `CanonicalPayment` uses `long`/`Instant` so downstream never re-parses.
2. `Accepted` and `Rejected` are distinct outcomes. Never use a single object holding both `payment` and `error` and leave downstream guessing.
3. Regex constrains numeric formatting; `BigDecimal` converts accurately to cents; `longValueExact()` rejects values outside `long` range.
4. Error codes are stable for monitoring and routing. Production error records should add `sourceId`, trace IDs, offending field names, and raw data references per security/retention policy.
5. The example **does not yet** deduplicate events. Two `RawPayment`s sharing `(sourceId, eventId)` still yield two `Accepted` outcomes; deduplicating them is the responsibility of the next stage.

Sample inputs and outcomes:

| `amountUsd` | `occurredAt` | Result |
|---|---|---|
| `"12.50"` | `"2026-11-29T02:03:15Z"` | `Accepted(amountCents=1250)` |
| `"12,50"` | Valid timestamp | `Rejected(INVALID_AMOUNT_FORMAT)` |
| `"12.345"` | Valid timestamp | `Rejected(INVALID_AMOUNT_FORMAT)` |
| `"12.50"` | `"2026-11-29T09:03:15"` | `Rejected(UTC_TIME_REQUIRED)` |
| `"0"` | Valid timestamp | `Rejected(NON_POSITIVE_AMOUNT)` |

Over a bounded input set, downstream can split outcomes:

```java
import java.util.List;

class PaymentRouting {
    static List<CanonicalPayment> accepted(List<ValidationResult> results) {
        return results.stream()
            .filter(Accepted.class::isInstance)
            .map(Accepted.class::cast)
            .map(Accepted::payment)
            .toList();
    }

    static List<Rejected> rejected(List<ValidationResult> results) {
        return results.stream()
            .filter(Rejected.class::isInstance)
            .map(Rejected.class::cast)
            .toList();
    }
}
```

In a real pipeline, you do not have to hold an entire `List<ValidationResult>` in RAM; items can be processed element-by-element, split into two output streams, or routed to queues. **The commit ordering and conditions of both branches must be specified**: failure to persist the error branch can break count audits if upstream already acknowledged processing.

## 6. Contracts for Filter, Group, Join, and Aggregate

### 6.1. Filter: Where Do Excluded Events Go?

To aggregate only successful payments, the filter step can use:

```java
List<CanonicalPayment> successful = payments.stream()
    .filter(p -> "SUCCESS".equals(p.status()))
    .toList();
```

The contract must distinguish **business-ineligible records** (`FAILED`, intentionally excluded) from **invalid data records** (unknown status rejected during validation). Tracking `filtered_failed` separately from `rejected_invalid_status` explains why an event was excluded from revenue.

### 6.2. Group: Keys Precisely Defined

A simple sum over a **deduplicated, USD-only** set:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class PaymentAggregation {
    static Map<String, Long> totalCentsByCustomer(
            List<CanonicalPayment> successfulUniquePayments) {
        return successfulUniquePayments.stream().collect(
            Collectors.groupingBy(
                CanonicalPayment::customerId,
                Collectors.reducing(
                    0L, CanonicalPayment::amountCents, Math::addExact
                )
            )
        );
    }
}
```

**Preconditions:** list contains only `SUCCESS` payments, unique per agreed transaction key, in `USD`, with `amountCents > 0`. **Postconditions:** each `customerId` has a sum equal to the sum of matching input values; `long` overflow fails explicitly. Because the runtime type system does not enforce all preconditions, they must be verified by the contract with the preceding stage.

To aggregate per five-minute window, the key is not just `customerId`—it is `(customerId, windowStart, windowEnd, currency)`. If all records are guaranteed `USD`, currency may reside in result metadata, yet **currency semantics must never be lost**. Bounded `List`s can be windowed in Java; continuous sources require a stateful runtime with watermarks and late-result handling.

### 6.3. Join: Cardinality and Effective Time

A join between payments and a customer table must specify:

- `customerId` keys are normalized identically on both sides and share the same value domain.
- Expected relationship cardinality is 1:1, 1:n, or n:n. If an ID has multiple reference rows, the join can **inflate record counts**.
- When no reference row matches, does it reject, keep with optional fields, or wait for reference data? Behavior must be deterministic.
- Can reference data change over time? If so, the join must use the **row effective at `eventTime`** or a pinned snapshot.

For example, a pricing plan table has multiple time-effective rows: joining solely on `productId` can apply today's price to a historical transaction. Contracts need `validFrom`/`validTo`, boundary conventions like `[from, to)`, and rules for overlapping or missing intervals.

## 7. Batch, Streaming, and Distributed: Contracts Also Cover Time and State

### Batch: When Is a Dataset Known to Be Complete?

For batch from files or snapshots, contracts should state:

1. **Batch boundary:** which files, date, snapshot/version, incremental or full load?
2. **Completion criteria:** is there a completion marker/manifest, or just reading to EOF? If a producer is still writing a file, reaching EOF temporarily does not prove completeness.
3. **Idempotency:** does rerunning the same batch overwrite/upsert by a fixed key? Are there external side effects outside the DB?
4. **Partial batch failures:** atomic transaction, retry failing items, or fail whole batch? When is the final report published?

For example, a daily revenue batch for Nov 29 should be marked **finalized** only once the source confirms a complete snapshot and business timezone/day boundaries align. Changing `INSERT batch` size is merely an operational tuning parameter; it must never alter which records belong to that day.

### Streaming: When Is a Result Considered Final?

For continuous sources, contracts also require:

| Requirement | What Must Be Published |
|---|---|
| Event-time | Timestamp field reflecting occurrence time, not necessarily arrival time |
| Window | Window type, size, alignment, `[start, end)` bounds, timezone |
| Watermark | Rules estimating event-time progress and triggering emissions |
| Late events | How long windows accept updates, whether routed to side outputs, or dropped |
| Output mode | One final emission per window, or repeated `upsert/retraction` updates |
| State retention | How long keys and state are kept, cleanup rules, and memory limits |
| Checkpoint | Recovery guarantee levels across state, source progress, and sink writes |

Watermarks are **estimated** progress signals, not a guarantee that no late events remain. A window emitted on watermark can still be updated if late updates are permitted; in that case, sinks must accept multiple revisions per key and reject stale versions overwriting newer ones.

**`java.util.stream.Stream` does not supply** event-time windows, checkpoints, backpressure, or distributed exactly-once semantics. Those capabilities require appropriate runtime and infrastructure; the `Stream API` examples here illustrate transformations over bounded datasets only.

### Distributed: Keys, Partitions, and Consistency

When records are spread across multiple workers, add these commitments:

- **Partition key:** events sharing a group/window key must converge appropriately to compute accurate sums.
- **Ordering:** guarantee ordering only where the system supports it (e.g., within a partition); never promise global ordering without a mechanism.
- **Rebalancing:** changing partition counts or restarting must not double-count an event when outputs commit to deduplication.
- **Versioning:** all workers must apply compatible normalization rules, schemas, and reference snapshots.
- **Resources:** buffers/state are bounded; if sinks slow down, upstream must be throttled or load buffered/shed safely.

Not every aggregation combines partial results in arbitrary order. Integer `sum` combines associatively (with overflow and duplicate protection), whereas picking the "first record" requires a defined sort/tie-break rule. With `double`, floating-point addition is not strictly associative; if bit-exact reproducibility is required, fix aggregation order or arithmetic representation.

## 8. Errors, Retries, Duplicates, and Output Consistency

A useful error contract distinguishes:

| Error Type | Example | Illustrative Handling |
|---|---|---|
| **Invalid data** | Missing `customerId`, malformed amount, non-UTC timestamp | Rejected/quarantine with error code; fix at source |
| **Missing reference data** | No pricing tier at `eventTime` | Wait or emit business error per timeout policy |
| **Transient error** | DB timeout, rate limit | Bounded retry with backoff and metrics |
| **Permanent error** | Incompatible schema, dropped required field | Halt/flag deployment error; never retry indefinitely |
| **Partial write failure** | Sink writes 50 of 100 rows then loses connection | Upsert/idempotency or transactions; reconcile written rows |
| **Duplicate conflict** | Same `eventId` with differing amounts | Raise conflict or apply versioning rule; never pick randomly |

### At-Least-Once Does Not Equal End-to-End Exactly-Once

In an **at-least-once** system, the same event can be reprocessed after failure. If downstream simply runs `total += amount`, replays inflate revenue. Duplicate-free results can be achieved with one of these designs:

- Deduplicate by stable identity key with state retained longer than the replay horizon.
- `upsert` by fixed result key instead of appending every recomputation.
- Coordinate transactions/checkpoints across processing state and sink when infrastructure supports it.
- Attach revisions/versions so sinks reject updates older than the already-published version.

"Exactly-once" is meaningful only when stating **scope**: inside processor state alone, into the next queue, or including external sink side effects. Never promise "never duplicates" unless source/delivery actually guarantee it.

### A Rule for Acknowledging Progress

Acknowledge processing success only after all mandatory consequences of a record are durable **under the chosen guarantee level**. If you commit offsets before the error channel persists a rejected record, that record can be permanently lost on restart. If the sink write succeeds before committing offsets, replays can re-execute the operation; the sink must handle duplicates safely.

That is why contracts describe more than JSON between two stages—they specify **who owns responsibility when a step fails mid-flight**.

## 9. Versioning and Non-Breaking Contract Evolution

One stage may deploy upgrades ahead of the next. Therefore, when changing data, evaluate **compatibility with active consumers** and older events subject to replay.

| Change | Initial Assessment | What to Check |
|---|---|---|
| Add optional field without changing old fields | Usually compatible | Do consumers ignore unknown fields? |
| Add enum value | Potentially breaking | Do consumers use exhaustive `switch`es or reject unknown values? |
| Change `amountCents` from cents to USD, keeping name | **Semantic break** | Must version contract/schema and convert at boundary |
| Rename/remove required field | Usually breaking | Do legacy consumers still depend on it? |
| Change nullable to required | Potentially breaking for producers | Might historical data or current sources omit it? |
| Change timestamp from event-time to ingestion-time | **Semantic break** | Do windowed aggregates remain valid? |
| Change late-update policy | Potentially breaking | Do sinks support revisions/retractions and stable keys? |

Rollout strategies typically include publishing a versioned schema, dual-supporting both during transition, migrating consumers before retiring old fields, testing against historical events, and dropping compatibility only after verifying all consumers. **Never assume every new field is safe**: adding fields can affect payload sizes, serialization, or constraint checks.

Store in a repository or schema registry depending on infrastructure:

```text
contracts/
  canonical-payment-v1.schema.json
  canonical-payment-v1.md
  accepted-examples.jsonl
  rejected-examples.jsonl
```

The paths above are a **contract organization example**, not instructions to create extra files for this lesson. What matters is that producer and consumer share **a version-controlled contract**.

## 10. Verifying Contracts at Every Boundary

Contract testing goes beyond "each function runs without throwing." Test both **bad data** and **consumer impact from changes**.

| Check | Input / Scenario | Postcondition to Preserve |
|---|---|---|
| Schema | Missing `eventId`, wrong field type, unknown enum | Rejected with reason, no silent defaults inserted |
| Money | `"12.50"`, `"12,50"`, `"12.345"`, overflow beyond `long` | Only valid forms yield `1250` cents; invalid rejected |
| Time | UTC with `Z`, missing offset, exact 5-minute boundary | No guessed timezone; windows respect `[start, end)` |
| Counts | 10 records with 2 invalid | `accepted + rejected = 10` in bounded run |
| Filter | `SUCCESS`, `FAILED`, unknown status | Only `SUCCESS` summed; unknown enum fails explicitly |
| Deduplicate | Two deliveries with same `(sourceId, eventId)` | Contributes once within retained scope |
| Duplicate conflict | Same ID, different amount | Never pick randomly; raise conflict per policy |
| Join | Missing key; reference key with two rows | Follows mismatch and cardinality rules |
| Batch size | Run same data with batch sizes 1 / 100 / 500 | Final totals unchanged, trailing batch not dropped |
| Replay/restart | Sink writes then processor restarts | Sink results not duplicated |
| Late event | Old event arrives past watermark | Follows update, drop, or reconciliation policy |
| Version bump | New producer, old consumer; replay old events | Compatible as declared or fails cleanly |

### Consumer-Driven Testing

Suppose stage **B** uses only `customerId`, `amountCents`, and `eventTime`. A consumer-driven contract declares that B requires:

- `customerId` as a stable, non-blank key;
- `amountCents` as positive cents;
- `eventTime` as occurrence time with sufficient precision;
- explicit duplicate/replay rules.

Changes to stage **A** are compatible with B only if A keeps guaranteeing those invariants, **even when JSON schema validation still reports PASS**. For instance, switching `amountCents` to whole dollars while keeping type `long` must fail semantic contract tests.

### Testing Pipeline Properties

Beyond input/output fixtures, test general properties:

1. **Determinism:** identical inputs, schema/config/reference versions, and ordering rules produce identical outputs.
2. **Conservation:** every record is accounted for across accepted/rejected/filtered branches per contract.
3. **Partition/batch independence:** changing batch size or partitioning leaves final business results unchanged when operations are associative.
4. **Idempotency:** reprocessing events does not alter final values if already applied; stale versions never overwrite newer ones.
5. **Boundary correctness:** an event at exactly `10:05:00` enters the next window under `[10:00, 10:05)`.
6. **Resource bounds:** load spikes, hot keys, or slow sinks do not grow buffers unboundedly; backlog/backpressure signals trigger.

Tests must reflect real guarantees. For instance, `parallelStream()` does not preserve sequential order for arbitrary stateful operations; never write side-effecting transforms and conclude safety from a single run.

## 11. Monitoring Contracts in Production

Even when tests pass, source data and load distributions shift. Monitor contract violations **per stage**:

| Signal | Helps Detect |
|---|---|
| `input_count`, `accepted_count`, `rejected_count` | Decode/validate failures, dropped rows, error rate spikes |
| `rejection_count{reason}` | Missing required fields, format or unit drift |
| `filtered_count{reason}` | Shifts in business status mix |
| `duplicate_count` and `duplicate_conflict_count` | Abnormal replays, event ID collisions |
| `join_miss_count` and cardinality histogram | Missing reference data or join row expansion |
| `event_lag`, `watermark_lag`, `late_event_count` | Delayed sources, overly late processing |
| `state_size`, `buffer_size`, `sink_retry_count` | Overload risk, backpressure |
| `output_upsert_count`, `revision_count` | Result correction frequency and late-event impact |

In metrics, avoid attaching raw `eventId` or `customerId` as labels if cardinality is huge; high cardinality can overwhelm monitoring systems. Use stage names, error codes, source types, and versions as bounded labels; detailed IDs belong in logs/traces under data protection policies.

For key results, maintain lineage from outputs back to **contract version, data source, business keys, time windows, and reference versions**. Revenue may be accurate today, yet you must be able to explain why rerunning tomorrow yields a different figure: late events arrived, exchange rates changed, or a join missed.

## 12. Inter-Stage Communication Contract Template

Use a concise template like this for each edge in the pipeline diagram. Values below are **design examples** to align with real requirements.

| Field | Sample Specification: Normalize → Deduplicate |
|---|---|
| Producer / consumer | `payment-normalize-v1` → `payment-dedup-v1` |
| Output schema | `CanonicalPayment V1` |
| Identity key | Non-blank `(sourceId, eventId)`, case-sensitive |
| Amount field | `amountCents: long > 0`, currency `USD`; no silent rounding |
| Timestamp | `eventTime: Instant`, from UTC `occurredAt`; never substitute ingestion-time |
| Producer cardinality | One `RawPayment` → one `Accepted` **or** one `Rejected` |
| Consumer input | Accepts only `Accepted` with valid `CanonicalPayment` |
| Duplicates | Consumer input may contain replays; consumer detects by key |
| Conflicts | Same key with differing payload is flagged and handled separately |
| Errors | `Rejected` routed to quarantine channel with `errorCode` and trace ID |
| Ordering | No global ordering guaranteed |
| Version | Supports `CanonicalPayment V1`; unit or meaning changes require a new version |
| Metrics | Accepted, rejected, duplicate, duplicate conflict per source/version |
| Tests | Valid fixtures, missing fields, bad numbers, non-UTC, duplicates, restart/replay |

### Self-Check Questions

1. A producer keeps emitting `amount: long` yet switches units from cents to USD. Why can the consumer compute wrong answers even though the schema did not change?
2. Why can `filter`, `join`, and `aggregate` not share the assumption "output record count equals input record count"?
3. If `sourceId` is dropped before the deduplication stage, what errors can occur?
4. When a stage writes to a sink then restarts before committing offsets, which contract prevents adding money twice?
5. An event-time summation stream receives late events. Must consumers handle `revision` or upsert/retraction operations? What condition determines that?
6. What must be tested when changing join rules from current-time pricing to pricing effective at `eventTime`?
7. In distributed execution, why must contracts specify partition keys, ordering scope, and state retention?

Explicit contracts allow a pipeline to catch **bad data right at boundaries**, preserve meaning across transformations, and explain final outputs. When each stage publishes preconditions, postconditions, error paths, keys, time semantics, and operational guarantees, stages can be developed, tested, and upgraded independently while adhering to one shared data definition.
