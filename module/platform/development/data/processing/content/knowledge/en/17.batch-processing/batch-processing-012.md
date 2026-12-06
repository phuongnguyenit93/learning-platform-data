# Reconciling Input, Success, Rejected, and Failed Record Counts

> **Chapter:** Batch Processing  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joins, and aggregation combining Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, load throttling, errors, and result verification.

A batch reads 11 transactions and writes 3 valid transactions to a report. Where did the remaining 8 transactions go? Two might be excluded because they were unpaid, one might be a redelivery, and five might carry malformed data or conflicts. If the job only logs `processed = 11` and `written = 3`, operators cannot tell whether the discrepancy is **expected filtering behavior** or **unintended data loss**.

**Record-count reconciliation** means defining a processing boundary, specifying **non-overlapping** outcome states, and verifying that every entering record was accounted for or explicitly flagged as unprocessed. This is a data quality contract, not merely a few dashboard counters.

In this lesson, for a completed batch where **every input record receives exactly one final decision**, we use the invariant:

\[
N_{\text{input}} = N_{\text{success}} + N_{\text{rejected}} + N_{\text{failed}}.
\]

This formula holds when all quantities measure **record occurrences at the same boundary**, and the three outcomes are mutually exclusive and collectively exhaustive over the input. When a job stops midway with unread records, or when joins/`flatMap` change row counts, **do not apply this formula mechanically**; track unprocessed counts or reconcile stage by stage.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Define `input`, `success`, `rejected`, and `failed` counters precisely under a concrete batch contract.
2. Distinguish **policy-based rejections** from **bad-data failures**, **technical failures**, and **jobs halted before finishing input**.
3. Construct one `Decision` per record storing reason codes and verify `input = success + rejected + failed` without double-counting.
4. Use Java 17, `record`, `Map`, `List`, the `Stream API`, `Collectors.groupingBy`, and `BigDecimal` to produce reconciliation reports.
5. Identify points that alter row counts: `filter`, dedup, `flatMap`, one-to-many joins, group/aggregate, windows, and revision updates.
6. Reconcile across partitions, retries, source offsets/checkpoints, and sink commits without counting an event multiple times.
7. Write tests for success, bad data, conflicts, duplicates, missing data, aborts, retries, and monetary invariants.

## 2. Before Counting, Define the **Counting Unit**

Counts may measure **messages**, **CSV rows**, **logical records**, **unique event IDs**, **current transactions**, or **joined output rows**. These quantities cannot be added or subtracted until converted to the same unit.

| Count Name | Unit That Must Be Stated | Example |
| --- | --- | --- |
| `source_messages` | Messages read from queue/topic | One event redelivered twice produces two messages |
| `input_records` | Logical records entering the batch | A CSV record with a quoted newline is still **one** record |
| `unique_event_ids` | Unique event IDs after key resolution | Two messages sharing an ID collapse into one business event |
| `accepted_records` | Records accepted per stage contract | Can differ from rows committed to sink |
| `joined_rows` | Rows emitted after join | One-to-many join can multiply rows |
| `aggregate_groups` | Groups after `groupingBy` | One million transactions may yield 20 regions |
| `sink_committed_rows` | Rows durably persisted and visible post-commit | Retries may overwrite same key or create new versions |
| `processing_attempts` | Execution tries including retries | Not synonymous with unique events |

Suppose a file contains 1,000 logical records, of which 40 are redeliveries of earlier records. You can have `input_records = 1000` and `unique_event_ids = 960`. Both are right if labeled explicitly. Never compute `1000 - 960 = 40` and call all 40 "errors": per policy, those 40 may be **REJECTED_DUPLICATE**, while records sharing an ID with conflicting payloads should be classified **CONFLICT**.

### Specific Boundaries of This Lesson

In the main example:

- **One input line** counts as **one logical record**, in the simplified format `eventId|status|region|amount`.
- `inputCount` is the number of lines passed to the processor; with real files, the parser defines record boundaries and counts at intake.
- Each row receives **one and only one** decision: `SUCCESS`, `REJECTED`, or `FAILED`.
- `SUCCESS` means a valid record accepted into the example's **in-memory report**; there is no external sink or transaction yet.
- `REJECTED` means the record was understood and evaluated, yet **excluded from revenue** per published policy.
- `FAILED` means the record cannot be accepted due to parse, validation, or data conflict; requires side output/quarantine/reconciliation. This is a **handleable record-level failure**, not a fatal whole-job crash.
- If an unexpected failure forces the batch to **ABORT**, that is a **job-level status**. Never mark unread rows `FAILED` just to make sums balance.

## 3. Three Mutually Exclusive Final Outcomes

A consistent classification model:

| Outcome | Meaning | Examples | Contributes Revenue Here? |
| --- | --- | --- | --- |
| **SUCCESS** | Valid record passing all rules with complete info | `PAID`, valid keys, parsed amount, non-duplicate | Yes |
| **REJECTED** | Evaluated record intentionally dropped by policy | `CANCELLED`, canonical identical duplicate | No |
| **FAILED** | Malformed, conflicting, or uninterpretable per contract | Bad amount, missing columns, invalid region, same ID differing payload | No |

Outcomes must carry granular **reason codes**, such as:

- `SUCCESS/ACCEPTED`.
- `REJECTED/NOT_PAID`, `REJECTED/DUPLICATE`.
- `FAILED/SCHEMA`, `FAILED/BAD_AMOUNT`, `FAILED/UNKNOWN_REGION`, `FAILED/CONFLICT`.

If a record has both `status = CANCELLED` and an unparseable `amount`, it satisfies both "policy exclusion" **and** "invalid data." To prevent double-counting, **evaluation priority must be defined**. Here parse/schema/validation runs first, then dedup/conflict, and finally status policy. Thus that record becomes `FAILED/BAD_AMOUNT`, never simultaneously `REJECTED/NOT_PAID`.

