# Regression Testing and Performance Evaluation of the Validator Suite

## Learning Objectives

In the **Integrated Practice** chapter of the **DATA_QUALITY** service, a single change to the validator suite can alter data quality evaluation outcomes or slow down the pipeline enough to violate SLAs—even when all existing unit tests remain "green." This lesson builds an end-to-end practice on **regression correctness**, **differential testing**, **golden datasets**, **benchmarking**, and **evidence-backed release decisions** using PostgreSQL and Java 17. The quality scope spans all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—not merely format validation.

After this lesson, learners can:

1. Define baseline v1, candidate v2, rule contracts, source/reference snapshots, and target denominators to verify.
2. Distinguish **regression tests**, **differential tests**, **performance tests**, **soak/load tests**, and **rollout decisions**.
3. Use **48 logical events and 9 rules** to produce **432 outcomes per version** and **864 outcomes across both versions** without losing UNKNOWN or NOT_APPLICABLE states.
4. Verify the intentional business change in Q03 for SALE/REFUND operations: **6 expected changes match**, with zero unexpected changes across Q01, Q02, and Q04–Q09.
5. Understand why **identical PASS/VIOLATION totals between v1 and v2 can still mask per-record outcome shifts**, making totals-only checks insufficient.
6. Design immutable golden signatures and an explicit allowlist for approved deltas rather than silently "updating expected" to turn tests green.
7. Evaluate Q01 completeness, Q02 validity, Q03 accuracy/domain, Q04 validity, Q05 consistency, Q06 uniqueness, Q07 timeliness, Q08 referential integrity, and Q09 ledger accuracy.
8. Write SQL for fixture setup, two-version evaluation, per-event×rule assertions, invariants, per-batch/source stats, and population reconciliation.
9. Write Java 17 to compare golden vectors, strict-vs-cached evaluation equivalence, deterministic expanded load, and warmed-up benchmarks.
10. Measure p50/p95, throughput, CPU/heap/GC/DB buffers, and distinguish actual measurements from illustrative SLO thresholds.
11. Detect benchmark noise caused by JIT, warm caches, shifting test populations, SQL plans/casts, source skew, and garbage collection.
12. Design release gates covering **mandatory PASS** correctness, reference finality/coverage, error budgets, cost/SLO, approvals, and rollback.

## 1. The Problem: A Functionally Correct Fix Can Still Cause an Incident

Suppose a system validates transaction `amount_text`. Legacy version `v1` flags **every negative amount** as invalid. The business confirms support is needed for `REFUND` transactions: REFUND amounts **must be negative**, while `SALE` amounts must be **non-negative**. Candidate `v2` fixes the logic per contract, and engineering also proposes optimizing decimal parsing to cut evaluation time.

Risk cuts in both directions:

- Running only **total violation count tests** lets v1 and v2 show identical totals while flagging different events.
- Running only **functional tests** can miss an implementation that re-parses JSON/decimals repeatedly and spikes p99 latency.
- Measuring only **benchmarks** can reward code that runs faster by skipping Q05/Q08/Q09 or dropping unparseable records—pretty numbers, wrong quality.
- Using the same function to compute both "golden expected" and actual outputs lets a bug in that helper pass both sides.
- Preparing test inputs poorly—counting physical retries as logical events or comparing different snapshots—produces false regressions.
- Enabling immediate blocking straight from test results can cause real operational impact when PENDING references and duplicate business keys exist before approval.

**Principle:** *correctness/coverage is a prerequisite; performance gains must never be bought by corrupting data semantics*. A faster validator that silently drops 13 incomparable states is not an improvement.

### 1.1. Separating Four Kinds of Evidence

| Evidence | Answers | Cannot Alone Conclude |
|---|---|---|
| Golden per-event×rule | Does the candidate emit the right disposition per policy? | Does the policy cover all real business scenarios? |
| Differential v1→v2 | Which changes are permitted? | Have all changes been approved by the business owner? |
| Population/source reconciliation | Were any records or rule outcomes lost or duplicated? | Accuracy of reference snapshots |
| Benchmark/SLI | Execution cost and latency under what conditions? | Whether the rule is safe to enforce in production |

### 1.2. Three Dimensions of Change Must Be Separated

- **Policy semantics:** `v1` vs `v2`; only Q03 changes under the approved specification.
- **Execution profile:** `NAIVE` re-parses per rule vs `CACHED` parses once per event; within the **same policy version**, outcomes must be strictly identical.
- **Environment:** host hardware, SQL query plan, JDK/JIT, data source, concurrency, reference cache, and GC flags; control these before comparing timings.

Never label NAIVE/CACHED as v1/v2 policy, to avoid confusing an **intentional logic change** with an **output-preserving algorithmic optimization**.

## 2. Quality Contract of the Validator Suite

### 2.1. Grain and Authoritative Inputs

Each source event has a unique `event_id` E001–E048 belonging to one of three batches. `order_id` is a **business key** that may be missing or duplicated; `event_id` never substitutes for business-order uniqueness. Timestamps are expressed in relative minutes from **2026-12-01T00:00:00Z** to avoid system timezone dependencies in the fixture.

| Field | Meaning |
|---|---|
| `event_id` | Synthetic logical event/revision ID (unique) |
| `batch_id,source_system` | B01 WEB, B02 POS, B03 PARTNER; 16 events per source |
| `order_id` | Business order key, nullable/duplicatable |
| `transaction_kind` | SALE or REFUND, authoritative context for Q03 |
| `amount_text` | Raw decimal text, untrimmed/unrounded prior to validation |
| `ledger_amount_text` | Raw ledger amount text at the same transaction grain |
| `currency,ledger_currency` | Source and reference currencies |
| `customer_id,customer_ref_exists` | Customer key and synthetic lookup result |
| `reference_state` | FINAL/PENDING for ledger/customer reference snapshot |
| `event_minute,received_minute` | Relative minutes, used to measure lag |

**Pedagogical assumption:** `customer_ref_exists` and `ledger_amount_text` represent outputs from a frozen lookup snapshot in this exercise; **never** treat a self-reported producer flag as authoritative in production. A window may be FINAL while reference accuracy remains unproven without source manifests, as-of joins, owners, and audit trails.

### 2.2. Nine Rules and Quality Dimensions

| ID | Dim | Contract | When Evidence Is Insufficient |
|---|---|---|---|
| Q01 | Completeness | `order_id` is non-NULL | NULL → VIOLATION |
| Q02 | Validity | `amount_text` strict ASCII decimal, exact scale 2 | Malformed → VIOLATION |
| Q03 | Business accuracy | v1: forbid negative amount; v2: SALE≥0, REFUND<0 | Invalid amount → NOT_APPLICABLE_BAD_AMOUNT |
| Q04 | Validity | `currency` in USD/EUR | Outside set → VIOLATION |
| Q05 | Consistency | `currency=ledger_currency` | Reference PENDING → UNKNOWN_REFERENCE |
| Q06 | Uniqueness | `order_id` appears exactly once in frozen population | NULL → NOT_APPLICABLE_MISSING_KEY |
| Q07 | Timeliness | 0≤received−event≤60 minutes | Negative lag → UNKNOWN_CLOCK_SKEW |
| Q08 | Referential | Non-null customer exists in FINAL reference | NULL → NOT_APPLICABLE_MISSING_KEY; PENDING → UNKNOWN_REFERENCE |
| Q09 | Accuracy | Source amount = ledger amount, exact NUMERIC scale 2 | PENDING → UNKNOWN_REFERENCE; bad amount → NOT_APPLICABLE_BAD_AMOUNT |

**Thresholds are illustrative**, not real production policy. Q06 counts duplicates by `order_id` across the **entire frozen population**. In real multi-tenant / multi-revision systems, you must scope by tenant/business identity, revision, event status, and active window; never use this exercise's fixture to block production data.

### 2.3. Statuses That Must Be Distinguished

| Status | Meaning | Treated as PASS? |
|---|---|---|
| `PASS` | Satisfies rule condition within comparable scope | Yes, for this rule only |
| `VIOLATION` | Confirmed rule contract breach on eligible input | No |
| `UNKNOWN_REFERENCE` | Reference not yet FINAL at cutoff | No |
| `UNKNOWN_CLOCK_SKEW` | Received before event time, timestamp investigation needed | No |
| `NOT_APPLICABLE_BAD_AMOUNT` | Q03/Q09 cannot compare due to invalid decimal | No |
| `NOT_APPLICABLE_MISSING_KEY` | Q06/Q08 cannot compare due to NULL key | No |
| `EVALUATOR_ERROR` | Technical failure unable to produce a disposition | No, separate error SLI |

The fixture contains no EVALUATOR_ERROR; add fault injection during regression to verify coverage is never silently lost.

### 2.4. Approved Changes Are Confined to Q03

| Case | v1 (legacy bug) | v2 (new contract) | Event Count |
|---|---|---|---:|
| Negative REFUND amount | VIOLATION | PASS | 3 |
| Positive REFUND amount | PASS | VIOLATION | 3 |
| Negative SALE amount | VIOLATION | VIOLATION | 3 |
| Invalid amount | NOT_APPLICABLE_BAD_AMOUNT | Unchanged | 4 |
| Rules Q01/Q02/Q04..Q09 | Unchanged | Unchanged | All |

The allowlist has exactly six *event×rule* pairs: E010/Q03, E011/Q03, E026/Q03, E027/Q03, E042/Q03, and E043/Q03. Every transition must match both **before and after**, not merely the count 6.

## 3. Practice Dataset: 48 Logical Events

### 3.1. Intentional Cases Planted in the Fixture

| Group | Events | Golden Behavior |
|---|---|---|
| `order_id=NULL` | E013 | Q01 VIOLATION, Q06 NOT_APPLICABLE_MISSING_KEY |
| Invalid raw amount | E004,E020,E036,E047 | Q02 VIOLATION, Q03/Q09 NOT_APPLICABLE_BAD_AMOUNT (unless reference PENDING; no overlap in fixture) |
| Negative SALE | E006,E022,E038 | Q03 VIOLATION in both versions |
| Negative REFUND | E010,E026,E042 | Q03 v1 VIOLATION → v2 PASS |
| Positive REFUND | E011,E027,E043 | Q03 v1 PASS → v2 VIOLATION |
| Unsupported currency | E008,E024,E040 | Q04 VIOLATION |
| Currency mismatch when FINAL | E009,E025,E041 | Q05 VIOLATION |
| Currency mismatch but PENDING | E048 | Q05 UNKNOWN_REFERENCE |
| Duplicate order key | E037 and E039 both `O037` | Q06 VIOLATION on **both** |
| Arrival lag>60 | E012,E028,E044,E046 | Q07 VIOLATION |
| Arrival before event | E030 | Q07 UNKNOWN_CLOCK_SKEW |
| NULL customer key | E014,E031,E045 | Q08 NOT_APPLICABLE_MISSING_KEY |
| Missing customer ref when FINAL | E015,E029,E046 | Q08 VIOLATION |
| PENDING reference | E016,E032,E043,E048 | Q05/Q08/Q09 UNKNOWN_REFERENCE (per applicability) |
| Amount differs from ledger when FINAL | E005,E021,E037,E045 | Q09 VIOLATION |
| Invalid ledger amount | E035 `NaN` | Q09 NOT_APPLICABLE_BAD_AMOUNT |

E043 is both a **positive REFUND** and **reference PENDING**. Q03 still evaluates based on `amount_text` and `transaction_kind`, while Q05/Q08/Q09 return UNKNOWN_REFERENCE. This demonstrates why rules must not collapse into a single event-level PASS/FAIL.

### 3.2. Source Table: Complete 48 Records

The symbol `␠` marks a single leading space in E047's `amount_text`; SQL and Java keep actual raw whitespace. Letters T/F in `CustRef` represent the synthetic Boolean lookup; `Lag` = received−event (minutes).

| Event | Source | Order | Kind | Amount raw | Ledger raw | CCY/Ledger | Customer | CustRef | Ref | Lag |
|---|---|---|---|---|---|---|---|---|---|---:|
| E001 | WEB | O001 | SALE | `101.00` | `101.00` | USD/USD | C001 | T | FINAL | 8 |
| E002 | WEB | O002 | SALE | `102.00` | `102.00` | USD/USD | C002 | T | FINAL | 11 |
| E003 | WEB | O003 | SALE | `103.00` | `103.00` | USD/USD | C003 | T | FINAL | 14 |
| E004 | WEB | O004 | SALE | `oops` | `oops` | USD/USD | C004 | T | FINAL | 17 |
| E005 | WEB | O005 | SALE | `105.00` | `106.00` | USD/USD | C005 | T | FINAL | 20 |
| E006 | WEB | O006 | SALE | `-8.00` | `-8.00` | USD/USD | C006 | T | FINAL | 23 |
| E007 | WEB | O007 | SALE | `107.00` | `107.00` | USD/USD | C007 | T | FINAL | 5 |
| E008 | WEB | O008 | SALE | `108.00` | `108.00` | XYZ/XYZ | C008 | T | FINAL | 8 |
| E009 | WEB | O009 | SALE | `109.00` | `109.00` | USD/EUR | C009 | T | FINAL | 11 |
| E010 | WEB | O010 | REFUND | `-5.00` | `-5.00` | USD/USD | C010 | T | FINAL | 14 |
| E011 | WEB | O011 | REFUND | `6.00` | `6.00` | USD/USD | C011 | T | FINAL | 17 |
| E012 | WEB | O012 | SALE | `112.00` | `112.00` | USD/USD | C012 | T | FINAL | 90 |
| E013 | WEB | `NULL` | SALE | `113.00` | `113.00` | USD/USD | C013 | T | FINAL | 23 |
| E014 | WEB | O014 | SALE | `114.00` | `114.00` | USD/USD | — | T | FINAL | 5 |
| E015 | WEB | O015 | SALE | `115.00` | `115.00` | USD/USD | C015 | F | FINAL | 8 |
| E016 | WEB | O016 | SALE | `116.00` | `116.00` | USD/USD | C016 | T | PENDING | 11 |
| E017 | POS | O017 | SALE | `117.00` | `117.00` | USD/USD | C017 | T | FINAL | 14 |
| E018 | POS | O018 | SALE | `118.00` | `118.00` | USD/USD | C018 | T | FINAL | 17 |
| E019 | POS | O019 | SALE | `119.00` | `119.00` | USD/USD | C019 | T | FINAL | 20 |
| E020 | POS | O020 | SALE | `12,34` | `12,34` | USD/USD | C020 | T | FINAL | 23 |
| E021 | POS | O021 | SALE | `121.00` | `120.00` | USD/USD | C021 | T | FINAL | 5 |
| E022 | POS | O022 | SALE | `-3.00` | `-3.00` | USD/USD | C022 | T | FINAL | 8 |
| E023 | POS | O023 | SALE | `123.00` | `123.00` | USD/USD | C023 | T | FINAL | 11 |
| E024 | POS | O024 | SALE | `124.00` | `124.00` | JPY/JPY | C024 | T | FINAL | 14 |
| E025 | POS | O025 | SALE | `125.00` | `125.00` | USD/EUR | C025 | T | FINAL | 17 |
| E026 | POS | O026 | REFUND | `-7.00` | `-7.00` | USD/USD | C026 | T | FINAL | 20 |
| E027 | POS | O027 | REFUND | `8.00` | `8.00` | USD/USD | C027 | T | FINAL | 23 |
| E028 | POS | O028 | SALE | `128.00` | `128.00` | USD/USD | C028 | T | FINAL | 120 |
| E029 | POS | O029 | SALE | `129.00` | `129.00` | USD/USD | C029 | F | FINAL | 8 |
| E030 | POS | O030 | SALE | `130.00` | `130.00` | USD/USD | C030 | T | FINAL | -3 |
| E031 | POS | O031 | SALE | `131.00` | `131.00` | USD/USD | — | T | FINAL | 14 |
| E032 | POS | O032 | SALE | `132.00` | `132.00` | USD/USD | C032 | T | PENDING | 17 |
| E033 | PARTNER | O033 | SALE | `133.00` | `133.00` | USD/USD | C033 | T | FINAL | 20 |
| E034 | PARTNER | O034 | SALE | `134.00` | `134.00` | USD/USD | C034 | T | FINAL | 23 |
| E035 | PARTNER | O035 | SALE | `135.00` | `NaN` | USD/USD | C035 | T | FINAL | 5 |
| E036 | PARTNER | O036 | SALE | `15.005` | `15.005` | USD/USD | C036 | T | FINAL | 8 |
| E037 | PARTNER | O037 | SALE | `137.00` | `140.00` | USD/USD | C037 | T | FINAL | 11 |
| E038 | PARTNER | O038 | SALE | `-5.00` | `-5.00` | USD/USD | C038 | T | FINAL | 14 |
| E039 | PARTNER | O037 | SALE | `139.00` | `139.00` | USD/USD | C039 | T | FINAL | 17 |
| E040 | PARTNER | O040 | SALE | `140.00` | `140.00` | GBP/GBP | C040 | T | FINAL | 20 |
| E041 | PARTNER | O041 | SALE | `141.00` | `141.00` | USD/EUR | C041 | T | FINAL | 23 |
| E042 | PARTNER | O042 | REFUND | `-2.00` | `-2.00` | USD/USD | C042 | T | FINAL | 5 |
| E043 | PARTNER | O043 | REFUND | `3.00` | `3.00` | USD/USD | C043 | T | PENDING | 8 |
| E044 | PARTNER | O044 | SALE | `144.00` | `144.00` | USD/USD | C044 | T | FINAL | 180 |
| E045 | PARTNER | O045 | SALE | `145.00` | `145.01` | USD/USD | — | T | FINAL | 14 |
| E046 | PARTNER | O046 | SALE | `146.00` | `146.00` | USD/USD | C046 | F | FINAL | 61 |
| E047 | PARTNER | O047 | SALE | `␠10.00` | `␠10.00` | USD/USD | C047 | T | FINAL | 20 |
| E048 | PARTNER | O048 | SALE | `148.00` | `148.00` | USD/EUR | C048 | T | PENDING | 23 |

