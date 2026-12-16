# Separating Record-Level Errors from Dataset-Halting Failures

## Learning Objectives

In the **Invalid Data Handling** chapter of the **DATA_QUALITY** module, a pipeline does not necessarily have to halt an entire batch because one row contains the string `"N/A"` for an amount. Yet it must not silently drop invalid rows and declare that the entire dataset meets standards either. Some errors affect **a single record**, some **undermine trust in the entire batch**, and some situations **lack sufficient evidence** and must be held pending rather than judged valid/invalid.

This lesson places error handling within data quality evaluation across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than mere format checking. Learners practice **data profiling, rules/metrics, anomaly detection, error record classification, and pipeline monitoring using SQL/PostgreSQL and Java 17**.

After this lesson, learners can:

1. Distinguish **row-level FAIL**, **quarantine**, **UNKNOWN/PENDING**, **batch-level failure**, and **retryable infrastructure errors**.
2. Determine impact boundaries and conditions for **isolating a single row error** versus **halting a file, partition, batch, or pipeline**.
3. Design policies around **data contracts, severity, error thresholds, reconciliation, atomicity, and consumers**.
4. Build the flow **raw staging → row validation → clean candidates/quarantine → batch gate → publish**.
5. Evaluate a 12-event dataset with **8 PASS, 3 FAIL, 1 UNKNOWN**, where **the batch is blocked from publishing** because it fails thresholds.
6. Use **PostgreSQL** for controlled parsing, retaining raw, recording reason codes, checking manifests, uniqueness, and batch gating.
7. Write **Java 17** to reproduce the same policy, using `BigDecimal` and separating parse errors from reference-source dependency errors.
8. Manage **dead-letter/quarantine, review, retry, idempotent replay, audit, and revisions** during data correction.

> **Principle:** Separating record-level errors reduces blast radius; **only dataset-level gates decide whether data may be published**. Never equate "eight valid rows" with "valid batch".

## 1. Why Can One Error Halt Much or Little Data?

Suppose a batch has 12 order events:

- One row has amount **"N/A"**: if row boundaries and `event_id` remain trustworthy, record **FAIL_AMOUNT_PARSE**, isolate the row, and continue checking other independent rows.
- One row has amount **−10** while the contract permits only non-negative amounts: **FAIL_NEGATIVE_AMOUNT**, quarantine the row, and check business totals.
- One row uses a **`customer_id` pending reconciliation**: cannot yet confirm it is invalid; use **UNKNOWN_CUSTOMER_REFERENCE**.
- The file **is missing the `event_id` column**: no reliable record identity for dedupe/replay; this is a **file/batch-level FATAL_SCHEMA**.
- The manifest declares **12 rows but 11 arrived**: missing source or incomplete load; even if 11 rows match the format, the batch **fails completeness**.
- Policy permits at most **10% held rows**, but 4/12 are held: clean data is staged, **not published**.

**Error scope does not necessarily equal the number of rows appearing in error logs.** One bad row in a financial report that must reconcile against a source total can prevent the entire batch from publishing, because editing or dropping that row alone skews the monetary total.

### 1.1. Four Decision Questions

1. **Is the faulty record cleanly identifiable?** If broken CSV quoting/framing destroys row boundaries, halt the file instead of guessing.
2. **Are other records business-independent?** One telemetry point can be handled individually; a missing ledger entry can break whole-ledger invariants.
3. **Is there enough evidence for right/wrong?** An external reference not yet responding differs from a confirmed nonexistent customer.
4. **Is the remainder eligible for release?** Requires expected denominator, source coverage, held-row rate, business reconciliation, and cutoff.

If an answer is missing at a critical gate, never turn the unknown into PASS or drop it from the denominator.

## 2. Error Taxonomy and Impact Scope

| Error level | Example | Default action | Notes |
|---|---|---|---|
| **Row-format** | Amount string `"N/A"`, unparsable date | Quarantine that row | Must preserve row identity and raw. |
| **Row-domain** | Negative amount, out-of-contract currency | FAIL + reason code | May trigger batch threshold. |
| **Row-UNKNOWN** | Customer registry still PENDING | Pending/review, do not publish row | Do not count as verified defect. |
| **Key/group** | Two rows with same `event_id`, differing payloads | Quarantine group or block batch | Do not arbitrarily pick a winner. |
| **Partition** | Entire day or one source missing | Block partition and related downstream | Requires an expected registry. |
| **Batch/file** | Checksum mismatch, missing header, wrong schema | FATAL_BATCH | Cannot trust received dataset. |
| **Dataset invariant** | Total amount disagrees with ledger | FAIL_RECONCILIATION | Row PASSes are insufficient. |
| **Infrastructure/transient** | Database timeout, reference API down | Bounded retry/backoff | Do not label all rows invalid. |
| **Systemic drift** | 80% of rows fail parsing after deploy | Circuit breaker, rollback | Common cause despite appearing on many rows. |

### 2.1. Deterministic, Transient, and UNKNOWN Are Three Different Explanations

**Deterministic data error**: the same raw and rule version always produce the same FAIL; simple retries will not help without fixing the data. Example: amount `"N/A"`.

**Transient failure**: connection errors, timeouts, or resource exhaustion; data has not been evaluated yet. Needs retries with timeout, exponential backoff, and max attempts; do not classify as corrupt data.

**UNKNOWN_EXTERNAL_REFERENCE**: customer ID unverified because the source is not finalized or access is unavailable. Depending on scope, hold individual rows or halt the batch if the reference service is completely down.

Record at least **`error_class`, `severity`, `scope`, `retryable`, `source`, and `owner`**. A plain `error_message` string is insufficient for audit data.

### 2.2. Fail-Fast, Fail-Soft, Quarantine, and Fail-Closed

| Strategy | Meaning | Example |
|---|---|---|
| **Fail-fast** | Halt immediately when continuing safely is impossible | File record boundaries unidentifiable |
| **Fail-soft** | Continue checking independent rows | Data profiling across 12 rows |
| **Quarantine** | Store invalid raw row with reason; exclude from clean | R009 negative, R010 parse fail |
| **Pending/review** | Hold rows lacking evidence | R012 customer C99 unverified |
| **Fail-closed publish** | Finish evaluating but block data serving | Batch fails threshold or balance |
| **Partial release** | Output subset alongside coverage per approved contract | Telemetry permitting dropped samples |
| **Retry** | Do not conclude invalid; retry after dependency recovers | Database timeout |

**Fail-soft during checking and fail-closed at publication can coexist.** This is the preferred design when full error visibility is needed without leaking incomplete data to consumers.

## 3. Data Contracts Govern Halt Levels and Error Thresholds

### 3.1. There Is No Universal Acceptance Threshold for All Datasets

Some telemetry products can tolerate missing a small fraction of measurements if dashboards publish **actual coverage**. Yet an accounting balance table needing to reconcile down to the smallest currency unit may require **100% completeness** and disallow partial release.

Decisions belong to **consumers, data owners, risk, regulatory requirements**, and business SLAs; never treat 5% or 10% as a universal industry benchmark.

### 3.2. Batch-Level Invariants to Check

1. **Schema/encoding/framing:** required fields, type version, file integrity, checksum/signature per contract.
2. **Manifest completeness:** expected rows/sources/partitions versus received counts, including unparsable rows.
3. **Identity/uniqueness:** no invalid duplicate `event_id`; replays and conflicting updates must be versioned.
4. **Domain/semantics:** new codes must be reviewed; do not silently map to `OTHER` if the contract forbids it.
5. **Business reconciliation:** total amount, transaction count, or debit/credit balance when required.
6. **Error budget:** held FAIL + UNKNOWN stays within threshold, with dedicated rules for critical violations.
7. **Timeliness:** cutoff, watermark, explicit FINAL/PROVISIONAL states.
8. **Audit/reproducibility:** raw snapshot, rule version, batch ID, and metrics must be reproducible.
9. **Atomic publication:** consumers never see a half-batch before quality gates finish.

