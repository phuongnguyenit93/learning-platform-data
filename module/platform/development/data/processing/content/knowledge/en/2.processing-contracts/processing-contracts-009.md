# Defining Replayability and Result Equivalence Conditions

## 1. Why Do We Need a Replay Contract?

In **DATA_PROCESSING**, pipelines normalize, filter, transform, group, join, and aggregate data using Java Collections or the Stream API; in production systems, the same rules run via batch, streaming, or distributed processing. When pipelines fail, late data arrives, discrepancies need investigation, or restated reports must be published, teams frequently need to **rerun** part or all of a job.

“Being able to press rerun” is not enough to prove reliability. Two runs can only be compared fairly when you know **which data, which rule version, which time boundary, and which output conditions** they used. Without specifying these upfront, the same job name can emit different numbers, making it hard to distinguish a bug from a legitimate data update.

Consider a **weekly on-time delivery rate report by region**. After a job fails, an operator restarts it:

- If source data, rules, and scope are pinned, the final result must match that of a single clean run.
- If late delivery events arrive or an order is corrected in the meantime, the new report can legitimately differ **if it is identified as a new data version**.
- If a job retries three times and inserts three identical rows into the output table, the in-memory calculation may be right while the **published result** is wrong.

A processing contract must answer two separate questions:

1. **Replayability / rerunnability:** do we retain enough data, metadata, rule versions, and write mechanics to re-execute the selected processing scope?
2. **Result equivalence:** under which specific keys, values, tolerances, and comparison rules are two outputs considered equal?

A system can be replayable without guaranteeing equivalence; conversely, it can yield equivalent outputs on a test dataset while lacking enough historical source retention to replay in production.

~~~mermaid
flowchart TD
    A["Rerun request"] --> B{"Source + rules + parameters pinned?"}
    B -- "No" --> C["Pin scope, versions, and data cut"]
    B -- "Yes" --> D["Restore data / state"]
    D --> E["Recompute and verify"]
    E --> F{"Satisfies equivalence conditions?"}
    F -- "Yes" --> G["Publish safely by key and version"]
    F -- "No" --> H["Investigate variance or publish revised version"]
~~~

## 2. Distinguishing Frequently Confused Concepts

| Concept | Core question | What it does not guarantee on its own |
| --- | --- | --- |
| **Rerun** | Can the same job be launched again? | Not guaranteed to use the same data or logic |
| **Replay** | Can the same event sequence be re-fed from a fixed offset or snapshot? | Final results may still differ if logic or side effects are non-deterministic |
| **Reproducibility** | Does it recreate the same output from pinned inputs, parameters, and versions? | Does not automatically prevent duplicate sink writes |
| **Determinism** | Given inputs with identical semantics, does processing return the same output? | Does not handle external side effects like sending notifications |
| **Idempotency** | Does executing an operation multiple times leave the same final state as once? | Does not prove the business formula itself is right |
| **Equivalence** | By what contract are two runs' outputs judged equal? | Does not imply every byte, row order, or execution metadata matches |
| **Correction / backfill** | Are we intentionally recomputing a period due to new data or rule changes? | Must never be conflated with rerunning the same result version |

**Rerunning for recovery** aims to preserve the semantics and committed output of a given processing version. **Recomputing for correction** aims to publish a new version when sources or rules change. Both may execute the same program, yet must carry distinct version metadata and acceptance checks.

## 3. Minimum Requirements for “Replayable”

Evaluate replayability layer by layer rather than checking only whether the program can restart.

### 3.1. Identifiable and Retrievable Inputs

You must know the exact **consumed source scope**:

- **Batch:** snapshot ID, table/object version, file manifest, checksums where appropriate, and source cutoff timestamp. Reading “latest” from a mutating table does not guarantee matching the previous run.
- **Streaming:** topic/stream, partitions, start and end offsets for a bounded replay; retention window and ability to re-read events; state snapshots or ability to rebuild from the log start. Naming just a topic is insufficient.
- **External sources:** if an API returns time-varying responses, persist authoritative responses or a restorable snapshot. Re-calling the API later may return different values.
- **Dimension / catalog joins:** versions of region tables, customer tiers, or FX rates must be pinned or queried by effective timestamp. Joining old events against “latest” dimensions alters historical reports.

A watermark tracks event-time progress and window closing policy; **watermarks do not substitute for source snapshot/offset identifiers**. Two runs sharing the same watermark may still have consumed different event sets.

