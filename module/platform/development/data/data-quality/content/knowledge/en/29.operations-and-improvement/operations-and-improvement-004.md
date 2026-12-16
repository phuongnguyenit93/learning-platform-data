# Distinguishing Data Errors From Check Execution Infrastructure Errors

## 1. Why a Failed Check Does Not Always Mean Bad Data

In **DATA_QUALITY**, we measure **completeness, validity, accuracy, consistency, uniqueness, and timeliness** using data profiling, SQL/Java rules, pipeline controls, and defective-record handling. Yet the **quality evaluation system itself** can break: a database drops connections, a Java worker runs out of memory, a query times out, read permissions on a reference table get revoked, or the scheduler fails to trigger a job.

If the UI exposes only a single `success=false` boolean, operations teams easily fall into two opposite mistakes:

1. **False red:** a SQL timeout is reported as "100% of orders are malformed"; data stewards are asked to fix records that are actually completely valid.
2. **False green:** a query crashes, yet the framework catches the exception, defaults the count to `0 violations`, and declares the dataset **`PASS`** even though it was **never evaluated**.

Between those two extremes sit **incomplete source** and **unready dependency** states: the evaluator itself may work fine, yet the data scope is insufficient to prove a rule passes. Consequently, **data errors**, **execution errors**, **missing dependencies**, **incomplete sources**, **not-yet-due checks**, and **not-applicable checks** must stay explicitly separated.

### 1.1. Two Independent Questions

Before publishing any outcome, ask:

- **Execution question:** Did the rule actually launch on the right snapshot, with valid permissions, dependencies, plan, and data scope—and did it complete and commit trustworthy evidence?
- **Quality question:** Over the population **actually evaluated**, did any records or measures violate the business predicate?

A rule earns **`PASS` for the entire scope** only when evidence backs both questions. However, a single verified bad record can suffice to establish **`FAIL` for a zero-tolerance rule**, even while other records remain unchecked—just never claim every record was evaluated.

### 1.2. Opening Example

Consider this rule check:

```sql
SELECT COUNT(*) AS violation_count
FROM order_events
WHERE amount <= 0;
```

Three completely different possibilities exist:

| Observed Event | Correct Meaning | What You Must **Never** Do |
| --- | --- | --- |
| Query finishes, scans all 10/10 expected logical events, finds one `amount=-5`. | **`DATA_FAIL`**: verified evidence of a rule violation. | Never reclassify it as a SQL crash simply because the quality gate exits nonzero. |
| Query cancels on timeout/`SQLSTATE 57014` before returning a reliable count. | **`NOT_EVALUATED_INFRA`** or `EXECUTION_ERROR`; rule verdict unknown. | Never default violation count to `0` or `1` and declare `PASS`/`FAIL`. |
| Query finishes across 8 events while the manifest says 10 are expected. | Can prove `FAIL` if a defect was already seen; if 0 defects seen, only **`PARTIAL_UNPROVEN`** for all 10. | Never report `PASS 0/8` as if all 10 were verified. |

**Lesson goal:** accurately classify **data errors** vs **check execution mechanism errors**, keeping quality gates **fail-closed on publication** while diagnosing true root causes instead of blaming data for every operational failure.

### 1.3. Learning Objectives

After completing this lesson, learners will be able to:

1. Build a taxonomy covering `DATA_FAIL`, `PASS`, `PARTIAL_UNPROVEN`, `NOT_EVALUATED_INFRA`, `NOT_EVALUATED_DEPENDENCY`, `NOT_APPLICABLE`, and `SOURCE_INCOMPLETE`.
2. Distinguish **job status**, **rule execution status**, **quality verdict**, **evidence coverage**, and **publication decision**.
3. Diagnose SQL, Java, HTTP, CDC/manifest, and scheduler errors from evidence rather than guessing data failures from runtime stack traces.
4. Design an **independent watchdog** for jobs that fail to start or emit zero outputs.
5. Practice on the fixture of **20 expected IDs, 18 canonical events, 20 physical receipts, and 14 rule evaluations** spanning all five outcome categories.
6. Use PostgreSQL to calculate **expected-vs-observed coverage**, identify true data violations, and classify rule outputs.
7. Build **typed Java 17 results** preventing exceptions from turning into `PASS`/`FAIL`, retaining counts, witness IDs, snapshots, reason codes, and retry metadata.
8. Design bounded retries/backoff/circuit breakers, idempotent findings, escalation, DLQs, and history-preserving replays.
9. Operate quality gates when both **`DATA_FAIL`** and **`INFRA`/`DEPENDENCY` errors** coexist, with distinct owners, SLOs, and runbooks.
10. Run post-incident reviews that continuously strengthen observability, recovery, and protection against false greens and false reds.

## 2. Fault Map: Where Did It Break, Who Owns It, and What Can You Conclude?

### 2.1. Layers From Source to Publication Gate

```mermaid
flowchart TD
    A["Source and producer manifest"]
    B["Transport / ingestion / CDC"]
    C["Snapshot & canonicalization"]
    D["Reference & rule configuration"]
    E["SQL/Java rule execution"]
    F["Rule evidence + evaluation state"]
    G["DQ quality verdict"]
    H["Release / quarantine / HOLD"]
    A --> B --> C --> D --> E --> F --> G --> H
    I["Watchdog: expected jobs, heartbeat, outputs"]
    I -. monitors .-> E
    I -. monitors .-> F
```

An incident at any layer leaves downstream steps short of evidence. Missing outputs do not automatically prove the producer broke: ingestion parsing may have dropped rows or the Java worker never ran. Every layer needs **telemetry and lineage**.

### 2.2. Root-Cause Classification Table

| Category | Symptoms and Examples | Typical State / Owner |
| --- | --- | --- |
| **Data content defect** | `customer_id=NULL`, `amount<=0`, duplicate key, invalid reference once reference is ready. | `DATA_FAIL`; data producer/steward. |
| **Source data presence defect** | Authoritative manifest expects 10, canonical observed is 8, IDs missing. | `DATA_FAIL_SOURCE_INCOMPLETE` for source-presence control; producer/ingest. |
| **Source timeliness breach** | Update contract exists, latest visible valid event breaches SLA. | `DATA_FAIL_TIMELINESS` if snapshot/schedule trustworthy; source/ingest. |
| **SQL/Java execution infra** | Timeout, DB unavailable, OOM, killed worker, pod eviction. | `NOT_EVALUATED_INFRA`; platform/on-call. |
| **Rule config / code bug** | SQL syntax error, wrong rule version, missing column from deployment drift. | `NOT_EVALUATED_RULE_CONFIG`; DQ engineering. |
| **Permissions or secrets** | `SQLSTATE 42501`, expired token, auth denied. | `NOT_EVALUATED_ACCESS`; platform/security/owner. |
| **Unfinalized data dependency** | Reference snapshot unpublished, target control report not ready yet. | `NOT_EVALUATED_DEPENDENCY`; upstream data owner/orchestration. |
| **Scheduler / evaluator missing** | Zero expected evaluation outputs, missing heartbeat. | `NOT_EVALUATED_JOB_MISSING`; orchestrator/platform. |
| **Legitimately out of scope** | Calendar confirms source holiday, rule inapplicable to product. | `NOT_APPLICABLE` with approval/evidence. |
| **Not due yet** | Window watermark still open or due time in the future. | `PENDING_NOT_DUE`; never report `FAIL`. |

**Never rely on a single error message.** `SQLSTATE`, exception type, retry history, correlation ID, snapshot state, and committed evidence must all link to an `evaluation_run_id`.

### 2.3. Separating Root Causes From Downstream Symptoms

Suppose SQL `SELECT COUNT(*)` on a source table returns `8` instead of `10`:

- If the authentic producer manifest confirms 10 expected yet the DB snapshot holds only 8, it is a **source/ingestion completeness failure** requiring cause analysis.
- If tenant row-level permissions hid 2 rows from the query, it is an **access/scope configuration error**—insufficient evidence to claim missing source data.
- If the query timed out while the framework read an 8-row partial cursor, it is an **execution failure**, not a trustworthy count of 8.
- If the source calendar declares **8 expected** for this holiday window, there is no source defect; the old manifest expecting 10 was simply misversioned.

**Accurate measurement is not just running a query; you must prove the output matches the population and cutoff the rule claims.**

### 2.4. Diagnostic Questions Before Assigning a Label

1. Is there an **expected rule invocation** registered in the registry/orchestrator?
2. Are `run_id`, `attempt_id`, source snapshot, and rule version attached?
3. Did the source reader commit completely with counts and checksums/evidence?
4. Did the query **finish cleanly**, or cancel/timeout leaving partial output?
5. Were references, manifests, watermarks, and schemas ready at `as_of`?
6. Which violations have verifiable **event IDs, values, and reason codes**?
7. Did a retry execute against the **exact same input snapshot** or read newer data?
8. When zero bad records appear, was that **0 actual violations** or an evaluator producing no output?
9. With all prerequisites intact, does data satisfy the predicate at the true business grain?
10. Should **`HOLD` apply to release** even before proving the data itself is bad?

## 3. Separating Three Status Axes: Execution, Quality, and Publication

### 3.1. Never Use a Single `is_success` Flag

A minimal result contract should carry:

```text
execution_state:
  SUCCEEDED | FAILED | NOT_STARTED | CANCELLED

quality_outcome:
  PASS | DATA_FAIL | PARTIAL_UNPROVEN |
  NOT_EVALUATED | NOT_APPLICABLE

root_cause_category:
  DATA | SOURCE_DATA | INFRA | DEPENDENCY |
  ACCESS | RULE_CONFIG | SCHEDULER | NONE | UNKNOWN

publication_state:
  RELEASE | HOLD | QUARANTINE | APPROVED_EXCEPTION
```

**Not every combination is valid.** For instance:

- `execution=SUCCEEDED, quality=DATA_FAIL` is completely normal: the rule ran properly and **caught a real defect**.
- `execution=FAILED, quality=PASS` is invalid unless backed by a separately committed, verified result from another attempt.
- `execution=SUCCEEDED, quality=PARTIAL_UNPROVEN` is normal when the query succeeded yet the expected manifest proves source rows are missing.
- `execution=NOT_STARTED, quality=NOT_EVALUATED` must be caught by the watchdog.

A rule result must never persist `violation_count=0` when execution failed. Store `NULL`/`UNKNOWN` with an explanation instead of filling defaults.

### 3.2. Evidence and Coverage Form the Fourth Axis

Outcomes alone are not enough. Each result needs:

- `expected_n`: logical records/slots/partitions **that should exist**, when determinable.
- `observed_n`: canonicalized logical records actually present in the snapshot.
- `assessed_n`: records over which the rule **actually completed evaluation**.
- `violation_n`: **confirmed violations**, which may stay unknown on job failures.
- `not_assessed_n`: unevaluated or missing expected source records—never conflated with `NOT_APPLICABLE`.
- `coverage_source` and `coverage_evaluation` (explicit denominator definitions).
- `snapshot_id`, `as_of`, `rule_version`, `attempt_id`.

A check catching defects on a subset can **prove `FAIL`** for zero-tolerance rules yet cannot report an exact **population-wide failure rate**. Conversely, zero defects on a subset **only proves** "0 failures inside the checked slice."

### 3.3. Why Fail-Closed Does Not Mean Labeling Data as `DATA_FAIL`

**Fail-closed publication** means **blocking release** whenever required checks are unverified, even without proof that source data is corrupt. It does **not** mean accusing the data of failing business rules.

| Situation | Data Quality Verdict | Release Gate |
| --- | --- | --- |
| `C01` completes across all 10 rows, sees 2 `NULL`s. | `DATA_FAIL` | `HOLD` (if `CRITICAL`). |
| Query times out with zero committed results. | `NOT_EVALUATED_INFRA` | `HOLD`. |
| Reference snapshot unready, source events complete. | `NOT_EVALUATED_DEPENDENCY` | `HOLD` if required. |
| Fully evaluated, 0 violations, manifest verified. | `PASS` | Eligible for `RELEASE` if all other gates pass. |
| Rule inapplicable under signed exclusion policy. | `NOT_APPLICABLE` | May pass per policy; never relabel as `PASS`. |
| Zero job invocation despite scheduled requirement. | `NOT_EVALUATED_JOB_MISSING` | `HOLD` and independent alert. |

### 3.4. Essential Diagnostic Precedence

```mermaid
flowchart TD
    A["Expected evaluation registered?"]
    B{"Worker/job started?"}
    C["NOT_EVALUATED_JOB_MISSING"]
    D{"Inputs, access, dependencies ready?"}
    E["NOT_EVALUATED_* + reason"]
    F{"Execution finished and evidence committed?"}
    G["NOT_EVALUATED_INFRA / RULE_CONFIG"]
    H{"Verified violation observed?"}
    I["DATA_FAIL + exact record evidence"]
    J{"Expected population fully assessed?"}
    K["PASS"]
    L["PARTIAL_UNPROVEN"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"Yes"| I
    H -->|"No"| J
    J -->|"Yes"| K
    J -->|"No"| L
```

This diagram illustrates the default flow; **committed violations from prior valid scans** can still serve as `DATA_FAIL` evidence even if a later retry crashes. The system must enforce **clear rules tying evidence to attempts and snapshots**, refusing to stitch mismatched attempt fragments from different snapshots into a fake evaluation.

### 3.5. How "No Data" Means Three Distinct Things

| Source / State | Conclusion |
| --- | --- |
| Authoritative manifest states `expected=0` for an empty schedule slot. | `NOT_APPLICABLE_EXPECTED_EMPTY` or a distinct `PASS` on source-manifest validation. |
| Query returns `0` while manifest is missing. | `UNKNOWN_EXPECTED`/`NOT_EVALUATED`, never infer `PASS`. |
| Manifest expects `10`, observed `0`, snapshot finalized. | **`DATA_FAIL_SOURCE_INCOMPLETE`** on presence check; downstream checks have zero rows to assess. |

In short, `COUNT(*) = 0` alone **never reveals** which conclusion applies.

### 3.6. Record-Level, Rule-Level, and Run-Level States Differ

A record can carry `FAIL_REQUIRED_CUSTOMER` while the check job shows `SUCCEEDED`; the overall run enters `HOLD` due to both confirmed violations and a `NOT_EVALUATED` reference rule. Never report:

```text
run status=FAILED ⇒ all rows are bad
```

Instead report:

```text
run status=COMPLETED_WITH_FINDINGS_AND_BLOCKERS
  rule CUSTOMER_REQUIRED: DATA_FAIL, 2 violations
  rule AMOUNT_POSITIVE: PASS, 0 violations
  rule CUSTOMER_REFERENCE: NOT_EVALUATED_INFRA
  publication: HOLD
```

Even `"run completed"` requires an exact definition: a scheduler job finishing differs from all **expected rule outputs** committing cleanly.

## 4. Golden Dataset: 20 Expected IDs, 14 Checks, and Five Outcome Categories

We build a **synthetic fixture**, unrelated to live production data, so every count across PostgreSQL, Java, exercises, and solutions shares one independent oracle. Two tenants `A` and `B` come from source `SYN_ORDERS` at grain **logical order event**. Each expects 10 events within a one-hour window backed by an authoritative producer manifest.

```text
source_system       = SYN_ORDERS
business_window     = [2026-12-09T09:00:00Z,
                       2026-12-09T10:00:00Z)
evaluation_as_of    = 2026-12-09T10:10:00Z
source_snapshot     = SYN-SNAPSHOT-20261209-1010
expected_manifest   = SYN-20-EVENTS-FINAL
tenant scopes       = A, B
expected event IDs  = A01..A10, B01..B10
source count        = 2
expected IDs each   = 10
physical receipts   = 20 (18 original + 2 verified retries)
canonical observed  = 18 (A10 + B8)
missing expected    = 2  (B09,B10)
check rules each    = 7
scheduled checks    = 14
freshness max age   = 30 minutes since latest visible valid event
```

Here **manifest final** is assumed **independently verified** by the coordinating source: `A` and `B` each expect 10 IDs at this snapshot. That guarantee **does not** prove the pipeline received them all; comparing the manifest against canonical observations exposes `B` missing `B09`/`B10`. Never synthesize manifests via `SELECT COUNT(*) FROM observed`.

### 4.1. Valid and Violating Source Records

20 IDs are **expected**, yet only 18 logical events **arrived**:

| Tenant | Observed Event IDs | Content Evidence |
| --- | --- | --- |
| `A` | `A01..A10` | `customer_id=NULL` on **`A03, A08`**; `order_no=AO-006` on **`A06, A07`** creating one duplicate group; all `amount > 0`. |
| `B` | `B01..B08` | `amount=-5` on **`B04`**; all observed records have non-null `customer_id` and distinct `order_no`. |
| `B` | **`B09, B10` missing** | Manifest confirms expected, yet zero canonical receipts exist at snapshot. |

Two verified exact transport redeliveries:

```text
receipt orig|A02 and retry|A02
  → one canonical logical event A02.

receipt orig|B03 and retry|B03
  → one canonical logical event B03.
```

Raw receipts = `18 originals + 2 verified retries` = **20**, which does **not** mean 20 business events. This snapshot contains zero payload conflicts; any conflicting retry must raise `IDENTITY_CONFLICT` instead of arbitrarily picking one variant. All expected event IDs carry unambiguous tenant/source scope, and physical redeliveries are never misclassified as business duplicates.

### 4.2. Event-Time and Freshness Across Both Tenants

```text
A latest valid observed event_ts = 09:55
B latest valid observed event_ts = 09:30
as_of                            = 10:10

A event freshness age = 15 minutes → PASS <= 30m
B event freshness age = 40 minutes → DATA_FAIL > 30m
```

The freshness rule measures **time elapsed since the newest valid event actually reached the warehouse**—i.e., **visible-data liveness**. Do not assert that the newest event *existing at the producer* is `09:30` while source events remain missing; the manifest proves `B09`/`B10` have not arrived. Even an event ingested recently fails freshness if its event timestamp is old.

### 4.3. Seven Checks Per Tenant

| ID | Rule Name | Predicate / Prerequisite |
| --- | --- | --- |
| **COV** | `SOURCE_EXPECTED_COVERAGE` | Every expected event ID has a canonical observation at `as_of`. |
| **REQ** | `CUSTOMER_REQUIRED` | `customer_id IS NOT NULL` across observed; requires full source coverage to declare full `PASS`. |
| **AMT** | `AMOUNT_POSITIVE` | `amount > 0`; a single `amount <= 0` event suffices to prove `FAIL` under zero tolerance. |
| **UNIQ** | `ORDER_NUMBER_UNIQUE` | No two distinct canonical events share `(tenant, order_no)`; passing requires full expected source. |
| **REF** | `CUSTOMER_REFERENCE_EXISTS` | Customer reference snapshot is `FINAL` and lookups complete successfully. |
| **FRESH** | `VISIBLE_EVENT_FRESHNESS` | `as_of - MAX(valid event_ts) <= 30m` per source liveness contract. |
| **RECON** | `RECONCILE_CONTROL_TOTAL` | Target control manifest/snapshot ready, reconciliation query succeeds, totals match. |

Both **AMT** and **REQ** catch real record defects; yet when sources are incomplete, **0 violations across observed rows** never proves population-wide `PASS`. Checks **REF** and **RECON** intentionally inject prerequisite/infra errors to model operational reality.

### 4.4. External Control-Plane Evidence (Never Faked as Data Errors)

| Tenant / Rule | External Evidence | Diagnosis |
| --- | --- | --- |
| `A` / `REF` | Lookup service returns **HTTP 503**; zero valid reference-join output committed. | **`NOT_EVALUATED_INFRA`**, requiring platform/reference service investigation. |
| `A` / `RECON` | Target control manifest is unpublished/unfinalized at cutoff. | **`NOT_EVALUATED_DEPENDENCY`**, await target owner; cannot claim amount reconciliation `FAIL`. |
| `B` / `REF` | Customer reference snapshot for tenant `B` is not `FINAL`; lookup not started. | **`NOT_EVALUATED_DEPENDENCY`**. |
| `B` / `RECON` | SQL check launched yet hit statement timeout (**`SQLSTATE 57014`**) prior to commit. | **`NOT_EVALUATED_INFRA`**, discard any partial output. |

