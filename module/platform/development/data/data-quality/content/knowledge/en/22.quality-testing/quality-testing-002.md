# Designing a Sample Dataset with Clear Expected Results

## Learning Objectives

In the **Quality Testing** chapter of the **DATA_QUALITY** module, a test is only valuable when it clearly defines the **input data, the contract to check, the reference evidence, and the expected results**. A SQL statement running without errors or an assertion returning true does not prove that data is complete, accurate, or safe to publish. Conversely, a defective row predicted to be **FAIL** and properly blocked by the system is **a successful test**.

The DATA_QUALITY module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than checking format alone. In this lesson, learners design a sample dataset containing **PASS, FAIL, and UNKNOWN** cases, apply **data profiling**, define **numerator/denominator**, reconcile against independent reference sources, control defective records, and verify the batch release gate using **PostgreSQL and Java 17**.

Upon completing this lesson, learners will be able to:

1. Write a **test contract** describing grain, scope, rule version, thresholds, time windows, and source dependencies.
2. Design a **fixture** covering valid cases, boundaries, format errors, business rule violations, duplicate keys, missing references, late events, and insufficient evidence.
3. Build an **expected result (test oracle)** independent of the logic under test, avoiding using the system's own output as the ground truth.
4. Predict the verdict **at each row**, P/F/UNKNOWN counts, total accepted amount, and **batch gate** status.
5. Explain a scenario where **18 input rows are still missing an expected order_id** because another order is duplicated.
6. Write SQL to validate each rule, pin errors, reconcile the **expected ID set**, and build a result table sufficient for comparison against the oracle.
7. Write Java 17 code with **BigDecimal, Instant, Regex, and assertions** for the same dataset.
8. Add **boundary tests, metamorphic tests, mutation tests, negative tests, and fault injection** without producing false PASSes.
9. Design reproducible **quarantine, versioned fixtures, regression suite, CI gate, replay, and DQ reports**.

> **Practical Rule:** A good fixture does not contain only "clean data." It must **clarify exactly what is allowed to happen and what is not**, provide sufficient evidence for expectations, and fail when the implementation is wrong.

## 1. Data Quality Testing Differs from Ad-hoc Query Trials

### 1.1. Three Layers to Separate

| Layer | Question | Example |
|---|---|---|
| **Input fixture** | Which rows, reference snapshots, and metadata are provided? | 18 deliveries containing order_id, customer_id, amount_text, timestamps |
| **Oracle** | What **must** the system return according to the contract? | R13 FAIL_AMOUNT_MISMATCH, R17 UNKNOWN_LEDGER_NOT_FINAL |
| **System under test** | What did the actual SQL/Java/pipeline return? | DQ result table and BLOCKED/PASS_RELEASE decision |

**The fixture is not the oracle itself.** A source CSV might state amount_text=75.00; if the audited business source states this order must be 70.00, then 75 cannot be used as "expected accuracy" merely because it is present in the input.

**The oracle must not be computed by the very function under test.** If a test calls the same processing logic on both the "actual" branch and the "expected" branch, a bug can appear on both sides while the comparison still PASSes.

### 1.2. Four Types of Observed Outcomes

- **PASS:** the record satisfies required rules, and dependencies have sufficient evidence.
- **FAIL:** there is confirmed evidence of violating one or more rules; a reason code is required.
- **UNKNOWN:** there are not yet sufficient finalized sources/references to verify; must not be automatically treated as PASS or FAIL.
- **NOT_APPLICABLE / SKIPPED:** a specific rule does not apply to that population; requires a reason, and **must not silently drop the record from batch-wide inventory**.

In the main example, each row has **one primary verdict** of PASS/FAIL/UNKNOWN. A record can have multiple failure reasons in real production systems; this lesson establishes a **precedence order** so that both SQL and Java implementations produce the same primary reason. Beyond the primary reason, **all_rule_results** should be retained so secondary errors are not masked.

### 1.3. Define Grain Before Selecting Samples

**Input grain:** one delivery row keyed by **row_no**, e.g., R01.

**Business order grain:** one order with **order_id**; in this batch the manifest requires **18 distinct order_ids**.

**Test output grain:** one verdict per **row_no**, accompanied by order_id for investigation.

**Authoritative source grain:** one row per order_id in the **ledger snapshot** and one row per customer_id in the **customer reference snapshot**.

If COUNT(*) of 18 delivery rows is compared to the expected 18 orders without checking DISTINCT order_id, a duplicate can exactly offset a missing order. If aggregating at the customer level before establishing order uniqueness, amounts can be double-counted.

### 1.4. Criteria for a Reliable Test Suite

A quality fixture requires:

- **Deterministic:** identical input, reference snapshots, cutoff, and rule_version → identical expected results.
- **Purposefully minimal:** each negative case explicitly states the **primary rule** being broken.
- **Broad coverage:** happy path, boundaries, format errors, missing data, reference errors, duplicates, timeliness.
- **Independence:** expected amounts, expected IDs, and source maturity are not derived from the output under test.
- **Explainable:** every row has a case ID, primary verdict, and reason.
- **Replayable:** preserves source IDs, snapshots, timestamps, and versions, without relying on a random current clock.
- **Batch-level assertions:** expected rows, expected ID set, P/F/UNKNOWN counts, amounts, and publication decision.
- **Reverse testing (mutation):** if a rule is intentionally broken, the test must FAIL to prove the oracle genuinely catches bugs.

## 2. Designing the Test Contract Before Generating Data

### 2.1. Illustrative Contract: PAID Orders

Suppose the data serves a report of paid orders in USD; batch **DQ-FIXTURE-001** is evaluated at a fixed point in time:

~~~text
evaluation_as_of  = 2026-11-20T12:00:00Z
batch_id          = DQ-FIXTURE-001
source_snapshot   = orders-fixture-v1
ledger_snapshot   = verified-ledger-v1
customer_snapshot = customer-registry-v1
rule_version      = paid-order-quality-v1
expected_rows     = 18
expected_unique_order_ids = 18
expected_ids      = O101 ... O118 (independent ID set)
~~~

Rule set:

| Rule | Conclusion | Condition |
|---|---|---|
| **R-IDENTITY** | FAIL_DUPLICATE_ORDER_ID | An order_id appears a second time in the batch, following the fixed row_no order |
| **R-COMPLETENESS** | FAIL_MISSING_CUSTOMER / FAIL_MISSING_AMOUNT | customer_id or amount_text is null/empty |
| **R-FORMAT** | FAIL_AMOUNT_FORMAT | amount_text is not a non-negative decimal number with at most two decimal places |
| **R-DOMAIN** | FAIL_AMOUNT_RANGE | 0 < amount ≤ 1000 USD |
| **R-LEDGER-MATURITY** | UNKNOWN_LEDGER_NOT_FINAL | Order ledger is not finalized |
| **R-CUSTOMER-MATURITY** | UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL | Customer lookup is not finalized |
| **R-REFERENTIAL** | FAIL_CUSTOMER_NOT_FOUND | Customer does not exist, reference is FINAL |
| **R-CONSISTENCY** | FAIL_CUSTOMER_MISMATCH | customer_id differs from the verified ledger source |
| **R-ACCURACY** | FAIL_AMOUNT_MISMATCH | Parsed amount differs from expected amount in the independent ledger |
| **R-TIMELINESS** | FAIL_EVENT_LATENCY | received_at − event_at is outside 0–300 seconds |
| **R-ALL** | PASS_VALID_ORDER | All required conditions are met |

Additional rules:

- All orders in the fixture have business status **PAID** and currency **USD**; checking status/currency is a **mandatory rule in production**, though the 18-row set focuses on the rules in the table.
- Accepted amount format is a **positive decimal representation**, e.g., 19.90, 1000.00, 0.01. The string 12.345 fails format validation even though some parsers can parse it.
- The value 0.00 is **syntactically valid but fails domain validation**; it must not report FAIL_AMOUNT_FORMAT.
- The threshold **300 seconds is accepted**; 301 seconds is FAIL_EVENT_LATENCY. If received_at < event_at and there is no clock skew policy, it also FAILs per contract.
- **UNKNOWN** arises solely from non-FINAL references, never as a way to "defer" an already certain format error.
- When a clear data error and a non-FINAL dependency occur together, this lesson prioritizes **identity/completeness/format/domain** errors before UNKNOWN; full all_rule_results should be retained for complete explanation.

### 2.2. Distinguishing Valid/Invalid/Unknown from Assertion Pass/Fail

Two distinct status layers:

**Sample data status:** R13 has expected **FAIL_AMOUNT_MISMATCH**.

**Software test status:** if the actual system returns FAIL_AMOUNT_MISMATCH for R13, the assertion **PASSes**.

If the system returns PASS for R13, the assertion **FAILs** even if the sample data loaded cleanly.

Do not call "there are 8 FAIL records" "there are 8 failing unit tests." Predicted defective records are precisely **negative test cases**.

### 2.3. Data Contracts Must Explicitly State Dependencies

**Ledger** is the authoritative source for expected amount and expected customer_id of an order. **Customer registry** confirms whether a customer key exists and whether it is finalized.

- If the ledger for O117 is not FINAL, record R17 is **UNKNOWN_LEDGER_NOT_FINAL**, even if the current amount looks valid.
- If the customer registry for C07 is not FINAL, R18 is **UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL**, even if no active customer exists in the snapshot.
- If the registry is FINAL and confirms C99 does not exist, R15 is **FAIL_CUSTOMER_NOT_FOUND**.
- If the ledger is FINAL and proves O113 amount must be 70.00 while input is 75.00, R13 is **FAIL_AMOUNT_MISMATCH**.

**Accuracy requires authoritative evidence.** One cannot assume an amount is accurate merely because it is well-formatted, or because all rows in the batch are internally consistent with one another.

## 3. Purposeful Fixture Design Methodology

### 3.1. Case Matrix Before Writing SQL

| Test Group | Required Case | Expected Type |
|---|---|---|
| Happy path | Valid order at typical values | PASS |
| Lower boundary | Minimum accepted amount, 0.01 | PASS |
| Upper boundary | Amount exactly 1000.00; latency exactly 300 s | PASS |
| Missing field | customer_id NULL | FAIL |
| Missing measure | amount_text NULL | FAIL |
| Invalid syntax | 12.345 (three decimal digits) | FAIL |
| Invalid domain | amount=0.00 | FAIL |
| Accuracy against oracle | 75.00 differs from ledger 70.00 | FAIL |
| Duplicate key | Duplicate delivery O101 | FAIL on subsequent row |
| Reference violation | C99 verified non-existent | FAIL |
| Timeliness | Latency 1200 s >300 s | FAIL |
| Reference not final | Ledger O117 not finalized | UNKNOWN |
| Reference not final | Customer C07 not finalized | UNKNOWN |
| Population reconciliation | Input has 18 rows but misses O114 | FAIL batch |

The official dataset has **8 PASS, 8 FAIL, 2 UNKNOWN** at the row grain; simultaneously, the **source ID set is missing O114** at the batch grain.

### 3.2. Change Only One Primary Cause per Case

If you want to test FAIL_AMOUNT_FORMAT, keep other attributes valid or verifiable. If the same row has an invalid amount format, missing customer, bad timestamp, and non-FINAL ledger, **it is hard to tell whether the system returns the right reason or simply stops at the first error**.

The example dataset avoids changing too many attributes at once in core cases. After baseline tests are in place, **multi-fault cases** should be added to verify **precedence order** and the all_rule_results list.

### 3.3. Freeze Time: Do Not Depend on NOW()

Fixture timestamps use UTC and **evaluation_as_of=2026-11-20T12:00:00Z**. SLA calculations must rely on the fixed pair **event_at and received_at**, never the current date.

Incorrect:

~~~sql
-- Unsuitable for regression fixtures:
-- WHERE now() - event_at > interval '5 minutes';
~~~

If re-run a week later, such a check could flip its verdict simply because time has passed. If a real rule requires time-as-of, pass the evaluation timestamp as a **frozen parameter** and store it alongside the result.

### 3.4. Naming and Identifying the Oracle Owner

A test case should include:

~~~text
case_id=R13
batch_id=DQ-FIXTURE-001
rule_version=paid-order-quality-v1
source_snapshot=orders-fixture-v1
ledger_snapshot=verified-ledger-v1
expected_primary_verdict=FAIL
expected_reason=FAIL_AMOUNT_MISMATCH
expected_evidence=amount_text=75.00 vs ledger=70.00
owner=order-ledger-data-owner (assumed role)
~~~

