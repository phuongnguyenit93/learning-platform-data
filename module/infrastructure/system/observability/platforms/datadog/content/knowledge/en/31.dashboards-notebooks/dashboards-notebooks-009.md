# Using Notebooks to Record Hypotheses, Evidence, and Results

When a service slows down, operations teams open many charts, search logs, inspect traces, and discuss continuously. Hours later, people remember how they restored the system yet forget why a hypothesis was ruled out, which query produced a chart, or which conclusion still lacked data. Notebooks preserve that investigation thread.

Datadog Notebooks combine narrative text with graphs to document investigations, operational guides, or post-incident reviews. This lesson shows how to use a Notebook as a verifiable record: readers understand the initial question, follow the evidence, and know under which conditions results were drawn. Metric and service examples below are hypothetical scenarios, not measurements from a real system. [Datadog Notebooks Documentation](https://docs.datadoghq.com/notebooks/)

## 1. Purpose of an Investigation Notebook

A useful Notebook must answer five questions:

1. Which problem are we trying to explain?
2. What possibilities could explain the phenomenon?
3. Which data backs each claim, and how far does that data cover?
4. Which checks were run, and what were the results?
5. What is well-founded to conclude, what remains open, and who follows up?

A nice chart alone cannot answer all five. For instance, p95 rising after a deployment only shows temporal coincidence. Linking the change to a cause still requires checking affected version cohorts, load differences, dependency changes, and results of targeted checks.

In this lesson, codes `H01`, `E01`, `T01`, and `A01` are team-chosen conventions referencing hypotheses, evidence, tests, and actions. They are not built-in Datadog object types or required fields.

| Component | What to record | Example |
|---|---|---|
| Question | Phenomenon and scope to explain | Why did checkout p95 increase in production? |
| Hypothesis | Testable explanation | Requests are waiting to acquire a database connection |
| Evidence | Observation with source, time, and scope | A group of traces shows prolonged connection-acquire spans |
| Test | How to distinguish hypotheses | Compare wait duration vs. query execution duration |
| Result | What was observed after testing | Acquire wait rose; query execution did not rise proportionally |
| Conclusion | Bounded interpretation | Available data supports contention at connection acquisition |
| Action | Work required, owner, completion criteria | Audit connection return to pool in the new version |

Do not write "database broken" under evidence if what you actually saw was slow checkout requests. That is an interpretation still needing verification.

## 2. State the Question and Lock Scope Before Adding Charts

Titles should describe the problem rather than state an unproven conclusion. For example, `Investigating slow checkout in production on Nov 17` is clearer than `Database crashed checkout`.

Place a short context block at the top of the Notebook:

```text
Question: Why did checkout latency rise during 14:10–14:35?
Status: Investigating
Display timezone: Asia/Ho_Chi_Minh, UTC+07:00
Service: checkout-api
Environment: prod
Initial scope: region ap-southeast-1, route POST /checkout
Investigation owner: Checkout Team
Latest conclusion update: 17-11-2026 16:20 UTC+07:00
Expected data sources: request metrics, APM traces, application logs
```

Region, route, and service names here follow a hypothetical system's conventions. Real systems may use different tag or attribute names; record exactly what the data source carries.

Distinguish three kinds of time:

- **Event time:** when the request, log, or deployment occurred.
- **Queried data window:** from when to when, in which timezone.
- **Recording time:** when the investigator ran the query or wrote the note.

A comment written at 16:20 may analyze data from 14:10. Mixing these timestamps distorts the investigation timeline. If application clocks, ingest time, and display time differ, state which basis is used before combining sources.

Scope may evolve during an investigation. When discovering impact is confined to one version, record the timestamp and reason for narrowing scope. Never silently rewrite the initial question to make the final conclusion look obvious.

## 3. Build Structure First, Add Data Afterward

You can create a Notebook from Datadog's Notebooks area, use an existing template, or start blank. In the Notebook, place prose beside relevant graphs so readers immediately see which question each graph answers. Do not dump every open chart into one document.

A clean structure for an investigation includes:

```text
1. Current summary and status
2. Question, scope, and time bounds
3. Hypothesis log
4. Evidence per question
5. Tests and results
6. Observation and action timeline
7. Conclusions, limitations, and open items
```

The top summary is what readers skim first; details below are where they verify. While investigating, mark clearly that the summary reflects current understanding. When finished, update the summary with final outcomes while preserving the reasoning history below.

You can copy this outline into a text cell and fill it in incrementally. This is an editorial template, not an API schema or Notebook import format:

```markdown
## Current Summary
- Status:
- Observed impact:
- Current assessment:
- Unknowns:

## Question and Scope
- Service / environment / region:
- Incident window and timezone:
- Comparison baseline window:
- Data sources and known limitations:

## Hypothesis H01
- Statement:
- Expected to observe if true:
- Data that could weaken hypothesis:
- Test:
- Status and last updated:

## Evidence E01
- Observation:
- Source and link:
- Query / filters:
- Timeframe / timezone:
- Unit / aggregation / grouping:
- Coverage and limitations:
- Related hypothesis:

## Test T01
- Question:
- Method and conditions:
- Result:
- Impact on hypotheses:

## Conclusions and Next Steps
- Supported conclusion:
- Applicable scope:
- Weakened or open hypotheses:
- Action / owner / completion criteria:
```

An active investigation Notebook may have several sections lacking sufficient data yet. Writing `no data yet` or `untested` helps readers spot gaps; leaving ambiguous blanks can be misread as completed steps.

## 4. Write Falsifiable Hypotheses

A good hypothesis does more than name which screen to open. "Check APM" is an activity, not a hypothesis. "Checkout is slow because requests wait to acquire database connections" is an explanation that makes predictions.

Example initial hypothesis log:

| Code | Hypothesis | Expected if true | Observation that weakens it |
|---|---|---|---|
| H01 | Database queries are running slower | Query execution time rises in affected requests | Query time stays flat while pre-query wait grows |
| H02 | Requests wait for a connection from the pool | Acquire time rises; wait or pool exhaustion signals appear | No acquire wait in affected cohort, given adequate instrumentation |
| H03 | Charts mix scopes or changed calculations | Discrepancy vanishes when aligning service, route, version, and aggregation | Multiple independent sources show the same shift in identical scope |

Hypotheses need not be equally probable. Prioritize by impact, testability, and available evidence. Still, recording an important alternative keeps you from seeking only data confirming your first hunch.

For each hypothesis, pick a clear status such as `untested`, `testing`, `supported by data`, `weakened by data`, or `inconclusive`. Do not turn status into a fake certainty score. "Supported" still needs scope and observation limits attached.

Status updates should give reasons:

```text
H02 — Supported by currently available data.
Updated at 15:05 UTC+07:00, based on E02 and T02.
Limitations: retained traces cover only a subset of requests; not all
instances verified yet, and why connections are unavailable is still unknown.
```

Recording that evidence cannot yet distinguish H01 from H02 is also a useful result. It highlights what data to add next, such as instrumenting connection acquisition time separately instead of staring at a single span covering both wait and query execution.

## 5. Turn a Chart into Traceable Evidence

Every piece of evidence needs a sentence stating what was actually observed plus enough context for someone else to reopen the source. Pasting a screenshot labeled "very slow" leaves readers guessing which service slowed, what scale was used, or whether the line shows average or a percentile.

Example evidence card:

```text
E01 — Checkout request latency increased in the evaluated scope

Observation: p95 rose from ~220 ms to ~2.4 s; request volume in the same
metric source did not rise proportionally during the incident window.

Source: request metrics widget added to Notebook.
Scope: env=prod; service=checkout-api; region=ap-southeast-1;
route POST /checkout per actual source field name.
Incident window: 17-11-2026 14:10–14:35 UTC+07:00.
Baseline window: 17-11-2026 13:40–14:05 UTC+07:00.
Unit: latency displayed in ms; result table converts explicitly to s.
Calculation: record exact p95 configuration and metric source used.
Grouping: versions not split in the initial overview chart.
Link: actual working link to widget or query screen.
Limitations: insufficient data to identify root cause or specific instance.
Relevance: confirms symptom; does not separate H01 from H02.
```

This is illustrative data. In a real document, replace "record exact configuration" with the concrete config and replace link placeholders with clickable URLs. Never fabricate a fake URL that looks like a real incident link.

Context to preserve varies by data type:

| Source | Essential context | What cannot be inferred automatically |
|---|---|---|
| Metrics | Metric name, source type, tags, unit, aggregation, rollup, and grouping | One p95 point does not show which request was slow |
| Logs | Query, source/index or storage tier, grouping field, counting method | Log line count does not automatically equal request count |
| Traces | Trace ID, service, operation/resource, version, timeframe, and target span | One trace does not represent all requests |
| Config changes | Before/after values, applied scope, effective timestamp | A change near the incident does not prove causality |
| Screenshots | Capture time, source caption, axes, and filters | Images usually lack full query config needed to reproduce |

State the error-rate measurement source explicitly. For example, error-level logs divided by total logs may reflect logging verbosity rather than failed request rate. To compute request error rate, you need a source and definition where numerator and denominator describe the corresponding request set.

Similarly, never average per-group p95s and call that the service-wide p95. If a global percentile is needed, verify whether the data source and aggregation support that calculation. Notebooks must preserve the exact calculation used, even if initial numbers make a pet hypothesis less convincing.

## 6. Fix Timeframes and Re-Verify Scope After Adding Data

When investigating a past incident, use absolute time ranges for primary evidence. `Past 1 hour` suits live monitoring, yet opening the Notebook the next day shows a completely different dataset.

Datadog provides Notebook global time and per-graph local time. Zooming a graph may alter the view without saving as the default time; use the set-default-time action when preserving the window for reopening. [Time Controls in Notebooks](https://docs.datadoghq.com/notebooks/#time-controls)

After adding or copying a widget, follow three steps:

1. Open query configuration and verify service, environment, region, version, and exclusions.
2. Check whether the graph follows global time or local time; note explicitly if comparing different windows deliberately.
3. Re-read unit labels, calculations, and grouping before writing commentary.

You can save a widget to a Notebook from the share menu using `Save to notebook` when the widget type and source screen support it. Afterward, still inspect the carried-over settings and add prose alongside it. [Widget Configuration and Sharing](https://docs.datadoghq.com/dashboards/widgets/configuration/)

Do not assume all analysis cells share the same timeframe. Per current docs, Data Source cells created from a Notebook default to global time, whereas cells exported from Log Explorer default to a fixed local time from export. You can adjust time selection per cell. [Configuring Data Source Cells](https://docs.datadoghq.com/notebooks/advanced_analysis/#change-the-time-frame-for-the-data)

Placing a table of analysis windows right before graph groups helps prevent confusion:

| Label | Window UTC+07:00 | Purpose |
|---|---|---|
| B0 | 13:40–14:05 on 17-11-2026 | Pre-symptom baseline |
| I0 | 14:10–14:35 on 17-11-2026 | Incident window |
| R0 | 14:45–15:10 on 17-11-2026 | Observation after mitigation |

Equal window length does not guarantee direct comparability. Check traffic volume, request mix, active versions serving load, and operational state. If R0 has much lower load, lower p95 is a real observation, yet not enough to credit the full improvement to the action taken.

If one graph intentionally uses B0 and another uses I0, label it directly in the description. Never rely only on left/right placement or line colors, since layout and colors can shift when others edit.

## 7. Illustrative Investigation: Where Is Checkout Slow?

Suppose the team confirmed E01 and wants to distinguish H01 from H02. A Notebook does not need every found trace. It needs to explain how traces were sampled, which patterns were inspected, and what remains missing.

### 7.1. Narrow the Observation Set

Start within window I0, selecting the right environment, service, and route. Then split by version to see if the symptom concentrates in a newly deployed cohort. Check each cohort's request volume too; a cohort with a handful of requests does not provide the same baseline as one with thousands.

The record might look like:

```text
T01 — Comparison by version within window I0

Question: Is the symptom concentrated in the new version?
Method: Use the same request metric source and filters as E01,
adding grouping by the version tag present in the source.
Hypothetical result: Cohort 2026.11.17-b shows higher latency than the rest.
Interpretation: Narrows investigation scope; does not prove cause.
Still verify: load differences, config, instances, and request mix.
```

If `version` is missing from the inspected source, record the missing tag and find another grounded way to separate cohorts. Never attach a version label from memory and treat it as confirmed data.

### 7.2. Read Timing Structure Inside Traces

Suppose the application is instrumented to separate connection acquisition `pool.acquire` from query execution. These are illustrative span names emitted by a hypothetical app; not every library or integration provides two such spans.

```text
E02 — Observations in retained traces during I0

Several slow requests show pool.acquire around 1.8 s;
the corresponding query execution span is around 25 ms.
Source: specific traces linked inside the Notebook.
Selection criteria: filtered to same service, env, route, and version as
the affected cohort; inspected both slow traces and some normal traces in the same window.
Limitations: retained traces must not be treated as a random sample of
all requests; do not use ratios in this set as system-wide rates.
```

E02 makes H02 worth pursuing because time sits before query execution. However, it does not yet reveal why connections were exhausted or held: pool settings, connection leaks, long transactions, database-side limits, or load shifts may still require separate checks.

If only one span wraps both acquire and query, state explicitly that current data cannot separate the two phases. Never attribute that span's entire duration to SQL execution.

### 7.3. Cross-Check Independent Sources

Look for related signals in the exact timeframe and affected cohort: active connections, wait queues, timeout errors, or app logs with trace IDs. Each source contributes only what it actually measures.

For instance, a log mentioning a timeout acquiring a connection reinforces that waiting occurred. It does not by itself tell you how many total users were affected. A chart showing flat database CPU also does not rule out all database slowdowns, since bottlenecks can sit in locks, I/O, or unmonitored resources.

When no matching logs appear, write `none found under stated query and window`, then list limitations: are logs collected, filtered before ingest, past retention, or hidden by viewer permissions? Without checking coverage, never conclude "no errors occurred."

### 7.4. Record Tests and Results Separately

```text
T02 — Compare wait time vs. query execution time

Purpose: Distinguish H01 from H02 within version cohort 2026.11.17-b.
Method: Inspect multiple cohort traces in I0, keeping concrete links;
cross-check available pool metrics and timeout logs in the same scope.

Hypothetical result:
- Traces show long acquire wait and short query time.
- Related metric shows pool utilization consistently high during I0.
- Connection-acquire timeout logs appear with matching service and version.

Interpretation:
H02 is supported by available data; H01 is weakened in the inspected set.
Cause of connection unavailability is not yet established, and we cannot
yet confirm all slow requests go through the same mechanism.
```

In a real record, state the exact count of inspected traces if countable and describe selection criteria. "Multiple traces" is no substitute for describing the sample. If you only looked at the slowest traces, state plainly they are extreme cases used to uncover plausible mechanisms.

## 8. When Analyzing Data Directly Inside a Notebook

When a question requires grouping, computed fields, or combining datasets, Notebooks offer Data Source cells and analysis via transformations or SQL. Pick sources available in your account and configure cells based on real data; do not assume every data type is supported on every site. [Analysis Capabilities in Notebooks](https://docs.datadoghq.com/notebooks/advanced_analysis/)

A useful example question: "Among collected timeout logs, which version concentrates the errors?" Before building calculations, clarify:

- Does one input row represent a log line, a request, or a pre-aggregated group?
- Is the version field present on every row; how are missing rows handled?
- Can a single request emit multiple timeout lines?
- Are we counting logs, distinct requests, or computing a ratio over another request set?
- If joining datasets, is the join key unique or will it multiply row counts?

For example, joining one request row with three logs from that request yields three rows if the join permits it. Counting rows post-join and calling it request count inflates numbers falsely. Records should tell readers the counting unit before and after each step.

Place the interpretation beneath the analysis cell:

```text
T03 — Distribution of timeout logs by version
Input: logs matching saved query in Data Source cell, window I0.
Counting unit: log lines, not distinct requests.
Grouping: version; retain a separate bucket for records lacking version.
Purpose: locate cohorts needing deeper inspection.
Do not use result to: calculate service-wide failed request rate.
```

Per current documentation, dataset previews in analysis cells display up to 100 rows. Therefore, never treat visible rows in the preview as the total count of matching records. Use aggregations over the target dataset and inspect query limits before putting numbers into conclusions. [Viewing and Exporting Analysis Data](https://docs.datadoghq.com/notebooks/advanced_analysis/#viewing-and-exporting-data)

Do not add SQL merely to make a Notebook look sophisticated. If two charts with aligned filters and an explanatory table already answer the question, keep that simpler presentation. Extra transformations help only when clarifying a relationship direct views cannot show.

## 9. Separate Observations and Actions in the Timeline

An investigation timeline should separate when a symptom was detected, when a change was executed, and when effects were observed. Do not write "14:40 recovered" if 14:40 was only when mitigation began rolling out.

| Time UTC+07:00 | Entry type | Hypothetical content | Reference |
|---|---|---|---|
| 14:10 | Observation | Request latency starts rising in evaluated source | E01 |
| 14:22 | Observation | New version cohort shows pronounced impact | T01 |
| 14:32 | Test result | Inspected traces show prolonged acquire waits | E02, T02 |
| 14:40 | Action | Ops team initiates agreed mitigation measure | A01 |
| 14:45 | Observation | Start of post-action monitoring window R0 | E03 |
| 15:10 | Test result | Completed R0 vs. I0 comparison and load check | T04 |

This table is a learning scenario, not a recommendation for any specific pool change. In production systems, actions must follow operational procedures with enough detail to evaluate effect, scope, and rollback paths.

In the Notebook, record the exact action taken: version, target scope, executor or confirmation source, start/end timestamps, and change links. If you only heard "rolling back now," mark it as reported status awaiting completion confirmation.

Once R0 data arrives, separate results from interpretation:

```text
T04 — Observations after A01

Hypothetical result:
In R0, p95 returned to ~260 ms; connection wait signals dropped.
Request rate stayed close to I0 per the same metric source; request-type
distribution and concurrent dependency changes not fully compared yet.

Interpretation:
Impact decreased during the observed window. Results align with easing
connection-acquisition contention, yet do not prove root cause or guarantee
the issue will not recur under different load.
```

An investigation can succeed in mitigating impact before pinning down root cause. Recording two distinct states—such as `impact reduced in R0` and `root cause still open`—keeps the team from prematurely closing remaining work.

## 10. Conclusions Must Trace Back to Evidence

Avoid sweeping conclusions like "confirmed database was the root cause." In this example, connection-acquire waits sit on the application side and multiple mechanisms can drive them up. Stating a cause narrower than the data supports sends follow-up work in the wrong direction.

A sound conclusion might read:

```text
Conclusion updated at 16:20 UTC+07:00

Within checkout-api/prod, route POST /checkout, and window I0, available
data supports that slow requests were delayed during connection acquisition.
Basis: E02, T02, and cross-checked pool metric sources.
H01 is weakened in inspected traces because query execution time did not
increase proportionally; query issues in uninspected requests are not ruled out.

After A01, impact fell in R0 per T04. Evidence is not yet sufficient to
explain why connections became unavailable. Connection release paths,
transactions, and affected-version configs must be audited before declaring root cause.

Limitations: retained traces cover only a fraction of requests; not every
instance was checked; post-action comparison did not control for all load
differences or concurrent changes.
```

For every hypothesis, update its final state rather than deleting ideas that turned out wrong:

| Hypothesis | Final state in current investigation | Remaining work |
|---|---|---|
| H01 — slow queries | Weakened in inspected set | Have not surveyed all query types |
| H02 — connection wait | Supported by current evidence | Mechanism causing connection shortage unknown |
| H03 — mismatched chart scope | Weakened after alignment | Continue standardizing tags on missing records |

Follow-up work should have measurable completion criteria:

| Code | Action | Owner in example | Completion criteria |
|---|---|---|---|
| A02 | Audit acquire/release paths in affected version | Checkout Team | Repro result or evidence ruling out each suspect path |
| A03 | Instrument wait time separately if only combined span exists | App Team | Acquire and query visibly separated in test environment |
| A04 | Investigate missing version tags | Platform Team | Source of omission identified and post-fix check defined |
| A05 | Monitor under representative load post-fix | Checkout Team | Observation window, load, and latency criteria pre-defined |

In a real Notebook, replace illustrative team names with confirmed owners and add realistic due dates. Writing a name into a table does not replace formal assignment under your organization's workflow.

## 11. Preserve Useful Evidence When Data Shifts or Expires

Distinguish re-runnable queries, chart snapshots, and concrete data saved inline. They serve different roles:

| Format | Primary value | Limitations to note |
|---|---|---|
| Graph with live query | Reopen config and analyze further while data lasts | Output depends on retention, permissions, and current query |
| Graph snapshot | Preserves visual observation at a point in time | Does not replace raw data or full query specifics |
| Links to logs/traces | Drill into concrete records | May become inaccessible later |
| Essential excerpts | Keeps text directly supporting reasoning | Must retain context and redact sensitive fields |
| Recorded summary metrics | Readers grasp findings directly in the doc | Requires source, calculation, and scope for verification |

Datadog automatically creates snapshots for graphs using fixed time ranges. Snapshots are static views; still preserve query settings and captions so readers know what the image proves. [Graph snapshots](https://docs.datadoghq.com/notebooks/#graph-snapshots)

Notebooks also support saved log entries. Notebooks Flavored Markdown documentation describes saved logs as snapshots that remain viewable after source logs pass retention. This differs from merely pasting a link to logs. [Saved logs in Notebooks](https://docs.datadoghq.com/notebooks/notebooks_flavored_markdown/)

Never assume every linked log, trace, or dataset in a Notebook persists indefinitely. State what kind of evidence was saved, when it was saved, and which parts still require live source queries. When saving excerpts, keep only fields supporting the argument—such as timestamps, error types, and correlation IDs.

Watch out for copied content containing tokens, connection strings, personal data, or customer payloads. A technical report usually needs only error-relevant fields, not the whole record. If values were redacted or omitted, note so clearly so readers know why full details cannot be reconstructed from the excerpt.

## 12. Collaborate Without Losing the Reasoning Thread

To let multiple people contribute evidence, agree on a lightweight rule: anyone adds timestamped, sourced observations using shared reference codes, while a designated owner updates the summary conclusion. Do not turn every line of notes into an approval gate.

Example of two preserved comments side by side:

```text
15:00 — Investigator A: H01 looks plausible from overview chart E01;
have not checked trace span breakdown yet.

15:15 — Investigator B: After T02, current data leans toward H02.
Earlier assessment from E01 could not separate connection wait from query execution.
```

Recording updates this way shows how understanding evolved. Readers do not have to guess why an earlier hypothesis lost priority or repeat already-tested paths.

Notebook Version History lets you view, restore, or clone prior versions. Previewing a version leaves the shared document untouched; restoring updates the Notebook for everyone and appends a history entry. When you just want to try a different layout from an old version, consider cloning rather than overwriting the team's active doc. [Version History for Notebooks](https://docs.datadoghq.com/notebooks/guide/version_history/)

Before handoff, verify recipients can read the Notebook and open needed sources. Document permissions and underlying data access must be checked separately. Never use an admin account to assume regular readers can open every link.

For readers checking outcomes only, the summary must stand on its own: impact, scope, current conclusion, limitations, and open items. They should not have to rerun a chain of queries just to learn what the team verified.

## 13. Hands-On Exercise: Create a Mini Investigation Record

Use existing data you are permitted to view or a prepared simulated dataset. This exercise does not require inducing errors, modifying production config, or adding load to services.

1. Pick a narrow phenomenon, such as elevated latency on one route during a known window. Record the question, service, environment, timeframe, and timezone.
2. Create a Notebook and add the structure from Section 3. Set initial status to `investigating` or `practicing with simulated data`.
3. Write at least two hypotheses making distinct predictions. For each hypothesis, name one observation that would weaken it.
4. Add one chart as symptom evidence. Record source name, unit, filters, aggregation, window, and limitations.
5. Add one complementary source, such as a set of traces or logs. If unavailable, document the exact missing data and which check could not run.
6. Perform one read-only comparison: by version, by time window, or by request breakdown. Save both selection criteria and result.
7. Write a conclusion citing evidence codes. Separate observed results from interpretation and state one remaining limitation.
8. Add one follow-up item with a real or hypothetical owner and completion criteria. Mark clearly if unassigned.
9. Reopen the Notebook to verify default window, local cell times, and source links. Ask a colleague with appropriate permissions to review if collaboration is enabled.

The deliverable meets the learning goal when another reader can explain: what happened, why each hypothesis was kept or weakened, which data backs the conclusion, and what remains unknown. Do not grade the exercise by chart count or document length.

A complete investigation Notebook is a sourced chain of reasoning: from question to hypothesis, from test to evidence, and onward to results and follow-ups. Keeping those links clear helps teams reuse findings when incidents recur or when revisiting past conclusions.
