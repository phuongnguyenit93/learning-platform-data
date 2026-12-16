# Comparing Scores Across Periods When Rule Sets Change

## Lesson Objectives

In the **DATA_QUALITY** module, organizations often aggregate data quality checks into a **quality score** to monitor tables, sources, and pipelines by day, week, or release. Scores help track trends, yet carry a major risk: **scores from two periods may not be directly comparable if the rule set, weights, thresholds, applicability scope, or missing-data handling changed**.

For example, on Dec 9 one rule set scores **90/100**, and on Dec 10 a new rule set takes effect and scores **82.5/100**. You cannot immediately claim data quality "dropped 7.5 points" in the sense that the data deteriorated correspondingly. Part of the difference may come from **adding a uniqueness check**, **tightening a timeliness threshold**, or **reallocating weights**. To understand what changed, you must control both **the data being scored** and **the measurement system**.

This lesson belongs to the **Quality Scoring** chapter, on the topic **"Comparing scores across periods when rule sets change."** Learners will practice **re-scoring the same snapshot under a fixed rule-set version** (*fixed-policy replay / bridge comparison*), build grain-accurate metrics, and design quality gates so composite scores never mask critical defects.

After this lesson, you will be able to:

1. Identify the prerequisites for two quality scores to be **comparable**: matching population, grain, eligibility, rule semantics, denominator, and observation time.
2. Separate **official scores under the effective policy** from **replayed scores for comparison**, without overwriting history.
3. Compute **observed score changes**, **rule-change impact on the base period**, and **cross-period movement under a fixed rule set**.
4. Distinguish **weight changes**, adding/removing rules, tightening thresholds, changing failure definitions, and changing `NOT_APPLICABLE` / `UNKNOWN` handling.
5. Use **PostgreSQL** and **Java 17+** to generate reproducible reports on scores, rule failures, quality gates, and policy impacts.
6. Design monitoring, policy approvals, replays, audits, and clear communication that never misleads consumers.

## 1. A Quality Score Is a Versioned Measurement

A **data quality scoring** system turns check outcomes into an indicator on a defined scale. For instance, four rules scored from 0 to 100:

| Rule | What It Checks | Weight v1 |
| --- | --- | ---: |
| **COMPLETENESS** | Mandatory customer key is present. | 40 |
| **VALIDITY** | Monetary amount is in a valid domain. | 30 |
| **REFERENCE** | Product code passed reference check. | 20 |
| **TIMELINESS** | Event arrived within 30 minutes of event time. | 10 |
| **Total** | | **100** |

For each record \(i\), let \(x_{ir}\in\{0,1\}\) be the **PASS/FAIL** outcome of rule \(r\), and \(w_r\) its weight:

\[
S_i^{(v)}=\sum_{r\in R_v}w_r^{(v)}x_{ir}^{(v)},
\quad\sum_{r\in R_v}w_r^{(v)}=100.
\]

The composite score for period \(t\) with \(N_t\) eligible scored records is:

\[
Q_{t,v}=\frac{\sum_{i\in E_t}S_i^{(v)}}{|E_t|}.
\]

Here:

- \(t\): business period, e.g., Dec 9.
- \(v\): rule set / weights / thresholds version.
- \(E_t\): set of eligible records **within the finalized snapshot**.
- \(S_i^{(v)}\): record score under rule set \(v\).
- \(Q_{t,v}\): dataset mean score under policy \(v\).

**This score is a conventional formula, not the probability that data is true.** For instance, \(Q=90\) does not mean 90% of real-world values are accurate or 90% of records pass quality gates. To report "90% of records PASS," measure **record-level gate pass rate** explicitly against the exact denominator.

### 1.1. Components That Must Be Versioned

| Component | Example | Effect on Comparisons |
| --- | --- | --- |
| `rule_set_version` | `v1`, `v2` | Which set of rules ran. |
| `rule_id / rule_logic_version` | `TIMELINESS@2` | Did the check function itself change? |
| `weight_points` | 40 → 25 | Changes contribution even with identical PASS rates. |
| `threshold / comparator` | 30 → 15 minutes | Same record can flip PASS to FAIL. |
| `applicability / eligibility` | Only `PAID` orders vs all orders | Comparison denominator shifts. |
| `severity / criticality` | WARN → BLOCK | Gate changes even if score stays flat. |
| `null / unknown policy` | NULL = FAIL vs HOLD | Changes both score and scorable counts. |
| `reference_snapshot` | Key/address catalog version | Identical raw records can yield new outcomes. |
| `source_snapshot / as_of` | Events received before fixed cutoff | Prevents future arrivals from leaking backward. |
| `scoring_aggregation` | Mean per row vs mean per source | Group weights and metric semantics shift. |
| `effective_from/to` | Business validity window | Identifies which result is **official**. |

**Storing only `score=82.5` without rule set, input snapshot, denominator, and source lineage is insufficient for explanation or audit.**

### 1.2. Composite Scores Can Mask Critical Defects

A record scoring **80 points** may still be **BLOCKed** if the 20 lost points come from **REFERENCE**, a non-negotiable rule; a record scoring 90 points that missed only **TIMELINESS** might just trigger **WARN**.

Therefore separate:

1. **Score:** Weighted summary indicator.
2. **Rule findings:** Reasons and PASS/FAIL/UNKNOWN evidence.
3. **Gate:** `PASS/WARN/HOLD/BLOCK` verdict per consumer obligations.
4. **Readiness:** Are all sources present, deadlines met, and outputs published?

**Never use `score >= 80` as a sufficient condition to publish** if any mandatory hard rule remains unmet.

## 2. When Are Two Cross-Period Scores Comparable?

A meaningful comparison must answer at least:

- Do both periods target the same data product and **consumer context**?
- Do both periods share the same **grain**—event, business record, customer snapshot?
- Do the scored sets cover all mandatory sources, tenants, and channels?
- Do they share **eligibility** definitions, statuses, timezones, and business dates?
- Are manifests complete with **proof** that both snapshots finalized?
- Are rule logic, weights, and PASS/FAIL/NOT_APPLICABLE rules identical?
- Are reference sources and normalizations on the same version or transparently re-evaluated?
- Are scores computed with the same aggregation formula and unknown handling?

If **any key condition is unclear**, subtracting two scores yields only a **numeric difference**, not proof that quality changed.

### 2.1. Types of Changes to Classify

| Change | Example | Risk |
| --- | --- | --- |
| **Add rule** | v2 adds uniqueness | New score applies a stricter yardstick. |
| **Drop rule** | Remove product key existence check | Score rises artificially because defects go undetected. |
| **Change weights** | Completeness 40 → 25 | Same error loses fewer points. |
| **Change threshold** | Timeliness ≤30 → ≤15 minutes | Same event flips PASS/FAIL. |
| **Change comparator** | `>` changed to `>=` | Boundary records classify differently. |
| **Change eligibility** | From `PAID` to all statuses | Denominator and scored population shift. |
| **Change NULL semantics** | `UNKNOWN` previously PASS, now HOLD | Metric reflects measurement changes too. |
| **Change reference join** | Current mapping to temporal as-of | Retroactive reference outcomes change. |
| **Change source coverage** | Add PARTNER feed to product | Cohort mix and defect likelihood shift. |
| **Change aggregation** | Mean per record to mean per feed | Two scores no longer mean the same thing. |

A **rule set version** should encompass both measurement semantics and gate policies. Editing a description without altering logic may be a documentation patch; changing result semantics requires **versioning, approval, impact analysis**, and testing.

## 3. Three Common Ways to Compare

### 3.1. Comparing Official Period Scores Directly: Convenient Yet Error-Prone

Suppose:

- Dec 09 under `v1`: **90.00**.
- Dec 10 under `v2`: **82.50**.

Displayed difference:

\[
Q_{10,v2}-Q_{09,v1}=82.50-90.00=-7.50\ \text{points}.
\]

The figure **−7.50 quality points** is arithmetically right, **yet conflates two changes**:

1. Data or collection differed across the two periods.
2. Measurement policy changed from v1 to v2.

**Never conclude the entire −7.50 represents data quality degradation** without a fixed-policy comparison.

### 3.2. Replaying the Base Period Under the New Rules (*Fixed-Policy Bridge*)

Keep Dec 09 inputs unchanged and also score them under **v2**:

- `Q_{09,v1}=90.00`: **official** Dec 09 score.
- `Q_{09,v2}=85.50`: **shadow replay** of Dec 09 under v2.
- `Q_{10,v2}=82.50`: **official** Dec 10 score.

Then:

