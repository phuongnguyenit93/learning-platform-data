# Change Tracking and correlating changes with anomaly signals

A chart beginning to climb right after a new deployment is a good starting point for investigation. It is not enough to conclude the deployment caused the incident. Within the same window, there may have been configuration changes, traffic increases, feature flag toggles, or issues in a downstream dependency.

Change Tracking brings service and dependency changes into the same observability context. Its value lies in narrowing down the list of hypotheses to test. [Change Tracking documentation](https://docs.datadoghq.com/change_tracking/).

This lesson shows how to connect a change timeline with metrics, logs, and APM traces in Datadog; how to choose comparison scopes; and how to document conclusions proportional to evidence. The running scenario is a checkout system with two concurrently running versions, a feature flag, and a shared database.

## 1. Define the investigation question before opening the timeline

The question “What changed recently?” usually returns too many results. Start with a clearly scoped statement:

> Starting around 14:03 UTC, the error rate of order creation requests on checkout-api in production increased. We need to identify the affected request cohort and the changes that could explain the failure mechanism.

This statement includes target, symptom, and timeframe. Investigators can verify each piece instead of browsing every change across the organization.

A minimal investigation record should contain:

| Element | Example | Purpose |
| --- | --- | --- |
| Service | `checkout-api` | Identifies the primary processing flow |
| Environment | `prod` | Avoids mixing with test environments |
| Region | `region-a` | Isolates impact scope |
| Endpoint or operation | `POST /orders` | Holds workload type constant when comparing |
| Symptom | Increased timeout errors and p95 | Defines the signal needing explanation |
| Initial window | 13:45–14:30 UTC | Captures data before and after the shift |
| Responsible party | Team Commerce | Identifies investigation owner |

The values above are hypothetical lesson data. Actual attribute names for region, endpoint, or feature flag must come from existing telemetry; do not assume every organization uses the same schema.

When symptoms are unclear, describe only what has been observed. “Monitor transitioned to ALERT” is more accurate than “service is down” if the only available evidence is monitor state.

## 2. Distinguish changes, signals, and consequences

Not every marker on a timeline represents a proactive change action. Separating their roles prevents backward reasoning.

| Marker type | Examples | Use in investigation |
| --- | --- | --- |
| System change action | Code deploy, timeout tweak, flag change | Formulates hypotheses about impact mechanism |
| Operational condition shift | Traffic spike, client mix shift | Checks load and workload composition |
| Anomaly observation | Automated analytics alert | Serves as supporting signal |
| Potential downstream consequence | Pod crash, retry surge, queue buildup | Maps sequence of progression |

A pod restart can cause disruption. It can also be a consequence of out-of-memory errors after traffic increased. Simply ordering points chronologically does not establish direction of impact.

Similarly, a feature flag change at 14:02 may enable a new execution path; yet errors at 14:04 could still stem from an overloaded dependency. A useful hypothesis must connect an action with a mechanism:

```text
Enable new promotion calculation flow
→ each order creation request emits an extra row-locking query
→ lock wait time rises
→ database spans stretch
→ requests exceed timeout
```

Every arrow is something requiring evidence. The timeline suggests where to start; telemetry tests that chain.

## 3. Understand change-source coverage

Before interpreting “no changes seen”, know which change types the system actually collects.

Some sources Datadog uses include:

| Change type | Typical source or condition |
| --- | --- |
| Backend deployment | APM and `version` tag |
| Feature flag | Supported flag source or custom event |
| Kubernetes manifest | Collected via Agent |
| Database schema | Database Monitoring for supported engines |
| Traffic spike | APM |
| Custom changes | Events API |

Specific prerequisites vary by change type and integration. Check active sources against [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/).

From there, write a short coverage note for the investigation:

```text
Available:
- APM for checkout-api, identifying two versions.
- Feature flag rollout events.
- Database telemetry for the orders database.
Unconfirmed:
- Configuration changes made by internal tools.
- Changes in third-party dependencies.
```

This note bounds what search results mean. “No deployment recorded in the window” differs from “nothing in the system changed”. The second statement requires coverage many systems lack.

If you just set up a collection source after an incident occurred, do not assume historical data fills in completely. Confirm when the source started operating and what data scope is actually searchable.

## 4. Match identity before matching timestamps

A change is only useful when linked to the anomalous object. Similar names do not guarantee it is the same service.

In this example, standardize the investigation context:

```text
service = checkout-api
env = prod
region = region-a
version = v41 or v42
operation = order creation
dependency = orders-db
```

Values must carry the same meaning across compared datasets. If pipelines emit events with `service:checkout` while APM uses `service:checkout-api`, responders may have to search two different names to see the full picture.

Common mismatches that obscure results:

- Deployment events lacking environment, causing staging builds to appear in broad searches.
- Version set to a mutable branch name while multiple different artifacts share that name.
- Service renamed while dashboards still filter by the old name.
- Infrastructure change tagged only with cluster name, missing impacted workloads.
- Team tag exists yet no longer reflects current ownership.

During an investigation, document the mapping and evidence source. For example: “Event uses name checkout; pipeline confirms this artifact belongs to checkout-api/prod”. Afterward, data source owners can fix naming standards. Do not silently treat two names as one merely because they look similar.

Catalog helps here as the place gathering ownership and relationship context. However, a team name in Catalog does not prove that team performed every change; actor info must come from the corresponding change source.

## 5. Open Change Tracking from where symptoms appear

### 5.1. Starting from a monitor

On the monitor status page, choose the exact group under investigation and view the timeline; click a marker to inspect details. The service must be linked via the monitor's query, grouping, or service tag. [Usage on monitors](https://docs.datadoghq.com/change_tracking/).

Do not use an aggregated multi-region status to explain a change occurring in only one region. Before reading the timeline, note the selected group, query, and time range.

Graphs on the status page serve distinct roles: Evaluated Data shows evaluation results per monitor configuration; Source Data shows underlying query data; Transitions shows state changes per group. Visibility depends on monitor type and status page version. [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

In practice, that leads to three separate questions:

1. When did the underlying data start shifting?
2. How did evaluation configuration turn that shift into an alert state?
3. When were notifications sent?

If errors rose at 14:03 while the monitor alerted at 14:06, use 14:03 to pinpoint symptom onset. The 14:06 mark remains important when assessing detection speed.

### 5.2. Starting from a service

On the service page, check Recent Changes in the overview. The two views Changes by Service and Changes by Service + Dependencies expand scope from the service to its dependencies. [Usage on service pages](https://docs.datadoghq.com/change_tracking/).

For checkout-api, inspect its own changes first; then expand to dependencies if traces show wait time in orders-db or another API. This scoped expansion keeps investigation directed rather than treating every marker as an equally likely suspect.

### 5.3. Starting from a dashboard

Dashboards with at least one timeseries widget can enable Show Overlays to view timelines and change overlays on supported widgets. [Change Tracking on dashboards](https://docs.datadoghq.com/change_tracking/).

For investigation dashboards, place request rate, error rate, and latency side by side within the same scope. An isolated error-rate line can mislead if request volume is near zero.

## 6. Separate the types of timestamps you see

One change can carry multiple valid timestamps:

| Timestamp | Question answered | Example |
|---|---|---|
| Operation started | When did a human or system begin doing something? | Pipeline started 14:00 |
| Took effect | When did the system begin running the new behavior? | New pod began serving traffic at 14:01 |
| Observed | When did telemetry first record it? | First v42 trace at 14:01:12 |
| Detected via polling | When did the collector spot a difference? | Schema differed on 14:07 poll |
| Ingested | When did the platform receive the data? | Event arrived late due to queue |
| Monitor state transition | When was the evaluation condition satisfied? | ALERT at 14:06 |

Do not substitute these timestamps for one another.

In Deployment Tracking, first-seen and last-seen times of a version are based on observed traces. They are not automatically when the pipeline started or finished deploying. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Thus, if v42 is deployed yet receives no requests yet, the first trace may appear later. Conversely, an old version still finishing long-running tasks can continue appearing after rollout nearly completes.

For schema collection, Datadog configures periodic polling for supported database engines. From that mechanism it follows: the poll timestamp detecting a schema difference is not enough to establish when the DDL statement executed. For greater precision, check migration logs or appropriate audit sources. [Schema Explorer](https://docs.datadoghq.com/database_monitoring/schema_explorer/).

When exact timing is uncertain, use an interval:

```text
Schema differed between observations at 13:57 and 14:07.
No evidence pinpoints the exact time it took effect.
```

This phrasing preserves data certainty and is more useful than assigning the entire change to 14:07.

## 7. Keep time consistent when switching across pages

An investigation workflow can cross monitors, services, traces, and logs. Every page switch is an opportunity to accidentally change scope.

Before recording evidence, check:

- Active timezone.
- Fixed time range.
- Service and environment.
- Region or group.
- Filters for version, endpoint, and error type.
- Pre-change and post-change baseline windows.

Prefer recording a fixed window such as `2026-11-29 13:45–14:30 UTC` in notes. Relative windows like “last 15 minutes” drift during investigation and may not be reproducible later.

If your team uses local time (e.g., Vietnam time), you can note local time and UTC side by side. Pick one standard as the primary axis for the whole timeline; avoid mixing both in one table without labels.

Window width must fit the mechanism. Changing a timeout can take effect as soon as config loads. Memory growth from caching may take time to accumulate. A migration might only trigger impact when a background job touches the relevant table.

Therefore, start with a window just wide enough to include a baseline, then expand for a reason. Expansion should answer a concrete question, such as “were there signs of lock contention before the deployment?”.

## 8. Scenario: multiple changes near the same alert

Suppose the system has these components:

```mermaid
flowchart LR
    Client[Client] --> Checkout[checkout-api]
    Checkout --> Orders[(orders-db)]
    Checkout --> Payment[payment-api]
    Flag[Flag new-order-flow] -. Selects processing path .-> Checkout
    Pipeline[Deployment pipeline] -. Version .-> Checkout
```

Milestones gathered during the same session:

| Time UTC | Observation | What is known right now |
| --- | --- | --- |
| 14:00 | Pipeline starts v42 rollout | Deployment activity occurred |
| 14:01 | First trace of v42 | New version processed at least one observed request |
| 14:02 | Flag new-order-flow rollout increased | Flag application scope changed |
| 14:03 | Order creation errors and p95 start rising | Symptoms appeared in data |
| 14:06 | Monitor transitions to ALERT | Evaluation config detected the issue |
| 14:07 | Schema source records a difference | Change occurred between schema observations |

This table intentionally includes milestones of varying precision. There is no basis yet to pick v42 simply because it is a new version, or schema simply because it sits closer to the alert.

At the outset, at least four plausible hypotheses exist:

1. V42 introduced a bug in order creation code.
2. The flag sends more requests down a problematic execution path.
3. Database changes increased wait time.
4. Traffic or request mix shifted, overloading shared resources.

This short list organizes next steps. You do not need to claim all four are equally probable; simply specify which evidence will strengthen or weaken each hypothesis.

## 9. Choose comparison cohorts that distinguish hypotheses

Comparing the whole system before and after 14:00 shows a shift, yet struggles to separate deployment from flag because both happened together.

In this example, you can slice along two dimensions:

- Old and new version.
- Processing paths with and without the flag applied.

Suppose application telemetry recorded the actual flag state applied to each request. Within the same window, endpoint, environment, and region, we have these illustrative figures:

| Version | Flag actually applied | Requests | Failed requests | Error rate |
| --- | --- | ---: | ---: | ---: |
| v41 | Off | 8,000 | 8 | 0.100% |
| v41 | On | 2,000 | 100 | 5.000% |
| v42 | Off | 1,600 | 2 | 0.125% |
| v42 | On | 400 | 20 | 5.000% |

Figures are assumed by the lesson to illustrate the method, not real Datadog measurements.

Within each version, the flag-on cohort has a higher error rate than the flag-off cohort. Conversely, for the same flag state, both versions show fairly close rates in this sample. That prioritizes hypotheses about the flag's execution path over “only v42 caused errors”.

However, you cannot yet conclude the flag is the root cause. The flag might be enabled for a customer tier that generates more complex requests. Or that path might simply expose a pre-existing database issue.

The key point is that comparison cohorts must be able to separate competing explanations. A table sliced only by version fails that purpose if flag composition differs across versions.

## 10. Interpreting counts, rates, and latency properly

### 10.1. Always include the denominator

Error rate formula:

```text
Error rate = Failed requests / Total requests × 100%
```

Version v41 has 108 errors and v42 has 22 errors in the table. Using raw error counts to call v41 worse ignores that v41 handled far more requests.

If rows are combined:

```text
v41: 108 / 10,000 = 1.08%
v42:  22 /  2,000 = 1.10%
```

This tiny difference is not compelling proof the new version is worse. With smaller cohorts, results also fluctuate more with just a few extra failed requests.

When aggregating across multiple groups, recompute from summed numerators and summed denominators. Never take a simple average of rates when group request counts differ.

### 10.2. Check request composition

Two cohorts on the same endpoint can still differ in:

- Cart size.
- Customer tier or tenant.
- Payment method.
- Cache hit or miss.
- Retry counts.
- Accessed data shard or region.

You do not have to turn all dimensions into metric tags. First use existing observational attributes suited to the question; add selective instrumentation when gaps appear.

Configured rollout percentages also do not guarantee exact real request ratios. For example, bucketing by user can yield very different request counts per cohort because individual users vary in activity. Measure actual requests belonging to each cohort.

### 10.3. Pair latency with workload distribution

If p95 rises after deployment, inspect request volume and workload mix before blaming new code. The new cohort might receive heavier operations.

Do not sum or average p95 values to produce an overall p95. When comparing percentiles for a scope, compute from the appropriate distribution source for that scope itself.

A useful comparison table can list request count, error rate, p50, p95, and task types separately for each cohort. Those columns show readers which group “slower” refers to.

## 11. Using Deployment Tracking to test version hypotheses

When `version` exists, the service page can show requests, errors, and error rate by version. Deployment comparison helps contrast two versions, including differences in errors and endpoints. The new error type indicator reflects errors not observed in the previous version; it does not prove the new version created that error. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Applying this to the scenario:

1. Pick two versions actually handling the problematic endpoint.
2. Keep the same timeframe to reduce time-of-day load effects.
3. Compare error rates alongside request counts.
4. Break down further by region or flag cohort if data allows.
5. Inspect representative traces to find execution-path differences.

If v42 only started receiving traffic after 14:01, do not compare its error count over 30 minutes against v41 running the full 30 minutes while ignoring active duration.

If an error type did not appear in v41 in the sample, accurate phrasing is “this error was not observed on v41 within the examined scope”. Claiming v41 cannot encounter it requires further evidence about code, paths, or reproduction conditions.

Similarly, after a fix, seeing zero errors in the first few traces does not prove the bug is gone. Sufficient representative traffic and observation time for the tested mechanism are needed.

## 12. Connecting hypotheses to APM traces and logs

After the cohort table, gather evidence of the mechanism. In the example, pick several failed requests from each version within the flag-on cohort, then compare against matching successful requests.

A hypothetical observation sequence:

```text
Failed request:
- Order creation endpoint.
- Flag new-order-flow applied.
- Span querying orders stretches.
- Most wait time sits in row-locking operations.
- Application finishes with timeout.

Successful comparison request:
- Same endpoint and timeframe.
- Flag not applied.
- Does not traverse the extra locking query.
- Database time is markedly lower.
```

These details support the hypothesis that the new execution path promotes lock contention. They still need cross-checking against database data and sampling choices.

With logs, use identifiers actually present on log records to link back to requests or traces. Do not treat matching timestamps to the second as the sole link between two records.

Separate two levels of evidence:

| Evidence | Can support | Insufficient to assert |
| --- | --- | --- |
| One trace timing out at database | That specific request waited on database | That all requests share the same cause |
| Multiple error traces on same path | Repeated error pattern in observed scope | Error rate of all traffic |
| Logs sharing request or trace ID | Records belong to the same execution | Two different tasks share the same cause |
| Log appears after change | Observed sequence | Causality |

If trace data represents only a sampled subset of requests, do not substitute found trace counts for total service requests without understanding sampling mechanics and query scope.

In investigation notes, state the source for each figure: request metric, log count, retained trace, or business counter. They may count different units.

## 13. Expanding to dependencies along the execution path

A service can show errors even when it had no recent changes itself. The cause to investigate may sit in a component it calls.

For checkout-api:

- If traces are slow primarily in orders-db, prioritize inspecting the database and query paths.
- If errors cluster in payment-api, check payment service responses and changes.
- If wait time occurs before processing spans start, review application queues or resource limits.
- If all dependencies look normal while CPU time rises, examine execution code hypotheses further.

Not every dependency shown in Catalog or diagrams directly participates in a given failure. Prioritize dependencies on the affected request path.

Conversely, a missing edge does not prove a dependency does not exist. Some call paths may lack instrumentation or run only on rare jobs. When traces lack sufficient info, note the gap and supplement hypotheses with confirmed system knowledge.

For shared resources, stay aware of impact direction:

```text
Increased retries from checkout-api
→ increases load on orders-db
→ slows down another service
```

Another service slowing down simultaneously does not automatically make it the cause of checkout-api's issue. Comparing onset timestamps, load types, and call paths helps separate the initial trigger from cascading effects.

## 14. Reading configuration changes and snapshots within proper limits

A config diff can be very helpful: timeout changing from 2 seconds to 500 milliseconds explains why an operation that used to be slow yet successful starts failing early.

Even so, verify whether the application has loaded that configuration. Values stored in the control plane and values active in processes can differ during rollouts.

For Resource Changes, Datadog describes a snapshot mode comparing configurations on a 5–15 minute cadence, showing net diffs and potentially missing intermediate states. This feature is in Preview. [Resource Changes](https://docs.datadoghq.com/infrastructure/resource_catalog/resource_changes/).

Implications for timeline building:

- Do not treat snapshot timestamps as second-accurate proof of when configuration took effect.
- A change made and reverted between two snapshots may not appear as a diff.
- Additional sources are needed if questions require knowing who acted and the detailed step sequence.

This is a logical implication of snapshot mechanics, not a reason to discard the data. Use diffs to identify which fields to inspect, then find exact timestamps and rollout progress from appropriate sources.

Similarly, when a new schema is detected at 14:07, ask which tables the migration touched and whether the failing request path uses those tables. A diff off the execution path needs extra evidence before getting priority.

## 15. Reconciling feature flags by actual runtime behavior

Datadog can record flag changes and link flag data to services when corresponding sources, configs, and instrumentation are in place. Change info may include before/after values, rollout, environment, and actor. [Feature Flag Changes](https://docs.datadoghq.com/change_tracking/change_types/feature_flags/).

During investigation, distinguish:

```text
Flag configuration:
At time T, the rollout policy was adjusted.

Request behavior:
At time T', request R actually evaluated to enabled.
```

An event about rollout policy does not replace evidence of what value applied to individual requests. Local caches, bucketing rules, or refresh intervals can separate those two moments.

If telemetry lacks flag attributes yet, you can still investigate by comparing execution paths or cohorts confirmed by application sources. State explicitly that this is an inference, note its limits, and avoid labeling individual requests with false certainty.

In the example, the two-dimensional table is valid only when the “flag applied” column reflects a reliable observation. If that column was guessed merely from time after 14:02, the table no longer cleanly separates on and off cohorts.

## 16. Writing an evidence matrix instead of a list of guesses

A short table lets the whole team see why one hypothesis takes priority.

| Hypothesis | Supporting evidence in example | Weakening or missing evidence | Next discriminating step |
| --- | --- | --- | --- |
| V42 itself introduced bug | New version appeared near symptom | Both v41 and v42 fail heavily in flag-on cohort | Compare same request types and flag states |
| Path opened by flag has issue | Errors cluster in flag-on; extra locking spans appear | Customer-mix differences not yet ruled out | Check matching cohorts and lock wait data |
| Schema caused errors | Schema diff occurred in broad window | Exact effective time and affected tables unclear | Check migration against query path |
| Load surge caused overload | Plausible if retries or traffic rose | Sequence of events not yet proven | Compare total requests, retries, and resources over time |

Every cell should cite actual available data rather than writing “maybe”. Where data is absent, write “unconfirmed” and state how to confirm it.

Conclusions can be recorded across three confidence tiers:

- **Observed:** errors cluster in the flag-on cohort within the stated window and scope.
- **Prioritized hypothesis:** the execution path opened by the flag relates to lock contention.
- **Corroborated conclusion:** after verifying mechanism, control cohorts, and intervention outcomes, evidence aligns consistently with the described causal chain.

These tiers help readers separate raw data from interpretation. There is no need to invent confidence percentages without a method to compute them.

## 17. Choosing mitigation actions and measuring results

When impact is ongoing, operations teams may need to mitigate before finishing full root-cause analysis. Actions should match impact scope, reversibility, and the team's established operational authority.

In the hypothetical scenario, if runbooks and operational permissions allow dialing back the flag rollout, that is an option worth considering based on current evidence. Record timestamp, scope, actor, and before/after state so outcomes can be compared.

Do not treat all rollback actions as equivalent:

| Action | Question to resolve in this case |
| --- | --- |
| Dial back flag rollout | Does it cleanly stop routing through the failing path? |
| Roll back application | Is the prior version still compatible with current schema and data? |
| Revert configuration | Which values actually loaded, and how long to take effect? |
| Tune database | Does it address the confirmed lock-wait mechanism? |

After intervening, monitor the exact signals used to define the symptom:

1. Request volume remains sufficient to evaluate.
2. Error rates on the affected endpoint and cohort drop.
3. Latency improves within the same scope.
4. Wait times at dependencies align with the hypothesis.
5. No new side effects appear in related business flows.

If errors drop because traffic fell near zero, that is not recovery. If application timeouts vanish while completed orders plunge, keep examining business impact.

Post-intervention results are stronger evidence than timeline proximity, yet still check for concurrent changes. Do not credit all improvement to one action if several actions happened together and cannot be separated.

## 18. Template for recording a verifiable investigation outcome

The template below records the hypothetical outcome of this scenario; it does not describe a real incident:

```text
Scope
- checkout-api / prod / region-a / order creation.
- Investigation window: 13:45–14:30 UTC.
- Symptoms began in data around 14:03.
- Monitor transitioned to ALERT at 14:06.

Reconciled changes
- Rollout of v42 started 14:00; first trace 14:01.
- Flag policy changed 14:02.
- Schema diff detected 14:07; DDL execution time undetermined.

Key evidence
- Both v41 and v42 show elevated errors in the flag-actually-on cohort.
- Flag-off cohort has lower error rate within the same scope.
- Error traces show extra locking operations and long database waits.
- Have not confirmed whether schema diff touches this query.

Prioritized hypothesis
- New execution path opened via flag increases lock contention.

Actions and outcomes
- Record permitted action, timestamp, and execution scope.
- Record request rate, error rate, latency, and wait times post-action.
- Note any concurrent changes if present.

Still needs confirmation
- Query-level mechanism causing lock contention.
- Effect of customer tier and cart size.
- Actual execution time and relevance of schema diff.

Attached evidence
- Monitor link with group and time range selected.
- Links to changes and deploy/flag sources.
- Links to cohort charts with denominators.
- Representative traces, related logs, and relevant database data.
```

When saving links, ensure filters and time ranges match what is written. Later readers must be able to reproduce the scope, even when detailed data hits retention limits.

Do not paste customer payloads or configuration secrets into notes merely for extra detail. Select only attributes and identifiers serving investigation questions.

## 19. Reasoning traps and how to fix them

| Easy-to-make misinterpretation | Why it is insufficient | Appropriate phrasing or check |
| --- | --- | --- |
| “Deployment sits right before errors, so deployment caused errors” | Concurrent changes may exist | Compare versions and check mechanism in traces |
| “Old version has more errors” | Request volumes differ | Compare rates with denominators and workload mix |
| “No events seen so nothing changed” | Collection sources may lack coverage | Verify sources, active periods, and identities |
| “Schema changed at detection timestamp” | May be periodic polling result | Record interval and inspect migration logs |
| “Monitor ALERT is when errors began” | Evaluation windows and conditions exist | Locate onset in symptom data |
| “Flag rollout 20% means 20% of requests” | Bucketing unit may differ from requests | Measure actual traffic distribution |
| “One trace represents the whole service” | A trace is one specific observation | Combine aggregate metrics with multiple matching samples |
| “Green chart after rollback means recovered” | Traffic may have dropped or scope shifted | Check requests, business metrics, and cohorts post-action |

These traps share one flaw: dropping the conditions the evidence depends on. The fix is carrying scope and data source alongside every conclusion.

## 20. Practicing in a learning environment

Pick a test service with telemetry and a change mechanism you are authorized to use. The goal is building a reproducible comparison record.

### Step 1: Record scope

Pick service, environment, endpoint, and time window. Note which change sources are collected. If no change source exists yet, use available data to describe the gap before expecting a complete timeline.

### Step 2: Pick a concrete symptom

Use a known fluctuation or a controlled simulation in a learning environment. Record request rate, error rate, and latency before comparing against changes.

### Step 3: Build a time-labeled timeline

Put operation timestamp, effective timestamp if known, first observed marker, symptom onset, and monitor state transitions onto the timeline. Where unclear, record an interval or “unconfirmed”.

### Step 4: Formulate at least two competing hypotheses

For example, “the new version increases processing time” and “request mix changed after rollout”. For each hypothesis, note an observation capable of distinguishing it from the alternative.

### Step 5: Build a comparison with denominators

Compare two appropriate cohorts or two time windows. Record request count, error count, error rate, and limits of the comparison. If using retained traces, state that exact scope instead of all traffic.

### Step 6: Connect to mechanism

Pick related traces or logs to inspect the execution path. If sufficiently detailed evidence is absent, a valid outcome is identifying missing instrumentation and questions that cannot yet be answered.

### Step 7: Record conclusions by certainty tier

Separate observations, prioritized hypothesis, and unconfirmed items. If a permitted action was taken in the learning environment, record post-action results using the exact same measurement scope.

The practice deliverable is a record containing timeline, comparison table, evidence, and conclusion limits. A timeline packed with markers that fails to explain why one hypothesis takes priority does not yet shorten investigation time.

## 21. Operational workflow during on-call response

The following sequence can guide an actual investigation:

```mermaid
flowchart TD
    A[Identify symptom and scope] --> B[Verify identity and timestamps]
    B --> C[Inspect service changes]
    C --> D[Check related dependencies]
    D --> E[Formulate competing hypotheses]
    E --> F[Compare cohorts and inspect traces or logs]
    F --> G{Enough evidence for next step?}
    G -->|Not yet| H[Note gaps and seek discriminating data]
    H --> E
    G -->|Enough| I[Execute action per permissions and runbook]
    I --> J[Re-measure impact in the same scope]
    J --> K[Record conclusion with limits]
```

This sequence keeps Change Tracking anchored to operational questions: which change could explain the symptom, through what mechanism, and which check guides the next step.

Done well, investigators can answer three things clearly: what changed, what behaved abnormally, and what evidence connects them. Unknowns are also documented clearly so the next responder can continue work without rebuilding all context from scratch.