### 3.3. Expected Distributions Must Not Be Derived from Pre-Filtered Rows

Source total: **48 unique event IDs**, **16 WEB / 16 POS / 16 PARTNER**. Each version has **48×9=432** outcomes, and both versions together have **864**. The SHADOW test stage has zero blocking/publishing side effects.

| Status | v1 | v2 |
|---|---:|---:|
| PASS | **376** | **376** |
| VIOLATION | **30** | **30** |
| NOT_APPLICABLE_BAD_AMOUNT | **9** | **9** |
| NOT_APPLICABLE_MISSING_KEY | **4** | **4** |
| UNKNOWN_REFERENCE | **12** | **12** |
| UNKNOWN_CLOCK_SKEW | **1** | **1** |
| **Total** | **432** | **432** |

**The trap in this exercise:** v1 and v2 status totals are **identical**, and even per-batch B01/B02/B03 totals are identical. Yet six event×Q03 pairs changed. Testing only `GROUP BY status` will **miss regressions**.

### 3.4. Expected Outcomes by Rule

| Rule | PASS | VIOLATION | Unknown ref | Clock skew | NA bad amount | NA missing key |
|---|---:|---:|---:|---:|---:|---:|
| Q01 | 47 | 1 | 0 | 0 | 0 | 0 |
| Q02 | 44 | 4 | 0 | 0 | 0 | 0 |
| Q03 | 38 | 6 | 0 | 0 | 4 | 0 |
| Q04 | 45 | 3 | 0 | 0 | 0 | 0 |
| Q05 | 41 | 3 | 4 | 0 | 0 | 0 |
| Q06 | 45 | 2 | 0 | 0 | 0 | 1 |
| Q07 | 43 | 4 | 0 | 1 | 0 | 0 |
| Q08 | 38 | 3 | 4 | 0 | 0 | 3 |
| Q09 | 35 | 4 | 4 | 0 | 5 | 0 |
| **Total** | **376** | **30** | **12** | **1** | **9** | **4** |

Row Q03 has identical counts between v1 and v2 yet **different event IDs**. Golden tests must lock down both the identifier and the before/after statuses. Rules also keep UNKNOWN/NA states inside the denominator; do not report **30/432** as a single business defect rate because one event can violate multiple rules.

## 4. Three-Tier Regression Testing Methodology

### 4.1. Contract Invariants

Minimum invariants:
- **Input identity:** 48 distinct event IDs and defined business grain; reference snapshots pinned.
- **Outcome conservation:** 48×9×2=864, with **exactly one disposition per event×rule×version**.
- **Unknown preservation:** E016/E032/E043/E048 are never silently coerced into PASS/VIOLATION on Q05/Q08/Q09.
- **Nullable precedence:** E013 is Q01 VIOLATION yet Q06 NOT_APPLICABLE_MISSING_KEY; E014/E031/E045 never auto-PASS Q08.
- **Strict parse:** `12,34`, `15.005`, `oops`, and leading spaces are all invalid; no auto-trim or rounding.
- **Exact comparison:** use `NUMERIC`/`BigDecimal`, never binary `double` for monetary comparisons.
- **Known semantic delta only:** six Q03 pairs authorized, **zero unexpected changes**.
- **Optimization parity:** NAIVE and CACHED must produce identical statuses across every source record and rule within the same version.
- **Metrics integrity:** malformed inputs or source coverage gaps reduce coverage or raise error metrics rather than shrinking the denominator.
- **No shadow side effects:** test evaluators return outcomes and diagnostics only.

### 4.2. Test Layers

| Layer | Test | Output |
|---|---|---|
| Unit/golden | Boundary decimal, NULL, REFUND, duplicate inputs | Exact status per Q rule |
| Cross-version | v1 vs v2 | Allowlist of six authorized deltas, 0 unexpected |
| Cross-language | SQL vs Java | 864 equivalent signature outcomes |
| Metamorphic | Permute input order, add physical retries | Identical results per defined grain |
| Adversarial | Reference PENDING, timeout, malformed data | Explicit UNKNOWN/ERROR, no false PASS |
| Differential optimization | NAIVE vs CACHED (same policy) | Zero semantic drift |
| Integration | Source manifest → evaluator → evidence sink | Reconcile expected source/outcome keys |
| Performance | Warm-up, repeated runs, scale/load/soak | Measured p50/p95/p99, throughput, environment |
| Release gate | Correctness+coverage+SLO+risk approval | PROMOTE / HOLD / ROLLBACK |

## 5. PostgreSQL Setup: Fixture and Schema

### 5.1. Use TEMP Tables Only in the Study Session

PostgreSQL 14+ examples in Sections 5–12 run in a single session using `TEMP TABLE/VIEW` without touching real order tables. Sequence: create data → prepared layer → two-version outcomes → golden/diff → benchmark. When starting a new session, rerun the DDL and fixture.

~~~sql
CREATE TEMP TABLE dq_reg_input (
    event_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    order_id TEXT,
    transaction_kind TEXT NOT NULL CHECK (
      transaction_kind IN ('SALE','REFUND')),
    amount_text TEXT,
    ledger_amount_text TEXT,
    currency TEXT NOT NULL,
    ledger_currency TEXT NOT NULL,
    customer_id TEXT,
    customer_ref_exists BOOLEAN NOT NULL,
    reference_state TEXT NOT NULL CHECK (
      reference_state IN ('FINAL','PENDING')),
    event_minute INTEGER NOT NULL,
    received_minute INTEGER NOT NULL
);

INSERT INTO dq_reg_input(
  event_id,batch_id,source_system,order_id,
  transaction_kind,amount_text,ledger_amount_text,
  currency,ledger_currency,customer_id,
  customer_ref_exists,reference_state,
  event_minute,received_minute
) VALUES
    ('E001', 'B01', 'WEB', 'O001', 'SALE', '101.00', '101.00', 'USD', 'USD', 'C001', TRUE, 'FINAL', 0, 8),
    ('E002', 'B01', 'WEB', 'O002', 'SALE', '102.00', '102.00', 'USD', 'USD', 'C002', TRUE, 'FINAL', 10, 21),
    ('E003', 'B01', 'WEB', 'O003', 'SALE', '103.00', '103.00', 'USD', 'USD', 'C003', TRUE, 'FINAL', 20, 34),
    ('E004', 'B01', 'WEB', 'O004', 'SALE', 'oops', 'oops', 'USD', 'USD', 'C004', TRUE, 'FINAL', 30, 47),
    ('E005', 'B01', 'WEB', 'O005', 'SALE', '105.00', '106.00', 'USD', 'USD', 'C005', TRUE, 'FINAL', 40, 60),
    ('E006', 'B01', 'WEB', 'O006', 'SALE', '-8.00', '-8.00', 'USD', 'USD', 'C006', TRUE, 'FINAL', 50, 73),
    ('E007', 'B01', 'WEB', 'O007', 'SALE', '107.00', '107.00', 'USD', 'USD', 'C007', TRUE, 'FINAL', 60, 65),
    ('E008', 'B01', 'WEB', 'O008', 'SALE', '108.00', '108.00', 'XYZ', 'XYZ', 'C008', TRUE, 'FINAL', 70, 78),
    ('E009', 'B01', 'WEB', 'O009', 'SALE', '109.00', '109.00', 'USD', 'EUR', 'C009', TRUE, 'FINAL', 80, 91),
    ('E010', 'B01', 'WEB', 'O010', 'REFUND', '-5.00', '-5.00', 'USD', 'USD', 'C010', TRUE, 'FINAL', 90, 104),
    ('E011', 'B01', 'WEB', 'O011', 'REFUND', '6.00', '6.00', 'USD', 'USD', 'C011', TRUE, 'FINAL', 100, 117),
    ('E012', 'B01', 'WEB', 'O012', 'SALE', '112.00', '112.00', 'USD', 'USD', 'C012', TRUE, 'FINAL', 110, 200),
    ('E013', 'B01', 'WEB', NULL, 'SALE', '113.00', '113.00', 'USD', 'USD', 'C013', TRUE, 'FINAL', 120, 143),
    ('E014', 'B01', 'WEB', 'O014', 'SALE', '114.00', '114.00', 'USD', 'USD', NULL, TRUE, 'FINAL', 130, 135),
    ('E015', 'B01', 'WEB', 'O015', 'SALE', '115.00', '115.00', 'USD', 'USD', 'C015', FALSE, 'FINAL', 140, 148),
    ('E016', 'B01', 'WEB', 'O016', 'SALE', '116.00', '116.00', 'USD', 'USD', 'C016', TRUE, 'PENDING', 150, 161),
    ('E017', 'B02', 'POS', 'O017', 'SALE', '117.00', '117.00', 'USD', 'USD', 'C017', TRUE, 'FINAL', 160, 174),
    ('E018', 'B02', 'POS', 'O018', 'SALE', '118.00', '118.00', 'USD', 'USD', 'C018', TRUE, 'FINAL', 170, 187),
    ('E019', 'B02', 'POS', 'O019', 'SALE', '119.00', '119.00', 'USD', 'USD', 'C019', TRUE, 'FINAL', 180, 200),
    ('E020', 'B02', 'POS', 'O020', 'SALE', '12,34', '12,34', 'USD', 'USD', 'C020', TRUE, 'FINAL', 190, 213),
    ('E021', 'B02', 'POS', 'O021', 'SALE', '121.00', '120.00', 'USD', 'USD', 'C021', TRUE, 'FINAL', 200, 205),
    ('E022', 'B02', 'POS', 'O022', 'SALE', '-3.00', '-3.00', 'USD', 'USD', 'C022', TRUE, 'FINAL', 210, 218),
    ('E023', 'B02', 'POS', 'O023', 'SALE', '123.00', '123.00', 'USD', 'USD', 'C023', TRUE, 'FINAL', 220, 231),
    ('E024', 'B02', 'POS', 'O024', 'SALE', '124.00', '124.00', 'JPY', 'JPY', 'C024', TRUE, 'FINAL', 230, 244),
    ('E025', 'B02', 'POS', 'O025', 'SALE', '125.00', '125.00', 'USD', 'EUR', 'C025', TRUE, 'FINAL', 240, 257),
    ('E026', 'B02', 'POS', 'O026', 'REFUND', '-7.00', '-7.00', 'USD', 'USD', 'C026', TRUE, 'FINAL', 250, 270),
    ('E027', 'B02', 'POS', 'O027', 'REFUND', '8.00', '8.00', 'USD', 'USD', 'C027', TRUE, 'FINAL', 260, 283),
    ('E028', 'B02', 'POS', 'O028', 'SALE', '128.00', '128.00', 'USD', 'USD', 'C028', TRUE, 'FINAL', 270, 390),
    ('E029', 'B02', 'POS', 'O029', 'SALE', '129.00', '129.00', 'USD', 'USD', 'C029', FALSE, 'FINAL', 280, 288),
    ('E030', 'B02', 'POS', 'O030', 'SALE', '130.00', '130.00', 'USD', 'USD', 'C030', TRUE, 'FINAL', 290, 287),
    ('E031', 'B02', 'POS', 'O031', 'SALE', '131.00', '131.00', 'USD', 'USD', NULL, TRUE, 'FINAL', 300, 314),
    ('E032', 'B02', 'POS', 'O032', 'SALE', '132.00', '132.00', 'USD', 'USD', 'C032', TRUE, 'PENDING', 310, 327),
    ('E033', 'B03', 'PARTNER', 'O033', 'SALE', '133.00', '133.00', 'USD', 'USD', 'C033', TRUE, 'FINAL', 320, 340),
    ('E034', 'B03', 'PARTNER', 'O034', 'SALE', '134.00', '134.00', 'USD', 'USD', 'C034', TRUE, 'FINAL', 330, 353),
    ('E035', 'B03', 'PARTNER', 'O035', 'SALE', '135.00', 'NaN', 'USD', 'USD', 'C035', TRUE, 'FINAL', 340, 345),
    ('E036', 'B03', 'PARTNER', 'O036', 'SALE', '15.005', '15.005', 'USD', 'USD', 'C036', TRUE, 'FINAL', 350, 358),
    ('E037', 'B03', 'PARTNER', 'O037', 'SALE', '137.00', '140.00', 'USD', 'USD', 'C037', TRUE, 'FINAL', 360, 371),
    ('E038', 'B03', 'PARTNER', 'O038', 'SALE', '-5.00', '-5.00', 'USD', 'USD', 'C038', TRUE, 'FINAL', 370, 384),
    ('E039', 'B03', 'PARTNER', 'O037', 'SALE', '139.00', '139.00', 'USD', 'USD', 'C039', TRUE, 'FINAL', 380, 397),
    ('E040', 'B03', 'PARTNER', 'O040', 'SALE', '140.00', '140.00', 'GBP', 'GBP', 'C040', TRUE, 'FINAL', 390, 410),
    ('E041', 'B03', 'PARTNER', 'O041', 'SALE', '141.00', '141.00', 'USD', 'EUR', 'C041', TRUE, 'FINAL', 400, 423),
    ('E042', 'B03', 'PARTNER', 'O042', 'REFUND', '-2.00', '-2.00', 'USD', 'USD', 'C042', TRUE, 'FINAL', 410, 415),
    ('E043', 'B03', 'PARTNER', 'O043', 'REFUND', '3.00', '3.00', 'USD', 'USD', 'C043', TRUE, 'PENDING', 420, 428),
    ('E044', 'B03', 'PARTNER', 'O044', 'SALE', '144.00', '144.00', 'USD', 'USD', 'C044', TRUE, 'FINAL', 430, 610),
    ('E045', 'B03', 'PARTNER', 'O045', 'SALE', '145.00', '145.01', 'USD', 'USD', NULL, TRUE, 'FINAL', 440, 454),
    ('E046', 'B03', 'PARTNER', 'O046', 'SALE', '146.00', '146.00', 'USD', 'USD', 'C046', FALSE, 'FINAL', 450, 511),
    ('E047', 'B03', 'PARTNER', 'O047', 'SALE', ' 10.00', ' 10.00', 'USD', 'USD', 'C047', TRUE, 'FINAL', 460, 480),
    ('E048', 'B03', 'PARTNER', 'O048', 'SALE', '148.00', '148.00', 'USD', 'EUR', 'C048', TRUE, 'PENDING', 470, 493);
~~~

**Do not** add `UNIQUE(order_id)` to the fixture: Q06 must detect E037/E039 sharing O037 rather than having the database reject ingestion. Logical source `event_id` uniqueness is distinct from business `order_id` uniqueness.

### 5.2. Fixture Manifest and Rule Catalog

~~~sql
CREATE TEMP TABLE dq_reg_manifest (
    batch_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    expected_events INTEGER NOT NULL
       CHECK (expected_events>0),
    source_snapshot TEXT NOT NULL
);

INSERT INTO dq_reg_manifest VALUES
 ('B01','WEB',16,'synthetic-web-final-v1'),
 ('B02','POS',16,'synthetic-pos-final-v1'),
 ('B03','PARTNER',16,'synthetic-partner-final-v1');

CREATE TEMP TABLE dq_reg_rules (
    rule_id TEXT PRIMARY KEY,
    dimension TEXT NOT NULL,
    applicability TEXT NOT NULL,
    severity TEXT NOT NULL
);

INSERT INTO dq_reg_rules VALUES
 ('Q01','completeness','all','HIGH'),
 ('Q02','validity','all','HIGH'),
 ('Q03','business_accuracy','valid_amount','HIGH'),
 ('Q04','validity','all','MEDIUM'),
 ('Q05','consistency','final_reference','HIGH'),
 ('Q06','uniqueness','order_id_not_null','HIGH'),
 ('Q07','timeliness','valid_clock','MEDIUM'),
 ('Q08','referential','customer_id_and_final','HIGH'),
 ('Q09','accuracy','amounts_and_final','HIGH');
~~~

These manifest/snapshot names are **synthetic fixtures** and do not claim production sources are FINAL or authoritative. Production must verify file partitions/offsets, reference catalog versions, ingestion timestamps, and owners.

## 6. PostgreSQL: Normalizing Inputs Before Running Rules

### 6.1. Parsing Layer Independent of Policy Version

A common optimization is to **parse once per event** and reuse results across rules instead of casting separately in each rule. Semantics, reasons, and precedence must remain identical.

~~~sql
CREATE TEMP VIEW dq_reg_parse AS
WITH lexical AS (
 SELECT
   e.*,
   (
     e.amount_text IS NOT NULL
     AND char_length(e.amount_text)<=48
     AND e.amount_text ~
       '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
   ) AS amount_lexical,
   (
     e.ledger_amount_text IS NOT NULL
     AND char_length(e.ledger_amount_text)<=48
     AND e.ledger_amount_text ~
       '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
   ) AS ledger_lexical,
   COUNT(*) OVER (PARTITION BY e.order_id)
       AS order_key_count
 FROM dq_reg_input AS e
)
SELECT
  l.*,
  CASE WHEN amount_lexical
     THEN amount_text::NUMERIC
     ELSE NULL::NUMERIC END AS amount_num,
  CASE WHEN ledger_lexical
     THEN ledger_amount_text::NUMERIC
     ELSE NULL::NUMERIC END AS ledger_num
