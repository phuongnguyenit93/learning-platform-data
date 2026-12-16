# Detecting Anomalies From Multi-Attribute Combinations

## Lesson Objectives

After this lesson, learners can:

1. Explain why a record with **individually valid attributes** can still be **anomalous when multiple attributes are examined together**; distinguish univariate, multivariate, conditional, and time-series anomalies.
2. Define **grain, comparison cohort, business context, effective time, and authoritative source** before labeling a combination anomalous.
3. Distinguish **combinations prohibited by authoritative rules** from **combinations rare in observed data**, **risk severity**, and **verified quality defects**.
4. Perform **multi-attribute data profiling**: combination frequencies, conditional rates, cohort-level amount distributions, interaction effects, and temporal shifts.
5. Apply **PostgreSQL** to detect disallowed combinations, rare combinations with sufficient samples, and numeric values deviating from segmented distributions; understand limits of statistical thresholds, missing data, and data leakage.
6. Build a **Java 17+** example with policy versions, immutable baselines, anomaly metrics, explainable outcomes, evidence, and multi-attribute checks.
7. Design **pipeline evaluation/monitoring** with clear denominators, false positives, concept drift, quarantine, manual review, privacy protection, and reproducible reruns.

**Scope:** This lesson belongs to the **Anomalous Data** chapter of the **DATA_QUALITY** module. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking formats alone. We use **data profiling**, rules and metrics, SQL/Java, anomaly investigation, and pipeline controls to surface suspect data—**never** automatically replacing business verification.

## 1. Why Looking at Individual Columns Is Not Enough

A multinational commerce business records transactions at the grain of **one confirmed payment order**. Each row has:

```text
payment_id, merchant_id, country, currency,
channel, payment_method, amount, event_at,
device_region, delivery_country, source_system
```

Synthetic example:

| Payment | Merchant Country | Currency | Channel | Method | Amount | Local Time | Signal |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| P-01 | VN | VND | WEB | CARD | 780,000 | 10:30 | Common within group |
| P-02 | VN | VND | STORE | CASH | 125,000 | 14:20 | Common within group |
| P-03 | VN | VND | WEB | CARD | 95,000,000 | 03:15 | Very high amount for this group |
| P-04 | VN | EUR | STORE | CASH | 150 | 11:00 | Currency–channel pair worth verifying |
| P-05 | DE | EUR | WEB | CARD | 150 | 11:00 | Likely normal for a German store |
| P-06 | VN | VND | WEB | CASH | 200,000 | 09:10 | Web channel, cash payment: may be COD or wrong code |

Here `VN`, `DE`, `VND`, `EUR`, `WEB`, `STORE`, `CARD`, `CASH`, and all amounts can each be **individually valid values**. Yet:

- `P-03` has a high amount **in the VN–VND–WEB–CARD segment**, even though 95M VND is not necessarily unusual in wholesale.
- `P-04` requires checking the **store/channel/currency contract**. If the store is authorized to accept EUR cash under an approved program, it can be valid; if prohibited by policy, it is a **deterministic constraint violation**, not merely rare.
- `P-06` must not be auto-flagged as wrong: the `WEB` order channel may permit **cash on delivery (COD)**, and `CASH` may represent that workflow. If `payment_method` meant how money was collected **at checkout time**, the semantics would differ.

**Conclusion:** Do not jump from "looks strange" to "wrong data". First clarify **entity, grain, attribute definitions, and comparison evidence**.

### 1.1. Three Different Records Sharing the Same Amount

Suppose `amount=20,000,000` VND:

- A **retail, web, same-day delivery** order may lie far in the distribution's tail.
- A **B2B, wholesale contract** order may be completely normal.
- A **refund** record with negative sign or refund marker needs its own rule and cohort; mixing refunds into sales corrupts the baseline.

This is a **contextual anomaly**: a value is unusual **only when placed in the context of the other fields**.

### 1.2. An Unusual Combination Is Not Necessarily a "Prohibited Combination"

Suppose `VN + EUR + STORE + CASH` appears only 3 times out of 100,000 orders. Three possibilities exist:

1. **Right but rare:** an international trade fair with an approved exception.
2. **Defective data:** the app wrote the wrong currency code.
3. **Missing context:** the transaction belongs to a different merchant type, yet we pooled all merchants into one cohort.

Statistical methods can only answer "**rare under the current model/baseline**". Saying "**wrong**" requires domain rules, authoritative sources, or investigation outcomes.

## 2. Terms to Distinguish

| Type | Signal | Example | Common Measurement |
| --- | --- | --- | --- |
| **Univariate** | One field unusual across the dataset | Huge `amount` | Quantiles, IQR, robust z-score |
| **Multivariate** | Relationship across multiple fields unusual | Normal `amount` alone, but strange `amount + category + country` | Multivariate distance, model score |
| **Conditional** | Unusual within a cohort/condition | 5M VND high for small retail, normal for B2B | Conditional frequency, cohort quantiles |
| **Rare combination** | Label tuple appears rarely relative to baseline | Rare `(country,channel,method,currency)` | `COUNT(*)`, conditional rate, smoothing |
| **Hard rule breach** | Tuple outside approved contract | `method=PREPAID` with null `settled_at` when policy requires it | Policy join / cross-field invariant |
| **Collective anomaly** | Many rows share a suspicious shift pattern | `WEB+CASH` share suddenly jumps hourly | Time-window aggregation, change detection |
| **Time-series / seasonal** | Frequency over time differs from expected | Volume jumps 10x every night | Seasonal baseline, drift alarms |

**Attribute combinations** can involve:

- **Categorical–categorical:** `(country, currency, channel, method)`.
- **Categorical–numeric:** `(merchant segment, channel)` vs. `amount` distribution.
- **Numeric–numeric:** `(quantity, unit_price, discount, total_amount)` must obey grounded equations.
- **Categorical–temporal–numeric:** overnight transaction volume by merchant and day of week.
- **Entity–event:** same device, delivery country, payment method, and retry sequence in a window.

### 2.1. Distinguishing Anomaly Detection From Validity Checks

A combination permitted under **current policy** yet unseen in training data can be **`NOVEL_BUT_ALLOWED`**. A combination prohibited by policy need not wait for statistical sample counts to be flagged **`RULE_VIOLATION`**, provided the active policy and reference source are verified ready.

Conversely, **never** construct an allowlist strictly from pairs already observed in the table and call every new pair wrong: that "legitimizes" historical errors while blocking legitimate business launches.

### 2.2. Anomalous Is Not Synonymous With Fraud

Even in a payments example, a high anomaly score **is insufficient to conclude fraud**. That requires independent assessment, authorized business owners, additional criteria, and safeguards against wrongful decisions. In this lesson, **ANOMALOUS** strictly means **needs inspection** or **deviates from the defined model**.

## 3. Choosing the Right Grain, Scope, and Time

Before writing SQL, ask:

1. **What does one row represent?** One payment record, one attempt, one order, or one status update? If a payment retries 5 times, do not count 5 independent orders when the baseline is per order.
2. **Do attributes share consistent meaning?** Is `country` merchant registration, shipping destination, or device location? Mixing the three fabricates false conditions.
3. **Are refunds/cancellations and pre-approved exceptions separated?**
4. **Which dimensions define cohorts?** Merchant segment, country, currency, channel, product type, weekday, source/version.
5. **Is history trustworthy?** Are there source defects, seasonality, or backfilled rows inside the baseline?
6. **What information was known at cutoff?** Never use post-hoc investigation outcomes or future attributes to score a past transaction.

### 3.1. Two Clocks to Separate

`event_at` is when the business transaction happened; `available_at` is when the data warehouse had it ready; `as_of` is the evaluation cutoff. Example:

```text
event_at       = 2026-12-09T22:40:00+07:00
available_at   = 2026-12-10T08:30:00+07:00
as_of          = 2026-12-10T12:00:00+07:00
```

To build a baseline for **event date Dec 09**, group by `event_at` in the business timezone (e.g., `Asia/Ho_Chi_Minh`), not ingestion date. To reproduce an alert from 08:00 on Dec 10, a record with `available_at=08:30` **did not exist in observations at 08:00**.

In DST regions, never assume a calendar day is always 24 hours. Use **instants** for time comparisons, **IANA timezones** to define local dates/hours, and half-open `[start,end)` intervals.

### 3.2. Never Use Future Data to Train Current Models

A pipeline easily introduces **temporal leakage**:

```text
train baseline = all transactions Dec 01–10
evaluate Dec 09 transactions at cutoff Dec 09 12:00
```

The baseline included Dec 10 data unknown at the Dec 09 12:00 cutoff. Similarly, if refunds/chargebacks are confirmed after Dec 09, feeding them as input features at Dec 09 is also leakage.

Store:

- `training_window_start`, `training_window_end` in **event time**.
- `training_data_as_of` in **availability/recorded time**.
- `baseline_version`, `feature_version`, `source_snapshot_id`.
- `evaluation_as_of` and data readiness status at measurement time.

When using post-hoc labels to measure precision, separate **when labels became known** from transaction time, and never feed post-hoc labels into prediction features.

### 3.3. Anomalies When Source Profiles Are Incomplete

If `country` or `currency` is missing, do not treat `(NULL,VND,WEB)` as a normal cohort and compute probabilities as if complete. Classify `INCOMPLETE_CONTEXT`, route to completeness rules, or evaluate with missingness-capable models **under explicit policies**.

Similarly, if `amount` is an unparseable string, never coerce to `0`, which manufactures fake low-amount anomalies. Separate `INVALID_AMOUNT` prior to measuring deviations.

## 4. Starting With Multi-Attribute Profiling

Single-column profiling is insufficient. To inspect combinations, measure:

| Measure | Example | Question Answered |
| --- | --- | --- |
| `COUNT(*)` by `country,currency` | VN/VND, VN/EUR, DE/EUR | Which pairs are common? |
| `COUNT(*)` by `channel,method` | WEB/CARD, WEB/CASH, STORE/CASH | Which channels go with which methods? |
| `COUNT(DISTINCT merchant_id)` in combo | 5 merchants have VN/EUR | System-wide rare combo or one merchant? |
| Conditional frequency | `P(method=CASH \| channel=WEB,country=VN)` | How rare is a method within each condition? |
| Numeric distribution per cohort | p50/p95/p99 amount per segment | Is the amount an outlier in the right group? |
| Period-over-period shift rate | Hourly WEB/CASH over 30 days | Drift or spike after rollout? |
| Coverage/NULL | Missingness rate for country, amount, timestamp | Is data eligible for evaluation? |
| Uniqueness/grain | How many times does one payment ID appear? | Are retries/duplicates skewing baselines? |

Example observed store data:

| Channel | Method | Rows | Share Within Channel |
| --- | --- | ---: | ---: |
| WEB | CARD | 9,200 | 92.0% |
| WEB | BANK_TRANSFER | 700 | 7.0% |
| WEB | CASH | 100 | 1.0% |
| STORE | CARD | 1,600 | 40.0% |
| STORE | CASH | 2,400 | 60.0% |

`CASH` is very common in `STORE` yet rare on `WEB`. Simply taking global `COUNT(*)` of CASH (2,500) misses this conditionality. However, `WEB+CASH` could be valid COD: **1% is purely a statistical signal**, not an automatic error.

### 4.1. Defining Conditional Rates

Given condition `G` (e.g., `country=VN, channel=WEB`) and sub-combination `C` (e.g., `method=CASH, currency=VND`):

\[
\hat p(C\mid G)=
\frac{\#\{\text{records with }G\land C\}}
{\#\{\text{records with }G\}}.
\]

The denominator is all **valid rows in cohort G** at the defined grain, not just rows having `C`. If `G` has 10 records, a combination appearing once gives 10%, yet that estimate is **highly unstable**; enforce `min_segment_count`, confidence intervals, or explicitly stated smoothing.

### 4.2. Why Looking Only at "Rarity" Easily Fails

Across 1 million transactions:

- A combination seen **3 times** may be rare yet represent a newly launched valid flow.
- A combination seen **10,000 times** (1%) may signal a bug if policy expects ~0% and a rollout caused a sudden surge.
- An unseen combination **does not mean true probability is 0**.
- With many high-cardinality fields, virtually **every full combination is rare** due to the curse of dimensionality.

Never apply a rule like "`COUNT(*) = 1` ⇒ anomalous" over combinations including `payment_id` or millisecond timestamps: every row is naturally unique. Pick predictive attributes at an appropriate granularity.

## 5. Four Inspection Layers Before Scoring

Real systems should order checks from **foundational preconditions** to **statistical inference**:

```mermaid
flowchart TD
    A["Raw/source snapshot + event time"] --> B["Grain, keys, dedup, timestamp validity"]
    B --> C{"Inputs sufficiently complete?"}
    C -->|No| D["INCOMPLETE_CONTEXT / INVALID_INPUT"]
    C -->|Yes| E{"Authoritative policy/manifest ready?"}
    E -->|No| F["REFERENCE_NOT_READY"]
    E -->|Yes| G["Hard business constraints"]
    G -->|Violated| H["RULE_VIOLATION + evidence"]
    G -->|Passed| I["Cohort baseline + statistical score"]
    I --> J{"Sufficient baseline coverage?"}
    J -->|No| K["LOW_SUPPORT / NO_BASELINE"]
    J -->|Yes| L["NORMAL / ANOMALY_CANDIDATE"]
    L --> M["Review, feedback, monitoring"]
    H --> M
    D --> M
    F --> M
```

**Step 1 — data completeness:** mandatory fields with `NULL`, duplicate IDs, or bad timestamps must be caught by dedicated rules; if data fails parsing, statistical scores are untrustworthy.

**Step 2 — hard policies:** check deterministic invariants like allowed currencies per merchant, total = quantity × unit price minus discount per rounding rules, statuses, and time bounds. These rules require **authoritative sources and versions**.

**Step 3 — rarity/deviation:** once hard rules pass, compare against compatible cohorts, compute scores, and flag `ANOMALY_CANDIDATE`.

**Step 4 — investigation:** reconcile sources, classify true/false positives, policy exceptions, drift, alerts, and audit remediation; never delete raw rows to make dashboards look "clean".

## 6. Prohibited Combinations, Rare Combinations, and "No Data Yet"

| Outcome | When Used | Operational Meaning |
| --- | --- | --- |
| `RULE_VIOLATION` | Approved policy exists and combination breaches constraints | Proof of defect/contract breach; handle by severity |
| `ANOMALY_CANDIDATE` | Complete context, valid baseline, score exceeds threshold | Needs verification; **do not conclude wrong data yet** |
| `OBSERVED_NORMAL` | Full context, rules pass, stats within thresholds | No anomaly detected under active rules |
| `NOVEL_BUT_ALLOWED` | New or very rare combination allowed by policy | Monitor rollout; do not auto-block |
| `LOW_SUPPORT` | Cohort baseline has too few samples for reliable inference | Use approved fallback or wait for samples |
| `NO_BASELINE` | No usable snapshot/model available | Never auto-treat as PASS |
| `INCOMPLETE_CONTEXT` | Missing one or more mandatory fields | Handled by completeness/validity rules first |
| `REFERENCE_NOT_READY` | Rule/exception table unapproved or not ready | Do not flag violations against unavailable policy |
| `NOT_APPLICABLE` | Record outside rule scope | Exclude from evaluated denominator |
| `EVALUATION_ERROR` | Query/infrastructure execution failure | Never mix with business anomalies |

### 6.1. Score and Severity Are Two Separate Things

A `WEB+CASH` combo with empirical rate 0.01 may be labeled **rare**, yet handling severity depends on:

- Is the target a commercial dashboard, accounting reconciliation, or entitlement system?
- Does the combo already have an approved COD/special-order exception?
- Which amount/merchant/source/version is affected?
- Is it a single record or an entire post-release batch sharing the defect?
- Should the record be quarantined, publish delayed, or merely tracked via a ticket?

Never hard-map "`score > 0.9` ⇒ critical error" without **calibration, harm assessment, and policy**.

## 7. Selecting Comparison Sets and Baselines Properly

### 7.1. Segmenting Specific Enough Without Being Too Small

A **nationwide** baseline can flag all wholesale transactions as anomalous. A baseline per **merchant × hour × product** may hold only a few rows and flood false positives.

A tiered design:

1. **Prefer** `(country, currency, merchant_segment, channel)` if `n ≥ N_min`.
2. If samples fall short, fall back to `(country, currency, merchant_segment)` if policy permits.
3. If still insufficient, return `LOW_SUPPORT`; **never compare against an unrelated baseline**.

`N_min` is chosen based on **stability, tail risk, and business requirements**—there is no universal number for all combinations. Record fallbacks in evidence so reviewers know which group was used.

### 7.2. Versioned and Windowed Baselines

```text
baseline_id               = order-risk-v3
training_event_window     = [2026-10-01, 2026-12-01)
training_data_as_of       = 2026-12-05T00:00:00Z
source_snapshot_id        = payments-final-20261205
cohort_definition_version = channel-segment-v2
amount_unit               = minor_units_of_currency
feature_version           = features-v5
policy_version            = anomaly-policy-v3
```

This is illustrative metadata. If a baseline trained on transactions **not yet deduplicated**, or containing unexcluded major outages, it can learn defective behavior as "normal". Verify source quality and separate explained outage windows per explicit policy.

### 7.3. Seasonality and Special Events

Holidays, sales events, or period-close dates can shift distributions sharply. Depending on the problem:

- Build baselines **by hour of week** or **season**.
- Maintain an **event calendar** with owners, avoiding dropping every spike on the assumption "must be a campaign".
- Compare across **meaningful timezones and windows**.
- After detecting an anomaly, verify whether a sustained shift is valid **concept drift** or a source defect.

Never "immediately retrain the baseline on every new point" during a pipeline incident: that makes anomalies vanish because the model learned the defect.

## 8. PostgreSQL: Data Model for the Lab

Assume data already passed encoding, type, datetime, and uniqueness checks at the grain of **one finalized payment**. **Illustrative** tables:

```text
payments_finalized(
    payment_id TEXT,
    merchant_id TEXT,
    merchant_segment TEXT,    -- RETAIL / WHOLESALE / ...
    country TEXT,             -- merchant country code
    currency TEXT,            -- actual transaction currency code
    channel TEXT,             -- WEB / STORE / ...
    payment_method TEXT,      -- CARD / CASH / BANK_TRANSFER / ...
    amount_minor NUMERIC(20,0),
    discount_rate NUMERIC(12,6),
    event_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    state TEXT,               -- FINALIZED / REVERSED / ...
    source_system TEXT,
    source_snapshot_id TEXT
)

payment_combination_policy(
    policy_version TEXT,
    country TEXT,
    currency TEXT,
    channel TEXT,
    payment_method TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    approved_at TIMESTAMPTZ
)

payment_policy_coverage(
    policy_version TEXT,
    country TEXT,
    channel TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    status TEXT,             -- FINALIZED / DRAFT / REVOKED
    is_complete BOOLEAN      -- allowed set in scope approved
)
```

**Non-negotiable premises:**

- `payment_id` must be unique within the **published namespace/grain** (possibly requiring `merchant_id` and `source_system`). Retries/duplicates need dedicated rules so baselines do not skew.
- `amount_minor` is in the smallest units of the **recorded currency**. VND typically has no decimal fraction for illustration; other currencies differ. Never compare `150 EUR` directly to `150 VND`. Converting to a common currency requires sourced, timestamped, versioned FX rates and approved rounding rules.
- `state='FINALIZED'` represents completed transactions under a **consistent definition**. Reversals/refunds need dedicated cohorts/rules rather than unexplained exclusions.
- `available_at` is when the row became available in evaluation data. Reproducing cutoffs requires snapshots/history so records written after cutoff are not read.
- `source_snapshot_id` and baseline version must pinpoint exact train/eval data. Queries below use fixed time windows and cutoffs, **never implicit `now()`**.
- Policy tables are **authoritative sources** with approved coverage. If policy is not ready, never label absent pairs as prohibited.

### 8.1. Illustrative Training and Evaluation Windows

```text
training_event_window   = [2026-10-01T00:00+07, 2026-12-01T00:00+07)
training_data_as_of     = 2026-12-05T12:00+07
evaluation_event_window = [2026-12-09T00:00+07, 2026-12-10T00:00+07)
evaluation_as_of        = 2026-12-10T12:00+07
```

The training window **ends before** the evaluation window in event time. `training_data_as_of` allows late arrivals up to the locked milestone. When recomputing results, use the reproducible training snapshot rather than reading the current table if later corrections/backfills occurred.

## 9. SQL: Multi-Field Combination Profiling

First count transactions and merchants per `(country,currency,channel,method)` within the training window:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS training_as_of
),
train AS (
    SELECT p.*
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.training_as_of
      AND p.state = 'FINALIZED'
      AND p.country IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.channel IS NOT NULL
      AND p.payment_method IS NOT NULL
)
SELECT
    country, currency, channel, payment_method,
    COUNT(*) AS combination_count,
    COUNT(DISTINCT merchant_id) AS merchant_count,
    MIN(event_at) AS first_observed_at,
    MAX(event_at) AS last_observed_at
FROM train
GROUP BY country, currency, channel, payment_method
ORDER BY combination_count, country, currency,
         channel, payment_method;
```

**Limitation:** SQL returns **observed combinations**, never listing combinations that never occurred. Checking against a complete policy set requires **joining an allowed-combinations table** or bounded/effective domain; you cannot assume everything absent is an error.

`COUNT(DISTINCT merchant_id)` reveals whether a rare combination is concentrated at one merchant or widespread, without proving the merchant is authorized to use it. `COUNT(DISTINCT)` ignores null merchant IDs; report missing IDs separately.

### 9.1. Conditional Frequencies Instead of Raw Counts

With group `G=(country, merchant_segment, channel)` and sub-combination `C=(currency, payment_method)`, compute:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS training_as_of
),
train AS (
    SELECT
        p.country, p.merchant_segment, p.channel,
        p.currency, p.payment_method, p.merchant_id
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.training_as_of
      AND p.state = 'FINALIZED'
      AND p.country IS NOT NULL
      AND p.merchant_segment IS NOT NULL
      AND p.channel IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.payment_method IS NOT NULL
),
joint AS (
    SELECT
        country, merchant_segment, channel,
        currency, payment_method,
        COUNT(*) AS combination_count
    FROM train
    GROUP BY country, merchant_segment, channel,
             currency, payment_method
),
totals AS (
    SELECT country, merchant_segment, channel,
           COUNT(*) AS cohort_count
    FROM train
    GROUP BY country, merchant_segment, channel
)
SELECT
    j.*, t.cohort_count,
    ROUND(
        100.0 * j.combination_count
        / NULLIF(t.cohort_count, 0), 4
    ) AS conditional_frequency_pct
FROM joint AS j
JOIN totals AS t
  ON t.country = j.country
 AND t.merchant_segment = j.merchant_segment
 AND t.channel = j.channel
ORDER BY t.country, t.merchant_segment, t.channel,
         conditional_frequency_pct, j.currency, j.payment_method;
```

**Example:** `VN–RETAIL–WEB` has 10,000 orders; `VND+CASH` appears 50 times ⇒ `50/10000=0.5%`. `VN–RETAIL–STORE` has 2,000 orders; `VND+CASH` appears 1,000 times ⇒ `50%`. Same currency–method pair, yet **context transforms the assessment**.

**Never sum percentages across cohorts** to quote a dataset-wide rate; each cohort has a different denominator. When comparing across sources or time, keep cohort definitions, grain, and finalization status identical.

## 10. SQL: Checking Disallowed Combinations Under Active Policy

Before emitting `RULE_VIOLATION`, verify that policy scope `(country,channel)` is **finalized and covered**, matches the version active at `event_at`, and was published prior to cutoff.

The SQL uses `policy_version='payments-v3'` as the example configuration:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        'payments-v3'::text AS policy_version
),
scoped AS (
    SELECT p.*
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND p.event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND p.available_at <= v.as_of
      AND p.state = 'FINALIZED'
),
checked AS (
    SELECT
        p.payment_id, p.country, p.currency, p.channel,
        p.payment_method, p.event_at,
        m.manifest_count,
        a.allowed_count,
        CASE
            WHEN p.country IS NULL OR p.currency IS NULL
              OR p.channel IS NULL OR p.payment_method IS NULL
              OR p.event_at IS NULL
                THEN 'INCOMPLETE_CONTEXT'
            WHEN m.manifest_count = 0
                THEN 'REFERENCE_NOT_READY'
            WHEN m.manifest_count > 1
                THEN 'AMBIGUOUS_POLICY'
            WHEN a.allowed_count > 1
                THEN 'AMBIGUOUS_POLICY'
            WHEN a.allowed_count = 0
                THEN 'RULE_VIOLATION'
            ELSE 'ALLOWED_BY_POLICY'
        END AS policy_outcome
    FROM scoped AS p
    CROSS JOIN params AS v
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS manifest_count
        FROM payment_policy_coverage AS c
        WHERE c.policy_version = v.policy_version
          AND c.country = p.country
          AND c.channel = p.channel
          AND c.status = 'FINALIZED'
          AND c.is_complete = TRUE
          AND c.published_at <= v.as_of
          AND c.valid_from <= p.event_at
          AND (c.valid_to IS NULL OR p.event_at < c.valid_to)
    ) AS m ON TRUE
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS allowed_count
        FROM payment_combination_policy AS a
        WHERE a.policy_version = v.policy_version
          AND a.country = p.country
          AND a.currency = p.currency
          AND a.channel = p.channel
          AND a.payment_method = p.payment_method
          AND a.approved_at <= v.as_of
          AND a.valid_from <= p.event_at
          AND (a.valid_to IS NULL OR p.event_at < a.valid_to)
    ) AS a ON TRUE
)
SELECT payment_id, country, currency, channel,
       payment_method, manifest_count, allowed_count,
       policy_outcome
