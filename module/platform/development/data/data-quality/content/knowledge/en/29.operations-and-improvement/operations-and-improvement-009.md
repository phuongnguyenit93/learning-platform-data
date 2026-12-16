# Reviewing Low-Value Rules and Closing Control Gaps

## Learning Objectives

In the **Operations and Improvement** chapter of **DATA_QUALITY**, a quality-control portfolio cannot simply grow rule counts quarter after quarter. Multiple rules can flag the same defective record, burning resources without increasing detection capability. Conversely, a rule that rarely or never fires an alert may still serve as a critical safety barrier, while high-impact business defects remain uncovered. This lesson guides you through **evaluating control value, verifying overlap scope, and designing gap closures** backed by evidence, clear ownership, and safe rollout mechanisms.

Upon completion, learners will be able to:

1. Distinguish a rule's **alert frequency**, **incremental detection value**, **materiality**, **evidence quality**, **operational cost**, and **substitutability**.
2. Avoid concluding that a rule with **0 hits** is useless when it guards against rare yet severe events or when upstream gates keep data clean.
3. Measure overlap by **business event/revision** across the exact same population, run version, and period — never inferring global equivalence from a single sample match.
4. Compute **distinct flagged IDs, incremental unique findings**, overlap, union coverage, audited true/false positives, and unreviewed portions.
5. Discover control gaps via business lineage and gap matrices across the six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
6. Use a simulated dataset of **48 events, 8 rules (6 active and 2 candidates), and 30 independent review labels** for PostgreSQL calculations.
7. Use Java 17 to cross-check the same source events, rules, and review labels with per-rule and per-event assertions.
8. Distinguish non-FINAL references, inapplicable rules, inconclusive/missing reviews, and confirmed false positives.
9. Compute estimated costs in consistent units without treating low or high cost as the sole criterion for enabling or retiring controls.
10. Draft a **deprecation/suppression plan** with compensating controls, risk approvals, shadow comparisons, rollback, and audit trails.
11. Prioritize control gaps by business impact, blast radius, source finality, coverage, ownership, and false-block risk.
12. Build reproducible decision records, review cadences, dashboards, and continuous-improvement runbooks.

## 1. Operational Problem: More Rules Does Not Mean Better Quality

A large rule catalog frequently shows symptoms such as:

- Dozens of rules checking the same decimal format on the same column.
- A noisy rule firing alerts routinely yet always ignored due to known business exceptions.
- A rule that has never flagged a violation and nobody knows whether it still runs.
- A rule touching many rows that never changes operational decisions because another rule already blocked them earlier.
- Pipelines slowed by reference-service calls over millions of rows without measuring incremental defects caught.
- Metrics reporting strictly `PASS/FAIL`, hiding which records went unevaluated because sources were not FINAL.
- Detecting valid `currency='USD'`, yet **failing to verify whether source currency matches the ledger**.
- Checking `customer_id IS NOT NULL`, yet **failing to verify whether the customer actually exists in the authoritative reference**.

Avoid two symmetric mistakes:

1. **Keeping every rule forever:** causes duplication, compute overhead, alert fatigue, higher evaluator error risk, and diffused ownership.
2. **Deleting a rule solely for low hit counts:** risks removing mandatory controls, especially when data looks clean precisely because upstream guards prevent defects.

A proper review asks: **What does this rule protect, over which population, does it add confirmed findings, is there an equivalent control, and what risk goes undetected if we remove it?**

### 1.1. Outcomes of a Review Cycle

A review is not a binary table of "keep / delete". Dispositions include:

| Disposition | Meaning |
|---|---|
| **KEEP_CRITICAL** | Few or zero hits yet protects severe/mandatory risk |
| **KEEP_WITH_IMPROVEMENT** | Useful, but needs scope fixes, FP reduction, latency optimization, or threshold tuning |
| **MERGE_CANDIDATE** | Signs of overlap and merge potential; requires equivalence verification |
| **DEPRECATE_CANDIDATE** | Proven low marginal value backed by compensating controls |
| **GAP_CANDIDATE** | Uncovered critical business invariant |
| **SHADOW_VALIDATE** | Simulate new or replacement rule without blocking production |
| **HOLD_REFERENCE_REMEDIATION** | Cannot validate due to broken reference or finality issues |
| **REQUIRE_BUSINESS_APPROVAL** | Decision depends on risk owner, never inferred solely from SQL |
| **NOT_ASSESSED** | Missing ground truth, source manifest, or evidence |

These dispositions are design classifications; not every rule must be forced immediately into a terminal state.

## 2. Defining a Rule's Value

### 2.1. Value Layers That Must Not Be Mixed

| Layer | Question | Example |
|---|---|---|
| Detection | Which records does it flag? | R02 catches 4 bad decimal inputs |
| Incremental detection | Which extra records does it catch beyond the rest? | R03 flags the exact same 4 IDs as R02 — 0 novel catches in the fixture |
| Confirmed accuracy | Do independent reviewers confirm real defects vs. false alarms? | R08 has 2 BAD and 1 GOOD among reviewed hits |
| Exposure / criticality | If missed, what is the business blast radius? | Missing `order_id` can break audits |
| Prevention value | Could 0 incidents mean upstream blocked defects first? | R01 has 0 hits thanks to schema `NOT NULL` |
| Operational cost | Compute, latency, alert fatigue, manual triage | Reference JOIN costs more than in-process parsing |
| Explainability | Are rule version, reason code, and source snapshot captured? | Reviewers need evidence to verify |
| Robustness | Does it handle source drift, late references, and replays safely? | Referential check returns UNKNOWN when catalog is PENDING |
| Maintainability | Are owner, tests, migrations, and rollback in place? | Unowned rules fail badly during incidents |

**Hit counts do not directly equal confirmed defects.** A rule with 100 hits where 80 are unreviewed cannot be called "100 confirmed defects".

### 2.2. Marginal Value When Adding or Removing a Rule

Let \(F_r\) be the set of **logical event IDs** flagged `VIOLATION` by rule \(r\) within the same source/cutoff, and \(S\) be the rule set under consideration. Total captured findings:

\[
U(S)=\bigcup_{r\in S}F_r.
\]

**Marginal value of adding \(r\)**:

\[
\mathrm{additive\_findings}(r\mid S)=|F_r\setminus U(S)|.
\]

**Risk of removing \(r\) from existing set \(S\)** (leave-one-out):

\[
\mathrm{lost\_unique\_findings}(r\mid S)
=\bigl|F_r\setminus U(S\setminus\{r\})\bigr|.
\]

These two measures **differ**: sequential ordering attributes ordered marginal gains, whereas retirement evaluation must compare **against all remaining active rules**. Never assume equivalence just because two rules share outputs over one week of data.

### 2.3. Overlap, Jaccard, and Limits of Inference

For two rules A and B:

\[
\mathrm{Jaccard}(A,B)=\frac{|F_A\cap F_B|}{|F_A\cup F_B|}.
\]

- If both A and B flag zero records, the denominator is 0. Report **NOT_APPLICABLE**, never forcing Jaccard = 1 or 0.
- 100% overlap on 48 events **only proves sample-equivalence**, not predicate equivalence across all possible inputs.
- Two rules may overlap in detection yet differ in **severity, ownership, message, grain, timeliness, or action** — merging requires testing all of those attributes.
- Validation sets must include unseen sources, boundary inputs, schema changes, reference outages, backfills, and replays.

### 2.4. Risk Value Cannot Be Computed by Raw Counts Alone

A single row missing an order key can break audits or downstream reconciliations — far worse than many formatting quirks with zero consumer impact. A reference framing:

\[
\mathrm{expected\_loss}
\approx P(\mathrm{missed\ incident})
\times \mathrm{business\ impact}.
\]

However, probabilities and impacts require **incident/owner evidence**, never fabricated from fixture hit counts. Where ground truth is absent, record UNKNOWN and investigate rather than defaulting value to zero.

## 3. Rule Catalog and Mandatory Profile

### 3.1. Minimum Metadata per Rule

| Field | Role |
|---|---|
| `rule_id, version` | Identifies the control and predicate version |
| `dataset, source_system, grain` | Target population scope |
| `dimension, business_invariant` | Protected quality dimension and consumption need |
| `input_fields, reference_dependencies` | Lineage and authoritative sources |
| `applicability, missing/unknown handling` | Denominator and failure semantics |
| `severity, data_criticality` | Blast-radius rating |
| `evaluator_owner, business_owner, steward` | Owners of code, contract, and source |
| `status, enforcement_mode` | `ACTIVE/SHADOW/RETIRED` and effective action |
| `cost_unit, latency_slo` | Standardized performance tracking |
| `violation/coverage/exception metrics` | Evidence of control value |
| `tests, last_reviewed_at, approved_by` | Regression and audit trail |
| `compensating_controls, rollback_ref` | Safeguards for merging or retiring |

Never infer predicate semantics from a rule's name like `check_amount`. Two differently named rules might check the same column before vs. after normalization; dropping one loses visibility at that checkpoint.

### 3.2. Simulated Rule Portfolio Table

| ID | Status | Check | Dimension | Synthetic cost units / 1,000 events |
|---|---|---|---|---:|
| R01 | ACTIVE | `order_id` present | Completeness | 2 |
| R02 | ACTIVE | `amount_text` lexical decimal + scale 2 | Validity | 12 |
| R03 | ACTIVE | Parse amount + exact scale guard | Validity | 18 |
| R04 | ACTIVE | Parsed amount non-negative | Validity | 5 |
| R05 | ACTIVE | `currency` within product's USD/EUR list | Consistency/validity | 4 |
| R06 | ACTIVE | `customer_id` present | Completeness | 6 |
| R07 | CANDIDATE | Currency matches ledger at FINAL snapshot | Consistency/accuracy | 40 |
| R08 | CANDIDATE | Customer exists in reference at FINAL snapshot | Referential consistency | 55 |

**Cost units are synthetic comparative indices, not real runtime benchmarks.** Baseline active total = `2 + 12 + 18 + 5 + 4 + 6 = 47 units / 1,000 events`; adding both candidates yields **142 units / 1,000 events**. R03 costs 18 units, yet must not be retired simply for expense until proven replaceable by R02 across every source and period.

### 3.3. Data Layers That Must Be Kept Separate

- **Source / manifest population:** all logical events per batch/source/revision, not merely rows surviving a parser.
- **Rule applicability:** e.g., R08 cannot verify customer FK when `customer_id` is NULL; missing keys belong to R06.
- **Rule evaluation status:** `PASS`, `VIOLATION`, `UNKNOWN_NOT_FINAL`, `NOT_APPLICABLE`, `ERROR_EVALUATING`.
- **Independent reviewed truth:** `BAD`/`GOOD` only with evidence and authorized reviewers; `UNREVIEWED` does not mean `GOOD`.
- **Applied action:** publish/hold/block driven by gates and rollout config versions — excluded from this review-only fixture.
- **Financial / business outcome:** real loss or exposure, measured separately where absent from source rows.

## 4. Synthetic Data Contract and Reference Truth

### 4.1. Grain and Source Table

This lesson uses **48 events E001–E048**, each with a technical `order_id` and a single assumed logical revision. Each source contributes 16 events:
- `B01 / WEB`: E001–E016.
- `B02 / POS`: E017–E032.
- `B03 / PARTNER`: E033–E048.

Five key fields:
- `amount_text` is raw decimal text **neither rounded nor trimmed automatically**.
- `currency` is the source event code; `ledger_currency` is the synced reconciliation ledger code for that event/snapshot.
- `customer_id` may be NULL; `customer_in_ref` simulates catalog lookup output (untrusted if self-reported by producers).
- `reference_state` (`FINAL` or `PENDING`) determines whether R07/R08 are eligible to judge.
- `review_label` is **excluded from the source table**: an independent reviewer table supplies it so rule outputs cannot act as their own ground truth.

The fixture holds no real PII or payment details. In production, source/ledger joins match on business keys, as-of times, snapshot versions, and finality checks; simplified flags keep the focus on portfolio review mechanics.

### 4.2. Intentional Test Cases

| Case group | IDs | Expected behavior |
|---|---|---|
| Lexical/scale decimal errors | E004, E020, E036, E047 | R02 and R03 both hit 4 times |
| Negative amounts | E006, E022, E038, E046 | R04 hits 4 times |
| Currency outside product whitelist | E008, E024, E040, E044 | R05 hits 4 times |
| Customer ID NULL | E014, E030, E042 | R06 hits 3 times |
| Source vs. ledger currency mismatch | E009, E025, E041, E048 | R07 hits 3 times + E048 UNKNOWN |
| Customer missing in reference | E011, E027, E039, E045 | R08 hits 4 times |
| Reference not FINAL | E012, E028, E043, E048 | R07/R08 UNKNOWN (unless R08 is N/A for missing FK; none here) |
| Order ID NULL | **None** | R01 has 0 hits; remains a critical control |

In reviewed truth, **E039 is confirmed GOOD** despite R08 flagging `VIOLATION`: the reference was marked FINAL yet missed a valid customer per independent review. This is a **confirmed false positive / reference source defect**, blocking promotion of R08 to enforcement.

### 4.3. Complete 48-Event Summary Table

The `␠` symbol marks **one leading space in raw amount** on E047 (preserved literally in SQL and Java). The `In ref` T/F column represents simulated customer lookup output. `GOOD/BAD/UNREVIEWED` labels are shown here from the reviewer table **for learner cross-checking**, not as columns exposed to the rule evaluator.

| ID | Batch | Source | Amount raw | Currency / Ledger | Customer | In ref | Ref state | Review |
|---|---|---|---|---|---|---|---|---|
| E001 | B01 | WEB | `101.00` | USD/USD | C001 | T | FINAL | GOOD |
| E002 | B01 | WEB | `102.00` | USD/USD | C002 | T | FINAL | GOOD |
| E003 | B01 | WEB | `103.00` | USD/USD | C003 | T | FINAL | GOOD |
| E004 | B01 | WEB | `oops` | USD/USD | C004 | T | FINAL | BAD |
| E005 | B01 | WEB | `105.00` | USD/USD | C005 | T | FINAL | GOOD |
| E006 | B01 | WEB | `-9.00` | USD/USD | C006 | T | FINAL | BAD |
| E007 | B01 | WEB | `107.00` | USD/USD | C007 | T | FINAL | GOOD |
| E008 | B01 | WEB | `108.00` | XYZ/XYZ | C008 | T | FINAL | BAD |
| E009 | B01 | WEB | `109.00` | USD/EUR | C009 | T | FINAL | BAD |
| E010 | B01 | WEB | `110.00` | USD/USD | C010 | T | FINAL | GOOD |
| E011 | B01 | WEB | `111.00` | USD/USD | C011 | F | FINAL | BAD |
| E012 | B01 | WEB | `112.00` | USD/USD | C012 | T | PENDING | UNREVIEWED |
| E013 | B01 | WEB | `113.00` | USD/USD | C013 | T | FINAL | UNREVIEWED |
| E014 | B01 | WEB | `114.00` | USD/USD | `NULL` | T | FINAL | UNREVIEWED |
| E015 | B01 | WEB | `115.00` | USD/USD | C015 | T | FINAL | UNREVIEWED |
| E016 | B01 | WEB | `116.00` | USD/USD | C016 | T | FINAL | UNREVIEWED |
| E017 | B02 | POS | `117.00` | USD/USD | C017 | T | FINAL | GOOD |
| E018 | B02 | POS | `118.00` | USD/USD | C018 | T | FINAL | GOOD |
| E019 | B02 | POS | `119.00` | USD/USD | C019 | T | FINAL | GOOD |
| E020 | B02 | POS | `12,34` | USD/USD | C020 | T | FINAL | BAD |
| E021 | B02 | POS | `121.00` | USD/USD | C021 | T | FINAL | GOOD |
| E022 | B02 | POS | `-4.00` | USD/USD | C022 | T | FINAL | BAD |
| E023 | B02 | POS | `123.00` | USD/USD | C023 | T | FINAL | GOOD |
| E024 | B02 | POS | `124.00` | GBP/GBP | C024 | T | FINAL | BAD |
| E025 | B02 | POS | `125.00` | USD/EUR | C025 | T | FINAL | BAD |
| E026 | B02 | POS | `126.00` | USD/USD | C026 | T | FINAL | GOOD |
| E027 | B02 | POS | `127.00` | USD/USD | C027 | F | FINAL | BAD |
| E028 | B02 | POS | `128.00` | USD/USD | C028 | T | PENDING | UNREVIEWED |
| E029 | B02 | POS | `129.00` | USD/USD | C029 | T | FINAL | UNREVIEWED |
| E030 | B02 | POS | `130.00` | USD/USD | `NULL` | T | FINAL | UNREVIEWED |
| E031 | B02 | POS | `131.00` | USD/USD | C031 | T | FINAL | UNREVIEWED |
| E032 | B02 | POS | `132.00` | USD/USD | C032 | T | FINAL | UNREVIEWED |
| E033 | B03 | PARTNER | `133.00` | USD/USD | C033 | T | FINAL | GOOD |
| E034 | B03 | PARTNER | `134.00` | USD/USD | C034 | T | FINAL | GOOD |
| E035 | B03 | PARTNER | `135.00` | USD/USD | C035 | T | FINAL | GOOD |
| E036 | B03 | PARTNER | `12.345` | USD/USD | C036 | T | FINAL | BAD |
| E037 | B03 | PARTNER | `137.00` | USD/USD | C037 | T | FINAL | GOOD |
| E038 | B03 | PARTNER | `-6.00` | USD/USD | C038 | T | FINAL | BAD |
| E039 | B03 | PARTNER | `139.00` | USD/USD | C039 | F | FINAL | GOOD |
| E040 | B03 | PARTNER | `140.00` | JPY/JPY | C040 | T | FINAL | BAD |
| E041 | B03 | PARTNER | `141.00` | USD/EUR | C041 | T | FINAL | UNREVIEWED |
| E042 | B03 | PARTNER | `142.00` | USD/USD | `NULL` | T | FINAL | UNREVIEWED |
| E043 | B03 | PARTNER | `143.00` | USD/USD | C043 | T | PENDING | UNREVIEWED |
| E044 | B03 | PARTNER | `144.00` | XYZ/XYZ | C044 | T | FINAL | UNREVIEWED |
| E045 | B03 | PARTNER | `145.00` | USD/USD | C045 | F | FINAL | UNREVIEWED |
| E046 | B03 | PARTNER | `-7.00` | USD/USD | C046 | T | FINAL | UNREVIEWED |
| E047 | B03 | PARTNER | `␠10.00` | USD/USD | C047 | T | FINAL | UNREVIEWED |
| E048 | B03 | PARTNER | `148.00` | USD/EUR | C048 | T | PENDING | UNREVIEWED |