FROM lexical AS l;

CREATE TEMP VIEW dq_reg_ready AS
SELECT
    p.*,
    (
      p.amount_lexical
      AND p.amount_num=TRUNC(p.amount_num,2)
    ) IS TRUE AS amount_valid,
    (
      p.ledger_lexical
      AND p.ledger_num=TRUNC(p.ledger_num,2)
    ) IS TRUE AS ledger_amount_valid,
    p.received_minute-p.event_minute AS lag_minutes
FROM dq_reg_parse AS p;
~~~

**Do not** cast inputs to `NUMERIC(18,2)` before checking. PostgreSQL would silently round `15.005` to 15.01 and hide scale defects; `" 10.00"`, `"12,34"`, and `"oops"` must be caught on **raw bytes** before normalization. `NUMERIC` preserves decimal exactness; using `DOUBLE PRECISION` for financial amount comparisons is wrong.

### 6.2. Note on `COUNT() OVER` and Business Keys

`COUNT(*) OVER (PARTITION BY order_id)` returns 2 for E037/E039 (O037) and 1 for the remaining order IDs; NULLs fall into their own partition. In the fixture only E013 has NULL `order_id`, so its COUNT is 1, yet Q06 **still returns NOT_APPLICABLE_MISSING_KEY** instead of PASS. In real systems, count by full business identity (tenant, source, order ID, active revision, time bounds), never assuming matching order text across two tenants is a duplicate.

## 7. PostgreSQL: One Evaluator Serving Both v1 and v2

### 7.1. Emitting Outcomes Independently of the Action Router

~~~sql
CREATE TEMP VIEW dq_reg_outcomes AS
SELECT
    p.event_id,
    p.batch_id,
    p.source_system,
    policy.policy_version,
    verdict.rule_id,
    verdict.status
FROM dq_reg_ready AS p
CROSS JOIN (
    VALUES ('v1'::TEXT),('v2'::TEXT)
) AS policy(policy_version)
CROSS JOIN LATERAL (
    VALUES

    ('Q01'::TEXT,
      CASE WHEN p.order_id IS NULL
        THEN 'VIOLATION' ELSE 'PASS' END),

    ('Q02',
      CASE WHEN NOT p.amount_valid
        THEN 'VIOLATION' ELSE 'PASS' END),

    ('Q03',
      CASE
        WHEN NOT p.amount_valid
          THEN 'NOT_APPLICABLE_BAD_AMOUNT'
        WHEN policy.policy_version='v1'
          THEN CASE WHEN p.amount_num<0
            THEN 'VIOLATION' ELSE 'PASS' END
        WHEN p.transaction_kind='SALE'
          THEN CASE WHEN p.amount_num<0
            THEN 'VIOLATION' ELSE 'PASS' END
        WHEN p.transaction_kind='REFUND'
          THEN CASE WHEN p.amount_num>=0
            THEN 'VIOLATION' ELSE 'PASS' END
        ELSE 'EVALUATOR_ERROR'
      END),

    ('Q04',
      CASE WHEN p.currency IN ('USD','EUR')
        THEN 'PASS' ELSE 'VIOLATION' END),

    ('Q05',
      CASE
        WHEN p.reference_state<>'FINAL'
          THEN 'UNKNOWN_REFERENCE'
        WHEN p.currency IS DISTINCT
             FROM p.ledger_currency
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q06',
      CASE
        WHEN p.order_id IS NULL
          THEN 'NOT_APPLICABLE_MISSING_KEY'
        WHEN p.order_key_count>1
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q07',
      CASE
        WHEN p.lag_minutes<0
          THEN 'UNKNOWN_CLOCK_SKEW'
        WHEN p.lag_minutes>60
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q08',
      CASE
        WHEN p.customer_id IS NULL
          THEN 'NOT_APPLICABLE_MISSING_KEY'
        WHEN p.reference_state<>'FINAL'
          THEN 'UNKNOWN_REFERENCE'
        WHEN NOT p.customer_ref_exists
          THEN 'VIOLATION'
        ELSE 'PASS'
      END),

    ('Q09',
      CASE
        WHEN p.reference_state<>'FINAL'
          THEN 'UNKNOWN_REFERENCE'
        WHEN NOT p.amount_valid
             OR NOT p.ledger_amount_valid
          THEN 'NOT_APPLICABLE_BAD_AMOUNT'
        WHEN p.amount_num<>p.ledger_num
          THEN 'VIOLATION'
        ELSE 'PASS'
      END)
) AS verdict(rule_id,status);
~~~

This SQL is a **pure evaluation function** over the source fixture; it invokes no blocking/quarantine APIs and mutates no publication state. `policy_version` comes from trusted test configuration; production requires rule/config/artifact signatures, FINAL source snapshots, reason precedence, and reviewer approvals.

### 7.2. Expected Results by Version

~~~sql
SELECT
    policy_version,
    status,
    COUNT(*) AS outcome_count
FROM dq_reg_outcomes
GROUP BY policy_version,status
ORDER BY policy_version,status;
~~~

Both v1 and v2 must return **376 PASS, 30 VIOLATION, 9 NA_BAD_AMOUNT, 4 NA_MISSING_KEY, 12 UNKNOWN_REFERENCE, 1 UNKNOWN_CLOCK_SKEW**. Matching totals **are not** proof of passing regression: you must verify the six changed event IDs and all 426 unchanged event×rule pairs.

### 7.3. Per-Batch Table to Catch Missing Population

~~~sql
SELECT
    policy_version,batch_id,source_system,status,
    COUNT(*) AS n
FROM dq_reg_outcomes
GROUP BY policy_version,batch_id,source_system,status
ORDER BY policy_version,batch_id,status;
~~~

Totals per version:

| Batch | PASS | VIOLATION | NA bad | NA key | UNKNOWN ref | UNKNOWN clock | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| B01 | 128 | 9 | 2 | 2 | 3 | 0 | 144 |
| B02 | 129 | 8 | 2 | 1 | 3 | 1 | 144 |
| B03 | 119 | 13 | 5 | 1 | 6 | 0 | 144 |
| **Total** | **376** | **30** | **9** | **4** | **12** | **1** | **432** |

Each batch has 16 input records×9 rules=144 outcomes per version. Never drop Q09 NA/UNKNOWN from the denominator 144 when reporting evaluator coverage.

## 8. PostgreSQL: Expected Deltas Must Be Approved

### 8.1. Storing Q03 Changes as Before/After

~~~sql
CREATE TEMP TABLE dq_reg_approved_delta (
    event_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    old_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    PRIMARY KEY(event_id,rule_id)
);

INSERT INTO dq_reg_approved_delta VALUES
 ('E010','Q03','VIOLATION','PASS','SALE_REFUND_POLICY_V2'),
 ('E011','Q03','PASS','VIOLATION','SALE_REFUND_POLICY_V2'),
 ('E026','Q03','VIOLATION','PASS','SALE_REFUND_POLICY_V2'),
 ('E027','Q03','PASS','VIOLATION','SALE_REFUND_POLICY_V2'),
 ('E042','Q03','VIOLATION','PASS','SALE_REFUND_POLICY_V2'),
 ('E043','Q03','PASS','VIOLATION','SALE_REFUND_POLICY_V2');
~~~

The approval reference in the fixture is a synthetic string for teaching the workflow, not a real production approval.

### 8.2. Actual Differences via Full Outer Join

~~~sql
CREATE TEMP VIEW dq_reg_actual_delta AS
SELECT
    COALESCE(a.event_id,b.event_id) AS event_id,
    COALESCE(a.rule_id,b.rule_id) AS rule_id,
    a.status AS old_status,
    b.status AS new_status
FROM (
    SELECT event_id,rule_id,status
    FROM dq_reg_outcomes
    WHERE policy_version='v1'
) AS a
FULL OUTER JOIN (
    SELECT event_id,rule_id,status
    FROM dq_reg_outcomes
    WHERE policy_version='v2'
) AS b
  ON a.event_id=b.event_id
 AND a.rule_id=b.rule_id
WHERE a.status IS DISTINCT FROM b.status;
~~~

A full outer join catches cases where one version drops an outcome instead of comparing only intersecting keys. However, if **both** versions omit the exact same key, the diff will not see it; hence the source×rules×versions integrity assertion is required separately.

### 8.3. Expected-vs-Actual Symmetric Difference

~~~sql
SELECT
    COALESCE(e.event_id,a.event_id) AS event_id,
    COALESCE(e.rule_id,a.rule_id) AS rule_id,
    e.old_status AS approved_before,
    a.old_status AS actual_before,
    e.new_status AS approved_after,
    a.new_status AS actual_after
FROM dq_reg_approved_delta AS e
FULL OUTER JOIN dq_reg_actual_delta AS a
  ON e.event_id=a.event_id
 AND e.rule_id=a.rule_id
WHERE e.event_id IS NULL
   OR a.event_id IS NULL
   OR e.old_status IS DISTINCT FROM a.old_status
   OR e.new_status IS DISTINCT FROM a.new_status
ORDER BY event_id,rule_id;
~~~

**Expected: 0 rows.** If E010/Q03 actually goes VIOLATION→VIOLATION, this query flags a **missing expected change**. If Q09 flips on any event, this query flags an **unexpected change**. Never rely on `COUNT(diff)=6`: one missing expected change plus one unexpected change still gives count 6.

### 8.4. Checking Invariance for Unmodified Rules

~~~sql
SELECT *
FROM dq_reg_actual_delta
WHERE rule_id<>'Q03'
ORDER BY event_id,rule_id;
~~~

Expected: **0 rows**. This guards against non-functional regressions: new parser optimizations must never change currency, uniqueness, freshness, customer FK, or money reconciliation.

## 9. PostgreSQL: Conservation and Golden Integrity

### 9.1. No Missing Input, Rule, or Version

~~~sql
WITH expected AS (
 SELECT
    e.event_id,
    r.rule_id,
    v.policy_version
 FROM dq_reg_input AS e
 CROSS JOIN dq_reg_rules AS r
 CROSS JOIN (VALUES ('v1'::TEXT),('v2'::TEXT))
   AS v(policy_version)
),
bad_cardinality AS (
 SELECT
    e.event_id,e.rule_id,e.policy_version,
    COUNT(a.status) AS actual_outcomes
 FROM expected AS e
 LEFT JOIN dq_reg_outcomes AS a
   ON a.event_id=e.event_id
  AND a.rule_id=e.rule_id
  AND a.policy_version=e.policy_version
 GROUP BY e.event_id,e.rule_id,e.policy_version
 HAVING COUNT(a.status)<>1
),
unexpected AS (
 SELECT a.event_id,a.rule_id,a.policy_version
 FROM dq_reg_outcomes AS a
 WHERE NOT EXISTS (
   SELECT 1 FROM expected AS e
   WHERE e.event_id=a.event_id
     AND e.rule_id=a.rule_id
     AND e.policy_version=a.policy_version
 )
)
SELECT
    (SELECT COUNT(*) FROM expected) AS expected_slots,
    (SELECT COUNT(*) FROM dq_reg_outcomes) AS actual_rows,
    (SELECT COUNT(*) FROM bad_cardinality) AS missing_or_duplicate,
    (SELECT COUNT(*) FROM unexpected) AS extra_keys;
~~~

Expected: **expected_slots=864, actual_rows=864, missing_or_duplicate=0, extra_keys=0**. A bare `COUNT(*)=864` check fails to catch one missing key offset by one duplicated key.

### 9.2. Do Not Conflate Distinct Business Keys with Event IDs

~~~sql
SELECT
   COUNT(*) AS source_events,
   COUNT(DISTINCT event_id) AS unique_event_ids,
   COUNT(*) FILTER (WHERE order_id IS NULL)
     AS missing_order_keys,
   COUNT(DISTINCT order_id) AS unique_nonnull_orders,
   COUNT(*) FILTER (WHERE order_id='O037')
     AS duplicated_order_rows
FROM dq_reg_input;
~~~

Expected: **48 source events, 48 distinct event IDs, 1 NULL order_id, 46 distinct nonnull order IDs, 2 rows of O037**. In PostgreSQL, `COUNT(DISTINCT order_id)` **ignores** NULLs.

### 9.3. Reconciling Manifest and Population

~~~sql
SELECT
    m.batch_id,m.source_system,
    m.expected_events,
    COUNT(e.event_id) AS observed_events,
    COUNT(DISTINCT e.event_id) AS unique_events,
    m.expected_events=COUNT(DISTINCT e.event_id)
      AS count_matches
FROM dq_reg_manifest AS m
LEFT JOIN dq_reg_input AS e
  ON e.batch_id=m.batch_id
 AND e.source_system=m.source_system
GROUP BY m.batch_id,m.source_system,m.expected_events
ORDER BY m.batch_id;
~~~

Each batch must return observed 16 / expected 16 / unique 16. In production, to detect **extra/missing partition names in the manifest**, compare key sets and offsets rather than counts alone; matching counts can still swap two logical source IDs.

### 9.4. One-Sided Counters Are Not Enough

Examples:
- One Q09 INVALID is dropped and one Q09 PASS is duplicated → total 432 is unchanged.
- One negative REFUND flips VIOLATION→PASS and one positive REFUND flips the other way → PASS/VIOLATION totals are unchanged.
- E037/E039 share the same order key; grouping by `order_id` and keeping an arbitrary row shrinks source 48 to 47 and hides both duplicates from Q06.

Therefore verify **identity+version+rule+disposition** first before aggregating; emit `EVALUATOR_ERROR` when evaluation fails rather than dropping rows silently.

## 10. PostgreSQL: Metrics by Quality Dimension

### 10.1. Dashboard Query with Transparent Denominators

~~~sql
SELECT
    a.policy_version,
    r.dimension,
    a.status,
    COUNT(*) AS outcome_count
FROM dq_reg_outcomes AS a
JOIN dq_reg_rules AS r
  ON r.rule_id=a.rule_id
GROUP BY a.policy_version,r.dimension,a.status
ORDER BY a.policy_version,r.dimension,a.status;
~~~

Never sum outcome statuses into "valid/invalid orders" when one event is evaluated by multiple rules:
- **Completeness** Q01 catches only NULL order keys.
- **Validity** Q02 and Q04 check schema/value domains.
- **Accuracy** Q03 sign semantics and Q09 ledger comparison.
- **Consistency** Q05 compares source vs ledger currencies.
- **Uniqueness** Q06 checks business keys over the frozen source window.
- **Timeliness** Q07 measures lag in minutes.
- **Referential** Q08 checks customer keys against the FINAL snapshot.

A Q09 UNKNOWN cannot be folded into PASS simply because Q02 PASSED: clean parsing does not prove the amount matches the ledger.

### 10.2. Meaningful Ratios and How to Report Them

Use `NULLIF(denominator,0)` when dividing, noting:
- `Q09 VIOLATION / (PASS + VIOLATION)` = **4/(35+4)=4/39** on comparable final cases; 4 UNKNOWN and 5 NA exist out of 48.
- `Q07 late rate` = **4/(43+4)=4/47** on valid-clock cases; E030 CLOCK_SKEW is reported separately.
- `Q05 mismatch among final comparable` = **3/(41+3)=3/44**, plus 4 PENDING.
- `Q03 policy v1 and v2` both have 6 VIOLATIONs, yet **different IDs**; reporting only 6/44 obscures the change.
- `Q06 duplicate violation count 2` counts **event rows**, whereas the count of duplicated business order keys is 1 (O037).

Dashboard users must know whether a denominator counts **source events**, **eligible comparisons**, **rule outcomes**, or **business entities**; metric names must reflect their grain.

## 11. Benchmark Design: Measuring the Right Computation on the Right Population

### 11.1. Mandatory Sequence Before Recording Performance Numbers

1. **Lock policy/reference version:** v2 must pass golden per-event×rule verification before timing.
2. **Lock data shape:** input volume and proportions of sources, malformed rows, PENDING references, duplicates, and refunds must match across candidates.
3. **Lock output contract:** both execution profiles (NAIVE/CACHED) must produce the same **432 outcomes per 48 events** or **432,000 outcomes per 48,000 events**.
4. **Lock hardware/software:** JDK, heap, GC, PostgreSQL version, CPU quota, clock, cache policy, parallelism, I/O, and runtime flags.
5. **Warm up:** run warmup iterations so JIT/SQL caches stabilize, recording cold-start separately if cold-start is part of the SLO.
6. **Repeat multiple trials:** record raw runs, median, and p95/p99 appropriate to sample size, never a single run time.
7. **Inspect CPU/memory/GC/DB buffers concurrently:** higher throughput that blows memory/GC or source-lag SLOs is a fail.
8. **Separate synthetic benchmarks from production evidence:** the fixture repeats a planted anomaly mix for auditing and does not represent all production traffic.

### 11.2. Units That Must Never Be Conflated

