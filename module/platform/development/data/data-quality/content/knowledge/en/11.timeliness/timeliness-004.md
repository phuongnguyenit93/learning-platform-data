# Measuring End-to-End Latency and Stage-Level Latency

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **end-to-end latency**, **stage latency**, **data freshness**, and **timely delivery rate**.
2. Clearly define **start point, end point, event key, time source, cutoff, time window, and measurement unit** before calculating latency.
3. Decompose an event’s latency across occurrence → emission → broker → raw → validation → transformation → publication, avoiding adding intervals from non-sequential paths.
4. Use **p50, p95, p99, maximum, and breach rate** along with breakdowns by source/stage to identify bottlenecks, and explain the limitations of percentiles.
5. Detect measurement errors caused by **clock skew, timezones, untrusted event timestamps, retries, duplicates, and events that have not yet reached the target**.
6. Write **PostgreSQL** queries to reconcile against source manifests, compute on-time SLOs and per-stage latencies, and implement an evaluator in **Java 17**.
7. Design alerts, error budgets, remediation workflows, and quality controls coordinating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## 1. Why Measure Both End-to-End and Per-Stage Latency?

In the **DATA_QUALITY** module, properly formatted data with all fields present can still **fail to serve users** if it arrives too late. An accurate balance report that appears only after settlement time can cause wrong decisions.

Suppose a transaction occurs at 09:00:00 and reaches the dashboard at 09:00:45. We know **end-to-end latency is 45 seconds**, yet we do not know whether the slowdown happened at the source, queue, cleansing step, business logic, or publication step.

If a pipeline reports only a single **45-second** figure, operations cannot easily tell where to optimize. Conversely, measuring only the transform job’s **5-second** runtime may lead to falsely concluding the pipeline is fast, even though data sat waiting in a broker for **30 seconds** before the job started.

### 1.1. Two Complementary Perspectives

| Perspective | Question | Example |
|---|---|---|
| **End-to-End (E2E)** | How long from when the business event occurred until data is ready at the target? | `published_at - event_at = 45s` |
| **Per-Stage** | Out of that total latency, how much did each step consume? | Broker → raw: 20s; validated → transformed: 12s |
| **By SLO** | Among events **expected to exist**, how many were served on time? | 6/8 events published within 30s |
| **Current State** | How up-to-date is the data currently displayed? | Dashboard has newest data at 09:00:10 |

**E2E answers how long users had to wait; stage latency answers where to investigate.** Neither measurement replaces the other.

## 2. Pipeline Timestamp Dictionary

This lesson uses a logical event model with the following milestones:

| Symbol | Field Name | Meaning |
|---|---|---|
| \(t_0\) | `event_at` | Time the event actually occurred, confirmed by the source |
| \(t_1\) | `emitted_at` | Source completed writing/emitting the event to the output stream |
| \(t_2\) | `broker_at` | Broker confirmed storing the event |
| \(t_3\) | `raw_at` | Raw/landing zone successfully recorded the event |
| \(t_4\) | `validated_at` | Validation completed and record accepted for downstream steps |
| \(t_5\) | `transformed_at` | Standardization/business transformation completed |
| \(t_6\) | `published_at` | Target data product can serve that event |

If a real system includes extra steps such as CDC, network hops, decryption, enrichment, mart loading, cache invalidation, or BI refresh, add corresponding timestamps. Never rename a milestone to “published” if data there is **not actually ready** for consumers under the contract.

### 2.1. End-to-End Latency Formula

When timestamps are **trustworthy instants** of the same event along the same processing path:

\[
L_{\mathrm{E2E}} = t_6-t_0.
\]

Non-overlapping stages:

\[
\begin{aligned}
L_{0,1}&=t_1-t_0,\\
L_{1,2}&=t_2-t_1,\\
L_{2,3}&=t_3-t_2,\\
L_{3,4}&=t_4-t_3,\\
L_{4,5}&=t_5-t_4,\\
L_{5,6}&=t_6-t_5.
\end{aligned}
\]

Because they are consecutive on **the same trace**:

\[
L_{\mathrm{E2E}}
=L_{0,1}+L_{1,2}+L_{2,3}+L_{3,4}+L_{4,5}+L_{5,6}.
\]

This is an **arithmetic identity** when every milestone exists and belongs to a single sequential chain. It does not imply every pipeline is purely sequential: in systems with parallel branches, the sum of branch runtimes may **exceed** end-to-end latency. In such cases, use the *critical path* and start/end spans rather than summing all spans.

### 2.2. Units and Milestone Semantics

- A `TIMESTAMPTZ` or Java `Instant` describes an absolute point in time; subtracting two instants yields a duration.
- `UTC` is a convenient convention for transmitting and comparing instants; `Asia/Ho_Chi_Minh` is used when **assigning business dates**, without changing the 45-second duration.
- Time of **ingestion into raw** differs from time of **availability in the mart/dashboard**.
- If a system only records `processed_at` without a trustworthy `event_at`, you are measuring **processing latency from a technical mark**, not true event-time E2E.
- For batch flows, `batch_started_at` to `batch_finished_at` is the **batch runtime**, not **per-event latency**: events arriving before the batch runs also wait in queue.

## 3. How Latency, Freshness, and Timeliness Differ

### 3.1. Latency: Travel Time of One Event

\[
L_i=\operatorname{published\_at}_i-\operatorname{event\_at}_i.
\]

Latency is a **per-event** measure where both boundary marks have been observed. When an ID has not yet been published, there is no `published_at` to form a complete latency; retain that event as **pending/overdue/missing** and track it separately in the SLO.

### 3.2. Freshness: How Recent Is Displayed Data?

An illustrative metric:

\[
\operatorname{DataAge}(t)
=t-\max\left(\operatorname{event\_at}
\text{ of published data matching scope}\right).
\]

For instance, at 10:00, if the mart’s highest event time is 09:55 → data age = **5 minutes**. Yet this metric can turn falsely green if a single recent event slips through while **thousands of older events are missing**. To conclude a pipeline is healthy, also track **coverage, expected unarrived events, backlog, and watermarks**.

Freshness can be measured by partition, source, tenant, or table. Do not compare freshness of two sources directly if they have **different emission cadences** (e.g., per-minute vs. once-daily sources).

### 3.3. Timeliness: Were Committed Deadlines Met?

If the contract requires each event to be published **within 30 seconds** of `event_at`, and source timestamps are trusted:

\[
\operatorname{OnTime}_i =
\begin{cases}
1 & \text{if } \operatorname{published\_at}_i\le
\operatorname{event\_at}_i+30s,\\
0 & \text{if overdue and not published on time.}
\end{cases}
\]

For **events less than 30 seconds old**, status is **PENDING / NOT_MATURED**—do not prematurely mark them as end-of-period failures. For **overdue events not yet at target**, the on-time SLO outcome is **non-compliant**, even though a complete latency cannot yet be computed.

### 3.4. Example on the Same Event

An event occurs at 09:00:00, reaches raw at 09:00:06, and reaches the dashboard at 09:00:45:

- **Ingest latency:** 6 seconds.
- **E2E publication latency:** 45 seconds.
- Against a **30-second** SLA/SLO → **LATE**, despite fast raw ingestion.
- If the source expected 100 events and the target has only 99, measure **99% coverage** separately.
- If at 09:02 the dashboard shows the latest event from 09:00:00, dashboard freshness is at least **2 minutes** by data age, though that says nothing about any missing events.

## 4. Decomposing Stages to Find Bottlenecks

A simple pipeline diagram:

~~~mermaid
flowchart LR
    A["Source / event_at"] --> B["Emitted / emitted_at"]
    B --> C["Broker / broker_at"]
    C --> D["Raw zone / raw_at"]
    D --> E["Validation / validated_at"]
    E --> F["Transform / transformed_at"]
    F --> G["Published / published_at"]
    G --> H["Data ready for consumers"]
