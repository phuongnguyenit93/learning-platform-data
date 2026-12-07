# Coordinating investigations and recording evidence-backed timestamps

A useful timeline must show readers what happened, how the team knew it, and what actions were decided at that moment. A chronological list of chat messages is insufficient without data scope, evidence sources, or a distinction between facts and hypotheses.

In Datadog Incident Management, the timeline records incident activities and updates chronologically. Responders can add notes, graphs, and links to preserve investigation findings alongside automatically recorded status changes. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

This lesson uses an illustrative scenario: `checkout-api`, `env:prod`, region A experiences rising latency and failed order submissions. Evidence names, times, and numbers below are created for learning coordination, not describing an active outage.

## 1. Establish a shared investigation context

When multiple people open Datadog simultaneously, they can unknowingly inspect different datasets. One checks production APM while another opens staging logs; a dashboard shows the last 30 minutes while a chosen trace is from an hour earlier. Putting those findings into the same timeline without scope lets the team stitch together a false story.

Before splitting into branches, record a brief status block:

```text
Incident: <ID and URL>
Service under investigation: checkout-api
Environment: prod
Confirmed scope: region A, order submission journey
Initial window to inspect: 08:45–09:15, UTC+07:00
Known impact: <current facts>
Unknowns: <missing scope, cause, or impact degree>
IC and synthesis lead: <owner>
```

This is a content template, not an API payload or mandatory fields on a Datadog account. When scope shifts, update the shared status and log the change timestamp so investigators know to widen or narrow queries.

### Split branches by questions with deliverables

| Investigation branch | Question | Deliverable returned to shared context |
|---|---|---|
| Metrics and APM | Which service, endpoint, version, or region degraded? | Graph with query/scope, denominator, and time window |
| Logs and traces | Where do errors or waits occur in a concrete execution? | Related records, correlation IDs, and representativeness limits |
| Dependency/infrastructure | What pressure or anomaly could explain the behavior? | Data for the exact component with before/after trend |
| Changes | Which deployment, config, or event aligns near degradation? | Timestamp from change source and version truly serving traffic |
| User impact | Which outcomes are failing or slow, and is it ongoing? | Measurement or report with timestamp, audience, and verification method |

Assign each branch one primary owner and agree on a check-in time. A branch may have helpers, yet who reports back must stay clear. You do not need all branches finished before mitigating if sufficient grounds and operational processes allow.

## 2. Separate facts, hypotheses, decisions, and outcomes

Each entry type plays a different role:

| Entry type | Example | Accompanying evidence or context |
|---|---|---|
| Observation | Checkout region A error rate rose during 09:00–09:05 | Query, total requests, error count, time range, and graph |
| Hypothesis | New deployment may increase pool wait time | Supporting facts, what needs checking, and owner |
| Decision | Select a mitigation per runbook | Reason, scope, executor, and verification criteria |
| Action | Started applying mitigation at 09:15 | Who acts, what changes, which target, and execution result |
| Verification | After 09:20, healthy rate recovered in defined measurement set | Post-action window, denominator, and user-facing evidence |
| Assessment update | New traces do not support initial hypothesis within checked scope | New data and which part of the conclusion changed |

A note saying "09:05: deployment caused errors" merges a timing observation with a causal conclusion without showing proof. Write more precisely:

```text
[Observation] APM shows new version received requests before error spike.
[Hypothesis] Code or config changes shipped with the version may be related.
[Next step] Compare the same endpoint and traffic group across both versions.
```

Temporal proximity is grounds to investigate, not automatic proof of causation. If both old and new versions degrade simultaneously after a downstream change, revise the hypothesis instead of sticking to "we just deployed so it must be the deploy."

### Conclusions must preserve data limits

A trace can prove one request waited on a step, yet cannot prove every request hit the same issue. A timeout log indicates a condition occurred at that source; it does not itself prove the root fault sits in the caller, network, or target service.

Record the observed set, sampling method, and unseen portions. "No type X errors found in this query" differs from "error X does not exist." When queries, retention, or sampling bound scope, put those limits in the note so other branches read the claim accurately.

## 3. Use timestamps with sources and timezones

During investigation, at least three kinds of timestamps must stay distinct:

| Timestamp | Meaning | Usage |
|---|---|---|
| Event time | When the source reports the event occurred | Sequence events when source clocks are trustworthy |
| Ingestion/display time | When data reached collection or appeared in tools | Understand telemetry lag; do not replace occurrence time |
| Observation/record time | When a responder spotted it or wrote the note | Know what the team knew and decided at that moment |