### 4.4. Biased Reviewer Coverage

Across the 48 events:
- **30** are reviewed: **13 BAD**, **17 GOOD**.
- **18** remain unreviewed.
- WEB has 11/16 reviewed; POS has 11/16; PARTNER has 8/16.
- All 4 PENDING records are UNREVIEWED.
- All three missing `customer_id` records are UNREVIEWED, so there is zero evidence to dismiss R06 as "useless".
- E039 is reviewed GOOD yet flagged by candidate R08 — investigate the catalog before enabling R08.

Review coverage is deliberately **non-representative** of the full population. Never treat `13/30` as the true defect rate across all 48 events without a published and verified sampling design.

## 5. Formulas for Portfolio Evaluation

### 5.1. Use Logical IDs Instead of Physical Delivery Counts

Networks with retries/backfills deliver the same event multiple times. Normalize rule-value counts by:
- Source system / tenant namespace.
- Business entity or event ID.
- Logical revision / correction.
- Snapshot / cutoff and rule version.

Never count two identical physical deliveries as two incremental catches. Where two revisions hold different business facts, evaluate them as distinct versions governed by **temporal contracts**.

### 5.2. Four Core Counts

Across the 48 logical IDs:
1. `rule_hit_count` = distinct IDs with `VIOLATION` from the rule.
2. `baseline_union` = unique IDs violated by at least one `ACTIVE` rule.
3. `candidate_incremental` = candidate hits lying **outside the baseline union**.
4. `leave_one_out_loss` = hits of an `ACTIVE` rule missed by all remaining `ACTIVE` rules.

Never use `SUM(rule_hit_count)` as the count of defective events; one event can violate multiple rules. In the fixture:
- R02 hits 4; R03 hits **the exact same four IDs**, making 8 rule-hits yet only 4 distinct events.
- The 6 ACTIVE rules produce **19 rule-hits**, yet only **15 distinct events**.
- R07 adds 3 new IDs and R08 adds 4 new IDs, expanding the union to **22 distinct events**.

### 5.3. Accuracy Backed by Independent Reviews

For rule \(r\):
- `reviewed_true_positive` = `VIOLATION` in rule \(r\) with `reviewer = BAD`.
- `reviewed_false_positive` = `VIOLATION` with `reviewer = GOOD`.
- `unreviewed_hits` = `VIOLATION` lacking an independent label.
- `reviewed_precision` = `TP / (TP + FP)` **strictly over reviewed findings**; when denominator is 0, return `NOT_ASSESSED`.
- `recall_on_reviewed` = BAD IDs caught by the union / all reviewed BAD IDs (same population). Applies strictly to the **reviewed subset**; never extrapolate system-wide recall under label bias.

Baseline: 15 unique flags have **9 reviewed BAD, 0 reviewed GOOD, 6 UNREVIEWED**. Adding R07/R08 yields 22 unique flags: **13 reviewed BAD, 1 reviewed GOOD, 8 UNREVIEWED**. That reveals **4 newly caught BAD events** per review alongside **1 confirmed false positive** and 2 unreviewed new flags — a signal to close gaps and complete truth validation, not to flip enforcement on immediately.

### 5.4. When a Rule Has Zero Reviewed BADs

R06 has 3 missing-customer findings, yet **all three are UNREVIEWED**. Reviewed precision is **NOT_ASSESSED**, **never 0%**, nor can we declare it caught 3 confirmed defects. Prioritize reviewing the missing-key cohort and business impact before considering retirement.

Likewise, R01 has 0 hits because all fixture rows carry `order_id`. Inspect upstream `NOT NULL` schemas, pre-DQ ingestion rejections, disaster recovery, source schema drift, boundary tests, and coverage alerts to judge its preventive value.

## 6. Golden Results: Current Portfolio and Two Gaps

### 6.1. Detected ID Sets

| Rule | Hits | Flagged IDs | Initial assessment |
|---|---:|---|---|
| R01 | 0 | — | Zero-hit critical control; **do not drop** |
| R02 | 4 | E004, E020, E036, E047 | Catches amount format/scale errors |
| R03 | 4 | E004, E020, E036, E047 | 100% overlap with R02 **in fixture** |
| R04 | 4 | E006, E022, E038, E046 | Catches negative amounts |
| R05 | 4 | E008, E024, E040, E044 | Catches out-of-policy currencies |
| R06 | 3 | E014, E030, E042 | Needs review; 100% unreviewed |
| R07 | 3 | E009, E025, E041 | Adds currency consistency check |
| R08 | 4 | E011, E027, E039, E045 | Adds referential check; 1 false positive |

### 6.2. Golden Totals

| Metric | Value |
|---|---:|
| Total logical events | **48** |
| Reviewed GOOD / BAD / UNREVIEWED | **17 / 13 / 18** |
| R01..R06 ACTIVE rule-hit occurrences | **19** |
| Baseline distinct flagged events | **15** |
| R02 ∩ R03 | **4** |
| R03 novel hits after R02 | **0** |
| R07 incremental to baseline | **3** |
| R08 incremental to baseline + R07 | **4** |
| Expanded distinct flagged events | **22** |
| Expanded flagged reviewed BAD | **13** |
| Expanded flagged reviewed GOOD | **1** |
| Expanded flagged UNREVIEWED | **8** |
| Unflagged reviewed BAD | **0** |
| Proposed full-rule cost index | **142 units / 1,000 events** |
| Baseline active-rule cost index | **47 units / 1,000 events** |
| Confirmed false-positive event | **E039 (R08)** |

Never conclude "100% population recall" from 0 unflagged reviewed BADs: only the **reviewed subset** holds 13 BADs (all caught by the expanded union), while 18 events remain unreviewed.

## 7. PostgreSQL 14+: Source Fixture and Reviewer Labels

### 7.1. Keep Source Table Separate From Truth Labels

The code uses `TEMP TABLE` within a PostgreSQL 14+ session without touching real tables. Run sequentially in a practice session. The synthetic `customer_in_ref` column mocks a lookup result; production must JOIN an authoritative catalog by key, temporal as-of, and finality.

~~~sql
CREATE TEMP TABLE dq_review_events (
    event_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    order_id TEXT,
    amount_text TEXT,
    currency TEXT NOT NULL,
    ledger_currency TEXT NOT NULL,
    customer_id TEXT,
    customer_in_ref BOOLEAN NOT NULL,
    reference_state TEXT NOT NULL
       CHECK (reference_state IN ('FINAL','PENDING'))
);

INSERT INTO dq_review_events(
    event_id,batch_id,source_system,order_id,amount_text,
    currency,ledger_currency,customer_id,customer_in_ref,
    reference_state
) VALUES
  ('E001', 'B01', 'WEB', 'O001', '101.00', 'USD', 'USD', 'C001', TRUE, 'FINAL'),
  ('E002', 'B01', 'WEB', 'O002', '102.00', 'USD', 'USD', 'C002', TRUE, 'FINAL'),
  ('E003', 'B01', 'WEB', 'O003', '103.00', 'USD', 'USD', 'C003', TRUE, 'FINAL'),
  ('E004', 'B01', 'WEB', 'O004', 'oops', 'USD', 'USD', 'C004', TRUE, 'FINAL'),
  ('E005', 'B01', 'WEB', 'O005', '105.00', 'USD', 'USD', 'C005', TRUE, 'FINAL'),
  ('E006', 'B01', 'WEB', 'O006', '-9.00', 'USD', 'USD', 'C006', TRUE, 'FINAL'),
  ('E007', 'B01', 'WEB', 'O007', '107.00', 'USD', 'USD', 'C007', TRUE, 'FINAL'),
  ('E008', 'B01', 'WEB', 'O008', '108.00', 'XYZ', 'XYZ', 'C008', TRUE, 'FINAL'),
  ('E009', 'B01', 'WEB', 'O009', '109.00', 'USD', 'EUR', 'C009', TRUE, 'FINAL'),
  ('E010', 'B01', 'WEB', 'O010', '110.00', 'USD', 'USD', 'C010', TRUE, 'FINAL'),
  ('E011', 'B01', 'WEB', 'O011', '111.00', 'USD', 'USD', 'C011', FALSE, 'FINAL'),
  ('E012', 'B01', 'WEB', 'O012', '112.00', 'USD', 'USD', 'C012', TRUE, 'PENDING'),
  ('E013', 'B01', 'WEB', 'O013', '113.00', 'USD', 'USD', 'C013', TRUE, 'FINAL'),
  ('E014', 'B01', 'WEB', 'O014', '114.00', 'USD', 'USD', NULL, TRUE, 'FINAL'),
  ('E015', 'B01', 'WEB', 'O015', '115.00', 'USD', 'USD', 'C015', TRUE, 'FINAL'),
  ('E016', 'B01', 'WEB', 'O016', '116.00', 'USD', 'USD', 'C016', TRUE, 'FINAL'),
  ('E017', 'B02', 'POS', 'O017', '117.00', 'USD', 'USD', 'C017', TRUE, 'FINAL'),
  ('E018', 'B02', 'POS', 'O018', '118.00', 'USD', 'USD', 'C018', TRUE, 'FINAL'),
  ('E019', 'B02', 'POS', 'O019', '119.00', 'USD', 'USD', 'C019', TRUE, 'FINAL'),
  ('E020', 'B02', 'POS', 'O020', '12,34', 'USD', 'USD', 'C020', TRUE, 'FINAL'),
  ('E021', 'B02', 'POS', 'O021', '121.00', 'USD', 'USD', 'C021', TRUE, 'FINAL'),
  ('E022', 'B02', 'POS', 'O022', '-4.00', 'USD', 'USD', 'C022', TRUE, 'FINAL'),
  ('E023', 'B02', 'POS', 'O023', '123.00', 'USD', 'USD', 'C023', TRUE, 'FINAL'),
  ('E024', 'B02', 'POS', 'O024', '124.00', 'GBP', 'GBP', 'C024', TRUE, 'FINAL'),
  ('E025', 'B02', 'POS', 'O025', '125.00', 'USD', 'EUR', 'C025', TRUE, 'FINAL'),
  ('E026', 'B02', 'POS', 'O026', '126.00', 'USD', 'USD', 'C026', TRUE, 'FINAL'),
  ('E027', 'B02', 'POS', 'O027', '127.00', 'USD', 'USD', 'C027', FALSE, 'FINAL'),
  ('E028', 'B02', 'POS', 'O028', '128.00', 'USD', 'USD', 'C028', TRUE, 'PENDING'),
  ('E029', 'B02', 'POS', 'O029', '129.00', 'USD', 'USD', 'C029', TRUE, 'FINAL'),
  ('E030', 'B02', 'POS', 'O030', '130.00', 'USD', 'USD', NULL, TRUE, 'FINAL'),
  ('E031', 'B02', 'POS', 'O031', '131.00', 'USD', 'USD', 'C031', TRUE, 'FINAL'),
  ('E032', 'B02', 'POS', 'O032', '132.00', 'USD', 'USD', 'C032', TRUE, 'FINAL'),
  ('E033', 'B03', 'PARTNER', 'O033', '133.00', 'USD', 'USD', 'C033', TRUE, 'FINAL'),
  ('E034', 'B03', 'PARTNER', 'O034', '134.00', 'USD', 'USD', 'C034', TRUE, 'FINAL'),
  ('E035', 'B03', 'PARTNER', 'O035', '135.00', 'USD', 'USD', 'C035', TRUE, 'FINAL'),
  ('E036', 'B03', 'PARTNER', 'O036', '12.345', 'USD', 'USD', 'C036', TRUE, 'FINAL'),
  ('E037', 'B03', 'PARTNER', 'O037', '137.00', 'USD', 'USD', 'C037', TRUE, 'FINAL'),
  ('E038', 'B03', 'PARTNER', 'O038', '-6.00', 'USD', 'USD', 'C038', TRUE, 'FINAL'),
  ('E039', 'B03', 'PARTNER', 'O039', '139.00', 'USD', 'USD', 'C039', FALSE, 'FINAL'),
  ('E040', 'B03', 'PARTNER', 'O040', '140.00', 'JPY', 'JPY', 'C040', TRUE, 'FINAL'),
  ('E041', 'B03', 'PARTNER', 'O041', '141.00', 'USD', 'EUR', 'C041', TRUE, 'FINAL'),
  ('E042', 'B03', 'PARTNER', 'O042', '142.00', 'USD', 'USD', NULL, TRUE, 'FINAL'),
  ('E043', 'B03', 'PARTNER', 'O043', '143.00', 'USD', 'USD', 'C043', TRUE, 'PENDING'),
  ('E044', 'B03', 'PARTNER', 'O044', '144.00', 'XYZ', 'XYZ', 'C044', TRUE, 'FINAL'),
  ('E045', 'B03', 'PARTNER', 'O045', '145.00', 'USD', 'USD', 'C045', FALSE, 'FINAL'),
  ('E046', 'B03', 'PARTNER', 'O046', '-7.00', 'USD', 'USD', 'C046', TRUE, 'FINAL'),
  ('E047', 'B03', 'PARTNER', 'O047', ' 10.00', 'USD', 'USD', 'C047', TRUE, 'FINAL'),
  ('E048', 'B03', 'PARTNER', 'O048', '148.00', 'USD', 'EUR', 'C048', TRUE, 'PENDING');
~~~

### 7.2. Reviewer Truth in an Independent Table

~~~sql
CREATE TEMP TABLE dq_independent_review (
    event_id TEXT PRIMARY KEY
        REFERENCES dq_review_events(event_id),
    truth_label TEXT NOT NULL
       CHECK (truth_label IN ('BAD','GOOD')),
    review_snapshot TEXT NOT NULL
);

INSERT INTO dq_independent_review(
    event_id,truth_label,review_snapshot
) VALUES
  ('E001', 'GOOD', 'independent-review-v1'),
  ('E002', 'GOOD', 'independent-review-v1'),
  ('E003', 'GOOD', 'independent-review-v1'),
  ('E004', 'BAD', 'independent-review-v1'),
  ('E005', 'GOOD', 'independent-review-v1'),
  ('E006', 'BAD', 'independent-review-v1'),
  ('E007', 'GOOD', 'independent-review-v1'),
  ('E008', 'BAD', 'independent-review-v1'),
  ('E009', 'BAD', 'independent-review-v1'),
  ('E010', 'GOOD', 'independent-review-v1'),
  ('E011', 'BAD', 'independent-review-v1'),
  ('E017', 'GOOD', 'independent-review-v1'),
  ('E018', 'GOOD', 'independent-review-v1'),
  ('E019', 'GOOD', 'independent-review-v1'),
  ('E020', 'BAD', 'independent-review-v1'),
  ('E021', 'GOOD', 'independent-review-v1'),
  ('E022', 'BAD', 'independent-review-v1'),
  ('E023', 'GOOD', 'independent-review-v1'),
  ('E024', 'BAD', 'independent-review-v1'),
  ('E025', 'BAD', 'independent-review-v1'),
  ('E026', 'GOOD', 'independent-review-v1'),
  ('E027', 'BAD', 'independent-review-v1'),
  ('E033', 'GOOD', 'independent-review-v1'),
  ('E034', 'GOOD', 'independent-review-v1'),
  ('E035', 'GOOD', 'independent-review-v1'),
  ('E036', 'BAD', 'independent-review-v1'),
  ('E037', 'GOOD', 'independent-review-v1'),
  ('E038', 'BAD', 'independent-review-v1'),
  ('E039', 'GOOD', 'independent-review-v1'),
  ('E040', 'BAD', 'independent-review-v1');