These are **fixture input assumptions**, not live network failures. In production, HTTP 503 can stem from autoscaling limits or downstream outages requiring request IDs/headers/service logs for RCA. "Snapshot not final" differs from HTTP 503: one is a **data-readiness dependency**, the other an **execution capability failure**.

### 4.5. Matrix of 14 Expected Rule Evaluations

| Tenant | Rule | Execution | Quality Outcome | Evidence |
| --- | --- | --- | --- | --- |
| A | `COV` | `SUCCEEDED` | **`PASS`** | 10/10 expected IDs present. |
| A | `REQ` | `SUCCEEDED` | **`DATA_FAIL`** | `A03, A08` missing customer; **2/10**. |
| A | `AMT` | `SUCCEEDED` | **`PASS`** | 0 invalid amounts / 10. |
| A | `UNIQ` | `SUCCEEDED` | **`DATA_FAIL`** | `AO-006` spans `A06, A07`: **1 group, 2 affected, 1 extra**. |
| A | `REF` | `FAILED` | **`NOT_EVALUATED_INFRA`** | Reference lookup `HTTP 503`. |
| A | `FRESH` | `SUCCEEDED` | **`PASS`** | Latest `09:55`, age `15m <= 30m`. |
| A | `RECON` | `NOT_STARTED` | **`NOT_EVALUATED_DEPENDENCY`** | Target manifest not final. |
| B | `COV` | `SUCCEEDED` | **`DATA_FAIL`** | Missing **`B09, B10`**, presence `8/10`. |
| B | `REQ` | `SUCCEEDED` | **`PARTIAL_UNPROVEN`** | `0 NULL` across **8 observed**, 2 expected unobserved. |
| B | `AMT` | `SUCCEEDED` | **`DATA_FAIL`** | **`B04` `amount=-5`**, 1 confirmed failure / 8 observed. |
| B | `UNIQ` | `SUCCEEDED` | **`PARTIAL_UNPROVEN`** | 8 observed order numbers unique, yet `B09`/`B10` unknown. |
| B | `REF` | `NOT_STARTED` | **`NOT_EVALUATED_DEPENDENCY`** | Reference snapshot not `FINAL`. |
| B | `FRESH` | `SUCCEEDED` | **`DATA_FAIL`** | Latest visible `09:30`; age `40m > 30m`. |
| B | `RECON` | `FAILED` | **`NOT_EVALUATED_INFRA`** | `SQLSTATE 57014` statement timeout. |

**Keep two points crystal clear:** `B`/`AMT` is still **`DATA_FAIL`** because `B04` is proven invalid; full source is unnecessary to prove a zero-tolerance rule failed. Meanwhile `B`/`REQ` and `B`/`UNIQ` remain **`PARTIAL_UNPROVEN`** because zero errors across 8 rows never prove the 2 missing rows are clean and unique.

### 4.6. Exact Rollups Across Both Axes

```text
EXPECTED_CHECKS                         = 14
SUCCEEDED_WITH_EVIDENCE                = 10
FAILED_TO_EXECUTE_INFRA                 =  2
BLOCKED_BY_UNREADY_DEPENDENCY           =  2

QUALITY_PASS                            =  3
QUALITY_DATA_FAIL                       =  5
QUALITY_PARTIAL_UNPROVEN                =  2
QUALITY_NOT_EVALUATED_INFRA             =  2
QUALITY_NOT_EVALUATED_DEPENDENCY        =  2

EXPECTED_LOGICAL_EVENT_IDS             = 20
OBSERVED_CANONICAL_LOGICAL_EVENTS      = 18
MISSING_SOURCE_EVENT_IDS               =  2
PHYSICAL_RECEIPTS                      = 20
VERIFIED_EXACT_TRANSPORT_REDELIVERIES  =  2
SOURCE_PRESENCE_COVERAGE               = 18/20 = 90%
RULE_EXECUTION_SUCCESS                 = 10/14 ≈ 71.43%
RULE_PROVEN_PASS_OR_FAIL               =  8/14 ≈ 57.14%
FULL_RULE_PASS                         =  3/14 ≈ 21.43%
```

These ratios measure **different things**. `10/14` counts checks that finished executing and logged evidence, yet only 8 carry proven `PASS` or `FAIL` verdicts (`3 PASS + 5 FAIL`), while 2 are **`PARTIAL_UNPROVEN`**. `3/14` must **never** be called "a `21.43%` quality score" absent a scoring policy—it is simply **passing checks over expected checks**.

\[
\begin{aligned}
14 &= 3+5+2+2+2,\\
14 &= 10+2+2,\\
20 &= 18+2
\quad\text{(expected = canonical observed + missing)},\\
20 &= 18+2
\quad\text{(physical receipts = canonical + verified retries)}.
\end{aligned}
\]

**Both `20 = 18 + 2` equations coincidentally share numbers yet span two different grains**: one `"2"` represents **missing expected `B09`/`B10`**, the other **extra transport receipts `A02`/`B03`**. Never equate `20` raw receipts with 100% arrival of the `20` expected source events.

### 4.7. Whole-Run Quality Gate

Illustrative policy:

```text
source manifest and snapshot must be trustworthy
all seven rules per tenant are required and CRITICAL
DATA_FAIL in any rule ⇒ HOLD
PARTIAL_UNPROVEN ⇒ HOLD
NOT_EVALUATED_* ⇒ HOLD
only all verified PASS or approved scoped NOT_APPLICABLE
  ⇒ eligible for RELEASE
```

The golden verdict is **`HOLD`** due to:

- **5 proven `DATA_FAIL`** rule findings.
- **2 `PARTIAL_UNPROVEN`** from missing source events on `B`.
- **2 `NOT_EVALUATED_INFRA`**.
- **2 `NOT_EVALUATED_DEPENDENCY`**.

Never call those 4 unexecuted checks "4 data failures." Open **data-quality incidents** for proven defects and **platform/dependency incidents** for evaluation gaps, linked to the same run and upstream context. Never spawn 14 duplicate alerts simply from runner retries.

### 4.8. Oracle Independence and Confusable Failure Modes

| Check ID | Expected |
| --- | --- |
| `OR-01` | `A` has `10` expected, `10` observed; `B` has `10` expected, `8` observed. |
| `OR-02` | `B` missing IDs are exactly **`B09, B10`**; total source coverage `90%`. |
| `OR-03` | `A` has **2 required-customer violations** `A03, A08`. |
| `OR-04` | `B` has **1 amount violation** `B04 = -5`. |
| `OR-05` | `A` has **1 duplicate group** `AO-006` spanning `A06, A07`; retries excluded. |
| `OR-06` | `A` event freshness **`15m`**, `B` **`40m`** at `10:10`. |
| `OR-07` | Two HTTP/SQL execution failures: `A`/`REF` and `B`/`RECON`. |
| `OR-08` | Two data dependency blockers: `A`/`RECON` and `B`/`REF`. |
| `OR-09` | Two partial/unproven checks: `B`/`REQ` and `B`/`UNIQ`. |
| `OR-10` | Exactly `3 PASS`, `5 DATA_FAIL`, `2 PARTIAL`, `2 INFRA`, `2 DEP`; `RELEASE = HOLD`. |

**Never treat the implementation under test as its own oracle.** When modifying code, assert by **tenant + rule + outcome + witness event IDs/reason codes**. Buggy code can still output 5 `DATA_FAIL`s by mislabeling `B`/`RECON`'s timeout as `DATA_FAIL` while dropping `B`/`AMT`; checking totals alone fails.

## 5. PostgreSQL: Separating Data Findings From Execution State

### 5.1. Two Classes of Evidence One `COUNT(*)` Cannot Produce

**Data-plane evidence** covers source manifests, canonical event IDs, values, and timestamps evaluated by rules. **Control-plane evidence** covers scheduler attempts, HTTP/DB errors, dependency readiness, permissions, query plans, retries, and job health. A completed SQL query produces data-plane metrics; if that query itself times out and rolls back, it **cannot emit a `NOT_EVALUATED_INFRA` row from inside its own aborted query**. A scheduler/Java wrapper must catch the exception, persist the **attempt result** in a separate durable channel, and then combine evidence into a quality verdict.

In the pedagogical query below:

1. `expected_ids` models a source manifest **independent** of raw receipts.
2. `originals` intentionally omits `B09`/`B10` and plants data defects.
3. `raw_receipts` injects two exact transport retries.
4. `identity_profile` and `canonical` separate 20 physical receipts from 18 logical events.
5. `source_stats`, `record_stats`, and `duplicate_stats` compute verifiable facts.
6. `control_evidence` supplies **synthetic external control-plane facts**, rather than crashing live PostgreSQL mid-query.
7. `classified` applies policy to emit **14 rows**, each containing execution state, quality outcome, and evidence.

In production, never hardcode HTTP/SQL errors via `VALUES`; replace `control_evidence` with an integrity-protected table of **signed evaluation attempt logs / control-plane outcomes**.

### 5.2. Self-Contained PostgreSQL Query

This query uses standard PostgreSQL features (`generate_series`, `DISTINCT ON`, `FILTER`, `STRING_AGG`, `timestamptz`) via CTEs/`VALUES`/`SELECT` only, **without creating or altering any production table**.

```sql
WITH
params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 09:00:00+00'
            AS window_start,
        TIMESTAMPTZ '2026-12-09 10:00:00+00'
            AS window_end_exclusive,
        TIMESTAMPTZ '2026-12-09 10:10:00+00'
            AS as_of,
        INTERVAL '30 minutes' AS freshness_sla
),
tenant_manifest(tenant_id,expected_n,manifest_state) AS (
    VALUES
      ('A'::text,10,'FINAL'::text),
      ('B'::text,10,'FINAL'::text)
),
expected_ids AS (
    SELECT
      t.tenant_id,
      t.tenant_id||LPAD(seq.n::text,2,'0') AS event_id,
      seq.n AS ordinal_n
    FROM tenant_manifest AS t
    CROSS JOIN LATERAL generate_series(
      1,t.expected_n
    ) AS seq(n)
),
originals AS (
    SELECT
      x.tenant_id,x.event_id,
      'v1'::text AS event_version,
      CASE
        WHEN x.tenant_id='A' AND x.ordinal_n=10
          THEN TIMESTAMPTZ '2026-12-09 09:55:00+00'
        WHEN x.tenant_id='B' AND x.ordinal_n=8
          THEN TIMESTAMPTZ '2026-12-09 09:30:00+00'
        WHEN x.tenant_id='A'
          THEN p.window_start+
               x.ordinal_n*INTERVAL '5 minutes'
        ELSE p.window_start+
             x.ordinal_n*INTERVAL '3 minutes'
      END AS event_ts,
      CASE
        WHEN x.tenant_id='A'
         AND x.ordinal_n IN (3,8)
        THEN NULL::text
        ELSE x.tenant_id||'C-'||
             LPAD(x.ordinal_n::text,2,'0')
      END AS customer_id,
      CASE
        WHEN x.tenant_id='A'
         AND x.ordinal_n IN (6,7)
        THEN 'AO-006'
        ELSE x.tenant_id||'O-'||
             LPAD(x.ordinal_n::text,2,'0')
      END AS order_no,
      CASE
        WHEN x.tenant_id='B'
         AND x.ordinal_n=4
        THEN -5::numeric
        ELSE (100+10*x.ordinal_n)::numeric
      END AS amount
    FROM expected_ids AS x
    CROSS JOIN params AS p
    WHERE x.tenant_id='A'
       OR (x.tenant_id='B' AND x.ordinal_n<=8)
),
receipts_base AS (
    SELECT
      'orig|'||o.event_id AS receipt_id,
      o.tenant_id,o.event_id,o.event_version,
      o.event_ts,o.customer_id,o.order_no,o.amount,
      o.event_ts+INTERVAL '2 minutes' AS ingested_at
    FROM originals AS o
),
raw_receipts AS (
    SELECT * FROM receipts_base
    UNION ALL
    SELECT
      'retry|'||r.event_id,
      r.tenant_id,r.event_id,r.event_version,
      r.event_ts,r.customer_id,r.order_no,r.amount,
      r.ingested_at+INTERVAL '1 minute'
    FROM receipts_base AS r
    WHERE r.event_id IN ('A02','B03')
),
visible_receipts AS (
    SELECT r.*
    FROM raw_receipts AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at<=p.as_of
),
identity_profile AS (
    SELECT
      tenant_id,event_id,event_version,
      COUNT(*)::bigint AS physical_n,
      COUNT(DISTINCT ROW(
        event_ts,customer_id,order_no,amount
      ))::bigint AS payload_variants
    FROM visible_receipts
    GROUP BY tenant_id,event_id,event_version
),
canonical AS (
    SELECT DISTINCT ON (
      r.tenant_id,r.event_id,r.event_version
    )
      r.*
    FROM visible_receipts AS r
    JOIN identity_profile AS i
      ON i.tenant_id=r.tenant_id
     AND i.event_id=r.event_id
     AND i.event_version=r.event_version
    WHERE i.payload_variants=1
    ORDER BY
      r.tenant_id,r.event_id,r.event_version,
      r.ingested_at,r.receipt_id
),
source_stats AS (
    SELECT
      m.tenant_id,m.expected_n,
      COUNT(c.event_id)::bigint AS observed_n,
      STRING_AGG(
        e.event_id,',' ORDER BY e.event_id
      ) FILTER (WHERE c.event_id IS NULL)
        AS missing_event_ids
    FROM tenant_manifest AS m
    JOIN expected_ids AS e
      ON e.tenant_id=m.tenant_id
    LEFT JOIN canonical AS c
      ON c.tenant_id=e.tenant_id
     AND c.event_id=e.event_id
    GROUP BY m.tenant_id,m.expected_n
),
record_stats AS (
    SELECT
      tenant_id,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS required_fail_n,
      STRING_AGG(
        event_id,',' ORDER BY event_id
      ) FILTER (WHERE customer_id IS NULL)
        AS required_fail_ids,
      COUNT(*) FILTER (
        WHERE amount<=0 OR amount IS NULL
      )::bigint AS amount_fail_n,
      STRING_AGG(
        event_id,',' ORDER BY event_id
      ) FILTER (WHERE amount<=0 OR amount IS NULL)
        AS amount_fail_ids,
      MAX(event_ts) AS latest_event_ts
    FROM canonical
    GROUP BY tenant_id
),
key_groups AS (
    SELECT
      tenant_id,order_no,
      COUNT(*)::bigint AS member_n,
      STRING_AGG(
        event_id,',' ORDER BY event_id
      ) AS member_ids
    FROM canonical
    GROUP BY tenant_id,order_no
),
duplicate_stats AS (
    SELECT
      tenant_id,
      COUNT(*) FILTER (
        WHERE member_n>1
      )::bigint AS duplicate_groups_n,
      COALESCE(SUM(member_n-1) FILTER (
        WHERE member_n>1
      ),0::numeric) AS extra_occurrences_n,
      STRING_AGG(
        order_no||'['||member_ids||']',
        ';' ORDER BY order_no
      ) FILTER (WHERE member_n>1) AS duplicate_members
    FROM key_groups
    GROUP BY tenant_id
),
data_facts AS (
    SELECT
      s.tenant_id,s.expected_n,s.observed_n,
      s.missing_event_ids,
      s.expected_n-s.observed_n AS missing_n,
      COALESCE(r.required_fail_n,0) AS required_fail_n,
      r.required_fail_ids,
      COALESCE(r.amount_fail_n,0) AS amount_fail_n,
      r.amount_fail_ids,
      COALESCE(d.duplicate_groups_n,0)
        AS duplicate_groups_n,
      COALESCE(d.extra_occurrences_n,0)
        AS extra_occurrences_n,
      d.duplicate_members,
      r.latest_event_ts,
      p.as_of-r.latest_event_ts AS event_age
    FROM source_stats AS s
    CROSS JOIN params AS p
    LEFT JOIN record_stats AS r
      ON r.tenant_id=s.tenant_id
    LEFT JOIN duplicate_stats AS d
      ON d.tenant_id=s.tenant_id
),
rule_catalog(rule_id) AS (
    VALUES
      ('COV'::text),('REQ'),('AMT'),('UNIQ'),
      ('REF'),('FRESH'),('RECON')
),
control_evidence(
    tenant_id,rule_id,control_state,reason_code
) AS (
    VALUES
      ('A'::text,'REF'::text,
       'EXECUTION_FAILURE'::text,'HTTP_503'::text),
      ('A','RECON',
       'DEPENDENCY_NOT_READY','TARGET_MANIFEST_NOT_FINAL'),
      ('B','REF',
       'DEPENDENCY_NOT_READY','CUSTOMER_REFERENCE_NOT_FINAL'),
      ('B','RECON',
       'EXECUTION_FAILURE','SQLSTATE_57014_TIMEOUT')
),
scheduled_checks AS (
    SELECT
      f.*,c.rule_id,
      ext.control_state,ext.reason_code
    FROM data_facts AS f
    CROSS JOIN rule_catalog AS c
    LEFT JOIN control_evidence AS ext
      ON ext.tenant_id=f.tenant_id
     AND ext.rule_id=c.rule_id
),
classified AS (
    SELECT
      q.*,
      CASE
        WHEN q.control_state='EXECUTION_FAILURE'
          THEN 'NOT_EVALUATED_INFRA'
        WHEN q.control_state='DEPENDENCY_NOT_READY'
          THEN 'NOT_EVALUATED_DEPENDENCY'
        WHEN q.rule_id='COV' THEN
          CASE WHEN q.missing_n>0
            THEN 'DATA_FAIL' ELSE 'PASS' END
        WHEN q.rule_id='REQ' THEN
          CASE WHEN q.required_fail_n>0
            THEN 'DATA_FAIL'
            WHEN q.missing_n>0
            THEN 'PARTIAL_UNPROVEN'
            ELSE 'PASS' END
        WHEN q.rule_id='AMT' THEN
          CASE WHEN q.amount_fail_n>0
            THEN 'DATA_FAIL'
            WHEN q.missing_n>0
            THEN 'PARTIAL_UNPROVEN'
            ELSE 'PASS' END
        WHEN q.rule_id='UNIQ' THEN
          CASE WHEN q.duplicate_groups_n>0
            THEN 'DATA_FAIL'
            WHEN q.missing_n>0
            THEN 'PARTIAL_UNPROVEN'
            ELSE 'PASS' END
        WHEN q.rule_id='FRESH' THEN
          CASE
            WHEN q.latest_event_ts IS NULL
              THEN 'DATA_FAIL'
            WHEN q.event_age>p.freshness_sla
              THEN 'DATA_FAIL'
            ELSE 'PASS' END
        ELSE 'NOT_EVALUATED_RULE_CONFIG'
      END AS quality_outcome
    FROM scheduled_checks AS q
    CROSS JOIN params AS p
)
SELECT
    tenant_id,rule_id,
    CASE
      WHEN quality_outcome='NOT_EVALUATED_INFRA'
        THEN 'FAILED'
      WHEN quality_outcome='NOT_EVALUATED_DEPENDENCY'
        THEN 'NOT_STARTED'
      ELSE 'SUCCEEDED'
    END AS execution_state,
    quality_outcome,
    expected_n,observed_n,missing_n,
    CASE rule_id
      WHEN 'COV' THEN missing_n
      WHEN 'REQ' THEN required_fail_n
      WHEN 'AMT' THEN amount_fail_n
      WHEN 'UNIQ' THEN extra_occurrences_n
      WHEN 'FRESH' THEN
        CASE WHEN quality_outcome='DATA_FAIL'
          THEN 1 ELSE 0 END
      ELSE NULL::numeric
    END AS confirmed_violations,
    CASE rule_id
      WHEN 'COV' THEN missing_event_ids
      WHEN 'REQ' THEN required_fail_ids
      WHEN 'AMT' THEN amount_fail_ids
      WHEN 'UNIQ' THEN duplicate_members
      WHEN 'FRESH' THEN
        latest_event_ts::text
      ELSE reason_code
    END AS evidence_or_reason,
    event_age
FROM classified
ORDER BY tenant_id,
  CASE rule_id
    WHEN 'COV' THEN 1
    WHEN 'REQ' THEN 2
    WHEN 'AMT' THEN 3
    WHEN 'UNIQ' THEN 4
    WHEN 'REF' THEN 5
    WHEN 'FRESH' THEN 6
    WHEN 'RECON' THEN 7
  END;
```

