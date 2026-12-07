# Distinguishing Monitoring, Observability, and Incident Investigation Workflows

An alert saying "API latency high" indicates the system needs attention. It does not yet answer which customers are affected by the latency, which component caused it, or what action can restore the service. That is the transition from detecting an abnormal condition to investigating the system's actual behavior.

In the Datadog module, monitoring and observability both serve data-driven operations. Metrics help identify scope and trends; logs describe events; APM traces show instrumented operations; dashboards and alerts bring data to responders. This lesson focuses on using those capabilities within a reasoned investigation workflow.

## 1. Learning objectives

After this lesson, you can:

- Distinguish the roles of monitoring and observability using concrete operational questions.
- Describe the relationship between alerting, investigation, mitigation, and recovery verification.
- Turn an initial observation into a testable hypothesis.
- Choose appropriate metrics, logs, and traces for each investigative question.
- Avoid concluding causation solely from time coincidence or a single data sample.
- Document evidence and data gaps to improve observability.

You only need a basic understanding of requests, services, and response times. Timestamps, figures, and thresholds in this article are illustrative examples, not recommended configurations for every system.

## 2. What does monitoring track?

Monitoring is the activity of collecting and evaluating signals to track system state against predefined conditions. Those conditions can be based on static thresholds, trends, baselines, or other logic suited to the service.

For example:

- The API error rate exceeds what the operations team accepts.
- A queue's job backlog grows continuously.
- Request processing time exceeds the target for a sufficiently long period.
- A component stops sending expected heartbeats.

Monitoring helps answer questions such as "is this condition currently occurring?" or "how is the state changing?". A monitor in Datadog is a mechanism that evaluates conditions over available data. Dashboards display data for humans to track and compare.

Not every chart needs an alert. Notifications requiring human response should only be sent when there is a clear action and an appropriate priority. A fluctuation useful for trend analysis does not necessarily need to wake an on-call responder.

### Symptom monitoring and component monitoring

Two starting points can be distinguished:

| Starting point | Example | Value | Limitation |
| --- | --- | --- | --- |
| User experience or service outcome | Users wait too long for checkout | Reflects impact that needs handling | Does not yet point to the component causing the problem |
| Component state | Connection pool near exhaustion | Helps detect risks and guide investigation | Not enough to confirm customers are currently affected |

A sound monitoring program usually needs both. User-facing signals determine urgency; component signals help understand limits and processing paths.

## 3. How does observability enable deeper questioning?

Observability is the ability to infer a system's internal state and behavior from the data it emits. In operational practice, this capability enables asking new questions when an incident occurs, rather than only watching pre-designed conditions.

After a latency alert, an investigator may ask:

- Is it slow on every route or only `POST /orders`?
- Is only production affected, or is staging affected too?
- Does the new version have a higher rate of slow requests than the old version?
- Did time increase in application processing, downstream service calls, or resource waiting?
- What common characteristics do slow requests share in the collected data?

The ability to answer depends on instrumentation, data structure, tags, timestamp quality, collection policies, and retention. Having many logs or many dashboards does not automatically guarantee these questions can be answered.

### Comparing the two concepts

| Aspect | Monitoring | Observability |
| --- | --- | --- |
| Practical focus | Tracking state and evaluating conditions | Understanding behavior, slicing scope, and testing hypotheses |
| Common questions | Is a condition needing attention occurring? | Why is this behavior appearing and what should be checked next? |
| Starting point | A known signal or rule | An investigative question, possibly unanticipated |
| Useful outcome | Timely detection and notification | Evidence to narrow down causes and choose actions |
| Quality prerequisites | Appropriate signals, sound evaluation logic, useful notifications | Contextualized, correlatable, and sufficiently detailed data |

This is a distinction of purpose, not a rigid boundary between products or teams. The same latency chart can be used for daily tracking and for testing a hypothesis during an incident.

## 4. Three layers to separate in incident reasoning

Investigators often make mistakes when mixing symptoms, mechanisms, and causes into a single sentence. Separating the three layers makes clear what has actually been proven.

### Symptom

An observable manifestation, such as P95 latency rising, checkout success rate dropping, or queue backlog growing rapidly. A symptom can tie directly to user impact.

### Mechanism causing slowness or errors

How the system arrives at that outcome, such as requests waiting for connections, a call timing out and retrying, or workers processing slower than the incoming rate.

### Triggering or contributing conditions

Changes or states that lead to the mechanism above, such as reduced pool settings, a new query holding connections longer, traffic shifts, or throttling at a downstream dependency.

