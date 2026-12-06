# Data Contract Validation at Stage Boundaries

## Learning Objectives

After this lesson, learners can:

- Explain what a *data contract* is and why it must be validated at handoff points between pipeline stages.
- Distinguish structural, business semantic, data quality, and operational checks.
- Design input/output conditions, invalid record handling, and traceability metadata for normalization, filtering, transformation, join, aggregation, and publishing stages.
- Implement a validation boundary using Java Collections, the Stream API, and appropriate data types.
- Verify with tests, monitoring metrics, and *invariants* so that data errors are caught right where they originate.

## 1. What Is a Data Contract at a Stage Boundary?

In a data processing pipeline, each stage receives input, applies a transformation, and hands the result to the next stage. A **data contract** specifies exactly which data is accepted at that handoff point. A contract is not just a list of column names or Java types; it also defines meaning, bounds, reliability, and how to handle data that fails requirements.

For example, a pipeline reads orders as strings, normalizes them into Java objects, filters valid orders, groups by customer, and computes totals:

```text
Order source
    |
    v
[Read and decode] -- check B0: structure and decodability
    |
    v
[Normalize] ------ check B1: normalized values and business rules
    |
    v
[Filter / dedup] -- check B2: filter conditions, unique keys, counts
    |
    v
[Group / aggregate] - check B3: grouping keys, totals, reconciliation
    |
    v
[Publish] ------- check B4: target schema, integrity, idempotency
    |
    v
Data warehouse / API / downstream system
```

The labels **B0–B4** denote validation boundaries, not necessarily five separate services. A small pipeline may perform multiple checks inside a single program. The key principle is that **before the next stage assumes a property holds, the preceding stage must produce or verify that property**.

For example, if the aggregator assumes `amount` is a positive monetary amount, simply parsing the string `"-15"` into a `BigDecimal` is not enough. The rule `amount > 0` must be checked before summing; otherwise, discrepancies will silently propagate to reports.

## 2. What Layers Does a Complete Contract Include?

| Contract Layer | Questions to Answer | Example for Orders |
| --- | --- | --- |
| **Structure / schema** | Are all fields present with the right types and formats? | `eventId`, `customerId`, `amount`, `occurredAt` exist; timestamps follow ISO 8601 with an explicit timezone offset. |
| **Semantics** | What do values mean, in what units, and under what business rules? | `amount` is the order monetary amount, not item quantity; the amount must be greater than 0. |
| **Quality** | Are there missing, duplicate, anomalous, or inconsistent values? | `eventId` is non-blank; an event ID is not processed twice within the chosen guarantee scope. |
| **Cross-record relationships** | Are records related properly? | An order must not be multiplied due to an unintended 1–n join. |
| **Time and ordering** | Is data in the expected window, latency, and order? | Late events are handled according to watermark/window policy rather than implicitly treated as on time. |
| **Operations** | When a check fails, what does the system do? | Reject, route to quarantine, retry transient errors, or halt the batch according to a published threshold. |
| **Lineage and versioning** | Can the origin and applied rules be explained? | Record `sourceOffset`, `pipelineRunId`, `contractVersion`, error code, and target sink. |

**A valid schema does not guarantee valid data.** The string `"999999999.99"` can be parsed into a `BigDecimal` yet fall outside transaction limits; a syntactically valid timestamp may still belong to the wrong processing window.

A contract should clearly state: **accepted inputs → guaranteed outputs → failure modes and actions → verification evidence**. Avoid vague specifications like "clean data" or "valid dates" without stating format, timezone, and handling policy.

## 3. Defining Checks at Each Boundary

### 3.1. From Source to the Read Stage

At this boundary, raw bytes or records are untrusted. You need to verify decodability, format (JSON/CSV/Avro...), schema version, required fields, allowed size, and source identifiers. A truncated JSON error is fundamentally different from invalid business data: transient transport errors may be retried, whereas structurally malformed records already acknowledged by the source should be quarantined with a reason.