~~~

### 4.1. What Each Interval Measures

| Interval | Suggested Name | Common Delay Causes |
|---|---|---|
| Event → emitted | `source_emit_latency` | Source logs/transactions, CDC lag, polling interval |
| Emitted → broker | `transport_latency` | Network, retries, producer batching, broker admission |
| Broker → raw | `broker_to_raw_latency` | Queue backlog, consumer lag, pauses, quotas, connector errors |
| Raw → validated | `validation_latency` | Profiling, schema checks, reference lookups |
| Validated → transformed | `transform_latency` | SQL/Java CPU, large joins, I/O, partition skew, resource locks |
| Transformed → published | `publication_latency` | Mart upserts, transactions, materialized view/cache/BI refresh |

A large stage duration **does not prove a bug in that step**. For example, broker→raw may increase because the consumer deliberately buffers up to a watermark. Inspect **latency contracts, throughput, backlog, and design intent** before deciding remediation.

### 4.2. Separating Queue Wait from Execution Time

Suppose `raw_at = 09:00:06`, the transform job **starts** at 09:00:35, and finishes at 09:00:40.

- **Pre-transform wait time:** 29 seconds.
- **Transform execution time:** 5 seconds.
- **Raw → transformed:** 34 seconds.

If you store only `transformed_at` and `raw_at`, you see 34 seconds without separating **resource wait** from **actual execution**. Add `transform_started_at`, `transform_finished_at`, and job/attempt identifiers.

### 4.3. Branching and Converging Systems

An event may pass concurrently through fraud checks and validity checks before merging. If branch A takes 10 seconds and branch B takes 15 seconds completely in parallel, E2E across the merge **is not 25 seconds**, but is governed by the slower branch (plus merge overhead).

To analyze:

1. Store **trace/span IDs** and start/end times for each step.
2. Record **parent–child, sequential, and parallel** relationships.
3. Use the **critical path**, rather than summing all spans.
4. Distinguish **CPU time** from **wall-clock elapsed time** and queue wait time.

In the hands-on exercise below, the pipeline is assumed **sequential** so that stage durations sum exactly to E2E.

## 5. Clock Skew, Timezones, and Timestamp Quality

### 5.1. Cross-Host Timestamps Must Be Trustworthy

If producer and consumer clocks differ by 12 seconds, you might observe:

~~~text
broker_at = 09:00:05
raw_at    = 09:00:01
broker_to_raw_latency = -4 seconds
~~~

**Negative latency** does not mean data traveled backward in time. It can stem from:

- Unsynchronized machine clocks.
- Wrong timezone selection or parsing a local date-time as UTC.
- Timestamps stamped at log creation while logs ship asynchronously.
- A step overwriting a timestamp from a different retry.
- `event_at` declared inaccurately or deliberately replaying historical events.

Never silently apply `ABS(raw_at - broker_at)`, `GREATEST(...,0)`, or `COALESCE(invalid_latency,0)` to coerce negative numbers into valid latencies. **Measure `INVALID_CLOCK_ORDER` separately**, check timezones, sync clocks, and handle sources with deliberately future-dated event times.

### 5.2. Wall Clock vs. Monotonic Clock

- **Cross-service:** use UTC/instant timestamps synchronized via reliable mechanisms while monitoring clock drift; never assume zero clock error across hosts.
- **Within a single process:** to measure execution duration, use a **monotonic clock** such as Java’s `System.nanoTime()`, rather than reading `System.currentTimeMillis()` at both ends and assuming the wall clock never jumps.
- Never compare two `System.nanoTime()` values from **different processes or hosts**; monotonic origins have no cross-machine meaning.
- For services with noticeable clock drift, attach **uncertainty bounds** or measure latencies from spans within the same process instead of claiming millisecond precision across hosts.

### 5.3. Preserve Raw Timestamps and Measurement Metadata

A well-instrumented observation record should include:

~~~text
source_system, event_id, attempt_id, trace_id,
event_at, emitted_at, broker_at, raw_at,
validated_at, transformed_at, published_at,
recorded_by, observed_at, event_time_source,
timestamp_precision, timezone_contract,
clock_health, rule_version, pipeline_version
~~~

For legal, financial, or post-incident reconciliation events, retain **raw source timestamps**, normalized outputs, and edit history. Never overwrite `event_at` with server receipt time and call it the business occurrence time.

## 6. Retries, Late Arrivals, and Publication Versions

### 6.1. One Event ID Can Have Multiple Attempts

Example:

~~~text
event_id = E02
attempt  = initial-1, published_at = 09:00:31
attempt  = retry-2,   raw_at = 09:02:13, published_at = NULL
~~~

If the goal is **when the event first became ready for users**, take **`MIN(published_at)` across genuinely valid publications**. However, to decompose per-stage latency, use **timestamps from the same attempt**. Never pair `MIN(emitted_at)` from attempt A with `MIN(raw_at)` from attempt B as if they formed a real sequential trace.

Also distinguish:

- **Initial publish:** when the first usable version was published.
- **Corrected publish:** when an amended version was published after fixing accuracy/consistency errors.
- **Final publish:** when a snapshot satisfied period-close criteria.
- **Reprocess/replay:** a rerun for the same event ID; does not automatically become a new business event.

An event that was once late **must not be re-scored as on time** simply because it appears in a later snapshot; SLAs are evaluated against the **original deadline**.

### 6.2. An Event Can Pass the Raw SLO While Failing the Publish SLO

Example:

~~~text
event_at    = 09:00:00
raw_at      = 09:00:06
published_at= 09:00:45
~~~

- Raw ingestion in 6 seconds → **PASS** if raw SLO ≤10s.
- E2E publication in 45 seconds → **FAIL** (against 30s).
- Raw data may also still be unvalidated or unusable for BI.

SLI names must include **target tier and start/end boundaries**. Labeling everything simply `latency` leads to dashboards measuring different intervals being compared side by side.

### 6.3. Missing `published_at`: Pending or Lost?

An unpublished ID may sit in the broker, raw, quarantine, or may never have arrived:

- **Within deadline:** `PENDING`.
- **Past deadline:** `OVERDUE_NOT_PUBLISHED` for the on-time SLO.
- **Source not finalized / manifest untrusted:** `UNKNOWN_SOURCE`.
- **Verified out-of-scope event:** `NOT_APPLICABLE`.

Never exclude unpublished IDs from the SLO denominator via an `INNER JOIN` on arrived target rows. Those unarrived IDs are the exact timeliness signal you need to see.

## 7. Measuring Percentiles, Means, and Breach Rates

### 7.1. Why Track p50/p95/p99?

Suppose published E2E latencies are:

~~~text
15, 15, 18, 21, 22, 22, 45 seconds
~~~

- **p50 / median = 21 seconds**.
- **PostgreSQL `percentile_cont` p95 = 38.1 seconds**.
- **Maximum = 45 seconds**.
- **Mean ≈ 22.57 seconds**.

p50 reflects the typical event; p95/p99 watch the slow tail. However, percentiles have differing calculation rules—for instance, `percentile_cont` interpolates whereas `percentile_disc` picks an observed value. When comparing two dashboards, align **method, sample, window, and exclusion criteria**.

### 7.2. Interpolation Formula for `percentile_cont`

With \(n=7\), sorted ascending, \(p=0.95\):

\[
r=1+(n-1)p=1+6\cdot0.95=6.7.
\]

The 6th value is 22 and the 7th is 45. Interpolating:

\[
p95 = 22 + 0.7(45-22)=38.1\text{ seconds}.
\]

This is an **interpolated** value; no single event necessarily took 38.1 seconds. With a small sample of seven events, p95 is unstable; display **sample count**, max, and breach count alongside it.

### 7.3. The “Survivorship Bias” Problem in Percentiles

