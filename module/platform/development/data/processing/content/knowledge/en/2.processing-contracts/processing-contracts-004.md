# Identifying the Authoritative Source Data and Scope of Responsibility

> **Chapter:** Processing Contracts  
> **Module:** DATA_PROCESSING — Designing data pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authoritative source data** (source of truth), raw landing data, normalized/canonical data, and derived data.
2. Identify **which source has authority over each business fact**, at what point in time, and within what scope; resolve conflicts when multiple sources provide contradicting values.
3. Write an **input and output contract** for a pipeline, covering schema, keys, event semantics, time, quality, versioning, and exception handling.
4. Allocate responsibilities across data producers, ingestion, normalization/transformation/join/aggregation steps, sinks, and operations.
5. Design **idempotency, updates, replay, lineage, and reconciliation** rules so data stays accurate when moving from Java Collections/Stream API to batch, micro-batch, or distributed stream processing.

## 2. Why Identify the Authoritative Source Before Writing Code?

Suppose an e-commerce platform has three systems holding payment information:

- **Internal Payment Ledger** records confirmed payment captures, adjustment revisions, and refunds.
- **Order Service** stores order status and shopping cart value.
- **Analytics Warehouse** stores daily aggregated amounts for dashboards.

Business requirement: **“Compute total successful payment amount by account and transaction occurrence minute.”**

If the pipeline reads `totalAmount` from the Order Service instead of captured amounts from the Payment Ledger, it may include unpaid orders, partial payments, or adjusted transactions. If it reads pre-aggregated tables from the Analytics Warehouse and re-aggregates them, data may be stale or double-counted. Joining the latest status from one system with an older amount from another can also produce inconsistent results.

The key point: **the pipeline must know which system has authority to confirm each fact**, rather than picking a source by matching field names or whichever database is easiest to query.

### 2.1. Frequently Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Authoritative source** | The source responsible for confirming correctness of a fact within a defined scope | Payment Ledger decides captured amounts and adjustment revisions |
| **System of record** | The system managing a business entity and its update lifecycle | Order Service manages orders; Payment Ledger manages payment entries |
| **Raw/landing data** | Copy of data as received, preserving source metadata and traceability | Kafka message or CDC record stored in a raw zone |
| **Canonical data** | Unified representation of types, field names, units, and semantics | `CapturedPayment` with `amountVnd`, `occurredAt`, `revision` |
| **Derived data** | Results of filtering, joining, computing, or aggregating other data | Revenue by account and minute |
| **Materialized view/cache** | Copied or precomputed data for fast reads | Dashboard cache refreshed periodically |

A record can be the **system of record for one entity** while serving only as a **reference copy for another attribute**. Therefore, never declare an entire database the source of truth for *every* field across the domain. The right precision for a contract is **entity, field, state, effective time, and business scope**.

### 2.2. Field-Level Authority

For the requirement above, we can build an authority table:

| Fact | Authoritative source | Semantics | On conflict |
| --- | --- | --- | --- |
| `paymentId`, `capturedAmountVnd` | Payment Ledger | Payment identity and captured amount | Prefer valid Ledger record; investigate same-key value mismatches |
| `paymentStatus`, `revision` | Payment Ledger | Transaction status and revision | Apply valid revision per committed ordering |
| `occurredAt` | Payment Ledger | Business time when capture was recorded | Never replace with consumer ingestion time |
| `accountId` tied to payment | Payment Ledger, per Ledger contract | Account credited with the payment | Reconcile mapping if different from Order Service |
| `orderId` and order details | Order Service | Reference key, product type, placed order | Join by key and appropriate data version |
| Current customer name/segment | Customer Service | Current customer attributes | Explicitly decide current-state vs. historical join |
| Per-minute total amount | Aggregation pipeline | Derived result from selected transaction revisions | Recomputable; never treat cache as original business source |

**Note:** This is an **illustrative contract for learning**, not an assertion that every company has a Payment Ledger or defines “successful capture” identically. If the business requires “settled revenue”, “net revenue after refunds”, or “order booking value”, sources and formulas must be finalized with the business owner.