FROM checked
ORDER BY policy_outcome, payment_id;
```

**Additional checks before production use:**

1. `payment_policy_coverage` must guarantee `is_complete=true` truly represents the **full allowed set for that scope**, not just a generic "FINALIZED" flag. If merchant-specific exceptions exist, schema and joins must include merchant/segment/valid time.
2. If one scope has **two active manifests**, outcome must be `AMBIGUOUS_POLICY`; never use `LIMIT 1` to silently pick one.
3. If a pair appears twice in policy for the same effective time, `allowed_count>1` triggers `AMBIGUOUS_POLICY`. Independent checks preventing overlapping effective intervals are strongly recommended.
4. `allowed_count=0` is an error only when the manifest **closed the allowed set**, codes belong to the published domain, and no exception applies. Domain validity (unapproved code `XXX`) should be caught by a **separate rule** rather than mislabeled as a verified disallowed pair.
5. If a policy took effect historically yet was published **after cutoff**, it is ineligible for results at the older cutoff.
6. The query assumes one `policy_version` for the entire evaluation scope. When policy versions vary by time or merchant, use an **authoritative version-resolution map** prior to matching.
7. `LEFT JOIN LATERAL COUNT(*)` returns one count row per input record, avoiding record multiplication when policy tables contain multiple rows. It **does not replace** uniqueness constraints on policy tables.

**SQL scope note:** Filtering on `event_at` drops rows with `event_at=NULL`, even though `CASE` has a check branch. Pipelines need timestamp completeness/validity rules **prior to windowing** so records lacking windows are never silently lost. Likewise, rows with `available_at=NULL` need pending-tracking; querying published tables alone does not prove all inputs arrived.

## 11. SQL: Detecting Rare Combinations With Conditional Baselines and Denominators

After separating **hard policy violations**, we ask: "within this cohort, how rare is this currency–method pair?" The query uses:

- Cohort `G=(country,merchant_segment,channel)`.
- Combo `C=(currency,payment_method)`.
- `min_baseline_n=200` and `rare_rate_threshold=0.005` (**illustrative thresholds**, not standards).
- Observed combination counts; unseen combinations have `combo_n=0` yet **never get true probability = 0**.
- Non-overlapping event-time windows and fixed cutoffs.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS train_as_of,
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS eval_start,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS eval_end,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS eval_as_of,
        200::bigint AS min_baseline_n,
        0.005::numeric AS rare_rate_threshold
),
train AS (
    SELECT p.country, p.merchant_segment, p.channel,
           p.currency, p.payment_method
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.train_as_of
      AND p.state = 'FINALIZED'
      AND p.country IS NOT NULL
      AND p.merchant_segment IS NOT NULL
      AND p.channel IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.payment_method IS NOT NULL
),
cohort_totals AS (
    SELECT country, merchant_segment, channel,
           COUNT(*) AS cohort_n
    FROM train
    GROUP BY country, merchant_segment, channel
),
combo_counts AS (
    SELECT country, merchant_segment, channel,
           currency, payment_method, COUNT(*) AS combo_n
    FROM train
    GROUP BY country, merchant_segment, channel,
             currency, payment_method
),
evaluation AS (
    SELECT p.payment_id, p.country, p.merchant_segment,
           p.channel, p.currency, p.payment_method,
           p.source_snapshot_id
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.eval_start
      AND p.event_at < v.eval_end
      AND p.available_at <= v.eval_as_of
      AND p.state = 'FINALIZED'
),
scored AS (
    SELECT
        e.*,
        t.cohort_n,
        COALESCE(c.combo_n, 0::bigint) AS combo_n,
        CASE
            WHEN t.cohort_n > 0
            THEN COALESCE(c.combo_n, 0)::numeric / t.cohort_n
        END AS conditional_rate
    FROM evaluation AS e
    LEFT JOIN cohort_totals AS t
      ON t.country = e.country
     AND t.merchant_segment = e.merchant_segment
     AND t.channel = e.channel
    LEFT JOIN combo_counts AS c
      ON c.country = e.country
     AND c.merchant_segment = e.merchant_segment
     AND c.channel = e.channel
     AND c.currency = e.currency
     AND c.payment_method = e.payment_method
)
SELECT
    s.payment_id, s.country, s.merchant_segment,
    s.channel, s.currency, s.payment_method,
    s.cohort_n, s.combo_n,
    ROUND(100 * s.conditional_rate, 4)
        AS conditional_frequency_pct,
    CASE
        WHEN s.country IS NULL OR s.merchant_segment IS NULL
          OR s.channel IS NULL OR s.currency IS NULL
          OR s.payment_method IS NULL
            THEN 'INCOMPLETE_CONTEXT'
        WHEN s.cohort_n IS NULL
            THEN 'NO_BASELINE'
        WHEN s.cohort_n < v.min_baseline_n
            THEN 'LOW_SUPPORT'
        WHEN s.combo_n = 0
            THEN 'NOVEL_COMBINATION_REVIEW'
        WHEN s.conditional_rate < v.rare_rate_threshold
            THEN 'RARE_COMBINATION_CANDIDATE'
        ELSE 'OBSERVED_NORMAL'
    END AS frequency_outcome
FROM scored AS s
CROSS JOIN params AS v
ORDER BY frequency_outcome, s.payment_id;
```

**Interpreting results:** A combination unseen in training within a sufficiently sized cohort is tagged `NOVEL_COMBINATION_REVIEW`, not `RULE_VIOLATION` by default. A seen combination below 0.5% is tagged `RARE_COMBINATION_CANDIDATE`. With only 20 training rows in the cohort, return `LOW_SUPPORT` instead of computing `1/20` and treating it as conclusive.

**Policy dependency:** This query **does not check whether the combination is allowed**. At the final evaluation layer, combine this outcome with Section 10's policy outcome. If policy blocks it, the primary outcome must be `RULE_VIOLATION`; if policy is unready, never report `OBSERVED_NORMAL` as fully verified.

### 11.1. What If a Combination Was Unseen in Training?

