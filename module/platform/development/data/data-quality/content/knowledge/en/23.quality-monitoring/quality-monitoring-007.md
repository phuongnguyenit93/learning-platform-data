# Configuring Alerts by Severity and Blast Radius

## Lesson Objectives

In the **DATA_QUALITY** module, data quality monitoring is far more than calculating an error percentage and sending a message whenever a number crosses a threshold. The same **1% missing data** might be a routine watchlist alert for an internal catalog, yet constitute a critical incident if it hits **payment reconciliation**, access permissions, or a pipeline shared across many downstream systems. Conversely, a high error rate inside a tiny sample with an unsealed source may lack **sufficient evidence** to declare the whole pipeline broken.

This lesson belongs to the **Quality Monitoring** chapter on **“Configuring Alerts by Severity and Blast Radius”**. Learners will connect all **six quality dimensions**—completeness, validity, accuracy, consistency, uniqueness, and timeliness—with **source scope, severity, downstream impact, ownership, evidence, and remediation actions**.

After completing this lesson, you will be able to:

1. Distinguish **metric, finding, alert, incident, severity, priority, quality gate**, and **blast radius**.
2. Define **scope** and **grain** before computing error rates, avoiding doubled retries, cross-tenant mixing, or unmanifested denominators.
3. Combine **ratios, absolute counts, business criticality, evidence maturity, and consumer scope** in threshold definitions.
4. Classify **SEV1, SEV2, SEV3** without defaulting to “highest error row count = highest severity”.
5. Separate **alert suppression/deduplication, updates, escalation, hysteresis, and auto-clear** from **data publication gates**.
6. Author **actionable alerts** specifying affected scope, window, numerator/denominator, as-of, severity, owner, evidence, SLA, and runbook.
7. Practice **PostgreSQL** across six profiles (3 pipelines × 2 windows), reconciling source manifests and reproducible alert decisions.
8. Write **Java 17+** simulating severity classification and quality-gate protection matching SQL outputs.
9. Design noise control, multi-layer incidents, recovery, auditing, and tests using practical exercises.

**Lesson data is synthetic.** Pipeline names, thresholds, counts, dates, and severities serve as learning examples, not mandatory operational standards. Final incident severities and publication authority must be approved by owners, consumers, and the organization.

---

## 1. From Defect Signals to Accountable Incidents

A DATA_QUALITY system typically spans multiple information layers:

| Layer | Example | Role |
| --- | --- | --- |
| **Raw observation** | One record missing `customer_id`. | Original lineage-backed evidence. |
| **Rule finding** | `MISSING_REQUIRED_FIELD` on that record. | Verdict that a specific condition failed. |
| **Metric** | 12/490 records missing field = 2.45%. | Scoped summary with clear denominator. |
| **Signal** | Missing rate exceeds 2% across at least 10 records. | Automatable detection condition. |
| **Alert** | SEV2, `ORDER_API/W1`, owner `commerce`. | Actionable notification backed by evidence. |
| **Incident** | Missing-field issue continuing W1→W2. | Manages coordination, SLAs, state, and updates. |
| **Quality gate** | `HOLD_SOURCE_GAP` / `HOLD_QUALITY`. | Permits or blocks data publication. |
| **Correction/recovery** | Source backfill, re-measurement, verification. | Versioned, auditable restoration. |

**One finding does not necessarily create one separate alert.** Thousands of rows missing the same field from a single deployment can be grouped into **one incident** listing thousands of affected records. Conversely, **a single record** carrying a verified wrong monetary amount in critical settlement may demand an escalated incident immediately.

### 1.1. Severity, Priority, and Blast Radius Are Not Synonyms

- **Severity (SEV):** impact/risk tier on an agreed scale—e.g., SEV1 urgent, SEV2 major, SEV3 warning handled under standard SLA.
- **Priority:** execution order of work at a given moment. It may reflect deadlines, rollback feasibility, owner availability, and dependencies, yet severity must never be altered merely to evade SLAs.
- **Blast radius:** scope of data, sources, tenants, partitions, business keys, window versions, and consumers potentially impacted.
- **Confidence/evidence:** strength of proof—verified defect, missing manifest, unexecuted rule, source gap under investigation, or early threshold sample.
- **Urgency:** how quickly intervention is required to prevent escalating harm, tied closely to consumer deadlines and publish schedules.

Severity is determined by **impact + criticality + evidence + policy**, not merely a raw percentage.

### 1.2. Impact Scope Must Be Multi-Dimensional

Minimum scope for an alert:

- `service=DATA_QUALITY` and `dataset/pipeline`.
- `tenant_id`, source system, feed, or partition where applicable.
- `business_domain/tier`: settlement, orders, catalog, authorization, etc.
- `event_time_window` or business-date partition.
- `source_manifest_version`, as-of, watermark/window finality.
- `rule_id/version` and **quality dimension** being measured.
- `logical_key_grain` (business key, event ID, row occurrence).
- `consumer_ids/dependency_count` from a versioned catalog.
- Separate `affected_known_key_count` and `potential_scope_count`.
- Owner, severity policy, SLA, and escalation route.

**Never** take one row missing a field and failing an amount check and sum those two findings as “2 affected records”. To count **unique affected records**, count distinct keys across the findings set. Counts across dimensions **can overlap**.

### 1.3. Six Quality Dimensions and Alert Examples

| Dimension | Signal | When Does Severity Escalate? |
| --- | --- | --- |
| **Completeness** | Manifest expected ≠ received; required fields NULL/blank. | Missing source partition, lost transactions, or critical key fields. |
| **Validity** | Out-of-domain fields, negative amounts, invalid enums. | Hard domain breaches on data about to publish. |
| **Accuracy** | Monetary values diverge from verified truth records. | Can be SEV1 even with just a few records. |
| **Consistency** | Total ≠ subtotal, broken parent ref, cross-source mismatch. | Impacts reconciliation or authorization. |
| **Uniqueness** | Duplicate logical keys, conflicting retries, CDC fanout. | Risks double-charging or overwriting balances. |
| **Timeliness** | Slow producer, stalled watermark, data past SLA. | Consumers need data before deadlines; late recovery never erases SLA breaches. |

Never use a “composite score 95/100” to mask a **critical financial mismatch**. Soft scores can track broad trends, while **hard constraints** must still be evaluated independently.

## 2. Alert Contract: Metrics, Denominators, and Versioned Policies

### 2.1. Formulas Before Setting Thresholds

Suppose each source window has an **independent manifest** confirming how many logical events ought to exist and a **profile** of arrived events:

\[
\mathrm{sourceGapCount}
=\max(0,\mathrm{expectedUnique}-\mathrm{observedUnique}).
\]

\[
\mathrm{sourceGapPct}
=100\times
\frac{\mathrm{sourceGapCount}}{\mathrm{expectedUnique}}.
\]

\[
\mathrm{missingRequiredPct}
=100\times
\frac{\mathrm{missingRequiredUnique}}{\mathrm{observedUnique}}.
\]

\[
\mathrm{exactRetryCopies}
=\mathrm{rawDeliveries}-\mathrm{observedUnique}.
\]

Conditional calculation rules:

- `expectedUnique` is meaningful only when the **manifest is finalized and matches scope/version**. Never derive expected from observed.
- `observedUnique` counts identity-deduplicated logical events; never use raw deliveries as the missing-rate denominator when retries exist.
- `missingRequiredUnique` counts distinct logical events breaking one rule **in scope**; it may overlap `invalidDomainUnique`.
- When denominators equal 0, ratios may be **undefined**; never coerce silently to 0%.
- `raw >= unique` is a necessary technical invariant yet **does not prove retries lack conflicting payloads**.
- A source gap count of 60 does not mean **we know which exact 60 IDs are missing** unless the manifest gives identity sets/ranges.

### 2.2. Missing Evidence Must Never Report “No Errors”

For example, source W2 delivered data at 09:15 while its manifest only finalized at 09:24:

- You cannot compute **final source completeness** at 09:15 by peeking at a future manifest.
- Missing-field metrics over **arrived records** may appear as provisional.
- Never assign `missing count=0`, `source gap=0`, or `PASS_FULL` without a finalized manifest.
- You may emit **`DATA_PENDING` / `MANIFEST_SLA_RISK`** approaching deadlines when scope is clear, yet that is a **missing-evidence/lag alert**, not a finding that “the real source has N bad records”.

A **watermark-closed** window likewise does not guarantee **complete source arrival**. Separate `window_state`, `manifest_state`, `data_quality_state`, and `publish_gate`.

### 2.3. Illustrative Severity Criteria

We use three tiers:

| Tier | Description | Example Condition |
| --- | --- | --- |
| **SEV1** | Critical defect needing urgent response. | `PAYMENT_CORE` has at least **1 confirmed financial mismatch**, or **source gap ≥5%** against a finalized manifest. |
| **SEV2** | Significant impact on a HIGH pipeline. | `ORDER_API` lacks required fields on **≥2% observed unique** and **≥10 distinct records** in window. |
| **SEV3** | Requires investigation within standard SLA. | `CATALOG_FEED` lacks required fields on **≥2%** and **≥3 distinct records**. |
| **NONE** | No alert emitted under this policy. | All conditions above are false with sufficient evidence. |
| **HOLD_EVIDENCE** | Insufficient data / unverified. | Manifest unfinalized, watermark open, or profile invariant broken. This is **not** severity 0. |

**Precedence:** a verified financial mismatch triggers SEV1 even at `2/940=0.21%`. Percentage thresholds must never block hard critical rules. Conversely, a high error percentage on tiny denominators needs a **minimum affected count** or specialized rule to avoid sample-noise paging.

**Never** treat these example thresholds as production defaults. Owners must approve risk appetite, truth sources, SLAs, severity semantics, and rollback plans.

### 2.4. Compare Thresholds Using Unrounded Ratios

If a rule specifies **≥2%**, never run `ROUND(100*missing/observed,2)` first. For instance, `1/49≈2.0408%` and `1/51≈1.9608%`; premature rounding or integer division flips boundary decisions.

Instead compare via exact cross-multiplication:

~~~sql
-- For denominator > 0 and values safe from BIGINT overflow.
missing_required_unique * 100 >= observed_unique * 2
~~~

For very large counts, use `numeric` to prevent integer overflow and store stable audit evidence.

### 2.5. Rules That Must Not Be Arbitrarily Merged

| Rule | Grain and Evidence | Severity Example |
| --- | --- | --- |
| `CONFIRMED_FINANCIAL_MISMATCH` | Verified business event, source-of-truth reconciliation. | SEV1 for critical payments. |
| `SOURCE_GAP` | Scope/window with independent finalized manifest. | Depends on count, ratio, deadline, tier. |
| `MISSING_REQUIRED` | Unique observed records in scope. | Tier- and denominator-aware. |
| `INVALID_DOMAIN` | Verified out-of-domain unique records. | Can BLOCK records even without paging. |
| `UNKNOWN_REFERENCE` | Authoritative reference unavailable or awaiting effective-time join. | HOLD before SLA, escalate after SLA. |
| `LATE_DATA` | Event/ingestion/publish times and SLAs. | Driven by consumer deadlines and late recovery. |
| `DUPLICATE_CONFLICT` | Same event ID with conflicting payloads/versions. | Block publish immediately; inspect source. |

An alert raised from multiple findings may carry **one primary reason** for routing, while retaining **full findings** and evidence. Never discard co-occurring defects simply because severity prioritized one reason.

