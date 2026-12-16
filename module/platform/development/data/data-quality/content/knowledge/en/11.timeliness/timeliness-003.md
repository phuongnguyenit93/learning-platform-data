# Defining Readiness Deadlines Based on Business Needs

## Lesson Objectives

In the **DATA_QUALITY** module, **timeliness** is not simply “a fast pipeline” or “newly arrived data.” A data batch may be ingested in seconds yet remain **not ready** if partitions are missing, validity checks have not run, or source reconciliation is incomplete. Conversely, data updated once a day can fully meet expectations if consumers only need it for decisions first thing the next morning.

This lesson in the **Timeliness** chapter explains how to determine **data readiness deadlines** based on consumption time, business criticality, and operational constraints, and then turn those deadlines into measurable contracts, quality gates, and alerts executable in **SQL/Java**.

After this lesson, learners will be able to:

1. Distinguish **event latency**, **ingestion lag**, **data freshness**, **availability**, and **readiness**.
2. Derive readiness deadlines from **consumer decision times**, user preparation buffers, and mandatory processing steps.
3. Establish SLOs/SLAs with clear **time zones, business calendars, data dates, cutoff points, and pass criteria**.
4. Separate **quality-gate passage** from **on-time completion**, including late publications that eventually recover.
5. Use PostgreSQL and Java 17 to evaluate multiple data sources at fixed checkpoints, identifying delay causes and blast radius.
6. Design early warnings, fallback plans, replays, and auditable deadline-breach reports.

## 1. “Ready” Must Be Defined by the Data Consumer

Suppose the finance department needs to review the **previous day’s revenue report at 08:30 AM Vietnam time** to make reconciliation and discrepancy-handling decisions. The data team must ask:

- What time is the report needed to **make a decision**, not merely “what time does the job run”?
- How many minutes do users need to **open, inspect, and review results** before the meeting?
- Which sources, partitions, currencies, and transactions must the report cover?
- Which quality rules must **pass before publication**?
- If data is missing or late, may a partial report be used, or must it be blocked?
- What costs, risks, or notification obligations arise from late delivery?

From there, you can establish a **08:15 publication deadline** if consumers need **15 minutes** of preparation before making decisions at 08:30.

\[
\text{readiness\_deadline}
=
\text{business\_decision\_time}
-
\text{consumer\_preparation\_buffer}.
\]

In this example: **08:30 − 15 minutes = 08:15 (Asia/Ho_Chi_Minh)**.

This is only the **final deadline**; to meet it, upstream steps such as manifest delivery, transformation, rule checks, reconciliation, and publishing need **earlier completion targets**.

### 1.1. Comparing Business Needs

| Consumer / Data | Usage Need | Example Readiness Mark | Why One Shared SLA Does Not Work |
| --- | --- | --- | --- |
| Finance – daily revenue | Meeting and reconciliation at 08:30 Vietnam time | 08:15 on the reporting business day | Needs all sources and monetary reconciliation before the meeting. |
| Warehouse ops – stock state | Inbound/outbound decisions per shift | Before each shift’s stock-allocation mark | Can tolerate minutes of lag but requires completeness on critical SKUs. |
| Fraud / anomaly detection | Event-driven decisions | Seconds or minutes after transaction, per risk policy | Requires near-real-time systems, unlike daily reporting. |
| Campaign trend tracking | Periodic analytics | After ad sources finalize their windows | Can prioritize completeness over instant updates. |
| Compliance reporting | Filing at legal or contractual deadline | Prior to filing deadline with approval buffer | Requires audit trails, versioning, and sign-off. |

These marks only **illustrate how to reason backward from business needs**. There is no universal threshold like “5 minutes” or “24 hours” suited to every dataset.

## 2. Distinguishing Freshness, Latency, and Usability

A pipeline often has several “clocks”; name them precisely before designing metrics.

| Concept | Measurement Mark | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred in the business process | Order created at 09:00. |
| **Source commit time** | When the source persisted the change and could emit CDC | Transaction committed at 09:01. |
| **Ingestion time** | When the ingestion layer wrote the event to raw | Received at 09:03. |
| **Processing/validation time** | When transformation and checks finished | Checks finished at 09:06. |
| **Publish time** | When a qualifying snapshot was published to consumers | Published at 09:08. |
| **Business decision time** | When consumers need to use the data | Meeting at 09:30. |
| **Readiness deadline** | Latest time consumers must receive qualifying data | Deadline 09:15 given a 15-minute prep buffer. |
| **As-of/evaluation time** | Fixed mark asking “is it ready as of this time?” | Evaluated at 09:10. |

Some formulas:

\[
\begin{aligned}
\text{ingestion\_lag} &= \text{ingested\_at}-\text{source\_committed\_at},\\
\text{processing\_lag} &= \text{checks\_completed\_at}-\text{ingested\_at},\\
\text{publish\_lag} &= \text{published\_at}-\text{checks\_completed\_at},\\
\text{publication\_delay} &= \text{published\_at}-\text{readiness\_deadline}.
\end{aligned}
\]

A **positive publication delay** means publication occurred **past the deadline**; zero or negative means publication was not late. Measure this on the **final approved snapshot** after confirming all required sources and rules passed beforehand.

**Freshness**, by contrast, is the age of the data consumers see, for example:

\[
\text{freshness\_age}
=
\text{as\_of} - \max(\text{event\_time in published snapshot}).
\]

An order with a recent timestamp does not prove the data is complete: a single recent event can be ingested while thousands of earlier events from a source are still missing. Therefore, evaluate **freshness alongside coverage, validity, accuracy, consistency, and uniqueness**.

### 2.1. Ready Differs from Job Success

An ETL run returning exit code 0 might still:

- Have received fewer events than the manifest specifies.
- Lack mandatory keys or partitions.
- Contain rows with wrong currency codes, negative amounts, or invalid status codes.
- Remain unreconciled against the authoritative system.
- Not have completed all **required rule checks**.
- Have written staging tables without publishing a **consistent snapshot**.

For finance consumers, `READY` should mean:

> The snapshot for the required business date and sources is complete per contract, passed mandatory quality gates, reconciled on a compatible snapshot, and has been **successfully published** for consumer access.

Do not treat `received_rows = expected_rows` or `checks_failed = 0` as READY without proving that **the mandatory checks actually ran**.

