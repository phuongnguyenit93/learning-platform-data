# ETL and ELT by Where Transformations Execute

> **Chapter:** Flow Design  
> **Module:** DATA_PROCESSING  
> **Objective:** Distinguish ETL and ELT by where transformations run; choose how to place normalization, filtering, mapping, joining, grouping, and aggregation; design batch, streaming, and distributed pipelines with verification, state management, load limits, and recovery mechanisms.

A payment processing system reads data from APIs, files, or event logs. Input data may contain product codes with extra whitespace, string-encoded amounts, duplicate deliveries, and unpaid transactions. The desired output is the total valid paid amount per product.

There are two ways to arrange the stages:

- **ETL (Extract – Transform – Load):** Extract data and **transform it before loading** processed data into the serving target system.
- **ELT (Extract – Load – Transform):** Extract data, **load it into the target system's raw/landing zone first**, then transform inside or near the target system to produce clean and result tables.

The primary distinction is **where transformations run relative to the data-loading boundary**. Both ETL and ELT can run in batch, near real time, or streaming. Both can also use Java, SQL, or distributed engines; language and tooling alone do not define the architecture name.

## 1. Visualizing the Two Processing Flows

~~~mermaid
flowchart TB
    subgraph ETL["ETL: transform before loading curated"]
        A["Source"] --> B["Extract"]
        B --> C["Transform in separate app/engine"]
        C --> D["Load curated tables into target"]
    end
    subgraph ELT["ELT: load raw then transform at target"]
        E["Source"] --> F["Extract"]
        F --> G["Load into raw/landing"]
        G --> H["Transform with SQL/engine at target"]
        H --> I["Curated / data marts"]
    end
~~~

In **ETL**, a Java worker, integration engine, or distributed processing system performs normalization, filtering, and aggregation before writing curated data to the target. ETL **can still retain a staging area or separate raw copy** for replays; nothing mandates deleting all raw data before loading.

In **ELT**, the raw/landing zone is loaded first and managed inside the target system, such as a warehouse or lakehouse. Business transformations run subsequently inside the target to build cleaned, fact, dimension, materialized view, or aggregate tables. ELT can still apply minimal transport/schema checks, encryption, or sensitive-data masking right at ingestion.

**A successful Load step does not automatically mean data is ready to serve.** In ELT, raw loading may finish while SQL transforms have not yet run or passed quality checks. In ETL, the transform job may finish while the final target write and publish step has not yet committed.

## 2. Role of Each Step

| Step | Primary Responsibility | Example |
| --- | --- | --- |
| Extract | Read source, capture snapshot or offset, record metadata | Day D file; log partition 0 from offset 100 to 199 |
| Transform | Normalize, validate, filter, cast types, deduplicate, join, group, and aggregate | Normalize SP1, parse 100.00 to BigDecimal |
| Load | Write to target table/zone via append, replace, merge, or upsert | Write `payments_clean` or `raw_payments` |
| Validate | Reconcile row counts, errors, duplicate keys, total amounts | Raw, accepted, replay, filtered, invalid counts |
| Publish | Mark data eligible for consumption | Finalized batch D version, results ready |

In ETL, the main Transform stage runs **before Loading into clean target tables**. In ELT, the initial Load populates raw/landing, followed by Transform at the target. Regardless of model, define **data states at each layer** and when results are published.

## 3. A Shared Dataset for Fair Comparison

Suppose each message represents a payment. Key **paymentId** uniquely identifies a payment; a replay carries the same paymentId. In this example there are no refunds, amounts are positive, and all share the same currency.

| Row | paymentId | Source productId | amountText | status | Handling |
| ---: | --- | --- | --- | --- | --- |
| 1 | P01 | " SP1 " | "100.00" | PAID | Valid after normalization |
| 2 | P02 | "SP1" | "50.00" | PAID | Valid |
| 3 | P03 | "SP2" | "80.00" | PAID | Valid |
| 4 | P01 | " SP1 " | "100.00" | PAID | Replay of row 1 |
| 5 | P04 | "SP2" | "40.00" | PENDING | Business filter |
| 6 | P05 | "SP2" | "not-a-number" | PAID | Amount format error |

After applying the exact same contract, expected results are:

| productId | Unique Valid Payments | Total Amount |
| --- | ---: | ---: |
| SP1 | 2 | 150.00 |
| SP2 | 1 | 80.00 |
| **Total** | **3** | **230.00** |

Row reconciliation: **6 input rows = 3 unique valid + 1 replay + 1 valid filtered + 1 data error**. Records excluded due to PENDING status must be tracked separately from malformed records.

This rule fits only when each paymentId represents a payment counted at most once with no adjustment events. If real-world models include refunds, chargebacks, update revisions, or multiple currencies, the contract must specify add/subtract rules, versioning, currency handling, and cutoffs before implementation.

## 4. Designing ETL with Java Collections and the Stream API

A typical ETL pipeline:

~~~mermaid
flowchart LR
    A["API / File / CDC"] --> B["Java ETL worker"]
    B --> C["Parse + validate"]
    C --> D["Filter + dedup"]
    D --> E["Join + group + reduce"]
    E --> F["Curated sink"]
    C --> G["Invalid/quarantine"]
    F --> H["Quality gate / publish"]
~~~

### 4.1. Java 17 Example Transforming Before Load

The program below illustrates the success path for five source-valid typed rows; malformed P05 from the table above must be caught and routed to quarantine in the read/validation layer of a production pipeline. The example avoids pretending that the Stream API automatically supplies a dead-letter queue or recovery.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class EtlPaymentDemo {
    record RawPayment(
        String paymentId, String productId, String amountText,
        String status) {}

    record Payment(
        String paymentId, String productId, BigDecimal amount) {}

    static Optional<Payment> normalize(RawPayment raw) {
        Objects.requireNonNull(raw);
        String id = Objects.requireNonNull(raw.paymentId()).trim();
        String product = Objects.requireNonNull(raw.productId()).trim();
        String status = Objects.requireNonNull(raw.status()).trim();

        if (id.isEmpty() || product.isEmpty()) {
            throw new IllegalArgumentException("Missing key");
        }
        if (!"PAID".equals(status)) {
            return Optional.empty();
        }

        BigDecimal amount = new BigDecimal(
            Objects.requireNonNull(raw.amountText()).trim()
        );
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Non-positive amount");
        }

        return Optional.of(new Payment(id, product, amount));
    }

    static List<Payment> transformBeforeLoad(List<RawPayment> source) {
        Map<String, Payment> unique = source.stream()
            .map(EtlPaymentDemo::normalize)
            .flatMap(Optional::stream)
            .collect(Collectors.toMap(
                Payment::paymentId,
                Function.identity(),
                (first, replay) -> {
                    if (!first.equals(replay)) {
                        throw new IllegalStateException(
                            "Conflicting paymentId: " + first.paymentId()
                        );
                    }
                    return first;
                },
                LinkedHashMap::new
            ));
        return List.copyOf(unique.values());
    }

    public static void main(String[] args) {
        List<RawPayment> raw = List.of(
            new RawPayment("P01", " SP1 ", "100.00", "PAID"),
            new RawPayment("P02", "SP1", "50.00", "PAID"),
            new RawPayment("P03", "SP2", "80.00", "PAID"),
            new RawPayment("P01", " SP1 ", "100.00", "PAID"),
            new RawPayment("P04", "SP2", "40.00", "PENDING")
        );

        // TRANSFORM: runs in the Java worker before the Load step.
        List<Payment> curated = transformBeforeLoad(raw);
        Map<String, BigDecimal> totals = curated.stream()
            .collect(Collectors.groupingBy(
                Payment::productId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, Payment::amount, BigDecimal::add
                )
            ));

        // Simulated LOAD; production must write idempotently/transactionally.
        System.out.println("Load payments: " + curated.size());
        System.out.println("Load totals: " + totals);
    }
}
~~~

Output:

~~~text
Load payments: 3
Load totals: {SP1=150.00, SP2=80.00}
~~~

**What makes this ETL?** The Java worker normalizes, filters, deduplicates, and aggregates **before writing curated data to the target system**. The Transform function can be written with Collections loops, Stream API, libraries, or a distributed engine; where it runs determines the model.

Important notes:

- **map and flatMap:** Converts `RawPayment` to `Payment`, excluding `PENDING` per business rules. Filtering does not automatically record reasons; production apps need separate classification.
- **toMap:** Deduplicates by `paymentId`; replayed payloads must match after normalization. If the same key has a different amount, raise a conflict rather than picking arbitrarily.
- **groupingBy and reducing:** Sums `BigDecimal` per product. Real monetary processing must standardize scale, rounding, and currency.
- **Quarantine:** If "not-a-number" appears, the example throws; production ETL must quarantine bad rows with source, row index, safe payload, and reason so valid data is not silently lost.
- **Load:** `println` merely simulates writing. The sink must support appropriate commit/merge/replace semantics so batch reruns do not duplicate results.

The Java Stream API processes a stream of elements provided to the program; it **does not automatically supply watermarks, checkpoints, backpressure, or exactly-once guarantees** like a streaming runtime.

### 4.2. When Is ETL Worth Considering?

- **Deliver only validated data to the target:** Suits targets with strict schemas or when sensitive data must be masked before entering the analytics store.
- **Specialized processing logic:** Java business libraries, calculations, or API integrations that are difficult or unsuitable to execute in warehouse SQL.
- **Targets with limited compute:** Serving/lookup targets that require pre-processed data rather than pushing raw records into them.
- **Compute isolation:** Control transform compute resources independently from user queries.

Costs to weigh include transform CPU/RAM, data transfer between engine and sink, intermediate state, and replayability when rules change. If raw/snapshots are not retained somewhere, ETL may have to re-query sources every time data is rebuilt.

## 5. Designing ELT with a Raw Zone and In-Target SQL

In ELT, ingestion lands records into the **raw/landing** layer of a warehouse or lakehouse. SQL or a target-side execution engine cleans data and computes metrics afterward.

~~~mermaid
flowchart LR
    A["API / File / CDC"] --> B["Ingest + metadata"]
    B --> C["Raw/landing"]
    C --> D["Validate + normalize SQL"]
    D --> E["Dedup + join"]
    E --> F["Aggregate / marts"]
    D --> G["Quarantine"]
    F --> H["Quality gate / publish"]
~~~

### 5.1. Raw Table Preserves Source Data Representation

~~~sql
CREATE TABLE raw_payment_events (
    ingestion_seq BIGINT,
    batch_id       VARCHAR(50),
    payment_id     VARCHAR(50),
    product_id     VARCHAR(50),
    amount_text    VARCHAR(50),
    status_text    VARCHAR(30)
);
~~~

Ingestion inserts all six rows from section 3 into raw. Amount fields remain strings; original data is retained under control so error root causes can be analyzed and data can be re-transformed when rules change.

**Illustrative SQL transform**, using `TRY_CAST`: depending on the DBMS, substitute the equivalent function such as `SAFE_CAST` or `TRY_TO_DECIMAL`. This is not strictly portable SQL across all engines.

~~~sql
WITH normalized AS (
    SELECT
        TRIM(payment_id)                 AS payment_id,
        TRIM(product_id)                 AS product_id,
        UPPER(TRIM(status_text))         AS status,
        TRY_CAST(TRIM(amount_text)
            AS DECIMAL(18,2))           AS amount,
        ingestion_seq
    FROM raw_payment_events
    WHERE batch_id = :batch_id
),
eligible AS (
    SELECT *
    FROM normalized
    WHERE payment_id IS NOT NULL AND payment_id <> ''
      AND product_id IS NOT NULL AND product_id <> ''
      AND status = 'PAID'
      AND amount > 0
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY payment_id
               ORDER BY ingestion_seq
           ) AS rn
    FROM eligible
)
SELECT
    product_id,
    COUNT(*) AS paid_count,
    SUM(amount) AS paid_total
FROM ranked
WHERE rn = 1
GROUP BY product_id
ORDER BY product_id;
~~~

With the full sample dataset ingested, query results are **SP1 = 150.00** and **SP2 = 80.00**. The business result matches ETL.

**Scope of the SQL example:** `ROW_NUMBER` only illustrates picking once per `paymentId`. Before publishing, a real pipeline must detect conflicts when two rows share `paymentId` with differing `productId`/`amount`/`status`; do not use "first row arrived" to mask conflicting data. Error row P05 must also be written to **quarantine** with the cast-failure reason rather than simply omitted from the query. Independent materialization, verification, and publication steps are needed after `SELECT`.