## 3. Impact-Driven Severity: Three Evaluation Layers

### 3.1. Layer A — Severity of the Defect

Classify by nature:

- **Confirmed critical:** verified wrong money, lost keys, cross-tenant permission leak, data loss, or broken source reconciliation.
- **Probable impact:** error rates/volumes breach guardrails while full affected business keys remain unenumerated.
- **Incomplete evidence:** manifest, watermark, or reference unfinalized; monitor SLA/verification.
- **Soft signal:** distribution drift, elevated NULLs, or lag potentially driven by seasonality/mix shift.

**Defect criticality** differs from **confidence that the defect occurred**. Do not inflate severity merely because a heuristic model feels confident without authoritative truth, and do not downgrade a confirmed critical defect merely because the sample size is small.

### 3.2. Layer B — Blast Radius / Consumer Impact

Capture at least:

- Number of **evidenced unique impacted keys**.
- Volume/share of **potentially affected records/windows**.
- Impacted tenants, datasets, partitions, geographies/business lines.
- Count of downstream consumers in a versioned dependency catalog.
- Which consumers lie on **critical paths**: settlement, fulfillment, security, reporting.
- Whether consumer deadlines are imminent or already missed.
- Available fallback/replay options and realistic recovery times.

An aggregate error count does not translate directly into affected customers or lost money. For instance, a **manifest count gap of 60** proves only a **count delta of 60**. Without a source ID list, never claim “60 specific customers lost” or invent monetary loss figures.

### 3.3. Layer C — Action and Response Cadence

An organizational policy might specify:

| Severity | Example Route | Illustrative Cadence |
| --- | --- | --- |
| **SEV1** | Page on-call owner + incident commander + critical consumers. | Immediate triage, freeze publication, assess blast radius. |
| **SEV2** | Domain on-call + data owner, open incident ticket. | Remediate within domain SLA, update downstream. |
| **SEV3** | Owner queue/ticket with dashboard and periodic review. | Handle in operational cycle; watch for escalation. |
| **WATCH** | Dashboard/trend only, no paging. | Gather evidence, samples, manifests; watch growth. |
| **HOLD_EVIDENCE** | Source or pipeline owner; escalate by deadline. | Await or investigate missing proof; never fake PASS. |

These are **illustrative examples without fixed SLA clocks**: real deadlines belong in each product's service agreement. Even when severity does not page, **quality gates** still block critical data lacking sufficient proof.

## 4. PostgreSQL Dataset: Three Scopes × Two Windows

### 4.1. Assumed Scope Metadata

| Scope | Tier | Owner | Downstream Consumers | Purpose |
| --- | --- | --- | ---: | --- |
| `PAYMENT_CORE` | CRITICAL | `finops` | **4** | Settlement / monetary reconciliation. |
| `ORDER_API` | HIGH | `commerce` | **2** | Orders and fulfillment. |
| `CATALOG_FEED` | STANDARD | `catalog` | **1** | Catalog feeding search. |

Consumer counts reflect **dependency-graph reach in the fixture**, not proof that every consumer actually failed. Production uses versioned lineage catalogs, per-consumer criticality, usage depth, and measured exposure.

Two **event-time tumbling windows** on **2026-12-10**, timezone **`Asia/Ho_Chi_Minh (UTC+07)`**:

- **W1:** `[09:00,09:05)`, watermark closed at **09:11**, manifest finalized **09:12**, profile evaluated **09:15**.
- **W2:** `[09:05,09:10)`, watermark closed at **09:20**, manifest finalized **09:24**, profile evaluated **09:30**.

All six profiles sit **after their window and source manifest finalized**. Even so, W2 profiles **must never** serve as provisional numbers as-of 09:15: they describe the 09:30 snapshot, not data known at 09:15.

### 4.2. Dataset and Expectations

| Window | Scope | Expected | Unique Observed | Raw Deliveries | Missing Required | Invalid Domain | Verified Financial Mismatch | Unknown Ref | Late |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | `PAYMENT_CORE` | 1,000 | 1,000 | 1,010 | 0 | 0 | 0 | 0 | 0 |
| W1 | `ORDER_API` | 500 | 490 | 498 | 12 | 8 | 0 | 2 | 2 |
| W1 | `CATALOG_FEED` | 200 | 198 | 202 | 4 | 3 | 0 | 1 | 0 |
| W2 | `PAYMENT_CORE` | 1,000 | 940 | 952 | 1 | 0 | 2 | 4 | 15 |
| W2 | `ORDER_API` | 500 | 485 | 491 | 14 | 9 | 0 | 5 | 3 |
| W2 | `CATALOG_FEED` | 200 | 200 | 202 | 1 | 0 | 0 | 0 | 0 |

**Note on grain:** `missing_required`, `invalid_domain`, `unknown_ref`, and `late` represent **distinct logical events failing each rule category**, yet **one event can appear in multiple columns**. Never sum these columns to compute total unique affected events. `raw` and `unique` differ because the fixture assumes **exact non-conflicting technical retries**.

### 4.3. Precomputed Numbers for Self-Verification

| Scope/Window | Source Gap | Source Gap % | Missing % | Retries | Expected Severity |
| --- | ---: | ---: | ---: | ---: | --- |
| `PAYMENT_CORE/W1` | **0** | **0.00%** | **0.00%** | **10** | **NONE** |
| `ORDER_API/W1` | **10** | **2.00%** | **2.45%** | **8** | **SEV2** |
| `CATALOG_FEED/W1` | **2** | **1.00%** | **2.02%** | **4** | **SEV3** |
| `PAYMENT_CORE/W2` | **60** | **6.00%** | **0.11%** | **12** | **SEV1** |
| `ORDER_API/W2` | **15** | **3.00%** | **2.89%** | **6** | **SEV2** |
| `CATALOG_FEED/W2` | **0** | **0.00%** | **0.50%** | **2** | **NONE** |

**P/W2:** SEV1 fires not only for the 6% source gap, but also **2 verified financial mismatches**. **O/W1 and O/W2:** SEV2 persists across two windows. **C/W1:** SEV3 drops below threshold in W2; **never auto-resolve after a single window** when policy requires two clean windows.

## 5. PostgreSQL: Creating Scope Registry and Independent Manifests

Use PostgreSQL 14+; run snippets **within one SQL session** as they use temporary tables/views. No real Kafka or API is needed to reproduce the example.

### 5.1. Source, Owner, and Impact-Tier Registry

~~~sql
CREATE TEMP TABLE dq_scopes (
    scope_id text PRIMARY KEY,
    business_tier text NOT NULL CHECK (
        business_tier IN ('CRITICAL','HIGH','STANDARD')
    ),
    owner_team text NOT NULL,
    downstream_consumer_count integer NOT NULL
        CHECK (downstream_consumer_count >= 0)
);

INSERT INTO dq_scopes VALUES
    ('PAYMENT_CORE','CRITICAL','finops',4),
    ('ORDER_API','HIGH','commerce',2),
    ('CATALOG_FEED','STANDARD','catalog',1);
~~~

In production, `scope_id` contains or links to **tenant, source system, partition, contract version, and business impact tier**. Downstream lists must come from verified lineage rather than row counts.

### 5.2. Windows and Watermarks

~~~sql
CREATE TEMP TABLE dq_windows (
    window_id text PRIMARY KEY,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    watermark_closed_at timestamptz NOT NULL,
    CHECK (window_start < window_end)
);

INSERT INTO dq_windows VALUES
    ('W1',
     TIMESTAMPTZ '2026-12-10 09:00:00+07',
     TIMESTAMPTZ '2026-12-10 09:05:00+07',
     TIMESTAMPTZ '2026-12-10 09:11:00+07'),
    ('W2',
     TIMESTAMPTZ '2026-12-10 09:05:00+07',
     TIMESTAMPTZ '2026-12-10 09:10:00+07',
     TIMESTAMPTZ '2026-12-10 09:20:00+07');
~~~

`watermark_closed_at` here marks when the engine declared the window closed **under current policy**. In live streaming, watermarks depend on event-time progress, idleness, allowed lateness, and partition states—never simply wall-clock time reaching `window_end`.

### 5.3. Manifests with Independent Authority

~~~sql
CREATE TEMP TABLE dq_source_manifests (
    scope_id text NOT NULL
        REFERENCES dq_scopes(scope_id),
    window_id text NOT NULL
        REFERENCES dq_windows(window_id),
    expected_unique bigint NOT NULL
        CHECK (expected_unique >= 0),
    finalized_at timestamptz NOT NULL,
    source_manifest_version text NOT NULL,
    PRIMARY KEY (scope_id,window_id)
);