`combo_n=0` is called an **unseen combination**. Never let `-ln(0)` produce infinity and auto-block every case:

- Apply **Laplace/Dirichlet smoothing** if the **state space is finite and explicitly defined**.
- Apply **backoff/hierarchical cohorts** that are pre-approved.
- Require review when a new group lacks history.
- Use models capturing complex interactions, provided out-of-sample validation exists.

With `K` possible combinations in a closed domain and smoothing factor `α>0`:

\[
\hat p_\alpha(C\mid G)=
\frac{n_{G,C}+\alpha}{n_G+\alpha K}.
\]

This is an **assumption-laden estimate**, not certainty that a combo is "valid". If `K` varies by tenant/time, version the domain. If a combination is **prohibited by policy**, smoothing does not make it valid. With thousands of high-cardinality fields, `K` explodes and simple smoothing breaks down.

### 11.2. Avoid Treating Small "Rare" Counts as Errors Automatically

A combination seen in 3/1,000 orders has `0.3%`. The illustrative `0.5%` threshold flags it as rare, yet estimate reliability depends on whether those 1,000 orders are independent/roughly stationary. If all 1,000 orders came from **one single merchant during an outage hour**, the effective independent sample size is far smaller. Inspect source-level bias, batch bursts, seasonality, and sampling.

## 12. SQL: Unusual Amounts *Within a Cohort*, Not Table-Wide

**Conditional univariate** statistical rules are a practical foundation before jumping to complex multivariate models. We compare `amount_minor` within:

```text
(country, currency, merchant_segment, channel)
```

Using **median**, **MAD** (median absolute deviation), and **p99** inside each cohort:

\[
\mathrm{MAD}(G)=
\operatorname{median}_{i\in G}|x_i-\operatorname{median}_G(x)|.
\]

\[
z_{\mathrm{robust}}(x\mid G)=
\frac{|x-\operatorname{median}_G(x)|}
{1.4826\times\mathrm{MAD}(G)}.
\]

Factor 1.4826 scales MAD for near-normal distributions; sales amounts are commonly **right-skewed and multi-modal**, so this is **not** a guaranteed normally distributed z-score. It serves as an indicator for triaging cases to inspect.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-10-01 00:00:00+07' AS train_start,
        TIMESTAMPTZ '2026-12-01 00:00:00+07' AS train_end,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS train_as_of,
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS eval_start,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS eval_end,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS eval_as_of,
        200::bigint AS min_cohort_n,
        5.0::double precision AS robust_z_threshold
),
train AS (
    SELECT p.country, p.currency, p.merchant_segment,
           p.channel, p.amount_minor::double precision AS x
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.train_start
      AND p.event_at < v.train_end
      AND p.available_at <= v.train_as_of
      AND p.state = 'FINALIZED'
      AND p.amount_minor IS NOT NULL
      AND p.amount_minor >= 0
      AND p.country IS NOT NULL
      AND p.currency IS NOT NULL
      AND p.merchant_segment IS NOT NULL
      AND p.channel IS NOT NULL
),
medians AS (
    SELECT
        country, currency, merchant_segment, channel,
        COUNT(*) AS n,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY x
        ) AS median_x,
        PERCENTILE_CONT(0.99) WITHIN GROUP (
            ORDER BY x
        ) AS p99_x
    FROM train
    GROUP BY country, currency, merchant_segment, channel
),
deviations AS (
    SELECT
        t.country, t.currency, t.merchant_segment,
        t.channel, ABS(t.x - m.median_x) AS abs_dev
    FROM train AS t
    JOIN medians AS m
      ON m.country = t.country
     AND m.currency = t.currency
     AND m.merchant_segment = t.merchant_segment
     AND m.channel = t.channel
),
mads AS (
    SELECT
        country, currency, merchant_segment, channel,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY abs_dev
        ) AS mad_x
    FROM deviations
    GROUP BY country, currency, merchant_segment, channel
),
eval AS (
    SELECT p.payment_id, p.country, p.currency,
           p.merchant_segment, p.channel, p.amount_minor
    FROM payments_finalized AS p
    CROSS JOIN params AS v
    WHERE p.event_at >= v.eval_start
      AND p.event_at < v.eval_end
      AND p.available_at <= v.eval_as_of
      AND p.state = 'FINALIZED'
),
scored AS (
    SELECT
        e.*,
        m.n, m.median_x, m.p99_x, d.mad_x,
        CASE
            WHEN d.mad_x > 0
            THEN ABS(e.amount_minor::double precision - m.median_x)
                 / (1.4826 * d.mad_x)
        END AS robust_z
    FROM eval AS e
    LEFT JOIN medians AS m
      ON m.country = e.country
     AND m.currency = e.currency
     AND m.merchant_segment = e.merchant_segment
     AND m.channel = e.channel
    LEFT JOIN mads AS d
      ON d.country = e.country
     AND d.currency = e.currency
     AND d.merchant_segment = e.merchant_segment
     AND d.channel = e.channel
)
SELECT
    s.payment_id, s.country, s.currency,
    s.merchant_segment, s.channel,
    s.amount_minor, s.n AS baseline_n,
    ROUND(s.median_x::numeric, 2) AS baseline_median_minor,
    ROUND(s.p99_x::numeric, 2) AS baseline_p99_minor,
    ROUND(s.mad_x::numeric, 2) AS baseline_mad_minor,
    ROUND(s.robust_z::numeric, 3) AS robust_z,
    CASE
        WHEN s.country IS NULL OR s.currency IS NULL
          OR s.merchant_segment IS NULL OR s.channel IS NULL
          OR s.amount_minor IS NULL OR s.amount_minor < 0
            THEN 'INCOMPLETE_OR_INVALID_INPUT'
        WHEN s.n IS NULL
            THEN 'NO_BASELINE'
        WHEN s.n < v.min_cohort_n
            THEN 'LOW_SUPPORT'
        WHEN s.mad_x IS NULL OR s.mad_x = 0
            THEN 'DEGENERATE_BASELINE_REVIEW'
        WHEN s.robust_z > v.robust_z_threshold
            THEN 'AMOUNT_OUTLIER_CANDIDATE'
        ELSE 'OBSERVED_NORMAL'
    END AS amount_outcome
FROM scored AS s
CROSS JOIN params AS v
ORDER BY amount_outcome, s.payment_id;
```

**How to read:**

- If a cohort has median `800,000` and MAD `200,000` minor units, a `10,000,000` transaction yields:

\[
z_{\mathrm{robust}}
=\frac{10,000,000-800,000}{1.4826\times200,000}
\approx31.02.
\]

Very high score ⇒ **investigation candidate**. Yet if this was wholesale or miscoded currency, check **transaction semantics** before fixing.

- When `MAD=0` (many identical values), never divide by 0 or emit infinite outlier scores. `DEGENERATE_BASELINE_REVIEW` needs its own policy: quantiles/IQR, alternative models, or source review.
- `PERCENTILE_CONT` interpolates quantiles, rather than guaranteeing 99% of future transactions fall below it. `p99` in the output serves as **reference evidence**; the query bases its decision on `robust_z`.
- `double precision` is used for illustrative statistics. When monetary amounts are huge (exceeding integer precision of `double`), use `NUMERIC`-appropriate arithmetic/quantiles to avoid precision loss. Never use `double` for **final monetary settlement**.
- The query excludes negative amounts; if refunds are valid data, split them into a **refund cohort** instead of labeling all negatives system-wide as `INVALID`.
- Cohorts below `min_cohort_n` return `LOW_SUPPORT`, never substituting a baseline from other currencies/countries.

## 13. Anomalies From Numeric **Relationships**: Beyond Univariate Outliers

Suppose a sales line-item table has:

```text
quantity, unit_price_minor, discount_minor, gross_minor, net_minor
```

A record has individually valid values:

```text
quantity = 3
unit_price_minor = 100000
discount_minor = 10000
net_minor = 500000
```

Each number alone looks unremarkable. Yet if the contract says:

\[
\text{expected\_net}
=\text{quantity}\times\text{unit\_price}
-\text{discount},
\]

the right figure from those components is `290,000`, not `500,000`. This is a **cross-field invariant / consistency rule**, not a statistical anomaly. Where taxes, shipping, service fees, or different rounding apply, the contract must include those components before concluding an error.

Illustrative SQL:

```sql
WITH scoped AS (
    SELECT
        line_id,
        quantity, unit_price_minor,
        discount_minor, net_minor
    FROM order_lines_finalized
    WHERE snapshot_id = 'order-lines-20261210-v1'
),
checked AS (
    SELECT *,
        quantity * unit_price_minor - discount_minor
            AS expected_net_minor
    FROM scoped
)
SELECT
    line_id,
    quantity, unit_price_minor, discount_minor,
    net_minor, expected_net_minor,
    net_minor - expected_net_minor AS delta_minor
FROM checked
WHERE quantity IS NOT NULL
  AND unit_price_minor IS NOT NULL
  AND discount_minor IS NOT NULL
  AND net_minor IS NOT NULL
  AND net_minor <> expected_net_minor;
```

**Limitation:** `order_lines_finalized` is a **separate illustrative table**, not present in Section 8's schema. This query holds only for the assumed formula and data aligned on **currency units and rounding rules**. If negative quantities or unit prices have valid business cases, define validity rules separately.

### 13.1. Numeric–Numeric Correlation: Do Not Look at Only One Axis at a Time

Suppose industrial equipment logs `temperature` and `pressure`. Each reading may lie inside its univariate bounds, yet a **temperature–pressure pair** sitting far from the historical data cloud can be a multivariate anomaly.

Given vector `x=(x_1,\dots,x_d)`, mean `\mu`, and covariance matrix `\Sigma`:

\[
D_M^2(x)=(x-\mu)^T\Sigma^{-1}(x-\mu).
\]

**Mahalanobis distance** measures deviation accounting for **correlation and scale**. However:

- You need suitable numeric features, a large enough training set, and stable distributions.
- `\Sigma` becomes singular when fields are collinear or dimensionality is high; apply regularization/robust covariance.
- Non-normality, multiple modes, and nonlinearity make chi-square thresholds inappropriate.
- Seasonal/device/operating-regime shifts need proper cohorts and feature engineering.
- With only 10 observations across 20 features, covariance estimates are unreliable.

Other methods like **Isolation Forest**, Local Outlier Factor, autoencoders, or supervised models also demand **validation, baseline versioning, drift monitoring, and explainability**—never "turn on a model and it knows what's wrong". These are advanced extensions, not absolute truth proof.

## 14. Collective Anomalies: A Combination Spikes Unexpectedly Over Time

A combination need not be historically rare to **surge abruptly** in one period:

```text
Day before rollout:
    VN + WEB + CASH = 0.7% of WEB transactions