### 5.3. SQL Details to Examine Closely

**Expected source comes from its own CTE:** `expected_ids` expands 10 IDs per tenant from the manifest. `originals` intentionally skips `B09`/`B10`; deriving expected IDs from `originals` would make detecting missing events impossible.

**Physical vs canonical:** `raw_receipts` emits 20 physical rows. `identity_profile` finds two event versions with `physical_n=2` and identical payloads; `canonical` preserves 18 logical event rows. `ingested_at` differs yet stays outside typed payload equality, since receipt delivery time is **not** business event content.

**Anti-missing join:** `source_stats` uses `LEFT JOIN expected_ids → canonical`, preserving `B09`/`B10` inside `missing_event_ids`. An inner join would drop missing rows and falsely report `B` as complete.

**When a query aborts:** This SQL completes only because `control_evidence` is **seeded as rows**. In reality, a cancelled query aborts mid-CTE and cannot output `quality_outcome`. Log failures inside a **separate durable controller transaction**, then classify via registry and attempt logs.

**`B`/`AMT` remains `DATA_FAIL` despite incomplete sources:** `B04` has `amount = -5`, proving a zero-tolerance predicate breach. Yet never claim `"total 1 failure / 10"` because `B09`/`B10` could hold additional failures.

**`B`/`REQ` and `B`/`UNIQ` stay `PARTIAL`:** Both queries finish cleanly with 0 observed violations across 8 records, yet **cannot promote to `PASS`** while the manifest expects 10.

**Missing keys, invalid event times, and identity conflicts:** While absent in this fixture, production checks them first. If `event_id` or `event_ts` is untrustworthy, source coverage and freshness may need `NOT_EVALUATED_IDENTITY_OR_TIME` rather than silently dropping bad rows from joins.

### 5.4. Expected Output Across the 14 Checks

| Tenant | Rule | Execution | Outcome | `confirmed_violations` | Evidence/Reason |
| --- | --- | --- | --- | ---: | --- |
| A | `COV` | `SUCCEEDED` | `PASS` | 0 | Missing IDs `NULL`. |
| A | `REQ` | `SUCCEEDED` | `DATA_FAIL` | 2 | `A03,A08`. |
| A | `AMT` | `SUCCEEDED` | `PASS` | 0 | None. |
| A | `UNIQ` | `SUCCEEDED` | `DATA_FAIL` | 1 | `AO-006[A06,A07]`. |
| A | `REF` | `FAILED` | `NOT_EVALUATED_INFRA` | **`NULL`** | `HTTP_503`. |
| A | `FRESH` | `SUCCEEDED` | `PASS` | 0 | `09:55`, age `15m`. |
| A | `RECON` | `NOT_STARTED` | `NOT_EVALUATED_DEPENDENCY` | **`NULL`** | `TARGET_MANIFEST_NOT_FINAL`. |
| B | `COV` | `SUCCEEDED` | `DATA_FAIL` | 2 | `B09,B10`. |
| B | `REQ` | `SUCCEEDED` | `PARTIAL_UNPROVEN` | 0 observed | None in `B01–B08`. |
| B | `AMT` | `SUCCEEDED` | `DATA_FAIL` | 1 | `B04`. |
| B | `UNIQ` | `SUCCEEDED` | `PARTIAL_UNPROVEN` | 0 observed | None in `B01–B08`. |
| B | `REF` | `NOT_STARTED` | `NOT_EVALUATED_DEPENDENCY` | **`NULL`** | `CUSTOMER_REFERENCE_NOT_FINAL`. |
| B | `FRESH` | `SUCCEEDED` | `DATA_FAIL` | 1 threshold breach | `09:30`, age `40m`. |
| B | `RECON` | `FAILED` | `NOT_EVALUATED_INFRA` | **`NULL`** | `SQLSTATE_57014_TIMEOUT`. |

`confirmed_violations=1` on `B`/`FRESH` counts **one metric-threshold breach**, not one bad row. Preserve `violation_unit` (event count, extra key-group occurrences, missing source IDs, metric threshold) so you never add `2 + 1 + 1` nonsense-wise into `"4 defective records"`.

### 5.5. Why You Must Never Sum Unrelated Grains Into One Count

Across the 5 `DATA_FAIL` verdicts:

- `A`/`REQ`: **2 records** missing `customer_id`.
- `A`/`UNIQ`: **1 extra occurrence**, **2 affected records**.
- `B`/`COV`: **2 missing expected event IDs**.
- `B`/`AMT`: **1 record** with invalid amount.
- `B`/`FRESH`: **1 source-level freshness breach**.

These quantities live at **different grains**. Never sum them into `"7 bad records"` because one record can breach multiple rules and freshness is source-wide. Obtaining **distinct bad event IDs** requires joining per-record evidence by identity; missing source IDs and source-level breaches remain separate categories.

### 5.6. SQLSTATE Never Certifies Root Cause on Its Own

| Evidence | Initial Classification | Requires Verification |
| --- | --- | --- |
| `SQLSTATE 57014` | Query canceled, **possibly** statement timeout. | Driver/server message, timeout/cancel origin, server logs, query ID. |
| `SQLSTATE 08006` | Connection failure. | Network, failover, DB node health, DNS/TLS. |
| `SQLSTATE 42501` | Insufficient privilege. | Role/tenant grants, policy, secrets, deployment. |
| `SQLSTATE 42P01` | Undefined table. | Wrong schema/`search_path`, migration/version drift. |
| `SQLSTATE 23505` | Unique-constraint violation on write. | Real business duplicate, race/idempotency bug, or wrong constraint scope? |
| `HTTP 503` | Service unavailable. | Service logs, gateway, rate limits, upstream dependencies. |
| `HTTP 401/403` | Authentication/authorization failure. | Expired token/secret, ACLs, identity scopes. |
| Java `OutOfMemoryError` | Runtime resource failure. | Heap limits, retained state leaks, batch sizes, JVM/container bounds. |

`23505` can reflect a **business-key conflict**, yet **does not automatically prove** the source itself is corrupt: check key schema, transaction races, and idempotency first. Never map all SQL errors blindly to `DATA_FAIL` or all exceptions blindly to `INFRA`.

### 5.7. When `NULL` Carries Two Opposite Meanings

- `customer_id IS NULL` on an **inspected record** → **data defect** for `CUSTOMER_REQUIRED`.
- `violation_count IS NULL` inside **result metadata** after a timeout/unrun check → **unknown count**, neither `0` nor `1` violation.

Well-designed schemas **never overload one nullable column ambiguously**: outcome, reason, and denominator stay explicit. Example:

```sql
-- Output contract design illustration, not an inline check:
SELECT
    'B'::text AS tenant_id,
    'RECON'::text AS rule_id,
    'FAILED'::text AS execution_state,
    'NOT_EVALUATED_INFRA'::text AS quality_outcome,
    NULL::bigint AS violation_n,
    'SQLSTATE_57014_TIMEOUT'::text AS reason_code;
```

`NULL` inside `violation_n` means "defect count unknown"—**never** "zero defects."

## 6. Java 17: Typed Results Preventing Exceptions From Passing as Clean

### 6.1. Evaluator Design Principles

Java must **encode unambiguous states in types**:

```text
execution_state:
  SUCCEEDED / FAILED / NOT_STARTED

quality_outcome:
  PASS / DATA_FAIL / PARTIAL_UNPROVEN /
  NOT_EVALUATED_INFRA / NOT_EVALUATED_DEPENDENCY

confirmed_violations:
  integer >= 0, only when evaluated
  NULL when execution failed or did not start
```

Never write:

```java
// WRONG: timeouts make data appear clean.
int bad = 0;
try {
    bad = runQualityQuery();
} catch (Exception ignored) {
    // bad remains 0
}
return bad == 0; // false green!
```

Exceptions and `Error`s describe **execution failure**, not business predicates; result objects must attach reason codes and evidence. Never catch broad exceptions and quietly default metrics.

### 6.2. Java Fixture and Immutable Result Types

Below is a **pure JDK 17** program in a single file `DataVsInfraQualityDemo.java`. It makes zero network, file, or database calls. The four external control-plane outcomes are modeled via harness-supplied `ProbeEvidence`, without pretending live HTTP 503 or SQL timeouts fired inside the JVM.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DataVsInfraQualityDemo {
    static final Instant START =
        Instant.parse("2026-12-09T09:00:00Z");
    static final Instant AS_OF =
        Instant.parse("2026-12-09T10:10:00Z");
    static final Duration FRESHNESS_SLA =
        Duration.ofMinutes(30);

    enum Rule {
        COV,REQ,AMT,UNIQ,REF,FRESH,RECON
    }

    enum Execution {
        SUCCEEDED,FAILED,NOT_STARTED
    }

    enum Outcome {
        PASS,
        DATA_FAIL,
        PARTIAL_UNPROVEN,
        NOT_EVALUATED_INFRA,
        NOT_EVALUATED_DEPENDENCY
    }

    record Identity(String tenant,String eventId) {}

    record Event(
        String tenant,String eventId,String version,
        String orderNo,String customerId,long amount,
        Instant eventTs
    ) {
        Identity identity() {
            return new Identity(tenant,eventId);
        }
    }

    record Receipt(
        String receiptId,Event event,Instant ingestedAt
    ) {}

    record Manifest(
        String tenant,List<String> expectedIds,
        boolean finalised
    ) {}

    record Canonical(
        Map<Identity,Event> events,
        int visiblePhysicalReceipts,
        int verifiedRetries
    ) {}

    record Facts(
        String tenant,int expectedN,int observedN,
        List<String> missingIds,
        List<String> customerMissingIds,
        List<String> amountFailIds,
        List<String> duplicateGroupEvidence,
        int duplicateExtraN,Instant latestEventTs
    ) {
        int missingN() { return missingIds.size(); }
    }

    record ProbeEvidence(
        String tenant,Rule rule,Execution execution,
        Outcome outcome,String reasonCode
    ) {}

    record CheckResult(
        String tenant,Rule rule,Execution execution,
        Outcome outcome,Integer confirmedViolations,
        String evidenceOrReason,int expectedN,int observedN
    ) {
        String key() { return tenant+"/"+rule; }
    }

    record RunReport(
        List<CheckResult> checks,
        int physicalReceipts,int canonicalEvents,
        int verifiedRetries
    ) {}

    private DataVsInfraQualityDemo() {}

    static String id(String tenant,int ordinal) {
        return tenant+
          String.format(Locale.ROOT,"%02d",ordinal);
    }

    static void require(boolean condition,String reason) {
        if (!condition) throw new IllegalStateException(reason);
    }

    static List<Manifest> manifests() {
        List<Manifest> result=new ArrayList<>();
        for (String tenant : List.of("A","B")) {
            List<String> expected=new ArrayList<>();
            for (int i=1;i<=10;i++) {
                expected.add(id(tenant,i));
            }
            result.add(new Manifest(
                tenant,List.copyOf(expected),true));
        }
        return List.copyOf(result);
    }

    static List<Receipt> receipts() {
        List<Receipt> result=new ArrayList<>();
        for (String tenant : List.of("A","B")) {
            int max=tenant.equals("A")?10:8;
            for (int i=1;i<=max;i++) {
                String eventId=id(tenant,i);
                Instant eventTs;
                if (tenant.equals("A") && i==10) {
                    eventTs=Instant.parse(
                        "2026-12-09T09:55:00Z");
                } else if (tenant.equals("B") && i==8) {
                    eventTs=Instant.parse(
                        "2026-12-09T09:30:00Z");
                } else {
                    eventTs=START.plus(
                        Duration.ofMinutes(
                            (tenant.equals("A")?5L:3L)*i));
                }
                String orderNo=
                    tenant.equals("A") && (i==6 || i==7)
                      ? "AO-006"
                      : tenant+"O-"+
                        String.format(Locale.ROOT,"%02d",i);
                String customerId=
                    tenant.equals("A") && (i==3 || i==8)
                      ? null
                      : tenant+"C-"+
                        String.format(Locale.ROOT,"%02d",i);
                long amount=tenant.equals("B") && i==4
                    ? -5 : 100+10L*i;
                Event event=new Event(
                    tenant,eventId,"v1",orderNo,
                    customerId,amount,eventTs);
                Instant ingestedAt=eventTs.plusSeconds(120);
                result.add(new Receipt(
                    "orig|"+eventId,event,ingestedAt));
                if (eventId.equals("A02")
                    || eventId.equals("B03")) {
                    result.add(new Receipt(
                        "retry|"+eventId,event,
                        ingestedAt.plusSeconds(60)));
                }
            }
        }
        return List.copyOf(result);
    }

    static Canonical canonicalize(List<Receipt> receipts) {
        Map<Identity,Receipt> accepted=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();
        int visible=0,retries=0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            Objects.requireNonNull(receipt.event());
            Objects.requireNonNull(receipt.ingestedAt());
            if (receipt.ingestedAt().isAfter(AS_OF)) {
                continue; // not in this snapshot
            }
            visible++;
            require(receiptIds.add(receipt.receiptId()),
                "DUPLICATE_PHYSICAL_RECEIPT_ID");
            Event event=receipt.event();
            require(event.tenant()!=null
                    && event.eventId()!=null
                    && event.version()!=null
                    && event.eventTs()!=null,
                "INVALID_EVENT_ENVELOPE");
            require(!event.eventTs().isAfter(AS_OF),
                "FUTURE_EVENT_TIMESTAMP");
            Receipt previous=accepted.putIfAbsent(
                event.identity(),receipt);
            if (previous!=null) {
                // Fixture has one authoritative version per event.
                // Production needs source revision/LSN handling.
                require(previous.event().equals(event),
                    "EVENT_IDENTITY_OR_VERSION_CONFLICT");
                retries++;
                if (receipt.ingestedAt().isBefore(
                        previous.ingestedAt())) {
                    accepted.put(event.identity(),receipt);
                }
            }
        }
        Map<Identity,Event> canonical=new HashMap<>();
        for (Map.Entry<Identity,Receipt> entry
                : accepted.entrySet()) {
            canonical.put(
                entry.getKey(),entry.getValue().event());
        }
        return new Canonical(
            Map.copyOf(canonical),visible,retries);
    }

    static Map<String,Facts> analyze(
        List<Manifest> manifests,Canonical canonical
    ) {
        Map<String,Facts> result=new LinkedHashMap<>();

        for (Manifest manifest : manifests) {
            require(manifest.finalised(),
                "SOURCE_MANIFEST_NOT_FINAL");
            String tenant=manifest.tenant();
            Set<String> expected=new HashSet<>(
                manifest.expectedIds());
            require(expected.size()==manifest.expectedIds().size(),
                "DUPLICATE_EXPECTED_ID");
            List<Event> observed=new ArrayList<>();
            for (Event event : canonical.events().values()) {
                if (!event.tenant().equals(tenant)) continue;
                require(expected.contains(event.eventId()),
                    "UNEXPECTED_SOURCE_EVENT_ID");
                observed.add(event);
            }
            Set<String> found=new HashSet<>();
            for (Event e : observed) {
                require(found.add(e.eventId()),
                    "CANONICAL_EVENT_ID_DUPLICATED");
            }
            List<String> missing=new ArrayList<>(expected);
            missing.removeAll(found);
            missing.sort(Comparator.naturalOrder());

            List<String> requiredFailures=new ArrayList<>();
            List<String> amountFailures=new ArrayList<>();
            Map<String,List<String>> byOrder=new HashMap<>();
            Instant latest=null;
            for (Event event : observed) {
                if (event.customerId()==null) {
                    requiredFailures.add(event.eventId());
                }
                if (event.amount()<=0) {
                    amountFailures.add(event.eventId());
                }
                byOrder.computeIfAbsent(
                    event.orderNo(),
                    unused->new ArrayList<>()
                ).add(event.eventId());
                if (latest==null
                    || event.eventTs().isAfter(latest)) {
                    latest=event.eventTs();
                }
            }
            requiredFailures.sort(Comparator.naturalOrder());
            amountFailures.sort(Comparator.naturalOrder());
            List<String> duplicateEvidence=new ArrayList<>();
            int duplicateExtra=0;
            for (Map.Entry<String,List<String>> e
                    : byOrder.entrySet()) {
                if (e.getValue().size()>1) {
                    duplicateExtra+=e.getValue().size()-1;
                    e.getValue().sort(Comparator.naturalOrder());
                    duplicateEvidence.add(
                        e.getKey()+"["+
                        String.join(",",e.getValue())+"]");
                }
            }
            duplicateEvidence.sort(
                Comparator.naturalOrder());
            result.put(tenant,new Facts(
                tenant,expected.size(),observed.size(),
                List.copyOf(missing),
                List.copyOf(requiredFailures),
                List.copyOf(amountFailures),
                List.copyOf(duplicateEvidence),
                duplicateExtra,latest));
        }
        return Map.copyOf(result);
    }