This is a published choice, not universal dogma. Another pipeline might filter before parsing unused columns, provided the contract states it explicitly and accepts whether bad data goes unseen.

### Why Avoid Two Independent Filters?

Suppose a program writes:

```java
long rejected = rows.stream()
    .filter(row -> !row.isPaid())
    .count();

long failed = rows.stream()
    .filter(row -> !row.isValidAmount())
    .count();
```

A row with both `!isPaid()` and `!isValidAmount()` gets counted in **both** buckets. Then `input = success + rejected + failed` breaks even though each individual filter count looks reasonable.

**Fix:** define one prioritized decision function returning **a single Disposition** per record; if tracking multiple faults on one record is needed, treat that as a separate **multi-label diagnostics** system rather than summing fault counts as failed record counts.

## 4. Reconciling at Pipeline Boundaries

A DATA_PROCESSING pipeline can span several stages:

```mermaid
flowchart TD
    A["Input records / source offsets"] --> B["Parse & validate"]
    B -->|Invalid| X["FAILED + reason + quarantine"]
    B -->|Valid| C["Normalize keys / amounts"]
    C --> D["Dedup and conflict check"]
    D -->|Matches valid record| Y["REJECTED / DUPLICATE"]
    D -->|Conflict| X
    D -->|Candidate record| E{"Meets business rules?"}
    E -->|No| Z["REJECTED / POLICY"]
    E -->|Yes| F["SUCCESS candidate"]
    F --> G["Group / aggregate by region"]
    G --> H["Validate invariants / reconcile"]
    H --> I["Commit result if batch complete"]
    X --> J["Decision ledger + metrics"]
    Y --> J
    Z --> J
    I --> J
```

Never compare `N_input` at the start directly to `N_output` at the end **while ignoring** cardinality-changing stages.

| Stage | Count Behavior | Proper Reconciliation |
| --- | --- | --- |
| Parse + validate | One record → valid or invalid | `N_in = N_valid + N_invalid` when all classified |
| Policy filter | One valid record → pass or reject | `N_valid = N_pass + N_policy_reject` |
| Dedup by ID | N deliveries → unique candidates + duplicates/conflicts | Keep clear reasons and key/revision scope |
| 1-to-1 `map` | One input emits one output | `N_out = N_in` if no errors or branches |
| `flatMap` / multi-tag | One input emits 0–many outputs | Track **assignments**; don't expect equality with input |
| Many-to-one join | Each row has 0 or 1 match | `N_in = N_matched + N_unmatched` when outcomes retained |
| One-to-many join | One input can emit multiple rows | `N_join = Σ_i matchCount(i)` (inner join) |
| Group/aggregate | N rows collapse into K groups | `K` is not processed row count; track `sum(countByGroup)` |
| Top-K | Keep at most K sorted results | Track candidates before/after selection; don't call the rest errors |
| Sink | Staging/commit can retry/roll back | Reconcile **committed** outputs, not write call count |

### Separating Stage Counters from Final Dispositions

A single record may pass `PARSED_OK`, `DEDUP_OK`, `FILTER_PASSED`, and `SUCCESS`. Those are **four stage observations of one record**, not four successful records. *Stage throughput* counters can overlap for monitoring; *terminal disposition* counters must be mutually exclusive for reconciliation.

Never sum `parsed_success + dedup_success + filter_success + sink_success`. Instead, trace state transitions and verify conservation at each branch.

## 5. An 11-Record Illustrative Dataset

Assumptions: `eventId` is case-sensitive; `region` accepts only `HCM` or `HN` after `strip + UPPERCASE`; `amount` is non-negative with up to 2 decimal places; each `eventId` has **one valid canonical payload** per batch.

| Row | Simplified Input | Outcome | Reason |
| ---: | --- | --- | --- |
| 1 | `e1\|PAID\|HCM\|100.00` | SUCCESS | Valid payment |
| 2 | `e2\|PAID\|HN\|50.00` | SUCCESS | Valid payment |
| 3 | `e3\|CANCELLED\|HCM\|20.00` | REJECTED | `NOT_PAID` |
| 4 | `e1\|PAID\|HCM\|100.0` | REJECTED | `DUPLICATE`: equivalent after normalization |
| 5 | `e4\|PAID\|HCM\|oops` | FAILED | `BAD_AMOUNT` |
| 6 | `broken` | FAILED | `SCHEMA` |
| 7 | `e5\|PAID\| HCM \|0.00` | SUCCESS | Zero amount valid |
| 8 | `e6\|PAID\|HN\|-5.00` | FAILED | `BAD_AMOUNT`: negative |
| 9 | `e2\|PAID\|HN\|55.00` | FAILED | `CONFLICT`: same ID, different amount |
| 10 | `e7\|CANCELLED\|HN\|0.00` | REJECTED | `NOT_PAID` |
| 11 | `e8\|PAID\|DN\|10.00` | FAILED | `UNKNOWN_REGION` |

Results after evaluating **all** 11 rows:

```text
N_input    = 11
N_success  =  3  (rows 1, 2, 7)
N_rejected =  3  (rows 3, 4, 10)
N_failed   =  5  (rows 5, 6, 8, 9, 11)
Total      =  3 + 3 + 5 = 11
```

Accepted revenue (under example contract) is `HCM = 100.00` and `HN = 50.00`; row `e5` with amount 0 is still `SUCCESS`, not missing. Excluded and failed rows **contribute nothing to revenue**.

Note: `e2` was accepted at row 2 before the conflict appeared at row 9. The example policy **keeps the first valid record in the batch and marks later conflicting arrivals FAILED for investigation**; this is **not** suitable for every financial system. If conflicts on an event ID must invalidate all occurrences of that key, **quarantine the whole key**, retract prior contributions, and recompute counters/outputs accordingly. Never merely label row 9 while keeping `e2`'s revenue if policy requires voiding `e2`.