For safe reruns, use a staging table then **MERGE/UPSERT by key** or **atomic partition/batch replacement**; do not blindly `INSERT` another summary row on every run without defining how prior results are handled.

### 5.2. When Is ELT Worth Considering?

- **Multiple analyses over the same source:** Run different transformations from raw without re-calling source APIs or files.
- **Strong target compute engine:** Warehouses/lakehouses optimize scans, filters, joins, aggregations, and partition-based distribution.
- **Frequently changing transformations:** Raw data plus versioned rules allow rebuilding curated tables, provided retention is long enough and history is complete.
- **Analytics teams using SQL:** Transformations are easy to inspect via queries and clearly named intermediate tables.

Watch raw access permissions (since raw holds unvalidated or sensitive data), storage costs, transform queries competing with user queries, and latency between **raw-loaded** and **curated-published**.

## 6. Comparing Factors That Truly Change Architecture

| Criterion | ETL | ELT |
| --- | --- | --- |
| Transform location | Job/engine before curated load | Target/near-target engine after raw load |
| Initial data load | Writes processed data to target; may use staging | Loads raw into landing first |
| Reprocessability | Depends on raw/snapshots kept at source or staging | Can rebuild from raw retained inside target |
| Java support | Convenient for running Java libraries during transform | Java often handles ingestion/orchestration; transform can be SQL |
| Large joins and aggregations | Provision external resources; can incur network/shuffle | Leverages target engine/optimizer and co-located data |
| Blocking sensitive data before warehouse | Convenient when transforming before load | Requires securing landing or pre-ingest redaction |
| Key risks | Transform worker bottlenecks, partial loads | Raw misuse, slow transforms, compute contention |
| Cost | External compute, network, staging, and load | Raw storage, target compute, intermediate tables |
| Batch/streaming support | Both | Both if engine supports it |
| Result correctness | Determined by contracts, dedup, cutoff, and sink | Determined by the exact same conditions |

There is no rule that **ETL is always faster or ELT is always cheaper**. If a source has 100 million rows and you need only 1% of them, filtering early can cut network and warehouse load. If you need multiple different analyses over 100% of data, storing raw and using target compute may be more effective. Base decisions on actual measured workloads.

## 7. Choosing Placement per Operation, Not Necessarily One Pattern for the Whole Pipeline

A system can combine pre-load and post-load processing:

| Operation | Run Early, Before Raw Load, When… | Run After Raw Load, When… |
| --- | --- | --- |
| Transport parse | Schema/error control is needed before ingest | You want to keep source payloads for error analysis |
| Redaction | Sensitive data must never enter raw | Raw is a secured zone authorized for retention |
| Filtering | Unneeded or disallowed records must not transfer | You want to retain history for other reports |
| Dedup | Storage duplication must be limited or sink rejects duplicates | Target engine has keys/state to dedup and replay |
| Join | External APIs or Java business libraries are required | Dimensions already live in warehouse with strong join support |
| Aggregation | Target wants only compact summaries | Target optimizes GROUP BY, shuffles, and serves multiple metrics |
| Event-time window | A streaming processor sits upstream | Target has compatible stream queries or materialized views |
| Quality checks | Data must be rejected before entering sink | You want to separate raw and curated and store errors for fixes |

Example hybrid architecture:

~~~mermaid
flowchart LR
    A["Source events"] --> B["Ingest: schema + redaction"]
    B --> C["Protected raw"]
    C --> D["SQL normalize, dedup"]
    D --> E["Join + aggregate"]
    E --> F["Curated tables"]
    D --> G["Quarantine"]
    E --> H["Validate / publish"]
    H --> F
~~~

Redaction runs before raw, while grouping/aggregation run inside the target engine. Naming the pattern matters less than **specifying where each stage executes**, because placement determines permissions, bandwidth, CPU, state, and recovery.

## 8. Shared Data Contracts for Both ETL and ELT