### 3.2. Recoverable Rules and Parameters

Persist **code version**, schema versions, and every configuration parameter affecting output semantics: reporting period, timezone, filter thresholds, formulas, join keys, duplicate/missing-data policies, ordering rules, and rounding. External rulesets or models must also be versioned.

Current wall-clock time, random numbers, default locale/timezone, `HashMap` iteration order, parallel execution scheduling, or mutating API responses are all **hidden inputs**. Turn them into pinned parameters, remove them from business logic, or explicitly define output semantics when they vary.

### 3.3. Recoverable State and Side Effects

Streaming jobs maintain intermediate state: orders awaiting delivery events, deduplication keys, running totals, open windows. Know which checkpoint pairs with which offsets; never load a newer checkpoint while replaying older events and double-applying into state. Starting from empty state requires enough retained source history to rebuild all required state.

Output writes are part of the contract: use **upserts by stable keys**, atomic partition replacement, or recoverable transactions. Rerunning a job that computes accurately yet keeps appending duplicate rows or sending duplicate emails **is not safe recovery**.

### 3.4. Metadata to Record per Run

| Metadata group | Examples | Purpose |
| --- | --- | --- |
| Task identity | `pipeline_id`, `run_id`, `attempt_id` | Distinguishes logical runs and retry attempts |
| Source | `snapshot_id` or per-partition offsets; checksum/manifest if available | Proves identical input dataset |
| Logic | `code_version`, `contract_version`, `schema_version` | Pins identical rules and structure |
| Parameters | week, timezone, region filter, thresholds, `as_of` | Prevents hidden inputs from skewing outputs |
| State | `checkpoint_id`, recovery status, watermark | Marks safe resumption point |
| Output | `output_dataset`, `result_version`, write keys, `commit_id` | Prevents duplicate publication and enables lineage |
| Verification | `input_count`, `rejected_count`, `eligible_count`, logical checksum | Catches drops, duplicates, and drift |

`run_id` identifies an execution instance; `result_version` identifies a business output version. A retry can receive a new `run_id` while producing the exact same `result_version`; an intentional recomputation after source changes should receive a new `result_version`.

## 4. Defining “Result Equivalence” Before Comparing

Not every system needs byte-for-byte identical files. Agree on the **level of equivalence sufficient for the business**.

| Comparison level | Condition | Appropriate when |
| --- | --- | --- |
| **Byte-identical** | Every byte matches, including order, formatting, and metadata | Digitally signed files, artifacts requiring exact checksums |
| **Record equivalence** | Same set or multiset of normalized records; matching keys and values, row order irrelevant | Reports, database tables, distributed outputs |
| **Semantic equivalence** | Identical business results under published precision, measures, and constraints | Metrics, floating-point outputs, differing presentations |
| **Observable state equivalence** | Final target state matches, with no extra updates or side effects | Database write retries, job recovery, publication |

These levels are not interchangeable. For instance, matching row counts and grand totals **does not prove** order-level equivalence: one order might be counted twice while another is dropped. Conversely, two Parquet files with different row ordering or compression sizes can carry the exact same result set.

### 4.1. Keys, Result Sets, and Values

A comparison specification must state:

1. **Output row business key**—e.g., `(week_start, region, result_version)`. How many rows are permitted per key?
2. **Set or multiset comparison?** One row per key requires unique keys. Event sets allowing duplicate values must compare **multiplicity** per item.
3. **Which fields carry business meaning?** E.g., `eligible_orders`, `on_time_orders`, rate. Fields like `run_id`, `attempt_id`, and physical write timestamp may differ and should not fail business comparisons.
4. **Missing values and empty groups:** is `NULL` distinct from `0`? Is an omitted group equivalent to a row with count `0`? State this in the contract.
5. **Units and data types:** VND vs. thousand VND, percentage vs. 0–1 ratio, minutes vs. seconds. Never compare without aligning semantics.

For integer counts or exact monetary totals in smallest integer units, require **exact equality**. For floating-point operations without fixed summation order, publish an appropriate tolerance:

\[
|x-y| \leq \max(\varepsilon_{\mathrm{abs}},\;
\varepsilon_{\mathrm{rel}}\times\max(|x|,|y|))
\]