## 6. Java 17: Single-Pass Classification, Reconciling Counts and Monetary Totals

The standalone Java 17 program below parses the educational `eventId|status|region|amount` format rather than general CSV.

**Example contract:**

- One row produces one `Decision`.
- Parsing, validation, and normalization precede dedup.
- Within a batch, the first occurrence of a valid ID becomes the candidate; canonical duplicates become `REJECTED/DUPLICATE`; differing payloads on the same ID become `FAILED/CONFLICT`.
- Valid `CANCELLED` rows become `REJECTED/NOT_PAID`. Valid, non-duplicate `PAID` rows become `SUCCESS`.
- Only `SUCCESS` contributes money to `revenueByRegion`.
- Output returns as an immutable snapshot; `seen` lives only for one invocation.
- No external sink exists; "success" in code means **in-memory classification and aggregation success**, not a DB transaction commit.

Save as `BatchReconciliationDemo.java` and run on Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class BatchReconciliationDemo {
    enum Status { PAID, CANCELLED }
    enum Disposition { SUCCESS, REJECTED, FAILED }

    record Event(
        String id, Status status,
        String region, BigDecimal amount
    ) {}

    record Decision(
        int rowNumber,
        Disposition disposition,
        String reason,
        Event event
    ) {}

    record Report(
        long inputCount,
        long successCount,
        long rejectedCount,
        long failedCount,
        Map<String, Long> countByReason,
        Map<String, BigDecimal> revenueByRegion,
        List<Decision> decisions
    ) {
        Report {
            countByReason = Map.copyOf(
                Objects.requireNonNull(countByReason));
            revenueByRegion = Map.copyOf(
                Objects.requireNonNull(revenueByRegion));
            decisions = List.copyOf(
                Objects.requireNonNull(decisions));

            long classified = Math.addExact(
                Math.addExact(successCount, rejectedCount),
                failedCount
            );
            if (classified != inputCount ||
                decisions.size() != inputCount) {
                throw new IllegalArgumentException(
                    "Unreconciled batch");
            }
        }
    }

    static Event parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("NULL_LINE");
        }

        String[] cells = raw.split("\\|", -1);
        if (cells.length != 4) {
            throw new IllegalArgumentException("SCHEMA");
        }

        String id = cells[0].strip();
        if (!id.matches("[A-Za-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("BAD_ID");
        }

        Status status;
        try {
            status = Status.valueOf(
                cells[1].strip().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException badStatus) {
            throw new IllegalArgumentException("BAD_STATUS");
        }

        String region = cells[2].strip()
            .toUpperCase(Locale.ROOT);
        if (!Set.of("HCM", "HN").contains(region)) {
            throw new IllegalArgumentException("UNKNOWN_REGION");
        }

        String amountText = cells[3].strip();
        if (amountText.length() > 20 ||
            !amountText.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("BAD_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        // Fixed scale ensures record equals treats
        // "100.0" and "100.00" identically.
        return new Event(id, status, region, amount);
    }

    static Report run(List<String> rawRecords) {
        Objects.requireNonNull(rawRecords, "rawRecords");

        // Local state: never leaks into subsequent runs.
        Map<String, Event> seen = new HashMap<>();
        List<Decision> decisions = new ArrayList<>();

        for (int index = 0; index < rawRecords.size(); index++) {
            int rowNumber = index + 1;
            Event event;

            try {
                event = parse(rawRecords.get(index));
            } catch (IllegalArgumentException badRecord) {
                decisions.add(new Decision(
                    rowNumber, Disposition.FAILED,
                    badRecord.getMessage(), null
                ));
                continue;
            }

            Event previous = seen.putIfAbsent(
                event.id(), event);

            if (previous != null) {
                if (previous.equals(event)) {
                    decisions.add(new Decision(
                        rowNumber, Disposition.REJECTED,
                        "DUPLICATE", event
                    ));
                } else {
                    decisions.add(new Decision(
                        rowNumber, Disposition.FAILED,
                        "CONFLICT", event
                    ));
                }
                continue;
            }

            if (event.status() != Status.PAID) {
                decisions.add(new Decision(
                    rowNumber, Disposition.REJECTED,
                    "NOT_PAID", event
                ));
                continue;
            }

            decisions.add(new Decision(
                rowNumber, Disposition.SUCCESS,
                "ACCEPTED", event
            ));
        }

        long success = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.SUCCESS)
            .count();
        long rejected = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.REJECTED)
            .count();
        long failed = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.FAILED)
            .count();

        Map<String, Long> reasons = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::reason,
                Collectors.counting()
            ));

        Map<String, BigDecimal> revenue = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.SUCCESS)
            .map(Decision::event)
            .collect(Collectors.toMap(
                Event::region,
                Event::amount,
                BigDecimal::add
            ));

        return new Report(
            rawRecords.size(), success, rejected, failed,
            reasons, revenue, decisions
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> input = List.of(
            "e1|PAID|HCM|100.00",
            "e2|PAID|HN|50.00",
            "e3|CANCELLED|HCM|20.00",
            "e1|PAID|HCM|100.0",
            "e4|PAID|HCM|oops",
            "broken",
            "e5|PAID| HCM |0.00",
            "e6|PAID|HN|-5.00",
            "e2|PAID|HN|55.00",
            "e7|CANCELLED|HN|0.00",
            "e8|PAID|DN|10.00"
        );

        Report result = run(input);

        check(result.inputCount() == 11, "Input count");
        check(result.successCount() == 3, "Success count");
        check(result.rejectedCount() == 3, "Rejected count");
        check(result.failedCount() == 5, "Failed count");
        check(result.decisions().size() == input.size(),
            "Every input needs one decision");
        check(result.countByReason().get("DUPLICATE") == 1L,
            "Duplicate count");
        check(result.countByReason().get("CONFLICT") == 1L,
            "Conflict count");
        check(result.revenueByRegion().get("HCM").compareTo(
            new BigDecimal("100.00")) == 0,
            "Wrong HCM revenue");
        check(result.revenueByRegion().get("HN").compareTo(
            new BigDecimal("50.00")) == 0,
            "Wrong HN revenue");

        BigDecimal acceptedTotal = result.decisions().stream()
            .filter(d -> d.disposition()
                == Disposition.SUCCESS)
            .map(d -> d.event().amount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal groupedTotal = result.revenueByRegion()
            .values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        check(acceptedTotal.compareTo(groupedTotal) == 0,
            "Amount reconciliation failed");

        // Rerunning fixed input never inherits seen or counters
        // from prior calls.
        check(result.equals(run(input)), "Replay mismatch");

        System.out.println(
            "INPUT=" + result.inputCount() +
            " SUCCESS=" + result.successCount() +
            " REJECTED=" + result.rejectedCount() +
            " FAILED=" + result.failedCount()
        );
        System.out.println("HCM=" +
            result.revenueByRegion().get("HCM"));
        System.out.println("HN=" +
            result.revenueByRegion().get("HN"));
        System.out.println("Reconciliation: PASS");
    }
}
```

Expected output:

```text
INPUT=11 SUCCESS=3 REJECTED=3 FAILED=5
HCM=100.00
HN=50.00
Reconciliation: PASS
```

### Design Explanation

1. `Decision` captures a `rowNumber` and exactly one `Disposition`. For parse failures, `event = null` while preserving reason code and line number for triage; never invent a dummy `Event` with amount 0.
2. `parse` validates all fields before business exclusions apply. `strip` and region uppercasing follow defined rules; `amount` scales to `BigDecimal` scale 2, giving `100.0` and `100.00` the same canonical payload.
3. Local `seen` captures the first valid parsed record per ID, even if `CANCELLED`. Subsequent occurrences check against it before status policy runs; later records never silently override.
4. Two occurrences of an ID with differing payloads become `FAILED/CONFLICT`. This is a **first-valid-seen rule for the example**, sensitive to encounter order. If order independence is required, collect all candidates per ID and arbitrate via authoritative revisions before publishing.
5. `countByReason` counts occurrences per reason, while `successCount/rejectedCount/failedCount` are **three mutually exclusive buckets**. `sum(countByReason.values()) == inputCount` holds because each decision carries one reason here.
6. `revenueByRegion` ingests only `SUCCESS` decisions; `Collectors.toMap` with `BigDecimal::add` explicitly sums same-region amounts. If a region had zero valid transactions, it may be **absent** from the map rather than throwing a null addition error.
7. `Report` defensively copies maps and lists via `Map.copyOf`/`List.copyOf` to protect report structure. `Event`, `Decision`, and `BigDecimal` are immutable.
8. Each invocation allocates fresh `seen` and `decisions`, avoiding cross-batch contamination. That does **not** replace sink write idempotency; this demo has no sink.
9. Counts and monetary totals reconcile **independently**. Correct `inputCount` does not prove revenue accuracy; using `BigDecimal` does not prove zero dropped rows.

**Important limitation:** storing all `Decision` objects in a list consumes memory proportional to record count; suited for small audit batches and illustration. For massive batches, stream decisions to a durable side-output sink and keep only keyed counters/accumulators in RAM, coordinating decision writes with result commits consistently.

## 7. Distinguishing Count Reconciliation from Value Reconciliation

Even when:

\[
N_{\text{input}}=N_{\text{success}}+N_{\text{rejected}}+N_{\text{failed}},
\]

the pipeline can still miscalculate money if it picks wrong values, rounds incorrectly, or multiplies rows in joins.

For a successful stage where each valid event contributes one same-unit amount:

\[
\sum_{\text{accepted events}}\text{amount}
=\sum_{\text{groups}}\text{amountTotal}.
\]

When grouping by `region` and `windowStart`, every event in a tumbling window belongs to **one key pair**; grouped totals must match accepted event totals after applying identical rounding/unit rules.

### Never Treat FAILED Amounts as Zero

A row with `amount="oops"` is not a zero-dong transaction. Substituted into `BigDecimal.ZERO` to avoid exceptions, the report hides data corruption and invents bogus group entries. Keep `FAILED/BAD_AMOUNT` decisions and track **unquantifiable error volume** separately instead of pretending bad money equals 0.

### Revision Updates Can Alter Totals Without Changing Row Counts

Suppose an order was `PAID amount=100`, and a valid revision amends it to `120`. In a **current-state snapshot**, it remains **one** accepted transaction with final amount 120. In a **correction event log**, never add 100 and 120 as two separate revenues; upsert final state or emit a `+20` delta.

Count and amount reconciliation formulas must match the chosen **event model** or **state model**. A correction event may subtract from an old group and add to a new group without turning two input events into two final business transactions.

## 8. Record-Level Errors vs. Whole-Batch Failures

This is one of the easiest places to make operational mistakes.

### 8.1. Handled Record-Level Errors

If one record has an invalid amount, code records `Decision(FAILED, BAD_AMOUNT)`, routes the raw record to quarantine, and continues reading. The batch **can finish** with an explicit failed rate if policy allows.

The main example receives 11, classifies all 11, with 5 failed. Job status might be `COMPLETED_WITH_RECORD_ERRORS` rather than `FAILED_JOB` when business rules permit and decisions/quarantine commit durably.

### 8.2. Job-Level Errors Leaving Unprocessed Data

Suppose a source manifest lists 100 logical records, and the job crashes after 40:

```text
N_expected  = 100   (from authoritative manifest)
N_attempted = 40
N_unread    = 60
```

Suppose the 40 attempted comprise 25 success, 10 rejected, and 5 failed. Two distinct invariants apply:

\[
N_{\text{attempted}} = 25+10+5 = 40
\]

and, **only if the manifest of 100 is trustworthy**:

\[
N_{\text{expected}}=N_{\text{attempted}}+N_{\text{unread}}=40+60.
\]

Never convert the 60 unread rows into `FAILED`. They were never inspected; mislabeling them corrupts retry handling and misleads operators about data quality.

The job status here is `ABORTED` or `INCOMPLETE`; **never publish a final report** claiming all 100 were processed. If 25 outputs reached staging, roll back/discard staging or use a recoverable commit protocol. `successCount=25` describes **computed decisions**, not sink-committed outputs.

### 8.3. Publication State vs. Classification State

A clean model:

| Job Status | Condition | Is Final Reconciliation Complete? |
| --- | --- | --- |
| `RUNNING` | Unclassified records remain | No |
| `ABORTED` | Halted by infra fault or cancellation | No; report attempted/unprocessed |
| `VALIDATED` | All decisions and invariants pass | Not yet; awaits commit |
| `COMMITTED` | Results and ledger/metrics published per protocol | Yes, within commit scope |
| `COMMITTED_WITH_RECORD_ERRORS` | Committed with `FAILED` records quarantined per policy | Yes, reporting error rate and alert status |
| `COMMIT_UNKNOWN` | Communication lost; sink commit state unknown | Never blindly retry additively; reconcile sink state |

Some systems require `failedCount=0` to commit; others tolerate failures below a cap. **Quality thresholds** are separate business rules, not replacements for reconciliation equations.

## 9. Storing Evidence: Decision Ledgers and Reason Codes

Counters answer "how many," while a **decision ledger** answers "which record and why."

Audit records should include appropriate fields:

| Field | Meaning |
| --- | --- |
| `runId` and `attemptId` | Distinguishes logical job from attempt; avoids mixing retries |
| `sourceId`, partition, offset/file, row number | Traces back to origin; row number doesn't replace event ID |
| `eventId`/`revision` when valid | Business key and version |
| `disposition` | Exactly one of SUCCESS/REJECTED/FAILED |
| `reasonCode` | `ACCEPTED`, `DUPLICATE`, `BAD_AMOUNT`, `CONFLICT`... |
| `policyVersion`, `schemaVersion` | Explains classification; enables replay |
| `referenceVersion` | Reference table used during join/enrichment |
| `processedAt` and event time | Tracks lag; never use processing time as revision |
| `outputId` or commit marker | Links decision to published result |
| `qualityDetails` | Schema/field failure info for triage without exposing raw PII |

You need not dump raw failing payloads into public logs. Keep IDs, fingerprints, source locations, reasons, and pointers to access-controlled raw archives.

### Reason Is a Secondary Attribute, Not a Second Disposition

If a record lacks currency and has a bad amount, you can record **multiple diagnostic codes** to help upstream fix data. Yet summary tables still require **one primary disposition**. When tallying multi-reason diagnostics, `sum(reason_count)` can exceed `failedCount`; explicitly label that metric as counting **fault occurrences**, not **failed records**.

### Reconciling Metrics by Reason

In a single-reason-per-decision model like the Java demo:

\[
N_{\text{failed}}=
N_{\text{SCHEMA}}+N_{\text{BAD\_AMOUNT}}
+N_{\text{UNKNOWN\_REGION}}+N_{\text{CONFLICT}}
+\cdots
\]

and likewise for `REJECTED`. For this to hold, reasons must map uniquely to one disposition instead of sharing one code across two outcomes.

## 10. When `filter`, Dedup, and Joins Shift Row Counts

### Filter

```java
List<Event> paid = events.stream()
    .filter(event -> event.status() == Status.PAID)
    .toList();