| Unit | Example | Meaning |
|---|---|---|
| Source events | 48 or 48,000 | Logical input rows |
| Rule outcomes | 432, 432,000 | Source events×9 rules in **one** policy version |
| Two-version outcomes | 864, 864,000 | v1+v2 regression total, **not** folded into production throughput |
| End-to-end batch latency | ms/batch | Includes read, prepare, evaluate, and outcome emission per test boundary |
| Per-rule evaluation time | ns/rule | Microbenchmark; does not automatically equal p99 pipeline latency |
| Throughput | source events/s | Valid only under matching scope and machine |
| Outcome throughput | rule outcomes/s | Equals events/s×9 under complete coverage |
| Memory | bytes allocated, heap used, GC pause | Not inferred from source file byte size |
| SQL plan | buffer hits/reads, temp spill, rows, time | Measured only via actual EXPLAIN ANALYZE |

A report claiming "candidate is 30% faster" must state **at which boundary**, how many raw trials ran, variance/CI, and source distribution. Never present illustrative speeds as measured telemetry.

## 12. PostgreSQL: Generating Expanded Load While Preserving Case Mix

### 12.1. 48,000 Logical Events from 48 Seed Events

Generate 1,000 **namespaced replicas**, preserving the anomaly distribution of the seed set. For E037 and E039, both continue sharing `O037-<replica>` inside **each** replica to maintain the exact duplicate rate. For E013, `order_id` remains NULL.

~~~sql
CREATE TEMP TABLE dq_reg_perf_input AS
SELECT
   e.event_id || '-' || gs.copy_id::TEXT AS event_id,
   e.batch_id,
   e.source_system,
   CASE WHEN e.order_id IS NULL THEN NULL::TEXT
        ELSE e.order_id || '-' || gs.copy_id::TEXT
   END AS order_id,
   e.transaction_kind,
   e.amount_text,
   e.ledger_amount_text,
   e.currency,
   e.ledger_currency,
   e.customer_id,
   e.customer_ref_exists,
   e.reference_state,
   e.event_minute,
   e.received_minute
FROM dq_reg_input AS e
CROSS JOIN generate_series(1,1000) AS gs(copy_id);

CREATE UNIQUE INDEX dq_reg_perf_event_pk
ON dq_reg_perf_input(event_id);

ANALYZE dq_reg_perf_input;

SELECT
   COUNT(*) AS source_rows,
   COUNT(DISTINCT event_id) AS unique_events,
   COUNT(*) FILTER (WHERE order_id IS NULL)
       AS null_order_rows,
   COUNT(*) FILTER (WHERE order_id LIKE 'O037-%')
       AS duplicated_order_rows
FROM dq_reg_perf_input;
~~~

Expected: **48,000 source rows**, **48,000 unique events**, **1,000 NULL order rows**, and **2,000 rows belonging to 1,000 duplicated O037-copy keys**. This verifies **the case mix was not accidentally lost during load generation**; it does not prove p95 latency was measured.

### 12.2. SQL Benchmark Focused on the Exact Hotspot (Parse + Window Uniqueness)

~~~sql
EXPLAIN (ANALYZE,BUFFERS)
WITH lexical AS (
 SELECT
   event_id,order_id,amount_text,
   COUNT(*) OVER (PARTITION BY order_id)
       AS order_key_count,
   (
     amount_text IS NOT NULL
     AND char_length(amount_text)<=48
     AND amount_text ~
        '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
   ) AS lexical_ok
 FROM dq_reg_perf_input
), parsed AS (
 SELECT
   event_id,order_id,order_key_count,lexical_ok,
   CASE WHEN lexical_ok
        THEN amount_text::NUMERIC
        ELSE NULL::NUMERIC
   END AS amount_num
 FROM lexical
)
SELECT
   COUNT(*) AS rows_processed,
   COUNT(*) FILTER (
     WHERE order_id IS NULL
   ) AS missing_orders,
   COUNT(*) FILTER (
     WHERE order_id IS NOT NULL
       AND order_key_count>1
   ) AS duplicate_rows,
   COUNT(*) FILTER (
     WHERE NOT (
       lexical_ok
       AND amount_num=TRUNC(amount_num,2)
     ) IS TRUE
   ) AS invalid_amount_rows
FROM parsed;
~~~

Expected **SQL SELECT result values** (independent of EXPLAIN timings): `rows_processed=48000`, `missing_orders=1000`, `duplicate_rows=2000`, `invalid_amount_rows=4000`. The four invalid seeds are E004/E020/E036/E047; replicated 1,000 times they yield 4,000.

**This benchmark boundary covers only the parse/uniqueness hotspot**, omitting the rest of the nine rules, network reference lookups, and downstream sinks. Never compare this EXPLAIN duration against Java's full-rule run to claim "PostgreSQL is faster/slower than Java": **different boundaries are incomparable**.

### 12.3. Why `EXPLAIN ANALYZE` Is Not Generally Harmless

In this example the query is a read-only SELECT, so `EXPLAIN (ANALYZE,BUFFERS)` executes only a SELECT on a TEMP table. However, for SQL with side effects (DML or write-performing functions), **`EXPLAIN ANALYZE` actually executes them**—never run it casually in production. Inspect the plan, row counts, buffer reads/hits, temp I/O, planning vs execution time, and warm/cold cache effects.

### 12.4. Detecting Plan Regressions

Suppose a new version introduces extra window sorts or materializations:
- Inspect rows/loops, sort method, and temp disk spill.
- Compare latencies against the same replica source, identical PostgreSQL version/config, and statistics.
- Check index/partition pruning and schema/data distribution skew.
- Run `ANALYZE` after data expansion so stats are fresh; **never** extrapolate query plans from 48 rows to 48 million rows.
- Check whether an apparent win came purely from warm caches after running the baseline; alternate A/B order and repeat.

Do not mistake high cache hits for healthy throughput; a plan with heavy buffer hits can still suffer CPU, GC, or worker contention.

## 13. SLIs/SLOs and Setting Thresholds

### 13.1. Illustrative SLOs Must Be Approved Before Benchmarking

An operations team might select **illustrative thresholds** for this exercise:

| Gate | Illustrative Threshold | Verdict |
|---|---|---|
| Golden regression | 0 mismatches per event×rule×version | HARD GATE |
| Approved v1→v2 delta | Exact 6 Q03 pairs, exact before/after | HARD GATE |
| Unexpected delta | 0 | HARD GATE |
| NAIVE↔CACHED parity | 0 mismatches within the same policy | HARD GATE |
| Input/evaluation coverage | 100% expected logical keys | HARD GATE |
| Source/ref finality | Per rule contract, never PASS when PENDING | HARD GATE |
| Batch p95 (48k ×9, controlled env) | E.g. ≤ 2,000 ms | Requires real measurement & sign-off |
| End-to-end throughput | E.g. ≥ 20,000 source events/s | Requires real measurement & sign-off |
| p99 Kafka/DB source lag | Per pipeline SLA, e.g. ≤ 5 min | Requires upstream/downstream monitoring |
| Peak RSS/heap/GC pause | Within approved resource budget | Requires measurement |
| Canary false block | 0 confirmed critical false blocks | STOP/Rollback |
| Error budget | SLO-based per dataset/risk, with owner | STOP if exceeded |

**Never declare performance PASS from documentation alone:** the fixture contains no measured p95/throughput telemetry—only correctness vectors and a **methodology** to collect numbers. Thresholds above are illustrative and depend on the measurement environment.

### 13.2. SLIs with Explicit Denominators and Versions

- `evaluation_coverage = returned_outcomes / expected_event_rule_slots`, with expected=432 per policy in the fixture.
- `unique_source_coverage = distinct_evaluated_ids / manifest_expected_ids`; if the manifest is missing, report UNKNOWN.
- `rule_violation_rate = confirmed_violations / comparable_rule_evaluations` per rule (keeping UNKNOWN/NA separate).
- `business_impact = blocked/held source records or amount`; do not infer it from rule violation counts while the action router is still in SHADOW.
- `latency_p95/p99` should be measured per batch/window and source, never mixing small and huge batches globally.
- `throughput_source = processed_logical_events / seconds`; record thread count, batch size, concurrency, and outcome count.
- `CPU_ns_per_event` or `bytes_allocated_per_event` must be measured via profiler/metrics, never estimated from lines of code.

### 13.3. p95 from Seven Samples Does Not Estimate Reliable p99

With only seven raw trials:
- Nearest-rank p50 is the 4th element after sorting.
- Nearest-rank p95 is the 7th element (max), since `ceil(0.95×7)=7`.
- p99 is also the max across seven samples, providing **no** reliable estimate of production tail latency.
- Use larger sample sizes/windows and inspect warmup, outliers, periodic GC, interference, and confidence intervals before making decisions.
- For load tests, sweep multiple concurrency levels and record saturation throughput + p95/p99 under load rather than a single single-threaded bench.

### 13.4. Never Compare Two Profiles When One Does Less Work

If CACHED skips Q09 when reference is PENDING while NAIVE emits UNKNOWN_REFERENCE, the total source count might still be 48. That is a **semantic coverage regression**, not a valid speedup. Every benchmark report must include:
- Output status counts and hash/checksum;
- Expected 9 dispositions per source;
- Input size/mix and run version;
- JVM/Postgres versions, warmup count, and repeats;
- Measured p50/p95, memory, CPU/GC, and I/O;
- Any errors, timeouts, retries, or partial decisions.

## 14. Fault Injection and Metamorphic Regression

### 14.1. Input Mutations Must Produce Expected Changes

| Mutation | Golden Behavior |
|---|---|
| E001 order_id→NULL | Q01 VIOLATION, Q06 NOT_APPLICABLE_MISSING_KEY |
| E002 amount 102.00→102.005 | Q02 VIOLATION; Q03/Q09 NA_BAD_AMOUNT |
| E003 amount→" 103.00" | Q02 VIOLATION; no auto-trim |
| E010 negative REFUND→negative SALE | Q03 v1 VIOLATION, v2 VIOLATION |
| E011 positive REFUND→positive SALE | Q03 v1 PASS, v2 PASS |
| E013 NULL order ID→synthetic valid ID | Q01 PASS and Q06 PASS if key is unique |
| E037/E039 duplicate→distinct keys | Q06 PASS on both |
| E016 PENDING→FINAL | Q05/Q08/Q09 re-evaluated on new source snapshot |
| E030 receive time<event time | Q07 UNKNOWN_CLOCK_SKEW, not VIOLATION or 0 lag |
| E035 ledger "NaN"→valid amount | Q09 NA_BAD_AMOUNT→PASS |
| E047 raw leading space→valid raw | Q02 VIOLATION→PASS per approved normalization |
| E048 PENDING ledger mismatch→FINAL | Q05 UNKNOWN_REFERENCE→VIOLATION |
| Physical replay with same event ID and revision | Single logical verdict, no double counting |
| Same event ID with differing payload | CONFLICT/hold and provenance, not last-write-wins |
| Reference lookup error/timeout | Explicit EVALUATOR_ERROR or UNKNOWN, not PASS |
| Source manifest missing 1 row | Coverage FAIL even if remaining 47 pass |
| Canary routing enabled during regression bench | Test FAIL: evaluator lacks blocking authority |

Each mutation must use a **separate dataset version** without altering the original golden. When a legitimate business contract update occurs, attach an approval reference and expected delta while preserving v1/v2 historical records for audit.

### 14.2. Metamorphic Properties

Q01–Q09 are independent of physical event input order when business uniqueness is evaluated over the **full frozen population**. Useful metamorphic checks:
1. Reverse/shuffle the 48 events → per-ID signatures stay unchanged.
2. Add an identical physical retry deduplicated by `event_id+revision` → logical verdicts stay unchanged.
3. Rename event IDs and order IDs via a bijection preserving duplicate grouping → statuses stay unchanged.
4. Replicate across 1,000 independent namespaces → 48,000 inputs and 1,000× status counts **when** rule scope and reference semantics are invariant.
5. Flip `reference_state=FINAL` to PENDING → Q05/Q08/Q09 must turn UNKNOWN per precedence.
6. Replace amount text with trailing zeros (e.g., `10.000`) → numeric equality and exact scale check accept it if extra digits are only zeros.
7. Change amount text from `10.000` to `10.001` → Q02 VIOLATION; never silently round.

**Note:** replicating without adding namespaces to order IDs creates thousands of false duplicates and breaks Q06. That is a load-generator bug, not a valid test.

## 15. Implementation, Verification, and Approval Architecture

### 15.1. End-to-End Pipeline

~~~mermaid
flowchart TD
  A["Frozen source manifest 48 events"] --> B["Parse + immutable evidence"]
  A --> M["Expected golden snapshots"]
  B --> C["Rule evaluator policy v1"]
  B --> D["Rule evaluator policy v2"]
  C --> E["Cross-version delta checker"]
  D --> E
  M --> F["Golden per-event × rule × version"]
  C --> F
  D --> F
  E --> G{"Only approved changes?"}
  F --> H{"Exactly 864 correct outcomes?"}
  G -->|No| I["STOP / regression incident"]
  H -->|No| I
  G -->|Yes| J["Equivalent NAIVE/CACHED evaluation"]
  H -->|Yes| J
  J --> K{"Zero implementation drift?"}
  K -->|No| I
  K -->|Yes| L["Measured performance A/B + load/soak"]
  L --> N{"Approved SLO and risk gates?"}
  N -->|No| O["Hold / optimize / rerun"]
  N -->|Yes| P["Change approval + shadow/canary"]
  P --> Q["Operational SLI/rollback review"]
~~~

### 15.2. Quality Gate Order

1. Verify manifest/source snapshots and workload identity.
2. Verify strict parser and applicability outcomes.
3. Verify per-event×rule×version goldens and full coverage.
4. Verify only the six approved policy changes.
5. Verify exact semantic parity between NAIVE and CACHED.
6. Measure performance with repeatability and environment metadata.
7. Assess impacts on completeness, validity, accuracy, consistency, uniqueness, timeliness, and consumers.
8. Obtain owner sign-offs, rollout mode, kill switch, and rollback/runbook.
9. Run SHADOW before active enforcement; track would-block separately from actually-blocked.
10. Run Canary only with verified source finality, false-positive review, SLOs, and stop conditions.

In this fixture we provide **measurement design and expected data only**. Learners must execute on real environments to verify acceptance; this document does not supply live benchmark telemetry or production signatures.

## 16. Test Evidence Ledger and Access Control

### 16.1. Required Fields in a Regression Result

~~~json
{
  "source_event_id": "E010",
  "source_snapshot": "synthetic-web-final-v1",
  "business_revision": 1,
  "rule_id": "Q03",
  "old_policy_version": "v1",
  "new_policy_version": "v2",
  "old_status": "VIOLATION",
  "new_status": "PASS",
  "approved_delta_ref": "SALE_REFUND_POLICY_V2",
  "diff_type": "APPROVED_SEMANTIC_CHANGE",
  "benchmark_profile": "NOT_MEASURED",
  "applied_business_action": "NONE_TEST_ONLY",
  "source_coverage": "48_of_48",
  "review_state": "SYNTHETIC_CONTRACT_GOLDEN"
}
~~~

With real data, never emit raw customer IDs or PII into metric labels or public logs. Use secure pointers, retention policies, RBAC, and immutable run IDs.

### 16.2. Every Benchmark Must Record Provenance

| Attribute | Example Fields to Capture |
|---|---|
| Run ID, date, commit/release hash | Reproducibility trace |
| JDK/Postgres version | Can shift JIT or query optimizer |
| OS/kernel/hardware/CPU quota | Latency and saturation behavior |
| Heap/GC, threads, concurrency | CPU/GC load profile |
| Input manifest, checksum, rows | Identical population and case mix |
| Rule/catalog/reference versions | Identical semantics |
| Profile NAIVE/CACHED | Same policy under test |
| Warmups, measured trials, raw nanosecond durations | Recomputable percentiles |
| p50/p95/p99 and throughput | Measured, units explicit |
| Memory, CPU, I/O/spill, GC pauses | Resource trade-offs |
| Errors, timeouts, missing results | Never hide bad outcomes |
| Risk decision and owners | Governance approval separate from benchmark output |

## 17. Java 17: Regression Lab, Two Execution Profiles, and Benchmark

### 17.1. Java Scope and Boundaries

The Java 17 class below **requires zero third-party libraries**; source data and all golden vectors are embedded so learners can compile independently. Its tasks:

- Parse `amount_text/ledger_amount_text` as `BigDecimal` from **raw Strings** at exact scale 2; never convert through `double`.
- Evaluate Q06 over the **frozen population** (`Map<String, Integer>` order_id→count), never substituting unique `event_id` for business duplicate detection.
- Run v1/v2 and assert signatures across **all nine rules on every event**, matching 48 frozen expected pairs.
- Cross-check **NAIVE** (re-parse per rule) against **CACHED** (parse once per event). Within the **same policy**, not a single status mismatch is tolerated.
- Enforce the allowlist of 6 before/after Q03 deltas instead of checking only status totals.
- Test malformed inputs, trailing zeros, refund signs, PENDING references, clock skew, business duplicates, retries, and conflicting event IDs.
- Expand to 48,000 logical events by adding per-copy namespaces while **preserving the exact O037 duplicate pair** inside every replica.
- Measure using `System.nanoTime()` with warm-up, repeated trials, and nearest-rank p50/p95, printing durations **measured at runtime** without hardcoding fake results.