Absolute and relative tolerances must be approved by the business or numerical contract. Never use tolerances to excuse **differences in record counts, keys, denominators, or exact currency values**. Rounding partial results before summing generally differs from summing then rounding; specify operation order.

### 4.2. Conditions Under Which Equivalence May Be Expected

Let $R(I, C, P, S)$ be the algorithm's output for input dataset **$I$**, rule version **$C$**, parameters **$P$**, and dependent snapshot/reference version **$S$**. Under a deterministic contract:

\[
(I_1,C_1,P_1,S_1)=(I_2,C_2,P_2,S_2)
\quad\Longrightarrow\quad
R_1\equiv_{\text{contract}}R_2
\]

Equivalence refers to the defined comparison contract, not necessarily byte equality. The system must also ensure persisted sink state after retries corresponds to **a single valid output version**.

If sources, dimension versions, cutoff times, normalization, or code changed, do not conclude “rerun is broken” just because two outputs differ. First check whether it is a **valid versioned change** or an unexpected discrepancy.

## 5. End-to-End Example: Replaying the On-Time Delivery KPI

Suppose a report covers **promised-deadline week** from Monday **2026-11-16 00:00** to before Monday **2026-11-23 00:00** in **`Asia/Ho_Chi_Minh`**.

**Example business contract:**

- Each `order_id` is one order; take the highest `revision` within the **locked source cut**.
- A repeated `(order_id, revision)` with **identical** payload is a redelivery; differing payloads are a conflict to reject, never resolved by picking arrival order.
- Orders canceled before pickup are excluded. Remaining orders with `promised_at` in the week enter the denominator.
- An order is on time when `delivered_at` exists and `delivered_at <= promised_at`. Undelivered orders at cutoff stay in the denominator.
- Group by region from the locked normalized record. OTD rate = `100 × on-time / eligible`, rounded to two decimal places **after division**.
- Source snapshot, rule version, timezone, reporting period, and region table remain pinned across compared runs.

### 5.1. Locked Versioned Event Set

This table shows **order state revisions** (not independent orders); the same `order_id` can appear across revisions. Assume sources and revisions were reconciled up to cutoff.

| `order_id` | `revision` | Region | `promised_at` (VN time) | `delivered_at` (VN time) | Canceled before pickup | Meaning |
| --- | ---: | --- | --- | --- | --- | --- |
| DH01 | 1 | North | 17/11 18:00 | None yet | No | Initial state |
| DH01 | 2 | North | 17/11 18:00 | 17/11 17:45 | No | Latest update, on time |
| DH02 | 1 | North | 18/11 18:00 | 18/11 19:30 | No | Late |
| DH03 | 1 | North | 20/11 18:00 | None yet | No | Undelivered at cutoff |
| DH04 | 1 | South | 21/11 18:00 | 21/11 18:00 | No | On time at exact deadline |
| DH05 | 1 | South | 22/11 18:00 | None yet | Yes | Excluded |
| DH01 | 2 | North | 17/11 18:00 | 17/11 17:45 | No | Duplicate redelivery of rev 2 |

This dataset has **7 input rows**, **6 unique `(order_id, revision)` pairs**, and **5 `order_id`s**. Only **4 orders are eligible**. After deduplicating and selecting latest revisions:

| Region | `eligible_orders` (N) | `on_time_orders` (T) | OTD |
| --- | ---: | ---: | ---: |
| North | 3 | 1 | 33.33% |
| South | 1 | 1 | 100.00% |
| Overall | 4 | 2 | 50.00% |

Suppose Run A reads in table order, while Run B receives rows in reverse order, executes across multiple partitions, and receives extra identical copies of DH01/revision 2. With the same source cut and deduplication contract, **business results of A and B must be equivalent**. `run_id`, start timestamps, or file write ordering may differ.

If revision 3 for DH01 arrives after cutoff, that constitutes a **different dataset**. Incorporating revision 3 for a restated report requires a new `result_version`, rather than using Run A to claim Run B is non-deterministic.

### 5.2. Java Collections and Stream API Example