```

This reveals only the **remaining** count. To explain where dropped rows went, classify them during filtering or reconcile across the boundary:

\[
N_{\text{afterValidate}} =
N_{\text{paid}} + N_{\text{filteredByPolicy}}.
\]

If a row fails status parsing, that is a pre-filter parse error; never lump it into `NOT_PAID`.

### Dedup

A `HashSet` or `distinct` removes duplicates by identity/`equals`; yet **same key** and **same payload** differ. Two rows sharing an `eventId` with differing amounts hide a conflict under "first wins." Use `CONFLICT` or authoritative version resolution.

If a redelivered event arrives 3 times, in terms of **input deliveries** there is 1 accepted and 2 rejected duplicates. In terms of **unique business events**, there is 1 ID. Dropping duplicates does not mean source records failed.

### Joins

One transaction matching 3 reference rows produces 3 joined rows. Checking `N_input == N_joined` directly breaks on join semantics. For an inner join:

\[
N_{\text{joined}}=\sum_{i=1}^{N_{\text{input}}}m_i,
\]

where `m_i` is the match count of input row `i`. In a uniqueness-verified many-to-one join, `m_i` is 0 or 1, allowing `matched + unmatched = input` per **input record**.

If a contracted many-to-one pipeline emits 3 rows for one input, the reference table has duplicate keys and will inflate revenue. Check cardinality before aggregating instead of hiding it by tweaking counters.

### Grouping and Aggregation

`groupingBy(region, counting())` reduces `N` transactions into `K` groups. `K` need not equal `N`. The proper invariant is:

\[
\sum_{g\in\text{groups}}\operatorname{count}(g)
= N_{\text{accepted}},
\]

provided every accepted record belongs to **one** group with no prior row expansion.

With multi-label/`flatMap`, one record contributes to multiple groups; total label assignments exceed accepted count, requiring separate `assignmentCount` and `uniqueAssignedCount` metrics.

## 11. Partition and File Reconciliation in Large Batches

A batch may span many files or partitions, each keeping identically defined counters:

| Partition | Input | Success | Rejected | Failed | Reconciliation |
| --- | ---: | ---: | ---: | ---: | --- |
| part-0 | 1,000 | 900 | 70 | 30 | 1,000 = 900 + 70 + 30 |
| part-1 | 500 | 430 | 50 | 20 | 500 = 430 + 50 + 20 |
| part-2 | 750 | 700 | 40 | 10 | 750 = 700 + 40 + 10 |
| **Total** | **2,250** | **2,030** | **160** | **60** | **2,250 = 2,030 + 160 + 60** |

A matching batch total **does not prove** every partition is healthy. Missing 10 rows in one partition and double-counting 10 in another still sums right globally. Verify **each source/partition** first before rolling up to the whole job.

### Boundaries to Document

- **Input snapshot**: which files/offsets belong to the batch? Live source edits make intake counts unstable.
- **Logical records**: does any parser split one message into many records or combine many into one?
- **Partition ownership**: during rebalances/retries, two workers might read one record; which attempt owns the metric?
- **Unique event ID**: for global dedup, partitions must resolve keys together; local dedup doesn't ensure global uniqueness.
- **Error data**: were quarantined records durably stored or only counted in RAM?
- **Output commit**: do counted decisions match actually committed sink records?

### Never Sum Counters Across Retry Attempts

Suppose `part-1` has 500 inputs. Attempt A processes 300 rows and crashes; attempt B reruns all 500 and commits. Summing counters from A and B displays `input=800` for a 500-record partition.

Separate:

- **Attempt metrics**: measure compute work, cost, and stability; may exceed logical records.
- **Committed logical metrics**: include only accepted committed attempts or idempotently merged results.

Final reports should carry `jobId`, `inputSnapshotId`, `attemptId`, and commit/version so every counter's origin is traceable. Failed attempts keep diagnostic logs without polluting committed business metrics.

## 12. Batch Commit: Reconcile Before or After Sink Write?

Depending on architecture, a batch can:

1. Write decisions and results to **staging**.
2. Verify count equations, monetary sums, schemas, duplicates, and quality thresholds.
3. Commit/publish official outputs via transactions or manifests.
4. Emit `committed_success` metrics and `COMPLETED` status only once commit confirms.

Marking `SUCCESS` right after parsing before DB writes leaves in-memory counts high while nothing is committed. End-to-end reconciliation requires **two metric tiers**: processing decisions and published outputs.

### Two-Tier Model

| Tier | Question | Example |
| --- | --- | --- |
| **Classification reconciliation** | Was every input classified exactly once? | `11 = 3 + 3 + 5` |
| **Publication reconciliation** | Did accepted/quarantined outputs commit in matching counts? | 3 accepted results and 5 quarantine records exist per policy |

If rejected audits are also persisted, total rows written across all sinks exceed 3; never label the sum across every sink as "successful records." Each sink serves a distinct role with its own unit.

### Never Purge Audit Ledgers During Cleanup

Once a job ends, scratch files can be deleted. Yet decision ledgers, per-partition metrics, related checkpoints, and result manifests may require retention. Proper resource cleanup distinguishes **reproducible temp data** from **business evidence and committed state**.

## 13. When Errors Exceed Acceptable Thresholds

Balanced counts do not mean batch quality suffices for publication. Define two independent rates:

- **Error rate:** `failedCount / inputCount` by record occurrence.
- **Reject rate:** `rejectedCount / inputCount`, which may legitimately be high when filters select a narrow slice.

In the sample dataset, error rate is `5 / 11` (~**45.45%**) and reject rate is `3 / 11` (~**27.27%**). A financial system would likely block such a failed rate even though every count equation balances perfectly.

Never hardcode a blanket "5% error cap" for every pipeline. Thresholds depend on domain, data sensitivity, source, risk, and organizational standards. Specify clearly:

- Conditions that **block the whole batch**.
- Conditions allowing `COMMITTED_WITH_RECORD_ERRORS`.
- Error types requiring quarantine and manual investigation.
- When a critical reference source fails, whether to halt or reuse a pre-approved snapshot.
- Once errors are fixed and replayed, whether the new report is a **replacement**, **adjustment**, or **new batch version**.

### Denominators Must Stay Consistent

If 100,000 raw records include 20,000 filtered out before amount parsing, the bad-amount rate over 80,000 candidates differs from the rate over 100,000 raw records. Both can be valid if named and documented unambiguously: `bad_amount_rate_among_parsed_candidates` vs. `bad_amount_rate_of_raw_input`.

## 14. Streaming and Micro-Batches: Reconciliation Windows Still Need Boundaries

In streaming, sources run unboundedly, so no final whole-history `N_input` exists. Reconcile per **micro-batch**, **source offset range**, **checkpoint epoch**, or **policy-closed event-time window**.

For example, each checkpoint handles a bounded offset slice:

```text
source offsets [1000, 1500)
    -> 500 messages classified
    -> 420 SUCCESS, 50 REJECTED, 30 FAILED
    -> sink commits checkpoint-17