| Contract Component | Questions to Answer |
| --- | --- |
| Source and snapshot | Which file, batchId, offset, or transaction sequence belongs to the run? |
| Schema | Field names, types, version, units, and missing-field policy? |
| Normalization | Trim/case-fold product IDs? How are amounts parsed and rounded? |
| Keys | Is `paymentId` or `orderId` used for deduplication? |
| Filtering | How are PENDING, FAILED, and REFUNDED handled? |
| Joins | When dimensions change, use current value or value at event time? |
| Aggregation | By which key/window; single currency or multiple currencies? |
| Time | Event time, processing time, timezone, cutoff, allowed lateness? |
| Publication | When are results provisional vs. final, and are corrections supported? |
| Replay | Does rerunning double effects at the sink? |
| Observability | Error/duplicate/filtered counts, latency, reconciliation deltas, and publish status? |

**Semantic drift example:** Source adds status `PARTIALLY_REFUNDED` while the schema type remains string. Legacy code may run without errors, yet revenue reports silently become wrong. Version business rules, not only technical schemas.

**Reference drift example:** A product changes category at 10:00. Joining a 09:00 transaction against the current catalog at 11:00 can shift reporting groups. The contract must specify **current join** versus **temporal/as-of join by occurrence time**. This applies equally to ETL and ELT.

## 9. Batch: Pinning a Bounded Dataset

For batch processing, minimal design requires:

1. **Pin input:** record snapshot, checksum or offset range, reference data version, and cutoff timestamp.
2. **Classify:** separate accepted, filtered, duplicate, invalid, and conflict rows under non-overlapping rules.
3. **Transform:** run normalize → filter → deduplicate → join → group → aggregate.
4. **Validate:** reconcile row counts and total amounts; check nulls, unknown keys, and group counts.
5. **Load/Publish:** write to staging then atomically commit/replace a batch by key; never expose half-written outputs to readers.
6. **Replay:** identical inputs and `ruleVersion` must yield identical results; never add a second time.

In **batch ETL**, Transform and most validation live in an external job before loading curated tables. In **batch ELT**, raw loads into the target environment first, then SQL/engine at the target runs Transform and builds curated tables.

If a job writes 90% of output and fails, batch status must stay incomplete; subsequent runs need an **idempotent** replacement or completion mechanism. Rerunning an unconditional `INSERT` of summary amounts can erroneously inflate reported totals.

## 10. Streaming: ETL/ELT Still Require State, Time, and Error Handling

A continuous stream can use ETL or ELT:

- **Streaming ETL:** Event → streaming processor cleans, joins, windows, manages state → curated sink.
- **Streaming ELT:** Event → append raw → target engine runs stream transforms / materialized views → curated.
- **Hybrid:** Pre-raw checks/redaction, retain raw, and run multiple metric transforms inside or outside the target.

### 10.1. Event Time and Windows

A payment occurs at **09:04:50** yet arrives at the pipeline at **09:06:10**. When reporting by **5-minute event-time windows**, it belongs to **[09:00, 09:05)**, not the ingestion-hour window.

Essential concepts:

- **Event time:** when the business event occurred, used for window assignment per contract.
- **Processing time:** when the worker actually processes it; affected by network, queues, and load.
- **Watermark:** event-time progress signal used to trigger/close windows per policy; does not prove the source has emitted every event.
- **Allowed lateness:** accepted event delay; determines whether provisional results are updated, corrections emitted, or events excluded from closed windows.
- **State TTL:** retention time for dedup, join, and window update state; setting it too short breaks replays or late events.

In ETL, the upstream streaming processor manages state/windows before the sink. In ELT, the target system requires an engine supporting equivalent semantics. Both must clearly distinguish **provisional results** from **finalized results**.

### 10.2. Distribution and Deduplication

- **Deduplicating by paymentId:** records with the same key must be compared consistently, such as via partitioning by `paymentId` or a shared state store.
- **Aggregating by productId:** after deduplication, a repartition/shuffle by product key may be required.
- **Temporal joins:** use dimension versions effective at event time if business requires it, avoiding accidental joins against current tables.
- **Partial aggregation:** merge per-partition sums/counts when operations and precision policies allow; never assume all transformations are commutative/associative.
- **Rebalance/restart:** state, read offsets, and outputs must recover consistently without data loss or duplication.

### 10.3. Backpressure and Lag

If inputs hit 20,000 events/sec while the sink handles 5,000, pending work grows unless throttled. **Backpressure** lets slower downstream stages signal upstream to slow down or pause when overloaded. It protects memory, though output latency may rise.