\[
\underbrace{Q_{10,v2}-Q_{09,v1}}_{-7.50}
=
\underbrace{Q_{09,v2}-Q_{09,v1}}_{\text{rule change on base period}: -4.50}
+
\underbrace{Q_{10,v2}-Q_{09,v2}}_{\text{cross-period change under v2}: -3.00}.
\]

Permissible conclusions:

- **−4.50 points**: Dec 09's exact snapshot scores lower simply by switching from v1 to v2.
- **−3.00 points**: Difference **between two datasets evaluated under the same v2 rules**.
- **−7.50 points**: Cross-version official delta, which **should not** be used alone to describe data-quality trends.

**Important:** \(−3.00\) is the **measured change under a consistent rule set**, not automatic causal proof that business operations worsened. Population mix, source coverage, cohorts, reference updates, and late arrivals can still play a role.

### 3.3. There Is Another "Path"; Decomposition Is Not Inherently Unique

If instead you replay **Dec 10 under v1**:

- `Q_{09,v1}=90.00`.
- `Q_{10,v1}=90.00` (replay).
- `Q_{10,v2}=82.50`.

We get:

\[
Q_{10,v2}-Q_{09,v1}
=
(Q_{10,v1}-Q_{09,v1})
+
(Q_{10,v2}-Q_{10,v1})
=0.00+(-7.50).
\]

Both decompositions are **algebraically valid**, yet attribute change differently to "policy effect" vs "period effect" because **rules and data interact**.

Publish the chosen **bridge convention** explicitly. For fairer analysis, show **both paths**, average components under an approved convention, or apply appropriate statistical decomposition. **Never treat one number labeled "policy effect" as an absolute causal truth.**

~~~mermaid
flowchart TD
    A["12/09 under v1 — OFFICIAL: 90.00"] -->|"Rule change on 12/09: −4.50"| B["12/09 under v2 — SHADOW: 85.50"]
    B -->|"Both periods under v2: −3.00"| C["12/10 under v2 — OFFICIAL: 82.50"]
    A -->|"Both periods under v1: 0.00"| D["12/10 under v1 — SHADOW: 90.00"]
    D -->|"Rule change on 12/10: −7.50"| C
~~~

## 4. Choosing a Comparison Mode by Purpose

| Question | Appropriate Measurement | Requirement |
| --- | --- | --- |
| "What was each day's official score?" | `Q_{t,official_version}` | Tag version and mark break in series. |
| "How did data change holding v2 fixed?" | `Q_{t,v2}` across all periods | Re-evaluate on valid historical snapshots. |
| "How much stricter is the new policy on old data?" | `Q_{old,v2}-Q_{old,v1}` | Same raw/snapshot; sufficient features for v2. |
| "What is the policy impact on the new period?" | `Q_{new,v2}-Q_{new,v1}` | Run shadow v1 on the new period. |
| "With a high score, how many records are safe?" | `record_gate_pass_pct`, hard violations | Never infer from mean score. |
| "Did score change because sources dropped?" | Manifest coverage, expected counts, HOLD | Never score unarrived sources as 0 or PASS. |
| "Is a new rule better or just flagging more noise?" | Per-rule fail rate, review/false alarms, downstream evidence | Independent validation, rule versioning. |

**A single chart series** must mark policy-change dates clearly; better yet, plot **official scores** and **comparable replay series** as separate lines instead of connecting cross-policy points as if the yardstick stayed constant.

## 5. Scoring Must Not Hide UNKNOWN and NOT_APPLICABLE

### 5.1. Four Rule States to Persist Separately

| Status | Meaning | Illustrative Handling |
| --- | --- | --- |
| **PASS** | Sufficient evidence, satisfies rule logic. | Receives weight under binary scoring. |
| **FAIL** | Sufficient evidence, violates rule. | Receives 0 points for rule; attach severity. |
| **UNKNOWN** | Insufficient data or reference to conclude. | **HOLD**; whole record score may be NULL. |
| **NOT_APPLICABLE** | Per contract, rule does not apply to record. | Separate denominator/eligibility; never auto-FAIL. |

For instance, `refund_amount >= 0` may not apply to orders with no refund. If v1 excludes N/A from the denominator while v2 treats N/A = FAIL, scores can plunge **purely from changing N/A handling**.

Two pitfalls to avoid:

- **UNKNOWN → PASS:** Hides missing references or unarrived input fields.
- **UNKNOWN → FAIL:** Turns missing evidence into verified defects, lowering scores whenever data arrives slowly.

In the SQL fixture below, every field needed for rule evaluation has full evidence; `customer_key=NULL` is **evidence of a missing customer**, so **COMPLETENESS=FAIL**, not UNKNOWN. `product_fk_verified=false` is a failed referential check, not an unrun check.

### 5.2. When Rules Have Applicability Conditions

A common formula for records with conditional rules:

\[
S_i=100\cdot
\frac{\sum_{r\in A_i}w_rx_{ir}}
     {\sum_{r\in A_i}w_r},
\]

where \(A_i\) is the set of rules that are **applicable and resolved**, provided the weight sum is positive.

While useful, this **alters the score denominator per record**. If v2 adds a rule applying only to prepaid orders and a cohort has more prepaid orders, the overall score shifts via **applicability mix**, even if within-group pass rates stay flat.

Operational requirements:

1. Distinguish **NOT_APPLICABLE** from UNKNOWN.
2. Report `applicable_rule_count`, `applicable_weight`, `unknown_weight`, and `scorable_record_count`.
3. Define renormalization, thresholds, and score semantics explicitly per group.
4. Never silently include UNKNOWN records in `AVG(score)` denominators when unknowns fluctuate widely.
5. Enforce `HOLD` gates on mandatory unevaluated data.
6. Consider reporting a **common-core score over intersecting rules** when direct comparisons are mandatory.

In the hands-on exercise, every record runs against the **full rule set of each version**, so total weight in each version is **100**, isolating the variance analysis from N/A shifts.

### 5.3. Using a "Common-Core Score" With Clear Scope

Another option: retain only rules present with **identical semantics** in both v1 and v2, scored under fixed reference weights. This helps compare old–new trends when historical data lacks fields required by new rules.

However, if `TIMELINESS` tightened from 30 to 15 minutes, it **no longer shares semantics** despite keeping the same `rule_id`. Track **rule logic versions** to decide inclusion in the common core.

A common-core score measures **only the shared subset** and **does not represent the full new criteria**. Never advertise a common-core score as "the v2 score" when v2 added uniqueness.

## 6. PostgreSQL Hands-On: Two Periods, Two Rule Sets

All data and policies are **synthetic**; numbers below are not real enterprise SLAs. Execute in **PostgreSQL within a single session**, in order.

Context:

- Two periods: **2026-12-09** and **2026-12-10**, business date in `Asia/Ho_Chi_Minh`.
- Each period has **10 distinct event IDs** per finalized manifest.
- Shared `tenant=A`, `source=WEB`, `currency=VND`, grain **one order event**.
- One pair of events each day shares **the same `order_key`**: v2's uniqueness rule marks **both events FAIL**.
- Version `v1` effective prior to Dec 10; `v2` from Dec 10 00:00 Vietnam time.
- Scored by **`event_at`**, not replay time; each version's weights sum to 100.
- `BLOCK` decision triggered when **COMPLETENESS, VALIDITY, or REFERENCE** fail; v2 adds **UNIQUENESS** as a blocking rule; TIMELINESS emits `WARN`.
- All events and manifests arrived before the **observation snapshot 2026-12-11 09:00 Vietnam time**.

### 6.1. Creating the Raw Data Table With Check Evidence

~~~sql
CREATE TEMP TABLE dq_events (
    period_date date NOT NULL,
    event_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    order_key text NOT NULL,
    customer_key text,
    amount_vnd numeric(18,0),
    product_fk_verified boolean,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    PRIMARY KEY (period_date, event_id),
    CHECK (ingested_at >= event_at)
);

