# Checking Representativeness and Data Collection Bias

## Lesson Objectives

In the **DATA_QUALITY** module, data can be **correctly formatted, duplicate-free, and complete across the received rows** while still leading to wrong conclusions because the subjects that were not collected **differ significantly** from those present. For example, a satisfaction survey sent only to app users omits customers who transact in person; a pipeline that only receives complete orders from the store channel while missing online orders will make the overall defect rate look lower than what actually needs to be evaluated.

This lesson belongs to the **Distribution and Drift** chapter, on the topic **"Checking Representativeness and Data Collection Bias"**. Learners need to distinguish **target population**, **sampling frame**, **observed sample**, **group coverage**, and the forms of **selection bias, nonresponse bias, coverage bias, measurement bias, and temporal bias**. The methods below help **detect, quantify, and report risk**; they do not turn a biased sample into a "representative sample" merely through a formula.

The content combines data profiling, metrics, alerts, defective record handling, pipeline controls, and hands-on **PostgreSQL/Java 17+**. The lesson ties to the six quality dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—especially when a result is *true on the observed data* yet **not representative** of the scope the report claims to describe.

After this lesson, learners can:

1. Distinguish **target population**, **sampling frame**, **eligible units**, **observed sample**, **respondents**, **raw rows**, and **canonical units**.
2. Point out the difference between **missing events relative to a mandatory manifest** and **nonresponse in a voluntary survey process**.
3. Measure group shares, observation rates, **percentage-point** gaps, representation ratios, and **total variation distance (TVD)**.
4. Compute a **post-stratification estimate** weighted to the target frame, clearly understanding assumptions and **missing not at random** risks.
5. Reconcile two collection snapshots with retries and late-arriving responses without using future data.
6. Design a quality gate that protects business decisions, along with auditing, monitoring, review, and controlled replay.

## 1. Why Does "Lots of Data" Not Mean "Representative"?

Suppose an enterprise wants to measure the **rate of records missing a contact reference** out of **10,000 eligible invited customers**. Only 5,500 people submit a response in the first measurement; of those, 221 responses lack the code. The observed rate is:

\[
221/5,500\approx 4.02\%.
\]

The figure 4.02% reflects **the people who responded**, not necessarily **all 10,000 invited people**. If a group with a high missing-code rate also responds less often, the overall observed result may be **underestimated**.

Three different questions:

- **Result on the received set:** how many responses have a missing field?
- **Representativeness:** do the group shares in the responses match the target population frame?
- **Inference about the target population:** can the behavior/values of nonrespondents be reliably estimated from respondents?

A good answer to the first question **does not automatically solve** the third question.

### 1.1. Six Sets and Concepts to Name Correctly

| Concept | Illustrative Symbol | Meaning |
| --- | --- | --- |
| **Target population** | \(U\) | All subjects to which the conclusion is intended to apply. |
| **Sampling frame** | \(F\) | Reachable/reconcilable list used to select or invite subjects. |
| **Eligible units** | \(N_g\) | Number of truly eligible subjects in each group \(g\), per the finalized frame. |
| **Invited/selected units** | \(I\) | People/entities selected for outreach or sampling. |
| **Observed/responding units** | \(n_g\) | Subjects with valid responses received and deduplicated. |
| **Raw intake rows** | \(R\) | Physical rows received; may contain retries, revisions, and malformed data. |

Do not assume \(F=U\). If the CRM frame only contains customers with a phone number, people without a number **are excluded right at the frame**; statistical methods applied to the CRM frame do not automatically generalize results to all customers.

**Context of the lesson example:** \(F\) is **10,000 eligible customers invited to a survey** according to an independent frame. **There is no contract requiring all 10,000 people to respond.** Therefore, `5,500/10,000 = 55%` is the **response/observation rate on the frame**, not proof that ETL dropped 4,500 mandatory events.

Conversely, if a producer signed a **manifest stating it must send 10,000 events**, receiving only 5,500 unique events is a **data completeness** issue. You must distinguish the **collection contract** before labeling something "missing".

### 1.2. Grain of Every Count

A customer may submit multiple responses or edit a survey before cutoff. Therefore, define:

- **One invited person** does not mean one raw row.
- **One unique response** is identified by `response_id` or a versioned response key; do not use name or phone number to deduplicate people on your own.
- **A response revision** may be a valid event, not a retry.
- **A retry with the same event ID and payload** can be deduplicated after verification.
- **A received response missing `contact_reference`** must still be counted in the observed sample, not excluded to make the missing-rate look nicer.

If a report only counts responses that passed a quality gate, people with missing data will **disappear** and create **selection bias right at the processing step**.

## 2. Taxonomy of Data Collection Bias

| Bias Type | Illustrative Scenario | Detection Method / Limitation |
| --- | --- | --- |
| **Coverage bias** | The frame only includes online customers; offline customers have no chance to appear. | Compare the frame with the target from an independent source; measure groups omitted from the frame. |
| **Selection bias** | Collecting more from easier-to-reach regions. | Compare group shares and the sampling procedure against the frame. |
| **Nonresponse bias** | Customers without a contact code complete the survey less often. | Compare respondents vs. nonrespondents on variables present in the frame; follow up on a sample of nonrespondents. |
| **Self-selection bias** | Only very satisfied or very upset users actively reply. | Record invitation method, propensity, and outreach channel; do not assume random response. |
| **Measurement bias** | Mobile displays shortened fields; counter staff ask differently from the web form. | Check schema, wording, units, collection method, and validation by channel. |
| **Temporal bias** | South/WEB responses arrive after the checkpoint; initial sample counts are incomplete. | Compare `as_of` snapshots, deadlines, event/ingest time, and finalization. |
| **Survivorship bias** | Analyzing only active accounts or completed transactions. | Check whether canceled, closed, rejected, or churned entities belong in the target. |
| **Processing/quality-filter bias** | Dropping all rows lacking an ID before computing missingness statistics. | Reconcile raw → canonical → accepted/quarantine; measure the full denominator. |
| **Duplicate amplification** | Retries from a well-performing channel are counted multiple times. | Verify event ID/version; compute raw and canonical counts independently. |

These names may overlap; the most important thing is to state clearly **the mechanism causing one group to be observed with a different probability than another** and whether that mechanism relates to the value being measured.

### 2.1. A Low Response Rate Does Not By Itself Prove Bias

If respondents are an appropriate random sample of all subjects in the frame, a low observation rate may **reduce precision** without necessarily causing systematic bias. Conversely, a fairly high observation rate can still be biased if nonrespondents belong to a group with distinct behavior.

Therefore, inspect the **selection mechanism, relationship to the outcome variable, and independent evidence**, rather than judging solely by a rule like "response rate must exceed X%".

### 2.2. Data Drift and Sampling Bias Are Related but Not Identical

- **Distribution drift:** the share of a feature in the currently observed set changes compared to the previous period.
- **Representation gap:** the group share in the sample differs from the **target/frame share** in the same period.
- **Collection bias:** the mechanism of selecting/receiving/measuring data causes the sample estimate to deviate from the target.

A product launch may genuinely increase the share of online customers in the **target population**; if the sample increases accordingly, it is not necessarily unrepresentative. Conversely, a pipeline that keeps the online share stable over many months while the target has shifted offline may show **no drift in the sample** yet still be **poorly representative**.

Therefore, measure **current sample vs current target** alongside **current sample vs historical sample**.

## 3. Measurement Contract and Population Frame Source

Before writing SQL, the data owner must specify:

| Field in Contract | Example / Question |
| --- | --- |
| `decision_population` | Customers invited to the survey, all buyers, or all visitors? |
| `population_owner` | Which CRM/master/registrar is accountable for the eligible count? |
| `eligibility_rule_version` | What is the "eligible" rule on the business date? |
| `frame_snapshot_id` | Independent source frame snapshot; is there a finalized version? |
| `business_date / effective_at` | Which period is measured, and in which timezone? |
| `stratification_keys` | Permitted region, channel, customer type, and segment keys. |
| `unit/grain` | One invited person, one response, or one event? |
| `selection_mechanism` | Were all invited or only a sample; random selection or voluntary? |
| `observation_window` | Until when are responses still accepted? |
| `as_of / collection_closed_at` | Checkpoint and provisional/final status of collection. |
| `quality_field` | Which field is missing, and under which conditions is it required? |
| `source_version / schema_version` | Did value-recording rules change across groups? |
| `normalization_policy` | How are NULL, blank, placeholder, and masking recognized? |
| `governance` | Purpose, access permissions, approval, and limits on data use. |

**Do not use the collected dataset itself as the source to define the target frame.** If the system only knows "there are 5,500 responses" and sets frame size = 5,500, every observation rate becomes a fake 100%.

### 3.1. Reconciling the Frame Against the True Target Population

Even a finalized frame with 10,000 rows still needs verification:

1. **Scope:** does the frame include every tenant/region/channel you intend to infer about?
2. **Uniqueness:** is an eligible entity counted twice in the frame?
3. **Validity:** are group codes, units, and effective dates valid?
4. **Completeness:** are people without the app, without an email, or with unactivated accounts missing?
5. **Timeliness:** does the frame represent the exact observation time?
6. **Provenance:** is the eligible count derived from an independent master, a manifest, or the response table itself?

Without evidence covering the real target, conclusions must be scoped only to **"within the observable and approved frame"**, never expanded to "all customers".

## 4. Representativeness Metrics: Counts, Shares, and Distribution Distance

Suppose groups \(g\) are non-overlapping `(region, channel)` combinations covering the entire frame.

\[
N=\sum_g N_g,\qquad n=\sum_g n_g.
\]

Let:

\[
p_g=\frac{N_g}{N},\qquad
q_g=\frac{n_g}{n}.
\]

\(p_g\) is the **group share in the frame**, and \(q_g\) is the **group share in the observed sample**.

### 4.1. Metrics to Distinguish

| Metric | Formula | Meaning and Limitations |
| --- | --- | --- |
| `observed_unique` | \(n_g\) | Count of unique responses at the correct grain at the checkpoint. |
| `raw_rows` | \(R_g\) | Physical rows, including retries. |
| `observation_rate` | \(n_g/N_g\) | Fraction of eligible units observed; not automatically a completeness SLA. |
| `frame_share` | \(p_g=N_g/N\) | Group share in the independent frame. |
| `sample_share` | \(q_g=n_g/n\) | Group share in the respondent sample. |
| `share_gap_pp` | \(100(q_g-p_g)\) | Under/over-representation in percentage points. |
| `representation_ratio` | \(q_g/p_g\), if \(p_g>0\) | Below 1 indicates under-representation by share. |
| `within_group_missing_rate` | \(m_g/n_g\) | Missing-field rate within the **observed group**. |
| `TVD` | \(\frac12\sum_g|p_g-q_g|\) | Total distance between two discrete distributions. |

**TVD is not the probability of a bad record, not a p-value, and does not automatically measure every dimension of bias.** It equals 0 when the **shares across the examined groups** match. A sample can still be heavily skewed by age, purchase history, or satisfaction level **within each group**.

For example, if the target has 20% S/WEB customers while the sample has only 3.64%, then:

- `share_gap_pp ≈ −16.36 pp`.
- `representation_ratio ≈ 0.182`.
- This discrepancy warrants investigation even if total responses number in the many thousands.

### 4.2. Using Evidence-Based Thresholds Instead of Turning Numbers into Universal Laws

An illustrative policy for the exercise:

- Compare the **exact frame version** of the same period and the right source/tenant.
- When **TVD > 10 percentage points**, route the sample to **REVIEW_REPRESENTATIVENESS**.
- When a critical group has an observation rate below **30%** and full-frame inference is still needed, require review for additional sampling.
- If the frame is not finalized or a target group is missing, **HOLD/do not extrapolate**.
- If there are duplicate event IDs with **conflicting payloads**, **BLOCK** until the input data is verified.
- While the collection window has not closed, tag as **PROVISIONAL** even though figures may be viewed as early signals.

The thresholds 10 pp and 30% are only **hypothetical policies**. High-risk domains require different thresholds, sample-size evaluation, measurement error analysis, group-omission cost assessment, and appropriate legal/ethical requirements.

### 4.3. Do Not Pool Group Rates Using a Crude Unweighted Mean

Whole-sample missing rate:

\[
p_{\mathrm{obs}}=\frac{\sum_gm_g}{\sum_gn_g}.
\]

If you simply take the average \(\frac14\sum_g(m_g/n_g)\), every group is weighted equally, even if one group has 200 responses and another has 2,400. That average is neither the actual rate in the sample nor the rate on the frame, unless a suitable **weighting scheme** is designed.

## 5. Reproducible PostgreSQL Dataset

This hands-on exercise runs in **a single PostgreSQL session**, and all data are **synthetic**. We measure the rate of **responses missing `contact_reference`** in a survey. Every valid response in the exercise requires this field; if missing, flag it for profiling while **keeping the response in the sample**.

The frame has **10,000 invited customers**, partitioned into four synthetic combinations **N/North, S/South × WEB/STORE**. These are not customer counts of any real organization or geographic region.

Two checkpoints in Vietnam timezone:

- **10:00 on 2026-12-10:** stage before response intake closes.
- **12:00 on 2026-12-10:** past the fixture's intake closing mark (**11:45**).

One S/WEB response batch arrives late at **11:30**. Two other groups have technical retries, so raw rows exceed canonical responses.

### 5.1. Creating the Independent Target Frame

~~~sql
CREATE TEMP TABLE population_frame (
    frame_date date NOT NULL,
    region_code text NOT NULL,
    channel text NOT NULL,
    eligible_population bigint NOT NULL
        CHECK (eligible_population > 0),
    frame_version text NOT NULL,
    frame_finalized_at timestamptz NOT NULL,
    PRIMARY KEY (frame_date, region_code, channel)
);

INSERT INTO population_frame VALUES
    ('2026-12-09','N','WEB',   4000,'frame-v1',
     '2026-12-10 09:00+07'),
    ('2026-12-09','N','STORE', 1000,'frame-v1',
     '2026-12-10 09:00+07'),
    ('2026-12-09','S','WEB',   2000,'frame-v1',
     '2026-12-10 09:00+07'),
    ('2026-12-09','S','STORE',3000,'frame-v1',
     '2026-12-10 09:00+07');

SELECT
    SUM(eligible_population) AS frame_population,
    COUNT(*) AS strata
FROM population_frame;
~~~

The result is **10,000 eligible units across four strata**. `eligible_population` is the number of **invited and eligible** customers, not a guarantee that everyone will submit a response.

### 5.2. Fixture Configuration for Generating Responses

