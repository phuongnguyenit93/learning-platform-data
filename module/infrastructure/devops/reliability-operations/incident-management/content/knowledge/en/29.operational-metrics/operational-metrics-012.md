# Explaining Skew from Missing Data, Taxonomy Changes, and Small Samples

> **Chapter:** Operational Metrics  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A dashboard shows the API error rate dropping from 2.4% to 0.6% after a configuration change. Operations prepares to conclude the service has stabilized. Upon closer inspection, a collector in a high-error region stopped shipping metrics, an endpoint group was renamed and folded elsewhere, and off-peak request volume fell to a few dozen calls. The chart looks healthier, yet the evidence cannot prove service quality improved.

An operational metric is never just a raw number. It is the product of a definition, an observation set, a classification scheme, and an aggregation formula. Missing data drops errors out of sight; hierarchy or taxonomy shifts move events across buckets; tiny samples make rates swing wildly. Missing these distortions leads responders to misjudge severity, close incidents prematurely, overlook regressions, or prioritize the wrong service.

Within `DEVOPS_INCIDENT_MANAGEMENT`, metrics support detection, severity grading, coordination, recovery verification, and continuous improvement. Readers must therefore know where data originated, which slice of the system it covers, whether it is complete and fresh, which taxonomy version classifies it, and how uncertain the estimate is.

**Learning outcomes:** After completing this lesson, learners will be able to:

1. Distinguish zero values, missing data, stale data, not applicable, and excluded records.
2. Recognize mechanisms causing missing data and how they bias metrics.
3. Evaluate completeness, freshness, coverage, and sampling.
4. Define numerators, denominators, units of observation, cohorts, and time windows.
5. Explain how changes in taxonomy, hierarchy, service ownership, and grouping affect trends.
6. Version metric definitions and historical mappings.
7. Aggregate weighted rates properly and avoid average-of-averages.
8. Identify Simpson's paradox and shifting cohort composition.
9. Interpret metrics when samples are small or events are rare.
10. Apply confidence intervals and minimum sample thresholds appropriately.
11. Separate real service changes from measurement-system changes.
12. Write dashboards and updates carrying data-quality warnings and explicit limits on conclusions.

## 1. Three Common Sources of Skew

These three problem areas can appear individually or simultaneously:

- **Missing data:** some events, metrics, or labels fail to be collected, forwarded, stored, or displayed.
- **Hierarchy/taxonomy changes:** how services, endpoints, regions, tenants, severities, or incident types are grouped changes over time.
- **Small samples:** too few observations in a window or cohort for rates to be stable or representative.

### 1.1. Why Separate These Three Sources?

A falling error rate can reflect genuinely fewer failures—or a silent collector drop, relabeled failing endpoints, or plummeting traffic in the broken cohort. Each calls for a different investigation:

| Symptom | First Question |
| --- | --- |
| Total event volume drops abnormally | Did real traffic fall or was telemetry lost? |
| A group vanishes from the dashboard | Did it stop running or did taxonomy/mapping change? |
| Sharp rate swings in a small cohort | Are sample size and observation window sufficient? |
| Total disagrees with sum of subgroups | Are labels missing, double-counted, or re-mapped? |
| Green dashboard while customer reports climb | Does telemetry represent actual user outcomes? |

### 1.2. Never Conclude From Color Alone

Green, red, or "pass" badges are only visual styling. Before drawing conclusions, verify definitions, sources, scope, completeness, freshness, denominators, and classification changes.

## 2. Define the Metric Before Interpreting

Every metric needs a contract clear enough that two people computing from the same underlying data obtain identical results.

### 2.1. Minimum Components

- **Name and purpose:** what operational question does it answer?
- **Unit of observation:** request, logical operation, user, host, incident, message, or outage minute?
- **Numerator:** which events are counted?
- **Denominator:** which population forms the base?
- **Population/cohort:** which service, region, tenant, operation, or user group?
- **Time window:** duration, timezone, and bucketing rule?
- **Inclusions/exclusions:** what gets excluded and why?
- **Source:** telemetry, event store, logs, ledger, or provider report?
- **Freshness/completeness:** how current and how complete is the data?
- **Classification version:** which taxonomy/hierarchy/metric definition version applies?

### 2.2. Error Rate Definition Example

One definition could be:

\[
\text{Error rate} =
\frac{\text{Logical operations ending in defined errors}}
{\text{Total eligible logical operations}}
\]