For example:

```text
Symptom:
Order creation API P95 rises from 400 ms to 2,000 ms.

Mechanism under consideration:
Requests must wait to acquire a database connection.

Triggering condition under consideration:
The new version holds connections longer due to adding an operation inside the transaction.
```

Both the mechanism and the triggering condition in the example require evidence. A rising P95 chart alone does not prove the other two statements.

In complex systems there can be multiple contributing factors. Searching for "a single root cause" sometimes overlooks conditions such as missing retry limits, missing alerts, or missing configuration checks.

## 5. Iterative incident investigation workflow

The following workflow can serve as a starting point:

```mermaid
flowchart TD
    A[Receive signal] --> B[Confirm impact and scope]
    B --> C[Prioritize impact mitigation]
    C --> D[Formulate hypothesis]
    D --> E[Gather and cross-check evidence]
    E --> F{Does evidence support it?}
    F -->|Insufficient or refuted| D
    F -->|Sufficient for appropriate action| G[Execute action per procedure]
    G --> H[Verify outcome]
    H -->|Not recovered| B
    H -->|Recovered| I[Document and improve]
```

The steps do not have to run strictly sequentially. During a severe incident, one group can mitigate impact while another continues testing hypotheses. Every action modifying the system must still follow organizational permissions and procedures.

### Step 1: receive and validate the signal

Record the initial alert or report:

- Service and environment mentioned.
- Detection time and interval showing abnormal signs.
- Which condition triggered the alert.
- Accompanying dashboard, query, or initial data.

Verify whether the signal truly reflects the system serving users. A dashboard filtering the wrong environment, a metric whose unit changed, or a stopped collection pipeline can lead to wrong conclusions.

Do not wait until the full cause is known before acknowledging an incident. The goal of this step is to confirm there is an issue to handle and identify what remains unknown.

### Step 2: determine impact and scope

Prioritize questions about service outcomes:

- Who is affected and which operations are affected?
- Is it failing completely, running slower, or degraded in only part of the functionality?
- When did it start, and is it still ongoing?
- Is the impact system-wide or confined to a subset?

Then slice by dimensions with reliable data: `env`, `service`, `version`, region, route, or instance group. Do not slice arbitrarily finely to the point where each group has too few samples for comparison.

Accurate scope helps avoid overly broad actions. If only one version is having issues, version-scoped data can be more useful than an aggregate chart for the entire service.

### Step 3: consider early impact mitigation

The immediate goal of incident response is to reduce user impact. Depending on context, the operations team may consider rolling back, shifting traffic, disabling a feature, throttling lower-priority work, or actions documented in the runbook.

Before acting, know:

- What evidence suggests this action is likely to help?
- What is the scope of the change and who is authorized to execute it?
- What new impacts could it introduce?
- What signs indicate the action succeeded or needs to be stopped?

Do not treat scaling up resources or restarting as an automatic reflex. They are only appropriate when justified with corresponding impact assessment.

### Step 4: formulate a testable hypothesis

A good hypothesis includes a claim, predictions, and the data to inspect.

```text
Claim:
Version 2.4.0 increases database connection wait time.

If true, expect to see:
- Requests on version 2.4.0 have higher latency than an appropriate comparison group.
- Signals of connection waiting or pool pressure appear in the same time window.
- Properly instrumented traces show increased waiting duration.

Data that could refute or weaken the hypothesis:
- The old version is equally slow under the same conditions.
- There is no pool pressure while latency lies in a different operation.
```

Avoid overly broad hypotheses like "Datadog has an issue" or "the database is slow." Those statements do not specify what to check or what result would change the assessment.

### Step 5: choose signals by question

| Question being tested | Signal to start with | Additional cross-checks needed |
| --- | --- | --- |
| What is the error level and trend? | Error and traffic metrics | Error definition, units, denominator, time range |
| Which step concentrates latency? | APM traces with relevant operations | Sample representativeness, uninstrumented gaps, aggregated data |
| What events did the application log? | Structured logs | Timestamp, service, version, related request or trace |
| Are resources involved? | Infrastructure and component metrics | Individual instances, resource limits, application operations |
| Does it coincide with a change? | Deployment markers and version-scoped data | Simultaneous changes in traffic, dependencies, and configuration |

You do not need to open every data type for every hypothesis. Pick data capable of distinguishing between competing explanations.

### Step 6: cross-check and update the assessment

For each piece of evidence, note explicitly what it shows and what it does not yet show. A timeout log proves the application recorded a timeout at one point; it does not on its own pinpoint which downstream component caused the slowness.