## 3. Pipeline Scope of Responsibility

In DATA_PROCESSING, a pipeline can normalize, filter, transform, group, join, and aggregate. However, **having permission to transform data does not mean having authority to invent business truth**.

Separate boundaries along the data path:

~~~mermaid
flowchart LR
    P["Source system\nconfirms events"] --> I["Ingestion\nreceives and stores raw"]
    I --> V["Validation & normalization\nchecks contract"]
    V --> D["Dedup & versioning\nidentifies events/revisions"]
    D --> J["Enrichment/Join\nreferences per rules"]
    J --> A["Aggregation\napplies windows and state"]
    A --> O["Serving/Sink\nidempotent writes"]
    V --> Q["Quarantine\ninvalid records + reasons"]
    A --> R["Reconciliation\naudit and backfill"]
    O --> R
~~~

Each arrow represents a **handoff contract**: what conditions the data satisfies, who owns the next step, and what metadata must be preserved for lineage and reprocessing.

| Component / role | Primary responsibility | Must not do unilaterally |
| --- | --- | --- |
| **Business owner** | Approves KPI definitions, valid statuses, adjustments, and acceptable tolerances | Change “captured” to “ordered” simply because order data is available |
| **Source systems & data owners** | Accuracy of original facts, record identity, schema, versioning, change notices | Silently alter field meanings without notifying downstream |
| **Ingestion / connector** | Receives data, persists raw copy/metadata, offsets or cursors, retries, replayability | Misinterpret events or arbitrarily “fix” amounts |
| **Validation / normalization** | Checks required fields, controlled type parsing, normalizes names, units, time; quarantines errors | Guess missing monetary amounts or identity keys |
| **Dedup / versioning** | Distinguishes redeliveries from valid updates; applies keys and revision ordering | Drop all events sharing a `paymentId` if they are legitimate updates |
| **Enrichment / join** | Matches keys, checks completeness, applies snapshot/as-of join rules | Treat joined reference attributes as overriding authoritative fields |
| **Aggregation / state** | Computes windows, aggregates, reflects adjustments, handles late data | Close windows by processing time when event time is required |
| **Sink / serving layer** | Writes exact keys, idempotency, versioning, availability, and access control | Double-count figures on restart/replay |
| **Operations / reliability** | Monitors lag, error rates, backpressure, checkpoints, recovery, and reconciliation | Declare results “correct” solely because a job succeeded green |

In smaller organizations, one team may wear several hats. What matters is that **every decision has a clear owner**: who approves source selection, who signs off on schema changes, who resolves discrepancies, and who authorizes historical backfills.

## 4. What Must a Processing Contract Describe?

A usable contract answers **what to read, what to trust, how to transform, what to write, when, and what to do when things fail**.

### 4.1. Contract Checklist Categories

| Category | Details to specify | Example |
| --- | --- | --- |
| **Business purpose** | Metric, formula, inclusion/exclusion cases | Total captured payment amount; refunds tracked separately |
| **Source and authority** | System name, dataset/topic, owner, field level | Payment Ledger, `PaymentCaptured` events |
| **Scope** | Environment, tenant, region, filter conditions | Only VND transactions for tenant X |
| **Schema** | Fields, types, nullability, units, enums, version | `amountVnd: long`, positive, non-null |
| **Identity** | Business key, event ID, revision, duplicate detection | `eventId` for delivery; `paymentId+revision` for versions |
| **Time semantics** | `eventTime`, timezone, processing time, windows, late data | UTC, windows `[t, t+1 minute)` |
| **Quality & exceptions** | Validation rules, error thresholds, quarantine, retry | Missing `paymentId` → quarantine; network error → retry |
| **Transforms & joins** | Cleaning rules, lookup tables, snapshots, cardinality | One-to-one `orderId` join at event time |
| **Consistency** | Upsert/delete, updates, checkpoints, replay, idempotency | Latest valid revision per payment |
| **Output** | Target key, schema, publish schedule, updates/corrections | `(accountId, minuteStart) → amountVnd` |
| **Operations** | Freshness, SLA/SLO, retention, backfill, alerting | Alert when lag exceeds agreed threshold |
| **Lineage & protection** | Lineage, audit, owner, permissions, sensitive data | Trace target rows back to source events |