In particular, a batch with all rows formatted properly yet missing 30% of sources still **FAILs completeness**.

### 3.3. Reference Policy Matrix

| Error | Detection level | Possible impact level | Policy |
|---|---|---|---|
| Optional field wrong type | Row | Row | Quarantine field/row per consumer |
| Negative amount under ≥0 contract | Row | Row or batch | FAIL_ROW; check reconciliation/error budget |
| Customer ref unfinalized | Row | UNKNOWN or batch | Defer/refetch/review |
| Missing `event_id` in schema | File | Batch | FATAL_SCHEMA, do not publish |
| Checksum mismatch | File | Batch | FATAL_INTEGRITY |
| Manifest 12, observed 11 | Batch | Batch | FAIL_MANIFEST_COUNT |
| Duplicate `event_id` conflicting payloads | Key group | Group or batch | Quarantine group, block arbitrary merge |
| Source vs target totals differ | Dataset | Batch | FAIL_RECONCILIATION |
| Batch-wide reference service timeout | Dependency | Batch | UNKNOWN_DEPENDENCY; controlled retry |
| Mass row failures after deploy | Many rows | Pipeline | Halt/circuit breaker, check versions |

## 4. Two-Tier Architecture: Row Validation and Batch Publication Gate

~~~mermaid
flowchart TD
    A["Receive file/event + manifest"] --> B{"Schema and framing reliable?"}
    B -->|No| X["FATAL_BATCH: retain raw, do not publish"]
    B -->|Yes| C["Immutable raw staging"]
    C --> D["Validate individual rows and key groups"]
    D --> E{"PASS / FAIL / UNKNOWN"}
    E -->|PASS| F["Clean candidate staging"]
    E -->|FAIL| G["Quarantine + reason code"]
    E -->|UNKNOWN| H["Pending + retry/review"]
    F --> I["Batch-level gate"]
    G --> I
    H --> I
    I --> J{"Manifest, uniqueness, error budget, reconciliation pass?"}
    J -->|No or unclear| K["HOLD_BATCH: do not publish"]
    J -->|Yes| L["Atomic publish + coverage"]
    K --> M["Correction + idempotent replay + revision"]
    M --> C
~~~

**Raw staging**, **clean candidate**, and **published data** are three distinct states. Eight rows passing in staging must not automatically appear in final reports before the batch gate approves them.

### 4.1. Why Not Parse into Numeric Immediately on File Ingestion?

If a CSV contains `"N/A"` and is `COPY`'d directly into a `NUMERIC` column, the entire statement fails before the system knows exactly which rows did not conform. When source framing is reliable:

1. Load raw into `TEXT` columns along with `source_file`, `batch_id`, and `line_number`.
2. Perform preliminary checks on **schema/required columns/expected count**.
3. Safely parse each row in staging without crashing the entire query on one unparsable value.
4. Keep **verdicts and reason codes** for every row.
5. Build clean candidates from PASS; keep FAIL and UNKNOWN out of published tables.
6. Run the batch gate before updating transactions/published snapshots.

If broken CSV quoting makes line boundaries unreliable, **halt the file**—never assume one physical line equals one record.

### 4.2. Quarantine Is Not Deletion and UNKNOWN Is Not FAIL

Quarantine must store at minimum:

~~~text
batch_id / source_system / file_id / partition
row_number / event_id if present
raw_payload_pointer or access-controlled payload
rule_id / rule_version / evaluated_at
verdict: FAIL or UNKNOWN
reason_codes: set of all significant violations
severity / retryable / owner / next_retry_at
resolution_state / reviewer / evidence
correction_reference / replay_run_id / supersedes
~~~

Requires **retention policy, PII masking/access, backlog alerting, resolution SLA, and audit**. Do not let the dead-letter queue become an indefinite store for secrets/PII.

A `FAIL_AMOUNT_PARSE` row may need a **source fix**, not infinite retries of the identical payload. An `UNKNOWN_REFERENCE` row can wait on the registry, but must have timeouts and escalations; never mark it PASS simply because the wait expired.

## 5. Running Example: 12 Events and Two Verdict Levels

### 5.1. Illustrative Data Contract

Suppose a source delivers batch **B-20261115-A** containing exactly **12 records**, already recorded in raw with reliable record boundaries.

- One **order event** is one row, with a mandatory `event_id` matching `EVT-xxx`; no valid duplicates exist in the sample batch.
- **`raw_amount`** is decimal digits, at most **10 integer digits and 2 fractional digits**; signs are permitted to distinguish negative values.
- Parsed **`amount_usd`** must be ≥ 0 and fit in `NUMERIC(12,2)`.
- Only currency **USD** is accepted; EUR is not auto-converted as there is no exchange-rate contract.
- **`customer_id`** requires verification by an authoritative registry. C01–C07 are `VERIFIED`; C99 is `PENDING`.
- **Raw payloads are immutable**; every result must trace back to the original record and rule version.
- The batch gate requires **all 12 rows**, no duplicate `event_id`, `FINAL` status, and **FAIL + UNKNOWN ≤ 10%**. **10% is only an example policy**, not a universal standard.
- The illustrative data product is an **audited report**: when the gate fails, **do not publish a partial snapshot**.

### 5.2. Raw Dataset

| Row | `event_id` | `customer_id` | `raw_amount` | `currency` | Verdict |
|---:|---|---|---:|---|---|
| 1 | EVT-001 | C01 | "12.50" | USD | PASS |
| 2 | EVT-002 | C02 | "24.00" | USD | PASS |
| 3 | EVT-003 | C03 | "8.75" | USD | PASS |
| 4 | EVT-004 | C01 | "55.10" | USD | PASS |
| 5 | EVT-005 | C04 | "33.00" | USD | PASS |
| 6 | EVT-006 | C05 | "10.00" | USD | PASS |
| 7 | EVT-007 | C06 | "49.99" | USD | PASS |
| 8 | EVT-008 | C07 | "75.00" | USD | PASS |
| **9** | EVT-009 | C02 | **"-10.00"** | USD | **FAIL_NEGATIVE_AMOUNT** |
| **10** | EVT-010 | C03 | **"N/A"** | USD | **FAIL_AMOUNT_PARSE** |
| **11** | EVT-011 | C04 | **"50.00"** | **EUR** | **FAIL_UNSUPPORTED_CURRENCY** |
| **12** | EVT-012 | **C99** | "15.00" | USD | **UNKNOWN_CUSTOMER_REFERENCE** |

C99 is **unverified**, not confirmed by the registry as a nonexistent customer. If the registry finalizes and confirms C99 invalid, policy can replace it with `FAIL_UNKNOWN_CUSTOMER` backed by evidence, rather than guessing while still `PENDING`.

### 5.3. Record-Level Outcomes and Calculations

~~~text
PASS:
    EVT-001 ... EVT-008                   = 8

FAIL:
    EVT-009 negative amount               = 1
    EVT-010 unparsable amount             = 1
    EVT-011 unsupported currency          = 1

UNKNOWN:
    EVT-012 customer reference pending    = 1

Total expected rows = 8 + 3 + 1 = 12
~~~

\[
\text{Strict PASS}=\frac{8}{12}=\mathbf{66.67\%}
\]

\[
\text{Confirmed FAIL}=\frac{3}{12}=\mathbf{25.00\%}
\]

\[
\text{UNKNOWN}=\frac{1}{12}=\mathbf{8.33\%}
\]

\[
\text{Held rate}=\frac{FAIL+UNKNOWN}{D}
=\frac{4}{12}=\mathbf{33.33\%}
\]

If reporting separately over rows with concluded PASS/FAIL, **verified-only PASS = 8/11 ≈ 72.73%**; however, the UNKNOWN row must still appear in coverage and total denominator.

Sum of amounts for the **eight clean candidates**:

\[
12.50+24.00+8.75+55.10+33.00+10.00+49.99+75.00
=\mathbf{268.34\ USD}
\]