INSERT INTO dq_source_manifests VALUES
    ('PAYMENT_CORE','W1',1000,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','manifest-v1'),
    ('ORDER_API','W1',500,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','manifest-v1'),
    ('CATALOG_FEED','W1',200,
     TIMESTAMPTZ '2026-12-10 09:12:00+07','manifest-v1'),
    ('PAYMENT_CORE','W2',1000,
     TIMESTAMPTZ '2026-12-10 09:24:00+07','manifest-v1'),
    ('ORDER_API','W2',500,
     TIMESTAMPTZ '2026-12-10 09:24:00+07','manifest-v1'),
    ('CATALOG_FEED','W2',200,
     TIMESTAMPTZ '2026-12-10 09:24:00+07','manifest-v1');
~~~

**Never** run `COUNT(*)` on a target table to manufacture its own expected count. Authoritative sources may require **ID sets, offset ranges, checksums, amount sums, or tombstone/retraction versions**; equal counts never prove absences and extras aren't canceling out.

### 5.4. Checking Manifest Visibility As-Of Time

~~~sql
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 09:15:00+07'),
        (TIMESTAMPTZ '2026-12-10 09:30:00+07')
)
SELECT
    c.as_of,
    m.scope_id,
    m.window_id,
    CASE
        WHEN m.finalized_at <= c.as_of
            THEN m.expected_unique
        ELSE NULL
    END AS expected_visible_as_of,
    CASE
        WHEN m.finalized_at <= c.as_of
            THEN 'MANIFEST_FINAL'
        ELSE 'MANIFEST_PENDING'
    END AS manifest_state
FROM checkpoints c
CROSS JOIN dq_source_manifests m
ORDER BY c.as_of,m.scope_id,m.window_id;
~~~

At **09:15**, **W1** manifests are final while **W2** remains pending; at **09:30**, both are final. This checks **evidence visibility**, **not** W2's metrics as-of 09:15; never project W2 figures calculated at 09:30 backward into 09:15.

## 6. PostgreSQL: Six Scope Profiles and Invariants

### 6.1. Snapshot Profiles Matched to Windows

~~~sql
CREATE TEMP TABLE dq_window_profiles (
    scope_id text NOT NULL
        REFERENCES dq_scopes(scope_id),
    window_id text NOT NULL
        REFERENCES dq_windows(window_id),
    assessed_as_of timestamptz NOT NULL,
    raw_delivery_count bigint NOT NULL CHECK (raw_delivery_count >= 0),
    observed_unique bigint NOT NULL CHECK (observed_unique >= 0),
    missing_required_unique bigint NOT NULL
        CHECK (missing_required_unique >= 0),
    invalid_domain_unique bigint NOT NULL
        CHECK (invalid_domain_unique >= 0),
    confirmed_financial_mismatch_unique bigint NOT NULL
        CHECK (confirmed_financial_mismatch_unique >= 0),
    unknown_reference_unique bigint NOT NULL
        CHECK (unknown_reference_unique >= 0),
    late_unique bigint NOT NULL CHECK (late_unique >= 0),
    PRIMARY KEY (scope_id,window_id)
);

INSERT INTO dq_window_profiles VALUES
    ('PAYMENT_CORE','W1',
     TIMESTAMPTZ '2026-12-10 09:15:00+07',
     1010,1000,0,0,0,0,0),
    ('ORDER_API','W1',
     TIMESTAMPTZ '2026-12-10 09:15:00+07',
     498,490,12,8,0,2,2),
    ('CATALOG_FEED','W1',
     TIMESTAMPTZ '2026-12-10 09:15:00+07',
     202,198,4,3,0,1,0),
    ('PAYMENT_CORE','W2',
     TIMESTAMPTZ '2026-12-10 09:30:00+07',
     952,940,1,0,2,4,15),
    ('ORDER_API','W2',
     TIMESTAMPTZ '2026-12-10 09:30:00+07',
     491,485,14,9,0,5,3),
    ('CATALOG_FEED','W2',
     TIMESTAMPTZ '2026-12-10 09:30:00+07',
     202,200,1,0,0,0,0);
~~~

Each row is **one aggregated profile at a fixed as-of**, not an individual event. SQL cannot verify those 12 missing records are distinct if upstream supplied only counts without identities; the fixture **assumes upstream profiling accurately deduplicated, counted unique keys, and grouped rules**. Real systems must add ID-level evidence, source refs, and retry-conflict detection.

### 6.2. Checking Invariants Before Severity Assignment

~~~sql
CREATE TEMP VIEW dq_profile_evidence AS
SELECT
    p.*,
    s.business_tier,
    s.owner_team,
    s.downstream_consumer_count,
    w.window_start,
    w.window_end,
    w.watermark_closed_at,
    m.source_manifest_version,
    m.finalized_at AS manifest_finalized_at,
    CASE WHEN m.finalized_at <= p.assessed_as_of
         THEN m.expected_unique
         ELSE NULL
    END AS expected_visible,
    CASE
        WHEN p.raw_delivery_count < p.observed_unique
          OR p.missing_required_unique > p.observed_unique
          OR p.invalid_domain_unique > p.observed_unique
          OR p.confirmed_financial_mismatch_unique
                > p.observed_unique
          OR p.unknown_reference_unique > p.observed_unique
          OR p.late_unique > p.observed_unique
            THEN 'BLOCK_PROFILE_INVARIANT'
        WHEN p.assessed_as_of < w.watermark_closed_at
            THEN 'WINDOW_NOT_CLOSED'
        WHEN m.finalized_at > p.assessed_as_of
            THEN 'MANIFEST_NOT_FINAL'
        WHEN p.observed_unique > m.expected_unique
            THEN 'BLOCK_SOURCE_OVER_EXPECTED'
        ELSE 'EVALUABLE_FINAL_EVIDENCE'
    END AS evaluation_state
FROM dq_window_profiles p
JOIN dq_scopes s ON s.scope_id=p.scope_id
JOIN dq_windows w ON w.window_id=p.window_id
JOIN dq_source_manifests m
  ON m.scope_id=p.scope_id
 AND m.window_id=p.window_id;
~~~

**Crucial distinction:** `EVALUABLE_FINAL_EVIDENCE` only certifies **watermark closed, manifest valid, and counters evaluable per contract**. It **never** certifies the source arrived completely. For instance, `ORDER_API/W2` has a gap of 15 and still requires alerts and publication holds.

**Limitation beyond fixture:** if a manifest row is wholly absent, that final `INNER JOIN` drops the profile; production must use **`LEFT JOIN` + anti-join coverage** over expected scopes/windows, returning `HOLD_MISSING_MANIFEST_ROW`. In this fixture all six manifest/profile pairs exist, verified next.

### 6.3. Checking Zero Missing Scope/Window Pairs

~~~sql
SELECT
    s.scope_id,w.window_id,
    p.scope_id IS NOT NULL AS has_profile,
    m.scope_id IS NOT NULL AS has_manifest
FROM dq_scopes s
CROSS JOIN dq_windows w
LEFT JOIN dq_window_profiles p
  ON p.scope_id=s.scope_id
 AND p.window_id=w.window_id
LEFT JOIN dq_source_manifests m
  ON m.scope_id=s.scope_id
 AND m.window_id=w.window_id
WHERE p.scope_id IS NULL OR m.scope_id IS NULL
ORDER BY s.scope_id,w.window_id;
~~~

Fixture expects **0 rows**. Production adds manifests across all **mandatory tenants/partitions** rather than checking only scopes appearing in target output.

### 6.4. Metrics with Exact Denominators

~~~sql
CREATE TEMP VIEW dq_scope_metrics AS
SELECT
    e.*,
    e.raw_delivery_count - e.observed_unique
        AS exact_retry_copies,
    GREATEST(e.expected_visible - e.observed_unique,0)
        AS source_gap_count,
    ROUND(
        100.0*GREATEST(
            e.expected_visible-e.observed_unique,0
        )/NULLIF(e.expected_visible,0),2
    ) AS source_gap_pct,
    ROUND(
        100.0*e.missing_required_unique
            /NULLIF(e.observed_unique,0),2
    ) AS missing_required_pct,
    ROUND(
        100.0*e.invalid_domain_unique
            /NULLIF(e.observed_unique,0),2
    ) AS invalid_domain_pct
FROM dq_profile_evidence e;
~~~

When a source has `expected=0` and `observed=0`, `source_gap_pct` returns **NULL**, not 100% or 0%, unless empty-window rules specify otherwise. When `expected=0` yet `observed>0`, `evaluation_state=BLOCK_SOURCE_OVER_EXPECTED`.

### 6.5. Checking W1/W2 Figures

~~~sql
SELECT
    window_id,scope_id,business_tier,
    raw_delivery_count,observed_unique,expected_visible,
    exact_retry_copies,source_gap_count,
    source_gap_pct,missing_required_pct,
    confirmed_financial_mismatch_unique,
    evaluation_state
FROM dq_scope_metrics
ORDER BY window_id,scope_id;
~~~

All six rows must read `evaluation_state=EVALUABLE_FINAL_EVIDENCE`:

- **P/W1:** 1,010 raw, 1,000 unique, 10 exact retry copies, gap 0, missing 0%.
- **O/W1:** expected 500, unique 490, gap 10 = 2%; missing required 12/490 ≈ 2.45%.
- **C/W1:** expected 200, unique 198, gap 2 = 1%; missing 4/198 ≈ 2.02%.
- **P/W2:** expected 1,000, unique 940, gap 60 = 6%, verified mismatches 2.
- **O/W2:** gap 15 = 3%; missing 14/485 ≈ 2.89%.
- **C/W2:** `expected=unique=200`, gap 0, missing 1/200 = 0.50%.

**Never sum missing, invalid, and unknown counts and call that unique affected records**: without intersection/union over IDs, overlap remains unknown.

## 7. PostgreSQL: Assigning Severity and Priority Reasons

### 7.1. Severity Rules Combining Tier + Absolute Count + Ratio

~~~sql
CREATE TEMP VIEW dq_alert_decisions AS
WITH severity_rules AS (
    SELECT
        m.*,
        CASE
            WHEN evaluation_state <> 'EVALUABLE_FINAL_EVIDENCE'
                THEN 'HOLD_EVIDENCE'
            WHEN business_tier='CRITICAL'
             AND (
                  confirmed_financial_mismatch_unique >= 1
               OR (
                   expected_visible > 0
                   AND GREATEST(
                       expected_visible-observed_unique,0
                   )::numeric*100 >= expected_visible::numeric*5
               )
             )
                THEN 'SEV1'
            WHEN business_tier='HIGH'
             AND missing_required_unique >= 10
             AND observed_unique > 0
             AND missing_required_unique::numeric*100
                    >= observed_unique::numeric*2
                THEN 'SEV2'
            WHEN business_tier='STANDARD'
             AND missing_required_unique >= 3
             AND observed_unique > 0
             AND missing_required_unique::numeric*100
                    >= observed_unique::numeric*2
                THEN 'SEV3'
            ELSE 'NONE'
        END AS severity
    FROM dq_scope_metrics m
)
SELECT
    r.*,
    CASE
        WHEN severity='HOLD_EVIDENCE'
            THEN evaluation_state
        WHEN severity='SEV1'
         AND confirmed_financial_mismatch_unique>=1
            THEN 'CONFIRMED_FINANCIAL_MISMATCH'
        WHEN severity='SEV1'
            THEN 'SOURCE_GAP_CRITICAL'
        WHEN severity='SEV2'
            THEN 'MISSING_REQUIRED_HIGH'
        WHEN severity='SEV3'
            THEN 'MISSING_REQUIRED_STANDARD'
        ELSE 'BELOW_ALERT_THRESHOLD'
    END AS primary_reason,
    CASE severity
        WHEN 'SEV1' THEN 1
        WHEN 'SEV2' THEN 2
        WHEN 'SEV3' THEN 3
        WHEN 'NONE' THEN 99
        ELSE NULL
    END AS severity_rank
FROM severity_rules r;
~~~

Here `>=` is **inclusive**. Condition `missingRequired>=2%` evaluates via **`count*100 >= observed*2`**, never rounded percentages. `HOLD_EVIDENCE` is an **evidence-action state**, never ranked lower than `NONE`.

**In production, externalize this logic into a versioned policy registry carrying `effective_from/to, rule_id, threshold, min_count, tier, owner, approval_version`.** Writing `CASE` inline here makes contracts transparent and reproducible rather than encouraging hardcoding across all feeds.

### 7.2. Inspecting Decision Outputs

~~~sql
SELECT
    window_id,scope_id,
    business_tier,downstream_consumer_count,
    expected_visible,observed_unique,
    source_gap_count,missing_required_unique,
    missing_required_pct,
    confirmed_financial_mismatch_unique,
    severity,primary_reason
FROM dq_alert_decisions
ORDER BY window_id,scope_id;
~~~

| Window | Scope | Severity | Primary Reason |
| --- | --- | --- | --- |
| W1 | `PAYMENT_CORE` | **NONE** | `BELOW_ALERT_THRESHOLD` |
| W1 | `ORDER_API` | **SEV2** | `MISSING_REQUIRED_HIGH` |
| W1 | `CATALOG_FEED` | **SEV3** | `MISSING_REQUIRED_STANDARD` |
| W2 | `PAYMENT_CORE` | **SEV1** | `CONFIRMED_FINANCIAL_MISMATCH` |
| W2 | `ORDER_API` | **SEV2** | `MISSING_REQUIRED_HIGH` |
| W2 | `CATALOG_FEED` | **NONE** | `BELOW_ALERT_THRESHOLD` |

**P/W2's blast radius** cannot be reduced to “2 verified mismatches”: it also carries a **60-count gap**, **4 unresolved references**, **15 late records**, and **4 dependent consumers**. Yet equally **never** sum them into 81 business entities: sets overlap, and the gap is a count difference rather than verified IDs.

### 7.3. Retaining Secondary Findings Alongside Primary Reason

~~~sql
CREATE TEMP VIEW dq_window_findings AS

SELECT
    scope_id,window_id,
    'SOURCE_GAP'::text AS rule_id,
    source_gap_count AS finding_count
FROM dq_scope_metrics
WHERE source_gap_count > 0

UNION ALL

SELECT
    scope_id,window_id,
    'MISSING_REQUIRED',missing_required_unique
FROM dq_scope_metrics
WHERE missing_required_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'INVALID_DOMAIN',invalid_domain_unique
FROM dq_scope_metrics
WHERE invalid_domain_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'CONFIRMED_FINANCIAL_MISMATCH',
    confirmed_financial_mismatch_unique
FROM dq_scope_metrics
WHERE confirmed_financial_mismatch_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'UNKNOWN_REFERENCE',unknown_reference_unique
FROM dq_scope_metrics
WHERE unknown_reference_unique > 0

UNION ALL

SELECT
    scope_id,window_id,
    'LATE_EVENT',late_unique
FROM dq_scope_metrics
WHERE late_unique > 0;
~~~

Aggregated findings attach cleanly to alert evidence:

~~~sql
SELECT
    scope_id,window_id,
    STRING_AGG(
        rule_id||'='||finding_count,
        '; ' ORDER BY rule_id
    ) AS all_findings,
    COUNT(*) AS finding_types_present
FROM dq_window_findings
GROUP BY scope_id,window_id
ORDER BY window_id,scope_id;
~~~

**Never** use `SUM(finding_count)` as unique impacted keys. Computing unions requires a **record-level finding table with composite identities** and `COUNT(DISTINCT business_key)` per rule policy; if a source gap lacks an ID set, report **unknown missing identities**.

### 7.4. Independent Alert Severity and Data-Publication Gate

A strict publication policy may require:

~~~sql
CREATE TEMP VIEW dq_publication_gates AS
SELECT
    d.scope_id,d.window_id,d.severity,
    CASE
        WHEN d.evaluation_state <> 'EVALUABLE_FINAL_EVIDENCE'
            THEN 'HOLD_EVIDENCE'
        WHEN d.source_gap_count > 0
            THEN 'HOLD_SOURCE_GAP'
        WHEN d.missing_required_unique > 0
          OR d.invalid_domain_unique > 0
          OR d.confirmed_financial_mismatch_unique > 0
          OR d.unknown_reference_unique > 0
            THEN 'HOLD_QUALITY'
        WHEN d.late_unique > 0
            THEN 'HOLD_TIMELINESS'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM dq_alert_decisions d;

SELECT *
FROM dq_publication_gates
ORDER BY window_id,scope_id;
~~~

| Window | Scope | Alert Severity | Strict Publication Gate |
| --- | --- | --- | --- |
| W1 | `PAYMENT_CORE` | NONE | **`PASS_FULL`** |
| W1 | `ORDER_API` | SEV2 | **`HOLD_SOURCE_GAP`** |
| W1 | `CATALOG_FEED` | SEV3 | **`HOLD_SOURCE_GAP`** |
| W2 | `PAYMENT_CORE` | SEV1 | **`HOLD_SOURCE_GAP`** |
| W2 | `ORDER_API` | SEV2 | **`HOLD_SOURCE_GAP`** |
| W2 | `CATALOG_FEED` | NONE | **`HOLD_QUALITY`** |

C/W2 is pivotal: **no SEV3 alert fired** because `missing=1/200=0.5%`, yet **one record still lacks a required field**. When consumers require 100% completeness, the strict gate emits **`HOLD_QUALITY`**. **Alerting thresholds do not grant publication clearance.** Conversely, a low error percentage still demands SEV1 when critical monetary defects are verified.

In practice, **`PASS_PARTIAL`** after isolating quarantined records may be permitted under consumer contract; never turn `HOLD_QUALITY` into PASS without defining the publishable scope.

## 8. Alert Lifecycle: Open, Update, Recover, and Close

### 8.1. One Alert Episode Does Not Equal Every Breaching Window

Suppose `ORDER_API` misses required fields across both W1 and W2:

- W1 opens `SEV2`, primary reason `MISSING_REQUIRED_HIGH`.
- W2 remains `SEV2`, with missing rising from 12 to 14 and source gap from 10 to 15.
- **Do not fire two separate pages for one ongoing cause** absent a new incident.
- Update the existing incident with the new window, trend, SLA, affected scope, and recovery status.

An illustrative **dedup key**:

`(service,scope_id,rule_family,policy_version,tenant/partition_scope)`

For example: `(DATA_QUALITY,ORDER_API,MISSING_REQUIRED,alert-policy-v1,all-tenants)`.

Never use `window_id` alone as incident identity if grouping consecutive outages. Equally avoid `scope_id` alone when independent failures (e.g., source gap vs. confirmed financial mismatch) need distinct owners/runbooks.

### 8.2. Lifecycle States to Persist

| State | Meaning | Action |
| --- | --- | --- |
| **OPEN** | Evidence satisfies alert open condition. | Assign owner, severity, evidence, SLA. |
| **ACKNOWLEDGED** | Accountable party accepted, not necessarily fixed yet. | Continue tracking trends and deadlines. |
| **INVESTIGATING** | Pinpointing root cause and affected sources/scopes. | Add evidence and blast radius. |
| **MITIGATING** | Holding publish, rolling back, quarantining, or backfilling. | Track impact and correction versions. |
| **PENDING_CLEAR** | Metric dropped below clear threshold, awaiting stability. | Keep episode open; do not re-page. |
| **RESOLVED** | Meets clear criteria with verified remediation. | Record closure time, proof, and owner. |
| **REOPENED** | Same cause recurs per policy. | Increment reopen/episode counters; retain history. |
| **ESCALATED** | Impact/severity increased beyond prior level. | Re-page right route; log transition. |
| **SILENCED** | Notifications temporarily suppressed with reason and expiry. | **Never** delete findings or bypass gates. |

**Silencing/muting** affects **notification channels only**—it never turns a source gap or confirmed mismatch into PASS. Silencing SEV1 typically demands explicit approval and automatic expiration.

### 8.3. Hysteresis: Open Thresholds Differ from Close Thresholds

Example for `CATALOG_FEED`:

- **Open SEV3** when `missing_required_pct >= 2%` and `missing_required_unique >= 3`.
- **Eligible to begin clearing** when rate `< 1%`, zero new critical events, and manifest finalized.
- **Auto-close** only after **two consecutive finalized windows** below clear threshold under matching scope/policy version and complete evidence.

Per fixture:

| Window | Missing / Observed | Alert Threshold | Clear Threshold | Episode |
| --- | --- | --- | --- | --- |
| W1 | 4/198 ≈ **2.02%** | Breaches 2% and `count>=3` | No | **OPEN SEV3** |
| W2 | 1/200 = **0.50%** | Below trigger | Below 1% | **PENDING_CLEAR: 1/2** |
| W3 | No data yet | Unknown | Unknown | **Must not auto-RESOLVED** |

**Never invent W3 to claim recovery.** `RESOLVED` awaits a real subsequent window with verified manifests and quality evidence. Lower alert severity likewise never equals **`PASS` on the publication gate**: C/W2 still has one missing required field, holding strict gate at **`HOLD_QUALITY`**.

### 8.4. Why Hysteresis Prevents Alert Flapping

When metrics hover `1.99% → 2.01% → 1.98%`, a single 2% threshold flips alerts open/closed repeatedly. A 1% clear boundary plus two-window streak damps notification noise. However:

- Never use hysteresis to **delay response to confirmed critical defects**.
- Compute streaks over **matching source and policy**, never switching tenants/denominators mid-streak.
- If a window **lacks a manifest** or rules failed to execute, never count it as a clean window.
- Post-fix, retain **historical violation and timeliness breaches**, never erasing incident history.
- In streaming, early/provisional updates must never clear an episode opened from final evidence.

### 8.5. SQL: Simulating Actions Across Two Windows

~~~sql
CREATE TEMP VIEW dq_alert_lifecycle AS
WITH ordered AS (
    SELECT
        d.*,
        LAG(d.severity) OVER (
            PARTITION BY d.scope_id
            ORDER BY d.window_start
        ) AS previous_severity
    FROM dq_alert_decisions d
)
SELECT
    window_id,
    scope_id,
    business_tier,
    owner_team,
    severity,
    previous_severity,
    primary_reason,
    missing_required_unique,
    missing_required_pct,
    CASE
        WHEN severity='HOLD_EVIDENCE'
            THEN 'REQUIRE_EVIDENCE_REVIEW'
        WHEN severity='NONE'
         AND previous_severity IS NULL
            THEN 'NO_INCIDENT'
        WHEN severity='NONE'
         AND previous_severity='NONE'
            THEN 'NO_INCIDENT'
        WHEN severity='NONE'
            THEN 'PENDING_CLEAR_1_OF_2'
        WHEN previous_severity IS NULL
          OR previous_severity IN ('NONE','HOLD_EVIDENCE')
            THEN 'OPEN_INCIDENT'
        WHEN severity=previous_severity
            THEN 'UPDATE_EXISTING'
        ELSE 'REVIEW_SEVERITY_CHANGE'
    END AS recommended_action
FROM ordered;
~~~

Expected:

| Scope | W1 | W2 |
| --- | --- | --- |
| **`PAYMENT_CORE`** | NONE → **`NO_INCIDENT`** | SEV1 → **`OPEN_INCIDENT`** |
| **`ORDER_API`** | SEV2 → **`OPEN_INCIDENT`** | SEV2 → **`UPDATE_EXISTING`** |
| **`CATALOG_FEED`** | SEV3 → **`OPEN_INCIDENT`** | NONE → **`PENDING_CLEAR_1_OF_2`** |

**Scope of this view:** the fixture has **one dominant incident family per scope**. Live systems handling multiple independent rule families partition by **`(scope,rule_family,policy_version)`**, tracking severities and lifecycles independently rather than folding a new uniqueness defect into an old missing-field episode merely because both share one scope.

### 8.6. Alert Deduplication Differs from Source-Event Deduplication

- **Source dedup:** verifies logical event IDs and versions so technical retries do not multiply business counts.
- **Finding aggregation:** groups logical events sharing a defect within a scope/window.
- **Alert dedup:** groups consecutive windows/updates of the **same episode** to avoid repeat pages.
- **Incident correlation:** multiple alert families sharing a root cause (deploy/schema break) may link under **one parent incident**, while keeping child findings intact.

Never confuse alert dedup with `SELECT DISTINCT` on raw records; and never delete W2 error counts when suppressing a redundant second notification.

## 9. True Blast Radius: Never Sum Ambiguous Counts

### 9.1. Count the Right “Impact” Layer

For `PAYMENT_CORE/W2`:

- **60** is the count gap between manifest 1,000 and unique observed 940.
- **2** is logical events with **confirmed financial mismatches**.
- **1** event missing a required field.
- **4** events lacking sufficient reference evidence.
- **15** events past the fixture's lateness threshold.
- **4 downstream consumers** registered as dependencies.

Those are **six distinct evidence layers**. Never sum `60+2+1+4+15` into 82 affected events, because:

1. Missing/late/reference/mismatch sets can overlap.
2. `source_gap_count` is an aggregate delta, **not a known set of IDs**.
3. `downstream_consumer_count` has a different unit than event count.
4. We do not know whether all four consumers actually **ingested** W2 yet.
5. We lack authoritative amounts to quantify monetary exposure.

Well-designed alerts report **known confirmed** vs. **potential impact** separately. Where consumers ingested data, attach delivery/sink logs to confirm **actual exposure**.

### 9.2. Separating Three Impact Types

| Impact Type | Question | Evidence |
| --- | --- | --- |
| **Confirmed** | Which records are verified defective? | Case IDs, truth records, rule versions. |
| **Potential** | Which scope is at risk? | Partitions/windows, manifest gaps, dependency graphs. |
| **Realized** | Which consumers used bad data and what harm occurred? | Publish logs, downstream lineage, reconciliation, owner confirmations. |

Severity often relies on **potential impact risk** to trigger early mitigation rather than waiting for realized damage. In postmortems, however, never present potential estimates as realized loss.

### 9.3. Blast Radius When One Source Feeds Multiple Consumers

Suppose `PAYMENT_CORE` feeds four consumers: ledger, settlement report, reconciliation view, and audit extract. The source scope is final yet misses 60 events. To scope blast radius:

1. Inspect producer snapshots, manifests, and source partitions.
2. Enumerate consumers from a **versioned dependency graph**.
3. Check which consumers read W2 vs. an earlier snapshot.
4. Identify cached or derived downstream aggregates.
5. Identify affected unique keys and watermarks/versions.
6. If already published, flag versions needing **retraction/correction**.
7. Prioritize SLAs, remediation order, and owners by consumer criticality.

**Never** assume `downstream_count=4` means “4 systems definitely hold wrong outputs” without delivery evidence.

### 9.4. Quality Findings Can Propagate to Descendants

If a customer master table suffers broken keys/references, impact can exceed master row counts because many orders join to each customer. Compute **affected downstream keys or aggregates** via lineage, avoiding double-counting when children reference multiple parents. Single-row partition profiles lack the detail for descendant blast radius—open drill-downs with record-level findings and timestamps.

## 10. Actionable Alert Payloads

### 10.1. SEV1 Example on `PAYMENT_CORE/W2`

~~~text
DATA_QUALITY / INCIDENT_OPEN
alert_policy=quality-monitoring-policy-v1
service=DATA_QUALITY
scope_id=PAYMENT_CORE
business_tier=CRITICAL
owner_team=finops
event_time_window=W2:[2026-12-10T09:05,09:10)+07:00
assessed_as_of=2026-12-10T09:30:00+07:00
watermark_closed_at=2026-12-10T09:20:00+07:00
source_manifest_version=manifest-v1
source_manifest_finalized_at=2026-12-10T09:24:00+07:00
severity=SEV1
primary_reason=CONFIRMED_FINANCIAL_MISMATCH
expected_unique=1000
observed_unique=940
source_gap_count=60
source_gap_pct=6.00%
confirmed_financial_mismatch_unique=2
missing_required_unique=1
unknown_reference_unique=4
late_unique=15
raw_deliveries=952
exact_retry_copies=12
downstream_consumer_count=4
impact_confirmed=2_verified_financial_mismatch_events
impact_potential=60_source_count_gap_not_yet_ID_resolved
impact_realized=NOT_YET_CONFIRMED
publication_gate=HOLD_SOURCE_GAP
incident_action=OPEN_INCIDENT
next_action=freeze_unapproved_publish_reconcile_source_IDs_and_amounts
~~~

Never put customer IDs, account numbers, sensitive amounts, or PII into shared logs. Owners inspect protected evidence details under role-based access. Incidents hold **pointers/references to evidence** rather than copying raw payloads.

### 10.2. Incident Update Example on `ORDER_API`

~~~text
DATA_QUALITY / INCIDENT_UPDATE
incident_key=DATA_QUALITY:ORDER_API:MISSING_REQUIRED:policy-v1
scope_id=ORDER_API
previous_window=W1
current_window=W2
previous_severity=SEV2
current_severity=SEV2
owner_team=commerce
previous_missing=12/490=2.45%
current_missing=14/485=2.89%
previous_source_gap=10/500=2.00%
current_source_gap=15/500=3.00%
downstream_consumer_count=2
notification_action=UPDATE_EXISTING_NOT_NEW_PAGE
publication_gate=HOLD_SOURCE_GAP
next_action=check_upstream_missing_fields_and_source_manifest_gap
~~~

**Never emit just “error rate increased 0.44 percentage points”** while omitting source counts, affected scope, or rule versions. Shifts reflect denominators, new sources, or updated rules—here **`12/490 → 14/485`** shifted both numerator and denominator.

### 10.3. Recovering SEV3 Example

~~~text
DATA_QUALITY / PENDING_CLEAR
incident_key=DATA_QUALITY:CATALOG_FEED:MISSING_REQUIRED:policy-v1
last_open_window=W1
latest_evaluated_window=W2
previous_missing_rate=4/198=2.02%
current_missing_rate=1/200=0.50%
open_threshold=missing_rate>=2% AND missing_count>=3
clear_threshold=missing_rate<1% for_2_finalized_windows
current_clean_window_streak=1
incident_state=PENDING_CLEAR
publish_gate=HOLD_QUALITY
notification_action=SUPPRESS_REPEAT_SEV3_PAGE_RETAIN_OPEN_EPISODE
next_action=await_another_finalized_window_and_confirm_required_field_fix
~~~

One clean window meeting **severity clear criteria** does not imply 100% spotless data. The lone remaining bad record may still need quarantining, conditional publishing, or repair prior to full publication.

## 11. Alert Policy Registry Design Template

In production, hardcoding all `CASE` logic in SQL becomes unmaintainable at scale. Use versioned configuration:

| Field | Purpose |
| --- | --- |
| `policy_id/version` | Stable identifier for the alert contract. |
| `effective_from/to` | Effective dates per tenant/source; zero overlaps. |
| `scope_matcher` | Source, tenant, partition, domain, region. |
| `business_tier` | `CRITICAL`/`HIGH`/`STANDARD` confirmed by owner. |
| `dimension/rule_family` | Completeness, validity, accuracy, uniqueness, etc. |
| `metric_name/grain` | Distinct eligible event, window, field, reference. |
| `denominator_source` | Manifest expected, observed unique, relevant eligible. |
| `open_threshold` | Ratio, minimum count, and hard triggers. |
| `close_threshold` | Recovery boundary and required clean streak. |
| `min_sample_size` | Guards against small-sample volatility. |
| `evidence_requirement` | Manifests, truth, references, watermarks, source IDs. |
| `severity_mapping` | SEV1/2/3 rules and hard overrides. |
| `downstream_impact_tier` | Consumer dependencies / critical paths. |
| `owner/escalation_route` | On-call, queues, and approvals. |
| `dedup_key_pattern` | Episode identity distinct from window identity. |
| `notification_cooldown` | Curbs page noise without waiving remediation. |
| `silence_approval_policy` | Who can silence and maximum TTL. |
| `publish_gate_policy` | Hard blocks, partial publishes, quarantines. |
| `audit_reference` | Change ticket/approver, rule and source snapshots. |

**Changing policy changes alert meaning.** An incident opened under `policy-v1` preserves v1; never rewrite history under `policy-v2` without an explicit **re-evaluation/correction revision**.

### 11.1. Governed Override Rules

Never take the lowest severity across findings or average severities:

- With a **confirmed critical mismatch**, keep SEV1 per policy even when missing-rate is tiny.
- When source gaps lack finalized manifests, hold **`HOLD_EVIDENCE`** rather than inventing SEV0.
- When defects stay strictly inside a sandbox/test tenant outside production, do not page production on-call; log proper scope and test gates.
- When many critical consumers depend on a broken upstream feed, **escalate incident severity** per blast radius with evidence and approval.
- When routine signals hug thresholds, suppression/hysteresis dampens pages without ever lowering hard quality gates.

**Severity overrides** must persist separately (`auto_severity`, `effective_severity`, `override_reason`, `approver`, `effective_at`) rather than mutating rule outputs.

## 12. Controlling Alert Noise

### 12.1. Common Causes of Alert Fatigue

- One outage firing 1,000 per-row alerts instead of one incident with affected count.
- Using raw deliveries as denominator so retry storms inflate metrics.
- Missing minimum counts, turning a 1-row sample into a 100% alarm.
- Treating provisional windows as final, causing repeated flips.
- Silently altering policies or denominators across runs without versions.
- Missing owners, dumping every alert into a shared noise channel.
- Overlapping rules paging separately for the same root cause.
- Missing ACK/RESOLVE states, re-paging already assigned work.
- “Auto-clearing” alerts before manifests even finalize.
- Indefinite mutes hiding critical defects indefinitely.

### 12.2. Separating Detection from Notification

A clean separation of concerns:

**Detection record:** append-only with as-of, rule version, evidence, and affected scope; written whenever rules run.

**Alert episode state:** open/update/pending-clear/escalated/resolved with its own dedup key and owner.

**Notification delivery:** pages/tickets/emails/webhooks governed by severity and cooldowns, idempotent on event ID/revision.

**Publication gate:** independent, immune to silences or ACKs.

**Audit:** tracks severity overrides, silences, partial-publish approvals, and recoveries.

This explains keeping `dq_scope_metrics`, `dq_alert_decisions`, `dq_publication_gates`, and `dq_alert_lifecycle` distinct: each answers a separate question.

### 12.3. Avoid Masking Incidents Inside “One Giant Mega-Alert”

Correlation can link alerts under one parent root incident while retaining:

- Distinct rule violations and affected sources.
- Pre- and post-remediation counts.
- Dependent owners and consumers.
- Per-family thresholds and severities.
- Parent incident ID and child alert IDs.
- Ability to close a fixed child even while the parent remains open.
- Notification fanout and dispatch history.

One major incident can span a SEV1 payment mismatch and a SEV3 catalog NULL spike. Never average severities or let the catalog's primary reason represent the whole incident.

## 13. Escalation and Scenario Runbooks

### 13.1. SEV1: Financial Mismatch and Source Gap

**Scenario:** `PAYMENT_CORE/W2` shows 2 verified mismatch events, manifest gap 60/1,000, and four downstream dependencies.

Runbook:

1. Halt **unapproved full publication** for the affected window/partition.
2. Notify finance on-call and critical downstream owners.
3. Preserve raw logs, source manifests, source event IDs, amount totals, and snapshot/version metadata.
4. Confirm the **2 mismatches** against authoritative truth receipts/ledgers.
5. Trace the **60 gap** via ID lists/offset ranges—separating un-emitted producer events, ingestion drops, and transform filters.
6. Confirm all 12 exact retries are benign without conflicting payloads.
7. Check whether any downstream consumers **already ingested the bad version**.
8. Quantify **confirmed / potential / realized** blast radius separately.
9. Run idempotent backfill/replay and transactional/compensating updates per contract.
10. Reconcile source counts, key sets, amount checksums, field validity, and SLAs.
11. Issue correction revisions/retractions if consumers saw prior outputs.
12. Release/resolve only with evidence and approvals; **preserve historical SLA breaches** despite late recovery.

### 13.2. SEV2: Missing Fields Persisting Across Two Windows

**Scenario:** `ORDER_API` W1→W2 runs `12/490 → 14/485` missing required fields; manifest gap `10 → 15`.

Runbook:

1. Maintain **one incident** linked to both snapshot evidences.
2. Pinpoint missing fields, owners, tenants, and source partitions.
3. Diff schema mappings, recent deploys, CDC/versions, and validation rules.
4. Check if any consumer relies on that field for fulfillment or fraud detection.
5. Separate missing fields on arrived records from unarrived source gaps.
6. Never fill NULLs with fake defaults merely to cross thresholds.
7. Re-ingest/rebuild impacted partitions with versioning where permitted.
8. Reconcile keys/records and update backlog metrics.
9. Emit incident updates carrying **exact numerators/denominators** per window.
10. If exposure reaches critical consumers, perform an **evidence-backed escalation**.

### 13.3. SEV3: Catalog Drops Below Threshold

**Scenario:** `CATALOG_FEED` W1 missed 4/198, W2 drops to 1/200.

Runbook:

1. Transition episode to **`PENDING_CLEAR 1/2`** without firing a new SEV3 page.
2. Confirm W2 has finalized source manifests and clean profile invariants.
3. Verify the W1 defect was fixed upstream rather than masked by population shift.
4. Keep the single remaining invalid record in **quality hold/quarantine** if full publication demands completeness.
5. Watch the next window W3; never assume recovery prematurely.
6. If errors spike again before W3 clears, reset the clean streak and update the incident.
7. After two finalized clean windows and owner sign-off, close per runbook.
8. Log distinct affected keys, before/after percentages, and source versions.

### 13.4. Delayed Manifest Incident

If W2 passes deadline while its manifest stays unfinalized:

- Report `MANIFEST_NOT_FINAL` alongside **time since `window_end`** and source owner.
- Keep `expected_unique=NULL` without a finalized manifest; never infer expected from arrived counts.
- Never report **final source gap** as “0 missing records”.
- Past readiness deadline, open a **timeliness/dependency-evidence** alert per dedicated policy.
- Once the manifest arrives, re-evaluate source gaps/quality on the same snapshot and record a revision.
- Timeliness incidents and data-gap incidents can **coexist**; one never replaces the other.

## 14. Java 17+: Evaluating Severity, Publication Gates, and Episodes

The Java snippet uses standard Java 17 libraries. Records model the **scope registry** and **source-evidenced profiles**, returning **severity**, **primary reason**, and **publication gate** independently. Java **does not directly read Kafka/SQL or certify business truth**; it assumes manifests and counters passed required identity/lineage checks.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SeverityAndBlastRadiusQualityGate {

    enum Tier { CRITICAL, HIGH, STANDARD }
    enum Severity { HOLD_EVIDENCE, SEV1, SEV2, SEV3, NONE }
    enum Gate {
        HOLD_EVIDENCE, HOLD_SOURCE_GAP,
        HOLD_QUALITY, HOLD_TIMELINESS, PASS_FULL
    }

    record Scope(
        String id, Tier tier,
        String owner, int downstreamConsumers
    ) {}

    record Profile(
        String scopeId,
        String windowId,
        Instant assessedAsOf,
        Instant watermarkClosedAt,
        Instant manifestFinalizedAt,
        long expectedUnique,
        long rawDeliveryCount,
        long observedUnique,
        long missingRequiredUnique,
        long invalidDomainUnique,
        long confirmedFinancialMismatchUnique,
        long unknownReferenceUnique,
        long lateUnique
    ) {}

    record Decision(
        String scopeId, String windowId,
        Tier tier, String owner, int downstreamConsumers,
        Severity severity,
        String primaryReason,
        Gate publicationGate,
        long sourceGapCount,
        long exactRetryCopies
    ) {}

    static boolean atLeastPercent(
        long numerator, long denominator, int percent
    ) {
        if (denominator <= 0) return false;
        // BigDecimal prevents overflow on large BIGINT multiplication.
        BigDecimal lhs = BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100));
        BigDecimal rhs = BigDecimal.valueOf(denominator)
            .multiply(BigDecimal.valueOf(percent));
        return lhs.compareTo(rhs) >= 0;
    }

    static boolean invalidProfile(Scope s, Profile p) {
        if (s == null || p == null
                || p.scopeId() == null || p.windowId() == null
                || p.assessedAsOf() == null
                || p.watermarkClosedAt() == null
                || p.manifestFinalizedAt() == null
                || p.expectedUnique() < 0
                || p.rawDeliveryCount() < 0
                || p.observedUnique() < 0
                || p.rawDeliveryCount() < p.observedUnique()
                || p.observedUnique() > p.expectedUnique()
                || s.downstreamConsumers() < 0) {
            return true;
        }

        List<Long> findings = List.of(
            p.missingRequiredUnique(),
            p.invalidDomainUnique(),
            p.confirmedFinancialMismatchUnique(),
            p.unknownReferenceUnique(),
            p.lateUnique()
        );
        return findings.stream().anyMatch(x ->
            x < 0 || x > p.observedUnique()
        );
    }

    static Decision evaluate(Scope scope, Profile p) {
        String id = p == null ? "UNKNOWN" : p.scopeId();
        String window = p == null ? "UNKNOWN" : p.windowId();

        if (invalidProfile(scope,p)) {
            // Production may define a dedicated BLOCK_INVARIANT
            // state; this demo uses HOLD_EVIDENCE with explicit reason.
            return new Decision(
                id,window,
                scope == null ? Tier.STANDARD : scope.tier(),
                scope == null ? "UNKNOWN" : scope.owner(),
                scope == null ? 0 : scope.downstreamConsumers(),
                Severity.HOLD_EVIDENCE,
                "BLOCK_PROFILE_INVARIANT",
                Gate.HOLD_EVIDENCE,0,0
            );
        }

        long gap = p.expectedUnique()-p.observedUnique();
        long retries = p.rawDeliveryCount()-p.observedUnique();

        if (p.assessedAsOf().isBefore(p.watermarkClosedAt())
                || p.assessedAsOf().isBefore(
                    p.manifestFinalizedAt())) {
            return new Decision(
                scope.id(),p.windowId(),scope.tier(),
                scope.owner(),scope.downstreamConsumers(),
                Severity.HOLD_EVIDENCE,
                "WINDOW_OR_MANIFEST_NOT_FINAL",
                Gate.HOLD_EVIDENCE,gap,retries
            );
        }

        Severity severity = Severity.NONE;
        String reason = "BELOW_ALERT_THRESHOLD";

        if (scope.tier()==Tier.CRITICAL
                && (
                    p.confirmedFinancialMismatchUnique() >= 1
                    || atLeastPercent(
                        gap,p.expectedUnique(),5
                    )
                )) {
            severity = Severity.SEV1;
            reason = p.confirmedFinancialMismatchUnique() >= 1
                ? "CONFIRMED_FINANCIAL_MISMATCH"
                : "SOURCE_GAP_CRITICAL";
        } else if (scope.tier()==Tier.HIGH
                && p.missingRequiredUnique() >= 10
                && atLeastPercent(
                    p.missingRequiredUnique(),
                    p.observedUnique(),2
                )) {
            severity = Severity.SEV2;
            reason = "MISSING_REQUIRED_HIGH";
        } else if (scope.tier()==Tier.STANDARD
                && p.missingRequiredUnique() >= 3
                && atLeastPercent(
                    p.missingRequiredUnique(),
                    p.observedUnique(),2
                )) {
            severity = Severity.SEV3;
            reason = "MISSING_REQUIRED_STANDARD";
        }

        // Gate operates independently of whether severity pages.
        Gate gate;
        if (gap > 0) {
            gate = Gate.HOLD_SOURCE_GAP;
        } else if (
            p.missingRequiredUnique() > 0
            || p.invalidDomainUnique() > 0
            || p.confirmedFinancialMismatchUnique() > 0
            || p.unknownReferenceUnique() > 0
        ) {
            gate = Gate.HOLD_QUALITY;
        } else if (p.lateUnique() > 0) {
            gate = Gate.HOLD_TIMELINESS;
        } else {
            gate = Gate.PASS_FULL;
        }

        return new Decision(
            scope.id(),p.windowId(),scope.tier(),
            scope.owner(),scope.downstreamConsumers(),
            severity,reason,gate,gap,retries
        );
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static String lifecycle(
        Severity previous, Severity current
    ) {
        if (current==Severity.HOLD_EVIDENCE)
            return "REQUIRE_EVIDENCE_REVIEW";
        if (current==Severity.NONE) {
            return previous==null || previous==Severity.NONE
                ? "NO_INCIDENT" : "PENDING_CLEAR_1_OF_2";
        }
        if (previous==null
                || previous==Severity.NONE
                || previous==Severity.HOLD_EVIDENCE)
            return "OPEN_INCIDENT";
        return current==previous
            ? "UPDATE_EXISTING"
            : "REVIEW_SEVERITY_CHANGE";
    }

    public static void main(String[] args) {
        Map<String,Scope> scopes = Map.of(
            "PAYMENT_CORE",
            new Scope("PAYMENT_CORE",Tier.CRITICAL,"finops",4),
            "ORDER_API",
            new Scope("ORDER_API",Tier.HIGH,"commerce",2),
            "CATALOG_FEED",
            new Scope("CATALOG_FEED",Tier.STANDARD,"catalog",1)
        );

        Instant asOfW1 = Instant.parse(
            "2026-12-10T02:15:00Z");
        Instant asOfW2 = Instant.parse(
            "2026-12-10T02:30:00Z");
        Instant closedW1 = Instant.parse(
            "2026-12-10T02:11:00Z");
        Instant closedW2 = Instant.parse(
            "2026-12-10T02:20:00Z");
        Instant manifestW1 = Instant.parse(
            "2026-12-10T02:12:00Z");
        Instant manifestW2 = Instant.parse(
            "2026-12-10T02:24:00Z");

        List<Profile> data = List.of(
            new Profile(
                "PAYMENT_CORE","W1",
                asOfW1,closedW1,manifestW1,
                1000,1010,1000,0,0,0,0,0
            ),
            new Profile(
                "ORDER_API","W1",
                asOfW1,closedW1,manifestW1,
                500,498,490,12,8,0,2,2
            ),
            new Profile(
                "CATALOG_FEED","W1",
                asOfW1,closedW1,manifestW1,
                200,202,198,4,3,0,1,0
            ),
            new Profile(
                "PAYMENT_CORE","W2",
                asOfW2,closedW2,manifestW2,
                1000,952,940,1,0,2,4,15
            ),
            new Profile(
                "ORDER_API","W2",
                asOfW2,closedW2,manifestW2,
                500,491,485,14,9,0,5,3
            ),
            new Profile(
                "CATALOG_FEED","W2",
                asOfW2,closedW2,manifestW2,
                200,202,200,1,0,0,0,0
            )
        );

        List<Severity> expectedSeverity = List.of(
            Severity.NONE,Severity.SEV2,Severity.SEV3,
            Severity.SEV1,Severity.SEV2,Severity.NONE
        );
        List<Gate> expectedGate = List.of(
            Gate.PASS_FULL,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_SOURCE_GAP,
            Gate.HOLD_QUALITY
        );
        List<String> expectedLifecycle = List.of(
            "NO_INCIDENT",
            "OPEN_INCIDENT",
            "OPEN_INCIDENT",
            "OPEN_INCIDENT",
            "UPDATE_EXISTING",
            "PENDING_CLEAR_1_OF_2"
        );

        Map<String,Severity> previousByScope = new HashMap<>();
        long totalRaw=0,totalUnique=0,totalGap=0;
        int sev1=0,sev2=0,sev3=0;

        for (int i=0;i<data.size();i++) {
            Profile profile = data.get(i);
            Decision d = evaluate(
                scopes.get(profile.scopeId()),profile
            );
            String action = lifecycle(
                previousByScope.get(profile.scopeId()),
                d.severity()
            );

            System.out.printf(
                "%s/%s severity=%s reason=%s gap=%d "
                + "retries=%d gate=%s action=%s%n",
                d.scopeId(),d.windowId(),d.severity(),
                d.primaryReason(),d.sourceGapCount(),
                d.exactRetryCopies(),d.publicationGate(),action
            );

            require(
                d.severity()==expectedSeverity.get(i),
                "SEVERITY_MISMATCH_" + profile.scopeId()
            );
            require(
                d.publicationGate()==expectedGate.get(i),
                "GATE_MISMATCH_" + profile.scopeId()
            );
            require(
                action.equals(expectedLifecycle.get(i)),
                "LIFECYCLE_MISMATCH_" + profile.scopeId()
            );

            previousByScope.put(
                profile.scopeId(),d.severity()
            );
            totalRaw += profile.rawDeliveryCount();
            totalUnique += profile.observedUnique();
            totalGap += d.sourceGapCount();

            switch (d.severity()) {
                case SEV1 -> sev1++;
                case SEV2 -> sev2++;
                case SEV3 -> sev3++;
                default -> { }
            }
        }

        System.out.println(
            "raw="+totalRaw+" unique="+totalUnique
            +" gap="+totalGap
            +" SEV1="+sev1+" SEV2="+sev2+" SEV3="+sev3
        );

        // Across W1+W2:
        // raw=3355 unique=3313 gap=87
        // SEV1=1 SEV2=2 SEV3=1

        require(totalRaw==3355,"RAW_TOTAL");
        require(totalUnique==3313,"UNIQUE_TOTAL");
        require(totalGap==87,"GAP_TOTAL");
        require(sev1==1 && sev2==2 && sev3==1,
            "SEVERITY_TOTALS");

        // Confirm rule v1 rejects W2 profile when
        // as-of precedes watermark closure / manifest finalization.
        Profile w2 = data.get(3);
        Profile notFinal = new Profile(
            w2.scopeId(),w2.windowId(),
            Instant.parse("2026-12-10T02:15:00Z"),
            w2.watermarkClosedAt(),
            w2.manifestFinalizedAt(),
            w2.expectedUnique(),
            w2.rawDeliveryCount(),w2.observedUnique(),
            w2.missingRequiredUnique(),
            w2.invalidDomainUnique(),
            w2.confirmedFinancialMismatchUnique(),
            w2.unknownReferenceUnique(),w2.lateUnique()
        );
        Decision pending = evaluate(
            scopes.get("PAYMENT_CORE"),notFinal
        );
        require(
            pending.severity()==Severity.HOLD_EVIDENCE,
            "FINALITY_GATE"
        );
        // NOTE: Above only tests evidence-finality state on a
        // control profile; it does NOT imply W2's 09:30 counts
        // existed at 09:15.
    }
}
~~~