The definition must specify whether `UNKNOWN` timeouts count as errors, whether client cancellations are excluded, and whether multi-attempt operations count once or per attempt.

### 2.3. Never Switch Units of Observation Across Periods

Comparing this week's request error rate against last week's logical-operation failure rate compares two incompatible metrics. Record versions and change timestamps.

## 3. Distinguishing Zero, Missing, Stale, and Not Applicable

This is one of the most important rules when reading operational dashboards.

| State | Meaning | Example | Display Practice |
| --- | --- | --- | --- |
| **Zero** | Fully observed, zero qualifying events | 0 alerts in a window with complete telemetry | Display 0 |
| **Missing** | No observed values | Collector stopped shipping metrics | Display N/A or unknown; never substitute 0 |
| **Stale** | Value exists but is outdated | Dashboard holds last sample from 20 minutes ago | Label stale with last sample time |
| **Not applicable** | Metric does not apply to this entity | Service has no queue | Display N/A with reason |
| **Suppressed** | Value hidden by policy | Tiny cohort or sensitive data | Display suppressed while keeping needed metadata |
| **Partial** | Only subset of sources reported | 3 of 5 regions shipped metrics | Display coverage and missing portion |
| **Late** | Event arrived after aggregation ran | Event at 10:02 arrived at 10:10 | Flag late arrival and restatement rule |

### 3.1. Never Substitute Zero for Missing

When a collector stalls, observed errors drop to 0 while actual errors remain unknown. Replacing missing with zero biases dashboards toward looking falsely healthy.

### 3.2. Zero Only Has Meaning When Coverage Is Known

"0 timeouts" only means health if the request population was measured, collectors were up, and filters did not strip timeouts. Always check coverage before trusting zero.

### 3.3. N/A Is Not a Data Defect

A queue metric marked N/A for a queue-less service differs fundamentally from a broken queue metric. Keep states distinct so readers do not confuse missing instrumentation with inapplicable concepts.

## 4. Mechanisms Causing Missing Data

Missingness is rarely purely random. Often the reason data disappeared correlates directly with what you are trying to measure.

### 4.1. MCAR — Missing Completely at Random

Data loss is unrelated to metric values or cohorts—for example, a brief collector restart from an independent hardware fault. It is still missing data and must be flagged.

### 4.2. MAR — Missing at Random (Conditional on Observed Variables)

Missingness relates to a known attribute—for example, an older agent version omits one metric field. Analysts can inspect this by version when metadata exists.

### 4.3. MNAR — Missing Not at Random

Missingness depends on the unobserved condition itself—for instance, service overload chokes the telemetry exporter right when errors surge. This is dangerous because missing periods systematically hide the worst outages.

### 4.4. Consequences

Never assume missing observations behave like observed ones. When missingness correlates with failure, metrics computed over observed data alone suffer severe bias.

## 5. Where Telemetry Pipelines Drop Data

Trace the full data pipeline rather than trusting the final dashboard tile.

### 5.1. Potential Drop Points

- Instrumentation fails to emit events;
- Agent/exporter crashes or saturates;
- Scrape intervals miss brief spikes;
- Network buffers overflow or drop packets;
- Collector queues fill up;
- Sampling or tail-based sampling drops traces;
- Cardinality limits drop labels;
- Filters/transforms strip records;
- Schema mismatches reject ingestion;
- Storage retention/compaction discards detail;
- Joins drop rows lacking matching dimensions;
- Dashboard queries time out or filter wrongly;
- Events arrive late after buckets close.

### 5.2. Boundary-by-Boundary Verification

Reconcile counts across each boundary: producer, agent, collector, transport, storage, query, and visualization. Sequence IDs or source counters pinpoint where drops occur.

### 5.3. Ingest Time vs. Event Time

Event timestamps record when events happened; ingest timestamps record when systems received them. Lag between the two exposes late data and pipeline congestion.

## 6. Completeness, Freshness, and Coverage

Metrics are only trustworthy when data is complete, timely, and covers the target population.

### 6.1. Completeness

Ratio of received data to expected volume or expected reporting sources.

Example: 9 of 10 collectors send heartbeats. Collector coverage is 90%, yet you cannot conclude 90% of requests were observed if traffic varies across collectors.

### 6.2. Freshness