The 268.34 USD figure is the sum over the **PASS staging set**, not the trusted revenue total of the whole batch. It must not be used in place of reconciled totals when the batch has not passed its gate.

### 5.4. Batch-Level Verdict

~~~text
Expected rows             = 12
Observed rows             = 12
PASS                      = 8
FAIL                      = 3
UNKNOWN                   = 1
Held rows                 = 4
Held rate                 = 33.33%
Allowed held rate         = 10.00%
Manifest count gate       = PASS
Finalization gate         = PASS
Unique event_id gate      = PASS

Batch verdict             = FAIL_HOLD_THRESHOLD
Publish                   = BLOCKED
Clean candidate rows      = 8 (staging only)
Rows released to consumer = 0
~~~

**This is how two independent decisions are separated:** individual rows can be accurately evaluated and quarantined; the entire batch must still be **blocked from release** because the held rate exceeds policy.

If a consumer only needs a best-effort report for a subset of data, there must be a **separate product contract** defining denominators, coverage, latency, and partial-release rights. Never silently change the meaning of an "audited report" table.

### 5.5. Same Data, Different Batch Failures

**Case A — missing one row per manifest:**

~~~text
Manifest: expected = 12
Actual raw rows = 11

=> FAIL_MANIFEST_COUNT
=> Block publish even though all remaining 11 rows PASS
~~~

**Case B — missing required `event_id` header:**

~~~text
No event identity remains to prevent duplicates/replays.
=> FATAL_SCHEMA
=> Halt file before safe parse; do not synthesize event_id.
~~~

**Case C — batch-wide reference service timeout:**

~~~text
System cannot determine whether any customer_id is valid.
=> UNKNOWN_REFERENCE_DEPENDENCY / RETRY
=> Do not turn every row into FAIL_CUSTOMER.
~~~

**Case D — reconciliation mismatch:**

~~~text
Source ledger requires total amount A.
Sum of verified target set does not equal A.
=> FAIL_RECONCILIATION
=> Block affected financial outputs, despite individual row PASSes.
~~~

These scenarios underscore: **having a set of clean candidates is not enough to declare the whole batch eligible for publication**.

## 6. PostgreSQL Practice: Raw, Audit, Quarantine, and Batch Gate

Examples use **PostgreSQL** with temporary tables/views; production data is untouched. Do not `COPY` into a `NUMERIC` column upfront so a single raw value `"N/A"` does not abort loading before rows can be classified.

### 6.1. Loading Raw Staging Without Losing Evidence

~~~sql
CREATE TEMP TABLE raw_order_batch (
    row_no        integer PRIMARY KEY,
    batch_id      text NOT NULL,
    event_id      text,
    customer_id   text,
    raw_amount    text,
    currency_code text
);

INSERT INTO raw_order_batch
    (row_no, batch_id, event_id, customer_id,
     raw_amount, currency_code)
VALUES
    ( 1, 'B-20261115-A', 'EVT-001', 'C01', '12.50',  'USD'),
    ( 2, 'B-20261115-A', 'EVT-002', 'C02', '24.00',  'USD'),
    ( 3, 'B-20261115-A', 'EVT-003', 'C03', '8.75',   'USD'),
    ( 4, 'B-20261115-A', 'EVT-004', 'C01', '55.10',  'USD'),
    ( 5, 'B-20261115-A', 'EVT-005', 'C04', '33.00',  'USD'),
    ( 6, 'B-20261115-A', 'EVT-006', 'C05', '10.00',  'USD'),
    ( 7, 'B-20261115-A', 'EVT-007', 'C06', '49.99',  'USD'),
    ( 8, 'B-20261115-A', 'EVT-008', 'C07', '75.00',  'USD'),
    ( 9, 'B-20261115-A', 'EVT-009', 'C02', '-10.00', 'USD'),
    (10, 'B-20261115-A', 'EVT-010', 'C03', 'N/A',    'USD'),
    (11, 'B-20261115-A', 'EVT-011', 'C04', '50.00',  'EUR'),
    (12, 'B-20261115-A', 'EVT-012', 'C99', '15.00',  'USD');

CREATE TEMP TABLE batch_manifest (
    batch_id       text PRIMARY KEY,
    expected_rows  integer NOT NULL CHECK (expected_rows >= 0),
    is_final       boolean NOT NULL,
    schema_version text NOT NULL
);

INSERT INTO batch_manifest VALUES
    ('B-20261115-A', 12, true, 'orders-raw-v1');
~~~

In real systems, raw tables also need **`file_id`/`source_system`/`line_number`/`checksum`/`received_at`/`snapshot_id` and access control**. Manifest metadata must come **independently from the source**, never built by running `SELECT count` on the raw table itself and treating it as completeness verification.

### 6.2. Reference Store with Distinct States

~~~sql
CREATE TEMP TABLE customer_reference (
    customer_id text PRIMARY KEY,
    ref_state   text NOT NULL CHECK (
        ref_state IN ('VERIFIED', 'PENDING', 'REJECTED')
    )
);

INSERT INTO customer_reference VALUES
    ('C01', 'VERIFIED'),
    ('C02', 'VERIFIED'),
    ('C03', 'VERIFIED'),
    ('C04', 'VERIFIED'),
    ('C05', 'VERIFIED'),
    ('C06', 'VERIFIED'),
    ('C07', 'VERIFIED'),
    ('C99', 'PENDING');
~~~

A row whose ID is absent from the reference table **must not automatically be treated as FAIL** without proof of a complete registry. This lesson puts C99 explicitly in `PENDING` state to avoid confusing a `NULL` from a `JOIN` with a customer confirmed nonexistent.

### 6.3. Safe Parsing Without Aborting the Entire Query

The amount parse rule allows a plus/minus sign, at most ten integer digits, and at most two fractional digits:

~~~sql
SELECT
    row_no,
    raw_amount,
    CASE
        WHEN btrim(raw_amount) ~
             '^[+-]?[0-9]{1,10}(\.[0-9]{1,2})?$'
        THEN btrim(raw_amount)::numeric(12,2)
        ELSE NULL
    END AS parsed_amount
FROM raw_order_batch
ORDER BY row_no;
~~~

- **"N/A"** fails regex, producing `NULL` instead of a cast exception.
- **"-10.00"** parses to −10.00, then receives **`FAIL_NEGATIVE_AMOUNT`** in the next rule.
- **"50.00" EUR** parses numerically yet violates the **currency contract**; parse success does not equal a valid row.
- `NULL` `raw_amount` also fails the regex; downstream parse rules inspect it without turning it into zero.

The regex limits the integer part to 10 digits so it casts cleanly into `NUMERIC(12,2)` in the example. Real systems must also govern **locales, scientific notation, Unicode digits, grouping separators, precision/scale, overflow, and currency semantics** per contract.

### 6.4. Building an Audit View with Row Verdict and Primary Reason

~~~sql
CREATE TEMP VIEW audited_order_rows AS
WITH parsed AS (
    SELECT
        r.*,
        c.ref_state,
        CASE
            WHEN btrim(r.raw_amount) ~
                 '^[+-]?[0-9]{1,10}(\.[0-9]{1,2})?$'
            THEN btrim(r.raw_amount)::numeric(12,2)
            ELSE NULL
        END AS amount_value
    FROM raw_order_batch AS r
    LEFT JOIN customer_reference AS c
      ON c.customer_id = r.customer_id
),
classified AS (
    SELECT
        *,
        CASE
            WHEN event_id IS NULL
              OR event_id !~ '^EVT-[0-9]{3}$'
                THEN 'FAIL_EVENT_ID'
            WHEN currency_code IS DISTINCT FROM 'USD'
                THEN 'FAIL_UNSUPPORTED_CURRENCY'
            WHEN amount_value IS NULL
                THEN 'FAIL_AMOUNT_PARSE'
            WHEN amount_value < 0
                THEN 'FAIL_NEGATIVE_AMOUNT'
            WHEN ref_state = 'REJECTED'
                THEN 'FAIL_CUSTOMER_REJECTED'
            WHEN ref_state IS DISTINCT FROM 'VERIFIED'
                THEN 'UNKNOWN_CUSTOMER_REFERENCE'
            ELSE 'PASS'
        END AS reason_code
    FROM parsed
)
SELECT
    row_no, batch_id, event_id, customer_id,
    raw_amount, currency_code, amount_value,
    ref_state, reason_code,
    CASE
        WHEN reason_code = 'PASS' THEN 'PASS'
        WHEN left(reason_code, 8) = 'UNKNOWN_' THEN 'UNKNOWN'
        ELSE 'FAIL'
    END AS row_verdict