### 14.1. Expected Java Output

| Scope/Window | Severity | Primary Reason | Source Gap | Exact Retry Copies | Gate | Lifecycle |
| --- | --- | --- | ---: | ---: | --- | --- |
| `PAYMENT_CORE/W1` | NONE | `BELOW_ALERT_THRESHOLD` | 0 | 10 | `PASS_FULL` | `NO_INCIDENT` |
| `ORDER_API/W1` | SEV2 | `MISSING_REQUIRED_HIGH` | 10 | 8 | `HOLD_SOURCE_GAP` | `OPEN_INCIDENT` |
| `CATALOG_FEED/W1` | SEV3 | `MISSING_REQUIRED_STANDARD` | 2 | 4 | `HOLD_SOURCE_GAP` | `OPEN_INCIDENT` |
| `PAYMENT_CORE/W2` | SEV1 | `CONFIRMED_FINANCIAL_MISMATCH` | 60 | 12 | `HOLD_SOURCE_GAP` | `OPEN_INCIDENT` |
| `ORDER_API/W2` | SEV2 | `MISSING_REQUIRED_HIGH` | 15 | 6 | `HOLD_SOURCE_GAP` | `UPDATE_EXISTING` |
| `CATALOG_FEED/W2` | NONE | `BELOW_ALERT_THRESHOLD` | 0 | 2 | `HOLD_QUALITY` | `PENDING_CLEAR_1_OF_2` |