For example, an error has source timestamp 09:02, the responder finds it at 09:09, and the note is written at 09:10. Writing only "09:10: errors started" confuses when the team learned about it with when it happened.

A complete entry might look like:

```text
Source event: 2026-11-29T09:02:00+07:00
Responder observed: 2026-11-29T09:09:00+07:00
Note added: 2026-11-29T09:10:00+07:00
Source: <URL or record ID>
Interpretation: Error present in source at 09:02; not yet confirmed as the first occurrence.
```

Use timestamps with offsets or state the table's shared timezone explicitly. `2026-11-29T09:02:00+07:00` and `2026-11-29T02:02:00Z` denote the same instant. An isolated "09:02" string is easily misread across timezones or when reviewed on another day.

### Do not invent precision beyond the data

If a chart only shows the first one-minute bucket rising, write "anomaly appeared in this bucket or window" rather than claiming exact start seconds. If source clocks skew, note uncertainty and seek correlated data before ordering two close events strictly.

Estimated ranges can be used when needed, citing bases such as user reports or metric buckets. Update milestones as better evidence arrives while keeping the adjustment reason so readers do not mistake an early estimate for exact data available upfront.

## 4. Record into Datadog's timeline by the right entry type

Open the incident under investigation and select **Timeline**. Read existing entries before adding notes, especially status updates, severity, impact, and actions already logged. Datadog distinguishes responder notes from incident updates, integrations, tasks, and notifications on the timeline. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

When adding notes, state a development or finding clearly enough for others to use:

```text
[Observation E01] checkout-api/prod/region A error rate rose during 09:00–09:05.
Scope: same endpoint and eligible request set per attached query.
Evidence: <graph URL>, <query or measurement description>, <relevant counts>.
Unknown: exact start second; impact outside region A unconfirmed.
Investigator: Linh. Next step: compare versions and traces.
```

`E01` is an example evidence convention, not a required field or Datadog-generated ID. Teams can use another convention as long as readers can trace claims back to exact sources.

Responder notes allow choosing a timestamp at creation to log earlier events; authors can edit note content or timestamps later. When backfilling late findings, state both when it happened and when the team found the evidence inside the body. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

### Adjust milestones with evidence while preserving reasoning history

Suppose impact was initially estimated at 09:05 because the monitor alerted then. Later, bad requests are found starting at 09:01. Add the new evidence, state which milestone changed, and note uncertainties. Do not rewrite every old note into a story implying the team knew 09:01 from the start.

Product-generated property-update entries mean something different from a responder note backdated to an earlier event. When reviewing, check content type and source rather than treating every timeline timestamp as the same event kind.

Incident `declared`, `detected`, and `resolved` milestones also have analytics definitions. They do not automatically equal when users first experienced impact; read impact fields and declaration sources separately. [Analytics and Reporting](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/)

### Gather graphs and links via Clipboard

