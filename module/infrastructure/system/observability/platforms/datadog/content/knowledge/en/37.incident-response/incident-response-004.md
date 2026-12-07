# Attaching graphs, logs, traces, and changes to the timeline

A useful incident timeline lets someone taking over understand what the system exhibited, what the response team knew at each point, and why an action was chosen. Merely attaching many links does not create a clear investigation record.

In Datadog, the timeline records incident activity chronologically. Responder notes can contain graphs, links, or code; incident updates and integration activity also have dedicated cells. [Incident Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

This lesson walks through attaching graphs, logs, traces, and changes to the timeline with enough context to re-read later. The running scenario is `checkout-api` failing during order creation. All numbers, identifiers, and timestamps in the scenario are hypothetical examples; no steps here alter a real system.

## 1. Treat each timeline entry as an evidence-backed statement

A good timeline entry answers five questions:

1. What happened or was observed?
2. When did it happen, and when did the writer learn about it?
3. What scope is affected?
4. Which evidence supports the statement?
5. What remains unconfirmed or needs checking next?

Example lacking context:

> Errors up. Check dashboard.

Usable example:

> 09:07 UTC: In checkout-api/prod/region-a, order-creation error rate rose from ~0.2% to 4.8% in window 09:02–09:07. Request volume remains near baseline. Graph G1 shows numerator, denominator, and rate; cause undetermined.

The second example does not jump to a causal conclusion. It helps others understand the finding and know which evidence to open.

The name G1 in this lesson is a team-chosen reference label. Datadog does not require such an evidence numbering scheme. For small incidents, a clear descriptive title suffices; with multiple investigators, short labels prevent confusion.

## 2. Pick the right role for each evidence type

| Evidence | Main question | Must be accompanied by | Common limitation |
|---|---|---|---|
| Graph | How large is the shift, and roughly when did it start? | Query, filters, window, unit, aggregation | Can hide differences across groups |
| Log | What did the application or component record? | Timestamp, service, error type, related identifiers | One log does not represent all requests |
| Trace | Where did a request travel and spend time? | Trace ID, timestamp, execution path, relevant spans | Describes only observed requests and retained spans |
| Change | What in the system was modified? | Target, environment, before/after values, source | Proximity to symptoms does not prove causation |
| Action note | What did the team do, and why? | Executor, scope, timestamp, outcome | Must separate intent from completed work |

In a real investigation, these types complement each other:

```text
Graph: error rate started increasing.
Log: timeouts appear in the inventory-reservation step.
Trace: most duration sits inside the inventory-api call.
Change: timeout config was adjusted earlier.
Note: team chooses to check what configuration is actually loaded.
```

That sequence is an investigation trail. Do not write it as a conclusion "timeout config caused errors" before confirming when it took effect, its scope, and the mechanism.

## 3. Lock shared context before gathering

If four pieces of evidence come from four different scopes, they can weave a plausible yet wrong story.

In this lesson's scenario, choose initial context:

```text
Learning incident: [TEST] Order creation errors increasing
Service: checkout-api
Environment: prod
Region: region-a
Operation: POST /orders
Window: 2026-11-29 08:50–09:30 UTC
Timeline recording timezone: UTC
Symptom: timeout errors and increased latency
```

Tags and operation names above are examples only. When working with real data, use actual existing names and attributes. In particular, region fields or endpoint names may differ across metrics, logs, and traces.

Every time you switch tools, cross-check again:

- Does service carry the same meaning and naming?
- Is environment still production?
- Is the time range still a fixed window?
- Were endpoint or version filters dropped?
- Did scope accidentally widen from one region to the whole system?

If expanding scope is needed, note the reason on the timeline. For instance: "Expanding to inventory-api because trace T1 shows wait time concentrated in this call." Readers then understand why subsequent evidence belongs to another service.

## 4. Distinguish occurrence time, detection time, and record time

A note created at 09:12 may describe errors starting at 09:03. Seeing only 09:12 can mislead readers about when impact began.

Separate:

| Time | Meaning | Example |
|---|---|---|
| Event or observation time | When the system produced the signal being discussed | Failed request at 09:03:18 |
| Detection time | When the team or tool noticed something notable | On-call saw graph at 09:07 |
| Record time | When info was added to the incident | Note entered at 09:12 |
| Effective time | When a change actually started taking effect | Process loaded config at 09:01 |
| Imprecise range | When event is only known within a span | Schema differed between two collections |

Datadog allows customizing a responder note's timestamp on creation; authors can edit their note's content and timestamp and copy a link to a cell. [Responder notes](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

When backdating a note about the past, keep semantics clear:

```text
Entry timestamp: 09:03 UTC

Content:
Retrospective observation, recorded at 09:12 UTC.
Graph G1 shows errors began rising in the 09:03–09:04 bucket.
Exact first affected request not yet identified.
```

Do not tweak times just to make the story look neat. If only one-minute bucket granularity is known, note that precision. If a record arrives late, ingestion time does not replace event time.

For all comparisons, use one primary timezone with clear labels. `16:03` Vietnam time and `09:03 UTC` are the same instant; leaving both unlabeled easily creates a fake delay.

## 5. Attach graphs that prove a specific point

### 5.1. Prepare the graph before adding

Pick graphs answering concrete questions. For order-creation errors, an initial trio could be:

| Label | Content | What to read |
|---|---|---|
| G1 | Error rate alongside request count | Do errors rise alongside traffic changes? |
| G2 | Latency by endpoint or relevant group | Which requests are slow? |
| G3 | Duration or errors at suspected dependency | Which component holds the wait? |

Before adding, check units and aggregations. An error count chart is not an error rate. Service-wide p95 is not p95 for the order-creation endpoint alone.

If a graph shows only a rate, include denominator details in the note or an accompanying graph. Going from 1 error in 10 requests to 10 errors in 100 requests shares the same rate but means very different affected volume.

### 5.2. Add the graph to the right incident

In a dashboard graph, open the Export menu and select Add to incident to attach to an existing incident. The Declare incident option starts a new incident from the graph; choose according to your task. [Widget graph menus](https://docs.datadoghq.com/dashboards/widgets/configuration/)

After choosing the target incident, open the timeline to confirm the graph landed in the right place. While handling an already-declared incident, accidentally picking declare new scatters evidence across two records.

In the accompanying note, state the finding instead of repeating the widget title:

```text
G1 — Order creation errors rising in region-a

Scope: checkout-api / prod / POST /orders.
Window: 08:50–09:15 UTC; retrospective observation.
Signal: error rate rose from ~0.2% to 4.8%.
Denominator: request volume during error spike stayed near baseline.
Interpretation: symptom confirmed; not yet attributed to a deployment.
```

A graph can be added as its own cell. An explanatory note can sit next to it and reference it by title or cell link without assuming every UI packs all content into one cell.

### 5.3. Watch per-widget time and filters

Dashboards can mix widgets using Global Time with widgets having independent time ranges. The global time selector syncs only widgets using Global Time. [Widget time configuration](https://docs.datadoghq.com/dashboards/widgets/configuration/)

Therefore, before comparing two adjacent graphs, read each graph's actual range. Do not treat side-by-side placement as proof they display the same window.

Similarly, dashboard template filters and in-query conditions can create a narrower scope than a viewer expects. Record filters meaningful to the conclusion rather than writing "see production dashboard."

## 6. Use Clipboard to selectively collect multiple signals

Datadog Clipboard is a personal staging area for graphs and links. You can copy graphs via the Copy menu, open Clipboard with Ctrl/Cmd + Shift + K, add URLs with Add current page, then export selections to a new or existing incident. Clipboard does not automatically copy query text or event JSON; its current limit is 20 signals. [Datadog Clipboard](https://docs.datadoghq.com/dashboards/guide/datadog_clipboard/)

Workflow during an investigation:

1. Lock the window and filters on the graph to keep.
2. Copy graphs meaningful to findings.
3. Add source page links when broader context needs reopening.
4. Select signals to send to the incident.
5. Choose the right target incident and verify on the timeline.
6. Write a note explaining how the signals connect.

Clipboard is temporary staging. The team's shared record still belongs inside the incident or a clearly linked investigation doc.

Do not collect every graph opened. Some graphs only tested filters or ruled out hypotheses. Dumping everything into the timeline forces the next reader to repeat the exact same filtering work.

If a ruled-out check still matters, write a short note on the negative finding: "No CPU rise seen in same scope; deprioritizing CPU saturation hypothesis." That is an investigation finding, different from saving every browsing step.

## 7. Attach logs as both a result set and representative records

An individual log shows details; a result set shows repeating patterns. When possible, attach both roles with clear labels.

### 7.1. Prepare a reproducible query

Initial Log Explorer query example:

```text
service:checkout-api env:prod status:error
```

Reserved attributes such as `service` and `status` do not need an `@` prefix; custom attributes follow separate query rules. Check actual field names before adding conditions for endpoint or exception type. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

Set the investigation's fixed window. Then narrow by observed error, endpoint, or relevant ID. Do not assume all logs share identical attribute names.

Broad queries can mix normal background errors with new errors. Overly narrow queries can miss errors if filtering on a message string that changed across versions. Notes must state the exact conditions used.

### 7.2. Save view links and notable logs

Log Explorer supports Share View to link to the current view. An individual log can also be saved to a notebook via Save to notebook; the readable display stays in the notebook even after original logs expire retention. [Export Logs](https://docs.datadoghq.com/logs/explorer/export/)

Use view links in responder notes and link notable logs where the UI provides them. If using a notebook to preserve logs, link the notebook and identify the cell holding the evidence.

Do not assume copy actions everywhere produce the same data type. In the log side panel, Copy to clipboard copies log JSON; Share Event shares the log along with its view. [Log Side Panel](https://docs.datadoghq.com/logs/explorer/side_panel/)

When adding evidence to a timeline, check whether you hold a URL, JSON, or an image. Pasting a huge JSON block into a note does not create a clickable link back to Log Explorer.

### 7.3. Log note template

```text
L1 — Timeout error pattern during order creation

Representative log timestamp: 09:03:18 UTC.
Recorded in incident: 09:09 UTC.
Search scope: checkout-api / prod, 09:00–09:10 UTC.
Base query: service:checkout-api env:prod status:error
Additional filters: per actual fields verified in Log Explorer.

Observations:
- Multiple entries share timeout group calling inventory-api.
- Representative log contains trace ID for inspecting the linked request.
- Not using log count as total failed service request count.

Evidence:
- Time-locked view link.
- Log link or notebook cell preserving the representative record.
```

One request can emit multiple logs. Retries can generate extra entries. If failed request counts are needed, pick an appropriate counting source and state its definition instead of equating log count with request count.

## 8. Attach traces to explain execution paths

Trace View presents a trace's spans and metadata. The header contains info such as trace ID, start time, and total trace duration; Open Full Page gives a direct URL for reference. Flame Graph helps inspect the execution path and where time was spent. [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

### 8.1. Choose traces with a reason

A selected error trace should fit the question:

- Falls inside the error spike window.
- Belongs to the service, environment, and operation under investigation.
- Exhibits error type or latency matching the symptom.
- Contains enough spans to read the relevant execution segment.

When possible, also pick a successful trace under roughly similar conditions. Two traces do not make a statistical test, yet they illustrate differences worth checking across wider scope.

Do not pick a trace solely because it is the longest and call it a "typical request." State why it was picked: "timeout sample showing call path similar to the observed error group."

### 8.2. Name which span supports the finding

Note template:

```text
T1 — Timeout request waiting on inventory-api

Trace start: 09:03:18 UTC.
Context: checkout-api / prod / POST /orders.
Observed request duration: 5.2s.
Relevant span: inventory-api call, ~4.9s.

Observations:
- Most of the request duration falls inside this call.
- Retries observed along the recorded execution path.
- Not yet determined whether inventory-api is slow processing or waiting on another dependency.

Evidence:
- Full-page trace URL.
- Span identifier or clear description of which span to inspect.
- Link to L1 if matching trace ID is confirmed.
```

Values 5.2s and 4.9s are illustrative. Do not sum all span durations to infer request duration, as spans can run concurrently or nested.

### 8.3. Distinguish missing trace from no error

A log can carry a trace ID whose trace was not ingested or is no longer retained due to sampling. Logs and traces are sampled independently, so a missing link is not necessarily a config bug. [Logs and APM correlation](https://docs.datadoghq.com/logs/explorer/side_panel/)

In that case, record explicitly:

> L1 has a trace ID, but the trace could not be opened within current retention scope. Unable to confirm this request's execution path from APM.

Continue investigating with available sources. Do not rewrite the note to say "request has no trace so there was no error," and do not reconstruct an execution path from guesswork.

## 9. Attach changes with full targets and time semantics

A change note needs enough information to verify what actually changed:

| Component | Scenario example |
|---|---|
| Target | inventory-api |
| Environment | prod |
| Change type | Database timeout configuration |
| Before/after values | 2 seconds → 500 milliseconds |
| Verification source | Config management system or pipeline |
| Action timestamp | 09:00 UTC |
| Effective timestamp | Not yet fully confirmed across all instances |
| Actor or system | Per source record |
| Link | Specific change/event or deployment record |

Change Tracking can surface service and dependency changes in investigation context; click markers to open details. Sources and collection conditions vary by change type. [Change Tracking](https://docs.datadoghq.com/change_tracking/), [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/)

In notes, link the specific change if the source has a stable URL. Links can be added via responder notes instead of assuming every change type has a direct export button to incidents.

Template:

```text
C1 — inventory-api timeout adjustment

Per config source, action recorded at 09:00 UTC.
Declared scope: inventory-api / prod / region-a.
Value: 2 seconds → 500 milliseconds.
Not confirmed when all instances loaded the configuration.

Relations being checked:
- Symptoms began after action timestamp.
- Trace T1 shows wait and retries on inventory-api call.
- Need to verify runtime value and downstream dependency errors.

Current conclusion:
Change is a hypothesis to test, not a confirmed cause.
```

If only periodic collection detection time is visible, note it as such. A detection time does not substitute for action time or effective time.

## 10. Link evidence using only what is confirmed

Between two pieces of evidence, multiple link strengths exist:

| Linking basis | Strength of link | How to state |
|---|---|---|
| Confirmed matching trace ID | Same identified execution | "L1 belongs to trace T1" |
| Same service, endpoint, and window | Same investigation scope | "L1 aligns with error group in G1" |
| Same timeframe, different objects | Clue worth reviewing | "C1 appeared near symptom; impact path unconfirmed" |
| Consistent mechanism and intervention result | Stronger supporting explanation | "Post-revert outcome aligns with timeout hypothesis" |

Do not use the same phrasing for every level. Two records occurring in the same minute do not mean they belong to the same request.

For identifier data, keep exact values from the source. Do not truncate trace IDs in queries or alter numeric formatting without verifying how the system represents them. In note prose, labels like T1 improve readability, while links must point to the exact original evidence.

If two sources share no join key, state correlation by scope:

> In the same service, endpoint, and window, timeout logs rose alongside error rate. Individual logs have not been paired one-to-one with failed requests.

This sentence remains valuable. It tells the next responder what was seen and what is missing without inventing a fake relation.

## 11. Assemble a sample timeline from detection to mitigation

The table below illustrates a record a team can build. The "Recorded" column retains when the team gained the info; "Event time" shows the time described. This is a teaching layout, not mandatory Datadog fields.

| Event time UTC | Recorded UTC | Type | Brief content | Evidence |
|---|---|---|---|---|
| 09:00 | 09:14 | Retrospective change | Config source logs inventory-api timeout change action | C1 |
| 09:03–09:04 | 09:07 | Observation | Order creation errors start rising per graph bucket | G1 |
| 09:06 | 09:07 | Detection | Monitor alerts for group under investigation | Monitor link |
| 09:07 | 09:07 | Coordination | Learning incident declared | Incident record |
| 09:03:18 | 09:09 | Retrospective log | Timeout with request-related identifier | L1 |
| 09:03:18 | 09:11 | Retrospective trace | Request waiting on inventory-api call | T1 |
| 09:15 | 09:15 | Additional check | Confirmed runtime on affected instances uses new value | Matching runtime config evidence |
| 09:16 | 09:16 | Decision | Chose revert per learning-env permissions and runbook | Decision note |
| 09:18 | 09:18 | Action | Revert reported complete in defined scope | Execution record |
| 09:20–09:25 | 09:26 | Outcome | Errors and latency drop while request volume remains comparable | G4 |
| 09:26 | 09:26 | Assessment | Moving to monitor results; detailed mechanism verification remains | Summary note |

The 09:00 change was only discovered at 09:14. Retrospective additions are normal; preserve that trail in the content rather than writing as if the team knew from the start.

Two parallel threads can be illustrated:

```mermaid
flowchart LR
    C[Configuration change] --> S[Symptom in data]
    S --> M[Monitor detects]
    M --> D[Incident declared]
    D --> L[Search logs]
    L --> T[Read traces]
    T --> H[Test hypothesis]
    H --> A[Act per runbook]
    A --> R[Measure outcome]

    C -. Retrospective discovery .-> H
```

Arrows in the diagram show the workflow order of the example. They do not replace proving the mechanism between change and symptom.

## 12. Record decisions and actions so others do not duplicate work

Between "considering revert" and "reverted," many minutes, steps, and people can be involved. The timeline must keep those states distinct.

Decision note template:

```text
09:16 UTC — Mitigation decision

Observations:
G1 confirms rising errors; L1 and T1 both point toward inventory-api.
C1 matched against runtime values on affected instances.

Prioritized hypothesis:
New timeout may increase errors and retries on order creation path.

Planned action:
Revert config within confirmed scope, per authorized runbook.

Executor:
Per incident assignment.

Evaluation plan:
Watch request count, error rate, p95, and dependency errors in same scope.
Not yet considered final root cause.
```

Execution note template:

```text
09:18 UTC — Revert reported complete

Target: inventory-api / prod / region-a in learning scenario.
Post-action value: per execution record.
Verification source: change link and runtime application check.
Next step: observe post-action window; not yet concluding recovery.
```

If an action completed on only part of instances, specify that subset. A broad phrase "rolled back" can mislead someone taking over into thinking the entire fleet returned to its prior state.

If an action fails, keep the failure outcome on the timeline and note next steps. That info is vital so others do not blindly retry the same step unaware of issues.

## 13. Attach post-action graphs to prove outcomes

A completed action does not itself prove impact subsided. Post-action evidence is needed.

Example summary figures across windows:

| Window UTC | Total order requests | Failed requests | Error rate | Illustrative p95 |
|---|---:|---:|---:|---:|
| 08:55–09:00 | 6,000 | 12 | 0.20% | 450 ms |
| 09:02–09:07 | 6,250 | 300 | 4.80% | 4,800 ms |
| 09:20–09:25 | 6,120 | 18 | ~0.29% | 520 ms |

Table values are hypothetical data. Each percentile belongs to its specific window and scope; do not average p95 values to produce an aggregate p95.

From the table, you can write:

> In window 09:20–09:25 UTC, error rate dropped to ~0.29% across 6,120 requests. p95 latency fell to 520 ms. Outcome aligns with mitigation after revert; continuing to monitor to confirm stability.

Do not write "zero errors" when 18 errors remain, or "fully back to baseline" from a single observation window whose numbers still differ from before.

A post-action graph G4 should preserve:

- Same service, environment, and endpoint as G1.
- Window showing both before and after the action.
- Action timestamp clearly explained in the note.
- Request volume to evaluate denominator.
- Consistent error definition and aggregation.

If filters changed between before and after, document the reason and limitation. A service-wide chart before an action and a success-only chart afterward do not form a valid comparison.

## 14. Keep the timeline brief enough to read while preserving depth

The timeline needs the main progression; details can live in linked graphs, traces, notebooks, or source systems.

One way to organize:

| Storage place | Suitable content |
|---|---|
| Timeline | Detections, decisions, actions, and outcomes over time |
| Graph or explorer | Queries and data views needing reopening |
| Trace | Execution path of selected requests |
| Investigation notebook | Longer analysis, multiple samples, or comparisons |
| Change system | Artifacts, diffs, pipelines, and rollout info |

When a note grows too long, split by purpose. For example, the first note gives observations and evidence; the next records hypothesis test results. Avoid splitting solely to create many entries with no added information.

If ten traces look identical, one note can explain the common pattern and link a few representative traces while saving the search query to expand later. No need to add ten separate entries breaking the event flow.

When a hypothesis is ruled out, add why:

```text
09:13 UTC — Deprioritized CPU saturation hypothesis

In same service and window, no CPU rise matching symptoms observed.
T1 concentrates time in dependency calls.
Continuing to check timeout and dependency; not ruling out all resource issues.
```

Negative results have value when they keep the team from re-investigating a direction already checked under the same conditions.

## 15. Understand how evidence is retained by format

A link, an image, and raw data do not have the same usability.

| Format | Preserved | Must not assume |
|---|---|---|
| URL to graph or explorer | Entry point to reopen context | Underlying data lives indefinitely |
| Graph image | Captured visual shape | Can drill down like live data |
| Trace URL | Trace ID and path to open trace | Trace will always retain all spans |
| Log excerpt in notebook | Saved display view | Entire index and all related records were saved |
| Summary note | Observations and interpretation | Automatically replaces detailed data sources |

Per Datadog docs, graph cells remain fully interactive for 24 hours after addition; afterward they turn into static images. Saving graphs via share URLs depends on org settings. Timelines also support adding images. [Graph cells and images](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

Therefore, record meaningful readable info right inside the note: window, filters, notable values, and limits. Do not leave conclusions dependent purely on hover tooltips that won't exist later.

If saving images, keep axis labels, units, legends, and time ranges. A chart showing only plotted lines may look clean yet become unreadable days later.

For notable logs, save-to-notebook features can be used where data policies allow. Keeping a representative record for analysis does not mean exporting an entire service's logs.

Do not alter collection or retention settings solely to make every piece of evidence look neat. If required data is absent, note the gap and propose targeted instrumentation once the question is clear.

## 16. When a link fails to open

There are several different causes:

- Viewer lacks permissions for the source.
- Link points to the wrong site or resource.
- Relative window drifted past the incident time.
- Detailed data expired retention.
- Query relied on filters not preserved in the URL.
- Trace is no longer retained or lacks required span detail.

How to record it depends on what is confirmed:

```text
L1:
Author read the log at 09:09 UTC.
Link currently returns no records under current access scope.
Relevant excerpt preserved in notebook N1.
Undetermined whether due to retention or access permissions.
```

Do not write "logs were deleted" without evidence of deletion. Do not conclude "no event occurred" just because a URL returns no results.

When the next responder has different permissions, descriptive notes become even more important. They explain the finding, while granting access or finding alternative sources follows organizational processes.

Before ending your investigation session, reopen links from the timeline to verify they point to the right target and timeframe. That validates record usability, not a requirement for everyone to reload all data.

## 17. Correct wrong info without erasing the learning path

During an active incident, hypotheses naturally shift. What matters is helping readers distinguish "what the team once thought" from "what the team confirmed."

Suppose a 09:10 note reads:

> Suspect new checkout-api deployment is causing error spike.

Later evidence points to inventory-api timeouts. Add an entry:

```text
09:15 UTC — Hypothesis update

09:10 note was an initial hypothesis.
Now prioritizing inventory-api timeout change due to C1 and T1.
checkout-api deployment not confirmed as cause.
```

If fixing typos or wrong URLs in a note you wrote, keep final text accurate. If correcting a claim meaningful to prior decisions, describe the correction explicitly so newcomers follow how understanding evolved.

Do not rewrite the entire timeline as if the team knew the cause from minute one. Such a record erases info about detection, coordination, and why earlier steps were taken.

Also do not use note timestamps to implicitly adjust customer impact duration. Impact statements, incident status, and retrospective notes can describe different aspects; update each in its proper place when backed by evidence.

## 18. Record minimum data sufficient for the question

Evidence should be detailed enough to investigate without holding unnecessary data.

Information usually valuable:

- Service, env, version, and relevant infrastructure scope.
- Timestamp, window, and measurement unit.
- Error type or suitably sanitized message group.
- Trace ID or technical identifier needed to open the source.
- Link to config or artifact with appropriate access controls.
- Verification results and unconfirmed points.

Information usually unhelpful in a timeout note:

- Access tokens or credentials.
- Full customer request bodies.
- Large payloads unrelated to the error path.
- Copies of all environment variables just to show one timeout setting.
- Many duplicate logs adding no new observations.

If an image or log holds restricted data, use storage and access methods per organizational policy. Do not generate public links just so others can quickly view an internal graph.

Regarding observability cost, prioritize specific questions. Telling two execution paths apart might need a controlled attribute or a context-rich log sample; you do not necessarily need debug logging system-wide or request IDs tagged onto every metric.

A good timeline also highlights which data actually drove decisions. That forms a practical basis for tuning instrumentation post-incident.

## 19. Reusable note templates

Templates below are suggested content conventions, not API schemas.

### Observation template

```text
[Timestamp or range] — [Finding]

Recorded at:
Scope:
Source:
Filters and window:
Observations:
Evidence:
Limitations:
Next step:
```

### Change template

```text
[Timestamp] — [Change on target]

Target and environment:
Before/after state or value:
Action timestamp:
Effective timestamp:
Verification source:
Actor or system:
Relations under check:
Unconfirmed points:
```

### Action and outcome template

```text
[Timestamp] — [Planned / started / completed / failed]

Goal:
Executor:
Scope:
Runbook action:
Verification source:
Actual completion time:
Signals to watch:
Post-action window outcome:
Conclusion limitations:
```

Filling every line on every note is not mandatory. Pick lines helping the next person understand the statement. A simple trace-link entry can stay brief; a decision spanning services needs more context.

## 20. Mistakes that make timelines hard to use

| Mistake | Consequence | How to improve |
|---|---|---|
| Pasting bare URLs without description | Readers must open every link to understand | Write one sentence on what the link proves |
| Using "last 15 minutes" for historical records | Window shifts on reopen | Lock absolute time and write it in the note |
| Attaching a graph from a different region than logs | Mismatched scope | Keep service, env, and group consistent |
| Recording total log lines as failed requests | Wrong counting unit | Name source and metric definition |
| Using the longest trace as service representative | Exaggerates one sample | Note why chosen and cross-check aggregate metrics |
| Treating a nearby change as certain cause | Misses concurrent changes | State hypothesis and distinguishing evidence |
| Writing "handled" when only just assigned | Others misread status | Separate planned, started, and completed |
| Images lacking time axis or units | Hard to interpret later | Keep legends, filters, and windows |
| Backdating without stating discovery time | Distorts timeline of awareness | State both event time and record time |
| Saving many duplicate entries | Buries key decisions | Pick representative samples and link long analysis |

A readable timeline need not be minimally short. It needs enough structure so readers follow events without guessing what is observation versus interpretation.

## 21. Practice building a handoff-ready timeline

Perform in a permitted learning environment. If a real Datadog incident is needed to practice UI actions, name it clearly with a TEST label per team convention so observers do not mistake it for a production outage. Datadog's getting-started docs also use a TEST incident for walkthroughs. [Getting Started with Incident Management](https://docs.datadoghq.com/getting_started/incident_management/)

### Step 1: Define scope

Choose a service with available metrics, logs, and traces. Note environment, one specific operation, and a fixed window. Note any missing sources rather than assuming complete data.

### Step 2: Pick one graph and one finding

Attach the graph to the target incident using the appropriate action. Write a note containing observed values, unit, window, and denominator if discussing a rate.

You do not need to trigger a real outage for this step. Use a known past fluctuation or test dataset.

### Step 3: Attach a log and search view

Select a relevant entry, preserve the view link, and describe filters. If saving a log in a notebook, note clearly it is a representative record, not the full dataset.

### Step 4: Attach a trace

Open the trace in full-page mode, add the link, and note which span supports the observation. If no trace is found, note the limitation instead of fabricating links.

### Step 5: Attach a change

Choose a change with a verified source. Record target, environment, action time, and effective time if known. If the change only sits near the symptom, state explicitly it is an investigation candidate.

### Step 6: Add a synthesis note

Separate three parts:

```text
Observed:
What the data directly shows.

Hypothesizing:
Explanations to test.

Next steps:
Permitted check or action, with how outcomes are measured.
```

### Step 7: Test reading as an incoming responder

From the timeline, reopen evidence and confirm matching targets, filters, and times. Check whether notes make findings understandable even before opening links.

The exercise deliverable should contain at least one graph, one log source, one trace or explicit note on missing trace, one sourced change, and one synthesis note. Quality lies in linkage and evidence clarity, not entry count.

## 22. Hand off using a timeline anchor

Before handing off ownership, add a short summary entry:

```text
Handoff at 09:30 UTC

Scope:
checkout-api / prod / region-a / order creation.

Observed status:
G4 shows error rate dropped in the post-action window,
request volume remains comparable; continuing to monitor.

Key evidence:
G1: pre-action symptom.
L1 and T1: timeouts and execution path involving inventory-api.
C1: cross-checked config change.
G4: post-revert outcome.

Unconfirmed:
Retry mechanism and exact impact of new timeout.
Not concluded as final root cause.

Next work:
Monitor with same filters; verify mechanism with dependency owner.
Re-entry points:
Links to timeline cells and investigation notebook.
```

This anchor tells the incoming person where to start while preserving original evidence in proper sequence. The recipient can read from detection to decision, verify outcomes, and continue unfinished threads.

When graphs, logs, traces, and changes are attached with explicit times, scope, and clear interpretation, the timeline becomes the team's shared working record. It preserves both data and decision rationale—enough to continue investigating during response and analyze afterward.