Day after rollout:
    VN + WEB + CASH = 22% of WEB transactions
```

Causes could be `CASH` mis-mapped after a release, a newly approved COD rollout, or shifting merchant mix. Investigate **release context, source, and cohort**.

SQL measuring daily combination share:

```sql
WITH scoped AS (
    SELECT
        (p.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS business_date,
        p.country,
        p.channel,
        p.currency,
        p.payment_method
    FROM payments_finalized AS p
    WHERE p.event_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND p.event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND p.available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND p.state = 'FINALIZED'
      AND p.country = 'VN'
      AND p.channel = 'WEB'
      AND p.currency IS NOT NULL
      AND p.payment_method IS NOT NULL
)
SELECT
    business_date,
    COUNT(*) AS all_evaluable_web_payments,
    COUNT(*) FILTER (
        WHERE currency = 'VND' AND payment_method = 'CASH'
    ) AS vnd_cash_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE currency = 'VND' AND payment_method = 'CASH'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS vnd_cash_pct_of_web
FROM scoped
GROUP BY business_date
ORDER BY business_date;
```

**Limitation:** The query shows only **days having rows in `scoped`**. If an entire day lacks data completely, it emits no `0/0` row; catching outages/missing days requires a **LEFT JOIN to an expected calendar** from the timeliness/completeness module. Late arrivals can also shift past daily shares: fair historical comparison requires keeping **exact as-of/snapshots per evaluation**.

### 14.1. Drift and Anomaly Are Related Yet Distinct Problems

- **Data drift:** input feature distribution shifted, e.g., `WEB+CASH` share grew.
- **Concept drift:** relationship between features and target label/meaning shifted, e.g., a COD launch made `WEB+CASH` normal.
- **Data quality incident:** wrong mapping, wrong units, missing sources, duplicates, or corrupted writes.

A drift chart **cannot by itself classify those three causes**. Combine deployment metadata, product/business policies, and source reconciliation. Never auto-retrain on suspect data without controls.

## 15. Java 17+: Multi-Attribute Evaluation With Evidence

The Java example below evaluates records across **two multi-attribute signals**:

1. **Categorical combination** `(country,merchant_segment,channel)` conditioned on `(currency,method)`.
2. **Cohort amount** `(country,currency,merchant_segment,channel)`, using median/MAD.

It also verifies **policy-allowed combinations per scope** before statistical scoring, returning distinct outcomes so missing baselines never become PASS or double-count signals.

**Example assumptions:**

- Each `Payment` is one finalized payment having passed uniqueness/parse/time rules; required fields are present or yield `INCOMPLETE_CONTEXT`.
- Policy is owner-approved with manifests covering permitted scopes; `PolicySnapshot` holds a subset of rules **already selected for the right event time/as-of**. Illustrative code **does not resolve** valid/recorded time itself.
- `CategoricalBaseline` stores sample count `n` and counts on a **fixed training set**. `AmountBaseline` stores sample count, median, and MAD **in the same currency**.
- Thresholds `n≥200`, frequency `<0.5%`, and robust z `>5` are illustrative only. Production must calibrate thresholds against real labels/owners rather than defaulting to them.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class MultiAttributeAnomalyChecks {
    private static final long MIN_COHORT_N = 200;
    private static final BigDecimal RARE_LIMIT =
        new BigDecimal("0.005");
    private static final BigDecimal ROBUST_Z_LIMIT =
        new BigDecimal("5");
    private static final BigDecimal MAD_SCALE =
        new BigDecimal("1.4826");
    private static final MathContext MC = MathContext.DECIMAL64;

    record Payment(
        String paymentId,
        String country,
        String merchantSegment,
        String channel,
        String currency,
        String method,
        BigDecimal amountMinor
    ) {}

    record Scope(String country, String channel) {}

    record AllowedPair(
        String country,
        String currency,
        String channel,
        String method
    ) {}

    record PolicySnapshot(
        String policyVersion,
        Set<Scope> finalizedCompleteScopes,
        Set<AllowedPair> allowedPairs
    ) {}

    record CategoryCohort(
        String country,
        String merchantSegment,
        String channel
    ) {}

    record MoneyCohort(
        String country,
        String currency,
        String merchantSegment,
        String channel
    ) {}

    record Combo(String currency, String method) {}

    record CategoricalBaseline(
        String baselineVersion,
        long cohortN,
        Map<Combo, Long> combinationCounts
    ) {}

    record AmountBaseline(
        String baselineVersion,
        long cohortN,
        BigDecimal medianMinor,
        BigDecimal madMinor
    ) {}

    record Result(
        String paymentId,
        String finalOutcome,
        String policyOutcome,
        String comboOutcome,
        String amountOutcome,
        String policyVersion,
        String combinationBaselineVersion,
        String amountBaselineVersion,
        Long categoryCohortN,
        Long amountCohortN,
        BigDecimal conditionalRate,
        BigDecimal robustZ,
        List<String> reasonCodes
    ) {}

    static boolean missing(String s) {
        return s == null || s.isBlank();
    }

    static Result early(
        Payment p, String finalOutcome, String reason,
        String policyVersion
    ) {
        return new Result(
            p.paymentId(), finalOutcome,
            "NOT_EVALUATED", "NOT_EVALUATED", "NOT_EVALUATED",
            policyVersion, null, null,
            null, null, null, null,
            List.of(reason)
        );
    }

    static Result evaluate(
        Payment payment,
        PolicySnapshot policy,
        Map<CategoryCohort, CategoricalBaseline> categories,
        Map<MoneyCohort, AmountBaseline> amounts
    ) {
        Objects.requireNonNull(payment);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(categories);
        Objects.requireNonNull(amounts);

        if (missing(payment.paymentId())
                || missing(payment.country())
                || missing(payment.merchantSegment())
                || missing(payment.channel())
                || missing(payment.currency())
                || missing(payment.method())
                || payment.amountMinor() == null) {
            return early(
                payment, "INCOMPLETE_CONTEXT",
                "REQUIRED_ATTRIBUTE_MISSING",
                policy.policyVersion()
            );
        }
        if (payment.amountMinor().signum() < 0) {
            // Refunds/negative-scope must be routed separately first.
            return early(
                payment, "INVALID_FOR_THIS_SCOPE",
                "NEGATIVE_AMOUNT_OUTSIDE_SALES_SCOPE",
                policy.policyVersion()
            );
        }

        Scope scope = new Scope(
            payment.country(), payment.channel()
        );
        if (!policy.finalizedCompleteScopes().contains(scope)) {
            return early(
                payment, "REFERENCE_NOT_READY",
                "NO_FINALIZED_COMPLETE_POLICY_SCOPE",
                policy.policyVersion()
            );
        }

        AllowedPair proposed = new AllowedPair(
            payment.country(), payment.currency(),
            payment.channel(), payment.method()
        );
        if (!policy.allowedPairs().contains(proposed)) {
            return new Result(
                payment.paymentId(), "RULE_VIOLATION",
                "DISALLOWED_COMBINATION",
                "NOT_EVALUATED", "NOT_EVALUATED",
                policy.policyVersion(), null, null,
                null, null, null, null,
                List.of("PAIR_NOT_IN_APPROVED_COMPLETE_ALLOWLIST")
            );
        }

        List<String> reasons = new ArrayList<>();
        CategoryCohort catKey = new CategoryCohort(
            payment.country(), payment.merchantSegment(),
            payment.channel()
        );
        MoneyCohort moneyKey = new MoneyCohort(
            payment.country(), payment.currency(),
            payment.merchantSegment(), payment.channel()
        );
        CategoricalBaseline cat = categories.get(catKey);
        AmountBaseline amount = amounts.get(moneyKey);

        String comboOutcome;
        BigDecimal conditionalRate = null;
        if (cat == null || cat.cohortN() == 0) {
            comboOutcome = "NO_BASELINE";
            reasons.add("CATEGORY_BASELINE_MISSING");
        } else if (cat.cohortN() < MIN_COHORT_N) {
            comboOutcome = "LOW_SUPPORT";
            reasons.add("CATEGORY_COHORT_TOO_SMALL");
        } else {
            Combo combo = new Combo(
                payment.currency(), payment.method()
            );
            long count = cat.combinationCounts().getOrDefault(
                combo, 0L
            );
            if (count < 0 || count > cat.cohortN()) {
                comboOutcome = "BASELINE_INCONSISTENT";
                reasons.add("CATEGORY_COUNT_OUTSIDE_COHORT");
            } else {
                conditionalRate = BigDecimal.valueOf(count)
                    .divide(
                        BigDecimal.valueOf(cat.cohortN()), MC
                    );
                if (count == 0) {
                    comboOutcome = "NOVEL_COMBINATION_REVIEW";
                    reasons.add("NO_TRAINING_OBSERVATION_FOR_COMBO");
                } else if (conditionalRate.compareTo(RARE_LIMIT) < 0) {
                    comboOutcome = "RARE_COMBINATION_CANDIDATE";
                    reasons.add("CONDITIONAL_FREQUENCY_BELOW_LIMIT");
                } else {
                    comboOutcome = "OBSERVED_NORMAL";
                }
            }
        }

        String amountOutcome;
        BigDecimal robustZ = null;
        if (amount == null || amount.cohortN() == 0) {
            amountOutcome = "NO_BASELINE";
            reasons.add("AMOUNT_BASELINE_MISSING");
        } else if (amount.cohortN() < MIN_COHORT_N) {
            amountOutcome = "LOW_SUPPORT";
            reasons.add("AMOUNT_COHORT_TOO_SMALL");
        } else if (amount.medianMinor() == null
                || amount.madMinor() == null
                || amount.madMinor().signum() <= 0) {
            amountOutcome = "DEGENERATE_BASELINE_REVIEW";
            reasons.add("ZERO_OR_INVALID_MAD");
        } else {
            BigDecimal numerator =
                payment.amountMinor()
                    .subtract(amount.medianMinor()).abs();
            BigDecimal denominator =
                amount.madMinor().multiply(MAD_SCALE);
            robustZ = numerator.divide(denominator, MC);
            if (robustZ.compareTo(ROBUST_Z_LIMIT) > 0) {
                amountOutcome = "AMOUNT_OUTLIER_CANDIDATE";
                reasons.add("ROBUST_Z_ABOVE_LIMIT");
            } else {
                amountOutcome = "OBSERVED_NORMAL";
            }
        }

        boolean hasCandidate =
            comboOutcome.equals("NOVEL_COMBINATION_REVIEW")
            || comboOutcome.equals("RARE_COMBINATION_CANDIDATE")
            || amountOutcome.equals("AMOUNT_OUTLIER_CANDIDATE");

        boolean hasInsufficientEvidence =
            comboOutcome.equals("NO_BASELINE")
            || comboOutcome.equals("LOW_SUPPORT")
            || comboOutcome.equals("BASELINE_INCONSISTENT")
            || amountOutcome.equals("NO_BASELINE")
            || amountOutcome.equals("LOW_SUPPORT")
            || amountOutcome.equals("DEGENERATE_BASELINE_REVIEW");

        String finalOutcome =
            hasCandidate && hasInsufficientEvidence
                ? "ANOMALY_CANDIDATE_WITH_INCOMPLETE_BASELINE"
                : hasCandidate
                ? "ANOMALY_CANDIDATE"
                : hasInsufficientEvidence
                ? "INDETERMINATE_BASELINE"
                : "OBSERVED_NORMAL";

        return new Result(
            payment.paymentId(), finalOutcome,
            "ALLOWED_BY_POLICY", comboOutcome, amountOutcome,
            policy.policyVersion(),
            cat == null ? null : cat.baselineVersion(),
            amount == null ? null : amount.baselineVersion(),
            cat == null ? null : cat.cohortN(),
            amount == null ? null : amount.cohortN(),
            conditionalRate, robustZ,
            List.copyOf(reasons)
        );
    }

    public static void main(String[] args) {
        PolicySnapshot policy = new PolicySnapshot(
            "payments-v3",
            Set.of(new Scope("VN", "WEB")),
            Set.of(
                new AllowedPair("VN", "VND", "WEB", "CARD"),
                new AllowedPair("VN", "VND", "WEB", "CASH"),
                new AllowedPair(
                    "VN", "VND", "WEB", "BANK_TRANSFER"
                )
            )
        );

        Map<CategoryCohort, CategoricalBaseline> categories =
            Map.of(
                new CategoryCohort("VN", "RETAIL", "WEB"),
                new CategoricalBaseline(
                    "categorical-v1",
                    1000,
                    Map.of(
                        new Combo("VND", "CARD"), 990L,
                        new Combo("VND", "CASH"), 10L
                    )
                )
            );

        Map<MoneyCohort, AmountBaseline> amounts =
            Map.of(
                new MoneyCohort(
                    "VN", "VND", "RETAIL", "WEB"
                ),
                new AmountBaseline(
                    "amount-v1",
                    1000,
                    new BigDecimal("800000"),
                    new BigDecimal("200000")
                )
            );

        List<Payment> examples = List.of(
            new Payment(
                "P-01", "VN", "RETAIL", "WEB",
                "VND", "CARD", new BigDecimal("780000")
            ),
            new Payment(
                "P-03", "VN", "RETAIL", "WEB",
                "VND", "CARD", new BigDecimal("95000000")
            ),
            new Payment(
                "P-04", "VN", "RETAIL", "WEB",
                "EUR", "CASH", new BigDecimal("150")
            ),
            new Payment(
                "P-07", "VN", "RETAIL", "WEB",
                "VND", "BANK_TRANSFER", new BigDecimal("800000")
            ),
            new Payment(
                "P-08", "VN", "WHOLESALE", "WEB",
                "VND", "CARD", new BigDecimal("800000")
            )
        );

        for (Payment p : examples) {
            Result result = evaluate(
                p, policy, categories, amounts
            );
            System.out.println(
                p.paymentId() + " => "
                + result.finalOutcome()
                + "; combo=" + result.comboOutcome()
                + "; amount=" + result.amountOutcome()
                + "; reasons=" + result.reasonCodes()
            );
        }

        // P-01: OBSERVED_NORMAL
        // P-03: ANOMALY_CANDIDATE (amount outlier)
        // P-04: RULE_VIOLATION (EUR+CASH not approved)
        // P-07: ANOMALY_CANDIDATE (allowed but unseen in train)
        // P-08: INDETERMINATE_BASELINE (WHOLESALE missing baseline)
    }
}
```

### 15.1. Reading and Applying the Code Properly

1. **Policy before statistics:** Code evaluates statistical combinations only after policy locks `VN–WEB` scope and permitted tuples. Real deployments must check **country, channel, merchant, version, event time, recorded time, and exceptions**, never hard-coding examples.
2. **Novel yet allowed combinations:** `BANK_TRANSFER` is in the allowlist yet absent from the cohort's history. `P-07` is tagged **novel candidate for review**, not `RULE_VIOLATION`.
3. **Compare in the same unit:** `amountMinor` of `VN–VND–RETAIL–WEB` must never be compared against EUR or other segments. Thresholds do not auto-cross currencies.
4. **Denominators:** `CategoricalBaseline.cohortN` is the valid training count for the cohort; `combinationCounts` must share grain, cutoff, and policy features. If a count exceeds the cohort total, the code detects `BASELINE_INCONSISTENT`.
5. **Insufficient baseline:** `P-08` is WHOLESALE and lacks a cohort baseline. The code does not silently fall back to RETAIL, so `INDETERMINATE_BASELINE` is the safe verdict.
6. **Multi-signal results:** A record can trigger both `AMOUNT_OUTLIER_CANDIDATE` and `RARE_COMBINATION_CANDIDATE`. Return both outcomes and reasons separately without summing 2 into two defective records.
7. **Preserve currency integrity:** `BigDecimal` handles monetary amounts and ratios; lock rounding/scale choices when persisting reproducible values/scores.
8. **Code runs on prepared snapshots:** `evaluate` does not verify uniqueness, `FINALIZED` state, timezones, source records, or manifests. Those are prerequisites of the DQ pipeline.
9. **Performance:** At scale, precompute baselines per partition, load with versions, and access via lookup; never keep huge in-memory `Map`s of raw records or dump sensitive records into logs.

### 15.2. Why Return Multiple Outcomes Instead of One Error Flag?

Suppose `P-09` has a rare combination yet an under-supported amount baseline:

```text
policy_outcome   = ALLOWED_BY_POLICY
combo_outcome    = RARE_COMBINATION_CANDIDATE
amount_outcome   = LOW_SUPPORT
final_outcome    = ANOMALY_CANDIDATE_WITH_INCOMPLETE_BASELINE
```

If only a boolean `anomalous=true` were returned, operators would not know:

- Should we check a **hard rule** or just statistical rarity?
- Do we need more baseline data or transaction inspection?
- Which scores were computable, and with what sample size?
- Can we publish with monitoring tags, or must we quarantine?

**Semantically precise outcomes** prevent reckless data edits or turning mild rarity into a severe verdict.

## 16. Evidence to Explain an Anomalous Record

A quality result record should contain at minimum:

```json
{
  "run_id": "dq-anomaly-20261210-1200",
  "rule_id": "DQ.PAYMENTS.MULTI_ATTRIBUTE_ANOMALY",
  "rule_version": "3.0.0",
  "dimension": "CONSISTENCY",
  "scope_type": "PAYMENT",
  "scope_key": {
    "source_system": "checkout-vn",
    "payment_id": "P-03"
  },
  "record_version_id": "payment-P-03-v1",
  "source_snapshot_id": "payments-final-20261210-v1",
  "baseline_version": "amount-v1",
  "policy_version": "payments-v3",
  "cohort": {
    "country": "VN",
    "merchant_segment": "RETAIL",
    "channel": "WEB",
    "currency": "VND"
  },
  "observed": {
    "amount_minor": "95000000",
    "payment_method": "CARD"
  },
  "baseline": {
    "cohort_n": 1000,
    "median_amount_minor": "800000",
    "mad_amount_minor": "200000",
    "robust_z": "317.69"
  },
  "policy_outcome": "ALLOWED_BY_POLICY",
  "statistical_outcome": "AMOUNT_OUTLIER_CANDIDATE",
  "final_outcome": "ANOMALY_CANDIDATE",
  "reason_codes": ["ROBUST_Z_ABOVE_LIMIT"],
  "training_event_window": {
    "start": "2026-10-01T00:00:00+07:00",
    "end_exclusive": "2026-12-01T00:00:00+07:00"
  },
  "training_data_as_of": "2026-12-05T05:00:00Z",
  "evaluation_as_of": "2026-12-10T05:00:00Z",
  "feature_version": "features-v5",
  "owner": "payment-data-steward",
  "review_status": "PENDING"
}
```

**Note on the numbers:** With median `800,000`, MAD `200,000`, and amount `95,000,000`, robust z is:

\[
\frac{95,000,000-800,000}{1.4826\times200,000}
\approx317.69.
\]

JSON numbers are **formula-consistent illustrations**, not fraud scores. `training_data_as_of` corresponds to **12:00 +07** on Dec 05. In production, record **engine-computed values and evidence**, never hand-filled from examples.

### 16.1. Separating Raw Values, Features, and Evidence Refs

Never dump full payloads or personal data into general event logs. For sensitive information:

```text
source_record_ref
feature_snapshot_id
feature_names + numeric evidence (permission-checked)
restricted_raw_evidence_ref
policy_manifest_id
baseline_version
reason_codes
cohort_count + score components
```

Record **which features were standardized, by which rule and version**. If `country` was inferred from IP, never call it the merchant's verified country. If `currency` was emitted by a producer, checking it against the merchant's reference currency needs a dedicated accuracy/consistency rule.

### 16.2. Group-Level and Time-Level Outcomes

When 5,000 post-release transactions all carry `WEB+CASH`, logging 5,000 identical row alerts causes an **alert storm** without explaining the cause.

Alongside record-level evidence, create a **group incident** carrying:

```text
incident_id
rule_id/version
source_system + producer_version
cohort + business_window
first_seen_at, last_seen_at
affected_record_count
expected_rate, observed_rate
representative_evidence_refs
suspected_release_id
owner, severity, remediation_state
```

This intentionally groups alerts **without erasing** the record-level lineage needed for reconciliation and remediation.

## 17. Monitoring and Evaluating Detection Quality

### 17.1. Minimum Denominators Needed on a Dashboard

| Metric | Definition | Caution |
| --- | --- | --- |
| `input_rows` | Rows in original snapshot and scope | Includes unevaluated rows |
| `eligible_rows` | Rows passing grain, state, rule prerequisites | Never hide missing/invalid rows |
| `policy_evaluable_rows` | Rows with an active policy/manifest | Differs from `eligible_rows` if rules are missing |
| `baseline_evaluable_rows` | Rows with sufficient cohort baselines | Never infer from published output counts |
| `hard_rule_violation_rows` | Rows breaching authoritative policies | Requires evidence/source refs |
| `statistical_candidate_rows` | Rows exceeding statistical thresholds | **Not synonymous with confirmed defects** |
| `low_support_rows` | Rows in cohorts below minimum size | Restricts inference; never treat as PASS |
| `new_combination_rows` | Rows with combinations unseen in training | May reflect valid rollouts |
| `amount_outlier_rows` | Rows outside cohort distribution | Requires matching currency/segment |
| `reviewed_alerts` | Alerts with post-hoc labels | Review samples may be biased |
| `confirmed_quality_incidents` | Cases verified as defective data | Do not mix with fraud or "rare" |
| `false_positive_count` | Alerts verified legitimate | Annotate review workflow |
| `drift_signals` | Distribution/combination share shifts | Does not auto-diagnose root cause |
| `evaluation_error_rows` | Failed queries/models/inference | Separate from normal |

Example coverage rates:

\[
\text{Policy coverage}
=\frac{\text{policy\_evaluable\_rows}}{\text{eligible\_rows}},
\]

\[
\text{Baseline coverage}
=\frac{\text{baseline\_evaluable\_rows}}{\text{eligible\_rows}},
\]

\[
\text{Statistical alert share}
=\frac{\text{statistical\_candidate\_rows}}{\text{baseline\_evaluable\_rows}}.
\]

With denominator 0, the rate is **undefined**, never 0% errors. `statistical_candidate_rows` counts **distinct rows with at least one signal**, not summed per-feature flags; one row that is both a rare combo and an amount outlier contributes **one** to candidate rows.

### 17.2. Precision and Recall Require Reliable Labels

On an independently verified set:

\[
\text{Precision}=\frac{TP}{TP+FP},
\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

Yet sending **only flagged rows** to reviewers mostly yields `TP` and `FP`; you cannot know `FN` among unflagged rows. **Never auto-report 100% recall**. Design **review sampling** spanning both flagged and unflagged rows, across score tiers, cohorts, sources, and time, while weighing review cost and privacy.

**Precision on a review sample is not automatically system-wide precision.** Disclose sampling designs, label latency, annotators, and confidence when publishing numbers.

### 17.3. Choosing Thresholds by Error Cost

An order-value checking system optimizes for **review workload** and downstream impact:

| Threshold | Typical Behavior | Risk |
| --- | --- | --- |
| Very low | Many alerts, catches strange patterns easily | Alert fatigue, review backlog |
| Very high | Few alerts, saves review effort | Misses moderate-severity defects |
| Counting anomaly rate alone | Ignores severity | Lumps minor glitches with high-impact incidents |
| Data-product-specific severity | Prioritizes dangerous cases | Requires owner, policy, and evidence |

Never enforce one fixed score threshold across every merchant, currency, and period if distributions diverge significantly. Evaluate thresholds on **out-of-time** segmented sets with reviewer/owner sign-off.

### 17.4. Avoiding Self-Reinforcing Cleanup Loops

A dangerous feedback loop:

```text
1. Model flags 10% of rows as anomalous.
2. Pipeline deletes/quarantines all of them and retrains only on the remaining 90%.
3. New baseline treats distribution tails as errors by default.
4. Even more valid cases get rejected next cycle.
```

If defective data must be excluded from training, exclude strictly by **verified labels/investigations/policies**, recording versions and impact. Quarantined rows remain in the **original denominator** with explicit statuses; otherwise "clean data" rates inflate artificially.

## 18. Handling Pipeline Anomalies Without Losing Evidence

### 18.1. Proposed Multi-Layer Inspection Pipeline

```mermaid
flowchart TD
    A["Source snapshot + raw evidence"] --> B["Schema, grain, uniqueness, event time"]
    B --> C["Validate/standardize versioned features"]
    C --> D{"Input complete?"}
    D -->|No| E["INCOMPLETE_CONTEXT + quarantine/review"]
    D -->|Yes| F["Approved policy at event/as-of"]
    F -->|Not ready| G["REFERENCE_NOT_READY + retry/escalate"]
    F -->|Violated| H["RULE_VIOLATION + incident evidence"]
    F -->|Passed| I["Select cohort + frozen baseline version"]
    I --> J{"Sample size / baseline ready?"}
    J -->|No| K["LOW_SUPPORT / NO_BASELINE"]
    J -->|Yes| L["Conditional rarity + numeric deviations"]
    L --> M{"Threshold exceeded?"}
    M -->|Yes| N["ANOMALY_CANDIDATE + review queue"]
    M -->|No| O["OBSERVED_NORMAL"]
    H --> P["Owner review / root cause / correction"]
    N --> P
    E --> P
    P --> Q["Re-evaluate with new run + history"]
    O --> R["Publish according to product risk policy"]
    K --> R
    G --> R
```

**`LOW_SUPPORT`/`REFERENCE_NOT_READY` branches must not auto-publish as PASS.** The diagram shows they route to the publish-gate step, where the **data product dictates** whether provisional use with caveats/labels is allowed or publishing must block. For instance, low-materiality summary reports may permit `PROVISIONAL` figures, whereas settlement flows wait for full evidence.

### 18.2. Remediation Options by Evidence Level

| Case | Viable Action | What Not to Do |
| --- | --- | --- |
| Hard policy breach with source evidence | Block risky downstream use, open incident, verify accountable party | Auto-alter currency/status to make it valid |
| Rare combo permitted by policy | Flag review candidate, gather evidence, track rollout | Infer fraud/wrong value from frequency alone |
| Cohort-divergent amount | Reconcile invoice/ledger, unit, and transaction-type semantics | Cap value to p99 or replace with median |
| Missing country/currency | Completeness/validity rule; request source fix | Infer country from IP or default currency=VND without basis |
| Small-sample baseline | Backoff per policy, collect more history, human review | Borrow company-wide baseline and assert certainty |
| Post-release drift | Check deployment/config/producer version and campaign schedule | Retrain immediately to make alerts vanish |
| Model/SQL timeout | `EVALUATION_ERROR`, idempotent retry, track SLA | Count as `OBSERVED_NORMAL` because no alert fired |
| Late-arriving data | Update snapshot/run, keep prior results at old cutoff | Silently alter old reports using post-cutoff data |

### 18.3. When to Open a Grouped Incident

Suppose 20,000 post-release records flip `payment_method=CARD` to `CASH` while all other fields stay normal. Firing 20,000 individual alerts overwhelms on-call engineers.

A **grouped incident** should key on:

```text
incident_key = (
    rule_id,
    producer_version,
    source_system,
    cohort_id,
    business_window,
    reason_code
)

summary:
    affected_row_count
    baseline_rate
    observed_rate
    first_seen_at
    last_seen_at
    sample_evidence_refs
    source_snapshot_id
    severity
    owner
```

Even when grouped, keep **links to individual records/versions** for later reconciliation, backfill, and proof. Grouping alerts never means erasing lineage.

### 18.4. Avoid Automated Statistical "Cleaning"

Statements like:

```text
if amount > p99:
    amount = p99
if combination_count < 3:
    delete_row()
if currency_not_seen_before:
    currency = "VND"
```

**Are not grounded data fixes.** They introduce severe distortion, erase legitimate large orders, and corrupt financial reporting. If **winsorization/capping** is needed for a separate analytical model, log it as a **versioned feature transformation**, never overwriting raw transaction values or calling it corrected truth.

## 19. Testing and Acceptance Criteria

Test **multi-attribute relationships**, not merely individual values:

| Test ID | Data / Condition | Expected Outcome |
| --- | --- | --- |
| T01 | `VN,VND,WEB,CARD`, amount near median, sufficient samples | `OBSERVED_NORMAL` |
| T02 | `VN,VND,WEB,CARD`, amount exceeds robust z | `AMOUNT_OUTLIER_CANDIDATE` |
| T03 | `VN,EUR,WEB,CASH` prohibited by complete policy | `RULE_VIOLATION` |
| T04 | Allowed new pair with 0 training samples | `NOVEL_COMBINATION_REVIEW`, not flagged wrong |
| T05 | Same amount across different RETAIL/WHOLESALE cohorts | Outcomes may differ; uses matching cohort |
| T06 | Cohort has only 12 transactions | `LOW_SUPPORT`, never auto-concluded normal |
| T07 | No baseline for new currency | `NO_BASELINE` or separate policy check |
| T08 | `amount=NULL` or missing currency | `INCOMPLETE_CONTEXT` |
| T09 | Missing `event_at`, window indeterminable | Separate timestamp completeness/validity rule |
| T10 | `MAD=0` across 500 identical samples | `DEGENERATE_BASELINE_REVIEW`, no division by 0 |
| T11 | One payment retried 4 times | Only one logical payment per contract grain |
| T12 | Policy manifest not yet `FINALIZED` | `REFERENCE_NOT_READY`, do not mark pairs prohibited |
| T13 | Two conflicting active policy versions | `AMBIGUOUS_POLICY` or block |
| T14 | Target event pre-train yet available post-cutoff | Excluded from old-cutoff runs |
| T15 | Batch shifts WEB+CASH rate post-release | Grouped incident/drift alert with source version |
| T16 | Single record is both rare combo and amount outlier | One candidate record, two reason codes |
| T17 | Country/currency normalization changes | Parity test; policy/baseline version bumps |
| T18 | Model emits 1,000 alerts; only top 10 reviewed | Never publish full-set recall |
| T19 | Valid negative refund transaction | Dedicated `REFUND` rule/cohort; never force into sales scope |
| T20 | Personal data inside evidence | Authorized refs/masking only, no full payload logging |

### 19.1. SQL–Java Consistency Testing

When implementing the same rule in two engines:

1. Use **one shared fixture suite** covering currencies, segments, NULLs, amounts, timestamps, policy versions, and baseline versions.
2. Compare outcomes by `payment_id + record_version_id`, not row position.
3. Verify **intermediate values**: `cohort_n`, `combo_n`, `conditional_rate`, median, MAD, robust z, reason codes.
4. Publish rounding and boundary-operator rules (e.g., `rate < 0.005` differs from `rate <= 0.005`).
5. Enforce consistent timestamps and timezones; never rely on implicit server-timezone calendar dates.
6. Log discrepancies if the two engines diverge; never silently pick whichever emits fewer alerts.

**Notable discrepancy:** SQL `PERCENTILE_CONT` may interpolate in `double precision`, whereas Java consumes precomputed `BigDecimal` median/MAD. Production should **freeze and share one baseline artifact** or prove calculation equivalence, rather than expecting identical numbers when interpolation and rounding differ.

### 19.2. Performance and Operational Testing

Multi-attribute profiling risks **cardinality explosion**. Before deploying to pipelines:

- Estimate cohort counts and distinct attribute tuples per source.
- Avoid putting unique IDs, millisecond timestamps, or free text into frequency keys unnecessarily.
- Inspect **hot keys**, merchant skew, and high-volume sources.
- Bound memory and cost for `GROUP BY` and `PERCENTILE_CONT` by partition/data size.
- Use pre-aggregated versioned baselines rather than recomputing historical percentiles per record.
- Limit evidence payload sizes and enforce access controls; omit customer payloads from alerts.
- Track baseline build time, inference time, unevaluated record counts, and publish SLAs.
- Provide **approved fallbacks** when baselines lack samples instead of silently dropping transactions.

## 20. Hands-On Exercises

### 20.1. Exercise Dataset

The business has two segments: **RETAIL** and **WHOLESALE**. Every row is a `FINALIZED` logical payment at the same cutoff; policy `payments-v3` is closed and allows `VN,VND,WEB,CARD`, `VN,VND,WEB,CASH`, and `VN,VND,WEB,BANK_TRANSFER`. **`VN,EUR,WEB,CASH` is not allowed in that scope.**

Baseline data (closed training snapshot):

| Cohort | Training n | Sub-Combo in Cohort | Count | Median amount_minor | MAD |
| --- | ---: | --- | ---: | ---: | ---: |
| VN–RETAIL–WEB | 1,000 | VND + CARD | 980 | 800,000 | 200,000 |
| VN–RETAIL–WEB | 1,000 | VND + CASH | 20 | 800,000 | 200,000 |
| VN–WHOLESALE–WEB | 50 | VND + CARD | 50 | 10,000,000 | 2,000,000 |

Note: `cohort_n=1000` on both RETAIL rows is simply the **repeated denominator for readability**, not summed to 2,000. Sub-combination counts sum 980+20=1,000, and `BANK_TRANSFER` never appeared in RETAIL history.

Transactions to evaluate:

| Payment | Segment | Country | Currency | Channel | Method | amount_minor |
| --- | --- | --- | --- | --- | --- | ---: |
| X1 | RETAIL | VN | VND | WEB | CARD | 900,000 |
| X2 | RETAIL | VN | VND | WEB | CARD | 4,000,000 |
| X3 | RETAIL | VN | VND | WEB | CASH | 300,000 |
| X4 | RETAIL | VN | VND | WEB | BANK_TRANSFER | 800,000 |
| X5 | RETAIL | VN | EUR | WEB | CASH | 150 |
| X6 | WHOLESALE | VN | VND | WEB | CARD | 10,000,000 |
| X7 | RETAIL | VN | `NULL` | WEB | CARD | 900,000 |

Given `min_cohort_n=200`, `rare_rate_threshold=0.005` (0.5%), and `robust_z_threshold=5`. Statistical baselines apply to tuples passing policy.

### 20.2. Questions

1. Explain why `X1` and `X2` both pass value-domain checks yet get different anomaly outcomes.
2. Compute `P(VND+CASH | VN,RETAIL,WEB)`. Does `X3` get flagged `RARE_COMBINATION_CANDIDATE` at the 0.5% threshold?
3. Why is `X4` **novel yet allowed** rather than `RULE_VIOLATION`?
4. For `X5`, which step must run **before** statistical frequencies? What is the primary outcome?
5. `X6` has amount 10M, far above RETAIL's 800k median. May it be compared to RETAIL and flagged anomalous?
6. `X7` has `NULL` currency. Should it join `VN,RETAIL,WEB` and assume VND?
7. Compute robust z for `X2` given median 800,000 and MAD 200,000. What is its outcome at threshold 5?
8. If 10,000 new RETAIL–WEB transactions enter training **before re-evaluating an old transaction**, which dependencies must be persisted to reproduce the old result?
9. Write SQL computing `combination_count/cohort_n` by country, segment, channel, currency, method with the right denominator.
10. Design evidence JSON for `X2` including rule/version, amount, baseline cohort/n/median/MAD, score, cutoff, source snapshot, and reason code.
11. If merchants roll out COD and `WEB+CASH` jumps from 2% to 35%, is this an error? List evidence to check.
12. A batch duplicates after a retry, doubling `COUNT(*)` of a combination. Why must counts and baselines verify **grain/uniqueness** first?
13. If the policy manifest is missing yet a combination is very common, can we conclude `ALLOWED_BY_POLICY`?
14. If one payment gets two reason codes (`RARE_COMBO` and `AMOUNT_OUTLIER`), explain how to count **candidate records** vs. **signals** at the right grain.
15. Given a source record with `event_at` Dec 09 and `available_at` Dec 11, what must a report running with cutoff Dec 10 do?
16. A reviewer checks only the top 50 highest-scoring transactions and verifies 40 as defective. Can we publish precision/recall for all 100,000 transactions?
17. Propose separate operational policies for **marketing reports** vs. **financial settlement** when the same anomalous payment appears.
18. List three risks of using `-ln(0)`, uncalibrated model scores, or quantiles on a 10-row cohort.
19. Design SQL/Java tests right on thresholds `rate=0.005`, `robust_z=5`, `MAD=0`, and an unseen currency lacking a baseline.
20. After verifying a high transaction is valid, how do you use feedback to improve models without learning defective transactions as normal?

### 20.3. Solution Guide

**Questions 1–7:**

- `X1`: amount near median and common CARD combo. No rarity or amount-deviation signal ⇒ `OBSERVED_NORMAL`.
- `X2`: same CARD combo as X1, yet amount 4M vs. median 800k / MAD 200k:

\[
\frac{4,000,000-800,000}{1.4826\times200,000}
\approx10.79,
\]

so `AMOUNT_OUTLIER_CANDIDATE` (without auto-concluding wrong amount).
- `X3`: `20/1000=2%`, above `0.5%`. Not flagged **rare combo** under this threshold; amount is also unremarkable against baseline.
- `X4`: policy permits `BANK_TRANSFER`, yet history has 0 cohort samples; `NOVEL_COMBINATION_REVIEW` is a statistical signal, not a policy violation.
- `X5`: finalized policy **disallows** `VN/EUR/WEB/CASH`, so `RULE_VIOLATION` prior to statistics.
- `X6`: WHOLESALE cohort has `n=50<200`, yielding `LOW_SUPPORT`; never apply RETAIL median to WHOLESALE.
- `X7`: `INCOMPLETE_CONTEXT`; investigate source currency rather than auto-filling VND because it is common.

**Questions 8–15:**

- Persist `baseline_version`, training window/data as-of, training snapshot, feature/model versions, policy version, and evaluation cutoff.
- SQL must group `(country,merchant_segment,channel)` as the denominator and `(currency,method)` as the sub-combination. Never use totals across multiple countries/segments as one cohort's denominator.
- A payment with multiple signals contributes **1** to `statistical_candidate_rows`; if tracking signal-level counts, report signal occurrences separately.
- When a rollout lifts `WEB+CASH`, reconcile **COD policy, source/producer release, merchant mix, duplicate rows, timestamps/backfills, and per-cohort shares**.
- If policy is unready, never declare a combination checked, even if very frequent.
- Data with `available_at` after cutoff must not enter old-cutoff calculations; re-evaluate via a **new run/snapshot** once ingested.

**Questions 16–20:**

- 40/50 gives 80% **over the 50 reviewed** if labels are reliable, yet high-score selection is non-representative of the population; recall cannot be computed without FNs in unflagged data.
- Marketing reports may display values with warning labels per risk policy; financial settlement may quarantine or block publishing while hard policies or accuracy remain unverified.
- `-ln(0)` yields ungrounded infinity; uncalibrated scores are not probabilities; 10-row cohorts produce volatile quantiles/tail rates.
- On boundaries, distinguish `<` vs. `<=` and `>` vs. `>=`; when `MAD=0`, emit a dedicated status without dividing by 0.
- Feedback requires **labels and evidence**, reviewer/owner, dates, and versions, train/eval splits, and drift checks—never silently stripping all unusual points from training or labeling unverified alerts "normal".

## Pre-Deployment Checklist for Multi-Attribute Detection

- [ ] Defined **entity type/grain**, keys, snapshots, and transaction types accurately.
- [ ] Standardized currency/amount/timezone/features per **versioned policies**, preserving raw and lineage.
- [ ] Checked missingness, validity, uniqueness, and timeliness prior to statistics.
- [ ] Selected business-meaningful attribute combinations without injecting unique IDs that make every tuple rare.
- [ ] Distinguished **contract-prohibited** combinations from **historically rare** combinations.
- [ ] Verified authoritative policy sources, coverage, effective intervals, exceptions, and recorded/as-of times.
- [ ] Segmented cohorts by country/currency/segment/channel/time with sufficient statistical support.
- [ ] Published denominators, `min_cohort_n`, thresholds, and fallback rules.
- [ ] Persisted `training_window`, `training_data_as_of`, `source_snapshot_id`, and `baseline/model_version` to prevent leakage.
- [ ] Never compared amounts across currencies directly; never used `double` for final financial settlement.
- [ ] Separated `NO_BASELINE`, `LOW_SUPPORT`, `INCOMPLETE_CONTEXT`, and `REFERENCE_NOT_READY` from PASS.
- [ ] Never assigned true probability 0 to unseen combinations; smoothing requires finite/versioned domains.
- [ ] For median/MAD, handled `MAD=0` and skewed/multi-modal distributions.
- [ ] For multivariate models, validated covariance/nonlinearity, concept drift, and explainability.
- [ ] Tracked anomalies by **record** and by **signal** separately without summing reason counts as record counts.
- [ ] Attached raw/record versions, rules, cohorts, score components, baselines, cutoffs, and evidence refs.
- [ ] Protected PII and avoided logging sensitive data; never inferred fraud from an anomaly point alone.
- [ ] Configured severity/quarantine/review by data-product risk without auto-clamping amounts to median/p99.
- [ ] Monitored alert rates by source, producer version, cohort, business window, and rollouts.
- [ ] Evaluated precision/recall with proper labeled sets including unflagged samples; disclosed selection bias.
- [ ] Never auto-retrained on unlabeled suspect data; preserved versions and rollback paths on baseline changes.
- [ ] Implemented idempotent retries, backfills, and new-run re-evaluations while **preserving historical results**.
- [ ] Tested PostgreSQL/Java parity for NULLs, units, thresholds, timezones, `MAD=0`, and new policies.

## Key Takeaways

**Anomalies from multi-attribute combinations** indicate that a record, group, or period **differs from expectations when examining relationships across fields**. Individually valid values do not guarantee a business-valid **combination**; conversely, a rare tuple is not automatically an error. Within **DATA_QUALITY**, start from **trusted grain and source data**, enforce **authoritative hard rules**, and only then compare against **versioned cohort baselines and cutoffs** via conditional frequencies, quantiles/MAD, or suitable multivariate models. SQL/Java handle detection, scoring, and evidence capture; **business owners, error-cost evaluation, monitoring, time governance, and audit trails** separate fix-worthy defects from legitimate dynamics without turning statistical alerts into ungrounded verdicts.