Lag between event time and when data becomes queryable. Measure freshness via percentiles or thresholds rather than glancing only at the last update time.

### 6.3. Coverage

Share of services, regions, tenants, hosts, endpoints, or operations measured. Always specify the coverage denominator.

### 6.4. Data Quality Panel

Operational dashboards should include panels tracking:

- Expected vs. active sources;
- Last successful ingest;
- Event-time lag;
- Dropped/sampled records;
- Parse/schema errors;
- Missing dimensions;
- Query failures;
- Coverage by region/cohort.

### 6.5. Never Blindly Scale Counts by Completeness

Knowing 90% of events arrived does not justify dividing counts by 0.9 to estimate totals. Missing data often clusters in specific cohorts or peak-error windows.

## 7. Sampling and Sampled Telemetry

Sampling controls cost while shaping interpretation.

### 7.1. Head-Based vs. Tail-Based Sampling

- Head-based sampling decides up front before the full trace outcome is known.
- Tail-based sampling retains traces conditionally after completion, e.g., keeping errors or slow requests.

Both methods yield distinct observed populations.

### 7.2. Never Compute Error Rates Directly from Trace Samples as Full Traffic

If tail sampling keeps errors preferentially, error rates inside trace storage exceed reality. Even under random sampling, you must know the sample rate and estimator math.

### 7.3. Metrics and Traces Serve Different Roles

Aggregated metrics track rates and totals; traces inspect individual request paths. Never treat retained traces as the request-rate denominator under biased sampling.

### 7.4. Record Sampling Metadata

Store sampling policy/version, sample rate, selection reason, and sampled population. Whenever policies change, mark series breaks or recompute from raw sources if available.

## 8. Denominators and Units of Observation

Many metric distortions originate in inconsistent denominators.

### 8.1. Commonly Confused Denominators

- HTTP attempts;
- Logical operations;
- Unique users;
- Active sessions;
- Messages delivered;
- Messages acknowledged;
- Eligible transactions;
- Total eligible time;
- Monitored host count;
- In-scope incident count.

### 8.2. Example: Retries Inflate Denominators

One logical payment triggers 4 HTTP attempts: 3 timeouts and 1 success. Request-level error rate is 75%, whereas logical-operation outcome succeeds if the final attempt completed and business state verified. Both metrics answer distinct questions.

### 8.3. Show Denominators on Dashboards

Never show "Error rate 2%" naked. Write "20 failed logical operations / 1,000 eligible logical operations in 5 minutes" and list exclusions.

### 8.4. Do Not Ignore Hard-to-Observe Denominators

If requests fail before reaching the gateway or a client cohort drops telemetry, the denominator itself undercounts. Disclose unobserved segments.

## 9. Aggregating Rates: Weight Properly

Pooled rates must divide total numerators by total denominators when definitions match.

### 9.1. Two-Region Example

| Region | Errors | Total Operations | Error Rate |
| --- | ---: | ---: | ---: |
| A | 10 | 100 | 10% |
| B | 9 | 900 | 1% |
| Total | 19 | 1,000 | 1.9% |

The simple average of the two rates is 5.5%, whereas the true operation-weighted rate is 1.9%.

### 9.2. Formula

\[
\text{Pooled rate} =
\frac{\sum_i \text{errors}_i}{\sum_i \text{eligible operations}_i}
\]

Only pool when numerators, denominators, time windows, eligibility, and definitions match.

### 9.3. Average-of-Averages

Never average pre-aggregated rates when group denominators differ. For percentiles, latency distributions, or other non-additive aggregates, compute from underlying observations/buckets—never blindly apply pooled-rate math.

## 10. Cohort Composition Shifts and Simpson's Paradox

An overall metric can move opposite to every subgroup when population weights shift.

### 10.1. Example

Comparing success rates across two difficulty tiers:

| Group | System A | System B |
| --- | ---: | ---: |
| Easy transactions | 90/100 = 90% | 10/10 = 100% |
| Hard transactions | 20/100 = 20% | 21/100 = 21% |
| Total | 110/200 = 55% | 31/110 ≈ 28.2% |

Inside each group, System B beats System A. Yet B's overall rate is lower because B handled mostly hard transactions while A handled mostly easy ones.

### 10.2. What to Conclude

Never label B worse from overall totals alone. Compare within matching cohorts, inspect population composition, and explicitly call out mix shifts.

