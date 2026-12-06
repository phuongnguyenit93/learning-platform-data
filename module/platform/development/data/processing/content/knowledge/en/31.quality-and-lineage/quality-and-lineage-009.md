# Designing Explainability for Why a Record Produced a Specific Result

## 1. The Problem: From an Output to Verifiable Explanation

In the **Quality and Lineage** chapter of the **DATA_PROCESSING** module, a pipeline reads data, normalizes, filters, transforms, groups, joins, and aggregates using Java Collections and the Stream API. Looking at an output record, an operator must be able to answer not just **"what is the result?"** but also **"why did the pipeline produce that result?"**.

Consider a transaction-processing system:

- Record `sales/0/101` is published with normalized amount `120.50` and customer segment `VIP`.
- Record `sales/0/102` is discarded because it belongs to a test dataset.
- Record `sales/0/103` is quarantined because `customerId` is missing.
- Record `sales/0/104` fails to join against the customer reference snapshot.

An answer like **"because of the filter"** is insufficient. A system supporting *record-level explainability* must prove **which input**, **which rules**, **which versions**, **which conditions**, **which reference data**, and **which final action** led to the outcome.

This is an operational requirement: supporting reconciliation, bug investigation, quality verification, dispute resolution, data reprocessing, and impact analysis after rule changes. It does not require AI models; even deterministic `filter`/`map`/`join` pipelines need explainability.

**Learning objective:** design a record-level explainability contract, a data model storing decision trails, an executable Java 17 example, and strategies for handling batch, streaming, retries, late data, and many-to-one transformations.

## 2. Distinguishing Explainability, Observability, and Lineage

These three capabilities complement one another yet answer different questions.

| Capability | Question Answered | Typical Data |
| --- | --- | --- |
| **Explainability** | Why was record A published, discarded, quarantined, or assigned value X? | Rules and versions, evaluated conditions, evidence, decision path |
| **Data lineage** | Where did record A come from, which steps did it pass through, and which outputs did it affect? | Input IDs, output IDs, dataset/versions, input–output links |
| **Observability** | How is the pipeline performing right now, and where are slowdowns or failures? | Counters, throughput, latency, traces/spans, logs, alerts |

For example, metric `input_quarantined_total=120` tells **how many** records entered quarantine, not **why** `sales/0/103` was quarantined. Lineage `sales/0/103 → validate → quarantine` shows **the path**; explaining why requires attaching `ruleId=MISSING_CUSTOMER_ID`, the condition result, and the rule version.

```mermaid
flowchart LR
    I["Input sales/0/101"] --> V["Validate ruleset v7"]
    V --> N["Normalize amount v3"]
    N --> J["Join customer snapshot C42"]
    J --> W["Publish report/101"]
    V -. "Rule evaluations" .-> E["Explanation / decision trace"]
    N -. "Normalized value" .-> E
    J -. "Reference match" .-> E
    W -. "Sink acknowledgment" .-> E
    I -. "Input identity" .-> L["Input-output lineage"]
    W -. "Output identity" .-> L
```

**Technical tracing** (distributed tracing with trace/span IDs) does not by itself prove why a business rule returned `false`. Persist decision evidence in its own model, using correlation IDs to link over to technical traces during investigations.

## 3. Minimal Record-Level Explainability Contract

An explanation record should give readers enough information **without needing to infer logic from current source code**, since code may have changed since the day the data was processed.

| Field | Meaning | Example |
| --- | --- | --- |
| `inputRecordId` | Stable logical identifier of the input | `sales/0/101` |
| `runId` or `jobId` | Specific execution run | `batch-2026-11-29` |
| `attemptId` (if retried) | Technical attempt, distinct from logical input key | `attempt-02` |
| `pipelineVersion` | Pipeline code/definition version | `pipeline-v5` |
| `rulesetVersion` | Ruleset version and evaluation order | `sales-rules-v7` |
| `schemaVersion` | Input schema contract | `event-v2` |
| `referenceSnapshotId` | Reference dataset version used for join | `customer-snapshot-42` |
| `decision` | Business or publication disposition | `PUBLISHED`, `DISCARDED`, `QUARANTINED` |
| `reasonCode` | Aggregable, searchable explanation code | `MISSING_CUSTOMER_ID` |
| `ruleEvaluations` | Per-step decisions and minimal evidence | `customerId.present=false` |
| `outputRecordIds` | Related output identifiers, if any | `report/101` |
| `sinkCommitId` / `ackId` | Proof of sink acknowledgment | `commit-9912` |
| `evaluatedAt` / `committedAt` | Evaluation and confirmation timestamps | ISO-8601 UTC |