If latency is measured only over **published events**, events that **never arrived** have no E2E duration to enter the histogram/percentile. A severely degraded pipeline can drop the worst events out of the p95 chart, making p95 look **better than reality**.

Therefore:

- **Latency percentiles** measure the duration distribution of records **with two valid boundary marks**.
- **Timely delivery rate** measures the share of **expected** IDs published on time, counting overdue unpublished/lost events as breaches.
- **Published coverage** measures the share of expected IDs present at target at cutoff.
- **Pending/unknown rate** tracks IDs not yet evaluable.

A dashboard showing only p95 without **coverage and breach counts** can mislead consumers.

## 8. SLI/SLO Model for Latency

### 8.1. End-to-End SLI Computed from Source Manifest

Let:

- \(E_W\): set of **expected** source event IDs belonging to window W, already matured for evaluation.
- \(P_{t}\): set of IDs published at target **no later than cutoff \(t\)**.
- \(D_i\): deadline for ID i, e.g., \(\operatorname{event\_at}_i+30s\).

\[
\operatorname{PublishedCoverage}(W,t)
= \frac{|E_W\cap P_t|}{|E_W|}.
\]

\[
\operatorname{TimelyPublicationRate}(W,t)
= \frac{|\{i\in E_W:
\operatorname{published\_at}_i\le D_i
\land \operatorname{published\_at}_i\le t\}|}{|E_W|}.
\]

Conditions: `published_at` must represent **genuine publication proof**, timestamp sources must be trusted, and the denominator includes only expected IDs whose measurement deadline has passed (or an equivalent finalized-window rule).

**Never use received row count as the denominator for timely publication.** If 200 events are missing from the target, they must appear in the source denominator once overdue.

### 8.2. Unmatured Windows (*Maturation*)

If cutoff is 09:00:30, an event from 09:00:20 with a 30-second deadline **has not reached 09:00:50**. Do not permanently mark it FAIL simply because it has not published by 09:00:30.

Two clear reporting options:

1. **Matured cohort:** measure only IDs with `event_at + SLA <= cutoff`; keep IDs still within their limit in `PENDING_NOT_MATURED`.
2. **Full-window snapshot:** show `ON_TIME / LATE / OVERDUE_NOT_PUBLISHED / PENDING`, then finalize once every ID's deadline has passed and the manifest is final.

Do not compare rates from an unmatured window against a finalized period without stating the policy.

### 8.3. Error Budget

Suppose the on-time SLO is **99.5%** over 30 days across **100,000 matured expected IDs**.

- Allowed breaches by rate: \(100{,}000\times(1-0.995)=500\).
- 180 events published late and 70 overdue unpublished → **250 breaches**.
- Error budget consumed: \(250/500=50\%\).
- Remaining error budget: **250 events** under the assumed scope.

In this calculation, each breaching ID is counted **once**, regardless of retries. If source/target ID lists cannot be verified, report **UNKNOWN** rather than arbitrarily assuming 100,000 as the denominator.

**Burn rate** can be understood as the observed error rate in a window divided by the allowable error rate under the SLO, using identical units and maturation conditions. For example, a 0.25% error rate against a 0.5% error budget gives a burn rate of **0.5x** over that window.

### 8.4. Do Stage SLOs Simply Add Up to the End-to-End SLO?

Per-stage budgets can guide operations, e.g., broker→raw ≤10s, validate→transform ≤8s. However:

- An event can exceed one stage budget yet still pass E2E if other stages are faster.
- Never add **per-stage p95 percentiles** and call the sum E2E p95. Percentiles are not linearly additive; slow stages can happen on different events.
- With parallel branches, summing all branch durations **does not equal** E2E.
- Stage SLIs should use the same attempt/contract type, separately flagging missing stages or invalid timestamps.

**End-user SLOs** must be measured at actual publication; per-stage SLOs are diagnostic tools to bound where latency risk concentrates.

## 9. Manual Calculation Example with Eight Events

Suppose the source confirms a manifest of **8 distinct event IDs**, four from `WEB` and four from `POS`. All timestamps use **09/12/2026** in UTC, with cutoff **02:03:00Z**. The SLO requires publication within **30 seconds** of `event_at`. All eight events have passed their deadlines at cutoff.

| ID | Source | event_at | published_at | E2E (sec) | Outcome |
|---|---|---|---|---:|---|
| E01 | WEB | 02:00:00 | 02:00:15 | 15 | ON_TIME |
| E02 | WEB | 02:00:10 | 02:00:31 | 21 | ON_TIME |
| E03 | WEB | 02:00:20 | 02:01:05 | 45 | LATE |
| E04 | WEB | 02:00:30 | 02:00:48 | 18 | ON_TIME |
| E05 | POS | 02:00:40 | 02:00:55 | 15 | ON_TIME |
| E06 | POS | 02:00:50 | 02:01:12 | 22 | ON_TIME |
| E07 | POS | 02:01:00 | 02:01:22 | 22 | ON_TIME |
| E08 | POS | 02:01:10 | Missing | — | OVERDUE_NOT_PUBLISHED |

### 9.1. Pipeline-Wide Results

- **8 expected IDs**, **7 published IDs**, **1 ID not yet at target**.
- **6 ON_TIME IDs**, **1 LATE ID**, **1 overdue unpublished ID**.
- Published coverage at cutoff: **7/8 = 87.5%**.
- Timely publication over expected IDs: **6/8 = 75%**.
- Pass among published: **6/7 ≈ 85.71%**.
- Over the 7 published events: **p50 = 21 seconds**, **p95 = 38.1 seconds** (`percentile_cont`), **max = 45 seconds**.

**Never call 85.71% the on-time rate of the entire source.** It drops unpublished E08; 75% is the true rate across the **eight matured expected events**.

### 9.2. Breakdown by Source

| Source | Expected | Published | On Time | Coverage | Timely Rate |
|---|---:|---:|---:|---:|---:|
| WEB | 4 | 4 | 3 | 100% | **75%** |
| POS | 4 | 3 | 3 | 75% | **75%** |
| **Total** | **8** | **7** | **6** | **87.5%** | **75%** |

Both sources have the same 75% timely rate, yet **different root causes**: WEB had a late event, whereas POS has an unpublished event. Remediation therefore differs.

### 9.3. Stage Breakdown for Slow Event E03

| Milestone | UTC Time | Duration from Previous |
|---|---|---:|
| Event occurred | 02:00:20 | — |
| Emitted | 02:00:21 | 1s |
| Broker | 02:00:25 | 4s |
| Raw | 02:00:45 | **20s** |
| Validated | 02:00:48 | 3s |
| Transformed | 02:01:00 | **12s** |
| Published | 02:01:05 | 5s |
| **Total** | | **45s** |

\[
1+4+20+3+12+5=45s.
\]

The two intervals to investigate first are **broker→raw = 20 seconds** and **validated→transformed = 12 seconds**. Still, do not jump to adding transform CPU just because of 12 seconds if most of it was batch waiting or locking: inspect execution start timestamps and queue metrics to be sure.

### 9.4. When E08 Is Backfilled After Cutoff

Suppose E08 is published at **02:03:30Z**; its `event_at` is **02:01:10Z**, so E2E = **140 seconds**.

- Coverage at the new observation time becomes **8/8 = 100%**.
- Timely rate against the original SLA remains **6/8 = 75%**, since E03 and E08 were late.
- The p95 distribution over published events will change now that E08 is included; retain **snapshot, cutoff, and metric version**.
- Never delete the incident history from the 02:03 snapshot when backfilling or repairing data.

## 10. PostgreSQL Practice: Manifest and Stage Timestamps

The example uses PostgreSQL, `TIMESTAMPTZ`, a matured window, and two temporary tables:

- `source_manifest`: **expected ID set**, keyed by `(source_system, event_id)`, and when the source generated the event.
- `pipeline_attempts`: **per-attempt trace**, with `attempt_id` to separate retries.