```

### 6.3. Java Continuation: Control-Plane Contract and Classifier

To run, **paste this block immediately after `analyze`, still inside the class above**; then append section 6.4 containing `main` and the closing brace. These are **three parts of a single program**, not three standalone files.

```java
    static List<ProbeEvidence> controlEvidence() {
        // Seeded by test harness. Real production must use
        // authenticated controller/attempt logs.
        return List.of(
            new ProbeEvidence(
                "A",Rule.REF,Execution.FAILED,
                Outcome.NOT_EVALUATED_INFRA,"HTTP_503"),
            new ProbeEvidence(
                "A",Rule.RECON,Execution.NOT_STARTED,
                Outcome.NOT_EVALUATED_DEPENDENCY,
                "TARGET_MANIFEST_NOT_FINAL"),
            new ProbeEvidence(
                "B",Rule.REF,Execution.NOT_STARTED,
                Outcome.NOT_EVALUATED_DEPENDENCY,
                "CUSTOMER_REFERENCE_NOT_FINAL"),
            new ProbeEvidence(
                "B",Rule.RECON,Execution.FAILED,
                Outcome.NOT_EVALUATED_INFRA,
                "SQLSTATE_57014_TIMEOUT")
        );
    }

    static CheckResult checked(
        Facts facts,Rule rule,Outcome outcome,
        int violations,String evidence
    ) {
        require(violations>=0,"NEGATIVE_VIOLATION_COUNT");
        require(outcome==Outcome.DATA_FAIL
                || outcome==Outcome.PASS
                || outcome==Outcome.PARTIAL_UNPROVEN,
            "INVALID_EVALUATED_OUTCOME");
        require(
            !(outcome==Outcome.PASS && violations!=0),
            "PASS_WITH_VIOLATIONS");
        return new CheckResult(
            facts.tenant(),rule,Execution.SUCCEEDED,
            outcome,violations,evidence,
            facts.expectedN(),facts.observedN());
    }

    static CheckResult blocked(
        Facts facts,Rule rule,ProbeEvidence probe
    ) {
        require(probe.tenant().equals(facts.tenant())
                && probe.rule()==rule,
            "WRONG_PROBE_SCOPE");
        require(
            (probe.execution()==Execution.FAILED
             && probe.outcome()==Outcome.NOT_EVALUATED_INFRA)
            || (probe.execution()==Execution.NOT_STARTED
             && probe.outcome()==Outcome.NOT_EVALUATED_DEPENDENCY),
            "INVALID_CONTROL_PLANE_EVIDENCE");
        return new CheckResult(
            facts.tenant(),rule,
            probe.execution(),probe.outcome(),
            null,probe.reasonCode(),
            facts.expectedN(),facts.observedN());
    }

    static CheckResult classify(
        Facts facts,Rule rule,
        Map<String,ProbeEvidence> probes
    ) {
        String id=facts.tenant()+"/"+rule;
        ProbeEvidence probe=probes.get(id);
        if (probe!=null) return blocked(facts,rule,probe);

        return switch (rule) {
            case COV -> checked(
                facts,rule,
                facts.missingN()>0
                  ? Outcome.DATA_FAIL:Outcome.PASS,
                facts.missingN(),
                String.join(",",facts.missingIds()));

            case REQ -> checked(
                facts,rule,
                !facts.customerMissingIds().isEmpty()
                  ? Outcome.DATA_FAIL
                  : facts.missingN()>0
                    ? Outcome.PARTIAL_UNPROVEN
                    : Outcome.PASS,
                facts.customerMissingIds().size(),
                String.join(
                    ",",facts.customerMissingIds()));

            case AMT -> checked(
                facts,rule,
                !facts.amountFailIds().isEmpty()
                  ? Outcome.DATA_FAIL
                  : facts.missingN()>0
                    ? Outcome.PARTIAL_UNPROVEN
                    : Outcome.PASS,
                facts.amountFailIds().size(),
                String.join(",",facts.amountFailIds()));

            case UNIQ -> checked(
                facts,rule,
                facts.duplicateExtraN()>0
                  ? Outcome.DATA_FAIL
                  : facts.missingN()>0
                    ? Outcome.PARTIAL_UNPROVEN
                    : Outcome.PASS,
                facts.duplicateExtraN(),
                String.join(
                    ";",facts.duplicateGroupEvidence()));

            case FRESH -> {
                Instant latest=facts.latestEventTs();
                boolean stale=latest==null
                    || Duration.between(latest,AS_OF)
                               .compareTo(FRESHNESS_SLA)>0;
                // '1' below is one source-level SLA breach,
                // not one invalid business event.
                yield checked(
                    facts,rule,
                    stale?Outcome.DATA_FAIL:Outcome.PASS,
                    stale?1:0,
                    latest==null
                      ? "NO_VISIBLE_VALID_EVENT"
                      : latest.toString());
            }

            case REF,RECON ->
                throw new IllegalStateException(
                    "MISSING_CONTROL_PLANE_EVIDENCE: "+id);
        };
    }

    static RunReport run(
        List<Receipt> physical,
        List<Manifest> manifest,
        List<ProbeEvidence> controls
    ) {
        Canonical canon=canonicalize(physical);
        Map<String,Facts> facts=analyze(manifest,canon);
        Map<String,ProbeEvidence> probeIndex=new HashMap<>();
        for (ProbeEvidence evidence : controls) {
            String key=evidence.tenant()+"/"+evidence.rule();
            require(probeIndex.putIfAbsent(key,evidence)==null,
                "DUPLICATE_CONTROL_EVENT");
        }
        List<CheckResult> checks=new ArrayList<>();
        for (String tenant : List.of("A","B")) {
            Facts f=Objects.requireNonNull(
                facts.get(tenant),"missing tenant facts");
            for (Rule rule : Rule.values()) {
                checks.add(classify(f,rule,probeIndex));
            }
        }
        return new RunReport(
            List.copyOf(checks),
            canon.visiblePhysicalReceipts(),
            canon.events().size(),
            canon.verifiedRetries());
    }
```

### 6.4. Final Java Part: Independent Oracle and Negative Tests

```java
    static void goldenOracle(RunReport report) {
        require(report.physicalReceipts()==20,
            "PHYSICAL_RECEIPTS_20");
        require(report.canonicalEvents()==18,
            "CANONICAL_EVENTS_18");
        require(report.verifiedRetries()==2,
            "VERIFIED_RETRIES_2");
        require(report.checks().size()==14,
            "EXPECTED_14_CHECKS");

        Map<String,Outcome> expected=Map.ofEntries(
            Map.entry("A/COV",Outcome.PASS),
            Map.entry("A/REQ",Outcome.DATA_FAIL),
            Map.entry("A/AMT",Outcome.PASS),
            Map.entry("A/UNIQ",Outcome.DATA_FAIL),
            Map.entry("A/REF",Outcome.NOT_EVALUATED_INFRA),
            Map.entry("A/FRESH",Outcome.PASS),
            Map.entry("A/RECON",
                Outcome.NOT_EVALUATED_DEPENDENCY),
            Map.entry("B/COV",Outcome.DATA_FAIL),
            Map.entry("B/REQ",Outcome.PARTIAL_UNPROVEN),
            Map.entry("B/AMT",Outcome.DATA_FAIL),
            Map.entry("B/UNIQ",Outcome.PARTIAL_UNPROVEN),
            Map.entry("B/REF",
                Outcome.NOT_EVALUATED_DEPENDENCY),
            Map.entry("B/FRESH",Outcome.DATA_FAIL),
            Map.entry("B/RECON",Outcome.NOT_EVALUATED_INFRA)
        );

        EnumMap<Outcome,Integer> counts=
            new EnumMap<>(Outcome.class);
        Set<String> seen=new HashSet<>();
        for (CheckResult c : report.checks()) {
            require(seen.add(c.key()),
                "DUPLICATE_RULE_RESULT");
            require(c.outcome()==expected.get(c.key()),
                "WRONG_RULE_OUTCOME: "+c.key());
            counts.merge(c.outcome(),1,Integer::sum);
            if (c.execution()!=Execution.SUCCEEDED) {
                require(c.confirmedViolations()==null,
                    "FAILED_EXECUTION_MUST_NOT_HAVE_ZERO");
            } else {
                require(c.confirmedViolations()!=null,
                    "SUCCEEDED_MISSING_RESULT");
            }
            if (c.tenant().equals("A")) {
                require(c.expectedN()==10 && c.observedN()==10,
                    "A_SOURCE_COUNTS");
            } else {
                require(c.expectedN()==10 && c.observedN()==8,
                    "B_SOURCE_COUNTS");
            }
        }
        require(seen.equals(expected.keySet()),
            "EXPECTED_RULE_KEYS_MISMATCH");
        require(counts.getOrDefault(Outcome.PASS,0)==3,
            "PASS_3");
        require(counts.getOrDefault(Outcome.DATA_FAIL,0)==5,
            "DATA_FAIL_5");
        require(counts.getOrDefault(
            Outcome.PARTIAL_UNPROVEN,0)==2,"PARTIAL_2");
        require(counts.getOrDefault(
            Outcome.NOT_EVALUATED_INFRA,0)==2,"INFRA_2");
        require(counts.getOrDefault(
            Outcome.NOT_EVALUATED_DEPENDENCY,0)==2,"DEP_2");

        Map<String,CheckResult> index=new HashMap<>();
        for (CheckResult check : report.checks()) {
            index.put(check.key(),check);
        }
        require(index.get("A/REQ").confirmedViolations()==2
            && index.get("A/REQ").evidenceOrReason()
                .equals("A03,A08"),"CUSTOMER_WITNESS");
        require(index.get("A/UNIQ").confirmedViolations()==1
            && index.get("A/UNIQ").evidenceOrReason()
                .equals("AO-006[A06,A07]"),
            "DUPLICATE_MEMBER_WITNESS");
        require(index.get("B/COV").confirmedViolations()==2
            && index.get("B/COV").evidenceOrReason()
                .equals("B09,B10"),"MISSING_SOURCE_IDS");
        require(index.get("B/AMT").confirmedViolations()==1
            && index.get("B/AMT").evidenceOrReason()
                .equals("B04"),"AMOUNT_WITNESS");
        require(index.get("A/FRESH").confirmedViolations()==0
            && index.get("A/FRESH").evidenceOrReason()
                .equals("2026-12-09T09:55:00Z"),
            "A_FRESH_15_MINUTES");
        require(index.get("B/FRESH").confirmedViolations()==1
            && index.get("B/FRESH").evidenceOrReason()
                .equals("2026-12-09T09:30:00Z"),
            "B_STALE_40_MINUTES");
        require(index.get("A/REF").execution()==
                    Execution.FAILED
            && index.get("A/REF").evidenceOrReason()
                .equals("HTTP_503"),
            "A_REF_INFRA_WITNESS");
        require(index.get("B/RECON").execution()==
                    Execution.FAILED
            && index.get("B/RECON").evidenceOrReason()
                .equals("SQLSTATE_57014_TIMEOUT"),
            "B_RECON_INFRA_WITNESS");
    }

    static void conflictNegativeTest(
        List<Receipt> original
    ) {
        List<Receipt> corrupt=new ArrayList<>(original);
        Event changed=new Event(
            "A","A02","v1","AO-02",
            "AC-02",999,
            START.plus(Duration.ofMinutes(10)));
        corrupt.add(new Receipt(
            "conflict|A02",changed,
            AS_OF.minus(Duration.ofSeconds(10))));
        boolean caught=false;
        try {
            canonicalize(corrupt);
        } catch (IllegalStateException ex) {
            caught="EVENT_IDENTITY_OR_VERSION_CONFLICT"
                .equals(ex.getMessage());
        }
        require(caught,
            "PAYLOAD_CONFLICT_MUST_NOT_BE_RETRY");
    }

    static void missingProbeNegativeTest(
        List<Receipt> physical,List<Manifest> manifest
    ) {
        boolean caught=false;
        try {
            // A/REF, A/RECON, B/REF, B/RECON are
            // required. Missing control reports cannot PASS.
            run(physical,manifest,List.of());
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "MISSING_CONTROL_PLANE_EVIDENCE");
        }
        require(caught,"MISSING_PROBE_MUST_NOT_PASS");
    }

    public static void main(String[] args) {
        List<Receipt> physical=receipts();
        List<Manifest> manifest=manifests();
        RunReport report=run(
            physical,manifest,controlEvidence());
        goldenOracle(report);
        conflictNegativeTest(physical);
        missingProbeNegativeTest(physical,manifest);

        for (CheckResult check : report.checks()) {
            System.out.printf(
                Locale.ROOT,
                "%s/%s execution=%s outcome=%s"+
                " observed=%d/%d violations=%s reason=%s%n",
                check.tenant(),check.rule(),
                check.execution(),check.outcome(),
                check.observedN(),check.expectedN(),
                check.confirmedViolations(),
                check.evidenceOrReason());
        }
        System.out.println(
            "CHECKS=14 PASS=3 DATA_FAIL=5 PARTIAL=2"+
            " INFRA=2 DEPENDENCY=2");
        System.out.println(
            "SOURCE expected=20 canonical=18"+
            " physical=20 verified_retries=2");
        System.out.println("PUBLICATION=HOLD");
        System.out.println(
            "PASS: per-rule state, witnesses, coverage"+
            " and conflict/control-negative oracles");
    }
}
```

### 6.5. Running Java and Reading Expected Output

To execute outside lesson authoring, assemble the **three Java blocks** in sections 6.2–6.4 into one source file without duplicating imports or inserting extra class braces between them:

```text
javac DataVsInfraQualityDemo.java
java DataVsInfraQualityDemo
```

Summary lines **expected from the oracle**, not claimed as compiled/executed during authoring:

```text
CHECKS=14 PASS=3 DATA_FAIL=5 PARTIAL=2 INFRA=2 DEPENDENCY=2
SOURCE expected=20 canonical=18 physical=20 verified_retries=2
PUBLICATION=HOLD
PASS: per-rule state, witnesses, coverage and conflict/control-negative oracles
```

Prior to those lines, the program prints **14 lines ordered by `A`/`B` and `COV,REQ,AMT,UNIQ,REF,FRESH,RECON`**, matching the outcomes in Table 4.5. Fields showing `violations=null` occur only when `REF`/`RECON` stay unassessed—**never** meaning zero violations.

### 6.6. Correctness Analysis of the Model

1. `Manifest` establishes expected IDs **independently** of ingested rows. Absent `B09`/`B10` remain expected and get flagged.
2. `Canonical` rejects conflicting payloads on the same event ID by throwing `EVENT_IDENTITY_OR_VERSION_CONFLICT`; transport retries merge only on byte-equal content.
3. `Facts` retains **verifiable witness event IDs**, not bare counts. `B`/`REQ` sees 0 observed fails yet missing 2 ⇒ `PARTIAL`.
4. `ProbeEvidence` models trustworthy external records. Real implementations read from attempt/audit stores enforcing authentication, run IDs, and snapshot matching.
5. `blocked` enforces `null` violation counts while verifying execution/outcome compatibility.
6. `checked` forbids `PASS` when `violations > 0`; production must additionally forbid `PASS` when sources are incomplete, identities invalid, or rule coverage missing.
7. `goldenOracle` checks **14 tenant/rule states** and witness IDs rather than resting on a single total count.
8. `missingProbeNegativeTest` illustrates that **missing watchdog/control-plane reports** never default to passing.
9. `FRESH` is a **source-level threshold check**; `violations=1` counts threshold breaches, not an order record.
10. The Java demo omits real-service retries, SQL error trapping, and source revisions by design; production adds durable protocols and evidence as covered next.

### 6.7. Catching SQL Exceptions Properly in Real Java Code

In JDBC, log `SQLState`/vendor codes alongside `query_id`, `attempt_id`, and exception chains. The sketch below uses standard JDK APIs and is **not an execution against the golden fixture or a live database**:

```java
import java.sql.SQLException;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

// Pseudocode-style wrapper: connection/SQL and
// recordAttemptDurably(...) are dependencies supplied
// by the production application.
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setQueryTimeout(30);
    try (ResultSet rs = stmt.executeQuery()) {
        if (!rs.next()) {
            throw new IllegalStateException(
                "MISSING_EXPECTED_RESULT_ROW");
        }
        long bad=rs.getLong("violation_count");
        if (rs.wasNull()) {
            throw new IllegalStateException(
                "NULL_VIOLATION_COUNT");
        }
        // Commit result/evidence with a verified input snapshot;
        // zero is allowed only on successful, complete execution.
        recordAttemptDurably("SUCCEEDED",bad,null);
    }
} catch (SQLException e) {
    // SQLSTATE 57014 can mean cancellation; inspect details
    // to distinguish timeout from manual cancel.
    recordAttemptDurably(
        "FAILED",null,"SQLSTATE_"+e.getSQLState());
    throw e; // do not silently emit PASS
}
```

In production, transaction/result writers must commit to an **isolated channel or independent durable transaction**, because statement aborts often poison the enclosing transaction and roll back attempt logs inside it. Audits fail if failure logging lives inside the aborted transaction.

### 6.8. Why Never Catch `Throwable` and Turn It Into `DATA_FAIL`?

`OutOfMemoryError`, thread interruption/cancellation, and socket drops follow completely different recovery paths from data violations. A catch-all returning `qualityStatus=FAIL` falsely blames data and hides platform issues from watchdogs. Instead:

- Preserve execution error types and reasons.
- Propagate cancellation/interruption properly along the lifecycle.
- Persist attempt failures over a sufficiently durable operational path.
- Never emit quality `PASS`/`FAIL` without committed rule evidence.
- Retry selectively based on **error category and idempotency**, never infinitely retrying every exception.

**An exception can justify `HOLD` without proving the data itself is corrupt.** That fail-closed behavior stays fair to both data owners and platform engineers.

## 7. A Reliable Control Plane: Detecting Jobs That Never Started

### 7.1. "No Results" Is Still an Operational Result

If dashboards query only `rule_results`, a rule that never ran **leaves zero rows to signal failure**. Example:

```text
09:59 schedule says run 14 required checks at 10:10.
10:10 scheduler is down.
10:15 SELECT COUNT(*) FROM rule_results WHERE outcome='DATA_FAIL'
       returns 0 rows.
Dashboard incorrectly displays "0 failures / all green".
```

The solution is an **independent expected-invocation registry** maintained by the scheduler/control plane, comparing **expected evaluation IDs** against committed results. That applies the exact same **expected-vs-observed** principle of data completeness directly to the **check system itself**.

### 7.2. Four Tables/Entities to Keep Separate

| Entity | Grain | Role |
| --- | --- | --- |
| `dq_expected_evaluation` | One `run × tenant × rule × source_snapshot` required to run. | Independent expectation, deadline, owner, criticality. |
| `dq_execution_attempt` | One worker execution of a check (`attempt_id`). | Start/finish timestamps, exception, `SQLSTATE`, host, retry, exit code. |
| `dq_rule_result` | One **verified, committed** result for an evaluation version. | Outcome, coverage, violation count if any, evidence. |
| `dq_publication_decision` | One gate decision per data product/snapshot. | `RELEASE`/`HOLD`/quarantine, rule snapshot, approver. |

Never map `attempt.status=FAILED` directly to `rule_result.quality=DATA_FAIL`. `attempt SUCCEEDED` only counts once results pass assertions and commit against the right snapshot. Multiple attempts can serve one expected evaluation, yet **two conflicting current verified outcomes** over identical immutable inputs/rule versions must raise an incident.

### 7.3. Schema-Controlled Illustrative DDL

This PostgreSQL sketch clarifies data contracts and is **not executed during lesson authoring**:

```sql
CREATE TABLE dq_expected_evaluation (
    evaluation_id text PRIMARY KEY,
    run_id text NOT NULL,
    data_product text NOT NULL,
    tenant_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    expected_manifest_ref text NOT NULL,
    due_at timestamptz NOT NULL,
    criticality text NOT NULL,
    owner_team text NOT NULL,
    UNIQUE (
      run_id,tenant_id,rule_id,
      rule_version,source_snapshot_id
    )
);

CREATE TABLE dq_execution_attempt (
    attempt_id text PRIMARY KEY,
    evaluation_id text NOT NULL
      REFERENCES dq_expected_evaluation(evaluation_id),
    started_at timestamptz,
    finished_at timestamptz,
    execution_state text NOT NULL,
    error_class text,
    error_code text,
    retry_ordinal integer NOT NULL,
    worker_instance text,
    query_digest text,
    log_evidence_ref text,
    CHECK (retry_ordinal>=0)
);

CREATE TABLE dq_rule_result (
    evaluation_id text PRIMARY KEY
      REFERENCES dq_expected_evaluation(evaluation_id),
    committed_attempt_id text NOT NULL
      REFERENCES dq_execution_attempt(attempt_id),
    quality_outcome text NOT NULL,
    source_expected_n bigint,
    source_observed_n bigint,
    rule_assessed_n bigint,
    violation_n bigint,
    violation_unit text,
    reason_code text,
    evidence_ref text,
    committed_at timestamptz NOT NULL,
    CHECK (violation_n IS NULL OR violation_n>=0)
);

CREATE TABLE dq_publication_decision (
    publication_id text PRIMARY KEY,
    run_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    decision text NOT NULL,
    decided_at timestamptz NOT NULL,
    rule_evidence_manifest_ref text NOT NULL,
    approved_exception_ref text
);
```

**Simplified DDL caveat:** production adds `CHECK`/enum state transitions, source/tenant partitioning, immutable versioned result histories instead of single current rows, actor permissions, idempotency keys, and transactional audits. Storing failure records inside the **same database instance experiencing an outage** prevents logging failures; write attempt failures via an independent controller/outbox, durable secondary telemetry, or reliable queue and reconcile after DB recovery.

### 7.4. Watchdog SQL: Expected ↔ Committed Anti-Join

```sql
SELECT
    e.evaluation_id,e.run_id,e.tenant_id,e.rule_id,
    e.source_snapshot_id,e.due_at,e.owner_team
FROM dq_expected_evaluation AS e
LEFT JOIN dq_rule_result AS r
  ON r.evaluation_id=e.evaluation_id
WHERE e.run_id=:run_id
  AND e.due_at<=:watchdog_as_of
  AND r.evaluation_id IS NULL