WITH seeds (
    period_date, event_id, order_key, customer_key,
    amount_vnd, product_fk_verified, lag_minutes
) AS (
    VALUES
        (DATE '2026-12-09','E09-001','ORD09-001','C101', 100000,true,  5),
        (DATE '2026-12-09','E09-002','ORD09-002','C102', 200000,true, 12),
        (DATE '2026-12-09','E09-003','ORD09-003','C103', 300000,true, 20),
        (DATE '2026-12-09','E09-004','ORD09-004','C104', 400000,true, 27),
        (DATE '2026-12-09','E09-005','ORD09-005','C105', 500000,true, 34),
        (DATE '2026-12-09','E09-006','ORD09-006',NULL,   600000,true, 12),
        (DATE '2026-12-09','E09-007','ORD09-007','C107',      0,true,  5),
        (DATE '2026-12-09','E09-008','ORD09-008','C108', 800000,false,14),
        (DATE '2026-12-09','E09-009','ORD09-009','C109', 900000,true, 10),
        (DATE '2026-12-09','E09-010','ORD09-009','C110',1000000,true, 10),

        (DATE '2026-12-10','E10-001','ORD10-001','C201', 100000,true,  8),
        (DATE '2026-12-10','E10-002','ORD10-002','C202', 200000,true, 12),
        (DATE '2026-12-10','E10-003','ORD10-003','C203', 300000,true, 17),
        (DATE '2026-12-10','E10-004','ORD10-004','C204', 400000,true, 26),
        (DATE '2026-12-10','E10-005','ORD10-005','C205', 500000,true, 39),
        (DATE '2026-12-10','E10-006','ORD10-006','C206', 600000,true, 10),
        (DATE '2026-12-10','E10-007','ORD10-007',NULL,   700000,true, 18),
        (DATE '2026-12-10','E10-008','ORD10-008','C208',      0,true, 25),
        (DATE '2026-12-10','E10-009','ORD10-009','C209', 900000,false,10),
        (DATE '2026-12-10','E10-010','ORD10-009','C210',1000000,true, 11)
)
INSERT INTO dq_events (
    period_date, event_id, tenant_id, source_system,
    order_key, customer_key, amount_vnd, product_fk_verified,
    event_at, ingested_at
)
SELECT
    s.period_date, s.event_id, 'A', 'WEB',
    s.order_key, s.customer_key, s.amount_vnd, s.product_fk_verified,
    (s.period_date::timestamp + INTERVAL '8 hours')
        AT TIME ZONE 'Asia/Ho_Chi_Minh',
    (
        (s.period_date::timestamp + INTERVAL '8 hours')
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) + s.lag_minutes * INTERVAL '1 minute'
FROM seeds s;
~~~

**Key assumption:** `product_fk_verified` is an evidenced referential check output from an independent upstream step: `true` means key existence verified, `false` means check failed. In production, "unchecked / registry unavailable" must be **UNKNOWN/HOLD**, never silently converted to `false`.

The raw table preserves `customer_key=NULL` and `amount_vnd=0` so rules can evaluate them; **never filter them out prior to computing denominators**.

### 6.2. Locking Manifests and Input Snapshots

~~~sql
CREATE TEMP TABLE dq_source_manifests (
    period_date date PRIMARY KEY,
    expected_unique_events integer NOT NULL
        CHECK (expected_unique_events >= 0),
    finalized_at timestamptz NOT NULL,
    manifest_version text NOT NULL
);

INSERT INTO dq_source_manifests VALUES
    (DATE '2026-12-09',10,
     TIMESTAMPTZ '2026-12-10 07:00+07','manifest-v1'),
    (DATE '2026-12-10',10,
     TIMESTAMPTZ '2026-12-11 07:00+07','manifest-v1');

-- Finalized as-of snapshot: exclude data arriving after this cutoff.
SELECT
    e.period_date,
    COUNT(*) AS raw_event_rows,
    COUNT(DISTINCT e.event_id) AS distinct_event_ids,
    m.expected_unique_events,
    m.manifest_version,
    CASE
        WHEN m.finalized_at
             > TIMESTAMPTZ '2026-12-11 09:00+07'
            THEN 'MANIFEST_NOT_VISIBLE_AS_OF'
        WHEN COUNT(DISTINCT e.event_id) = m.expected_unique_events
         AND COUNT(*) = COUNT(DISTINCT e.event_id)
            THEN 'COMPLETE_FOR_FIXTURE'
        ELSE 'COUNT_NOT_RECONCILED'
    END AS snapshot_state
FROM dq_events e
JOIN dq_source_manifests m
  ON m.period_date = e.period_date
WHERE e.ingested_at
      <= TIMESTAMPTZ '2026-12-11 09:00+07'
GROUP BY
    e.period_date, m.expected_unique_events,
    m.manifest_version, m.finalized_at
ORDER BY e.period_date;
~~~

Result: **both periods show 10 raw event rows / 10 distinct event IDs / expected=10**, status `COMPLETE_FOR_FIXTURE`.

In production, **start from the mandatory partition/manifest list** and `LEFT JOIN` received rows so a period with **0 events** does not vanish. This concise fixture query benefits from both periods existing and primary keys ensuring unique event IDs; it **does not replace** source-finalization checks, row counts/retractions, manifest integrity, or late-event controls in real systems.

### 6.3. Controlled Policy Versions and Rule Weights