You can include `eventTime` and `ingestionTime` to explain time windows, or `tenantId` for access scoping. However, store only necessary metadata per security policy; **never put full payloads, emails, account numbers, tokens, or secret keys into explanation logs**.

### 3.1. Separating `decision` and `reasonCode`

`decision` answers "what happened":

- `DISCARDED`: input was intentionally excluded under a business rule.
- `QUARANTINED`: input failed requirements and was **successfully stored in quarantine**.
- `PUBLISHED`: output was **confirmed by the sink** under the write contract.
- `PENDING`, `RETRY_PENDING`, `FAILED_TECHNICAL`: incomplete or encountered technical failure; never spoof success states.

`reasonCode` answers "why" and must be stable and versionable—e.g., `OUT_OF_SCOPE`, `MISSING_CUSTOMER_ID`, `INVALID_AMOUNT`, `REFERENCE_NOT_FOUND`, `SINK_TIMEOUT`. Avoid copying raw `Exception.getMessage()` as a reason code: strings are unstable, may leak sensitive info, and group poorly.

### 3.2. Explainability Does Not Mean Logging Everything

Strong explanations rest on **structured evidence sufficient to re-verify the decision**. Example:

```json
{
  "inputRecordId": "sales/0/103",
  "runId": "batch-2026-11-29",
  "pipelineVersion": "pipeline-v5",
  "rulesetVersion": "sales-rules-v7",
  "referenceSnapshotId": "customer-snapshot-42",
  "decision": "QUARANTINED",
  "reasonCode": "MISSING_CUSTOMER_ID",
  "ruleEvaluations": [
    {"ruleId": "SCOPE_TEST", "outcome": "PASS"},
    {"ruleId": "REQUIRED_CUSTOMER", "outcome": "FAIL",
     "evidence": {"customerId.present": false}},
    {"ruleId": "AMOUNT_FORMAT", "outcome": "NOT_EVALUATED"}
  ],
  "outputRecordIds": [],
  "quarantineReference": "quarantine/batch-2026-11-29/sales-0-103"
}
```

This is a **structural example**, not a mandatory format for all systems. The `NOT_EVALUATED` outcome is crucial: if the pipeline short-circuits on a failing required rule, never falsely record subsequent rules as passed or failed.

## 4. Designing the Decision Trace: From Input to Output

Each processing step can emit a *decision trace* event:

```text
inputRecordId
  -> stageId
  -> ruleId + ruleVersion
  -> evaluatedFields / referenceSnapshot
  -> outcome: PASS | FAIL | SKIP | ERROR
  -> reasonCode
  -> nextStage / finalDisposition
```

Suppose the business evaluation order is `scope -> required fields -> amount -> join -> publish`:

| Step | Question | PASS | FAIL / Error |
| --- | --- | --- | --- |
| `SCOPE` | Is the record in processing scope? | Continue checks | `DISCARDED: OUT_OF_SCOPE` |
| `REQUIRED_FIELDS` | Does `customerId` exist? | Continue checks | `QUARANTINED: MISSING_CUSTOMER_ID` |
| `AMOUNT_FORMAT` | Is the amount parseable and valid per precision contract? | Normalize | `QUARANTINED: INVALID_AMOUNT` |
| `POSITIVE_SALE` | Is the amount positive per reporting policy? | Join | `DISCARDED: NON_POSITIVE_SALE` |
| `CUSTOMER_JOIN` | Does a customer record exist in the pinned snapshot? | Produce output | `QUARANTINED: REFERENCE_NOT_FOUND` |
| `SINK_WRITE` | Did the sink confirm the write? | `PUBLISHED` | `RETRY_PENDING` / technical error |

