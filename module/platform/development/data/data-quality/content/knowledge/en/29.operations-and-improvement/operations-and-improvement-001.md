# Deploying a New Rule in Observe-Only Mode Before Blocking Data

## Learning Objectives

In the **Operations and Improvement** chapter of the **DATA_QUALITY** service, a rule may look accurate on test data yet cause real harm if blocking is enabled immediately: lost valid orders, stalled pipelines, missing reports, or records lacking sufficient reference sources mistakenly flagged as invalid. This lesson guides you through moving **a new data quality rule from non-intrusive observation (shadow/observe-only) to canary, and only then considering enforcement**, with evidence-based controls, approvals, rollback capability, and post-deployment review.

After this lesson, learners will be able to:

1. Distinguish **rule evaluation**, **violation recording**, **simulated blocking impact**, **actual applied action**, and **data publication decisions**.
2. Explain why **SHADOW** mode must preserve the behavior of existing gates, including records already blocked by legacy rules.
3. Design shadow output containing source IDs, grain, rule version, reference snapshot, reason, severity, event/processing times, and immutable evidence.
4. Build an **OFF → SHADOW → CANARY → ENFORCE** progression path with stop conditions, approvals, accuracy verification, and rollback.
5. Understand why promotion criteria cannot rely solely on **violation rate**: false-positive adjudication, source coverage, SLOs, drift, data sensitivity, business impact, and `UNKNOWN` handling are required.
6. Measure **numerator/denominator** accurately, distinguishing `PASS`, `VIOLATION`, `EXEMPT_APPROVED`, `INVALID_INPUT`, and `UNKNOWN_NOT_FINAL`.
7. Write **PostgreSQL** over 48 synthetic events to compute candidate statuses and applied actions **without introducing blocking side effects in SHADOW**.
8. Write **Java 17** reproducing the same fixture, separating the pure evaluation function from the policy-applying router, verified with golden assertions.
9. Track cohort, source, partition, window, traffic, canary exposure, and shadow-vs-current-gate discrepancies; avoid treating expected hash bucket fractions as actual exposure rates.
10. Evaluate cases of `PENDING` references, invalid discount scale, unapproved waivers, rollback, and retry/replay.
11. Classify incidents across the six dimensions—**completeness, validity, accuracy, consistency, uniqueness, timeliness**—without turning evaluator errors into `PASS` data.
12. Design on-call runbooks, business/steward/SRE approvals, post-deployment reports, and rule improvement mechanisms that preserve lineage.

## 1. Why Not Enable a New Rule to Block Immediately?

A SQL data-check query may return the right row count in a fixture, but when used to **block** in production, it can mistakenly reject approved orders or hold data lacking sufficient evidence for too long. Typical root causes include:

- **New reference data is incomplete** or lagging across partitions.
- **Rule definition** omits approved campaign exemptions.
- **Wrong context**: VIP customers have different thresholds from STANDARD, or currency/tenant/source differs.
- **Wrong grain**: one physical replay is counted as two business records.
- **Rule conflicts with legacy gates**, altering dispositions without anyone approving the change.
- **Implementation divergence** between test SQL and Java/streaming workers.
- **Inaccurate canary exposure** due to small cohorts, uneven hash assignment, or skew.
- **Observation window is too short**, missing weekends, traffic peaks, late events, or batch backfills.
- **Evaluator timeout/OOM**, emitting no rule output while monitoring displays zero violations.

The safe approach is to **detect issues first, keep the existing pipeline as the baseline, collect evidence and investigate**, and only then consider impacting the business.

### 1.1. Design Questions Before Deployment

| Question | Mandatory Decision |
|---|---|
| Which quality dimension does the rule protect? | Primary dimension, supporting dimensions, critical dataset |
| Exact grain? | Event ID + business entity + revision + snapshot/window |
| Which source evidence is authoritative? | Source/reference snapshot, cutoff, finality |
| Consequence of a false block? | Lost revenue, missing records, SLA breach, manual recovery |
| Consequence of failing to block? | False acceptance, downstream bad data, audit cost |
| Who has approval authority? | Rule owner, data steward, business owner, platform/SRE |
| What happens to `UNKNOWN`/`INVALID`? | Route to review/quarantine/hold per mode, never assume `PASS` |
| When to roll back? | Error budget/SLO/bad blocks/latency/source lag thresholds |
| How to compare the same population? | Parallel compute over immutable inputs, pinned versions |
| How to prove which version was applied? | Rule ID/version, config signature, deployment ID, audit log |

### 1.2. The Six DATA_QUALITY Dimensions and Rule Rollout

| Dimension | Risk of Enabling a Rule Too Early | Required Evidence |
|---|---|---|
| **Completeness** | Hard blocks cause valid orders to go missing in serving tables | Key coverage, count by source/cohort, held/blocked count |
| **Validity** | Parser/scale/format does not yet handle all sources | Lexical & schema reason, invalid-rate |
| **Accuracy** | False positives or missed real business violations | Adjudicated sample, reference correctness |
| **Consistency** | New rule conflicts with another segment's policy | Cohort/tenant policy, version comparison |
| **Uniqueness** | Replays get double-tagged, double-counted, or double-blocked | Event/revision identity, idempotent sink |
| **Timeliness** | Pending references are treated as `FAIL` | Event/ingest/source-finalized time, watermark |

Improving the accuracy of one rule does **not** justify losing completeness or breaking timeliness for the overall data product. Rollout is an **optimization across quality dimensions in context**, not just increasing `% PASS`.

## 2. Evaluation Is Not Blocking: Dual-Path Architecture

### 2.1. Rule Engine and Action Router Are Separate Responsibilities

A testable system must **separate two responsibilities**:

1. **Evaluator:** takes immutable input along with policy/reference snapshots and returns candidate status, evidence, and rule version. It does **not** decide publish/block and does **not** mutate the source.
2. **Action router:** uses the legacy gate, signed/versioned rollout state, canary assignment, and consumer criticality to decide the path of a record.

Changing a feature flag in the action router alone **must not** change evaluator semantics; if the rule version changes, tests must be re-run and data compared again.

### 2.2. Deployment Diagram

~~~mermaid
flowchart TD
  A["Immutable source event + revision"] --> B["Baseline legacy evaluation"]
  A --> C["New candidate rule evaluator"]
  R["Finalized reference + approved waiver catalog"] --> C
  C --> D["Candidate status + evidence ledger"]
  B --> E["Action router"]
  D --> E
  F["Versioned rollout config SHADOW / CANARY / ENFORCE"] --> E
  E -->|Baseline approved| G["Publish current data product"]
  E -->|Legacy fail| H["Block by existing controls"]
  E -->|New rule active + confirmed violation| I["Block new rule"]
  E -->|Active but cannot evaluate safely| J["Hold for review"]
  D --> K["Shadow dashboards, risk review and audit"]
  G --> L["Source/output reconciliation + SLO"]
  H --> L
  I --> L
  J --> L
~~~

Every branch must carry an **idempotency key and audit record**—never use a single generic `blocked=true` field without knowing which rule triggered the decision.

### 2.3. Concepts That Must Not Be Conflated

| Concept | Does It Affect the Record? | How to Use It |
|---|---|---|
| `candidate_status=VIOLATION` | **No**; only an evaluator conclusion | Record finding, investigate, and measure |
| `would_block_if_full=true` | **No**; predicts what would happen | Quantify counterfactual impact |
| `legacy_ok=false` | **Yes**, from existing rule | Unchanged baseline block |
| `mode=SHADOW` | Adds no block/hold from new rule | Safely collect evidence |
| `mode=CANARY` | Yes, only for eligible subset | Bounded trial with guardrails |
| `mode=ENFORCE` | Yes, for approved population | Requires kill switch and audit |
| `EXEMPT_APPROVED` | Not blocked by new rule **if waiver is valid** | Does not erase source errors |
| `UNKNOWN_NOT_FINAL` | Treated as neither `PASS` nor `VIOLATION` | `Review`/`HOLD` within active scope |
| `INVALID_*` | Input evaluation error, not a threshold `FAIL` | Route per policy; preserve raw evidence |

**SHADOW must be genuinely non-blocking for the new rule**, including records with `UNKNOWN`/`INVALID`. If the shadow writer shares a queue with the critical source reader and stalls ingestion due to diagnostic sink connectivity failures, the architecture has accidentally turned an observation rule into an operational gate. Diagnostic queues must be isolated, circuit-broken, and bounded.

## 3. Four Rule Lifecycle States

### 3.1. OFF — Before Evaluation

- The rule has a draft contract, test vectors, owner, scope, and reference sources.
- No production candidate computation, no routing.
- Historical backfills run in an offline environment if evidence and reproducibility exist.
- Legacy policy remains active; do not turn off old gates just because a new rule is being designed.

### 3.2. SHADOW — Evaluate Without Changing the Path

- Run the new rule **in parallel**, without writing to legacy blocking decisions.
- Persist `candidate_status`/evidence/decision-to-be for forensics; do not modify published rows.
- Count `PASS`/`VIOLATION`/`EXEMPT`/`UNKNOWN`/`INVALID` over the exact same population.
- Must verify source coverage, input count, evaluation success/latency, and reference finality.
- Use independent human adjudication to estimate **false positives**—do not treat every candidate `VIOLATION` as truly invalid.
- Reconcile counterfactual impact on record counts/amounts, segments, and tenant/source.
- If shadow computation fails, never emit "0 violations"; report `EVALUATOR_ERROR` and a coverage gap.

### 3.3. CANARY — Bounded Impact with Brakes

- Enable the new blocking router **only on the authorized canary subset**.
- Assignment is based on stable entity ID + secret salt + policy version—**never** use a bucket self-reported by the source.
- Do not assign canary cohorts per retry/physical delivery; the same business identity must keep the same exposure.
- Choose a small meaningful fraction, **track actual exposure and comparable cases**, rather than only the theoretical bucket fraction.
- Maintain a control group, compare treatment/control over the same baseline/risk window, and enforce a canary stop rule.
- `UNKNOWN`/`INVALID` conditions within active blocking scope must have an approved `HOLD`/`REVIEW` path; never publish under a `PASS` assumption.
- Maintain a kill switch and a workflow with approvals to recover blocked/held data.

### 3.4. ENFORCE — Only After Evidence-Backed Approval

- Policy and reference versions are signed/frozen per release.
- Enable blocking with a clearly defined scope of dataset, tenant, cohort, window, and business status.
- Monitor blocker rates, false-positive adjudications, ingestion lag, downstream freshness, and backlog/cost.
- Keep read-only shadow signals to compare drift and detect rule degradation.
- Do not turn off observation when starting to block; switching from "would block" to "actually blocked" changes impact, not quality conditions.
- Maintain rollback, circuit breakers, and post-deploy audits.

### 3.5. No Single "Enforce" Button Is Safe for Every Dataset

For critical financial data, **dual approval, a human-review gate, and a rollback quota** may be needed. Non-critical dimensions may apply a different policy. Yet the same principle holds: decisions are **grounded in evidence, never in an extrapolated sample threshold**.

## 4. Contract of the Illustrative Rule

### 4.1. Discount Percentage Rule

The new rule `DQ_DISCOUNT_CAP_V1` checks `discount_pct` of an order event by tier:

| Tier | Cap (%, inclusive) | When Exceeded |
|---|---:|---|
| STANDARD | **20.00** | Candidate `VIOLATION` |
| VIP | **50.00** | Candidate `VIOLATION` |
| PARTNER | **40.00** | Candidate `VIOLATION` |

Preconditions:
- Reference/config snapshot is **FINAL**.
- The raw value is valid ASCII decimal per contract, **0 ≤ discount_pct ≤ 100**, and can be converted to scale 2 without precision loss.
- The tier exists in the approved catalog.
- If `waiver_id` is present, the waiver must match **exact event ID + rule version + validity interval + `APPROVED` status**. Do not allow the input producer to self-declare an exemption.
- If all preconditions are met and the waiver is verified → `EXEMPT_APPROVED`, counted separately rather than folded into `PASS` by default.
- If all preconditions are met without a waiver → `PASS` when `≤ cap`; `VIOLATION` when `> cap`.

This is a **simulated** rule, not an actual discount cap used in an organization. Tier limits, reason precedence, waiver handling, and gates must all be approved by the business owner before enforcement.

### 4.2. Grain and Source of Truth

- **48 unique logical event IDs** `E001–E048`; each row is one source event/revision in the fixture, with no physical retries.
- **B01/B02** are two `SHADOW` batches; **B03** is `CANARY`; **B04** is `ENFORCE`, 12 events per batch. The later modes are **counterfactual rehearsal tracks** to test the router, **not** actual promotion recommendations.
- Three tiers (`STANDARD`/`VIP`/`PARTNER`), 16 events per tier across the full dataset.
- Illustrative UTC time zone, event dates `2026-12-01..04`; reference/waiver evaluated as-of date.
- `legacy_ok` is the **independently computed** result of the existing gate; `false` means blocked by legacy regardless of the new rule. Two rows fail legacy.
- `bucket` is a **simulated stable exposure assignment issued by the rollout coordinator**, `0..9`; in production, event sources cannot choose their own bucket. `0` or `1` is the canary cohort; other buckets are still shadow-evaluated but not blocked by the new rule during `CANARY`.
- `discount_text` must not be auto-trimmed or cast through `double` before parsing; strings `oops`, `-1.00`, and `30.001` intentionally illustrate distinct `INVALID` states.
- Waivers `APP-001..APP-005` are governance-approved for exact event IDs/periods. There is no assumption that every code starting with `"APP-"` is approved.

### 4.3. Candidate Evaluation Precedence (Mode-Independent)

1. Reference not `FINAL` → `UNKNOWN_NOT_FINAL`.
2. Lexically invalid decimal → `INVALID_DECIMAL`.
3. Fractional digits beyond scale 2 that cannot be reduced without changing value → `INVALID_SCALE`.
4. Outside range `0..100` → `INVALID_RANGE`.
5. Tier missing from catalog → `UNKNOWN_TIER`.
6. `waiver_id` present but fails scope/approval/as-of verification → `INVALID_WAIVER`.
7. Valid waiver → `EXEMPT_APPROVED`.
8. Value `> cap` for tier → `VIOLATION`.
9. Otherwise → `PASS`.

One record may carry multiple issues; primary `candidate_status` follows the **defined precedence**, while the evidence ledger can capture additional details. Never grant a valid waiver after detecting malformed discount input.

### 4.4. Applied Action Precedence (Mode-Dependent)

1. If `legacy_ok=false` → **BLOCK_LEGACY**; candidate finding is still preserved for investigation.
2. `SHADOW` → **PUBLISH_BASELINE** for every legacy-OK record; the new rule does **not** block or hold.
3. `CANARY` with `bucket >= 2` → **PUBLISH_BASELINE**; `would-block` may be logged for counterfactual analysis.
4. `CANARY` in `bucket 0/1` or `ENFORCE`:
   - Candidate `VIOLATION` → **BLOCK_NEW_RULE**.
   - Candidate `UNKNOWN`/`INVALID` → **HOLD_NEW_RULE_REVIEW** per the illustrative safety policy.
   - Candidate `PASS`/`EXEMPT_APPROVED` → **PUBLISH_BASELINE**.

**Do not equate `PUBLISH_BASELINE` with "data passes all rules."** In `SHADOW` or outside canary, records with a `VIOLATION` finding still follow the baseline; that is intentional behavior to measure impact before enforcement, and evidence must never be dropped.

## 5. Mandatory Conditions Before Considering Promotion

### 5.1. Illustrative Promotion Gates — Not Implicit Defaults for Real Systems

A set of criteria to discuss with owners:

| Gate | Illustrative Target | Evidence |
|---|---|---|
| Input coverage | 100% expected IDs/partitions accounted for | Manifest, source offsets, reconcile |
| Evaluator coverage | ≥ 99.5% eligible candidates evaluated | Comparable vs expected; reasons for unassessed |
| Reference finality | 100% reference windows within cutoff | Snapshot/manifest/watermark |
| False-positive risk | 0 confirmed false blocks on financial CDE in review set, or approved threshold | Blind adjudication against independent truth |
| Violation rate | Per business baseline/tier; e.g., ≤ 1% before auto-block | Source/tier/time breakouts |
| Latency overhead | Within approved p95/p99 SLO | A/B and load test |
| Backlog/recovery | No unbounded queue, predictable replay | Soak/chaos tests |
| Canary rollout exposure | Actual vs targeted fractions verified | Stable assignment and stratified counts |
| Error ledger & privacy | 100% essential evidence audit, redacted samples | Retention/RBAC/transaction checks |
| Rollback readiness | Reversible config, tested replay/hold release | Drill signed-off by on-call |
| Ownership | Steward, business owner, SRE approved | Change record + reviewer identities |

These threshold numbers exist **only to illustrate decision-making**. For the 48 fixtures below, the `VIOLATION` rate on comparable records is far too high to **consider promotion conditions met**. The `CANARY`/`ENFORCE` modes of `B03`/`B04` are **rehearsals to test behavior**, not a valid approval history.

### 5.2. False Positives Must Be Independently Verified

