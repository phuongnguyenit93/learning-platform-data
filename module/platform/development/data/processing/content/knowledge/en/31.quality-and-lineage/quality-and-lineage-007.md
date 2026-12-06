# Distinguishing Quality Warnings from Hard-Stop Conditions

A data processing pipeline may read 100,000 orders, normalize addresses, filter invalid records, join with a product catalog, and compute revenue. Suppose 0.5% of incoming customers lack a phone number and two orders share a duplicate transaction ID. Both are data quality issues, yet they **do not necessarily warrant the same response**:

- Missing phone numbers may only merit a warning if the field is optional and does not corrupt revenue calculations.
- Duplicate transaction IDs may be a **hard stop preventing publication** if the target table requires every transaction to be unique and duplicates risk doubling revenue.

In the **DATA_PROCESSING** module, where pipelines use Java Collections and the Stream API to normalize, filter, transform, group, join, and aggregate, you must separate **quality observations** from **permission to proceed**. The same check can trigger a warning or a stop depending on the data contract, business impact, and agreed thresholds.

This lesson belongs to the **Quality and Lineage** chapter: beyond evaluating data, you must record *why a batch was accepted, warned, or blocked* and trace the origin of that decision.

## 1. Three Foundational Concepts: Check, Finding, and Enforcement Action

First, separate three layers that are often conflated:

1. **Quality check:** a measurable or verifiable rule, e.g., `orderId` must be non-empty, `amount >= 0`, `phone` null rate at most 5%.
2. **Quality finding:** the observed measurement, such as 23/10,000 records missing `phone` or 12 duplicate `orderId` keys.
3. **Enforcement action:** proceed, warn, quarantine bad records, retry, halt sink writes, or halt the entire job.

A **warning** signals that data or operational state has an issue needing attention, while current policy still allows a defined processing scope to proceed. A **hard stop** or *blocking quality gate* is a decision **forbidding the protected step/scope from proceeding** until acceptance criteria are met or an approved exception workflow runs.

> Never assume every single-record failure must kill the entire pipeline. Conversely, never assume routing bad records to quarantine automatically lets the rest of the batch publish safely. **The quality contract dictates impact scope and action.**

### Four Useful Operational States

| State | Meaning | Typical Action |
| --- | --- | --- |
| **PASS** | Satisfies all effective rules. | Proceed / allow publication per workflow. |
| **WARN** | Findings require attention without breaching blocking thresholds. | Proceed within allowed scope, emit alert, track trends. |
| **BLOCK** | Violates a mandatory rule or exceeds a blocking threshold. | Do not commit/publish unaccepted data; remediate or quarantine per policy. |
| **UNKNOWN** | Insufficient evidence to evaluate, or the check failed to run. | Follow risk policy: block if verification is mandatory, or warn if check is non-essential. |

`UNKNOWN` is not `PASS`: failing to measure the duplicate rate does not prove there are no duplicates. For financial safety, access control, or mandatory data invariants, systems generally must **fail closed**: forbid publication whenever evaluation fails.

## 2. When to Warn, When to Hard-Stop?

The decision depends simultaneously on **severity**, **blast radius**, **recoverability**, and **the data contract**.

| Criterion | Leans Toward Warning | Leans Toward Hard Stop |
| --- | --- | --- |
| Business impact | Degrades secondary analytics without altering core figures. | Risks wrong monetary totals, financial statements, reference keys, or data permissions. |
| Field role | Optional field with an agreed default. | Required field, identity key, critical calculation parameter. |
| Reversibility | Data can be backfilled later without side effects. | Target writes are hard to undo or trigger external actions. |
| Violation level | Within defined, monitored tolerance. | Any violation of an absolute rule, or exceeding a blocking threshold. |
| Verifiability | Metrics and error samples suffice for later investigation. | Unable to verify a mandatory condition; essential audit metadata missing. |
| Error scope | A subset of records can be quarantined cleanly without corrupting the rest. | Structural/schema break, wrong join cardinality, untrusted source rendering the whole batch uninterpretable. |