The Java 17 code below computes over **a bounded set of revisions pinned by caller snapshot/offsets**. It rejects conflicting duplicates, selects revisions by version number rather than input order, and uses exact integers for numerator and denominator. All timestamps are pre-normalized to `Instant`.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class ReplayableOtd {
    public record Revision(
            String orderId,
            long version,
            String region,
            Instant promisedAt,
            Instant deliveredAt,
            boolean canceledBeforePickup) {}

    private record RevisionKey(String orderId, long version) {}

    public record Totals(long eligible, long onTime) {
        public BigDecimal ratePct() {
            return eligible == 0 ? null
                    : BigDecimal.valueOf(onTime)
                        .multiply(BigDecimal.valueOf(100))
                        .divide(BigDecimal.valueOf(eligible),
                                2, RoundingMode.HALF_UP);
        }
    }

    public static SortedMap<String, Totals> compute(
            List<Revision> input, LocalDate weekStart) {

        Objects.requireNonNull(input);
        Objects.requireNonNull(weekStart);
        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("Week must start on Monday");
        }

        // Deduplicate by (orderId, version), rejecting conflicting payloads.
        Map<RevisionKey, Revision> distinct = new HashMap<>();
        for (Revision r : input) {
            Objects.requireNonNull(r, "revision");
            if (r.orderId() == null || r.orderId().isBlank()
                    || r.region() == null || r.region().isBlank()
                    || r.promisedAt() == null || r.version() <= 0) {
                throw new IllegalArgumentException("Invalid revision");
            }
            RevisionKey key = new RevisionKey(r.orderId(), r.version());
            Revision old = distinct.putIfAbsent(key, r);
            if (old != null && !old.equals(r)) {
                throw new IllegalArgumentException(
                        "Conflicting revision: " + key);
            }
        }

        // Select the highest-version state for each order.
        Map<String, Revision> latest = new HashMap<>();
        for (Revision r : distinct.values()) {
            Revision old = latest.get(r.orderId());
            if (old == null || r.version() > old.version()) {
                latest.put(r.orderId(), r);
            }
        }

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant from = weekStart.atStartOfDay(zone).toInstant();
        Instant until = weekStart.plusDays(7).atStartOfDay(zone).toInstant();

        Map<String, List<Revision>> groups = latest.values().stream()
                .filter(r -> !r.canceledBeforePickup())
                .filter(r -> !r.promisedAt().isBefore(from)
                          && r.promisedAt().isBefore(until))
                .collect(Collectors.groupingBy(
                        Revision::region, TreeMap::new,
                        Collectors.toList()));

        SortedMap<String, Totals> result = new TreeMap<>();
        groups.forEach((region, orders) -> {
            long onTime = orders.stream()
                    .filter(r -> r.deliveredAt() != null
                            && !r.deliveredAt().isAfter(r.promisedAt()))
                    .count();
            result.put(region, new Totals(orders.size(), onTime));
        });
        return Collections.unmodifiableSortedMap(result);
    }
}
~~~

**Scope limits of the example:** The method does not create source snapshots, store checkpoints, or commit to a database. Callers must supply **all relevant revisions from the same data cut**, never mixing different offset cuts. Revisions must increment per authoritative source rules; branching edits or deletes require appropriate conflict resolution and tombstones. The method also assumes `region` and `promisedAt` satisfy the input contract.

Here, changing input order or adding identical duplicate revisions leaves the result unchanged. Changing the formula, snapshot, or catalog version creates a different comparison contract. `TreeMap` stabilizes iteration/output key order, though **record ordering does not substitute for key-and-value equivalence definitions**.

## 6. Differences Across Batch, Streaming, and Distributed Execution

### Batch: Full-Period Recomputation and Safe Replacement

In batch, the simplest way to reproduce a report is rerunning the same snapshot with identical `code_version`, `contract_version`, period parameters, and join sources. Process into staging; verify counts, keys, and invariants; only then **publish or atomically swap** data for that `result_version`.

If a job fails mid-run, incomplete staging data must never appear as a completed report. Use transactions, temporary partition swaps, or storage commit protocols. Dropping a target partition and writing row-by-row unprotected exposes empty or partial reports to readers.

### Streaming: State Recovery, Latency, and Window Versions

Streaming must distinguish **event time** (business occurrence), **processing time** (system execution), and **commitment time** used to assign reporting windows. If a delivery arrives 10 minutes late, two runs with different arrival schedules behave differently unless rules for late data, watermarks, windows, and output versions specify when outputs are provisional vs. final.

Replaying from a chosen offset may require restoring a matching checkpoint or rebuilding state from raw events. Replaying with partial state history changes outputs even when logic is unchanged. Beyond source retention limits, pipelines **lose full replayability** unless state snapshots and continuing logs are retained.