| Layout | Typical Bottleneck | Metrics to Watch |
| --- | --- | --- |
| Streaming ETL | Java transform CPU, API enrichment, sink | Queue depth, transform latency, sink throughput |
| Streaming ELT | Raw ingestion, target query/materialization | Raw-to-curated lag, compute contention, checkpoints |
| Batch ETL | Large parses/joins, RAM, load network | Peak memory, throughput, batch runtime |
| Batch ELT | Scans, shuffles, warehouse compute | Query latency, bytes scanned, spill, storage cost |

Measure **ingest lag** and **transform/publish lag** separately. Completed raw loading does not prove dashboards have fresh data.

## 11. Designing Recovery at Exact Commit Boundaries

| Incident | ETL Behavior | ELT Behavior |
| --- | --- | --- |
| Malformed record | Quarantine before loading curated | Raw may still keep it; quarantine during transform |
| Transient source failure | Retry with safe offset/cursor | Retry ingestion with idempotent key |
| Worker/query crash mid-batch | Rebuild from snapshot, never publish partial output | Rerun transform from raw over same snapshot |
| Sink stops after partial write | Staging + atomic publish / upsert | Merge, transaction, or partition replace |
| Replayed event | Dedup and idempotent write | Dedup when building curated and idempotent write |
| Rule change | Rerun from source or retained staging | Rebuild curated from retained raw |
| Missing join reference | Handle error or wait for data | Retain raw, reprocess once dimension is valid |

**Note on exactly-once:** Enabling checkpoints in a worker does not by itself guarantee one-time output effects. If a system adds to a sum then crashes before acknowledging offsets, replays can add again. Coordinate source, state, sink, and idempotent keys/transactions across the declared boundary.

Useful implementation practices:

1. Record read progress and transform version.
2. Separate unrecoverable data errors from transient retryable errors.
3. Write sinks via keyed upsert/merge or atomic batch replacement.
4. Reconcile after replays; never treat job exit code 0 as sufficient proof.
5. Maintain rebuild paths from source, retained raw/snapshots, or changelogs matching retention.

## 12. Architecture Selection Framework

| Prominent Condition | Direction to Evaluate | Evidence to Gather |
| --- | --- | --- |
| Sensitive data forbidden in landing | Pre-processing/redaction before raw load | Audit actual data written to raw |
| Multiple teams re-transform data | ELT with retained raw | Retention, lineage, access controls, rebuild duration |
| Target has strong SQL compute | ELT for joins/aggregations | Benchmark queries at representative load |
| Java holds specialized business logic | ETL or hybrid architecture | Correctness and rerun behavior by `ruleVersion` |
| Target supports curated schemas only | ETL | Pre-load validation checks |
| Continuous event stream | Streaming ETL, streaming ELT, or hybrid | State, watermark, checkpoint, sink, and backpressure |
| BI competes with transform compute | External ETL or separate compute for ELT | Latency and cost at peak hours |
| Exact accounting figures required | Either, if contract guarantees are met | Dedup, refund rules, cutoffs, and reconciliation |

**Scenario A — Operational serving target:** Target expects a clean schema with minimal compute. Java ETL performing normalize, validate, and mask before load is straightforward.

**Scenario B — Centralized analytics warehouse:** Multiple departments query one event source with varying joins. ELT with access-controlled raw, cleaned tables, and data marts supports evolving logic over shared data.

**Scenario C — Real-time alerts and finalized reports:** Streaming ETL computes fast metrics and emits provisional outputs. Raw data simultaneously lands in a lakehouse for ELT reconciliation. This is a hybrid design; clearly publish differences between provisional and final outputs.

## 13. Verification Suite Independent of ETL vs. ELT Choice

The same input dataset must be used to compare outputs across both approaches:

| Check | Input | Expected Result |
| --- | --- | --- |
| Normalization | Product ID with whitespace | Code `SP1` |
| Parsing | Amount "100.00" | Decimal/BigDecimal value `100.00` |
| Business filter | P04 with status PENDING | Counted in filtered, excluded from paid total |
| Corrupted data | P05 with amount "not-a-number" | Logged/quarantined, excluded from aggregate |
| Deduplication | P01 appearing twice identically | Only one P01 counted |
| Conflict | P01 appearing with different amount | Flag conflict, never choose arbitrarily |
| Aggregation | P01, P02, P03 | SP1=150.00, SP2=80.00 |
| Batch rerun | Same snapshot run twice | Does not double amounts |
| Late event | Occurred 09:04, received 09:06 | Placed in right event-time window |
| Crash/retry | Write sink before offset ack | Final result not duplicated |
| Distributed | Single worker vs. multiple workers | Equivalent results under same contract |