ORDER BY e.due_at,e.tenant_id,e.rule_id;
```

This query catches **overdue checks lacking committed rule results**. Two paths still split afterward:

- **Expected row holds failed/blocked attempts**: classify `NOT_EVALUATED_INFRA`/`DEPENDENCY` and route appropriately.
- **Expected row lacks attempts or stays stuck**: classify `NOT_EVALUATED_JOB_MISSING` / orchestrator incident.

Never instantly blame the data source for missing results: join execution attempts, dependency readiness, and scheduler heartbeats first. And if the database hosting `dq_expected_evaluation` itself goes down, an in-DB watchdog fails alongside it—run **out-of-band** orchestrator heartbeat checks on independent monitoring infrastructure.

### 7.5. Selecting a Successful Attempt With Verified Evidence

An evaluation may retry:

```text
evaluation_id = RUN9/B/RECON/SNAPSHOT1/rule-v1
attempt 1     = QUERY_TIMEOUT (FAILED), no quality result
attempt 2     = SUCCEEDED, committed evidence against SNAPSHOT1
```

Evaluate the quality predicate only after `attempt 2` **commits a full, valid result**. Never splice `assessed_n` from `attempt 1` with `violation_n` from `attempt 2`, and never swap in a newer snapshot under the old evaluation ID.

If `attempt 2` succeeds and catches violations, verdict becomes **`DATA_FAIL`** while `attempt 1` remains an **operational incident/failed attempt** in history. If `attempt 2` passes over full sources, the current outcome becomes `PASS`, while keeping **attempt failure rate** tracked separately so infrastructure SLO degradation stays visible.

### 7.6. Preventing `PASS` Writes When Evidence Is Incomplete

Every result writer should verify:

```text
execution_state == SUCCEEDED?
input snapshot/version matches expected evaluation?
rule scope and grain verified?
expected manifest final or approved exception?
source coverage sufficient for this rule's PASS semantics?
assessed_n is credible and required outcomes committed?
violation_n == 0 with unit and all applicable records assessed?
evidence checksum/sample pointers and commit transaction verified?
```

If any mandatory condition fails, **never** write `quality_outcome=PASS`. Record `PARTIAL_UNPROVEN` or `NOT_EVALUATED_*` with a reason code. Zero-tolerance rules can record **`FAIL`** immediately on verified violations, while still publishing accurate source/evaluation coverage so fake population rates never escape.

### 7.7. Bitemporality and Attempt History

A check failing at `10:10` may be fixed and re-run at `11:00` on a fresh snapshot. Retain:

```text
business/data as_of
source snapshot and reference snapshot IDs
rule version and config hash
executed_at / attempt_started_at / finished_at
result_committed_at
published_at / consumer_acknowledged_at
```

Never overwrite past failure records with newer clean outcomes when audits/compliance need proof of **what data consumers observed at any given time**. Runtime metrics (`duration`/`CPU`/`memory`) also track per attempt; running a check 3 times never equals 3 business data failures.

## 8. Retry and Recovery: Transient Failure vs Deterministic Defect?

### 8.1. Retry Only With Sound Justification and Bounded Budgets

| Failure Type | Safe to Retry? | Prerequisite Before Retrying |
| --- | --- | --- |
| Connection reset / brief DB outage | Yes, **bounded backoff**. | Snapshot pinning, idempotency, connection pool health. |
| HTTP 503 from reference lookup | Usually yes, if service policy permits. | Respect `Retry-After`, circuit breaker, max attempts. |
| SQL statement timeout | Possibly after tuning query/resources or approved budget boost. | Never loop heavy queries endlessly; confirm `SQLSTATE` cause. |
| SQL syntax / schema mismatch | **Never** auto-retry unchanged code endlessly. | Fix rule/config and test; roll back deployment if needed. |
| Permission denied / expired secret | Retry **after** verifying/fixing auth. | Stop spamming `403`/`42501`; follow security incident rules. |
| Source / reference manifest unfinalized | **Scheduled re-evaluation** on readiness. | Wait for valid signal/watermark instead of hot-retrying "infra failure." |
| Verified data violations | **Never** retry hoping defects vanish. | Fix upstream/correction/exception, then rerun on lineage-tracked snapshot. |
| Event identity conflict | **Never** discard conflicting payloads to turn green. | Quarantine, check source authority, run repair workflow. |

**A `DATA_FAIL` check returning `PASS` after rerunning on newer data never proves the first failure was a false alarm.** Those are two distinct evaluations on two distinct source snapshots.

### 8.2. Backoff With Jitter

Example retry policy:

```text
max_attempts = 3
initial_backoff = 2 seconds
max_backoff = 30 seconds
retryable_codes = connection reset, HTTP 503,
                  verified transient statement timeout
non_retryable = syntax error, invalid rule config,
                proven data fail
overall_evaluation_deadline = business-gate deadline
```

Full jitter selects a random delay inside `[0, min(cap, base × 2^attempt)]`, preventing thundering-herd retries across workers. Yet **retry limits** must honor consumer SLAs: if data must finalize within 5 minutes, never allow 5-minute timeouts to retry repeatedly.

### 8.3. Idempotency: One Defect Must Not Multiply Into Fake Findings

Distinguish four keys:

```text
evaluation_id:
  (data_product,tenant,rule_id,rule_version,
   source_snapshot_id,as_of)

attempt_id:
  (evaluation_id,retry_ordinal,worker_attempt_uuid)

data_finding_id:
  (evaluation_id,reason_code,canonical_event_id)

incident_id:
  (root_cause_signature,scope,first_detection_window)
```

Event `B04` (`amount=-5`) stays **one data finding** even if the Java evaluator reruns three times over the exact same snapshot. One reference-service outage can impact many checks/tenants; monitoring may group alerts into **one parent platform incident** while retaining **individual expected evaluation states** for audits.

### 8.4. Circuit Breakers and Bulkheads

If the customer reference service returns sustained HTTP 503:

1. Trip the circuit breaker past the approved failure threshold.
2. Stop hammering lookups; record `NOT_EVALUATED_INFRA_CIRCUIT_OPEN` with attempt/control evidence.
3. Let **reference-independent rules** (`COV`, `REQ`, `AMT`, `UNIQ`, `FRESH`) finish cleanly.
4. Use scheduled half-open probes to confirm service recovery before restoring load.
5. Re-evaluate dependent rules on the **exact pinned snapshot** if still available; if the snapshot changed, mint a fresh evaluation.

**Bulkhead isolation** prevents one dependency outage from taking down the entire DQ fleet. Even so, if `REF` is a required `CRITICAL` rule, publication stays **`HOLD`** until quality evidence commits or an approved scoped risk exception applies.

### 8.5. When Retrying Makes Everything Worse

- Heavy SQL queries timing out under warehouse contention: 100 workers retrying together inflate queues.
- Broker ACK before transactional checkpoint commits: crash loses both the event and expected coverage.
- Runner emits findings, crashes before checkpoint, and duplicates findings on non-idempotent retries.
- Source snapshot shifts during retry, stitching `0 violations` from the newer snapshot onto the old run ID.
- Auth/permission failures looping rapidly generate security alert noise.
- Unfinalized reference snapshots trigger tight retry loops instead of waiting on readiness signals.

Retries are a **recovery mechanism**, not a way to clean corrupt business values or bypass snapshot authority.

### 8.6. DLQ and Terminal Failures Do Not Equal Bad Data

Messages/jobs enter a DLQ for distinct causes:

```text
BAD_DATA: invalid schema/identity in source payload
INFRA: transient DB failure exhausted retry budget
RULE_CONFIG: unknown rule version
DEPENDENCY: required snapshot not final by evaluation deadline
SECURITY: access denied
```

Every DLQ entry needs **failure category, original event/envelope ref, source snapshot, attempt history, reason code, owner, and replay eligibility**. Never quote raw "DLQ count" as defective data records if infrastructure failures sit inside it.

## 9. Scoring Quality Gates When Both Bad Data and Broken Evaluators Occur

### 9.1. Gate Policy Using Multi-State Logic

Safe decision policy for mandatory checks:

```text
verified DATA_FAIL:
  release = HOLD or QUARANTINE according to criticality

no DATA_FAIL, but any PARTIAL_UNPROVEN:
  release = HOLD (unless approved partial-release policy)

any required NOT_EVALUATED_*:
  release = HOLD; open platform/dependency incident

all required PASS or approved NOT_APPLICABLE:
  release = eligible for RELEASE

approved scoped exception:
  release according to documented risk acceptance,
  do not rewrite quality outcome
```

Never write `if (anyFail) return FAIL; else return PASS` if `anyFail` scans only rules that happened to run—that converts **missing rows** into all-green releases.

### 9.2. Combining Defect Categories

| Proven `DATA_FAIL`? | Missing / Unknown Rule Outputs? | Default Gate | Reporting |
| --- | --- | --- | --- |
| No | No, all `PASS` | `RELEASE` eligible | Verified `PASS`. |
| Yes | No | `HOLD` | `DATA_FAIL` plus witness evidence. |
| No | Yes | `HOLD` | `NOT_EVALUATED`/`PARTIAL` plus owners. |
| Yes | Yes | `HOLD` | **Both `DATA_FAIL` and `NOT_EVALUATED`**, omitting neither side. |
| No | Only approved `NOT_APPLICABLE` | `RELEASE` may proceed | Record exemption scope/authority; never call `PASS`. |

The golden fixture sits in **row four**: bad data **and** unfinished checks coexist. A dashboard showing just `"HOLD"` hampers RCA—retain a **categorized reason breakdown**.

### 9.3. Can Gates Block Early on Confirmed `FAIL`?

For zero-tolerance rules, observing `B04 amount=-5` suffices to **conclude `FAIL`** even though `B` lacks `B09`/`B10`. Yet **early `FAIL`** and **full-population evaluation** remain two separate fields:

```text
rule = AMOUNT_POSITIVE
scope = B, expected=10, observed=8
confirmed_violation_ids = [B04]
quality_outcome = DATA_FAIL
coverage_source = 80%
fully_assessed_population = false
publication = HOLD
```

Never publish `1/10 = 10%` as if all 10 were checked. You may state **at least 1 violation out of 10 expected** if manifest and `B04` are verified; actual defects could be `1..3`. Over the observed subset, **`1/8 = 12.5%`** violated `AMT`—an **observed-subset rate**, not a full-population rate.

### 9.4. If Some Checks `PASS`, Can You Publish the Clean Slice?

Where product policy permits **partial releases**:

- Identify the exact affected tenant/partition/rule and downstream consumers.
- Release only scopes with proven **source completeness and rule coverage**.
- Track distinct source snapshots, rule versions, and evidence per published subset.
- Never infer global consistency from local `PASS`es if a required cross-tenant control remains unrun.
- Attach data contract flags and approved exceptions so consumers know it is **partial**.

In the golden run, `A` has 100% source coverage yet `A`/`REQ` and `A`/`UNIQ` are `DATA_FAIL`, `A`/`REF` hit infra failure, and `A`/`RECON` lacks dependency readiness—so **`A` cannot release automatically**. `B` fails even more clearly due to missing IDs and defects.

### 9.5. Data Quality Rollbacks Differ From Pipeline Rollbacks

**Roll back pipeline code** when a new evaluator drops checks, misclassifies outputs, or crashes. **Quarantine data** on confirmed business violations. **Wait on dependencies** when references are unfinalized. A blanket "roll back everything" fixes none of these indiscriminately.

For example:

```text
A/REQ = DATA_FAIL(A03,A08) → producer/data steward fix
A/REF = HTTP 503 → service restore/route recovery
A/RECON = target report not final → data dependency ready
B/RECON = SQL statement timeout → optimize/resource/retry
```

Each track has distinct owners and target SLOs. The quality gate may `HOLD` everything simultaneously while **never mixing root causes**.

## 10. Monitoring Both Data and Checkers: SLIs, SLOs, and Alerts

### 10.1. Two Independent Observability Systems

A `DATA_QUALITY` platform requires:

1. **Data-quality monitoring:** defect ratios, completeness, invalids, duplicates, drift, and freshness per source, tenant, rule version, and snapshot.
2. **Quality-evaluator monitoring:** scheduled runs, worker heartbeats, completion/timeout/cancellation rates, dependency readiness, coverage, resource load, last committed result age, backlogs, and gate latency.

A pipeline can have **100% healthy infra** while drowning in `DATA_FAIL` records—or spotless source data while **0/14 checks complete** because the scheduler crashed. Never collapse both into one green/red indicator.

### 10.2. Layered SLIs

| SLI | Formula / Perspective | Golden Value |
| --- | --- | --- |
| Source presence coverage | Canonical observed / independently expected. | **`18/20 = 90%`**. |
| Expected evaluations | Count from rule registry/schedule, even with zero attempts. | **`14`**. |
| Rule execution completion | `SUCCEEDED` / expected evaluations. | **`10/14 ≈ 71.43%`**. |
| Rule execution failure fraction | `FAILED` infra / expected evaluations. | **`2/14 ≈ 14.29%`**. |
| Dependency-not-ready fraction | `BLOCKED` / expected evaluations. | **`2/14 ≈ 14.29%`**. |
| Proven rule verdict coverage | (`PASS + DATA_FAIL`) / expected evaluations. | **`8/14 ≈ 57.14%`**. |
| Partial/unproven fraction | `PARTIAL_UNPROVEN` / expected evaluations. | **`2/14 ≈ 14.29%`**. |
| Data failed check fraction | `DATA_FAIL` / expected evaluations. | **`5/14 ≈ 35.71%`**. |
| Fully passed check fraction | `PASS` / expected evaluations. | **`3/14 ≈ 21.43%`**. |
| Critical gate completeness | Required rule outputs verified & eligible / required. | **`0` fully releasable scopes**. |

**Never call `5/14` the data record error rate.** It counts **check evaluations** yielding `DATA_FAIL`; since checks span heterogeneous grains, it cannot double as a record-level defect percentage.

### 10.3. Illustrative SLOs and Avoiding Perverse Optimization

An illustrative SLO set:

```text
Evaluation platform availability:
  >=99.9% of expected required evaluations
  commit valid result or explicit terminal blocker
  by evaluation deadline.

Rule execution health:
  >=99% of attempted evaluations finish successfully
  within their per-rule runtime budget.

Source manifest readiness:
  >=99.5% of expected source snapshots final by due time.

Data-quality timeliness:
  required critical gate decision available within
  10 minutes after source cutoff (except approved holds).
```

SLOs **must pin denominators and separate successful checks from explicit blockers**. If platform availability counted `NOT_EVALUATED_INFRA` as "success," the platform could hit `99.9%` without executing a single rule. Track **two distinct SLIs**: **control-plane reporting completeness** and **rule execution success**, ensuring visibility alongside actual check execution.

### 10.4. Required Timestamps

```text
source_event_time
source_snapshot_finalized_at
evaluation_due_at
attempt_started_at
attempt_finished_at
result_committed_at
decision_published_at
consumer_acknowledged_at
as_of / reference_as_of
```

From these compute:

\[
\begin{aligned}
\mathrm{RunLatency}&=\mathrm{finishedAt}-\mathrm{startedAt},\\
\mathrm{ResultLag}&=\mathrm{committedAt}-\mathrm{dueAt},\\
\mathrm{DecisionLag}&=\mathrm{publishedAt}-\mathrm{sourceCutoff},\\
\mathrm{SourceAge}&=\mathrm{asOf}-\max(\mathrm{eventTime}).
\end{aligned}
\]

A fast-running query that starts hours late still breaches consumer SLAs; conversely, delayed upstream sources do not mean evaluator execution broke.

### 10.5. Fault-Domain Alert Routing

| Finding | Primary Recipient | Runbook Focus |
| --- | --- | --- |
| `DATA_FAIL_REQUIRED_CUSTOMER` | Producer / data steward | Fix upstream field, backfill, verify `A03`/`A08`. |
| `DATA_FAIL_SOURCE_INCOMPLETE` | Producer + ingestion owner | Reconcile `B09`/`B10`, offsets, parse logs. |
| `DATA_FAIL_AMOUNT` | Business domain owner | Inspect `B04` transaction and source ledger. |
| `DATA_FAIL_UNIQUE` | Data owner / entity-resolution | Inspect `A06`/`A07` sharing `order_no`. |
| `DATA_FAIL_FRESHNESS` | Source liveness / on-call | Investigate `B` latest event age `40m`. |
| `NOT_EVALUATED_INFRA_HTTP_503` | Reference service / platform | Service health, retries, circuit breaker. |
| `NOT_EVALUATED_INFRA_TIMEOUT` | DQ engine / warehouse | Query plan, resources, locks, runtime budgets. |
| `NOT_EVALUATED_DEPENDENCY` | Reference / target data owner | Snapshot readiness, finality, cutoffs. |
| `NOT_EVALUATED_JOB_MISSING` | Orchestrator / on-call | Scheduler, watchdogs, worker heartbeats. |

An on-call ACK **never** flips a quality failure to `PASS`. Incidents follow their own lifecycle: `OPEN, ACKNOWLEDGED, MITIGATING, RECOVERED, VERIFIED_CLOSED`. Closing demands re-evaluation evidence and consumer impact verification—not just green service uptime lights.

### 10.6. Preventing Alert Storms and Double-Counting

One HTTP 503 reference outage can hit 500 tenant/rule checks simultaneously:

- Retain all **500 expected check states** for audits and exact denominators.
- Group operational alerts by `dependency_service + error_signature + first_seen_window`.
- Throttle paging by severity instead of firing 500 identical pages.
- Link all affected evaluation IDs under **one parent incident**.
- Once the service recovers, re-evaluate each required rule on the proper snapshot rather than mass-passing them.

An invalid `A03` record scanned across three retries on the **exact same immutable snapshot** stays **one data finding** with three execution attempts, never three separate defective events.

### 10.7. Minimal Dashboard Layout

Good dashboards expose at least three **explicit information zones** instead of one synthetic score:

```text
DATA QUALITY
  proven FAIL checks: 5
  source manifest coverage: 18/20
  confirmed bad event IDs: A03,A08,B04
  missing source IDs: B09,B10
  duplicate member IDs: A06,A07
  freshness: A 15m PASS, B 40m FAIL

EVALUATION HEALTH
  expected checks: 14
  completed with evidence: 10
  not evaluated due infra: 2
  not evaluated due dependency: 2
  partial/unproven: 2
  last success & job/watchdog heartbeat

PUBLICATION / INCIDENTS
  decision: HOLD
  critical blockers: data + infra + dependency
  affected source snapshots & consumers
  owner and incident links