If evidence conflicts, check scope before seeking complex explanations. A metric might cover all of production while the selected trace belongs to staging or a different route.

When data is insufficient, document the limitation: missing spans for wait operations, missing version tags, expired log retention, or unsampled traces. A data gap is a useful investigative finding, not evidence supporting any cause.

### Step 7: confirm recovery using the same impact measures

After taking action, re-check the signals that previously demonstrated impact:

- Has latency returned to an appropriate level?
- Has the error rate or error count dropped?
- Is traffic actually being processed, or did it drop only because users stopped retrying?
- Have queues and accumulated backlogs cleared?
- Has any impact appeared in downstream services?

A chart dropping to 0 can mean recovery or lost traffic. Always cross-check against real activity and data completeness.

### Step 8: capture lessons and improvement items

Once stabilized, document the timeline of events, evidence, actions, and outcomes. Clearly distinguish what was confirmed, open hypotheses, and contributing factors.

Improvement items should be concrete and assigned an owner, such as adding a pool wait-time measurement, standardizing version tags, fixing a missing-data alert, or updating rollback instructions. "Need better monitoring" is not yet a verifiable work item.

## 6. Correlating data in Datadog without losing context

When switching between dashboards, logs, and APM traces, maintain an investigation "coordinate set":

```text
Time range:
Time zone:
Environment:
Service:
Version or instance group:
Route or job type:
Units in use:
```

The `env`, `service`, and `version` tag set helps unify context when applied properly across relevant sources. Tag keys and values must be consistent; two sources both having a `service` field is not enough if they name the same service in two different ways.

### Time

Logs, metrics, and traces can have different ingestion latencies. Inaccurate source clocks or misparsed timestamps can make events appear earlier or later than reality.

When sharing evidence, use timestamps with explicit time zones. A screenshot showing "last 15 minutes" is usually harder to reproduce than a recorded absolute time range.

### Units and aggregations

Latency may be expressed in seconds or milliseconds. Error counts may be totals over a window or rates per second. Confusing the two representations leads to wrong judgments about impact severity.

When comparing groups, inspect denominators and aggregation rules. A group with few requests can show a high error rate from just a small number of events. Inspect both rates and raw counts.

### Coverage

Traces only show what has been instrumented and collected. Logs may have been filtered. Metrics may have been aggregated along limited dimensions. Know these limits before concluding "no events occurred" or "no slowness in that component."

## 7. Illustrative scenario: slow ordering API with few errors

Suppose a latency monitor alerts the e-commerce team. During the evaluation window, the ordering API's P95 rose from about 400 ms to about 2,000 ms. The error rate remained nearly unchanged.

### Initial notes

```text
Observed impact:
Customers wait longer to create orders.

Currently known scope:
Production, service order-api, route POST /orders.

Unknowns:
Does it affect all versions or only the new version?
Did time increase in the application or a dependent service?
```

A low error rate does not eliminate latency impact. Service objectives may already be violated even though requests eventually succeed.

### Narrowing down by version

The dashboard shows a new version appeared near the time latency increased. When grouped, the new version is slower. This evidence is consistent with a deployment-related hypothesis, but you must verify whether the groups receive comparable traffic types.

If the new version is separately receiving a heavier batch of requests, the latency difference could have another explanation. Therefore, inspect routes, job types, and available deployment conditions as well.

### Combining traces and logs

Several slow traces show long database call spans. Logs in the same scope record messages about waiting for connections. Pool signals, if collected, show connections frequently exhausted during the incident window.

This body of evidence makes the connection-waiting hypothesis more credible. However, a span wrapping a database call may bundle several kinds of time. Know what the instrumentation actually measures before concluding exactly where waiting occurred.

### Choosing an action and confirming

If procedures and evidence allow, the team can roll back the new version. Afterward, monitor latency, traffic, errors, pools, and backlogs.

Suppose signals return to appropriate levels after the rollback. It can be recorded that the rollback coincided with recovery and the version change is a strong lead. Concluding which code held connections too long still requires code inspection, configuration review, or controlled post-incident testing.

### Short timeline

| Illustrative timestamp | Observation or action | Level of certainty |
| --- | --- | --- |
| 09:00 UTC | New version deployment started | Deployment record exists |
| 09:04 UTC | Latency rose in production data | Metric exists within defined scope |
| 09:08 UTC | Monitor sent notification | Recorded notification exists |
| 09:12 UTC | Multiple slow traces and connection-wait logs found | Data samples exist; representativeness needs assessment |
| 09:18 UTC | Rollback executed per procedure | Action record exists |
| 09:24 UTC | Latency and pool returned to appropriate levels | Confirmation data exists within tracking window |