Across all six profiles: **3,355 raw deliveries**, **3,313 unique events**, **42 exact retry copies**, **87 source-gap count**. There are **4 window-level alert decisions** to open/update (1 SEV1, 2 SEV2, 1 SEV3), yet only **3 new incident episodes** (PAYMENT/W2, ORDER/W1, CATALOG/W1). ORDER/W2 updates the existing episode, while CATALOG/W2 stays open in pending-clear.

### 14.2. Additions Required for Production Java

- **Independent source manifests** supplying expected IDs/partition ranges, timestamps, and signatures/versions.
- Raw/unique counting matching **contract event identities**, detecting retry payload conflicts and CDC updates.
- Persistent **evaluation states** by watermark/allowed lateness/as-of rather than inferring retrospectively after updates.
- **Business tiers** and owners sourced from an authoritative catalog rather than unverified user payloads.
- Hard checks across quality dimensions, not just risk thresholds.
- Unit- and version-aware rate calculations and threshold rules, validated for SQL/Java parity.
- Transactional sinks and idempotency keys preventing duplicate pages or published records.
- Durable alert **history/revisions** in DB rather than an in-memory worker `previousByScope`.
- Hysteresis requiring **at least two finalized clean windows**, not treating the demo `lifecycle` helper as a full resolver.
- Managing multiple alert families per scope, tenant, and policy instead of one severity per scope globally.
- Service-owner SLAs/approvals, PII controls, and evidence security.