Data type specification is only **one part** of a contract. Two systems both having `amount: long` can still mean different things: order amount, captured amount, net-of-discount amount, or refunded amount.

### 4.2. Illustrative Contract Example

This is a **business specification example** inside the documentation, not lesson metadata or mandatory configuration for any specific framework.

~~~yaml
contract: captured-payments-v1
owner:
  business: payment-operations
  producer: payment-ledger
  consumer: data-processing
source:
  kind: event-log
  name: ledger.payment-captured
  authority:
    - paymentId
    - accountId
    - capturedAmountVnd
    - occurredAt
    - revision
  delivery: at-least-once
  ordering: per-paymentId-when-supported
schema:
  eventId: {type: string, required: true}
  paymentId: {type: string, required: true}
  accountId: {type: string, required: true}
  revision: {type: integer, required: true, minimum: 1}
  capturedAmountVnd: {type: integer, required: true, minimum: 1}
  currency: {type: string, const: VND}
  occurredAt: {type: instant, required: true, timezone: UTC}
  schemaVersion: {type: integer, const: 1}
processing:
  dedupDeliveryKey: eventId
  businessVersionKey: [paymentId, revision]
  latestRevisionPolicy: highest-valid-revision
  eventTimeField: occurredAt
  window: tumbling-1-minute-UTC
  lateEvents: reconcile-or-republish-per-policy
output:
  name: account-captured-amount-by-minute
  key: [accountId, minuteStartUtc]
  writeMode: versioned-upsert
exceptions:
  malformedRecord: quarantine-with-reason
  conflictingSameRevision: quarantine-and-alert
  transientSinkFailure: bounded-retry
checks:
  - per-payment-only-latest-valid-revision-counted
  - reconciliation-with-ledger-by-period
~~~

Fields like `ordering`, `lateEvents`, and checkpoint mechanics must be **verified against the actual infrastructure**. This example assigns no numeric SLAs; you cannot claim “real-time” merely because the source is an event log. In implementation, add agreed numbers for max latency, allowable error rate, and data retention.

### 4.3. Key Identity: Event ID vs. Entity ID

Suppose Payment Ledger emits:

| `eventId` | `paymentId` | `revision` | `capturedAmountVnd` | Meaning |
| --- | --- | ---: | ---: | --- |
| EVT-101 | PAY-01 | 1 | 100000 | Initial capture |
| EVT-102 | PAY-02 | 1 | 200000 | Initial capture |
| EVT-102 | PAY-02 | 1 | 200000 | Same event redelivered |
| EVT-103 | PAY-02 | 2 | 180000 | Adjustment to payment PAY-02 |
| EVT-104 | PAY-03 | 1 | 50000 | Another capture |

**Important rules:**

- Two records with the same `eventId` and identical content: **redelivery**, process once.
- Two records with the same `paymentId` but different `revision`: **versions of the same payment**; do not drop the adjustment.
- Two records with the same `(paymentId, revision)` but different amounts: **data conflict**; never pick one arbitrarily as truth.
- `revision`s may arrive out of order; **arrival order** does not equal **latest version**.

In this example, the final-state sum for PAY-01, PAY-02, and PAY-03 is:

~~~text
100000 + 180000 + 50000 = 330000 VND
~~~

If you deduplicate only by `paymentId` keeping the first seen, PAY-02 stays 200000 VND. If you deduplicate only by `eventId` and sum all events, PAY-02 counts both revision 1 and revision 2: 200000 + 180000. Both are wrong for **total amount of the current state**.