FROM classified;
~~~

**Rule precedence** in this example: event identity, currency, amount parse, amount domain, then customer reference. It yields a single **primary reason** for hand calculation. **In production, a row can violate multiple rules**; store the full list of reason codes (e.g., array/child table) and define severity and a primary label for aggregation. Never stop auditing at the first error and hide other defects needing fixes.

~~~sql
SELECT
    row_no,
    event_id,
    raw_amount,
    currency_code,
    amount_value,
    ref_state,
    row_verdict,
    reason_code
FROM audited_order_rows
ORDER BY row_no;
~~~

Expected:

~~~text
row 1-8    PASS
row 9      FAIL / FAIL_NEGATIVE_AMOUNT
row 10     FAIL / FAIL_AMOUNT_PARSE
row 11     FAIL / FAIL_UNSUPPORTED_CURRENCY
row 12     UNKNOWN / UNKNOWN_CUSTOMER_REFERENCE
~~~

### 6.5. Error Profile and Row Hold Isolation

~~~sql
SELECT
    reason_code,
    row_verdict,
    count(*) AS row_count
FROM audited_order_rows
GROUP BY reason_code, row_verdict
ORDER BY row_verdict, reason_code;
~~~

Expect **8 PASS**, three FAIL groups of one row each, and one UNKNOWN.

Separate the two outputs **in staging only**:

~~~sql
CREATE TEMP VIEW clean_order_candidates AS
SELECT
    batch_id,
    event_id,
    customer_id,
    amount_value AS amount_usd
FROM audited_order_rows
WHERE row_verdict = 'PASS';

CREATE TEMP VIEW held_order_rows AS
SELECT
    row_no,
    batch_id,
    event_id,
    customer_id,
    raw_amount,
    currency_code,
    row_verdict,
    reason_code
FROM audited_order_rows
WHERE row_verdict IN ('FAIL', 'UNKNOWN');
~~~

Do not automatically insert these views into consumer tables. **Clean candidates** must pass the batch-wide gate; **held rows** require retention/audit and a resolution workflow.

### 6.6. Counting P/F/UNKNOWN and Staging Amount

~~~sql
SELECT
    count(*) AS observed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS passed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS failed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown_rows,
    count(*) FILTER (
        WHERE row_verdict <> 'PASS'
    ) AS held_rows,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict <> 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS held_pct,
    sum(amount_value) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS clean_candidate_amount_usd
FROM audited_order_rows;
~~~

Output:

~~~text
observed_rows             = 12
passed_rows               = 8
failed_rows               = 3
unknown_rows              = 1
held_rows                 = 4
strict_pass_pct           = 66.67
held_pct                  = 33.33
clean_candidate_amount_usd= 268.34
~~~

Audit the invariant **PASS + FAIL + UNKNOWN = raw observed rows**; if the numbers do not match, auditing may be incomplete or a reference JOIN may have multiplied rows.

### 6.7. Checking Duplicate `event_id` Before Publishing

~~~sql
SELECT
    batch_id,
    event_id,
    count(*) AS duplicate_rows
FROM raw_order_batch
GROUP BY batch_id, event_id
HAVING count(*) > 1
ORDER BY batch_id, event_id;
~~~

Expect **0 rows** on the sample dataset. In production, distinguish:
- A replay with **identical payload and version**, which can be deduped per policy;
- Two records with the same `event_id` yet **different amounts/statuses**, requiring source revision or investigation;
- Duplicate rows introduced by a one-to-many JOIN, which can produce a **duplicate dataset** even when staging keys are unique.

Do not use **DISTINCT** to silently drop conflicting records.

### 6.8. Precedence-Ordered Batch Gate

The batch gate reads the **independent manifest**, `FINAL` status, and audit outcomes. To handle multiple batches in the same schema, group by **`batch_id`** before comparing against the manifest.

~~~sql
CREATE TEMP VIEW batch_release_gate AS
WITH audit_counts AS (
    SELECT
        batch_id,
        count(*) AS observed_rows,
        count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) AS passed_rows,
        count(*) FILTER (
            WHERE row_verdict = 'FAIL'
        ) AS failed_rows,
        count(*) FILTER (
            WHERE row_verdict = 'UNKNOWN'
        ) AS unknown_rows
    FROM audited_order_rows
    GROUP BY batch_id
),
duplicate_groups AS (
    SELECT
        batch_id,
        count(*) AS duplicate_key_groups
    FROM (
        SELECT batch_id, event_id
        FROM raw_order_batch
        GROUP BY batch_id, event_id
        HAVING count(*) > 1
    ) AS duplicated
    GROUP BY batch_id
)
SELECT
    m.batch_id,
    m.expected_rows,
    coalesce(a.observed_rows, 0) AS observed_rows,
    coalesce(a.passed_rows, 0) AS passed_rows,
    coalesce(a.failed_rows, 0) AS failed_rows,
    coalesce(a.unknown_rows, 0) AS unknown_rows,
    coalesce(d.duplicate_key_groups, 0)
        AS duplicate_key_groups,
    round(
        100.0 * (
            coalesce(a.failed_rows, 0)
            + coalesce(a.unknown_rows, 0)
        ) / nullif(m.expected_rows, 0), 2
    ) AS held_pct_of_expected,
    CASE
        WHEN coalesce(a.observed_rows, 0) <> m.expected_rows
            THEN 'FAIL_MANIFEST_COUNT'
        WHEN m.is_final IS NOT TRUE
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN coalesce(d.duplicate_key_groups, 0) > 0
            THEN 'FAIL_DUPLICATE_EVENT_ID'
        WHEN m.expected_rows = 0
            THEN 'UNKNOWN_EMPTY_BATCH'
        WHEN (
            coalesce(a.failed_rows, 0)
            + coalesce(a.unknown_rows, 0)
        )::numeric / m.expected_rows > 0.10
            THEN 'FAIL_HOLD_THRESHOLD'
        WHEN coalesce(a.unknown_rows, 0) > 0
            THEN 'UNKNOWN_PENDING_REFERENCE'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM batch_manifest AS m
LEFT JOIN audit_counts AS a
  ON a.batch_id = m.batch_id
LEFT JOIN duplicate_groups AS d
  ON d.batch_id = m.batch_id;
~~~

The **`UNKNOWN_PENDING_REFERENCE`** branch is an additional gate in this example: even if the held rate is below 10%, the batch still **does not auto-publish** while unverified references remain and the contract requires complete identity. A partial-release data product may use a different policy, but it must be approved independently.

~~~sql
SELECT
    batch_id, expected_rows, observed_rows,
    passed_rows, failed_rows, unknown_rows,
    duplicate_key_groups,
    held_pct_of_expected, batch_verdict
FROM batch_release_gate;
~~~

Output:

~~~text
batch_id              B-20261115-A
expected_rows         12
observed_rows         12
passed_rows           8
failed_rows           3
unknown_rows          1
duplicate_key_groups  0
held_pct_of_expected  33.33
batch_verdict         FAIL_HOLD_THRESHOLD
~~~

**Technical gates before SQL runs** must still verify schema, checksum, and framing. A file missing the **`event_id`** column may never enter raw staging with the right schema; do not assume the SQL batch gate covers such file-level failures.

### 6.9. Simulating a Missing Row per Manifest

No need to delete real data to demonstrate:

~~~sql
WITH hypothetical AS (
    SELECT
        12 AS expected_rows,
        11 AS observed_rows,
        11 AS passed_rows
)
SELECT
    *,
    CASE
        WHEN observed_rows <> expected_rows
            THEN 'FAIL_MANIFEST_COUNT'
        ELSE 'CONTINUE_OTHER_GATES'
    END AS verdict
FROM hypothetical;
~~~

Outcome is **`FAIL_MANIFEST_COUNT`** even though all 11 rows may PASS. The denominator must come from the **source-confirmed manifest**, never by setting `expected_rows` equal to `observed_rows`.

## 7. Java 17 Practice: Row Validation First, Batch Gate Second

This program fits in a single Java 17 file to illustrate the policy; no external frameworks are required. It uses **`BigDecimal`** for money and a **controlled regex** before parsing, preventing a `NumberFormatException` from aborting the loop checking independent rows.

**Note:** The code only simulates the **release decision**, without writing real data to consumers. In production, publishing must occur within an appropriate transaction or snapshot/atomic pointer switch mechanism.

### 7.1. Complete Program

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class RecordVsBatchErrorInspector {
    enum Verdict { PASS, FAIL, UNKNOWN }

    enum RefState { VERIFIED, PENDING, REJECTED }

    enum BatchVerdict {
        PASS_RELEASE,
        FAIL_MANIFEST_COUNT,
        UNKNOWN_NOT_FINAL,
        FAIL_DUPLICATE_EVENT_ID,
        UNKNOWN_EMPTY_BATCH,
        FAIL_HOLD_THRESHOLD,
        UNKNOWN_PENDING_REFERENCE
    }

    record Row(
        int rowNo,
        String batchId,
        String eventId,
        String customerId,
        String rawAmount,
        String currency
    ) {}

    record Audit(
        Row raw,
        BigDecimal amountUsd,
        Verdict verdict,
        String reasonCode
    ) {}

    record Manifest(
        String batchId,
        int expectedRows,
        boolean isFinal,
        String schemaVersion
    ) {}

    record Summary(
        int observed,
        int passed,
        int failed,
        int unknown,
        int duplicateGroups,
        BigDecimal cleanCandidateTotalUsd
    ) {
        int held() {
            return failed + unknown;
        }
    }

    private static final Pattern EVENT_PATTERN =
        Pattern.compile("^EVT-[0-9]{3}$");

    // Java literal uses two backslashes so regex matches a literal dot.
    private static final Pattern AMOUNT_PATTERN =
        Pattern.compile(
            "^[+-]?[0-9]{1,10}(\\.[0-9]{1,2})?$"
        );

    // Matches SQL btrim rule: strips only leading/trailing SPACE U+0020.
    static String trimAsciiSpaces(String s) {
        if (s == null) return null;
        int begin = 0;
        int end = s.length();
        while (begin < end && s.charAt(begin) == ' ') {
            begin++;
        }
        while (end > begin && s.charAt(end - 1) == ' ') {
            end--;
        }
        return s.substring(begin, end);
    }

    static Audit fail(Row row, BigDecimal amount, String reason) {
        return new Audit(row, amount, Verdict.FAIL, reason);
    }

    static Audit inspect(
            Row row,
            Map<String, RefState> reference) {

        if (row.eventId() == null
                || !EVENT_PATTERN.matcher(row.eventId()).matches()) {
            return fail(row, null, "FAIL_EVENT_ID");
        }

        if (!"USD".equals(row.currency())) {
            return fail(row, null, "FAIL_UNSUPPORTED_CURRENCY");
        }

        String amountText = trimAsciiSpaces(row.rawAmount());
        if (amountText == null
                || !AMOUNT_PATTERN.matcher(amountText).matches()) {
            return fail(row, null, "FAIL_AMOUNT_PARSE");
        }

        // Regex bounds digits and scale; BigDecimal avoids binary
        // floating-point errors when computing monetary values.
        BigDecimal amount = new BigDecimal(amountText);
        if (amount.signum() < 0) {
            return fail(row, amount, "FAIL_NEGATIVE_AMOUNT");
        }

        RefState customerState = row.customerId() == null
            ? null : reference.get(row.customerId());
        if (customerState == RefState.REJECTED) {
            return fail(row, amount, "FAIL_CUSTOMER_REJECTED");
        }
        if (customerState != RefState.VERIFIED) {
            return new Audit(
                row, amount, Verdict.UNKNOWN,
                "UNKNOWN_CUSTOMER_REFERENCE"
            );
        }

        return new Audit(row, amount, Verdict.PASS, "PASS");
    }

    static int countDuplicateEventGroups(List<Row> rows) {
        Map<String, Integer> counts = new HashMap<>();
        for (Row row : rows) {
            // In real systems: (batchId,eventId) is the key and
            // payload-identical replays must be separated from
            // conflicting payloads or different versions.
            String key = row.batchId() + "|" + row.eventId();
            counts.merge(key, 1, Integer::sum);
        }
        int duplicateGroups = 0;
        for (int count : counts.values()) {
            if (count > 1) duplicateGroups++;
        }
        return duplicateGroups;
    }

    static Summary summarize(
            List<Audit> audits, int duplicateGroups) {
        int passed = 0, failed = 0, unknown = 0;
        BigDecimal total = BigDecimal.ZERO;

        for (Audit audit : audits) {
            switch (audit.verdict()) {
                case PASS -> {
                    passed++;
                    total = total.add(audit.amountUsd());
                }
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
            }
        }

        return new Summary(
            audits.size(), passed, failed, unknown,
            duplicateGroups, total
        );
    }

    static BatchVerdict decideBatch(
            Manifest manifest, Summary summary) {
        // Manifest is independent of raw rows. Do not derive expectedRows
        // from observed to self-certify completeness.
        if (summary.observed() != manifest.expectedRows()) {
            return BatchVerdict.FAIL_MANIFEST_COUNT;
        }

        if (!manifest.isFinal()) {
            return BatchVerdict.UNKNOWN_NOT_FINAL;
        }

        if (summary.duplicateGroups() > 0) {
            return BatchVerdict.FAIL_DUPLICATE_EVENT_ID;
        }

        if (manifest.expectedRows() == 0) {
            return BatchVerdict.UNKNOWN_EMPTY_BATCH;
        }

        // HELD / EXPECTED > 10% is equivalent to
        // HELD * 10 > EXPECTED, avoiding rounding errors.
        if ((long) summary.held() * 10L
                > manifest.expectedRows()) {
            return BatchVerdict.FAIL_HOLD_THRESHOLD;
        }

        if (summary.unknown() > 0) {
            return BatchVerdict.UNKNOWN_PENDING_REFERENCE;
        }

        return BatchVerdict.PASS_RELEASE;
    }

    static String percent(int numerator, int denominator) {
        if (denominator == 0) return "N/A";
        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2, RoundingMode.HALF_UP)
            .toPlainString() + "%";
    }

    static List<Row> sample(String batch) {
        return List.of(
            new Row( 1, batch, "EVT-001", "C01", "12.50", "USD"),
            new Row( 2, batch, "EVT-002", "C02", "24.00", "USD"),
            new Row( 3, batch, "EVT-003", "C03", "8.75",  "USD"),
            new Row( 4, batch, "EVT-004", "C01", "55.10", "USD"),
            new Row( 5, batch, "EVT-005", "C04", "33.00", "USD"),
            new Row( 6, batch, "EVT-006", "C05", "10.00", "USD"),
            new Row( 7, batch, "EVT-007", "C06", "49.99", "USD"),
            new Row( 8, batch, "EVT-008", "C07", "75.00", "USD"),
            new Row( 9, batch, "EVT-009", "C02", "-10.00","USD"),
            new Row(10, batch, "EVT-010", "C03", "N/A",   "USD"),
            new Row(11, batch, "EVT-011", "C04", "50.00", "EUR"),
            new Row(12, batch, "EVT-012", "C99", "15.00", "USD")
        );
    }

    public static void main(String[] args) {
        String batchId = "B-20261115-A";
        Manifest manifest =
            new Manifest(batchId, 12, true, "orders-raw-v1");

        Map<String, RefState> reference = Map.of(
            "C01", RefState.VERIFIED,
            "C02", RefState.VERIFIED,
            "C03", RefState.VERIFIED,
            "C04", RefState.VERIFIED,
            "C05", RefState.VERIFIED,
            "C06", RefState.VERIFIED,
            "C07", RefState.VERIFIED,
            "C99", RefState.PENDING
        );

        List<Row> raw = sample(batchId);
        List<Audit> auditResults = new ArrayList<>();
        for (Row row : raw) {
            Audit audit = inspect(row, reference);
            auditResults.add(audit);
            System.out.printf(
                "%d %s %s %s%n",
                row.rowNo(),
                row.eventId(),
                audit.verdict(),
                audit.reasonCode()
            );
        }

        Summary summary = summarize(
            auditResults, countDuplicateEventGroups(raw));
        BatchVerdict batchVerdict = decideBatch(manifest, summary);

        if (summary.observed() != 12
                || summary.passed() != 8
                || summary.failed() != 3
                || summary.unknown() != 1
                || summary.held() != 4
                || summary.duplicateGroups() != 0
                || summary.cleanCandidateTotalUsd().compareTo(
                    new BigDecimal("268.34")) != 0
                || batchVerdict !=
                    BatchVerdict.FAIL_HOLD_THRESHOLD) {
            throw new AssertionError("Wrong expected counts/verdict");
        }

        // Verify independent batch-level error separation.
        Manifest missingRowManifest =
            new Manifest(batchId, 13, true, "orders-raw-v1");
        if (decideBatch(missingRowManifest, summary)
                != BatchVerdict.FAIL_MANIFEST_COUNT) {
            throw new AssertionError("Manifest gate broken");
        }

        // Keep eight PASSes in clean candidates but do not write
        // to published table when the batch fails the gate.
        System.out.println("P/F/UNKNOWN="
            + summary.passed() + "/"
            + summary.failed() + "/"
            + summary.unknown());

        System.out.println("Strict PASS="
            + percent(summary.passed(), manifest.expectedRows()));
        System.out.println("Held="
            + percent(summary.held(), manifest.expectedRows()));
        System.out.println("Candidate sum USD="
            + summary.cleanCandidateTotalUsd().toPlainString());

        System.out.println("Batch verdict=" + batchVerdict);
        System.out.println(
            batchVerdict == BatchVerdict.PASS_RELEASE
                ? "PUBLISH_ALLOWED_BY_DEMO_GATE"
                : "PUBLISH_BLOCKED"
        );
    }
}
~~~