## 15. Designing Explainable Monitoring Dashboards

### 15.1. Three Distinct Metric Groups

**Group 1 — Data-quality signals:**

- `source_expected_unique`, `observed_unique`, `source_gap_count/pct`.
- `missing_required_unique/pct` and `invalid_domain_unique/pct`.
- `confirmed_accuracy_mismatch_unique`, `unknown_reference_unique`.
- `duplicate_business_key_groups` and `conflicting_payload_keys`.
- `late_unique`, `manifest_finalization_lag`, `watermark_lag`.
- `reference/field_rule_coverage` and unknown rates.

**Group 2 — Impact and controls:**

- `business_tier`, `downstream_consumer_count`, and critical consumer IDs.
- `confirmed_affected_keys`, `potential_scope_count`, realized downstream exposure.
- `quality_gate=PASS/HOLD/BLOCK`, quarantine/hold counts and ages.
- `source_manifest_status`, `evaluation_state`, and `policy_version`.
- `recovery_progress`, impacted partitions, and unresolved critical findings.

**Group 3 — Alerting effectiveness:**

- `incident_opened/updated/escalated/resolved`.
- Independently reviewed `false_alert_rate`, `missed_critical_incidents`.
- `pages_per_incident` and deduplicated notification counts.
- `time_to_ack`, `time_to_mitigate`, `time_to_resolve`.
- `pending_clear_window_count`, `reopen_count`.
- `owner_assignment_coverage`, `runbook_coverage`.
- `alert_fatigue_by_team` and suppressed critical alerts.
- `SLA_breach_count` **never erased upon incident recovery**.