~~~sql
CREATE TEMP TABLE collection_specs (
    frame_date date NOT NULL,
    region_code text NOT NULL,
    channel text NOT NULL,
    early_responses integer NOT NULL CHECK (early_responses >= 0),
    late_responses integer NOT NULL CHECK (late_responses >= 0),
    missing_early integer NOT NULL CHECK (missing_early >= 0),
    missing_late integer NOT NULL CHECK (missing_late >= 0),
    retry_copies integer NOT NULL CHECK (retry_copies >= 0),
    PRIMARY KEY (frame_date, region_code, channel),
    FOREIGN KEY (frame_date, region_code, channel)
        REFERENCES population_frame(frame_date, region_code, channel),
    CHECK (missing_early <= early_responses),
    CHECK (missing_late <= late_responses),
    CHECK (retry_copies <= early_responses)
);

INSERT INTO collection_specs VALUES
    ('2026-12-09','N','WEB',   2000,  0,100, 0,7),
    ('2026-12-09','N','STORE',  900,  0,  9, 0,0),
    ('2026-12-09','S','WEB',    200,300, 40,60,0),
    ('2026-12-09','S','STORE', 2400,  0, 72, 0,3);
~~~

`collection_specs` is a **test-data generator table**, not a verified frame or manifest source. Do not use the `early_responses/late_responses` counts from this table as an "expected target" in production test suites: doing so bakes in knowledge of the answer and masks bias.

### 5.3. Generating Raw Data and Late Events

~~~sql
CREATE TEMP TABLE raw_responses (
    intake_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    frame_date date NOT NULL,
    region_code text NOT NULL,
    channel text NOT NULL,
    respondent_ref text NOT NULL,
    source_seq integer NOT NULL,
    contact_reference text,
    received_at timestamptz NOT NULL
);

INSERT INTO raw_responses (
    frame_date, region_code, channel, respondent_ref,
    source_seq, contact_reference, received_at
)
SELECT
    s.frame_date,
    s.region_code,
    s.channel,
    'R:' || s.region_code || ':' || s.channel || ':'
         || LPAD(n.seq::text, 5, '0') AS respondent_ref,
    n.seq,
    CASE
        WHEN n.seq <= s.missing_early
          OR (
              n.seq > s.early_responses
              AND n.seq <= s.early_responses + s.missing_late
          )
            THEN NULL
        ELSE 'CONTACT-' || LPAD(n.seq::text, 6, '0')
    END AS contact_reference,
    CASE
        WHEN n.seq > s.early_responses
            THEN TIMESTAMPTZ '2026-12-10 11:30+07'
        ELSE TIMESTAMPTZ '2026-12-10 09:40+07'
    END AS received_at
FROM collection_specs s
CROSS JOIN LATERAL GENERATE_SERIES(
    1, s.early_responses + s.late_responses
) AS n(seq);

-- 10 raw retries, with the exact same respondent_ref and payload.
INSERT INTO raw_responses (
    frame_date, region_code, channel, respondent_ref,
    source_seq, contact_reference, received_at
)
SELECT
    frame_date, region_code, channel, respondent_ref,
    source_seq, contact_reference,
    TIMESTAMPTZ '2026-12-10 09:50+07'
FROM raw_responses
WHERE (
    region_code = 'N' AND channel = 'WEB'
    AND source_seq BETWEEN 1 AND 7
) OR (
    region_code = 'S' AND channel = 'STORE'
    AND source_seq BETWEEN 1 AND 3
);
~~~

The final dataset has **5,800 unique respondent IDs** and **10 raw copies** (7 in N/WEB, 3 in S/STORE), totaling **5,810 physical rows**. The **300 late responses** appear only in the 12:00 snapshot and are not counted at 10:00.

Records without `contact_reference` still have `respondent_ref` for deduplication; **do not** use the very field whose missingness you are measuring as the deduplication key. If the respondent ID itself is also missing or reused with different payloads, quarantine it under a separate rule rather than collapsing all NULLs into one ID.

### 5.4. Checking That Retries Do Not Carry Conflicting Content

~~~sql
SELECT
    respondent_ref,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        frame_date, region_code, channel,
        source_seq, contact_reference
    )) AS distinct_payloads
FROM raw_responses
GROUP BY respondent_ref
HAVING COUNT(*) > 1
ORDER BY respondent_ref;
~~~

The query returns **10 groups with two raw copies**, each having **1 business payload**. In production, if `distinct_payloads > 1`, you must not arbitrarily pick the first or last arriving row: it could be a **valid update** requiring versioning or a reused ID. In that case, classify it as `CONFLICTING_RESPONSE_ID` and preserve lineage.

### 5.5. Creating Profiles at Exactly Two Checkpoints

The query must start from the **independent four-group frame**, not from the raw table. If a group has no responses, it must still appear with an observed count of 0.

~~~sql
CREATE TEMP VIEW response_snapshots AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 10:00+07'),
        (TIMESTAMPTZ '2026-12-10 12:00+07')
),
scope AS (
    SELECT
        p.as_of,
        f.frame_date,
        f.region_code,
        f.channel,
        f.eligible_population,
        f.frame_version,
        f.frame_finalized_at
    FROM checkpoints p
    CROSS JOIN population_frame f
),
ranked AS (
    SELECT
        p.as_of,
        r.frame_date,
        r.region_code,
        r.channel,
        r.respondent_ref,
        r.contact_reference,
        ROW_NUMBER() OVER (
            PARTITION BY p.as_of, r.respondent_ref
            ORDER BY r.received_at, r.intake_row_id
        ) AS rn
    FROM checkpoints p
    JOIN raw_responses r
      ON r.received_at <= p.as_of
),
summarized AS (
    SELECT
        as_of, frame_date, region_code, channel,
        COUNT(*) AS raw_count,
        COUNT(*) FILTER (WHERE rn = 1) AS unique_respondents,
        COUNT(*) FILTER (WHERE rn > 1) AS retry_rows,
        COUNT(*) FILTER (
            WHERE rn = 1
              AND NULLIF(BTRIM(contact_reference), '') IS NULL
        ) AS missing_contact
    FROM ranked
    GROUP BY as_of, frame_date, region_code, channel
)
SELECT
    s.*,
    COALESCE(a.raw_count, 0) AS raw_count,
    COALESCE(a.unique_respondents, 0) AS unique_respondents,
    COALESCE(a.retry_rows, 0) AS retry_rows,
    COALESCE(a.missing_contact, 0) AS missing_contact,
    CASE
        WHEN s.frame_finalized_at > s.as_of
            THEN 'UNVERIFIED_FRAME_AT_ASOF'
        WHEN s.as_of < TIMESTAMPTZ '2026-12-10 11:45+07'
            THEN 'PROVISIONAL_COLLECTION'
        ELSE 'COLLECTION_WINDOW_CLOSED'
    END AS collection_state
FROM scope s
LEFT JOIN summarized a
  ON a.as_of = s.as_of
 AND a.frame_date = s.frame_date
 AND a.region_code = s.region_code
 AND a.channel = s.channel;
~~~

**Why is `as_of` needed inside `ROW_NUMBER`?** To evaluate each point in time strictly using **responses already available then**, without letting the 300 late responses retroactively alter the 10:00 rate.

**Why still record `collection_state=COLLECTION_WINDOW_CLOSED` when only 5,800/10,000 customers answered?** Closing the window means **ending response intake as scheduled**; it does **not** prove everyone was required to respond. **Nonresponse/representation gap** status must be tracked separately.

### 5.6. Group-Level Count Results

~~~sql
SELECT
    as_of,
    region_code,
    channel,
    eligible_population,
    raw_count,
    unique_respondents,
    retry_rows,
    missing_contact,
    collection_state
FROM response_snapshots
ORDER BY as_of, region_code, channel;
~~~