## 3. Deriving Deadlines from Business Decisions

### 3.1. Working Backward from Consumption Time to Upstream

Suppose the report for business date `2026-12-09` serves a meeting at **08:30 on 10/12/2026, Vietnam time**. Illustrative schedule design:

| Milestone | VN Time (UTC+07) | Acceptance Criteria |
| --- | --- | --- |
| Sources finalize and provide manifests | 07:40 | Manifests/snapshots present for all mandatory sources. |
| Raw ingestion completed | 07:50 | Received full counts per manifest or explicitly logged gaps. |
| Transform/normalization completed | 08:00 | No unintended row/key loss outside documented transforms. |
| Reconciliation and quality gates completed | 08:10 | Mandatory checks have full evidence and passed. |
| **Data ready, published** | **08:15** | Consumers can read a valid version of the dataset. |
| Consumer preview | 08:15–08:30 | 15-minute buffer to inspect before the decision. |
| Business decision | 08:30 | Report must be ready for use. |

Intermediate milestones are **internal targets/checkpoints**; 08:15 is the **consumer-facing readiness deadline**. Leave buffer time for anomaly investigation, retries, or infrastructure incidents. Do not allocate all remaining time to transforms and forget reconciliation and publication.

This can be modeled as:

\[
D_{\mathrm{ready}}
= D_{\mathrm{decision}} - B_{\mathrm{consumer}}
\]

and for each stage \(i\):

\[
D_i
\leq
D_{\mathrm{ready}}
-
\sum_{j\in\text{remaining stages}}
\left(T_{j,\mathrm{budget}} + B_j\right),
\]

where \(T_{j,\mathrm{budget}}\) is the budgeted duration for remaining stage \(j\) and \(B_j\) is its buffer. For a DAG with parallel branches, calculate along the **critical path**, not by simply summing durations of all branches.

~~~mermaid
flowchart LR
    A["07:40 Sources finalize manifest"] --> B["07:50 Raw complete per source"]
    B --> C["08:00 Transform"]
    C --> D["08:10 Quality gate"]
    D --> E["08:15 Atomic publish"]
    E --> F["08:30 Business decision"]
    X["Secondary source: sync independently"] --> D
    D -->|BLOCK / HOLD| Q["Quarantine + investigate"]
    Q --> R["Replay / re-check"]
    R --> D
~~~

Key point: **start from the decision need**, rather than setting an arbitrary SLA equal to however long the job currently happens to run. Once the target is set, operations can compare historical p95/p99 runtimes, backlogs, and retry counts to see whether the current architecture meets the target or needs improvement.

### 3.2. Assigning Milestone Ownership

A timeliness contract can divide responsibility:

- **Producer:** finalizes and delivers events, manifests, and watermarks before the agreed milestone.
- **Ingestion:** ingests completely and stores traceable data.
- **Transformation:** processes using the right schema version without dropping events.
- **Data quality:** executes all rules for completeness, validity, accuracy, consistency, uniqueness, and latency.
- **Publisher:** atomically publishes the snapshot and provides availability checks.
- **Consumer owner:** confirms consumption time, acceptable partial-data tolerance, and fallback procedures.

Consumer-facing **SLAs** differ from internal **SLOs**: internal targets can be set stricter to create buffer, while consequences of an SLA breach must be agreed upon by stakeholders. In some organizations, **SLA** is a contractual commitment and **SLO** is a service objective; do not use the terms interchangeably if governance distinguishes them.

### 3.3. Time-of-Day Marks, Business Calendars, and Time Zones

Do not store a deadline as a context-free string `"08:15"`. At minimum, include:

| Field | Meaning |
| --- | --- |
| `business_date` | Date reflected by the data, not necessarily the publish date. |
| `consumer_timezone` | E.g., `Asia/Ho_Chi_Minh`. |
| `decision_local_time` | E.g., `08:30` local time. |
| `calendar_id` | Working-day, holiday, close-schedule, or operations calendar. |
| `target_business_day_rule` | Next calendar day, next business day, T+1, or T+N. |
| `consumer_buffer_minutes` | Preparation buffer before decision, e.g., 15 minutes. |
| `readiness_deadline_at` | A timezone-aware timestamp derived from the rules above. |
| `policy_version` | Version of the calendar/criteria used. |

For the 10/12/2026 example:

- `2026-12-10 08:30:00+07` corresponds to `2026-12-10 01:30:00+00`.
- The 08:15+07 deadline corresponds to **01:15 UTC**.

In time zones with **DST (Daylight Saving Time)**, “daily at 08:15” must be computed via timezone/local-calendar libraries and converted to a separate `Instant` for each date. Never blindly add 24 hours per day or assume weekends/holidays are treated uniformly.

**Empty-delivery days:** if consumers have no meeting or a business source is closed, the calendar must explicitly mark **no reporting period** or **confirmed empty period**; do not turn a missing manifest into a valid empty period.

## 4. A State Model Separating Readiness from Timeliness

Data is only called **READY** once quality criteria are met and publication is complete. Timeliness is **a separate axis**.

| Readiness State | Meaning | Action |
| --- | --- | --- |
| `READY` | Source data and required quality evidence exist; snapshot published. | Consumers may use per contract. |
| `WAITING_FOR_MANIFEST` | Manifest missing or source period not finalized. | HOLD and request evidence from source. |
| `WAITING_FOR_COMPLETE_FEED` | Received count/set does not match expected events. | Check missing partitions, retries, and replays. |
| `WAITING_FOR_CHECKS` | Mandatory checks have not run or completed. | Do not publish; monitor jobs/timeouts. |
| `BLOCKED_BY_QUALITY` | Measured violation of a hard rule. | BLOCK or quarantine; remediate errors. |
| `WAITING_FOR_PUBLICATION` | Passed checks but not yet published. | Inspect publish transaction, read permissions, version. |
| `INVALID_EVIDENCE` | Conflicting or invalid timestamps/snapshots/metrics. | Do not auto-PASS; investigate evidence source. |

For each readiness state, evaluate **deadline outcome** separately:

| Deadline State | Condition | Interpretation |
| --- | --- | --- |
| **ON_TIME** | READY, `published_at <= readiness_deadline` | Published no later than deadline. |
| **LATE_RECOVERED** | READY, `published_at > readiness_deadline` | Recovered availability, **but breached the deadline**. |
| **NOT_DUE** | Not READY and `as_of < readiness_deadline` | Time still remains, though quality is not yet proven. |
| **MISSED_DEADLINE** | Not READY and `as_of >= readiness_deadline` | Deadline reached/passed and data is still not ready. |

**Deadline outcome does not override the quality gate.** For example, if a hard rule fails at 08:00 before the 08:15 publish deadline: SLA status may still be `NOT_DUE`, yet the quality gate must immediately **BLOCK** publishing bad data.

### 4.1. Never Erase a Breach When Late Data Arrives

If `APP` delivers data at 08:20 instead of 08:15:

- At 08:10: `WAITING_FOR_PUBLICATION + NOT_DUE`.
- At 08:30: `READY + LATE_RECOVERED`.

Current status has recovered, but the **deadline was breached by 5 minutes**. Never rewrite history to `ON_TIME` simply because data is available now. Persist `first_ready_at`, `deadline_at`, `published_snapshot_id`, detection time, and `recovered_at` to measure lateness and impact.

## 5. PostgreSQL Practice: Six Feeds, Two Checkpoints

The following runs in **PostgreSQL** within **a single session**, since it uses temporary tables and views. Timestamps are hardcoded so reruns produce identical results. All times in SQL are UTC or include explicit offsets.

Business requirement: **FINANCE_DAILY** report for business date `2026-12-09`, meeting at **08:30+07 on 10/12/2026**, requiring **all six feeds** ready before **08:15+07 (01:15 UTC)**. In this example, **partial publish is disallowed**.

### 5.1. Defining Expected Scope from the Consumer Contract