**A context-dependent example:** an empty `email` field may be a warning for a revenue report, yet a blocking error for an e-invoicing job whose contract requires a valid email address for delivery. Never hardcode a fixed "severity" label across every system.

### A Hard Stop Does Not Necessarily Kill the JVM Process

Blocking conditions can apply at one of several boundaries:

- **Record gate:** reject or quarantine one record while valid records proceed.
- **Chunk gate:** roll back / withhold commit of a record chunk when chunk conditions fail.
- **Partition gate:** pause publication for a single customer, date, or source partition.
- **Dataset/publication gate:** allow ingestion into staging while **forbidding promotion of the dataset version** to trusted status.
- **Job gate:** halt the whole job upon violating a mandatory dataset-wide contract.

State clearly **what is being stopped**, rather than emitting a generic "FAIL". For example, keeping ingestion running into a safe zone is reasonable while the quality gate blocks updates to the certified revenue table.

## 3. Designing the Quality Contract Before Setting Thresholds

A **data quality contract** is an agreement among producers, processing teams, and consumers covering required data characteristics. At minimum, each rule should define:

| Element | Purpose | Example |
| --- | --- | --- |
| `ruleId` / version | Stable identifier for auditing and historical comparison. | `DQ-ORD-001 / v3`. |
| Check target | Dataset, schema, column, or relationship measured. | `sales_staging.order_id`. |
| Condition and denominator | Testable predicate and calculation formula. | `duplicate_count / examined_rows`. |
| Evaluation scope/cadence | When and over how much data it runs. | Every batch after full file read. |
| Warning threshold | Point requiring early alert. | `phone` null rate above 2%. |
| Blocking threshold | Point rejecting continuation. | `phone` null rate above 20%, if business demands. |
| Mandatory flag | Absolute invariant vs. tolerable variance. | Empty transaction key: unacceptable. |
| Action | Log, quarantine, retry, block publish, halt job. | Block write to certified table. |
| Owner / escalation path | Who receives alerts and decides remediation. | Transaction data team. |
| Evidence | Input version, counters, error samples, lineage, handling state. | Run ID, checkpoint, rejected record set. |

Thresholds must reflect business meaning, data history, risk appetite, and SLAs—never pick numbers just because they are "round". Invariant rules like non-empty primary keys can set a threshold of 0; statistical traits like geographic share shifts often fit trend warnings better.

### Example Rule Matrix for an Order Pipeline

| Rule | Condition | Warning | Hard Stop | Illustrative Action |
| --- | --- | --- | --- | --- |
| `DQ-01` Transaction key | `orderId` must be non-empty and unique within contract scope. | Not applicable if absolute constraint. | Any empty or duplicate key in the clean dataset. | Block publication of result set; store offending keys for investigation. |
| `DQ-02` Monetary amount | `amount >= 0`; bad records may enter quarantine. | Rejected records exist at rate ≤ 1%. | Rejection rate exceeds 1%. | Quarantine invalid records; block batch if threshold exceeded. |
| `DQ-03` Contact field | `phone` may be null. | Null rate exceeds 2%. | Non-blocking under current revenue report contract. | Warn; track rate per source. |
| `DQ-04` Data freshness | Delay relative to expected schedule. | Late by over 15 minutes. | Late by over 2 hours for reports carrying this SLA. | Warn early; block certifying overdue report. |
| `DQ-05` Amount reconciliation | Total valid input must match total output per rounding rules. | Cannot replace hard check. | Discrepancy exceeds approved currency tolerance. | Block publication and investigate filter/join/aggregate steps. |

Values like 1%, 2%, 15 minutes, and 2 hours **are policy examples only**, not defaults of Java or any framework. Specify exact bounds: `> 1%` differs from `>= 1%`, and 1% of 100 records differs greatly in absolute impact from 1% of one million records.