### 10.3. Do Not Always Adjust Away Real Differences

When measuring actual aggregate user experience, the overall rate still matters. When comparing service/team quality, stratify or standardize by population. Report both overall and stratified numbers when they answer distinct questions.

## 11. Hierarchy and Taxonomy Changes

Hierarchies roll units up into larger buckets: endpoints into services, services into domains, regions into geographies, teams into ownership groups, incidents into severities/categories.

### 11.1. Common Changes

- Splitting one service into several services;
- Merging endpoints into one API group;
- Reassigning endpoints across owner teams;
- Renaming region codes;
- Splitting/merging tenant tiers;
- Updating severity or incident-type taxonomies;
- Changing alert grouping rules;
- Remapping components to business journeys.

### 11.2. Why This Skews Metrics

A group's count can drop merely because records moved elsewhere. Overall totals hold steady while individual group charts jump sharply. If new hierarchies break compatibility with history, group trends fracture.

### 11.3. Preserve Raw Dimensions and Mapping Versions

Retain original values, canonical IDs, mapping versions, and effective timestamps. Never overwrite historical raw labels with new names without retaining history.

## 12. Versioning Taxonomies and Metric Definitions

Every hierarchy or formula change needs a version and effective timestamp.

### 12.1. Metadata to Store

- Taxonomy version;
- Hierarchy version;
- Metric definition version;
- Effective from/to timestamps;
- Owner/approver;
- Rationale;
- Mapping/crosswalk references;
- Whether historical restatement is feasible.

### 12.2. Metric Version vs. Taxonomy Version

An error-rate formula can stay identical while endpoint groupings shift. Conversely, taxonomies can hold steady while timeout/error definitions change. Version both independently.

### 12.3. Mark Breaks in Series

If history cannot map cleanly, annotate dashboards and reports. Never stitch two incompatible definitions into one continuous trend line.

## 13. Historical Mapping Across Hierarchy Changes

Not every change can be restated backward.

### 13.1. When Restatement Works

If raw data retains granular dimensions and the new mapping is deterministic, recompute both old and new periods under the new taxonomy.

### 13.2. When Comparison Must Stay at Parent Level

If an old service split into two new services yet history stored only the parent total, you cannot retroactively apportion counts to the two children. Compare at the parent level where mappings hold.

### 13.3. Splits and Merges Are Asymmetric

Merging two groups usually allows summing historical totals when definitions match. Splitting one group requires granular raw data; you cannot derive child splits from old totals.

### 13.4. Unknown/Unmapped Bucket

Maintain an `unknown`/`unmapped` bucket to expose unmapped records. Never drop unmapped rows silently.

## 14. Severity and Incident Classification Changes

Severity taxonomies directly impact incident statistics, response targets, escalations, and SLAs.

### 14.1. When Severity Definitions Change

Switching from SEV1–SEV4 to Critical/High/Medium/Low—or revising customer-impact thresholds—makes raw before/after severity counts incomparable.

### 14.2. Store Both Original and Canonical Classifications

Keep severity assigned at incident time, taxonomy version, crosswalk to current taxonomy, and override reasons. Never rewrite history as if past incidents were originally graded under today's rules.

### 14.3. Reclassification vs. Actual Incident Updates

Upgrading severity mid-incident as evidence arrives updates understanding of that incident. Changing the taxonomy itself alters organizational definitions. Both require distinct audit trails and annotations.

### 14.4. Dual-Perspective Reporting

Present:

- As-classified-at-the-time: how teams graded incidents when they occurred;
- Restated-to-current-taxonomy: historical records mapped to current definitions, noting caveats.

Never blend both views into one unlabeled series.

## 15. Ownership and Service Boundary Shifts

Reassigning services across teams, renaming domains, or reorganizing platforms skews owner-grouped metrics.

### 15.1. Decouple Service Identity from Team Ownership

Keep service IDs stable across team transfers as long as the operational unit remains the same. Model team ownership as a time-bounded dimension.

### 15.2. Avoid Attributing Past Trends to New Owners

If a team inherits a service mid-quarter, prior incidents do not belong to the new team's track record. Use effective dates and distinguish service-level from team-period metrics.

### 15.3. Service Splits/Merges

When boundaries shift, update dependency graphs, SLI ownership, and mappings. State which segments compare at old vs. new levels.

## 16. Small Samples and Volatile Rates