~~~sql
CREATE TEMP TABLE required_feeds (
    business_date date NOT NULL,
    feed text NOT NULL,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO required_feeds VALUES
    ('2026-12-09', 'WEB'),
    ('2026-12-09', 'APP'),
    ('2026-12-09', 'STORE'),
    ('2026-12-09', 'PARTNER'),
    ('2026-12-09', 'B2B'),
    ('2026-12-09', 'EXPORT');

CREATE TEMP TABLE source_manifests (
    business_date date NOT NULL,
    feed text NOT NULL,
    source_snapshot_id text NOT NULL,
    expected_events bigint NOT NULL CHECK (expected_events >= 0),
    finalized_at timestamptz,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO source_manifests
    (business_date, feed, source_snapshot_id,
     expected_events, finalized_at)
VALUES
    ('2026-12-09', 'WEB',     'src-web-v1',     100,
     '2026-12-10 00:30+00'),
    ('2026-12-09', 'APP',     'src-app-v1',      80,
     '2026-12-10 00:35+00'),
    ('2026-12-09', 'STORE',   'src-store-v1',    50,
     '2026-12-10 00:40+00'),
    ('2026-12-09', 'PARTNER', 'src-partner-v1',  30,
     '2026-12-10 00:45+00'),
    ('2026-12-09', 'B2B',     'src-b2b-v1',      40,
     '2026-12-10 00:47+00');

-- EXPORT is a required feed but has no manifest yet.
-- Do not infer expected_events=0 or silently drop EXPORT from scope.
~~~

Across the five feeds with manifests, expected volume totals **300 events**. However, the overall product also requires **EXPORT**, which lacks a manifest, so **never claim the total expected volume across all six feeds is 300**.

### 5.2. Simulating Per-Feed Run Status

~~~sql
CREATE TEMP TABLE feed_runs (
    business_date date NOT NULL,
    feed text NOT NULL,
    source_snapshot_id text NOT NULL,
    received_events bigint NOT NULL CHECK (received_events >= 0),
    hard_failed_rows bigint,
    checks_completed_at timestamptz,
    published_at timestamptz,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO feed_runs
    (business_date, feed, source_snapshot_id,
     received_events, hard_failed_rows,
     checks_completed_at, published_at)
VALUES
    ('2026-12-09','WEB','src-web-v1',
     100,0,'2026-12-10 00:59+00','2026-12-10 01:05+00'),
    ('2026-12-09','APP','src-app-v1',
     80,0,'2026-12-10 01:08+00','2026-12-10 01:20+00'),
    ('2026-12-09','STORE','src-store-v1',
     48,0,'2026-12-10 01:01+00',NULL),
    ('2026-12-09','PARTNER','src-partner-v1',
     30,1,'2026-12-10 01:03+00',NULL),
    ('2026-12-09','B2B','src-b2b-v1',
     40,0,'2026-12-10 01:04+00',NULL),
    ('2026-12-09','EXPORT','src-export-v1',
     20,0,'2026-12-10 01:06+00',NULL);
~~~

Deliberately designed issues:

- **WEB:** completed and published at 01:05 UTC, i.e., **08:05 Vietnam time**.
- **APP:** passed checks, but published at 01:20 UTC, i.e., **08:20**, 5 minutes past the deadline.
- **STORE:** manifest expects 50 events, only 48 received.
- **PARTNER:** received all 30, but 1 row failed a hard rule.
- **B2B:** received completely and passed checks, but not yet published.
- **EXPORT:** has 20 raw rows but **lacks a manifest**, so there is no proof of expected volume.

In a real system, `hard_failed_rows=0` must come from a check result table recording **run ID, rule set version, and completion status**. The SQL snippet simplifies with `checks_completed_at` to highlight the difference between readiness and deadlines; individual mandatory rules must still be verified in production.

### 5.3. Calculating the Business-Driven Deadline and Checking As-Of

We evaluate at two points in time:

- **01:10 UTC = 08:10 Vietnam time**, 5 minutes before deadline.
- **01:30 UTC = 08:30 Vietnam time**, 15 minutes past deadline.

~~~sql
CREATE TEMP VIEW feed_deadline_assessments AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 01:10:00+00'),
        (TIMESTAMPTZ '2026-12-10 01:30:00+00')
),
contracts AS (
    SELECT
        'FINANCE_DAILY'::text AS consumer,
        DATE '2026-12-09' AS business_date,
        TIMESTAMPTZ '2026-12-10 08:30:00+07' AS decision_at,
        INTERVAL '15 minutes' AS preparation_buffer
),
scope AS (
    SELECT
        c.consumer,
        c.business_date,
        r.feed,
        p.as_of,
        c.decision_at,
        c.decision_at - c.preparation_buffer
            AS readiness_deadline
    FROM contracts c
    JOIN required_feeds r
      ON r.business_date = c.business_date
    CROSS JOIN checkpoints p
),
classified AS (
    SELECT
        s.*,
        m.expected_events,
        m.source_snapshot_id AS expected_snapshot_id,
        m.finalized_at,
        f.received_events,
        f.hard_failed_rows,
        f.checks_completed_at,
        f.published_at,
        CASE
            WHEN m.source_snapshot_id IS NULL
              OR m.finalized_at IS NULL
              OR m.finalized_at > s.as_of
                THEN 'WAITING_FOR_MANIFEST'
            WHEN f.source_snapshot_id IS NULL
              OR f.source_snapshot_id <> m.source_snapshot_id
                THEN 'INVALID_EVIDENCE'
            WHEN f.received_events IS NULL
              OR f.received_events <> m.expected_events
                THEN 'WAITING_FOR_COMPLETE_FEED'
            WHEN f.checks_completed_at IS NULL
              OR f.checks_completed_at > s.as_of
              OR f.hard_failed_rows IS NULL
                THEN 'WAITING_FOR_CHECKS'
            WHEN f.hard_failed_rows < 0
              OR f.hard_failed_rows > f.received_events
                THEN 'INVALID_EVIDENCE'
            WHEN f.hard_failed_rows > 0
                THEN 'BLOCKED_BY_QUALITY'
            WHEN f.published_at IS NOT NULL
              AND f.published_at < f.checks_completed_at
                THEN 'INVALID_EVIDENCE'
            WHEN f.published_at IS NULL
              OR f.published_at > s.as_of
                THEN 'WAITING_FOR_PUBLICATION'
            ELSE 'READY'
        END AS readiness_state
    FROM scope s
    LEFT JOIN source_manifests m
      ON m.business_date = s.business_date
     AND m.feed = s.feed
    LEFT JOIN feed_runs f
      ON f.business_date = s.business_date
     AND f.feed = s.feed
)
SELECT
    *,
    CASE
        WHEN readiness_state = 'READY'
         AND published_at <= readiness_deadline
            THEN 'ON_TIME'
        WHEN readiness_state = 'READY'
            THEN 'LATE_RECOVERED'
        WHEN as_of < readiness_deadline
            THEN 'NOT_DUE'
        ELSE 'MISSED_DEADLINE'
    END AS deadline_state
FROM classified;
~~~

**Why start from `required_feeds`?** Starting from `feed_runs` or `source_manifests` could make **EXPORT** (which lacks a manifest) disappear from evaluation, making results look “100% passing.” The evaluated set must originate from the **consumer contract**.

**Why restrict `published_at <= as_of`?** When evaluating at 01:10, APP’s 01:20 publication **had not happened yet in the world observed at 01:10**. A retrospective query must never use future evidence to report READY early.

### 5.4. Reading the Results

~~~sql
SELECT
    as_of,
    feed,
    readiness_deadline,
    expected_events,
    received_events,
    hard_failed_rows,
    published_at,
    readiness_state,
    deadline_state
FROM feed_deadline_assessments
ORDER BY as_of, feed;
~~~

| Feed | Readiness at 08:10 | Deadline at 08:10 | Readiness at 08:30 | Deadline at 08:30 |
| --- | --- | --- | --- | --- |
| **WEB** | READY | ON_TIME | READY | ON_TIME |
| **APP** | WAITING_FOR_PUBLICATION | NOT_DUE | READY | LATE_RECOVERED |
| **STORE** | WAITING_FOR_COMPLETE_FEED | NOT_DUE | WAITING_FOR_COMPLETE_FEED | MISSED_DEADLINE |
| **PARTNER** | BLOCKED_BY_QUALITY | NOT_DUE | BLOCKED_BY_QUALITY | MISSED_DEADLINE |
| **B2B** | WAITING_FOR_PUBLICATION | NOT_DUE | WAITING_FOR_PUBLICATION | MISSED_DEADLINE |
| **EXPORT** | WAITING_FOR_MANIFEST | NOT_DUE | WAITING_FOR_MANIFEST | MISSED_DEADLINE |

At **08:30**, **1 feed is ready on time**, **1 feed arrived late but recovered**, and **4 feeds remain unready past the deadline**. Only **WEB** met the 08:15 deadline in this example.

APP illustrates a critical point: data quality may have passed, yet **timeliness still failed**. STORE, PARTNER, and EXPORT show the converse: fast transforms mean nothing if data is **incomplete or untrusted for use**.

### 5.5. Computing Timeliness Metrics Over the Exact Required Scope

~~~sql
SELECT
    as_of,
    COUNT(*) AS required_feed_count,
    COUNT(*) FILTER (
        WHERE readiness_state = 'READY'
    ) AS ready_feeds,
    COUNT(*) FILTER (
        WHERE deadline_state = 'ON_TIME'
    ) AS on_time_feeds,
    COUNT(*) FILTER (
        WHERE deadline_state = 'LATE_RECOVERED'
    ) AS late_recovered_feeds,
    COUNT(*) FILTER (
        WHERE deadline_state = 'MISSED_DEADLINE'
    ) AS still_missed_feeds,
    COUNT(*) FILTER (
        WHERE readiness_state = 'BLOCKED_BY_QUALITY'
    ) AS quality_blocked_feeds,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE deadline_state = 'ON_TIME'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS observed_on_time_pct
FROM feed_deadline_assessments
GROUP BY as_of
ORDER BY as_of;
~~~

Results:

| Metric | 08:10 (before deadline) | 08:30 (after deadline) |
| --- | ---: | ---: |
| `required_feed_count` | 6 | 6 |
| `ready_feeds` | 1 | 2 |
| `on_time_feeds` | 1 | 1 |
| `late_recovered_feeds` | 0 | 1 |
| `still_missed_feeds` | 0 | 4 |
| `quality_blocked_feeds` | 1 | 1 |
| `observed_on_time_pct` | 16.67% | 16.67% |

**Important note:** at 08:10, 5 feeds still have time to finish, so `observed_on_time_pct` is **only what has been observed so far**, **not the final SLA compliance rate**. Finalize period outcomes only after the deadline has passed, or label pre-deadline runs as **provisional/in progress**. Do not conclude at 08:10 that 83.33% of feeds have breached.

At 08:30, the finalized on-time feed rate for the period is:

\[
\text{feed\_on\_time\_rate}
=
\frac{1}{6}\times100
\approx16.67\%.
\]

This metric is **by feed**, weighting each feed equally. For a transaction-weighted metric, use an event-count denominator and a different definition; do not assume all feeds carry equal volume or risk.

### 5.6. Gating at the Data-Product Level, Not Just the Feed Level

The consumer requires **all six feeds**. Thus, WEB and APP being readable does not make `FINANCE_DAILY` READY.

~~~sql
WITH grouped AS (
    SELECT
        consumer,
        business_date,
        as_of,
        MIN(readiness_deadline) AS readiness_deadline,
        COUNT(*) AS required_feeds,
        COUNT(*) FILTER (
            WHERE readiness_state = 'READY'
        ) AS ready_feeds,
        COUNT(*) FILTER (
            WHERE readiness_state = 'BLOCKED_BY_QUALITY'
               OR readiness_state = 'INVALID_EVIDENCE'
        ) AS known_hard_blockers,
        MAX(published_at) FILTER (
            WHERE readiness_state = 'READY'
        ) AS latest_confirmed_publish
    FROM feed_deadline_assessments
    GROUP BY consumer, business_date, as_of
)
SELECT
    *,
    CASE
        WHEN ready_feeds = required_feeds THEN 'PRODUCT_READY'
        ELSE 'PRODUCT_NOT_READY'
    END AS product_readiness,
    CASE
        WHEN known_hard_blockers > 0 THEN 'BLOCK'
        WHEN ready_feeds = required_feeds THEN 'PASS'
        WHEN as_of >= readiness_deadline THEN 'BLOCK'
        ELSE 'HOLD'
    END AS quality_gate,
    CASE
        WHEN ready_feeds = required_feeds
         AND latest_confirmed_publish <= readiness_deadline
            THEN 'ON_TIME'
        WHEN ready_feeds = required_feeds
            THEN 'LATE_RECOVERED'
        WHEN as_of < readiness_deadline
            THEN 'NOT_DUE'
        ELSE 'MISSED_DEADLINE'
    END AS product_deadline_outcome
FROM grouped
ORDER BY as_of;
~~~

In the example, at **both checkpoints**, the product is `PRODUCT_NOT_READY`. The gate is at `BLOCK` as early as 08:10 because PARTNER already has a proven hard-rule failure; by 08:30, the product is also **MISSED_DEADLINE**.

The `MAX(published_at)` expression above may only represent the last source milestone **if all feeds are READY**. When incomplete, never treat the timestamp of an already-ready feed as when the product could be published.

A real data product often needs a **final publication step** (combining feeds into one dataset and swapping a pointer atomically). In that case, **`product_ready_at` must be the final dataset publication timestamp**, not merely the max of the source publications. The SQL example illustrates the *necessary condition* across the six-feed contract; real systems must also check final-product publication.

## 6. Defining Auditable SLAs/SLOs

A statement like “data must be updated daily” is **insufficient** as a quality contract.

Instead, specify:

> For each required business date per the financial calendar, the FINANCE_DAILY report for day T−1 must be published in a snapshot containing all mandatory feeds, passing approved quality gates, and accessible before 08:15 Asia/Ho_Chi_Minh on the decision day. Cases not yet due, lacking sufficient evidence, or recovered past deadline must be recorded separately.

Minimum parameters:

| Field | Meaning |
| --- | --- |
| `consumer_id / data_product_id` | Who uses it and which data product. |
| `business_date / partition` | Data period; timezone calculation rule. |
| `required_sources` | Set of mandatory sources, partitions, business groups. |
| `decision_at / deadline_at` | Decision timestamp and readiness deadline. |
| `calendar_id / timezone` | Versioned business calendar and timezone. |
| `quality_policy_version` | Hard rules, thresholds, inspection scope. |
| `source_snapshot_id / dataset_version` | Evidence and published version. |
| `first_ready_at / published_at` | Verified readiness timestamp. |
| `evaluation_as_of` | Timestamp when state was captured for audit. |
| `deadline_outcome` | `ON_TIME` / `LATE_RECOVERED` / `MISSED_DEADLINE` / `NOT_DUE`. |
| `owner / escalation_policy` | Ownership when breach risk arises. |

### 6.1. Choosing Targets Based on Risk and Variance

Before agreeing to an SLO like **“99.5% of periods ready on time,”** answer:

- Is each “period” a day, hour, minute, or individual event?
- How many eligible periods/partitions occur in a month?
- Under what policy are maintenance windows or holidays excluded?
- Does a source-confirmed empty period count as a success?
- If one critical feed is 1 minute late while others pass, does the whole product still count as a success?
- Can a breach be offset by an earlier period arriving early? Usually **no** for per-period SLAs.
- Are separate targets needed by severity, business segment, or peak hours?

For example, across 200 mandatory periods whose deadlines have passed, 198 were **ready before or at the deadline**:

\[
\text{on\_time\_period\_rate} =
\frac{198}{200}\times100 = 99\%.
\]

If policy sets an SLO of **99.5%**, 99% **fails**, even if the 2 late periods were eventually backfilled. Do not erase lateness history to make SLOs look better.

### 6.2. Deadlines Differ from Alerting Thresholds

The 08:15 deadline is the **final SLA breach mark**. The system should also define **pre-deadline warning thresholds**:

- 07:40: if producer has not finalized manifest → alert source; data cannot yet be considered complete.
- 07:50: if source coverage is low or partitions are missing → alert ingestion.
- 08:00: if transform is still running → evaluate critical path and estimated remaining time.
- 08:10: if hard quality gates are still failing → open incident, do not publish.
- 08:15: if product is not READY → record **MISSED_DEADLINE** and escalate to owner.
- After 08:15: continue measuring **time to recovery**, preserve late status, and notify consumers once a valid version exists.

Early warnings are **risk-forecasting milestones**, not SLA breaches before the deadline arrives. However, known hard quality failures must still **BLOCK** publication prior to the deadline.

## 7. Java 17+: Evaluating Readiness and Deadlines Independently

A rule-engine service can consume PostgreSQL/metric-store outputs to evaluate each feed. The example below uses **Java 17+** standard libraries, aligning states with the illustrative SQL policy.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public class ReadinessDeadlineGate {
    enum Readiness {
        READY,
        WAITING_FOR_MANIFEST,
        WAITING_FOR_COMPLETE_FEED,
        WAITING_FOR_CHECKS,
        BLOCKED_BY_QUALITY,
        WAITING_FOR_PUBLICATION,
        INVALID_EVIDENCE
    }

    enum DeadlineState {
        ON_TIME, LATE_RECOVERED, NOT_DUE, MISSED_DEADLINE
    }

    record FeedEvidence(
        String feed,
        Long expectedEvents,
        Long receivedEvents,
        Long hardFailedRows,
        Instant manifestFinalizedAt,
        Instant checksCompletedAt,
        Instant publishedAt,
        boolean snapshotAligned
    ) {}

    record Result(
        Readiness readiness,
        DeadlineState deadline,
        boolean mayPublish,
        String finding
    ) {}

    static Result evaluate(
        FeedEvidence evidence,
        Instant asOf,
        Instant readinessDeadline
    ) {
        if (evidence == null || asOf == null || readinessDeadline == null) {
            throw new IllegalArgumentException("Missing evaluation inputs");
        }

        Readiness state;
        if (evidence.expectedEvents() == null
                || evidence.manifestFinalizedAt() == null
                || evidence.manifestFinalizedAt().isAfter(asOf)) {
            state = Readiness.WAITING_FOR_MANIFEST;
        } else if (!evidence.snapshotAligned()
                || evidence.receivedEvents() == null
                || evidence.receivedEvents() < 0
                || evidence.expectedEvents() < 0) {
            state = Readiness.INVALID_EVIDENCE;
        } else if (!evidence.receivedEvents()
                .equals(evidence.expectedEvents())) {
            state = Readiness.WAITING_FOR_COMPLETE_FEED;
        } else if (evidence.checksCompletedAt() == null
                || evidence.checksCompletedAt().isAfter(asOf)
                || evidence.hardFailedRows() == null) {
            state = Readiness.WAITING_FOR_CHECKS;
        } else if (evidence.hardFailedRows() < 0
                || evidence.hardFailedRows() > evidence.receivedEvents()) {
            state = Readiness.INVALID_EVIDENCE;
        } else if (evidence.hardFailedRows() > 0) {
            state = Readiness.BLOCKED_BY_QUALITY;
        } else if (evidence.publishedAt() != null
                && evidence.publishedAt().isBefore(
                    evidence.checksCompletedAt())) {
            state = Readiness.INVALID_EVIDENCE;
        } else if (evidence.publishedAt() == null
                || evidence.publishedAt().isAfter(asOf)) {
            state = Readiness.WAITING_FOR_PUBLICATION;
        } else {
            state = Readiness.READY;
        }

        DeadlineState outcome;
        if (state == Readiness.READY
                && !evidence.publishedAt().isAfter(readinessDeadline)) {
            outcome = DeadlineState.ON_TIME;
        } else if (state == Readiness.READY) {
            outcome = DeadlineState.LATE_RECOVERED;
        } else if (asOf.isBefore(readinessDeadline)) {
            outcome = DeadlineState.NOT_DUE;
        } else {
            outcome = DeadlineState.MISSED_DEADLINE;
        }

        return new Result(
            state,
            outcome,
            state == Readiness.READY,
            state.name()
        );
    }

    public static void main(String[] args) {
        Instant decisionAt = Instant.parse("2026-12-10T01:30:00Z");
        Instant deadline = decisionAt.minus(Duration.ofMinutes(15));
        Instant before = Instant.parse("2026-12-10T01:10:00Z");

        FeedEvidence web = new FeedEvidence(
            "WEB", 100L, 100L, 0L,
            Instant.parse("2026-12-10T00:30:00Z"),
            Instant.parse("2026-12-10T00:59:00Z"),
            Instant.parse("2026-12-10T01:05:00Z"),
            true
        );
        FeedEvidence app = new FeedEvidence(
            "APP", 80L, 80L, 0L,
            Instant.parse("2026-12-10T00:35:00Z"),
            Instant.parse("2026-12-10T01:08:00Z"),
            Instant.parse("2026-12-10T01:20:00Z"),
            true
        );
        FeedEvidence exportFeed = new FeedEvidence(
            "EXPORT", null, 20L, 0L,
            null,
            Instant.parse("2026-12-10T01:06:00Z"),
            null,
            true
        );

        System.out.println(evaluate(web, before, deadline));
        // READY / ON_TIME

        System.out.println(evaluate(app, before, deadline));
        // WAITING_FOR_PUBLICATION / NOT_DUE

        System.out.println(evaluate(app, decisionAt, deadline));
        // READY / LATE_RECOVERED

        System.out.println(evaluate(exportFeed, decisionAt, deadline));
        // WAITING_FOR_MANIFEST / MISSED_DEADLINE

        List<FeedEvidence> feeds = List.of(web, app, exportFeed);
        boolean allReady = feeds.stream().allMatch(f ->
            evaluate(f, decisionAt, deadline).readiness()
                == Readiness.READY
        );
        System.out.println(allReady); // false
    }
}
~~~

In Java, `mayPublish` at the feed level means **this feed’s evidence suffices to treat it as READY** in the demo, not permission to publish all of `FINANCE_DAILY`. A product gate must check **all required feeds** and the final publication action.

**Limitations:** the example uses a single `checksCompletedAt` timestamp to represent completion of all hard checks. A real system must verify the list of `required_rule_ids`, per-rule status/outcomes, snapshot ID, owner, retry history, and source evidence. Never stamp `checksCompletedAt` merely because a Java method did not throw an exception.

If source data arrives late or a manifest changes, create a new evaluation tied to the **source snapshot/contract version**; never overwrite old results and turn an overdue breach into an on-time pass.

## 8. Choosing Deadlines for Different Pipeline Types

### 8.1. Daily and Business-Day Batches

For `T+1` reports, clarify:

- Is `T` a **business date** or a calendar date?
- If `T` is Friday, do consumers read on Saturday or the **next business day**?
- If holidays occur, who manages the calendar and which version applies?
- If sources span multiple time zones, when is the source considered finalized?
- If retroactive adjustments occur, how do deadlines for the **first finalized version** and **amended versions** differ?

Specific timestamps should be precomputed per period and persisted in a **deadline schedule** rather than recomputed from `NOW()` during pipeline runs. Dynamic recomputation can make today's evaluation disagree with historical records if holiday calendars change.

### 8.2. Streaming and Event-Driven Decisions

For fraud detection streams, there is no single daily deadline. Each event might have:

\[
D_{\mathrm{ready},e}
=
\text{source\_commit\_at}_e
+
\text{allowed\_latency}.
\]

However, choosing `event_at` vs. `source_commit_at` as the start must be defined according to when the source **can observe the event** and the accountability SLA. If a source stamps `event_at` inaccurately or emits retroactive events, an event-time measurement may report lateness even when consumers had no chance to receive it earlier.

In streaming, separate:

- **Processing-time SLA:** time from when the system ingests/commits an event until consumers can read the result.
- **Event-time lateness:** did data arrive after the watermark/processing window?
- **Window completeness:** has the window finished accepting events and accumulated enough data to finalize?
- **Reprocessing timeliness:** when a late event alters a published aggregate, how quickly is the amendment published?

A watermark is an **event-time progress signal**, not proof by itself that all events arrived; full evaluation requires source contracts, manifests/offsets, late-data policies, and deduplication mechanisms.

### 8.3. Data for ML and Automated Decisions

For scoring or feature stores, readiness may include:

- Current features do not exceed **maximum feature age**.
- Entity keys have all mandatory features.
- Values pass validity and consistency rules.
- Feature snapshots do not use data **after** prediction time (preventing leakage).
- Online and offline features apply the same definition and version.

A feature updated at 08:14 using historical data missing a critical source does not automatically achieve completeness. Conversely, a 30-minute-old cached feature may still be fit for purpose if allowed by contract and the model was validated at that staleness.

## 9. Monitoring: From Delay Detection to Root-Cause Resolution

Timeliness should be monitored at both **root-cause level** and **consumer-impact level**.

| Metric | Grain / Definition | Purpose |
| --- | --- | --- |
| `deadline_at` | Consumer × partition × policy version | Committed mark for comparison. |
| `first_ready_at` | Data product × partition/snapshot | When the product first became eligible and accessible. |
| `on_time_period_rate` | On-time periods / due periods | Measures finalized SLO. |
| `late_recovered_count` | Late but recovered periods | Avoids erasing breaches after remediation. |
| `still_missed_count` | Overdue periods not yet READY | Backlog needing priority. |
| `publication_delay_minutes` | `published_at − deadline_at` | Lateness relative to deadline; can be negative. |
| `source_manifest_lag` | Actual manifest time − internal expected mark | Pinpoints producer stalls. |
| `ingestion_lag_p95` | Percentile of commit-to-ingest latency | Detects transport/consumer bottlenecks. |
| `validation_duration` | Time required checks take to execute | Tracks quality-control stage duration. |
| `publish_duration` | From quality pass to snapshot publication | Detects publish bottlenecks. |
| `missing_required_feeds` | Mandatory feeds without evidence | Prevents a source from “disappearing” from measurement. |
| `hard_failed_rows` | Measured rows per feed | Separates data-quality failures from infrastructure lag. |
| `data_freshness_age` | Age of newest data visible to consumers | Detects tables failing to update after publish. |

A common mistake is taking the **average of per-source p95s** as the overall p95. Percentiles are not simply additive/aggregable; use raw distributions, compatible histograms, or recompute accurately over the underlying observations.

### 9.1. Preserving Status of Not-Yet-Due Periods

On dashboards, separate:

- **NOT_DUE:** period is still open; optionally display delay risk forecasts or remaining time.
- **ON_TIME:** period is READY and publication time did not exceed deadline.
- **MISSED_DEADLINE:** period is overdue and not yet ready.
- **LATE_RECOVERED:** period previously breached, now recovered.
- **NOT_SCHEDULED:** business calendar states no product is needed for that period.

**NOT_SCHEDULED differs from missing data.** If a schedule is absent when consumers actually expect a report, that is a calendar/contract definition bug rather than an automatic PASS.

### 9.2. An Actionable Alert

~~~text
DATA_QUALITY / TIMELINESS
consumer=FINANCE_DAILY
business_date=2026-12-09
timezone=Asia/Ho_Chi_Minh
deadline_at=2026-12-10T08:15:00+07:00
evaluated_at=2026-12-10T08:30:00+07:00
product_state=PRODUCT_NOT_READY
deadline_state=MISSED_DEADLINE
blocked_feed=PARTNER
reason=BLOCKED_BY_QUALITY
hard_failed_rows=1
missing_feed_manifest=EXPORT
owner=data-platform-oncall
next_action=quarantine_partner_and_request_export_manifest
~~~

When a source/dataset has multiple findings, do not retain only the first listed reason. An incident may simultaneously involve a missing manifest, failing rules, and late publication; store individual pieces of evidence and track assignees.

## 10. Post-Deadline Recovery and Conditional Publication

When data is not ready by the deadline, three business options exist:

1. **Halt decisions or use a fallback process:** for finance/compliance data, if critical data is missing, do not publish an incomplete version.
2. **Labeled partial publication:** only if consumers accept it, explicitly reporting missing feeds/partitions, version, coverage, and potential for number revisions.
3. **Use the previous snapshot:** only if policy permits stale data, with data timestamps and risks visibly displayed—never labeled “updated today.”

If choosing partial publish, require:

| Metadata | Meaning |
| --- | --- |
| `quality_status=PARTIAL` | Consumers recognize data is incomplete. |
| `missing_sources / missing_partitions` | Exact missing scope, not just a percentage. |
| `source_expected_count` and `received_count` | Evidence measuring completeness. |
| `readiness_deadline_at / actual_published_at` | Preserves SLA history. |
| `as_of / watermark` | How far the data period has finalized. |
| `approved_exception_id`, `expires_at` | Who approved and until when. |
| `recheck/recovery_plan` | Conditions for re-opening and how gaps will be backfilled. |

**Never turn `BLOCK` into `PASS` simply by stripping all failing rows from the table.** If records are quarantined, measure and publish the missing share and confirm consumers accept the partial set; aggregate reports such as revenue may become invalid when rows are dropped.

### 10.1. Incident Remediation Workflow for Timeliness Breaches

1. **Assess impact:** consumers, affected decisions, deadline, shortfall, and source state.
2. **Preserve evidence:** manifest, source snapshot, run ID, rule version, timestamps, job logs, and pre-deadline evaluations.
3. **Isolate critical path:** unfinalized source, ingest backlog, slow transform, quality failure, reference lag, or publish failure.
4. **Fix root cause:** backfill missing events, repair mapping bugs, restore reconciliation, scale resources, or fix publish transactions.
5. **Idempotent replay:** reprocess by event/source snapshot/partition without creating business duplicates.
6. **Re-run quality gates:** verify completeness, validity, accuracy, consistency, uniqueness, and timeliness checks; never assume job completion equals passing.
7. **Controlled snapshot release:** atomic if possible; record `first_ready_at` and `recovered_at`.
8. **Notify consumers:** clarify that results recovered late and whether reports or affected decisions must be recalculated.
9. **Prevent recurrence:** measure per-stage durations, adjust buffers, and improve alerts or architecture from historical data.

An SLA breach is a **historical event**. When late data arrives, new results must reflect **LATE_RECOVERED**, never rewritten to **ON_TIME**.

## 11. Common Deadline Design Mistakes

| Mistake | Why Dangerous | Prevention |
| --- | --- | --- |
| Defining “ready before 08:00” without knowing user needs | May be needlessly expensive or too late for decisions | Derive from decision time and consumer buffer. |
| Measuring only `max(event_at)` | Recent data may be present while many old events are missing | Combine manifest, coverage, required rules, and publication. |
| Using ingestion time as readiness time | Data is not yet transformed, validated, or published | Define READY after quality gates and atomic publish. |
| Counting not-yet-due runs as breaches | Distorts SLO reports before periods end | Separate `NOT_DUE`, `MISSED_DEADLINE`, and `LATE_RECOVERED`. |
| Erasing breaches upon recovery | Inflates SLOs falsely and hides business impact | Persist `first_ready_at`, `deadline_at`, incident, and recovery. |
| Omitting time zone/business calendar | Wrong deadlines on weekends, holidays, or DST changes | Store timezone, calendar ID, and explicit UTC deadline per period. |
| Dropping feeds without manifests from denominator | Pipeline reports complete despite missing an entire source | Start from required-feeds/partitions contract. |
| Measuring only job runtime, not availability | Pipeline succeeds while consumers cannot query data | Measure from consumer perspective and published snapshots. |
| Using one deadline for all consumers | Either wasteful or misses high-risk workflows | Tier SLAs by need and criticality. |
| Assuming deadlines extend automatically when sources lag | Masks breaches and makes SLAs unauditable | Change deadlines only via contract updates or approved exceptions. |

## 12. Practice Exercises

Using the lesson’s PostgreSQL tables/views and Java `ReadinessDeadlineGate`:

1. **From need to deadline:** a consumer needs to decide at 09:00 Vietnam time with a 20-minute prep buffer. Compute the readiness deadline and convert it to UTC.
2. **Reading status:** why is APP `READY` at 08:30 yet not `ON_TIME`? How late is it relative to the deadline?
3. **Missing manifest:** EXPORT has 20 raw events. Explain why you must not assume expected count is 20 or 0.
4. **Quality gate:** PARTNER received all 30 events. Why is it still not READY? At 08:10, before the deadline, what must the quality gate do?
5. **Feed breakdown:** count `ON_TIME`, `LATE_RECOVERED`, and `MISSED_DEADLINE` feeds at 08:30. If B2B publishes at 08:12, which results change?
6. **Product level:** at 08:30, two feeds are READY. Why is FINANCE_DAILY still not READY if the consumer requires all six feeds?
7. **Point-in-time evaluation:** run the evaluation at 08:10. Why may you not use APP’s 08:20 publish timestamp to say APP was READY at 08:10?
8. **Business calendar:** if the company only meets on business days, describe how deadlines are calculated after a weekend data period; who owns the calendar?
9. **Streaming:** a risk decision allows 2 minutes of processing latency from `source_committed_at`. Write the per-event deadline formula and note when event time differs from commit time.
10. **Java:** run the three cases WEB, APP, and EXPORT. Add a feed with `checksCompletedAt` after `publishedAt`; status must reflect invalid evidence rather than PASS.
11. **Incident:** STORE is missing 2 events, PARTNER has one hard failure, and B2B has not published. Order investigations by critical path and delay risk; draft a consumer notification.
12. **SLO:** in a month with 200 due periods, 198 met the deadline. Compute the rate and compare against a 99.5% SLO. Can late-recovered periods be reclassified as on time?
13. **Partial publish:** propose minimum metadata if consumers agree to use WEB and APP while STORE, PARTNER, B2B, and EXPORT are missing; explain why financial revenue reporting might prohibit this.

### Reference Answers

- The deadline for a **09:00+07** decision with a 20-minute buffer is **08:40+07 = 01:40 UTC** the same day.
- APP published at **08:20**, **5 minutes** past the **08:15** deadline; the outcome is **LATE_RECOVERED**, not ON_TIME.
- At **08:30**, across the 6 mandatory feeds: **1 ON_TIME** (WEB), **1 LATE_RECOVERED** (APP), **4 MISSED_DEADLINE** (STORE, PARTNER, B2B, EXPORT).
- If B2B validly publishes at **08:12**, B2B becomes **ON_TIME** at the 08:30 check; however, the product still lacks STORE, PARTNER, and EXPORT.
- PARTNER has a hard-rule error and is blocked **as soon as detected**, rather than waiting for the deadline to block publication.
- EXPORT lacks a manifest, so **complete receipt cannot be concluded** even though raw contains data.
- Rate **198/200 = 99%**, missing the **99.5%** target; late-recovered periods remain SLA breaches.
- Since FINANCE_DAILY requires all six feeds, **PRODUCT_READY cannot be inferred from a subset of READY feeds**.

## Takeaways

**Readiness deadlines must originate from the consumer’s decision needs**, then be concretized via **business calendars, time zones, business dates, mandatory feed sets, quality gates, and publication marks**. Measure **readiness** and **deadline outcomes** as two independent axes: whether data arrived on time, arrived late and recovered, is not yet due, or passed its deadline while remaining unusable. A trustworthy pipeline does not merely run fast; it must be **complete, valid, accurate, consistent, unique, and ready in time** for critical decisions.