| Group | Frame eligible | Unique 10:00 | Missing 10:00 | Unique 12:00 | Missing 12:00 |
| --- | ---: | ---: | ---: | ---: | ---: |
| N / WEB | 4,000 | 2,000 | 100 | 2,000 | 100 |
| N / STORE | 1,000 | 900 | 9 | 900 | 9 |
| S / WEB | 2,000 | **200** | **40** | **500** | **100** |
| S / STORE | 3,000 | 2,400 | 72 | 2,400 | 72 |
| **Total** | **10,000** | **5,500** | **221** | **5,800** | **281** |

Raw count is **5,510** at 10:00 and **5,810** at 12:00 due to the 10 retries. Do not use raw rows to compute group shares or missing rates once retries are confirmed.

## 6. Computing Shares, Representation Gaps, and Missing Rates

### 6.1. View Computing Shares from Frame and Sample

~~~sql
CREATE TEMP VIEW representation_profile AS
WITH totals AS (
    SELECT
        s.*,
        SUM(eligible_population) OVER (
            PARTITION BY as_of
        ) AS total_frame,
        SUM(unique_respondents) OVER (
            PARTITION BY as_of
        ) AS total_observed
    FROM response_snapshots s
),
rates AS (
    SELECT
        t.*,
        eligible_population::numeric
            / NULLIF(total_frame, 0) AS frame_share,
        unique_respondents::numeric
            / NULLIF(total_observed, 0) AS sample_share,
        missing_contact::numeric
            / NULLIF(unique_respondents, 0) AS within_missing_rate
    FROM totals t
)
SELECT
    r.*,
    ROUND(
        100.0 * unique_respondents
              / NULLIF(eligible_population, 0), 2
    ) AS observation_rate_pct,
    ROUND(100.0 * frame_share, 2) AS frame_share_pct,
    ROUND(100.0 * sample_share, 2) AS sample_share_pct,
    ROUND(100.0 * (sample_share - frame_share), 2)
        AS share_gap_pp,
    ROUND(
        sample_share / NULLIF(frame_share, 0), 4
    ) AS representation_ratio,
    ROUND(
        100.0 * within_missing_rate, 2
    ) AS missing_contact_pct,
    frame_share / NULLIF(sample_share, 0)
        AS calibration_weight
FROM rates r;
~~~

If a group has `unique_respondents=0`, `within_missing_rate` and `calibration_weight` are NULL. This means **no evidence in that group**; never force it to a 0% missing rate. Estimations for the **entire frame** must **HOLD** whenever a target group has no data, unless another approved inference design exists.

### 6.2. Target Shares and Observed Shares

~~~sql
SELECT
    as_of, region_code, channel,
    eligible_population, unique_respondents,
    frame_share_pct, sample_share_pct,
    observation_rate_pct, share_gap_pp,
    representation_ratio, missing_contact_pct
FROM representation_profile
ORDER BY as_of, region_code, channel;
~~~

| Group | Target share | Share 10:00 | Share 12:00 | Observation rate 10:00 → 12:00 |
| --- | ---: | ---: | ---: | --- |
| N / WEB | **40%** | 36.36% | 34.48% | 50% → 50% |
| N / STORE | **10%** | 16.36% | 15.52% | 90% → 90% |
| S / WEB | **20%** | **3.64%** | **8.62%** | **10% → 25%** |
| S / STORE | **30%** | 43.64% | 41.38% | 80% → 80% |

S/WEB is clearly **under-represented**: it accounts for 20% of the target frame but only 3.64% of the initial sample and 8.62% of the end-of-window sample. Late responses **improve** representativeness, but they do not make the gap disappear.

**Do not conclude that 75% of S/WEB subjects were "lost in ETL"** from the 500/2,000 ratio. This exercise measures **voluntary response rate within an invited frame**. Finding ETL losses requires knowing how many events the **producer actually sent/committed** plus a separate manifest.

### 6.3. Computing All Metrics at Both Timestamps

~~~sql
SELECT
    as_of,
    SUM(eligible_population) AS target_frame,
    SUM(raw_count) AS raw_count,
    SUM(unique_respondents) AS unique_responses,
    SUM(retry_rows) AS duplicate_raw_rows,
    SUM(missing_contact) AS missing_contact,
    ROUND(
        100.0 * SUM(unique_respondents)
              / NULLIF(SUM(eligible_population), 0), 2
    ) AS overall_observation_rate_pct,
    ROUND(
        100.0 * SUM(missing_contact)
              / NULLIF(SUM(unique_respondents), 0), 2
    ) AS observed_missing_pct,
    ROUND(
        50.0 * SUM(ABS(frame_share - sample_share)), 2
    ) AS total_variation_distance_pp,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE unique_respondents = 0
               OR frame_finalized_at > as_of
        ) > 0 THEN NULL
        ELSE ROUND(
            100.0 * SUM(
                eligible_population * within_missing_rate
            ) / NULLIF(SUM(eligible_population), 0), 2
        )
    END AS post_strat_missing_estimate_pct
FROM representation_profile
GROUP BY as_of
ORDER BY as_of;
~~~

| Metric | 10:00 | 12:00 |
| --- | ---: | ---: |
| Eligible frame | 10,000 | 10,000 |
| Raw intake rows | **5,510** | **5,810** |
| Unique respondents | **5,500** | **5,800** |
| Retry extra rows | 10 | 10 |
| Missing `contact_reference` | **221** | **281** |
| Observation rate | **55.00%** | **58.00%** |
| **Observed missing-rate** | **4.02%** | **4.84%** |
| **TVD** | **20.00 pp** | **16.90 pp** |
| **Post-strat estimate** | **7.00%** | **7.00%** |

TVD drops from 20 pp to about 16.90 pp, meaning the sample moves **closer to the frame shares** after the late S/WEB responses arrive. However, the hypothetical review threshold of **10 pp** is still exceeded.

### 6.4. Do Not Confuse "TVD 16.90 pp" with a 16.90% Defect Rate

TVD measures the **distributional distance across groups**, not the rate of invalid records or missing people. You can have TVD = 0 even when the missing-data rate in the sample is high; conversely, TVD can be large even when every observed response is validly formatted. Therefore, a dashboard needs:

- `frame_share` and `sample_share`.
- `observation_rate` by group.
- `observed_missing_pct` by group and overall sample.
- `TVD` along with group gaps.
- Producer **completeness** metrics if a separate manifest exists.
- `as_of`, frame version, measurement rules, and collection window status.

## 7. When Can Weights Be Used to Adjust for Bias?

### 7.1. Post-Stratification Using Known Groups

If the frame has shares \(p_g\), each group has sample size \(n_g>0\), and observed missing rate \(r_g=m_g/n_g\), a **frame-standardized estimate** is:

\[
\hat r_{\text{post-strat}}=\sum_g p_g r_g.
\]

Example:

| Group | Frame share | Within-group missing rate |
| --- | ---: | ---: |
| N / WEB | 40% | 100/2,000 = **5%** |
| N / STORE | 10% | 9/900 = **1%** |
| S / WEB | 20% | 40/200 = 100/500 = **20%** |
| S / STORE | 30% | 72/2,400 = **3%** |

At both checkpoints:

\[
0.40(5\%)+0.10(1\%)+0.20(20\%)+0.30(3\%)
=\boxed{7.00\%}.
\]

This is a **conditional model/design-based estimate**, **not a verified true missing rate across all 10,000 people**. People who **did not respond** never had their `contact_reference` observed, so the true rate in that subgroup remains unknown.

### 7.2. Conditions for a Reliable Estimate

Post-stratification primarily corrects **share imbalance across observed groups** provided that:

1. The frame accurately reflects the target population for inference.
2. Groups are **non-overlapping**, cover the population sufficiently, and are consistently defined.
3. Every group has enough observed data to estimate \(r_g\).
4. Within each group, the nonresponse mechanism **does not make the missingness rate among observed individuals systematically different** from nonrespondents after conditioning on the variables used (**within-group missing at random** assumption, or a validated propensity model).
5. Timing, questioning method, and missingness definition logic are identical across groups.
6. No data-source artifact or fraud causes a group to differ in the measurement itself.

If people **missing `contact_reference`** tend to **submit the survey even less often within S/WEB**, then the observed 20% may still be **lower than the missing rate across all of S/WEB**. Weighting across four groups **cannot fix residual bias inside a group** (*missing not at random*).

Therefore, you need verification sampling of **nonrespondents**, reconciliation against variables available in the frame, or an independent random sampling design. Never claim "weighting removed all bias".

### 7.3. Inverse-Share Weights

Let:

\[
w_g=\frac{p_g}{q_g},
\qquad q_g>0.
\]

| Group | Weight 10:00 | Weight 12:00 |
| --- | ---: | ---: |
| N / WEB | **1.1000** | **1.1600** |
| N / STORE | **0.6111** | **0.6444** |
| S / WEB | **5.5000** | **2.3200** |
| S / STORE | **0.6875** | **0.7250** |

At 10:00, each S/WEB response needs a weight of about **5.5** to restore the group share from 3.64% back to 20%. Large weights can make estimates **sensitive to a few unusual responses**.

Do not arbitrarily cap weights (*weight trimming*) and then continue claiming the result matches the original target. Any capping/raking/calibration operation must have versioning, an impact report, and a bias–variance evaluation.

### 7.4. Effective Sample Size Diagnostic Due to Weight Dispersion

A common diagnostic metric:

\[
n_{\mathrm{eff}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Using the weights in the fixture (repeated for each respondent), the approximate estimates are:

- **10:00:** `n=5,500`, `n_eff ≈ 3,043`.
- **12:00:** `n=5,800`, `n_eff ≈ 4,794`.

This shows that uneven weights can make **informational efficiency lower than the raw response count**. However, because the data here come from **voluntary responses** rather than a complete probability sample, `n_eff` by the formula above is only a **weight-dispersion diagnostic**, **insufficient to infer standard errors, confidence intervals, or unbiasedness**.

### 7.5. SQL Measuring Weights and Effective Sample Size

~~~sql
SELECT
    as_of,
    region_code,
    channel,
    unique_respondents,
    ROUND(calibration_weight, 4) AS calibration_weight
FROM representation_profile
ORDER BY as_of, region_code, channel;

SELECT
    as_of,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE unique_respondents = 0
               OR calibration_weight IS NULL
        ) > 0 THEN NULL
        ELSE ROUND(
            POWER(
                SUM(unique_respondents * calibration_weight), 2
            ) / NULLIF(
                SUM(
                    unique_respondents
                    * calibration_weight * calibration_weight
                ), 0
            ), 0
        )
    END AS diagnostic_effective_sample_size
FROM representation_profile
GROUP BY as_of
ORDER BY as_of;
~~~

If a group has 0 respondents, the weight division is **undefined**; you cannot "fix" it by assigning an arbitrarily huge weight. Additional collection or explicit scoping of inference limits is required.

## 8. Distinguishing Between-Group Bias and Within-Group Bias

In the fixture, `missing_contact` within each group remains stable across both checkpoints:

- N/WEB: **5%**.
- N/STORE: **1%**.
- S/WEB: **20%**.
- S/STORE: **3%**.

Yet the **whole-sample** missing rate rises from **4.02% to 4.84%**. The cause in the fixture is that **S/WEB responses (the high missing-rate group) increased their share**, not that the producer suddenly degraded values inside each group.

This is a **composition effect**. A dashboard looking only at whole-sample missing rate will easily conclude "by 12:00 data quality worsened", when in reality **collection reached more of the under-represented group**.

Conversely, a drop in the overall rate can also occur because a high-defect group was **skipped**, not because quality improved.

### 8.1. When Groups Are Defined Too Coarsely

If you stratify only by WEB/STORE and drop region, the S/WEB group with 10% initial response is mixed with N/WEB at 50%. The overall WEB rate hides the large regional gap.

When defining strata, balance:

- **Sufficient granularity** to reveal differing collection mechanisms.
- **Sufficient sample size** to avoid unstable estimates.
- **Only variables permitted for collection** and holding business value.
- Avoiding stratification on **unobserved outcomes** or variables affected by the sampling process itself without validation.
- Having a policy when a stratum is rare, empty, or access-restricted.

### 8.2. Additional Checks for Real Targets

An applied analysis usually needs **more than group shares**:

- Coverage of accounts without the app relative to CRM/master.
- Differences in purchase frequency, active status, or form completion capability between respondents and nonrespondents.
- Were any groups never invited in the first place?
- Does survey length or device type cause systematic drop-off?
- Could data-entry staff use the same default answer for multiple people?
- Were any respondents interviewed multiple times or using multiple accounts?
- Are missing-field responses missing at the source or masked/restricted from access?

**A small TVD across four groups does not guarantee the sample is representative on every characteristic**, and weighting across four groups does not solve unmeasured bias.

## 9. Late Arrivals, Retries, and Snapshot History

### 9.1. Distinguishing Three Types of Discrepancy

1. **Late responses within the window:** 300 S/WEB responses arrived at 11:30, before the 11:45 window close. They must not be placed into the 10:00 checkpoint.
2. **Technical retries:** 10 duplicate raw rows, leaving canonical responder counts unchanged.
3. **Nonresponse:** 4,200 subjects in the frame have no response by 12:00. They are not automatically 4,200 events dropped by ETL.

If a producer promised a list of `response_event_id` values to deliver in full and the pipeline dropped some events from that list, there must be a **separate manifest completeness check** on the emitted response stream. Do not conflate survey nonresponse with ingestion delivery failures.

### 9.2. One Checkpoint Is Not the "Final" Snapshot

| Milestone | Permitted Conclusion |
| --- | --- |
| Frame finalized 09:00 | Know the four eligible groups under `frame-v1`. |
| Early responses up to 09:40 | Have 5,500 canonical respondent IDs in the fixture. |
| Retries 09:50 | Raw increases by 10; canonical is unchanged. |
| Evaluation 10:00 | **PROVISIONAL**; S/WEB is strongly under-represented. |
| Additional responses 11:30 | S/WEB rises from 200 to 500 unique respondents. |
| Window close 11:45 | Stop intake according to the fixture collection schedule. |
| Evaluation 12:00 | Response set finalized for the window; **selection/nonresponse bias still remains**. |

Do not overwrite the 10:00 metrics with the 12:00 figures without a version and `as_of`; doing so makes it impossible to explain why a dashboard showed 4.02% at 10:00 and 4.84% at 12:00.

### 9.3. Detecting Intentional or Accidental Filtering

A system that simply runs:

~~~sql
-- The following filter can introduce bias into missingness analysis:
SELECT COUNT(*)
FROM raw_responses
WHERE contact_reference IS NOT NULL;
~~~

on a pre-filtered dataset will **drop the very records missing `contact_reference`**. Do not use a missing rate calculated from `contact_reference IS NOT NULL` to conclude the field is 100% populated.

Similarly, dropping responses from the STORE channel due to schema mismatch can wipe out the STORE group's **target share**, causing conclusions on WEB to be misrepresented as "the whole market".

### 9.4. Collection Rule Differences Across Groups

If the WEB form requires filling in `contact_reference` while STORE staff are allowed to skip it, the two missing rates are measuring **different rules**. Store:

- `form_version`, `app_version`, `schema_version`.
- Field flags `required/not_applicable/masked`.
- Normalization rules for NULL, blank, and placeholder.
- Validation or autofill rules.
- Rollout timing by region/channel.

A high rate in S/WEB could also stem from a **schema difference**, not just nonresponse. Representativeness and measurement consistency must be checked together.

## 10. Java 17+: Scoring Representativeness Before Publication

The following Java example uses the standard library to compute **observed missing-rate**, **TVD**, and **post-strat estimate**, returning an illustrative gate. The input consists of four strata already SQL-profiled from a **trusted frame and canonical response IDs**. It does **not** automatically assume nonrespondents share the same characteristics as respondents.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RepresentationQualityGate {
    enum Gate {
        PROVISIONAL,
        PASS_PROFILE_CHECK,
        REVIEW_REPRESENTATIVENESS,
        HOLD_NO_FRAME_OR_GROUP,
        BLOCK_INVALID_EVIDENCE
    }

    record Stratum(
        String region,
        String channel,
        long eligiblePopulation,
        long uniqueRespondents,
        long rawRows,
        long missingContact,
        boolean frameVerified
    ) {}

    record Result(
        Gate gate,
        long framePopulation,
        long respondents,
        BigDecimal observedMissingPct,
        BigDecimal postStratEstimatePct,
        BigDecimal tvdPp,
        String finding
    ) {}

    static BigDecimal ratio(long numerator, long denominator) {
        return BigDecimal.valueOf(numerator).divide(
            BigDecimal.valueOf(denominator),
            12, RoundingMode.HALF_UP
        );
    }

    static BigDecimal pct(BigDecimal fraction) {
        return fraction.multiply(new BigDecimal("100"))
            .setScale(2, RoundingMode.HALF_UP);
    }

    static Result invalid(String why) {
        return new Result(
            Gate.BLOCK_INVALID_EVIDENCE, 0, 0,
            null, null, null, why
        );
    }

    static Result evaluate(
        List<Stratum> rows,
        boolean collectionWindowClosed,
        BigDecimal tvdReviewThresholdPp
    ) {
        if (rows == null || rows.isEmpty()
                || tvdReviewThresholdPp == null
                || tvdReviewThresholdPp.signum() < 0) {
            return invalid("MISSING_PROFILE_OR_POLICY");
        }

        long totalFrame = 0;
        long totalRespondents = 0;
        long totalMissing = 0;
        boolean unverifiedFrame = false;
        boolean emptyStratum = false;
        Set<String> seen = new HashSet<>();

        for (Stratum s : rows) {
            if (s == null || s.region() == null
                    || s.channel() == null
                    || s.region().isBlank()
                    || s.channel().isBlank()
                    || !seen.add(s.region() + "|" + s.channel())
                    || s.eligiblePopulation() <= 0
                    || s.uniqueRespondents() < 0
                    || s.uniqueRespondents() > s.eligiblePopulation()
                    || s.rawRows() < s.uniqueRespondents()
                    || s.missingContact() < 0
                    || s.missingContact() > s.uniqueRespondents()) {
                return invalid("INVALID_COUNTS_OR_DUPLICATE_STRATUM");
            }

            totalFrame = Math.addExact(totalFrame, s.eligiblePopulation());
            totalRespondents = Math.addExact(
                totalRespondents, s.uniqueRespondents()
            );
            totalMissing = Math.addExact(
                totalMissing, s.missingContact()
            );
            if (!s.frameVerified()) unverifiedFrame = true;
            if (s.uniqueRespondents() == 0) emptyStratum = true;
        }

        if (totalRespondents == 0 || unverifiedFrame || emptyStratum) {
            return new Result(
                Gate.HOLD_NO_FRAME_OR_GROUP,
                totalFrame, totalRespondents,
                totalRespondents == 0
                    ? null : pct(ratio(totalMissing, totalRespondents)),
                null, null,
                "FRAME_OR_SOME_STRATA_NOT_OBSERVABLE"
            );
        }

        BigDecimal tvdFraction = BigDecimal.ZERO;
        BigDecimal adjustedRate = BigDecimal.ZERO;
        for (Stratum s : rows) {
            BigDecimal targetShare = ratio(
                s.eligiblePopulation(), totalFrame
            );
            BigDecimal sampleShare = ratio(
                s.uniqueRespondents(), totalRespondents
            );
            BigDecimal withinMissing = ratio(
                s.missingContact(), s.uniqueRespondents()
            );
            tvdFraction = tvdFraction.add(
                targetShare.subtract(sampleShare).abs()
            );
            adjustedRate = adjustedRate.add(
                targetShare.multiply(withinMissing)
            );
        }

        BigDecimal observedPct = pct(
            ratio(totalMissing, totalRespondents)
        );
        BigDecimal tvdPp = tvdFraction
            .multiply(new BigDecimal("50"))
            .setScale(2, RoundingMode.HALF_UP);
        BigDecimal adjustedPct = pct(adjustedRate);

        // Provisional checkpoint does not allow final sample conclusions yet.
        if (!collectionWindowClosed) {
            return new Result(
                Gate.PROVISIONAL, totalFrame, totalRespondents,
                observedPct, adjustedPct, tvdPp,
                "COLLECTION_WINDOW_NOT_CLOSED"
            );
        }
        if (tvdPp.compareTo(tvdReviewThresholdPp) > 0) {
            return new Result(
                Gate.REVIEW_REPRESENTATIVENESS,
                totalFrame, totalRespondents,
                observedPct, adjustedPct, tvdPp,
                "SAMPLE_MIX_DIFFERS_FROM_TARGET"
            );
        }
        return new Result(
            Gate.PASS_PROFILE_CHECK,
            totalFrame, totalRespondents,
            observedPct, adjustedPct, tvdPp,
            "MEASURED_STRATA_WITHIN_MONITORING_BAND_ONLY"
        );
    }

    public static void main(String[] args) {
        List<Stratum> atTen = List.of(
            new Stratum("N","WEB",4000,2000,2007,100,true),
            new Stratum("N","STORE",1000,900,900,9,true),
            new Stratum("S","WEB",2000,200,200,40,true),
            new Stratum("S","STORE",3000,2400,2403,72,true)
        );
        List<Stratum> atTwelve = List.of(
            new Stratum("N","WEB",4000,2000,2007,100,true),
            new Stratum("N","STORE",1000,900,900,9,true),
            new Stratum("S","WEB",2000,500,500,100,true),
            new Stratum("S","STORE",3000,2400,2403,72,true)
        );

        BigDecimal reviewAt = new BigDecimal("10.00");
        System.out.println(evaluate(atTen, false, reviewAt));
        // PROVISIONAL: n=5500, observed=4.02%, adjusted=7.00%, TVD=20.00pp

        System.out.println(evaluate(atTwelve, true, reviewAt));
        // REVIEW_REPRESENTATIVENESS:
        // n=5800, observed=4.84%, adjusted=7.00%, TVD=16.90pp
    }
}
~~~

**Limitations of the Java example:**

- `frameVerified=true` assumes independent evidence that the frame is complete for the desired population and accurate for the time point.
- `uniqueRespondents` must have a separate process checking ID/version/conflicting-payload retries.
- **PASS_PROFILE_CHECK** only states that the **measured strata** do not exceed the monitoring threshold; it does **not** prove the sample is unbiased on unmeasured variables or suitable for extrapolation.
- The post-strat result relies on the **within-stratum response comparability** assumption, **not a verified rate**.
- The demo does not yet classify nonresponse sources, consent-excluded records, frame revisions, sampling probabilities, bootstrap, or uncertainty estimation.
- `Math.addExact` can throw an exception if sums exceed the `long` range; production code needs numeric-type governance and exception handling.

Any system using scores/weights to make financial, access, or individual-level decisions requires dedicated review and approval. This lesson provides a **measurement-quality gate**, not a decision model about individuals.

## 11. Quality Gate and Report Release Rules

### 11.1. Three Status Levels to Separate

| Level | Input | Conclusion |
| --- | --- | --- |
| **Data ingestion gate** | Event ID, retries, checksums, manifest of responses sent by producer | Responses are received and stored properly, without loss or wrong duplication. |
| **Collection process gate** | Collection window, invitations, contact attempts, nonresponse | Response rate and timing have been verified. |
| **Representativeness gate** | Target frame, strata, distribution gaps, nonresponse mechanism | To what extent the sample can describe the target, and with what caveats. |

An ingestion gate PASS does not replace the representativeness gate. For example, you can collect **all 5,800 response events emitted by the producer**, yet still fail to represent the **10,000 eligible invitees**.

### 11.2. Policy for the Fixture's Two Checkpoints

| Checkpoint | Evidence | Illustrative Decision |
| --- | --- | --- |
| **10:00** | Finalized frame, 5,500 respondents, TVD 20 pp, window still open | **PROVISIONAL**; report tentatively only with as-of and limitations. |
| **12:00** | Window closed, 5,800 respondents, TVD 16.90 pp, S/WEB only 25% observation | **REVIEW_REPRESENTATIVENESS**; do not publish observed rate as population-wide rate without explanation. |
| No independent frame | Target shares unknown | **HOLD**; cannot measure representativeness. |
| A target stratum has no responses | Cannot compute within-stratum rate | **HOLD / supplement sample**, do not guess 0%. |
| Duplicate ID with conflicting payload | Canonical count unknown | **BLOCK** measurement run until resolved. |
| Frame shares match on a few variables but nonresponse bias unchecked | Hidden bias may still exist | **PASS share check** (if policy allows), not PASS for whole-population inference. |

For a report describing only the **5,800 respondents**, publishing the **observed missing-rate 4.84%** with a clear label after data-quality checks may be permitted. For a report claiming **"missing rate across all 10,000 invited people"**, 4.84% must not be used as fact; **7.00% is also only an assumption-based estimate**. Consumers must approve the inference design, uncertainty level, and usage constraints.

### 11.3. Controlled Processing Flow

~~~mermaid
flowchart TD
    A["Target population + eligibility contract"] --> B["Independent frame + strata + version"]
    C["Raw intake + timestamps + event IDs"] --> D["Validate / dedupe / quarantine"]
    B --> E["Analyze frame vs observed as-of"]
    D --> E
    E --> F["Coverage, share gaps, TVD, missingness"]
    F --> G{"Quality / representativeness gate"}
    G -->|PASS profile| H["Report with clear scope and caveats"]
    G -->|PROVISIONAL| I["Monitor until window closes"]
    G -->|REVIEW| J["Follow up missing groups / independent audit"]
    G -->|HOLD/BLOCK| K["Fix frame / contract / intake"]
    J --> L["Recompute with new snapshot version"]
    I --> L
    K --> L
    L --> E
    E --> M["Metrics + evidence + lineage + audit"]
~~~

## 12. Continuous Monitoring and Actionable Alerting

### 12.1. Group-Level and Period-Level Metrics

| Metric | Denominator / Definition | Explanatory Alert |
| --- | --- | --- |
| `frame_eligible_count` | By target strata × frame version | Unusual frame fluctuation; inspect source. |
| `observed_unique_responses` | Unique response IDs after deduplication | Sample size at each `as_of`. |
| `raw_rows / duplicate_rows` | Intake rows and verified retries | Detect duplicate amplification. |
| `response_observation_rate_pct` | Observed unique / eligible frame | Observability; **not automatically ETL completeness**. |
| `target_share_pct` | Eligible group / total eligible | Target share from independent frame. |
| `sample_share_pct` | Unique group / total unique | Collected sample composition. |
| `share_gap_pp` | Sample share − frame share | Under/over-represented groups. |
| `representation_ratio` | Sample share / frame share | Compare relative representation. |
| `TVD_pp` | Half the sum of absolute share differences | Total distance across strata. |
| `observed_missing_pct` | Missing / eligible unique respondents | Quality within the sample, not the whole frame. |
| `post_strat_estimate_pct` | Sum of frame share × within missing rate | Assumption-based estimate; requires labeling. |
| `weight_max / weight_ess` | Calibration weight dispersion | Detect sensitivity to sparsely observed groups. |
| `frame_coverage_gap` | Target subjects absent from frame, if independent source exists | Measure undercoverage outside the frame. |
| `late_response_count` | Responses after checkpoint, within/outside window | Separate temporal bias from collection failures. |
| `quarantined_response_count` | Missing/conflicting IDs or schema violations | Never drop from denominator without reporting. |
| `nonresponse_followup_rate` | Additional respondents / validly followed-up group | Assess remediation impact. |

Metrics should carry `business_date`, `as_of`, `frame_version`, `response_schema_version`, and `rule_version`. Do not compare TVD across two dates that use **different frame/strata definitions** and call it true drift without normalization.

### 12.2. Example Alert After Window Close

~~~text
DATA_QUALITY / REPRESENTATIVENESS
frame_date=2026-12-09
as_of=2026-12-10T12:00:00+07:00
frame_version=frame-v1
collection_state=COLLECTION_WINDOW_CLOSED
frame_population=10000
observed_unique=5800
raw_rows=5810
retry_extra_rows=10
observation_rate_pct=58.00
observed_contact_missing_pct=4.84
post_strat_contact_missing_estimate_pct=7.00
estimate_assumption=WITHIN_STRATUM_RESPONSE_COMPARABILITY
tvd_pp=16.90
largest_underrepresented_group=S/WEB
s_web_target_share_pct=20.00
s_web_sample_share_pct=8.62
s_web_observation_rate_pct=25.00
gate=REVIEW_REPRESENTATIVENESS
next_action=follow_up_nonrespondents_and_validate_frame_coverage
~~~

This is a **learning fixture**, not a metric report of any user or real business. In production, define access controls and security, and never put individual personal information into metric labels.

## 13. Investigating and Remediating Collection Bias

A responsible workflow:

1. **Confirm the inference target:** invited set, all customers, or one segment? Is the report claiming too broad a scope?
2. **Inspect the frame:** same business date, tenant, groups, and version; independent eligible count; group uniqueness; groups with zero chance of invitation.
3. **Inspect the collection mechanism:** do WEB and STORE have equal access, devices, operating hours, staff support, and response incentives?
4. **Inspect intake processing:** raw rows, unique IDs, retries, conflicting payloads, quarantined records, and masked fields.
5. **Compare snapshots at the right time:** before/after close, late-arriving responses, event time, and ingestion time.
6. **Profile by strata:** target share, sample share, observation rate, within-stratum missingness, and weight dispersion.
7. **Gather evidence on nonrespondents:** use variables in the frame or follow up with an approved independent random sample.
8. **Remediate collection:** adjust outreach channels, assist low-response groups, fix forms, filter logic, and mapping; do not fabricate artificial responses.
9. **Re-evaluate:** create a new snapshot, recompute metrics, inspect TVD and estimates, and document remediation impact.
10. **Publish transparently:** clearly state sample, frame, adjustment assumptions, and who is not represented.
11. **Maintain monitoring:** cohorts, seasonality, mix shifts, and downstream consumer consequences.

If the frame completely omits a group required by the target, **weighting across remaining groups cannot supply information about the never-observed group**. You must expand the frame/collection design or narrow the conclusion scope.

### 13.1. Do Not "Fudge the Numbers" to Pass a Quality Gate

Risky practices:

- Setting `eligible_population=observed_unique` to obtain a 100% observation rate.
- Dropping groups with zero responses from the frame.
- Excluding respondents with missing fields before computing the missing rate.
- Merging multiple people by shared phone/email to shrink the denominator.
- Deduplicating valid updates as retries without versioning.
- Assigning huge weights to small groups without evaluating variance/ESS.
- Treating the standardized 7.00% rate as ground truth while dropping all caveats.
- Using data arriving by 12:00 to replace evidence at the 10:00 checkpoint.
- Comparing two periods with different targets without locking the frame again.

The goal of DATA_QUALITY is to **increase the trustworthiness of conclusions**, not to produce a dashboard whose numbers merely look compliant.

## 14. Mapping to the Six Data Quality Dimensions

| Dimension | Related Controls When Assessing Representativeness |
| --- | --- |
| **Completeness** | Is the frame complete, is the eligible subject list accurate, and were all producer-committed data delivered? |
| **Validity** | Are region/channel, IDs, effective dates, contact reference patterns, and response statuses valid? |
| **Accuracy** | Does the frame reflect the real target, are field measurements from authoritative sources, and are extrapolated conclusions grounded? |
| **Consistency** | Do WEB and STORE share field definitions, counting logic, versions, and time windows? |
| **Uniqueness** | Is a person/response counted multiple times due to retries or faulty identity resolution? |
| **Timeliness** | Is the frame finalized, are late responses handled, and are published snapshots on time with preserved as-of history? |

A dataset with **0 NULLs, 0 duplicates, and 100% schema validity** can still fail to represent the target if collected only from easy-to-reach groups. Conversely, detecting a representation gap does not mean the observed records themselves are erroneous.

**Representativeness** is a property of the **sample relative to the analytical target**, not a row-by-row format check.

## 15. Practice Exercises

Use the tables `population_frame`, `collection_specs`, `raw_responses` and views `response_snapshots`, `representation_profile`:

1. **Concepts:** distinguish target population, sampling frame, and observed sample. Why might a complete CRM frame still fail to cover every customer under study?
2. **Data completeness:** why do 5,500 responses out of 10,000 invited customers not prove that ETL dropped 4,500 events?
3. **Grain:** with 10 retries, why are 5,510 `raw_rows` not 5,510 unique respondent IDs? If a response validly edits an answer, should it be deduplicated under the same respondent ID?
4. **Target frame:** compute the shares of the four groups out of 10,000 eligible units.
5. **10:00 sample:** compute the 5,500 unique respondents, 221 missing contacts, observed missing-rate, and S/WEB share.
6. **12:00 sample:** compute the 5,800 unique respondents and 281 missing contacts. Why did the observed missing-rate rise even though more people responded?
7. **Coverage vs representation:** compute the observation rate of N/STORE (900/1,000) and S/WEB (200/2,000 then 500/2,000). Do these two rates mean the same thing as `manifest_coverage`?
8. **Share gap:** compute the percentage-point difference between S/WEB and the frame at 10:00 and 12:00.
9. **TVD:** using the formula `0.5 × sum(abs(sample_share − frame_share))`, verify 20.00 pp and approximately 16.90 pp.
10. **Within-group rates:** compute 100/2,000, 9/900, 40/200, and 72/2,400; which group has the highest missing rate?
11. **Post-stratification:** compute \(0.4 \times 5\% + 0.1 \times 1\% + 0.2 \times 20\% + 0.3 \times 3\%\). Why is **7.00% not a verified ground truth**?
12. **Weight:** compute S/WEB `calibration_weight` at both checkpoints and explain why large weights make estimates more sensitive.
13. **Zero-response stratum:** suppose S/WEB had zero respondents. Could you continue computing `within_missing_rate` and the post-strat estimate by assigning 0%?
14. **Nonresponse bias:** if people missing a contact ID are even less likely to answer within each group, does post-stratification across the four strata completely eliminate the bias?
15. **Temporal bias:** why must the 300 S/WEB late responses not be counted in the 10:00 snapshot? Does the post-close result prove representativeness?
16. **Mix shift:** with identical missing rates inside each group, why can the whole-sample observed missing-rate rise from 4.02% to 4.84%?
17. **Measurement bias:** if STORE autofills a placeholder value while WEB stores NULL, how can you compare missing rates fairly?
18. **Java:** run `RepresentationQualityGate` with both checkpoints and an unverified-frame case; compare PROVISIONAL, REVIEW, and HOLD.
19. **Monitoring design:** propose alerts when TVD exceeds threshold, a critical group drops below observation rate, the frame is incomplete, or data are duplicated.
20. **Independent verification:** design a small random follow-up survey among nonrespondents to test the within-stratum comparability assumption.
21. **Ethics/privacy:** how do you report representativeness by region/channel without exposing personal data or creating unapproved discriminatory thresholds?
22. **Consumer contract:** draft two sentences accurately describing the scope of `observed_missing_pct` and `post_strat_missing_estimate_pct` for inclusion in a report.

### Quick Check Answers

- The frame has **10,000 eligible subjects**, with shares **N/WEB 40%**, **N/STORE 10%**, **S/WEB 20%**, **S/STORE 30%**.
- **10:00:** **5,510 raw**, **5,500 unique**, **10 retries**, **221 missing contacts** → **221/5,500 ≈ 4.02%**; TVD **20.00 pp**.
- **12:00:** **5,810 raw**, **5,800 unique**, **10 retries**, **281 missing contacts** → **281/5,800 ≈ 4.84%**; TVD **16.90 pp**.
- S/WEB has **200/2,000 = 10%** observation at 10:00 and **500/2,000 = 25%** at 12:00; target share 20%, sample share **3.64%** and **8.62%** respectively.
- Within-group missing rates: N/WEB **5%**, N/STORE **1%**, S/WEB **20%**, S/STORE **3%**, unchanged between checkpoints.
- **Post-strat estimate = 7.00%** at both marks, **meaningful only when** the frame is accurate and assumptions about respondents/nonrespondents within each group are credible.
- S/WEB weight **5.50** at 10:00 and **2.32** at 12:00; diagnostic `n_eff` near **3,043** and **4,794**.
- **PROVISIONAL** at 10:00 because the window has not closed; **REVIEW_REPRESENTATIVENESS** at 12:00 because TVD still exceeds the illustrative 10 pp threshold.
- **Survey nonresponse** differs from **events dropped by ingestion**; a contract/manifest is required before concluding source completeness.
- **4.84%** describes only those who responded; **7.00%** is an estimate standardized to frame shares, **not** a verified population-wide rate.

## Takeaways

**Evaluating representativeness must begin with the question "who does this data represent?"** Distinguish **target population, independent frame, observed unique sample, and unobserved individuals**; never turn nonresponse into an ingest error or use raw retries as sample size. Compare **stratum shares**, **observation rates**, **TVD**, and **within-group missing rates**, and clearly label **as_of/collection status**. Post-stratification can reduce composition bias when assumptions hold, but **it neither proves the true values of nonrespondents nor automatically eliminates all bias**. Combine PostgreSQL, Java 17, profiling, monitoring, quality gates, independent follow-ups, and auditing to publish properly scoped conclusions without overstating data reliability.