**Expected results** must be confirmed by a business contact/owner when disputed, rather than merely copied from a SELECT statement of the pipeline under development.

## 4. Sample Dataset of 18 Deliveries and Independent Reference Set

### 4.1. Valid Rows and Boundary Values

| Row | order_id | customer_id | amount_text | Latency (s) | Expected |
|---|---|---|---:|---:|---|
| **R01** | O101 | C01 | 100.00 | 40 | PASS_VALID_ORDER |
| **R02** | O102 | C02 | **0.01** | 240 | PASS_VALID_ORDER |
| **R03** | O103 | C03 | **1000.00** | **300** | PASS_VALID_ORDER |
| **R04** | O104 | C04 | 19.90 | 90 | PASS_VALID_ORDER |
| **R05** | O105 | C05 | 200.00 | 180 | PASS_VALID_ORDER |
| **R06** | O106 | C06 | 50.00 | 180 | PASS_VALID_ORDER |
| **R07** | O107 | C01 | 15.00 | 110 | PASS_VALID_ORDER |
| **R08** | O108 | C02 | 99.99 | 240 | PASS_VALID_ORDER |

Customers C01..C06 in the reference snapshot all exist and are FINAL. The ledger for these eight orders has amounts/customers matching the input and is FINAL.

**Total amount of the eight PASSes:**

\[
100.00+0.01+1000.00+19.90+200.00+50.00+15.00+99.99
=\mathbf{1484.90\ USD}
\]

This is the **PASS candidate total**, not revenue approved for publication while the overall batch still has errors.

### 4.2. Verified Invalid Rows

| Row | order_id | customer_id | amount_text | Primary Violation | Expected |
|---|---|---|---|---|---|
| **R09** | O109 | **NULL** | 12.00 | Missing customer | FAIL_MISSING_CUSTOMER |
| **R10** | O110 | C03 | **NULL** | Missing measure | FAIL_MISSING_AMOUNT |
| **R11** | O111 | C01 | **12.345** | Invalid representation precision | FAIL_AMOUNT_FORMAT |
| **R12** | O112 | C04 | **0.00** | Non-positive amount | FAIL_AMOUNT_RANGE |
| **R13** | O113 | C02 | **75.00** | Ledger confirms 70.00 | FAIL_AMOUNT_MISMATCH |
| **R14** | **O101** | C01 | 100.00 | Duplicate delivery of R01's O101 | FAIL_DUPLICATE_ORDER_ID |
| **R15** | O115 | **C99** | 22.00 | FINAL registry: C99 does not exist | FAIL_CUSTOMER_NOT_FOUND |
| **R16** | O116 | C05 | 18.00 | Latency **1200 seconds** | FAIL_EVENT_LATENCY |

**R14** intentionally reuses **O101**, not O114. It shares the same order_id and business payload as R01, but has a different row_no/received_at delivery. The lesson's contract requires **one row per order** in the batch; under the approved **first-appearance-wins** strategy, R01 keeps PASS, while R14 is stored as duplicate evidence and excluded from clean candidates.

**Do not use non-deterministic auto-generated ROW_NUMBER.** row_no=1..18 is the confirmed intake order. If a real pipeline lacks a reliable sequence source, it must not arbitrarily pick a "winner" via non-deterministic ordering.

### 4.3. Two Cases with Insufficient Evidence

| Row | order_id | customer_id | amount_text | Reference Status | Expected |
|---|---|---|---:|---|---|
| **R17** | O117 | C06 | 44.00 | Ledger for O117 **not FINAL** | UNKNOWN_LEDGER_NOT_FINAL |
| **R18** | O118 | **C07** | 33.00 | Customer registry for C07 **not FINAL** | UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL |

R17 must not be marked FAIL_AMOUNT_MISMATCH simply because no finalized expected amount exists yet. C07 must not be treated as a non-existent customer while the reference is still syncing.

### 4.4. Expected Source ID Set Catches Errors Masked by COUNT(*)

**Independent manifest** requires the IDs:

~~~text
O101 O102 O103 O104 O105 O106 O107 O108 O109
O110 O111 O112 O113 O114 O115 O116 O117 O118
~~~

**Observations from raw input:**

~~~text
18 rows
17 distinct order_id
O101 appears twice: R01, R14
O114 has no row
No unexpected order_id outside the manifest
~~~

Therefore:

\[
\mathrm{ObservedRows}=18=\mathrm{ExpectedRows}
\]

yet:

\[
\mathrm{DistinctObservedIDs}=17\ne18
\]

A **row-count-only** check will report a false PASS. The correct **manifest ID-set gate** must be **FAIL_SOURCE_ID_SET**; record R14 is also classified as FAIL_DUPLICATE_ORDER_ID at the row grain.

### 4.5. Exact Summary Results Locked Before Running Code

| Metric | Expected |
|---|---:|
| Raw input rows | **18** |
| Distinct observed order IDs | **17** |
| Expected distinct order IDs | **18** |
| Missing expected IDs | **1 (O114)** |
| Unexpected IDs | **0** |
| Duplicate-row count | **1 (R14)** |
| Row PASS | **8** |
| Row FAIL | **8** |
| Row UNKNOWN | **2** |
| PASS candidate amount | **1484.90 USD** |
| Strict PASS rate | **8/18 ≈ 44.44%** |
| Confirmed FAIL rate | **8/18 ≈ 44.44%** |
| UNKNOWN rate | **2/18 ≈ 11.11%** |
| Held (FAIL+UNKNOWN) rate | **10/18 ≈ 55.56%** |
| Verified-only PASS rate | **8/(8+8) = 50.00%** |
| Batch verdict | **FAIL_SOURCE_ID_SET** |
| Publication | **BLOCKED** |

Note that **1484.90 USD** is solely the sum of the eight PASS rows; it is **not the expected source gross revenue** of the 18 orders. When O117 in the ledger is not FINAL, one must not fabricate a complete reconciled source total.

### 4.6. Truly Independent Reference Set

The test oracle reference sources to freeze:

- **Manifest expected orders:** exact O101–O118, 18 IDs.
- **Ledger expected amount and customer:** one row/order; O113 confirmed **70.00**, O117 **not final**.
- **Customer registry:** C01–C06 **exists=true/final=true**; C99 **exists=false/final=true**; C07 **exists=false/final=false** (unknown whether it will ultimately exist).
- **Contract:** amount 0 < x ≤ 1000 USD; latency 0–300 s; first-appearance-wins.
- **As-of:** fixed UTC, independent of the test runner clock.

In this lesson, the reference tables are **separate fixtures built from declared expectations**. They must never be generated by running GROUP BY / MIN / MAX over values from the input table being tested.

## 5. Test Oracle and Expectation Reliability

### 5.1. Expected Row-Level Table

The easiest test oracle to use consists of **row_no, expected_primary_verdict, and expected_reason_code**:

| Row | Expected verdict | Expected reason code |
|---|---|---|
| R01–R08 | PASS | PASS_VALID_ORDER |
| R09 | FAIL | FAIL_MISSING_CUSTOMER |
| R10 | FAIL | FAIL_MISSING_AMOUNT |
| R11 | FAIL | FAIL_AMOUNT_FORMAT |
| R12 | FAIL | FAIL_AMOUNT_RANGE |
| R13 | FAIL | FAIL_AMOUNT_MISMATCH |
| R14 | FAIL | FAIL_DUPLICATE_ORDER_ID |
| R15 | FAIL | FAIL_CUSTOMER_NOT_FOUND |
| R16 | FAIL | FAIL_EVENT_LATENCY |
| R17 | UNKNOWN | UNKNOWN_LEDGER_NOT_FINAL |
| R18 | UNKNOWN | UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL |

This comprises **11 reason groups** across 18 row IDs, including 8 PASS rows sharing a reason. If you only check "PASS count=8" without verifying **the exact passing row_ids**, one false positive and one false negative can cancel each other out.

### 5.2. Separate Expected Verdicts from Expected Side Effects

A PASS row can enter **clean candidates**. A FAIL row must go to **quarantine** with a reason and remain counted in the batch denominator. An UNKNOWN row enters **pending review/retry**, without auto-filling amounts or customers to beautify metrics.

Tests must confirm:

~~~text
PASS    -> candidate row preserves required data intact
FAIL    -> not published, has quarantine reason/owner
UNKNOWN -> not published, has pending dependency + cutoff/SLA
~~~

Beyond counts and primary reasons, assertions can verify **no side effects** for FAIL/UNKNOWN, **no loss of raw evidence**, and that event IDs/versions used for replay remain stable.

### 5.3. Business Errors Cannot Be Proven by Format Alone

An input R13 amount_text="75.00" is completely valid in syntax and range. It is only concluded to be **FAIL_AMOUNT_MISMATCH** because an **independent ledger** confirms 70.00.

If there is no authoritative source and the ledger is not FINAL, the system must have a way to report **UNKNOWN_REFERENCE** rather than treating the received amount itself as "accuracy truth."

### 5.4. Golden Datasets Need Reviewers and Versions

Whenever a policy changes (e.g., increasing the latency threshold from 300 to 600 s), expected results may change. When that happens, you must:

1. Confirm this is a **contract change**, never silently editing the oracle just to make tests green.
2. Create a **new rule_version**, documenting which rows change verdicts.
3. Assess impact on production/consumers and historical data.
4. Run regression against **both old and new versions** if comparison is needed.
5. Attach approval/owner, snapshot, and changelog to the golden dataset.

If inputs or expectations are changed without versioning, test results across two runs are no longer comparable.


## 6. PostgreSQL: Building Reproducible Fixtures

Queries from section 6.1 onward use **PostgreSQL 15+**, with **TEMP** tables/views within the same connection. SQL does not touch production tables. Data and expectations are declared **separately**; in practice, fixtures must be approved and versioned.

### 6.1. Building Raw Input at Delivery Grain

~~~sql
CREATE TEMP TABLE dq_raw_orders (
    row_no integer PRIMARY KEY,
    batch_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    amount_text text,
    business_status text NOT NULL,
    currency_code text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL
);

INSERT INTO dq_raw_orders
(row_no, batch_id, order_id, customer_id, amount_text,
 business_status, currency_code, event_at, received_at)
VALUES
(1,'DQ-FIXTURE-001','O101','C01','100.00','PAID','USD',
 '2026-11-20 11:57:00+00','2026-11-20 11:57:40+00'),
(2,'DQ-FIXTURE-001','O102','C02','0.01','PAID','USD',
 '2026-11-20 11:54:00+00','2026-11-20 11:58:00+00'),
(3,'DQ-FIXTURE-001','O103','C03','1000.00','PAID','USD',
 '2026-11-20 11:50:00+00','2026-11-20 11:55:00+00'),
(4,'DQ-FIXTURE-001','O104','C04','19.90','PAID','USD',
 '2026-11-20 11:54:30+00','2026-11-20 11:56:00+00'),
(5,'DQ-FIXTURE-001','O105','C05','200.00','PAID','USD',
 '2026-11-20 11:55:00+00','2026-11-20 11:58:00+00'),
(6,'DQ-FIXTURE-001','O106','C06','50.00','PAID','USD',
 '2026-11-20 11:56:00+00','2026-11-20 11:59:00+00'),
(7,'DQ-FIXTURE-001','O107','C01','15.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:50+00'),
(8,'DQ-FIXTURE-001','O108','C02','99.99','PAID','USD',
 '2026-11-20 11:52:00+00','2026-11-20 11:56:00+00'),