The output of the read step should be a **structured raw data type** (for example, `RawOrder`) accompanied by source metadata. Do not assume `null`, empty strings, and absent fields are equivalent unless the contract explicitly states so.

### 3.2. After Normalization, Before Business Transformation

Normalization may trim whitespace, rename fields, parse numbers and timestamps, and unify units. The contract here must specify which changes are **allowed** and which must **not be silently inferred**:

- `"  C-01  "` is normalized to `"C-01"` if customer IDs permit trimming leading/trailing whitespace.
- `"10.50"` is parsed into `BigDecimal("10.50")`; do not use `double` for money because of floating-point rounding errors.
- `"invalid"` cannot be converted to a number; do not silently default it to `0`.
- Timestamps must be parsed according to timezone rules, without implicitly attaching the server's timezone to strings that lack one.

After normalization, check completeness, value ranges, decimal scale, catalog codes, and business invariants. When data fails, a structured error branch is far better than returning `null` for downstream stages to guess.

### 3.3. After Filtering, Deduplication, Join, and Aggregation

Each transformation type requires an appropriate contract:

| Stage | What to Verify at the Output | Typical Failures |
| --- | --- | --- |
| Filter | Every kept record satisfies the predicate; input count = kept + excluded (if each record takes exactly one branch). | Records lost due to exceptions or silent skipping. |
| Deduplication | Identity key and deduplication scope are defined; retention policy for kept records is explicit. | Two records share a key but have different values; retries cause double processing. |
| Join | Key types, uniqueness, or *cardinality* matches expectations. | A 1–n join multiplies total revenue several times over. |
| Grouping | Grouping keys are non-missing and groups share the same business definition. | Grouping `"c-01"` and `"C-01"` into two customers due to inconsistent normalization. |
| Aggregation | Summation, units, rounding rules, and numeric reconciliation are clear. | Summing amounts in different currencies or rounding individual records against rules. |
| Publishing | Matches target schema/version, idempotency key, completeness, and write policy. | Partial write followed by retry creates duplicate records. |

For multi-input transformations like joins, **per-record checks alone are not enough**. Dataset-level checks are required, such as counting records before/after, verifying key uniqueness, or enforcing 1–1/1–n relationship rules.

## 4. Concrete Contract Example

Suppose an order-processing module aggregates revenue by customer. Inputs have been decoded and represented as four strings:

| Field | Rule at Boundary B1 | On Violation |
| --- | --- | --- |
| `eventId` | Non-`null`/non-empty after `trim`; used as the event key. | Reject and record `MISSING_EVENT_ID`. |
| `customerId` | Non-empty after `trim`; output uses the normalized code. | Reject and record `MISSING_CUSTOMER_ID`. |
| `amount` | Decimal string parseable as `BigDecimal`; `0 < amount <= 1_000_000`; at most 2 decimal places. | Reject with `INVALID_AMOUNT` or `AMOUNT_OUT_OF_RANGE`. |
| `occurredAt` | ISO 8601 timestamp with timezone offset, e.g., `2026-01-01T08:00:00Z`, parseable as `Instant` and normalized to UTC. | Reject and record `INVALID_OCCURRED_AT`. |

This is an **illustrative contract**, not a universal financial rulebook. A real system must add currency codes, actual business limits, identifier normalization, deduplication scope, and time policies.

### 4.1. Implementation in Java 17

The example below cleanly separates **raw records**, **validated records**, and **accept/reject decisions**. It does not lose invalid records, instead returning a list of violations that can be inspected and tallied.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

public class DataContractBoundaryDemo {
    record RawOrder(
            String eventId, String customerId, String amount, String occurredAt
    ) {}

    // Only create Order once boundary validation succeeds.
    record Order(
            String eventId, String customerId, BigDecimal amount, Instant occurredAt
    ) {}

    record Violation(String field, String code) {}

    record Decision(Optional<Order> accepted, List<Violation> violations) {
        Decision {
            violations = List.copyOf(violations);
        }

        boolean isAccepted() {
            return accepted.isPresent() && violations.isEmpty();
        }
    }

    private static String clean(String value) {
        return value == null ? "" : value.trim();
    }