~~~sql
CREATE TEMP TABLE dq_rule_sets (
    rule_set_version text PRIMARY KEY,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    approved_at timestamptz NOT NULL,
    change_ref text NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO dq_rule_sets VALUES
    ('v1','2026-12-01 00:00+07','2026-12-10 00:00+07',
     '2026-11-30 15:00+07','DQ-POLICY-101'),
    ('v2','2026-12-10 00:00+07',NULL,
     '2026-12-09 17:00+07','DQ-POLICY-102');

CREATE TEMP TABLE dq_rule_weights (
    rule_set_version text NOT NULL
        REFERENCES dq_rule_sets(rule_set_version),
    rule_id text NOT NULL CHECK (
        rule_id IN (
            'COMPLETENESS','VALIDITY','REFERENCE',
            'TIMELINESS','UNIQUENESS'
        )
    ),
    weight_points numeric(8,2) NOT NULL
        CHECK (weight_points > 0),
    max_lag_minutes integer,
    is_blocking boolean NOT NULL,
    PRIMARY KEY (rule_set_version, rule_id),
    CHECK (
        (rule_id = 'TIMELINESS'
         AND max_lag_minutes IS NOT NULL
         AND max_lag_minutes >= 0)
        OR
        (rule_id <> 'TIMELINESS' AND max_lag_minutes IS NULL)
    )
);

INSERT INTO dq_rule_weights VALUES
    ('v1','COMPLETENESS',40,NULL,true),
    ('v1','VALIDITY',    30,NULL,true),
    ('v1','REFERENCE',   20,NULL,true),
    ('v1','TIMELINESS',  10,  30,false),

    ('v2','COMPLETENESS',25,NULL,true),
    ('v2','VALIDITY',    25,NULL,true),
    ('v2','REFERENCE',   20,NULL,true),
    ('v2','TIMELINESS',  15,  15,false),
    ('v2','UNIQUENESS',  15,NULL,true);

-- Configuration requires weights to sum to exactly 100.
SELECT
    rule_set_version,
    COUNT(*) AS enabled_rules,
    SUM(weight_points) AS total_weight,
    CASE
        WHEN SUM(weight_points) = 100
            THEN 'CONFIG_PASS'
        ELSE 'CONFIG_BLOCK'
    END AS config_state
FROM dq_rule_weights
GROUP BY rule_set_version
ORDER BY rule_set_version;
~~~

Result: `v1 = 4 rules / 100 points` and `v2 = 5 rules / 100 points`.

**Do not check only the sum of 100:** production must also verify mandatory rule inventories, code/rule logic versions, threshold parameters, effective intervals, scopes, approval authority, policy overlaps, and reference completeness. A config missing a rule while stretching remaining weights to 100 **is not valid**.

### 6.4. Building Reusable Features for Replay

~~~sql
CREATE TEMP VIEW dq_event_features AS
SELECT
    e.*,
    COUNT(*) OVER (
        PARTITION BY e.period_date, e.tenant_id, e.order_key
    ) AS order_key_instances,
    EXTRACT(
        EPOCH FROM (e.ingested_at - e.event_at)
    ) / 60.0 AS latency_minutes
FROM dq_events e;

SELECT
    period_date,
    COUNT(*) AS event_count,
    COUNT(*) FILTER (WHERE order_key_instances > 1)
        AS events_with_duplicate_order_key,
    COUNT(*) FILTER (
        WHERE customer_key IS NULL
           OR BTRIM(customer_key) = ''
    ) AS incomplete_customer_events,
    COUNT(*) FILTER (WHERE amount_vnd <= 0)
        AS invalid_amount_events,
    COUNT(*) FILTER (WHERE product_fk_verified IS FALSE)
        AS invalid_product_reference_events
FROM dq_event_features
GROUP BY period_date
ORDER BY period_date;
~~~

Each day has **10 events**, **2 events sharing an `order_key`**, **1 missing `customer_key`**, **1 invalid amount**, and **1 failed product FK**. The uniqueness rule checks **per-day, per-tenant business key**, not `event_id`; two different event IDs sharing one order key are two **candidate violations** in this fixture.

In production, establish **grain and state** before calling duplicates: one order may legitimately emit multiple CDC events. This lesson assumes each event represents one unique active order in the snapshot; otherwise, select the current event version per contract before checking uniqueness.

### 6.5. Evaluating Every Event Under Both v1 and v2

The `CASE` branches below are **controlled implementations of the five known rule IDs**, never executing dynamic SQL fetched from config tables. That is safer and easier to test than storing raw SQL strings in metadata and concatenating them.

~~~sql
CREATE TEMP VIEW dq_rule_outcomes AS
SELECT
    f.period_date,
    f.event_id,
    f.tenant_id,
    f.source_system,
    f.event_at,
    w.rule_set_version,
    w.rule_id,
    w.weight_points,
    w.is_blocking,
    w.max_lag_minutes,
    CASE w.rule_id
        WHEN 'COMPLETENESS' THEN
            NULLIF(BTRIM(f.customer_key), '') IS NOT NULL
        WHEN 'VALIDITY' THEN
            f.amount_vnd > 0
        WHEN 'REFERENCE' THEN
            f.product_fk_verified
        WHEN 'TIMELINESS' THEN
            f.latency_minutes >= 0
            AND f.latency_minutes <= w.max_lag_minutes
        WHEN 'UNIQUENESS' THEN
            f.order_key_instances = 1
        ELSE NULL
    END AS rule_pass
FROM dq_event_features f
CROSS JOIN dq_rule_weights w;
~~~

Each event is evaluated against:

- **v1:** 4 rules, timeliness `<= 30 minutes`, **no uniqueness**.
- **v2:** 5 rules, timeliness `<= 15 minutes`, with **uniqueness**.

Never treat v2's rule absence in v1 as **v1 FAILing uniqueness**. That is a **policy difference**, not a defect known under v1.

### 6.6. Aggregating Record Scores and Independent Gates

~~~sql
CREATE TEMP VIEW dq_scored_events AS
WITH grouped AS (
    SELECT
        period_date,
        event_id,
        rule_set_version,
        COUNT(*) AS evaluated_rule_count,
        SUM(weight_points) AS configured_weight,
        SUM(
            CASE WHEN rule_pass IS TRUE
                THEN weight_points ELSE 0::numeric END
        ) AS candidate_score,
        COUNT(*) FILTER (
            WHERE rule_pass IS NULL
        ) AS unknown_rules,
        COUNT(*) FILTER (
            WHERE rule_pass IS FALSE AND is_blocking
        ) AS blocking_failed_rules,
        COUNT(*) FILTER (
            WHERE rule_pass IS FALSE AND NOT is_blocking
        ) AS warning_failed_rules
    FROM dq_rule_outcomes
    GROUP BY period_date, event_id, rule_set_version
)
SELECT
    g.*,
    CASE
        WHEN g.unknown_rules > 0
          OR g.configured_weight <> 100
            THEN NULL
        ELSE g.candidate_score
    END AS score_points,
    CASE
        WHEN g.unknown_rules > 0
          OR g.configured_weight <> 100
            THEN 'HOLD'
        WHEN g.blocking_failed_rules > 0
            THEN 'BLOCK'
        WHEN g.warning_failed_rules > 0
            THEN 'WARN'
        ELSE 'PASS'
    END AS record_gate,
    CASE
        WHEN f.event_at >= rs.valid_from
         AND (
             rs.valid_to IS NULL
             OR f.event_at < rs.valid_to
         )
            THEN 'OFFICIAL'
        ELSE 'SHADOW_REPLAY'
    END AS evaluation_mode
FROM grouped g
JOIN dq_event_features f
  ON f.period_date = g.period_date
 AND f.event_id = g.event_id
JOIN dq_rule_sets rs
  ON rs.rule_set_version = g.rule_set_version;
~~~

**Bias-prevention design:**

- `UNKNOWN` never becomes 0/FAIL or 100/PASS; record goes to **HOLD** and score stays **NULL**.
- Any critical rule FAIL sets gate to **BLOCK** even when score is high.
- Under v1/v2 configs, every event has `configured_weight=100`; no N/A occurs in this fixture.
- `OFFICIAL` is determined by **`event_at` and policy validity window**. `SHADOW_REPLAY` is a retroactive calculation that **never replaces official results**.
- If v2 code/features were not captured on older dates, replay requires **sufficient trusted historical inputs** and must emit `SHADOW_UNAVAILABLE` if lacking, rather than guessing scores.

### 6.7. Running the Period × Version Scorecard

~~~sql
SELECT
    period_date,
    rule_set_version,
    evaluation_mode,
    COUNT(*) AS event_count,
    ROUND(AVG(score_points), 2) AS average_score,
    COUNT(*) FILTER (WHERE score_points IS NULL)
        AS unscorable_events,
    COUNT(*) FILTER (WHERE record_gate = 'PASS')
        AS pass_events,
    COUNT(*) FILTER (WHERE record_gate = 'WARN')
        AS warn_events,
    COUNT(*) FILTER (WHERE record_gate = 'BLOCK')
        AS block_events,
    COUNT(*) FILTER (WHERE record_gate = 'HOLD')
        AS hold_events
FROM dq_scored_events
GROUP BY period_date, rule_set_version, evaluation_mode
ORDER BY period_date, rule_set_version;
~~~

Reference output:

| Date | Policy | Mode | Events | Avg Score | PASS | WARN | BLOCK | HOLD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **12/09** | **v1** | OFFICIAL | 10 | **90.00** | 6 | 1 | 3 | 0 |
| **12/09** | **v2** | SHADOW_REPLAY | 10 | **85.50** | 2 | 3 | 5 | 0 |
| **12/10** | **v1** | SHADOW_REPLAY | 10 | **90.00** | 6 | 1 | 3 | 0 |
| **12/10** | **v2** | OFFICIAL | 10 | **82.50** | 3 | 3 | 4 | 0 |

Observations:

- Average v2 score **drops from 85.50 to 82.50**, yet `PASS` records **rise from 2 to 3** and `BLOCK` drops from 5 to 4. Scores and gates measure **two different properties**.
- v1 scores 90 on both periods, yet that **does not mean** the two datasets are identical.
- Two events share an order key each day; v2 BLOCKs both rather than deleting one and scoring only the survivor.
- Both periods contain records with hard failures; any product requiring **0 critical violations** must still BLOCK (or require approved partial release), despite high averages.

### 6.8. Why Did v2 Score Dec 09 Lower Than v1?

Compute per-rule fail rates and score contributions:

~~~sql
SELECT
    period_date,
    rule_set_version,
    rule_id,
    weight_points,
    COUNT(*) AS eligible_events,
    COUNT(*) FILTER (WHERE rule_pass IS TRUE) AS passed,
    COUNT(*) FILTER (WHERE rule_pass IS FALSE) AS failed,
    COUNT(*) FILTER (WHERE rule_pass IS NULL) AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE rule_pass IS FALSE)
              / NULLIF(COUNT(*),0), 2
    ) AS fail_rate_pct,
    ROUND(
        SUM(
            CASE WHEN rule_pass IS TRUE
                THEN weight_points ELSE 0::numeric END
        ) / NULLIF(COUNT(*),0), 2
    ) AS contribution_to_average_score
FROM dq_rule_outcomes
GROUP BY
    period_date, rule_set_version, rule_id, weight_points
ORDER BY period_date, rule_set_version, rule_id;
~~~

On **12/09**:

| Rule | v1: FAILs / Avg Contribution | v2: FAILs / Avg Contribution |
| --- | --- | --- |
| COMPLETENESS | 1 fail; **36.00** | 1 fail; **22.50** |
| VALIDITY | 1 fail; **27.00** | 1 fail; **22.50** |
| REFERENCE | 1 fail; **18.00** | 1 fail; **18.00** |
| TIMELINESS | 1 fail (30-min limit); **9.00** | 3 fails (15-min limit); **10.50** |
| UNIQUENESS | **Absent in v1** | 2 fails; **12.00** |
| **Total** | **90.00** | **85.50** |

Across the same 10 events, the score changed because:

- COMPLETENESS weight dropped 40 → 25; VALIDITY weight dropped 30 → 25.
- TIMELINESS weight rose 10 → 15 **while simultaneously** tightening threshold 30 → 15 minutes.
- UNIQUENESS was added with weight 15.
- REFERENCE kept weight 20.

**Never interpret "TIMELINESS improved because its contribution rose 9 → 10.5":** actual failing events jumped from **1 to 3**, yet the new rule received **more weight**. Score contribution equals **weight × pass rate** and never directly measures intrinsic quality when weights shift.

On **12/10**, under **the same v2**:

- COMPLETENESS: 1 fail in both periods.
- VALIDITY: 1 fail in both periods.
- REFERENCE: 1 fail in both periods.
- UNIQUENESS: 2 fails in both periods.
- **TIMELINESS: 3 fails → 5 fails**.

