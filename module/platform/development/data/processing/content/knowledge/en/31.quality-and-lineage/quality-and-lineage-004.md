# Counting Read, Discarded, Quarantined, and Published Records

## 1. Why Does a Pipeline Need Four Counter Groups?

In the **Quality and Lineage** chapter of the **DATA_PROCESSING** module, a pipeline's goal is not merely to normalize, filter, transform, group, join, and produce results. The system must also explain: **how much data was received, which data was intentionally skipped, which data required separate handling, and which data actually reached the destination**.

Suppose a system processes transactions from a data source. A transaction can be:

1. Successfully read from a file, table, API, or message broker.
2. **Discarded** because business policy specifies it does not need processing (e.g., test transactions, confirmed duplicate data).
3. **Quarantined** because it fails the conditions for safe processing (e.g., missing customer key, invalid amount format).
4. **Published** to a target table, data warehouse, API, or downstream topic after the receiver confirms the operation succeeded.

Measuring only final output counts hides whether discrepancies come from valid filters, data quality issues, infrastructure failures, or still-running tasks. These four counter groups are the starting point for input–output verification, discrepancy investigation, and *data lineage* design.

```mermaid
flowchart TD
    A["Data source"] --> B["Read and assign input identity"]
    B --> C{"Classify record"}
    C -->|"Out of processing scope"| D["Discard with reason"]
    C -->|"Invalid / needs review"| E["Quarantine and store reason"]
    C -->|"Eligible"| F["Normalize, join, aggregate"]
    F --> G["Write results to sink"]
    G -->|"Confirmed"| H["Publish"]
    G -->|"Error / pending retry"| I["Pending / technical failure"]
    D --> J["Count and lineage report"]
    E --> J
    H --> J
    I --> J
```

**Principle:** metric names, counting units, and recording points must be defined before coding. Counting without a contract will not provide reliable reconciliation, no matter how polished the dashboard looks.

## 2. Defining the Four Counter Groups

| Group | Symbol | When Does It Increment? | Example |
| --- | --- | --- | --- |
| **Read** | `R` | An input record/unit is received completely enough to be assigned an identity under the chosen convention | Reading a CSV line, receiving a message with topic/partition/offset |
| **Discarded** | `D` | The record is determined **not to proceed** under an intentional rule, and the decision is recorded | Filtering out test transactions, skipping verified duplicates |
| **Quarantined** | `Q` | The record cannot be processed under the contract and quarantine info is **stored/confirmed** for investigation or reprocessing | Missing customer ID, invalid schema, unparseable value |
| **Published** | `P` | The output is **confirmed received/written** by the target system under the publication contract | Successful write to target table, broker ack for sent message |

Key distinctions to keep clear:

- **Successful read** differs from **read attempt**. If the source connection fails before receiving a record, record `read_error` or `fetch_failure`; do not increment `R`. If the full payload was received but fails parsing, the record may still belong in `R` and require `Q`, provided there is enough metadata to quarantine it.
- **Discarding** is an expected business decision. **Quarantining** is retaining evidence for correction, review, or reprocessing. Do not lump bad data into the discarded bucket just to make quality ratios look cleaner.
- **Queued for sending** does not mean **published**. For guaranteed outputs, increment `P` only after receiving a write confirmation/ack that satisfies the contract. Even a broker acknowledgment does not necessarily mean the final consumer succeeded.
- **Technical failures** such as connection drops, timeouts, or inability to write to quarantine require a `RETRY_PENDING`/`FAILED` state. They must not be counted as `Q` or `P` before the storage action is confirmed.
- **Attempt counts** and **unique record counts** mean different things. State clearly which unit each metric uses, especially under *at-least-once* delivery.

A malformed record may belong in quarantine; it should not simultaneously be counted as discarded just because it also does not appear in the output. Each input record should have **one final classification state** at any specific reconciliation checkpoint.

## 3. Designing Classification Rules Before Incrementing Counters

A simple rule set for sales transaction data:

| Condition | Decision | Illustrative Reason Code | Action |
| --- | --- | --- | --- |
| Test record not permitted in reports | Discard | `TEST_TRANSACTION` | Record `D`, store reason in audit log |
| Identified as duplicate by idempotency key | Discard or skip reprocessing per contract | `DUPLICATE_INPUT` | Do not republish; separate attempt vs. unique read metrics |
| Missing required customer identifier | Quarantine | `MISSING_CUSTOMER_ID` | Write to quarantine and confirm before incrementing `Q` |
| Unparseable amount or precision out of bounds | Quarantine | `INVALID_AMOUNT` | Retain sufficient evidence and reason for investigation |
| Valid data passing filters | Accept for further processing | `ACCEPTED` | Normalize, join, or aggregate; publish when output is ready |
| Transient failure writing to sink | Pending retry | `WRITE_RETRY_PENDING` | Keep unfinished state; bounded retry with idempotency |

Whether to **discard zero-amount records** or **treat negative amounts as errors** is a business decision depending on the data source. The example below assumes only *positive sales transactions* are accepted; zero amounts are filtered out, while malformed amounts or missing required IDs are quarantined. Do not apply this rule mechanically to refunds, ledger adjustments, or other data sources.

Each rule should be described with at least four fields: `ruleId`, `ruleVersion`, `disposition`, and `reasonCode`. A closed set of reason codes makes error-rate aggregation far more stable than grouping by arbitrary exception strings.

## 4. Reconciliation Formulas: Valid Only Under a Shared Unit

### 4.1. One-Input to At-Most-One-Output Pipelines

Suppose a pipeline has no fan-out, and each read record is classified into discarded, quarantined, published, or unfinished. When **counting consistently by unique input record**, at any point in time:

\[
R = D + Q + P + W
\]

Where `W` is the number of records in flight, retrying, awaiting confirmation, or in unresolved technical failure. Once a batch finishes completely, every record has a terminal state and none remain pending:

\[
R = D + Q + P \quad (W=0)
\]

For example, in a 1,000-record batch: 80 records discarded by policy, 15 quarantined, and 905 successfully published. Reconciliation `1,000 = 80 + 15 + 905` passes. However, if `R=1,000`, `D=80`, `Q=15`, `P=880`, then 25 records lack a terminal state; investigate pending, unacknowledged, or failed records rather than arbitrarily "fixing" a counter.

> The formula `R = D + Q + P + W` is a **reconciliation contract per input record in a one-to-one pipeline**; it does not apply directly to all joins, groupings, or retries. Counting message deliveries also differs from counting unique logical records.

### 4.2. Pipelines with `groupingBy`, Joins, Windows, or Fan-Out

In the DATA_PROCESSING module, a single input record can produce **zero, one, or many** outputs:

- 100 transactions read; 10 discarded, 5 quarantined, 85 accepted; `groupingBy(customerId)` produces **12 aggregated rows** published.
- A one-to-many `join` can turn 10 events into 30 output rows.
- Windowed aggregation can create new outputs, update existing ones, or replace old results.

In such cases, **separate the two counting systems**:

| Subject Counted | Example Metric Name | Meaning |
| --- | --- | --- |
| Accepted inputs read | `input_read_total` | Number of source records in the chosen unit |
| Discarded inputs | `input_discarded_total` | Number of records terminating in a discard rule |
| Quarantined inputs | `input_quarantined_total` | Number of records successfully saved to quarantine |
| Accepted inputs | `input_accepted_total` | Number of valid records entering downstream transforms |
| Published outputs | `output_published_total` | Number of **output units** confirmed by the sink |
| Pending inputs | `input_pending` | Number of records without a final decision in durable state |

In the 100-transaction example above, the **input** classification equation is `100 = 10 + 5 + 85`; the number of **published outputs** is `12`. Never compare `100 = 10 + 5 + 12`. You need lineage or grouping keys to explain how the 85 valid transactions contributed to the 12 outputs.

Distinguish `input_accepted_total` from **fully processed inputs**: if a valid input has not yet entered a window or reached emission time, its state or checkpoint must still be tracked. Reconciling inputs across different points in time requires clearly identifying which records have final decisions and which are still in flight.

## 5. Java 17 Example: Counting in a Batch Pipeline

The example below uses **Java Collections** and Java 17 records. Data is read from a `List<RawEvent>` representing a batch. Each record receives a classification decision, is written to an in-memory sink, and then increments the corresponding counter. The two `ArrayList` sinks are illustrative only, **not durable storage**, and cannot replace write acknowledgments from a DB or message broker.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;

public class DataQualityCounters {
    record RawEvent(
            String source, int partition, long offset,
            String customerId, String amountText, boolean permitted) {

        String key() {
            return source + "/" + partition + "/" + offset;
        }
    }