For at-least-once intake, deduplicate by event/version key. For at-least-once output publication, use idempotent sinks, transactions, or versioned keys to avoid duplicates. An engine's “exactly once” promise applies only **within the boundary of supported sources, state, and sinks**; external effects like sending emails, calling payment APIs, or writing third-party systems require their own policies.

### Distributed: Varying Execution Order While Preserving Meaning

Changing partition counts, parallelism, or merge order can alter row ordering and summation order. For integer counts, outputs remain exact given identical keys, datasets, and deduplication. For floating-point numbers, parallel sums can drift because **addition is not strictly associative**; use exact arithmetic for money or define accepted tolerances when appropriate.

Distributed joins can multiply rows when keys are non-unique. Specifically, joining a delivery record with multiple region versions requires **time-effective** conditions or selection rules—never arbitrarily join across all history before aggregating. Repartitioning or retries must never cause an order to appear multiple times in the denominator.

| Scenario | What to pin or verify |
| --- | --- |
| Batch rerun after failure | Snapshot, parameters, code version, atomic publish |
| Streaming recovery | Offsets aligned with checkpoint, state, late-event rules |
| Distributed task count change | Deduplication, join keys, merge rules, numerical tolerance |
| Historical backfill | Historical scope, historical sources, new output version |
| Output write retry | Business keys, upsert/transaction, no duplicate side effects |

## 7. Acceptance Criteria and Verification Plan

A concrete implementation requirement can read:

> **Given identical `source_cut`, `code_version`, `contract_version`, period parameters, and reference data**, the pipeline must emit identical rows keyed by `(week_start, region, result_version)`, with exact equality on `eligible_orders` and `on_time_orders`; percentage computed from those two counts and rounded to two decimals. Retries after failure must not create extra rows, expose uncommitted writes, or mutate an already published `result_version`.

If outputs include execution timestamps, compare **ignoring operational metadata** while still validating timestamp formats. If floats require tolerances, specify thresholds and rationale inside the contract. Never infer equivalence merely from total row counts or collision-prone aggregate checksums.

### 7.1. Practical Verification Tests

| Test | How to construct | PASS condition |
| --- | --- | --- |
| Exact repeat | Same snapshot and parameters, run twice | Identical records by key and business values |
| Reordered input | Shuffle revision arrival order | Selects identical valid revisions and KPIs |
| Redelivered event | Duplicate identical revisions | Order counts and KPIs do not increase |
| Source conflict | Same `(order_id, revision)`, different payload | Job detects and handles error per contract |
| Changed partitions | Run same data with different partition counts | Meets selected equivalence level |
| Retry around commit | Inject failure at supported write/commit point | Published state valid; no duplicates or half-commits |
| Streaming recovery | Restart from matched checkpoint and offsets | Post-recovery output equivalent to continuous run over same scope |
| Late events | Send out-of-order events within policy | Provisional/final/revised outputs match `contract_version` |
| Historical dimension join | Update region table version | Rerunning older version still uses its pinned dimension |
| Window boundaries | Promised deadlines at exact week start/end | Input interval applied consistently: `[start, end)` |
| Invalid parameters | Missing source, bad schema, expired offset | Fails/rejects cleanly without publishing seemingly complete output |

Use **metamorphic testing**: vary input order, batch chunking, partition count, or add duplicate events, then assert business outputs stay invariant. This is especially helpful when batch, streaming, and distributed runs follow different execution schedules.

### 7.2. Proper Comparison Procedure

1. Select **two comparable runs**: verify matching `source_cut`, `code_version`, `contract_version`, period, timezone, parameters, and dimension versions.
2. Normalize outputs to matching schema and units, stripping designated operational fields.
3. Check **unique keys**, row counts, and key sets/multisets. Compare counts, `NULL` states, and numeric values per tolerance rules.
4. Check business invariants: `0 <= on_time_orders <= eligible_orders`; regional totals equal overall totals when regions partition the space completely; rates derive accurately from numerator and denominator.
5. Compare **sink state after retry** against a clean single-commit state, inspecting audit logs and publication status.
6. Save a **comparison report** with `run_id`, `result_version`, detected variances, and resolution. If inputs or rules differed, classify as a revision and compare against the new version's expectations.

Comparing JSON strings in raw arrival order flags false failures on meaningless ordering; comparing only grand totals misses swapped or missing keys. The right approach starts from **signed-off output semantics**.