Because only two timeliness outcomes differ across the 10 events, TIMELINESS's mean contribution drops from **10.50 to 7.50**, matching the **−3.00 point** drop in comparable score. That explains variance **within the fixture**, though real systems must still check volume, seasonality, and scope before concluding root cause.

### 6.9. Computing the Bridge Table Instead of Subtracting Official Scores Directly

~~~sql
WITH averages AS (
    SELECT
        period_date,
        rule_set_version,
        AVG(score_points) AS mean_score
    FROM dq_scored_events
    GROUP BY period_date, rule_set_version
),
matrix AS (
    SELECT
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-09'
              AND rule_set_version = 'v1'
        ) AS old_period_v1,
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-09'
              AND rule_set_version = 'v2'
        ) AS old_period_v2,
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-10'
              AND rule_set_version = 'v1'
        ) AS new_period_v1,
        MAX(mean_score) FILTER (
            WHERE period_date = DATE '2026-12-10'
              AND rule_set_version = 'v2'
        ) AS new_period_v2
    FROM averages
)
SELECT
    ROUND(old_period_v1,2) AS old_official,
    ROUND(new_period_v2,2) AS new_official,
    ROUND(new_period_v2-old_period_v1,2)
        AS naive_official_change,
    ROUND(old_period_v2-old_period_v1,2)
        AS policy_effect_on_old_period,
    ROUND(new_period_v2-old_period_v2,2)
        AS period_change_under_fixed_v2,
    ROUND(new_period_v1-old_period_v1,2)
        AS period_change_under_fixed_v1,
    ROUND(new_period_v2-new_period_v1,2)
        AS policy_effect_on_new_period
FROM matrix;
~~~

Result:

| Metric | Value |
| --- | ---: |
| `old_official` | **90.00** |
| `new_official` | **82.50** |
| `naive_official_change` | **−7.50** |
| `policy_effect_on_old_period` | **−4.50** |
| `period_change_under_fixed_v2` | **−3.00** |
| `period_change_under_fixed_v1` | **0.00** |
| `policy_effect_on_new_period` | **−7.50** |

Sum check: **−4.50 + (−3.00) = −7.50**. The alternate path also adds up: **0.00 + (−7.50) = −7.50**. Document the **bridge convention** in reports rather than presenting components as proven causal estimates.

### 6.10. Record-Level Diff: Seeing Which Records Changed Due to Rules

~~~sql
SELECT
    a.period_date,
    a.event_id,
    a.score_points AS v1_score,
    b.score_points AS v2_score,
    b.score_points - a.score_points AS delta_score,
    a.record_gate AS v1_gate,
    b.record_gate AS v2_gate
FROM dq_scored_events a
JOIN dq_scored_events b
  ON b.period_date = a.period_date
 AND b.event_id = a.event_id
WHERE a.rule_set_version = 'v1'
  AND b.rule_set_version = 'v2'
ORDER BY a.period_date, a.event_id;
~~~

Notable observations:

- `E09-003` / `E09-004` with 20/27 min latency: **v1 PASS timeliness**, **v2 FAIL**.
- `E09-005` with 34 min latency: fails timeliness in **both** versions.
- `E09-009` / `E09-010` sharing order key: uniqueness **evaluated only in v2**, both **BLOCKed**.
- `E10-007` missing customer key: `COMPLETENESS=FAIL` and **BLOCK** in both.
- `E10-009` fails product reference **and** duplicates order key: v2 logs **two hard failures** on one record, counting **one BLOCK record**.

Record-level diffs are invaluable during policy changes: you see not only how the average moved, but **which exact events flipped gates or lost points**. Protect PII and expose record references only under proper access controls.

## 7. What Fixed-Policy Replay Can and Cannot Prove

### 7.1. Strengths

- Scores **the same period** under two rule versions to measure methodology impact.
- Compares **two periods** under one fixed policy, reducing rule-change noise.
- Surfaces older periods that "PASSed" previously yet violated newly added checks.
- Produces breakdowns of **per-rule fail rates**, **score contributions**, **gate transitions**, and **business impact**.
- Supports threshold approvals and historical dashboard transitions.

### 7.2. Prerequisites for Trustworthy Replay

Run replay only when:

1. **Input snapshots are immutable** or carry content hashes/revisions, business dates, and as-ofs.
2. **Raw source fields** exist to evaluate v2 rules on historical periods. Without historical `order_key`, v2 uniqueness cannot be reliably replayed.
3. Reference data has **point-in-time snapshots**; never query today's catalog and assign results retroactively without explicit disclosure.
4. Legacy normalization and field semantics are reproducible.
5. No missing sources/manifests, conflicting duplicate event IDs, or unhandled CDC versions exist.
6. Compared source/tenant/channel groups are compatible or analyzed by cohort.
7. Scoring code comes from the same tested release with config checksums, never unknown builds.
8. Replay outputs are tagged `SHADOW_REPLAY` and **never alter official history**.

If older periods lack fields needed for a new rule, **never default the new rule to PASS** to build a bridge. Report **NOT_REPLAYABLE / MISSING_HISTORICAL_EVIDENCE**, leave the official series unbridged, and use common-core or narrowed comparisons with caveats.

### 7.3. Avoiding **Hindsight Leakage**

Suppose a product key did not exist in the registry last year when an event arrived, yet was added today. If replay checks today's registry, `REFERENCE` flips from FAIL to PASS, making history look cleaner even though **last year's consumers lacked that evidence**.

Separate two concepts:

- **Business effective time:** Reference version valid at the business event time.
- **Knowledge/ingestion as-of:** Evidence knowable by the system at the checkpoint.

If the goal is "quality as known when published last year," exclude data arriving after publication cutoff. If the goal is **retrospective backtesting with newer evidence**, newer data may be used **only when labeled as a distinct purpose**, never mixed with old official scores.

### 7.4. Population Drift Still Exists Under a Fixed Policy

Holding v2 fixed provides a constant yardstick, yet two periods can still differ in:

- Row volumes due to dropped feeds or new sources.
- New customers or bulk orders with different profiles.
- Seasonality, promotions, or operating hours.
- Order statuses/event types shifting rule applicability.
- Producer schema, country, or currency changes.
- CDC retry and late-arrival rates.

Therefore, alongside scores, monitor **population mix, manifest coverage, applicable denominators, raw vs canonical counts, reference versions, and timeliness**. You can also compare scores within **fixed cohorts** and aggregate using approved group weights.

## 8. Aggregation: Never Double-Count Group Sizes or Weights

### 8.1. Two Aggregations Yield Different Answers

Suppose:

| Feed | Records | Avg Score |
| --- | ---: | ---: |
| WEB | 9,000 | 95 |
| STORE | 1,000 | 70 |

**Per-record mean**:

\[
Q_{\mathrm{record}}=
\frac{9{,}000\times95+1{,}000\times70}{10{,}000}
=92.50.
\]

**Per-feed mean (equal feed weights)**:

\[
Q_{\mathrm{feed}}=(95+70)/2=82.50.
\]

Both can be useful while answering **different questions**. Switching aggregation methods between periods can swing the "overall score" by **10 points** without a single record changing quality.

Record `aggregation_grain` and group weights. Under one policy, divide **total points / total eligible records**, rather than averaging group rates of unequal sizes unless contracts explicitly mandate feed-level weighting.

### 8.2. Score Shifts From Composition Effects

If WEB stays at 95 and STORE stays at 70, yet WEB's share drops from 90% to 50%, the per-record score drops from **92.50 to 82.50** with zero quality change inside either feed.

That is not a formula bug; it reflects a **population mix shift**. To evaluate "intrinsic within-cohort quality," compute a mix-adjusted score:

\[
Q^{\mathrm{fixed\ mix}}_t
=\sum_g \pi_g^{\mathrm{reference}}Q_{g,t}.
\]

where \(\pi_g^{\mathrm{reference}}\) are fixed reference group shares, \(\sum_g\pi_g=1\).

Never cherry-pick weights to flatter trends. Document baseline mix selection, refresh cadence, and display **both raw observed and adjusted scores**.

### 8.3. Never Average Averages Without Denominators

Across three days with differing record counts, `AVG(daily_score)` gives **equal weight per day**, whereas `SUM(score_points)/SUM(record_count)` gives **equal weight per record**. They match only when daily counts or scores are identical.

Dashboards must distinguish:

- **Per-period average score:** One value per period.
- **Multi-period record-weighted average:** Pooled by record across periods.
- **Per-source fixed-mix average:** Pooled by approved source weights.

Every metric must state its denominator and never average pre-averaged scores without weights.

## 9. Checking Rule Changes Before Release

A new scoring policy should pass a **change preflight**:

| Check Item | Questions and Conditions |
| --- | --- |
| **Rule inventory** | Which rules added/dropped/modified, and which logic versions? |
| **Weights** | Do all versions sum to 100 across scoring scope? |
| **Thresholds** | Are boundaries, units, comparators, timezones, and business calendars clear? |
| **Criticality** | Which rules BLOCK, HOLD, WARN? Any silent downgrades? |
| **Eligibility** | How are N/A, UNKNOWN, and denominators handled? |
| **Reference** | Are registry/catalog snapshots replayable? |
| **Effective interval** | Any overlaps or gaps across tenants/consumers? |
| **Approval** | Did data owners, consumers, and DQ owners sign off? |
| **Historical replay coverage** | How many periods/records have sufficient evidence to replay? |
| **Impact report** | Score shifts, pass rates, hard failures, records changing gates? |
| **Shadow evaluation** | Did old and new policies run side-by-side on the same snapshot pre-rollout? |
| **Rollback** | Can v2 be disabled and v1/bridged dashboards restored cleanly? |

If v2 flips many records from PASS to BLOCK, determine whether these are **newly uncovered real defects or misconfigured rules** before deploying to production. Never downgrade `BLOCK` to `WARN` just to hit an SLO.

### 9.1. An Auditable Change Workflow

~~~mermaid
flowchart TD
    A["Propose rule / weight / threshold change"] --> B["Approve version and scope"]
    B --> C["Config validation + eligibility / null policy"]
    C --> D["Lock snapshots, references & manifests"]
    D --> E["Dual scoring v1/v2 on same inputs"]
    E --> F["Bridge, rule findings, changed gates"]
    F --> G{"Policy quality gate"}
    G -->|PASS| H["Publish v2 at effective time"]
    G -->|REVIEW| I["Approved adjustment / retry"]
    G -->|BLOCK| J["Keep v1, fix config"]
    H --> K["Official metrics & comparable replay series"]
    K --> L["Monitor, audit, rollback"]
    I --> C
    J --> C
~~~

**Shadow replay is an analytical evaluation**, never a silent backfill overwriting past `official_score`s.

## 10. Java 17+: Versioned Scoring, UNKNOWN Handling, and Hard Vetoes

The Java code below uses standard libraries, `BigDecimal` for weights, and `Duration` for timeliness. It demonstrates:

- Exactly 2 rule sets: **v1** (4 rules) and **v2** (5 rules).
- Fixed rule IDs; configs supply only **weights, parameters, and severity**.
- **NULL** score on `UNKNOWN` or invalid config, rather than turning missing evidence into FAIL.
- `BLOCK` on critical rule FAIL, independent of score.
- Never using scores to mutate PKs/FKs or auto-publish products.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class VersionedQualityScorer {
    enum Rule { COMPLETENESS, VALIDITY, REFERENCE, TIMELINESS, UNIQUENESS }
    enum Verdict { PASS, FAIL, UNKNOWN }
    enum Gate { PASS, WARN, HOLD, BLOCK }

    record RuleConfig(
        Rule rule,
        BigDecimal weight,
        Integer maxLagMinutes,
        boolean blocking
    ) {}

    record RuleSet(
        String version,
        Instant validFrom,
        Instant validTo,
        List<RuleConfig> rules
    ) {}

    record Event(
        String eventId,
        String customerKey,
        BigDecimal amountVnd,
        Boolean productFkVerified,
        Long orderKeyMultiplicity,
        Instant eventAt,
        Instant ingestedAt
    ) {}

    record Finding(
        Rule rule,
        Verdict verdict,
        BigDecimal weight,
        boolean blocking
    ) {}

    record ScoreResult(
        BigDecimal score,
        Gate gate,
        List<Finding> findings,
        String reason
    ) {}

    static RuleSet v1() {
        return new RuleSet(
            "v1",
            Instant.parse("2026-11-30T17:00:00Z"),
            Instant.parse("2026-12-09T17:00:00Z"),
            List.of(
                new RuleConfig(Rule.COMPLETENESS, new BigDecimal("40"), null, true),
                new RuleConfig(Rule.VALIDITY, new BigDecimal("30"), null, true),
                new RuleConfig(Rule.REFERENCE, new BigDecimal("20"), null, true),
                new RuleConfig(Rule.TIMELINESS, new BigDecimal("10"), 30, false)
            )
        );
    }

    static RuleSet v2() {
        return new RuleSet(
            "v2",
            Instant.parse("2026-12-09T17:00:00Z"),
            null,
            List.of(
                new RuleConfig(Rule.COMPLETENESS, new BigDecimal("25"), null, true),
                new RuleConfig(Rule.VALIDITY, new BigDecimal("25"), null, true),
                new RuleConfig(Rule.REFERENCE, new BigDecimal("20"), null, true),
                new RuleConfig(Rule.TIMELINESS, new BigDecimal("15"), 15, false),
                new RuleConfig(Rule.UNIQUENESS, new BigDecimal("15"), null, true)
            )
        );
    }

    static Verdict check(RuleConfig c, Event e) {
        return switch (c.rule()) {
            case COMPLETENESS ->
                e.customerKey() != null
                && !e.customerKey().isBlank()
                    ? Verdict.PASS : Verdict.FAIL;

            case VALIDITY ->
                e.amountVnd() == null
                    ? Verdict.UNKNOWN
                    : (e.amountVnd().signum() > 0
                        ? Verdict.PASS : Verdict.FAIL);

            case REFERENCE ->
                e.productFkVerified() == null
                    ? Verdict.UNKNOWN
                    : (e.productFkVerified()
                        ? Verdict.PASS : Verdict.FAIL);

            case TIMELINESS -> {
                if (e.eventAt() == null || e.ingestedAt() == null
                        || c.maxLagMinutes() == null) {
                    yield Verdict.UNKNOWN;
                }
                Duration d = Duration.between(e.eventAt(), e.ingestedAt());
                yield !d.isNegative()
                    && d.compareTo(Duration.ofMinutes(c.maxLagMinutes())) <= 0
                        ? Verdict.PASS : Verdict.FAIL;
            }

            case UNIQUENESS ->
                e.orderKeyMultiplicity() == null
                    ? Verdict.UNKNOWN
                    : (e.orderKeyMultiplicity() == 1
                        ? Verdict.PASS : Verdict.FAIL);
        };
    }

    static boolean validConfig(RuleSet set) {
        if (set == null || set.rules() == null || set.rules().isEmpty()
                || set.validFrom() == null) return false;
        BigDecimal total = BigDecimal.ZERO;
        Set<Rule> seen = new HashSet<>();
        for (RuleConfig c : set.rules()) {
            if (c == null || c.rule() == null || c.weight() == null
                    || c.weight().signum() <= 0
                    || !seen.add(c.rule())
                    || (c.rule() == Rule.TIMELINESS
                        && (c.maxLagMinutes() == null
                            || c.maxLagMinutes() < 0))
                    || (c.rule() != Rule.TIMELINESS
                        && c.maxLagMinutes() != null)) return false;
            total = total.add(c.weight());
        }
        return total.compareTo(new BigDecimal("100")) == 0;
    }

    static ScoreResult evaluate(RuleSet policy, Event event) {
        if (!validConfig(policy) || event == null
                || event.eventId() == null || event.eventId().isBlank()) {
            return new ScoreResult(
                null, Gate.HOLD, List.of(), "INVALID_POLICY_OR_EVENT"
            );
        }

        BigDecimal points = BigDecimal.ZERO;
        boolean unknown = false;
        boolean hardFailure = false;
        boolean warning = false;
        List<Finding> findings = new ArrayList<>();

        for (RuleConfig c : policy.rules()) {
            Verdict result = check(c, event);
            findings.add(new Finding(
                c.rule(), result, c.weight(), c.blocking()
            ));
            if (result == Verdict.UNKNOWN) unknown = true;
            if (result == Verdict.FAIL) {
                if (c.blocking()) hardFailure = true;
                else warning = true;
            }
            if (result == Verdict.PASS) {
                points = points.add(c.weight());
            }
        }

        if (unknown) {
            return new ScoreResult(
                null, Gate.HOLD, List.copyOf(findings),
                "REQUIRED_RULE_EVIDENCE_UNKNOWN"
            );
        }
        Gate gate = hardFailure ? Gate.BLOCK
                  : warning ? Gate.WARN : Gate.PASS;
        return new ScoreResult(
            points, gate, List.copyOf(findings),
            "RULE_EVALUATION_COMPLETE"
        );
    }

    static boolean isOfficial(RuleSet p, Instant eventAt) {
        return eventAt != null
            && !eventAt.isBefore(p.validFrom())
            && (p.validTo() == null || eventAt.isBefore(p.validTo()));
    }

    public static void main(String[] args) {
        Instant oldDay = Instant.parse("2026-12-09T01:00:00Z");
        Instant newDay = Instant.parse("2026-12-10T01:00:00Z");

        Event e09_003 = new Event(
            "E09-003", "C103", new BigDecimal("300000"),
            true, 1L, oldDay, oldDay.plusSeconds(20 * 60)
        );
        Event e10_009 = new Event(
            "E10-009", "C209", new BigDecimal("900000"),
            false, 2L, newDay, newDay.plusSeconds(10 * 60)
        );

        System.out.println(evaluate(v1(), e09_003));
        // score=100; gate=PASS; official policy on old event.
        System.out.println(evaluate(v2(), e09_003));
        // score=85; gate=WARN; SHADOW_REPLAY for old event.
        System.out.println(evaluate(v2(), e10_009));
        // score=65; gate=BLOCK (REFERENCE and UNIQUENESS).
        System.out.println(isOfficial(v1(), oldDay)); // true
        System.out.println(isOfficial(v2(), oldDay)); // false
        System.out.println(isOfficial(v2(), newDay)); // true
    }
}
~~~