    record AcceptedEvent(String inputKey, String customerId,
                         BigDecimal amount) {}

    record QuarantineEntry(String inputKey, String reasonCode) {}

    enum Decision { DISCARD, QUARANTINE, PUBLISH }

    record Outcome(Decision decision, String reasonCode,
                   AcceptedEvent accepted) {

        static Outcome discard(String reason) {
            return new Outcome(Decision.DISCARD, reason, null);
        }

        static Outcome quarantine(String reason) {
            return new Outcome(Decision.QUARANTINE, reason, null);
        }

        static Outcome publish(AcceptedEvent accepted) {
            return new Outcome(Decision.PUBLISH, "ACCEPTED", accepted);
        }
    }

    static final class Counters {
        long read;
        long discarded;
        long quarantined;
        long published;

        long pending() {
            return read - discarded - quarantined - published;
        }
    }

    static Outcome classify(RawEvent raw) {
        if (!raw.permitted()) {
            return Outcome.discard("OUT_OF_SCOPE");
        }

        if (raw.customerId() == null || raw.customerId().isBlank()) {
            return Outcome.quarantine("MISSING_CUSTOMER_ID");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(raw.amountText().strip())
                .setScale(2, RoundingMode.UNNECESSARY);
        } catch (NullPointerException | NumberFormatException
                 | ArithmeticException e) {
            return Outcome.quarantine("INVALID_AMOUNT");
        }

        // Illustrative rule: process positive sales only.
        if (amount.signum() <= 0) {
            return Outcome.discard("NON_POSITIVE_SALE");
        }

        return Outcome.publish(new AcceptedEvent(
            raw.key(), raw.customerId(), amount));
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent("sales", 0, 101, "A", "125.50", true),
            new RawEvent("sales", 0, 102, "B", "0.00", true),
            new RawEvent("sales", 0, 103, "C", "oops", true),
            new RawEvent("sales", 0, 104, "D", "20.00", false),
            new RawEvent("sales", 0, 105, "", "9.00", true),
            new RawEvent("sales", 0, 106, "E", "7.005", true),
            new RawEvent("sales", 0, 107, "F", "40.00", true)
        );

        List<AcceptedEvent> publishedSink = new ArrayList<>();
        List<QuarantineEntry> quarantineSink = new ArrayList<>();
        Counters counters = new Counters();

        for (RawEvent raw : input) {
            // In this example, each List element is one unique
            // input record already read successfully.
            counters.read++;

            Outcome outcome = classify(raw);
            switch (outcome.decision()) {
                case DISCARD -> counters.discarded++;
                case QUARANTINE -> {
                    // Increment only after sink write succeeds.
                    quarantineSink.add(new QuarantineEntry(
                        raw.key(), outcome.reasonCode()));
                    counters.quarantined++;
                }
                case PUBLISH -> {
                    // add() here only simulates a sink write.
                    publishedSink.add(outcome.accepted());
                    counters.published++;
                }
            }
        }

        System.out.printf(
            "read=%d discarded=%d quarantined=%d "
                + "published=%d pending=%d%n",
            counters.read, counters.discarded, counters.quarantined,
            counters.published, counters.pending()
        );

        System.out.println("Published records = " + publishedSink.size());
        System.out.println("Quarantine records = " + quarantineSink.size());
    }
}
```

Expected output:

```text
read=7 discarded=2 quarantined=3 published=2 pending=0
Published records = 2
Quarantine records = 3
```

Here:
- Offsets `101` and `107` are published.
- Offset `102` is discarded because sales amount is zero; offset `104` is out of scope per the `permitted` flag.
- Offset `103` has an invalid number format, `105` lacks a customer ID, and `106` has more than two decimal places, so they are quarantined.
- `pending() == 0` because every record in the example reaches a terminal branch; when real sink writes fail, unfinished state must also be managed.

**Security and business note:** the `permitted` flag in this mock data only simulates policy. A real system must verify authorization from a trusted source, enforce read/write access control, and never rely on a self-reported client flag.

### 5.1. Why Not Use a Single `count` Variable for Everything?

The four metrics answer distinct questions:

- `read`: how many records did the system receive in the defined unit?
- `discarded`: how many records were dropped by rule, and **which rule**?
- `quarantined`: how many records were stored in quarantine for investigation/reprocessing?
- `published`: how many outputs were confirmed successful by the receiver?

Recording only `processed_count` mixes successes, skips, and data errors together; operators cannot explain discrepancies between source and sink.

### 5.2. Using the Java Stream API in Classification

To use the `Stream API`, you can express the **pure classification** step with `map`, followed by `collect(groupingBy(..., counting()))` to compute statistics for a complete batch. Using `classify` from above:

```java
import java.util.Map;
import java.util.stream.Collectors;