- `candidate VIOLATION` ≠ *false positive*.
- `legacy passes but new rule fails` ≠ *false positive*: the legacy rule may lack coverage.
- Only when an **independent business authority/reference** confirms a record is actually valid while the rule wants to block it does it count as a confirmed false positive.
- Review samples must cover tiers/tenants/batches with stratification so rare cohorts are not overlooked; high-risk errors should be reviewed in full.
- Confidence interval estimates for false-positive rate must state selection bias; do not treat 0 errors in 5 samples as proof that risk = 0.
- When the reference is not `FINAL`, mark `UNKNOWN`/`UNASSESSABLE` rather than forcing it into false positive or true positive.

### 5.3. Shadow Window Must Be Representative

Never promote a mode just because "it ran two hours with no errors":
- Span weekday/weekend, batch close, backfill, and period-end if business logic depends on them.
- Track distribution drift, source deployments, and source schema changes.
- Record review coverage per tier, source, amount band, business status, tenant, and region.
- Sample candidate `PASS` records as well to check **false negatives**, not only candidate failures.
- Count the input population even when the evaluator times out.
- Run load tests with 0%, 1%, and 100% candidate violations, reference outages, and error ledger writer failures.

## 6. Practice Dataset: 48 Events and 4 Batch Modes

### 6.1. Field Definitions

| Field | Definition |
|---|---|
| `event_id` | Synthetic logical source identity, unique `E001–E048` |
| `batch_id` | `B01`/`B02`/`B03`/`B04`, 12 events per batch |
| `event_date` | UTC synthetic business date, `2026-12-01..04` |
| `rollout_mode` | Shadow/canary/enforce **trusted config** |
| `tier` | `STANDARD`/`VIP`/`PARTNER` |
| `discount_text` | Raw decimal string, includes invalid cases |
| `reference_state` | `FINAL`/`PENDING` |
| `waiver_id` | `APP-*` if present; must validate against catalog |
| `bucket` | Coordinator-issued `0..9`, bucket `0`/`1` is canary |
| `legacy_ok` | Current gate outcome; `false` still blocks in `SHADOW` |

### 6.2. Complete Source Table and Golden Dispositions

**T/F** in `legacy_ok` corresponds to `true`/`false`. Candidate status is computed by the new evaluator **independently of mode**, while actual action is decided by the router. All data is purely synthetic.