(9,'DQ-FIXTURE-001','O109',NULL,'12.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(10,'DQ-FIXTURE-001','O110','C03',NULL,'PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(11,'DQ-FIXTURE-001','O111','C01','12.345','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(12,'DQ-FIXTURE-001','O112','C04','0.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(13,'DQ-FIXTURE-001','O113','C02','75.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(14,'DQ-FIXTURE-001','O101','C01','100.00','PAID','USD',
 '2026-11-20 11:57:00+00','2026-11-20 11:59:01+00'),
(15,'DQ-FIXTURE-001','O115','C99','22.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(16,'DQ-FIXTURE-001','O116','C05','18.00','PAID','USD',
 '2026-11-20 10:59:00+00','2026-11-20 11:19:00+00'),
(17,'DQ-FIXTURE-001','O117','C06','44.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(18,'DQ-FIXTURE-001','O118','C07','33.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00');
~~~

**Intentional point:** the table only has PRIMARY KEY(row_no), **without UNIQUE(order_id)**, so R14 can enter raw and DQ checks can detect the duplicate. In clean/published tables, uniqueness constraints remain essential; raw staging must not silently swallow defective records.

### 6.2. Creating Manifest and Independent Expected Order IDs

~~~sql
CREATE TEMP TABLE dq_fixture_manifest (
    batch_id text PRIMARY KEY,
    expected_rows integer NOT NULL,
    expected_unique_order_ids integer NOT NULL,
    source_final boolean NOT NULL,
    evaluation_as_of timestamptz NOT NULL
);

INSERT INTO dq_fixture_manifest VALUES
('DQ-FIXTURE-001',18,18,true,
 '2026-11-20 12:00:00+00');

CREATE TEMP TABLE dq_expected_order_ids (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

INSERT INTO dq_expected_order_ids VALUES
('DQ-FIXTURE-001','O101'),
('DQ-FIXTURE-001','O102'),
('DQ-FIXTURE-001','O103'),
('DQ-FIXTURE-001','O104'),
('DQ-FIXTURE-001','O105'),
('DQ-FIXTURE-001','O106'),
('DQ-FIXTURE-001','O107'),
('DQ-FIXTURE-001','O108'),
('DQ-FIXTURE-001','O109'),
('DQ-FIXTURE-001','O110'),
('DQ-FIXTURE-001','O111'),
('DQ-FIXTURE-001','O112'),
('DQ-FIXTURE-001','O113'),
('DQ-FIXTURE-001','O114'),
('DQ-FIXTURE-001','O115'),
('DQ-FIXTURE-001','O116'),
('DQ-FIXTURE-001','O117'),
('DQ-FIXTURE-001','O118');
~~~

**Do not generate expected IDs using SELECT DISTINCT from dq_raw_orders.** Doing so causes O114 to disappear from the expected set as well, allowing coverage metrics to report a false pass.

### 6.3. Creating Authoritative Ledger and Customer Registry

~~~sql
CREATE TEMP TABLE dq_ledger_reference (
    order_id text PRIMARY KEY,
    expected_customer_id text NOT NULL,
    expected_amount numeric(12,2),
    ledger_final boolean NOT NULL
);

INSERT INTO dq_ledger_reference VALUES
('O101','C01',100.00,true),
('O102','C02',  0.01,true),
('O103','C03',1000.00,true),
('O104','C04', 19.90,true),
('O105','C05',200.00,true),
('O106','C06', 50.00,true),
('O107','C01', 15.00,true),
('O108','C02', 99.99,true),
('O109','C03', 12.00,true),
('O110','C03', 25.00,true),
('O111','C01', 12.34,true),
('O112','C04', 30.00,true),
('O113','C02', 70.00,true),
('O114','C04',  5.00,true),
('O115','C99', 22.00,true),
('O116','C05', 18.00,true),
('O117','C06', NULL,false),
('O118','C07', 33.00,true);

CREATE TEMP TABLE dq_customer_reference (
    customer_id text PRIMARY KEY,
    exists_in_registry boolean NOT NULL,
    reference_final boolean NOT NULL
);

INSERT INTO dq_customer_reference VALUES
('C01',true,true),
('C02',true,true),
('C03',true,true),
('C04',true,true),
('C05',true,true),
('C06',true,true),
('C99',false,true),
('C07',false,false);
~~~

**These are two oracle sources, not outputs from raw.** C99 has evidence of **not existing after finalization**, so R15 is FAIL. C07 is **not finalized**, so R18 must not be treated as FAIL_CUSTOMER_NOT_FOUND. O117 lacks a finalized expected amount; even though raw shows 44.00, the system **cannot prove accuracy**.

### 6.4. Profiling the Source Before Scoring Rules

~~~sql
SELECT
    batch_id,
    count(*) AS raw_rows,
    count(DISTINCT order_id) AS distinct_order_ids,
    count(*) FILTER (
        WHERE customer_id IS NULL
    ) AS missing_customer_rows,
    count(*) FILTER (
        WHERE amount_text IS NULL
    ) AS missing_amount_rows,
    count(*) FILTER (
        WHERE amount_text IS NOT NULL
          AND amount_text !~
              '^[0-9]{1,8}(\.[0-9]{1,2})?$'
    ) AS amount_format_errors
FROM dq_raw_orders
GROUP BY batch_id;
~~~

Expected:

~~~text
raw_rows              = 18
distinct_order_ids    = 17
missing_customer_rows = 1
missing_amount_rows   = 1
amount_format_errors  = 1
~~~

The fixture regex accepts up to **8 integer digits and up to 2 decimal places** to prevent numeric cast overflow; the business domain still caps amount ≤ 1000. A value with valid syntax exceeding 1000 is classified as **FAIL_AMOUNT_RANGE**, not FAIL_AMOUNT_FORMAT.

**Do not use** a table-wide amount_text::numeric cast before regex validation: R11 has three decimal places and a mutation test might supply a completely non-numeric string, causing the query to crash instead of producing a row verdict.

### 6.5. Detecting Duplicate Rows and Missing Expected IDs

~~~sql
SELECT
    batch_id,
    order_id,
    count(*) AS occurrences,
    array_agg(row_no ORDER BY row_no) AS source_rows
FROM dq_raw_orders
GROUP BY batch_id, order_id
HAVING count(*) > 1
ORDER BY order_id;
~~~

Expected: **O101 appears twice: row_no 1 and 14**.

~~~sql
SELECT e.order_id AS missing_expected_order_id
FROM dq_expected_order_ids AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_raw_orders AS r
    WHERE r.batch_id = e.batch_id
      AND r.order_id = e.order_id
)
ORDER BY e.order_id;
~~~

Expected: exactly **one row: O114**.

~~~sql
SELECT DISTINCT
    r.order_id AS unexpected_observed_order_id
FROM dq_raw_orders AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_expected_order_ids AS e
    WHERE e.batch_id = r.batch_id
      AND e.order_id = r.order_id
)
ORDER BY r.order_id;
~~~

Expected: **0 rows**. All three checks are necessary: count, set membership, and multiplicity answer different questions.

### 6.6. Separating Safe Parsing from Accuracy Reconciliation

~~~sql
CREATE TEMP VIEW dq_parsed_orders AS
SELECT
    r.*,
    row_number() OVER (
        PARTITION BY r.batch_id, r.order_id
        ORDER BY r.row_no
    ) AS occurrence_no,
    CASE
        WHEN r.amount_text ~
            '^[0-9]{1,8}(\.[0-9]{1,2})?$'
        THEN r.amount_text::numeric(12,2)
        ELSE NULL
    END AS parsed_amount,
    extract(
        epoch FROM (r.received_at - r.event_at)
    ) AS latency_seconds
FROM dq_raw_orders AS r;
~~~

Checking boundaries:

~~~sql
SELECT
    row_no,
    order_id,
    amount_text,
    parsed_amount,
    latency_seconds,
    occurrence_no
FROM dq_parsed_orders
WHERE row_no IN (2,3,11,12,14,16)
ORDER BY row_no;
~~~

Expected:

~~~text
R02 amount=0.01, latency=240, occurrence=1
R03 amount=1000.00, latency=300, occurrence=1
R11 amount=12.345 -> parsed_amount=NULL
R12 amount=0.00  -> parsed_amount=0.00
R14 O101 occurrence_no=2
R16 latency=1200
~~~

**Accuracy and validity are two separate layers:** R11 fails syntax, so an arbitrary cast result must not be compared against the ledger. R13 passes syntax+range yet **fails accuracy against the ledger**.


### 6.7. Row-Level Evaluation View with Reason Precedence

~~~sql
CREATE TEMP VIEW dq_order_audit AS
WITH enriched AS (
    SELECT
        p.*,
        l.expected_customer_id,
        l.expected_amount,
        l.ledger_final,
        l.order_id AS ledger_order_id,
        c.customer_id AS checked_customer_id,
        c.exists_in_registry,
        c.reference_final
    FROM dq_parsed_orders AS p
    LEFT JOIN dq_ledger_reference AS l
      ON l.order_id = p.order_id
    LEFT JOIN dq_customer_reference AS c
      ON c.customer_id = p.customer_id
),
classified AS (
    SELECT
        *,
        CASE
            WHEN occurrence_no > 1
                THEN 'FAIL_DUPLICATE_ORDER_ID'
            WHEN customer_id IS NULL
              OR btrim(customer_id) = ''
                THEN 'FAIL_MISSING_CUSTOMER'
            WHEN amount_text IS NULL
              OR btrim(amount_text) = ''
                THEN 'FAIL_MISSING_AMOUNT'
            WHEN amount_text !~
                '^[0-9]{1,8}(\.[0-9]{1,2})?$'
                THEN 'FAIL_AMOUNT_FORMAT'
            WHEN parsed_amount <= 0
              OR parsed_amount > 1000
                THEN 'FAIL_AMOUNT_RANGE'
            WHEN business_status <> 'PAID'
                THEN 'FAIL_BUSINESS_STATUS'
            WHEN currency_code <> 'USD'
                THEN 'FAIL_CURRENCY'
            WHEN ledger_order_id IS NULL
                THEN 'FAIL_LEDGER_REFERENCE_MISSING'
            WHEN ledger_final IS NOT TRUE
                THEN 'UNKNOWN_LEDGER_NOT_FINAL'
            WHEN checked_customer_id IS NULL
              OR reference_final IS NOT TRUE
                THEN 'UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL'
            WHEN exists_in_registry IS NOT TRUE
                THEN 'FAIL_CUSTOMER_NOT_FOUND'
            WHEN customer_id IS DISTINCT FROM
                 expected_customer_id
                THEN 'FAIL_CUSTOMER_MISMATCH'
            WHEN parsed_amount IS DISTINCT FROM
                 expected_amount
                THEN 'FAIL_AMOUNT_MISMATCH'
            WHEN latency_seconds NOT BETWEEN 0 AND 300
                THEN 'FAIL_EVENT_LATENCY'
            ELSE 'PASS_VALID_ORDER'
        END AS reason_code
    FROM enriched
)
SELECT
    row_no,
    'R' || lpad(row_no::text, 2, '0') AS case_id,
    batch_id,
    order_id,
    customer_id,
    amount_text,
    parsed_amount,
    latency_seconds,
    occurrence_no,
    expected_customer_id,
    expected_amount,
    ledger_final,
    reference_final,
    reason_code,
    CASE
        WHEN reason_code LIKE 'PASS_%' THEN 'PASS'
        WHEN reason_code LIKE 'FAIL_%' THEN 'FAIL'
        ELSE 'UNKNOWN'
    END AS row_verdict
FROM classified;
~~~

**This is the primary verdict fixed by the contract.** If a row has both a duplicate ID and a missing amount, the primary result is FAIL_DUPLICATE_ORDER_ID because the uniqueness rule is evaluated first. Production systems should record **all rule violations in addition**, not just the first matching branch of a CASE statement.

Note the reference semantics: C99 is finalized as **non-existent** so it FAILs; C07 is not finalized so it is UNKNOWN. One must not automatically infer "missing current customer row" as FAIL when the dependency is not yet FINAL.

### 6.8. Checking Verdicts and Denominators

~~~sql
SELECT
    case_id,
    order_id,
    amount_text,
    parsed_amount,
    latency_seconds,
    row_verdict,
    reason_code
FROM dq_order_audit
ORDER BY row_no;
~~~

Expected:

~~~text
R01..R08: PASS / PASS_VALID_ORDER
R09: FAIL / FAIL_MISSING_CUSTOMER
R10: FAIL / FAIL_MISSING_AMOUNT
R11: FAIL / FAIL_AMOUNT_FORMAT
R12: FAIL / FAIL_AMOUNT_RANGE
R13: FAIL / FAIL_AMOUNT_MISMATCH
R14: FAIL / FAIL_DUPLICATE_ORDER_ID
R15: FAIL / FAIL_CUSTOMER_NOT_FOUND
R16: FAIL / FAIL_EVENT_LATENCY
R17: UNKNOWN / UNKNOWN_LEDGER_NOT_FINAL
R18: UNKNOWN / UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL
~~~

~~~sql
SELECT
    batch_id,
    count(*) AS observed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS pass_rows,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS fail_rows,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown_rows,
    sum(parsed_amount) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS pass_candidate_amount,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct
FROM dq_order_audit
GROUP BY batch_id;
~~~

Expected:

~~~text
observed_rows         = 18
pass_rows             = 8
fail_rows             = 8
unknown_rows          = 2
pass_candidate_amount = 1484.90
strict_pass_pct       = 44.44
~~~

**Do not exclude FAIL/UNKNOWN rows from the denominator**, because doing so artificially inflates the pass rate. A verified-only pass measurement can be **8/16=50%**, but it must be explicitly labeled as a different metric, never replacing strict pass.

### 6.9. Declaring the Expected Oracle Separately per Row

~~~sql
CREATE TEMP TABLE dq_expected_row_results (
    row_no integer PRIMARY KEY,
    expected_verdict text NOT NULL,
    expected_reason text NOT NULL
);

INSERT INTO dq_expected_row_results VALUES
( 1,'PASS','PASS_VALID_ORDER'),
( 2,'PASS','PASS_VALID_ORDER'),
( 3,'PASS','PASS_VALID_ORDER'),
( 4,'PASS','PASS_VALID_ORDER'),
( 5,'PASS','PASS_VALID_ORDER'),
( 6,'PASS','PASS_VALID_ORDER'),
( 7,'PASS','PASS_VALID_ORDER'),
( 8,'PASS','PASS_VALID_ORDER'),
( 9,'FAIL','FAIL_MISSING_CUSTOMER'),
(10,'FAIL','FAIL_MISSING_AMOUNT'),
(11,'FAIL','FAIL_AMOUNT_FORMAT'),
(12,'FAIL','FAIL_AMOUNT_RANGE'),
(13,'FAIL','FAIL_AMOUNT_MISMATCH'),
(14,'FAIL','FAIL_DUPLICATE_ORDER_ID'),
(15,'FAIL','FAIL_CUSTOMER_NOT_FOUND'),
(16,'FAIL','FAIL_EVENT_LATENCY'),
(17,'UNKNOWN','UNKNOWN_LEDGER_NOT_FINAL'),
(18,'UNKNOWN','UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL');
~~~

The **dq_expected_row_results** table is authored directly from the approved case table. **Never populate it via SELECT from dq_order_audit**, as that makes the oracle always equal actual regardless of implementation bugs.

### 6.10. Comparing Expected vs. Actual Using FULL JOIN

~~~sql
CREATE TEMP VIEW dq_oracle_mismatches AS
SELECT
    coalesce(e.row_no, a.row_no) AS row_no,
    e.expected_verdict,
    a.row_verdict AS actual_verdict,
    e.expected_reason,
    a.reason_code AS actual_reason
FROM dq_expected_row_results AS e
FULL JOIN dq_order_audit AS a
  ON a.row_no = e.row_no
WHERE e.expected_verdict IS DISTINCT FROM a.row_verdict
   OR e.expected_reason IS DISTINCT FROM a.reason_code;
~~~

~~~sql
SELECT *
FROM dq_oracle_mismatches
ORDER BY row_no;
~~~

Expected: **0 rows**. FULL JOIN can detect **missing rows on either side** as well as verdict mismatches, not merely rows sharing an existing key.

~~~sql
SELECT
    CASE
        WHEN count(*) = 0 THEN 'PASS_TEST_ORACLE'
        ELSE 'FAIL_TEST_ORACLE'
    END AS test_result,
    count(*) AS mismatch_rows
FROM dq_oracle_mismatches;
~~~

Expected:

~~~text
test_result=PASS_TEST_ORACLE
mismatch_rows=0
~~~

This is a **PASS of the software test**, even though the data has 8 FAIL rows and 2 UNKNOWN rows. Separating these two concepts is essential when feeding metrics into CI.

### 6.11. Batch Control Gate Using Both ID Set and Record Verdicts

~~~sql
CREATE TEMP VIEW dq_fixture_batch_gate AS
WITH raw_counts AS (
    SELECT
        batch_id,
        count(*) AS raw_rows,
        count(DISTINCT order_id) AS distinct_order_ids
    FROM dq_raw_orders
    GROUP BY batch_id
),
quality_counts AS (
    SELECT
        batch_id,
        count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) AS passed,
        count(*) FILTER (
            WHERE row_verdict = 'FAIL'
        ) AS failed,
        count(*) FILTER (
            WHERE row_verdict = 'UNKNOWN'
        ) AS unknown
    FROM dq_order_audit
    GROUP BY batch_id
),
id_set_deltas AS (
    SELECT
        m.batch_id,
        (
            SELECT count(*)
            FROM dq_expected_order_ids AS e
            WHERE e.batch_id = m.batch_id
              AND NOT EXISTS (
                  SELECT 1
                  FROM dq_raw_orders AS r
                  WHERE r.batch_id = e.batch_id
                    AND r.order_id = e.order_id
              )
        ) AS missing_expected_ids,
        (
            SELECT count(DISTINCT r.order_id)
            FROM dq_raw_orders AS r
            WHERE r.batch_id = m.batch_id
              AND NOT EXISTS (
                  SELECT 1
                  FROM dq_expected_order_ids AS e
                  WHERE e.batch_id = r.batch_id
                    AND e.order_id = r.order_id
              )
        ) AS unexpected_observed_ids
    FROM dq_fixture_manifest AS m
)
SELECT
    m.batch_id,
    m.expected_rows,
    coalesce(r.raw_rows,0) AS observed_rows,
    m.expected_unique_order_ids,
    coalesce(r.distinct_order_ids,0) AS distinct_order_ids,
    d.missing_expected_ids,
    d.unexpected_observed_ids,
    coalesce(q.passed,0) AS passed,
    coalesce(q.failed,0) AS failed,
    coalesce(q.unknown,0) AS unknown,
    CASE
        WHEN m.source_final IS NOT TRUE
            THEN 'UNKNOWN_SOURCE_NOT_FINAL'
        WHEN coalesce(r.raw_rows,0) <> m.expected_rows
            THEN 'FAIL_SOURCE_ROW_COUNT'
        WHEN coalesce(r.distinct_order_ids,0)
                <> m.expected_unique_order_ids
          OR d.missing_expected_ids <> 0
          OR d.unexpected_observed_ids <> 0
            THEN 'FAIL_SOURCE_ID_SET'
        WHEN coalesce(q.failed,0) > 0
            THEN 'FAIL_RECORD_VALIDATION'
        WHEN coalesce(q.unknown,0) > 0
            THEN 'HOLD_UNKNOWN_DEPENDENCY'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_fixture_manifest AS m
LEFT JOIN raw_counts AS r
  ON r.batch_id = m.batch_id
LEFT JOIN quality_counts AS q
  ON q.batch_id = m.batch_id
JOIN id_set_deltas AS d
  ON d.batch_id = m.batch_id;
~~~

~~~sql
SELECT *
FROM dq_fixture_batch_gate;
~~~

Expected:

~~~text
expected_rows=18
observed_rows=18
expected_unique_order_ids=18
distinct_order_ids=17
missing_expected_ids=1
unexpected_observed_ids=0
passed=8
failed=8
unknown=2
batch_verdict=FAIL_SOURCE_ID_SET
~~~

**Why is batch_verdict not FAIL_RECORD_VALIDATION?** According to the published gate precedence, **missing upstream IDs** are checked before record-level errors. Operations **must still resolve the 8 FAILs and 2 UNKNOWNs**; store each individual gate rule status separately so the primary verdict does not hide other root causes.

### 6.12. Checking Clean Candidate Amount Without Publishing

~~~sql
SELECT
    count(*) AS clean_candidate_rows,
    sum(parsed_amount) AS clean_candidate_amount
FROM dq_order_audit
WHERE row_verdict = 'PASS';
~~~

Expected: **8 rows and 1484.90 USD**. In this lesson, we **do not INSERT** these rows into a published table; the test only produces **diagnostic candidates**. The product requires a **full validated batch**, so a batch with FAIL/UNKNOWN rows or a missing source ID set stays **BLOCKED**.

### 6.13. Composite Test Oracle Alongside Row-by-Row Verification

A regression check should verify simultaneously:

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_oracle_mismatches) = 0
         AND (SELECT passed
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 8
         AND (SELECT failed
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 8
         AND (SELECT unknown
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 2
         AND (SELECT missing_expected_ids
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 1
         AND (SELECT batch_verdict
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001')
             = 'FAIL_SOURCE_ID_SET'
         AND (SELECT sum(parsed_amount)
              FROM dq_order_audit
              WHERE row_verdict = 'PASS') = 1484.90
        THEN 'PASS_FIXTURE_ASSERTIONS'
        ELSE 'FAIL_FIXTURE_ASSERTIONS'
    END AS fixture_test_result;
~~~

Expected: **PASS_FIXTURE_ASSERTIONS**.

**Remark:** The check above is a convenient assertion bundle, not a substitute for verifying the **expected set**, **reason codes**, and results after intentional mutations to prove test sensitivity.

### 6.14. Mutation Test: Intentionally Altering Input and Requiring Test Mismatch

A trustworthy test suite must **report failure when input is altered contrary to the oracle**.

~~~sql
BEGIN;

-- Inject intentional regression: R03 latency 301s instead of 300s.
UPDATE dq_raw_orders
SET received_at = event_at + interval '301 seconds'
WHERE row_no = 3;

-- Verify actual reason changed.
SELECT
    case_id,
    row_verdict,
    reason_code
FROM dq_order_audit
WHERE row_no = 3;

-- Mismatch table MUST show R03.
SELECT *
FROM dq_oracle_mismatches
WHERE row_no = 3;

ROLLBACK;
~~~

Expected **inside the transaction before ROLLBACK**:

~~~text
R03 actual = FAIL_EVENT_LATENCY
R03 expected = PASS_VALID_ORDER
dq_oracle_mismatches contains 1 row R03
After ROLLBACK: R03 returns to PASS; mismatch_count returns to 0
~~~

The test **succeeds** when the oracle **detects the mutation**, not when every mutation returns PASS. This is one way to evaluate whether the test suite catches the 300/301-second boundary error.

### 6.15. Another Mutation Test: Fixing an Amount Causes the Expected Oracle to Mismatch

~~~sql
BEGIN;

UPDATE dq_raw_orders
SET amount_text = '70.00'
WHERE row_no = 13;

SELECT
    case_id,
    reason_code
FROM dq_order_audit
WHERE row_no = 13;

SELECT *
FROM dq_oracle_mismatches
WHERE row_no = 13;

ROLLBACK;
~~~

In this mutation, R13 has been corrected to match the ledger: **actual becomes PASS_VALID_ORDER**, whereas the original oracle predicts FAIL_AMOUNT_MISMATCH. An expected mismatch **must appear**, proving the test verifies the exactness of negative-case outcomes as well. After rollback, all sample data returns to baseline.

### 6.16. Failure-Path Test for the Manifest

~~~sql
BEGIN;

-- Simulate a delivery lost after intake.
DELETE FROM dq_raw_orders
WHERE row_no = 18;

SELECT
    expected_rows,
    observed_rows,
    batch_verdict
FROM dq_fixture_batch_gate;

ROLLBACK;
~~~

Expected: **observed_rows=17**, batch_verdict **FAIL_SOURCE_ROW_COUNT** (taking precedence before ID-set). This test illustrates that the **manifest must be independent**: if expected_rows were derived from the raw table itself after DELETE, the missing row might go unnoticed.

### 6.17. Limitations of the SQL Example

- The raw table already has a **fixed row_no** and order_id NOT NULL. Production must add checks for invalid/null order_id, ingest framing, and duplicate source keys when data cannot yet be loaded into typed columns.
- Regex/CAST only illustrates one approved format. Numeric inputs with negative signs, locale separators, overflow values, NaN, or scientific notation require safe parsing and dedicated policies.
- Reference snapshots and manifests here are **literal fixtures**, not live production source-of-truth queries.
- PRIMARY KEY on reference tables prevents duplicate reference keys. When real raw reference data has duplicates, a dedicated DQ step is needed before building the clean reference.
- Latency metrics use **received_at−event_at** on UTC data, without yet accounting for clock skew or intermediate ingest/processing lag.
- The view outputs one primary reason. Production requires multi-rule audit and record-level provenance when multiple faults occur on one row.
- The SQL statements are hands-on examples and **do not publish data to consumers on their own**.


## 7. Java 17: Independent Test Oracle and Reproducible Assertions

In this Java example, **BigDecimal** is used for money, **Instant/Duration** for timestamps, **Pattern** for formatting, and oracle tables are declared **separately from the classification function**. No database or third-party library is needed to understand how to validate the fixture.

### 7.1. Complete Java 17 Program

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class DataQualityFixtureOracle {
    static final Pattern MONEY = Pattern.compile(
        "^[0-9]{1,8}(\\.[0-9]{1,2})?$");

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal MAX_AMOUNT =
        new BigDecimal("1000.00");

    record Raw(
        int rowNo,
        String orderId,
        String customerId,
        String amountText,
        String businessStatus,
        String currencyCode,
        Instant eventAt,
        Instant receivedAt
    ) {}

    record Ledger(
        String orderId,
        String expectedCustomerId,
        BigDecimal expectedAmount,
        boolean finalized
    ) {}

    record Customer(
        String customerId,
        boolean exists,
        boolean finalized
    ) {}

    record Audit(
        int rowNo,
        String orderId,
        String verdict,
        String reason
    ) {}

    static BigDecimal money(String text) {
        return text == null ? null : new BigDecimal(text);
    }

    static Raw raw(
            int rowNo,
            String orderId,
            String customerId,
            String amountText,
            String eventAt,
            String receivedAt) {
        return new Raw(
            rowNo,
            orderId,
            customerId,
            amountText,
            "PAID",
            "USD",
            Instant.parse(eventAt),
            Instant.parse(receivedAt));
    }

    static Ledger ledger(
            String orderId,
            String customerId,
            String expectedAmount,
            boolean finalized) {
        return new Ledger(
            orderId, customerId, money(expectedAmount), finalized);
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static String classify(
            Raw r,
            boolean duplicate,
            Map<String, Ledger> ledger,
            Map<String, Customer> registry) {

        if (duplicate) {
            return "FAIL_DUPLICATE_ORDER_ID";
        }
        if (r.customerId() == null
                || r.customerId().isBlank()) {
            return "FAIL_MISSING_CUSTOMER";
        }
        if (r.amountText() == null
                || r.amountText().isBlank()) {
            return "FAIL_MISSING_AMOUNT";
        }
        if (!MONEY.matcher(r.amountText()).matches()) {
            return "FAIL_AMOUNT_FORMAT";
        }

        // Parse ONLY AFTER format is validated.
        BigDecimal amount = money(r.amountText());
        if (amount.compareTo(ZERO) <= 0
                || amount.compareTo(MAX_AMOUNT) > 0) {
            return "FAIL_AMOUNT_RANGE";
        }
        if (!"PAID".equals(r.businessStatus())) {
            return "FAIL_BUSINESS_STATUS";
        }
        if (!"USD".equals(r.currencyCode())) {
            return "FAIL_CURRENCY";
        }

        Ledger reference = ledger.get(r.orderId());
        if (reference == null) {
            return "FAIL_LEDGER_REFERENCE_MISSING";
        }
        if (!reference.finalized()) {
            return "UNKNOWN_LEDGER_NOT_FINAL";
        }

        Customer c = registry.get(r.customerId());
        if (c == null || !c.finalized()) {
            return "UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL";
        }
        if (!c.exists()) {
            return "FAIL_CUSTOMER_NOT_FOUND";
        }
        if (!r.customerId().equals(
                reference.expectedCustomerId())) {
            return "FAIL_CUSTOMER_MISMATCH";
        }
        if (amount.compareTo(reference.expectedAmount()) != 0) {
            return "FAIL_AMOUNT_MISMATCH";
        }

        // Compare timestamps with nanosecond precision, no rounding.
        Duration lag = Duration.between(
            r.eventAt(), r.receivedAt());
        if (lag.isNegative()
                || lag.compareTo(Duration.ofSeconds(300)) > 0) {
            return "FAIL_EVENT_LATENCY";
        }
        return "PASS_VALID_ORDER";
    }

    static String verdictFor(String reason) {
        if (reason.startsWith("PASS_")) {
            return "PASS";
        }
        if (reason.startsWith("FAIL_")) {
            return "FAIL";
        }
        return "UNKNOWN";
    }

    public static void main(String[] args) {
        Instant asOf = Instant.parse(
            "2026-11-20T12:00:00Z");
        boolean sourceFinal = true;
        int expectedRows = 18;
        int expectedDistinctOrders = 18;

        List<Raw> raw = List.of(
            raw(1, "O101", "C01", "100.00",
                "2026-11-20T11:57:00Z",
                "2026-11-20T11:57:40Z"),
            raw(2, "O102", "C02", "0.01",
                "2026-11-20T11:54:00Z",
                "2026-11-20T11:58:00Z"),
            raw(3, "O103", "C03", "1000.00",
                "2026-11-20T11:50:00Z",
                "2026-11-20T11:55:00Z"),
            raw(4, "O104", "C04", "19.90",
                "2026-11-20T11:54:30Z",
                "2026-11-20T11:56:00Z"),
            raw(5, "O105", "C05", "200.00",
                "2026-11-20T11:55:00Z",
                "2026-11-20T11:58:00Z"),
            raw(6, "O106", "C06", "50.00",
                "2026-11-20T11:56:00Z",
                "2026-11-20T11:59:00Z"),
            raw(7, "O107", "C01", "15.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:50Z"),
            raw(8, "O108", "C02", "99.99",
                "2026-11-20T11:52:00Z",
                "2026-11-20T11:56:00Z"),
            raw(9, "O109", null, "12.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(10, "O110", "C03", null,
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(11, "O111", "C01", "12.345",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(12, "O112", "C04", "0.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(13, "O113", "C02", "75.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(14, "O101", "C01", "100.00",
                "2026-11-20T11:57:00Z",
                "2026-11-20T11:59:01Z"),
            raw(15, "O115", "C99", "22.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(16, "O116", "C05", "18.00",
                "2026-11-20T10:59:00Z",
                "2026-11-20T11:19:00Z"),
            raw(17, "O117", "C06", "44.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(18, "O118", "C07", "33.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z")
        );

        // Independent manifest: DO NOT derive from raw.
        Set<String> expectedOrderIds = Set.of(
            "O101", "O102", "O103", "O104", "O105",
            "O106", "O107", "O108", "O109", "O110",
            "O111", "O112", "O113", "O114", "O115",
            "O116", "O117", "O118"
        );

        List<Ledger> ledgerRows = List.of(
            ledger("O101", "C01", "100.00", true),
            ledger("O102", "C02", "0.01", true),
            ledger("O103", "C03", "1000.00", true),
            ledger("O104", "C04", "19.90", true),
            ledger("O105", "C05", "200.00", true),
            ledger("O106", "C06", "50.00", true),
            ledger("O107", "C01", "15.00", true),
            ledger("O108", "C02", "99.99", true),
            ledger("O109", "C03", "12.00", true),
            ledger("O110", "C03", "25.00", true),
            ledger("O111", "C01", "12.34", true),
            ledger("O112", "C04", "30.00", true),
            ledger("O113", "C02", "70.00", true),
            ledger("O114", "C04", "5.00", true),
            ledger("O115", "C99", "22.00", true),
            ledger("O116", "C05", "18.00", true),
            ledger("O117", "C06", null, false),
            ledger("O118", "C07", "33.00", true)
        );

        Map<String, Ledger> ledger = new HashMap<>();
        for (Ledger entry : ledgerRows) {
            check(ledger.putIfAbsent(
                entry.orderId(), entry) == null,
                "Duplicate ledger key");
        }

        List<Customer> registryRows = List.of(
            new Customer("C01", true, true),
            new Customer("C02", true, true),
            new Customer("C03", true, true),
            new Customer("C04", true, true),
            new Customer("C05", true, true),
            new Customer("C06", true, true),
            new Customer("C99", false, true),
            new Customer("C07", false, false)
        );

        Map<String, Customer> registry = new HashMap<>();
        for (Customer c : registryRows) {
            check(registry.putIfAbsent(
                c.customerId(), c) == null,
                "Duplicate customer registry key");
        }

        // Literal oracle: DO NOT call classify to generate expected.
        Map<Integer, String> expectedReasons = Map.ofEntries(
            Map.entry( 1, "PASS_VALID_ORDER"),
            Map.entry( 2, "PASS_VALID_ORDER"),
            Map.entry( 3, "PASS_VALID_ORDER"),
            Map.entry( 4, "PASS_VALID_ORDER"),
            Map.entry( 5, "PASS_VALID_ORDER"),
            Map.entry( 6, "PASS_VALID_ORDER"),
            Map.entry( 7, "PASS_VALID_ORDER"),
            Map.entry( 8, "PASS_VALID_ORDER"),
            Map.entry( 9, "FAIL_MISSING_CUSTOMER"),
            Map.entry(10, "FAIL_MISSING_AMOUNT"),
            Map.entry(11, "FAIL_AMOUNT_FORMAT"),
            Map.entry(12, "FAIL_AMOUNT_RANGE"),
            Map.entry(13, "FAIL_AMOUNT_MISMATCH"),
            Map.entry(14, "FAIL_DUPLICATE_ORDER_ID"),
            Map.entry(15, "FAIL_CUSTOMER_NOT_FOUND"),
            Map.entry(16, "FAIL_EVENT_LATENCY"),
            Map.entry(17, "UNKNOWN_LEDGER_NOT_FINAL"),
            Map.entry(18,
                "UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL")
        );

        List<Audit> audits = new ArrayList<>();
        Set<String> observedOrderIds = new HashSet<>();
        Set<Integer> observedRowNos = new HashSet<>();

        int passed = 0;
        int failed = 0;
        int unknown = 0;
        int mismatches = 0;
        BigDecimal passAmount = BigDecimal.ZERO;

        // Sort by confirmed intake order, not by
        // accidental iteration order of the in-memory list.
        List<Raw> ordered = new ArrayList<>(raw);
        ordered.sort(
            java.util.Comparator.comparingInt(Raw::rowNo));

        for (Raw row : ordered) {
            check(observedRowNos.add(row.rowNo()),
                "Duplicate row_no");

            check(!row.receivedAt().isAfter(asOf),
                "Fixture has future receive timestamp");

            // First appearance wins; row_no/iteration order fixed.
            boolean isDuplicate =
                !observedOrderIds.add(row.orderId());
            String reason = classify(
                row, isDuplicate, ledger, registry);
            String verdict = verdictFor(reason);

            audits.add(new Audit(
                row.rowNo(), row.orderId(), verdict, reason));

            if ("PASS".equals(verdict)) {
                passed++;
                passAmount = passAmount.add(
                    money(row.amountText()));
            } else if ("FAIL".equals(verdict)) {
                failed++;
            } else {
                unknown++;
            }

            String expectedReason =
                expectedReasons.get(row.rowNo());
            if (!reason.equals(expectedReason)) {
                mismatches++;
                System.out.printf(
                    "MISMATCH row=%d expected=%s actual=%s%n",
                    row.rowNo(), expectedReason, reason);
            }
            System.out.printf(
                Locale.ROOT,
                "R%02d %-4s %-43s order=%s%n",
                row.rowNo(), verdict, reason, row.orderId());
        }

        Set<String> missingExpectedIds =
            new HashSet<>(expectedOrderIds);
        missingExpectedIds.removeAll(observedOrderIds);

        Set<String> unexpectedIds =
            new HashSet<>(observedOrderIds);
        unexpectedIds.removeAll(expectedOrderIds);

        // Gate order matches the PostgreSQL example.
        String batchVerdict;
        if (!sourceFinal) {
            batchVerdict = "UNKNOWN_SOURCE_NOT_FINAL";
        } else if (raw.size() != expectedRows) {
            batchVerdict = "FAIL_SOURCE_ROW_COUNT";
        } else if (observedOrderIds.size()
                    != expectedDistinctOrders
                || !missingExpectedIds.isEmpty()
                || !unexpectedIds.isEmpty()) {
            batchVerdict = "FAIL_SOURCE_ID_SET";
        } else if (failed > 0) {
            batchVerdict = "FAIL_RECORD_VALIDATION";
        } else if (unknown > 0) {
            batchVerdict = "HOLD_UNKNOWN_DEPENDENCY";
        } else {
            batchVerdict = "PASS_RELEASE";
        }

        // Independent assertions must remain invariant across reruns.
        check(raw.size() == 18, "Observed rows");
        check(observedRowNos.equals(expectedReasons.keySet()),
            "Expected and observed row_no set");
        check(mismatches == 0, "Expected reason mismatch");
        check(audits.size() == 18, "Audit row coverage");

        check(passed == 8, "PASS count");
        check(failed == 8, "FAIL count");
        check(unknown == 2, "UNKNOWN count");
        check(passed + failed + unknown == 18,
            "Every row needs a verdict");
        check(passAmount.compareTo(
            new BigDecimal("1484.90")) == 0,
            "PASS candidate amount");

        check(observedOrderIds.size() == 17,
            "Distinct observed business IDs");
        check(missingExpectedIds.equals(Set.of("O114")),
            "Missing expected ID set");
        check(unexpectedIds.isEmpty(),
            "Unexpected IDs");
        check("FAIL_SOURCE_ID_SET".equals(batchVerdict),
            "Batch gate");

        System.out.println("ORACLE_MISMATCHES=" + mismatches);
        System.out.println("OBSERVED_ROWS=" + raw.size());
        System.out.println(
            "DISTINCT_ORDER_IDS=" + observedOrderIds.size());
        System.out.println(
            "MISSING_EXPECTED_IDS=" + missingExpectedIds);
        System.out.println(
            "PASS=" + passed + " FAIL=" + failed
            + " UNKNOWN=" + unknown);
        System.out.println(
            "PASS_CANDIDATE_AMOUNT_USD=" + passAmount);
        System.out.println("BATCH_VERDICT=" + batchVerdict);
        System.out.println("PUBLICATION_BLOCKED");
    }
}
~~~

### 7.2. Expected Output

Row-by-row output must be:

~~~text
R01 PASS PASS_VALID_ORDER
R02 PASS PASS_VALID_ORDER
R03 PASS PASS_VALID_ORDER
R04 PASS PASS_VALID_ORDER
R05 PASS PASS_VALID_ORDER
R06 PASS PASS_VALID_ORDER
R07 PASS PASS_VALID_ORDER
R08 PASS PASS_VALID_ORDER
R09 FAIL FAIL_MISSING_CUSTOMER
R10 FAIL FAIL_MISSING_AMOUNT
R11 FAIL FAIL_AMOUNT_FORMAT
R12 FAIL FAIL_AMOUNT_RANGE
R13 FAIL FAIL_AMOUNT_MISMATCH
R14 FAIL FAIL_DUPLICATE_ORDER_ID
R15 FAIL FAIL_CUSTOMER_NOT_FOUND
R16 FAIL FAIL_EVENT_LATENCY
R17 UNKNOWN UNKNOWN_LEDGER_NOT_FINAL
R18 UNKNOWN UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL
~~~

The program also prints order_id at the end of each line; this column is omitted above to focus on the oracle.

Final summary:

~~~text
ORACLE_MISMATCHES=0
OBSERVED_ROWS=18
DISTINCT_ORDER_IDS=17
MISSING_EXPECTED_IDS=[O114]
PASS=8 FAIL=8 UNKNOWN=2
PASS_CANDIDATE_AMOUNT_USD=1484.90
BATCH_VERDICT=FAIL_SOURCE_ID_SET
PUBLICATION_BLOCKED
~~~

**The set has one element O114**, so Java prints [O114]. Do not rely on HashSet iteration order to compare multi-element sets; use **Set.equals**.

### 7.3. Why Doesn't the Code Use double?

If money is compared with **double == double**, decimal numbers like 0.01 or 19.90 can yield wrong results due to binary representation. BigDecimal takes a **decimal string** and uses **compareTo** to compare business values.

Input format must be checked before parsing; a value "12.345" can be read by BigDecimal as 12.345 yet is still **invalid under the two-decimal-place contract**. Do not auto-round and grant a PASS, as doing so hides source defects.

### 7.4. Java Assumptions to Explicitly Document

- **row_no is the finalized intake order**; Java sorts by row_no before applying first-appearance-wins. Multithreaded production systems require a stable sequence source and database uniqueness rather than trusting HashMap/queue processing order.
- **Ledger and registry are only frozen fixtures**; if a source is not FINAL, the verdict must be UNKNOWN.
- **expectedReasons is declared literally**; if classify were used to generate expected, the test would no longer be independent.
- **asOf is a fixed timestamp**; do not use Instant.now() to change verdicts across runs.
- **PASS candidate amount** is not automatically published because the batch gate FAILs.
- **Primary reason code** is the result of precedence order; a complete audit system must record all rule violations.
- **The test is semantically runnable on JDK 17**, with no external dependencies. Compiler/runtime verification is part of technical testing in the deployment environment and does not replace business oracle approval.

## 8. Don't Stop at 18 Cases: How to Expand Coverage

### 8.1. Boundary-Value Analysis

Suppose amount is valid when **0 < amount ≤ 1000**, and latency is valid when **0 ≤ delay ≤ 300 seconds**.

| Boundary | Input | Expected |
|---|---|---|
| Amount below min | 0.00 | FAIL_AMOUNT_RANGE |
| Smallest amount at USD precision | 0.01 | PASS if ledger agrees |
| Amount near upper | 999.99 | PASS if ledger agrees |
| Amount at upper | 1000.00 | PASS |
| Amount above upper | 1000.01 | FAIL_AMOUNT_RANGE |
| Amount 3 decimal digits | 12.345 | FAIL_AMOUNT_FORMAT |
| Negative amount | -1.00 | FAIL_AMOUNT_FORMAT per fixture syntax policy |
| Negative latency | -1 s | FAIL_EVENT_LATENCY |
| Latency at min | 0 s | PASS |
| Latency near upper | 299 s | PASS |
| Latency at upper | 300 s | PASS |
| Latency above upper | 301 s | FAIL_EVENT_LATENCY |

**Expected PASS at a boundary** only holds if all other rules also pass. To test latency independently, keep amount/customer/ledger/remaining contract fields valid.

### 8.2. Equivalence Partitioning

Instead of generating thousands of random values, pick one representative per partition:

- Valid amount: 2-decimal-place number, positive and ≤1000.
- Invalid amount syntax: empty, "N/A", "12.345", "1,000.00" when commas are disallowed.
- Invalid amount domain: "0.00", "1000.01".
- Customer confirmed to exist: C01.
- Customer confirmed non-existent: C99.
- Customer not finalized: C07.
- Ledger FINAL accurate: O101.
- Ledger FINAL inaccurate: O113.
- Ledger not FINAL: O117.
- Unique ID: O102; duplicate: O101 on second row.
- Valid latency: 40/300 s; late: 1200 s.

Each partition should have an **expected verdict** and reason. If two inputs from the same partition behave differently, re-examine the policy and fixture setup.

### 8.3. Multi-Fault Testing

The baseline uses one primary cause per negative case. Afterward, test combinations such as:

~~~text
customer_id NULL + amount_text NULL
duplicate order_id + invalid amount
ledger not FINAL + invalid amount syntax
customer registry not FINAL + timeliness exceeding threshold
valid amount format + ledger mismatch + late delivery
~~~

The lesson's contract prioritizes **identity → completeness → format → range → maturity → reference → accuracy → timeliness**. Tests must assert that **primary_reason** follows precedence and **all_rule_results** preserves independent faults without turning UNKNOWN into PASS.

### 8.4. Testing State Transitions from Late-Arriving Dependencies

A row R17 can transition from UNKNOWN when the ledger is not FINAL to:

- PASS if the ledger finalizes and amount/customer match.
- FAIL_AMOUNT_MISMATCH if the ledger finalizes but expected differs from 44.00.
- FAIL_CUSTOMER_MISMATCH if the ledger finalizes a customer other than C06.

This must be performed on a **new versioned reference snapshot**, never silently mutating the expected results of an old run. For R18, a finalized customer registry can confirm C07 exists → PASS (if other conditions hold), or confirm non-existence → FAIL_CUSTOMER_NOT_FOUND.

### 8.5. Idempotent Replay Testing

If the same fixture is re-run with a **new run_id while source/ledger/rule snapshots remain unchanged**, expected verdicts must be **identical**. Writing results into audit tables requires proper identity/upsert handling, without multiplying accepted business effects.

If the system backfills finalized data to consumers, compare both **published snapshot version** and idempotency key; testing "identical SELECT results" alone does not guarantee notifications aren't resent or ledger entries aren't double-posted.


## 9. Organizing the Test Suite in Pipelines and CI

### 9.1. A Test Should Not Rely on a Single SELECT Query

Suggested testing flow:

~~~mermaid
flowchart TD
    A["Frozen raw fixture + source manifest"] --> B["Schema / parse / grain checks"]
    B --> C["Independent ledger and registry snapshots"]
    C --> D["Record rules: completeness/validity/accuracy/..."]
    D --> E["Expected-vs-actual oracle comparison"]
    E --> F["ID set + multiplicity + amount reconciliation"]
    F --> G["Batch release gate"]
    G --> H{"Assertions match expectations?"}
    H -->|Yes| I["CI TEST PASS - even when sample data FAILS"]
    H -->|No| J["CI TEST FAIL - block merge/release"]
    J --> K["Retain diff, input, rule version, logs"]
~~~

**Core rule:** For this fixture, the data release gate **must** return **FAIL_SOURCE_ID_SET**. A CI test returns **PASS** when it observes that exact outcome. If the pipeline unexpectedly publishes the batch, that is **a test failure that must block deployment**.

### 9.2. Supporting Test Layers

| Layer | Input | Assertions to Verify |
|---|---|---|
| **Parser/schema tests** | NULL, malformed strings, high precision, timestamps | No crash, classified as FAIL_FORMAT/MISSING |
| **Rule unit tests** | One row, one condition | Correct P/F/UNKNOWN and reason |
| **Reference integration tests** | Finalized or non-finalized ledger/customer snapshots | Never infer accuracy when source is not FINAL |
| **Population tests** | Manifest expected IDs + raw IDs | Detect missing O114 despite 18/18 rows |
| **Aggregation tests** | Clean candidate amounts + duplicate order | 1484.90 sums only the eight valid PASS orders |
| **Batch gate tests** | Manifest + row verdicts | FAIL_SOURCE_ID_SET, BLOCKED |
| **Mutation/metamorphic tests** | Shift boundaries, edit source, reorder intake | Oracle is fault-sensitive, invariant under benign transforms |
| **Replay/idempotency tests** | Re-run with same source/rule snapshot | Do not multiply business side effects |
| **End-to-end contract tests** | Pipeline from raw to staging/publish | Quarantine/pending exist, no FAIL leaks to consumers |

**Not every rule can be tested in a pure unit test.** For instance, uniqueness requires looking at at least two rows, manifest completeness requires an **independent expected set**, and accuracy requires a ledger/ground truth.

### 9.3. Criteria to Mark a Fixture Test as PASS

Minimum assertions:

1. **Input fully loaded:** 18 raw rows with row_no 1..18, no unexpected parse errors.
2. **Expected oracle complete:** exact 18 expected verdicts/reasons, no missing rows.
3. **Every row matches reason:** zero mismatches on verdict or reason.
4. **Summary counts match:** 8 PASS, 8 FAIL, 2 UNKNOWN.
5. **Source-set mismatch detected:** missing O114, duplicate O101/R14.
6. **Candidate amount matches:** 1484.90 USD and excludes FAIL/UNKNOWN.
7. **Batch verdict matches:** FAIL_SOURCE_ID_SET, publication=BLOCKED.
8. **Quarantine/pending preserved:** eight FAILs and two UNKNOWNs have reason/owner.
9. **Mutation sensitivity verified:** changing R03 from 300→301 seconds fails at least one oracle assertion.
10. **No out-of-scope side effects:** tests do not update production or publish data marked FAIL.

Lock these assertions into a **CI job that fails on mismatch**, rather than printing SELECT output to logs and still exiting 0.

### 9.4. Avoiding Brittle Snapshot Tests

If a test simply compares an entire JSON file emitted by the pipeline, object field order, processing timestamps, randomly generated IDs, or row ordering can fail the test despite correct logic. You should:

- Compare **semantic key sets and values**, not relying on orderings not guaranteed by the contract.
- For money, compare numerics after canonical decimal conversion, not string formatting unless format is explicitly required.
- For timestamps, compare UTC instants and inclusive/exclusive boundary rules.
- **Do not arbitrarily strip differentiating fields:** source ID, reason code, rule version, and status carry critical information.
- If output includes a generated run_id, separate **run metadata** from expected business results.
- For batch reports, store **numerator/denominator** and source scope rather than snapshotting only a rounded ratio.

### 9.5. Maintainable Test Data Structure

A complete fixture should have **four conceptually independent sections**:

~~~text
test-contract:
    schema version, grain, rules, thresholds, as_of

fixture-input:
    raw rows and source delivery metadata

fixture-oracle:
    expected per-row verdict/reason, expected ID set,
    expected summary and batch verdict

reference-evidence:
    ledger snapshot, customer registry snapshot,
    finalization/watermark evidence
~~~

In this lesson, they are presented directly in Markdown and SQL. In real systems they may reside in configuration sources or versioned files, but **never use the data processing code itself to generate expectations and treat them as an independent ground truth**.

### 9.6. Who Is Allowed to Update Expected Results?

A change control workflow:

- Developer identifies mismatch and verifies **whether actual is wrong or expected is outdated**.
- Data owner or contract owner approves the business semantics.
- When rules change, record **new rule_version, rationale, and affected cases**.
- Never bulk-update golden snapshots just to turn CI green.
- For financial data, reconcile against independent ledger sources before updating expected amounts.
- Re-run negative cases to ensure fixing one bug does not silently miss another.
- Keep an audit trail of old expectations during policy changes or backfills.

## 10. Measuring Test Suite Quality and Data Quality Separately

### 10.1. Two Metric Groups That Must Not Be Conflated

| Metric | Unit and Denominator | Fixture Expected | Interpretation |
|---|---|---|---|
| **DATA_STRICT_PASS_RATE** | PASS data rows / observed data rows | 8/18=44.44% | Sample data quality is intentionally low |
| **DATA_FAIL_RATE** | FAIL data rows / observed data rows | 8/18=44.44% | Intentional negative cases |
| **DATA_UNKNOWN_RATE** | UNKNOWN / observed data rows | 2/18=11.11% | Insufficient reference |
| **MANIFEST_ROW_COVERAGE** | 18 observed / 18 expected | 100% | Checks row count only, **prone to false PASS** |
| **MANIFEST_ID_COVERAGE** | 17 expected IDs present / 18 expected IDs | 94.44% | Catches missing O114 |
| **DUPLICATE_DELIVERY_COUNT** | Raw rows after first occurrence per key | 1 | R14 duplicates O101 |
| **ORACLE_ROW_MATCH_RATE** | Actual row verdicts/reasons matching oracle / expected row cases | 18/18=100% | **Test implementation quality** |
| **MUTATION_DETECTION_RATE** | Mutations caught by tests / executed mutations | Not measured in example | Test suite sensitivity |
| **BATCH_PUBLICATION_CORRECTNESS** | Gate matches expected policy | BLOCKED is correct | Verifies consumer protection |
| **CLEAN_CANDIDATE_AMOUNT** | USD at PASS row grain | 1484.90 | Not a FINAL total revenue source |
| **CI_TEST_PASS_RATE** | Passing software tests / executed tests | 100% if all assertions hold | Does not claim sample data is clean |

**Do not use the 44.44% data pass rate to conclude the test suite is poor.** A good negative dataset must contain bad data and accurately predict those defects.

### 10.2. Test Oracle Coverage Is More Than Row Count

A test suite with 100 happy-path cases has **many rows** but minimal semantic coverage. Maintain a coverage matrix:

- **Dimension coverage:** completeness/validity/accuracy/consistency/uniqueness/timeliness.
- **Rule coverage:** every mandatory rule has at least one PASS and one appropriate FAIL/UNKNOWN.
- **Boundary coverage:** min-1, min, max, max+1, and NULL/empty.
- **State coverage:** source FINAL vs NOT FINAL, reference exists vs missing vs pending.
- **Integration coverage:** JOIN/manifest/aggregate/publish.
- **Fault-handling coverage:** parse errors, dependency outages, replay, duplicates.
- **Version coverage:** current schema/rule version and still-supported versions.

**One case can cover multiple rules**, but to test individual causes, include isolated single-rule cases alongside multi-fault cases.

### 10.3. Determining Expected Population

Three quantities are commonly confused:

- **Raw rows observed:** 18, including one duplicate delivery.
- **Distinct business keys observed:** 17, which does not mean 17 valid orders.
- **Business keys expected from manifest:** 18, including the missing O114.

Hence:

\[
\mathrm{ExpectedKeyCoverage}=
\frac{\#(\mathrm{ExpectedIDs}\cap\mathrm{ObservedIDs})}
{\#\mathrm{ExpectedIDs}}=\frac{17}{18}
\]

and:

\[
\mathrm{ObservedRowCountRatio}=\frac{18}{18}=1
\]

The two ratios use **different denominators** and measure different properties. Key coverage cannot be replaced by row count ratio.

### 10.4. UNKNOWN Must Carry an SLA

An UNKNOWN record must retain:

~~~text
record_id / order_id
dependency_type (LEDGER / CUSTOMER_REFERENCE)
reference_snapshot_id / reference_final
as_of / source_cutoff / next_retry_at
unknown_reason / owner
expected_resolution_SLA
re_evaluation_run_id / supersedes_run_id
~~~

Dropping UNKNOWN from both numerator and denominator can make pass metrics look prettier, but **fails to reflect evaluation completeness**.

### 10.5. Do Not Implicitly Measure Accuracy Using the Input Itself

Suppose R13 has amount_text=75.00. Taking the batch mean/median as expected amount or comparing against a post-transform sum cannot prove an **individual order's discrepancy**. The finalized **ledger=70.00** is the basis in this lesson.

In real data, cases exist where no reliable ground truth is available. When so, shift the test objective (e.g., **plausibility, consistency, or anomaly detection**) and assign the corresponding verdict, **never presenting a heuristic as absolute accuracy verification**.

## 11. Monitoring, Handling Defective Records, and Investigating Regressions

### 11.1. Interpreting Primary Verdicts by Processing Step

| Record(s) | Status | Processing Flow |
|---|---|---|
| R01–R08 | PASS | Clean candidates in staging |
| R09–R10 | FAIL completeness | Quarantine, request source to populate required fields |
| R11 | FAIL amount syntax | Quarantine, do not auto-round 12.345 |
| R12 | FAIL amount domain | Quarantine, do not auto-convert 0.00 to 0.01 |
| R13 | FAIL accuracy | Check ledger 70.00 and source payload 75.00 |
| R14 | FAIL duplicate identity | Log duplicate evidence, do not count O101 twice |
| R15 | FAIL referential consistency | Verify finalized C99 source and mapping |
| R16 | FAIL timeliness | Investigate 1200-second source/network/queue lag |
| R17 | UNKNOWN ledger not final | Pending; retry once ledger finalizes |
| R18 | UNKNOWN customer not final | Pending; retry once registry finalizes |
| **O114** | Expected key absent | Source completeness incident, no row exists to quarantine |

**O114 has no record in the input**, so a table storing only row-level failures **cannot capture O114 on its own**. A dedicated **manifest gap table** and owner are required for backfill.

### 11.2. Runbook When a Passing Test Suddenly Fails

1. Confirm **input/snapshot/rule_version/as_of** truly match the baseline.
2. Inspect **mismatches by row_no, expected reason, and actual reason**, not just aggregate numbers.
3. Check whether reference sources changed or are not yet FINAL.
4. Identify which code deployment altered parsers/regex, JOINs, or time thresholds.
5. If only inconsequential formatting changed, normalize **per contract rules** and re-compare semantic output.
6. If the business contract changed, obtain approval and publish a new golden dataset version.
7. If the implementation is buggy, fix the code and re-run positive, negative, and mutation tests.
8. If faulty output was already published, **block downstream batches, reconcile consumers, and issue a revision**.
9. Record incident ID, owner, linked PR/build, run snapshot, and post-remediation result.

A red test does not automatically mean expected results need updating. Conversely, a green test achieved by **lowering rule severity** or deleting negative cases can represent a regression in testing capability.

### 11.3. Handling False Positives and False Negatives

| Scenario | Definition in Test Suite | Investigation Approach |
|---|---|---|
| **False PASS** | Actual PASS when expected FAIL/UNKNOWN | Dropped rule, wrong default, mock reference |
| **False FAIL** | Actual FAIL when expected PASS | Parser/threshold/timezone/over-strict policy |
| **False UNKNOWN** | Actual UNKNOWN when expected PASS/FAIL has sufficient evidence | Faulty reference lookup or maturity flag |
| **False certainty** | Actual PASS/FAIL when expected UNKNOWN | Pipeline guessed on an unfinalized source |
| **Wrong reason** | Actual verdict matches but reason differs from expected | Precedence or mapping bug |
| **Silent row loss** | Actual missing result for an expected row | JOIN/filter/UNNEST dropped the record |
| **Aggregate-only false pass** | PASS/FAIL totals match but row IDs are wrong | Requires per-ID FULL JOIN oracle |
| **Publication leak** | Batch has FAIL/UNKNOWN yet consumers receive a FINAL snapshot | Faulty gate or atomic publication |

Measure the **count of wrong reasons**, not merely binary actual PASS vs. expected PASS.

### 11.4. Recording Reproducible Audit Trails

A single run needs to record:

~~~text
test_run_id / build_id / code_commit
fixture_id / fixture_version
input_snapshot_id / input_checksum
manifest_snapshot_id / expected_id_set_version
ledger_snapshot_id / customer_registry_snapshot_id
rule_id / rule_version / schema_version
evaluation_as_of / timezone / cutoff
row_no / business_id / primary_verdict / all_rule_results
expected_verdict / expected_reason
actual_verdict / actual_reason / mismatch_type
expected_rows / observed_rows / expected_ids / observed_ids
missing_expected_ids / unexpected_ids / duplicate_ids
pass_count / fail_count / unknown_count / pass_amount
batch_expected_verdict / batch_actual_verdict
quarantine_ref / pending_dependency_ref / owner / SLA
publication_state / replay_run_id / supersedes_run_id
~~~

Do not place PII or sensitive business payloads directly into CI logs. Use **synthetic fixtures** and controlled pointers/hashes when raw references are needed.

### 11.5. Avoiding Unstable Sample Data

- Do not take random production samples and call them ground truth without attaching snapshots and approvals.
- Do not use wall-clock time for regressions requiring deterministic results.
- Do not rely on row ordering without ORDER BY or a trustworthy input sequence.
- Do not use double floating-point numbers in finance when tests compare exact amounts.
- Do not query a **live updating reference source** without pinning version/as_of.
- Never let a test overwrite expected outputs whenever actual changes.
- Do not share verbatim personal data in fixtures when synthetic data can be generated.
- Do not delete FAIL rows from input when calculating pass rates; doing so turns the test into happy-path-only.

### 11.6. Halting Publication Differs from Halting All Diagnostics

For batch **DQ-FIXTURE-001**, the pipeline may proceed to **store raw data, compute metrics, write clean candidates, quarantine failures, and investigate O114**, yet it **must not publish the whole batch labeled as FINAL**.

Allowing a **partial dataset** requires a dedicated contract specifying scope, coverage, omitted ID list, and a PROVISIONAL label; one cannot take 8 PASS rows and present them as 18 clean orders.


## 12. Exercises on Fixture Design and Interpreting Oracle Results

### Exercise 1 — Distinguishing Defective Data from Failing Tests

A fixture has 8 rows whose expected verdict is FAIL. When the system returns all 8 exact reason codes, should this be called **test suite PASS** or **test suite FAIL**? Explain why the two status layers differ.

### Exercise 2 — Errors Masked by Row Count

The manifest contains 18 order IDs O101–O118. Raw has 18 rows, but O101 appears twice and O114 is absent. Compute raw row ratio, distinct order ID coverage, duplicate extra rows, and missing expected IDs.

### Exercise 3 — Designing Per-Row Expectations

Why is asserting only **PASS=8, FAIL=8, UNKNOWN=2** insufficient? Give an example where all three totals stay unchanged despite misclassifying a row.

### Exercise 4 — Lower/Upper Boundaries

R02 has amount=0.01, and R03 has amount=1000.00 and latency=300 s. With amount range 0 < x ≤ 1000 and delay 0–300 s, do these two records violate boundary rules? Which rules must still pass for the entire record to PASS?

### Exercise 5 — Difference Between Format and Domain

R11 has amount_text=12.345, and R12 has amount_text=0.00. Which record is FAIL_AMOUNT_FORMAT and which is FAIL_AMOUNT_RANGE? Why shouldn't a single "invalid amount" code be used for both?

### Exercise 6 — Accuracy Requires an Independent Source

R13 has customer C02, amount_text=75.00. The ledger confirms expected amount=70.00 and is FINAL. Input passes syntax and range; what are the correct verdict and reason? If the ledger were not FINAL, how should it be handled?

### Exercise 7 — Distinguishing FAIL from UNKNOWN by Reference Source

R15 uses C99 and the FINAL registry confirms it does not exist. R18 uses C07, but the registry is not FINAL. Why must these two records not both receive FAIL_CUSTOMER_NOT_FOUND?

### Exercise 8 — Unfinalized Ledger

R17 has amount_text=44.00, valid in syntax and range. The ledger for O117 is not FINAL and has no reliable expected amount. Can R17's amount accuracy be called PASS? What is the right verdict?

### Exercise 9 — Uniqueness Constraints by Grain

R14 is the second delivery of O101, with a different row_no but identical order_id and amount. Why does PRIMARY KEY(row_no) alone fail to prevent duplicate business orders? If UNIQUE(order_id) were placed directly on the raw table, what kind of evidence would be lost?

### Exercise 10 — Summing Money and Grain Level

Calculate the total amount of the eight PASSes R01–R08. Can this sum be used as the revenue of the entire 18-order batch? Why or why not?

### Exercise 11 — Computing Four Ratios

With 18 rows, PASS=8, FAIL=8, UNKNOWN=2, calculate strict pass rate, confirmed fail rate, unknown rate, and held rate. If calculated only over the 16 concluded records, what is the verified-only pass rate?

### Exercise 12 — Oracles Must Be Independent

A developer writes **expected_reason = classify(raw)** and compares it with **actual_reason = classify(raw)**. The test returns a 100% match. Why does this test fail to prove the implementation is correct? Describe a better way to build expectations.

### Exercise 13 — FULL JOIN and Missing Rows

Why does comparing expected_row_results against actual require FULL JOIN instead of INNER JOIN? If the pipeline fails to emit a result for R10, which JOIN type could make that bug vanish from view?

### Exercise 14 — Latency Equal to the Threshold

R03 has latency=300 s and PASSes. When intentionally modifying received_at to event_at+301 s, what should the actual reason change to? Why must the baseline oracle report a mismatch before ROLLBACK?

### Exercise 15 — Mutation "Fixing" Input to Valid

R13 originally has amount=75.00 (FAIL_AMOUNT_MISMATCH). Inside a transaction, update amount_text=70.00. What should the actual verdict be then, and what must the fixed initial oracle detect? Does the mutation test succeed when it reports PASS or mismatch?

### Exercise 16 — Testing Missing Timestamps

A mutation sends event_at=NULL or an unparseable timestamp string. The fixture's dq_raw_orders table currently enforces NOT NULL on event_at, so at which layer would the error be blocked? What raw layer needs to be added to accurately test timestamp parse errors in production?

### Exercise 17 — Missing Manifest Source Row

Delete R18 inside a transaction. Raw count drops from 18 to 17, while expected manifest stays 18. What is the primary batch verdict under the designed gate order? Why must expected_rows remain independent?

### Exercise 18 — A Row with Multiple Errors

A row has a duplicate order_id, amount_text="N/A", and a non-FINAL registry. Under the current precedence order, what is the primary reason? Should the remaining two issues be ignored in the audit?

### Exercise 19 — Threshold Changes and Versioning

A business team increases allowed latency from 300 to 600 seconds. Which expected cases might change? Should the old golden dataset be edited in place to keep CI green?

### Exercise 20 — Risks of Wall-Clock Time

A test uses now() to evaluate delay. Today it PASSes, next week it FAILs even though the fixture hasn't changed. State the cause and how to design tests so identical input/contract always yields identical results.

### Exercise 21 — Unstable Source Ordering

Two workers receive R01 and R14 in different orders. If "first arrival" is chosen based on execution order, how could the outcome change? What data do the SQL/Java examples use to protect determinism?

### Exercise 22 — References Finalized After Baseline Test

One day later, the registry confirms C07 exists; the O117 ledger finalizes amount=44.00 and customer=C06. What can R17/R18 change to in a new evaluation run? What metadata must be kept so the UNKNOWN history is not lost?

### Exercise 23 — Publication Control

A batch has 8/18 PASS candidates, missing expected O114, and 8 FAIL + 2 UNKNOWN. Can a FINAL report containing only the 8 PASS rows be published? Contrast clean staging records with a fully audited dataset.

### Exercise 24 — Designing a New Test Contract

Write a test contract for a **shipment_events** table with grain one event_id, expected manifest, time window, delivered status, tracking number, event duplicates, recipient, and an independent reconciliation source. Create at least six test cases including PASS, FAIL, and UNKNOWN.

### Exercise 25 — Test Coverage and Mutation Score

One suite has 100 happy-path rows and no negative cases. Another suite has 20 cases covering every rule, boundary, UNKNOWN, and manifest gap. Which suite is more reliable? How is mutation detection rate calculated?

### Exercise 26 — Test Reporting Requirements

Outline the output of a CI fixture run: build/commit info, source/ledger snapshots, expected/actual per-row, oracle mismatch count, P/F/UNKNOWN summary, manifest gap, expected vs. actual batch verdict, and post-failure actions.

### Answers and Explanations

1. **Test suite PASS** when actual results match expected results, even if 8 data records in the fixture have expected FAIL. Data PASS/FAIL differs from software assertion PASS/FAIL.
2. Raw row ratio=**18/18=100%**; distinct expected key coverage=**17/18≈94.44%**; there is **1 duplicate extra row (R14)** and **1 missing expected ID (O114)**.
3. Insufficient because R09 could wrongly PASS while R01 wrongly FAILs: totals still remain 8/8/2. You must **compare expected/actual per row_no and reason code**.
4. Both boundaries **PASS on amount/latency rules**; they still must pass required fields, format, uniqueness, registry, ledger accuracy, PAID status, and USD currency.
5. R11=**FAIL_AMOUNT_FORMAT** (three decimal places). R12=**FAIL_AMOUNT_RANGE** (0.00 is syntactically valid but non-positive). Separate reasons distinguish parser fixes from business rule fixes.
6. R13=**FAIL_AMOUNT_MISMATCH** because 75.00 differs from ledger 70.00. If the ledger is not FINAL, **UNKNOWN_LEDGER_NOT_FINAL** is needed before deciding accuracy.
7. C99 has FINAL evidence of non-existence → **FAIL_CUSTOMER_NOT_FOUND**. C07 is not finalized → **UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL**, cannot assume non-existence.
8. **No.** R17=**UNKNOWN_LEDGER_NOT_FINAL**; a well-formatted amount does not prove accuracy when the authoritative source is unfinalized.
9. row_no is only **delivery identity**, whereas order_id is **business identity**. Placing UNIQUE(order_id) on raw may reject duplicate rows directly without preserving evidence/duplicate counts and provenance.
10. **1484.90 USD**. This is the sum of eight PASS candidates, not verified revenue for 18 orders because there are a missing ID, FAILs, and UNKNOWNs.
11. Strict pass=**8/18≈44.44%**, fail=**8/18≈44.44%**, unknown=**2/18≈11.11%**, held=**10/18≈55.56%**; verified-only pass=**8/16=50%**.
12. Expected and actual calling the same buggy function will always match. You need a **literal/ledger independent oracle, business approval, and mutation testing**.
13. FULL JOIN catches **expected-only** and **actual-only** rows. INNER JOIN can drop R10 if actual produces no result, hiding missing-row bugs.
14. 301 s exceeds threshold → **FAIL_EVENT_LATENCY**. The baseline oracle still expects PASS_VALID_ORDER; the mismatch proves boundary sensitivity, then rollback restores baseline.
15. R13 temporarily becomes **PASS_VALID_ORDER**; the original oracle still expects FAIL_AMOUNT_MISMATCH, so the test must **report a mismatch**. This is a successful mutation test.
16. The current typed table blocks at **DDL/ingest constraints**; to test parser errors, you need raw text staging with event_at_text, parse-safe validation, and FAIL_INVALID_TIMESTAMP/FAIL_MISSING_TIMESTAMP reasons before casting.
17. **FAIL_SOURCE_ROW_COUNT**, because source count is checked before ID-set. If expected_rows were derived from raw after DELETE, the check could falsely report 17/17 passed.
18. Primary reason by policy is **FAIL_DUPLICATE_ORDER_ID**. Amount format and reference maturity must still be stored as independent rule results to avoid hiding defects.
19. Cases in **301–600 s** may switch from FAIL to PASS if other rules hold; R16=1200 s remains FAIL. A new version and change approval are needed rather than silently editing the old golden baseline.
20. now() makes expectations depend on runtime, creating **flaky** tests. Freeze event_at, received_at, and evaluation_as_of, and specify rule version and timezone.
21. If "first copy" depends on whichever thread a CPU runs first, R14 can accidentally beat R01. SQL uses **row_no ORDER BY**, Java **sorts row_no**, and production needs a durable source sequence and uniqueness constraint.
22. Once ledger/registry finalize as expected, R17 and R18 can **PASS** in a new evaluation run; keep old run_id, snapshot IDs, source maturity, as_of, reason, and supersedes link.
23. **Cannot be published as FINAL** under the current contract. Eight PASSes are **staging clean candidates**. If partial output is allowed, a separate product contract with coverage, omitted IDs, and PROVISIONAL label is required.
24. A good answer specifies grain=(source,event_id), expected ID manifest, tracking status transitions, delivered_at lag, tracking_id validity, recipient reference finalization, and an independent delivery proof source. Include at least PASS normal, FAIL missing tracking, FAIL duplicate event, FAIL invalid transition, FAIL late, UNKNOWN proof not final.
25. **Semantic coverage and mutation detection** matter more than raw row count. Mutation detection rate = **mutants caught by assertions / meaningful mutants executed**, documenting mutation types and exclusions.
26. Reports need **build/commit, fixture/version, source/ledger/registry snapshots, rule version, as_of, expected/actual per row, mismatches, 8/8/2, 17/18 IDs, missing O114, 1484.90 USD clean candidates, batch verdict FAIL_SOURCE_ID_SET, publication blocked**, plus owner and triage link.

## 13. Checklist for Designing a Sample Dataset with Clear Expected Results

- [ ] Define **test topic, business consumer, and data risks** to test.
- [ ] Define **grain of input, business ID, reference, and output**.
- [ ] Specify **rule_id/version, schema_version, timezone, and as_of**.
- [ ] Maintain an **independent manifest/expected population**, never derived from filtered raw data.
- [ ] Include **ground truth for accuracy** or explicitly state when verification is not yet possible.
- [ ] Capture source/reference **FINAL/PROVISIONAL**, cutoff, and UNKNOWN policy.
- [ ] Include **happy paths**, not only defective records.
- [ ] Include **negative cases** for required fields, format, domain, and consistency.
- [ ] Include low/high, inclusive/exclusive, and near-boundary **boundaries**.
- [ ] Include offsetting **duplicate keys and missing IDs** to catch count-only false PASSes.
- [ ] Include **late events** and frozen timestamps so tests do not depend on execution time.
- [ ] Include **UNKNOWN cases** due to unfinalized ledgers/references.
- [ ] Never use the algorithm under test to auto-generate expected verdicts.
- [ ] Define **expected verdict + reason per row**, not merely total counts.
- [ ] Lock **expected summary and batch gate verdict** upfront.
- [ ] Verify **PASS+FAIL+UNKNOWN = raw expected/observed population**.
- [ ] Verify **set membership, multiplicity, and amount aggregation** alongside COUNT(*).
- [ ] Retain **all_rule_results** when a row has multiple causes; primary reason follows contract.
- [ ] Assign **quarantine, pending dependency, owner, and SLA** for non-passing rows.
- [ ] Run **SQL/Java tests on the same fixture**, using consistent decimal/time semantics.
- [ ] Have **failing assertions**: per-row mismatch, count mismatch, and publication leak must turn CI red.
- [ ] Have **mutation tests** proving assertions catch boundary and accuracy changes.
- [ ] Have **metamorphic tests**: irrelevant transformations do not alter verdicts.
- [ ] Have **replay/idempotency** so reruns do not multiply business side effects.
- [ ] Use **synthetic data** and protect sensitive information in fixtures/logs.
- [ ] When policies change, require **review, version, changelog, and regression** for expectations.
- [ ] Never **publish clean candidates as final** while the batch gate has FAIL/UNKNOWN.
- [ ] Confirm the test suite covers all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

**Conclusion:** A valuable sample dataset is not a dataset filled solely with valid rows, but a **clear verification contract**: knowing in advance which cases must PASS, FAIL, or be UNKNOWN; using **independent authoritative sources**, checking **grain, ID set, measures, and timestamps**, comparing expected vs. actual row by row, and intentionally introducing faults to prove the suite is sufficiently sensitive. When combined with a batch publication gate, quarantine, and source/rule version history, **DATA_QUALITY** can use SQL/Java to detect real anomalies without confusing defective test data for bugs in the test itself.