### 7.2. Expected Output

~~~text
1 EVT-001 PASS PASS
2 EVT-002 PASS PASS
3 EVT-003 PASS PASS
4 EVT-004 PASS PASS
5 EVT-005 PASS PASS
6 EVT-006 PASS PASS
7 EVT-007 PASS PASS
8 EVT-008 PASS PASS
9 EVT-009 FAIL FAIL_NEGATIVE_AMOUNT
10 EVT-010 FAIL FAIL_AMOUNT_PARSE
11 EVT-011 FAIL FAIL_UNSUPPORTED_CURRENCY
12 EVT-012 UNKNOWN UNKNOWN_CUSTOMER_REFERENCE

P/F/UNKNOWN=8/3/1
Strict PASS=66.67%
Held=33.33%
Candidate sum USD=268.34
Batch verdict=FAIL_HOLD_THRESHOLD
PUBLISH_BLOCKED
~~~

### 7.3. Why Not Catch Every Exception and Skip the Row?

If a program uses a block like:

~~~java
try {
    processOneRow(row);
} catch (Exception e) {
    // Swallow all errors and skip to the next row.
}
~~~

then **programming bugs, broken connections, OOM, wrong schema contracts, or permission errors** can all be masked as "invalid row". That is not safe error isolation.

Instead:

- Validation returns **typed outcomes** PASS/FAIL/UNKNOWN and a reason code.
- Parsing routines are designed **not to throw** on normal malformed inputs.
- Infrastructure errors are caught at **dependency boundaries**, classified as RETRYABLE/UNKNOWN, and bounded by retry limits.
- Unknown/unsafe errors must **fail-closed**, log/alert, and withhold publication.
- The batch gate runs **after** collecting all verdicts, yet still before publication side effects.

### 7.4. Important Limitations of the Java Example

- **Java `BigDecimal`** and SQL `NUMERIC` are used for currency. Do not calculate money with `double`.
- The example regex uses a dot and ASCII digits, and does not accept locale-formatted numbers like `"1.200,50"`. If real sources use locales, a versioned data contract/parser is required.
- Java **`trimAsciiSpaces`** matches SQL **`btrim`** within this lesson's scope. Do not let Java strip Unicode whitespace while SQL trims only ASCII if both results must agree.
- For huge numbers matching the pattern yet exceeding `NUMERIC(12,2)` range, SQL could fail; the regex limits **ten integer digits and two fractional digits** to avoid overflow in the example. Production still needs data-type boundary and all-path testing.
- **`UNKNOWN_REFERENCE`** is returned when the customer registry returns PENDING or lacks evidence; code never assumes the data is wrong.
- **`Map.copyOf`/records** or collections in the example are runtime structures, not replacements for an immutable raw store and system audit log.
- The Java gate does not yet execute **schema parsing, checksums, source-total reconciliation, or SLAs**; these are separate layers required in production.
- The **10% held policy** is implemented via integer multiplication to avoid rounding artifacts; if a product has thresholds by severity/category, rule configuration must be versioned.
- The program only prints **`PUBLISH_BLOCKED`** and has neither permissions nor code to run real transactions. In deployment, decisions must apply inside an idempotency-keyed transaction/snapshot switch.
- Both SQL and Java should share **conformance fixtures** covering valid, negative, parse-fail, unsupported-currency, pending-customer, duplicate-key, and missing-manifest cases.

## 8. Operational Workflow: Mass Errors vs. Isolated Errors

### 8.1. Recommended Control Sequence

~~~text
GATE 0 — ENVELOPE:
  Schema, encoding, framing, checksum, source contract.
  FATAL => halt file before making row decisions.

GATE 1 — POPULATION:
  Manifest, expected partitions, and source coverage.
  Missing => FAIL/UNKNOWN_BATCH, do not declare complete.

GATE 2 — ROW VALIDATION:
  Parse/domain/reference. Record P/F/UNKNOWN for every row.
  PASS to clean candidates, FAIL/UNKNOWN to held.

GATE 3 — KEY/GROUP:
  Event identity, duplicate conflicts, referential links.
  May hold entire key group or entire batch.

GATE 4 — BATCH QUALITY:
  Error budget, business reconciliation, FINAL/cutoff.
  Fail => keep clean candidates, DO NOT publish.

GATE 5 — PUBLICATION:
  Only when mandatory gates PASS, commit atomically.
~~~

This is a **decision order**, not a requirement to run independent profiling steps sequentially. Statistics and validation can run in parallel, but **nothing can commit before the batch gate confirms**.

### 8.2. Why Can Many Row FAILs Escalate to a System Incident?

Row-level errors escalate into a **pipeline-level incident** when:

- The rate of the same reason code spikes abruptly after a deploy.
- The source introduces an unapproved new schema/version.
- An entire critical partition is rejected even though the overall batch rate is small.
- A critical reference table becomes unavailable, turning every row UNKNOWN.
- Data has business atomicity, such as a balanced accounting table.
- A batch has too many held rows, blowing the error budget.

For instance, 50,000 rows all failing currency because an exporter changed `USD` to `US_DOLLAR` should not create 50,000 separate tickets. Group them into a **parser/contract drift incident**, block the affected scope, and fix the source by version.

### 8.3. Retryability Does Not Equal Severity