```

**Display exact numbers and clear labels**—never show a green `"100% quality"` box while runners are dead. Enforce tenant/source authorization on dashboards so raw witness IDs or incident payloads never leak PII.

### 10.8. Synthetic Canaries and Evaluator Verification

Maintain a dedicated **synthetic canary suite** (free of production PII) covering:

- Missing mandatory field.
- `amount <= 0` record.
- Business-key duplicate pair.
- Clean passing record.
- Manifest-expected ID intentionally withheld.
- Mock dependency returning `503`.
- Reference snapshot marked `NOT_FINAL`.
- Bounded timeout SQL fixture.

Canaries must assert:

```text
DATA_FAIL is detected with exact reason/witness.
PASS requires completed coverage.
INFRA failure never becomes violation_count=0.
DEPENDENCY not ready never becomes data violation.
JOB_NOT_STARTED is caught by independent watchdog.
```

**Optimizing evaluation pipelines without running canary and negative tests risks faster pipelines that silently drop defects.**

### 10.9. Precision vs Intervals on Partial Error Rates

Consider `B`/`AMT`:

```text
observed canonical events  = 8
confirmed invalid amount   = 1
observed-subset fail rate  = 1/8 = 12.5%
expected source events     = 10
unknown unobserved events  = 2
```

If every expected event carries a binary invalid-amount status (and manifest/identities hold), the full-population rate lies in **`[1/10, 3/10] = [10%, 30%]`** until `B09`/`B10` arrive. This is a **deterministic partial-identification bound**, not a 95% statistical CI. Evidence suffices to prove **zero-tolerance `FAIL`** yet leaves exact full defect count unknown.

For `B`/`REQ`, `0` confirmed nulls out of `8` observed yields a full range of **`[0%, 20%]`**—never declare **`0%`** source-wide nulls.

### 10.10. Never Blend Availability and Quality Percentages

Suppose `quality_pass_checks=3` and `execution_success_checks=10`. A chart claiming `"30% quality pass among executed"` (`3/10 = 30%`) blends:

- 5 checks in `DATA_FAIL`.
- 2 checks in `PARTIAL_UNPROVEN`.
- 4 checks that never executed successfully.

Never benchmark `3/10` against another system with a different check mix. Comparisons require normalizing **rule criticality, source scope, expected counts, deadlines, excluded states, and severity weights**, while reporting separate SLIs.

## 11. Incident Runbooks: What Gets Fixed First?

### 11.1. `A`/`REQ`: Check Finished and Found Two `NULL` Records

Evidence:

```text
tenant=A
expected=10,observed=10,assessed=10
rule=CUSTOMER_REQUIRED
execution=SUCCEEDED
quality=DATA_FAIL
violations=[A03,A08]
```

Runbook:

1. Freeze source snapshot/rule version and capture evidence refs for `A03`/`A08`.
2. Confirm `NULL` is genuinely missing upstream rather than a transform bug or consumer column masking.
3. Inspect producer serializer/schema and recent deploys to verify two defective source events.
4. Route the defect to the source data owner rather than blaming warehouse infra—the query succeeded cleanly.
5. Repair via source-authoritative correction/replay rather than patching counts in DQ tables.
6. Re-evaluate on the updated snapshot while keeping the historical failing run and consumer impact trace.

Even after a new snapshot repairs the record, **the older `A`/`REQ` run remains `DATA_FAIL` at its original `as_of`**. Never rewrite past evidence to legitimize an earlier release.

### 11.2. `A`/`REF`: HTTP 503 From Reference Service

Evidence:

```text
source events A 10/10 are visible
rule=CUSTOMER_REFERENCE_EXISTS
lookup service HTTP 503
no trustworthy reference join output committed
```

Runbook:

1. Verify `503` status, request IDs, endpoint/service version, and tenant `A` scope.
2. Inspect dependency health, connection pools, API gateways, rate limits, and recent deploys.
3. Never write `invalid_reference_count=10` just because 10 lookups failed.
4. Record `NOT_EVALUATED_INFRA`, `violation_count = NULL`, and `HOLD` mandatory gate.
5. Retry with bounded backoff/jitter/circuit breaking, keeping source and reference snapshot IDs fixed.
6. Once trustworthy responses return, re-evaluate—**only then** identify any truly invalid customer references.

**HTTP 503 can stem from the reference service, gateway, or resource exhaustion**; gather traces before declaring root cause.

### 11.3. `A`/`RECON`: Unfinalized Target Manifest

This is **not a query timeout**, and you must never default `target_amount=0`.

1. Inspect target product readiness: `manifest_id`, `expected_partitions`, `watermark`, `as_of`.
2. While unfinalized, record `NOT_EVALUATED_DEPENDENCY`, `execution=NOT_STARTED`.
3. Await signed readiness signal or SLA deadline rather than hot-polling.
4. Past SLA deadline, escalate a dependency SLA incident—still never calling it an "amount mismatch."
5. Once target finalizes, reconcile compatible snapshots and control totals.

If source sum is `1550` and target **has published no report**, difference is not `1550`. "Missing target" differs from "valid target totaling `0`."

### 11.4. `B`/`COV`: Manifest Expects 10, Received 8

Evidence:

```text
expected B01..B10 (final manifest)
canonical observed B01..B08
missing B09,B10
presence coverage = 8/10 = 80%
```

Runbook:

1. Verify manifest signer/version, canonical event identity, cutoff, and tenant `B` scope.
2. Check whether the producer generated `B09`/`B10` or whether transport/parsing/quarantine dropped them.
3. Check whether source commits landed past the `as_of` visibility boundary.
4. Record `DATA_FAIL_SOURCE_INCOMPLETE` on presence control when the manifest is authoritative.
5. Concurrently retain `PARTIAL_UNPROVEN` on `B`/`REQ` and `B`/`UNIQ` because 0 errors across 8 cannot prove 10.
6. Backfill/replay with idempotent receipt IDs, then re-evaluate dependent rules on a **new snapshot**.

**Do not** automatically blame the producer: ingestion may have dropped two messages. Either way, **missing consumer arrivals** are proven against the expected manifest.

### 11.5. `B`/`AMT`: Real Defect Even on Incomplete Sources

`B04 amount=-5` is an established witness. Under zero tolerance:

- Quality verdict is **`DATA_FAIL`**, never `NOT_EVALUATED`.
- `observed_n=8`, `expected_n=10`, `confirmed_invalid_n=1`.
- Observed-subset rate = `12.5%`; full-population defect count stays undetermined.
- Never extrapolate the 2 missing events as invalid amounts lacking payloads.
- Fix `B04` via authoritative correction while also recovering missing `B09`/`B10` prior to full-pass.

`DATA_FAIL` **coexists cleanly with partial sources**; never force data validity and source completeness into a single run-level "one reason only" enum.

### 11.6. `B`/`UNIQ`: Zero Observed Duplicates Is Not PASS

Even if `B01..B08` carry distinct `order_no`s, missing `B09`/`B10` might collide with any of them. Hence:

```text
observed duplicate groups=0
eligible observed events=8
expected source IDs=10
full uniqueness state=PARTIAL_UNPROVEN
```

Never replace full-source proof with sketches, samples, or `COUNT(DISTINCT)` over 8 events. Once `B09`/`B10` backfill, regroup all current logical events—yielding either `PASS` or `DATA_FAIL`.

### 11.7. `B`/`FRESH`: Latest Warehouse Event Breaches SLA

The rule inspects the **latest valid visible event timestamp**:

```text
as_of=10:10, latest visible event B08=09:30
age=40 minutes
max allowed age=30 minutes
```

This is a **`DATA_FAIL` of the source liveness/timeliness contract**—without claiming "the producer stopped generating business events." Compare event-time vs ingestion-time, producer heartbeats, watermarks, and missing `B09`/`B10`. Even if the system of record sent newer events that ingestion dropped, **consumer-visible freshness** still fails.

### 11.8. `B`/`RECON`: `SQLSTATE 57014` Timeout

Evidence:

```text
rule=RECONCILE_CONTROL_TOTAL
attempt started; no committed compare result
SQLSTATE=57014, message indicates statement timeout
execution=FAILED
quality=NOT_EVALUATED_INFRA
confirmed_violations=NULL
```

Runbook:

1. Confirm in app/query/warehouse logs that execution truly hit **statement timeout** (`57014` can also indicate client/admin cancellation).
2. Capture `attempt_id`, `query_digest`, execution plan, `source_snapshot`, and resource metrics.
3. Check indexes/partitions, skew, lock contention, concurrency, and memory grants.
4. Never allege a control-total mismatch without a **committed compare result**.
5. Optimize or perform bounded retries per policy across identical source and target snapshots.
6. Past the evaluation deadline, hold the gate and page platform ops; if a subsequent run succeeds on a newer snapshot, log a fresh evaluation.

### 11.9. When the Scheduler Never Launched at All

When zero `dq_execution_attempt` and zero `dq_rule_result` rows exist:

- Independent watchdogs detect `expected_evaluation.due_at <= watchdog_as_of`.
- Inspect scheduler/control-plane heartbeats, leases, backlog queues, and IAM credentials.
- Emit **`NOT_EVALUATED_JOB_MISSING`**, keeping the rule inside denominators.
- `HOLD` required releases and route to the orchestrator owner.
- After recovery, run against the pinned snapshot if retained—never mutating past `as_of` records.

Never rely on "zero exceptions in dashboards" to assume health when **workers never executed**.

### 11.10. When a Subsequent Retry PASSes

Suppose retry `attempt 2` of `B`/`RECON` completes cleanly against **`SYN-SNAPSHOT-20261209-1010`**:

```text
attempt1: FAILED, NOT_EVALUATED_INFRA
attempt2: SUCCEEDED, PASS, same pinned snapshots
evaluation current outcome after verified commit: PASS
historical attempts include one timeout
```

While `B`/`AMT` remains `DATA_FAIL` and `B`/`COV` stays incomplete, **run-level publication remains `HOLD`**. Never celebrate `"pipeline recovered"` and mask real data failures. If recovery ran against a newer snapshot, create/link a **distinct evaluation version** instead of back-patching `PASS` onto the stale run.

### 11.11. Actionable Post-Incident Reviews

RCA reports must answer:

```text
which data product/tenant/window was affected?
which expected checks were missing, blocked, or failed?
which DATA_FAIL witnesses are independently verified?
what was source / reference / rule / attempt snapshot?
when was first detection vs actual incident onset?
which consumer datasets had been published?
was any false PASS issued when runner was down?
was retry idempotent, bounded and using pinned snapshots?
how long was time-to-detect/time-to-recover?
what code/runbook/monitoring change prevents recurrence?
who approved corrective/exception actions?
```

**Never close RCA merely because the final retry turned green.** If defective data shipped downstream, track lineage and complete consumer remediation/reconciliation to restore end-to-end integrity.

## 12. Anti-Patterns That Mislabel Infra Crashes as Data Defects

### 12.1. `catch(Exception) { return 0; }`

```java
// WRONG: query failures get reported as 0 violations.
int countBadRows() {
    try {
        return queryBadRows();
    } catch (Exception e) {
        return 0;
    }
}
```

Result: HTTP 503, timeouts, or broken schemas present the dataset as `"100% clean"`. Properly return `execution_state=FAILED`, `quality_outcome=NOT_EVALUATED_*`, `violation_n=NULL`, log the error code, and keep the gate in `HOLD` per criticality.

### 12.2. `catch(Exception) { return 1; }`

This avoids false greens yet manufactures **false data accusations**. A SQL syntax error proves zero bad records. If the goal is blocking release, **`HOLD` for unassessed check** accomplishes that safely without inventing `violation_count=1`.

### 12.3. Using Quality-Check Process Exit Codes as Data Verdicts

A check command can exit non-zero because:

- Rules completed, found `DATA_FAIL`, and exited intentionally to fail CI.
- The JVM crashed before scanning rows.
- A syntax, permission, or connection error struck.
- The orchestrator killed a timed-out container.

Never classify data defects solely from `exit_code != 0`. Emit **structured rule results and attempt execution evidence**.

### 12.4. Treating `COUNT(*)=0` on Findings Tables as `PASS`

If the DQ job never ran, the findings table stays empty. Reading `COUNT(*)=0` as clean data commits the **absence-of-evidence fallacy**. Always anti-join **expected checks → committed results** against an independent schedule and verify completion.

### 12.5. Overloading One `null` Across All Meanings

`customer_id = NULL` is a **data value failure**. `violation_count = NULL` when unrun is an **unknown count**. `reference_id = NULL` after lookup may be a business mismatch **if reference snapshot verified** or **`NOT_EVALUATED`** if reference failed. Never conflate distinct meanings just because SQL represents all three with `NULL`.

### 12.6. Assuming Every HTTP 404/503 Means "Customer Missing"

`404` may mean absent lookup key (`DATA_FAIL`) or misrouted endpoint/schema (`INFRA`/`CONFIG`) depending on API contract. `503` signals service unavailability, never missing customers. Capture `lookup_request_id`, response semantics, service version, and reference snapshot before classifying.

### 12.7. Treating `SQLSTATE 23505` as Automatic Proof of Business Duplicates

Unique constraint violations arise from:

- Two genuinely distinct source events sharing one key.
- Broker retries hitting non-idempotent writers.
- Misconfigured unique constraint tenant/grain keys.
- Concurrent conflicting writes on the same key.

Inspect exact keys, transactions, source identities, and constraint scopes before tagging `DATA_FAIL_UNIQUENESS`. Even when DBs block duplicate inserts, never drop rejected rows silently.

### 12.8. Consuming Partial Cursors After Timeout

Queries can stream rows before crashing mid-fetch. Reading partial rows and claiming `zero violations` or `source_observed_n` falsifies population coverage. Commit outcomes only after:

```text
query finished without error
all required result rows consumed
snapshot and reference versions verified
coverage/conservation invariants checked
evidence committed atomically/with durable contract
```

### 12.9. Retrying Against a Newer Snapshot Under the Old Evaluation ID

`R1` evaluated at `10:10` sees `B09`/`B10` missing. `R2` evaluated at `11:00` sees backfilled `B09`/`B10`. Overwriting `R1` with `R2`'s `PASS` destroys SLA history and breaks as-of reproducibility. Keep versioned evaluations, pinned snapshot IDs, and linked restatements.

### 12.10. Calling an Unfinalized Dependency a "Data Mismatch"

`A`/`RECON` lacks a target control total. Computing `source_sum - COALESCE(target_sum, 0)` manufactures an artificial discrepancy. Absence of a target snapshot is never target amount `0`—record **`NOT_EVALUATED_DEPENDENCY`**.

### 12.11. Treating `PARTIAL_UNPROVEN` as Conditional `PASS`

`B`/`REQ` sees 0 `NULL`s across 8 observed events while 2 expected IDs never arrived. Never state `"0% customer-null across B"`. You may report **`0/8` observed** alongside the full uncertainty interval while keeping critical gates `HOLD` absent explicit policy exceptions.

### 12.12. Generating Source Manifests From the Observed Table

If `B09`/`B10` drop while the expected list comes from querying observed rows, "coverage" falsely shows `8/8 = 100%`. Expected sources must stay independent and versioned; self-generated manifests mask both source loss and runner crashes.

### 12.13. Counting Physical Retries as Full Source Coverage

20 physical receipts in the fixture happen to **equal** 20 expected IDs numerically, yet `B` still misses 2 canonical events. Comparing raw `COUNT(*)` against expected counts wrongly claims `100%` arrival. Deduplicate verified transport retries and reconcile **identity sets**, not bare row totals.

### 12.14. Dumping All Failures Into One Generic `DATA_BAD` Incident

Golden exhibits `5 DATA_FAIL`, `2 INFRA`, `2 DEPENDENCY`, and `2 PARTIAL`. Filing one catch-all `"data bad"` ticket leaves platform blind to timeouts/503s, stewards blind to `A03`/`A08`, and consumers unsure which partitions stay held. Use a **parent run incident + typed child causes/owners**, deduplicated by root cause.

### 12.15. Assuming Service Recovery Means Checks Passed

Once HTTP 503 clears, `A`/`REF` **still needs to execute lookups** against the finalized reference snapshot. Once `B`/`RECON` reruns, it might uncover a real amount mismatch. Clearing execution blockers enables evaluation—it **never grants `PASS` by itself**.

### 12.16. Ignoring Security When Logging "Data Errors"

Raw values, customer IDs, reference keys, and SQL literals carry sensitive attributes. During infra incidents, never dump raw rows into shared logs. Store **restricted evidence refs, query digests, redacted context, tenant scopes, and access audits**. Note that platform errors themselves can reflect security/access incidents.

### 12.17. Tracking `quality_fail_count` Without Tracking Heartbeats

When workers die silently, `quality_fail_count` stays at `0` simply from lack of output. Monitor `expected_run_count`, `started_count`, `completed_count`, `heartbeat_age`, `missing_result_count`, and `last_committed_at` via an **independent watchdog** outside the monitored pipeline.

### 12.18. Blindly Raising Timeouts to "Hide" Failures

Infinite timeouts prevent queries from returning before publication SLAs. Before bumping `statement_timeout`, profile query plans, skew, locks, I/O, concurrency, and volumes; pair performance tuning with **exact correctness parity on snapshot/cutoff**. "Letting queries run longer" never substitutes for reliable checks.

### 12.19. Divergent Rule Versions Between SQL and Java

If SQL accepts `amount >= 0` while Java demands `amount > 0`, both engines emit conflicting answers with zero infra errors—a **rule semantics/configuration drift**. Pin `rule_version`, `predicate_hash`, `normalization_version`, and `source_snapshot`, guarded by shared golden suites.

### 12.20. Turning Dashboards Green by Auto-Marking Outages `NOT_APPLICABLE`

Auto-marking failed checks `NOT_APPLICABLE` shrinks denominators to `0` and shows `100%` pass. `NOT_APPLICABLE` requires **authoritative business/schedule exemptions**, never fallback on query crashes. When applicability or checks remain uncertain, emit `NOT_EVALUATED`.

## 13. Hands-On Practice

Exercises 1–9 use Section 4's **golden snapshot** unless stating an **independent variant**. Exercise 10 is an architectural design task. Solutions should state **grain, expected/observed/assessed counts, execution state, quality outcome, root-cause category, witness IDs, and publication verdict** without altering golden fixture counts when answering separate variants.

### Exercise 1 — Properly Classify Data Defects vs Check Execution Failures

1. SQL completes over all 10 records and finds `amount=-5`: execution and quality outcome?
2. SQL statement timeout before commit: may it return `DATA_FAIL`?
3. HTTP 503 from customer lookup: does it prove customer ID does not exist?
4. Reference snapshot not final: score `NOT_EVALUATED_INFRA` or `NOT_EVALUATED_DEPENDENCY`?
5. Java evaluator never scheduled by orchestrator: how does the watchdog catch it?
6. Source manifest expects 10, observed 8: what failure is this, and what remains unproven?
7. Source intentionally empty with signed manifest `expected=0`: mark every rule `PASS`?
8. How do `customer_id=NULL` and `violation_count=NULL` differ?
9. Does `SQLSTATE 23505` always prove two business orders are genuine duplicates?
10. Does DQ job exit code `1` suffice to declare bad data?

### Exercise 2 — Golden Fixture, Witness IDs, and Exact States

1. How many expected IDs exist per tenant and overall?
2. Count physical receipts, canonical logical events, and verified retries.
3. List missing source IDs and compute source coverage for `B` and overall.
4. List event IDs with `customer_id=NULL`.
5. Which event fails `amount`, and what is the exact value?
6. Which `order_no` group duplicates, covering which event IDs and how many affected/extra?
7. Latest visible event timestamps for `A` and `B`, plus ages at `10:10`?
8. List all **14 exact rule outcomes** by tenant and rule.
9. Tally `PASS`, `DATA_FAIL`, `PARTIAL`, `INFRA`, and `DEPENDENCY`.
10. What is the golden publication decision, and why?

### Exercise 3 — Computing Metrics Without Shifting Denominators

1. What is the rule execution success fraction?
2. What is the proven verdict fraction (`PASS + DATA_FAIL`)?
3. What is the infrastructure-not-evaluated fraction?
4. What is the dependency-not-ready fraction?
5. What is the fully passed check fraction, and should it be called the global quality score?
6. `B`/`REQ` sees 0 errors across 8 observed; what are the bounds on `NULL`s across 10 expected?
7. `B`/`AMT` sees 1 error across 8 observed; what are the bounds on invalid amounts across 10 expected?
8. Compute `B`/`AMT`'s observed-subset rate and contrast it with full-population rate.
9. Explain why 20 physical receipts **do not** prove 100% source coverage.
10. Can you sum violations from `COV`, `REQ`, `UNIQ`, and `FRESH` as "total bad records"?

### Exercise 4 — PostgreSQL Expected-vs-Observed and Signal Classification

1. Why derive `expected_ids` from `tenant_manifest` instead of `originals`?
2. Which missing IDs in `B` does `LEFT JOIN` catch?
3. Why canonicalize exact retries before computing `observed_n`?
4. If `identity_profile.payload_variants > 1`, may you pick one variant arbitrarily and `PASS`?
5. Why avoid running `COUNT(*) FILTER (WHERE amount<=0)` directly over raw receipts for logical counts?
6. Why can a timed-out SQL query never finish CTE `classified` to log its own failure row?
7. Is `control_evidence` in the SQL real runtime telemetry?
8. Why is `B`/`REQ` `PARTIAL_UNPROVEN` instead of `PASS`?
9. `B`/`AMT` stays `DATA_FAIL` despite missing 2 IDs in `B`—justify via rule semantics.
10. Name two buggy SQL anti-join patterns that hide missing IDs or skew results.

### Exercise 5 — Java Typed Results and Regression Suites

1. Why does `CheckResult` need `execution`, `outcome`, and `confirmedViolations` separately?
2. Why is `confirmedViolations=null` more accurate than `0` for `B`/`RECON`?
3. What responsibility does `canonicalize` carry for same-event retries?
4. Why is `Map<Identity, Event>` in the fixture **not yet** production-complete for CDC revisions?
5. What does `goldenOracle` assert beyond total check count 14?
6. Which class of false green does `missingProbeNegativeTest` block?
7. What defect does `conflictNegativeTest` inject, and why is it not a retry?
8. If a worker catches `SQLException` and returns `0`, which test must fail?
9. If Java marks `B`/`UNIQ` as `PASS`, what condition was omitted?
10. When Java detects true data failures, should it throw an exception that discards witness IDs?

### Exercise 6 — Retries, Timeouts, and Idempotency

1. How should `A`/`REF` HTTP 503 be retried safely?
2. Why should `A`/`RECON` unfinalized target not be hot-retried in a tight loop?
3. `B`/`RECON` hits `SQLSTATE 57014`: what logs confirm statement timeout?
4. Should a confirmed `DATA_FAIL` keep retrying until `PASS`?
5. Can two attempts of the same evaluation across two different snapshots merge metrics?
6. Distinguish `evaluation_id` from `attempt_id`.
7. If `B04` defects replay across three retries on one snapshot, how many business findings exist?
8. What happens if a worker ACKs the broker prior to committing quality results?
9. When the reference circuit breaker trips, which checks can still finish independently?
10. Once a retry after an outage succeeds, may you delete the earlier failed attempt record?

### Exercise 7 — Watchdogs, SLOs, and Incident Ownership

1. Why is an empty findings table insufficient proof of quality `PASS`?
2. Which two stores must join to detect jobs that never launched?
3. Expected evaluation shows `due_at <= watchdog_as_of` with zero attempts/results: classification?
4. If a rule shows a `FAILED` attempt with no committed result, what should triage do?
5. Define two SLIs separating reporting completeness from rule execution health.
6. In the golden fixture, how does source presence coverage differ from rule execution success?
7. When 500 checks hit HTTP 503 simultaneously, how many check states stay stored and how should alerts group?
8. Why does ACKing an incident never turn `DATA_FAIL` into `PASS`?
9. When missing source data makes rules partial, which owners must coordinate?
10. Which timestamps calculate time-to-detect and deadline lag?

### Exercise 8 — Quality Gates and Publication Decisions

1. When all required checks pass and manifests are full, what can the gate recommend?
2. When one required check is `NOT_EVALUATED_INFRA` with zero confirmed `DATA_FAIL`, what is the default verdict?
3. If `DATA_FAIL` coexists with 4 unfinished checks, should unfinished checks be suppressed?
4. `B`/`AMT` returns `DATA_FAIL` over `8/10` observed: do verdict and coverage contradict?
5. `A` has `100%` source coverage—does that suffice to release `A`?
6. Once `A`/`REF` recovers online before running lookups, is its outcome `PASS` yet?
7. How does `NOT_APPLICABLE` differ from `NOT_EVALUATED` regarding approvals?
8. When partial release is allowed, what metadata must persist?
9. May an acknowledged incident edit `DATA_FAIL` to `PASS`?
10. When a new snapshot reruns and passes, how must old failure records be kept?

### Exercise 9 — Anti-Patterns, Security, and Canaries

1. Does `catch(Exception){return 0;}` cause false-positive or false-negative data-failure detection?
2. Does `catch(Exception){return 1;}` fix root classification?
3. Why is `SQLSTATE 42501` an access/config issue rather than a business data error?
4. A reference SQL `JOIN` matches two rows per key and doubles `COUNT(*)`: what must be checked?
5. If a query yields rows then times out mid-stream, may you declare `PASS` from that partial cursor?
6. If SQL substitutes `0` for an unready target amount, what bogus error triggers?
7. Name at least four independent test cases every canary needs.
8. Why enforce masking, restricted evidence refs, and tenant ACLs on logs?
9. If SQL enforces `amount >= 0` while Java enforces `amount > 0`, which layer owns the bug?
10. An optimizer doubles query speed yet skips missing `B09`/`B10`: approve deployment?

### Exercise 10 — Designing End-to-End Operations and Improvement

Suppose a company runs hourly order batches, external customer reference lookups, daily amount reconciliations, and distributed Java validators. Design:

1. State taxonomy cleanly separating proven `DATA_FAIL`, infra, dependency, partial, not-due, and not-applicable.
2. Source/tenant/rule/grain manifests and snapshot cutoff contracts.
3. SQL outline for expected source IDs, canonical observations, and missing-key evidence.
4. Schemas for expected evaluations, attempts, committed results, and publication decisions.
5. Java interfaces/typed results ensuring exceptions never flip to `PASS`.
6. Retry/backoff/circuit-breaker strategy and multi-layer idempotency keys.
7. Release gates covering `CRITICAL`, `WARN`, and scoped partial release exceptions.
8. At least 20 audit fields per DQ evaluation/incident.
9. Canaries, performance/correctness parity benchmarks, rollback criteria, and SLOs.
10. Runbook when missing IDs, customer nulls, HTTP 503, and SQL timeouts strike together—specifying owners, dependencies, evidence, and closure rules.

## 14. Detailed Answers and Explanations

### 14.1. Exercise 1 — Taxonomy

1. Query completes over all 10 records and finds `amount=-5` ⇒ `execution=SUCCEEDED`, `quality=DATA_FAIL`; witness ID/amount and rule version must be stored.
2. Statement timeout before commit ⇒ `execution=FAILED`, `quality=NOT_EVALUATED_INFRA`, `violation_n=NULL`. Neither defect nor `PASS` is proven.
3. HTTP 503 indicates lookup **unavailable/incomplete**, never proving a customer key does not exist. Gather service evidence and route retries/incidents per policy.
4. Unfinalized reference snapshot is **`NOT_EVALUATED_DEPENDENCY`** (upstream readiness), rather than blaming SQL/runtime infrastructure absent failed execution attempts.
5. Independent watchdogs compare **expected evaluations** from schedules/registries against committed attempts/results via anti-join; overdue runs with zero outputs emit `NOT_EVALUATED_JOB_MISSING`.
6. Under an authoritative manifest expecting 10 and observing 8, source presence **`DATA_FAIL`s** for the 2 missing IDs, while checks showing zero defects on the 8 **remain unproven** over the two missing records.
7. Scheduled signed `expected=0` can resolve to `NOT_APPLICABLE_EXPECTED_EMPTY`, while empty-batch source checks evaluate separately. Never invent `"100% PASS"` for zero-denominator predicates.
8. `customer_id=NULL` is a field value on a seen record proving `FAIL_REQUIRED`. `violation_count=NULL` represents **unknown violation count** from an incomplete check—never `COALESCE(..., 0)` to open gates.
9. `SQLSTATE 23505` merely signals a write unique-constraint violation; verify constraint keys, source identity, retries, and concurrent transactions to separate genuine duplicates from idempotency or schema bugs.
10. No. Exit code `1` might represent an intentional CI block on `DATA_FAIL`, a JVM crash, denied permissions, or a timeout. Structured execution/result/evidence metadata is required.

### 14.2. Exercise 2 — Golden Facts and 14 Outcomes

```text
source = SYN_ORDERS
expected IDs: A01..A10 + B01..B10 = 20
observed canonical: A01..A10 + B01..B08 = 18
missing source IDs: B09,B10
physical receipts: 20 = 18 originals + 2 verified retries
retry source IDs: A02,B03
A customer missing: A03,A08
B amount invalid: B04 (-5)
A duplicate business key: AO-006 → A06,A07
duplicate groups=1,affected=2,extra=1 (in tenant A)
latest valid visible event A=09:55,age15m
latest valid visible event B=09:30,age40m
as_of=10:10,threshold30m
```

Source coverage: `A = 10/10 = 100%`, `B = 8/10 = 80%`, total = `18/20 = 90%`.

| Scope | `COV` | `REQ` | `AMT` | `UNIQ` | `REF` | `FRESH` | `RECON` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **A** | `PASS` | **`DATA_FAIL`** | `PASS` | **`DATA_FAIL`** | **`NOT_EVALUATED_INFRA`** | `PASS` | **`NOT_EVALUATED_DEPENDENCY`** |
| **B** | **`DATA_FAIL`** | **`PARTIAL_UNPROVEN`** | **`DATA_FAIL`** | **`PARTIAL_UNPROVEN`** | **`NOT_EVALUATED_DEPENDENCY`** | **`DATA_FAIL`** | **`NOT_EVALUATED_INFRA`** |

Total **`3 PASS + 5 DATA_FAIL + 2 PARTIAL + 2 INFRA + 2 DEPENDENCY = 14`**. Publication is **`HOLD`** due to both proven data violations and unassessed/under-covered mandatory checks.

### 14.3. Exercise 3 — Denominators and Bounds

| Question | Calculation | Exact Answer & Accurate Phrasing |
| --- | --- | --- |
| Execution success | `10/14` | **71.43% of expected rule checks** executed cleanly with evidence. |
| Proven `PASS`/`FAIL` | `8/14` | **57.14%** of checks produced conclusive pass/fail rule verdicts. |
| Infra not evaluated | `2/14` | **14.29%** of expected checks. |
| Dependency blocked | `2/14` | **14.29%** of expected checks. |
| Fully `PASS` | `3/14` | **21.43%** of expected checks; **never** label as a global quality score. |

`B`/`REQ`: `0` confirmed nulls across `8` observed plus `2` missing expected yields full defect count in **`[0, 2]`**, rate **`[0%, 20%]`** of `10` expected under binary outcomes and an accurate manifest.

`B`/`AMT`: `B04` gives `1` confirmed invalid plus `2` missing, bounding full invalid count in **`[1, 3]`**, rate **`[10%, 30%]`**. Over the **observed subset**, rate = `1/8 = 12.5%`—never report `12.5%` as the full-source rate. These bounds are **deterministic partial-identification intervals**, not 95% statistical CIs.

`20` physical receipts contain `2` redeliveries of `A02`/`B03`, leaving only `18` canonical IDs, so source presence stays **`18/20 = 90%`**. Coincidentally matching raw counts never prove completeness.

Never sum raw violation counts across heterogeneous rules into `"bad records"`: `COV` measures **missing IDs**, `REQ` measures row nulls, `UNIQ` measures **key-group extra/affected**, and `FRESH` measures **source-level SLA breaches**. Moreover, one record can fail multiple checks; finding distinct defective IDs requires identity-level joins over per-event findings.

### 14.4. Exercise 4 — PostgreSQL and Evidence

1. `tenant_manifest` establishes expected source IDs **independently**. Building expected from `originals` drops `B09`/`B10` from the grid, masking missing source data.
2. `LEFT JOIN expected_ids → canonical` retains `B09`/`B10` with `c.event_id = NULL`, yielding `missing_n=2` and `missing_event_ids='B09,B10'`.
3. Raw receipts duplicate `A02`/`B03`; without canonicalization, `20` receipts masquerade as `18` distinct events, distorting counts and duplicate groups.
4. `payload_variants > 1` on one event/version indicates an identity integrity conflict; never arbitrarily pick one and `PASS`. Quarantine and reconcile source authority first.
5. Counting raw receipts inflates physical retries. Evaluate `AMT` on canonical logical events at snapshot while tracking retry telemetry separately.
6. Queries aborted mid-flight never finish CTE `classified`; external executors/controllers persist attempt failures over an independent durable channel to yield `NOT_EVALUATED_INFRA`.
7. No. `control_evidence` is a **synthetic test fixture** supplying four external states—not live HTTP/SQL calls.
8. `B`/`REQ` sees `0` nulls across `8` observed while expecting `10`, forcing **`PARTIAL_UNPROVEN`** rather than concluding all events have customers.
9. `B`/`AMT` sees `B04 amount=-5`, enough to prove zero-tolerance `FAIL`. Missing `2` IDs leaves **population total `violation_n` unknown**, without invalidating witness `B04`.
10. Two traps: **(a)** `INNER JOIN expected → observed` erases missing rows; **(b)** `NOT IN` against a subquery containing `NULL` evaluates to `UNKNOWN` under SQL three-valued logic. Use validated keys, `NOT EXISTS`, or `LEFT JOIN` backed by source authority.

### 14.5. Exercise 5 — Java Typed Results

1. `execution` tracks whether the job launched and finished; `outcome` states what the predicate proved (`PASS`/`FAIL`/partial); `confirmedViolations` holds integer counts only after committed execution.
2. `B`/`RECON` timed out without committing a comparison. `null` accurately reflects **unknown**, whereas `0` asserts an unverified claim and risks false greens.
3. `canonicalize` verifies byte-identical payloads for retries, collapses duplicate physical deliveries per ID, counts verified retries, and rejects conflicting payloads.
4. The fixture models one `v1` per event; real systems face CDC revisions, out-of-order arrivals, tombstones, LSN commits, key changes, and durable snapshots where grouping purely by `eventId` falls short.
5. `goldenOracle` checks **all 14 exact tenant/rule outcomes**, execution alignment, source counts `10`/`8`, witness IDs (`A03`/`A08`, `B04`, `B09`/`B10`, `A06`/`A07`), freshness timestamps, and HTTP/SQL reason codes.
6. `missingProbeNegativeTest` enforces that missing external execution reports for `REF`/`RECON` raise **`MISSING_CONTROL_PLANE_EVIDENCE`** rather than defaulting to `PASS`.
7. `conflictNegativeTest` injects a duplicate `A02` event/version carrying a different amount, ensuring `EVENT_IDENTITY_OR_VERSION_CONFLICT` triggers instead of silent retry deduplication.
8. A negative test simulating SQL/DB timeout must assert `execution=FAILED, quality=NOT_EVALUATED_INFRA, violation=null`, and release `HOLD`; returning `0` must fail that test.
9. `B`/`UNIQ` only inspected 8 observed events out of 10 expected. Passing omits **full manifest coverage**—`B09`/`B10` might still duplicate existing order numbers.
10. Real data failures retain `event_id`, `reason_code`, `observed_value_ref`, and `rule_version` inside structured findings, blocking release cleanly without throwing an unstructured exception that drops provenance.

### 14.6. Exercise 6 — Retries, Timeouts, and Idempotency

1. `A`/`REF` HTTP 503: use bounded retries, exponential backoff with jitter, circuit breaking, and `Retry-After`; pin source/reference snapshots, record every attempt ID, and emit zero customer-missing findings until lookups succeed.
2. `A`/`RECON` unfinalized target is a **readiness dependency**, not a transient crash. Await signed manifests, watermarks, or readiness events with SLA deadlines; rapid retrying will not generate the upstream report faster.
3. `SQLSTATE 57014` indicates **query canceled**. Inspect server/driver error messages, configured timeouts, cancellation calls, query IDs, and logs before diagnosing root cause.
4. Confirmed `DATA_FAIL` with witness evidence **never retries blindly** to pass; the producer must issue a source fix/revision, followed by re-evaluation on a new snapshot. Retrying the old snapshot simply confirms the defect again.
5. **No.** Stitching `expected_n`/`assessed_n` from `attempt 1` with `violation_n` from `attempt 2` across different snapshots yields invalid metrics. Mint a new evaluation version with explicit lineage.
6. `evaluation_id` identifies the obligation (`rule × scope × snapshot × as_of × version`); `attempt_id` identifies **one execution try** (multiple attempts can serve one evaluation).
7. `B04` is one verified defective event, yielding **one business data finding** on that immutable snapshot; three retries create three attempt records, never three bad events.
8. Broker ACK before durable result commit followed by a crash drops the rule outcome permanently, risking missing checks or false greens downstream; commit/outbox idempotently before ACK.
9. Tripping `REF`'s circuit breaker lets independent snapshot checks (`COV`, `REQ`, `AMT`, `UNIQ`, `FRESH`) finish cleanly, while required `REF` keeps the release gate in `HOLD`.
10. No. Historical attempt failures remain **operational evidence** feeding reliability SLIs. Successful same-snapshot retries update current evaluation results without erasing prior timeout attempts.

### 14.7. Exercise 7 — Watchdogs, SLOs, and Owners

1. If check runners never start, the findings table stays empty. `COUNT(*)=0` proves only **an empty findings table**, not valid data.
2. Join **expected evaluation registry** against **committed rule results**, inspecting execution attempts and heartbeats to separate never-started, in-flight, timed-out, and blocked states.
3. Past `due_at` with zero attempts/results ⇒ **`NOT_EVALUATED_JOB_MISSING`** or `OVERDUE_UNREPORTED` per watchdog policy, routed to the platform owner while holding required releases.
4. If an attempt shows `FAILED` with no committed result, log structured error categories/reasons rather than defaulting to `PASS`, raising `NOT_EVALUATED_INFRA`/`CONFIG`/`ACCESS` per evidence, with bounded retries/escalation.
5. `control_reporting_coverage = expected checks committing explicit terminal report / expected checks`; `execution_success_rate = clean succeeded attempts or evaluations / attempted or expected checks` per contract, publishing denominators and deadlines.
6. Golden source presence **`18/20 = 90%`** evaluates **source data**, whereas rule execution success **`10/14 ≈ 71.43%`** evaluates **DQ workers/checks**—never equate or multiply them as the same population.
7. Persist all **500 blocked per-rule states** for audits and denominators; aggregate paging alerts by service/error signature linked to affected evaluation IDs.
8. ACK merely confirms human acknowledgment; `DATA_FAIL` persists until upstream data fixes and fresh re-evaluation complete.
9. Missing `B09`/`B10` making `B`/`REQ` and `B`/`UNIQ` partial requires coordination across producer/ingestion owners (source recovery), DQ owner (re-evaluation), and consumer owner (downstream reconciliation).
10. Record `source_cutoff`, `expected_due_at`, `first_detected_at`, `attempt_started_at`, `attempt_finished_at`, `result_committed_at`, `incident_ack_at`, `incident_recovered_at`, and `decision_published_at` to compute detection lag, runtime, deadline lag, and MTTR.

### 14.8. Exercise 8 — Gates and Publication

1. With verified manifests/snapshots and all required rules evaluated `PASS`, the gate may approve **`RELEASE`** subject to consumer contracts, security checks, and sign-offs.
2. A single required `NOT_EVALUATED_INFRA` means missing evidence ⇒ **`HOLD`**, without falsely labeling data invalid.
3. Never hide them: surface **both `5` proven `DATA_FAIL`s and `2` partial + `2` infra + `2` dependency blockers** on the run with owners, reasons, and coverage so parallel remediation proceeds.
4. Zero contradiction. `B04` proves zero-tolerance `DATA_FAIL`, while `B` shows only `80%` source presence, leaving **full-population assessed coverage incomplete**. Verdict and coverage stay independent.
5. No. While `A` hits `10/10` presence, `A`/`REQ` and `A`/`UNIQ` show `DATA_FAIL`, `A`/`REF` crashed on `503`, and `A`/`RECON` lacks dependency readiness.
6. Not yet. Service recovery only enables **running lookups**; outcomes stay `NOT_EVALUATED` until the reference finalizes, queries finish, and results commit.
7. `NOT_APPLICABLE` denotes rules excluded under **authoritative policy** with scoped evidence; `NOT_EVALUATED` denotes mandatory rules lacking trustworthy evidence due to runner/source/dependency failures.
8. Partial releases must record tenant/partition scope, source/reference snapshots, expected/observed/assessed coverage, accepted risks, scoped approval/expiry, rule versions, consumer notifications, and downstream reconciliation plans.
9. No. Acknowledging alerts never alters historical quality outcomes; authoritative correction and re-evaluation are mandatory.
10. Keep `R1` attempts/evidence pinned to the old snapshot, emit `R2` versioned results on the fresh snapshot with linked correction provenance and consumer impact—never overwrite `R1` `DATA_FAIL` with `PASS`.

### 14.9. Exercise 9 — Anti-Patterns and Safety Verification

1. `catch{return 0;}` creates **false `PASS` / false-negative defect detection**, turning execution crashes into zero violations.
2. `catch{return 1;}` blocks release yet creates **false `DATA_FAIL` accusations** blaming source data; use structured `NOT_EVALUATED_INFRA` and gate `HOLD` instead.
3. `SQLSTATE 42501` signals insufficient privilege on queries/operations—an **`ACCESS`/config/security** failure rather than invalid business data. Check roles, grants, and tenant policies.
4. Multi-matching reference joins duplicate rows and inflate `COUNT(*)`; verify reference uniqueness, version/as-of semantics, key cardinality, and join scopes so reference defects never masquerade as source duplicates.
5. No. Partial cursors cannot verify full table scans or clean commits; emit `NOT_EVALUATED_INFRA` for aborted attempts and keep partial counts out of binary verdicts.
6. `COALESCE(target_amount, 0)` against an unready target fabricates a **false reconciliation mismatch** since unknown never equals `0`.
7. Minimal canary coverage: **proven `NULL` field**, **proven invalid amount**, **same business-key duplicate**, **missing expected source ID**, plus HTTP 503/timeout, unfinalized dependencies, and unstarted jobs to verify classification.
8. Source/customer/order IDs, query literals, and runtime logs leak sensitive data; enforce restricted evidence refs, masking, RLS/tenant ACLs, audit trails, and retention bounds.
9. Divergent predicates (`amount >= 0` in SQL vs `amount > 0` in Java) represent **rule/config semantic drift**, demanding versioned predicate parity rather than blaming data or DB infra.
10. **No.** Speedups dropping `B09`/`B10` sacrifice correctness. Block deployment, inspect partition pruning/manifest joins, roll back, and rerun exact per-ID oracle tests before shipping.

### 14.10. Exercise 10 — Reference Production Architecture

**(1) State taxonomy:**

```text
execution:
  NOT_STARTED|RUNNING|SUCCEEDED|FAILED|CANCELLED