    static Decision normalizeAndValidate(RawOrder raw) {
        if (raw == null) {
            return new Decision(
                    Optional.empty(),
                    List.of(new Violation("record", "MISSING_RECORD"))
            );
        }

        List<Violation> errors = new ArrayList<>();
        String eventId = clean(raw.eventId());
        String customerId = clean(raw.customerId());

        if (eventId.isEmpty()) {
            errors.add(new Violation("eventId", "MISSING_EVENT_ID"));
        }
        if (customerId.isEmpty()) {
            errors.add(new Violation("customerId", "MISSING_CUSTOMER_ID"));
        }

        BigDecimal amount = null;
        try {
            amount = new BigDecimal(clean(raw.amount()));
            if (amount.signum() <= 0
                    || amount.compareTo(new BigDecimal("1000000")) > 0) {
                errors.add(new Violation("amount", "AMOUNT_OUT_OF_RANGE"));
            }
            if (amount.scale() > 2) {
                errors.add(new Violation("amount", "INVALID_AMOUNT_SCALE"));
            }
        } catch (NumberFormatException e) {
            errors.add(new Violation("amount", "INVALID_AMOUNT"));
        }

        Instant occurredAt = null;
        try {
            occurredAt = Instant.parse(clean(raw.occurredAt()));
        } catch (DateTimeParseException e) {
            errors.add(new Violation("occurredAt", "INVALID_OCCURRED_AT"));
        }

        if (!errors.isEmpty()) {
            return new Decision(Optional.empty(), errors);
        }
        return new Decision(
                Optional.of(new Order(eventId, customerId, amount, occurredAt)),
                List.of()
        );
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
                new RawOrder("e-1", " C-01 ", "10.50", "2026-01-01T08:00:00Z"),
                new RawOrder("e-2", "C-02", "-5.00", "2026-01-01T08:01:00Z"),
                new RawOrder("e-3", "C-01", "20.00", "2026-01-01T08:02:00Z")
        );

        List<Decision> decisions = input.stream()
                .map(DataContractBoundaryDemo::normalizeAndValidate)
                .toList();

        List<Order> accepted = decisions.stream()
                .flatMap(d -> d.accepted().stream())
                .toList();

        List<Decision> rejected = decisions.stream()
                .filter(d -> !d.isAccepted())
                .toList();

        Map<String, BigDecimal> revenueByCustomer = accepted.stream()
                .collect(Collectors.groupingBy(
                        Order::customerId,
                        Collectors.mapping(
                                Order::amount,
                                Collectors.reducing(
                                        BigDecimal.ZERO, BigDecimal::add
                                )
                        )
                ));