| ID | Batch | Tier | Discount raw | Ref | Waiver | Bucket | Legacy OK | Candidate status | Actual action |
|---|---|---|---|---|---|---:|---|---|---|
| E001 | B01 | STANDARD | `10.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E002 | B01 | STANDARD | `25.00` | FINAL | — | 1 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E003 | B01 | STANDARD | `20.00` | FINAL | — | 7 | T | `PASS` | `PUBLISH_BASELINE` |
| E004 | B01 | STANDARD | `21.00` | FINAL | — | 6 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E005 | B01 | VIP | `49.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E006 | B01 | VIP | `60.00` | FINAL | — | 1 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E007 | B01 | VIP | `55.00` | FINAL | APP-001 | 4 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E008 | B01 | VIP | `45.00` | PENDING | — | 7 | T | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| E009 | B01 | PARTNER | `39.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E010 | B01 | PARTNER | `45.00` | FINAL | — | 1 | F | `VIOLATION` | `BLOCK_LEGACY` |
| E011 | B01 | PARTNER | `oops` | FINAL | — | 8 | T | `INVALID_DECIMAL` | `PUBLISH_BASELINE` |
| E012 | B01 | PARTNER | `41.00` | FINAL | — | 9 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E013 | B02 | STANDARD | `5.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E014 | B02 | STANDARD | `22.00` | FINAL | — | 1 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E015 | B02 | STANDARD | `20.00` | FINAL | — | 2 | T | `PASS` | `PUBLISH_BASELINE` |
| E016 | B02 | STANDARD | `25.00` | PENDING | — | 3 | T | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| E017 | B02 | VIP | `51.00` | FINAL | — | 0 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E018 | B02 | VIP | `50.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E019 | B02 | VIP | `70.00` | FINAL | APP-002 | 5 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E020 | B02 | VIP | `30.00` | FINAL | — | 6 | T | `PASS` | `PUBLISH_BASELINE` |
| E021 | B02 | PARTNER | `41.00` | FINAL | — | 0 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E022 | B02 | PARTNER | `39.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E023 | B02 | PARTNER | `-1.00` | FINAL | — | 8 | T | `INVALID_RANGE` | `PUBLISH_BASELINE` |
| E024 | B02 | PARTNER | `45.00` | FINAL | — | 9 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E025 | B03 | STANDARD | `21.00` | FINAL | — | 0 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E026 | B03 | STANDARD | `10.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E027 | B03 | STANDARD | `20.00` | FINAL | — | 2 | T | `PASS` | `PUBLISH_BASELINE` |
| E028 | B03 | STANDARD | `21.00` | FINAL | — | 3 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E029 | B03 | VIP | `55.00` | FINAL | — | 0 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E030 | B03 | VIP | `49.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E031 | B03 | VIP | `60.00` | FINAL | — | 2 | T | `VIOLATION` | `PUBLISH_BASELINE` |
| E032 | B03 | VIP | `30.001` | FINAL | — | 3 | T | `INVALID_SCALE` | `PUBLISH_BASELINE` |
| E033 | B03 | PARTNER | `42.00` | FINAL | — | 0 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E034 | B03 | PARTNER | `40.00` | FINAL | — | 1 | T | `PASS` | `PUBLISH_BASELINE` |
| E035 | B03 | PARTNER | `60.00` | FINAL | APP-003 | 2 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E036 | B03 | PARTNER | `44.00` | PENDING | — | 3 | T | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| E037 | B04 | STANDARD | `18.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E038 | B04 | STANDARD | `26.00` | FINAL | — | 1 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E039 | B04 | STANDARD | `20.00` | FINAL | — | 2 | T | `PASS` | `PUBLISH_BASELINE` |
| E040 | B04 | STANDARD | `23.00` | FINAL | — | 3 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E041 | B04 | VIP | `48.00` | FINAL | — | 0 | T | `PASS` | `PUBLISH_BASELINE` |
| E042 | B04 | VIP | `53.00` | FINAL | — | 1 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E043 | B04 | VIP | `60.00` | FINAL | APP-004 | 2 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E044 | B04 | VIP | `60.00` | PENDING | — | 3 | T | `UNKNOWN_NOT_FINAL` | `HOLD_NEW_RULE_REVIEW` |
| E045 | B04 | PARTNER | `39.00` | FINAL | — | 0 | F | `PASS` | `BLOCK_LEGACY` |
| E046 | B04 | PARTNER | `50.00` | FINAL | — | 1 | T | `VIOLATION` | `BLOCK_NEW_RULE` |
| E047 | B04 | PARTNER | `60.00` | FINAL | APP-005 | 2 | T | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| E048 | B04 | PARTNER | `42.00` | FINAL | — | 3 | T | `VIOLATION` | `BLOCK_NEW_RULE` |

### 6.3. Summary of Expected Counts

| Batch | Mode | Input | PASS | VIOLATION | EXEMPT | UNKNOWN | INVALID | Publish baseline | Block legacy | Block new | Hold new |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B01 | SHADOW | 12 | 4 | 5 | 1 | 1 | 1 | 11 | 1 | 0 | 0 |
| B02 | SHADOW | 12 | 5 | 4 | 1 | 1 | 1 | 12 | 0 | 0 | 0 |
| B03 | CANARY | 12 | 4 | 5 | 1 | 1 | 1 | 9 | 0 | 3 | 0 |
| B04 | ENFORCE | 12 | 4 | 5 | 2 | 1 | 0 | 5 | 1 | 5 | 1 |
| **Total** | | **48** | **17** | **19** | **5** | **4** | **3** | **37** | **2** | **8** | **1** |

**Population conservation:** `48 = 37 published + 2 blocked by legacy + 8 blocked by new rule + 1 held by new rule`. Do not interpret `published=37` as "37 PASS": several candidate `VIOLATION` records are **intentionally** published during `SHADOW`/outside `CANARY`.

### 6.4. Ratios and Counterfactual Impact

Across all 48 events:
- Candidate comparable: **17 PASS + 19 VIOLATION = 36**, comparable coverage **36/48 = 75%**.
- Violation among comparable: **19/36 ≈ 52.78%**; this is the finding rate, **not** the false-positive rate.
- **5 `EXEMPT_APPROVED`**, **4 `UNKNOWN_NOT_FINAL`**, and **3 `INVALID_*`** must be reported separately.
- Legacy blocked **2** events: `E010` (also `VIOLATION`) and `E045` (candidate `PASS`).
- **18** additional events would be blocked by the new rule under full enforcement across the entire baseline-eligible population (19 violations minus `E010`, which is already blocked by legacy).
- Actual outcomes of the simulated modes: **8** new blocks; **10** candidate violations still published via baseline (8 in `SHADOW` and 2 outside `CANARY` exposure).
- In `B03`, exposure `bucket < 2` covers **6/12 = 50%** of events, even though two out of ten buckets correspond to 20% of the **hash space**; the fixture deliberately concentrates buckets `0..3`. **Actual observed exposure must be measured—never claim traffic = 20% simply because `mod 10 < 2`**.
- `B04` has **5 blocked by new rule, 1 HOLD, 1 blocked by legacy, 5 published** out of 12.

These high rates are included **to test the router and demonstrate rollout stop conditions**, not to suggest this policy is ready for promotion.

## 7. PostgreSQL: Preparing Data Tables and Approvals

### 7.1. PostgreSQL 14+, Single Session

The SQL examples in sections 7–12 run on `TEMP` tables with no production impact. Create them in order; if re-running, start a new session or clean up `TEMP` objects from the prior run. Never execute these commands against live order tables.

### 7.2. Creating the Fixture

~~~sql
CREATE TEMP TABLE dq_rollout_events (
    event_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    event_date DATE NOT NULL,
    rollout_mode TEXT NOT NULL
        CHECK (rollout_mode IN ('SHADOW','CANARY','ENFORCE')),
    tier TEXT NOT NULL,
    discount_text TEXT,
    reference_state TEXT NOT NULL,
    waiver_id TEXT,
    bucket SMALLINT NOT NULL CHECK (bucket BETWEEN 0 AND 9),
    legacy_ok BOOLEAN NOT NULL
);

INSERT INTO dq_rollout_events (
    event_id,batch_id,event_date,rollout_mode,
    tier,discount_text,reference_state,waiver_id,
    bucket,legacy_ok
) VALUES
    ('E001', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '10.00', 'FINAL', NULL, 0, TRUE),
    ('E002', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '25.00', 'FINAL', NULL, 1, TRUE),
    ('E003', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '20.00', 'FINAL', NULL, 7, TRUE),
    ('E004', 'B01', DATE '2026-12-01', 'SHADOW', 'STANDARD', '21.00', 'FINAL', NULL, 6, TRUE),
    ('E005', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '49.00', 'FINAL', NULL, 0, TRUE),
    ('E006', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '60.00', 'FINAL', NULL, 1, TRUE),
    ('E007', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '55.00', 'FINAL', 'APP-001', 4, TRUE),
    ('E008', 'B01', DATE '2026-12-01', 'SHADOW', 'VIP', '45.00', 'PENDING', NULL, 7, TRUE),
    ('E009', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', '39.00', 'FINAL', NULL, 0, TRUE),
    ('E010', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', '45.00', 'FINAL', NULL, 1, FALSE),
    ('E011', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', 'oops', 'FINAL', NULL, 8, TRUE),
    ('E012', 'B01', DATE '2026-12-01', 'SHADOW', 'PARTNER', '41.00', 'FINAL', NULL, 9, TRUE),
    ('E013', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '5.00', 'FINAL', NULL, 0, TRUE),
    ('E014', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '22.00', 'FINAL', NULL, 1, TRUE),
    ('E015', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '20.00', 'FINAL', NULL, 2, TRUE),
    ('E016', 'B02', DATE '2026-12-02', 'SHADOW', 'STANDARD', '25.00', 'PENDING', NULL, 3, TRUE),
    ('E017', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '51.00', 'FINAL', NULL, 0, TRUE),
    ('E018', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '50.00', 'FINAL', NULL, 1, TRUE),
    ('E019', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '70.00', 'FINAL', 'APP-002', 5, TRUE),
    ('E020', 'B02', DATE '2026-12-02', 'SHADOW', 'VIP', '30.00', 'FINAL', NULL, 6, TRUE),
    ('E021', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '41.00', 'FINAL', NULL, 0, TRUE),
    ('E022', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '39.00', 'FINAL', NULL, 1, TRUE),
    ('E023', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '-1.00', 'FINAL', NULL, 8, TRUE),
    ('E024', 'B02', DATE '2026-12-02', 'SHADOW', 'PARTNER', '45.00', 'FINAL', NULL, 9, TRUE),
    ('E025', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '21.00', 'FINAL', NULL, 0, TRUE),
    ('E026', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '10.00', 'FINAL', NULL, 1, TRUE),
    ('E027', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '20.00', 'FINAL', NULL, 2, TRUE),
    ('E028', 'B03', DATE '2026-12-03', 'CANARY', 'STANDARD', '21.00', 'FINAL', NULL, 3, TRUE),
    ('E029', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '55.00', 'FINAL', NULL, 0, TRUE),
    ('E030', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '49.00', 'FINAL', NULL, 1, TRUE),
    ('E031', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '60.00', 'FINAL', NULL, 2, TRUE),
    ('E032', 'B03', DATE '2026-12-03', 'CANARY', 'VIP', '30.001', 'FINAL', NULL, 3, TRUE),
    ('E033', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '42.00', 'FINAL', NULL, 0, TRUE),
    ('E034', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '40.00', 'FINAL', NULL, 1, TRUE),
    ('E035', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '60.00', 'FINAL', 'APP-003', 2, TRUE),
    ('E036', 'B03', DATE '2026-12-03', 'CANARY', 'PARTNER', '44.00', 'PENDING', NULL, 3, TRUE),
    ('E037', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '18.00', 'FINAL', NULL, 0, TRUE),
    ('E038', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '26.00', 'FINAL', NULL, 1, TRUE),
    ('E039', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '20.00', 'FINAL', NULL, 2, TRUE),
    ('E040', 'B04', DATE '2026-12-04', 'ENFORCE', 'STANDARD', '23.00', 'FINAL', NULL, 3, TRUE),
    ('E041', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '48.00', 'FINAL', NULL, 0, TRUE),
    ('E042', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '53.00', 'FINAL', NULL, 1, TRUE),
    ('E043', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '60.00', 'FINAL', 'APP-004', 2, TRUE),
    ('E044', 'B04', DATE '2026-12-04', 'ENFORCE', 'VIP', '60.00', 'PENDING', NULL, 3, TRUE),
    ('E045', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '39.00', 'FINAL', NULL, 0, FALSE),
    ('E046', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '50.00', 'FINAL', NULL, 1, TRUE),
    ('E047', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '60.00', 'FINAL', 'APP-005', 2, TRUE),
    ('E048', 'B04', DATE '2026-12-04', 'ENFORCE', 'PARTNER', '42.00', 'FINAL', NULL, 3, TRUE);
~~~

In a real environment, `rollout_mode`/`bucket` are produced by a **trusted rollout service** based on stable business entity identity and signed config, never supplied by the event producer. These fields are stored in the fixture solely to verify the algorithm.

### 7.3. Threshold Catalog

~~~sql
CREATE TEMP TABLE dq_rollout_limits (
    tier TEXT PRIMARY KEY,
    cap_pct NUMERIC(5,2) NOT NULL
       CHECK (cap_pct>=0 AND cap_pct<=100),
    policy_version TEXT NOT NULL
);
INSERT INTO dq_rollout_limits(tier,cap_pct,policy_version)
VALUES
    ('STANDARD',20.00,'DQ_DISCOUNT_CAP_V1'),
    ('VIP',50.00,'DQ_DISCOUNT_CAP_V1'),
    ('PARTNER',40.00,'DQ_DISCOUNT_CAP_V1');
~~~

Use `NUMERIC` and do not coerce `discount_text` into `NUMERIC(5,2)` **before** scale validation: PostgreSQL can round inputs like `30.001` to `30.00` during fixed-scale casting and mask invalid input.

### 7.4. Scope- and Time-Bounded Waiver Catalog

~~~sql
CREATE TEMP TABLE dq_approved_waivers (
    waiver_id TEXT PRIMARY KEY,
    event_id TEXT UNIQUE NOT NULL,
    rule_version TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('APPROVED','REVOKED')),
    valid_from DATE NOT NULL,
    valid_to DATE NOT NULL,
    CHECK (valid_to>valid_from)
);

INSERT INTO dq_approved_waivers(
    waiver_id,event_id,rule_version,approved_by,
    state,valid_from,valid_to
) VALUES
    ('APP-001','E007','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-002','E019','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-003','E035','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-004','E043','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01'),
    ('APP-005','E047','DQ_DISCOUNT_CAP_V1','data-steward','APPROVED','2026-11-01','2027-01-01');
~~~

A `waiver_id` in the input **does not grant an exemption by itself** unless an approval record exists matching the exact scope, actor, version, and validity period. Production systems must also verify signing authority, revocation timestamps, tenant/consumer scope, and audit historical versions.

## 8. PostgreSQL: Evaluator Only Computes Findings, Never Blocks

### 8.1. Parse Raw Text and Look Up Source of Truth

~~~sql
CREATE TEMP VIEW dq_rollout_parsed AS
SELECT
    e.event_id,e.batch_id,e.event_date,
    e.rollout_mode,e.tier,e.discount_text,
    e.reference_state,e.waiver_id,e.bucket,e.legacy_ok,
    l.cap_pct,l.policy_version,
    w.waiver_id AS verified_waiver_id,
    (
       e.discount_text IS NOT NULL
       AND char_length(e.discount_text)<=48
       AND e.discount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS lexical_valid,
    CASE
       WHEN e.discount_text IS NOT NULL
        AND char_length(e.discount_text)<=48
        AND e.discount_text ~
          '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
       THEN e.discount_text::NUMERIC
       ELSE NULL::NUMERIC
    END AS discount_numeric
FROM dq_rollout_events AS e
LEFT JOIN dq_rollout_limits AS l
  ON l.tier=e.tier
 AND l.policy_version='DQ_DISCOUNT_CAP_V1'
LEFT JOIN dq_approved_waivers AS w
  ON w.waiver_id=e.waiver_id
 AND w.event_id=e.event_id
 AND w.rule_version='DQ_DISCOUNT_CAP_V1'
 AND w.state='APPROVED'
 AND w.approved_by<>''
 AND w.valid_from<=e.event_date
 AND e.event_date<w.valid_to;
~~~

In `SHADOW`, the evaluator records findings/evidence but **performs no `UPDATE`, `DELETE`, or blocking command**. At real scale, input bytes, JSON nesting, SQL memory/spill, and writer queues must be bounded. `NUMERIC(5,2)` is unsuitable for detecting `30.001` discount inputs if the value is rounded during a pre-validation cast.

### 8.2. Mode-Independent Candidate Classification

~~~sql
CREATE TEMP VIEW dq_rollout_evaluation AS
SELECT
    p.*,
    'DQ_DISCOUNT_CAP_V1'::TEXT AS evaluated_rule_version,
    CASE
      WHEN p.reference_state<>'FINAL'
        THEN 'UNKNOWN_NOT_FINAL'
      WHEN p.discount_text IS NULL
        THEN 'MISSING_DISCOUNT'
      WHEN NOT COALESCE(p.lexical_valid,FALSE)
        THEN 'INVALID_DECIMAL'
      WHEN p.discount_numeric<>
           TRUNC(p.discount_numeric,2)
        THEN 'INVALID_SCALE'
      WHEN p.discount_numeric<0
        OR p.discount_numeric>100
        THEN 'INVALID_RANGE'
      WHEN p.cap_pct IS NULL
        THEN 'UNKNOWN_TIER'
      WHEN p.waiver_id IS NOT NULL
        AND p.verified_waiver_id IS NULL
        THEN 'INVALID_WAIVER'
      WHEN p.verified_waiver_id IS NOT NULL
        THEN 'EXEMPT_APPROVED'
      WHEN p.discount_numeric>p.cap_pct
        THEN 'VIOLATION'
      ELSE 'PASS'
    END AS candidate_status
FROM dq_rollout_parsed AS p;
~~~

`MISSING_DISCOUNT` is an additional disposition for `NULL` input (not occurring in the 48-row fixture). It is not a business `VIOLATION` evaluated against the cap. If a field is genuinely optional, a separate applicability rule with an owner and version is required.

### 8.3. Why a Filtered Query Cannot Replace Evaluation

~~~sql
-- Do not use as a complete DQ measurement:
SELECT *
FROM dq_rollout_parsed
WHERE discount_numeric>cap_pct;
~~~

This filter drops invalid inputs, `PENDING` references, waivers, and `PASS` records—causing **the denominator to disappear**. It also ignores mode, blocking authority, the legacy gate, and source finality. A proper evaluator must assign **every logical input key exactly one disposition**, and states lacking sufficient evidence must remain in the ledger.

### 8.4. Expected Counts by Reason

~~~sql
SELECT candidate_status,COUNT(*) AS n
FROM dq_rollout_evaluation
GROUP BY candidate_status
ORDER BY candidate_status;
~~~

| Status | N |
|---|---:|
| PASS | 17 |
| VIOLATION | 19 |
| EXEMPT_APPROVED | 5 |
| UNKNOWN_NOT_FINAL | 4 |
| INVALID_DECIMAL | 1 |
| INVALID_RANGE | 1 |
| INVALID_SCALE | 1 |
| **Total** | **48** |

Specifically: `E011` input `oops` → `INVALID_DECIMAL`; `E023` `-1.00` → `INVALID_RANGE`; `E032` `30.001` → `INVALID_SCALE`. These errors require quality evidence and must **neither inflate the `VIOLATION` numerator** nor be treated as `PASS`.

## 9. PostgreSQL: Action Router, Shadow, and Legacy Gate

### 9.1. A Dedicated View for Applied Actions

~~~sql
CREATE TEMP VIEW dq_rollout_actions AS
SELECT
    e.*,
    (e.candidate_status='VIOLATION')
        AS would_block_if_full,
    (
      e.candidate_status='VIOLATION'
      AND e.legacy_ok
    ) AS incremental_block_if_full,
    (
      e.rollout_mode='CANARY'
      AND e.bucket<2
    ) AS canary_exposed,
    CASE
      WHEN NOT e.legacy_ok
        THEN 'BLOCK_LEGACY'
      WHEN e.rollout_mode='SHADOW'
        THEN 'PUBLISH_BASELINE'
      WHEN e.rollout_mode='CANARY'
       AND e.bucket>=2
        THEN 'PUBLISH_BASELINE'
      WHEN e.candidate_status='VIOLATION'
        THEN 'BLOCK_NEW_RULE'
      WHEN e.candidate_status NOT IN (
          'PASS','EXEMPT_APPROVED'
        )
        THEN 'HOLD_NEW_RULE_REVIEW'
      ELSE 'PUBLISH_BASELINE'
    END AS applied_action
FROM dq_rollout_evaluation AS e;
~~~

`would_block_if_full` is a **pure forecast** (counterfactual), not an actual command. `incremental_block_if_full` excludes events already blocked by legacy. Only `applied_action` is the routing decision; in the fixture it remains a view output rather than pushing to a production sink.

### 9.2. Total Router Impact

~~~sql
SELECT applied_action,COUNT(*) AS n
FROM dq_rollout_actions
GROUP BY applied_action
ORDER BY applied_action;
~~~

| Action | N | Meaning |
|---|---:|---|
| PUBLISH_BASELINE | **37** | May still include candidate `VIOLATION` in `SHADOW`/control |
| BLOCK_LEGACY | **2** | `E010` and `E045`, not caused by the new rule |
| BLOCK_NEW_RULE | **8** | 3 in `B03`, 5 in `B04` |
| HOLD_NEW_RULE_REVIEW | **1** | `E044` `PENDING` in `ENFORCE` |
| **Total** | **48** | No input lost |

If a dashboard combines legacy blocks and new blocks into "10 records blocked by the new rule," that is **misattribution**. Rolling back the new rule must never remove existing protection for `E010`/`E045`.

### 9.3. Counterfactual Differs from Actual Action

~~~sql
SELECT
    COUNT(*) FILTER (
      WHERE would_block_if_full
    ) AS candidate_violations,
    COUNT(*) FILTER (
      WHERE incremental_block_if_full
    ) AS incremental_if_full,
    COUNT(*) FILTER (
      WHERE applied_action='BLOCK_NEW_RULE'
    ) AS actually_new_blocked,
    COUNT(*) FILTER (
      WHERE candidate_status='VIOLATION'
        AND applied_action='PUBLISH_BASELINE'
    ) AS published_violations_in_control
FROM dq_rollout_actions;
~~~

Expected: `candidate_violations=19`, `incremental_if_full=18`, `actually_new_blocked=8`, `published_violations_in_control=10`. A historical record published during `SHADOW` is **not** retroactively blocked simply because the rollout mode changes later. Fixing already published data requires authorized remediation/restate.

### 9.4. Ledger Fields to Retain

Each event evaluation/action needs an idempotency key comprising at least:
- `source_event_id + logical_revision + rule_version + rollout_config_version`;
- `source_snapshot, reference_snapshot, cutoff, finalized_at`;
- `candidate_status, reason, cap, raw/source pointer, waiver approval/ref`;
- `legacy gate disposition, shadow/canary exposure, applied_action`;
- `would_block_if_full` labeled `SIMULATED`/`NOT_APPLIED`;
- `evaluated_at, worker_version, checkpoint_tx, sink_commit_state`;
- `change_request, owner, review_state, publication_ack`.

The essential ledger must remain durable even when the sampler drops diagnostic samples due to quota. Never use raw order/customer IDs, PII, or payloads as metric labels.

## 10. PostgreSQL: SLIs by Batch and Cohort

### 10.1. The Denominator Must Never Shift Silently

~~~sql
CREATE TEMP VIEW dq_rollout_batch_metrics AS
SELECT
    batch_id,rollout_mode,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='PASS'
    ) AS pass_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='VIOLATION'
    ) AS violation_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='EXEMPT_APPROVED'
    ) AS exempt_rows,
    COUNT(*) FILTER (
      WHERE candidate_status='UNKNOWN_NOT_FINAL'
    ) AS pending_rows,
    COUNT(*) FILTER (
      WHERE candidate_status LIKE 'INVALID_%'
         OR candidate_status IN (
           'UNKNOWN_TIER','MISSING_DISCOUNT'
         )
    ) AS invalid_rows,
    COUNT(*) FILTER (
      WHERE candidate_status IN ('PASS','VIOLATION')
    ) AS comparable_rows,
    COUNT(*) FILTER (
      WHERE applied_action='PUBLISH_BASELINE'
    ) AS publish_rows,
    COUNT(*) FILTER (
      WHERE applied_action='BLOCK_LEGACY'
    ) AS legacy_block_rows,
    COUNT(*) FILTER (
      WHERE applied_action='BLOCK_NEW_RULE'
    ) AS new_block_rows,
    COUNT(*) FILTER (
      WHERE applied_action='HOLD_NEW_RULE_REVIEW'
    ) AS new_hold_rows,
    COUNT(*) FILTER (
      WHERE canary_exposed
    ) AS canary_exposed_rows,
    COUNT(*) FILTER (
      WHERE incremental_block_if_full
    ) AS incremental_if_full_rows
FROM dq_rollout_actions
GROUP BY batch_id,rollout_mode;

SELECT *
FROM dq_rollout_batch_metrics
ORDER BY batch_id;
~~~

Expected per batch:
- `B01`: 12 input, pass 4, violation 5, exempt 1, pending 1, invalid 1, published 11, legacy 1, newblock 0, hold 0.
- `B02`: 12 input, pass 5, violation 4, exempt 1, pending 1, invalid 1, published 12, legacy 0, newblock 0, hold 0.
- `B03`: 12 input, pass 4, violation 5, exempt 1, pending 1, invalid 1, published 9, legacy 0, newblock 3, hold 0.
- `B04`: 12 input, pass 4, violation 5, exempt 2, pending 1, invalid 0, published 5, legacy 1, newblock 5, hold 1.

**Do not** take total published rows as the `PASS` rate; in `SHADOW`, multiple `VIOLATION` rows are published by experimental design.

### 10.2. Violation Rate over the Comparable Denominator

~~~sql
SELECT
    tier,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
      WHERE candidate_status IN ('PASS','VIOLATION')
    ) AS comparable,
    COUNT(*) FILTER (
      WHERE candidate_status='VIOLATION'
    ) AS violations,
    ROUND(
      COUNT(*) FILTER (
        WHERE candidate_status='VIOLATION'
      )::NUMERIC
      / NULLIF(
        COUNT(*) FILTER (
          WHERE candidate_status IN ('PASS','VIOLATION')
        ),0),
      4
    ) AS violation_rate
FROM dq_rollout_actions
GROUP BY tier
ORDER BY tier;
~~~

| Tier | Input | Comparable | Violations | Rate |
|---|---:|---:|---:|---:|
| STANDARD | 16 | 15 | 7 | 46.67% |
| VIP | 16 | 10 | 5 | 50.00% |
| PARTNER | 16 | 11 | 7 | 63.64% |

This is the **candidate finding rate**, not the false-positive rate. A false positive is only confirmed when an independent source/business authority concludes the data is valid while the rule wants to block it.

### 10.3. Canary Bucket 20% vs Actual Exposure 50%

~~~sql
SELECT
    batch_id,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
      WHERE canary_exposed
    ) AS exposed_rows,
    ROUND(
      COUNT(*) FILTER (
        WHERE canary_exposed
      )::NUMERIC/NULLIF(COUNT(*),0),4
    ) AS actual_exposure_rate
FROM dq_rollout_actions
WHERE rollout_mode='CANARY'
GROUP BY batch_id;
~~~

`B03` has **6 exposed / 12 input = 50%**, not 20%. Buckets `0`/`1` out of `0..9` correspond to 20% of the **hash space** under uniform assignment, yet the fixture intentionally repeats buckets `0..3` within each tier. When entity volume is small or distributions skew, the actual sample can deviate substantially. Production uses stable HMAC/entity assignment from a **trusted coordinator**, monitoring actual exposure, cohort balance, and risk impact; never accept buckets supplied by the source producer.

In `B03`, the six canary-exposed events include **3 candidate `VIOLATION`s newly blocked and 3 `PASS` published**. `E028`/`E031` are `VIOLATION`s **outside canary** and are still published with findings recorded in the ledger.

### 10.4. Operational SLIs and Missing Values

Track these metric groups:
- **Population:** expected-source counts, physical deliveries, logical IDs, unique revisions, evaluator coverage.
- **Candidate:** pass, violation, approved exemption, unknown finality, parser invalids, rule errors.
- **Counterfactual:** would-block count, incremental-to-baseline count, estimated impact by tier/tenant/source/time window.
- **Applied:** actual new blocks, legacy blocks, new holds, published unchanged, replay/backfill.
- **Risk:** independently adjudicated false positives/negatives, review backlog/age, criticality, waiver issuance/revocation.
- **Performance:** p95/p99 additional latency, queue depth/bytes, checkpoint age, rule CPU, spill bytes, source lag, alert delivery.
- **Governance:** config hash/version, owner/approver, cutoff, incident and rollback authority.

Without gross order amounts, having only discount percentages makes it **impossible to infer exact "blocked revenue"** from counts and discount percentages alone. Monetary measures at the proper grain, source snapshot, and currency are required to estimate financial impact.

## 11. PostgreSQL: Totals Testing and Invariants

### 11.1. Detailed Per-Batch Comparison — Expect 0 Differing Rows

~~~sql
WITH expected(
  batch_id,mode,inputs,pass_n,violation_n,
  exempt_n,pending_n,invalid_n,
  publish_n,legacy_n,newblock_n,hold_n
) AS (
 VALUES
  ('B01'::TEXT,'SHADOW'::TEXT,12,4,5,1,1,1,11,1,0,0),
  ('B02','SHADOW',12,5,4,1,1,1,12,0,0,0),
  ('B03','CANARY',12,4,5,1,1,1,9,0,3,0),
  ('B04','ENFORCE',12,4,5,2,1,0,5,1,5,1)
)
SELECT e.batch_id
FROM expected AS e
LEFT JOIN dq_rollout_batch_metrics AS a
  ON a.batch_id=e.batch_id
WHERE a.batch_id IS NULL
 OR a.rollout_mode IS DISTINCT FROM e.mode
 OR a.input_rows IS DISTINCT FROM e.inputs
 OR a.pass_rows IS DISTINCT FROM e.pass_n
 OR a.violation_rows IS DISTINCT FROM e.violation_n
 OR a.exempt_rows IS DISTINCT FROM e.exempt_n
 OR a.pending_rows IS DISTINCT FROM e.pending_n
 OR a.invalid_rows IS DISTINCT FROM e.invalid_n
 OR a.publish_rows IS DISTINCT FROM e.publish_n
 OR a.legacy_block_rows IS DISTINCT FROM e.legacy_n
 OR a.new_block_rows IS DISTINCT FROM e.newblock_n
 OR a.new_hold_rows IS DISTINCT FROM e.hold_n
ORDER BY e.batch_id;
~~~

Expected **0 rows**. Checking per batch catches cases where errors in one batch are masked by offsetting totals in another.

### 11.2. Verify Source Conservation and Shadow Non-Blocking

~~~sql
WITH totals AS (
 SELECT
   COUNT(*) AS input_rows,
   COUNT(DISTINCT event_id) AS distinct_ids,
   COUNT(*) FILTER (
     WHERE applied_action='PUBLISH_BASELINE'
   ) AS published,
   COUNT(*) FILTER (
     WHERE applied_action='BLOCK_LEGACY'
   ) AS legacy_block,
   COUNT(*) FILTER (
     WHERE applied_action='BLOCK_NEW_RULE'
   ) AS new_block,
   COUNT(*) FILTER (
     WHERE applied_action='HOLD_NEW_RULE_REVIEW'
   ) AS new_hold,
   COUNT(*) FILTER (
     WHERE rollout_mode='SHADOW'
       AND legacy_ok
       AND applied_action<>'PUBLISH_BASELINE'
   ) AS illicit_shadow_block
 FROM dq_rollout_actions
)
SELECT *,
  (input_rows=48
    AND distinct_ids=48
    AND published=37
    AND legacy_block=2
    AND new_block=8
    AND new_hold=1
    AND published+legacy_block+new_block+new_hold=input_rows
    AND illicit_shadow_block=0
  ) AS golden_route_pass
FROM totals;
~~~

Expected `golden_route_pass=TRUE`. Do not compare output row counts directly against input row counts when legitimate retries exist without deduplicating by logical event/revision. This fixture has 48 unique IDs and no replays.

### 11.3. Never Swap Predicted Finding for Applied Action

~~~sql
SELECT event_id,candidate_status,applied_action
FROM dq_rollout_actions
WHERE rollout_mode='SHADOW'
  AND legacy_ok
  AND applied_action<>'PUBLISH_BASELINE'
ORDER BY event_id;
~~~

Expected **0 rows**. `E010` in shadow has `legacy_ok=false` and still produces `BLOCK_LEGACY`: that is **correct**, not a false shadow block.

### 11.4. Waivers Require Scope and Approval

~~~sql
SELECT
    event_id,waiver_id,candidate_status
FROM dq_rollout_actions
WHERE waiver_id IS NOT NULL
  AND candidate_status<>'EXEMPT_APPROVED';
~~~

Expected **0 rows** in the fixture. In real data, expired waivers or waivers mismatched on event/policy/version must yield **`INVALID_WAIVER`**, never auto-`PASS`.

## 12. Evaluating Promotion Criteria and Evidence

### 12.1. Read-Only Approval Gate SQL Example

~~~sql
WITH metric AS (
 SELECT
   COUNT(*) AS total,
   COUNT(*) FILTER (
     WHERE candidate_status IN ('PASS','VIOLATION')
   ) AS comparable,
   COUNT(*) FILTER (
     WHERE candidate_status='VIOLATION'
   ) AS violations,
   COUNT(*) FILTER (
     WHERE reference_state<>'FINAL'
   ) AS not_final
 FROM dq_rollout_actions
)
SELECT
    total,comparable,violations,not_final,
    CASE
      WHEN total<>48 OR not_final>0
        THEN 'STOP_NOT_FINAL_OR_INCOMPLETE'
      WHEN comparable=0
        THEN 'STOP_NO_COMPARABLE_DATA'
      WHEN violations::NUMERIC/comparable>0.01
        THEN 'STOP_HIGH_FINDING_RATE'
      ELSE 'REQUIRES_ADJUDICATION_AND_OWNER_APPROVAL'
    END AS illustrative_promotion_decision
FROM metric;
~~~

Expected **STOP_NOT_FINAL_OR_INCOMPLETE** because 4 records are `PENDING`. Even if reference sources were `FINAL`, the current rate `19/36 ≈ 52.78%` exceeds the illustrative `1%` threshold; never interpret a `"REQUIRES_..."` SQL string as automatic approval.

### 12.2. Evidence and Attribution Sample

~~~json
{
  "event_id": "E002",
  "revision": 1,
  "rule_id": "DQ_DISCOUNT_CAP_V1",
  "rollout_config_version": "sim-rollout-v1",
  "mode": "SHADOW",
  "tier": "STANDARD",
  "source_snapshot": "synthetic-b01",
  "reference_snapshot": "synthetic-cap-policy-v1",
  "discount_text": "25.00",
  "cap_pct": "20.00",
  "candidate_status": "VIOLATION",
  "would_block_if_full": true,
  "legacy_ok": true,
  "actual_action": "PUBLISH_BASELINE",
  "new_rule_action_applied": false,
  "review_state": "NOT_ADJUDICATED"
}
~~~

Additional signed/secured source pointers, event time, reference `finalized_at`, rule hash, and policy signature can be stored. However, never export PII, customer IDs, waiver actors, or raw payloads to public dashboards.

### 12.3. UNKNOWN Is Neither a Violation Nor a PASS

`B01` `E008`, `B02` `E016`, `B03` `E036`, and `B04` `E044` are all `UNKNOWN_NOT_FINAL`:
- The first three produce **PUBLISH_BASELINE** because mode is `SHADOW` or outside `CANARY`—the new rule must not block.
- `E044` produces **HOLD_NEW_RULE_REVIEW** because mode is `ENFORCE`; reference/cutoff/restatement is needed.
- Never label records waiting on a reference source as "four invalid discounts."
- If the evaluator drops a record due to timeout/OOM, record a separate monitor error status, keep the source-input denominator, and never turn `UNKNOWN` into 0 errors.
- A backfill may only write a new assessment/revision—never overwrite the as-was-known result for an older window.

## 13. Java 17: Pure Evaluator and Independent Action Router

### 13.1. Java/SQL Parity Contract

The Java 17 class in section 13 uses the **exact 48 rows from the SQL `INSERT`** and the expected statuses/actions from Table 6.2. It uses:
- `BigDecimal` parsed from raw discount text, ASCII regex, `setScale(2, UNNECESSARY)` to avoid silently rounding invalid inputs.
- `LocalDate` and half-open waiver validity intervals.
- A versioned `tier → cap` `Map`, plus a waiver catalog with event-specific approvals.
- Two distinct functions: `evaluate(Event)` returns candidate status, `route(Event, status)` returns applied action.
- No publish/block API calls, no file or network I/O; the simulated example **creates no real side effects**.
- 48 per-event assertions, batch/cohort counters, input order-reversal comparison, negative tests, and source count checks.
- Neither a Java compiler nor STEP 6 Content QA is run during Markdown authoring; expected outputs are computed from the fixture.

### 13.2. Standalone Java 17 Code

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class ShadowRuleRolloutDemo {
    static final String RULE_VERSION =
        "DQ_DISCOUNT_CAP_V1";
    static final String CONFIG_VERSION =
        "sim-rollout-v1";

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal ONE_HUNDRED =
        new BigDecimal("100");

    static final Pattern DECIMAL = Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$");

    static final Map<String, BigDecimal> CAPS = Map.of(
        "STANDARD", new BigDecimal("20.00"),
        "VIP", new BigDecimal("50.00"),
        "PARTNER", new BigDecimal("40.00")
    );

    record Event(
        String id,
        String batch,
        String dateText,
        String mode,
        String tier,
        String discountText,
        String referenceState,
        String waiverId,
        int bucket,
        boolean legacyOk,
        String goldenStatus,
        String goldenAction
    ) {
        LocalDate eventDate() {
            return LocalDate.parse(dateText);
        }
    }

    record Waiver(
        String id,
        String eventId,
        String ruleVersion,
        String approvedBy,
        String state,
        LocalDate validFrom,
        LocalDate validTo
    ) {
        boolean applies(Event e) {
            return id.equals(e.waiverId())
                && eventId.equals(e.id())
                && ruleVersion.equals(RULE_VERSION)
                && "APPROVED".equals(state)
                && !approvedBy.isBlank()
                && !e.eventDate().isBefore(validFrom)
                && e.eventDate().isBefore(validTo);
        }
    }

    record Decision(
        String id,String candidateStatus,
        boolean wouldBlockFull,
        boolean incrementalIfFull,
        boolean canaryExposed,
        String appliedAction,
        String configVersion
    ) {}

    static void must(boolean condition,String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    static Map<String, Waiver> catalog() {
        Map<String, Waiver> result=new LinkedHashMap<>();
        String[][] approvals = {
            {"APP-001","E007"},
            {"APP-002","E019"},
            {"APP-003","E035"},
            {"APP-004","E043"},
            {"APP-005","E047"}
        };
        for (String[] approval:approvals) {
            Waiver w=new Waiver(
                approval[0],approval[1],RULE_VERSION,
                "data-steward","APPROVED",
                LocalDate.parse("2026-11-01"),
                LocalDate.parse("2027-01-01")
            );
            must(result.put(w.id(),w)==null,
                "Duplicate waiver catalog ID");
        }
        return Map.copyOf(result);
    }

    static List<Event> fixture() {
        return List.of(
            new Event("E001", "B01", "2026-12-01", "SHADOW", "STANDARD", "10.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E002", "B01", "2026-12-01", "SHADOW", "STANDARD", "25.00", "FINAL", null, 1, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E003", "B01", "2026-12-01", "SHADOW", "STANDARD", "20.00", "FINAL", null, 7, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E004", "B01", "2026-12-01", "SHADOW", "STANDARD", "21.00", "FINAL", null, 6, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E005", "B01", "2026-12-01", "SHADOW", "VIP", "49.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E006", "B01", "2026-12-01", "SHADOW", "VIP", "60.00", "FINAL", null, 1, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E007", "B01", "2026-12-01", "SHADOW", "VIP", "55.00", "FINAL", "APP-001", 4, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E008", "B01", "2026-12-01", "SHADOW", "VIP", "45.00", "PENDING", null, 7, true, "UNKNOWN_NOT_FINAL", "PUBLISH_BASELINE"),
            new Event("E009", "B01", "2026-12-01", "SHADOW", "PARTNER", "39.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E010", "B01", "2026-12-01", "SHADOW", "PARTNER", "45.00", "FINAL", null, 1, false, "VIOLATION", "BLOCK_LEGACY"),
            new Event("E011", "B01", "2026-12-01", "SHADOW", "PARTNER", "oops", "FINAL", null, 8, true, "INVALID_DECIMAL", "PUBLISH_BASELINE"),
            new Event("E012", "B01", "2026-12-01", "SHADOW", "PARTNER", "41.00", "FINAL", null, 9, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E013", "B02", "2026-12-02", "SHADOW", "STANDARD", "5.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E014", "B02", "2026-12-02", "SHADOW", "STANDARD", "22.00", "FINAL", null, 1, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E015", "B02", "2026-12-02", "SHADOW", "STANDARD", "20.00", "FINAL", null, 2, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E016", "B02", "2026-12-02", "SHADOW", "STANDARD", "25.00", "PENDING", null, 3, true, "UNKNOWN_NOT_FINAL", "PUBLISH_BASELINE"),
            new Event("E017", "B02", "2026-12-02", "SHADOW", "VIP", "51.00", "FINAL", null, 0, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E018", "B02", "2026-12-02", "SHADOW", "VIP", "50.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E019", "B02", "2026-12-02", "SHADOW", "VIP", "70.00", "FINAL", "APP-002", 5, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E020", "B02", "2026-12-02", "SHADOW", "VIP", "30.00", "FINAL", null, 6, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E021", "B02", "2026-12-02", "SHADOW", "PARTNER", "41.00", "FINAL", null, 0, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E022", "B02", "2026-12-02", "SHADOW", "PARTNER", "39.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E023", "B02", "2026-12-02", "SHADOW", "PARTNER", "-1.00", "FINAL", null, 8, true, "INVALID_RANGE", "PUBLISH_BASELINE"),
            new Event("E024", "B02", "2026-12-02", "SHADOW", "PARTNER", "45.00", "FINAL", null, 9, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E025", "B03", "2026-12-03", "CANARY", "STANDARD", "21.00", "FINAL", null, 0, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E026", "B03", "2026-12-03", "CANARY", "STANDARD", "10.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E027", "B03", "2026-12-03", "CANARY", "STANDARD", "20.00", "FINAL", null, 2, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E028", "B03", "2026-12-03", "CANARY", "STANDARD", "21.00", "FINAL", null, 3, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E029", "B03", "2026-12-03", "CANARY", "VIP", "55.00", "FINAL", null, 0, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E030", "B03", "2026-12-03", "CANARY", "VIP", "49.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E031", "B03", "2026-12-03", "CANARY", "VIP", "60.00", "FINAL", null, 2, true, "VIOLATION", "PUBLISH_BASELINE"),
            new Event("E032", "B03", "2026-12-03", "CANARY", "VIP", "30.001", "FINAL", null, 3, true, "INVALID_SCALE", "PUBLISH_BASELINE"),
            new Event("E033", "B03", "2026-12-03", "CANARY", "PARTNER", "42.00", "FINAL", null, 0, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E034", "B03", "2026-12-03", "CANARY", "PARTNER", "40.00", "FINAL", null, 1, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E035", "B03", "2026-12-03", "CANARY", "PARTNER", "60.00", "FINAL", "APP-003", 2, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E036", "B03", "2026-12-03", "CANARY", "PARTNER", "44.00", "PENDING", null, 3, true, "UNKNOWN_NOT_FINAL", "PUBLISH_BASELINE"),
            new Event("E037", "B04", "2026-12-04", "ENFORCE", "STANDARD", "18.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E038", "B04", "2026-12-04", "ENFORCE", "STANDARD", "26.00", "FINAL", null, 1, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E039", "B04", "2026-12-04", "ENFORCE", "STANDARD", "20.00", "FINAL", null, 2, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E040", "B04", "2026-12-04", "ENFORCE", "STANDARD", "23.00", "FINAL", null, 3, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E041", "B04", "2026-12-04", "ENFORCE", "VIP", "48.00", "FINAL", null, 0, true, "PASS", "PUBLISH_BASELINE"),
            new Event("E042", "B04", "2026-12-04", "ENFORCE", "VIP", "53.00", "FINAL", null, 1, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E043", "B04", "2026-12-04", "ENFORCE", "VIP", "60.00", "FINAL", "APP-004", 2, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E044", "B04", "2026-12-04", "ENFORCE", "VIP", "60.00", "PENDING", null, 3, true, "UNKNOWN_NOT_FINAL", "HOLD_NEW_RULE_REVIEW"),
            new Event("E045", "B04", "2026-12-04", "ENFORCE", "PARTNER", "39.00", "FINAL", null, 0, false, "PASS", "BLOCK_LEGACY"),
            new Event("E046", "B04", "2026-12-04", "ENFORCE", "PARTNER", "50.00", "FINAL", null, 1, true, "VIOLATION", "BLOCK_NEW_RULE"),
            new Event("E047", "B04", "2026-12-04", "ENFORCE", "PARTNER", "60.00", "FINAL", "APP-005", 2, true, "EXEMPT_APPROVED", "PUBLISH_BASELINE"),
            new Event("E048", "B04", "2026-12-04", "ENFORCE", "PARTNER", "42.00", "FINAL", null, 3, true, "VIOLATION", "BLOCK_NEW_RULE")
        );
    }

    // Pure candidate evaluation; no publishing or blocking.
    static String evaluate(
        Event e,Map<String,Waiver> waivers
    ) {
        if (!"FINAL".equals(e.referenceState())) {
            return "UNKNOWN_NOT_FINAL";
        }
        if (e.discountText()==null) {
            return "MISSING_DISCOUNT";
        }

        String raw=e.discountText();
        if (raw.length()>48
            || !DECIMAL.matcher(raw).matches()) {
            return "INVALID_DECIMAL";
        }

        final BigDecimal parsed;
        try {
            parsed=new BigDecimal(raw);
        } catch (NumberFormatException invalid) {
            return "INVALID_DECIMAL";
        }

        final BigDecimal discount;
        try {
            discount=parsed.setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (ArithmeticException precision) {
            return "INVALID_SCALE";
        }

        if (discount.compareTo(ZERO)<0
            || discount.compareTo(ONE_HUNDRED)>0) {
            return "INVALID_RANGE";
        }

        BigDecimal cap=CAPS.get(e.tier());
        if (cap==null) {
            return "UNKNOWN_TIER";
        }

        if (e.waiverId()!=null) {
            Waiver approved=waivers.get(e.waiverId());
            if (approved==null || !approved.applies(e)) {
                return "INVALID_WAIVER";
            }
            return "EXEMPT_APPROVED";
        }

        return discount.compareTo(cap)>0
            ?"VIOLATION":"PASS";
    }

    static String route(Event e,String candidate) {
        must(Set.of("SHADOW","CANARY","ENFORCE")
                 .contains(e.mode()),
            "Unknown trusted rollout mode");
        must(e.bucket()>=0 && e.bucket()<=9,
            "Invalid coordinator-issued bucket");

        // Existing controls always take precedence.
        if (!e.legacyOk()) return "BLOCK_LEGACY";

        // New rule must have ZERO side effects in shadow.
        if ("SHADOW".equals(e.mode())) {
            return "PUBLISH_BASELINE";
        }

        // Outside canary assignment, publish as before.
        if ("CANARY".equals(e.mode())
            && e.bucket()>=2) {
            return "PUBLISH_BASELINE";
        }

        if ("VIOLATION".equals(candidate)) {
            return "BLOCK_NEW_RULE";
        }
        if (!"PASS".equals(candidate)
            && !"EXEMPT_APPROVED".equals(candidate)) {
            return "HOLD_NEW_RULE_REVIEW";
        }
        return "PUBLISH_BASELINE";
    }

    static Decision decide(
        Event e,Map<String,Waiver> waivers
    ) {
        String candidate=evaluate(e,waivers);
        boolean wouldBlockFull=
            "VIOLATION".equals(candidate);
        return new Decision(
            e.id(),candidate,
            wouldBlockFull,
            wouldBlockFull && e.legacyOk(),
            "CANARY".equals(e.mode()) && e.bucket()<2,
            route(e,candidate),CONFIG_VERSION
        );
    }

    static Event synthetic(
        String id,String mode,String tier,
        String discount,String ref,String waiver,
        int bucket,boolean legacy
    ) {
        return new Event(
            id,"NEGATIVE_TEST","2026-12-04",mode,
            tier,discount,ref,waiver,
            bucket,legacy,"NOT_SET","NOT_SET"
        );
    }

    static void negativeTests(Map<String,Waiver> w) {
        Event wrongWaiver=synthetic(
            "E999","ENFORCE","VIP","70.00",
            "FINAL","APP-001",0,true);
        must("INVALID_WAIVER".equals(
            evaluate(wrongWaiver,w)),
            "Waiver must match event identity");
        must("HOLD_NEW_RULE_REVIEW".equals(
            decide(wrongWaiver,w).appliedAction()),
            "Invalid waiver must not bypass enforcement");

        Event invalidTier=synthetic(
            "E998","ENFORCE","UNKNOWN_TIER",
            "10.00","FINAL",null,0,true);
        must("UNKNOWN_TIER".equals(
            evaluate(invalidTier,w)),
            "Unknown tier is not PASS");

        Event validBoundary=synthetic(
            "E997","CANARY","STANDARD",
            "20.00","FINAL",null,0,true);
        must("PASS".equals(evaluate(validBoundary,w)),
            "Cap threshold is inclusive");
        must("PUBLISH_BASELINE".equals(
            decide(validBoundary,w).appliedAction()),
            "Passing canary record must publish");

        Event justOver=synthetic(
            "E996","CANARY","STANDARD",
            "20.01","FINAL",null,0,true);
        must("BLOCK_NEW_RULE".equals(
            decide(justOver,w).appliedAction()),
            "Active canary over cap blocks");

        Event outside=synthetic(
            "E995","CANARY","STANDARD",
            "20.01","FINAL",null,2,true);
        must("PUBLISH_BASELINE".equals(
            decide(outside,w).appliedAction()),
            "Control group is not blocked");

        Event pendingShadow=synthetic(
            "E994","SHADOW","VIP",
            "90.00","PENDING",null,0,true);
        must("PUBLISH_BASELINE".equals(
            decide(pendingShadow,w).appliedAction()),
            "Shadow must not hold pending reference");

        Event pendingCanary=synthetic(
            "E993","CANARY","VIP",
            "90.00","PENDING",null,0,true);
        must("HOLD_NEW_RULE_REVIEW".equals(
            decide(pendingCanary,w).appliedAction()),
            "Active canary pending reference needs review");

        Event legacyBlocked=synthetic(
            "E992","SHADOW","VIP",
            "10.00","FINAL",null,9,false);
        must("BLOCK_LEGACY".equals(
            decide(legacyBlocked,w).appliedAction()),
            "Shadow must retain existing hard gate");

        Event invalidScale=synthetic(
            "E991","ENFORCE","VIP",
            "30.001","FINAL",null,0,true);
        must("INVALID_SCALE".equals(
            evaluate(invalidScale,w)),
            "Do not round input to bypass validity");
        must("HOLD_NEW_RULE_REVIEW".equals(
            decide(invalidScale,w).appliedAction()),
            "Invalid amount cannot be assumed PASS");

        Event noDiscount=synthetic(
            "E990","ENFORCE","VIP",
            null,"FINAL",null,0,true);
        must("MISSING_DISCOUNT".equals(
            evaluate(noDiscount,w)),
            "Missing amount differs from zero");

        Event badMode=synthetic(
            "E989","FORGED","VIP",
            "20.00","FINAL",null,0,true);
        boolean rejected=false;
        try {
            decide(badMode,w);
        } catch (IllegalStateException correct) {
            rejected=true;
        }
        must(rejected,"Unknown mode must fail closed");
    }

    static void golden(
        List<Event> records,
        Map<String,Waiver> waivers
    ) {
        must(records.size()==48,"Expected 48 source rows");
        must(waivers.size()==5,"Expected 5 approved waivers");
        Set<String> seen=new HashSet<>();
        Map<String,Integer> candidateCounts=new HashMap<>();
        Map<String,Integer> actionCounts=new HashMap<>();
        Map<String,Map<String,Integer>> perBatch=new HashMap<>();
        Map<String,Decision> decisionsById=new HashMap<>();

        int comparable=0;
        int incrementalFull=0;
        int actuallyCanaryExposed=0;
        int publishedViolations=0;
        int shadowUnexpectedActions=0;
        int vip=0,standard=0,partner=0;

        for (Event e:records) {
            must(seen.add(e.id()),"Duplicate source event ID");
            Decision decision=decide(e,waivers);
            must(e.goldenStatus().equals(
                decision.candidateStatus()),
                "Candidate differs for "+e.id());
            must(e.goldenAction().equals(
                decision.appliedAction()),
                "Action differs for "+e.id());
            must(CONFIG_VERSION.equals(
                decision.configVersion()),
                "Config provenance missing");
            decisionsById.put(e.id(),decision);

            candidateCounts.merge(
                decision.candidateStatus(),1,Integer::sum);
            actionCounts.merge(
                decision.appliedAction(),1,Integer::sum);
            perBatch.computeIfAbsent(
                e.batch(),key -> new HashMap<>())
                .merge(decision.appliedAction(),1,Integer::sum);

            if ("PASS".equals(decision.candidateStatus())
                || "VIOLATION".equals(
                    decision.candidateStatus())) {
                comparable++;
            }
            if (decision.incrementalIfFull()) {
                incrementalFull++;
            }
            if (decision.canaryExposed()) {
                actuallyCanaryExposed++;
            }
            if ("VIOLATION".equals(
                    decision.candidateStatus())
                && "PUBLISH_BASELINE".equals(
                    decision.appliedAction())) {
                publishedViolations++;
            }
            if ("SHADOW".equals(e.mode())
                && e.legacyOk()
                && !"PUBLISH_BASELINE".equals(
                    decision.appliedAction())) {
                shadowUnexpectedActions++;
            }
            switch (e.tier()) {
                case "VIP" -> vip++;
                case "STANDARD" -> standard++;
                case "PARTNER" -> partner++;
                default -> throw new IllegalStateException(
                    "Unexpected fixture tier");
            }
        }

        must(candidateCounts.getOrDefault("PASS",0)==17
            && candidateCounts.getOrDefault("VIOLATION",0)==19
            && candidateCounts.getOrDefault(
                "EXEMPT_APPROVED",0)==5
            && candidateCounts.getOrDefault(
                "UNKNOWN_NOT_FINAL",0)==4
            && candidateCounts.getOrDefault(
                "INVALID_DECIMAL",0)==1
            && candidateCounts.getOrDefault(
                "INVALID_SCALE",0)==1
            && candidateCounts.getOrDefault(
                "INVALID_RANGE",0)==1,
            "Candidate status totals");
        must(actionCounts.getOrDefault(
                "PUBLISH_BASELINE",0)==37
            && actionCounts.getOrDefault(
                "BLOCK_LEGACY",0)==2
            && actionCounts.getOrDefault(
                "BLOCK_NEW_RULE",0)==8
            && actionCounts.getOrDefault(
                "HOLD_NEW_RULE_REVIEW",0)==1,
            "Applied action totals");

        must(comparable==36
            && incrementalFull==18
            && actuallyCanaryExposed==6
            && publishedViolations==10
            && shadowUnexpectedActions==0,
            "Evaluation/action attribution mismatch");
        must(vip==16 && standard==16 && partner==16,
            "Expected tier composition");

        must(perBatch.get("B01")
              .getOrDefault("PUBLISH_BASELINE",0)==11
              && perBatch.get("B01")
              .getOrDefault("BLOCK_LEGACY",0)==1,
            "B01 shadow behavior");
        must(perBatch.get("B02")
              .getOrDefault("PUBLISH_BASELINE",0)==12,
            "B02 shadow behavior");
        must(perBatch.get("B03")
              .getOrDefault("BLOCK_NEW_RULE",0)==3
              && perBatch.get("B03")
              .getOrDefault("PUBLISH_BASELINE",0)==9,
            "B03 canary behavior");
        must(perBatch.get("B04")
              .getOrDefault("BLOCK_NEW_RULE",0)==5
              && perBatch.get("B04")
              .getOrDefault("HOLD_NEW_RULE_REVIEW",0)==1
              && perBatch.get("B04")
              .getOrDefault("BLOCK_LEGACY",0)==1
              && perBatch.get("B04")
              .getOrDefault("PUBLISH_BASELINE",0)==5,
            "B04 enforce behavior");

        must("BLOCK_LEGACY".equals(
            decisionsById.get("E010").appliedAction())
            && "BLOCK_LEGACY".equals(
              decisionsById.get("E045").appliedAction()),
            "Legacy attribution");
        must("HOLD_NEW_RULE_REVIEW".equals(
            decisionsById.get("E044").appliedAction()),
            "Pending reference must hold in enforced scope");
        must("PUBLISH_BASELINE".equals(
            decisionsById.get("E036").appliedAction()),
            "Canary control group not blocked");

        Map<String,Decision> first=Map.copyOf(decisionsById);
        List<Event> reversed=new ArrayList<>(records);
        Collections.reverse(reversed);
        for (Event e:reversed) {
            must(first.get(e.id()).equals(
                decide(e,waivers)),
                "Pure evaluation must be order independent");
        }
        negativeTests(waivers);

        int actionSum=0;
        for (int count:actionCounts.values()) {
            actionSum+=count;
        }
        must(actionSum==records.size(),
            "Every source event has one applied action");

        System.out.println(
            "input=48 candidate_pass=17 violations=19 "
            +"exempt=5 pending=4 invalid=3");
        System.out.println(
            "actions: publish=37 legacy_block=2 "
            +"new_block=8 new_hold=1");
        System.out.println(
            "comparable=36 violation_rate=19/36 "
            +"incremental_if_full=18");
        System.out.println(
            "canary_exposed=6/12 published_violations=10");
        System.out.println("Golden tests PASS");
    }

    public static void main(String[] args) {
        golden(fixture(),catalog());
    }
}
~~~

### 13.3. Expected Output

~~~text
input=48 candidate_pass=17 violations=19 exempt=5 pending=4 invalid=3
actions: publish=37 legacy_block=2 new_block=8 new_hold=1
comparable=36 violation_rate=19/36 incremental_if_full=18
canary_exposed=6/12 published_violations=10
Golden tests PASS
~~~

This is **expected output derived by analyzing the fixture**, not a log from a live Java compiler run. Every `new Event` matches the SQL sources and golden table verbatim; to verify runtime behavior in practice, learners must compile and execute the test in their own environment.

### 13.4. Why the Two-Function Interface Matters

A pure evaluator can be invoked in:
- Production `SHADOW` without granting publish/block authority;
- Offline backfills/simulations;
- Canary treatment and control groups;
- Re-evaluation under a new policy version;
- SQL/Java differential tests.

If the evaluator itself calls `blockOrder(event_id)` whenever it returns `VIOLATION`, then even under a `SHADOW` configuration a config/network bug can cause data loss. Separating the router lets **evaluation rules** and **action authority** be audited independently.

### 13.5. Stability and Limitations of the Example

- The fixture uses a simulated `bucket` issued by the coordinator; production must compute the bucket from stable business identity and an authorized secret salt/version. Never allow producers to override the bucket client-side.
- Waivers in Java are checked against event/date/rule/version/state/approver to prevent self-granted exemptions.
- Real expiry/revocation/tenant-scope governance can be much richer; this model only validates a set of five waivers.
- `LocalDate` works for this simulation whose validity is **date-level**, but does not replace timezone/instant-aware temporal as-of semantics in real monetary systems.
- `legacy_ok` represents the trusted output of the legacy evaluator; in production, preserve the exact source snapshot/checkpoint and reason from the old gate.
- There are no physical retries across the 48 records; production requires idempotency keyed by source event ID + revision and durable action acknowledgments.
- Re-running `decide` causes no side effects because it simply returns a Java `record`. Real systems require transactions/outbox patterns to avoid double publishing or double blocking.
- Negative tests intentionally use forged mode/waiver/tier values; they are supplementary synthetic test cases and **must not** be added to the denominator of 48.

## 14. Do Not Conflate Finding Rate, Precision, and False-Positive Risk

### 14.1. Three Ratios Answer Three Different Questions

| Metric | Numerator | Denominator | Valid Conclusion |
|---|---|---|---|
| Candidate finding rate | `VIOLATION` | `PASS + VIOLATION` | Fraction flagged by the rule **over comparable inputs** |
| Comparable coverage | `PASS + VIOLATION` | Expected source candidates | Share of records eligible for comparison |
| Confirmed false-positive rate in review | `VIOLATION` confirmed valid by reviewer | Reviewed `VIOLATION` with final label | Risk **within the reviewed sample**, not automatically the entire population |
| Confirmed false-negative rate in review | `PASS` proven by reviewer to deserve `FAIL` | Reviewed `PASS` with final label | Rule misses relative to gold truth |
| Blocked-by-new rate | Applied `BLOCK_NEW_RULE` | Source baseline-eligible exposure | Actual impact, distinct from candidate rate |
| Review hold rate | Applied `HOLD_NEW_RULE_REVIEW` | Active-rule exposure | Backlog/uncertainty |
| Actual canary exposure rate | Treatment-group unique identities | Eligible unique identities in window | Realized treatment distribution |
| Legacy-block rate | `BLOCK_LEGACY` | Input | Relates solely to existing gate |
| Promotion readiness | Multiple SLIs + approvals/ownership | Change record | Cannot be collapsed into a single ratio |

In the fixture, **19/36 = 52.78%** is the finding rate; there are zero independent human truth labels, so **the false-positive rate has not been assessed**. This distinction is critical: seeing many violations does not mean the rule is wrong, and seeing zero verified false positives does not mean the false-positive rate equals `0`.

### 14.2. SQL Illustrating Unassessed Adjudication State

~~~sql
CREATE TEMP TABLE dq_rollout_review_labels (
    event_id TEXT PRIMARY KEY
       REFERENCES dq_rollout_events(event_id),
    reviewer_role TEXT NOT NULL,
    review_label TEXT NOT NULL CHECK (
      review_label IN (
       'TRUE_VIOLATION',
       'FALSE_POSITIVE',
       'FALSE_NEGATIVE',
       'TRUE_PASS',
       'INCONCLUSIVE'
      )
    ),
    evidence_snapshot_id TEXT NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL
);

-- Intentionally empty: the fixture has no reviewer ground truth.
SELECT
    COUNT(*) FILTER (
      WHERE a.candidate_status='VIOLATION'
        AND r.review_label IN (
          'TRUE_VIOLATION','FALSE_POSITIVE'
        )
    ) AS adjudicated_violations,
    COUNT(*) FILTER (
      WHERE a.candidate_status='VIOLATION'
        AND r.review_label='FALSE_POSITIVE'
    ) AS confirmed_false_positives,
    (
      COUNT(*) FILTER (
        WHERE a.candidate_status='VIOLATION'
          AND r.review_label='FALSE_POSITIVE'
      )::NUMERIC
      / NULLIF(
         COUNT(*) FILTER (
           WHERE a.candidate_status='VIOLATION'
             AND r.review_label IN (
               'TRUE_VIOLATION','FALSE_POSITIVE'
             )
         ),0)
    ) AS reviewed_fp_rate_or_null
FROM dq_rollout_actions AS a
LEFT JOIN dq_rollout_review_labels AS r
  ON r.event_id=a.event_id;
~~~

Expected: `adjudicated_violations=0`, `confirmed_false_positives=0`, and `reviewed_fp_rate_or_null=NULL`. Here `NULL` means **NOT_ASSESSED**, not "0% false positives."

### 14.3. Review Samples Must Be Unbiased

A review process should:
1. Draw a random/stratified sample of candidate `VIOLATION`s across tier/source/time/reason.
2. Sample candidate `PASS` records to uncover **false negatives**, rather than only checking flagged errors.
3. Include edge cohorts: VIP campaigns, pending references, late revisions, and account migrations.
4. Use independent reviewers or dual adjudication for high-risk cases.
5. Lock reference/cutoff/policy versions before `"true/false"` labels can carry meaning.
6. Report selection design, `n`, `n_disputed`, unresolved counts, confidence intervals, and affected business value.
7. Escalate confirmed false blocks or drift; avoid tuning thresholds on a sample without holdout verification.
8. Preserve historical review decisions when references are corrected, accompanied by restatement.

A `VIOLATION` lacking a waiver catalog entry can become a false positive **once an authoritative source confirms the exception was pre-approved**; never treat it as a false positive merely because an order owner complains.

### 14.4. Golden Classification Does Not Replace Independent Review

In this lesson, expected statuses in Table 6.2 are derived from the **fixture's rule contract**; they verify **code adherence to the specification**, not whether the specification fits business needs. STEP 6 academic QA, business policy review, and production sign-off remain separate tasks.

## 15. Canary Cohort Assignment and Control Comparison

### 15.1. Hash Assignment and Stable Unit

A real rollout should select treatment via a stable function over **business identity**, for example:

~~~text
canonical_key = tenant_id || "|" || business_order_id
assignment = HMAC_SHA256(secret_seed_version, canonical_key)
bucket = uniform_integer_0_to_9999(assignment)
treatment = (bucket < configured_cutoff)
~~~

This is an **algorithmic description**, not executed HMAC code. You must define how bytes map to unsigned integers without noticeable modulo bias; never use client-supplied hash buckets, raw PII in logs, or per-retry RNG. Seed rotation requires versioning and a migration plan because cohort assignments may flip.

If business effects span multiple related orders for the same customer, **customer-level assignment** may be needed to avoid contamination; however, ratios measured per customer vs per order will differ. Both the **unit of assignment** and **unit of measurement** must be stated explicitly.

### 15.2. A Canary Does Not Automatically Match Target Fractions Down to Every Record

`B03` has 12 events, six in buckets `0`/`1`. Hash-space target is 20%, realized sample is 50%. On small samples, ratios fluctuate sharply. Never claim:
- "20% of orders were blocked" solely from the `bucket < 2` expression;
- "canary succeeded" because no production outage occurred across 6 synthetic records;
- "false-positive rate = 0" when no reviewer has adjudicated outcomes.

Track realized assignment fraction, treatment/control balance across tier, source, error history, and temporal behavior. If severe skew appears, adjust the design or extend the observation window rather than arbitrarily mutating the bucket of already-processed events.

### 15.3. Pitfall of Comparing Rates After the Canary Itself Blocks Records

When measuring downstream tables:
- Treatment drops blocked records.
- Control keeps all records intact.
- Comparing `average_discount` on published treatment vs published control introduces **selection bias**: the rule altered the surviving population.
- Impact evaluation must begin from the **pre-routing source cohort**, recording every decision including blocked/held outcomes, and computing intent-to-treat metrics.
- For business KPIs, inspect concurrent shifts in the window, sample size, and confounders.
- Never attribute a difference directly to the rule if source cohorts or time windows are non-equivalent.

### 15.4. Adjudication and Canary Stop Rules

Stop conditions may include:
- Any **confirmed false block** on a critical data product.
- New blocked/held rate exceeding the owner-approved error budget.
- Source population mismatch, input loss, or missing output acknowledgments.
- P99 latency or source lag breaching SLO, or unbounded backpressure.
- Rising `PENDING` references or unavailable waiver catalog.
- SQL vs Java discrepancy, rule version mismatch, or corrupted audit evidence.
- Canary exposure exceeding approved scope.
- Missing on-call coverage or rollback authority.

Each stop rule needs **threshold, measured window, minimum sample, severity, trigger authority, and post-trigger action**; no single individual may arbitrarily relax gate thresholds to push promotion forward.

## 16. Feature Flags, Risk Approvals, and Versioning

### 16.1. Producers Must Never Self-Enable ENFORCE

Separate trusted rollout configuration from event payloads:

~~~yaml
rule_id: DQ_DISCOUNT_CAP_V1
config_version: sim-rollout-v1
business_owner: synthetic-discount-policy-owner
data_steward: synthetic-data-steward
platform_owner: synthetic-dq-platform
dataset: order_discount_events
grain: source_event_id+revision
candidate_reference: finalized_tier_policy_snapshot
mode: SHADOW
canary:
  unit_of_assignment: order_id
  bucket_space: 10000
  target_fraction: "0.02"
  seed_key_version: hmac-assignment-v1
  exposure_approved: false
  note: Synthetic policy example, not an enabled release
action_router:
  legacy_gates_always_apply: true
  unknown_in_enforced_scope: HOLD_NEW_RULE_REVIEW
  invalid_in_enforced_scope: HOLD_NEW_RULE_REVIEW
  confirmed_violation_in_enforced_scope: BLOCK_NEW_RULE
evidence:
  immutable_decision_log: required
  source_snapshot_and_rule_version: required
  no_side_effects_in_shadow: required
rollback:
  allowed_target: SHADOW
  do_not_disable_legacy: true
  require_replay_approval: true
~~~

This is an **illustrative YAML example in the lesson**, not a config file a worker should write out. The illustrative config uses `mode=SHADOW`; `B03`/`B04` in the fixture are **rehearsals** to exercise the router, not proof that this config was turned on in production. The fraction `target_fraction=0.02` is a conservative example for a different release, **not** the fixture's `bucket < 2/10`. Do not merge these two values into one policy without an explicit mapping and approval.

### 16.2. Duties That Must Be Separated

| Action | Authorized Role |
|---|---|
| Propose rule version | Data engineering/rule author |
| Approve business semantics/caps | Business owner |
| Approve reference source/waiver catalog | Data steward/source owner |
| Evaluate false-positive impact | Independent reviewers |
| Authorize `CANARY` | Business + steward + SRE per risk tier |
| Authorize `ENFORCE` | Change approver/data product owner |
| Trigger emergency rollback | Authorized on-call/SRE |
| Release held/blocked data | Authorized business/data owner, audited workflow |
| Modify waivers/exceptions | Authorized approver; never the event producer |
| Close incident and restate historical results | Owner with audit evidence |

Waiver-signing authority does **not** confer self-approval to promote modes. The rule author should never be the sole person marking a rule as passing review.

### 16.3. Version at Least Four Layers

- **Source schema/contract version:** semantics of discount fields/tiers/source events.
- **Rule version:** thresholds, precedence, applicability, and waiver semantics.
- **Reference/waiver version:** snapshot/cutoff/source-of-truth state.
- **Rollout config version:** `OFF`/`SHADOW`/`CANARY`/`ENFORCE`, treatment fraction, seed, signer, start/end.

A production decision should record all four alongside code artifact digest and evaluator timestamp. When policy changes, re-evaluate or restate under a new version; never silently overwrite as-was-known history and break dashboard reproducibility.

## 17. Phased Rollout with Stop-Condition Release Checklists

### 17.1. Design and Offline Verification Phase

1. Describe the use case and impact of a `FALSE BLOCK` vs false acceptance.
2. Define grain/source events, expected manifests, duplicates, and revisions.
3. Finalize the rule contract per tier, reference finality, and decimal scale.
4. Finalize waivers with scope, validity, expiry, signer, and audit.
5. Run SQL/Java differential tests across golden fixtures and edge distributions.
6. Choose SLIs/SLOs, error budgets, rollback triggers, and on-call coverage.
7. Build an idempotent action router/ledger decoupled from the evaluator.
8. Ensure `SHADOW` execution holds no publish/block permissions.
9. Define test cohorts and privacy controls.
10. Open a risk record; never enable an active mode without approvals.

### 17.2. SHADOW Phase

1. Sign rollout config as `SHADOW`, keeping all legacy gates active.
2. Read immutable sources with snapshots, produce candidate statuses, take no action.
3. Verify input-vs-output evaluation conservation and pending/invalid coverage.
4. Sample both flagged and passed records stratified by tier/source/time.
5. Track additional CPU/p99 latency, writer queue, reference lookups, and watermarks.
6. Identify source-specific issues/false positives and fix the rule or catalog in a new version.
7. Repeat the observation window if rule/reference changes materially.
8. Store *would-block* decisions with evidence without sending downstream deletions.
9. Prepare rollback drills and release paths for held data.
10. Propose `CANARY` only after all gates and reviewer approvals pass.

### 17.3. CANARY Phase

1. Enable for a small, approved, low-risk population using stable assignment.
2. Verify actual exposure rather than relying solely on target fraction.
3. Count blocked, held, published, and legacy-blocked records over the exact same source population.
4. Compare treatment vs control using pre-routing denominators.
5. Enforce automatic block rate/error budget caps and on-call alerts.
6. Maintain a policy for unavailable references; forbid silent fallback.
7. Test the kill switch and audit before expanding rollout scope.
8. Never increase traffic while confirmed false blocks or missing evidence exist.
9. Consider expanding scope only after multiple verified and approved windows.
10. Keep incidents open if false-positive root causes remain unresolved.

### 17.4. ENFORCE Phase

1. Run with frozen, signed-off rule/reference/canary configurations.
2. Protect the full published population strictly within the approved scope.
3. Monitor heightened first-hour/first-cycle alerts, affected cohorts, and data freshness.
4. Maintain sample reviews and periodic false-negative audits.
5. Track automatic blocks vs manual overrides/waivers.
6. Ensure checkpoints and idempotency prevent double actions.
7. Maintain rollback criteria validated by live drills, not just documentation.
8. Record deployment decision, reviewer, scope, timestamp, and rollback link.
9. Reassess policy upon seasonal drift or business changes.
10. Never close an incident immediately after rule fixes if held records remain unprocessed.

**Release verdict for this fixture:** insufficient evidence to pass the `SHADOW` gate because `4/48` references are `PENDING`, coverage is only `75%`, and the finding rate is `≈ 52.78%`; **`B03`/`B04` are router rehearsal fixtures**. Never cite those synthetic results as justification to enable `CANARY`/`ENFORCE` on live data.

## 18. Backpressure, SLAs, and Shadow Observer Failures

### 18.1. Shadow Must Never Disturb the Data Path

If the shadow evaluator shares unbounded threads/queues with source ingress, a diagnostic sink failure can cause:
- Slowed or stalled source consumption.
- Container OOM from buffering unbounded evidence/sample objects.
- Source checkpoints advancing while evidence fails to commit.
- A batch going partially unevaluated while missing dashboard rows appear as `0 VIOLATION`.
- Producer retries inflating physical deliveries; duplicate actions if not idempotent.

Therefore **isolate the critical path from the optional observation path**. In `SHADOW`, preserving non-blocking behavior can use bounded queues, independent worker/resource budgets, timeouts, circuit breakers, and overload shedding that drops diagnostic samples only—**never** silently drop essential audit records under a policy guaranteeing evidence preservation.

### 18.2. Queue and Sink Outage Design

~~~text
Immutable input / source replay-log
  +--> Baseline path -> current gate -> publication
  |
  +--> Shadow candidate evaluator (isolated budget)
         +--> essential counters + durable ledger
         +--> bounded redacted diagnostic sample queue
                 |
                 +--> healthy sink -> stored samples
                 +--> slow sink -> bounded retry/spill/drop-sample-only
~~~

If the **essential ledger** fails to write, signal `ERROR_EVALUATING` and apply the appropriate failure/hold policy; never pretend monitoring stayed intact. If diagnostic samples may be shed under quota, candidate findings must still be counted in full. Not blocking records in `SHADOW` does not grant permission to silently lose evidence.

### 18.3. SLAs and Late Sources

There are three kinds of "latency":
- Business event time of the discount event.
- Pipeline ingestion/processing time.
- Reference catalog finalized/available time.

A `PENDING` reference can later resolve from `UNKNOWN` to `PASS`/`VIOLATION`; to compare against prior outcomes, evaluations must be versioned. A `FINAL` watermark/manifest signifies a window is **eligible for evaluation** under the contract, not that no late correction from the source can ever arrive afterward.

### 18.4. Mandatory Failure Injection Tests

| Injected Fault | Required Outcome |
|---|---|
| Shadow diagnostics object store timeout | Legacy publication is never blocked by the new rule |
| Shadow evaluator exception | Record `ERROR` evaluation, monitoring shows coverage drop; never return `PASS` |
| Reference catalog delayed | `UNKNOWN_NOT_FINAL`, not a business `VIOLATION` |
| Waiver catalog unreachable | Never auto-`EXEMPT`; route to review/`UNKNOWN`/`ERROR` per contract |
| Identical event replay | Single logical outcome/idempotent action |
| Same ID with conflicting payload | `HOLD_CONFLICT`, never last-write-wins |
| Canary bucket spoofed by event producer | Reject; coordinator remains authoritative |
| `ENFORCE` writer ack lost | Retry idempotently, never double-block |
| Emergency rollback to `SHADOW` | Stop new-rule actions; legacy gates remain intact |
| Unbounded backpressure queue | Test must `FAIL` capacity acceptance |
| Metric sink gaps | Source reconciliation reports missing evaluation, not zero findings |
| Policy/reference version mismatch | Stop/`UNKNOWN`, never silently apply stale cap |
| Source schema drift | Parser/contract invalid, never auto-coerce |

## 19. Rollback Is Not Blindly Re-Admitting All Data

### 19.1. Standard Rollback Sequence

Suppose a real `B03` canary triggers a confirmed false block:
1. On-call activates the emergency stop per authorization and incident ID.
2. Switch **the new rule's rollout config** from `CANARY`/`ENFORCE` back to `SHADOW`/`OFF`, keeping code and legacy controls intact.
3. Verify every sink received the updated config version; never rely on a single-node acknowledgment.
4. Stop generating new `BLOCK_NEW_RULE`/`HOLD_NEW_RULE_REVIEW` actions once kill-switch propagation completes.
5. Record freeze marker/cutoff, source offsets, and blocked/held inventory.
6. **Do not** automatically publish all blocked data. Identify valid records through authoritative review.
7. For confirmed false blocks: release/reprocess via an idempotent transaction with business approval and downstream reconciliation.
8. For confirmed true violations: retain quarantine/incident status; rolling back a rule does not make violating records valid.
9. Reconcile source → published/blocked/held/released counts to guarantee zero record loss.
10. Document root cause, false-positive reason, remediation, re-testing, revised policy version, and criteria for returning to `SHADOW`.

### 19.2. Rollback Requires Two Distinct Observations

- **Configuration rollback succeeded:** the router returned to `SHADOW` and stopped issuing new blocks.
- **Data recovery succeeded:** wrongly blocked records were reviewed and restored cleanly without double-counting or omissions.

These two are not equivalent. A feature-flag toggle succeeding while 1,000 orders stay held indefinitely is an **incomplete rollback from the business standpoint**.

### 19.3. Post-Rollback Handling by Prior Record State

| State Before Rollback | Required Action After Rollback |
|---|---|
| Published in `SHADOW` | Leave unchanged; no retroactive blocking |
| Candidate `VIOLATION` outside canary and published | Retain evidence + optional review, no automatic retroactive block |
| `BLOCK_LEGACY` | **Keep blocked**; never disable legacy gate |
| `BLOCK_NEW_RULE` confirmed true | May remain held/quarantined per contract |
| `BLOCK_NEW_RULE` confirmed false | Authorized release + idempotent replay + restatement |
| `HOLD_NEW_RULE_REVIEW` | Resolve source/reference finality and business authority |
| Waiver `APPROVED` | Preserve audit, TTL, revoke/version workflow |
| `EVALUATOR_ERROR` | Reprocess/measure missing evaluations, never fake `PASS` |

## 20. Continuous Improvement After Shadow and Enforcement

### 20.1. Find Root Causes Instead of Lowering Thresholds Just to Turn Dashboards Green

When shadow shows a high `VIOLATION` rate:
- Are producers actually emitting invalid discounts?
- Has the cap become outdated for a seasonal campaign?
- Does a VIP cohort have approved waivers that the catalog has not synced yet?
- Is data drift caused by a source changing format, currency, or tenant?
- Are `PENDING` reference snapshots making too many records non-comparable?
- Are replays/double ingests inflating counts?
- Are rounding/scale or field-mapping bugs present?
- Is the rule evaluating at the wrong grain (order vs line-item)?
- Is there adjudicated false-positive evidence, or just a hunch that "the number looks too high"?
- Is the business impact of genuinely rejecting `19/36` acceptable?

Never pick a new threshold merely to push the `VIOLATION` rate down without approval. Rule edits require a **new version**, fresh shadow runs, and counterfactual comparison against the exact same stable historical snapshots to measure change impact.

### 20.2. Measure–Learn–Change Loop

~~~mermaid
flowchart LR
  A["Observe-only evaluation"] --> B["Reliable evidence + coverage"]
  B --> C["Stratified adjudication"]
  C --> D{"Contract/threshold correct?"}
  D -->|No| E["Change proposal + approvals"]
  E --> F["New version + golden regression"]
  F --> A
  D -->|Yes| G["Canary rehearsal + guardrails"]
  G --> H{"Approved promotion gates pass?"}
  H -->|No| I["Stop / rollback / RCA"]
  I --> A
  H -->|Yes| J["Limited enforcement"]
  J --> K["Drift, SLO, periodic review"]
  K --> A
~~~

### 20.3. SLOs and Periodic Post-Deployment Review

Even an `ENFORCE` release may need to revert to `SHADOW` after:
- Source implementation/schema changes.
- Reference or waiver catalog availability drops.
- False-positive incidents increase.
- A new tier, country, or business purpose is introduced.
- DQ evaluator p99 latency exceeds SLO.
- Input completeness or reference finality drops below threshold.
- Risk appetite shifts or regulations/contracts update.

Assign owners to every alert and schedule periodic reviews; never treat a rule as "deployed once and done."

## 21. Hands-On Exercises A–AD with Solutions

### Exercise A — Population Conservation

The dataset has 48 events. Actual actions are 37 published, 2 legacy-blocked, 8 new-blocked, and 1 new-held.

**Solution:** \(37+2+8+1=\mathbf{48}\). If the sum fails to equal the input logical event population, investigate missing outcomes, duplicate actions, or retries—never assume missing rows passed.

### Exercise B — VIOLATION vs Actual BLOCK

There are 19 candidate `VIOLATION`s yet only 8 `BLOCK_NEW_RULE` actions.

**Solution:** Candidate status is computed **independently of mode**; in `SHADOW`/control groups, findings are recorded without altering actions. Having only 8 blocks matches the router fixture and cannot be reported as total business violations.

### Exercise C — Legacy Gate Inside SHADOW

`E010` has candidate `VIOLATION`, mode `SHADOW`, and `legacy_ok=false`.

**Solution:** **`BLOCK_LEGACY`**, neither `PUBLISH_BASELINE` nor `BLOCK_NEW_RULE`. `SHADOW` leaves existing gates untouched.

### Exercise D — How Many Findings in Shadow B01?

`B01` has 5 candidate `VIOLATION`s, one of which (`E010`) is already blocked by legacy.

**Solution:** **5 findings**, of which only **4 proceed to `PUBLISH_BASELINE`**, while 1 receives `BLOCK_LEGACY`. The new rule introduces zero blocks or holds.

### Exercise E — How Many Publications in Shadow B02?

`B02` contains 12 records and all have `legacy_ok=true`.

**Solution:** All **12 receive `PUBLISH_BASELINE`**, despite containing 4 `VIOLATION`, 1 `UNKNOWN`, and 1 `INVALID`. This demonstrates shadow non-blocking behavior for the new rule, not that the data product passes all checks.

### Exercise F — Comparable Coverage

Candidate `PASS` = 17, `VIOLATION` = 19, input = 48.

**Solution:** Comparable = **36**, coverage \(36/48=\mathbf{75\%}\). Report the 12 non-comparable records separately (5 exempt, 4 pending, 3 invalid) without dropping them from the input denominator.

### Exercise G — Violation Rate Among Comparable

There are 19 `VIOLATION`s across 36 comparable records.

**Solution:** \(19/36\approx\mathbf{52.78\%}\). This is the **finding rate**, not the false-positive rate. Since it exceeds the illustrative `1%` promotion threshold, stop and investigate.

### Exercise H — Reasons Records Are Non-Comparable

5 `EXEMPT_APPROVED`, 4 `UNKNOWN_NOT_FINAL`, and 3 `INVALID`.

**Solution:** **12** records total outside `PASS`/`VIOLATION`. Approved exemptions are a distinct state rather than defaulted into `PASS`; pending references and parser errors are not confirmed violations.

### Exercise I — Scale Errors vs Range Errors

`E011` has `oops`; `E023` has `-1.00`; `E032` has `30.001`.

**Solution:** Respectively **`INVALID_DECIMAL`**, **`INVALID_RANGE`**, and **`INVALID_SCALE`**. Never `TRIM` or `ROUND` to coerce malformed input into valid data without a contracted normalization rule.

### Exercise J — Confusing Target Buckets with Actual Exposure

`B03` selects buckets `0`/`1` out of 10 buckets, yet 6 of its 12 rows fall into buckets `0`/`1`.

**Solution:** `2/10` = **20% of hash space** (target under uniform assignment), whereas actual exposure in the fixture = **6/12 = 50%**. Never report "20% of traffic processed" when 50% was actually exposed.

### Exercise K — New Canary Blocks

Records inside canary buckets `0`/`1` exceeding caps are `E025`, `E029`, and `E033`.

**Solution:** **3 `BLOCK_NEW_RULE`** in `B03`. `E026`, `E030`, and `E034` are in treatment yet `PASS`, so they receive `PUBLISH_BASELINE`.

### Exercise L — Two Violations Outside Canary

`E028` (`STANDARD`, `21.00`, bucket `3`) and `E031` (`VIP`, `60.00`, bucket `2`).

**Solution:** Candidate **`VIOLATION`** but **`PUBLISH_BASELINE`** per the canary control group. Findings must still be kept as evidence rather than dropped just because they were not blocked.

### Exercise M — ENFORCE New Blocks

`B04` violates caps at `E038`, `E040`, `E042`, `E046`, and `E048`.

**Solution:** **5 `BLOCK_NEW_RULE`**. This is a **rehearsal** result of the `ENFORCE` config, not an approved production rollout.

### Exercise N — Pending Reference Inside ENFORCE

`E044` has `reference_state=PENDING` and `VIP` discount `60.00`.

**Solution:** **`UNKNOWN_NOT_FINAL`** and **`HOLD_NEW_RULE_REVIEW`** within active scope. Do not declare `VIOLATION` even though `60 > 50`, because reference/policy evidence is not `FINAL`.

### Exercise O — Legacy Block Despite Candidate PASS

`E045` has `PARTNER` discount `39.00`, cap `40`, and `legacy_ok=false`.

**Solution:** Candidate **`PASS`**, applied action **`BLOCK_LEGACY`**. Do not blame `E045` as a "new-rule false positive," because the new rule did not trigger the block.

### Exercise P — Scope of an APPROVED Waiver

`E007` holds waiver `APP-001` approved for the exact event/date/rule; `VIP` discount `55.00` exceeds cap `50`.

**Solution:** **`EXEMPT_APPROVED`**, not `VIOLATION` or default `PASS`. The waiver does not erase the raw discount; approver, expiry, and scope must remain audited.

### Exercise Q — Forged or Reused Waiver

An event `E999` carries `E007`'s `APP-001` attempting to bypass a `70.00` discount.

**Solution:** **`INVALID_WAIVER`** because approval does not match event identity, even though the waiver code exists. Under `ENFORCE`, the router demonstrates **`HOLD_NEW_RULE_REVIEW`**; never exempt solely because an input string begins with `APP-`.

### Exercise R — Full-Enforce Counterfactual Count

There are 19 `VIOLATION`s, among which `E010` is already blocked by legacy.

**Solution:** `would_block_if_full=19`, whereas **incremental blocks over baseline if full = 18**. Reporting 19 "newly blocked records" overstates the incremental impact by 1.

### Exercise S — Violations That Were Still Published

8 `VIOLATION`s were published across the two `SHADOW` batches and 2 outside canary treatment.

**Solution:** **10** `VIOLATION` findings received actual action `PUBLISH_BASELINE`. This is **correct observe-only/control behavior**—neither drop the evidence nor automatically block retroactively.

### Exercise T — Source Checksums and the Denominator

A worker fails parsing an event and the dashboard shows no candidate row for that event.

**Solution:** The source input still belongs in the expected 48, reducing evaluator coverage; log **`EVALUATOR_ERROR`/`UNKNOWN`**, reconcile source IDs and checkpoints, and never synthesize a `PASS` for a missing evaluation.

### Exercise U — False-Positive Rate from the Fixture

The fixture has 19 candidate `VIOLATION`s and no reviewer gold labels.

**Solution:** The false-positive rate is **undetermined**. Never report `0/19` or `19/19`; independent adjudication over reviewed samples with explicit evidence and denominator is required.

### Exercise V — Why Candidate PASS Must Also Be Sampled

If you only review the 19 flagged records, can you measure how many violations the rule missed?

**Solution:** **No.** You must sample candidate `PASS` records against independent truth to measure false negatives, especially in low-volume cohorts or under source drift.

### Exercise W — PENDING Sources Before Promotion

There are 4 `UNKNOWN_NOT_FINAL` records among 48 inputs.

**Solution:** Under a sample gate requiring 100% finality, promotion must return **`STOP_NOT_FINAL_OR_INCOMPLETE`** even before examining the `19/36` finding rate. `CANARY`/`ENFORCE` batches are simulation only and lack approval.

### Exercise X — Does Rolling Back the New Rule Disable Legacy Gates?

During an emergency rollback, `E010`/`E045` were blocked by legacy.

**Solution:** **No.** The kill switch disables only the **new rule's** side effects. Legacy gates remain active and source states remain audited.

### Exercise Y — Records Wrongly Blocked After Rollback

A canary record is confirmed as a false block caused by a missing exception in the reference table.

**Solution:** Reverting config to `SHADOW` only halts new blocks; already-blocked records require **authorized review, release, and idempotent replay**—never automatically publish all quarantined data.

### Exercise Z — Should SHA/HMAC Assignment Key on Delivery or Business Identity?

A physical delivery retry changes `source_event_id` while representing the same business order.

**Solution:** To keep treatment stable at the business level, hash **`canonical business entity key + seed version`**, not random per delivery, so an order never flips between treatment and control across retries. Record the unit of assignment in config.

### Exercise AA — What Goes Wrong When Comparing Treatment/Control Post-Publication?

The treatment group blocked 3 records while the control group published all records.

**Solution:** Comparing counts/rates on **published-only** data introduces selection bias. Compare over the **pre-routing source population**, keeping every treatment/control outcome including blocked and held records.

### Exercise AB — Shadow Observer Bottlenecking Source Ingress

A slow optional diagnostic sample writer fills an unbounded queue and stalls source ingestion.

**Solution:** This **violates the non-intrusive shadow goal**, even though the router never emitted `BLOCK_NEW_RULE`. Isolate budgets/queues, bound retries, decouple paths, and alert on failures without silently dropping the essential audit ledger.

### Exercise AC — Revoked Waiver Still Sent by Producer

Waiver `APP-003` was revoked prior to `E035`'s `event_date`, yet the producer still sends that code.

**Solution:** Candidate cannot become `EXEMPT_APPROVED`; return **`INVALID_WAIVER`** or a contract policy error. Within active scope, route to `HOLD`/`REVIEW`; config/waiver changes must remain versioned and audited.

### Exercise AD — When Is Production ENFORCE Truly Allowed?

`B01`/`B02` show 9 candidate `VIOLATION`s; source references are not fully `FINAL`, false positives are unreviewed, and comparable coverage across the fixture is 75%.

**Solution:** **Not eligible yet.** Source/reference completeness, independent adjudication, representative observation windows, SLO/budget tests, sign-offs, rollback drills, and scoped canary trials are all required first. `B03`/`B04` are *router rehearsals*, not promotion evidence.

## 22. Golden Tests G01–G50 and Per-Event Verification Queries

### 22.1. G01–G48 Matrix: Status and Action Are Distinct Columns

Every test requires **both candidate status and applied action to match**. Checking only aggregate totals lets bugs swap actions between two events while keeping sums equal. The table is fixed by the fixture and rule contract; cross-check against both PostgreSQL and Java.

| ID | Event / batch / tier | Candidate expected | Applied action expected |
|---|---|---|---|
| G01 | E001 / B01 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G02 | E002 / B01 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G03 | E003 / B01 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G04 | E004 / B01 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G05 | E005 / B01 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G06 | E006 / B01 / VIP | `VIOLATION` | `PUBLISH_BASELINE` |
| G07 | E007 / B01 / VIP | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G08 | E008 / B01 / VIP | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| G09 | E009 / B01 / PARTNER | `PASS` | `PUBLISH_BASELINE` |
| G10 | E010 / B01 / PARTNER | `VIOLATION` | `BLOCK_LEGACY` |
| G11 | E011 / B01 / PARTNER | `INVALID_DECIMAL` | `PUBLISH_BASELINE` |
| G12 | E012 / B01 / PARTNER | `VIOLATION` | `PUBLISH_BASELINE` |
| G13 | E013 / B02 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G14 | E014 / B02 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G15 | E015 / B02 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G16 | E016 / B02 / STANDARD | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| G17 | E017 / B02 / VIP | `VIOLATION` | `PUBLISH_BASELINE` |
| G18 | E018 / B02 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G19 | E019 / B02 / VIP | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G20 | E020 / B02 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G21 | E021 / B02 / PARTNER | `VIOLATION` | `PUBLISH_BASELINE` |
| G22 | E022 / B02 / PARTNER | `PASS` | `PUBLISH_BASELINE` |
| G23 | E023 / B02 / PARTNER | `INVALID_RANGE` | `PUBLISH_BASELINE` |
| G24 | E024 / B02 / PARTNER | `VIOLATION` | `PUBLISH_BASELINE` |
| G25 | E025 / B03 / STANDARD | `VIOLATION` | `BLOCK_NEW_RULE` |
| G26 | E026 / B03 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G27 | E027 / B03 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G28 | E028 / B03 / STANDARD | `VIOLATION` | `PUBLISH_BASELINE` |
| G29 | E029 / B03 / VIP | `VIOLATION` | `BLOCK_NEW_RULE` |
| G30 | E030 / B03 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G31 | E031 / B03 / VIP | `VIOLATION` | `PUBLISH_BASELINE` |
| G32 | E032 / B03 / VIP | `INVALID_SCALE` | `PUBLISH_BASELINE` |
| G33 | E033 / B03 / PARTNER | `VIOLATION` | `BLOCK_NEW_RULE` |
| G34 | E034 / B03 / PARTNER | `PASS` | `PUBLISH_BASELINE` |
| G35 | E035 / B03 / PARTNER | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G36 | E036 / B03 / PARTNER | `UNKNOWN_NOT_FINAL` | `PUBLISH_BASELINE` |
| G37 | E037 / B04 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G38 | E038 / B04 / STANDARD | `VIOLATION` | `BLOCK_NEW_RULE` |
| G39 | E039 / B04 / STANDARD | `PASS` | `PUBLISH_BASELINE` |
| G40 | E040 / B04 / STANDARD | `VIOLATION` | `BLOCK_NEW_RULE` |
| G41 | E041 / B04 / VIP | `PASS` | `PUBLISH_BASELINE` |
| G42 | E042 / B04 / VIP | `VIOLATION` | `BLOCK_NEW_RULE` |
| G43 | E043 / B04 / VIP | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G44 | E044 / B04 / VIP | `UNKNOWN_NOT_FINAL` | `HOLD_NEW_RULE_REVIEW` |
| G45 | E045 / B04 / PARTNER | `PASS` | `BLOCK_LEGACY` |
| G46 | E046 / B04 / PARTNER | `VIOLATION` | `BLOCK_NEW_RULE` |
| G47 | E047 / B04 / PARTNER | `EXEMPT_APPROVED` | `PUBLISH_BASELINE` |
| G48 | E048 / B04 / PARTNER | `VIOLATION` | `BLOCK_NEW_RULE` |
| G49 | Total source/status/action | **48 input; PASS 17, VIOLATION 19, EXEMPT 5, PENDING 4, INVALID 3** | **PUBLISH 37, LEGACY 2, NEWBLOCK 8, HOLD 1** |
| G50 | Promotion readiness | **36/48 comparable; 19/36 finding; 4 PENDING; no reviewer truth** | **STOP, not approved; B03/B04 rehearsal only** |

### 22.2. SQL Expected-Values Regression Across All 48 Event IDs

~~~sql
WITH expected (
    event_id,expected_status,expected_action
) AS (
 VALUES
    ('E001', 'PASS', 'PUBLISH_BASELINE'),
    ('E002', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E003', 'PASS', 'PUBLISH_BASELINE'),
    ('E004', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E005', 'PASS', 'PUBLISH_BASELINE'),
    ('E006', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E007', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E008', 'UNKNOWN_NOT_FINAL', 'PUBLISH_BASELINE'),
    ('E009', 'PASS', 'PUBLISH_BASELINE'),
    ('E010', 'VIOLATION', 'BLOCK_LEGACY'),
    ('E011', 'INVALID_DECIMAL', 'PUBLISH_BASELINE'),
    ('E012', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E013', 'PASS', 'PUBLISH_BASELINE'),
    ('E014', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E015', 'PASS', 'PUBLISH_BASELINE'),
    ('E016', 'UNKNOWN_NOT_FINAL', 'PUBLISH_BASELINE'),
    ('E017', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E018', 'PASS', 'PUBLISH_BASELINE'),
    ('E019', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E020', 'PASS', 'PUBLISH_BASELINE'),
    ('E021', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E022', 'PASS', 'PUBLISH_BASELINE'),
    ('E023', 'INVALID_RANGE', 'PUBLISH_BASELINE'),
    ('E024', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E025', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E026', 'PASS', 'PUBLISH_BASELINE'),
    ('E027', 'PASS', 'PUBLISH_BASELINE'),
    ('E028', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E029', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E030', 'PASS', 'PUBLISH_BASELINE'),
    ('E031', 'VIOLATION', 'PUBLISH_BASELINE'),
    ('E032', 'INVALID_SCALE', 'PUBLISH_BASELINE'),
    ('E033', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E034', 'PASS', 'PUBLISH_BASELINE'),
    ('E035', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E036', 'UNKNOWN_NOT_FINAL', 'PUBLISH_BASELINE'),
    ('E037', 'PASS', 'PUBLISH_BASELINE'),
    ('E038', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E039', 'PASS', 'PUBLISH_BASELINE'),
    ('E040', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E041', 'PASS', 'PUBLISH_BASELINE'),
    ('E042', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E043', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E044', 'UNKNOWN_NOT_FINAL', 'HOLD_NEW_RULE_REVIEW'),
    ('E045', 'PASS', 'BLOCK_LEGACY'),
    ('E046', 'VIOLATION', 'BLOCK_NEW_RULE'),
    ('E047', 'EXEMPT_APPROVED', 'PUBLISH_BASELINE'),
    ('E048', 'VIOLATION', 'BLOCK_NEW_RULE')
)
SELECT
    e.event_id,
    e.expected_status,a.candidate_status AS actual_status,
    e.expected_action,a.applied_action AS actual_action
FROM expected AS e
LEFT JOIN dq_rollout_actions AS a
  ON a.event_id=e.event_id
WHERE a.event_id IS NULL
   OR a.candidate_status
        IS DISTINCT FROM e.expected_status
   OR a.applied_action
        IS DISTINCT FROM e.expected_action
ORDER BY e.event_id;
~~~

Expected **0 rows**. On any mismatch, inspect the source fixture, baseline legacy state, reference finality, waiver catalog, candidate precedence, canary bucket/mode, and action config version. Never adjust the expected matrix to match buggy output just to make tests green.

### 22.3. Supplementary SQL Checking for Unexpected Keys Outside the Expected Population

~~~sql
WITH expected(event_id) AS (
 VALUES
    ('E001'),
    ('E002'),
    ('E003'),
    ('E004'),
    ('E005'),
    ('E006'),
    ('E007'),
    ('E008'),
    ('E009'),
    ('E010'),
    ('E011'),
    ('E012'),
    ('E013'),
    ('E014'),
    ('E015'),
    ('E016'),
    ('E017'),
    ('E018'),
    ('E019'),
    ('E020'),
    ('E021'),
    ('E022'),
    ('E023'),
    ('E024'),
    ('E025'),
    ('E026'),
    ('E027'),
    ('E028'),
    ('E029'),
    ('E030'),
    ('E031'),
    ('E032'),
    ('E033'),
    ('E034'),
    ('E035'),
    ('E036'),
    ('E037'),
    ('E038'),
    ('E039'),
    ('E040'),
    ('E041'),
    ('E042'),
    ('E043'),
    ('E044'),
    ('E045'),
    ('E046'),
    ('E047'),
    ('E048')
)
SELECT a.event_id
FROM dq_rollout_actions AS a
WHERE NOT EXISTS (
  SELECT 1 FROM expected AS e
  WHERE e.event_id=a.event_id
)
ORDER BY a.event_id;
~~~

Expected **0 rows**. Combine this query with the missing-ID check in section 22.2 to catch extra source rows lacking contract tests.

### 22.4. Critical Negative Regressions

| Test Condition | Expected Action/Meaning |
|---|---|
| Candidate `VIOLATION` in `SHADOW` + legacy OK | `PUBLISH_BASELINE`; finding preserved |
| Candidate `VIOLATION` in `SHADOW` + legacy fail | `BLOCK_LEGACY`, not new block |
| Candidate `VIOLATION` `CANARY` bucket `0`/`1` | `BLOCK_NEW_RULE` |
| Candidate `VIOLATION` `CANARY` bucket `>= 2` | `PUBLISH_BASELINE` |
| Candidate `PASS` `CANARY` bucket `0`/`1` | `PUBLISH_BASELINE` |
| `PENDING` reference `CANARY` bucket `0` | `HOLD_NEW_RULE_REVIEW` |
| `PENDING` reference `CANARY` bucket `>= 2` | `PUBLISH_BASELINE` |
| `PENDING` reference `ENFORCE` | `HOLD_NEW_RULE_REVIEW` |
| `APPROVED` waiver matching event/version/date | `EXEMPT_APPROVED` |
| `APP-001` reused by `E999` | `INVALID_WAIVER`, active mode `HOLD` |
| `REVOKED`/expired waiver | `INVALID_WAIVER`, no self-exemption |
| Unknown tier | `UNKNOWN_TIER`, not `PASS` |
| Missing discount `NULL` | `MISSING_DISCOUNT` |
| Raw `oops` | `INVALID_DECIMAL` |
| Raw `-1.00` | `INVALID_RANGE` |
| Raw `30.001` | `INVALID_SCALE`, not rounded |
| Discount equals cap | `PASS` (inclusive) |
| Discount `0.01` over cap | `VIOLATION` |
| Unknown rollout mode | Reject trusted config, do not publish |
| Invalid bucket outside `0..9` | Reject trusted config, do not fall back |
| Source replay same event/revision | Single idempotent outcome/action |
| Same event ID conflicting payload | Conflict `HOLD`, immutable evidence |
| New rule disabled after rollback | Legacy gate unchanged |
| Shadow evaluator OOM | `ERROR_EVALUATING` and coverage gap |
| Shadow diagnostics writer timeout | No new-rule block through baseline path |
| Candidate outputs missing despite source manifest | Source/eval reconciliation `FAIL` |
| Canary exposure config 20%, actual sample 50% | Actual exposure displayed; never claim 20% traffic |
| Reference snapshot changed between comparison runs | Versioned re-evaluation, no silent overwrite |
| No independent review labels | False-positive rate `NOT_ASSESSED`/`NULL` |
| Hard promotion gate fails | `CANARY`/`ENFORCE` not enabled on live data |
| Release held data without steward approval | Reject unauthorized action |

**`G49`/`G50` verify conservation and governance**—merely passing `G01–G48` does not authorize deployment. When moving to real sources, add tests for volume, skew, late records, weekend cycles, and high-risk cohorts.

## 23. Operational Runbooks for On-Call and Data Owners

### 23.1. When Shadow Suddenly Finds Many Violations

1. Open an incident with rule ID/version, dataset, population/window, and severity.
2. Check input/manifest completeness and evaluator coverage.
3. Verify reference catalog `FINAL` status, waiver validity, source event time, and processing time.
4. Check tier/tenant/source policies, actual discount scale, and schema version.
5. Compare candidate `PASS`/`VIOLATION`/`UNKNOWN`/`INVALID`/`EXEMPT` counts across cohorts.
6. Reconcile the legacy gate against candidate results to avoid misattributing legacy blocks as new blocks.
7. Pull redacted samples and perform independent review of business records with full evidence.
8. Verify reason precedence and treatment/control parity if `CANARY` is running.
9. Measure confirmed false positives/false negatives and confidence bounds for the reviewed set.
10. Run SQL/Java golden and differential tests over the same source snapshot.
11. If the policy is wrong, propose a new version; never mutate thresholds directly on live enforced production.
12. If the source is wrong, route to the producer/reference owner; never silently rewrite source values.
13. If the evaluator failed, record `ERROR_EVALUATING` rather than faking `PASS`.
14. Log business impact, corrective action, next review cutoff, owner, and status.
15. Reopen promotion discussion only when all release gates have evidence, sign-offs, and a rollback drill.

### 23.2. When CANARY/ENFORCE Triggers Confirmed False Blocks

1. On-call receives the confirmed false-block signal and assigns severity and evidence.
2. Halt/pause exposure expansion; if critical, activate the authorized kill switch.
3. Revert **only the new-rule action router** to `SHADOW`, leaving legacy controls intact.
4. Verify config propagation and source offset/checkpoint boundaries.
5. Freeze blocked/held inventory without deleting audit records.
6. Partition affected items into confirmed true vs confirmed false vs unknown.
7. Authorized reviewers approve release per eligible group; never bulk-release unverified rows.
8. Reprocess idempotently using source identity + revision, recording downstream restatements if required.
9. Reconcile pre- and post-recovery counts and monetary amounts.
10. Root-cause the rule/waiver/reference/source schema bug and build a corrected version.
11. Run stress, golden, and holdout tests on the revised policy.
12. Collect sufficient shadow observation evidence rather than jumping straight back to `ENFORCE`.
13. Close the incident only after sign-off and confirming no records stay held indefinitely.
14. Write a retrospective covering missed guardrails and rollback automation improvements.
15. Update runbooks, alerts, and owners, covering newly discovered cohorts.

### 23.3. Ownership Assignment by Root Cause

| Symptom | Primary Owner | Coordinating Team |
|---|---|---|
| Tier cap threshold incorrect | Business rule owner | Data steward/analytics |
| Waiver missing/expired/revoked | Waiver approval owner | Campaign/compliance |
| Reference `PENDING`/late | Source/manifest owner | Platform/SRE |
| Parser scale error | Producer/schema owner | Data engineering |
| Shadow slows ingestion | Platform/SRE | DQ implementation owner |
| Canary exposure skewed | Rollout coordinator owner | Data science/business |
| Confirmed false block | Incident commander + business owner | Steward/SRE |
| Event replay causes double block | Sink/checkpoint owner | Source producer |
| Non-representative review sample | Quality governance/review owner | Analytics |
| `UNKNOWN` displayed as `PASS` | Monitoring/metrics owner | DQ rule author |
| Blocked data remains unrecovered | Consumer/data product owner | SRE/steward |

### 23.4. Definition of Done for Closing a Change

- Promotion/rollback decision records approver identity, scope, timestamp, and version.
- Source event population and action outcomes reconcile completely.
- Differences between candidate statuses and actual actions are fully explained by mode, legacy, and waivers.
- Every high-severity incident has a clear owner and status; zero unresolved false blocks remain.
- Reference finality, evaluator coverage, source lag, latency, and writer reliability meet applicable gates.
- Held/blocked data has been triaged—not merely a successful config switch.
- Dashboards preserve pass/fail/unknown counts and accurate denominators.
- Any risk acceptance is documented per policy rather than verbal remarks.
- Monitoring, alerts, aftercare, and downstream communications are confirmed.
- Rule review cadence upon data drift or source changes is locked in.

## 24. Anti-Patterns and Readiness Checklist

### 24.1. Mistakes to Avoid

| Anti-Pattern | Consequence | Remedy |
|---|---|---|
| Enabling `BLOCK` right after unit tests | False blocks across production cohorts | Shadow + review + canary |
| Writing `if (violation) block()` inside evaluator | Side effects inside `SHADOW` | Pure evaluator + authorized router |
| Letting `SHADOW` delay publish on `UNKNOWN` | Hidden hard gate | Preserve baseline action |
| Turning off legacy validation when starting `SHADOW` | Loss of existing protection | Keep legacy gates |
| Counting `BLOCK_LEGACY` as `BLOCK_NEW_RULE` | Misattributed risk impact | Separate reason + action |
| Counting only actual new blocks as violations | Drops shadow/control findings | Mode-independent candidate SLI |
| Storing only error samples | Numerator shrinks under sampling quota | Count all findings + durable ledger |
| Filtering `WHERE discount > cap` dropping `NULL`/`PENDING` | Artificial coverage | One disposition per source key |
| Coercing `NULL` reference to discount `0` | Hides source incompleteness | `UNKNOWN_NOT_FINAL` |
| Rounding scale-invalid decimal raw text to valid | False `PASS` | Strict lexical/scale validation |
| Producer self-asserting `waiver=true` | Input bypasses rule | Verified scope-bound catalog |
| Waivers without expiry or revocation | Perpetual exemptions | Policy approval/version/TTL |
| Using client-supplied buckets | Canary trivially manipulated | Trusted stable assignment |
| Reporting 20% traffic because `bucket < 2/10` | Misstates observed exposure | Count actual exposed identities |
| Random bucket per physical retry | Same order lands in both treatment and control | Stable business identity |
| Evaluating impact on published-only tables | Selection bias | Pre-routing denominators |
| Calling "legacy pass / new fail" a false positive | Lacks ground truth | Independent adjudication |
| Reviewing only flagged examples | Fails to measure false negatives | Sample `PASS` too |
| No minimum sample or statistical power | Premature promotion | Confidence and coverage gates |
| Observing for only a few minutes | Misses weekend/batch drift | Representative windows |
| Treating `PENDING` reference runs as `PASS` | False confidence | Finality gate |
| Mixing policy/source/config versions | Irreproducible decisions | Immutable versions |
| Lowering thresholds directly to drop finding rate | Masks business issues | Change approval + versioned re-run |
| Continuing canary despite confirmed false blocks | Ongoing business harm | Stop/rollback trigger |
| Kill switch disabling legacy gates too | Drops existing protections | Scope rollback strictly to new rule |
| Auto-publishing all quarantined data after rollback | Leaks true violations | Authorized individual review |
| Missing idempotency during release/replay | Double publishing/charging | Event/revision action key |
| Unbounded shadow diagnostic queue | OOM/ingestion slowdown | Isolate, cap, backpressure |
| Evidence sink fails while dashboard shows zero findings | False `PASS` | `ERROR_EVALUATING` and reconciliation |
| Using `event_id`/raw payload as metric labels | PII leak / cardinality explosion | Finite labels, secure pointer |
| Ignoring affected amounts at proper grain | Wrong financial impact | Source measures + currency + snapshot |
| No on-call/owner for `HOLD` queues | Growing backlog | SLAs, triage, alerts |
| Treating `B03`/`B04` rehearsal as approved release | Governance breach | Explicitly not production promotion |

### 24.2. Technical Checklist

- [ ] Data contracts for source, tier, discount scale, and waivers are properly versioned.
- [ ] Rule ID/version and source/reference snapshot/cutoff are defined.
- [ ] Source grain defines logical event + revision; retries never double-count.
- [ ] Existing legacy gates continue running across `OFF`/`SHADOW`/`CANARY`/`ENFORCE`.
- [ ] Candidate evaluator is a pure function with zero block/publish API calls.
- [ ] `SHADOW` introduces no blocking, holding, or source mutation.
- [ ] `SHADOW` resource failures never stall the critical baseline path.
- [ ] Every candidate input receives a disposition or `EVALUATOR_ERROR`.
- [ ] Output completeness is reconciled against source manifests without dropping `PENDING`/`INVALID`.
- [ ] Approved waivers validate event ID, rule version, as-of date, actor, and state.
- [ ] Invalid/unknown waivers never grant self-exemption.
- [ ] Rule tier caps come from an authoritative, versioned, approved source.
- [ ] Source discount parsing uses strict decimal validation and never rounds malformed inputs.
- [ ] Comparable/invalid/pending/exempt numerators and denominators remain separate.
- [ ] Candidate status and actual action are recorded in distinct columns.
- [ ] `would-block`/counterfactual flags trigger no side effects.
- [ ] Canary unit/seed/cutoff are versioned and issued by a trusted coordinator.
- [ ] Actual exposure is monitored rather than relying on target bucket fractions.
- [ ] Independent reviewers adjudicate true/false flags with cohort stratification.
- [ ] `PASS` records are sampled to measure false negatives.
- [ ] Promotion gates cover completeness, finality, FP rate, latency/SLO, and approvers.
- [ ] Config mode/scope carries signatures and audit logs, never self-issued by producers.
- [ ] On-call holds a kill switch scoped exclusively to the new rule.
- [ ] Rollback propagation and acknowledgments are tested in representative environments.
- [ ] Blocked/held inventory has owners and authorized release procedures.
- [ ] Release/replay is idempotent and avoids recounting transactions/payments.
- [ ] Essential evidence ledger and checkpoints preserve consistency.
- [ ] Diagnostic sampling enforces quotas and privacy/redaction TTLs.
- [ ] Alerts specify severities, action runbooks, and escalation contacts.
- [ ] Late sources/references have hold and re-evaluation policies.
- [ ] SQL fixtures and Java `Event` rows share identical 48 source identities.
- [ ] Golden tests `G01–G50` and all 30 exercises `A–AD` are reconciled.
- [ ] Total output actions equal `37+2+8+1=48` with zero lost rows.
- [ ] Shadow batches `B01`/`B02` generate zero new blocks or holds.
- [ ] Canary batch `B03` actual exposure is `6/12`, not misreported as `20%` of traffic.
- [ ] Candidate totals are `PASS 17, VIOLATION 19, EXEMPT 5, PENDING 4, INVALID 3`.
- [ ] Comparable `36/48`, violation `19/36`, incremental full would-block `18`.
- [ ] Pending/invalid items are never treated as confirmed business violations.
- [ ] `B03`/`B04` remain rehearsal only because promotion gates do not pass.
- [ ] STEP 6 Content QA and live runtime testing are executed in a separate phase.

## 25. Summary

1. **Rolling out a new rule is far more than writing an `IF` condition.** It demands proper business context, scope, versioning, finality, evidence, ownership, and rollback.
2. **SHADOW is observation with zero new-rule side effects.** Whenever `legacy_ok=true`, regardless of whether the evaluator returns `VIOLATION`, `UNKNOWN`, or `INVALID`, baseline actions proceed; existing legacy gates still retain blocking authority.
3. **Candidate status differs from applied action.** Across the 48-event fixture there are 19 candidate violations, yet only 8 new-rule blocks occur in the rehearsal; never conflate findings, counterfactual `would-block`, and applied blocks.
4. **Compute denominators and sources accurately.** There are `17 PASS + 19 VIOLATION = 36` comparable out of 48, alongside 5 exemptions, 4 pending, and 3 invalid. Coverage of 75% is insufficient evidence for promotion.
5. **Counterfactual estimates must be baseline-aware.** The rule raises 19 `VIOLATION`s, but `E010` is already blocked by legacy; incremental full-enforcement impact is 18, not 19.
6. **Actual canary exposure must be measured.** Buckets `0`/`1` out of 10 represent 20% of hash space, yet `B03` exposes `6/12` events (50%); never misreport the two fractions as identical.
7. **False-positive rates require independent review.** A high finding rate is an investigation signal, not proof the rule is broken; without reviewer ground truth, the false-positive rate is `NOT_ASSESSED`, not zero.
8. **Exemptions and UNKNOWNs require authoritative sources.** Valid waivers bind tightly to event, rule, version, and as-of date; `PENDING` references remain indeterminate rather than failing or passing prematurely.
9. **Rollback is not wiping out all blocks.** Disable only the new rule's enforcement path, preserve legacy controls, and then triage and recover affected records with proper authorization, idempotency, and downstream reconciliation.
10. **B03/B04 are rehearsal exercises, not approved promotion history.** The fixture shows `PENDING` references and a `≈ 52.78%` finding rate; before blocking real traffic, fix source/rule issues, observe representatively, adjudicate false positives, verify SLOs, secure approvals, and drill rollback.
11. Governing **DATA_QUALITY** means simultaneously protecting **completeness, validity, accuracy, consistency, uniqueness, and timeliness**—using SQL and Java to measure, while relying on governance and evidence to decide when measurement earns the right to **block data**.