## 8. Replay Contract Template to Align Before Building the Pipeline

Illustrative configuration or business spec; field names are suggestions, not a mandatory standard:

~~~yaml
pipeline_id: on_time_delivery_by_region
contract_version: "1.0"
result_version: "2026-W47-v1"
time_zone: Asia/Ho_Chi_Minh

business_interval:
  from_inclusive: "2026-11-16T00:00:00+07:00"
  to_exclusive: "2026-11-23T00:00:00+07:00"
  basis: promised_at

replay_inputs:
  order_revisions_snapshot: "orders-snapshot-2026-W47-close"
  region_dimension_version: "regions-v12"
  schema_version: "orders-revision-v3"
  code_version: "otd-pipeline-commit-abc123"
  # For streams: store per-partition offsets.

rules:
  entity_key: order_id
  duplicate_revision_key: [order_id, revision]
  revision_conflict: reject
  state_selection: highest_revision_in_source_cut
  canceled_before_pickup: exclude
  not_delivered_at_cutoff: included_in_denominator
  on_time: "delivered_at <= promised_at"

output:
  key: [week_start, region, result_version]
  exact_fields: [eligible_orders, on_time_orders]
  rate_field: on_time_rate_pct
  rate_precision: 2
  empty_denominator: null
  publish: atomic_replace_or_idempotent_upsert

equivalence:
  level: business_records_by_key
  ignore_operational_fields: [run_id, attempt_id, processed_at]
  exact_integer_counts: true
  tolerate_duplicate_output_keys: false
~~~

In production systems, source identifiers must point to still-existing snapshots or retrievable offsets; clean labels that no longer resolve to real data **do not provide replayability**. Access permissions, retention periods, and dimension reconstruction must also be verified with operations.

## 9. Common Pitfalls and How to Fix Them

**Using `NOW()` inside report logic while expecting identical reruns.** Every run reads a new clock value. Pass a pinned `as_of` parameter; separate effective business time from execution time.

**Joining against “latest” reference data on every run.** Updated region tables or exchange rates silently change historical reports even when order data is untouched. Pin dimension versions or use time-effective joins.

**Assuming retries are idempotent because computation is pure.** If outputs append or trigger notifications repeatedly, external state still diverges. Design stable write keys and retry-safe output commitments.

**Relying on arrival order to choose the latest state.** In streaming/distributed systems, events arrive late or out of order. Use source-defined versions/sequences and explicit duplicate/conflict handling.

**Comparing two runs over different input scopes.** Differences may stem from late arrivals, additions, or corrections. Verify `source_cut` first; if inputs changed, classify the output as a revised version.

**Demanding bit-identical float sums after changing parallel strategies.** Parallel floating-point addition changes summation order and low bits. Use `BigDecimal` or smallest integer units for finance; apply published tolerances only where appropriate.

**Checking only row counts and average KPIs.** Two outputs can share totals while swapping, duplicating, or dropping individual keys. Compare sets/multisets by key alongside business invariants.

## 10. Self-Check Exercise

A pipeline consumes `(order_id, revision)` events and publishes a weekly report. Run A reads up to offset 2,000 using code version C7 and region table D3. Run B also uses C7 and D3 but reads up to offset 2,015, which contains a correction event for an order in the reported week. B outputs a lower rate than A.

**Question 1:** Does B prove A had a bug? **No.** Both runs consumed different source scopes. Determine whether the correction event is valid and belongs to the reporting period; if so, treat the new output as a revised version per policy.

**Question 2:** How do you test whether A is reproducible? **Replay the exact source scope up to offset 2,000 across all corresponding partitions**, with C7, D3, and identical parameters; compare outputs by keys, counts, rounding rules, and sink state.

**Question 3:** If rerunning A yields identical counts yet inserts a duplicate row into the report table, does it pass? **No.** Computation is equivalent, but publication lacks idempotency and output keys are duplicated.

**Question 4:** If increasing parallelism from 2 to 8 reorders output files while every key and value matches, does it pass? **Yes**, if the contract specifies record-level equivalence without row ordering; **no** if the product genuinely mandates byte-identical artifacts.

Before locking pipeline design, document **which data can be retrieved again, which conditions make two runs comparable, which comparison defines PASS/FAIL, and what mechanism keeps published state safe across retries**. Those clauses turn the vague wish “reruns must match” into an implementable, testable, operable processing contract.