quality:
  PASS|DATA_FAIL|PARTIAL_UNPROVEN|
  NOT_EVALUATED|NOT_APPLICABLE
root_cause:
  DATA|SOURCE_INCOMPLETE|INFRA|DEPENDENCY|
  ACCESS|RULE_CONFIG|SCHEDULER|UNKNOWN
publication:
  RELEASE|HOLD|QUARANTINE|APPROVED_EXCEPTION
```

**(2) Population/manifest contract:** record `source_system`, `tenant`, `dataset`, `window`, `as_of`, `grain`, `event_identity_version`, `source_snapshot_id`, `manifest_id`, `expected_event_ids_or_counts`, `source_commit_cutoff`, `reference_snapshot_id`, and `rule_version` from an authoritative upstream source, never derived from observed rows.

**(3) SQL outline:**

```sql
WITH
expected AS (
    SELECT tenant_id,event_id
    FROM authoritative_expected_events
    WHERE manifest_id=:manifest_id
),
canonical AS (
    SELECT tenant_id,event_id,customer_id,amount,order_no
    FROM verified_current_event_snapshot
    WHERE snapshot_id=:source_snapshot_id
),
presence AS (
    SELECT
      e.tenant_id,e.event_id,
      c.event_id AS observed_event_id
    FROM expected AS e
    LEFT JOIN canonical AS c
      ON c.tenant_id=e.tenant_id
     AND c.event_id=e.event_id
)
SELECT tenant_id,event_id
FROM presence
WHERE observed_event_id IS NULL;
```

This **outline references conceptual tables** only; production adds canonical ID verification, source snapshot pinning, rogue-row detection, and rejected-event audits. Downstream rules run on canonical rows without granting full-source `PASS` if presence fails.

**(4) Control-plane schema:** expected evaluation registry with deadlines; attempts tracking `attempt_id` and execution/error evidence; committed rule results tracking outcome, numerators, denominators, reasons, and witnesses; publication tracking decisions and evidence manifests. Watchdogs anti-join expected → committed results alongside attempt/scheduler heartbeats.

**(5) Java interface:** typed `ExecutionResult`/`QualityOutcome`/`Coverage`/`Evidence`, populating integer violation counts strictly on succeeded paths. Catch `SQLException`/HTTP errors into `NOT_EVALUATED_*` and propagate failures rather than returning `0`. Verify immutable snapshot/version alignment prior to commit.

**(6) Retries:** bounded exponential backoff + jitter on transient network/503/verified timeouts, paired with circuit breakers and dependency readiness triggers; disallow unbounded retries on proven defects, syntax errors, or auth denials. Enforce multi-layer idempotency across evaluation, attempt, finding, incident, and outbox, committing before broker ACKs.

**(7) Gate:** `CRITICAL` requires `PASS` (or approved `NOT_APPLICABLE`) with complete evaluation before `RELEASE`, else `HOLD`; proven `DATA_FAIL` holds even on subsets. `WARN` checks follow alert-only policies. Partial releases require signed exceptions scoped by source, tenant, consumer, and expiry.

**(8) Audit fields (20+):**

```text
evaluation_id,run_id,attempt_id,attempt_ordinal
environment,source_system,dataset_id,tenant_id
rule_id,rule_version,rule_predicate_hash
business_window_start,window_end,as_of
source_snapshot_id,source_manifest_ref
expected_event_ids_ref,expected_n,observed_n
canonicalization_version,assessed_n,not_assessed_n
reference_snapshot_id,target_manifest_state
execution_state,quality_outcome,root_cause_category
error_code,SQLSTATE,HTTP_status,worker_instance
query_digest,started_at,finished_at,committed_at
violation_count,violation_unit,witness_event_refs
source_presence_coverage,evaluation_coverage
publication_decision,decision_at,exception_ref
incident_id,owner_team,evidence_ref,replay_run_id
```

**(9) Quality/performance and release:** synthetic canaries spanning data defects, missing sources, runner timeouts, unfinalized dependencies, and missed schedules; SQL ↔ Java parity on per-rule/per-witness oracles; p50/p95 latencies, retry rates, source/evaluator coverages, and query resource budgets. **Rollback/STOP** whenever expected checks vanish, failed executions false-pass, classifications diverge, snapshots mix, tenants leak, or real data failures get filtered out.

**(10) End-to-end runbook:** verify expected manifests/cutoffs, recover `B09`/`B10` with ingestion; repair `A03`/`A08` and `B04` via source authority and deduplicate `A06`/`A07`; restore reference HTTP 503 and await reference/target readiness; tune/fix `SQLSTATE 57014` plans/resources; re-run on pinned or versioned snapshots with lineage; re-verify all required gates and consumers; close incidents strictly after signed reconciliation completes.

## 15. Pre-Publication Verification Checklist for Reliable DATA_QUALITY Outcomes

### 15.1. Business Contracts and Populations

1. **Complete rule identity:** `rule_id`, `version`, `predicate_hash`, `severity`, `owner` remain invariant across attempts.
2. **Exact source and tenant scoping:** never blend `A`/`B` or drop tenant filters in joins.
3. **Clear business grain:** separate logical event/order/partition/window from physical receipts.
4. **Independent expected manifests:** source IDs/counts carry upstream authority, never derived from observed rows.
5. **Fixed source snapshot and cutoff:** raw, expected, and reference datasets obey aligned as-of semantics.
6. **Clean canonicalization:** retries and CDC revisions never inflate defect counts; identity conflicts emit explicit reasons.
7. **Verified reference and target readiness:** unready dependencies never appear as business mismatches.
8. **Attested zero expectations:** separate approved empty windows from missing manifests.
9. **Accurate event timestamps and freshness:** source liveness differs from worker heartbeats; catch future clock skew.
10. **Transparent denominators:** 20 expected, 18 observed, rule-specific assessed counts—never substitute 20 raw receipts for full coverage.

### 15.2. Execution Results, Exceptions, and Quality Verdicts

11. **Distinct execution and quality fields:** `SUCCEEDED + DATA_FAIL` is a normal, valid combination.
12. **Zero violations only after full clean completion:** timeouts never emit `0`.
13. **Explicit partial states:** `B`/`REQ` and `B`/`UNIQ` cannot declare source-wide `PASS` with 2 missing IDs.
14. **Proven `FAIL` survives incomplete sources:** `B04` remains a binding witness.
15. **Never sum mixed grains:** missing IDs, duplicate groups, bad rows, and SLA breaches remain separate units.
16. **Contextualize `SQLSTATE`/HTTP codes:** never guess root cause from one status code.
17. **Enforce snapshot validity:** forbid partial cursors and uncommitted outputs.
18. **Typed config/permission failures:** stop blaming sources or generic "infra" indiscriminately.
19. **Propagate Java exceptions:** forbid broad `catch` blocks returning default `PASS`/`FAIL`.
20. **Negative verification:** test conflicting same-event payloads and missing control-plane reports.

### 15.3. Watchdogs, Attempts, Retries, and Orchestration

21. **Independent expected evaluations:** catch unstarted jobs via watchdogs.
22. **Separate attempt and result ledgers:** one evaluation holds many attempts yet one snapshot-verified outcome.
23. **Owned deadlines and heartbeats:** distinguish missing results, dead workers, and silent producers.
24. **Conditioned retries:** bounded exponential backoff + jitter strictly on transient faults within SLA.
25. **Event-driven dependency waits:** never hot-loop unfinalized targets.
26. **Circuit breakers and bulkheads don't blind independent checks:** `REF` outage spares independent rules.
27. **Multi-layer idempotency:** separate receipt, event, evaluation, attempt, finding, incident, and outbox keys.
28. **Commit before ACK:** prevent dropped rule evidence upon broker/worker crashes.
29. **Pin snapshots across retries:** fresh snapshots mint/link new evaluation versions.
30. **Classify DLQs by fault domain:** never treat DLQ totals as bad-data counts.

### 15.4. Release, Observability, and Post-Deployment Checks

31. **Fail-closed release gates:** required `NOT_EVALUATED`/`PARTIAL` hold releases without forging `DATA_FAIL`.
32. **Gate checks full expected manifests:** never rely solely on `NOT EXISTS(DATA_FAIL)` over results.
33. **Retain witness IDs:** `A03`, `A08`, `B04`, `A06`/`A07`, and missing source IDs `B09`/`B10`.
34. **Infra SLIs/SLOs alongside DQ metrics:** completion, success, timeouts, dependency lags, result age.
35. **Decouple source vs evaluator metrics:** `90%` source presence differs from `71.43%` check completion.
36. **Group alerts without dropping per-check states:** preserve audit visibility during mass outages.
37. **Scoped, expiring exceptions:** approvals never erase historical verdicts.
38. **Parity-verified performance tuning:** SQL and Java keep identical snapshots, witnesses, denominators, and reasons.
39. **Privacy and tenant isolation:** enforce access controls across logs, query digests, evidence refs, and dashboards.
40. **Verified incident closure:** source repair, executor recovery, fresh evaluation, and consumer reconciliation.

### 15.5. JSON Result Contract for an Unexecuted/Failed Check

```json
{
  "evaluation_id": "SYN-RUN-1010-B-RECON-v1",
  "tenant_id": "B",
  "rule_id": "RECON",
  "rule_version": "v1",
  "source_snapshot_id": "SYN-SNAPSHOT-20261209-1010",
  "expected_manifest_id": "SYN-20-EVENTS-FINAL",
  "attempt_id": "SYN-RUN-1010-B-RECON-attempt1",
  "execution_state": "FAILED",
  "quality_outcome": "NOT_EVALUATED_INFRA",
  "root_cause_category": "INFRA",
  "error_code": "SQLSTATE_57014_TIMEOUT",
  "confirmed_violation_count": null,
  "violation_unit": null,
  "source_expected_n": 10,
  "source_observed_canonical_n": 8,
  "rule_assessed_n": 0,
  "rule_evidence_committed": false,
  "publication_decision": "HOLD",
  "next_action": "QUERY_PLAN_AND_RESOURCE_TRIAGE",
  "owner_team": "dq-platform",
  "evidence_ref": "restricted://synthetic/run-1010/B/RECON/attempt1"
}
```

This is **synthetic illustrative JSON**, not a live query artifact or generated file. `rule_assessed_n=0` indicates **zero reconciliation results committed**, rather than claiming the worker scanned `0` rows prior to timing out. `error_code` assumes `"TIMEOUT"` from log inspection; in production, `SQLSTATE 57014` requires error messages and attempt traces to verify exact cause.

### 15.6. JSON Result Contract for an Evidenced Data Defect

```json
{
  "evaluation_id": "SYN-RUN-1010-B-AMT-v1",
  "tenant_id": "B",
  "rule_id": "AMT",
  "rule_version": "v1",
  "source_snapshot_id": "SYN-SNAPSHOT-20261209-1010",
  "expected_manifest_id": "SYN-20-EVENTS-FINAL",
  "execution_state": "SUCCEEDED",
  "quality_outcome": "DATA_FAIL",
  "root_cause_category": "DATA",
  "source_expected_n": 10,
  "source_observed_canonical_n": 8,
  "rule_assessed_n": 8,
  "confirmed_violation_count": 1,
  "violation_unit": "logical_event",
  "confirmed_event_ids": ["B04"],
  "observed_subset_violation_rate": 0.125,
  "full_population_violation_rate": null,
  "source_presence_coverage": 0.8,
  "fully_assessed_expected_population": false,
  "publication_decision": "HOLD",
  "evidence_ref": "restricted://synthetic/run-1010/B/AMT/B04"
}
```

Here **`DATA_FAIL` holds conclusively** because `B04 amount=-5` was verified despite `B` missing two IDs; `full_population_violation_rate=null` blocks guessing the full-source error rate. Both `B`/`RECON` (15.5) and `B`/`AMT` (15.6) hold release—for **completely different reasons** owned by **two separate teams**.

## 16. Summary and Quick-Reference Table

### 16.1. Consolidated Golden Fixture Summary

| Item | Result | Meaning |
| --- | --- | --- |
| Source manifest | **20 expected IDs** | `A01–A10` and `B01–B10`. |
| Physical receipts | **20** | Includes 2 exact transport retries. |
| Canonical logical events | **18** | `A=10` and `B=8`. |
| Missing source IDs | **`B09, B10`** | `B` presence `8/10`, overall `18/20`. |
| `A` customer failures | **`A03, A08`** | Proven `DATA_FAIL` on required customer. |
| `A` duplicate order | **`AO-006[A06,A07]`** | Proven 1 duplicate group, 1 extra. |
| `B` amount failure | **`B04 = -5`** | Proven `DATA_FAIL` despite partial source. |
| `A` latest visible age | **15 minutes** | `FRESH PASS`. |
| `B` latest visible age | **40 minutes** | `FRESHNESS DATA_FAIL` per 30m SLA. |
| `A`/`REF` | **HTTP 503** | Execution failed; no data verdict. |
| `B`/`RECON` | **`SQLSTATE 57014` timeout** | Execution failed; no data verdict. |
| `A`/`RECON` | **Target manifest not final** | Dependency not ready. |
| `B`/`REF` | **Reference snapshot not final** | Dependency not ready. |
| Expected rule checks | **14** | Seven rules per tenant. |
| Successfully executed | **10** | With evidence; includes 2 partial. |
| `PASS` | **3** | `A/COV`, `A/AMT`, `A/FRESH`. |
| `DATA_FAIL` | **5** | `A/REQ`, `A/UNIQ`, `B/COV`, `B/AMT`, `B/FRESH`. |
| `PARTIAL_UNPROVEN` | **2** | `B/REQ`, `B/UNIQ`. |
| `NOT_EVALUATED_INFRA` | **2** | `A/REF`, `B/RECON`. |
| `NOT_EVALUATED_DEPENDENCY` | **2** | `A/RECON`, `B/REF`. |
| Global publication | **`HOLD`** | Both data defects and unverified checks exist. |

**Never mistake this table for live telemetry:** all IDs, sources, timestamps, and failure modes are instructional simulations.

### 16.2. Four Most Frequently Confused States

| Observation | Correct Verdict |
| --- | --- |
| Fully evaluated with verified defect | **`DATA_FAIL`** + witness evidence. |
| Fully evaluated, zero violations, complete manifests | **`PASS`**. |
| Query completes cleanly on subset with zero defects | **`PARTIAL_UNPROVEN`**, never source-wide `PASS`. |
| Worker/query/service fails, no committed result | **`NOT_EVALUATED_INFRA`**, violation count unknown. |
| Reference/target unfinalized | **`NOT_EVALUATED_DEPENDENCY`**, await readiness. |
| Final source manifest shows missing IDs | **`DATA_FAIL_SOURCE_INCOMPLETE`** on presence; dependent checks may stay `PARTIAL`. |

### 16.3. Five End-of-Lesson Self-Check Questions

**Question 1.** SQL times out and Java returns `badRows=0`. May you publish `PASS`?

**Answer:** **No.** `0` is a bogus exception default; record `execution=FAILED, quality=NOT_EVALUATED_INFRA, confirmed_violations=NULL` and `HOLD` release.

**Question 2.** `B`/`AMT` detects `B04 amount=-5` while `B09`/`B10` are missing. May you conclude `DATA_FAIL`?

**Answer:** **Yes.** Under zero tolerance, one verified violation proves `FAIL`. Still, you only know **at least one** defect among 10 expected (`1/8` on observed subset, full-population exact rate unknown).

**Question 3.** `B`/`REQ` scanned 8 events with zero `NULL`s. May you report `PASS`?

**Answer:** **No.** Manifest expects 10 while two IDs never arrived; full-scope status is **`PARTIAL_UNPROVEN`**. "Zero errors in the checked subset" differs from "zero source-wide errors."

**Question 4.** The HTTP 503 service recovers and infra alerts clear. Does `A`/`REF` turn `PASS` automatically?

**Answer:** **No.** Recovery allows lookups to execute; only once reference snapshots finalize, queries finish, and results commit can `PASS` or `DATA_FAIL` be decided.

**Question 5.** You observe 20 physical receipts and the manifest expects 20; is source presence 100%?

**Answer:** **No.** Two physical rows are verified redeliveries (`A02`/`B03`), leaving only 18 canonical logical events while `B09`/`B10` remain absent. True presence coverage is **`18/20 = 90%`**.

### 16.4. Compact Operational Protocol

```text
1. Determine expected evaluation + expected source population.
2. Verify source, tenant, rule version, snapshot and deadline.
3. Check whether job started and completed with committed evidence.
4. Classify infra/config/access/dependency failures separately.
5. Validate canonical input identity and source presence.
6. If a rule has verified violations, report DATA_FAIL with IDs.
7. If no violations but population incomplete, PARTIAL_UNPROVEN.
8. Only if full required evaluation and zero violations, PASS.
9. If any critical required check is FAIL/unknown/partial, HOLD.
10. Alert the right owner, recover/replay idempotently, retain audit.
```

### 16.5. Conclusion

**Distinguishing data errors from check execution infrastructure errors** is a foundational operational discipline in **`DATA_QUALITY`**. SQL and Java catch defects, yet the sharpest query means nothing if the **source snapshot is wrong**, **references are unfinalized**, **schedulers fail to run jobs**, or **exceptions get swallowed into `0`**. Conversely, a platform failure **is never proof** that upstream business records broke rules.

This lesson's fixture spans **20 expected source event IDs**, **18 canonical events**, **20 physical receipts including two retries**, and **14 check outcomes**: **`3 PASS, 5 proven DATA_FAIL, 2 PARTIAL_UNPROVEN, 2 NOT_EVALUATED_INFRA, 2 NOT_EVALUATED_DEPENDENCY`**. From `A03`/`A08`, `A06`/`A07`, `B04`, and `B09`/`B10` to `HTTP 503`/`SQL 57014`, every finding carries its own **semantics, evidence, denominator, and owner**; all combine to hold release under a `CRITICAL` gate while **never collapsing into one undifferentiated bucket**.

**Remember:** **Zero reported errors does not mean defect-free data; a failing checker does not mean bad data.** Separate **execution state**, **quality verdict**, **source/evaluation coverage**, and **publication decision**; enforce **independent manifests and watchdogs**, retain **typed results, witnesses, and attempt logs**, retry cleanly under bounds, and re-evaluate over lineage-tracked snapshots. That simultaneously eliminates **false greens** and **false blame**, strengthening both data quality and trust in the monitoring system itself.