```

That reconciles the **500 message deliveries in that offset range**. Never blindly add replayed crash attempts as brand-new messages into the next checkpoint.

### Event Time vs. Processing Time

An event occurring at 01:03 yet arriving at processing time 01:12 belongs to window 01:00–01:05 under event-time windowing. Hence two counting dimensions exist:

1. **Records read/processed in the current checkpoint** — by source progress and processing time.
2. **Events contributing to each event-time window** — by occurrence time and lateness rules.

A late event handled in checkpoint 17 may update revenue for a window emitted at checkpoint 12. **Do not back-port checkpoint 17's input count into checkpoint 12** just to make equations look tidy; maintain input decision tracking and windowed aggregate lineage separately.

### Watermarks, TTL, and Late Drops

Watermarks estimate event-time progress to emit results; they never guarantee zero older events remain. If an event arrives past allowed lateness and gets dropped, classify it as `REJECTED/LATE_EVENT` (if intentional policy) or a clear reason rather than letting it vanish silently.

If sources retry past dedup TTL, the same ID passes again; an input-vs-disposition dashboard still balances while **aggregates double-count**. Always monitor state retention and end-to-end idempotency alongside counts.

### Backpressure

When intake outpaces processing, `N_received`, `N_attempted`, and `N_committed` diverge at a point in time due to queues:

\[
N_{\text{received}} =
N_{\text{classified}}+N_{\text{queued/unprocessed}}
\]

under a **consistent snapshot**, assuming no other branches. Sampling counts at mismatched instants creates transient mismatches even in healthy systems. For streaming, reconcile on explicit offset/checkpoint bounds and monitor queue depth, processing lag, event-time lag, live windows, and checkpoint duration.

## 15. Distributed Processing: Merging Counters Is Necessary Yet Insufficient

Arithmetically, counts add across partitions:

\[
N_{\text{success,total}}=\sum_p N_{\text{success},p}.
\]

Yet summing works only if **every logical input was classified once across committed attempts**, with no missing or duplicate partitions. Verify:

1. Partitions never overlap offset/file bounds, or dedup/commit protocols guard duplicates.
2. All workers share identical reason/disposition rules (`schemaVersion`, `normalizationVersion`, `referenceVersion`).
3. Failed attempt counters never enter final committed totals.
4. Cross-partition ID conflicts resolve where all candidates for a key meet.
5. Unfinished workers are never counted done from partial reports.
6. With joins/`flatMap`, output cardinality has dedicated metrics separate from input counts.
7. Corrections/retractions update sinks and windowed aggregates exactly once.

### Hot Keys and Error Skew

One partition may contain bad records from one broken upstream feed while other partitions are clean. Aggregate batch rates can hide such anomalies. Emit metrics by `sourceId`/partition/reason while avoiding unbounded high-cardinality labels like individual `eventId`s that crash monitoring.

If 99% of `BAD_AMOUNT` errors come from one device, knowing which source and when matters more than the raw failed sum—driving quality alerts and upstream fixes.

## 16. Complexity and Cost Analysis of Reconciliation

Reconciliation must be reliable without becoming the new bottleneck.

| Component | Expected Cost | Resources to Watch |
| --- | --- | --- |
| Classify one record | Near `O(1)` besides parse/policy/lookup | CPU, regex, key normalization |
| Scan N records | Usually `O(N)` in records | I/O, throughput, backpressure |
| Increment 3 counters | `O(1)` per decision | `long` counters, overflow checks |
| Group counts across R reasons | Average `O(N)` with hash map | `O(R)` state, assuming bounded reasons |
| Dedup D IDs in batch | Average `O(N)` lookup/update | `O(D)` memory |
| Keep full decision ledger in RAM | `O(N)` | Heap/GC pressure |
| Write decisions to audit sink | Scales with N and bytes written | Network/disk/transactions |
| Sum totals across K regions | Average `O(N)` | `O(K)` accumulators |
| Merge counts across P partitions | Scales with partitions and metrics | Guard against duplicate attempt merging |
| Multi-window reconciliation | Scales with live key-window pairs | TTL, watermarks, checkpoint state |

In the Java example, `seen` holds at most `D` valid IDs; `decisions` holds all `N` items. Scanning `decisions` repeatedly with multiple Streams stays `O(N)` asymptotically yet raises practical constant costs. For massive batches, increment counters inline as decisions are created and stream the ledger out to an audit sink, coordinating counter updates and side outputs consistently.

Never use 32-bit `int` for counters that can overflow; `long` gives headroom, and `Math.addExact` catches overflows. Define explicitly when counters reset—per batch or per checkpoint—and never leave a `static AtomicLong` leaking totals across runs.

## 17. Testing Reconciliation Invariants

A thorough test suite checks **individual decisions** as well as total equations.

| Case | Data | Expected Outcome |
| --- | --- | --- |
| Empty batch | Zero rows | `0 = 0 + 0 + 0`; zero errors |
| All succeed | N valid PAID, unique IDs | `success = N` |
| All rejected | N valid CANCELLED | `rejected = N` |
| All failed | Every row bad schema | `failed = N` with reasons |
| Canonical duplicate | `100.0` and `100.00` same ID | One accepted, one rejected duplicate |
| Conflicting ID | Differing second payload | FAIL/CONFLICT per example policy |
| Both policy and data error | CANCELLED with unparseable amount | Single FAILED, not also REJECTED |
| Zero amount | PAID amount 0 | Valid SUCCESS, not treated as missing |
| Region casing/whitespace | `" hcm "` | Grouped under HCM if rules permit |
| Negative/bad amount | `-5.00`, `oops` | FAILED/BAD_AMOUNT |
| Policy change | Flip PAID/CANCELLED rule | Recomputed reasons and totals under rule version |
| Many-row join | Event matches multiple references | Separate units for input vs. join output |
| Rerun same input | Two `run(input)` calls | Equal outputs in demo batch scope |
| Job fails at 40/100 | 40 attempted, 60 unread | INCOMPLETE status, never mark 60 FAILED |
| Partition retry | Old attempt crashes, new commits | Final metrics reflect committed attempt only |
| Late event | Arrives past window trigger | REJECTED/LATE or correction per policy |
| Whole-key quarantine on conflict | Two conflicting payloads same ID | Retract prior contribution if policy requires |
| Sink fails mid-commit | Partial staging written | Never publish false `COMPLETED` |
| Multi-diagnostic errors | Record has two diagnostic faults | Still exactly one terminal disposition |
| Input manifest mismatch | File missing 1 record | Report missing per snapshot/file; never invent rows |

### Additional Invariants to Verify

**Final partition invariant:**

\[
N_{\mathrm{input}}=
N_{\mathrm{success}}+N_{\mathrm{rejected}}+N_{\mathrm{failed}}
\]

when the batch completes and every record has one disposition.

**Reason invariant (one reason per record):**

\[
N_{\mathrm{input}}=\sum_r N_{\mathrm{reason}=r}.
\]

If one record emits multiple diagnostics, this equation does not hold for **fault occurrence counts**.

**Aggregation invariant:**

\[
\sum_g \mathrm{groupCount}(g)=N_{\mathrm{success}},
\]

when each successful record contributes once with no join expansion.

**Monetary invariant:**

\[
\sum_g \mathrm{groupAmount}(g)=
\sum_{\mathrm{success\ records}}\mathrm{amount},
\]

using consistent units, scale, and correction handling.

**Manifest invariant:**

\[
N_{\mathrm{expected}}=
N_{\mathrm{attempted}}+N_{\mathrm{unprocessed}}
\]

only when expected count is confirmed by a reliable source and consistent snapshot.

**Committed-attempt invariant:** no two attempts of the same logical partition contribute to final output unless merged via a provably idempotent protocol.

### Property-Based Testing

Generate randomized batches mixing valid, invalid, duplicate, and conflicting inputs. Verify every input yields one decision, reasons/dispositions never contradict, and counts add up. When permuting input order, **never demand identical winners** under first-valid-seen; instead test an authoritative revision-based resolver if order independence is required.

Generate datasets where all IDs are unique to prove permutations leave regional counts and revenue **invariant**. Then inject conflicts to verify arbitration behavior per policy.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting only inputs and outputs | Cannot separate filtering, duplicates, or errors | Classify reasons and dispositions |
| Summing counters from multiple stages | Double-counts single records across stages | Separate stage metrics from terminal decisions |
| Marking a record both rejected and failed | `success + rejected + failed > input` | Prioritized rules, single final disposition |
| Turning missing values into amount 0 | Hides bad data | Keep FAILED/quarantine; 0 only for true zeros |
| Calling redeliveries source failures | Inflates failure rate | Separate `REJECTED_DUPLICATE` per policy |
| Silently picking first record on conflict | Hides conflicting data | Versioned resolver or explicit `CONFLICT` |
| Reporting group count `K` as successful records | Misstates volume | Sum `count` across groups |
| Comparing input directly to join output | False omissions/duplicates on 1:N joins | Track cardinality `m_i` |
| Marking unread lines FAILED on crash | Fabricates quality failures | Track attempted/unprocessed, set `ABORTED` |
| Adding counters from retried attempts | Double-counts logical batch | Count committed attempts or idempotent merge |
| Treating pre-commit `success` as final | Reports unpersisted results | Separate classified success from committed output |
| Keeping `static Map`/counters across runs | Future batches inherit stale totals | Scope state per run/partition/window |
| Omitting rule/reference versions | Reruns shift numbers inexplicably | Attach version metadata to all decisions |
| Skipping audit on filtered rows | Breaks conservation proof | Side outputs, reasons, and input reconciliation |
| Holding all decisions in RAM for huge N | Exhausts heap despite `O(N)` logic | Stream audits to sink; keep bounded state |

## 19. Practical Exercise

A payment system processes batches from 20 files in object storage, each holding 100,000 to 1,000,000 records. Each record has `tenantId`, `eventId`, `revision`, `status`, `region`, `currency`, `amount`, `eventTime`, and `sourcePosition`.

Pipeline:

```text
manifest / input snapshot
   → parse + normalize
   → dedup and resolve revision
   → join region/currency reference tables
   → filter PAID transactions
   → group by (region, businessDay)
   → aggregate amount/count
   → validate results
   → commit accepted / rejected / quarantine / metrics