~~~

There are **30 labels**, with zero rows for the 18 UNREVIEWED events. In a `LEFT JOIN`, `NULL` label means **unreviewed**, never `GOOD`.

In production, capture reviewer identity/role, source references, `reviewed_at`, independence checks, label confidence, disputed states, audit trails, and RBAC; the fixture uses authoritative synthetic labels to teach the math.

### 7.3. Rule Catalog and Illustrative Cost Table

~~~sql
CREATE TEMP TABLE dq_review_rule_catalog (
    rule_id TEXT PRIMARY KEY,
    lifecycle TEXT NOT NULL CHECK (
       lifecycle IN ('ACTIVE','CANDIDATE')),
    dimension TEXT NOT NULL,
    cost_units_per_1000 INTEGER NOT NULL
       CHECK (cost_units_per_1000>=0),
    policy_version TEXT NOT NULL
);

INSERT INTO dq_review_rule_catalog
 (rule_id,lifecycle,dimension,cost_units_per_1000,policy_version)
VALUES
 ('R01','ACTIVE','completeness',2,'dq-rule-review-v1'),
 ('R02','ACTIVE','validity',12,'dq-rule-review-v1'),
 ('R03','ACTIVE','validity',18,'dq-rule-review-v1'),
 ('R04','ACTIVE','validity',5,'dq-rule-review-v1'),
 ('R05','ACTIVE','consistency',4,'dq-rule-review-v1'),
 ('R06','ACTIVE','completeness',6,'dq-rule-review-v1'),
 ('R07','CANDIDATE','consistency',40,'dq-rule-review-v1'),
 ('R08','CANDIDATE','referential_consistency',55,'dq-rule-review-v1');
~~~

Costs are **synthetic indexed units / 1,000 events**, not measured milliseconds. True performance evaluation requires identical hardware/configs, representative data distributions, and timestamped/sourced benchmark telemetry.

## 8. PostgreSQL: Evaluate All 8 Rules Across the Population

### 8.1. Parse Decimals With `NUMERIC` Without Rounding Bad Inputs

~~~sql
CREATE TEMP VIEW dq_review_parsed AS
SELECT
    e.*,
    (
      e.amount_text IS NOT NULL
      AND char_length(e.amount_text)<=48
      AND e.amount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS amount_lex_ok,
    CASE
      WHEN e.amount_text IS NOT NULL
       AND char_length(e.amount_text)<=48
       AND e.amount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
      THEN e.amount_text::NUMERIC
      ELSE NULL::NUMERIC
    END AS amount_num
FROM dq_review_events AS e;
~~~

Never run `CAST(amount_text AS NUMERIC(20,2))` during validation: `12.345` would silently round to `12.35` before scale checks fire. Preserve `12,34`, `oops`, and whitespace strings verbatim so failures remain explainable.

### 8.2. One Outcome per Rule and Event

~~~sql
CREATE TEMP VIEW dq_review_rule_evaluation AS
SELECT
    p.event_id,
    p.batch_id,
    p.source_system,
    r.rule_id,
    r.lifecycle,
    r.dimension,
    r.policy_version,
    r.cost_units_per_1000,
    CASE
      WHEN r.rule_id='R01'
       THEN CASE WHEN p.order_id IS NULL
            THEN 'VIOLATION' ELSE 'PASS' END

      WHEN r.rule_id IN ('R02','R03')
       THEN CASE
         WHEN NOT COALESCE(p.amount_lex_ok,FALSE)
           OR p.amount_num IS DISTINCT FROM
                   TRUNC(p.amount_num,2)
           THEN 'VIOLATION'
         ELSE 'PASS' END

      WHEN r.rule_id='R04'
       THEN CASE
         WHEN NOT COALESCE(p.amount_lex_ok,FALSE)
           OR p.amount_num IS DISTINCT FROM
                   TRUNC(p.amount_num,2)
           THEN 'NOT_APPLICABLE'
         WHEN p.amount_num<0 THEN 'VIOLATION'
         ELSE 'PASS' END

      WHEN r.rule_id='R05'
       THEN CASE WHEN p.currency NOT IN ('USD','EUR')
            THEN 'VIOLATION' ELSE 'PASS' END

      WHEN r.rule_id='R06'
       THEN CASE WHEN p.customer_id IS NULL
            THEN 'VIOLATION' ELSE 'PASS' END

      WHEN r.rule_id='R07'
       THEN CASE
         WHEN p.reference_state<>'FINAL'
           THEN 'UNKNOWN_NOT_FINAL'
         WHEN p.currency IS DISTINCT FROM p.ledger_currency
           THEN 'VIOLATION'
         ELSE 'PASS' END

      WHEN r.rule_id='R08'
       THEN CASE
         WHEN p.customer_id IS NULL
           THEN 'NOT_APPLICABLE_MISSING_KEY'
         WHEN p.reference_state<>'FINAL'
           THEN 'UNKNOWN_NOT_FINAL'
         WHEN NOT p.customer_in_ref
           THEN 'VIOLATION'
         ELSE 'PASS' END
      ELSE 'ERROR_UNKNOWN_RULE'
    END AS evaluation_status
FROM dq_review_parsed AS p
CROSS JOIN dq_review_rule_catalog AS r;
~~~

**Zero `DELETE`/`UPDATE`/`BLOCK` statements sit in the evaluator.** Its job is measuring control outcomes, not mutating source states or enforcing candidate rules in production. Each `event_id × rule_id` produces exactly one status. Fixture: **48 × 8 = 384 outcomes**.

In real systems, reference flags must derive from finalized catalog/ledger snapshots via manifested keys, temporal joins, and cardinality checks. A self-reported `customer_in_ref=true` from an event producer proves no integrity; the fixture mocks lookup results strictly to focus on review mechanics.

### 8.3. Rule-Hit Sets

~~~sql
CREATE TEMP VIEW dq_review_hits AS
SELECT DISTINCT
    rule_id,event_id,source_system,batch_id
FROM dq_review_rule_evaluation
WHERE evaluation_status='VIOLATION';

SELECT
    r.rule_id,
    r.lifecycle,
    COUNT(*) FILTER (
        WHERE e.evaluation_status='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE e.evaluation_status='VIOLATION'
    ) AS violations,
    COUNT(*) FILTER (
        WHERE e.evaluation_status='UNKNOWN_NOT_FINAL'
    ) AS unknown_reference,
    COUNT(*) FILTER (
        WHERE e.evaluation_status LIKE 'NOT_APPLICABLE%'
    ) AS not_applicable
FROM dq_review_rule_catalog AS r
JOIN dq_review_rule_evaluation AS e
  ON e.rule_id=r.rule_id
GROUP BY r.rule_id,r.lifecycle
ORDER BY r.rule_id;
~~~

Expected:

| Rule | PASS | VIOLATION | UNKNOWN | NOT_APPLICABLE | Total |
|---|---:|---:|---:|---:|---:|
| R01 | 48 | 0 | 0 | 0 | 48 |
| R02 | 44 | 4 | 0 | 0 | 48 |
| R03 | 44 | 4 | 0 | 0 | 48 |
| R04 | 40 | 4 | 0 | 4 | 48 |
| R05 | 44 | 4 | 0 | 0 | 48 |
| R06 | 45 | 3 | 0 | 0 | 48 |
| R07 | 41 | 3 | 4 | 0 | 48 |
| R08 | 37 | 4 | 4 | 3 | 48 |
| **Total** | **343** | **26** | **8** | **7** | **384** |

**Rule-hit count 26** is total VIOLATION rows across 8 rules, whereas **unique flagged events is 22**. Some events trigger multiple rules, notably R02/R03; never use 26 as the count of unique bad records.

### 8.4. Inspect Incomparable Outcomes

R07 and R08 each produce **4 UNKNOWN** outcomes on E012/E028/E043/E048 (`reference_state = PENDING`). R08 emits **3 NOT_APPLICABLE_MISSING_KEY** on E014/E030/E042, whose missing keys are already flagged by R06.

- UNKNOWN is not PASS.
- NOT_APPLICABLE is not automatically PASS.
- Evaluator timeouts/OOMs must emit `ERROR_EVALUATING` and lower execution coverage — never silently drop rows.
- Never report R08 as "4 failures out of 41 records" without disclosing why 7 records could not be checked; state **4/41 applicable+FINAL**, alongside **3/48 missing-key** and **4/48 pending**.
- R07 has **3/44 FINAL** mismatches; never report `3/48` without clarifying FINAL-comparable denominators.

## 9. PostgreSQL: Measure Overlap and Incremental Detection

### 9.1. Baseline Union and Expanded Union

~~~sql
CREATE TEMP VIEW dq_review_population_flags AS
SELECT
    e.event_id,
    e.batch_id,
    e.source_system,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      JOIN dq_review_rule_catalog AS r
        ON r.rule_id=h.rule_id
      WHERE h.event_id=e.event_id
        AND r.lifecycle='ACTIVE'
    ) AS baseline_flagged,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      WHERE h.event_id=e.event_id
    ) AS expanded_flagged
FROM dq_review_events AS e;

SELECT
    COUNT(*) AS total_events,
    COUNT(*) FILTER (WHERE baseline_flagged)
      AS baseline_unique,
    COUNT(*) FILTER (WHERE expanded_flagged)
      AS expanded_unique,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND NOT baseline_flagged
    ) AS incremental_unique,
    COUNT(*) FILTER (
      WHERE NOT expanded_flagged
    ) AS unflagged
FROM dq_review_population_flags;
~~~

Expected: **48 total, 15 baseline, 22 expanded, 7 incremental, 26 unflagged**.

### 9.2. R02/R03 Overlap on Exact Event IDs

~~~sql
WITH x AS (
 SELECT
    e.event_id,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      WHERE h.event_id=e.event_id AND h.rule_id='R02'
    ) AS r02,
    EXISTS (
      SELECT 1 FROM dq_review_hits AS h
      WHERE h.event_id=e.event_id AND h.rule_id='R03'
    ) AS r03
 FROM dq_review_events AS e
)
SELECT
    COUNT(*) FILTER (WHERE r02) AS r02_hits,
    COUNT(*) FILTER (WHERE r03) AS r03_hits,
    COUNT(*) FILTER (WHERE r02 AND r03) AS intersection,
    COUNT(*) FILTER (WHERE r02 OR r03) AS union_hits,
    (
      COUNT(*) FILTER (WHERE r02 AND r03)::NUMERIC
      / NULLIF(
          COUNT(*) FILTER (WHERE r02 OR r03),0
        )
    ) AS jaccard_or_null
FROM x;
~~~

Expected `r02_hits = 4, r03_hits = 4, intersection = 4, union_hits = 4, jaccard = 1` **within the fixture**. Never assume runtime interchangeability across environments: R03 might use a different parser/rounder in production or hold separate lineage/alert ownership.

### 9.3. Sequential Incremental Value Ordered by Rule ID

~~~sql
SELECT
    r.rule_id,
    r.lifecycle,
    r.cost_units_per_1000,
    COUNT(DISTINCT h.event_id) AS rule_hits,
    COUNT(DISTINCT h.event_id) FILTER (
      WHERE NOT EXISTS (
        SELECT 1 FROM dq_review_hits AS earlier
        WHERE earlier.event_id=h.event_id
          AND earlier.rule_id<r.rule_id
      )
    ) AS novel_hits_given_prior_rules
FROM dq_review_rule_catalog AS r
LEFT JOIN dq_review_hits AS h
  ON h.rule_id=r.rule_id
GROUP BY r.rule_id,r.lifecycle,r.cost_units_per_1000
ORDER BY r.rule_id;
~~~

Expected `novel_hits_given_prior_rules` across `R01..R08`:
**0, 4, 0, 4, 4, 3, 3, 4**. Sum = 22. This is a **fixed illustrative ordering**, not a Shapley value; reordering shifts marginal attribution between R02 and R03.

### 9.4. Leave-One-Out of Each ACTIVE Rule

~~~sql
SELECT
    r.rule_id,
    COUNT(DISTINCT h.event_id) FILTER (
      WHERE NOT EXISTS (
        SELECT 1
        FROM dq_review_hits AS other_hit
        JOIN dq_review_rule_catalog AS other_rule
          ON other_rule.rule_id=other_hit.rule_id
        WHERE other_hit.event_id=h.event_id
          AND other_rule.lifecycle='ACTIVE'
          AND other_hit.rule_id<>r.rule_id
      )
    ) AS unique_lost_if_retired_alone
FROM dq_review_rule_catalog AS r
LEFT JOIN dq_review_hits AS h
  ON h.rule_id=r.rule_id
WHERE r.lifecycle='ACTIVE'
GROUP BY r.rule_id
ORDER BY r.rule_id;
~~~

Expected:
- R01 = 0;
- R02 = 0;
- R03 = 0;
- R04 = 4;
- R05 = 4;
- R06 = 3.

**Critical warning:** Both R02 and R03 having leave-one-out = 0 **does not permit deleting both**. Retiring R03 leaves R02 as the sole control for those four records. Propose only one controlled change at a time with comparison, risk approval, and rollback.

### 9.5. Rely on Rule Logic Over Sample Overlap Counts

Sample equivalence has at least three levels:
1. **Sample overlap:** two rules flag the same IDs at one cutoff in a fixture.
2. **Predicate equivalence:** identical logic over the full contracted domain — test `NULL`, Unicode, decimal scale, `Locale`, overflow, and source-specific mappings.
3. **Control equivalence:** beyond predicates, identical coverage windows, authoritative sources, severity/actions, independence, monitoring, audit, and failure behavior.

Consider deprecation only once levels 2 and 3 pass review and approval. Many teams deliberately retain an **independent backup control** even at 100% overlap to detect bugs in an evaluator itself.

## 10. PostgreSQL: Join Independent Review Labels and Analyze Precision

### 10.1. Never Default `UNREVIEWED` to `GOOD`

~~~sql
CREATE TEMP VIEW dq_review_truth_joined AS
SELECT
    f.event_id,f.batch_id,f.source_system,
    f.baseline_flagged,f.expanded_flagged,
    COALESCE(rv.truth_label,'UNREVIEWED')
      AS truth_label
FROM dq_review_population_flags AS f
LEFT JOIN dq_independent_review AS rv
  ON rv.event_id=f.event_id;
~~~

Result: 48 records, 30 reviewed (13 BAD + 17 GOOD), 18 UNREVIEWED.

### 10.2. Detection Rates Within the Reviewed Population

~~~sql
SELECT
    COUNT(*) AS input_events,
    COUNT(*) FILTER (WHERE truth_label='BAD')
      AS reviewed_bad,
    COUNT(*) FILTER (WHERE truth_label='GOOD')
      AS reviewed_good,
    COUNT(*) FILTER (WHERE truth_label='UNREVIEWED')
      AS unreviewed,
    COUNT(*) FILTER (
      WHERE baseline_flagged AND truth_label='BAD'
    ) AS baseline_reviewed_tp,
    COUNT(*) FILTER (
      WHERE baseline_flagged AND truth_label='GOOD'
    ) AS baseline_reviewed_fp,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='BAD'
    ) AS expanded_reviewed_tp,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='GOOD'
    ) AS expanded_reviewed_fp,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='UNREVIEWED'
    ) AS expanded_unreviewed_flags
FROM dq_review_truth_joined;
~~~

Expected:
- Reviewed labels: **13 BAD, 17 GOOD, 18 UNREVIEWED**.
- Baseline reviewed: **9 TP, 0 FP**, plus 6 unreviewed flags.
- Expanded reviewed: **13 TP, 1 FP**, plus 8 unreviewed flags.
- **Reviewed-only recall:** baseline `9/13 ≈ 69.23%`; expanded `13/13 = 100%`.
- **Reviewed-only precision:** baseline `9/9 = 100%`; expanded `13/14 ≈ 92.86%`.