### 10.1. Creating the Data

~~~sql
CREATE TEMP TABLE source_manifest (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_system, event_id)
);

CREATE TEMP TABLE pipeline_attempts (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    emitted_at TIMESTAMPTZ,
    broker_at TIMESTAMPTZ,
    raw_at TIMESTAMPTZ,
    validated_at TIMESTAMPTZ,
    transformed_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    PRIMARY KEY (source_system, event_id, attempt_id)
);

INSERT INTO source_manifest
    (source_system, event_id, event_at)
VALUES
    ('WEB','E01','2026-12-09 02:00:00+00'),
    ('WEB','E02','2026-12-09 02:00:10+00'),
    ('WEB','E03','2026-12-09 02:00:20+00'),
    ('WEB','E04','2026-12-09 02:00:30+00'),
    ('POS','E05','2026-12-09 02:00:40+00'),
    ('POS','E06','2026-12-09 02:00:50+00'),
    ('POS','E07','2026-12-09 02:01:00+00'),
    ('POS','E08','2026-12-09 02:01:10+00');

INSERT INTO pipeline_attempts
    (source_system,event_id,attempt_id,
     emitted_at,broker_at,raw_at,
     validated_at,transformed_at,published_at)
VALUES
    ('WEB','E01','initial',
     '2026-12-09 02:00:01+00',
     '2026-12-09 02:00:03+00',
     '2026-12-09 02:00:06+00',
     '2026-12-09 02:00:08+00',
     '2026-12-09 02:00:12+00',
     '2026-12-09 02:00:15+00'),
    ('WEB','E02','initial',
     '2026-12-09 02:00:11+00',
     '2026-12-09 02:00:14+00',
     '2026-12-09 02:00:19+00',
     '2026-12-09 02:00:22+00',
     '2026-12-09 02:00:28+00',
     '2026-12-09 02:00:31+00'),
    ('WEB','E03','initial',
     '2026-12-09 02:00:21+00',
     '2026-12-09 02:00:25+00',
     '2026-12-09 02:00:45+00',
     '2026-12-09 02:00:48+00',
     '2026-12-09 02:01:00+00',
     '2026-12-09 02:01:05+00'),
    ('WEB','E04','initial',
     '2026-12-09 02:00:31+00',
     '2026-12-09 02:00:35+00',
     '2026-12-09 02:00:39+00',
     '2026-12-09 02:00:41+00',
     '2026-12-09 02:00:45+00',
     '2026-12-09 02:00:48+00'),
    ('POS','E05','initial',
     '2026-12-09 02:00:41+00',
     '2026-12-09 02:00:42+00',
     '2026-12-09 02:00:44+00',
     '2026-12-09 02:00:47+00',
     '2026-12-09 02:00:52+00',
     '2026-12-09 02:00:55+00'),
    ('POS','E06','initial',
     '2026-12-09 02:00:51+00',
     '2026-12-09 02:00:53+00',
     '2026-12-09 02:00:58+00',
     '2026-12-09 02:01:02+00',
     '2026-12-09 02:01:07+00',
     '2026-12-09 02:01:12+00'),
    ('POS','E07','initial',
     '2026-12-09 02:01:02+00',
     '2026-12-09 02:01:04+00',
     '2026-12-09 02:01:10+00',
     '2026-12-09 02:01:12+00',
     '2026-12-09 02:01:16+00',
     '2026-12-09 02:01:22+00'),
    -- Replay reached raw but has not been republished.
    ('WEB','E02','retry-2',
     '2026-12-09 02:02:10+00',
     '2026-12-09 02:02:11+00',
     '2026-12-09 02:02:13+00',
     NULL,NULL,NULL);
~~~

**Example preconditions:** the manifest has been verified final, all source IDs belong to the measured period, all `event_at` values are trustworthy, and `published_at` reflects actual publication at the serving layer. Real systems also need `source_snapshot_id`, `pipeline_version`, `rule_version`, event validity status, and source authorization.

The `retry-2` row makes total rows in `pipeline_attempts` equal to **8**, yet the count of **published IDs** remains **7**. Never use `COUNT(*)` of attempts as the logical event count.

### 10.2. Checking Missing or Out-of-Order Timestamps

~~~sql
SELECT
    t.source_system, t.event_id, t.attempt_id,
    CASE
      WHEN m.event_id IS NULL THEN 'UNEXPECTED_ATTEMPT'
      WHEN t.published_at IS NULL THEN 'PARTIAL_OR_UNPUBLISHED'
      WHEN t.emitted_at IS NULL OR t.broker_at IS NULL
        OR t.raw_at IS NULL OR t.validated_at IS NULL
        OR t.transformed_at IS NULL
        THEN 'INCOMPLETE_TRACE'
      WHEN t.emitted_at < m.event_at
        OR t.broker_at < t.emitted_at
        OR t.raw_at < t.broker_at
        OR t.validated_at < t.raw_at
        OR t.transformed_at < t.validated_at
        OR t.published_at < t.transformed_at
        THEN 'INVALID_CLOCK_ORDER'
      ELSE 'VALID_TRACE'
    END AS trace_quality
FROM pipeline_attempts AS t
LEFT JOIN source_manifest AS m
  ON m.source_system = t.source_system
 AND m.event_id = t.event_id
ORDER BY t.source_system, t.event_id, t.attempt_id;
~~~

On the sample data, the seven `initial` attempts have complete ordered timestamp chains; `retry-2` is `PARTIAL_OR_UNPUBLISHED`. That is **not a failure of the logical event to arrive**, because E02 already published successfully on its first attempt.

In real systems, if `published_at` exists while earlier stages are missing, you can still measure E2E from trusted boundaries, while **stage attribution** becomes `UNKNOWN_INCOMPLETE_TRACE`. Never backfill missing marks using values from another attempt.

## 11. PostgreSQL: Computing E2E, Published Coverage, and Timely SLO

### 11.1. Identifying the Earliest Publication of Each Event

Instead of taking `MIN` of **each stage timestamp**, pick **the earliest published attempt** by `published_at`:

~~~sql
CREATE TEMP VIEW dq_latency_classified AS
WITH published_attempts AS (
    SELECT
        t.source_system, t.event_id, t.attempt_id,
        t.published_at,
        ROW_NUMBER() OVER (
            PARTITION BY t.source_system, t.event_id
            ORDER BY t.published_at, t.attempt_id
        ) AS rn
    FROM pipeline_attempts AS t
    WHERE t.published_at IS NOT NULL
      AND t.published_at <=
          TIMESTAMPTZ '2026-12-09 02:03:00+00'
),
first_published AS (
    SELECT *
    FROM published_attempts
    WHERE rn = 1
)
SELECT
    m.source_system,
    m.event_id,
    m.event_at,
    p.attempt_id,
    p.published_at,
    CASE
       WHEN p.published_at IS NULL
         THEN 'OVERDUE_NOT_PUBLISHED'
       WHEN p.published_at < m.event_at
         THEN 'INVALID_CLOCK_ORDER'
       WHEN p.published_at <=
            m.event_at + INTERVAL '30 seconds'
         THEN 'ON_TIME'
       ELSE 'LATE'
    END AS outcome,
    CASE
       WHEN p.published_at >= m.event_at
       THEN EXTRACT(
           EPOCH FROM (p.published_at - m.event_at)
       )
    END AS e2e_seconds
FROM source_manifest AS m
LEFT JOIN first_published AS p
  ON p.source_system = m.source_system
 AND p.event_id = m.event_id;
~~~

In this example, every event has passed its 30-second deadline at cutoff. If running this query on an unmatured window, add `m.event_at + INTERVAL '30 seconds' <= cutoff` and do not assign `OVERDUE_NOT_PUBLISHED` to events still within deadline.