These serve three distinct purposes. Never label a pipeline “100% healthy” because incidents=0: rules may be **disabled**, manifests absent, alerts silenced, or sources empty.

### 15.2. Layering Dashboards to Prevent Aggregation Fallacies

When `PAYMENT_CORE` volume dwarfs `CATALOG_FEED`, a **low global missing rate** masks `CATALOG_FEED` breaching thresholds. Display side by side:

- Total source coverage at **proper grain and expected manifests**.
- Per-scope/tenant/partition/consumer-tier metrics.
- Worst critical dimension (hard gate), not just weighted averages.
- Counts and percentages per window alongside `as_of` and finality.
- Verified impacted records vs. potential manifest gaps.
- Mix shifts across **dataset composition** vs. real changes inside stable cohorts.
- Truth-case counts verifying rules and any false-positive evidence.

### 15.3. Alert Quality Requires Testing Too

An alerting system can fail in two directions:

- **False alarm:** firing an incident when no matching defect exists in business truth.
- **Missed alert:** a critical issue occurs yet fails to trigger or deliver an alert.

Measuring this requires independent **incident truth / adjudication**: customer impact, verified source gaps, runbook outcomes, postmortems—never using the alert engine itself as ground truth. Verify separately:

- **Logic correctness:** boundary golden cases, missing evidence, tenant scopes, policy versions.
- **Detection quality:** precision/recall on reviewed incidents.
- **Delivery quality:** pages reach on-call with timely ACK and no infinite repeats.
- **Operational impact:** incidents resolve, corrected data reaches consumers without version loss.
- **Control safety:** silences never turn quality gates to PASS; pending manifests never score healthy.

Reviewing only fired alerts cannot prove **zero missed critical incidents**. Audit **non-alerted windows and partitions** or compare against independent incident records.

## 16. Testing Alerts: Golden Cases and Fixed Assumptions

### 16.1. Golden Suite Covering Thresholds and Impact

| Case | Input | Expected Severity / Gate |
| --- | --- | --- |
| G01 | PAYMENT critical, 0 mismatches, 0 source gap. | NONE; PASS if zero other findings. |
| G02 | PAYMENT critical, 1 confirmed mismatch, expected 1,000. | SEV1 despite tiny percentage; `HOLD_QUALITY`. |
| G03 | PAYMENT critical, finalized source gap exactly 5%. | SEV1; `HOLD_SOURCE_GAP`. |
| G04 | PAYMENT critical, source gap 4.99%, 0 mismatches. | Not SEV1 from 5% rule; gate follows quality. |
| G05 | ORDER high, missing 10/500 = exact 2%. | SEV2. |
| G06 | ORDER high, missing 9/400 = 2.25%. | Not SEV2 because count < 10. |
| G07 | ORDER high, missing 10/600 ≈ 1.67%. | Not SEV2 because rate < 2%. |
| G08 | CATALOG standard, missing 3/150 = exact 2%. | SEV3. |
| G09 | CATALOG standard, missing 2/50 = 4%. | Not SEV3 because count < 3. |
| G10 | Watermark open on window. | `HOLD_EVIDENCE`; never page on final-data rule. |
| G11 | Window closed yet manifest unfinalized. | `HOLD_EVIDENCE`; source gap UNKNOWN. |
| G12 | Raw deliveries < unique observed. | `BLOCK_PROFILE_INVARIANT` / `HOLD_EVIDENCE`. |
| G13 | `CONFIRMED_MISMATCH` yet bug keeps severity below threshold. | Test FAILS, blocking deployment. |
| G14 | Two consecutive SEV2 windows in same family. | `OPEN` then `UPDATE_EXISTING`; not two pages. |
| G15 | SEV3→NONE in one finalized clean window. | `PENDING_CLEAR_1_OF_2`. |
| G16 | SEV3→NONE across two valid finalized windows. | `RESOLVE` when owner/gate conditions hold. |
| G17 | Manifest-less window between two clean windows. | Resets or pauses clean streak. |
| G18 | Duplicate technical retry with identical event ID. | Never inflates logical metrics; log retries separately. |
| G19 | Duplicate payload conflict error. | BLOCK lineage; never blindly pick first. |
| G20 | Scheduled maintenance silence. | Time-bound page suppression; keep findings/gates intact. |

Our six-row SQL/Java fixture covers a subset of these cases; **never claim all 20 golden cases were executed**. Production builds independent test data across the entire approved policy.

### 16.2. Testing Across Multiple Policy Versions