| Reason | Retry with old raw? | Owner | Action |
|---|---|---|---|
| FAIL_AMOUNT_PARSE | Usually no | Source owner | Provide correction |
| FAIL_NEGATIVE_AMOUNT | No if rule unchanged | Business owner | Check separate refund/credit flow |
| FAIL_UNSUPPORTED_CURRENCY | No while USD contract active | Data contract owner | Verify unit and rule |
| UNKNOWN_CUSTOMER_REFERENCE | Conditionally | Identity/reference owner | Wait for verification, bounded retry |
| FAIL_MANIFEST_COUNT | Yes once full source loaded | Ingestion owner | Re-request file/partition |
| FATAL_SCHEMA | No with same broken schema | Upstream exporter | Resubmit adhering to contract |
| UNKNOWN_REFERENCE_DEPENDENCY | Yes | Platform owner | Backoff, circuit breaker |
| FAIL_RECONCILIATION | After evidenced correction | Finance/data owner | Reconcile ledger |

Retries must have a **deadline, `attempt_count`, dedup key, and escalation**; never run an always-failing event infinitely.

## 9. Quarantine, Dead-Letter, and Recovery

### 9.1. Lifecycle of Held Records

~~~text
NEW
  -> TRIAGED
  -> WAITING_SOURCE / WAITING_REFERENCE
  -> CORRECTED
  -> REVALIDATED
  -> VERIFIED
  -> CLOSED

Special terminal states:
  EXEMPTION_APPROVED (with scope/time limit)
  PERMANENT_REJECT (per retention/audit policy)
~~~

A dead-letter queue must not be a place to "ignore forever". It needs **raw pointer, reason codes, owner, SLA, retry state, incident ID, access permissions, and retention**. Order and customer data must be protected; do not dump full sensitive payloads into alert logs.

### 9.2. Fixing Data Without Breaking Lineage

1. **Verify source:** never use medians or nearest values to guess monetary amounts.
2. **Create correction version:** preserve original raw, correction, and evidence.
3. **Revalidate:** using the same versioned rule set or a newly approved version.
4. **Check group/batch:** uniqueness, manifest count, customer reference, business totals.
5. **Re-evaluate gate:** rows may PASS while the batch remains held for another failure.
6. **Publish revision:** only after satisfying the gate; record new run and `supersedes` link.
7. **Notify consumers:** if prior output was already used for decisions.

For example, EVT-011 EUR **must not be auto-converted to 50 USD**. If conversion is needed, determine the source amount, exchange rate timestamp, precision, approving authority, and update the data contract.

### 9.3. Replay and End-to-End Uniqueness

A job can parse a row idempotently yet **not be replay-safe** if retrying inserts a new row each time. Needed:

- Define idempotency keys by **`source_system + batch_id + event_id`**, with revision policies.
- Business-appropriate unique constraints and upsert/transaction semantics.
- Keep versions and checksums to distinguish identical retries from source corrections.
- Separate **retry validation** from **retry side effects/publishing**.
- Use atomic transactions or atomic snapshot switches so consumers never observe partial outputs.
- Check duplicates in both staging and published tables.

Exactly-once inside one function does not guarantee exactly-once across the whole queue → DB → consumer chain.

### 9.4. When Is Partial Release Allowed?

Only when **the data product contract allows it** and consumers understand what is missing. Publish **`PARTIAL/PROVISIONAL`**, expected/accepted/held/unknown counts, missing sources/partitions, correction SLA, and revision. Never present a partial total as a balanced financial statement.

In the sample dataset, the data product requires an audited report, so **no partial release** is allowed. The eight clean candidates stay in staging and cannot be presented as a complete release.

## 10. Metric Definitions and Monitoring

### 10.1. Independent Metrics

| Metric | Numerator / denominator | Meaning |
|---|---|---|
| **ROW_STRICT_PASS_RATE** | PASS / raw rows in scope | Row-level quality |
| **CONFIRMED_ROW_FAIL_RATE** | FAIL / raw rows | Verified defects |
| **UNKNOWN_ROW_RATE** | UNKNOWN / raw rows | Insufficient evidence |
| **HELD_ROW_RATE** | (FAIL+UNKNOWN) / raw rows | Portion withheld from release |
| **MANIFEST_COVERAGE** | Observed / expected raw rows | Input completeness |
| **BATCH_RELEASE_RATE** | PASS_RELEASE batches / eligible batches | Batch-level result |
| **BATCH_BLOCK_RATE** | BLOCKED batches / expected batches | Broad impact |
| **QUARANTINE_BACKLOG** | Unresolved held rows | Handling workload |
| **QUARANTINE_AGE_P95** | P95 age of held rows | Resolution SLA |
| **RECONCILIATION_DIFF** | Source vs target total difference | Accuracy |
| **RETRY_SUCCESS_RATE** | Successful retries / finished retries | Recovery effectiveness |
| **REPLAY_DUPLICATE_COUNT** | Duplicate events at target | Uniqueness |

If the denominator is 0, return **N/A** and check whether it is a valid empty batch or a missing source; do not default to 100%.

### 10.2. Reporting Denominators Without Misleading

~~~text
Expected/observed = 12/12
PASS/FAIL/UNKNOWN = 8/3/1
Held              = 4/12 = 33.33%
Verified-only PASS = 8/11 ≈ 72.73%
Published batches  = 0/1
Published rows     = 0
Candidate amount   = 268.34 USD (not published)
~~~

If the manifest declares 12 but 11 arrive, report **11/12 completeness** even if all 11 arriving rows are properly formatted. Never change the expected denominator to 11.

### 10.3. Storing Run History

~~~text
evaluation_run_id
source_batch_id / source_snapshot_id
schema_version / rule_version / metric_version
expected_rows / observed_rows
pass_rows / fail_rows / unknown_rows
reason_code_counts / severity_counts
duplicate_key_groups / reference_state
manifest_gate / reconciliation_gate / batch_verdict
publication_state / published_at
evaluated_at / cutoff / owner / incident_id
revision / supersedes_evaluation_run_id
~~~

After a source correction, create a **new run/revision** rather than silently editing original outcomes. If a rule version changes the definition of FAIL, retain the version on every historical point to explain deltas.

### 10.4. Cause-Based Alerting

Slice errors by **source, partition, `schema_version`, `rule_id`, `reason_code`, severity, age, and consumer**. Critical alerts:

- Sudden spike in `FAIL_AMOUNT_PARSE` after deploy.
- Accumulated `UNKNOWN_REFERENCE` and lookup SLA breach.
- Batch hitting `FAIL_MANIFEST_COUNT` or `FAIL_RECONCILIATION`.
- Multiple batches blocked despite high row-level PASS rates.
- Rising quarantine backlog/age or futile retry loops.
- Low source freshness; expected partitions not arriving.
- Replay duplicates and consumers reading non-FINAL snapshots.

Thousands of errors sharing the same root cause should be **grouped into one incident**, rather than opening one ticket per row.

## 11. Case-Based Exercises

### Exercise 1 — Choosing Error Scope

A batch has 1,000 rows. One row has amount `"unknown"`, while `source_file`, `row_number`, and `event_id` remain identifiable. At the validation step, is this error **row-level** or **batch-level**? What could still cause the batch to be blocked from publishing in the end?

### Exercise 2 — Can One Accounting Entry Be Skipped?

A payment ledger has 200 entries; one row has an unparsable amount. All other rows match the regex and have unique `event_id`s. Can the sum of the remaining 199 rows be treated as the ledger total? Which invariants must be checked?

### Exercise 3 — Computing P/F/UNKNOWN

From the 12-row dataset in the lesson, compute **strict row pass**, **confirmed fail**, **unknown**, **held rate**, and **verified-only pass**. Why must 8/11 not be presented as 8/12?

### Exercise 4 — Batch Failure Despite Valid Individual Rows

The manifest states 12 rows, yet only 11 arrive; all 11 received rows PASS. What verdict must the dataset get? Why must `expected_rows` not be adjusted to 11?

### Exercise 5 — Clean Data Yet Unreleased

Eight PASS records sum to **268.34 USD**. Policy requires held ≤ 10%, yet actual held = 4/12. The data product is an audited report. Can the eight rows or the 268.34 USD total be published?