With small denominators, a couple of events cause dramatic rate swings.

### 16.1. Example

- 1 error in 10 operations = 10%;
- 2 errors in 10 operations = 20%;
- 1 error in 100 operations = 1%;
- 2 errors in 100 operations = 2%.

One extra error adds 10 percentage points at N=10, versus only 1 percentage point at N=100.

### 16.2. Report Counts Alongside Rates

Never report only "error rate jumped 100%". State error count, denominator, baseline, and window. Climbing from 1 error to 2 errors is a 100% relative rise from just one additional error.

### 16.3. Percentage Points vs. Relative Percent Change

Moving from 1% to 2% is a 1 percentage-point increase and a 100% relative increase. Moving from 40% to 41% is also 1 percentage point yet only 2.5% relative. Use precise phrasing to avoid exaggeration.

## 17. Uncertainty and Confidence Intervals

Observed sample rates estimate population rates; they are not exact truths.

### 17.1. Confidence Intervals

For binomial proportions, use Wilson or exact binomial intervals—especially with small samples or near-zero error counts. Avoid naive normal approximations on tiny counts.

### 17.2. Interpretation Example

Zero errors in 5 requests does not prove zero failure probability. The sample is tiny and uncertainty remains wide. Gather more observations or independent evidence before declaring the service error-free.

### 17.3. Never Report Bare Point Estimates Alone

For small cohorts, report count, denominator, rate, and interval—or flag "insufficient sample". When reliable intervals cannot be computed, state the limits clearly.

### 17.4. Confidence Intervals Do Not Fix Bias

Intervals quantify sampling uncertainty under model assumptions. They cannot rescue systematic missing data, flawed taxonomies, wrong denominators, or sampling bias.

## 18. Minimum Sample Thresholds and Usage

Organizations can set minimum sample sizes to block noisy alerts or rankings on tiny data.

### 18.1. Align Thresholds to Purpose

Thresholds for dashboard trends, SLO burn alerts, experiments, or public comparisons may differ. Set them based on risk, baselines, desired sensitivity, and false-positive costs.

### 18.2. Never Hide Critical Events Behind Minimum Thresholds

One data corruption or security breach demands immediate escalation regardless of volume. Minimum sample thresholds apply to rate inference, never to ignoring severe individual failures.

### 18.3. When Samples Are Insufficient

- Show count and denominator;
- Mark insufficient sample;
- Widen the time window if populations remain compatible;
- Combine cohorts only when definitions align;
- Consult leading indicators or corroborating evidence;
- Avoid ranking or strong claims.

## 19. Rare Events and Zero-Event Windows

Rare events—data loss, duplicate charges, security breaches, split-brain—require different interpretation than routine latency averages.

### 19.1. Observing Zero Events Does Not Mean Zero Risk

Under low exposure, zero observed events may simply reflect few opportunities to fail.

### 19.2. Use Exposure Denominators

For rare events, record logical operations, host-hours, deployments, or opportunity counts. One error-free week across 100 operations means far less than one error-free week across 10 million operations.

### 19.3. Track Leading Indicators

Monitor near misses, retries, saturation, stale telemetry, failed invariants, and guardrail triggers to detect growing risk before rare events strike.

### 19.4. Never Mix Mechanistically Distinct Rare Events

Lumping timeouts, data corruption, and authorization failures into one "incident rate" conceals specific risks. Categorize by meaningful failure modes.

## 20. Time Windows and Temporal Aggregation

Metrics shift purely from windowing choices.

### 20.1. Fixed Windows vs. Rolling Windows

Fixed windows slice time into disjoint buckets; rolling windows slide continuously. The two produce different alerts near bucket edges.

### 20.2. Event Time vs. Processing Time

Late-arriving events retroactively change closed buckets. Define watermarks, lateness grace periods, and restatement rules for historical buckets.

### 20.3. Timezones and Daylight Saving

Use UTC for technical aggregation when appropriate; when reporting local time, state the timezone and handle DST transitions explicitly. Never compare days of unequal length (23h vs. 25h) unnormalized.

### 20.4. Never Pick Windows Just to Look Good

Windows must match traffic patterns, SLOs, and response timelines. Treat any window change as a measurement method change.

## 21. Distinguishing Real Shifts from Measurement Shifts

When metrics jump abruptly, test two parallel hypotheses: the system changed vs. the measurement changed.