// Illustrated within a scope having List<RawEvent> input:
Map<Decision, Long> classifiedCounts = input.stream()
    .map(DataQualityCounters::classify)
    .collect(Collectors.groupingBy(
        Outcome::decision,
        Collectors.counting()
    ));
```

This snippet uses nested types from `DataQualityCounters`; when placed in an outer class, import or qualify type names accordingly. It counts **proposed** decisions without verifying sink write results. In a real system, **do not increment `published` or `quarantined` merely because `classify` returned that decision**. Those counters must reflect confirmed write operations under the contract.

When using `parallelStream()`, avoid classifying and incrementing shared `long` variables inside `forEach`, as that introduces race conditions. Use collectors for pure statistics, or safely update counters once sink operations finish. `LongAdder` works well for high-contention throughput metrics, but **does not replace a durable state ledger and atomic transactions**.

## 6. Quarantine Is a Managed Data Flow

**Quarantine** is not simply `catch (Exception) { ... }` and ignoring errors. To support investigation and reprocessing, a quarantined record should carry structured metadata:

| Field | Purpose |
| --- | --- |
| `inputRecordId` | Stable input key: source + partition + offset or record key |
| `sourceId`, `batchId` / `jobId` | Identifies origin and processing run |
| `eventTime`, `ingestTime` | Distinguishes occurrence time from receipt time |
| `schemaVersion`, `ruleVersion` | Identifies which contract checked the record |
| `reasonCode`, `ruleId` | Groups causes for statistical aggregation |
| `payloadReference` or controlled data | Enough info to fix or replay without leaking sensitive data |
| `quarantinedAt`, `retryCount`, `resolutionStatus` | Tracks lifecycle and remediation actions |

Example quarantine record:

```json
{
  "inputRecordId": "sales/0/103",
  "batchId": "sales-2026-11-29",
  "ruleId": "AMOUNT_FORMAT",
  "ruleVersion": "v3",
  "reasonCode": "INVALID_AMOUNT",
  "payloadReference": "protected-store://sales/0/103",
  "resolutionStatus": "OPEN"
}
```

`protected-store://...` here is an **illustrative value**, not a storage scheme to implement verbatim. The quarantine store must enforce access control, retention/deletion policies, appropriate encryption, and limits on what appears in logs. Do not put full PII or credentials into metric labels or alerts.

When fixing data and re-running:

1. Identify the original quarantined record, reason, and rule version.
2. Create a reprocessing run with its own `reprocessRunId` while **retaining the link** to the original `inputRecordId`.
3. Use idempotency keys to avoid duplicate publication if a previous attempt succeeded but lost its acknowledgment.
4. Record that the quarantined entry has been resolved while preserving history. **Do not silently subtract from the old run's `quarantined_total` counter**; that is a historical counter, not the count of currently open quarantined items.

Track both metrics: `quarantined_total` for occurrences over time, and `quarantine_open` for cases currently awaiting resolution.

## 7. Lineage Connects Inputs to Outputs for Reconciliation

Counts show **there is a discrepancy**, while lineage helps find **where the discrepancy came from**. Each operation must preserve the necessary links:

```mermaid
flowchart LR
    S1["Input sales/0/101"] --> T1["Normalize v3"]
    S2["Input sales/0/107"] --> T1
    T1 --> J["Join customer snapshot v8"]
    J --> G["Group by customer / window"]
    G --> O["Published aggregate key K"]
    E["Input sales/0/103"] --> Q["Quarantine INVALID_AMOUNT"]
```

An audit/lineage record may contain `runId`, `inputRecordId`, `sourceSnapshot`, `transformationVersion`, `referenceDatasetVersion`, `outputRecordId`, `sinkCommitId`, and the classification decision. This is the **required logical information**; whether it is implemented via audit tables, event logs, manifests, or a lineage system depends on architecture.

