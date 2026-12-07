# Annotating Deployments and Events on Graphs

An error spike can appear right after a release, feature flag change, replica scale-up, or database config update. Placing relevant changes on the same timeline as metrics helps surface hypotheses to test faster.

Markers are only valuable when you know what changed, which service/environment was affected, and which stage the timestamp represents. A "deployment" line lacking a version or stamped at event receipt time can mislead investigators about chronological order.

In Datadog, you can use version-based deployment info, Change Tracking/Change Overlays, and Timeseries event overlays. This lesson shows how to pick marker sources, attach context, and use them to investigate changes without confusing temporal correlation with causation.

## 1. Distinguish Three Types of Information on Graphs

| Type | Answers the question | Example |
|---|---|---|
| Timeseries | What values/trends is the system showing? | Error ratio, p95 latency, CPU |
| Change/event overlay | What happened at relevant times? | Release receiving traffic, flag toggle, scale event |
| Line/range marker | What is the reference value or band? | 500 ms latency threshold or attention value band |

In the Timeseries editor, Markers draw value-based lines/ranges; Event Overlays use queries to show time-based events. Never use a value-axis threshold line as a stand-in for a deployment event. [Timeseries overlays and markers](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

A single deployment can also produce multiple signals: pipeline lifecycle events, versions appearing in traces, and change records from integrations. They complement each other but do not automatically share timestamps or meanings.

### Start with Investigation Questions

For example, the lab checkout dashboard needs to answer:

```text
After which change did error ratio/latency start behaving abnormally?
Which version, region, or traffic cohort did the change affect?
Did the pipeline finish while traffic is still hitting the old version?
After rollback, how far have traffic and symptoms recovered?
```

Include only change sources that support those questions in default overlays. A timeline filled with every event in the organization is usually too noisy to spot relevant changes.

## 2. Identify Timestamps of Each Stage

A release can pass through:

```mermaid
flowchart LR
    B[Build artifact] --> S[Deploy started]
    S --> C[Canary starts receiving traffic]
    C --> F[Rollout completed per pipeline]
    F --> O[Post-rollout observation]
    O --> R[Rollback if required by process]
```

Marker definitions must be explicit:

| Marker | Meaning | Does not prove on its own |
|---|---|---|
| Build completed | Artifact was built | Artifact is running in target environment |
| Deploy started | Process began | New version is serving requests |
| First traffic observed | Telemetry recorded the version | All instances finished rolling out |
| Rollout completed | Deploy system's completion condition met | No user cohorts are seeing errors |
| Rollback started/completed | Process reverting to prior version | Traffic, caches, and dependencies fully recovered |

Event names should state the stage, such as "Checkout canary traffic enabled," instead of labeling every event "Deploy." If only one event exists, specify which stage it represents.

### Event Time vs. Ingest Time

Source timestamps should reflect when the change actually occurred per contract, whereas ingest time shows when Datadog received the data. If pipelines or networks deliver late, using receipt time as deployment time can invert the order relative to an error spike.

Use explicit timezones or UTC/ISO 8601, synchronize source clocks, and preserve source time when APIs/integrations support it. Never use the note-taker's laptop clock as a substitute timestamp for system events.

If a timestamp is an estimate, label it as an annotation/estimate. Do not make manual notes look like deployment records with precision the data does not provide.

## 3. Standardize Service, Environment, Version, and Change Identity

The core tags `env`, `service`, and `version` link deployments with metrics, logs, and traces. Datadog reserves `version` for application version and expects distinct code releases to have distinct versions. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

A lab event/release contract:

| Field or metadata | Example | Role |
|---|---|---|
| Service | `checkout-api` | Matches service plotted in metrics |
| Environment | `lab` | Avoids mixing staging/production |
| Version/artifact | `lab-42` | Identifies observed code/config build |
| Deployment/change ID | `checkout-lab-run-42` | Correlates stages of one change run |
| Stage/outcome | `started`, `traffic-enabled`, `completed`, `rolled-back` | Distinguishes lifecycle from outcome |
| Region/cluster if needed | Specific deployment group | Isolates impact scope |
| Owner/source | Emitting team and system | Identifies investigation contact |
| Links | Pipeline, commit, runbook, or change record | Leads to detailed evidence |

This table is a design contract, not an exhaustive API field specification. Map fields according to actual integrations/schemas.

### Version and Deployment ID Can Differ

The same artifact/version may be redeployed multiple times or rolled out across regions. Conversely, a feature flag/config change may leave the code version unchanged.

Use version to compare application build behavior; use change/deployment ID to tie stages of one change together. Do not replace version with request ID or mint new versions per pod just to get more markers.

If multiple systems emit events for one change, record sources and correlation keys to recognize related records. A deployment ID does not automatically give the event API idempotency; pipeline retries can create duplicates without corresponding design.

## 4. Observe Deployments by Version in APM

When a service carries proper version tags, the APM Service page displays active versions, traffic, and errors for comparison. Requests/Errors by version charts can be placed on dashboards. [APM Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

This helps monitor canaries or parallel rollouts: is the new version receiving traffic yet, how does its error rate compare to the prior version, and which endpoints need closer inspection?

### First/Last Seen Are Telemetry Observation Times

APM shows the first and last timestamps of traces carrying a given version. They are evidence the version was observed during that window, not automatically when the pipeline started or finished deploying. [Service deployment information](https://docs.datadoghq.com/tracing/services/service_page/#deployments).

Low traffic, sampling/coverage, or telemetry delays can make observation times differ from pipeline events. When investigating, keep both and explain discrepancies instead of arbitrarily editing timestamps to force alignment.

### Compare with Denominators

A higher error count on the new version may simply mean it serves more traffic. Use requests and error ratios within the same scope/version, units, and aggregations. For latency, specify average vs. percentile and confirm sufficient valid samples.

Example lab metric already carrying a version tag:

```text
sum:lab.checkout.requests{env:lab,service:checkout-api} by {version}.as_count()
```

This metric name is an illustrative custom metric, not a default APM metric. When using real trace metrics, choose exact operations/resources and tags the source provides. Do not assume every dashboard metric can automatically group by version just because traces have that tag.

## 5. Enable Change Overlays for the Target Service

Change Overlays let you toggle a change timeline and overlays on dashboard Timeseries. In the current UI, select Show Overlays and check the selected service. Datadog may suggest the Most Relevant service based on queries; that does not guarantee it is the service the investigator cares about. [Dashboard Change Overlays](https://docs.datadoghq.com/dashboards/change_overlays/).

Steps to apply:

1. Open a dashboard with at least a Timeseries matching the signal to inspect.
2. Select the scenario's timeframe and scope.
3. Enable overlays/timeline if the capability exists on the account/site.
4. Confirm the change timeline's service and relevant filters.
5. Click a change to inspect details and follow source evidence.

On multi-service dashboards, pick the service intentionally. An overview dashboard heavy on API A widgets can cause auto-selection to pick A while the spike sits in dependency B.

### Do Not Assume Every Change Type Appears Automatically

Change Tracking ingests change types from corresponding sources/integrations: deployments, feature flags, configuration, databases, scaling, and others with distinct collection requirements. Check each type's source and prerequisites. [Tracked change types](https://docs.datadoghq.com/change_tracking/change_types/).

Enabling overlays only changes how existing data is viewed; it does not create uncollected change history. If a team has not enabled or sent config change sources, an empty timeline does not prove no config change happened.

### Change Tracking Can Also Be a Data Source

Beyond overlays, Change Tracking can power supported dashboard or Notebook widgets. Filter by service and required criteria; choose graphs/tables/lists suited to high change density. [Change Tracking widgets](https://docs.datadoghq.com/change_tracking/#widgets).

Keep performance charts beside a linked change table when overlays grow too dense. The goal is stepping from anomalies to change details, not piling vertical bars across every chart.

## 6. Add Event Overlays Using Queries

On Timeseries, open the editor, locate Event Overlays, choose Add Event Overlay, and enter a tested query. Overlays add context to Timeseries data sources, not only metrics. [Event overlays in graph queries](https://docs.datadoghq.com/dashboards/querying/#event-overlays).

### Test Queries in Events Explorer First

Start with a simple query:

```text
service:checkout-api env:lab
```

Narrow using tags from the lab event source, for example:

```text
service:checkout-api env:lab change_kind:feature_flag
```

`change_kind` is a custom tag in the later example, not a required field across all integrations. Inspect actual events to see available tags/attributes and use exact syntax.

Events Explorer uses search syntax similar to logs: Boolean operators, `key:value` tags, and `@` attributes when needed. Current source syntax looks like `source:jenkins`; do not copy legacy event-stream syntax from old dashboards/scripts without checking. [Events search syntax](https://docs.datadoghq.com/events/explorer/searching/), [Event query migration](https://docs.datadoghq.com/events/guides/migrating_to_new_events_features/).

For tag searches, you can also use explicit syntax matching submitted tags:

```text
tags:(service:checkout-api AND env:lab)
```

Add conditions only when you know the data carries those fields. Querying for titles containing "deploy" can miss deployments named differently by an integration or catch an alert mentioning deployment.

### Use Template Variables While Still Reading Expanded Queries

Overlays must follow the graph's service/environment. Select variables in the editor per supported mechanisms; Timeseries docs show forms like `tags:$<TEMPLATE_VARIABLE>` to filter events by variables. [Timeseries event overlay configuration](https://docs.datadoghq.com/dashboards/widgets/timeseries/#event-overlay).

After switching environment/service, check both metric queries and overlay queries. A graph switched to lab with an overlay still showing production creates false hypotheses about unrelated changes.

Do not assume dashboard version selection always makes a good filter for all events. Comparing old vs. new builds may require rollout and rollback events carrying different version tags. Keep visibility intentional and document exceptions.

### Pick a Readable Subset

If one deploy emits thousands of pod events, avoid overlaying all of them on an error-ratio graph by default. Use release-level changes for primary markers, keep pod details in another view, and link from the change record.

Pair with an event table/list in the same scope to read titles, timestamps, sources, and links. A bar on a graph is only an entry point; event details reveal its stage/outcome and origin.

## 7. Send Custom Change Events When No Integration Fits

Prefer native change/integration sources first. If custom events are needed, design schema, timing, and correlation, then use the current Events API for the right site.

Current docs guide new implementations toward Events V2; V1 endpoints are deprecated and retained only for previously using organizations. V2 uses category-specific schemas and dedicated intake endpoints, so do not just bump a version number in an old V1 URL. [Post an event API](https://docs.datadoghq.com/api/latest/events/post-an-event/).

### Example: Feature Flag Change for a Canary

The illustrative payload below describes raising a flag from 10% to 50% in lab. It does not claim a full code deployment finished, nor prove observed traffic split equals exactly 50%.

```json
{
  "data": {
    "type": "event",
    "attributes": {
      "category": "change",
      "integration_id": "custom-events",
      "title": "Checkout lab canary flag increased to 50 percent",
      "timestamp": "2026-11-29T03:00:00Z",
      "tags": [
        "env:lab",
        "service:checkout-api",
        "version:lab-42",
        "change_kind:feature_flag",
        "change_stage:traffic-enabled"
      ],
      "attributes": {
        "changed_resource": {
          "type": "feature_flag",
          "name": "checkout_canary"
        },
        "impacted_resources": [
          {"type": "service", "name": "checkout-api"}
        ],
        "prev_value": {"percentage": 10},
        "new_value": {"percentage": 50},
        "change_metadata": {
          "change_id": "checkout-lab-run-42",
          "stage": "traffic-enabled"
        }
      }
    }
  }
}
```

The timestamp in this payload is an example; replace it with the actual change time when applying. V2 uses ISO 8601 and enforces API age limits on events; never replay a fixed historical payload arbitrarily.

Custom change schemas specify supported resource types. Do not arbitrarily set `changed_resource.type=deployment` if the endpoint/version does not define that value. Use corresponding deployment sources/integrations for code deployments, or accurately model a configuration/feature-flag change under the right schema.

`change_id`, `stage`, `change_kind`, and `change_stage` are lab conventions in this example. Impacted service fields anchor changes to the right place; merely mentioning a service in the title may not build the relationship Change Tracking needs.

### Pipelines Must Record Accurate Outcomes and Handle Delivery Errors

Emit events according to real deployment stages; never emit "success" from the build step before rollout happens. If a workflow fails or cancels before traffic, record that state instead of emitting completed events in every cleanup branch.

A send timeout does not prove the intake missed the payload. Before retrying, understand API/integration grouping and deduplication semantics and keep correlation stable. Do not assume a custom `change_id` acts as an idempotency key on its own.

Log event publishing failures to track timeline coverage. A successful release missing an event must be distinguished from a release that never ran. If the organization treats publishing as mandatory, handle it per pipeline policy; never silently drop failures and treat the timeline as complete history.

### Keep Events Compact and Navigable

Events should carry identity and required links, not entire CI logs, environment dumps, access tokens, or customer data. Link to appropriately permissioned commits, pipelines, or runbooks.

If one change impacts multiple services, follow source/schema support for impacted resources and keep scope clear. Never emit a generic "production deploy" title expecting every dashboard to guess what applies.

## 8. Synchronize Time Ranges and Display Context

Set graphs and timelines to a range covering both before and after the change. For specific investigations, use a fixed range and explicit timezone; a "Past 1 hour" link opened late may no longer include the deployment.

An investigation Notebook should record:

```text
Scope: env:lab, service:checkout-api, region/version if applicable
Timeframe and timezone:
Event/change source and timestamp meaning:
Change/deployment IDs:
Metric queries, units, and aggregations:
Links to change details, log/trace examples:
```

Verify widget local/global time. An overlay missing an event could reflect an event outside the time range, ingest delay, or wrong query scope—not necessarily a broken emitter.

If using Compare Time for before/after or prior cycles, keep traffic mix and operational conditions in mind. Comparing a low-traffic hour against peak hours and blaming the difference on a deployment lacks evidence.

## 9. Evaluate Rollout Impact Using Multiple Lines of Evidence

A change marker narrows the investigation window. Concluding a change caused an issue requires connecting affected cohorts and failure mechanisms.

Recommended sequence:

1. Identify the change stage and source timestamp.
2. Verify which version/group started receiving traffic.
3. Compare traffic, error ratio, and latency across matching groups.
4. Open logs/traces in the relevant window to find concrete failures.
5. Check concurrent changes in dependencies, configs, or feature flags.
6. Document hypotheses, confidence levels, and next verification steps.

### Canaries Require Proper Cohort Comparison

Comparing a canary against the active baseline in the same window reduces some time-based load differences, yet you still must check routing, request types, regions, and user data. A canary receiving only a special subset may see a different workload than the baseline.

A low-traffic canary lacks sufficient data to draw firm conclusions from p99 or tiny error counts. Record volume and observation window, using identical error/latency definitions across versions.

If a new flag touches only 10% of traffic, service-wide averages can hide its impact. Find matching cohorts/tags or request context where collected, instead of glancing at one average line and declaring the rollout impact-free.

### Rolling Deployments Have Overlap Phases

In a rolling rollout, multiple versions operate simultaneously. A pipeline "completed" event does not prove all metrics, logs, or background jobs switched versions instantaneously.

Inspect per-version traffic shifts and instance/region scope. If a graph filters only the new build while overlays omit region, it is easy to blame another region's errors on the viewed deployment.

### Rollback Is Another Change to Observe

Mark rollbacks with their own event/stage while linking back to the original deploy. Then verify traffic shifts back to the desired version and check which groups recover.

Post-rollback recovery adds evidence, yet still check caches, database changes, or concurrent operations. A migration or data mutation may not revert merely by running the old binary.

Never let the marker closest to a spike automatically pick root cause or greenlight further rollout. Impact analysis and action must follow service operational procedures.

## 10. Illustrative Scenario on One Timeline

Suppose the lab timeline unfolds as:

| Time | Hypothetical event |
|---|---|
| 10:00 | Pipeline starts deploying `lab-42` |
| 10:02 | APM begins observing requests on new version |
| 10:03 | Canary flag widens serving scope |
| 10:04 | Error ratio rises in one region |
| 10:05 | Connection pool config change also occurs |
| 10:08 | Rollback starts |
| 10:10 | New version traffic drops; errors persist in one cohort |

From the table alone, you cannot conclude whether the code deploy or config change was the cause. Ask:

- Did errors appear in the new version before 10:05, or only after the config change?
- Did the old version in the same region show the same error?
- Do failing requests traverse the newly changed dependency?
- After rollback, which version/config is running in the still-failing cohort?
- Does the timeline use event time or receipt time, and are clocks synchronized?

A trace showing a connection-pool timeout, tagged with matching service/version/region and correlated request logs, supports deeper investigation. Still, one sample trace does not prove every request shares the same cause.

### Read Graph Resolution Correctly

If metrics roll up into 5-minute buckets, a point placed at bucket start can represent many instants inside. Event timestamps may be second-accurate while metric graphs lack that resolution.

Zoom in to inspect remaining granularity and check bucket boundaries before claiming errors started "a few seconds before deployment." Also distinguish a partial trailing bucket from a stabilized segment.

When stating findings, match precision to data: "error ratio rose in the bucket containing the canary expansion" is more accurate than "the flag definitely caused errors at this exact second" when finer data is unavailable.

## 11. Troubleshoot Marker Display Issues

| Symptom | Where to check |
|---|---|
| Event appears in Explorer but not on graph | Time range, overlay query, tags, permissions, and widget config |
| Change Overlay selects wrong service | Most Relevant auto-selection and current service search |
| Lab graph shows production events | Env/service variables and expanded overlay filters |
| Marker appears far after the spike | Source event timestamp, receipt time, timezone, and ingest delay |
| Pipeline time differs from APM first seen | Stage semantics, traffic/coverage, and telemetry delay |
| One deploy creates multiple identical bars | Multiple sources/stages, publish retries, or unconfigured grouping/dedup |
| Redeploying same version is hard to see in APM | Version history is not full pipeline run history; need change lifecycle |
| Only build events visible, rollout unclear | Emitter does not describe serving stages |
| Opened event lacks service association | Source tags, impacted resources, or schema |
| Some users cannot view details/links | Permissions in Datadog and target pipeline/repository systems |

When events arrive late, verify whether omitting timestamp caused the API to fall back to receipt time. With V2, use the schema's exact timestamp format; do not reuse legacy V1 POSIX fields assuming identical semantics.

If dashboards are managed via API/IaC, check current schemas when editing overlays. Timeseries docs mark the legacy `events` field deprecated in favor of overlay request types; update source configs rather than editing the UI only to be overwritten on the next apply. [Timeseries API schema](https://docs.datadoghq.com/dashboards/widgets/timeseries/#api).

### Verify Change Source Coverage

An empty timeline may mean zero changes occurred, or that sources were not enabled, pipelines failed to send, tags mismatched, events were rejected, or viewers lacked permissions. Verify emitters and ingested records before asserting "no deploys occurred."

Never alter timestamps or scopes just to align an overlay right next to a spike. If a source record is wrong, fix it through an auditable workflow; if only an estimated note exists, keep it clearly distinct from automated events.

## 12. Hands-On Exercise: Annotating a Lab Change

Use a lab dashboard and service with metrics/traces you are permitted to view. Production deployments or live customer flag changes are not needed for this exercise.

### A. Choose One Metric and One Change Type

For example, select error ratio or latency for `checkout-api` and a lab canary/feature-flag change. Record service/env, metric contract, event source, version/change ID, and timestamp meaning.

If using simulated data, state explicitly that it is lab data. If no change source is configured, complete the query/schema design and mark execution unverified; never invent fictional markers and describe them as real deploy history.

### B. Verify Source Data Before Overlaying

Locate the event/change in Explorer or the source view; check title, tags, timestamp, and impacted service. Cross-check against lab pipeline/change records to see which stage ran.

For custom Events V2, check schema and environment endpoint/site before emitting. The payload in this article is a structural example, not a historical event to replay verbatim. Secrets and API credentials never belong in dashboards or Notebooks.

### C. Enable Overlay on the Graph

Pick a fixed time range spanning before and after the change, and add an overlay using a query confirmed to return the target event. If using Change Overlays, check the selected service and available sources.

Click the marker to confirm details match change ID and stage. Test changing env/service variables or viewing a range without events to verify filters and time bounds actually drive results.

### D. Compare Performance Within Appropriate Scope

Inspect traffic/errors/latency by version or matching tagged groups. Record observations before and after the change, alongside correlated logs/traces if available.

Real errors need not be induced. A change that leaves metrics healthy still proves overlays and metadata correlation work; note that it does not test regression detection under failure.

### E. Test One Boundary Case

Choose an applicable lab case: a delayed event carrying source timestamp, two stages sharing one change ID, or redeploying the same version with a new deployment ID. Verify how graphs/details represent it and note investigation caveats.

Do not generate duplicate production events or alter shared configs for illustration. If a case is analyzed only from sample payloads, note explicitly that no live run occurred.

### F. Save an Investigation Notebook

Save the graph with a fixed time range and add a brief narrative: what changed, where it occurred, which metrics shifted, supporting evidence, and unconfirmed items. Notebooks keep fixed-range graphs and prose without retaining raw events/traces indefinitely. [Notebooks](https://docs.datadoghq.com/notebooks/).

Handoff record:

```text
Dashboard/Notebook and owner:
Service/environment/region/version scope:
Metric query, unit, and aggregation:
Change source and schema/integration:
Change/deployment ID, stage, and outcome:
Event time, receipt delay if known, timezone:
Overlay query and verified variables:
Links to pipeline/commit/change details:
Log/trace evidence and coverage limits:
Assessment, confidence level, and next steps:
```

## 13. Maintain Markers as an Operational Data Source

Integrate event/change publishing into release pipelines and monitor delivery errors, schema drift, tag drift, and latency. When changing CI/CD or integrations, verify one lab change end-to-end from source to graph before assuming timelines remain complete.

Keep default overlays concise: a few service-relevant change types, links to details, and ways to expand when needed. As change density grows, add tables/lists rather than rendering every chart unreadable.

The exercise succeeds when the learner identifies the true time and scope of a change, sees it on the graph, navigates to detailed evidence, and separates correlation signals from causal conclusions. Deployments and events then become reliable context alongside metrics, logs, and traces.