**Underlying assumptions:** `published_at` is trustworthy with consistent semantics, with no test-only “publications”; picking the first attempt by publish time must be governed by event identity. When correction versions or rollbacks exist, store publication types separately.

### 11.2. Inspecting Per-ID Results

~~~sql
SELECT
    source_system, event_id, event_at, published_at,
    e2e_seconds, outcome
FROM dq_latency_classified
ORDER BY source_system, event_id;
~~~

Results:

~~~text
WEB / E01: 15s, ON_TIME
WEB / E02: 21s, ON_TIME
WEB / E03: 45s, LATE
WEB / E04: 18s, ON_TIME
POS / E05: 15s, ON_TIME
POS / E06: 22s, ON_TIME
POS / E07: 22s, ON_TIME
POS / E08: NULL, OVERDUE_NOT_PUBLISHED
~~~

Because the query starts from `source_manifest` with a `LEFT JOIN`, **E08 is included**. Starting from `pipeline_attempts` with an `INNER JOIN` on published IDs would drop E08 and inflate the SLO rate.

### 11.3. Total Counts and Breakdown by Source

~~~sql
SELECT
    source_system,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE published_at IS NOT NULL
    ) AS published_events,
    COUNT(*) FILTER (
        WHERE outcome = 'ON_TIME'
    ) AS on_time_events,
    COUNT(*) FILTER (
        WHERE outcome = 'LATE'
    ) AS late_events,
    COUNT(*) FILTER (
        WHERE outcome = 'OVERDUE_NOT_PUBLISHED'
    ) AS overdue_unpublished,
    COUNT(*) FILTER (
        WHERE outcome = 'INVALID_CLOCK_ORDER'
    ) AS invalid_clock_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE published_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS published_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'ON_TIME'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS timely_pct_of_expected
FROM dq_latency_classified
GROUP BY source_system
ORDER BY source_system;
~~~

Expected: **WEB 4/4 published, 3/4 on time**; **POS 3/4 published, 3/4 on time**. To compute pipeline-wide totals, remove `source_system` from `SELECT`, `GROUP BY`, and `ORDER BY`; compute overall totals via **sum of numerators / sum of denominators**, never by averaging group percentages when volumes differ.

### 11.4. Computing p50, p95, and Mean of Published Events

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE e2e_seconds IS NOT NULL
    ) AS valid_published_samples,
    ROUND(AVG(e2e_seconds), 2) AS mean_seconds,
    ROUND((
      percentile_cont(0.50) WITHIN GROUP (
          ORDER BY e2e_seconds::double precision
      )
    )::numeric, 2) AS p50_seconds,
    ROUND((
      percentile_cont(0.95) WITHIN GROUP (
          ORDER BY e2e_seconds::double precision
      )
    )::numeric, 2) AS p95_seconds,
    MAX(e2e_seconds) AS max_seconds
FROM dq_latency_classified
WHERE e2e_seconds IS NOT NULL;
~~~

Expected output:

~~~text
valid_published_samples = 7
mean_seconds             = 22.57
p50_seconds              = 21.00
p95_seconds              = 38.10
max_seconds              = 45
~~~

**Limitation:** this p95 reflects only **the seven published events**. E08 lacks a complete E2E duration so it is excluded from the percentile; it **is still an SLO breach** at cutoff. When negative latencies or invalid timestamps exist, report excluded counts and reasons separately.

### 11.5. Counting by Business Date and Event-Time Window

To analyze by Vietnam local date:

~~~sql
SELECT
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    source_system,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE outcome = 'ON_TIME'
    ) AS timely_events
FROM dq_latency_classified
GROUP BY business_date, source_system
ORDER BY business_date, source_system;
~~~

For 15-minute instant windows, PostgreSQL 14+ provides `date_bin`:

~~~sql
SELECT
    date_bin(
        INTERVAL '15 minutes',
        event_at,
        TIMESTAMPTZ '2000-01-01 00:00:00+00'
    ) AS event_window,
    source_system,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (WHERE outcome = 'ON_TIME')
        AS timely_events
FROM dq_latency_classified
GROUP BY event_window, source_system
ORDER BY event_window, source_system;
~~~

**Do not group by `published_at`** if the goal is to evaluate whether events *occurring in the window* published on time: E08 has no `published_at`, and late events would shift into another window, distorting the denominator.

If a time bucket has zero source events, `COUNT(*) = 0` typically produces no row. To distinguish **no expected events** from **lost manifest/heartbeat**, an independent source registry and schedule are required.

## 12. PostgreSQL: Decomposing Per-Stage Latency

Aggregate stage durations only over **complete traces with valid timestamp order**, and pick **the single first published attempt** per ID.

~~~sql
WITH published AS (
    SELECT
        t.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY published_at, attempt_id
        ) AS rn
    FROM pipeline_attempts AS t
    WHERE published_at IS NOT NULL
      AND published_at <=
          TIMESTAMPTZ '2026-12-09 02:03:00+00'
),
selected AS (
    SELECT
        m.event_at, p.source_system, p.event_id, p.attempt_id,
        p.emitted_at, p.broker_at, p.raw_at,
        p.validated_at, p.transformed_at, p.published_at
    FROM published AS p
    JOIN source_manifest AS m
      ON m.source_system = p.source_system
     AND m.event_id = p.event_id
    WHERE p.rn = 1
),
trusted AS (
    SELECT *
    FROM selected
    WHERE emitted_at IS NOT NULL
      AND broker_at IS NOT NULL
      AND raw_at IS NOT NULL
      AND validated_at IS NOT NULL
      AND transformed_at IS NOT NULL
      AND event_at <= emitted_at
      AND emitted_at <= broker_at
      AND broker_at <= raw_at
      AND raw_at <= validated_at
      AND validated_at <= transformed_at
      AND transformed_at <= published_at
),
stage_durations AS (
    SELECT
        t.source_system, t.event_id,
        v.stage_name, v.seconds_elapsed
    FROM trusted AS t
    CROSS JOIN LATERAL (
        VALUES
          ('event_to_emit',
              EXTRACT(EPOCH FROM
                  (t.emitted_at - t.event_at))),
          ('emit_to_broker',
              EXTRACT(EPOCH FROM
                  (t.broker_at - t.emitted_at))),
          ('broker_to_raw',
              EXTRACT(EPOCH FROM
                  (t.raw_at - t.broker_at))),
          ('raw_to_validate',
              EXTRACT(EPOCH FROM
                  (t.validated_at - t.raw_at))),
          ('validate_to_transform',
              EXTRACT(EPOCH FROM
                  (t.transformed_at - t.validated_at))),
          ('transform_to_publish',
              EXTRACT(EPOCH FROM
                  (t.published_at - t.transformed_at)))
    ) AS v(stage_name, seconds_elapsed)
)
SELECT
    stage_name,
    COUNT(*) AS measured_events,
    ROUND(AVG(seconds_elapsed), 2) AS mean_seconds,
    MAX(seconds_elapsed) AS max_seconds
FROM stage_durations
GROUP BY stage_name
ORDER BY stage_name;
~~~

This query:

1. Retains one **actually published** attempt per ID, avoiding counting replays as new events.
2. Excludes incomplete or invalidly ordered traces **only from stage analysis**, without hiding them from monitoring.
3. Splits a consistent timestamp chain into **non-overlapping** intervals.
4. Highlights intervals with large mean/max for investigation, though it does not prove **root cause** without queue/CPU/network metrics.

**Important:** if timestamps are missing for a stage, report `stage_observability_coverage` and `INCOMPLETE_TRACE` count separately. Low stage p95 measured over only 20% of events is insufficient proof of overall performance.

### 12.1. Finding the Slow Stage in E03

Using the `published`, `selected`, `trusted`, and `stage_durations` CTEs above, replace the final `SELECT` with:

~~~sql
SELECT stage_name, seconds_elapsed
FROM stage_durations
WHERE source_system = 'WEB' AND event_id = 'E03'
ORDER BY seconds_elapsed DESC;
~~~

Result for E03: `broker_to_raw = 20`, `validate_to_transform = 12`, `transform_to_publish = 5`, `emit_to_broker = 4`, `raw_to_validate = 3`, `event_to_emit = 1` (seconds). Total equals exactly 45 seconds.

**Never add per-stage p95s** to predict E2E p95. To analyze delay causes per event, inspect the original trace and causal links between stages.

### 12.2. Separating “Wait Time” from “Execution Time”

If the application additionally records:

~~~text
transform_queued_at
transform_started_at
transform_finished_at
~~~

then:

\[
L_{\mathrm{wait}} =
\operatorname{transform\_started\_at}
-\operatorname{transform\_queued\_at}
\]

\[
L_{\mathrm{execution}} =
\operatorname{transform\_finished\_at}
-\operatorname{transform\_started\_at}.
\]

If \(L_{\mathrm{wait}}\) rises, optimizing single-record transform code may help less than adding workers or draining backlog. If \(L_{\mathrm{execution}}\) rises, check data skew, query plans, external calls, GC, I/O, and DQ check overhead.

## 13. Java 17: Computing Latency and Timely Rate from Expected IDs

The Java example stores the manifest and per-attempt traces, selects the earliest publication before cutoff, and calculates counts of `ON_TIME`, `LATE`, `OVERDUE_NOT_PUBLISHED`, and percentiles on events with valid E2E.

The program assumes the manifest is **finalized** and all IDs have passed their 30-second deadline at cutoff. It does not directly query brokers or verify the source of truth.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class PipelineLatencyEvaluator {
    static final Duration SLO_LIMIT = Duration.ofSeconds(30);

    record EventKey(String sourceSystem, String eventId) {}

    record Expected(
            EventKey key, Instant eventAt
    ) {}

    record Trace(
            EventKey key,
            String attemptId,
            Instant emittedAt,
            Instant brokerAt,
            Instant rawAt,
            Instant validatedAt,
            Instant transformedAt,
            Instant publishedAt
    ) {}

    enum Outcome {
        ON_TIME, LATE, OVERDUE_NOT_PUBLISHED, INVALID_CLOCK
    }

    static Instant t(String clock) {
        return Instant.parse("2026-12-09T" + clock + "Z");
    }

    static Expected exp(String source, String id, String clock) {
        return new Expected(new EventKey(source, id), t(clock));
    }

    static Trace trace(
            String source, String id, String attempt,
            String emitted, String broker, String raw,
            String validated, String transformed, String published
    ) {
        return new Trace(
            new EventKey(source, id), attempt,
            emitted == null ? null : t(emitted),
            broker == null ? null : t(broker),
            raw == null ? null : t(raw),
            validated == null ? null : t(validated),
            transformed == null ? null : t(transformed),
            published == null ? null : t(published)
        );
    }

    static boolean orderedStages(Expected e, Trace t) {
        Instant[] stamps = {
            e.eventAt(), t.emittedAt(), t.brokerAt(),
            t.rawAt(), t.validatedAt(),
            t.transformedAt(), t.publishedAt()
        };
        for (int i = 1; i < stamps.length; i++) {
            if (stamps[i] == null
                    || stamps[i].isBefore(stamps[i - 1])) {
                return false;
            }
        }
        return true;
    }

    static double percentileCont(List<Long> millis, double p) {
        if (millis.isEmpty()) return Double.NaN;
        List<Long> sorted = new ArrayList<>(millis);
        sorted.sort(Long::compare);
        double rank = (sorted.size() - 1) * p;
        int lo = (int) Math.floor(rank);
        int hi = (int) Math.ceil(rank);
        return sorted.get(lo)
                + (sorted.get(hi) - sorted.get(lo)) * (rank - lo);
    }

    static void evaluate(
            List<Expected> manifest,
            List<Trace> attempts,
            Instant cutoff
    ) {
        Set<EventKey> seen = new HashSet<>();
        for (Expected e : manifest) {
            if (!seen.add(e.key())) {
                throw new IllegalArgumentException(
                        "Duplicate expected event: " + e.key());
            }
            if (e.eventAt().plus(SLO_LIMIT).isAfter(cutoff)) {
                throw new IllegalArgumentException(
                        "Unmatured SLO cohort: " + e.key());
            }
        }

        Comparator<Trace> firstPublishedOrder =
                Comparator.comparing(Trace::publishedAt)
                    .thenComparing(Trace::attemptId);

        Map<EventKey, Trace> firstPublished = new HashMap<>();
        for (Trace attempt : attempts) {
            if (attempt.publishedAt() == null
                    || attempt.publishedAt().isAfter(cutoff)) {
                continue;
            }
            firstPublished.merge(
                attempt.key(), attempt,
                (a, b) -> firstPublishedOrder.compare(a, b) <= 0
                        ? a : b
            );
        }

        Map<Outcome, Long> counts = new EnumMap<>(Outcome.class);
        for (Outcome value : Outcome.values()) counts.put(value, 0L);
        List<Long> deliveredMillis = new ArrayList<>();
        long validStageTraces = 0L;

        for (Expected expected : manifest) {
            Trace attempt = firstPublished.get(expected.key());
            Outcome outcome;

            if (attempt == null) {
                outcome = Outcome.OVERDUE_NOT_PUBLISHED;
            } else if (attempt.publishedAt()
                    .isBefore(expected.eventAt())) {
                outcome = Outcome.INVALID_CLOCK;
            } else {
                Duration elapsed = Duration.between(
                        expected.eventAt(), attempt.publishedAt());
                deliveredMillis.add(elapsed.toMillis());
                outcome = elapsed.compareTo(SLO_LIMIT) <= 0
                        ? Outcome.ON_TIME : Outcome.LATE;
                if (orderedStages(expected, attempt)) {
                    validStageTraces++;
                }
            }

            counts.put(outcome, counts.get(outcome) + 1);
            System.out.println(expected.key() + " => " + outcome);
        }

        long expectedCount = manifest.size();
        long publishedCount = deliveredMillis.size();
        long onTimeCount = counts.get(Outcome.ON_TIME);
        double timelyRate = expectedCount == 0
                ? Double.NaN
                : 100.0 * onTimeCount / expectedCount;

        System.out.println("Expected: " + expectedCount);
        System.out.println("Valid published: " + publishedCount);
        System.out.println("Outcomes: " + counts);
        System.out.printf(java.util.Locale.ROOT,
                "Timely: %.2f%%%n", timelyRate);
        System.out.printf(java.util.Locale.ROOT,
                "p50: %.2fs, p95: %.2fs%n",
                percentileCont(deliveredMillis, 0.50) / 1000.0,
                percentileCont(deliveredMillis, 0.95) / 1000.0);
        System.out.println(
                "Complete stage traces: " + validStageTraces);
    }

    public static void main(String[] args) {
        List<Expected> expected = List.of(
            exp("WEB", "E01", "02:00:00"),
            exp("WEB", "E02", "02:00:10"),
            exp("WEB", "E03", "02:00:20"),
            exp("WEB", "E04", "02:00:30"),
            exp("POS", "E05", "02:00:40"),
            exp("POS", "E06", "02:00:50"),
            exp("POS", "E07", "02:01:00"),
            exp("POS", "E08", "02:01:10")
        );

        List<Trace> attempts = List.of(
            trace("WEB","E01","initial",
                  "02:00:01","02:00:03","02:00:06",
                  "02:00:08","02:00:12","02:00:15"),
            trace("WEB","E02","initial",
                  "02:00:11","02:00:14","02:00:19",
                  "02:00:22","02:00:28","02:00:31"),
            trace("WEB","E03","initial",
                  "02:00:21","02:00:25","02:00:45",
                  "02:00:48","02:01:00","02:01:05"),
            trace("WEB","E04","initial",
                  "02:00:31","02:00:35","02:00:39",
                  "02:00:41","02:00:45","02:00:48"),
            trace("POS","E05","initial",
                  "02:00:41","02:00:42","02:00:44",
                  "02:00:47","02:00:52","02:00:55"),
            trace("POS","E06","initial",
                  "02:00:51","02:00:53","02:00:58",
                  "02:01:02","02:01:07","02:01:12"),
            trace("POS","E07","initial",
                  "02:01:02","02:01:04","02:01:10",
                  "02:01:12","02:01:16","02:01:22"),
            trace("WEB","E02","retry-2",
                  "02:02:10","02:02:11","02:02:13",
                  null,null,null)
        );

        evaluate(expected, attempts, t("02:03:00"));
    }
}
~~~