### 21.1. Signals of Real System Change

- Customer reports and synthetics move in the same direction;
- Business outcomes shift;
- Independent telemetry corroborates;
- Deploy/config/dependency timelines align;
- Fully covered cohorts share the trend.

### 21.2. Signals of Measurement Change

- Collector/agent versions changed;
- Event counts or ingest lag shifted abnormally;
- Label cardinality or taxonomy changed;
- Dashboard queries/filters changed;
- Sampling policies changed;
- One source dropped out right when metrics improved;
- Totals fail to reconcile with subgroups.

### 21.3. Cross-Check Independent Sources

Reconcile application metrics against business ledgers, synthetic monitoring, customer reports, provider logs, or separate pipelines. Two sources sharing the same collector are not truly independent.

## 22. Reconciling Totals and Subgroups

When totals mismatch subgroups, check:

- Is there an `unknown`/`unmapped` bucket?
- Are records double-counted across overlapping groups?
- Do filters/exclusions differ between total and subgroup queries?
- Are parent/child mappings complete?
- Do buckets align on exact time windows?
- Did late events update one table before the other?
- Did `GROUP BY` drop rows with `NULL` dimensions?

### 22.1. Reconciliation Equation

For mutually exclusive, exhaustive hierarchies:

\[
\text{Parent total} =
\sum \text{Child totals} + \text{Unknown/unmapped}
\]

If child groups overlap, never sum them as disjoint partitions.

### 22.2. Conservation Checks

For any fixed event population, total events before and after mapping must reconcile. Any change in count must be explained as deduplication, exclusion, or data loss.

## 23. Building Trustworthy Dashboards

Good dashboards expose both metric values and their limits.

### 23.1. Every Chart Should Display

- Metric definition/version;
- Numerator/denominator;
- Time window/timezone;
- Scope/cohort;
- Data freshness;
- Coverage/completeness;
- Taxonomy/hierarchy version;
- Minimum sample indicators;
- Annotations for deploys, incidents, and schema changes.

### 23.2. Use Clear Data-State Labels

Explicitly label `healthy`, `partial`, `stale`, `missing`, `suppressed`, or `insufficient sample`. Never rely on colors alone.

### 23.3. Show Counts Alongside Rates

Expose numerator/denominator for rates, sample count and population for percentiles, and exposure for rare events.

### 23.4. Avoid Cohort Clutter

Excessive cardinality degrades readability and risks leaking information. Choose decision-relevant dimensions with controlled drill-down paths.

## 24. Metric Caveat Documentation Template

~~~text
METRIC INTERPRETATION NOTE
Metric:
Metric definition version:
Taxonomy / hierarchy version:
Time window and timezone:
Scope / cohort:

OBSERVED VALUE:
Numerator:
Denominator:
Rate / percentile / count:
Sample size:

DATA QUALITY:
Completeness:
Coverage:
Freshness / event-time lag:
Sampling policy:
Missing / stale / suppressed groups:

CLASSIFICATION CHANGES:
Previous mapping:
Current mapping:
Effective time:
Historical comparability:

POSSIBLE BIAS:
Missingness mechanism:
Cohort composition change:
Small-sample uncertainty:
Aggregation caveat:

INTERPRETATION:
What is confirmed:
What remains unknown:
What cannot be concluded:

NEXT ACTION:
Owner:
Evidence needed:
Next review:
~~~

## 25. Example A — Error Rate Drops During Collector Loss

### 25.1. Observation

Dashboard error rate drops from 2.4% to 0.6%. Concurrently, the collector in the highest-traffic region stops sending heartbeats for 12 minutes.

### 25.2. Proper Interpretation

You cannot conclude errors decreased. The metric reflects only remaining observed traffic. Restore telemetry, quantify lost events, cross-check business outcomes, and mark the missing interval.

### 25.3. Actions

- Display reduced coverage and `partial` status;
- Reconcile gateway request counts against collector counts;
- Check queue/drop counters;
- Never use missing-data buckets to confirm SLO recovery;
- Recompute if raw events can be safely replayed.

## 26. Example B — Severity Taxonomy Shifts Between Quarters

### 26.1. Observation

Last quarter recorded 8 SEV1 incidents; this quarter recorded 2 Critical incidents. Mid-period, the organization changed its severity taxonomy and criteria.

### 26.2. Proper Interpretation