## 4. Evaluation Model: Measure → Classify → Decide → Enforce

```mermaid
flowchart TD
    A[Source / Batch / Stream] --> B[Normalize and run quality checks]
    B --> C[Quality findings: counts, ratios, evidence]
    C --> D{Mandatory rule violated?}
    D -->|Yes| E[BLOCK: hold in staging / quarantine / halt publish]
    D -->|No| F{Warning threshold exceeded?}
    F -->|Yes| G[WARN: proceed per policy + alert]
    F -->|No| H[PASS: allow next step]
    E --> I[Audit / Lineage / Ownership]
    G --> I
    H --> I
```

Separate the flow into two independent steps:

1. **Pure evaluation:** inspect data, compute metrics, and build a `QualityReport`; perform zero side effects on target systems.
2. **Decision enforcement:** the quality gate reads the report, checks the rule version, and decides to commit/publish, quarantine, or halt the protected scope.

This lets the exact same checks run in unit tests, monitoring, batch jobs, and final verification. Checks never secretly write data during evaluation, and stop behavior can be tested in isolation.

### Decision Precedence

When multiple rules run together, apply precedence:

```text
BLOCK > WARN > PASS
UNKNOWN -> resolve per published fail-open / fail-closed policy
```

If 15 rules PASS, 3 WARN, and 1 BLOCKs, the **overall decision must be BLOCK** for the scope governed by that blocking rule. Never average severities or let a majority of PASS rules override a mandatory failure.

A rule may only be **promoted or demoted in severity** through controlled policy changes recording version, approver, rationale, and effective timestamp. Never quietly disable a gate just because incoming data looks messy.

## 5. Java 17 Example: Separating Quality Findings from Publication Decisions

The example below uses Java Collections to evaluate an order batch **before writing to a target**. Contract assumptions:

- Empty or duplicate `orderId` within the batch is a mandatory violation causing `BLOCK`.
- Null or negative `amount` records must be excluded from the clean dataset and routed to quarantine. If the error rate exceeds **2%** of the batch, the decision is `BLOCK`; at or below 2%, the decision is `WARN`, and a real implementation writes only valid records.
- Empty `phone` is a warning finding that does not block revenue reports.
- Empty batches are blocked in this example because data is expected for a scheduled period; in other systems, an empty batch may be valid.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class QualityGateDemo {
    enum Decision { PASS, WARN, BLOCK }

    record OrderRow(String orderId, BigDecimal amount, String phone) {}

    record QualityReport(
            Decision decision,
            int examinedRows,
            int invalidAmounts,
            int missingPhones,
            int keyViolations,
            double invalidAmountRate,
            List<String> reasons) {}

    static QualityReport evaluate(
            List<OrderRow> rows, double maxInvalidAmountRate) {

        if (maxInvalidAmountRate < 0 || maxInvalidAmountRate > 1) {
            throw new IllegalArgumentException(
                    "maxInvalidAmountRate must be in [0, 1]");
        }

        if (rows.isEmpty()) {
            return new QualityReport(
                    Decision.BLOCK, 0, 0, 0, 0,
                    0.0, List.of("Empty batch; cannot confirm input"));
        }

        Set<String> seenKeys = new HashSet<>();
        int invalidAmounts = 0;
        int missingPhones = 0;
        int keyViolations = 0;

        for (OrderRow row : rows) {
            String key = row.orderId() == null
                    ? "" : row.orderId().trim();

            if (key.isEmpty() || !seenKeys.add(key)) {
                keyViolations++;
            }

            if (row.amount() == null || row.amount().signum() < 0) {
                invalidAmounts++;
            }

            if (row.phone() == null || row.phone().isBlank()) {
                missingPhones++;
            }
        }

        double invalidRate = (double) invalidAmounts / rows.size();
        List<String> reasons = new ArrayList<>();

        if (keyViolations > 0) {
            reasons.add("Blank or duplicate orderId keys: " + keyViolations);
        }
        if (invalidAmounts > 0) {
            reasons.add("Invalid amounts: " + invalidAmounts);
        }
        if (missingPhones > 0) {
            reasons.add("Missing phone: " + missingPhones);
        }

        Decision decision;
        if (keyViolations > 0 || invalidRate > maxInvalidAmountRate) {
            decision = Decision.BLOCK;
        } else if (invalidAmounts > 0 || missingPhones > 0) {
            decision = Decision.WARN;
        } else {
            decision = Decision.PASS;
        }

        return new QualityReport(
                decision, rows.size(), invalidAmounts,
                missingPhones, keyViolations, invalidRate,
                List.copyOf(reasons));
    }

    public static void main(String[] args) {
        List<OrderRow> clean = List.of(
                new OrderRow("O-1", new BigDecimal("120"), "0901000001"),
                new OrderRow("O-2", new BigDecimal("50"), "0901000002"));

        List<OrderRow> warning = List.of(
                new OrderRow("O-3", new BigDecimal("90"), null),
                new OrderRow("O-4", new BigDecimal("20"), "0901000004"));

        List<OrderRow> blocked = List.of(
                new OrderRow("O-5", new BigDecimal("90"), "0901000005"),
                new OrderRow("O-5", new BigDecimal("30"), "0901000006"));

        System.out.println(evaluate(clean, 0.02).decision());   // PASS
        System.out.println(evaluate(warning, 0.02).decision()); // WARN
        System.out.println(evaluate(blocked, 0.02).decision()); // BLOCK
    }
}
```

Here, `evaluate` **only builds the report**; it has not yet persisted data or quarantined bad rows. When integrating into a real pipeline:

1. Use `QualityReport` to emit logs/metrics and write audit records.
2. On `BLOCK`, skip the protected publish step; keep inputs or staging outputs for investigation.
3. On `WARN` caused by bad `amount` values, **actually route** invalid records to quarantine and write only accepted rows. Never push the entire raw input list forward just because the gate allowed continuation.
4. On `PASS`, still uphold transactional, schema, and output-consistency checks covered by the broader contract.

### Why Not Just Use `stream().filter(...)` and Drop Errors?

The snippet below discards evidence of excluded data:

```java
List<OrderRow> accepted = input.stream()
        .filter(row -> row.amount() != null
                && row.amount().signum() >= 0)
        .toList();
