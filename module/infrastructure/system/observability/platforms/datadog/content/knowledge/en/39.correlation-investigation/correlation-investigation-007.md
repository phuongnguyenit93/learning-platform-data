# Using Watchdog to Detect Anomalies

A system with many services, versions, pods, and user cohorts often exhibits failure slices that aggregate charts fail to highlight. Investigators may know a service is slow without knowing whether to slice by version, region, or dependency. Watchdog helps suggest signals and scopes worth inspecting within the observability data Datadog has ingested.

Datadog describes Watchdog as an automated analytics engine providing alerts, insights, and root cause analysis based on platform data. Capabilities are built into the product; they still rely on appropriately collected system telemetry to analyze. [Watchdog Overview](https://docs.datadoghq.com/watchdog/).

This lesson focuses on using Watchdog findings to choose next investigation steps, verify with traces, logs, or metrics, and state limitations clearly. Examples use `checkout-api` in `prod`; all version names, rates, and timestamps are constructed illustrations.

## 1. Understand “Anomalous” Before Interpreting “Faulty”

An anomaly is an observation compared against a reference. The reference may be the system's own historical behavior or other data cohorts within the current scope. It is not synonymous with violating a business contract.

| Illustrative scenario | What may look anomalous | Operational question still needing an answer |
| --- | --- | --- |
| Request rate rises during typically quiet hours | Deviates from history | Legitimate campaign or unwanted traffic? |
| One version holds a high share of errors | Deviates from remaining data cohorts | Due to new code, traffic routing, or request traits? |
| Latency stays high but flat for weeks | May show no sharp change | Does it still violate SLOs or drive users away? |
| Very low-traffic endpoint has one error | Rate looks high on tiny sample | Is it business-critical even without an automated signal? |

For instance, an intentional campaign triples traffic. The jump is notable yet does not prove an incident. Conversely, latency steady at an unacceptable level for users still needs action even without a fresh spike.

Therefore, use Watchdog to supplement detection and discovery. Mandatory business conditions such as incomplete transactions, SLO breaches, or unresponsive critical endpoints still require appropriate explicit monitoring.

## 2. Distinguish Alerts, Insights, Outliers, and RCA

When reading Watchdog, know which type of output you have open:

| Component | Role in investigation |
| --- | --- |
| Watchdog Alert | Surfaces a detected anomaly with time, scope, and related data |
| Watchdog Insights | Shows contextual suggestions for the current page or query |
| Anomaly | Pre-computed anomaly matching the search context |
| Outlier | Notable tag/value within the currently selected dataset and window |
| Watchdog RCA | Analyzes links between changes, degradation symptoms, and impact when suitable data exists |
| Watchdog Explains | Helps identify dimensions contributing to an anomalous region on a timeseries |

Datadog distinguishes pre-detected anomalies from outliers computed dynamically from the current query and time frame. Insights must therefore be read alongside the search scope rather than as a permanent organization-wide conclusion. [Watchdog Insights](https://docs.datadoghq.com/watchdog/insights/).

A latency alert and a version outlier may refer to the same period yet answer different questions. The alert suggests “behavior deviated”; the outlier suggests “which group stands out in the examined set.” Claiming a version caused errors still requires evidence from requests, changes, and comparison groups.

### Do Not Confuse with User-Defined Monitors

A Watchdog monitor selects matching Watchdog events to notify on. An Anomaly monitor is a metric/query monitor with user-configured anomaly detection settings. These two are not the same configuration shown in two places. [Watchdog Monitor](https://docs.datadoghq.com/monitors/types/watchdog/), [Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/).

This lesson focuses on reading and verifying findings. You do not need to create new monitors or tune another monitor's sensitivity to force an insight to appear.

## 3. Check Data and Scope Before Expecting Detection

For Watchdog to assist an investigation, real data must exist in the relevant products: APM for services, ingested/processed logs, RUM for user experience, or suitable infrastructure telemetry.

| What to confirm | Why it matters |
| --- | --- |
| Right organization and Datadog site | Avoid searching for insights where the system does not send data |
| Underlying data exists | Absence of insights cannot substitute for checking ingestion |
| Consistent service/env/version | Ties signals to the right entity and deployment |
| Sufficient history and volume | Baselines and comparisons need adequate datasets |
| Right time range | An insight may pertain to a different window than the symptom |
| Active permissions and filters | Viewer may only be seeing a subset of data |

For Watchdog Alerts, current documentation states differing history requirements: log anomalies require at least 24 hours; metric anomalies require at least two weeks. Low-traffic endpoints may also be excluded to reduce noise. Do not apply a single waiting figure across all Watchdog features. [Watchdog Alerts Scope and History](https://docs.datadoghq.com/watchdog/alerts/).

If a service was instrumented this morning, do not treat the lack of alerts in the afternoon as proof the system is healthy. Also do not inject error traffic into production to force a baseline or test detection. Use a historical anomaly or a practice environment with existing data to learn how to read them.

Inconsistent tags also obscure scope. For example, if logs record `checkout` while traces record `checkout-api` for the same app, confirm whether both names refer to the same service before connecting findings. Watchdog does not replace verifying source identities.

## 4. Start from a Relevant Watchdog Alert

Open Watchdog Alert Explorer, pick the time range, and filter using relevant facets like environment, service, or alert type. The explorer's search bar searches by title; do not assume log-query syntax works identically in every search box. [Watchdog Alert Explorer](https://docs.datadoghq.com/watchdog/alerts/).

For a report of slow checkout at 14:10 UTC+07:00:

1. Normalize time range and timezone, adding pre/post-incident context.
2. Select env `prod` and the relevant service or business scope.
3. Look for latency, error, or other alerts matching the symptom.
4. Open details and record anomaly type, time, tags, and graph.
5. Inspect underlying data before deciding the insight relates to the user report.

An alert card provides status, timeline, message, graph, and tags; it may also include impact or extra investigative data. When **Expected Bounds** are shown, use them to see how observed values diverged from the expected band. [Reading Watchdog Alert Details](https://docs.datadoghq.com/watchdog/alerts/).

### Questions to Ask When Reading the Graph

- Did the deviation start before or after the reported symptom?
- Is it measuring latency, error rate, or request volume?
- Do units, resource, and data cohort match the business path under investigation?
- Is the deviation sustained, recurring, or a single brief point?
- Is there enough traffic to interpret a rate, or are we looking at a tiny sample?

Anomaly status is a detection state, not an incident state or business verification result. A resolved alert does not automatically prove all users recovered; inspect real impact signals. Likewise, expired is not confirmation that the cause was fixed.

If an alert does not match the scope, return to filters or the symptom source. Do not force-fit an anomaly in another service just because it appeared around the same time.

## 5. Use Insights to Find Slices Worth Inspecting

Watchdog Insights appear contextually on pages like Logs Explorer, APM Service/Resource Page, RUM Explorer, and other supported products. Open the insights panel on the investigated page and read the query and time frame before picking a card. [Exploring Watchdog Insights](https://docs.datadoghq.com/watchdog/insights/).

In the example, you might start on the `checkout-api` Service Page, then open a version-related insight. Record initial filters before drilling down:

```text
Original scope:
  env: prod
  service: checkout-api
  resource: order-placement flow under inspection
  time: incident window

Suggestion to verify:
  version checkout-2 holds a prominent share of errors
```

This is a scope note, not universal syntax for all Watchdog explorers. Resource and version names must come from real data.

### 5.1. Filtering on an Insight Changes the Comparison Set

**Filter on Insight** narrows the page to the insight's scope. Outliers may vanish afterward because the chosen group becomes the baseline of the new set. This does not prove the issue is solved. [Filter on Insight Query](https://docs.datadoghq.com/watchdog/insights/).

For instance, originally you were comparing `checkout-1` and `checkout-2`. After filtering to only `checkout-2`, the question “does `checkout-2` differ from the rest?” no longer has the same reference set. To compare the two versions again, return to the original scope or remove the added filter.

When sharing findings, preserve the original query, the suggested tag, and the post-filter query. Sending only a screenshot of the narrowed set can leave others unsure what the insight originally compared against.

### 5.2. Read Error Share Alongside Traffic Share

A tag appearing in most errors does not by itself prove that group has higher risk. Compare it against its share of the examined dataset.

Suppose an inspected sample set consists of entry spans for the same endpoint in the same window, each entry corresponding to one request in the sample:

| Version | Entry spans | With error | Within-group error rate |
| --- | --- | --- | --- |
| checkout-1 | 1,000 | 20 | 2% |
| checkout-2 | 200 | 60 | 30% |
| Total | 1,200 | 80 | 6.67% |

In this illustrative data, `checkout-2` accounts for ~16.7% of entries yet holds 75% of error entries. This is a slice worth prioritizing. It still does not prove new code is the cause: that version might only serve one order type or run in a different region.

Contrast with another case:

| Version | Entry spans | With error | Error rate |
| --- | --- | --- | --- |
| checkout-1 | 250 | 20 | 8% |
| checkout-2 | 750 | 60 | 8% |

In the second table, `checkout-2` also holds 75% of errors while accounting for 75% of entries. A 75% error share alone does not mean this group performed worse.

These numbers belong to the selected sample set and do not automatically represent all production traffic. Do not substitute error span counts for failed user counts; retries and multiple requests per session make those two units distinct.

### 5.3. Read Latency Outliers

When an insight highlights a tag linked to high latency, inspect distributions, sample counts, and operations of both groups. A group receiving heavier requests can be slower even on identical infrastructure.

For instance, `checkout-2` has a higher percentile than `checkout-1`. Confirm you are comparing the same endpoint and request type rather than mixing a report-export resource with a cache-read resource. Also do not sum or average percentiles across groups to derive an overall percentile.

If the query already filters to only slow or failed requests, the reference set has been narrowed upfront. State clearly whether you are asking “which group stands out among slow requests” or “which group is slower than the remaining requests.” Those two questions mean different things.

## 6. Verify Suggestions Against Underlying Data

Every insight should lead to at least one concrete check. Do not stop at a screenshot of a card highlighting a tag.

```mermaid
flowchart LR
    A["Alert or Insight"] --> B["Record scope and hypothesis"]
    B --> C["Open matching trace / log / metric"]
    C --> D["Compare highlighted group vs rest"]
    D --> E["Keep, revise, or refute hypothesis"]
```

| Suggestion being read | Next check |
| --- | --- |
| Version prominent in errors | Open sample errors, cross-check endpoint, deployment, and other version cohorts |
| One zone has high latency | Compare same operation by zone, then inspect instances and dependencies |
| New log pattern | Open concrete logs, read event/exception, and locate same request |
| One browser group prominent in RUM errors | Check web version, journey, resources, or involved scripts |
| One metric fluctuates | Check units, aggregation, traffic, and contributing groups |

For `checkout-api`, pick an error trace in `checkout-2` and a successful trace under roughly equivalent conditions. See at which step the error appears and whether the call path genuinely differs. Then open correlated logs to inspect recorded conditions, deadlines, or retries.

A sample error log explains error type, while a graph shows progression over time. A slow span shows the call path, while metrics verify overall scope. Keep each source's own meaning intact; three signals sharing a timestamp do not automatically form a causal chain.

### Formulate a Testable Hypothesis

Instead of writing “version checkout-2 is buggy,” write:

```text
Hypothesis:
  A handling branch in checkout-2 increases errors on the order-placement operation.

Current evidence:
  This group stands out among error entries in the selected window.

Check:
  Compare the same resource and request type between both versions.
  Open sample errors and traces to identify differing code paths.

What could refute it:
  Errors rise similarly in the old version for the same request type/region.
```

This phrasing clarifies the next step and avoids using tool terminology as a proven business conclusion.

## 7. Read Faulty Deployment Detection and RCA in Their Proper Roles

### 7.1. Faulty Deployment Suggestions

Faulty Deployment Detection compares a new code version against prior ones to look for new error types or elevated error rates. When detected, Datadog displays details on the service/resource, including endpoint, error type, or HTTP status when available. [Automatic Faulty Deployment Detection](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/).

If an insight flags `checkout-2`, verify the version tag reflects the actual running artifact. Check rollout timing, traffic share shifted to the new build, and concurrent changes such as config, dependencies, or routes.

You can prioritize investigating the new release based on this hint, yet rollback decisions must rest on impact, evidence, and team release procedures. Never use a banner as the sole justification to alter a system whose scope is unknown.

A faulty deployment not being flagged can also relate to pre-existing errors, low/transient samples, lack of history, or insufficient difference in increase. Thus, no banner is not a certificate that a release is safe. [Cases Where a Deployment Is Not Flagged](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/).

### 7.2. Distinguish Root Cause, Critical Failure, and Impact

Watchdog RCA requires APM and uses data such as trace metrics, deployments, traces, infrastructure signals, and log anomalies. The UI separates Root Cause, Critical Failure, and Impact; critical failure describes elevated latency or error rate symptoms, while impact covers downstream/upstream affected parts. [Watchdog RCA](https://docs.datadoghq.com/watchdog/rca/).

An example reading pattern—not an output every system automatically produces:

```text
Change to verify: deployment of new inventory-api version
  → Direct symptom: error rate on stock-reservation operation rises
    → Upstream impact: checkout-api returns errors when placing orders
```

Keep those layers distinct in reports. “Checkout is slow” is a symptom or impact; it does not yet explain which change slowed it down. A dependency listed under impact is also not automatically where the first fix belongs.

RCA has a defined scope of supported root causes and depends on instrumentation. Datadog docs cite categories like version changes, traffic spikes, EC2 instance failures, and disk exhaustion; if a cause lies outside scope or lacks data, no Root Cause may appear. [Root Cause Not Showing](https://docs.datadoghq.com/watchdog/faq/root-cause-not-showing/).

If RCA provides no cause, continue investigating from the critical failure and raw telemetry. Do not invent a cause in a report just to populate all three boxes on the diagram.

### 7.3. Check User Impact

Watchdog Impact Analysis uses RUM data when assessing the impact of an APM anomaly and can display view paths and estimated affected users. Compatible APM/RUM data is required for this section. [Watchdog Impact Analysis](https://docs.datadoghq.com/watchdog/impact_analysis/).

Use those findings to prioritize critical flows and open sample user journeys. An estimate within observed data does not automatically equal the total user count across the entire product. If impact data is missing, still verify user symptoms using available sources; never assume zero users are affected.

## 8. Use Watchdog Explains on Timeseries

Watchdog Explains helps detect anomalous regions on timeseries metrics and identify tag groups contributing to the fluctuation. Per current guidance, it applies to Timeseries widgets using Metrics data with `avg`, `sum`, `min`, or `max` aggregation; do not generalize automatically to every widget type and calculation. [Watchdog Explains](https://docs.datadoghq.com/dashboards/graph_insights/watchdog_explains/).

When a region is highlighted, choose **Investigate Anomaly** to open investigation details. Suggested tag groups can be isolated or excluded from the chart to observe their contribution. [Investigating by Data Dimensions](https://docs.datadoghq.com/dashboards/graph_insights/watchdog_explains/).

Example workflow:

1. Open the symptom-related timeseries, verify query and aggregation.
2. Confirm the highlighted region matches the incident window.
3. Open investigation details and note suggested tags.
4. Inspect graphs for the suggested group and the remainder.
5. Cross-check against traffic, versions, or corresponding execution sources.

Suppose excluding `availability_zone:zone-b` removes most of the spike. That shows the group contributes heavily to the measured signal; it does not yet explain why zone-b differs. That group could carry higher traffic, more instances, or a different version.

### Check Aggregation Before Interpreting Contribution

| Aggregation in example | Question to ask |
| --- | --- |
| Sum | Which group contributes most to the total? Does it reflect group size? |
| Average | Which series are averaged, and is it request-weighted? |
| Max | Is a single extreme instance dominating the plotted line? |
| Min | Did one group hit a low floor, and is it business-relevant? |

A graph averaging multiple series is not necessarily per-request average latency. Changing instance counts can also shift the graph due to aggregation math. Always inspect the actual metric and query before interpreting “excluding this group lowers the spike.”

For spikes during recurring busy hours, historical comparison helps separate normal cadence from new anomalies. Do not pick a quiet overnight period as a reference just to make every peak hour look anomalous.

## 9. When No Insight Appears or Results Seem Off

Having no Watchdog alert does not mean the system has no problems. A real insight may also not pertain to the business question under investigation. Check inputs, scope, and detection limits.

| Phenomenon | Check first | How to proceed |
| --- | --- | --- |
| New service lacks alerts | Is data arriving, which feature's history applies? | Watch live metrics/traces and monitor key conditions |
| Low-traffic endpoint errors unflagged | Request count, business impact, coverage scope | Inspect sample requests and assess direct impact |
| Insight vanishes after filtering | Did the query isolate the highlighted tag alone? | Return to original scope for comparison |
| Outliers change across time windows | How did dataset and reference cohort shift? | Compare over consistent windows and record exact queries |
| Graph spikes without Watchdog Explains | Widget, data type, aggregation, and underlying data | Investigate graph using the original query |
| No Root Cause | Are cause category and instrumentation covered? | Continue from critical failure, traces, and logs |
| Alert present without user impact | RUM data and observed business paths | Check impact separately; do not assume zero users affected |
| Faulty deployment absent | History, errors in old build, counts, and delta | Compare versions directly and inspect sample errors |

### 9.1. Separate Lack of Signals from Lack of Data

If a service has zero traces for an entire hour, the first check should be collection or filters, not detector quality. Similarly, if a version is tagged inconsistently, the tool cannot analyze versions as expected.

Keep two records distinct:

```text
Data exists, yet no matching Watchdog insight appeared.
```

and:

```text
Have not confirmed service/version data exists in the search scope.
```

The second is an observability gap; the first is a check result within feature limits. Both need follow-up, yet they are not the same class of issue.

### 9.2. Do Not Treat Correlation as a Causation Test

Two tags can move together: a new version deployed only in `zone-b`, or a new browser only hitting one specific web release. An insight may highlight both. Do not crown one tag “culprit” simply because it tops the list.

Look for comparable cohorts: old and new versions in the same zone, or the same version across multiple zones if data allows. If no such cohort exists, note clearly that variables remain confounded. Opening traces, profiles, or logs serves to test mechanisms, not just to stack more screenshots moving in the same direction.

### 9.3. Interpret False Positives and False Negatives by Goal

A real fluctuation may not be an incident, such as traffic from a planned campaign. A real incident may fail to shift aggregates enough, such as a small yet critical flow failing.

Instead of merely asking “was Watchdog right or wrong?”, ask:

- Did the data genuinely shift as reported?
- Was that shift operationally unexpected?
- Does it affect users or SLOs requiring action?
- Does current detection cover this business unit?

Four questions help the team distinguish data issues, detection models, and business priorities.

## 10. Operationalize Findings Deliberately

Detection and paging are two distinct steps. You can consult Watchdog during investigations without paging on it yet. If a team wants automated notifications, scope a Watchdog monitor by environment, category, team, and tags present on Watchdog events. The UI includes a preview of matching events. [Configure a Watchdog Monitor](https://docs.datadoghq.com/monitors/types/watchdog/).

Before enabling notifications for a new scope, the team should answer:

| Decision | What to define |
| --- | --- |
| Scope | Services/envs or cohorts the team genuinely owns |
| Signal | Which Watchdog event types align with awareness goals |
| Responder | Owner and notification channel per org workflow |
| Response | Check impact, open sample data, and identify first check |
| Deduplication | Relation to existing monitors to avoid duplicate pages for one symptom |
| Review | Does the signal speed up detection or narrowing down? |

Do not treat Watchdog as a reason to delete explicit business monitors. Threshold or SLO monitors express what the system must satisfy, while Watchdog findings surface unexpected shifts and slices.

When an insight is unrelated to the incident under review, record the check result and move on. Do not alter data, crank up logging globally, or tweak unrelated monitors just to force a convenient conclusion out of the tool.

## 11. Exercise: Verify a Historical Insight

Choose a practice service or a historical incident you have permission to view, with existing data and at least one relevant Watchdog result. Generating a new failure or guaranteeing an artificial perturbation will trigger the detector is not required.

### Preparation

- A time window with a known symptom or fluctuation.
- An original scope containing service, env, and relevant resource.
- A meaningful comparison cohort if available in data, such as version or zone.
- Permission to open the underlying data the insight relies on.

### Execution

| Step | Action | Output to record |
| --- | --- | --- |
| 1 | Find alert or insight in window | Result type and scope |
| 2 | Read graph and details | What is detected, units, and timing |
| 3 | Pick a highlighted tag | Which cohort is compared against which set |
| 4 | Filter to that group | How query changed, whether insight still appears |
| 5 | Return to original scope | Compare highlighted group against the rest |
| 6 | Open sample data | Traces, logs, or metrics supporting/refuting hypothesis |
| 7 | Check impact and related changes | What to prioritize and what remains unconfirmed |
| 8 | Write conclusion | Evidence, hypotheses, and next step |

Perform two additional reading checks:

1. Change the time window and note why outliers shift or vanish. Do not call it recovery if the new window simply excludes the incident.
2. Isolate only the suggested version, observe the reference set change, then restore the initial scope to compare.

If no live Watchdog result is available in your learning environment, practice reading on provided data or illustrative cards while clearly noting detector behavior was not verified on a live system. Never fabricate fake alerts as proof a feature worked.

## 12. Document Findings So Others Can Continue

A sample note can follow this structure:

```text
Starting point:
  Watchdog highlighted checkout-2 among errors in checkout-api/prod.

Scope:
  Incident window, order-placement resource, and original query recorded clearly.

Checked:
  Share of entries and error entries for both versions in the same sample set.
  One error trace and correlated logs in the checkout-2 cohort.

Assessment:
  Prioritize inspecting the new release's handling branch.
  Cannot yet separate version from region differences in traffic distribution.

Next step:
  Compare same operation within the same region, cross-checking config and sample errors.

Real evidence to retain:
  Alert/insight links, pre/post-filter queries, timestamps, and sample data.
```

Never fill rates or IDs into a report unless they come from real data. If a link relies on data with limited retention, also keep clear text descriptions of scope and findings so the reasoning remains readable later.

Using Watchdog effectively means turning an automated hint into a crisp investigation question, picking the right slice, and checking supporting data. Outcomes may confirm a faulty group, refute an initial link, or surface missing telemetry; all three move an investigation forward when reported accurately.