Never compare 8 against 2 as identical classes. Check taxonomy version, effective date, raw classifications, and mappings. If evidence allows, compute a restated view under the new taxonomy; otherwise mark a break in series.

### 26.3. Actions

- Preserve classification assigned at incident time;
- Record mapping version;
- Publish crosswalk tables;
- Report both as-classified and restated views where helpful;
- Never silently rewrite history.

## 27. Example C — Rate Spikes in a Low-Traffic Tenant

### 27.1. Observation

Tenant A sees 1 error in 5 operations (20%). Tenant B sees 40 errors in 10,000 operations (0.4%).

### 27.2. Proper Interpretation

Tenant A's rate looks high on a tiny sample where one more error causes huge swings. Tenant B suffers far greater absolute error volume. Inspect count, rate, customer impact, exposure, and uncertainty together.

### 27.3. Actions

- Never rank tenants by raw rate alone;
- Verify whether Tenant A's error caused critical single-customer harm;
- Inspect wider windows if populations remain stable;
- Keep alerts active for critical events regardless of sample size;
- Label `insufficient sample` where appropriate.

## 28. Example D — Overall Metric Moves Opposite to Every Subgroup

### 28.1. Observation

Overall success rate drops even as every individual cohort improves. Traffic shifted heavily toward harder cohorts.

### 28.2. Proper Interpretation

Inspect cohort composition and per-cohort rates. This reflects Simpson's paradox; the overall rate still shows total experience across the shifting population, yet cannot compare conditional quality fairly.

### 28.3. Actions

- Report both aggregate and stratified rates;
- Compare within matched cohorts/windows;
- If standardizing, publish standardization weights;
- Never replace overall metrics with standardized metrics without explaining the purpose.

## 29. Example E — Service Split Skews Team Trends

### 29.1. Observation

One service splits into API and worker components. The new dashboard shows API team incidents plunging while worker incidents climb.

### 29.2. Proper Interpretation

This may simply reflect an ownership/hierarchy split. If history holds only parent-service counts, past incidents cannot be split accurately between API and worker.

### 29.3. Actions

- Preserve old service IDs and mapping effective dates;
- Compare at parent service level across the transition;
- Start child-level trends once dedicated instrumentation exists;
- Mark the break in series clearly.

## 30. Investigation Workflow for Unexpected Metric Shifts

1. Confirm metric definition, version, numerator, denominator, and window.
2. Check data freshness, completeness, coverage, and sampling.
3. Compare producer/collector/storage/query counts.
4. Check for null, missing, stale, late, and unmapped dimensions.
5. Check taxonomy, hierarchy, ownership, and filter changes.
6. Compare cohort composition and denominators.
7. Assess sample size and uncertainty.
8. Recompute aggregations from raw numerators/denominators if possible.
9. Cross-check independent sources and business outcomes.
10. Document conclusions, limits, owners, and next review.

~~~mermaid
flowchart TD
    A["Metric changes unexpectedly"] --> B{"Data complete and fresh?"}
    B -->|"No"| C["Mark missing or partial; investigate telemetry"]
    B -->|"Yes"| D{"Definition and hierarchy stable?"}
    D -->|"No"| E["Version mapping; restate or mark break in series"]
    D -->|"Yes"| F{"Sample adequate and cohorts comparable?"}
    F -->|"No"| G["Report counts and uncertainty; avoid ranking"]
    F -->|"Yes"| H["Compare rates, trends and independent outcomes"]
    C --> I["State limits and next evidence"]
    E --> I
    G --> I
    H --> J["Operational conclusion with owner"]
    I --> J
~~~

## 31. Alerting and SLO Principles

Data quality is foundational to measuring SLOs.

### 31.1. Never Evaluate SLOs Silently on Missing Data

When denominators or numerators are incomplete, SLIs fail to represent service health. Flag data quality issues and apply the SLO owner's missing-data policy.

### 31.2. Maintain Dedicated Telemetry-Health Alerts

Monitor exporter heartbeats, ingest lag, dropped samples, missing partitions, and query errors. Separate "data unreliable" alerts from "service broken" alerts.

### 31.3. Guard Rate Alerts by Sample Size

For low-traffic rates, require minimum event counts or durations to prevent noise—while never gating critical high-impact events behind volume minimums.

### 31.4. Never Let Telemetry Outages Zero Out Burn Rate