```

Keeping only `accepted` without recording `input.size()`, rejected counts, rejection reasons, and records needing reconciliation makes it impossible to explain why output totals differ from input totals. Treat filtering as **an evidenced decision**, never silent removal.

For large datasets, you do not need to materialize the entire input into a `List`. Evaluate across chunks, partitions, streams, or staging tables; just ensure final metrics and batch-wide blocking rules run **before publishing final results**.

## 6. Error Tolerance and Error Budgets: Avoiding Context-Free Thresholds

An error rate alone rarely tells the whole story. Suppose 10 records fail:

- In a 100-record batch, the error rate is 10%.
- In a 1,000,000-record batch, the error rate is 0.001%.

Despite the tiny percentage, a single violation of an absolute rule like a duplicate payment key remains dangerous. Conversely, in non-critical analytics, a small null rate may only need a warning.

A policy can use **combined thresholds**:

```text
WARN  if invalid_count > 0 and invalid_rate <= 1%
BLOCK if invalid_rate > 1% or invalid_count > 500
BLOCK if duplicate_payment_id > 0  (absolute rule)
```

These are illustrative and must be tailored to the domain. Rules must specify:

- **Denominator:** records read, expected records, valid records, or records in the window? Never swap denominators casually when reporting.
- **Boundary:** per file, per job, per partition, 5-minute window, or business day?
- **Counting convention:** does one record with two defects count as one *invalid row* or two *violations*?
- **Empty inputs:** is a 0-record batch valid, a warning, or a block?
- **Measurement stage:** before or after filtering, joins, and deduplication? Transformations alter counts and denominator meaning.
- **Data latency:** data not yet arrived is not necessarily permanently missing.

### Early Alerts via Multi-Tier Thresholds

Example for freshness:

| Delay Relative to Expected Cutoff | Decision | Rationale |
| --- | --- | --- |
| Up to 15 minutes | PASS | Within assumed SLA. |
| Over 15 minutes, up to 120 minutes | WARN | Source shows delay; downstream tolerant consumers may proceed. |
| Over 120 minutes | BLOCK | Do not publish a report carrying a freshness SLA guarantee. |

Use *hysteresis* (anti-flapping) when alerting on noisy metrics: trigger only after consecutive breaching windows, clear only after dropping safely below a recovery level. However, for **invariant blocking gates** (like invalid payment keys), never use hysteresis to delay detection merely to quiet alerts.

## 7. Batch: Pre-Commit Checks and Managing Partial Success

In batch ETL, **dataset-wide completeness** is easy to check once reading finishes. A common pattern:

```mermaid
flowchart LR
    SRC[(Identified source)] --> RAW[Raw / staging]
    RAW --> CHECK[Check schema, keys, error rate]
    CHECK --> GATE{Quality gate}
    GATE -->|PASS / WARN| TRANSFORM[Normalize / join / aggregate]
    TRANSFORM --> RECON[Reconcile totals and counts]
    RECON --> PUB{Eligible to publish?}
    PUB -->|Yes| TARGET[(Certified target table)]
    PUB -->|No| HOLD[Keep staging + report error]
    GATE -->|BLOCK| HOLD
    CHECK --> Q[(Quarantine + reason)]
```

**Order matters:** many pipelines require post-transformation checks: pre-join data may look complete, yet a one-to-many join duplicates rows or grouping skews sums. Thus, place both a **pre-processing gate** and a **post-reconciliation gate**, each governed by its own contract.

When a job permits skipping some records, record both accepted and quarantined counts. For example:

```text
raw_rows       = 100000
accepted_rows  = 99700
rejected_rows  =   300
accepted + rejected = raw_rows
rejected_rate  = 0.30%