Changing evaluation order can shift a record that is both out of scope and missing `customerId` from `OUT_OF_SCOPE` to `MISSING_CUSTOMER_ID`. Therefore, persist **ruleset versions together with precedence order**, and specify whether results reflect the **first reason** or **all collected reasons**.

Two common policies:

- **Fail-fast:** stop upon hitting a terminal condition; low overhead, yet yields no results for remaining rules.
- **Collect-all:** evaluate all independent checks to collect every defect; suited for data-repair UIs, yet costlier and some checks only make sense on already-valid data.

Whichever policy you choose, `ruleEvaluations` must faithfully report what actually ran. For access-control rules, avoid letting "collect all reasons" leak details about restricted resources the caller lacks permission to know.

## 5. Java 17 Example: Generating Per-Record Evidence

The Java snippet below runs standalone on **Java 17+**. Inputs live in a `List`, customer reference data in a `Map`, and publication/quarantine targets are in-memory `Map`s for illustration. Production systems must substitute acknowledged sources/sinks, transactions, idempotency, and durable trace storage.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class RecordExplanationDemo {
    record RawSale(String source, int partition, long offset,
                   String customerId, String amountText, boolean test) {
        String inputId() {
            return source + "/" + partition + "/" + offset;
        }
    }

    record Customer(String id, String segment) {}

    record Context(String runId, String pipelineVersion,
                   String rulesetVersion, String referenceSnapshotId) {}

    enum Decision { DISCARDED, QUARANTINED, PUBLISHED }

    record RuleStep(String stage, String ruleId,
                    String outcome, String evidence) {}

    record PublishedRow(String outputId, String inputId,
                        String segment, BigDecimal amount) {}

    record QuarantineRow(String inputId, String reasonCode) {}

    record Explanation(
        String inputId,
        String runId,
        String pipelineVersion,
        String rulesetVersion,
        String referenceSnapshotId,
        Decision decision,
        String reasonCode,
        String outputId,
        List<RuleStep> steps
    ) {
        Explanation {
            steps = List.copyOf(steps); // Prevent trace mutation after completion.
        }
    }

    record Result(Explanation explanation, PublishedRow row) {}

    static Result finish(RawSale raw, Context context,
                         Decision decision, String reason,
                         PublishedRow row, List<RuleStep> steps) {
        Explanation explanation = new Explanation(
            raw.inputId(), context.runId(), context.pipelineVersion(),
            context.rulesetVersion(), context.referenceSnapshotId(),
            decision, reason,
            row == null ? null : row.outputId(),
            steps
        );
        return new Result(explanation, row);
    }

    static Result process(
            RawSale raw, Context context,
            Map<String, Customer> customerSnapshot,
            Map<String, PublishedRow> publishedSink,
            Map<String, QuarantineRow> quarantineSink) {

        List<RuleStep> steps = new ArrayList<>();
        steps.add(new RuleStep(
            "INGEST", "SOURCE_ID", "PASS", "input=" + raw.inputId()));

        if (raw.test()) {
            steps.add(new RuleStep(
                "FILTER", "SCOPE_TEST", "FAIL", "test=true"));
            return finish(raw, context, Decision.DISCARDED,
                "OUT_OF_SCOPE", null, steps);
        }
        steps.add(new RuleStep(
            "FILTER", "SCOPE_TEST", "PASS", "test=false"));

        if (raw.customerId() == null || raw.customerId().isBlank()) {
            steps.add(new RuleStep(
                "VALIDATE", "REQUIRED_CUSTOMER", "FAIL",
                "customerId.present=false"));
            // Mark QUARANTINED only after write succeeds.
            quarantineSink.putIfAbsent(raw.inputId(),
                new QuarantineRow(raw.inputId(), "MISSING_CUSTOMER_ID"));
            steps.add(new RuleStep(
                "QUARANTINE", "WRITE", "COMMITTED",
                "key=" + raw.inputId()));
            return finish(raw, context, Decision.QUARANTINED,
                "MISSING_CUSTOMER_ID", null, steps);
        }
        steps.add(new RuleStep(
            "VALIDATE", "REQUIRED_CUSTOMER", "PASS",
            "customerId.present=true"));

        BigDecimal amount;
        try {
            if (raw.amountText() == null) {
                throw new NumberFormatException("missing amount");
            }
            amount = new BigDecimal(raw.amountText().strip())
                .setScale(2, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException | ArithmeticException error) {
            steps.add(new RuleStep(
                "VALIDATE", "AMOUNT_FORMAT", "FAIL",
                "amount.formatValid=false"));
            quarantineSink.putIfAbsent(raw.inputId(),
                new QuarantineRow(raw.inputId(), "INVALID_AMOUNT"));
            steps.add(new RuleStep(
                "QUARANTINE", "WRITE", "COMMITTED",
                "key=" + raw.inputId()));
            return finish(raw, context, Decision.QUARANTINED,
                "INVALID_AMOUNT", null, steps);
        }
        steps.add(new RuleStep(
            "NORMALIZE", "AMOUNT_FORMAT", "PASS",
            "scale=2"));

        if (amount.signum() <= 0) {
            steps.add(new RuleStep(
                "FILTER", "POSITIVE_SALE", "FAIL",
                "amount.positive=false"));
            return finish(raw, context, Decision.DISCARDED,
                "NON_POSITIVE_SALE", null, steps);
        }
        steps.add(new RuleStep(
            "FILTER", "POSITIVE_SALE", "PASS",
            "amount.positive=true"));

        Customer customer = customerSnapshot.get(raw.customerId());
        if (customer == null) {
            steps.add(new RuleStep(
                "JOIN", "CUSTOMER_LOOKUP", "FAIL",
                "reference.matched=false"));
            quarantineSink.putIfAbsent(raw.inputId(),
                new QuarantineRow(raw.inputId(), "REFERENCE_NOT_FOUND"));
            steps.add(new RuleStep(
                "QUARANTINE", "WRITE", "COMMITTED",
                "key=" + raw.inputId()));
            return finish(raw, context, Decision.QUARANTINED,
                "REFERENCE_NOT_FOUND", null, steps);
        }
        steps.add(new RuleStep(
            "JOIN", "CUSTOMER_LOOKUP", "PASS",
            "snapshot=" + context.referenceSnapshotId()));

        // Stable output key derived from input, preventing duplicate
        // records when the same input is replayed in this example.
        String outputId = "report/" + raw.inputId();
        PublishedRow row = new PublishedRow(
            outputId, raw.inputId(), customer.segment(), amount);

        // putIfAbsent only simulates a successful sink write.
        publishedSink.putIfAbsent(outputId, row);
        steps.add(new RuleStep(
            "PUBLISH", "SINK_WRITE", "COMMITTED",
            "outputId=" + outputId));
        return finish(raw, context, Decision.PUBLISHED,
            "ACCEPTED", row, steps);
    }

    public static void main(String[] args) {
        Context context = new Context(
            "batch-2026-11-29", "pipeline-v5",
            "sales-rules-v7", "customer-snapshot-42");

        Map<String, Customer> customers = Map.of(
            "C01", new Customer("C01", "VIP"),
            "C02", new Customer("C02", "STANDARD")
        );
        Map<String, PublishedRow> published = new LinkedHashMap<>();
        Map<String, QuarantineRow> quarantined = new LinkedHashMap<>();

        List<RawSale> input = List.of(
            new RawSale("sales", 0, 101, "C01", "120.50", false),
            new RawSale("sales", 0, 102, "C02", "8.00", true),
            new RawSale("sales", 0, 103, "", "15.00", false),
            new RawSale("sales", 0, 104, "C99", "30.00", false),
            new RawSale("sales", 0, 105, "C02", "0.00", false),
            new RawSale("sales", 0, 106, "C02", "abc", false)
        );

        List<Result> results = input.stream()
            .map(raw -> process(
                raw, context, customers, published, quarantined))
            .toList();

        results.forEach(result -> {
            Explanation e = result.explanation();
            System.out.printf("%s -> %s (%s)%n",
                e.inputId(), e.decision(), e.reasonCode());
        });

        Map<Decision, Long> counts = results.stream()
            .collect(Collectors.groupingBy(
                result -> result.explanation().decision(),
                () -> new EnumMap<>(Decision.class),
                Collectors.counting()
            ));
        System.out.println(counts);

        Explanation first = results.get(0).explanation();
        System.out.println("Explain " + first.inputId()
            + ": " + first.steps());
    }
}
```

Core output (`EnumMap` prints in enum declaration order):

```text
sales/0/101 -> PUBLISHED (ACCEPTED)
sales/0/102 -> DISCARDED (OUT_OF_SCOPE)
sales/0/103 -> QUARANTINED (MISSING_CUSTOMER_ID)
sales/0/104 -> QUARANTINED (REFERENCE_NOT_FOUND)
sales/0/105 -> DISCARDED (NON_POSITIVE_SALE)
sales/0/106 -> QUARANTINED (INVALID_AMOUNT)
{DISCARDED=2, QUARANTINED=3, PUBLISHED=1}
```

The subsequent `Explain sales/0/101: ...` line displays the `RuleStep` sequence: ingest → filter → validate → normalize → join → publish. Unlike a plain counter, this list answers **which condition succeeded at each step**.

### Design Choices in the Example

1. `inputId = source/partition/offset` is a stable ID **within this illustrative source**. If files get replaced, snapshots roll, or offsets reset, add `sourceVersion`, file checksums, or another discriminator to avoid colliding records.
2. `rulesetVersion` and `referenceSnapshotId` are stored on `Explanation`; they form the traceability contract. The demo uses a static `Map`, whereas real setups must identify the exact reference snapshot read.
3. `RuleStep` records **minimal evidence** like `customerId.present=false` instead of printing actual customer identifiers. Sensitive fields need dedicated protection and access controls.
4. `List.copyOf(steps)` makes the trace list unmodifiable so downstream code cannot tamper with recorded explanations.
5. `PublishedRow` retains `inputId` for backward tracing. `outputId` stays invariant across replays of the same input per this example's policy.
6. `putIfAbsent` on `LinkedHashMap` is only safe for the **sequential** flow here; it is neither durable nor thread-safe. Production needs real sinks/transactions with proper idempotency keys.
7. Returning `PUBLISHED` from `process` assumes `putIfAbsent` succeeded. Against DBs, brokers, or async APIs, record `PUBLISHED` only after real acknowledgment, and handle unknown state on timeouts.
8. `Result` builds fail-fast. To collect all input validation errors, group independent checks and define priority/reason-code ordering.

This example illustrates **producing decision reasons**; explanation trustworthiness in real systems still relies on durable, atomic persistence and data protection.

## 6. Explaining When Results Change Over Time

If `sales/0/101` was processed under `ruleset-v6` and later re-run under `ruleset-v7`, the outcome can change even when the payload stayed constant. A re-verifiable explanation must freeze or explicitly reference:

- **Input:** original payload/schema or immutable reference + checksum; upstream data may update over time.
- **Transformations:** pipeline version, rule logic, evaluation order, rounding policy, and null defaults.
- **Reference datasets:** snapshot joined against, including unmatched cases.
- **Execution parameters:** timezone, locale, event-time cutoff, window definition, feature flags.
- **Outcome:** disposition, output IDs, write state, sink commit/ack.

Two runs may emit two `Explanation` entries sharing `inputRecordId` with different `runId` and versions. **Never overwrite historical decision records** with new decisions when auditability is required.

Comparison table example:

| Element | Run A | Run B | Meaning |
| --- | --- | --- | --- |
| `inputRecordId` | `sales/0/101` | `sales/0/101` | Same logical record |
| `rulesetVersion` | `v6` | `v7` | Rules changed |
| `referenceSnapshotId` | `C41` | `C42` | Reference data changed |
| `decision` | `QUARANTINED` | `PUBLISHED` | State transition must be explainable |
| `reasonCode` | `REFERENCE_NOT_FOUND` | `ACCEPTED` | Run B found a join match |

Do not assert a transition happened **solely because** the ruleset changed if the reference snapshot also changed. To isolate the cause, perform controlled replays: hold one factor fixed while varying the other, comparing rule evaluations and outcomes. Replays cannot automatically reproduce results if steps rely on wall-clock time, randomness, live external services, or uncaptured state.

## 7. From Record Explanations to Drill-Down Queries

To let operators ask **"Why was `sales/0/104` quarantined?"**, persist decision traces in a queryable structure. A logical design:

```text
processing_run
  run_id (PK), pipeline_version, ruleset_version,
  reference_snapshot_id, started_at, completed_at

record_decision
  run_id, input_record_id, decision, reason_code,
  output_record_id, evidence_ref, decided_at,
  PRIMARY KEY (run_id, input_record_id)

record_rule_evaluation
  run_id, input_record_id, step_seq, stage_id,
  rule_id, rule_version, outcome, evidence_code,
  PRIMARY KEY (run_id, input_record_id, step_seq)

input_output_lineage
  run_id, input_record_id, output_record_id,
  relationship_type, contribution_role
```

This is a **conceptual** schema; extend with tenant/partition, attempt, and concrete types. If one input transitions across multiple decisions over stages, `record_decision` can hold current run state paired with an immutable state-transition event table.

Conceptual query example:

```sql
SELECT
    d.input_record_id,
    d.decision,
    d.reason_code,
    r.step_seq,
    r.rule_id,
    r.outcome,
    r.evidence_code
FROM record_decision d
JOIN record_rule_evaluation r
  ON r.run_id = d.run_id
 AND r.input_record_id = d.input_record_id
WHERE d.run_id = :run_id
  AND d.input_record_id = :input_record_id
ORDER BY r.step_seq;
```

Parameters `:run_id` and `:input_record_id` must be **bound via prepared statements**; query interfaces must check tenant and data-scope authorization before returning answers. Evidence referenced by `evidence_ref` requires retention and access policies—never expose raw payloads by default.

A minimal explanation output might display:

```text
Input: sales/0/104
Decision: QUARANTINED
Reason: REFERENCE_NOT_FOUND
Ruleset: sales-rules-v7
Customer reference: customer-snapshot-42

1. SCOPE_TEST          PASS
2. REQUIRED_CUSTOMER   PASS
3. AMOUNT_FORMAT       PASS
4. POSITIVE_SALE       PASS
5. CUSTOMER_LOOKUP     FAIL (reference.matched=false)
6. QUARANTINE_WRITE    COMMITTED
```

This explanation identifies **the failed condition**, **the snapshot used**, and **proof of quarantine storage**, without exposing restricted customer reference contents.

## 8. When One Input Creates Many Outputs or Many Inputs Create One Output

The Java example above is **one-to-one**. Real pipelines frequently have joins, fan-outs, or `groupingBy` producing **one-to-many** and **many-to-one** relationships.

### 8.1. One-to-Many Joins

One order may join 3 product line items, producing 3 outputs. Explaining **why a row appeared** requires at least:

- Which order input and product line item participated in the join.
- Join keys and reference table/snapshot version.
- Join type (inner, left, ...) and unmatched-key handling.
- Pre/post-join filter rules that might exclude rows.
- The set of `outputRecordId` values generated by one `inputRecordId`.

Never assume a single `outputRecordId` in explanation structures. Store a link table `(inputRecordId, outputRecordId, relationshipType)` or per-partition manifests for large datasets.

### 8.2. Grouping and Many-to-One Aggregation

Example revenue aggregation by customer:

```java
Map<String, BigDecimal> totals = publishedRows.stream()
    .collect(Collectors.groupingBy(
        PublishedRow::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            PublishedRow::amount,
            BigDecimal::add
        )
    ));