When data stops arriving, SLO evaluators must surface `unknown`/`unavailable` or apply agreed fallback policies—never default to zero errors.

## 32. Governance and Ownership

| Component | Typical Owner |
| --- | --- |
| Metric definitions and SLIs | Service/SLO owner |
| Instrumentation and exporters | Service/platform team |
| Telemetry pipeline | Observability/platform team |
| Taxonomy/hierarchy | Architecture/service catalog owner |
| Severity policy | Incident management owner |
| Dashboards/queries | Metric consumer and observability owner |
| Data quality alerts | Telemetry pipeline owner |
| Historical restatements | Metric owner with data owner |

### 32.1. Changes Require Review

Altering formulas, labels, sampling, hierarchies, retention, query filters, or ownership mappings breaks trend comparability. Every change requires versioning, effective timestamps, owners, and annotations.

### 32.2. Never Let Dashboards Redefine Metrics Ad Hoc

Manage canonical definitions centrally or in version-controlled code/config with review. Individual dashboards writing custom variants of the same metric spawn conflicting numbers.

## 33. Tabletop: Metric Looks Better While Data Is Unreliable

### 33.1. 40-Minute Scenario

| Mark | Inject | Expected Response |
| --- | --- | --- |
| 00:00 | Error rate drops 70% | Inspect numerator/denominator |
| 00:05 | High-traffic region collector loses heartbeat | Flag `partial`/`missing` |
| 00:10 | An endpoint group was renamed | Check hierarchy version |
| 00:15 | Cohort has only 8 requests | Report raw count and small-sample caveat |
| 00:20 | Overall rate reverses every subgroup trend | Check composition / Simpson's paradox |
| 00:25 | Severity taxonomy just changed | Mark break in series / crosswalk |
| 00:30 | Late events arrive after bucket closed | Check watermarks and restatement rules |
| 00:35 | Manager demands team rankings | State comparability limits and risk adjustments |

### 33.2. PASS Criteria

- Distinguishes zero from missing/stale;
- Assesses completeness, freshness, and coverage;
- States numerator/denominator and units;
- Catches taxonomy/hierarchy changes;
- Refuses comparing incompatible series;
- Reports counts and uncertainty on small samples;
- Applies properly weighted pooled rates;
- Explicitly documents what remains inconclusive.

## 34. Acceptance Checklist for Metric Interpretation

- [ ] Metric has a clear definition/version and purpose.
- [ ] Unit of observation, numerator, denominator, and time window are stated.
- [ ] Zero, missing, stale, partial, suppressed, and not applicable are separated.
- [ ] Completeness, freshness, and coverage are tracked.
- [ ] Sampling policy and sampled population are documented.
- [ ] Event time and ingest time are kept distinct.
- [ ] Missing data is never replaced with zero.
- [ ] Denominators are consistent across periods and cohorts.
- [ ] Pooled rates sum numerators over summed denominators when appropriate.
- [ ] Average-of-averages is avoided for differently weighted rates.
- [ ] Cohort composition is checked when totals contradict subgroups.
- [ ] Taxonomy/hierarchy/ownership mappings carry versions and effective times.
- [ ] Historical splits/merges are restated only when raw data supports them.
- [ ] Unknown/unmapped buckets are never silently dropped.
- [ ] Severity reclassification is separated from taxonomy changes.
- [ ] Sample sizes and uncertainty accompany rates.
- [ ] Percentage points are distinguished from relative percent changes.
- [ ] Minimum sample thresholds do not conceal critical events.
- [ ] Rare-event metrics use proper exposure denominators.
- [ ] Timezones, windows, watermarks, and late-arrival policies are clear.
- [ ] Dashboards include data-quality panels and annotations.
- [ ] SLOs/alerts never treat missing telemetry as healthy or zero burn.
- [ ] Owners and review workflows exist for metric/taxonomy changes.
- [ ] Conclusions state facts, unknowns, and what cannot be inferred.

**Key Takeaways:** Before interpreting any metric, verify whether data is complete, fresh, and representative; whether numerator and denominator share matching definitions; whether hierarchies changed; and whether sample sizes suffice. Missing is not zero. Pooled rates require weighting by denominator. Taxonomy shifts fracture trends. Small samples require counts and uncertainty bounds. Whenever data cannot support a conclusion, state the limits plainly and investigate measurement sources before changing operational decisions.