```

Work through these requirements:

1. Define the **counting unit** `N_input` (message, logical record, or unique event), batch scope, manifest, and whether source data may mutate.
2. Build a decision table for `SUCCESS`, `REJECTED`, and `FAILED`, distinguishing identical duplicates, same-revision conflicts, missing region lookups, invalid amounts, and revenue-ineligible statuses.
3. Design `Decision` carrying one disposition, reason code, `sourcePosition`, and `policyVersion`; describe secondary diagnostics if a record has multiple errors.
4. Separate counters for **classified** vs. **committed**. If the sink times out after commit, how is final status resolved?
5. Design reconciliation from `inputCount` through joined outputs, and from successful contributions to group counts, never equating mismatched units.
6. Write Java 17 using `Collectors.groupingBy` or local accumulators to produce `countByReason` and `amountByRegion` from successful decisions.
7. With 100 records in the manifest and 60 attempted (40 success, 15 rejected, 5 failed), explain the status of the 40 unread records if the job is canceled.
8. Design retry handling for a partition with partial staging so failed-attempt counters never enter the final report.
9. Define the policy when two payloads sharing an event ID differ in amount without verifiable revisions: do you quarantine the whole key, and if prior revenue was already counted, how is it retracted?
10. Design metrics per file/partition/source and reason-based alerts without attaching unbounded `eventId` labels.
11. Write at least ten test cases covering all-success, all-rejected, all-failed, parse failure before filter, canonical duplicate, conflict, late event, one-to-many join, retry, abort, and group-changing corrections.
12. Explain acceptable batch error thresholds if today's source spikes in `FAILED` records, and how to retain audit evidence for exact replays under matching input/rule/reference versions.

**Completion criteria:** a reviewer can trace every logical record to **one final decision**, reconstruct per-partition and batch-wide totals, explain every cardinality change across joins/grouping, and confirm published numbers reflect **committed** outputs rather than incomplete failed attempts.

## Key Takeaways

**Batch reconciliation is not subtracting output from input and calling the difference errors.** To prove numbers are right, enforce one counting unit, one boundary, one disposition per record, and explainable reason codes. For completed batches, `input = success + rejected + failed` is a powerful invariant; when jobs stop early, also record attempted/unprocessed counts and uncommitted states.

In DATA_PROCESSING, `filter`, dedup, `flatMap`, joins, grouping, aggregation, and top-K each shift row counts differently. Reconcile at every cardinality transition, reconcile monetary values too, separate attempt metrics from committed logical metrics, manage retries/checkpoints/windows, and retain a decision ledger for auditing. **A trustworthy batch can explain where every single record went, whether it was used, why, and whether it was durably published.**