Business rule: allow reject <= 0.50%
Action: WARN + quarantine 300 records
Publish: only the 99,700 valid records, after reconciliation
```

Publish only once all criteria finish: counts reconcile, totals match, and the writer commits. If committing across chunks and a late chunk trips a blocking gate, **do not assume earlier chunks rolled back automatically**. Use staging zones, transactional/versioned publishing, or dataset certification flags so unverified data is never read as final.

### Hard Stops and Restartability

- Save `runId`, `datasetVersion`, job parameters, processed positions/offsets, and root errors.
- On rerun, determine what already committed, what remains staged, and use idempotency keys to prevent double writes.
- Re-open a gate only after fixing source data or updating rule policy through controlled governance; keep prior evaluation history.
- For transactions or critical figures, never directly edit output numbers to make metrics look clean while overwriting source trails.

Spring Batch or an orchestration engine can track job state, retries/skips, and checkpoints. Still, **a `COMPLETED` job status does not prove data passed quality contracts**; independent business gates and reconciliation remain essential.

## 8. Streaming: Per-Event, Window, and Partition Gates

In continuous event streams, you cannot wait for "the whole source to end" before checking. Decide the **evaluation boundary**:

- **Per-event:** immediately reject events failing schema/key checks, routing them to a dead-letter queue or quarantine. Other events continue.
- **Per-key or per-partition:** freeze outputs only for the affected customer/source when the contract allows.
- **Per-window:** measure error rates per time window or micro-batch.
- **Per-dataset snapshot:** block publishing an aggregated stream snapshot while ingestion continues.
- **Stream-wide:** halt the entire job only on systemic failures where safe processing is impossible or continued consumption causes widespread corruption.

### Watermarks and Late Data

Suppose you measure missing-key rates in the **event-time** window 10:00–10:05. An event occurring at 10:03 yet arriving at 10:07 still belongs to 10:00–10:05. Therefore:

- Define windows and watermark/allowed-lateness policies matching SLAs.
- Define rules for emitting and revising results upon late arrivals.
- Never declare final error rates from an unclosed window alone.
- Track *late events*, *dropped events*, and *invalid events* separately: late does not mean low-quality.

A quality gate inspecting incomplete data too early blocks falsely. Waiting endlessly for "perfect accuracy" inflates output latency. Choose an explicit **acceptable evaluation latency**.

### Backpressure and Operational Signals

Alerts on high queue lag, slow throughput, or long checkpoints are **pipeline health alerts**. They affect output quality (e.g., freshness) yet are not always data-content violations. If queue lag breaks a mandatory freshness SLA, policy may escalate from WARN to BLOCKING publication of the "latest" snapshot.

Never enter a kill/restart loop across an entire stream over one permanently malformed record. For isolatable defects, capture raw event, reason, and offset to a DLQ and continue per contract; bound retries to avoid getting stuck on a *poison pill* record.

## 9. Lineage and Audits: Explaining Why a Pipeline Was Allowed to Run

**Data lineage** shows which sources and transformations produced an output. Combined with quality reports, lineage answers:

- Which input version, files/partitions, and offsets did this batch read?
- Which rules evaluated it, and under which policy version?
- How many records were filtered, skipped, or quarantined?
- Was the final decision PASS, WARN, or BLOCK? Who approved processing?
- Which target table/partition received the data, and did its commit succeed?
- After fixing bad inputs, did the rerun use identical rules and sources?

A structured audit record can look like:

```json
{
  "runId": "daily-sales-2026-11-29-attempt-1",
  "dataset": "sales_staging",
  "inputVersion": "source-A:2026-11-29:hash-abc",
  "ruleId": "DQ-02",
  "ruleVersion": "v3",
  "scope": "batch:2026-11-29",
  "examinedRows": 100000,
  "invalidRows": 300,
  "invalidRate": 0.003,
  "warnThreshold": 0.0,
  "blockThreshold": 0.005,
  "decision": "WARN",
  "action": "QUARANTINE_INVALID_AND_CONTINUE",
  "quarantineRef": "quarantine/sales/2026-11-29",
  "outputCommit": "PENDING_RECONCILIATION"
}
```

This illustrates audit data structure, not a mandatory standard schema. `warnThreshold: 0.0` means warn on any invalid row, while `blockThreshold: 0.005` blocks when the rate exceeds 0.5%.

**Lineage should point to evidence** rather than copying sensitive payloads into logs. For personal data, use identifiers, appropriate hashes, access controls, and retention policies to enable investigations without exposing phone numbers, emails, or transaction details.

### Handling Business Exceptions

Occasionally, data owners approve releasing a dataset carrying severe warnings or handle emergencies. When policy permits overrides, record at least:

1. Overridden rule and finding, plus affected data/versions.
2. Authorized human or system approver and justification.
3. Effective duration, scope, and mitigating controls.
4. Post-release reconciliation results or remediation plans.

Never allow workflows that "directly edit `status = PASS`" to hide a `BLOCK` in audits. Original check outcomes and exception approvals must remain separate records.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating every null as critical | Halts batches needlessly or drops valid data. | Classify required vs. optional fields per contract. |
| Treating `WARN` identically to `PASS` | Consumers remain unaware of lingering data risk. | Record warnings, metrics, owners, and remediation status. |
| Checking error rates without pinning the denominator | Metrics resist comparison; thresholds can be gamed post-filter. | Document denominator definition, measurement point, and scope. |
| Placing the gate after direct target writes | Catches `BLOCK` too late; hard to retract results. | Use staging and controlled publish/commit mechanisms. |
| Using unlimited skips for every exception | Hides systemic bugs; silently loses data. | Separate data errors from infra errors; cap skips/retries. |
| Disabling rules to quiet alert noise | Loses quality contract protection. | Adjust policies through versioned, approved changes. |
| Logging only "job failed" | Unknown which rule or records failed. | Log `ruleId`, source, metrics, `runId`, and lineage. |
| Blocking an entire streaming job over one bad event | Spikes backlog, causes needless outages. | Gate per event/partition and route to DLQ when contract permits. |
| Treating a check timeout as PASS | Risks publishing unverified data. | Emit `UNKNOWN` with fail-closed policy at mandatory gates. |
| Restarting a job without reconciling prior writes | Risks duplicate or missing data. | Persist checkpoints, commit statuses, and idempotency keys. |

## 11. Self-Check Scenarios

**Scenario A.** A revenue report has 5% records missing phone numbers, yet `phone` is optional and unused in calculations. Should the entire batch stop?

**Hint:** Do not auto-stop. Under the illustrative contract, emit `WARN`, track the rate by source, and work on upstream improvement. If another job requires `phone`, that job's policy may be `BLOCK`.

**Scenario B.** A pipeline ingests 2 million orders and detects 1 duplicate payment ID. The duplicate rate is tiny. Can it be ignored because it is "under 1%"?

**Hint:** Not if unique payment keys are an absolute invariant. Statistical tolerance never replaces hard invariants; quarantine/reconcile and block the affected publication scope.

**Scenario C.** A job has two checks: 5% null phones → `WARN`, revenue reconciliation mismatch → `BLOCK`. What should the final decision be?

**Hint:** `BLOCK` for the protected dataset; retain both the `WARN` and `BLOCK` findings for full investigation. Never ignore blocking checks just because other checks passed.

**Scenario D.** In a Kafka stream, 10 events for window 12:00–12:05 arrive late after error rates were computed. Should measurements update?

**Hint:** Depends on watermark, allowed lateness, and result revision/re-emission policy. Mark clearly whether metrics are provisional or final; never assume numbers at 12:05 are immutable.

**Scenario E.** The uniqueness check hits a connection error and returns no result while all other checks PASS. May financial data be published?

**Hint:** If uniqueness is a mandatory constraint, status is `UNKNOWN` and policy should fail closed at the publication gate. Log the check error and retry; never turn `UNKNOWN` into `PASS`.

## 12. Checklist for Designing a Reliable Quality Gate

Before running a data pipeline in production, answer:

- **Contract:** which rules block, which warn, what are the thresholds, and who owns them?
- **Scope:** evaluated per record, chunk, partition, batch, or window? What does `BLOCK` halt?
- **Measurement:** are denominators, measurement timing, counts, and error handling consistent?
- **Action:** where do `WARN` alerts go? Where does `BLOCK` hold data? Are quarantine and retries configured?
- **Consistency:** what happens to data written before a late gate fails? Are staging, commits, and idempotency in place?
- **Traceability:** are `runId`, `ruleVersion`, input/output versions, checkpoints, reasons, and evidence saved?
- **Recovery:** who resolves failures, when do checks re-run, and how do gates re-open without duplicate writes?
- **Verification:** are PASS, WARN, BLOCK, UNKNOWN, late data, and check-system failures all tested?

**Key takeaway:** A **quality warning** detects and tracks risk while allowing the pipeline to proceed within contract bounds. A **hard-stop condition** is a quality gate blocking publication or continuation when unacceptable errors could occur. The distinction comes from **contracts, thresholds, impact severity, and execution boundaries**, not error names alone. For reliable DATA_PROCESSING pipelines, pair every decision with metrics, proper quarantine, output reconciliation, and verifiable lineage.