For example, when joining with customer data: if 5 valid input records lack a join match, do not assume they "vanished". Rules must specify: intentionally discarded, quarantined for missing reference, kept via `left join`, or awaiting late arrival. Recording `joinMatchStatus` or the corresponding reason makes row-count drops traceable.

For *windowing*, track `windowId`, `windowStart`, `windowEnd`, and late-event handling rules. If the system emits updates that replace prior aggregates, distinguish **the number of update publish events** from **the number of result records currently existing** in the sink.

## 8. Transactions, Retries, and Counter Accuracy

### 8.1. At-Least-Once Delivery Can Inflate Counters

In streaming or checkpointed batch processing, the same message may be redelivered after a consumer failure or lost ack. In that case:

```text
input_read_attempts_total = 1020
unique_input_records      = 1000
input_discarded            =   80
input_quarantined          =   15
input_published_once       =  905
```

This shows 1,020 **delivery attempts** for only 1,000 **unique logical records**. The 20 redeliveries must not be added to the unique-record reconciliation equation. Use `sourceId + partition + offset` as the key when the protocol guarantees stability and uniqueness within the counting scope; for sources where offsets can reset or snapshots can be replaced, include appropriate version identifiers.

A common mechanism is maintaining a state table or ledger keyed by `inputRecordId`:

```text
RECEIVED -> CLASSIFIED -> PUBLISH_PENDING -> PUBLISHED
                     \-> QUARANTINE_PENDING -> QUARANTINED
                     \-> DISCARDED
```

There is only one terminal decision per input within the same processing scope. A retry may append another **attempt** entry in technical logs, but does not create another published logical record if the target operation already succeeded.

### 8.2. Never Increment Counters Before Write Confirmation

An anti-pattern:

```java
publishedCounter.increment();
sink.write(record); // If this fails, the metric over-reports.
```

This illustration uses hypothetical method names. A semantically sounder order is:

```java
sink.write(record);           // Only upon success confirmation
publishedCounter.increment(); // record the published result.
```

Even with the second ordering, there is a **crash window**: the sink may finish writing, yet the process crashes before incrementing the metric. Therefore, for exact reconciliation, never treat in-memory counters as the source of truth. Options include:
- A durable state ledger keyed by idempotency key in the same database transaction as the target record.
- A transactional outbox when events must be published after a business write; note that downstream consumers still require idempotency.
- Checkpoints or versioned manifests to restore counts and reconcile after recovery.
- Comparing actual sink records against audit state when discrepancies appear.

You cannot guarantee *exactly-once* semantics merely by using `AtomicLong`, `LongAdder`, `CompletableFuture`, or multiple retries.

### 8.3. Counting Across Multiple Parallel Workers

When multiple workers process concurrently, metrics can be collected per worker and summed by `runId`, `partitionId`, and `windowId`. Concurrent counters assist **observability**, but metric updates and data mutations must be considered separately.

Specify clearly:
- Which key/partition range does each worker own? Can two workers process the same record concurrently?
- When is record state persisted so another worker can recover after failure?
- Does merging/grouping guarantee associativity without drops or double-counting?
- If an already published window is updated, do metrics count publication events or current active state?

When tracking throughput with Prometheus, use monotonic counters like `input_read_total`, `input_discarded_total`, `input_quarantined_total`, and `output_published_total` with bounded-value labels such as `pipeline`, `stage`, and `reason_code`. Do not put `recordId`, `requestId`, or every `customerId` into metric labels, as that causes **cardinality explosion**; trace individual records in dedicated logs/audit stores.

## 9. Verifying Quality with Rates and Discrepancies

Once the denominator is agreed upon, you can compute:

\[
\text{discardRate} = \frac{D}{R}, \qquad
\text{quarantineRate} = \frac{Q}{R}
\]

For a completed one-to-one pipeline sharing the same unit, `publishRate = P/R`. For pipelines with grouping or joins, **never divide published output rows by input rows** and call it a record success rate; instead, use the accepted-input rate or the ratio of successfully published outputs to expected outputs.

A summary report should show at least:

| Metric | Example | Interpretation |
| --- | ---: | --- |
| Inputs read | 100,000 | Per unique record in the batch |
| Discarded | 8,000 | Intentional discard policy |
| Quarantined | 1,500 | Needs investigation/reprocessing |
| Accepted | 90,500 | Valid inputs continuing into transforms |
| Pending | 0 | No unfinished input decisions remain |
| Published outputs | 12,400 | Aggregated rows after `groupingBy` |
| Quarantine rate | 1.5% | `1,500 / 100,000` |
| Discard rate | 8% | `8,000 / 100,000` |