Datadog Clipboard gathers graphs and links and exports them to incidents. Personal Clipboard does not automatically copy query text or event JSON, so keep written context alongside whenever that data matters. [Datadog Clipboard](https://docs.datadoghq.com/dashboards/guide/datadog_clipboard/)

When using Clipboard or graph actions:

1. Select the right service/env and time range at the source.
2. Verify units, grouping, and aggregation on the graph.
3. Add the relevant graph or link to the right incident.
4. Inspect the added cell and add a sentence stating what conclusion it supports.
5. Verify teammates can open the source to continue investigating.

A graph alone rarely explains why it matters. Write an appropriately scoped takeaway right beside it—for instance "only region A shows rising errors in counted requests" instead of "see graph."

If working via integrated Slack, check which sync mode your organization enabled: mirroring every message versus selectively pushing messages to the timeline behave differently. Do not assume everything typed in chat is saved into the incident record. [Integrate Slack with Datadog Incident Management](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/integrations/slack/)

## 5. Keep a re-readable evidence package

A dynamic URL or screenshot without a query can lack context when reopened later. For key evidence, preserve enough details to explain and re-verify:

| Component | What to record |
|---|---|
| Source identifier | Monitor ID/group, graph URL, log/trace ID, or change record |
| Scope | Service, env, region, resource, version, and key filters |
| Time range | Absolute start/end timestamps, timezone, and observation time |
| Measurement | Metric/query, unit, aggregation, rollup, numerator/denominator if rate |
| Observed result | Specific values or behaviors, with counts when needed |
| Limits | Sampling, missing data, delayed ingestion, or estimation bounds |
| Supported conclusion | What is confirmed and what lacks grounds |

A content format you can use:

```yaml
evidence_id: E01
kind: metric_observation
scope:
  service: checkout-api
  env: prod
  region: region-a
time_range:
  from: "2026-11-29T09:00:00+07:00"
  to: "2026-11-29T09:05:00+07:00"
observed_at: "2026-11-29T09:08:00+07:00"
source: "<graph or record URL>"
query_and_aggregation: "<actual query and aggregation>"
finding: "<observed phenomenon and figures>"
limits: "<data source limits>"
next_check: "<what needs checking next>"
```

This template only organizes notes; it is not an Agent config, incident schema, or API payload. For small notes, a few plain text lines work if essential context remains.

### Live links and saved images serve different roles

Explorer links let others keep filtering, fetch more data, and test hypotheses. Saved images preserve how data rendered at a moment in time. Images do not preserve underlying raw data; links can stop returning data once retention expires.

Datadog currently documents that graph cells remain fully interactive for 24 hours after addition, then turn into static images preserving the rendered view. Do not treat that mechanism as preserving all underlying logs or traces. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

Select enough evidence for the claim. A few explained representative traces beat dozens of uncategorized links. Keep needed correlation identifiers while including only content suitable for participants; do not paste raw transaction payloads if irrelevant to the recorded conclusion.

## 6. Read metrics, logs, and traces at their true resolution

### Metrics: preserve aggregation and denominators

Aggregated charts can smooth brief spikes or merge multiple sources onto one line. Datadog applies time rollups; display settings and time range change effective resolution. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

When a timeline says "error rate spiked," include the request set and calculation window. 10 errors out of 20 requests differs from 10 errors out of 100,000 requests. When saying "spike began at 09:00," check whether that is a bucket label, a sampled point, or an individual event timestamp.

The same graph viewed over 30 minutes versus 30 days aggregates differently. When using it as evidence, lock fixed bounds and sufficient resolution for the claim; do not infer second-by-second progression from coarse buckets.

### Logs: verify which timestamp is used

Datadog may fall back to ingestion time if timestamps inside log content are not mapped into the date field properly. Timestamps are stored in UTC and displayed in the user's timezone. Therefore check parsing, date mapping, and timezone when log ordering looks off. [Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/)

If broken date parsing is discovered mid-investigation, record that limit on existing data. Fixing a pipeline affects newly ingested logs only; it does not retroactively fix historical records. [Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/)

### Traces: link records without overstating coverage

Trace/span IDs alongside service, env, and version connect logs to observed requests. Logs and traces can be sampled independently; a log having a trace ID does not guarantee that trace was ingested or retained to open. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

When a trace shows a 2.4-second wait in one step, note which execution, endpoint, version, and timestamp it is. Use metrics or an appropriate observation set to assess scale. Do not treat trace counts after an arbitrary filter as service-wide request denominators without understanding data sources and coverage.

## 7. Track hypotheses so branches do not duplicate effort

Hypotheses need an assignee, expected data, and explicit status. They should not exist only as a spoken sentence everyone remembers differently.

| Illustrative hypothesis | Facts prompting review | Next check | Primary |
|---|---|---|---|
| H1: slow database queries | Requests wait on data access branch | Compare query latency, errors, and DB resources in same timeframe | Phuc |
| H2: pool limit stalls requests | Traces show wait before query execution | Check pool wait/usage for exact workload and related changes | Linh |
| H3: new version behaves differently | New version started taking traffic near degradation | Compare same endpoint and traffic group across old/new versions | Minh |

Record status by evidence strength: testing, supported within specific scope, insufficient data, or unsupported by performed checks. Avoid saying "ruled out database" just because DB CPU is low: CPU is one indicator and does not negate every way a database can affect requests.

When a branch finishes, report negative findings and limits too. Example:

```text
H1 — update 09:12 UTC+07:00:
Query latency of checked queries did not increase during 09:00–09:10.
Source E05: <graph/query URL>, scope <relevant database and workload>.
Limits: did not cover all queries; does not prove entire database is healthy.
Recommendation: prioritize pre-query wait per trace branch's E04.
```

Such a finding lets the IC shift priorities on solid footing without hiding unknowns. If two branches conflict, first compare service/env, time range, units, and data sources rather than letting seniority settle the conclusion.

### Shared updates should be brief yet qualified

At each synthesis checkpoint, five lines work well:

```text
Impact: <confirmed and unclear parts>.
New evidence: <E-ID and scoped conclusion>.
Hypothesis: <prioritized test, not root cause>.
Actions: <who is doing what, verification check-in>.
Decision/help needed: <what blocks the next step>.
```

Query details can live in linked notes or resources. The synthesizer does not need to re-read every log, yet must keep a clear path from every claim back to evidence.

## 8. Record interventions and outcomes as two separate milestones

"Rolled back" or "updated config" describes an action. It does not prove users recovered. Separate when it started, when execution finished, and when data sufficed to judge results.

Before intervening, the responder records:

- Goal and hypothesis the action addresses.
- Target service/env, workload, or affected group.
- Executor, authority scope, and relevant runbook.
- Pre-change value or state kept for comparison.
- Verification signals and conditions requiring review or rollback.

After intervening, record execution outcome and observed data, including failed or ineffective attempts. Do not record only successful actions; an action that failed to reduce impact is vital info for newcomers.

A two-note example:

```text
[Action A01]
09:15:00+07:00 — Minh starts step per runbook <URL>.
Scope: checkout-api/prod/region A, workload <identifier>.
Goal: reduce wait time observed in E04/E06.
09:17:00+07:00 — execution system reports complete; impact end unconfirmed.
Source: <change record or execution output>.
```

```text
[Verification A01]
Observed at 09:22+07:00, data 09:18–09:22.
E07: <metric and denominator>, wait time fell within measured scope.
E08: <user outcome check>, queued backlog still draining.
Conclusion: improved after action; full impact end not yet confirmed.
Next: <owner continuing verification and review time>.
```

Templates are recording text, not execution commands. In practice, production changes still follow organizational permissions and workflows.

### Preserve explainability during concurrent changes

If multiple interventions touch the same component simultaneously, log each action and timestamp. When effects cannot be separated, write "improved after this group of changes" instead of crediting one step with all gains.

Read-only investigation branches can run concurrently. Interventions that can interact must be coordinated by the coordinator and technical lead. The timeline must reflect true state, including still-active temporary changes, so the next shift does not accidentally repeat or revert an unassessed piece.

## 9. Example timeline with explicit sources and limits

All short times below belong to **2026-11-29, UTC+07:00**. E-IDs are illustrative evidence codes; in practice each links to real inspected resources.

| Event time | Record time | Type | Content and evidence |
|---|---|---|---|
| 09:00–09:01 | 09:08 | Observation | E01: first metric bucket with elevated error rate in checkout/prod/region A; exact start second unknown |
| 09:02 | Auto-logged by monitor | Signal | E02: monitor/group transitioned state; detection timestamp per monitor condition |
| 09:06 | 09:06 | Process | Incident declared; scope outside region A unconfirmed |
| 09:01:42 | 09:10 | Request observation | E04: trace of one order submission waiting pre-query; not extrapolated to all traffic |
| 09:00–09:10 | 09:12 | Hypothesis check | E05: inspected queries showed no matching latency rise; query subset limits stated |
| 09:14 | 09:14 | Decision | Prioritize wait-reduction step on current facts; H2 stays an open hypothesis |
| 09:15–09:17 | 09:17 | Action | A01 executed and reported complete; change source linked |
| 09:18 | Auto-logged by monitor | Signal | Monitor recovers; not used as user impact end time |
| 09:18–09:22 | 09:22 | Verification | E07/E08 show metrics improved; backlog may still affect users |
| 09:24 | 09:25 | Confirmation | User check and backlog support recovery in defined scope; verification method logged |

The table preserves two orders: system events and when the team gained knowledge. Trace 09:01:42 found at 09:10 shows the issue existed before declaration, yet cannot be written as if the team spotted this wait branch at 09:01:42.

09:24 is the confirmed recovery point under the example's method. If data only bounds a recovery range, record the range and reporting convention. Do not invent second-level precision just to make the table look tidy.

### From timeline to next decisions

After the table, readers must see clearly:

- Which impact is confirmed and by which measurements.
- Actions taken, outcomes, and active temporary changes.
- Open hypotheses, who continues checking, and missing data.
- What incident status updates mean versus monitor milestones.

If something is unknown, state it directly in current status and assign the next check. An honest timeline with marked gaps beats a smooth story patched with guesses.

## 10. Update evidence without losing decision history

Investigations often uncover late-arriving data or timestamps needing correction. Add new knowledge while keeping why the team decided earlier steps.

Adjustment note template:

```text
[Milestone adjustment — logged at 10:05 UTC+07:00]
Prior assessment: first known sign was bucket 09:00–09:01 from E01.
New evidence E09: <source and scope>, found earlier unhealthy activity.
Adjustment: <new time or range>, confidence <determination method>.
Undetermined: whether this is the earliest occurrence across the whole population.
Reporting impact: <fields or calculations to revisit>.
```

Do not rewrite old content in hindsight if that hides decision context. Link the new note to the old entry and state what changed. When fixing simple typos in notes, retain enough clarity so readers know it was a record fix rather than a new system event.

Datadog provides timestamp overrides on certain incident milestones for analytics when enabled by the organization. Overrides can alter calculated metrics without rewriting auto-logged timeline history; distinguish them from editing a responder note timestamp or updating impact. [Analytics and Reporting](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/)

Reporting metrics must rest on meaningful, evidence-backed milestones. Do not shift declaration time into impact start time just to shorten or lengthen duration. When estimating, document the basis and keep rules consistent.

### Maintain an evidence index for multi-branch incidents

For long incidents, an index table keeps newcomers from opening every note:

| Example code | Data type | What it should point to |
|---|---|---|
| E01 | Metrics | Error rate, request count, scope, and first anomalous bucket |
| E02 | Monitor event | Monitor/group and state transition timestamp |
| E04 | Trace | Order submission waiting pre-query, endpoint/version, timestamp |
| E05 | Database metrics | Checked query set with scope and limits |
| E06 | Pool/workload metrics | Wait or usage facts for the exact relevant workload |
| E07 | Post-action metrics | Dataset showing improvement and denominator |
| E08 | User outcome check | Verification method and remaining backlog |
| A01 | Intervention record | Executor, target, time, before/after values, outcome |

An index does not replace the timeline or create new facts. It quickly connects claims to sources. Perfect sequential numbering or forcing every chat line into a formal evidence item is unnecessary; choose a convention usable under incident pressure.

## 11. Avoid entries that lead readers to wrong conclusions

| Wording | What is missing | More verifiable phrasing |
|---|---|---|
| "09:05: system broken" | Which system, what impact, and where did time come from? | State service/env, symptom, source, and timestamp or window |
| "Caused by deployment" | Correlation treated as causation | State observed change, hypothesis, and comparison check |
| "Database is fine" | Scope claimed broader than data | State which metric/query did not rise in which scope |
| "Fixed" | Confuses completed action with user recovery | Log action, execution outcome, and separate verification |
| "No logs so no errors" | Could be missing collection, retention, or wrong query | State not seen in checked source/scope and state limits |
| Keeping only a "last 15 minutes" URL | Reopening shows a different window | Keep absolute time range and measurement context |
| Keeping only a graph screenshot | Hard to know query, unit, and grouping | Add description, source link, and scope |
| Editing old timestamps without reason | Erases what the team knew at decision time | Log adjustment, new source, and changed conclusion |

Recorded details need not be long. A few lines stating scope, time, source, and calibrated conclusion can suffice. What matters is that readers do not guess where a number came from or have to ask the author before continuing.

## 12. Hand off investigation status and open milestones

Before shift change or IC transfer, summarize the currently active findings. The timeline keeps history; the status brief tells the recipient what to do next.

```text
Incident and current scope: <ID, service/env, region/journey>.
Impact: <confirmed, unknowns, current measurements>.
Key evidence: <E-IDs and scoped conclusions>.
Open hypotheses: <who checks, missing data>.
Interventions executed: <A-IDs, timestamps, outcomes, temporary changes>.
Recovery checks: <sources, windows, remaining pending items>.
Uncertain milestones: <estimates, clock skew, late data>.
Next steps: <primary owner, deliverable, check-in time>.
```

The recipient cross-checks this brief against the timeline and primary sources, especially unverified actions. If an investigation stopped due to missing data, record why so successors do not assume that branch was ruled out.

Discovered gaps—such as logs missing source timestamps, metrics lacking region tags, or traces hard to link to requests—can become owned improvement items. During response, keep those limits explicit in conclusions; afterward, add instrumentation so future investigations have better evidence.

An investigation record becomes reusable when others can reconstruct events, understand decision bases, and see what stays uncertain. Good coordination keeps all branches feeding the same scope and decision cadence; timeline quality rests on linking every milestone back to evidence and real outcomes.