```

This snippet is **illustrative** assuming `PublishedRow` has accessors `customerId()` and `amount()`; do not copy-paste it directly onto Section 5's `PublishedRow` record, which uses `segment()` instead of `customerId()`. With Section 5's model, replace the grouping key with `PublishedRow::segment` to aggregate by customer segment.

If total `VIP=800.00`, a solid explanation states:

```text
Output: summary/VIP/2026-11-29
Aggregation: SUM(amount), scale=2
Group key: segment=VIP
Window: [2026-11-29T00:00Z, 2026-11-30T00:00Z)
Input count accepted: 12
Input set reference: manifest/VIP/2026-11-29/v1
Excluded input count and reasons: see decision audit
Reference snapshot: customer-snapshot-42
```

When groups are huge, you need not embed millions of IDs in one document. Store a **manifest or queryable index** with checksums and counts to trace contributing inputs. When a record is dropped by a filter, its own decision trace explains why it is **absent from the group**, rather than guessing from a missing link.

### 8.3. Time-Windowed Results

Windowed streaming must also persist `windowStart`, `windowEnd`, time semantics (event time vs. processing time), watermark, window state, and late-event policy. An event on the `[start, end)` boundary belongs to the window under half-open semantics; if dropped for lateness, record the reason code and relevant watermark/cutoff timestamp.

An aggregate result can be **updated multiple times**. Distinguish output versions or `revision` numbers, before/after values, and `supersedes` links instead of treating updates as unrelated output rows.

## 9. Batch, Streaming, and Distributed Processing: What Changes?

| Aspect | Batch | Streaming | Distributed |
| --- | --- | --- | --- |
| Input scope | Finite files, snapshots, batch IDs | Partitions/offsets, event time, windows | Tasks/partitions/shards and assignment epochs |
| Commit milestone | Batch commit, manifest write | Checkpoints/acks/window close | Per-partition commits or coordinated transactions |
| Late data | Usually lands in next batch | Watermarks and late-event policy | Depends on state/checkpoint coordination |
| Retries | Rerun batch or records | Message redelivery / at-least-once | Worker failover, task replay |
| Extra explanation context | Batch snapshot, input manifest | Offsets, checkpoints, windows, revisions | Task attempts, workers, ownership epochs |

In every mode, separate three identifiers:

1. **`inputRecordId`:** the logical entity being processed, used for reconciliation and deduplication.
2. **`runId`:** an execution run or processing scope, used to locate rulesets and snapshots.
3. **`attemptId`:** a technical execution attempt that can fail and retry.

Never use `attemptId` as `inputRecordId`, or each retry looks like a brand-new record. You can emit multiple `ATTEMPT_STARTED`, `WRITE_TIMED_OUT`, and `RETRY_SCHEDULED` events, yet only one terminal decision takes effect per logical key within contract scope.

**Technical state differs from business disposition:** after rules return `ACCEPTED`, if the sink has not acked, do not record `PUBLISHED`. Use states like `READY_TO_PUBLISH` or `PUBLISH_PENDING`; on timeout, record `UNKNOWN_COMMIT_STATE` and reconcile against the sink by idempotency key before retrying. Timing out a `Future` does not mean the downstream write was canceled.

In multi-worker pipelines, clarify record ownership, checkpoint protocols, duplicate delivery handling, and atomicity between audit persistence and data writes. If audits live in a different DB than the sink, **the sink can succeed while the audit fails**; add reconciliation or a transactional outbox. You cannot achieve exactly-once guarantees merely with an `AtomicLong` or `CompletableFuture`.

## 10. Designing Explainability Without Bottlenecking the Pipeline

Detailed evidence has a cost. Storing every intermediate variable value for billions of records overwhelms I/O and storage while risking data leaks. A practical design tiers data:

- **Mandatory for every record:** identifiers, final disposition, reason codes, versions, output/quarantine references, required lineage fields.
- **Minimal structured evidence:** outcomes of decisive rules; optionally full details for failures or high-criticality business tiers.
- **Deep diagnostics on investigation:** access-controlled input snapshots, full rule evaluations, authorized reference extracts.
- **Logs and distributed tracing:** for infrastructure debugging, linked via correlation IDs without pushing personal data into metric labels.

Any reduction in detail must align with audit requirements. If sampling keeps traces for only 1% of successful cases, **never** promise full per-record explanations for the remaining 99%. Disclose limits publicly or raise storage tiers for business-critical segments.

### Hazards to Control

| Hazard | Consequence | Design Mitigation |
| --- | --- | --- |
| Omitting `rulesetVersion` | Current code cannot reproduce historical decisions | Attach rule and config versions/hashes |
| Omitting join snapshots | Identical inputs yield unexplained different results on rerun | Pin reference snapshots with matching retention |
| Skipping `SKIP` traces | Users assume all rules passed | Emit traces faithful to fail-fast or collect-all semantics |
| Putting raw payloads and secrets into traces | Data leaks and unauthorized access | Minimal evidence, masking, encryption, RBAC |
| Recording `PUBLISHED` on write call | Reports success despite sink failure | Wait for ack/commit; use intermediate states |
| Writing audits and sinks separately without reconciliation | Drift on crashes between the two writes | Transactions, outbox, idempotency, reconciliation |
| Sharing a global mutable `HashMap` in `parallelStream()` | Race conditions and misattributed explanations | Immutable per-record traces persisted safely |
| Generating output IDs from random timestamps on retry | Hard to spot duplicate publications | Stable output keys and explicit revisions |

When parallelizing with the Java Stream API or executors, build an **isolated `Explanation` per record** and avoid sharing mutable `ArrayList<RuleStep>` instances across workers. For error tallies, use thread-safe collectors or metrics; ensure explanation records carry clear logical keys and confirmed writes.

## 11. Testing Explainability

An explainable pipeline must be tested for both **outcomes** and **evidence leading to outcomes**:

1. **Accurate classification:** test valid inputs, missing fields, malformed values, out-of-scope records, and unmatched joins; verify `decision` and `reasonCode`.
2. **Accurate rule order:** when a record violates multiple conditions simultaneously, confirm the trace reflects evaluated and skipped rules per policy.
3. **Accurate versioning:** re-running on a different ruleset/snapshot keeps two distinct explanations without overwriting history.
4. **Accurate lineage:** every output traces back to contributing inputs across joins, groupings, or windows; excluded/quarantined inputs reveal why they did not contribute.
5. **Accurate write states:** simulate sink failures or timeouts; unacknowledged records must never show `PUBLISHED`.
6. **Retries and failover:** replaying the same `inputRecordId` produces no duplicate outputs; attempts are tracked separately.
7. **Access control:** unauthorized users from another tenant cannot read payloads, evidence, or outputs.
8. **Recoverability:** after restarts, audits and sinks reconcile via idempotency keys, checkpoints, and commit markers.

Automated *invariants* to assert:

```text
decision == PUBLISHED   => outputRecordId != null && sinkAckExists
decision == QUARANTINED => quarantineRecordExists
decision == DISCARDED   => reasonCode != null
failed rule => trace includes ruleId, ruleVersion, and evidenceCode
same input + same pinned versions + deterministic rules
    => same decision and identical logical output content