These ratios **do not represent the full population**: reviewed samples are intentionally biased by batch, source, and exceptions. Report raw reviewed counts, selection design, confidence intervals (if computable), and unreviewed cases. **Never claim "candidate R08 has a 25% false-positive rate"** from 1 GOOD out of 4 hits when 1 hit is UNREVIEWED; on the reviewed subset it is `1/3 ≈ 33.33%`, while population-level FP remains unknown.

### 10.3. Source Breakdown Highlighting Review Gaps

~~~sql
SELECT
    source_system,
    COUNT(*) AS source_events,
    COUNT(*) FILTER (
      WHERE truth_label IN ('BAD','GOOD')
    ) AS reviewed,
    COUNT(*) FILTER (
      WHERE truth_label='BAD'
    ) AS reviewed_bad,
    COUNT(*) FILTER (WHERE baseline_flagged)
      AS baseline_flagged,
    COUNT(*) FILTER (WHERE expanded_flagged)
      AS expanded_flagged,
    COUNT(*) FILTER (
      WHERE expanded_flagged AND truth_label='GOOD'
    ) AS reviewed_false_positives
FROM dq_review_truth_joined
GROUP BY source_system
ORDER BY source_system;
~~~

Expected:

| Source | Events | Reviewed | Reviewed BAD | Baseline flags | Expanded flags | Reviewed FP |
|---|---:|---:|---:|---:|---:|---:|
| WEB | 16 | 11 | 5 | 4 | 6 | 0 |
| POS | 16 | 11 | 5 | 4 | 6 | 0 |
| PARTNER | 16 | 8 | 3 | 7 | 10 | 1 |

PARTNER has **lower review coverage** yet more flags; do not jump to calling it the "worst quality source" without checking customer mix, reference lag, risk weights, and label selection.

### 10.4. Rule-Level Reviewed TP/FP and UNKNOWN

~~~sql
SELECT
    e.rule_id,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
    ) AS hits,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
        AND rv.truth_label='BAD'
    ) AS reviewed_true_positives,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
        AND rv.truth_label='GOOD'
    ) AS reviewed_false_positives,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='VIOLATION'
        AND rv.event_id IS NULL
    ) AS unreviewed_hits,
    COUNT(*) FILTER (
      WHERE e.evaluation_status='UNKNOWN_NOT_FINAL'
    ) AS unknown_finality
FROM dq_review_rule_evaluation AS e
LEFT JOIN dq_independent_review AS rv
  ON rv.event_id=e.event_id
GROUP BY e.rule_id
ORDER BY e.rule_id;
~~~

| Rule | Hits | Reviewed BAD | Reviewed GOOD | Unreviewed hits | Unknown finality |
|---|---:|---:|---:|---:|---:|
| R01 | 0 | 0 | 0 | 0 | 0 |
| R02 | 4 | 3 | 0 | 1 | 0 |
| R03 | 4 | 3 | 0 | 1 | 0 |
| R04 | 4 | 3 | 0 | 1 | 0 |
| R05 | 4 | 3 | 0 | 1 | 0 |
| R06 | 3 | 0 | 0 | 3 | 0 |
| R07 | 3 | 2 | 0 | 1 | 4 |
| R08 | 4 | 2 | **1** | 1 | 4 |

For R06, the reviewed denominator is 0, so `reviewed_precision = NULL / NOT_ASSESSED`. Never display "0% precision" or "100%" when zero hits were reviewed.

### 10.5. Investigate E039 Instead of Blindly Lowering Thresholds

E039 has:
- Non-null `customer_id = C039`;
- `customer_in_ref = false` in a snapshot marked `FINAL`;
- R08 flagging **VIOLATION**;
- Independent reviewer confirming **GOOD** (the customer exists in the authoritative master).

Likely root causes: incomplete catalog replica, unsynced merge, cross-namespace mapping bug, or snapshot prematurely marked FINAL. Check manifest/completeness, source lineage, PK/tenant, watermarks, and temporal as-of — never patch `customer_in_ref=true` into the fixture or flip the label to BAD just to make tests pass.

**Sound decision:** Hold R08 at **SHADOW_CANDIDATE / HOLD_REFERENCE_REMEDIATION** until catalog authority is fixed and tests pass on an evidence-backed snapshot. Even SQL-correct referential rules cause wrongful blocks when fed bad references.

## 11. Cost and Priority: Do Not Automate a Single Number

### 11.1. Costs Normalized to One Scale

In the fixture, 6 ACTIVE rules total **47 indexed compute units / 1,000 events**. Adding R07 + R08 reaches 142. Assuming R03 is proven replaceable by R02 across all sources and approved, baseline compute could fall from 47 to 29; running R07 in SHADOW puts total indexed cost at 69.

**However:** 47, 29, 69, and 142 are synthetic config sums — not p99 latencies, network failures, cold caches, GC pressure, cardinality spikes, or business expenses. Production benchmarks require identical inputs, infrastructure, period, and volumes, separating compute spend from manual review and downstream remediation.

### 11.2. Rule-by-Rule Review Matrix

| Rule | Hits | Ordered novel | Reviewed BAD | Reviewed GOOD | Unreviewed | Assessment |
|---|---:|---:|---:|---:|---:|---|
| R01 | 0 | 0 | 0 | 0 | 0 | Keep critical sentinel; test negative upstream cases |
| R02 | 4 | 4 | 3 | 0 | 1 | Keep input parse guard with owner |
| R03 | 4 | **0** | 3 | 0 | 1 | Merge candidate after equivalence proof / dual-run |
| R04 | 4 | 4 | 3 | 0 | 1 | Clear incremental value |
| R05 | 4 | 4 | 3 | 0 | 1 | Clear incremental value |
| R06 | 3 | 3 | 0 | 0 | 3 | **Missing review evidence**; do not disable |
| R07 | 3 | 3 | 2 | 0 | 1 | Prioritize adding in SHADOW; handle PENDING |
| R08 | 4 | 4 | 2 | **1** | 1 | Real gap, yet reference source must be fixed |

Not a single rule merits an automatic `DROP_NOW` from this table. One company may pay extra for independent redundancy; another may merge less-independent controls with equivalence proofs and risk sign-offs depending on materiality and failure modes.

### 11.3. Structured Discussion Framework Without Fake Composite Scores

Consider an explicit evidence tuple:

\[
\mathrm{priority\ evidence} =
(\mathrm{verified\ incremental\ risk},\
\mathrm{false\ block\ risk},\
\mathrm{unassessed\ population},\
\mathrm{cost},\
\mathrm{criticality}).
\]

Never collapse everything into **one arbitrary score** without justified weights. If scoring matrices are used, version weights, show sensitivity analysis, enforce hard governance gates, and preserve reviewer dissent. Notably, *a single confirmed false block on critical data* can veto promotion regardless of incremental catch volume.

## 12. Java 17: Independent Cross-Check Over Exact Source and Reviewer Truth

### 12.1. Principles

The class below reconstructs the **exact 48 source rows and 30 review labels** from PostgreSQL. It asserts **all 8 rule statuses per event**, separates review labels from evaluator logic, computes union/incremental/leave-one-out metrics, and runs negative tests. Everything runs strictly in memory: **zero** production blocks, publishes, or writes. `customerInRef` mocks lookup state; never trust producer-supplied flags for production referential checks.