### 17.2. Self-Contained Java 17 Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class DqRegressionPerformanceLab {
    private static final String[] RULES={
        "Q01","Q02","Q03","Q04","Q05",
        "Q06","Q07","Q08","Q09"
    };
    private static final Pattern DECIMAL=Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$"
    );
    private static volatile long blackhole;

    record Event(
        String id,String batch,String source,
        String orderId,String kind,
        String amountText,String ledgerAmountText,
        String currency,String ledgerCurrency,
        String customerId,boolean customerExists,
        String referenceState,
        int eventMinute,int receivedMinute
    ) {}

    record Parsed(BigDecimal amount,BigDecimal ledger) {}
    record Golden(String oldSig,String newSig) {}

    private static void require(boolean ok,String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    static List<Event> source() {
        return List.of(
            new Event("E001", "B01", "WEB", "O001", "SALE", "101.00", "101.00", "USD", "USD", "C001", true, "FINAL", 0, 8),
            new Event("E002", "B01", "WEB", "O002", "SALE", "102.00", "102.00", "USD", "USD", "C002", true, "FINAL", 10, 21),
            new Event("E003", "B01", "WEB", "O003", "SALE", "103.00", "103.00", "USD", "USD", "C003", true, "FINAL", 20, 34),
            new Event("E004", "B01", "WEB", "O004", "SALE", "oops", "oops", "USD", "USD", "C004", true, "FINAL", 30, 47),
            new Event("E005", "B01", "WEB", "O005", "SALE", "105.00", "106.00", "USD", "USD", "C005", true, "FINAL", 40, 60),
            new Event("E006", "B01", "WEB", "O006", "SALE", "-8.00", "-8.00", "USD", "USD", "C006", true, "FINAL", 50, 73),
            new Event("E007", "B01", "WEB", "O007", "SALE", "107.00", "107.00", "USD", "USD", "C007", true, "FINAL", 60, 65),
            new Event("E008", "B01", "WEB", "O008", "SALE", "108.00", "108.00", "XYZ", "XYZ", "C008", true, "FINAL", 70, 78),
            new Event("E009", "B01", "WEB", "O009", "SALE", "109.00", "109.00", "USD", "EUR", "C009", true, "FINAL", 80, 91),
            new Event("E010", "B01", "WEB", "O010", "REFUND", "-5.00", "-5.00", "USD", "USD", "C010", true, "FINAL", 90, 104),
            new Event("E011", "B01", "WEB", "O011", "REFUND", "6.00", "6.00", "USD", "USD", "C011", true, "FINAL", 100, 117),
            new Event("E012", "B01", "WEB", "O012", "SALE", "112.00", "112.00", "USD", "USD", "C012", true, "FINAL", 110, 200),
            new Event("E013", "B01", "WEB", null, "SALE", "113.00", "113.00", "USD", "USD", "C013", true, "FINAL", 120, 143),
            new Event("E014", "B01", "WEB", "O014", "SALE", "114.00", "114.00", "USD", "USD", null, true, "FINAL", 130, 135),
            new Event("E015", "B01", "WEB", "O015", "SALE", "115.00", "115.00", "USD", "USD", "C015", false, "FINAL", 140, 148),
            new Event("E016", "B01", "WEB", "O016", "SALE", "116.00", "116.00", "USD", "USD", "C016", true, "PENDING", 150, 161),
            new Event("E017", "B02", "POS", "O017", "SALE", "117.00", "117.00", "USD", "USD", "C017", true, "FINAL", 160, 174),
            new Event("E018", "B02", "POS", "O018", "SALE", "118.00", "118.00", "USD", "USD", "C018", true, "FINAL", 170, 187),
            new Event("E019", "B02", "POS", "O019", "SALE", "119.00", "119.00", "USD", "USD", "C019", true, "FINAL", 180, 200),
            new Event("E020", "B02", "POS", "O020", "SALE", "12,34", "12,34", "USD", "USD", "C020", true, "FINAL", 190, 213),
            new Event("E021", "B02", "POS", "O021", "SALE", "121.00", "120.00", "USD", "USD", "C021", true, "FINAL", 200, 205),
            new Event("E022", "B02", "POS", "O022", "SALE", "-3.00", "-3.00", "USD", "USD", "C022", true, "FINAL", 210, 218),
            new Event("E023", "B02", "POS", "O023", "SALE", "123.00", "123.00", "USD", "USD", "C023", true, "FINAL", 220, 231),
            new Event("E024", "B02", "POS", "O024", "SALE", "124.00", "124.00", "JPY", "JPY", "C024", true, "FINAL", 230, 244),
            new Event("E025", "B02", "POS", "O025", "SALE", "125.00", "125.00", "USD", "EUR", "C025", true, "FINAL", 240, 257),
            new Event("E026", "B02", "POS", "O026", "REFUND", "-7.00", "-7.00", "USD", "USD", "C026", true, "FINAL", 250, 270),
            new Event("E027", "B02", "POS", "O027", "REFUND", "8.00", "8.00", "USD", "USD", "C027", true, "FINAL", 260, 283),
            new Event("E028", "B02", "POS", "O028", "SALE", "128.00", "128.00", "USD", "USD", "C028", true, "FINAL", 270, 390),
            new Event("E029", "B02", "POS", "O029", "SALE", "129.00", "129.00", "USD", "USD", "C029", false, "FINAL", 280, 288),
            new Event("E030", "B02", "POS", "O030", "SALE", "130.00", "130.00", "USD", "USD", "C030", true, "FINAL", 290, 287),
            new Event("E031", "B02", "POS", "O031", "SALE", "131.00", "131.00", "USD", "USD", null, true, "FINAL", 300, 314),
            new Event("E032", "B02", "POS", "O032", "SALE", "132.00", "132.00", "USD", "USD", "C032", true, "PENDING", 310, 327),
            new Event("E033", "B03", "PARTNER", "O033", "SALE", "133.00", "133.00", "USD", "USD", "C033", true, "FINAL", 320, 340),
            new Event("E034", "B03", "PARTNER", "O034", "SALE", "134.00", "134.00", "USD", "USD", "C034", true, "FINAL", 330, 353),
            new Event("E035", "B03", "PARTNER", "O035", "SALE", "135.00", "NaN", "USD", "USD", "C035", true, "FINAL", 340, 345),
            new Event("E036", "B03", "PARTNER", "O036", "SALE", "15.005", "15.005", "USD", "USD", "C036", true, "FINAL", 350, 358),
            new Event("E037", "B03", "PARTNER", "O037", "SALE", "137.00", "140.00", "USD", "USD", "C037", true, "FINAL", 360, 371),
            new Event("E038", "B03", "PARTNER", "O038", "SALE", "-5.00", "-5.00", "USD", "USD", "C038", true, "FINAL", 370, 384),
            new Event("E039", "B03", "PARTNER", "O037", "SALE", "139.00", "139.00", "USD", "USD", "C039", true, "FINAL", 380, 397),
            new Event("E040", "B03", "PARTNER", "O040", "SALE", "140.00", "140.00", "GBP", "GBP", "C040", true, "FINAL", 390, 410),
            new Event("E041", "B03", "PARTNER", "O041", "SALE", "141.00", "141.00", "USD", "EUR", "C041", true, "FINAL", 400, 423),
            new Event("E042", "B03", "PARTNER", "O042", "REFUND", "-2.00", "-2.00", "USD", "USD", "C042", true, "FINAL", 410, 415),
            new Event("E043", "B03", "PARTNER", "O043", "REFUND", "3.00", "3.00", "USD", "USD", "C043", true, "PENDING", 420, 428),
            new Event("E044", "B03", "PARTNER", "O044", "SALE", "144.00", "144.00", "USD", "USD", "C044", true, "FINAL", 430, 610),
            new Event("E045", "B03", "PARTNER", "O045", "SALE", "145.00", "145.01", "USD", "USD", null, true, "FINAL", 440, 454),
            new Event("E046", "B03", "PARTNER", "O046", "SALE", "146.00", "146.00", "USD", "USD", "C046", false, "FINAL", 450, 511),
            new Event("E047", "B03", "PARTNER", "O047", "SALE", " 10.00", " 10.00", "USD", "USD", "C047", true, "FINAL", 460, 480),
            new Event("E048", "B03", "PARTNER", "O048", "SALE", "148.00", "148.00", "USD", "EUR", "C048", true, "PENDING", 470, 493)
        );
    }

    static Map<String,Golden> golden() {
        Map<String,Golden> m=new LinkedHashMap<>();
        m.put("E001",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E002",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E003",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E004",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E005",new Golden("PPPPPPPPV","PPPPPPPPV"));
        m.put("E006",new Golden("PPVPPPPPP","PPVPPPPPP"));
        m.put("E007",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E008",new Golden("PPPVPPPPP","PPPVPPPPP"));
        m.put("E009",new Golden("PPPPVPPPP","PPPPVPPPP"));
        m.put("E010",new Golden("PPVPPPPPP","PPPPPPPPP"));
        m.put("E011",new Golden("PPPPPPPPP","PPVPPPPPP"));
        m.put("E012",new Golden("PPPPPPVPP","PPPPPPVPP"));
        m.put("E013",new Golden("VPPPPMPPP","VPPPPMPPP"));
        m.put("E014",new Golden("PPPPPPPMP","PPPPPPPMP"));
        m.put("E015",new Golden("PPPPPPPVP","PPPPPPPVP"));
        m.put("E016",new Golden("PPPPUPPUU","PPPPUPPUU"));
        m.put("E017",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E018",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E019",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E020",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E021",new Golden("PPPPPPPPV","PPPPPPPPV"));
        m.put("E022",new Golden("PPVPPPPPP","PPVPPPPPP"));
        m.put("E023",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E024",new Golden("PPPVPPPPP","PPPVPPPPP"));
        m.put("E025",new Golden("PPPPVPPPP","PPPPVPPPP"));
        m.put("E026",new Golden("PPVPPPPPP","PPPPPPPPP"));
        m.put("E027",new Golden("PPPPPPPPP","PPVPPPPPP"));
        m.put("E028",new Golden("PPPPPPVPP","PPPPPPVPP"));
        m.put("E029",new Golden("PPPPPPPVP","PPPPPPPVP"));
        m.put("E030",new Golden("PPPPPPKPP","PPPPPPKPP"));
        m.put("E031",new Golden("PPPPPPPMP","PPPPPPPMP"));
        m.put("E032",new Golden("PPPPUPPUU","PPPPUPPUU"));
        m.put("E033",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E034",new Golden("PPPPPPPPP","PPPPPPPPP"));
        m.put("E035",new Golden("PPPPPPPPA","PPPPPPPPA"));
        m.put("E036",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E037",new Golden("PPPPPVPPV","PPPPPVPPV"));
        m.put("E038",new Golden("PPVPPPPPP","PPVPPPPPP"));
        m.put("E039",new Golden("PPPPPVPPP","PPPPPVPPP"));
        m.put("E040",new Golden("PPPVPPPPP","PPPVPPPPP"));
        m.put("E041",new Golden("PPPPVPPPP","PPPPVPPPP"));
        m.put("E042",new Golden("PPVPPPPPP","PPPPPPPPP"));
        m.put("E043",new Golden("PPPPUPPUU","PPVPUPPUU"));
        m.put("E044",new Golden("PPPPPPVPP","PPPPPPVPP"));
        m.put("E045",new Golden("PPPPPPPMV","PPPPPPPMV"));
        m.put("E046",new Golden("PPPPPPVVP","PPPPPPVVP"));
        m.put("E047",new Golden("PVAPPPPPA","PVAPPPPPA"));
        m.put("E048",new Golden("PPPPUPPUU","PPPPUPPUU"));
        return Map.copyOf(m);
    }

    static Map<String,String> allowedChanges() {
        Map<String,String> m=new LinkedHashMap<>();
        // two symbols: Q03 oldStatus -> Q03 newStatus.
        m.put("E010","VP");
        m.put("E011","PV");
        m.put("E026","VP");
        m.put("E027","PV");
        m.put("E042","VP");
        m.put("E043","PV");
        return Map.copyOf(m);
    }

    static BigDecimal decimalOrNull(String raw) {
        if (raw==null || raw.length()>48
            || !DECIMAL.matcher(raw).matches()) {
            return null;
        }
        try {
            return new BigDecimal(raw).setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (NumberFormatException
                 | ArithmeticException invalid) {
            return null;
        }
    }

    static Parsed prepare(Event e) {
        return new Parsed(
            decimalOrNull(e.amountText()),
            decimalOrNull(e.ledgerAmountText())
        );
    }

    static Map<String,Integer> countOrders(
        List<Event> events
    ) {
        Map<String,Integer> result=new HashMap<>();
        for (Event e:events) {
            if (e.orderId()!=null) {
                result.merge(e.orderId(),1,Integer::sum);
            }
        }
        return result;
    }

    static String assess(
        Event e,Parsed p,String rule,String policy,
        Map<String,Integer> orderCounts
    ) {
        require("v1".equals(policy)||"v2".equals(policy),
            "Unknown policy version");
        return switch(rule) {
            case "Q01" -> e.orderId()==null
                ?"VIOLATION":"PASS";

            case "Q02" -> p.amount()==null
                ?"VIOLATION":"PASS";

            case "Q03" -> {
                if (p.amount()==null) {
                    yield "NOT_APPLICABLE_BAD_AMOUNT";
                }
                if ("v1".equals(policy)) {
                    yield p.amount().signum()<0
                        ?"VIOLATION":"PASS";
                }
                if ("SALE".equals(e.kind())) {
                    yield p.amount().signum()<0
                        ?"VIOLATION":"PASS";
                }
                if ("REFUND".equals(e.kind())) {
                    yield p.amount().signum()>=0
                        ?"VIOLATION":"PASS";
                }
                throw new IllegalStateException(
                    "Unknown trusted transaction kind");
            }

            case "Q04" ->
                ("USD".equals(e.currency())
                 ||"EUR".equals(e.currency()))
                ?"PASS":"VIOLATION";

            case "Q05" ->
                !"FINAL".equals(e.referenceState())
                ?"UNKNOWN_REFERENCE"
                :e.currency().equals(e.ledgerCurrency())
                    ?"PASS":"VIOLATION";

            case "Q06" -> e.orderId()==null
                ?"NOT_APPLICABLE_MISSING_KEY"
                :orderCounts.getOrDefault(e.orderId(),0)>1
                    ?"VIOLATION":"PASS";

            case "Q07" -> {
                long lag=(long)e.receivedMinute()
                    -e.eventMinute();
                yield lag<0
                    ?"UNKNOWN_CLOCK_SKEW"
                    :lag>60?"VIOLATION":"PASS";
            }

            case "Q08" -> e.customerId()==null
                ?"NOT_APPLICABLE_MISSING_KEY"
                :!"FINAL".equals(e.referenceState())
                    ?"UNKNOWN_REFERENCE"
                    :e.customerExists()
                        ?"PASS":"VIOLATION";

            case "Q09" -> {
                if (!"FINAL".equals(e.referenceState())) {
                    yield "UNKNOWN_REFERENCE";
                }
                if (p.amount()==null || p.ledger()==null) {
                    yield "NOT_APPLICABLE_BAD_AMOUNT";
                }
                yield p.amount().compareTo(p.ledger())!=0
                    ?"VIOLATION":"PASS";
            }

            default -> throw new IllegalArgumentException(
                "Unknown rule "+rule);
        };
    }

    static char compact(String status) {
        return switch(status) {
            case "PASS" -> 'P';
            case "VIOLATION" -> 'V';
            case "UNKNOWN_REFERENCE" -> 'U';
            case "UNKNOWN_CLOCK_SKEW" -> 'K';
            case "NOT_APPLICABLE_BAD_AMOUNT" -> 'A';
            case "NOT_APPLICABLE_MISSING_KEY" -> 'M';
            default -> throw new IllegalStateException(
                "Unrecognized evaluation status "+status);
        };
    }

    static String signature(
        Event e,String policy,
        Map<String,Integer> orderCounts,
        boolean cached
    ) {
        Parsed saved=cached?prepare(e):null;
        StringBuilder result=new StringBuilder(RULES.length);
        for (String r:RULES) {
            Parsed p=cached?saved:prepare(e);
            result.append(compact(assess(
                e,p,r,policy,orderCounts)));
        }
        return result.toString();
    }

    // Source IDs are immutable logical identities.
    // Identical physical retries are deduplicated; conflicts reject.
    static List<Event> deduplicate(List<Event> deliveries) {
        Map<String,Event> unique=new LinkedHashMap<>();
        for (Event e:deliveries) {
            Event existing=unique.putIfAbsent(e.id(),e);
            if (existing!=null && !existing.equals(e)) {
                throw new IllegalStateException(
                    "Conflicting payload for "+e.id());
            }
        }
        return List.copyOf(unique.values());
    }

    static void negativeTests(
        List<Event> fixture,Map<String,Integer> counts
    ) {
        Event b=fixture.get(0);

        Event malformed=new Event(
            "X001","TEST","WEB","O001","SALE",
            "15.005","15.005","USD","USD",
            "C001",true,"FINAL",0,1);
        require("VA".equals(
            ""+compact(assess(malformed,prepare(malformed),
                "Q02","v2",counts))
            +compact(assess(malformed,prepare(malformed),
                "Q03","v2",counts))),
            "Invalid scale must not be rounded into PASS");

        Event trailingZero=new Event(
            "X002","TEST","WEB","O002","SALE",
            "10.000","10.000","USD","USD",
            "C002",true,"FINAL",0,1);
        require(decimalOrNull(trailingZero.amountText())
                .compareTo(new BigDecimal("10.00"))==0,
            "Exact trailing-zero normalization");

        Event missingKey=new Event(
            "X003","TEST","WEB",null,"SALE",
            "10.00","10.00","USD","USD",
            null,true,"PENDING",0,1);
        Parsed pk=prepare(missingKey);
        require("VIOLATION".equals(
            assess(missingKey,pk,"Q01","v2",counts))
            && "NOT_APPLICABLE_MISSING_KEY".equals(
                assess(missingKey,pk,"Q06","v2",counts))
            && "NOT_APPLICABLE_MISSING_KEY".equals(
                assess(missingKey,pk,"Q08","v2",counts)),
            "Null key has explicit precedence");

        Event refundNegative=fixture.get(9); // E010
        require("VIOLATION".equals(
            assess(refundNegative,prepare(refundNegative),
                "Q03","v1",counts))
            && "PASS".equals(
                assess(refundNegative,prepare(refundNegative),
                    "Q03","v2",counts)),
            "Approved negative-refund semantic delta");

        Event refundPositive=fixture.get(10); // E011
        require("PASS".equals(
            assess(refundPositive,prepare(refundPositive),
                "Q03","v1",counts))
            && "VIOLATION".equals(
                assess(refundPositive,prepare(refundPositive),
                    "Q03","v2",counts)),
            "Approved positive-refund semantic delta");

        Event clockSkew=fixture.get(29); // E030
        require("UNKNOWN_CLOCK_SKEW".equals(
            assess(clockSkew,prepare(clockSkew),
                "Q07","v2",counts)),
            "Do not silently clamp negative lag to zero");

        Event pending=fixture.get(47); // E048
        require("UNKNOWN_REFERENCE".equals(
            assess(pending,prepare(pending),
                "Q05","v2",counts)),
            "Pending ledger mismatch is not final violation");

        require(counts.getOrDefault("O037",0)==2,
            "Business key duplicates E037 and E039");

        List<Event> retries=new ArrayList<>(fixture);
        retries.add(fixture.get(0));
        require(deduplicate(retries).size()==48,
            "Identical physical replay must not double count");

        Event conflicting=new Event(
            b.id(),b.batch(),b.source(),b.orderId(),b.kind(),
            "999.00",b.ledgerAmountText(),b.currency(),
            b.ledgerCurrency(),b.customerId(),
            b.customerExists(),b.referenceState(),
            b.eventMinute(),b.receivedMinute());
        retries.add(conflicting);
        boolean rejected=false;
        try {
            deduplicate(retries);
        } catch (IllegalStateException expectedConflict) {
            rejected=true;
        }
        require(rejected,
            "Same ID with conflicting payload must reject");
    }

    static void goldenRegression() {
        List<Event> data=source();
        List<Event> unique=deduplicate(data);
        Map<String,Integer> counts=countOrders(unique);
        Map<String,Golden> gold=golden();
        Map<String,String> approved=allowedChanges();

        require(unique.size()==48 && gold.size()==48
                && approved.size()==6,
            "Golden source and approved delta sizes");
        require(counts.getOrDefault("O037",0)==2,
            "Expected duplicate order key");

        Map<Character,Integer> oldCounts=new HashMap<>();
        Map<Character,Integer> newCounts=new HashMap<>();
        Map<String,Integer> byBatch=new HashMap<>();
        Set<String> beforeFlagged=new HashSet<>();
        Set<String> afterFlagged=new HashSet<>();
        int changedPairs=0,unexpected=0,slots=0;

        for (Event e:unique) {
            byBatch.merge(e.batch(),1,Integer::sum);
            Golden g=gold.get(e.id());
            require(g!=null,"Missing gold "+e.id());

            String oldCached=signature(
                e,"v1",counts,true);
            String newCached=signature(
                e,"v2",counts,true);
            require(oldCached.equals(g.oldSig())
                && newCached.equals(g.newSig()),
                "Golden mismatch "+e.id());

            require(oldCached.equals(
                    signature(e,"v1",counts,false))
                && newCached.equals(
                    signature(e,"v2",counts,false)),
                "NAIVE/CACHED mismatch "+e.id());

            slots+=oldCached.length()+newCached.length();

            for (int j=0;j<RULES.length;j++) {
                char oldStatus=oldCached.charAt(j);
                char newStatus=newCached.charAt(j);
                oldCounts.merge(oldStatus,1,Integer::sum);
                newCounts.merge(newStatus,1,Integer::sum);
                if (oldStatus=='V') beforeFlagged.add(e.id());
                if (newStatus=='V') afterFlagged.add(e.id());

                if (oldStatus!=newStatus) {
                    changedPairs++;
                    String expectedChange=approved.get(e.id());
                    boolean valid=j==2
                        && expectedChange!=null
                        && expectedChange.equals(
                            ""+oldStatus+newStatus);
                    if (!valid) unexpected++;
                }
            }
        }

        require(slots==864 && changedPairs==6
                && unexpected==0,
            "Only six Q03 approved changes");
        require(byBatch.get("B01")==16
                && byBatch.get("B02")==16
                && byBatch.get("B03")==16,
            "Expected 16 source events per batch");
        require(beforeFlagged.size()==28
                && afterFlagged.size()==28,
            "Distinct flagged population may be unchanged");

        for (Map<Character,Integer> countsByStatus:
                List.of(oldCounts,newCounts)) {
            require(countsByStatus.getOrDefault('P',0)==376
                && countsByStatus.getOrDefault('V',0)==30
                && countsByStatus.getOrDefault('A',0)==9
                && countsByStatus.getOrDefault('M',0)==4
                && countsByStatus.getOrDefault('U',0)==12
                && countsByStatus.getOrDefault('K',0)==1,
                "Exact per-version status histogram");
        }

        List<Event> reversed=new ArrayList<>(unique);
        Collections.reverse(reversed);
        for (Event e:reversed) {
            require(signature(e,"v2",counts,true).equals(
                    gold.get(e.id()).newSig()),
                "Order-dependent result "+e.id());
        }
        negativeTests(unique,counts);
        System.out.println(
            "golden=PASS source=48 rules=9 versions=2 "
            +"outcomes=864");
        System.out.println(
            "per_version: P=376 V=30 A=9 M=4 U=12 K=1");
        System.out.println(
            "approved_Q03_deltas=6 unexpected_deltas=0");
        System.out.println(
            "NAIVE_vs_CACHED_mismatches=0");
    }

    static List<Event> expand(
        List<Event> seed,int copies
    ) {
        require(copies>0,"Copies must be positive");
        List<Event> large=new ArrayList<>(
            seed.size()*copies);
        for (int c=1;c<=copies;c++) {
            String suffix="-"+c;
            for (Event e:seed) {
                large.add(new Event(
                    e.id()+suffix,e.batch(),e.source(),
                    e.orderId()==null?null:e.orderId()+suffix,
                    e.kind(),e.amountText(),
                    e.ledgerAmountText(),e.currency(),
                    e.ledgerCurrency(),e.customerId(),
                    e.customerExists(),e.referenceState(),
                    e.eventMinute(),e.receivedMinute()));
            }
        }
        return List.copyOf(large);
    }

    static long evaluatedChecksum(
        List<Event> records,String version,boolean cached
    ) {
        Map<String,Integer> orderCounts=countOrders(records);
        long digest=0x1234ABCD5678EF01L;
        for (Event e:records) {
            Parsed p=cached?prepare(e):null;
            for (String rule:RULES) {
                Parsed x=cached?p:prepare(e);
                String status=assess(
                    e,x,rule,version,orderCounts);
                digest=(digest*31L)+compact(status);
            }
        }
        blackhole=digest; // observable sink discourages DCE.
        return digest;
    }

    static long timeOnce(
        List<Event> rows,String version,boolean cached
    ) {
        long start=System.nanoTime();
        evaluatedChecksum(rows,version,cached);
        return System.nanoTime()-start;
    }

    static void report(
        String profile,long[] samples,int events
    ) {
        Arrays.sort(samples);
        int n=samples.length;
        long p50=samples[(int)Math.ceil(0.50*n)-1];
        long p95=samples[(int)Math.ceil(0.95*n)-1];
        double throughput=(events*1_000_000_000.0)/p50;
        System.out.printf(Locale.ROOT,
            "%s p50_ms=%.3f p95_ms=%.3f "
            +"median_events_per_sec=%.1f%n",
            profile,p50/1_000_000.0,
            p95/1_000_000.0,throughput);
    }

    static void benchmark() {
        List<Event> data=expand(source(),1000);
        require(data.size()==48_000,
            "Expanded workload 48k events");
        Map<String,Integer> counts=countOrders(data);
        require(counts.getOrDefault("O037-1",0)==2
                && counts.getOrDefault("O037-1000",0)==2,
            "Every replica preserves business duplicates");

        long a=evaluatedChecksum(data,"v2",false);
        long b=evaluatedChecksum(data,"v2",true);
        require(a==b,
            "Benchmark optimization changes semantics");

        // Warm-up JIT and caches before collecting samples.
        for (int i=0;i<3;i++) {
            timeOnce(data,"v2",i%2==0);
            timeOnce(data,"v2",i%2!=0);
        }

        int trials=7;
        long[] naive=new long[trials];
        long[] cached=new long[trials];
        for (int i=0;i<trials;i++) {
            if ((i&1)==0) {
                naive[i]=timeOnce(data,"v2",false);
                cached[i]=timeOnce(data,"v2",true);
            } else {
                cached[i]=timeOnce(data,"v2",true);
                naive[i]=timeOnce(data,"v2",false);
            }
        }

        System.out.println(
            "benchmark: 48000 source events; "
            +"432000 rule outcomes per measured trial");
        report("NAIVE",naive,data.size());
        report("CACHED",cached,data.size());
        System.out.println(
            "Performance numbers above are measured "
            +"at runtime, not hard-coded acceptance evidence.");
    }

    public static void main(String[] args) {
        goldenRegression();
        benchmark();
    }
}
~~~

### 17.3. Console Output: Which Part Is Known Ahead of Time?

Expected **deterministic assertions**:

~~~text
golden=PASS source=48 rules=9 versions=2 outcomes=864
per_version: P=376 V=30 A=9 M=4 U=12 K=1
approved_Q03_deltas=6 unexpected_deltas=0
NAIVE_vs_CACHED_mismatches=0
benchmark: 48000 source events; 432000 rule outcomes per measured trial
~~~

Subsequent lines beginning with `NAIVE p50_ms=...` and `CACHED p50_ms=...` are computed **during an actual run**; this lesson does **not** fill in fake measurements. Save the class as `DqRegressionPerformanceLab.java` and run with Java 17 following your local lab workflow.

### 17.4. Why a Digest Alone Does Not Suffice for Correctness

The benchmark checksum is a **lightweight guard against compiler dead-code elimination**, not full golden truth. Before benchmarking, the code verifies per-event v1/v2 signatures across 48 source events and six diffs. On the expanded workload, it verifies unique IDs and duplicate grouping; in production, add differential tests / spot goldens on expanded inputs and output integrity counts rather than relying on a single collision-prone hash.

### 17.5. Why Runtime Numbers Alone Do Not Equal an SLO Pass

The Java demo measures **single-threaded in-memory evaluation**, excluding Kafka/JDBC/network I/O, reference services, serialization/outbox, checkpointing, and consumer publication. Even when CACHED p50 drops, you must:
- Record hardware/JDK/heap/GC/config, warmup counts, and raw trial samples.
- Measure at least p95/p99 under representative concurrency/load.
- Measure allocation/heap/GC pauses, CPU, source lag, and downstream ACK SLOs.
- Verify provenance, idempotency, snapshot finality, and business owner approvals.
- Run shadow/canary with rollback—never enable hard blocking from a microbenchmark.

## 18. Root-Cause Diagnosis of Regression Failures

### 18.1. Symptom-by-Symptom Diagnostic Table

| Symptom | Check First | Anti-Pattern |
|---|---|---|
| PASS/V totals equal yet golden fails | Per-event×rule signatures and approved allowlist | Running only `GROUP BY status` |
| E010 v2 Q03 VIOLATION | `transaction_kind=REFUND`, policy version, and sign branch | Changing expected back to v1 |
| E011 v2 Q03 PASS | Positive REFUND, branching on business status | Ignoring because total 30 still matches |
| E047 Q02 PASS | Raw leading space trimmed before validation | Altering fixture so test turns green |
| E036 Q02 PASS | DECIMAL/NUMERIC scale 2 rounded prior to validation | Treating 15.005 as valid |
| E048 Q05 VIOLATION | PENDING vs FINAL reference precedence | Using unfinalized ledger |
| E037/E039 Q06 PASS | Counting business order key O037 across frozen population | Counting `event_id` or local chunks |
| E030 Q07 PASS | Negative lag, clock skew | Clamping negative lag to 0 |
| E045 Q08 PASS | NULL customer key and NOT_APPLICABLE | Treating NULL as having a reference |
| E035 Q09 PASS | Ledger NaN parsing and reason code | `COALESCE` invalid to 0 |
| E005 Q09 PASS | Source/ledger amount mismatch | Validating numeric format only |
| Outcome count too low | Joins/filters/timeouts, missing source outcomes | Treating output rows as population |
| Outcome count too high | Join fan-out / reference duplicates / replay | `DISTINCT` hiding root cause |
| CACHED faster yet statuses differ | Cache key/parse/scale/reference version | Accepting semantic drift |
| p95 spikes on PARTNER | Skew, GC, reference latency | Comparing global medians only |

### 18.2. Triage Example: E043

E043 is a **REFUND of amount 3.00**, so Q03 transitions v1 PASS → v2 VIOLATION. However `reference_state=PENDING`, so Q05/Q08/Q09 are all `UNKNOWN_REFERENCE`. If an implementation returns Q09 PASS:
1. Record run, source, policy, and reference versions with safe IDs.
2. Compare SQL and Java expected per-event signatures.
3. Inspect evaluation order checking reference finality before amount comparison.
4. Fix the evaluator bug rather than editing the golden to match broken output.
5. Rerun all 864 slots plus mutation tests.
6. Re-benchmark because the fix may alter CPU/latency.
7. If already rolled out, identify affected partitions/consumers and decide authorized restatement.

Golden vectors are a **locked contract** for the fixture; they do not replace real business authority. When a legitimate business contract change is approved, publish a new golden/policy version while keeping v1/v2 history and an explicit change reason.

## 19. Benchmarks That Withstand Scrutiny

### 19.1. Distinguishing Load-Test Scenarios

| Scenario | Purpose |
|---|---|
| Cold-start | Class loading, JIT, query plans, cache warm-up |
| Warm steady state | Throughput, p50/p95 with stable working set |
| Burst | Queue backlog, saturation, p99, timeouts |
| Load by source | WEB/POS/PARTNER skew, malformed and PENDING rates |
| High violation ratio | Error ledger and alert writer capacity |
| Reference outage | UNKNOWN/ERROR behavior, timeouts |
| Large payload | Parser CPU, memory, depth limits |
| Replay/backfill | Idempotency and duplicate business-key semantics |
| Slow sink | End-to-end completion, checkpoint age, publication ack |
| Long soak | Heap leaks, GC pauses, resource exhaustion |

48,000 source events here is merely **1,000 copies of a 48-case seed**, which does not model temporal correlation, true cardinality, or network saturation. It effectively exposes load-generator bugs and logic flaws under controlled load, without equaling production acceptance.

### 19.2. Noise and Bias in A/B Comparisons

- Compare **the same v2 policy** when evaluating caching optimizations. Comparing v1 against v2 compares two different semantics.
- Pin CPU quota, heap, GC, concurrency, and input manifest.
- Alternating run order limits warm-cache bias; repeat multiple trials and preserve raw samples.
- Better p50 can hide worse p99 or GC pauses; inspect the tail.
- Use profilers, GC logs, and `EXPLAIN BUFFERS` to see where time actually goes.
- Comparing PostgreSQL's `NUMERIC` parser against Java's full 9-rule benchmark crosses **different boundaries** and cannot justify cross-language speedup claims.
- p95 across 7 trials equals the max under nearest-rank and is too noisy for production tail latency estimates.
- Any profile that skips Q09/UNKNOWN/invalid source events **fails correctness** regardless of higher throughput.

### 19.3. Output Hashes Cannot Replace Goldens

The Java benchmark uses a checksum to discourage the compiler from eliding work; hashes can collide and do not identify which record failed. Before timing, verify v1/v2 per-ID signatures, the six approved pairs, and NAIVE/CACHED parity. After workload expansion, assert source IDs and expected outcome counts; in production add per-key sampling and source-to-output reconciliation.

## 20. DATA_QUALITY Release Gates and Rollback

### 20.1. Correctness Is a Mandatory Gate

| Check Result | Decision |
|---|---|
| Golden vector mismatch | STOP_CORRECTNESS |
| Any change outside six allowed Q03 pairs | STOP_UNAPPROVED_DELTA |
| Expected slot missing/duplicated | STOP_COVERAGE |
| UNKNOWN flipped to PASS | STOP_REFERENCE_INTEGRITY |
| NAIVE/CACHED statuses differ | STOP_OPTIMIZATION_DRIFT |
| SQL vs Java differs on same snapshot | STOP_CROSS_LANGUAGE |
| Latency/throughput not yet measured on approved env | HOLD_PERF_NOT_ASSESSED |
| Measured yet violates SLO | HOLD_PERF_SLO |
| Correctness/perf pass yet missing business approval | HOLD_GOVERNANCE |
| All gates have verified evidence and signed approvals | Eligible to propose canary, not auto-enforce |
| Confirmed false block during canary | ROLLBACK new rule action |

### 20.2. Optimizing Without Breaking Six Quality Dimensions

| Quality Dimension | Risk | Guard |
|---|---|---|
| Completeness | Dropping malformed rows | Manifest and source/outcome conservation |
| Validity | Trimming/ROUNDing raw values for faster parse | Q02 strict lexical/scale golden |
| Accuracy | Using `double` or skipping ledger compare | BigDecimal/NUMERIC and Q03/Q09 |
| Consistency | Caching wrong reference snapshot | Versioned Q05/ledger source |
| Uniqueness | Counting duplicates per small partition | Full business-key window Q06 |
| Timeliness | Bulk parsing building backlog | Event/process lag Q07 and pipeline SLO |
| Referential integrity | Caching `customerExists` without tenant/as-of | Q08 and authoritative lookup |

In the fixture, a single `reference_state` serves Q05/Q08/Q09 for simplicity. Production may use separate ledger, customer, and reference manifests; never merge them merely to save a lookup unless the contract permits.

### 20.3. Release Process with Safety Brakes

1. Lock source, business rule, and reference versions.
2. Run all golden, delta, parity, and coverage tests.
3. Benchmark in a representative environment covering p50/p95/p99, throughput, and error budgets.
4. Obtain reviewer, business owner, data steward, and platform/SRE approvals.
5. Run SHADOW to measure would-block without adding real blocks or disabling legacy controls.
6. Sample both flagged and passed records with reviewers to verify false blocks.
7. Run a small CANARY with stable assignment, measuring actual exposure and stop triggers.
8. If confirmed false blocks or SLO breaches occur, roll back **only new-rule actions**.
9. Recover held/blocked data via authorized review and idempotent replay.
10. Record source-output reconciliations and post-release review.

### 20.4. When Is a Benchmark Declared Complete?

Real environment execution and raw performance telemetry are required—not just Java printing `golden=PASS`. These materials currently provide **fixtures, expected outputs, code, and methodology**, with no claim of live Java/PostgreSQL execution, no measured p95/throughput numbers, and no production change approvals.

## 21. Runbook When Tests Fail

### 21.1. Fifteen-Step Procedure

1. Create incident/run ID, severity, source manifest, and owner.
2. Pin commit, policy, reference, and config versions.
3. Reconcile 48 distinct input event IDs and 3 source cohorts.
4. Verify all 864 expected rule outcome slots and per-key cardinality.
5. Inspect golden vectors before comparing PASS/VIOLATION totals.
6. Inspect approved Q03 deltas: 6 expected, 0 unexpected.
7. Inspect Q02 scale, Q05/Q08/Q09 finality, Q06 duplicates, and Q07 clock skew.
8. Run NAIVE↔CACHED parity within policy v2.
9. Verify source/replay deduplication and conflicting IDs.
10. Once correctness passes, inspect p50/p95 raw trials and input shape.
11. Inspect CPU/heap/GC, sort spills, reference cache/timeouts, and source skew.
12. Rerun with alternating A/B order on identical hardware/quotas.
13. Evaluate consumer impact, SLOs, false-block risk, and rollback target.
14. Remediate with versioning, then rerun full golden/load/soak rather than one isolated case.
15. Close the incident after owner sign-off, evidence recording, and downstream reconciliation.

### 21.2. Ownership Matrix

| Failure | Primary Owner |
|---|---|
| Q03 SALE/REFUND policy | Business rule owner, data steward |
| Q02 parse/scale | Data engineering, producer |
| Q05/Q09 ledger FINAL/equality | Ledger/finance source owner |
| Q06 business duplicate identity | Data model/ingestion owner |
| Q07 lag/clock skew | Pipeline/SRE |
| Q08 FK reference | Customer master owner |
| Java cache semantic drift | Java implementation owner |
| SQL optimizer/spill | DBA/performance owner |
| CPU/GC/resources | Platform/SRE |
| Missing reference or reviewer approval | Governance/change owner |
| False block/recovery | Incident commander and business owner |

When runtime numbers or approvals are missing, the right status is **NOT_MEASURED/HOLD**—never `PERF_PASS` merely because golden assertions passed.

## 22. Practice Exercises A–AD with Solutions

### Exercise A — Source Population Grain

Three batches B01, B02, B03 each have 16 logical source events.

**Solution:** **48 distinct event IDs** total. If every message is retried twice with unchanged logical IDs/revisions, expected logical input remains 48, not 96.

### Exercise B — Number of Evaluation Slots

Each event is evaluated by 9 rules across 2 policy versions.

**Solution:** \(48\times9\times2=\mathbf{864}\) outcomes; **432 per version**. Never use physical Kafka message counts as the denominator.

### Exercise C — Do Equal v1/v2 Totals Prove Equivalence?

Both policies have 376 PASS and 30 VIOLATION.

**Solution:** Does not prove semantic parity: negative and positive REFUNDS inverted Q03 across **six events**. Per-event×rule goldens are mandatory.

### Exercise D — Six Q03 Transitions

E010/E026/E042 are negative REFUNDS; E011/E027/E043 are positive REFUNDS.

**Solution:** Three pairs flip **VIOLATION→PASS** and three flip **PASS→VIOLATION**. Exact 6 allowlist pairs and 0 unexpected; aggregate PASS/VIOLATION totals can stay unchanged.

### Exercise E — Q03 on Negative REFUND

E010 is a REFUND with amount -5.00.

**Solution:** `v1=VIOLATION` since legacy policy forbade negatives; `v2=PASS` since the contract requires negative REFUNDS. This is an approved semantic change, not a bug.

### Exercise F — Q03 on Positive REFUND

E011 is a REFUND with amount 6.00.

**Solution:** `v1=PASS`, `v2=VIOLATION`. If v2 still returns PASS, the regression suite must FAIL even if the total defect count remains 30.

### Exercise G — Q03 on Negative SALE

E006 is a SALE with amount -8.00.

**Solution:** **VIOLATION** in both v1 and v2. Q03 updates REFUND semantics only and never legalizes negative SALES.

### Exercise H — Missing Business Key

E013 has `order_id=NULL` while `event_id=E013` is non-NULL.

**Solution:** Q01 **VIOLATION**; Q06 **NOT_APPLICABLE_MISSING_KEY**. A valid technical `event_id` does not substitute for a business `order_id`.

### Exercise I — Scale Mismatch

E036 has amount `15.005`.

**Solution:** Q02 **VIOLATION**; Q03 and Q09 **NOT_APPLICABLE_BAD_AMOUNT** (invalid source amount). Rounding `15.005` to `15.01` before validation is wrong.

### Exercise J — Raw Whitespace

E047 raw amount has a leading space followed by `10.00`.

**Solution:** Q02 **VIOLATION**—never auto-TRIM to force PASS. If the business contract changes to allow whitespace, a new rule and golden version are required.

### Exercise K — Allowed Currency vs Consistency

E008 has source XYZ and ledger XYZ, reference FINAL.

**Solution:** Q04 **VIOLATION** because XYZ is outside USD/EUR; Q05 **PASS** because the two strings match. Passing one rule does not cleanse another dimension's defect.

### Exercise L — Cross-System Mismatch

E009 has source USD but ledger EUR, reference FINAL.

**Solution:** Q04 **PASS**, Q05 **VIOLATION**. Checking the allowed value domain does not replace checking cross-system consistency against the ledger.

### Exercise M — Mismatch While Reference PENDING

E048 has source USD / ledger EUR, reference PENDING.

**Solution:** Q05 **UNKNOWN_REFERENCE**, not VIOLATION at this cutoff. Wait for finalization and run a versioned re-evaluation.

### Exercise N — Business-Order Uniqueness

E037 and E039 have two event IDs yet share `order_id=O037`.

**Solution:** Q06 **VIOLATION on both events**. One business order key is duplicated and two event rows are flagged; never conflate entity-key count with row-violation count.

### Exercise O — Overall Key Counts

Dataset has 48 event IDs, E013 NULL order, and E037/E039 sharing O037.

**Solution:** `COUNT(DISTINCT event_id)=48`; `COUNT(DISTINCT order_id)=46` (NULL excluded). There is one duplicated business key and two flagged rows.

### Exercise P — Clock Skew

E030 has `received_minute=287`, `event_minute=290`.

**Solution:** Lag = **-3 minutes**, Q07 **UNKNOWN_CLOCK_SKEW**. Do not clamp to 0 or report timely PASS / late VIOLATION.

### Exercise Q — Timeliness Comparable Rate

Q07 has 4 VIOLATION, 43 PASS, and 1 CLOCK_SKEW.

**Solution:** Late rate over valid-clock comparables = **4/47≈8.51%**, with clock skew **1/48** reported separately. Never merge clock skew into timely PASS.

### Exercise R — Customer FK Not Found

E015 has `customer_id=C015`, `customer_ref_exists=false`, ref FINAL.

**Solution:** Q08 **VIOLATION**. A non-NULL customer ID does not guarantee existence in the master reference.

### Exercise S — Missing Customer

E045 has `customer_id=NULL`, and ledger amount differs from source amount.

**Solution:** Q08 **NOT_APPLICABLE_MISSING_KEY**; Q09 is still **VIOLATION** because reference is FINAL and source 145.00 differs from ledger 145.01. Never let one rule's error erase another rule's measurement.

### Exercise T — Ledger Amount Differs from Source

E005 has amount 105.00, ledger 106.00, reference FINAL.

**Solution:** Q02 **PASS** yet Q09 **VIOLATION**. Valid formatting does not prove accuracy against the ledger.

### Exercise U — Unparseable Ledger

E035 has amount 135.00 and raw ledger `NaN`.

**Solution:** Q02 **PASS**, Q09 **NOT_APPLICABLE_BAD_AMOUNT**; never coerce ledger NaN to 0 or compare via binary floating point.

### Exercise V — Accuracy Comparable Rate

Q09 has 4 VIOLATION, 35 PASS, 4 UNKNOWN_REFERENCE, and 5 NOT_APPLICABLE_BAD_AMOUNT.

**Solution:** Among **39 comparable** cases, mismatch rate = **4/39≈10.26%**. Report 4 UNKNOWN + 5 NA out of 48 source events separately.

### Exercise W — One Approved Change Lost, One Unexpected Change Added

Checking only `COUNT(actual_deltas)=6`.

**Solution:** Insufficient. Approved E010/Q03 could vanish while unexpected E005/Q09 appears, leaving count at 6. Use a **symmetric difference** checking both before and after statuses.

### Exercise X — Batch-Level Outcome Conservation

Each batch has 16 events×9 rules per version.

**Solution:** **144 outcomes/batch/version**, **288/batch across two versions**. If only 143 appear, trace the missing key rather than dropping it from the denominator.

### Exercise Y — Workload Expansion

Replicate all 48 seed events 1,000 times, suffixing event/order namespaces per copy.

**Solution:** **48,000 logical events** and **432,000 rule outcomes per policy version** (864,000 across both versions). Anomaly proportions stay preserved when copied cleanly.

### Exercise Z — Duplicates During Expansion

E037/E039 share O037 inside each replica.

**Solution:** **1,000 distinct duplicated business keys** and **2,000 flagged event rows**. Without suffixing `order_id` per replica, Q06 sees 2,000 rows under one key and breaks benchmark semantics.

### Exercise AA — Theoretical Throughput to Illustrate Units

Suppose in an **arithmetic example, not a measurement**, processing 48,000 events takes 2.4 seconds.

**Solution:** \(48000/2.4=\mathbf{20,000}\) source events/s and **180,000 rule outcomes/s** across all 9 rules. This is purely a unit-conversion exercise, not a Java/PostgreSQL benchmark result.

### Exercise AB — Nearest-Rank p95 on Seven Trials

We have 7 measured batch durations sorted ascending.

**Solution:** Nearest-rank p95 index = `ceil(0.95×7)=7`, i.e., **the maximum value**. Never claim reliable production p99 estimation from seven trials.

### Exercise AC — Correctness PASS Without Benchmark

Golden 864 outcomes reconciled, yet no p95/throughput measured in an approved environment.

**Solution:** **HOLD_PERF_NOT_ASSESSED**—never mark PERF_PASS or PROMOTE. Correctness does not substitute for performance measurement or owner approval.

### Exercise AD — Final Integration Gate Decision

Candidate passes the six approved Q03 deltas, zero unexpected changes, 432/432 v2 coverage, and NAIVE/CACHED parity, yet lacks business review, live benchmarks, and rollback drills.

**Solution:** **Do not enforce in production.** Complete independent business review, runtime verification, representative load/soak tests, SLO/error-budget gates, and owner approvals; then proceed to SHADOW, canary, and controlled rollout with a kill switch. Never confuse writing a lesson with live execution evidence.

## 23. Golden Tests G01–G50: Per-Event Regression

### 23.1. Lossless Status Encoding

Each vector has **9 characters** ordered `Q01,Q02,...,Q09`; each character encodes **one** unique status:

| Symbol | Full Status |
|---|---|
| `P` | PASS |
| `V` | VIOLATION |
| `A` | NOT_APPLICABLE_BAD_AMOUNT |
| `M` | NOT_APPLICABLE_MISSING_KEY |
| `U` | UNKNOWN_REFERENCE |
| `K` | UNKNOWN_CLOCK_SKEW |

Goldens are **contract-frozen expectations**, never generated by the SQL/Java evaluator under test at assertion time to compare against itself. This table was constructed from the fixture contract; Java embeds its own independent golden map and SQL embeds literal expected vectors.

### 23.2. Matrix G01–G48: 48 × 2 × 9 Statuses

Each event has two vectors (v1/v2). The fifth column marks whether the delta belongs to the allowlist. Production systems must also persist rule/reference/config versions and source manifests.

| Test ID | Event / source | v1 Q01..Q09 | v2 Q01..Q09 | Expected delta |
|---|---|---|---|---|
| G01 | E001 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G02 | E002 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G03 | E003 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G04 | E004 / WEB | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G05 | E005 / WEB | `PPPPPPPPV` | `PPPPPPPPV` | UNCHANGED |
| G06 | E006 / WEB | `PPVPPPPPP` | `PPVPPPPPP` | UNCHANGED |
| G07 | E007 / WEB | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G08 | E008 / WEB | `PPPVPPPPP` | `PPPVPPPPP` | UNCHANGED |
| G09 | E009 / WEB | `PPPPVPPPP` | `PPPPVPPPP` | UNCHANGED |
| G10 | E010 / WEB | `PPVPPPPPP` | `PPPPPPPPP` | APPROVED Q03 |
| G11 | E011 / WEB | `PPPPPPPPP` | `PPVPPPPPP` | APPROVED Q03 |
| G12 | E012 / WEB | `PPPPPPVPP` | `PPPPPPVPP` | UNCHANGED |
| G13 | E013 / WEB | `VPPPPMPPP` | `VPPPPMPPP` | UNCHANGED |
| G14 | E014 / WEB | `PPPPPPPMP` | `PPPPPPPMP` | UNCHANGED |
| G15 | E015 / WEB | `PPPPPPPVP` | `PPPPPPPVP` | UNCHANGED |
| G16 | E016 / WEB | `PPPPUPPUU` | `PPPPUPPUU` | UNCHANGED |
| G17 | E017 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G18 | E018 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G19 | E019 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G20 | E020 / POS | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G21 | E021 / POS | `PPPPPPPPV` | `PPPPPPPPV` | UNCHANGED |
| G22 | E022 / POS | `PPVPPPPPP` | `PPVPPPPPP` | UNCHANGED |
| G23 | E023 / POS | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G24 | E024 / POS | `PPPVPPPPP` | `PPPVPPPPP` | UNCHANGED |
| G25 | E025 / POS | `PPPPVPPPP` | `PPPPVPPPP` | UNCHANGED |
| G26 | E026 / POS | `PPVPPPPPP` | `PPPPPPPPP` | APPROVED Q03 |
| G27 | E027 / POS | `PPPPPPPPP` | `PPVPPPPPP` | APPROVED Q03 |
| G28 | E028 / POS | `PPPPPPVPP` | `PPPPPPVPP` | UNCHANGED |
| G29 | E029 / POS | `PPPPPPPVP` | `PPPPPPPVP` | UNCHANGED |
| G30 | E030 / POS | `PPPPPPKPP` | `PPPPPPKPP` | UNCHANGED |
| G31 | E031 / POS | `PPPPPPPMP` | `PPPPPPPMP` | UNCHANGED |
| G32 | E032 / POS | `PPPPUPPUU` | `PPPPUPPUU` | UNCHANGED |
| G33 | E033 / PARTNER | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G34 | E034 / PARTNER | `PPPPPPPPP` | `PPPPPPPPP` | UNCHANGED |
| G35 | E035 / PARTNER | `PPPPPPPPA` | `PPPPPPPPA` | UNCHANGED |
| G36 | E036 / PARTNER | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G37 | E037 / PARTNER | `PPPPPVPPV` | `PPPPPVPPV` | UNCHANGED |
| G38 | E038 / PARTNER | `PPVPPPPPP` | `PPVPPPPPP` | UNCHANGED |
| G39 | E039 / PARTNER | `PPPPPVPPP` | `PPPPPVPPP` | UNCHANGED |
| G40 | E040 / PARTNER | `PPPVPPPPP` | `PPPVPPPPP` | UNCHANGED |
| G41 | E041 / PARTNER | `PPPPVPPPP` | `PPPPVPPPP` | UNCHANGED |
| G42 | E042 / PARTNER | `PPVPPPPPP` | `PPPPPPPPP` | APPROVED Q03 |
| G43 | E043 / PARTNER | `PPPPUPPUU` | `PPVPUPPUU` | APPROVED Q03 |
| G44 | E044 / PARTNER | `PPPPPPVPP` | `PPPPPPVPP` | UNCHANGED |
| G45 | E045 / PARTNER | `PPPPPPPMV` | `PPPPPPPMV` | UNCHANGED |
| G46 | E046 / PARTNER | `PPPPPPVVP` | `PPPPPPVVP` | UNCHANGED |
| G47 | E047 / PARTNER | `PVAPPPPPA` | `PVAPPPPPA` | UNCHANGED |
| G48 | E048 / PARTNER | `PPPPUPPUU` | `PPPPUPPUU` | UNCHANGED |
| **G49** | **All 48 events** | **432 outcomes: P376,V30,A9,M4,U12,K1** | **432 outcomes: P376,V30,A9,M4,U12,K1** | **6 approved Q03, 0 unexpected** |
| **G50** | **Release acceptance** | Baseline preserved, source 48 | v2 golden/parity must PASS | **Performance & approvals: NOT_MEASURED/HOLD until live execution** |

**Do not infer** v1 and v2 are equivalent just because both show P376/V30. G10/G11/G26/G27/G42/G43 intentionally differ, while all other G rows must match across all 9 statuses.

### 23.3. SQL Golden Signature Comparison (Expected: 0 Rows)

~~~sql
WITH expected(
    event_id,policy_version,expected_signature
) AS (
 VALUES
    ('E001','v1','PPPPPPPPP'),
    ('E001','v2','PPPPPPPPP'),
    ('E002','v1','PPPPPPPPP'),
    ('E002','v2','PPPPPPPPP'),
    ('E003','v1','PPPPPPPPP'),
    ('E003','v2','PPPPPPPPP'),
    ('E004','v1','PVAPPPPPA'),
    ('E004','v2','PVAPPPPPA'),
    ('E005','v1','PPPPPPPPV'),
    ('E005','v2','PPPPPPPPV'),
    ('E006','v1','PPVPPPPPP'),
    ('E006','v2','PPVPPPPPP'),
    ('E007','v1','PPPPPPPPP'),
    ('E007','v2','PPPPPPPPP'),
    ('E008','v1','PPPVPPPPP'),
    ('E008','v2','PPPVPPPPP'),
    ('E009','v1','PPPPVPPPP'),
    ('E009','v2','PPPPVPPPP'),
    ('E010','v1','PPVPPPPPP'),
    ('E010','v2','PPPPPPPPP'),
    ('E011','v1','PPPPPPPPP'),
    ('E011','v2','PPVPPPPPP'),
    ('E012','v1','PPPPPPVPP'),
    ('E012','v2','PPPPPPVPP'),
    ('E013','v1','VPPPPMPPP'),
    ('E013','v2','VPPPPMPPP'),
    ('E014','v1','PPPPPPPMP'),
    ('E014','v2','PPPPPPPMP'),
    ('E015','v1','PPPPPPPVP'),
    ('E015','v2','PPPPPPPVP'),
    ('E016','v1','PPPPUPPUU'),
    ('E016','v2','PPPPUPPUU'),
    ('E017','v1','PPPPPPPPP'),
    ('E017','v2','PPPPPPPPP'),
    ('E018','v1','PPPPPPPPP'),
    ('E018','v2','PPPPPPPPP'),
    ('E019','v1','PPPPPPPPP'),
    ('E019','v2','PPPPPPPPP'),
    ('E020','v1','PVAPPPPPA'),
    ('E020','v2','PVAPPPPPA'),
    ('E021','v1','PPPPPPPPV'),
    ('E021','v2','PPPPPPPPV'),
    ('E022','v1','PPVPPPPPP'),
    ('E022','v2','PPVPPPPPP'),
    ('E023','v1','PPPPPPPPP'),
    ('E023','v2','PPPPPPPPP'),
    ('E024','v1','PPPVPPPPP'),
    ('E024','v2','PPPVPPPPP'),
    ('E025','v1','PPPPVPPPP'),
    ('E025','v2','PPPPVPPPP'),
    ('E026','v1','PPVPPPPPP'),
    ('E026','v2','PPPPPPPPP'),
    ('E027','v1','PPPPPPPPP'),
    ('E027','v2','PPVPPPPPP'),
    ('E028','v1','PPPPPPVPP'),
    ('E028','v2','PPPPPPVPP'),
    ('E029','v1','PPPPPPPVP'),
    ('E029','v2','PPPPPPPVP'),
    ('E030','v1','PPPPPPKPP'),
    ('E030','v2','PPPPPPKPP'),
    ('E031','v1','PPPPPPPMP'),
    ('E031','v2','PPPPPPPMP'),
    ('E032','v1','PPPPUPPUU'),
    ('E032','v2','PPPPUPPUU'),
    ('E033','v1','PPPPPPPPP'),
    ('E033','v2','PPPPPPPPP'),
    ('E034','v1','PPPPPPPPP'),
    ('E034','v2','PPPPPPPPP'),
    ('E035','v1','PPPPPPPPA'),
    ('E035','v2','PPPPPPPPA'),
    ('E036','v1','PVAPPPPPA'),
    ('E036','v2','PVAPPPPPA'),
    ('E037','v1','PPPPPVPPV'),
    ('E037','v2','PPPPPVPPV'),
    ('E038','v1','PPVPPPPPP'),
    ('E038','v2','PPVPPPPPP'),
    ('E039','v1','PPPPPVPPP'),
    ('E039','v2','PPPPPVPPP'),
    ('E040','v1','PPPVPPPPP'),
    ('E040','v2','PPPVPPPPP'),
    ('E041','v1','PPPPVPPPP'),
    ('E041','v2','PPPPVPPPP'),
    ('E042','v1','PPVPPPPPP'),
    ('E042','v2','PPPPPPPPP'),
    ('E043','v1','PPPPUPPUU'),
    ('E043','v2','PPVPUPPUU'),
    ('E044','v1','PPPPPPVPP'),
    ('E044','v2','PPPPPPVPP'),
    ('E045','v1','PPPPPPPMV'),
    ('E045','v2','PPPPPPPMV'),
    ('E046','v1','PPPPPPVVP'),
    ('E046','v2','PPPPPPVVP'),
    ('E047','v1','PVAPPPPPA'),
    ('E047','v2','PVAPPPPPA'),
    ('E048','v1','PPPPUPPUU'),
    ('E048','v2','PPPPUPPUU')
), actual AS (
 SELECT
   event_id,policy_version,
   STRING_AGG(
     CASE status
       WHEN 'PASS' THEN 'P'
       WHEN 'VIOLATION' THEN 'V'
       WHEN 'NOT_APPLICABLE_BAD_AMOUNT' THEN 'A'
       WHEN 'NOT_APPLICABLE_MISSING_KEY' THEN 'M'
       WHEN 'UNKNOWN_REFERENCE' THEN 'U'
       WHEN 'UNKNOWN_CLOCK_SKEW' THEN 'K'
       ELSE '?'
     END,
     '' ORDER BY rule_id
   ) AS actual_signature
 FROM dq_reg_outcomes
 GROUP BY event_id,policy_version
)
SELECT
    COALESCE(e.event_id,a.event_id) AS event_id,
    COALESCE(e.policy_version,a.policy_version)
      AS policy_version,
    e.expected_signature,
    a.actual_signature
FROM expected AS e
FULL OUTER JOIN actual AS a
  ON a.event_id=e.event_id
 AND a.policy_version=e.policy_version
WHERE e.expected_signature
      IS DISTINCT FROM a.actual_signature
ORDER BY event_id,policy_version;
~~~

**Expected: 0 rows.** If a version evaluates only 8 rules, its 8-character vector fails against the 9-character golden. Extra unexpected events are caught by `FULL OUTER JOIN`. Even if a duplicated event×rule and a missing rule happen to cancel out to 9 characters, the dedicated **key cardinality check in Section 9.1** catches it independently without relying on non-cancellation.

### 23.4. G49: Independent Aggregate, Never Replacing Per-Event Tests

~~~sql
SELECT
   policy_version,
   COUNT(*) AS total,
   COUNT(*) FILTER (WHERE status='PASS') AS p,
   COUNT(*) FILTER (WHERE status='VIOLATION') AS v,
   COUNT(*) FILTER (
     WHERE status='NOT_APPLICABLE_BAD_AMOUNT'
   ) AS a,
   COUNT(*) FILTER (
     WHERE status='NOT_APPLICABLE_MISSING_KEY'
   ) AS m,
   COUNT(*) FILTER (
     WHERE status='UNKNOWN_REFERENCE'
   ) AS u,
   COUNT(*) FILTER (
     WHERE status='UNKNOWN_CLOCK_SKEW'
   ) AS k,
   (
     COUNT(*)=432
     AND COUNT(*) FILTER (WHERE status='PASS')=376
     AND COUNT(*) FILTER (WHERE status='VIOLATION')=30
     AND COUNT(*) FILTER (
       WHERE status='NOT_APPLICABLE_BAD_AMOUNT'
     )=9
     AND COUNT(*) FILTER (
       WHERE status='NOT_APPLICABLE_MISSING_KEY'
     )=4
     AND COUNT(*) FILTER (
       WHERE status='UNKNOWN_REFERENCE'
     )=12
     AND COUNT(*) FILTER (
       WHERE status='UNKNOWN_CLOCK_SKEW'
     )=1
   ) AS golden_g49_pass
FROM dq_reg_outcomes
GROUP BY policy_version
ORDER BY policy_version;
~~~

Expected: two rows (v1/v2) both with `golden_g49_pass=TRUE`. Even so, this remains only a **population histogram** and cannot catch swapped statuses; G01–G48 and the approved-delta symmetric comparison are mandatory.

### 23.5. G50: Release Acceptance Cannot Be Assumed

G50 requires:
1. 48 source events, nine rules, expected manifest, and reference snapshots.
2. 864 complete outcomes matching per-event goldens.
3. Six approved Q03 pairs with zero unexpected changes.
4. NAIVE/CACHED parity (0 mismatches) and cross-language verification.
5. Java/PostgreSQL **actually executed at runtime** in an approved environment, with failure logs and raw benchmark samples recorded.
6. Load/cold/warm/soak runs measuring p50/p95/p99/throughput, memory, GC, CPU, reference I/O, and source lag.
7. SLO gates, risk owners, reviewer/canary exposure, and rollback readiness.
8. Shadow followed by canary; never grant blocking authority to a candidate evaluator by assumption.

Because this lesson includes neither live performance logs nor production signatures, G50 currently stands at **NOT_MEASURED/HOLD**, not PASS. That is a responsible conclusion, not a flaw in the golden dataset.

### 23.6. Additional Adversarial Regression Tests

| Fault/Mutation | Expected Outcome |
|---|---|
| E001 order_id→NULL | Q01 V, Q06 M |
| E004 raw `oops` | Q02 V, Q03/Q09 A |
| E020 raw `12,34` | Q02 V, no locale parsing |
| E036 raw `15.005` | Q02 V, no ROUNDing |
| E047 leading whitespace | Q02 V, no TRIMming |
| Exact trailing zeros `10.000` | Q02 P if value unchanged |
| Negative SALE amount | Q03 V in both v1 and v2 |
| Negative REFUND | v1 Q03 V, v2 Q03 P |
| Positive REFUND | v1 Q03 P, v2 Q03 V |
| Invalid amount + reference PENDING | Q09 UNKNOWN per precedence |
| Unsupported XYZ matching ledger XYZ | Q04 V, Q05 P when FINAL |
| USD vs EUR when reference PENDING | Q05 U, not V |
| Same order O037 in two logical events | Q06 V on both |
| Null business order ID | Q01 V, Q06 M |
| Received before event | Q07 K, not PASS |
| Customer key NULL | Q08 M |
| Final customer ref missing | Q08 V |
| Ledger amount NaN | Q09 A |
| Source amount vs ledger mismatch | Q09 V |
| Identical physical retry | Same logical status, no double counting |
| Same event ID conflicting payload | Reject conflict, not last-write-wins |
| Reference outage/timeout | Explicit UNKNOWN/ERROR, never false PASS |
| v2 change outside Q03 | STOP_UNAPPROVED_DELTA |
| CACHED drops any rule | Golden/cardinality regression FAIL |
| Good p95 with missing data | STOP correctness, do not release |
| No performance measurements | HOLD_NOT_MEASURED |
| No business sign-off | HOLD_GOVERNANCE |

## 24. Handoff and Technical Verification Checklist

- [ ] Source manifest, source IDs/revisions, policy/ref snapshots, and cutoff are locked.
- [ ] 48 source events form 3 batches × 16, each row carrying an immutable event ID.
- [ ] Logical event ID and business order key are kept distinct.
- [ ] All 9 rules map cleanly across the six DATA_QUALITY dimensions and referential integrity.
- [ ] Q01 handles `order_id=NULL`; Q06 detects duplicates across the full frozen population.
- [ ] Strict ASCII decimal parser performs zero TRIM/ROUND on invalid inputs.
- [ ] `BigDecimal`/`NUMERIC` exact comparison avoids binary `double` for money.
- [ ] Q03 v1/v2 differentiates by business kind SALE/REFUND.
- [ ] The six approved Q03 before/after pairs carry owner/reference/version.
- [ ] Rules outside Q03 show zero semantic shifts between v1 and v2.
- [ ] PENDING references stay UNKNOWN rather than collapsing into PASS/VIOLATION.
- [ ] Q07 preserves negative clock skew separately instead of clamping to 0.
- [ ] Q08 enforces customer-null NOT_APPLICABLE before reference lookup.
- [ ] Q09 keeps invalid-ledger and unknown-reference outcomes in the denominator.
- [ ] Input validation never drops events from the manifest population.
- [ ] All 864 expected key slots have exactly one outcome with zero extra keys.
- [ ] Each version emits 432 outcomes totaling P376, V30, A9, M4, U12, K1.
- [ ] Per-batch totals match 144 outcomes per version.
- [ ] SQL expected signatures and Java frozen goldens match all 48×2 cases.
- [ ] G01–G48 are checked per event rather than relying only on G49 status totals.
- [ ] Expected-vs-actual approved delta symmetric difference returns 0 rows.
- [ ] NAIVE/CACHED within policy v2 show 0 status differences.
- [ ] Event reordering leaves per-ID results unchanged.
- [ ] Identical physical retries deduplicate while conflicting payloads reject.
- [ ] Expanded performance workload has 48,000 unique event IDs.
- [ ] Expanded duplicate keys total exactly 1,000 O037-copies and 2,000 rows.
- [ ] Expanded malformed source amounts total exactly 4,000 rows.
- [ ] Expanded workload never unintentionally alters source mix or reference finality.
- [ ] PostgreSQL EXPLAIN explicitly scopes only the hotspot rather than claiming full pipeline coverage.
- [ ] Java benchmark executes all 9 rules without dropping failing outcomes for speed.
- [ ] Warm-up, repeated trials, and alternating measurement order are applied.
- [ ] Raw samples, p50/p95/p99, throughput, and environment metadata are persisted.
- [ ] Seven trials are never represented as reliable production tail latency estimates.
- [ ] Heap/GC/CPU/DB buffers/spill, source lag, and throughput are evaluated together.
- [ ] Production SLO targets have owners rather than copying synthetic exercise figures.
- [ ] Fault injection covers reference outage, evaluator error, and backlog/sink failure.
- [ ] Performance PASS is granted only after measured results with full provenance.
- [ ] Event/customer IDs and PII are never placed in metric labels.
- [ ] Evidence ledger captures rule/source/config versions, run ID, and reviewer status.
- [ ] SHADOW rollout imposes zero new blocks/holds while legacy checks stay active.
- [ ] Canary actual exposure tracks SLOs and false blocks.
- [ ] Rollback tracks held/blocked inventory and performs authorized idempotent release.
- [ ] All 30 exercises A–AD and 50 golden tests G01–G50 are verified.
- [ ] Never prematurely claim STEP 6 Content QA, live Java/PostgreSQL execution, or production release completion.

## 25. Summary

1. **Regression testing must check event×rule×version**, not just PASS/FAIL totals. Both v1 and v2 of this fixture total 376 PASS and 30 VIOLATION, while six Q03 statuses validly inverted.
2. **Every intentional change needs a before/after allowlist**, approving exactly the six REFUND cases while rejecting any change outside Q03.
3. **Population conservation checks are as critical as predicate checks.** 48 events×9 rules×2 versions=864 dispositions; missing or duplicated slots must FAIL even when summary counts happen to match.
4. **UNKNOWN and NOT_APPLICABLE are not PASS.** PENDING ledger/customer lookups and negative clock skew must retain their statuses; malformed amounts must never be coerced to valid via trim/round.
5. **Measure performance only after semantics are proven right.** NAIVE and CACHED must return identical results on v2; SQL query-plan microbenchmarks and Java full-rule benchmarks require explicit boundaries, identical workloads, and matching outcome counts.
6. **48,000 expanded events test the load generator** without representing live traffic; data generation must preserve per-source anomalies and duplicate business-key grouping.
7. **Actual measurements differ from illustrative thresholds.** Java's p50/p95/throughput exist only after real execution; never fabricate them in docs to claim an SLO pass.
8. **Release is an evidence-backed governance decision** covering correctness, reference authority, coverage, measured performance, business approvals, shadow/canary, and rollback.
9. **DATA_QUALITY integrated practice** validates completeness, validity, accuracy, consistency, uniqueness, and timeliness together—improving a validator succeeds only when it is **faster (where proven), preserves exact data semantics, and creates zero unintended blocking risk**.