Record separately when the issue began, when the alert fired, and when humans acknowledged it. They serve different improvement questions.

## 8. Common reasoning errors

### "Happened after deployment, so caused by deployment"

Time coincidence creates a reasonable hypothesis. Version-scoped data, configuration changes, dependencies, or verification results are needed to increase confidence.

### "CPU is not high, so infrastructure has no issue"

Latency can involve waiting on I/O, networking, pools, other resource limits, or a single instance. Group-wide averages can mask hot spots.

### "One trace proves the whole service behaves that way"

A trace is a single observation. Sampling, retention policies, and sample selection can make visible traces differ from overall traffic. Cross-check multiple samples and clearly scoped metrics.

### "No error logs seen means the application has no errors"

The application may not log that event, the pipeline may not ingest it, filters may drop it, the search time may be wrong, or data may have expired. Absence of observed evidence does not automatically become evidence of a healthy system.

### "Restarting fixed it, so we found the cause"

A restart can temporarily mitigate impact, such as clearing accumulated state. It does not fully explain why that state arose or whether it will recur.

### "Collecting more of everything will solve it next time"

Adding data without purpose can raise costs and exposure risks without answering the missing questions. Add specific telemetry tied to discovered gaps.

## 9. Alert quality and investigative capability must improve together

If you only improve alerts, on-call responders may learn about incidents sooner yet still struggle to find the cause. If you only add investigative data without suitable detection signals, impact may linger before anyone notices.

An improvement can be evaluated with these questions:

- Do on-call responders receive alerts when action is needed?
- Does the notification specify the right service, environment, and owner?
- Can responders pivot from the alert to needed data while preserving scope?
- Is there enough information to distinguish key hypotheses?
- Does the runbook help select actions and verify outcomes?

When tracking detection, acknowledgment, or recovery times, standardize start and end definitions. For example, "time to recovery" can be measured from when impact began until experience reaches an acceptable level. If teams use different definitions, comparing numbers will lack clear meaning.

Time metrics should also be read alongside impact severity and context. A lower number does not necessarily prove better response capability if the set of compared incidents differed.

## 10. Reproducible investigation notes

A short, structured record helps others continue the work and reduces repeating already-tested hypotheses.

```text
Initial signal:
User impact:
Service / environment:
Time range and time zone:

Hypothesis under test:
Predictions if hypothesis holds:
Supporting evidence:
Contradicting evidence:
Data gaps:

Actions taken:
Actor / timestamp:
Outcome on impact metrics:
Next steps / owner:
```

Do not include unnecessary secrets or personal data in notes, logs, or tags. Prefer linking to access-controlled data and recording enough context to reproduce the view.

Also distinguish raw observations from interpretations. For example, "Group A's P95 is higher than Group B's in window X" is an observation; "Group A has an algorithm bug" is a hypothesis requiring separate evidence.

## 11. Thought exercise

You receive an alert that email delivery success rate dropped. The system consists of a request ingestion API, a queue, and an email-sending worker. The worker CPU dashboard looks normal.

Write a short investigation plan:

1. Clearly define "success": request accepted or email accepted by the provider?
2. Identify the initial impact and scope questions to answer first.
3. Formulate two data-testable hypotheses, such as queue backlog buildup or provider rejecting requests.
4. For each hypothesis, state predictions, signals to inspect, and data that could weaken the hypothesis.
5. Choose one mitigation action with applicability conditions and how to confirm the outcome.
6. Note one telemetry gap that could impede the investigation.

A satisfactory solution must distinguish incoming request counts from actual delivery results; must not use normal CPU as a reason to dismiss all worker issues; and must include a way to verify that the system cleared accumulated backlog after recovery.

## 12. Self-check

1. How do a dashboard and a monitor differ in practical use?
2. Why do monitoring and observability need to be developed together?
3. What is the difference between a symptom, a mechanism, and a triggering condition?
4. What context must be preserved when pivoting from a metric to logs or traces?
5. Why should evidence contradicting a hypothesis also be recorded?
6. When a rollback coincides with recovery, what can be concluded and what still requires verification?
7. After an incident, how do you turn "lack of observability" into a concrete work item?

When answering, use a familiar service as an illustration. An answer has operational value when it states the data to inspect, the limits of that data, and the next decision the evidence can support.