### 12.2. Complete Java 17 Program

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class QualityRulePortfolioReview {
    private static final Pattern DECIMAL=Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$");

    record Event(
        String id,String batch,String source,String orderId,
        String amountText,String currency,String ledgerCurrency,
        String customerId,boolean customerInRef,String finality
    ) {}

    record Rule(String id,String lifecycle,int costUnits) {}

    static List<Rule> rules() {
        return List.of(
            new Rule("R01","ACTIVE",2),
            new Rule("R02","ACTIVE",12),
            new Rule("R03","ACTIVE",18),
            new Rule("R04","ACTIVE",5),
            new Rule("R05","ACTIVE",4),
            new Rule("R06","ACTIVE",6),
            new Rule("R07","CANDIDATE",40),
            new Rule("R08","CANDIDATE",55)
        );
    }

    static List<Event> source() {
        return List.of(
            new Event("E001", "B01", "WEB", "O001", "101.00", "USD", "USD", "C001", true, "FINAL"),
            new Event("E002", "B01", "WEB", "O002", "102.00", "USD", "USD", "C002", true, "FINAL"),
            new Event("E003", "B01", "WEB", "O003", "103.00", "USD", "USD", "C003", true, "FINAL"),
            new Event("E004", "B01", "WEB", "O004", "oops", "USD", "USD", "C004", true, "FINAL"),
            new Event("E005", "B01", "WEB", "O005", "105.00", "USD", "USD", "C005", true, "FINAL"),
            new Event("E006", "B01", "WEB", "O006", "-9.00", "USD", "USD", "C006", true, "FINAL"),
            new Event("E007", "B01", "WEB", "O007", "107.00", "USD", "USD", "C007", true, "FINAL"),
            new Event("E008", "B01", "WEB", "O008", "108.00", "XYZ", "XYZ", "C008", true, "FINAL"),
            new Event("E009", "B01", "WEB", "O009", "109.00", "USD", "EUR", "C009", true, "FINAL"),
            new Event("E010", "B01", "WEB", "O010", "110.00", "USD", "USD", "C010", true, "FINAL"),
            new Event("E011", "B01", "WEB", "O011", "111.00", "USD", "USD", "C011", false, "FINAL"),
            new Event("E012", "B01", "WEB", "O012", "112.00", "USD", "USD", "C012", true, "PENDING"),
            new Event("E013", "B01", "WEB", "O013", "113.00", "USD", "USD", "C013", true, "FINAL"),
            new Event("E014", "B01", "WEB", "O014", "114.00", "USD", "USD", null, true, "FINAL"),
            new Event("E015", "B01", "WEB", "O015", "115.00", "USD", "USD", "C015", true, "FINAL"),
            new Event("E016", "B01", "WEB", "O016", "116.00", "USD", "USD", "C016", true, "FINAL"),
            new Event("E017", "B02", "POS", "O017", "117.00", "USD", "USD", "C017", true, "FINAL"),
            new Event("E018", "B02", "POS", "O018", "118.00", "USD", "USD", "C018", true, "FINAL"),
            new Event("E019", "B02", "POS", "O019", "119.00", "USD", "USD", "C019", true, "FINAL"),
            new Event("E020", "B02", "POS", "O020", "12,34", "USD", "USD", "C020", true, "FINAL"),
            new Event("E021", "B02", "POS", "O021", "121.00", "USD", "USD", "C021", true, "FINAL"),
            new Event("E022", "B02", "POS", "O022", "-4.00", "USD", "USD", "C022", true, "FINAL"),
            new Event("E023", "B02", "POS", "O023", "123.00", "USD", "USD", "C023", true, "FINAL"),
            new Event("E024", "B02", "POS", "O024", "124.00", "GBP", "GBP", "C024", true, "FINAL"),
            new Event("E025", "B02", "POS", "O025", "125.00", "USD", "EUR", "C025", true, "FINAL"),
            new Event("E026", "B02", "POS", "O026", "126.00", "USD", "USD", "C026", true, "FINAL"),
            new Event("E027", "B02", "POS", "O027", "127.00", "USD", "USD", "C027", false, "FINAL"),
            new Event("E028", "B02", "POS", "O028", "128.00", "USD", "USD", "C028", true, "PENDING"),
            new Event("E029", "B02", "POS", "O029", "129.00", "USD", "USD", "C029", true, "FINAL"),
            new Event("E030", "B02", "POS", "O030", "130.00", "USD", "USD", null, true, "FINAL"),
            new Event("E031", "B02", "POS", "O031", "131.00", "USD", "USD", "C031", true, "FINAL"),
            new Event("E032", "B02", "POS", "O032", "132.00", "USD", "USD", "C032", true, "FINAL"),
            new Event("E033", "B03", "PARTNER", "O033", "133.00", "USD", "USD", "C033", true, "FINAL"),
            new Event("E034", "B03", "PARTNER", "O034", "134.00", "USD", "USD", "C034", true, "FINAL"),
            new Event("E035", "B03", "PARTNER", "O035", "135.00", "USD", "USD", "C035", true, "FINAL"),
            new Event("E036", "B03", "PARTNER", "O036", "12.345", "USD", "USD", "C036", true, "FINAL"),
            new Event("E037", "B03", "PARTNER", "O037", "137.00", "USD", "USD", "C037", true, "FINAL"),
            new Event("E038", "B03", "PARTNER", "O038", "-6.00", "USD", "USD", "C038", true, "FINAL"),
            new Event("E039", "B03", "PARTNER", "O039", "139.00", "USD", "USD", "C039", false, "FINAL"),
            new Event("E040", "B03", "PARTNER", "O040", "140.00", "JPY", "JPY", "C040", true, "FINAL"),
            new Event("E041", "B03", "PARTNER", "O041", "141.00", "USD", "EUR", "C041", true, "FINAL"),
            new Event("E042", "B03", "PARTNER", "O042", "142.00", "USD", "USD", null, true, "FINAL"),
            new Event("E043", "B03", "PARTNER", "O043", "143.00", "USD", "USD", "C043", true, "PENDING"),
            new Event("E044", "B03", "PARTNER", "O044", "144.00", "XYZ", "XYZ", "C044", true, "FINAL"),
            new Event("E045", "B03", "PARTNER", "O045", "145.00", "USD", "USD", "C045", false, "FINAL"),
            new Event("E046", "B03", "PARTNER", "O046", "-7.00", "USD", "USD", "C046", true, "FINAL"),
            new Event("E047", "B03", "PARTNER", "O047", " 10.00", "USD", "USD", "C047", true, "FINAL"),
            new Event("E048", "B03", "PARTNER", "O048", "148.00", "USD", "EUR", "C048", true, "PENDING")
        );
    }

    static Map<String,String> reviewerTruth() {
        Map<String,String> m=new LinkedHashMap<>();
        m.put("E001","GOOD");
        m.put("E002","GOOD");
        m.put("E003","GOOD");
        m.put("E004","BAD");
        m.put("E005","GOOD");
        m.put("E006","BAD");
        m.put("E007","GOOD");
        m.put("E008","BAD");
        m.put("E009","BAD");
        m.put("E010","GOOD");
        m.put("E011","BAD");
        m.put("E017","GOOD");
        m.put("E018","GOOD");
        m.put("E019","GOOD");
        m.put("E020","BAD");
        m.put("E021","GOOD");
        m.put("E022","BAD");
        m.put("E023","GOOD");
        m.put("E024","BAD");
        m.put("E025","BAD");
        m.put("E026","GOOD");
        m.put("E027","BAD");
        m.put("E033","GOOD");
        m.put("E034","GOOD");
        m.put("E035","GOOD");
        m.put("E036","BAD");
        m.put("E037","GOOD");
        m.put("E038","BAD");
        m.put("E039","GOOD");
        m.put("E040","BAD");
        return Map.copyOf(m);
    }

    static Map<String,String> goldenByEvent() {
        // R01|R02|R03|R04|R05|R06|R07|R08
        Map<String,String> m=new LinkedHashMap<>();
        m.put("E001","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E002","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E003","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E004","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E005","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E006","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E007","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E008","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E009","PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS");
        m.put("E010","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E011","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E012","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        m.put("E013","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E014","PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY");
        m.put("E015","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E016","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E017","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E018","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E019","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E020","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E021","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E022","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E023","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E024","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E025","PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS");
        m.put("E026","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E027","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E028","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        m.put("E029","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E030","PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY");
        m.put("E031","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E032","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E033","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E034","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E035","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E036","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E037","PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS");
        m.put("E038","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E039","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E040","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E041","PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS");
        m.put("E042","PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY");
        m.put("E043","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        m.put("E044","PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS");
        m.put("E045","PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION");
        m.put("E046","PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS");
        m.put("E047","PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS");
        m.put("E048","PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL");
        return Map.copyOf(m);
    }

    static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static BigDecimal decimalOrNull(String value) {
        if (value==null || value.length()>48
            || !DECIMAL.matcher(value).matches()) return null;
        try {
            return new BigDecimal(value)
                .setScale(2,RoundingMode.UNNECESSARY);
        } catch (NumberFormatException
                 | ArithmeticException invalid) {
            return null;
        }
    }

    static String evaluate(Event e,String rule) {
        BigDecimal n=decimalOrNull(e.amountText());
        return switch (rule) {
            case "R01" -> e.orderId()==null
                ?"VIOLATION":"PASS";
            case "R02","R03" -> n==null
                ?"VIOLATION":"PASS";
            case "R04" -> n==null
                ?"NOT_APPLICABLE"
                :n.signum()<0?"VIOLATION":"PASS";
            case "R05" -> ("USD".equals(e.currency())
                || "EUR".equals(e.currency()))
                ?"PASS":"VIOLATION";
            case "R06" -> e.customerId()==null
                ?"VIOLATION":"PASS";
            case "R07" ->
                !"FINAL".equals(e.finality())
                    ?"UNKNOWN_NOT_FINAL"
                    :Objects.equals(
                      e.currency(),e.ledgerCurrency())
                        ?"PASS":"VIOLATION";
            case "R08" ->
                e.customerId()==null
                    ?"NOT_APPLICABLE_MISSING_KEY"
                    :!"FINAL".equals(e.finality())
                        ?"UNKNOWN_NOT_FINAL"
                        :e.customerInRef()
                            ?"PASS":"VIOLATION";
            default -> throw new IllegalArgumentException(
                "Unknown rule "+rule);
        };
    }

    static String signature(Event e,List<Rule> catalog) {
        List<String> outcomes=new ArrayList<>();
        for (Rule r:catalog) {
            outcomes.add(evaluate(e,r.id()));
        }
        return String.join("|",outcomes);
    }

    static Set<String> hits(List<Event> events,String rule) {
        Set<String> result=new LinkedHashSet<>();
        for (Event e:events) {
            if ("VIOLATION".equals(evaluate(e,rule))) {
                result.add(e.id());
            }
        }
        return result;
    }

    static int labeledCount(
        Set<String> ids,Map<String,String> truth,String label
    ) {
        int found=0;
        for (String id:ids) {
            if (label.equals(truth.getOrDefault(
                    id,"UNREVIEWED"))) found++;
        }
        return found;
    }

    static void negativeTests(List<Event> data) {
        Event e=data.get(0);

        Event missingOrder=new Event("X01","T","WEB",null,
            "10.00","USD","USD","C01",true,"FINAL");
        require("VIOLATION".equals(
            evaluate(missingOrder,"R01")),
            "R01 zero hits is not proof of no value");

        Event invalidScale=new Event("X02","T","WEB","O02",
            "12.345","USD","USD","C02",true,"FINAL");
        require("VIOLATION".equals(
            evaluate(invalidScale,"R02"))
            && "VIOLATION".equals(
                evaluate(invalidScale,"R03"))
            && "NOT_APPLICABLE".equals(
                evaluate(invalidScale,"R04")),
            "Reject invalid scale without rounding");

        Event normalized=new Event("X03","T","WEB","O03",
            "2.000","USD","USD","C03",true,"FINAL");
        require("PASS".equals(
            evaluate(normalized,"R02")),
            "Trailing zero can be normalized exactly");

        Event pendingMismatch=new Event("X04","T","WEB",
            "O04","10.00","USD","EUR","C04",true,"PENDING");
        require("UNKNOWN_NOT_FINAL".equals(
            evaluate(pendingMismatch,"R07"))
            && "UNKNOWN_NOT_FINAL".equals(
                evaluate(pendingMismatch,"R08")),
            "Pending reference is not verified violation");

        Event missingCustomerPending=new Event("X05","T",
            "WEB","O05","10.00","USD","USD",
            null,true,"PENDING");
        require("VIOLATION".equals(
            evaluate(missingCustomerPending,"R06"))
            && "NOT_APPLICABLE_MISSING_KEY".equals(
                evaluate(missingCustomerPending,"R08")),
            "Null FK and reference PENDING have distinct scope");

        Event unsupportedMatching=new Event("X06","T",
            "WEB","O06","10.00","XYZ","XYZ",
            "C06",true,"FINAL");
        require("VIOLATION".equals(
            evaluate(unsupportedMatching,"R05"))
            && "PASS".equals(
                evaluate(unsupportedMatching,"R07")),
            "Allowed-currency differs from source-ledger match");

        Event unrecognizedCustomer=new Event("X07","T",
            "WEB","O07","10.00","USD","USD",
            "C07",false,"FINAL");
        require("VIOLATION".equals(
            evaluate(unrecognizedCustomer,"R08")),
            "Reference link check at final snapshot");

        require("GOOD".equals(reviewerTruth().get("E039"))
            && "VIOLATION".equals(
                evaluate(data.get(38),"R08")),
            "E039 is confirmed false positive requiring review");
    }

    static void golden() {
        List<Event> events=source();
        List<Rule> catalog=rules();
        Map<String,String> truth=reviewerTruth();
        Map<String,String> expected=goldenByEvent();

        require(events.size()==48 && catalog.size()==8
            && truth.size()==30 && expected.size()==48,
            "Source, catalog, review, golden cardinality");

        Set<String> seen=new HashSet<>();
        for (Event e:events) {
            require(seen.add(e.id()),"Duplicate event ID "+e.id());
            require(expected.get(e.id()).equals(
                signature(e,catalog)),
                "Golden per-event signature "+e.id());
        }

        Map<String,Set<String>> hitSets=new LinkedHashMap<>();
        int[] expectedHits={0,4,4,4,4,3,3,4};
        int[] expectedNovel={0,4,0,4,4,3,3,4};
        Set<String> cumulative=new LinkedHashSet<>();
        int allHits=0,baselineHits=0,costAll=0,costActive=0;
        for (int i=0;i<catalog.size();i++) {
            Rule rule=catalog.get(i);
            Set<String> hit=hits(events,rule.id());
            hitSets.put(rule.id(),hit);
            require(hit.size()==expectedHits[i],
                "Rule hits "+rule.id());
            Set<String> novel=new HashSet<>(hit);
            novel.removeAll(cumulative);
            require(novel.size()==expectedNovel[i],
                "Ordered marginal hits "+rule.id());
            cumulative.addAll(hit);
            allHits+=hit.size();
            costAll+=rule.costUnits();
            if ("ACTIVE".equals(rule.lifecycle())) {
                baselineHits+=hit.size();
                costActive+=rule.costUnits();
            }
        }
        require(allHits==26 && baselineHits==19
            && costAll==142 && costActive==47,
            "Rule-hit counts and synthetic cost index");
        require(cumulative.size()==22,"Expanded union");

        Set<String> baseline=new HashSet<>();
        for (int i=0;i<6;i++) {
            baseline.addAll(hitSets.get(catalog.get(i).id()));
        }
        require(baseline.size()==15,"Active distinct union");
        require(hitSets.get("R02").equals(hitSets.get("R03")),
            "R02/R03 match on fixture only");

        int[] leaveOneOut={0,0,0,4,4,3};
        for (int i=0;i<6;i++) {
            Set<String> other=new HashSet<>();
            for (int j=0;j<6;j++) {
                if (i!=j) other.addAll(
                    hitSets.get(catalog.get(j).id()));
            }
            Set<String> lost=new HashSet<>(
                hitSets.get(catalog.get(i).id()));
            lost.removeAll(other);
            require(lost.size()==leaveOneOut[i],
                "Leave-one-out of "+catalog.get(i).id());
        }

        Set<String> removingBoth=new HashSet<>();
        for (int i=0;i<6;i++) {
            if (i!=1 && i!=2) removingBoth.addAll(
                hitSets.get(catalog.get(i).id()));
        }
        require(baseline.size()-removingBoth.size()==4,
            "Retiring both R02 and R03 loses four events");

        int good=0,bad=0;
        for (String label:truth.values()) {
            if ("GOOD".equals(label)) good++;
            else if ("BAD".equals(label)) bad++;
            else throw new IllegalStateException("Bad review label");
        }
        require(good==17 && bad==13,"Reviewed labels");
        require(labeledCount(baseline,truth,"BAD")==9
            && labeledCount(baseline,truth,"GOOD")==0
            && labeledCount(baseline,truth,"UNREVIEWED")==6,
            "Baseline reviewed attribution");
        require(labeledCount(cumulative,truth,"BAD")==13
            && labeledCount(cumulative,truth,"GOOD")==1
            && labeledCount(cumulative,truth,"UNREVIEWED")==8,
            "Expanded reviewed attribution");

        require(labeledCount(hitSets.get("R06"),truth,
            "UNREVIEWED")==3,
            "R06 has no reviewed findings, NOT_ASSESSED");
        require(labeledCount(hitSets.get("R07"),truth,"BAD")==2,
            "R07 reviewed incremental BAD");
        require(labeledCount(hitSets.get("R08"),truth,"BAD")==2
            && labeledCount(hitSets.get("R08"),truth,"GOOD")==1,
            "R08 has confirmed false positive");
        require("UNKNOWN_NOT_FINAL".equals(
            evaluate(events.get(47),"R07")),
            "E048 cannot be marked a verified mismatch");

        Map<String,Integer> sourceCounts=new HashMap<>();
        Map<String,Integer> baseSource=new HashMap<>();
        Map<String,Integer> expandedSource=new HashMap<>();
        for (Event e:events) {
            sourceCounts.merge(e.source(),1,Integer::sum);
            if (baseline.contains(e.id())) {
                baseSource.merge(e.source(),1,Integer::sum);
            }
            if (cumulative.contains(e.id())) {
                expandedSource.merge(e.source(),1,Integer::sum);
            }
        }
        require(sourceCounts.get("WEB")==16
            && sourceCounts.get("POS")==16
            && sourceCounts.get("PARTNER")==16,
            "Source cohort size");
        require(baseSource.get("WEB")==4
            && baseSource.get("POS")==4
            && baseSource.get("PARTNER")==7,
            "Baseline flags by source");
        require(expandedSource.get("WEB")==6
            && expandedSource.get("POS")==6
            && expandedSource.get("PARTNER")==10,
            "Expanded flags by source");

        List<Event> reverse=new ArrayList<>(events);
        Collections.reverse(reverse);
        for (Event e:reverse) {
            require(expected.get(e.id()).equals(
                signature(e,catalog)),
                "Order dependent result "+e.id());
        }
        negativeTests(events);

        System.out.println(
            "events=48 reviewed_bad=13 reviewed_good=17 "
            +"unreviewed=18");
        System.out.println(
            "active_rule_hits=19 baseline_unique=15 "
            +"all_rule_hits=26 expanded_unique=22");
        System.out.println(
            "new_unique=7 reviewed_tp_added=4 "
            +"expanded_reviewed_fp=1");
        System.out.println(
            "R02_R03_overlap=4 R03_ordered_novel=0 "
            +"R06_unreviewed_hits=3");
        System.out.println(
            "synthetic_cost_base=47 synthetic_cost_all=142");
        System.out.println("Golden assertions PASS");
    }

    public static void main(String[] args) {
        golden();
    }
}
~~~

### 12.3. Expected Output

~~~text
events=48 reviewed_bad=13 reviewed_good=17 unreviewed=18
active_rule_hits=19 baseline_unique=15 all_rule_hits=26 expanded_unique=22
new_unique=7 reviewed_tp_added=4 expanded_reviewed_fp=1
R02_R03_overlap=4 R03_ordered_novel=0 R06_unreviewed_hits=3
synthetic_cost_base=47 synthetic_cost_all=142
Golden assertions PASS
~~~

This is the **expected fixture output**, not a compiler log from this authoring session. Save the class as `QualityRulePortfolioReview.java` and run under Java 17. Golden tests validate implementations only on **matched data and contracts**, not real truth sources, production performance, or authorization to retire rules.

### 12.4. Boundaries Not to Forget

- The source fixture holds 48 logical events with zero retry/revision conflicts or customer PII.
- `customerInRef` is a mocked lookup flag, untrusted if provided directly by a source producer.
- Reviewer truth sits separately yet still uses synthetic labels; production requires review independence, scoped sampling, and auditing.
- R02/R03 overlap in the Java demo does not prove equivalence in another deployment.
- Cost indexed units / 1,000 events are synthetic, not real p95/p99 latency.
- Rules only emit findings; zero production blocks originate from this code.
- Evidence from E039 proves a catalog marked FINAL can still be incomplete.

## 13. Zero-Hit Rules: Guarding Rare Yet Severe Risks

### 13.1. Zero Hits on R01 Does Not Prove It Useless

R01 requires non-null `order_id`; all 48 fixture events carry IDs. That can happen due to upstream `NOT NULL`, producers rejecting malformed rows pre-evaluator, sampling missing rare faults, or pre-filters hiding bad rows. In all four cases, `hit_count = 0` **does not** prove the rule can be turned off.

For a critical control, verify:
- Source manifest and count of events evaluated.
- Upstream rejected records, not merely curated tables.
- Negative sentinel tests for NULL and missing/invalid `order_id`.
- Source drift/replay/backfill, evaluator timeouts/errors, and UNKNOWN states.
- Business impact, compliance/audit requirements, and compensating controls.
- Owner, last incident, and signed risk acceptance.

~~~sql
-- Negative sentinel: check logic only; never inject bad rows into production.
SELECT
  CASE WHEN NULL::TEXT IS NULL
       THEN 'VIOLATION' ELSE 'PASS' END
    AS missing_order_id_should_be_violation;
~~~

Expected: `VIOLATION`; never label 0 hits "100% quality" without verifying source manifests and evaluator coverage.

### 13.2. When Low Frequency Still Means High Value

Batch checksums, cross-replay uniqueness, and financial-total reconciliations rarely trigger yet prevent high-blast-radius incidents. Risk reviews must weigh **loss if missed**, early-detection leverage, and independence from upstream — never merely how many alert emails a rule sends.

## 14. R02/R03: Merge Candidates, Not Two Rules to Delete

### 14.1. Interpret Calculations Within the Same Set

- R02 and R03 both catch **E004, E020, E036, E047**.
- Intersection = 4, union = 4, Jaccard = 1 **in the fixture**.
- Ordered marginal R02 = 4 and R03 = 0 if R02 comes first.
- Leave-one-out R02 = 0 while R03 stays active; leave-one-out R03 = 0 while R02 stays active.
- Removing **both** from the baseline loses **4 unique findings**.

Two rules each having `leave_one_out = 0` never authorizes deleting both at once. Once R03 is removed, R02 becomes the sole layer of defense for those defects.

### 14.2. Sample Equivalence Differs From Control Equivalence

| Evidence level | What must be proven |
|---|---|
| **Sample-equivalence** | Identical IDs, statuses, source snapshot, and window |
| **Predicate-equivalence** | Identical semantics across `NULL`, Unicode, decimal scale, `Locale`, overflow, and source versions |
| **Control-equivalence** | Identical grain, source coverage, severity, timeliness, actions, audit trail, failure modes, and owner |

If R02 runs at the producer pre-normalization while R03 runs in the warehouse post-normalization, they catch faults at different checkpoints. Sample overlap never automatically proves R03 has zero **defense-in-depth** value.

### 14.3. Auditable Merge Procedure

1. Tag R03 as **MERGE_CANDIDATE**, not `RETIRED`.
2. Inspect predicates, source lineage, and live running versions/configs.
3. Add negative tests: `NULL`, spaces, signs, trailing zeros, nonzero extra digits, exponents, non-ASCII, late events, and replays.
4. Compare dual-run in SHADOW over the exact same population, cutoff, and reference.
5. Assess false negatives, source-specific differences, and evaluator coverage.
6. Benchmark latency/cost/CPU under representative workloads.
7. Record risk-owner approval and compensating controls.
8. Lower action severity of **one** rule versioned, preserving a rollback target.
9. Monitor drift and verify downstream source counts.
10. Retire formally only after verified release and audit.

The synthetic cost index may drop **47 → 29 indexed units / 1,000 events** if R03 is replaced (`18/47 ≈ 38.30%`) in the **synthetic model**, not actual CPU or p99 runtime.

## 15. Discover Control Gaps From Business Lineage

### 15.1. Six Dimensions and Current Gaps

| Dimension | Existing control | Gap |
|---|---|---|
| Completeness | R01 `order_id`, R06 `customer_id` | Batch/source manifest missing partitions |
| Validity | R02/R03 decimal, R04 non-negative | Applicability by transaction type; upper bounds |
| Accuracy | Amount parsing checks only | Cross-system ledger amount reconciliation at the same grain |
| Consistency | R05 currency in USD/EUR | R07 source currency vs. ledger |
| Uniqueness | Unique source IDs in fixture | Duplicate logical orders/revisions across retries |
| Timeliness | `PENDING` state present | Arrival lag, finality lag, late source corrections |
| Referential consistency | R06 non-null customer | R08 customer existence in authoritative master |

If a dimension lacks metrics, record **NOT_ASSESSED** rather than assuming PASS.

~~~mermaid
flowchart LR
  A["Raw source events"] --> B["Existing validity + completeness"]
  B --> C["Curated facts"]
  L["Finalized ledger"] --> D["Cross-system currency / amount"]
  M["Customer master SCD2"] --> E["Referential integrity"]
  C --> D
  C --> E
  W["Manifest + watermark"] --> F["Source completeness / timeliness"]
  D --> G["Consumer data product"]
  E --> G
  F --> G
~~~

Along every link ask: who catches missing inputs/partitions, is the reference finalized, does the join yield an exact 1:1 match, are source-valid yet ledger-inconsistent rows caught, and can duplicate retries inflate totals?

### 15.2. Gaps Not Ready to Become Active Rules Yet

| Gap ID | Invariant | Status |
|---|---|---|
| CUR-01 | Source currency equals authoritative ledger | R07 `SHADOW_CANDIDATE` |
| FK-01 | Non-null customer matches reference as-of | R08 `HOLD_REFERENCE_REMEDIATION` |
| UNI-01 | One logical order/revision, zero double replay | `REQUIRE_BUSINESS_KEY` |
| SLA-01 | Event/partition arrives within deadline | `REQUIRE_TIMESTAMPS` |
| AMT-01 | Amount aggregate matches authoritative ledger | `REQUIRE_REFERENCE` |
| SRC-01 | All source partitions accounted for | `REQUIRE_MANIFEST` |

Without source evidence or valid denominators, a backlog gap is an **engineering/data contract to build**, not yet a deployable rule.

## 16. R07: Allowed Currency Differs From Ledger-Matched Currency

### 16.1. R05 and R07 Serve Two Distinct Purposes

- E009: USD at source, EUR in ledger → R05 `PASS`, R07 `VIOLATION`.
- E025: USD/EUR → R05 `PASS`, R07 `VIOLATION`.
- E041: USD/EUR → R07 `VIOLATION`, yet `UNREVIEWED`.
- E048: USD/EUR, reference `PENDING` → **UNKNOWN_NOT_FINAL**, never FAIL prematurely.
- E008: XYZ/XYZ → R05 `VIOLATION`, R07 `PASS` because text matches despite invalid product currency.

Thus R07 adds **3 unique findings**: 2 reviewed BAD, 1 unreviewed. It requires a `FINAL` ledger keyed by event/revision, tenant/source, and as-of time. A currency code being syntactically valid in isolation **does not** prove consistency across two systems.

### 16.2. Production Scope for R07

Specify business identity, ledger snapshot/cutoff, finality manifests, one-to-one reference cardinality, currency normalization, NULL/missing/no-reference/ambiguous states, correction revisions, source coverage, alert severity, and fail-closed semantics. Run in **SHADOW** until reviewed precision/coverage, SLOs, and owner approval are secured.

E048 is not a confirmed missed violation because the reference is non-FINAL. Once the ledger reaches FINAL, issue a **new assessment revision** rather than rewriting history to claim R07 confirmed four violations at the earlier cutoff.

## 17. R08: Having a `customer_id` Does Not Guarantee Master Existence

### 17.1. R06 and R08 Do Not Replace Each Other

R06 catches three `NULL` customer IDs (E014, E030, E042). R08 is inapplicable to `NULL` keys yet catches:
- E011: reviewed `BAD`.
- E027: reviewed `BAD`.
- E039: reviewed `GOOD`, **confirmed false positive**.
- E045: `UNREVIEWED`.

R08 has 2 reviewed true positives, 1 reviewed false positive, and 1 unreviewed hit. Over the three reviewed hits, reviewed-only false-positive rate is `1/3 ≈ 33.33%` — **never** claim a population FP rate or call `1/4` the reviewed FP rate.

### 17.2. Root Cause of E039 Blocks Promotion

Independent review confirmed C039 exists in the authoritative master, yet lookup returned false on a snapshot flagged FINAL. Likely causes:
- Incomplete reference replica despite manifest claiming FINAL.
- Mismatched tenant namespace or key normalization.
- Missing or overlapping SCD2 validity bounds.
- Unsynced customer merge/restoration.
- Lookup timeout/error mapped erroneously to `NOT_FOUND`.

Never flip the GOOD label to BAD to make golden tests pass, nor pick an arbitrary reference version. Open an incident, verify reference authority, fix catalog/manifest/temporal joins, re-review E039 and E045, and only then run R08 in SHADOW.

### 17.3. Illustrative Production SQL Checking Effective Time and Cardinality

~~~sql
-- ILLUSTRATIVE: do not execute against the TEMP fixture tables.
SELECT
  o.order_id,
  CASE
    WHEN o.customer_id IS NULL THEN 'MISSING_CUSTOMER'
    WHEN NOT m.is_final THEN 'REFERENCE_PENDING'
    WHEN COUNT(d.customer_version_id)=0 THEN 'NO_REFERENCE_FINAL'
    WHEN COUNT(d.customer_version_id)=1 THEN 'MATCHED_UNIQUE'
    ELSE 'AMBIGUOUS_REFERENCE'
  END AS status
FROM order_events AS o
CROSS JOIN one_approved_reference_manifest AS m
LEFT JOIN customer_scd2 AS d
  ON d.tenant_id=o.tenant_id
 AND d.customer_id=o.customer_id
 AND o.event_time>=d.valid_from
 AND (d.valid_to IS NULL OR o.event_time<d.valid_to)
 AND d.snapshot_id=m.snapshot_id
GROUP BY o.order_id,o.customer_id,m.is_final;
~~~

Assumes `one_approved_reference_manifest` holds **exactly one versioned row**. With multiple manifests, select the authoritative snapshot before `CROSS JOIN` to avoid row multiplication. Multi-tenant models must also group by `tenant_id` and full identity scope. This is a design snippet, using a different schema from `dq_review_events`.

**Decision:** Keep R08 at **HOLD_REFERENCE_REMEDIATION** with zero blocking authority. Only after reference remediation and independent adjudication may SHADOW/canary proceed.

## 18. Control Gaps Beyond the Two Candidates

To avoid tuning the portfolio strictly around fixture columns, keep these backlog items visible:
- **Uniqueness** by order/revision across Kafka replays/backfills.
- **Timeliness** covering event/ingest/finalization lag and grace windows.
- **Source completeness** via manifests, offsets, partitions, and missed populations.
- **Aggregate accuracy** across currency totals and payment/invoice grains.
- **Applicability / validity** — negative amounts may be valid for refunds, so R04 needs transaction status in live schemas.
- **Reference quality** — catalogs marked FINAL can still break as E039 proved.

Each gap requires a business owner, source of truth, eligibility criteria, snapshot/cutoff, risk severity, denominator, and default UNKNOWN/ERROR semantics before becoming actionable.

## 19. Controlled Improvement Cycle and Observation Modes

### 19.1. Standard Cycle

~~~mermaid
flowchart TD
  A["Inventory controls and owners"] --> B["Freeze source and reference snapshots"]
  B --> C["Profile coverage and evaluate rules"]
  C --> D["Compute overlap, union, marginal and leave-one-out"]
  D --> E["Independent review of flagged and passed events"]
  E --> F{"Enough evidence?"}
  F -->|No| G["Fill review/reference/manifest gaps"]
  G --> C
  F -->|Yes| H{"Disposition?"}
  H -->|Critical keep| I["Negative sentinel and monitoring"]
  H -->|Merge candidate| J["Dual-run / equivalence / owner approval"]
  H -->|New gap| K["Contract / SHADOW / adjudication"]
  J --> L["Canary with rollback + SLO"]
  K --> L
  I --> M["Periodic review + incidents"]
  L --> M
  M --> A
~~~

Evaluations require **immutable source snapshots, rule versions, reference versions, and review-label versions**. Comparing R02 on B01 with R03 on B03 while schemas drift is not a fair overlap measurement.

### 19.2. Disposition per Rule Post-Review

| Rule | Provisional decision | Mandatory conditions |
|---|---|---|
| R01 | **KEEP_CRITICAL** | Verify source coverage and negative sentinels |
| R02 | **KEEP** | Preserve input lexical/scale validation |
| R03 | **MERGE_CANDIDATE** | Dual-run proof and rollback; do not retire immediately |
| R04 | **KEEP_WITH_REVIEW** | Confirm validity rules for refunds / negative amounts |
| R05 | **KEEP** | Enforce product/version-specific currency policy |
| R06 | **KEEP_AND_ADJUDICATE** | Review the three NULL-customer events and applicability |
| R07 | **SHADOW_VALIDATE** | Require FINAL ledger, GOOD/BAD labels, and SLO |
| R08 | **HOLD_REFERENCE_REMEDIATION** | Investigate E039 and fix source reference truth |

These conclusions apply to the **synthetic fixture**, not live organizational deployment state.

### 19.3. Never Give Evaluators Direct Blocking Authority

Evaluators emit statuses and evidence; action routers use legacy controls, approvals, and rollout config versions to decide enforcement. Under SHADOW:
- All candidate findings still persist with provenance.
- New rules **add zero blocks/holds** to baseline-eligible data.
- Existing gates remain unchanged.
- Never fire `DELETE`/reject/publish from counterfactual `would_block` counters.
- On reference/monitor failure, emit `UNKNOWN/ERROR` and coverage gaps — never beautify dashboards with 0 violations.

CANARY/ENFORCE approval requires hard gates covering source completeness, independent adjudication, latency SLOs, rollback drills, on-call authority, and consumer risk.

### 19.4. Rollout Halt Triggers

Halt or narrow scope whenever:
- A confirmed false block hits a critical business record.
- Reviewer/reference labels are disputed or source manifests are not FINAL.
- Actual exposure exceeds approved canary scope.
- Evaluator error rates, p99 latency, source lag, or backlogs breach SLOs.
- Rule/code/config/source versions mismatch.
- Waivers/exceptions are misused outside authority.
- Evidence sinks fail to persist auditable decisions.
- On-call staffing or idempotent release paths for held data are absent.

Rollback **disables actions from the new rule only**, leaving legacy gates active; previously held records require review and authorized release rather than blind auto-publishing.

## 20. Dashboards: Separate Populations, Findings, and Reviewed Truth

### 20.1. SLIs Must Carry Denominators

| Metric | Numerator / denominator | Notes |
|---|---|---|
| Source coverage | Seen logical IDs / manifest expected IDs | Missing manifest → UNKNOWN |
| Evaluator coverage | Outcome rows / expected applicable event×rule pairs | `48 × 8 = 384` in fixture |
| Rule hit rate | `VIOLATION` / comparable rule evaluations | Separate UNKNOWN/NOT_APPLICABLE |
| Baseline unique rate | 15 / 48 | Not confirmed defect rate |
| Expanded unique rate | 22 / 48 | Includes 1 reviewed FP and 8 unreviewed |
| Incremental candidate rate | 7 / 48 | Never assume all 7 are real defects |
| Reviewer coverage | 30 / 48 | Labels reflect selection bias |
| Reviewed-only baseline recall | 9 / 13 | Strictly over reviewed BADs |
| Reviewed-only expanded recall | 13 / 13 | Never extrapolate to population recall |
| Reviewed-only baseline precision | 9 / 9 | Zero reviewed FPs in baseline |
| Reviewed-only expanded precision | 13 / 14 | One reviewed GOOD flagged |
| Reference unknown rate | 8 UNKNOWN / 384 rule evaluations | Same 4 source events across 2 rules |
| Cost index | Synthetic units per 1,000 events | Not measured runtime |
| Alert actionability | Verified actioned alerts / total alerts | Requires reviewer/action records |
| Data recovery SLO | Held records resolved within SLA / eligible held | Applies only under live gating |

**8 UNKNOWN outcomes does not mean 8 distinct source events**: R07 and R08 both emit UNKNOWN on the same four IDs. Likewise, 26 rule hits does not mean 26 bad records.

### 20.2. SQL for Reviewed Rates Protected Against Division by Zero

~~~sql
WITH stats AS (
 SELECT
  COUNT(*) FILTER (
    WHERE expanded_flagged AND truth_label='BAD'
  ) AS tp,
  COUNT(*) FILTER (
    WHERE expanded_flagged AND truth_label='GOOD'
  ) AS fp,
  COUNT(*) FILTER (
    WHERE truth_label='BAD'
  ) AS reviewed_bad
 FROM dq_review_truth_joined
)
SELECT
  tp,fp,reviewed_bad,
  tp::NUMERIC/NULLIF(tp+fp,0)
    AS reviewed_precision_or_null,
  tp::NUMERIC/NULLIF(reviewed_bad,0)
    AS reviewed_recall_or_null
FROM stats;
~~~

Expected: `tp = 13, fp = 1, reviewed_bad = 13, precision = 13/14, recall = 13/13`. Never round ratios before evaluating policy thresholds; state rounding rules when formatting for display.

### 20.3. Never Feed Reviewer Truth Into Evaluators

Labels are produced separately and independently of rule verdicts. Labeling via "rule flag = true ⇒ BAD" makes precision 100% by tautology. Reviewers require:
- Independent business contracts / authoritative truth sources.
- Snapshots/cutoffs, business ID/revisions, roles, and approved reviewer identities.
- Explicit separation of `BAD / GOOD / INCONCLUSIVE / NOT_REVIEWED`.
- Dispute resolution and correction/restatement workflows.
- Sampling designs covering all sources/cohorts plus rare cases.
- Redaction/RBAC over sensitive fields.

### 20.4. Why 30 Labels Can Still Skew Conclusions

WEB has 11/16 reviewed, POS 11/16, PARTNER 8/16. Within PARTNER, E039 was reviewed GOOD while E041/E044/E045/E046/E047 remained unreviewed. Estimating population FP/TP rates requires stratifying by source, batch, tier, and risk while accounting for selection bias — not treating 30 reviewed rows as representative.

## 21. Performance Operations, Alerting, and Evidence Durability

### 21.1. Compare Costs Only Across Identical Scope

For a real future benchmark:
1. Keep the same 48-source-style contract scaled up to representative volume.
2. Measure p50/p95/p99 latency, CPU, memory, GC, DB reference lookups, and disk spills.
3. Run against matched source manifests/cutoffs and pinned rule/policy snapshots.
4. Separate warm-cache vs. cold-cache runs, source skew, and reference latency.
5. Track eligible, evaluated, violation, unknown, and dropped diagnostic sample counts.
6. Compute cost per **reviewed incremental true positive** only when reviewer sampling is representative; return `NOT_ASSESSED` when denominator is 0.
7. Factor human review hours, false-block remediation, and downstream data loss.
8. Enforce explicit SLOs, backpressure limits, and fail behavior.

Never pass off synthetic indexed cost units as real benchmark telemetry.

### 21.2. Shadow Observers Must Never Stifle Pipelines

~~~text
Immutable source / replay log
  +--> Existing business gate --> Current publisher
  |
  +--> Isolated candidate rule evaluator
         +--> Durable essential outcomes + counters
         +--> Bounded redacted diagnostic sample queue
                      +--> Sink healthy: store samples
                      +--> Sink slow: retry/drop OPTIONAL samples only
~~~

If essential evidence persistence fails, emit `ERROR_EVALUATING` and coverage gaps per contract. Optional diagnostic samples may drop under quota saturation, yet **findings and required audit trails must never be trimmed just to keep dashboards green**. A shadow observer backpressuring the baseline path is an operational incident.

### 21.3. Persist Essential Fields for Reproducibility

| Field | Purpose |
|---|---|
| `evaluation_run_id, source_snapshot, manifest` | Population accuracy and completeness |
| `event_id, logical_revision, source_system` | Business identity and idempotency |
| `rule_id, rule_version, compiled_hash` | Predicate reproducibility |
| `reference_snapshot, cutoff, finality` | Lookup authority and as-of state |
| `candidate_status, reason, eligibility` | Evaluator decision |
| `review_label, reviewer_id, review_snapshot` | Independent truth provenance |
| `rule_set_version, marginal_context` | Rule ordering/union for novel-hit metrics |
| `cost_model_version, benchmark_id` | Separates synthetic from live measurements |
| `decision_disposition, approved_by, effective_at` | Audit trail for keep/merge/deprecate |
| `rollback_target, incident_id, consumer_impact` | Change safety |
| `evaluated_at, checkpoint_tx, sink_ack` | Durability and timeliness |

Use bounded metric labels (`dataset/source/rule/version/status/severity/window`) — **never** `event_id`, `customer_id`, raw monetary values, record pointers, or PII; drill down through the secured evidence ledger.

## 22. Investigation and Improvement Decision Runbook

### 22.1. Fifteen-Step Review Workflow

1. Inventory rules, scopes, owners, and risk tiers.
2. Pin source manifest/cutoff, business event grain/revisions, and rule versions.
3. Verify input and evaluator coverage; never score zero-hit rules under missing coverage.
4. Separate `PASS`, `VIOLATION`, `UNKNOWN`, `NOT_APPLICABLE`, and `ERROR_EVALUATING`.
5. Count distinct flagged IDs per rule and the baseline union.
6. Measure pairwise overlaps over the exact same population and rule set.
7. Compute ordered marginal gains and **leave-one-out** impact for retirement candidates.
8. Verify predicate equivalence, sources, grains, timeouts, and failure domains.
9. Slice by source, tenant, amount band, and business status.
10. Collect independent reviewer labels across both flagged **and passed** samples.
11. Split TP/FP/UNREVIEWED; verify reference finality and disputed truth.
12. Identify missing controls across business lineage and all six dimensions.
13. Measure representative compute/latency plus incident/on-call/review costs.
14. Document owner-approved dispositions with compensating controls, rollout plans, SLOs, and rollbacks.
15. Reconcile downstream after changes, retaining audits and next review date.

### 22.2. Mandatory Escalation Triggers

- R08 flags E039 as missing customer while authoritative master confirms valid.
- R01 shows zero hits right after upstream dropped a `NOT NULL` constraint.
- R03 gets disabled before R02 proves production-equivalent.
- Reviewers label only flagged rows without sampling passed records.
- R07 confirms mismatches against a `PENDING` ledger or mismatched cutoff.
- Physical retries from one source artificially inflate raw rule hits.
- Dashboard prints zero violations while the evaluator wrote zero outcomes.
- A new rule blocks production before completing approval gates.
- Config flips to `ENFORCE` without risk-owner sign-off.

### 22.3. Owner Matrix per Issue Type

| Issue | Owner | Supporting team |
|---|---|---|
| Duplicate rule / logic drift | Data engineering | Steward + SRE |
| Critical zero-hit sentinel | Data product owner | Producer / schema owner |
| Missing reviewer labels | Quality governance | Independent reviewers |
| Ledger currency mismatch | Finance / source ledger owner | BI + engineering |
| Customer reference E039 | Customer master owner | Steward + identity team |
| Backpressure / evaluator outage | Platform / SRE | DQ developer |
| Premature retirement decision | Change approver / risk owner | Audit |
| Missing manifest / timeliness | Source pipeline owner | SRE + consumer |
| False block / release | Business owner / on-call | Steward + downstream teams |

### 22.4. Criteria to Close a Portfolio Review Change

- Change request/version, approvals, and delta history recorded.
- Source, label, and reference snapshots match with sufficient coverage.
- Decisions never promote `UNKNOWN/UNREVIEWED` to `GOOD`.
- Candidate implementation benchmarked against baseline with rollback ready.
- Source/consumer owners accepted residual risk.
- Evidence ledger has zero missing statuses or checksum mismatches.
- High-severity incidents like E039 have assigned owners and tracked remediation.
- Diagnostic metrics and source populations reconciled post-change.
- No held data remains stranded indefinitely upon rule rollback.
- Next scheduled review cadence recorded.

## 23. Sample Decision Record for a Review Cycle

~~~yaml
review_id: synthetic-dq-portfolio-2026-12
policy_version: dq-rule-review-v1
source_population: 48_logical_events
source_snapshots: [B01_WEB, B02_POS, B03_PARTNER]
reviewed_truth:
  GOOD: 17
  BAD: 13
  UNREVIEWED: 18
active_rules: [R01, R02, R03, R04, R05, R06]
candidate_rules: [R07, R08]
measures:
  active_rule_hits: 19
  baseline_unique: 15
  all_rule_hits: 26
  expanded_unique: 22
  new_unique: 7
  reviewed_bad_incremental: 4
  reviewed_good_incremental: 1
  unreviewed_incremental: 2
  synthetic_cost_active_per_1000: 47
  synthetic_cost_all_per_1000: 142
decisions:
  R01: KEEP_CRITICAL
  R02: KEEP
  R03: MERGE_CANDIDATE_DUAL_RUN
  R04: KEEP_WITH_APPLICABILITY_REVIEW
  R05: KEEP
  R06: KEEP_AND_ADJUDICATE
  R07: SHADOW_VALIDATE
  R08: HOLD_REFERENCE_REMEDIATION_E039
deployment_approved: false
required_approvals:
  - business_owner
  - data_steward
  - platform_sre
comment: Synthetic teaching record; no production action is authorized.
~~~

This YAML sits inside **lesson documentation**, not worker config metadata, representing an unapproved proposal. Even a review cycle that neither adds nor deletes a rule — yet discovers four additional verified BAD events, one confirmed FP, and three unreviewed missing-key findings — **still delivers substantial operational value**.

## 24. Quality-Review Anti-Patterns

| Anti-pattern | Why it fails | Proper practice |
|---|---|---|
| 0 hits → `DROP` | May be a critical sentinel or disabled check | Verify coverage + negative sentinels + risk review |
| Two rules have Jaccard = 1 → `DROP` both | Loses all 4 R02/R03 findings | Retire one at a time; check leave-one-out |
| Summing all rule hits as affected events | Double-counts R02/R03 overlap | Count distinct business IDs |
| Relying strictly on ordered marginal | Order-dependent; ignores backup controls | Combine leave-one-out + risk analysis |
| Treating `UNREVIEWED` as `GOOD` | Inflates precision | Report `NULL / NOT_ASSESSED` |
| 0 reviewed TPs on R06 → low value | All 3 hits remain unreviewed | Target adjudication reviews |
| R07 `PENDING` ledger → currency FAIL | Reference lacks authority | Emit `UNKNOWN_NOT_FINAL` |
| Reference flag `FINAL` → always accurate | E039 proved false positive | Run reference quality checks |
| R06 non-null → customer exists | Non-null differs from referential integrity | Run R08 against complete master |
| R05 allowed USD → matches ledger USD | Validity differs from cross-system consistency | Run R07 |
| Measuring precision from flagged-only labels | Blind to false negatives | Sample and review `PASS` rows |
| Using synthetic cost units as CPU ms | Indices never measure runtime | Run representative benchmarks |
| Blocking production because candidate has >0 hits | False blocks lacking approvals | Follow SHADOW + canary gates |
| Filtering invalid/NULL rows in SQL `WHERE` | Drops denominator events | Emit one disposition per input event |
| Putting `event_id` in metric labels | High-cardinality and PII leakage | Use bounded labels |
| Physical replay inflating hits | Counts retries twice | Key by revision and idempotency |
| Hiding evaluator errors as zero violations | False PASS | Emit `ERROR_EVALUATING` + coverage |
| Picking one SCD2 version arbitrarily | Breaks historical truth | Enforce `0 / 1 / >1` cardinality states |
| Presenting reviewed-only recall as population recall | Selection bias | Disclose sampling scope |
| Auto-publishing all held data on rollback | Releases genuine unaddressed defects | Perform authorized replay/release |
| Rewriting E039 label from GOOD to BAD | Hides reference source defect | Perform RCA and fix master |
| Updating historical verdicts in place unversioned | Destroys reproducibility | Persist immutable as-was-known records |
| Persisting only a few error samples | Under-counts real defects | Persist essential counters/ledgers |
| Retiring rules without notifying consumers | Hidden downstream completeness gaps | Enforce ownership & notifications |

## 25. Practical Exercises A–AD With Solutions

### Exercise A — How Many Logical Events?

`B01/WEB`, `B02/POS`, and `B03/PARTNER` each supply 16 events.

**Solution:** \(16+16+16=\mathbf{48}\) logical events. If Kafka replays deliver the same logical event multiple times, never inflate the denominator when grain is event ID + revision.

### Exercise B — How Many Rule-Evaluation Outcomes?

48 events evaluated across 8 rules (6 ACTIVE, 2 CANDIDATE).

**Solution:** \(48\times8=\mathbf{384}\). However, if any evaluator emits `ERROR/MISSING`, never count all 384 as evaluated merely because the rest passed.

### Exercise C — Should Zero-Hit R01 Be Removed?

Across 48 events, R01 checks non-null `order_id` and records 0 `VIOLATION`s.

**Solution:** **Never remove automatically.** It may serve as a critical sentinel protected by upstream constraints. Verify manifests, rejected pre-DQ inputs, negative sentinel tests, and business risk first.

### Exercise D — Hit Count of R02

R02 flags E004, E020, E036, E047.

**Solution:** **4 distinct hits**, of which E004/E020/E036 are reviewed `BAD` and E047 is `UNREVIEWED`. Do not label all four confirmed bad.

### Exercise E — Is R03 Truly Valueless?

R03 catches the exact same four IDs as R02.

**Solution:** **Ordered incremental = 0 in the fixture**, yet that never proves global uselessness. R03 may sit independently upstream/downstream or handle failures differently; require equivalence proofs, dual-run, and owner sign-off.

### Exercise F — Jaccard Similarity of R02/R03

Intersection = 4, union = 4.

**Solution:** Jaccard \(4/4=\mathbf{1}\) on this sample. Does not prove runtime interchangeability across sources, periods, or versions.

### Exercise G — What Is Lost by Removing R02 Alone?

R03 remains active and catches the same four records.

**Solution:** Leave-one-out lost unique hits for R02 is **0** — strictly conditional on R03 staying active over identical scope.

### Exercise H — What Is Lost by Removing R03 Alone?

R02 remains active with the same hit set.

**Solution:** Leave-one-out lost unique hits for R03 is **0**. That makes R03 a `MERGE_CANDIDATE`, not an immediate `DROP_NOW`.

### Exercise I — Removing Both R02 and R03?

Remaining rules do not catch E004, E020, E036, E047.

**Solution:** Loses **4 unique findings**. Seeing two `leave-one-out = 0` values and retiring both simultaneously is an operational bug because marginal values depend on the post-change catalog.

### Exercise J — Baseline Total Rule Hits

R01..R06 have hit counts `0, 4, 4, 4, 4, 3`.

**Solution:** **19 rule-hit occurrences**, yet only **15 distinct flagged events**. The 4 extra hits come from R02/R03 overlap.

### Exercise K — Baseline Unique Flagged Events by Source

WEB has 4, POS has 4, PARTNER has 7.

**Solution:** **15** distinct flagged events total. Do not conclude PARTNER has the worst true quality without checking review bias and source mix.

### Exercise L — R04 on Bad Scale Input

E036 has `amount_text = 12.345`; R02/R03 flag invalid scale.

**Solution:** R04 returns **NOT_APPLICABLE** because the amount cannot normalize cleanly to 2 decimals. Never treat it simultaneously as a valid non-negative number; validity precedence preserves meaning.

### Exercise M — Does R05 Catch USD/EUR Mismatches?

E009 has currency USD, ledger EUR.

**Solution:** R05 verifies allowed source currency (`USD/EUR`) so it **PASS**es. R07 checks cross-system ledger parity so it emits **VIOLATION**; each control guards a different invariant.

### Exercise N — Both Source and Ledger Hold Forbidden Currency

E008 has source `XYZ`, ledger `XYZ`.

**Solution:** R05 emits **VIOLATION** because `XYZ` violates product whitelist, while R07 emits **PASS** because both match text at `FINAL`. Passing one dimension never proves overall data validity.

### Exercise O — Missing Customer vs. Missing Foreign Key

E014 has `customer_id = NULL`; E011 has `customer_id = C011` with `customer_in_ref = false`.

**Solution:** E014 gets R06 `VIOLATION` and R08 `NOT_APPLICABLE_MISSING_KEY`. E011 gets R06 `PASS` and R08 `VIOLATION`. Keep completeness and referential integrity distinct.

### Exercise P — Why Can R06 Not Be Dismissed as Useless?

R06 has 3 hits while reviewed BAD and GOOD counts are both 0.

**Solution:** **3 UNREVIEWED hits**, so reviewed precision is **NOT_ASSESSED**, not 0%. Review the missing-customer cohort before judging.

### Exercise Q — Review Label Distribution

13 BAD, 17 GOOD, and 18 UNREVIEWED.

**Solution:** Total reviewed = **30** out of 48 (`30/48 = 62.5%` review coverage). High BAD prevalence among reviewed items can reflect selection bias, not population rate.

### Exercise R — Incremental Value of R07

R07 catches E009, E025, E041 — none caught by baseline.

**Solution:** **3 novel findings**: 2 reviewed BAD (E009, E025) and 1 UNREVIEWED (E041). Do not label all 3 confirmed true positives yet.

### Exercise S — E048 Mismatched Currencies Yet PENDING

E048 has source USD, ledger EUR, `reference_state = PENDING`.

**Solution:** R07 emits **UNKNOWN_NOT_FINAL**. Do not count E048 as a confirmed `VIOLATION` at current cutoff; await authoritative snapshot and run a versioned re-evaluation.

### Exercise T — Incremental Value of R08

R08 catches E011, E027, E039, E045 — none caught by baseline + R07.

**Solution:** **4 novel findings**: 2 BAD, 1 GOOD (E039 false positive), 1 UNREVIEWED. Having a confirmed FP blocks immediate `ENFORCE`.

### Exercise U — False-Positive Rate of R08

4 hits total, of which 3 are reviewed (2 BAD, 1 GOOD).

**Solution:** **Reviewed-only FP rate = `1/3 ≈ 33.33%`**, not `1/4 = 25%` and not population FP rate. Never assume the unreviewed hit is GOOD or BAD.

### Exercise V — Baseline Reviewed Precision

Baseline flags 9 reviewed BAD, 0 reviewed GOOD, and 6 UNREVIEWED.

**Solution:** Reviewed precision \(9/(9+0)=\mathbf{100\%}\) **within the 9 reviewed flags**. Never extrapolate 100% precision to the whole population.

### Exercise W — Expanded Reviewed Precision

Expanded flags 13 BAD, 1 reviewed GOOD, and 8 UNREVIEWED.

**Solution:** Reviewed precision \(13/(13+1)=\mathbf{92.86\%}\). Dropping below 100% does not mean controls degraded; expanded union caught 4 extra BAD records alongside one reference FP.

### Exercise X — Reviewed Recall

Total reviewed BAD = 13; baseline catches 9, expanded catches 13.

**Solution:** Baseline reviewed recall = **9/13 ≈ 69.23%**; expanded reviewed recall = **13/13 = 100%**. Never claim 100% population recall while 18 events remain unreviewed.

### Exercise Y — Expanded Union Total

Baseline 15 + R07 adds 3 + R08 adds 4.

**Solution:** **22 distinct flagged events**. Total expanded rule hits = 26 due to 4 overlapping R02/R03 flags; never equate rule-hit occurrences with impacted records.

### Exercise Z — Expanded Unflagged Events

48 source events and 22 distinct flagged events.

**Solution:** **26 events** have zero `VIOLATION`s. Some contain `UNKNOWN` or `NOT_APPLICABLE`, so "unflagged" **never** equals global data-quality PASS.

### Exercise AA — Synthetic Cost Index

R01..R06 indexed costs: `2, 12, 18, 5, 4, 6`; R07 = `40`, R08 = `55`.

**Solution:** Baseline **47**, full proposed **142 units / 1,000 events**. If R03 is genuinely proven replaceable, baseline becomes 29. These are not measured p99 latencies and require real benchmarking.

### Exercise AB — Why Must E039 Be Investigated?

E039 has non-null customer, lookup false, `reference_state = FINAL`, and reviewer `GOOD`.

**Solution:** R08 produced a confirmed false positive likely caused by an incomplete master replica, namespace bug, or as-of join bug. Never change reviewer GOOD to BAD; trigger reference RCA and hold R08 at `HOLD_REFERENCE_REMEDIATION`.

### Exercise AC — Can Timeliness Pass Without Timestamps?

The fixture carries `reference_state` yet lacks full event/ingest/processing/finalized timestamps and SLAs.

**Solution:** No. Timeliness is largely **NOT_ASSESSED**, needing source metadata, finality manifests, and latency SLOs; never use input validity as proof of timeliness.

### Exercise AD — Post-Review Decisions

We observe sample overlap on R03, unreviewed hits on R06, added BAD catches on R07, a confirmed FP on R08, and zero hits on R01.

**Solution:** **Keep R01/R02/R04/R05**, designate **R03 as dual-run/merge candidate**, **prioritize adjudicating R06**, run **R07 in SHADOW**, and hold **R08 at HOLD_REFERENCE_REMEDIATION**. Do not retire or enforce immediately; secure source/reference truth, owner sign-offs, SLOs, and rollback plans.

## 26. Golden Tests G01–G50: Per-Event and Portfolio-Wide

### 26.1. 48-Row Input Vector Matrix

Status codes in column **R01..R08**: `P = PASS`, `V = VIOLATION`, `U = UNKNOWN_NOT_FINAL`, `N = NOT_APPLICABLE / NOT_APPLICABLE_MISSING_KEY`. Eight-character string ordered R01→R08; independent truth sits in a separate column.

| Gold ID | Event / source | Baseline flag? | Expanded flag? | Reviewed truth | R01..R08 |
|---|---|---|---|---|---|
| G01 | E001 / WEB | N | N | GOOD | `PPPPPPPP` |
| G02 | E002 / WEB | N | N | GOOD | `PPPPPPPP` |
| G03 | E003 / WEB | N | N | GOOD | `PPPPPPPP` |
| G04 | E004 / WEB | Y | Y | BAD | `PVVNPPPP` |
| G05 | E005 / WEB | N | N | GOOD | `PPPPPPPP` |
| G06 | E006 / WEB | Y | Y | BAD | `PPPVPPPP` |
| G07 | E007 / WEB | N | N | GOOD | `PPPPPPPP` |
| G08 | E008 / WEB | Y | Y | BAD | `PPPPVPPP` |
| G09 | E009 / WEB | N | Y | BAD | `PPPPPPVP` |
| G10 | E010 / WEB | N | N | GOOD | `PPPPPPPP` |
| G11 | E011 / WEB | N | Y | BAD | `PPPPPPPV` |
| G12 | E012 / WEB | N | N | UNREVIEWED | `PPPPPPUU` |
| G13 | E013 / WEB | N | N | UNREVIEWED | `PPPPPPPP` |
| G14 | E014 / WEB | Y | Y | UNREVIEWED | `PPPPPVPN` |
| G15 | E015 / WEB | N | N | UNREVIEWED | `PPPPPPPP` |
| G16 | E016 / WEB | N | N | UNREVIEWED | `PPPPPPPP` |
| G17 | E017 / POS | N | N | GOOD | `PPPPPPPP` |
| G18 | E018 / POS | N | N | GOOD | `PPPPPPPP` |
| G19 | E019 / POS | N | N | GOOD | `PPPPPPPP` |
| G20 | E020 / POS | Y | Y | BAD | `PVVNPPPP` |
| G21 | E021 / POS | N | N | GOOD | `PPPPPPPP` |
| G22 | E022 / POS | Y | Y | BAD | `PPPVPPPP` |
| G23 | E023 / POS | N | N | GOOD | `PPPPPPPP` |
| G24 | E024 / POS | Y | Y | BAD | `PPPPVPPP` |
| G25 | E025 / POS | N | Y | BAD | `PPPPPPVP` |
| G26 | E026 / POS | N | N | GOOD | `PPPPPPPP` |
| G27 | E027 / POS | N | Y | BAD | `PPPPPPPV` |
| G28 | E028 / POS | N | N | UNREVIEWED | `PPPPPPUU` |
| G29 | E029 / POS | N | N | UNREVIEWED | `PPPPPPPP` |
| G30 | E030 / POS | Y | Y | UNREVIEWED | `PPPPPVPN` |
| G31 | E031 / POS | N | N | UNREVIEWED | `PPPPPPPP` |
| G32 | E032 / POS | N | N | UNREVIEWED | `PPPPPPPP` |
| G33 | E033 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G34 | E034 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G35 | E035 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G36 | E036 / PARTNER | Y | Y | BAD | `PVVNPPPP` |
| G37 | E037 / PARTNER | N | N | GOOD | `PPPPPPPP` |
| G38 | E038 / PARTNER | Y | Y | BAD | `PPPVPPPP` |
| G39 | E039 / PARTNER | N | Y | GOOD | `PPPPPPPV` |
| G40 | E040 / PARTNER | Y | Y | BAD | `PPPPVPPP` |
| G41 | E041 / PARTNER | N | Y | UNREVIEWED | `PPPPPPVP` |
| G42 | E042 / PARTNER | Y | Y | UNREVIEWED | `PPPPPVPN` |
| G43 | E043 / PARTNER | N | N | UNREVIEWED | `PPPPPPUU` |
| G44 | E044 / PARTNER | Y | Y | UNREVIEWED | `PPPPVPPP` |
| G45 | E045 / PARTNER | N | Y | UNREVIEWED | `PPPPPPPV` |
| G46 | E046 / PARTNER | Y | Y | UNREVIEWED | `PPPVPPPP` |
| G47 | E047 / PARTNER | Y | Y | UNREVIEWED | `PVVNPPPP` |
| G48 | E048 / PARTNER | N | N | UNREVIEWED | `PPPPPPUU` |
| **G49** | Total 48 source events, 8 rules | **15 distinct** | **22 distinct** | **13 BAD / 17 GOOD / 18 UNREVIEWED** | **343 PASS / 26 VIOLATION / 8 UNKNOWN / 7 NOT_APPLICABLE** |
| **G50** | Change approvals | Never auto-DROP zero-hit R01 | Never auto-ENFORCE candidates | **E039=GOOD yet R08 VIOLATION** | **R03 merge candidate; R07 SHADOW; R08 HOLD** |

This matrix is derived from the SQL fixture and rule contracts. During practice, compare SQL/Java outputs against an **independent golden oracle** — never rewrite expectations to match a failing evaluator.

### 26.2. SQL Verifying All 8 Statuses per Event (Expected 0 Rows)

~~~sql
WITH expected(event_id,expected_signature) AS (
 VALUES
    ('E001', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E002', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E003', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E004', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E005', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E006', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E007', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E008', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E009', 'PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS'),
    ('E010', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E011', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E012', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL'),
    ('E013', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E014', 'PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY'),
    ('E015', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E016', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E017', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E018', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E019', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E020', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E021', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E022', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E023', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E024', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E025', 'PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS'),
    ('E026', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E027', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E028', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL'),
    ('E029', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E030', 'PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY'),
    ('E031', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E032', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E033', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E034', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E035', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E036', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E037', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|PASS'),
    ('E038', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E039', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E040', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E041', 'PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS'),
    ('E042', 'PASS|PASS|PASS|PASS|PASS|VIOLATION|PASS|NOT_APPLICABLE_MISSING_KEY'),
    ('E043', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL'),
    ('E044', 'PASS|PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS'),
    ('E045', 'PASS|PASS|PASS|PASS|PASS|PASS|PASS|VIOLATION'),
    ('E046', 'PASS|PASS|PASS|VIOLATION|PASS|PASS|PASS|PASS'),
    ('E047', 'PASS|VIOLATION|VIOLATION|NOT_APPLICABLE|PASS|PASS|PASS|PASS'),
    ('E048', 'PASS|PASS|PASS|PASS|PASS|PASS|UNKNOWN_NOT_FINAL|UNKNOWN_NOT_FINAL')
), actual AS (
 SELECT
   event_id,
   STRING_AGG(evaluation_status,'|' ORDER BY rule_id)
     AS actual_signature
 FROM dq_review_rule_evaluation
 GROUP BY event_id
)
SELECT
  COALESCE(e.event_id,a.event_id) AS event_id,
  e.expected_signature,
  a.actual_signature
FROM expected AS e
FULL OUTER JOIN actual AS a
  ON a.event_id=e.event_id
WHERE e.expected_signature IS DISTINCT
      FROM a.actual_signature
ORDER BY event_id;
~~~

Expected **0 rows**; `FULL OUTER JOIN` catches both missing expected events and unexpected out-of-golden events, not just matching-key mismatches.

### 26.3. Golden G49: Verify Row Counts, Statuses, Unions, and Reviewer Truth

~~~sql
WITH summary AS (
 SELECT
   COUNT(*) AS outcomes,
   COUNT(*) FILTER (
     WHERE evaluation_status='PASS'
   ) AS passes,
   COUNT(*) FILTER (
     WHERE evaluation_status='VIOLATION'
   ) AS violations,
   COUNT(*) FILTER (
     WHERE evaluation_status='UNKNOWN_NOT_FINAL'
   ) AS unknowns,
   COUNT(*) FILTER (
     WHERE evaluation_status LIKE 'NOT_APPLICABLE%'
   ) AS not_applicable
 FROM dq_review_rule_evaluation
), flags AS (
 SELECT
   COUNT(*) AS events,
   COUNT(*) FILTER (WHERE baseline_flagged)
     AS baseline_unique,
   COUNT(*) FILTER (WHERE expanded_flagged)
     AS expanded_unique
 FROM dq_review_population_flags
), truth AS (
 SELECT
   COUNT(*) FILTER (WHERE truth_label='BAD')
     AS bad,
   COUNT(*) FILTER (WHERE truth_label='GOOD')
     AS good,
   COUNT(*) FILTER (WHERE truth_label='UNREVIEWED')
     AS unreviewed
 FROM dq_review_truth_joined
)
SELECT
  s.outcomes,s.passes,s.violations,
  s.unknowns,s.not_applicable,
  f.events,f.baseline_unique,f.expanded_unique,
  t.bad,t.good,t.unreviewed,
  (s.outcomes=384 AND s.passes=343
   AND s.violations=26 AND s.unknowns=8
   AND s.not_applicable=7
   AND f.events=48 AND f.baseline_unique=15
   AND f.expanded_unique=22
   AND t.bad=13 AND t.good=17 AND t.unreviewed=18
  ) AS golden_g49_pass
FROM summary AS s CROSS JOIN flags AS f CROSS JOIN truth AS t;
~~~

Expected `golden_g49_pass = TRUE`. This asserts **consistency between fixture and implementation**, not authorization to retire or block live data.

### 26.4. G50: Governance Conditions as Explicit Assertions

Given the fixture results:
- R01 zero hits without proven compensating controls → do not auto-disable.
- R03 overlaps R02 identically in fixture without production equivalence proof → `MERGE_CANDIDATE` only.
- R06 has 3 unreviewed hits → collect labels; never compute 0% precision.
- R07 adds 2 reviewed BADs + 1 unreviewed; 4 reference PENDING → `SHADOW_VALIDATE`.
- R08 has **confirmed FP E039** → `HOLD_REFERENCE_REMEDIATION`; no blocking authority.
- Uniqueness, timeliness, aggregate accuracy, and source completeness lack full inputs → document unmeasured gaps.

Golden G50 must never degrade into `SELECT 1=1`. It demands owners, source/reference authority, review verdicts, and runbooks before touching any action router.

### 26.5. Additional Negative Test Vectors

| Scenario | Expected |
|---|---|
| `order_id` NULL in raw source | R01 `VIOLATION` |
| E036 amount `12.345` | R02/R03 `VIOLATION`; R04 `NOT_APPLICABLE` |
| Amount `2.000` with trailing zeros | R02/R03 `PASS` under exact normalization |
| Negative amount `-0.01` | R04 `VIOLATION` |
| `customer_id` NULL with PENDING reference | R06 `VIOLATION`; R08 `NOT_APPLICABLE_MISSING_KEY` |
| `customer_id` non-null, FINAL, yet not found | R08 `VIOLATION` |
| Currency `XYZ/XYZ` at FINAL | R05 `VIOLATION`; R07 `PASS` |
| Currency `USD/EUR` at PENDING | R07 `UNKNOWN_NOT_FINAL` |
| Identical event replay | One logical outcome per rule/version |
| Same business ID, changed revision | Versioned evaluation; never blindly overwrite |
| Reference lookup timeout | `ERROR_EVALUATING`, not `NO_REFERENCE_FINAL` |
| Missing reviewer labels | `UNREVIEWED`, not `GOOD` |
| Zero reviews for R06 | Reviewed precision `NOT_ASSESSED`, not 0 |
| Both R02/R03 disabled | Baseline loses 4 findings |
| R08 E039 with reviewer GOOD | Confirmed FP; production gate STOP |
| New rule enabled pre-approval | Unauthorized action; must reject |
| Extra source outside manifest | Coverage mismatch; review scope |
| Same source across different rule versions | Not directly comparable; freeze versions |
| Shadow evaluator writer crash | Monitoring gap; baseline must remain unblocked |
| Hard rollback | Legacy rules stay active; held data reviewed |

## 27. Acceptance Checklist for Rule Review and Gap Closure

- [ ] Source population, logical identity/revision, and manifest/cutoff fixed.
- [ ] All six DATA_QUALITY dimensions explicitly mapped to controls or gaps.
- [ ] Every rule carries ID/version, business invariant, scope, owner, and risk tier.
- [ ] Zero ownerless rules promoted to `ENFORCE`.
- [ ] Lifecycles (`ACTIVE/CANDIDATE/SHADOW/RETIRED`) decoupled from action routing.
- [ ] Source, event, and reference snapshots aligned in time and authority.
- [ ] Per-`event × rule` verdicts distinguish `PASS/VIOLATION/UNKNOWN/NA/ERROR`.
- [ ] NULL/PENDING rows never filtered out of expected source denominators.
- [ ] Physical retries never inflate unique flagged IDs.
- [ ] Lexically/scale-invalid decimals never auto-ROUNDed or TRIMmed to force PASS.
- [ ] Rule-hit counts distinguished from distinct flagged event counts.
- [ ] Baseline union = 15 in fixture; baseline rule-hit occurrences = 19.
- [ ] R02/R03 overlap = 4 IDs and Jaccard = 1 within fixture.
- [ ] Ordered incremental counts R01..R08 = `0, 4, 0, 4, 4, 3, 3, 4`.
- [ ] ACTIVE leave-one-out losses = `0, 0, 0, 4, 4, 3`.
- [ ] Never retire both R02 and R03 simply because each individual leave-one-out is 0.
- [ ] Zero-hit critical R01 backed by negative sentinel, coverage, and risk proof.
- [ ] R06's three unreviewed missing-customer hits explicitly disclosed.
- [ ] Independent reviewer labels kept outside evaluator inputs.
- [ ] Reviewer truth verified: 13 BAD, 17 GOOD, 18 UNREVIEWED.
- [ ] Reviewed-only ratios state denominators and selection scope.
- [ ] False positives and disputed truth preserve evidence rather than editing labels.
- [ ] R07 covers cross-ledger mismatches outside R05 without failing PENDING rows.
- [ ] R08 blocked from enforcement due to confirmed FP E039.
- [ ] Customer reference lookup enforces FINAL manifest, as-of, tenant, and `0/1/>1` cardinality.
- [ ] Source/ledger currencies compared at identical business ID/revision and units.
- [ ] Uniqueness, timeliness, source completeness, and aggregate accuracy gaps marked `NOT_ASSESSED` when inputs lack.
- [ ] All "cost units" flagged as synthetic indices, not latency benchmarks.
- [ ] Real benchmarks capture p95/p99/CPU/GC/DB lookups and failure modes.
- [ ] Raw PII, `customer_id`, and `event_id` excluded from metric labels.
- [ ] Reviewer sampling stratified by source/cohort and includes candidate PASS cases.
- [ ] Monitoring tracks source/evaluation coverage, queue depth, and evidence-ledger write failures.
- [ ] SHADOW mode produces zero side effects on legacy gates.
- [ ] Canary exposure measured directly, not assumed from hash bucket ratios.
- [ ] Configs, rules, sources, references, and review truth all versioned.
- [ ] Every deprecation proposal includes compensating controls and rollback.
- [ ] Production approvals signed by business owner, steward, and platform owner.
- [ ] Rollback never blindly releases legitimately held records without review.
- [ ] SQL and Java share exact 48 events, 30 reviewer labels, and 8 statuses.
- [ ] Golden G01–G50 and 30 exercises A–AD share identical math.
- [ ] STEP 6 Content QA and live SQL/Java test execution run separately; never claimed solely from authoring notes.
- [ ] Decisions archived with run ID, snapshots, owners, sign-off state, and next review date.

## 28. Summary

1. **Reviewing rules never means cutting rule counts blindly.** Value derives from preventing real risk, trustworthy coverage, explainability, sound cost, and clear ownership.
2. **Zero hits proves nothing about uselessness.** R01 has 0 hits in the fixture yet may be a critical sentinel; inspect source coverage, negative upstream tests, and risk first.
3. **Alert frequency differs from unique defective events.** Six ACTIVE rules generate 19 rule-hit occurrences across 15 distinct events because R02/R03 overlap on four IDs.
4. **Marginal rule value depends on the active portfolio.** R02 and R03 each have `leave-one-out = 0`, yet dropping both loses 4 events; change one rule at a time with versioning and rollback.
5. **Ground truth must remain independent, and incompleteness is a meaningful state.** Out of 48 events, only 30 are reviewed (13 BAD, 17 GOOD) and 18 are unreviewed — never extrapolate reviewed rates straight to the full population.
6. **Expanded coverage catches more defects alongside false-alarm risk.** R07/R08 add 7 distinct findings: 4 reviewed BADs, 1 reviewed GOOD (E039), and 2 unreviewed — address FPs and unreviewed cohorts prior to enforcement.
7. **Single-field validity never replaces relational consistency.** R05's currency whitelist misses source USD vs. ledger EUR; R06's non-null check cannot verify master existence.
8. **Reference finality and accuracy are integral parts of controls.** E048 `PENDING` cannot become a confirmed violation; E039 proves even `FINAL`-flagged catalogs can be incomplete.
9. **SQL/Java measure outcomes; governance makes decisions.** The fixture delivers 384 outcomes and 50 golden tests, yet cannot substitute for business approvals, reference incident fixes, or production SLOs.
10. **DATA_QUALITY improvement requires watching all six dimensions:** completeness, validity, accuracy, consistency, uniqueness, and timeliness. A healthy rule catalog knows **what to keep, what to merge, what gaps to fill, and what cannot yet be concluded**.