Core results, printed in manifest list order:

~~~text
E01 ON_TIME
E02 ON_TIME
E03 LATE
E04 ON_TIME
E05 ON_TIME
E06 ON_TIME
E07 ON_TIME
E08 OVERDUE_NOT_PUBLISHED
Expected: 8
Valid published: 7
ON_TIME=6, LATE=1, OVERDUE_NOT_PUBLISHED=1, INVALID_CLOCK=0
Timely: 75.00%
p50: 21.00s, p95: 38.10s
Complete stage traces: 7
~~~

In the output summary above, labels are shortened for readability; Java prints the record key as `EventKey[sourceSystem=..., eventId=...]`, and `EnumMap` prints `Outcome` pairs like `{ON_TIME=6, ...}`.

### 13.1. What the Program Guarantees and Does Not Guarantee

- Uses the **manifest** as denominator rather than only observed traces.
- Counts each event ID once, choosing the earliest published attempt; E02’s unpublished retry does not inflate the numerator.
- Rejects unmatured events: the example **rejects** a cohort containing an event whose deadline is after cutoff instead of concluding silently.
- Counts E08 as **overdue** even without a published timestamp.
- Computes percentiles only over published events with non-negative E2E.
- Tracks traces with complete sequential timestamps to measure stage observability coverage.
- Does not verify that the manifest is final, clocks are accurate, or published content is accurate; those require upstream controls.
- At very large scale, do not hold the entire manifest and attempt history in RAM; use SQL or a stream processor partitioned by logical ID with checkpoints, handling time state and retries per contract.

**Detailed stage analysis should use the same selected attempt** and spans with complete data. Never pick MIN of individual timestamps across different attempts.

## 14. Pipeline Monitoring, Dashboards, and Anomaly Detection

### 14.1. Recommended Metrics

| Metric | Definition | Why Important |
|---|---|---|
| `expected_event_count` | Count of matured expected source IDs | Reliable SLO denominator |
| `published_event_count` | Count of IDs published at cutoff | Publication coverage |
| `on_time_event_count` | Count of on-time IDs | Numerator of timely SLI |
| `overdue_unpublished_count` | Overdue IDs not yet published | Prevents falsely good p95 due to lost events |
| `late_published_count` | Published but late IDs | Separates slowness from missingness |
| `e2e_latency_p50/p95/p99` | Percentiles over valid E2Es | Tracks tail latency |
| `stage_latency_p95` | Per-stage percentile on same trace | Pinpoints bottlenecks |
| `incomplete_trace_count` | Events lacking complete timestamps/valid attempts | Controls measurement quality |
| `negative_latency_count` | Out-of-order timestamps | Clock skew or source bug |
| `broker_lag`, `queue_depth` | Queue depth and backlog | Delay root causes |
| `processing_errors`, `retry_count` | Failures and retries | Distinguishes errors from load spikes |
| `freshness_age` | Age of newest published data | How recent data looks to users |
| `source_heartbeat_missing` | Active expected source emitting no signal | Avoids “0 events so 100% pass” |
| `correction_count` | Amended publications after finalization | Monitors backfill impact |

Break down by **source, tenant, partition, business region, event window, and deploy version**. Never attach `event_id` as a high-cardinality metric label; store detailed IDs in **access-controlled traces/logs** and use aggregate metrics on dashboards.

### 14.2. Event-Time Window vs. Processing-Time Window

An event occurring at 09:00:00 and reaching target at 09:05:00 can appear in:

- The **09:00** window when grouped by `event_at`.
- The **09:05** window when grouped by `published_at`.

To evaluate **whether events occurring at 09:00 were published on time**, the denominator must come from **source event time**. Grouping by publication time measures **publication throughput**, not the on-time completion rate of the source cohort.

When late data arrives, dashboards must distinguish **OPEN / PROVISIONAL / FINAL / CORRECTED** windows and persist cutoffs for reproducibility.

### 14.3. Watermarks Do Not Replace Manifests

Watermarks indicate event-time progress according to processing mechanics; a watermark past 09:00 **does not prove no IDs are still missing**. When the goal is controlling completeness/timeliness, an independent manifest or source signal listing expected IDs/periods is required. When a source completely stops emitting events, looking only at received rows can show a spotless p95 because there is no slow data to measure.

### 14.4. Alerting on Both Rates and Counts

Illustrative policies:

- Alert when the on-time rate on a finalized cohort drops **below 99.5%**.
- Early warning if **`broker_to_raw_p95`** spikes sharply above per-source baseline.
- Alert if **`overdue_unpublished_count`** grows continuously.
- Separate alert for **missing manifest or lost heartbeat**.
- Alert on **`INVALID_CLOCK_ORDER`**, even when p95 latency has not risen.
- For critical payments, block publication under unverified conditions even if overall SLO still passes.

These thresholds are illustrative; each organization must approve thresholds based on user needs, business impact, source capabilities, cost, and alert sensitivity.

## 15. Response Playbook When Latency Rises

### 15.1. From Signal to Root Cause

1. **Verify the numbers:** measuring E2E or job runtime; is the endpoint raw or dashboard; are time zones and units right?
2. **Check source health:** finalized manifest, expected ID count, heartbeats, trusted event time, clock skew.
3. **Determine blast radius:** event-time date/hour, source, tenant, business segment, ID count, and backlog age.
4. **Check published coverage:** are unarrived IDs in the denominator? Are events quarantined?
5. **Decompose stages:** over valid traces, inspect queue wait, broker→raw, validation, transform, and publish.
6. **Review recent changes:** deploys, schemas, job configs, partition counts, data skew, rate limits, batch schedules, external dependencies.
7. **Fix the right layer:** scale consumers, tune queries, adjust partitioning, process DLQ, fix mappers, or run idempotent backfills.
8. **Re-measure:** verify recovered IDs, stage p95, E2E, timely SLO, and downstream report impact.
9. **Preserve history:** retain run ID, cutoff, version, root cause, fix timestamp, and approver; never erase signs of an SLA breach that occurred.

### 15.2. Never Optimize Stage Latency by Breaking Other Quality Dimensions

| “Quick Fix” | Risk | Balanced Approach |
|---|---|---|
| Skip validation to save 5 seconds | Degrades validity/accuracy | Optimize rules, cache reference tables safely; keep hard gates |
| Drop failing rows instead of waiting to fix | Loses completeness, fakes good p95 | Quarantine with manifest and backlog-age tracking |
| Process only the newest event | Skips older unarrived events | Track expected IDs, reconcile source–target |
| Retry infinitely | Congests broker, creates duplicates | Backoff, DLQ, idempotency, retry caps |
| Mix timestamps from different attempts | Negative/wrong stage latencies | Preserve trace ID and attempt ID |
| Overwrite `event_at` with ingestion time | Artificially tiny E2E | Keep source event time and verify clock trust |
| Watch only p95 of arrived events | Misses lost events | Monitor manifest SLOs, overdue counts, and coverage |
| Increase batch size to cut cost | Increases batch wait time | Measure queue wait and E2E impact against latency goals |