        System.out.println("Accepted: " + accepted.size()); // 2
        System.out.println("Rejected: " + rejected.size()); // 1
        System.out.println(revenueByCustomer);              // {C-01=30.50}
        System.out.println(rejected.get(0).violations());
        // [Violation[field=amount, code=AMOUNT_OUT_OF_RANGE]]
    }
}
```

**Points to observe:**

1. `RawOrder` holds potentially invalid representations; `Order` only exists after satisfying the B1 conditions. This prevents the aggregation stage from having to re-parse amounts.
2. `Decision` explicitly records either success or a list of errors, so input counts can be reconciled against accepted and quarantined counts.
3. `BigDecimal` preserves decimal addition for money; in a real application, the contract also specifies precision, currency unit, and rounding mode.
4. Row `e-2` is rejected for having a negative value rather than silently entering the sum. The total for `C-01` is `30.50`.

This example illustrates **record-level** validation. It does not yet verify `eventId` uniqueness across batches, look up customers against a reference table, or perform transactional publishing. Those properties require corresponding stateful/join/sink stages with their own contracts; one must not claim a pipeline guarantees deduplication simply because it checked that the `eventId` string is non-empty.

## 5. Choosing Actions When a Contract Is Violated

Detecting an error is only useful when the pipeline makes an explicit decision. Each violation type should be paired with a **handling policy**, rather than applying retries to every failure.

| Policy | Appropriate When | What to Retain |
| --- | --- | --- |
| **Fail fast / halt batch** | Widespread schema errors, systematic missing required fields, contract version mismatch. | Root cause, batch number, checkpoint, already-written state. |
| **Quarantine** | A subset of records cannot be parsed or violate business rules. | Original record per security policy, error code, source, timestamp, contract version. |
| **Controlled exclusion** | Filter predicates explicitly declared as normal business behavior. | Record count and exclusion reason for reconciliation. |
| **Bounded retry** | Transient failures such as network issues, timeouts, or temporary reference service outages. | Attempt count, backoff, idempotency key, quarantine target after exhausting retries. |
| **Fallback / reroute** | Pre-approved business fallback rule exists. | Triggered rule and source of the replacement value. |

**Do not automatically coerce invalid records to default values** if doing so alters data semantics. For instance, turning an unparseable monetary amount into `0` skews total revenue in a way that is very hard to detect after publishing.

For batch processing, you can set quality thresholds by error count or error rate: for example, halting a batch if the invalid record rate exceeds the threshold set by the data team. For streaming, add policies for maintaining progress, handling late records, and routing to a dedicated error channel. **Illustrative thresholds do not replace quality requirements agreed upon by data owners and consumers.**

## 6. Checking Invariants Across Stages

Contracts at individual boundaries catch local errors; **pipeline-wide invariants** detect dropped or duplicated data across multiple combined stages.

For example, a pipeline that routes every record to either `accepted` or `rejected` must satisfy:

\[
N_{\text{input}} = N_{\text{accepted}} + N_{\text{rejected}}
\]

In the Java example above: `3 = 2 + 1`. This is a count check; it does **not** by itself prove the correctness of individual values.

For revenue aggregation, if amounts are verified to share the same currency unit and each record is counted once, you can reconcile:

\[
\sum_{o \in \text{accepted}} o.amount
= \sum_{c \in \text{customers}} revenue(c)
\]

When joins are involved, clarify upfront whether the relationship is 1–1, 1–n, or n–n. If each order is expected to match at most one customer, yet the reference table contains two rows with the same ID, the join can duplicate orders and break the sum invariant. The contract must check reference key uniqueness **before the join** as well as record count changes **after the join**.

With time windows or late data, invariants must be defined over the **same time scope, watermark, key set, and completion state**. You cannot compare the total events received against the total in an unclosed window and conclude data was lost.

In distributed processing, validation metrics must align with commit/checkpoint state. If retries cause reprocessing, function invocation counts may exceed successfully published records; separate `processed_attempts`, `unique_accepted`, and `committed_outputs`.

## 7. Connecting Checks with Data Lineage

When an output is wrong, the next question is always: "Where did this record come from, which rules did it pass through, and which step changed it?" Therefore, a validation event should carry enough metadata to track **lineage**, such as:

```text
sourceSystem: order-events
sourcePartition: 3
sourceOffset: 12840
pipelineRunId: daily-2026-01-02
stage: normalize-and-validate
contractVersion: order-v2
outcome: REJECTED
violationCodes: [AMOUNT_OUT_OF_RANGE]
observedAt: 2026-01-02T01:00:00Z
```

This illustrates validation event metadata, not a mandatory schema. For batch, traceability keys can be file, row, and batch ID. For streaming, they can be topic, partition, offset, and event ID. In the output, store the mapping from target keys back to source keys or batch IDs that contributed to an aggregate so reconciliation is possible.

Distinguish **lineage** (data origin, path, and transformations) from **error logs** (point-in-time operational events). Writing `Invalid amount` to a log alone is insufficient to know which contract version ran or which original record needs reprocessing.

When logging or writing to quarantine, enforce access control, retention limits, and sensitive data masking; do not dump full payloads, personal data, or secrets into logs by default.

## 8. Contract Testing and Monitoring

### 8.1. Minimum Test Matrix

| Test Case | Data / Scenario | Expected Result |
| --- | --- | --- |
| Success | `" C-01 "`, `"10.50"`, valid UTC timestamp. | Accepted, customer ID normalized, exact amount. |
| Missing required field | `eventId = null` or whitespace only. | Rejected with `MISSING_EVENT_ID`. |
| Unparseable value | `amount = "abc"`. | Rejected with `INVALID_AMOUNT`, no `0` generated. |
| Out of valid range | `amount = "-5.00"` or above limit. | Rejected with `AMOUNT_OUT_OF_RANGE`. |
| Invalid scale | `amount = "1.234"`. | Rejected with `INVALID_AMOUNT_SCALE`. |
| Invalid timestamp | `occurredAt = "01/02/2026"`. | Rejected with `INVALID_OCCURRED_AT`. |
| Duplicate key | Two events with the same `eventId` within the deduplication scope. | Deduplication stage applies policy properly; not published twice. |
| Cardinality violation | Lookup table has two rows for a key expected to be unique. | Join reports violation; does not silently double revenue. |
| Retry / replay | Reprocessing a committed batch. | Output satisfies the published idempotency policy. |
| Window boundary | Late event or event right on a time boundary. | Classified according to configured watermark and window rules. |

Beyond unit tests, maintain **producer–consumer contract tests**: consumers publish sample data and acceptance rules; producers verify that published versions remain compatible. When changing field names, types, or semantics, explicitly test compatibility rather than simply re-running the program.

### 8.2. Metrics to Monitor

- `input_records_total`, `accepted_records_total`, `rejected_records_total`, segmented by source, stage, and contract version.
- `contract_violations_total{code, stage, version}` to spot rising error types; avoid putting individual record IDs in metric labels as it causes cardinality explosion.
- Error rate, missing-field rate, duplicate rate, event latency, and quarantined record count.
- Reconciliation discrepancies in counts and amounts across boundaries; update latency and replay counts.

Metrics should be emitted **after the handling decision is finalized**. In systems with retries, distinguish validation attempts from unique logical records; otherwise, error rates fluctuate merely because one record is retried multiple times.

## 9. Applying This to a Real Pipeline

1. **List the boundaries.** Record the upstream stage, downstream stage, and data types at every handoff point.
2. **Identify downstream assumptions.** If aggregation requires `amount > 0`, normalized `customerId`, and no duplicates, turn those assumptions into measurable validation conditions.
3. **Classify the checks.** Separate per-record checks from checks requiring dataset, state, time, or reference lookups.
4. **Define outcomes and failure policies.** Return meaningful success types, stable error codes, and clear failure paths.
5. **Implement checks directly at boundaries.** Avoid validating only at the publish step, where tracing the faulty stage becomes difficult.
6. **Add reconciliation and lineage.** Check counts, aggregates, uniqueness, contract versions, and traceability back to source records.
7. **Test edge cases and version changes.** Include malformed data, duplicates, late arrivals, retries, join cardinality mismatches, and producer–consumer compatibility.
8. **Monitor in operations.** Alert on appropriate thresholds, investigate spikes in violation codes, and maintain procedures to fix sources and reprocess quarantined data.

### Mistakes to Avoid

- Relying solely on Java types or JSON schemas while neglecting business rules.
- Validating only at the pipeline ingress, letting intermediate stages silently corrupt data.
- Calling `filter` to drop invalid records without counting or recording the exclusion reason.
- Performing monetary calculations with `double`, or summing amounts in mixed currencies.
- Forgetting to check join cardinality and key uniqueness in stateful stages.
- Using a single counter for retries, record errors, and committed outputs.
- Changing validation rules without versioning the contract and verifying consumer compatibility.

## Conclusion

Data contract validation at stage boundaries lets each pipeline step declare and verify the conditions the next step is entitled to trust. In the **DATA_PROCESSING** module, this design is especially important when combining normalization, filtering, transformation, joins, and aggregation with Java Collections and the Stream API, and later scaling to batch, streaming, or distributed processing. A sound contract always pairs **concrete validation conditions, clear error handling paths, reconciliation invariants, and sufficient lineage to explain the results**.