```

The last invariant holds only when **all dependencies** are pinned and computations are deterministic. If outputs depend on system clocks, randomness, live reference tables, or uncontrolled event ordering, incorporate those factors into the explainability contract.

## 12. Hands-On Exercises

**Exercise A — Finding root cause from traces:** extend the Java 17 example to print the `RuleStep` list specifically for `sales/0/104`. Write a brief explanation covering disposition, reason code, reference snapshot, and steps that passed prior to failure. Do not infer customer IDs beyond authorized visible data.

**Exercise B — Changing rules:** suppose the currency rule changes from `scale=2` to `scale=3`. Add an event with value `7.005`, run both versions, and store two explanations with distinct versions. Explain why the outcome changed.

**Exercise C — Aggregated results:** use Java Collections and the Stream API to group 20 transactions by `segment` and sum `BigDecimal` totals. Design an `input_output_lineage` table for each aggregate row; filtered inputs must carry a reason code and stay out of the contributing input set.

**Exercise D — Streaming with retries:** design the state sequence `READ -> VALIDATED -> PUBLISH_PENDING -> PUBLISHED`. When a sink times out before ack, record `UNKNOWN_COMMIT_STATE` and reconcile by output key prior to retry. Record the final publish decision only after verification succeeds.

**Self-check:** an answer to "why did this record produce result X?" is satisfactory when it traces **the input**, **evaluated rules**, **evidence and order**, **versions and reference snapshots**, **output identity**, and **final action confirmation**. That design turns a DATA_PROCESSING pipeline into an auditable, explainable system across normalization, joins, aggregations, asynchronous writes, and distributed execution.