When upgrading `policy-v1 → v2`:

- Pin identical source/manifest snapshots to isolate **rule impact**.
- Persist rule-level findings separately per version.
- Diff SEV1/2/3 counts, page volume, false alarms, and missed criticals.
- Verify primary-reason precedence and owner routing.
- Never claim data improved simply because looser thresholds lowered alert counts.
- Never overwrite v1 history with v2 outputs absent an explicit corrected revision.
- Enforce shadow/canary rollout, rollback plans, and approvals before enabling pages.
- Version schema, owner, and consumer-catalog changes alongside policies.

### 16.3. Scale and Idempotency Testing

At millions of rows:

- Never emit a page per failing row; group at the right scope/grain.
- Verify partition coverage and manifest completeness.
- Retain delivery IDs so broker retries never send duplicate notifications.
- Recompute aggregates idempotently on replay without multiplying records or alerts.
- Test resource/state TTLs, window closures, and late updates.
- Ensure dashboards never sum multiple versions of one event as new volume.
- On **correction revisions**, update incident evidence without erasing historical state.

## 17. Common Traps

| Trap | Wrong Conclusion | Safeguard |
| --- | --- | --- |
| Comparing error counts without denominators | High-volume scopes look worse. | Count + rate + business tier. |
| Computing % errors from raw deliveries | Retries distort denominators. | Unique logical event grain. |
| Unfinalized manifest defaults expected=received | Fake 100% completeness. | `HOLD_EVIDENCE`, source authority. |
| Closed watermark means full source | Misses late/missing partitions. | Separate manifest reconciliation. |
| Summing findings across same record | Inflates “unique affected”. | ID unions and per-dimension counts. |
| Treating `downstream_count` as broken consumers | Exaggerates realized exposure. | Delivery/consumer evidence. |
| Setting severity purely by error count | Misses small-count critical defects. | Hard critical overrides. |
| Alert NONE means safe to publish | Ignores errors below paging threshold. | Separate strict data gates. |
| Dismissing minor SEV3 as zero risk | Soft rules may still hurt downstream. | Owner, SLA, visibility. |
| Muting alerts and deleting findings | Destroys audits. | Silence notifications only. |
| Firing a fresh page every window for one incident | Alert fatigue. | Episode dedup and updates. |
| Auto-clearing after one clean window | Flapping and fake recovery. | Hysteresis + finalized windows. |
| Loosening thresholds after false alarms | Increases missed criticals. | Review truth sources and shadow checks. |
| Scoring severity on provisional numbers as final | Noisy alarms as denominators shift. | Explicit evidence states, as-of. |
| Managers mutating severity directly in DB | Non-reproducible state. | Versioned overrides with approvers. |
| Publishing only % up/down | Hides scope and volumes. | Numerator, denominator, window, owner. |
| Global averages ignoring tenants/critical paths | Masks high-risk subgroups. | Stratified dashboards and worst-case gates. |
| Calling `expected=0, observed=0` 100% pass | Zero denominator undefined. | N/A + manifest evidence. |
| Erasing timeliness breaches on late recovery | Fake SLA compliance. | Preserve historical breaches. |
| Zero incidents means healthy pipeline | Rules/alerts might be dead. | Heartbeats, rule execution coverage. |

## 18. Practice Exercises

Using tables `dq_scopes`, `dq_windows`, `dq_source_manifests`, `dq_window_profiles` and views `dq_profile_evidence`, `dq_scope_metrics`, `dq_alert_decisions`, `dq_window_findings`, `dq_publication_gates`, `dq_alert_lifecycle`:

1. **Concepts:** distinguish finding, metric, alert, incident, and quality gate.
2. **Severity vs. priority:** give an example where a SEV2 alert is worked ahead of SEV1 due to dependencies without altering severity.
3. **Blast radius:** distinguish confirmed, potential, and realized impact in `PAYMENT_CORE/W2`.
4. **Data grain:** why does `raw_delivery_count` differ from `observed_unique`?
5. **Retries:** compute exact retry copies across all six profiles.
6. **Manifests:** why must expected counts never derive from arrived rows?
7. **As-of:** at 09:15, is W2's manifest finalized? Can W2's 09:30 profile justify decisions as-of 09:15?
8. **Window finality:** watermark closed yet source unfinalized—which metrics stay UNKNOWN?
9. **Completeness:** compute W1 and W2 source gaps across all three scopes.
10. **Missing rate:** compute `12/490` and `14/485` for `ORDER_API` and compare in percentage points.
11. **Minimum count:** why does CATALOG missing `2/50=4%` still fail to trigger the example SEV3 rule?
12. **Boundary:** with ORDER high missing exact `10/500`, why does `>=2%` trigger SEV2?
13. **Critical override:** is a `1/100,000` payment mismatch SEV1 under the illustrative contract?
14. **Impact count:** P/W2 has gap 60, mismatch 2, unknown 4, late 15—may we sum them into 81 affected entities?
15. **Ownership:** identify the owner of each alert severity in the fixture.
16. **Consumer impact:** have all four consumers of `PAYMENT_CORE` definitely ingested bad data? Which proof is needed?
17. **SQL views:** all six rows show `EVALUABLE_FINAL_EVIDENCE`, yet which rows still carry source gaps?
18. **Severity output:** list severity and primary reason for every `scope/window`.
19. **All findings:** which rule findings besides primary reason occur in P/W2?
20. **Quality gates:** why does CATALOG/W2 hold severity NONE yet gate `HOLD_QUALITY`?
21. **Full publication:** which profiles earn `PASS_FULL` under the strict sample policy?
22. **Multiple metrics:** why not sum missing, invalid, and unknown counts to count unique impacted records?
23. **Scope `expected=0`:** when manifest expects 0, what must the source gap rate query return?
24. **Manifest gap:** drop the `ORDER_API/W2` manifest from the fixture; why must production replace inner joins with coverage preflights / `LEFT JOIN`?
25. **Dedup keys:** design an incident key for `ORDER_API` missing-required spanning W1→W2.
26. **Lifecycle:** trace the transition `OPEN → UPDATE_EXISTING` for `ORDER_API`.
27. **Recovery:** CATALOG W2 dropped to 0.50%—why is it not `RESOLVED` yet?
28. **Hysteresis:** design two clean finalized windows and streak-reset rules.
29. **Silence:** why may notifications be muted while strict publish gates must never be muted?
30. **Escalation:** if `ORDER_API` gains a critical settlement consumer, how does blast-radius scoring change?
31. **Window totals:** verify summed expected, observed, raw, gap, and retries across W1 + W2.
32. **Snapshot drift:** if W2 adds one massive tenant, why can global missing rate shift while per-tenant rates stay unchanged?
33. **Java run:** execute `SeverityAndBlastRadiusQualityGate` across all six profiles and compare with SQL.
34. **Java fail test:** raise `missingRequiredUnique` past `observedUnique`—why must `HOLD/BLOCK` precede severity?
35. **Java pre-final:** set W2's `assessedAsOf` to 09:15—which severity state must return?
36. **Java boundary:** change `14/485` to `10/500`—does SEV2 still fire?
37. **Tenant/source ownership:** how do you keep a tenant A failure from paging tenant B's owner?
38. **Cardinality:** if a join duplicates keys/identities, why can missing rates look artificially lower?
39. **Six dimensions:** pick one control alert for completeness, validity, accuracy, consistency, uniqueness, and timeliness.
40. **Alert fatigue:** propose three notification-noise reductions that preserve full evidence.
41. **Critical anomaly:** an amount defect comes from an unverified heuristic rule—which evidence governs severity?
42. **UNKNOWN fields:** missing references mean immediate FAIL? How do manifests and SLAs affect this?
43. **Quarantine:** design identity, reason codes, and correction versions for held records.
44. **Monitoring:** outline dashboards covering data-quality metrics, impact/controls, and alert effectiveness.
45. **False-alert audit:** if you audit only paged incidents, can you prove zero missed criticals?
46. **Incident report:** draft a SEV1 payload for P/W2 separating potential and confirmed impact.
47. **Source correction:** after replay, source gap hits 0 while lateness exceeded SLA—what must be reported?
48. **Governance:** raising a threshold from 2% to 3% requires which approvals, canaries, and versions?
49. **Partial publish:** describe when `PUBLISH_PARTIAL` is acceptable despite held records.
50. **Final synthesis:** build an evaluation table across all three scopes and two windows detailing evidence state, severity, primary reason, publication gate, owner, incident action, and downstream impact.

### Answers and Quick Verification

- **Scopes:** `PAYMENT_CORE` (`CRITICAL`/`finops`/4 consumers), `ORDER_API` (`HIGH`/`commerce`/2), `CATALOG_FEED` (`STANDARD`/`catalog`/1).
- **W1:** expected **1,700**, observed unique **1,688**, raw deliveries **1,710**, retry copies **22**, source gap **12**.
- **W2:** expected **1,700**, observed unique **1,625**, raw deliveries **1,645**, retry copies **20**, source gap **75**.
- **Combined W1+W2:** expected **3,400**, observed unique **3,313**, raw deliveries **3,355**, retry copies **42**, source gap **87**.
- **P/W1:** gap 0, missing 0, severity **NONE**, publication **`PASS_FULL`**, incident **`NO_INCIDENT`**.
- **O/W1:** gap 10/500=2%, missing 12/490≈2.45%, **SEV2**, `HOLD_SOURCE_GAP`, `OPEN_INCIDENT`.
- **C/W1:** gap 2/200=1%, missing 4/198≈2.02%, **SEV3**, `HOLD_SOURCE_GAP`, `OPEN_INCIDENT`.
- **P/W2:** gap 60/1,000=6%, verified financial mismatches 2, **SEV1**, `CONFIRMED_FINANCIAL_MISMATCH`, `HOLD_SOURCE_GAP`, `OPEN_INCIDENT`.
- **O/W2:** gap 15/500=3%, missing 14/485≈2.89%, **SEV2**, `HOLD_SOURCE_GAP`, `UPDATE_EXISTING` (without opening a second episode).
- **C/W2:** gap 0, missing 1/200=0.50%, severity **NONE**, `HOLD_QUALITY`, `PENDING_CLEAR_1_OF_2`.
- **Severity counts:** 1×SEV1, 2×SEV2, 1×SEV3, and 2×NONE. **Three new incident episodes open**, one update, one pending-clear, and one no-incident.
- **Never sum** per-dimension findings into distinct impacted IDs; count unions over exact source IDs, keeping count gaps as source deltas.
- **Never equate paging thresholds with publish gates**: minor defects may not page yet still block full publication.
- **`HOLD_EVIDENCE`** is not a low SEV tier. Finalized manifests, window evidence, and valid counters are mandatory before issuing final quality verdicts.
- **Recovery:** dropping below threshold for one window never closes incidents requiring two clean windows; never wipe incident or SLA history post-backfill.

## Takeaways

**DATA_QUALITY alerting must combine defect severity, actual or potential blast radius, evidence strength, and downstream needs.** Never derive severity from an isolated error count or percentage alone. Define explicit **scope/grain, source manifests, windows/as-of, business tiers, rule versions, owners, affected counts, consumers, thresholds, and recovery policies**. Separate **detecting findings → severity decision → incident episode → notification → publication gate** to curb alert fatigue while keeping data safe. SQL/Java enforce consistency; audits, rollbacks, controlled corrections, and data-owner sign-off complete a trustworthy quality monitoring system.