### 10.1. Key Notes on the Java Sample

- `orderKeyMultiplicity` is a **profiling output at the exact grain and snapshot**, never computed from a single isolated event. If distinct event IDs represent valid CDC versions, adjust rule logic accordingly.
- For `amountVnd=null`, Java returns **UNKNOWN** because VALIDITY lacks a value to test; a separate COMPLETENESS rule can mark missing amount as FAIL if required by contract.
- The demo defines `COMPLETENESS` on `customerKey` only; production requires checking all mandatory fields.
- `isOfficial` checks `eventAt` and effective policy. Checking whether rules had full evidence at **`as_of`** and pre-release approvals belongs in **orchestration**.
- `validConfig` is a minimal check; it does not verify mandatory rule inventories, signatures, entitlements, or overlapping version intervals.
- Scores must never be called percentages of true data accuracy; **HOLD/BLOCK/WARN** must propagate to consumers alongside scores and rule reasons.

### 10.2. Tests Needed When Policies Change

At minimum:

1. Record with timeliness **exactly 15 minutes**: v2 must PASS.
2. Record with timeliness **15 minutes 1 second**: v2 must FAIL at second-level precision.
3. Record with timeliness **exactly 30 minutes**: v1 must PASS.
4. Two records sharing `order_key`: v2 fails uniqueness on **both**.
5. Blank-whitespace `customerKey`: COMPLETENESS fails.
6. `productFkVerified=null`: REFERENCE UNKNOWN → HOLD, never auto-PASS.
7. Config weights summing **other than 100**: config HOLD.
8. Duplicate rule ID in policy: config HOLD.
9. Reference updated after period: must check as-of snapshot.
10. Replaying the same snapshot/rule version twice: score and gate are **idempotent**.
11. Applying v2 to Dec 09 events marks results **SHADOW_REPLAY**.
12. Events arriving past as-of must not appear in historical snapshot scores.

In real deployments, run **identical fixtures** to verify parity between PostgreSQL and Java after logic or library updates.

## 11. Measurement Quality and Data Quality Are Two Separate Layers

A policy score can be wrong even if SQL runs without errors:

- A rule is dropped while remaining weights are adjusted to sum to 100.
- Validity changes `>0` to `>=0` without bumping rule version.
- Reference join fans out rows, scoring each record twice.
- Deduplication deletes failing events, raising the mean score.
- One policy uses UTC while another uses local business dates.
- Scores include only accepted rows while quarantined rows vanish from denominators.
- A source missing its manifest is skipped on the dashboard, inflating the total score.
- Replay scores overwrite official historical scores, erasing the audit trail.

Enforce **meta-quality gates on the measurement system** before trusting scores:

| Meta-Quality Check | Action |
| --- | --- |
| Missing/duplicate rule inventory, invalid weights | **BLOCK** scoring publication. |
| Unknown policy version or snapshot | **HOLD** comparisons and unverified publications. |
| Source count / manifest mismatch | **HOLD/BLOCK** dependent products. |
| Unknown references / rule evaluations | **HOLD** records and report coverage; never score 0. |
| Official and shadow mixed | **BLOCK** trend reports. |
| Critical rule failures present | **BLOCK or approved partial publish**, even with high mean. |
| New rule covers only part of historical data | Publish **replay coverage**; never default missing to PASS. |
| Bridge affected by cohort mix | Segment/fixed-mix analysis and caveat conclusions. |

## 12. Structuring Comparison Reports Properly

Measurement tables should use a **composite key**:

`(business_period, source_snapshot_id, as_of, rule_set_version, scoring_run_id, evaluation_mode, grain, cohort_id)`.

Fields to persist:

| Field | Example | Why Required |
| --- | --- | --- |
| `business_period` | 2026-12-09 | Business period being scored. |
| `source_snapshot_id` | `orders-20261209-final-v1` | Immutable input set. |
| `as_of` | 2026-12-11 09:00+07 | What was knowable at observation time. |
| `rule_set_version` | `v1/v2` | Rule set applied. |
| `evaluation_mode` | `OFFICIAL/SHADOW_REPLAY` | Prevents mixing historical and retroactive outputs. |
| `rule_logic_hash` | Artifact version/hash | Implementation reproducibility. |
| `reference_snapshot_ids` | Catalog/registry versions | Prevents lookahead or silent reference drift. |
| `event_count / eligible_count` | 10 / 10 | Denominator. |
| `scorable_count / unknown_count` | 10 / 0 | Evidence coverage. |
| `mean_score` | 85.50 | Primary measure. |
| `pass/warn/hold/block_count` | 2/3/0/5 | Gates and business impact. |
| `per_rule_pass_fail` | TIMELINESS 7/3 | Explains variance. |
| `policy_change_ref` | `DQ-POLICY-102` | Approval and rationale. |
| `bridge_method_version` | `OLD_PERIOD_REPLAYED_UNDER_NEW` | Decomposition convention. |

**Never share a primary key between official and replay runs** if the table stores only one score per `business_date`. Doing so lets shadow backfills overwrite published numbers, creating unexplainable historical reports.

### 12.1. Contextualized Comparison Report Example

~~~text
DATA_QUALITY / SCORE_COMPARABILITY
dataset=ORDERS
cohort=A/WEB/VND
comparison_periods=2026-12-09,2026-12-10
input_snapshot_state=COMPLETE_FOR_FIXTURE
old_official_policy=v1
new_official_policy=v2
old_official_score=90.00
new_official_score=82.50
naive_official_change_points=-7.50
old_period_replayed_under_v2=85.50
policy_change_on_old_period_points=-4.50
period_change_under_fixed_v2_points=-3.00
new_period_replayed_under_v1=90.00
period_change_under_fixed_v1_points=0.00
bridge_method=OLD_PERIOD_REPLAYED_UNDER_NEW
scorable_coverage_pct=100.00
critical_failures_present=true
publish_gate=BLOCK_OR_APPROVED_PARTIAL_PUBLISH
interpretation=OFFICIAL_SERIES_NOT_DIRECTLY_COMPARABLE
~~~

Numbers in this box are **synthetic values computed from the fixture**, not real operational metrics.

## 13. Monitoring Policy Upgrades

### 13.1. Metrics to Track in Parallel

| Metric | Grain / Meaning |
| --- | --- |
| `official_score` | Business period × official policy; historical publication record. |
| `fixed_policy_score` | Business period × reference rule set; compares trends on one yardstick. |
| `policy_bridge_delta` | Same snapshot, new score − old score. |
| `period_delta_fixed_policy` | New period − old period under same policy. |
| `rule_failure_rate` | FAIL / evaluable per rule and cohort. |
| `rule_unknown_rate` | UNKNOWN / applicable per rule. |
| `applicability_rate` | Applicable / eligible per rule. |
| `scorable_coverage` | Scorable records / eligible records. |
| `critical_failure_count` | Distinct records failing at least one hard rule. |
| `gate_changed_count` | Records flipping PASS/WARN/BLOCK/HOLD across policies. |
| `source_manifest_coverage` | Distinct received / independent manifest expected. |
| `shadow_replay_coverage` | Historical records having sufficient evidence for new policy. |
| `aggregation_mix_change` | Record shares across sources/tenants/channels. |
| `score_distribution` | Histogram/quantiles, not mean alone. |
| `alert/incident_age` | Age of alerts uncovered by the new policy. |
| `reference_policy_drift` | Mismatched reference and policy versions/hashes. |

A drop from 90 to 82.5 is only a headline signal; on-call operators must see **which rule changed**, **how many new records BLOCKed**, **how many are unevaluable**, and **whether any source vanished from denominators**.