The report should include the *cutoff* time, `runId`, source dataset, rule version, and snapshot timestamp. Querying source and sink at different points in time may show differences due to in-flight updates rather than an actual bug.

**Quality alerts** can trigger on sudden quarantine-rate spikes, pending counts exceeding thresholds, falling publish rates, growing quarantine backlogs, or new error codes. Thresholds depend on source characteristics and operational stage; no single threshold fits every pipeline.

## 10. Scaling Across Batch, Streaming, and Distributed Systems

### Finite Batch

- Pin data scope via `fileId`, `snapshotId`, `batchId`, time bounds, or manifest.
- Persist total input counts and terminal decisions; reconcile before marking a batch successful.
- If interrupted mid-run, record `PARTIAL` status and processed position; avoid declaring "batch succeeded" just because the read step finished.
- Java Collections and the Stream API can handle transformations/grouping when volume permits; count by batch and stage.

### Continuous Streaming

- Do not expect `R = D + Q + P` across the entire stream, as elements are always moving through stages.
- Reconcile by checkpointed partition/offset, event-time intervals, windows, or closed input sets.
- Track watermarks and late data; define how events dropped for lateness are classified.
- Use backpressure, bounded in-flight work, and retry/dead-letter policies to prevent unbounded backlogs.

### Distributed Processing

- Aggregate metrics across **non-overlapping** partitions or workers; avoid adding retries into logical record counts.
- Plan how classification state and checkpoints recover when partition ownership shifts between workers.
- Store lineage from `sourceId` and `inputRecordId` to `outputId`/sink to trace impact when a rule or reference dataset changes.
- Reconcile against a consistent snapshot or checkpoint; summing counters from workers at different points in time yields transient mismatches.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Incrementing `published` right upon calling an async write API | Retrying or failed records get counted as successful | Record only after appropriate ack, while maintaining durable audit |
| Taking `R - P` and calling all of them "failed records" | Mixes valid discards, quarantined items, and pending records | Classify by terminal state and reason |
| Applying `R = D + Q + P` after `groupingBy` | False discrepancy alerts because output rows do not equal input rows | Separate `input_accepted` and `output_published` |
| Counting redelivered messages after retry as new inputs | Skewed counts and quality ratios | Separate attempt count from unique count; use idempotency |
| Quarantining by logging and dropping payload | Cannot review or reprocess | Store protected record/reference and structured reason code |
| Updating `LongAdder` and treating it as a transaction | Crashes leave counters out of sync with actual data | State ledger, checkpoints, sink reconciliation |
| Sharing mutable collections inside `parallelStream` | Race conditions, unstable results | Thread-safe collectors or explicitly synchronized concurrency |
| Attaching `recordId` to every metric label | Unbounded growth in metric time series | Low-cardinality metric labels; detailed tracing in audit store |

## 12. Exercises and Verification Criteria

**Exercise 1 — One-to-one batch:** Starting from the Java 17 example, add `reason_code` grouping for discarded and quarantined records. Test missing customer IDs, invalid amounts, and out-of-scope transactions, then confirm `R = D + Q + P` when no records are pending.

**Exercise 2 — Safe retries:** Simulate a sink failure on an otherwise valid record. Leave it in a pending state; re-run without incrementing `P` twice if the sink already succeeded earlier. Build a simulated ledger keyed by input key to test idempotency.

**Exercise 3 — Grouping and lineage:** With 100 transactions, let `D=10`, `Q=5`, `A=85`, then group by customer into 12 published rows. Build a mapping table linking valid `inputRecordId` values to each `outputGroupId`, and explain why `100 = 10 + 5 + 12` does not hold.

**Exercise 4 — Streaming:** Simulate a source that can replay messages. Count delivery attempts separately from unique inputs by offset key; generate checkpoint-based statistics and simulate a worker restart. Verify that numbers still reconcile at committed checkpoints.

A satisfactory solution must specify **counting units, terminal states, recording points, retry policies, and lineage paths**. This allows a DATA_PROCESSING pipeline to clearly prove which data was read, discarded, quarantined, or published, while accounting for pending items and discrepancies from one-to-many transformations.