A latency improvement truly succeeds only when **users receive data faster** without paying the price in missing records, duplicates, monetary errors, or lost auditability.

## 16. Solved Practice Exercises

### Exercise A — E2E and Timely Rate

Given the eight events in Section 9, an SLO requiring publication within 30 seconds of event time, and cutoff **02:03:00Z**.

**Questions:**

1. How many source IDs are expected, how many published, and how many on time?
2. Compute published coverage, timely rate over expected source, and timely rate over published events.
3. Why is E08 excluded from latency percentiles yet included in the SLO denominator?
4. If E08 publishes at 02:03:30Z, what is E08’s latency and does the timely rate change?

**Answers:**

1. **8 expected, 7 published, 6 on time**.
2. Coverage = **7/8 = 87.5%**; timely over source = **6/8 = 75%**; timely among published = **6/7 ≈ 85.71%**.
3. E08 lacks `published_at` so it has no complete E2E latency, yet its `02:01:40Z` deadline has passed cutoff → **misses SLO**.
4. `02:03:30 - 02:01:10 = 140s`. Coverage in the new snapshot becomes **100%**, yet E08 is still late so the timely rate remains **6/8 = 75%**.

### Exercise B — Isolating Stage Bottleneck on E03

Timestamp chain for E03:

~~~text
event       02:00:20
emitted     02:00:21
broker      02:00:25
raw         02:00:45
validated   02:00:48
transformed 02:01:00
published   02:01:05
~~~

**Questions:**

1. Compute the six stage latencies and verify their sum equals E2E.
2. Which two stages are the largest?
3. Is there enough evidence to conclude transform SQL execution itself took 12 seconds?
4. If transform execution took 3 seconds and resource wait took 9 seconds, which should be optimized first?

**Answers:**

1. **1, 4, 20, 3, 12, 5 seconds**, totaling **45 seconds**.
2. **broker→raw 20 seconds** and **validated→transformed 12 seconds**.
3. **Not yet.** The 12 seconds may include queue wait, batching, or resource locks. `transform_started_at` and `transform_finished_at` are needed.
4. Investigate the **9-second resource wait** (queue, worker availability, scheduling) before focusing solely on optimizing 3-second execution code.

### Exercise C — Percentiles and Sample Bias

Published latency series: `15, 15, 18, 21, 22, 22, 45` seconds.

**Questions:**

1. Compute p50 and p95 using `percentile_cont`.
2. If an event unpublished for several minutes is missing from the observed set, must p95 necessarily rise?
3. Can you add `broker→raw` p95 and `transform→publish` p95 to get E2E p95?

**Answers:**

1. p50 = **21s**; p95 = **38.1s** interpolating at rank 6.7.
2. **No.** An unpublished event has no complete E2E to enter percentiles; p95 can look fine while the SLO is failing badly.
3. **No.** The percentile of a sum does not equal the sum of component percentiles; even more invalid when stages run in parallel or over differing samples.

### Exercise D — Clock Skew and Timezones

Broker stamps 09:00:05+07 while raw stamps 09:00:01+07 for the same attempt, and system logs indicate the raw host clock lags reference time by 8 seconds.

**Questions:**

1. What does direct subtraction yield?
2. Should `ABS` turn the negative value into a valid latency?
3. What should be done before using the numbers to evaluate SLOs?

**Answers:**

1. **−4 seconds**, invalid where milestones must be non-decreasing.
2. **No**, turning it into 4 seconds hides the clock bug and proves nothing about true latency.
3. Verify clock sync, timestamp source, offset/timezone accuracy, and trace ID; flag **INVALID_CLOCK_ORDER** and measure durations via monotonic clocks within a single process where possible. Never alter raw event times without evidence.

### Exercise E — Computing Error Budget

SLO ≥99.5% on time across 100,000 matured expected IDs; 180 IDs published late and 70 IDs overdue unpublished. Each ID is counted once.

**Questions:**

1. Total breaches, allowable breaches, and remaining error budget?
2. Actual error rate and burn rate relative to the allowed error rate?
3. If the 70 IDs publish late the next day, is the finalized period’s error budget “refunded”?

**Answers:**

1. **250 breaching IDs**, **500 ID** budget, **250 IDs** remaining.
2. Error rate = **250/100,000 = 0.25%**; allowed rate 0.5%; burn rate = **0.25/0.5 = 0.5x**.
3. **No.** Late publication can restore completeness in a newer snapshot, but it does not undo the missed timeliness SLA for the evaluated period.

### Exercise F — Choosing the Right Denominator

A dashboard uses `COUNT(*)` from the published events table for both numerator and denominator to show “100% on time.” The source emitted 5,000 IDs, yet only 4,800 IDs reached the target, of which 4,700 were on time.

**Question:** which rates must be published?

**Answers:**

- Coverage = **4,800/5,000 = 96%**.
- Timely over expected IDs = **4,700/5,000 = 94%**.
- Timely among published = **4,700/4,800 ≈ 97.92%**; this is a **secondary metric**, not a replacement for the source-based on-time SLO.
- The 200 missing IDs must be reconciled and handled. If the manifest is unfinalized or deadlines have not passed, keep the corresponding statuses instead of rushing to mark breaches.

## 17. Implementation Checklist for Latency Measurement

- [ ] Defined **event time, ready endpoint, stage boundaries, and SLAs** from consumer needs.
- [ ] Captured `source_system`, `event_id`, `attempt_id`, and trace/span IDs to separate logical events from retries.
- [ ] Stored timestamps as comparable instants with uniform units; explicit timezone for business dates.
- [ ] Monitored clocks, precision, and clock skew; never masked negative latencies with `ABS` or clamping to 0.
- [ ] Maintained **source manifests / expected IDs**, heartbeats, and finalization states to detect unarrived events.
- [ ] Evaluated official SLOs only over **matured cohorts** with explicit cutoffs and versions.
- [ ] Published **published coverage, timely rate, late count, overdue missing count, p50/p95/p99** with explicit denominators.
- [ ] Avoided using **percentiles over published events alone** as a substitute for source-wide on-time rate.
- [ ] Used milestones from the **same attempt/trace** for stage latencies, never mixing `MIN` across attempts.
- [ ] Tracked **missing marks, reversed timestamps, and incomplete trace counts** alongside stage histograms.
- [ ] Analyzed critical paths for parallel branches; **never summed all spans**.
- [ ] Distinguished **queue wait, execution time, broker lag, publication wait**, and freshness.
- [ ] Aggregated by **event-time windows** when evaluating source-period events.
- [ ] Built metrics by source, tenant, partition, and deploy version without high-cardinality `event_id` labels.
- [ ] Alerted on **missing source manifests/heartbeats**, never treating no-data as 100% healthy.
- [ ] Ensured backfills/repairs are idempotent, audited, and preserve historical missed SLOs.
- [ ] Balanced **completeness, validity, accuracy, consistency, and uniqueness** whenever optimizing latency.

## Takeaways

- **End-to-end latency** measures time from business event to genuine consumer readiness; **stage latency** locates bottlenecks without replacing E2E.
- Duration decomposition must use **trustworthy timestamps from the same attempt/execution path**. Parallel pipelines require critical-path analysis.
- **p50/p95/p99 describe only the distribution of events with two valid timestamps**; unarrived events must be reflected in **manifest-backed SLOs**, never hidden from the denominator.
- **Coverage, freshness, latency, and timeliness** answer four distinct questions. Late data can raise coverage in a later run, yet it never erases a deadline breach that already occurred.
- PostgreSQL and Java 17 support measuring, grouping, and alerting; true quality depends on **trusted timestamps, proper snapshots/cutoffs, source–target reconciliation, retry handling, and monitoring all six DATA_QUALITY dimensions**.