### 13.2. Practical Alerts

- **POLICY_VERSION_CHANGED:** Display "break in series" annotations on dashboards.
- **SHADOW_REPLAY_UNAVAILABLE:** Historical period lacks fields needed by v2 rules.
- **SCORE_DELTA_UNEXPLAINED:** Large official delta without an auditable bridge calculation.
- **CRITICAL_FAIL_NEW:** v2 uncovered new hard failures requiring impact review.
- **UNKNOWN_SPIKE:** Rising missing evidence/references risking selection bias in scorable-only averages.
- **SCOPE_CHANGED:** Sources, tenants, eligibility rules, or grain shifted.
- **MANIFEST_GAP:** Missing expected row count evidence.
- **GATE_SCORE_DIVERGENCE:** Mean score rises while hard-failed record counts also rise.
- **REFERENCE_VERSION_MISMATCH:** Replay used a point-in-time-incorrect reference.
- **SHADOW_OFFICIAL_OVERWRITE_ATTEMPT:** Blocks unversioned historical mutation.

Attach owners, priorities, and escalation rules to alerts; avoid flooding incidents for a single planned policy rollout.

## 14. Investigating Sudden Score Drops After a New Version

A repeatable investigation playbook:

1. **Pause trend interpretation:** Flag the policy change and affected periods instead of declaring data degraded.
2. **Inspect the policy release:** Rule inventory, weights, thresholds, comparators, severity, eligibility, and effective date.
3. **Verify sources:** Manifests, raw/distinct/accepted/quarantine counts, event IDs, snapshots/versions, and consumer deadlines.
4. **Verify references:** Catalog/mapping versions, effective times, evidence, and permissions.
5. **Run dual-scoring:** Score **the same input period** under v1 and v2 without altering raw data.
6. **Compute the bridge:** Official delta, policy delta on base period, and fixed-policy period delta; document convention.
7. **Analyze rule-level changes:** Pass/fail/unknown counts, threshold shifts, and weighted contributions.
8. **Analyze record-level changes:** Records flipping gates, new hard rules, multi-violation records.
9. **Check composition:** Source/tenant/channel shares, business statuses, seasonality, and new data types.
10. **Cross-check business evidence:** Real defect, intentional stricter policy, approved exception, or misconfigured rule?
11. **Approve remediation:** Tune rules/thresholds or fix producers via owner workflow—never "massage scores" to hit KPIs.
12. **Replay and verify:** Idempotent scoring, audits, versioned reports, downstream reconciliations, rollback readiness.
13. **Publish accurate conclusions:** Separate official vs replay figures, coverage, and comparison limits.
14. **Monitor post-rollout:** Confirm score/gate stability and ensure failing records remain in denominators.

If **v2 flags uniqueness failures across many orders**, examine **event grain and CDC semantics** before deleting rows. If truly duplicated, resolve via provenance-backed identity/order keys—never shrink `event_count` merely to raise scores.

## 15. Practice Exercises

Run `dq_events`, `dq_source_manifests`, `dq_rule_sets`, `dq_rule_weights`, and views `dq_event_features`, `dq_rule_outcomes`, `dq_scored_events` in one session:

1. **Concepts:** Why is comparing `Q_{09,v1}` directly to `Q_{10,v2}` misleading? List at least five comparability conditions.
2. **Config:** Verify v1 has four rules, v2 has five rules, and both sum to 100.
3. **Manifest:** Confirm both periods have 10 unique event IDs. If manifests existed only for the new period, would the old period's score be comparable?
4. **Timeliness:** Compare `E09-003`, `E09-004`, and `E09-005` under v1 vs v2.
5. **Uniqueness:** Why do both `E09-009` and `E09-010` fail uniqueness in v2 despite different event IDs?
6. **Record score:** Compute `E09-006` under v1 and v2. Why is the gate still BLOCK despite scoring 60 or 75?
7. **Unknown:** If `product_fk_verified=NULL` instead of `false`, what is the REFERENCE outcome? Why not score 0 immediately?
8. **v1 aggregation:** Run the aggregate query and verify `Q_{09,v1}=90`, `Q_{10,v1}=90`.
9. **v2 aggregation:** Verify `Q_{09,v2}=85.5`, `Q_{10,v2}=82.5`.
10. **Bridge:** Compute `−7.50 = −4.50 + (−3.00)` and explain each term's meaning and limitations.
11. **Alternate bridge:** Compute `0.00 + (−7.50)`. Why are both decompositions valid yet different?
12. **By rule:** Count v2 TIMELINESS failures across both periods, confirming 3 → 5.
13. **Contribution:** Compute v2 TIMELINESS average contribution `10.50 → 7.50`. Why can you not compare contributions directly across weight changes?
14. **Gates:** Under v2, how many PASS/WARN/BLOCK on Dec 09 and Dec 10? Why did the score drop while PASS count increased?
15. **Co-occurring record errors:** `E10-009` fails both REFERENCE and UNIQUENESS; why can hard finding counts exceed BLOCK record counts?
16. **Eligibility:** Suppose UNIQUENESS applies only to `PAID` orders; how does adding `PENDING` orders change denominators and N/As?
17. **Versioning:** Design a schema storing both OFFICIAL and SHADOW_REPLAY without overwriting historical outcomes.
18. **Missing historical feature:** If `order_key` was not persisted in older periods, what replay status should be reported? Why not auto-PASS uniqueness?
19. **As-of:** If the product FK registry was updated on Dec 11, is using that updated registry to officially score Dec 09 valid?
20. **Composition effect:** With 9,000 WEB rows scoring 95 and 1,000 STORE rows scoring 70, compute per-record mean and per-feed mean; explain the difference.
21. **Quality gate:** Design a policy requiring average ≥85 and **0 hard violations**. Would the Dec 09 v1 fixture pass publication?
22. **Java:** Run `VersionedQualityScorer`; add tests for timeliness at exact 15/30 minutes, UNKNOWN reference, blank customer key, and weight sum !=100.
23. **Rule change:** If v2 adds a rule replayable on only 60% of historical records, what metrics/caveats must be reported before comparing?
24. **Monitoring:** Design a dashboard covering official scores, fixed-policy scores, critical failures, per-rule pass rates, unknown coverage, and source manifests.
25. **Real-world case:** After enabling v2, the score drops 12 points while business defect rates stayed flat. List at least 6 hypotheses and how to verify each.

### Quick Check Answers

- **v1:** COMPLETENESS 40, VALIDITY 30, REFERENCE 20, TIMELINESS 10 with `max_lag=30`.
- **v2:** COMPLETENESS 25, VALIDITY 25, REFERENCE 20, TIMELINESS 15 with `max_lag=15`, UNIQUENESS 15.
- **12/09:** **v1=90.00 (official)**, **v2=85.50 (shadow)**; **12/10:** **v1=90.00 (shadow)**, **v2=82.50 (official)**.
- **Naive official delta:** `82.50 − 90.00 = −7.50 points`. Base-period bridge: **−4.50 policy effect + (−3.00 period difference under v2)**.
- Alternate bridge path: **0.00 period difference under v1 + (−7.50 policy effect on new period)**; never treat one decomposition as a unique causal proof.
- **v2 TIMELINESS rule:** Dec 09 fails **3/10**, Dec 10 fails **5/10**; average contribution drops **10.50 → 7.50**, matching **−3.00**.
- **Dec 09 gates:** v1 **6 PASS / 1 WARN / 3 BLOCK**, v2 **2 PASS / 3 WARN / 5 BLOCK**.
- **Dec 10 gates:** v1 **6 PASS / 1 WARN / 3 BLOCK**, v2 **3 PASS / 3 WARN / 4 BLOCK**.
- `E09-003` latency 20 min: v1 PASS timeliness, v2 FAIL; `E09-009` and `E09-010` share business order key: v2 uniqueness FAILs both.
- **Unknown evidence → HOLD, never fake PASS/FAIL; average scores never replace quality gates or source/manifest completeness.**
- Every replay must record **input snapshot, reference, rule logic/version, as-of, and `evaluation_mode`**; never overwrite official scores.

## Key Takeaways

**When scoring rule sets change, official scores from two periods are no longer automatically measured on the same yardstick.** Keep **official scores** and **fixed-policy replayed scores** separate, explicitly publishing **policy versions, rules/weights/thresholds, sample scopes, denominators, as-ofs, and replay coverage**. Use **bridge comparisons** to explain variance without overclaiming causality; inspect **per-rule findings, unknown evidence, critical gates, and score distributions** rather than averages alone. A trustworthy DATA_QUALITY system measures data accurately **while rigorously controlling changes to the measurement instrument itself**.