Conversely, if the source emits **delta events** rather than current-amount snapshots, summing values can be valid. The contract must specify whether events carry **replacement state (snapshot/upsert)** or **incremental change (delta)**; never infer this from field names.

## 5. Java Example: Separating Source Data, Normalization, and Aggregation

The Java 17 code below simulates a **bounded batch** received from the Ledger, including redeliveries and adjustments. It illustrates responsibility boundaries: raw data remains intact, normalization checks the contract, latest-revision selection resolves versions, and aggregation sums by key.

In this example, all captures belong to the same reporting cutoff; the code selects the latest revision before aggregating. A real streaming pipeline also needs durable state, checkpoints, late-event policies, and handling when an update moves `accountId` or `occurredAt` to a different window.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

public class SourceContractExample {
    // Raw data from source: still strings, not yet validated.
    record RawPayment(
        String eventId,
        String paymentId,
        String accountId,
        String revision,
        String amountVnd,
        String occurredAt,
        String currency
    ) {}

    // Canonical data after contract validation.
    record Payment(
        String eventId,
        String paymentId,
        String accountId,
        int revision,
        long amountVnd,
        Instant occurredAt
    ) {}

    record WindowKey(String accountId, Instant minuteStartUtc) {}

    static String required(String name, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    static Payment normalize(RawPayment raw) {
        required("eventId", raw.eventId());
        required("paymentId", raw.paymentId());
        required("accountId", raw.accountId());
        if (!"VND".equals(raw.currency())) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        int revision = Integer.parseInt(required("revision", raw.revision()));
        long amount = Long.parseLong(required("amountVnd", raw.amountVnd()));
        Instant occurredAt = Instant.parse(required("occurredAt", raw.occurredAt()));

        if (revision < 1 || amount <= 0) {
            throw new IllegalArgumentException("Invalid revision or amount");
        }
        return new Payment(
            raw.eventId(), raw.paymentId(), raw.accountId(),
            revision, amount, occurredAt
        );
    }

    static Payment selectLatest(Payment left, Payment right) {
        if (left.revision() == right.revision()) {
            // Same revision must reflect the same business state.
            if (!Objects.equals(left.accountId(), right.accountId())
                    || left.amountVnd() != right.amountVnd()
                    || !left.occurredAt().equals(right.occurredAt())) {
                throw new IllegalStateException(
                    "Conflicting revision for " + left.paymentId()
                );
            }
            return left;
        }
        return left.revision() > right.revision() ? left : right;
    }

    public static void main(String[] args) {
        List<RawPayment> raw = List.of(
            new RawPayment("EVT-101", "PAY-01", "A", "1",
                "100000", "2026-11-29T10:00:05Z", "VND"),
            new RawPayment("EVT-102", "PAY-02", "A", "1",
                "200000", "2026-11-29T10:00:40Z", "VND"),
            new RawPayment("EVT-102", "PAY-02", "A", "1",
                "200000", "2026-11-29T10:00:40Z", "VND"),
            new RawPayment("EVT-103", "PAY-02", "A", "2",
                "180000", "2026-11-29T10:00:40Z", "VND"),
            new RawPayment("EVT-104", "PAY-03", "A", "1",
                "50000", "2026-11-29T10:01:10Z", "VND")
        );

        // Production pipelines should quarantine invalid records instead of failing the whole job.
        List<Payment> canonical = raw.stream()
            .map(SourceContractExample::normalize)
            .toList();

        // Merge revisions by paymentId: retries and revisions are not confused.
        Map<String, Payment> latestByPayment = canonical.stream()
            .collect(Collectors.toMap(
                Payment::paymentId,
                Function.identity(),
                SourceContractExample::selectLatest
            ));

        Map<WindowKey, Long> totals = latestByPayment.values().stream()
            .collect(Collectors.groupingBy(
                p -> new WindowKey(
                    p.accountId(),
                    p.occurredAt().truncatedTo(ChronoUnit.MINUTES)
                ),
                Collectors.summingLong(Payment::amountVnd)
            ));

        totals.entrySet().stream()
            .sorted(Comparator.comparing(e -> e.getKey().minuteStartUtc()))
            .forEach(e -> System.out.printf(
                "%s | %s | %d VND%n",
                e.getKey().accountId(),
                e.getKey().minuteStartUtc(),
                e.getValue()
            ));
    }
}
~~~

Expected output:

~~~text
A | 2026-11-29T10:00:00Z | 280000 VND
A | 2026-11-29T10:01:00Z | 50000 VND
~~~

Reconciliation: PAY-01 = 100000 VND; PAY-02 revision 2 = 180000 VND; PAY-03 = 50000 VND.

### 5.1. Distinguishing a Learning Example from Production Design

- `java.util.stream.Stream` here is the **in-JVM collection Stream API**; it does not provide an event log, watermarks, a state backend, or distributed streaming exactly-once guarantees.
- `normalize` **throws an exception** on malformed data to keep the example short and readable. Real pipelines should write invalid records with source name, `eventId`, reason, and receipt time to a **quarantine/dead-letter queue**, governed by contract-approved error thresholds.
- The code picks the highest revision per `paymentId` and assumes each event is a **full snapshot of the payment's state**. If an update moves a payment to a different minute or account, streaming must **retract the old key's contribution and apply the new one** or recompute affected windows.
- The example does not model **refunds, cancellations, chargebacks, exchange-rate shifts, or multi-currency payments**. Those require dedicated events and formulas; never coerce negative numbers into a “captured amount”.
- `long` suffices for the example scope but can **overflow when aggregating large volumes**. Production systems must guard against overflow (e.g., `Math.addExact`, `BigInteger`, or exact decimal types per the contract).
- `Instant.parse` expects an accepted ISO-8601 instant format. Sources using local time zones must convert using **approved rules**, never guessing the host machine's timezone.
- Persisting state across retries/restarts and multiple partitions requires **idempotency, checkpoints, and target versioning** backed by the platform's transactional capabilities.

### 5.2. Why the Boundary Between Normalization and Computation Matters

`normalize(RawPayment)` can be unit-tested independently: given source inputs, how parsers, types, time zones, and constraints behave. `latestByPayment` handles **version semantics** alone. `groupingBy` handles **aggregation** over valid payments alone.

When a report is wrong, this separation makes root-cause analysis systematic: was the bug in source data, type conversion, deduplication, revision selection, reference enrichment, or time windowing? Mixing everything into a single “fetch and sum” function obscures accountability.

## 6. Resolving Conflicts Between Sources

An authoritative source **does not mean the source is infallible or always available**. The contract must describe how conflicts are detected and arbitrated.

### 6.1. Decision Workflow

1. **Identify the disputed fact:** e.g., captured amount, transaction status, customer name, or order creation date.
2. **Consult the field- and context-level authority table:** which source governs that fact, and which version is effective?
3. **Check identity and timestamps:** do two records share `paymentId`, `revision`, `eventId`? Are they snapshots or deltas?
4. **Verify the transport path:** was there sync lag, dropped messages, redeliveries, schema drift, time zone drift, or stale caches?
5. **Apply the approved policy:** accept valid newer revisions; quarantine conflicts; ask the data owner to fix the source; run reconciliation/backfill if needed.
6. **Record the decision:** source, version, evidence, approver, and affected data scope.

For example: Order Service shows an order value of 200000 VND, while Payment Ledger records 180000 VND captured. For the **captured amount** metric, the pipeline uses 180000 VND per the contract. The remaining difference may be a partial payment, discount, adjustment, or bug requiring investigation; the pipeline never unilaterally overwrites the Ledger with 200000 VND.

### 6.2. When the Authoritative Source Fails or Disconnects

Three common fallback strategies—choose in advance:

| Approach | When appropriate | Consequence |
| --- | --- | --- |
| **Wait or bounded retry** | High correctness required and latency is tolerable | Lower freshness; monitor lag and timeouts |
| **Use an approved snapshot/copy** | Copy has clear provenance, watermark, and staleness bounds | Output must expose provisional/staleness status |
| **Quarantine or halt publication of affected scope** | Conflict cannot be resolved automatically | Prevents publishing unsubstantiated numbers; requires incident response |

**Never automatically pick “whatever value is still queryable” as a substitute source.** If the business needs a fallback, the contract must specify **source priority order, staleness limits, activation conditions, output labeling, and re-reconciliation** once the authoritative source recovers.

## 7. Time, Versioning, and Joins Are Part of the Contract

### 7.1. Three Timestamps to Distinguish

| Timestamp | Description | Used for |
| --- | --- | --- |
| **Event time** | When the business event occurred per the authoritative source | Assigning reporting windows by transaction minute |
| **Ingestion time** | When the data platform received the record | Measuring transport latency and monitoring sources |
| **Processing time** | When the processor computed the record | Operational monitoring and machine-scheduled execution |

For “captures by occurrence minute”, **event time is the grouping timestamp**. A record with `occurredAt=10:00:40Z` arriving at `10:02:15Z` still belongs to `[10:00, 10:01)` if the late-data policy allows it.

A **watermark** in streaming estimates event-time progress to control window emission/closing per policy. It **does not strictly prove all older events have arrived**. The contract must decide whether to update old windows, quarantine overly late events, or recompute via batch.

### 7.2. Event Sourcing, CDC, and Snapshots

Sources provide data in different forms, each with distinct semantics:

- **Event log:** sequence of business events that occurred. Must clarify whether events are state transitions, deltas, or snapshots.
- **CDC (Change Data Capture):** table row changes, typically `insert/update/delete`. An `update` may replace old values; `delete` or tombstone records must be handled semantically, not summed blindly into reports.
- **Periodic snapshot:** state at a cutoff point. Two consecutive snapshots can differ even if no individual event was observed by the consumer.

Never sum all CDC `UPDATE` records as if each were a new payment. If PAY-02 updates from 200000 to 180000 VND, that is a **new state replacing an old state**, so the group total must decrease by 20000 VND rather than increase by 180000 VND.

### 7.3. Time-Effective Joins

Suppose account A moved from “Standard” to “Premium” customer segment on day D. Computing historical revenue by **segment at transaction time** requires the customer version effective at event time, commonly called a **temporal/as-of join**.

If the business wants “all historical revenue of customers who are currently Premium”, joining against **current state** is right instead. Both join types can be implemented validly, yet they answer **two different questions**. Hence the contract must specify:

- **Join key:** `accountId`, `orderId`, or composite key?
- **Cardinality:** one-to-one, one-to-many, many-to-one; handling duplicates on the reference side?
- **Effective time:** current state, cutoff-day snapshot, or version at event time?
- **Missing reference:** wait for enrichment, map to an agreed `UNKNOWN`, or quarantine?
- **Authoritative source of joined attributes:** e.g., Customer Service for segments, Order Service for product category.

An unintended one-to-many join can **double monetary totals** even when transaction events have zero duplicates; verify cardinality before and after joining.

## 8. Batch, Micro-Batch, and Streaming Share the Same Contract

Once authoritative sources and responsibilities are locked in, the contract must preserve consistent semantics across all three execution styles.

| Aspect | Batch | Micro-batch | Continuous streaming |
| --- | --- | --- | --- |
| **Input scope** | Snapshot or records up to cutoff | Small batches from a growing source | Continuous event stream |
| **Progress tracking** | Manifest, partition, job run, snapshot ID | Offset/batch ID and checkpoint | Offset/cursor, state, and checkpoint |
| **Normalization rules** | By contract version and batch data | Applied per micro-batch | Applied per event |
| **Dedup/versioning** | Across the entire bounded dataset | Requires state across micro-batches | Requires durable keyed state |
| **Late data** | Backfill/recompute partitions | Update windows across micro-batches | Event-time windows, watermarks, corrections |
| **Idempotent output** | Partition overwrite or deterministic upsert | Consistent upsert/checkpoint | Upsert/transaction or idempotent sink |
| **Reconciliation** | Verify per job/snapshot | Per micro-batch and business period | Per window, offset, and business period |

The contract does not necessarily mandate the same engine. Java Collections/Stream API can prototype or run small batches; distributed systems scale capacity while upholding the exact same business and data quality rules.

### 8.1. Replayability and Exactly-Once Semantics

Sources providing **at-least-once delivery** may redeliver messages after consumer failures. If the sink commits writes before the checkpoint commits, the batch/events may be reprocessed.

To ensure final results remain unchanged on replay, a design may combine:

1. **Stable identity keys** for records or business state.
2. **Consistent state/checkpoints**, tracking the latest applied version per key.
3. **Versioned upserts** to target tables or transactions spanning source, state, and sink appropriately.
4. **Versioned and bounded backfills**, enabling recomputation without double counting.

“Exactly once” must be verified **end-to-end**. An engine guaranteeing exactly-once for internal state does not automatically make external APIs support exactly-once. If a sink only provides non-idempotent increment calls, add a protective layer or change the write pattern.

## 9. Lineage, Trustworthiness, and Contract Evolution

### 9.1. Minimum Lineage and Metadata

An aggregated result should not contain only `accountId` and `sum`. Depending on storage requirements, include lineage metadata or trace links:

- `contractVersion`, `sourceSystem`, `sourceDataset`, `schemaVersion`.
- `sourceEventId` or read manifest/offset range; `paymentId`, `revision` where appropriate.
- `jobRunId` / `checkpointId` / `batchId`.
- `eventTimeRange`, `ingestedAt`, `processedAt`, `publishedAt`.
- `outputRevision`, result status (provisional/final/revised).
- Verification evidence: input count, error count, duplicate count, adjustment count, reconciliation totals.

You do not need to copy every `eventId` into every summary row, which can blow up storage. Instead, persist **manifests, partitions, offsets, run IDs, and trace indices** sufficient to reconstruct contributing inputs.

For personal or sensitive financial data, restrict access permissions, retention windows, and log verbosity, and support deletion/anonymization per active policies. **Lineage does not mean logging full sensitive payloads**.

### 9.2. Contract Evolution: Versioning and Compatibility

| Producer change | Compatibility | Required action |
| --- | --- | --- |
| Add optional field with clear default | Usually compatible | Confirm old parsers still work; update docs |
| Rename/remove required field | Breaking for consumers | New version, migration plan, or parallel support window |
| Change unit from VND to thousand VND | Dangerous semantic break despite unchanged type | Mandatory contract update, checks, and controlled conversion |
| Change `eventTime` from UTC to local time | Risk of shifted windows | Version/timezone rules and DST/offset boundary tests |
| Change snapshot events to deltas | Risk of double counting or undercounting | Distinguish event types, update state logic, and backfill |
| Add refund/cancel status | Affects KPI formula | Approve new definition, implement handling, and reconcile |

Changes in **names or types** can be caught by a schema registry; changes in **meaning** generally require business owner sign-off. Contract tests should cover valid, invalid, duplicate, late, out-of-order revision, and anomalous source behaviors.

### 9.3. Operational Signals to Measure

Turn “good quality” into concrete metrics. Examples:

| Metric | Purpose |
| --- | --- |
| Records received/read successfully | Tracks actual processed volume |
| Schema/required-field failure rate | Detects producer drift or corrupted payloads |
| Delivery duplicates and version conflicts | Separates retries from source anomalies |
| Source lag, processing lag, output freshness | Detects stale data or backlogs |
| Late/too-late events, revised window counts | Evaluates time-window policies |
| Periodic reconciliation discrepancies vs. source | Catches logic bugs or lost data |
| Retry errors, DLQ counts, pending backfills | Tracks remediation debt and recovery |
| State size, checkpoint duration, sink errors | Monitors pipeline capacity and durability |

Do not hardcode alerts like “5-minute lag is an error” without aligning on business needs and source latency characteristics; thresholds must reflect **SLOs and actual source behavior**.

## 10. Contract Acceptance Checklist

Before releasing pipeline outputs, verify each question with concrete evidence:

| Question | Acceptance evidence |
| --- | --- |
| Is the authoritative source confirmed per field? | Authority table signed off by data and business owners |
| Are schema, units, time, keys, and nullability explicit? | Contract version, valid/invalid samples, parser tests |
| Are retries distinguished from valid updates? | Tests for duplicate `eventId`, multiple `revision`s, same-version conflicts |
| Can joins multiply amounts or misalign history? | Cardinality, missing-key, and as-of join tests |
| How does the pipeline react to bad records or source outages? | Quarantine, bounded retries, alerts, and recovery runbooks |
| Are results stable across restarts, replays, and backfills? | Crash-after-sink-before-checkpoint tests; snapshot reruns |
| How does late data affect outputs? | Event-time window, too-late, and output-correction tests |
| Can an aggregate row be traced back to sources? | Run ID, offsets/manifest, source ID, and contract version |
| Does the KPI reconcile against the authoritative source? | Period totals, valid counts, variance, and reconciliation sign-off |
| Who resolves conflicting data and approves semantic changes? | Named owners and escalation paths documented in the contract |

Concrete test cases for the dataset in Section 4:

~~~text
Input: PAY-01 rev1 = 100000
       PAY-02 rev1 = 200000
       PAY-02 rev1 redelivery = 200000
       PAY-02 rev2 = 180000
       PAY-03 rev1 = 50000

Expected:
  A, [10:00, 10:01) = 280000 VND
  A, [10:01, 10:02) = 50000 VND
  Sum = 330000 VND

Additional checks:
  - PAY-02 rev2 arrives before rev1 -> rev2 still selected.
  - PAY-02 rev2 same revision but different amount -> conflict flagged.
  - Wrong currency or missing paymentId -> quarantined.
  - Replay entire batch -> final output unchanged.
  - Join multiplying account rows -> detected, amount not doubled.
~~~

## 11. Self-Check

**Question 1.** Order Service records an order value of 500000 VND, while Payment Ledger records only 300000 VND captured. If the requirement is “captured payments”, which source should the pipeline use and why?

**Suggested answer:** Under the illustrative contract, Payment Ledger has authority over confirmed captures. Order value is a different fact; retain both for explanation or reconciliation rather than substituting one for the other.

**Question 2.** A CDC record for PAY-02 changes the amount from 200000 to 180000. Should 180000 be added to the report?

**Suggested answer:** No, if CDC represents **replacement state**. Retract/adjust the previous 200000 and apply the new 180000; only add as a delta when the contract explicitly specifies delta events.

**Question 3.** Are two events with the same `paymentId` but different `revision`s necessarily duplicates to drop?

**Suggested answer:** No. They may be legitimate revisions of the same payment. The delivery deduplication key (`eventId`) differs from the business entity key and revision.

**Question 4.** A report needs to group customers by their status **on the transaction date**. Is joining with the current customer table sufficient?

**Suggested answer:** No. You need historical versions or snapshots at the relevant effective time to perform a temporal/as-of join.

**Question 5.** Batch and streaming pipelines read the same normalized source yet produce different totals. Where should you start investigating?

**Suggested answer:** Compare metric definitions, read snapshot/offset scopes, contract versions, deduplication keys, revision histories, event time and late-event policies, join rules, cutoff/correction timestamps, and reconcile layer by layer against the authoritative source.

---

**Key Takeaway:** Before normalizing, filtering, transforming, joining, or aggregating, you must establish **the authoritative source for each fact, the semantics and versioning of the data, and the responsibilities of every stage**. A pipeline can run fast, scale across machines, and throw zero technical errors yet still compute wrong numbers if it reads the wrong source, misinterprets events, or lacks a contract to reconcile against.