Row-count invariants must be defined over **mutually exclusive groups**:

\[
N_{\mathrm{raw}} =
N_{\mathrm{accepted\ unique}} +
N_{\mathrm{replay}} +
N_{\mathrm{filtered}} +
N_{\mathrm{invalid}}
\]

In the example: **6 = 3 + 1 + 1 + 1**. If conflicts occur, add a conflict group and define classification precedence so one row is never counted twice.

Reconciling amounts in the same currency unit:

\[
\sum_{\mathrm{product}} \mathrm{paidTotal(product)}
=
\sum_{\mathrm{unique\ valid\ PAID\ payment}} \mathrm{amount}
\]

Group totals can be compared directly only when sharing currency, refund policies, reference data, and cutoffs. With multiple currencies, group by currency or convert using contracted rates and timestamps.

## 14. Practice Exercises from Simple to Fault-Tolerant

### Exercise 1 — Draw and Explain Transform Placement

Draw a Java ETL flow building curated data before loading a database, and an ELT flow loading raw first then transforming in SQL. Show where error records go, where quality checks run, and when data is published.

**Pass criteria:** Able to identify ETL vs. ELT by where transformations happen, not by guessing from tool names.

### Exercise 2 — Complete the Java ETL

Add P05 to the input set and fix the code so one invalid record does not fail valid ones. Design output groups for accepted, filtered, invalid, duplicates, and conflicts; persist error details, then compute totals.

**Pass criteria:** Reconciles all six rows, SP1=150.00, SP2=80.00; conflicting records are not ignored.

### Exercise 3 — Complete the ELT SQL

Load all six rows into raw. Write queries or jobs to classify invalid/filtered records and detect duplicate conflicts before summing totals. Materialize via `MERGE` or batch replacement and run twice.

**Pass criteria:** Second run does not inflate results, error table retains P05, and ETL/ELT totals match.

### Exercise 4 — Joins, Event Time, and Corrections

Add a time-effective product dimension. Send a payment with `eventTime` 09:04 arriving after 09:06 and change the dimension after 09:05. Require totals per 5-minute event-time window using the catalog valid at payment time.

**Pass criteria:** Identifies needed temporal join, target window, allowed lateness duration, and correction mechanism for late arrivals.

### Exercise 5 — High Load and Failures

Simulate a slow sink, input surge, and worker crash after partial writes. Design backpressure, checkpoint/replay, and an idempotent sink; compare final results against a golden batch.

**Pass criteria:** Zero lost or double-counted valid events after retries, with lag, state size, error, and reconciliation metrics.

## 15. Pre-Production Checklist

- [ ] Clearly identified sources, staging/raw, cleaned, curated, and serving layers.
- [ ] Explicitly specified whether each Transform runs **before or after raw/curated load**, and which engine owns it.
- [ ] Defined keys, schemas, `ruleVersion`, units, and error, filter, and duplicate policies.
- [ ] Defined temporal join, window, and watermark/allowed-lateness policies for event streams.
- [ ] Defined raw retention/deletion policies aligned with permissions, retention, and sensitive data rules.
- [ ] Provided quarantine outputs and error classification reporting.
- [ ] Established explicit commit/publish boundaries where retries/replays do not duplicate results.
- [ ] Measured ingest lag, transform lag, publish lag, CPU, RAM, shuffle, and storage cost separately.
- [ ] Built expected-output fixtures reconciled across both ETL and ELT.
- [ ] Tested sink failures, late events, duplicate records, and load shifts.
- [ ] Published tables include batch/cutoff metadata and provisional/final status per contract.

**Conclusion:** ETL and ELT differ primarily in **where and when transformations run relative to the data-loading step**. In `DATA_PROCESSING`, place normalization, filtering, transformation, joining, grouping, and aggregation where they fit data access rules, compute resources, and query needs. Whether using Java Collections/Stream API, batch, streaming, or distributed processing, output quality still depends on data contracts, deduplication, state, windows, backpressure, recovery, and verification.