### Exercise 6 — FAIL Differs from UNKNOWN

`customer_id` C99 has status PENDING. A developer wants to automatically map `UNKNOWN_CUSTOMER` to `FAIL_UNKNOWN_CUSTOMER` for easier counting. Why is this wrong? When can FAIL be concluded?

### Exercise 7 — Is a Timeout a Row Error?

The reference database times out when looking up customers for 10,000 rows. A `catch (Exception)` block sends all rows to `FAIL_CUSTOMER_NOT_FOUND`. Identify the design flaw and an appropriate recovery policy.

### Exercise 8 — Minus Sign and Safe Parsing

Explain why the parsing regex should accept `"-10.00"` at the **syntax** stage, then use a separate rule to check `amount >= 0`. What goes wrong if every negative value is labeled "unparsable"?

### Exercise 9 — Duplicate with Conflicting Payload

Two rows share `event_id` EVT-005 yet have amounts 33.00 and 330.00. An engineer uses `DISTINCT ON` to pick the first row. Is this safe? At what scope should it be handled?

### Exercise 10 — File Error Before Ingestion

A CSV has an unclosed quote turning the entire remainder of the file into one field, making logical row count indeterminate. Should the system assume one physical line per record and quarantine row by row? Why?

### Exercise 11 — Distinguishing Retry and Correction

An old payload has `amount="N/A"`, which always fails. The broker retries this payload 20 times. Compare retrying the same payload against the source issuing a **correction event** with `amount="10.50"` and reliable rule version/identity.

### Exercise 12 — Partial Release

A telemetry data product allows releasing 99.9% valid points, dropping 0.1% as long as coverage is reported. A ledger data product requires full balancing. Can both use the same publication gate? What must be defined separately per consumer?

### Exercise 13 — Fix Then Replay

The source sends fixes for EVT-009 (non-negative value), EVT-010 (parsable string), EVT-011 (approved currency conversion), and the registry confirms C99. After fixing, all rows can PASS. Which checks and release steps must still execute before publishing?

### Exercise 14 — Measuring Quality Over History

Yesterday's batch had 80% PASS; today has 95% PASS, yet today's manifest is missing a mandatory partition. Can you conclude today's quality is better? Which metrics must be tracked?

### Exercise 15 — Writing a Runbook

Design runbooks for three incidents: **sudden spike in `FAIL_AMOUNT_PARSE` after deploy**, **`UNKNOWN_REFERENCE_DEPENDENCY`**, and **`FAIL_MANIFEST_COUNT`**. Specify owner, retry/circuit-breaker conditions, raw preservation, status resolution, and replay conditions.

### Exercise 16 — Transaction Committed Before Gate

A program `INSERT`s PASS rows into the consumer table while still processing remaining rows; at the end of the batch it discovers `FAIL_HOLD_THRESHOLD`. What is the issue? How would you design publication to prevent exposing a partial snapshot?

### Answers and Hints

1. **Row-level validation** if the faulty row can be isolated accurately. The batch is still blocked if it exceeds the error budget, misses sources, fails to balance business totals, or hits other errors.
2. **No.** The 199-row sum is partial; reconcile row counts and debit/credit/ledger totals, holding the entire batch until complete and valid.
3. Strict PASS **8/12 = 66.67%**; FAIL **3/12 = 25%**; UNKNOWN **1/12 = 8.33%**; held **4/12 = 33.33%**; verified-only PASS **8/11 ≈ 72.73%**. The two denominators measure different sets.
4. **`FAIL_MANIFEST_COUNT`**, because completeness relies on an independent manifest; adjusting the expected count to match what arrived hides missing records.
5. **No.** Policy is ≤ 10%; 33.33% breaches the gate. The eight PASSes and 268.34 USD stay in clean candidate staging only.
6. PENDING means **insufficient evidence**. FAIL can only be concluded once the authoritative source is complete and confirms the ID invalid per policy.
7. Timeouts are **dependency/infrastructure errors**, not proof a customer does not exist. Use retries with backoff/circuit breaker, `UNKNOWN_DEPENDENCY`, and block publishing if impact is broad.
8. Parsing validates **valid numeric representation**; domain checks **permitted numbers**. `"-10.00"` is valid numeric syntax that violates `amount >= 0`; precise reasons are needed to fix correctly.
9. **Unsafe.** This is a duplicate group with conflicting payloads; use source versions/evidence, quarantine the group or block the batch per policy, never pick a row arbitrarily.
10. **No.** When framing is broken, record boundaries are untrustworthy. Halt the file/batch, preserve raw, and ask the source to resubmit with valid schema/escaping.
11. Retrying raw `"N/A"` deterministic fails yields no new value. Corrections carry new identity/version, are verified, and must be revalidated; never overwrite historical raw.
12. **Do not share the same policy.** Telemetry can be partial with coverage/SLA; ledgers require reconciliation/atomicity. Explicitly define scope, thresholds, required records, consumers, and revisions.
13. Revalidate all four corrections, check uniqueness, manifest, reconciliation, source snapshot, cutoff, reference state, and batch error budget; publish atomically only after gate PASS, keeping revision links.
14. **Cannot conclude.** Today has a completeness failure even though arrived rows pass more often. Report PASS/FAIL/UNKNOWN, manifest coverage, source partitions, batch verdict, publish rate, and rule version.
15. Parser spike → source/schema owner and parser rollback; reference outage → platform/identity owner, bounded retry; manifest mismatch → ingestion owner, reload full files. All three require raw snapshots, incident IDs, and re-gating before replay/publish.
16. Exposed an uncontracted result; rolling back published data may be difficult if consumers already read it. Switch to **clean staging + batch gate + atomic transaction/snapshot switch**, issuing revisions if wrong data was published.

## 12. Pre-Approval Checklist for Error Handling Policies

- [ ] Defined **consumer, entity/record grain, batch boundary, and source contract**.
- [ ] Have a **schema/framing/checksum gate** before classifying row errors.
- [ ] Have a **manifest/expected population** independent of received raw row counts.
- [ ] Distinguished **row, group, partition, batch, and pipeline-level failures**.
- [ ] Distinguished **deterministic FAIL, UNKNOWN reference, and transient infrastructure errors**.
- [ ] Implemented safe parsing and **structured reason codes**, without swallowing all exceptions.
- [ ] Track **PASS/FAIL/UNKNOWN** and keep all rows in the denominator.
- [ ] Separated **immutable raw, clean staging, quarantine, and pending review**.
- [ ] Have rules for **duplicates/replays/conflicting payloads**, without arbitrary `DISTINCT`.
- [ ] Enforced **manifest, reconciliation, required-record, and error-budget gates**.
- [ ] Enforced a **do-not-publish** policy when batches are not FINAL or gates fail.
- [ ] Use partial release only when **contract and consumer permit**, with clear coverage.
- [ ] Defined **retryable/severity/owner/SLA**, without infinitely retrying deterministic errors.
- [ ] Defined **dead-letter retention, access controls, audit, backlog, and escalation**.
- [ ] Enforced **idempotency keys and atomic publication**, preventing half-batch exposure.
- [ ] Corrections preserve **raw, reason, `rule_version`, `run_id`, and `supersedes`**.
- [ ] Have dashboards sliced by **reason, source, batch, schema version, and incident**.
- [ ] Controlled all dimensions—**completeness, validity, accuracy, consistency, uniqueness, timeliness**—without equating row validity with whole-dataset quality.

**Conclusion:** A safe `DATA_QUALITY` pipeline does not choose between "halt on first error" and "drop every bad row". It **classifies root causes by scope**, preserves raw, separates FAIL/UNKNOWN at the record level, and uses **dataset-level invariants and gates** to govern publication. With transparent P/F/UNKNOWN metrics, testable SQL/Java logic, SLA-backed quarantine, idempotent replay, and revision auditing, systems handle local faults without turning an incomplete dataset into a supposedly compliant report.
