# Collecting Events from infrastructure, CI/CD tools, and applications

A chart shows Checkout latency spiking at 14:05. To investigate, the on-call team needs to know whether around that time there was a deployment, configuration change, feature flag rollout, or node issue.

Events provide contextual milestones to place alongside metrics, logs, and APM traces. Good collection helps answer **what happened, on which object, at what time, and from which source**. Having an event near an error timestamp creates an investigation lead; it does not by itself prove causality.

This lesson belongs to Datadog's Catalog and changes content, focusing on bringing Events from three source groups into a verifiable pipeline: infrastructure, CI/CD, and applications. Scope covers choosing collection paths, normalizing identity, emitting meaningful events, and verifying results.

After this lesson, you can:

- Distinguish operational events from metrics and detailed logs.
- Choose the appropriate integration or custom path for each source.
- Attach service, environment, version, and source info with the right context.
- Read an Events API payload and a DogStatsD example.
- Distinguish build events, deployment records, and change events.
- Verify timestamps, scope, status, and duplicates when events enter Datadog.

All service names, hosts, pipelines, change IDs, and URLs in this lesson are self-constructed examples. Configuration snippets are illustrative only; this lesson does not send events or modify real environments.

## 1. Identifying which events need to be collected

### 1.1. An event is an explainable milestone

Useful examples:

```text
A node transitions to NotReady.
A pipeline finishes a build.
A deployment starts or completes.
Connection pool configuration changes.
A feature flag is enabled for a user group.
A job transitions to a failed state.
```

These are milestones investigators can place alongside quality trends.

An event should be able to answer:

> If an on-call responder reads this entry a few hours later, will they know what changed and which source to open next?

### 1.2. Choosing data by question

| Data | Typical question | Example in Checkout |
| --- | --- | --- |
| Metric | How does a quantity change over time? | Latency, request volume, connection count |
| Log | What are the details of an operation or error? | Timeout details and processing context |
| Trace | How much time went into each step? | Span calling database dominates request duration |
| Event | Which milestone or state transition occurred? | Pool config changed from 20 to 40 |

Do not emit an event for every request just to get more data. Logs and traces are typically better suited for per-execution details.

### 1.3. Three source groups in this lesson

| Source | Desired milestones | Objects to identify |
| --- | --- | --- |
| Infrastructure | Resource changes or status | Cluster, node, workload, host |
| CI/CD | Build, deploy, rollback, or pipeline results | Run, artifact, service, environment |
| Application | Config, feature flags, meaningful state transitions | Changed resource and affected service |

One activity can produce multiple types of data. For instance, a deploy causes CI to finish, workloads to change, and a new version to start emitting APM. Understand which part each milestone describes.

## 2. Choosing collection paths by source

### 2.1. Start from existing integrations

Datadog collects events provided by configured Agents and integrations. Custom events can go through the API, Custom Agent Checks, DogStatsD, or Events Email API. [Send Events to Datadog](https://docs.datadoghq.com/events/ingest/).

Selection diagram:

```mermaid
flowchart TD
    A[Event-generating source] --> B{Suitable integration path exists?}
    B -->|Yes| C[Inspect event types and collection config]
    B -->|Not yet| D[Design custom path]
    D --> E[API or supported mechanism]
    C --> F[Reconcile context and timestamps]
    E --> F
    F --> G[Verify in Events Explorer]
```

Having an integration does not mean all events from that tool are collected. Inspect actual received data and select event types.

### 2.2. Option selection table

| Situation | Option to consider | Evidence needed |
| --- | --- | --- |
| Kubernetes has Datadog installed | Integration/Cluster Agent event collection | Source event and Datadog event match |
| Jenkins already uses Datadog plugin | Events supported by the plugin | Runs and statuses received accurately |
| AWS source has EventBridge | Appropriate Rule and API Destination | Transformed payload and delivery result |
| Application has config changes | Events API or chosen custom path | Timestamp, resource, and affected service |
| Application already has DogStatsD | Event client via Agent path | Event arrives in right org and scope |
| Agent checks local state | Custom Agent Check | Check runs and has genuine milestones to record |

This is a decision table for the practice exercise. There is no need to turn on every path to send the same event type redundantly.

### 2.3. Assigning source responsibility

Example:

```text
Kubernetes:
  primary source for node and pod status.

CI/CD:
  primary source for runs, artifacts, and deployment outcomes.

Application:
  primary source for business configuration changes.

Runtime telemetry:
  verification source for active versions and post-deploy impact.
```

If two sources both emit “deployment completed”, decide whether they complement each other or create duplicates. That decision guides correlation design and duplicate troubleshooting.

## 3. Preparing shared context for events

### 3.1. Service, environment, and version help connect data

Datadog recommends tags such as env, service, version, host, and team to filter and link events with operational context. [Best Practices For Tagging Events](https://docs.datadoghq.com/events/guides/recommended_event_tags/).

Example conventions for this lesson:

```text
service:checkout-api
env:prod
version:2027.02.03
team:checkout-platform
region:ap-southeast-1
event_origin:release-pipeline
```

`region` and `event_origin` here are self-constructed conventions for querying. Verify what values are actually recorded rather than assuming every integration adds them automatically.

### 3.2. Use the agreed service identity

If APM uses `checkout-api` while the pipeline sends `checkout-backend`, on-call responders may miss milestones when filtering by the failing service.

Reconciliation table:

| Location | Expected value in example |
| --- | --- |
| APM service | checkout-api |
| Events service tag | checkout-api |
| Catalog service identity | checkout-api |
| Pipeline deployment service | checkout-api |

Display name “Checkout API” is easier to read yet does not replace technical identity.

For shared resources where the affected service cannot be determined yet, keep the resource identity accurate and describe known scope. Do not arbitrarily assign one service just so all events show up under one filter.

### 3.3. Separate producer from affected object

A pipeline is the milestone producer; the Checkout service is the deployment target.

Internal record example:

```text
Producer:
  release-pipeline.

Affected service:
  checkout-api.

Environment:
  prod.

Run:
  release-042.

Artifact:
  deployed version or digest.

Outcome:
  success, failure, or unknown status.
```

If `service` is set to the CI tool's name, on-call responders filtering by application will struggle to find relevant milestones. Agree on how to represent both producer and target.

### 3.4. Occurrence time and ingestion time can differ

Suppose:

```text
14:00:
  configuration changes in the application.

14:03:
  the sender manages to forward the event.

14:04:
  the on-call engineer opens Events Explorer.
```

To place milestones beside latency, you must know whether the event carries occurrence time or send/receive time.

Record source timestamps in UTC or ISO 8601 with an explicit timezone. Do not convert a timezone-less “14:00” string into an absolute timestamp by guessing.

### 3.5. Distinguish task status from impact level

```text
Build success:
  the build step completed per the tool.

Deployment success:
  deployment completion criteria were met.

Service healthy:
  runtime data satisfies quality conditions.
```

These three conclusions are not identical. A successful build does not prove the application was deployed or that users face no errors.

In messages, describe what was actually confirmed—for example, “rollout completed per deployment controller”—rather than claiming the entire service is healthy without checks.

## 4. Collecting Events from Kubernetes

### 4.1. Check the Cluster Agent path

Datadog recommends using the Cluster Agent for Kubernetes event collection. With Helm, check event collection options and Cluster Agent permissions. [Further Configure the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/configuration/#enable-kubernetes-event-collection).

Illustrative configuration snippet:

```yaml
datadog:
  collectEvents: true
clusterAgent:
  enabled: true
  rbac:
    create: true
```

This is a snippet to compare against your active chart, not a full installation configuration. If managed via Datadog Operator, use the corresponding Operator structure instead of mixing two declaration styles.

### 4.2. Enabling collection does not determine every event type

Operator includes options for the list of collected event types, along with unbundling and collection settings. [Configure the Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

When an expected event is missing:

```text
Does the event exist in Kubernetes?
What kind/reason is it?
Does the collector have permissions and is it running?
Is there an event-type filter?
Are we viewing the right cluster and timeframe?
```

Do not treat a “Cluster Agent running” screenshot as proof all source events arrived completely.

### 4.3. Practice test reading source data

In a practice environment, compare existing events using a read-only command:

```bash
kubectl get events -n <NAMESPACE> --sort-by=.metadata.creationTimestamp
```

Pick a specific event and record its resource, reason, and source timestamp. Then search for it in Datadog by the corresponding resource and time range.

Do not trigger scheduled failures or break production pods just to generate test data. Use an existing event or a permitted test environment.

### 4.4. Do not confuse Kubernetes Events with audit logs

A pod status milestone and a record of who requested a resource change are two different sources.

In Change Tracking, certain types such as Kubernetes scale events require audit logging; backend deployments can also be identified from APM version tags. [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/).

Therefore, finding “who changed replicas” may require a different source than just looking at a pod reporting Unhealthy. Choose the source matching the question to answer.

## 5. Collecting milestones from cloud platforms

### 5.1. Preserve the meaning of source events

Examples of cloud activities to track:

```text
Changing configuration of a resource.
Scaling an instance group.
A resource entering an abnormal state.
Completion of a service deployment operation.
```

Do not assume every cloud notification is an error. Identify resource, action, outcome, and impact level before normalizing.

### 5.2. EventBridge API Destinations

Datadog documents sending events from EventBridge via API Destinations, using an input transformer to convert payloads to the format accepted by Events API. The events destination differs from log intake. [Sending Events and Logs with Amazon EventBridge API Destinations](https://docs.datadoghq.com/logs/guide/sending-events-and-logs-to-datadog-with-amazon-eventbridge-api-destinations/).

Flow:

```text
AWS event source
  → EventBridge rule
  → input transformer
  → Datadog event intake
  → Events Explorer
```

Rule filters should reflect the milestone types chosen for collection. Do not forward an entire bus into a generic message that strips out the resource and change type.

### 5.3. Check at each hop

For a permitted test event:

1. Confirm the original event.
2. Check which rule matched.
3. Inspect the transformed payload.
4. Check delivery result or errors.
5. Search for the event in Datadog.
6. Reconcile timestamp, resource, and tags.

If a dead-letter queue is used per source design, treat it as a place to investigate forwarding failures. Do not assume an event entering the bus automatically appears in Explorer.

## 6. Collecting Events from CI/CD

### 6.1. Start from a known job lifecycle

A pipeline may have these steps:

```text
Checkout source
  → build
  → test
  → create artifact
  → deploy
  → post-deploy verification
```

The team must decide which milestones hold investigative value:

| Milestone | What was confirmed |
| --- | --- |
| Build started | Build job began |
| Build completed | Build produced an outcome; check success/failure |
| Deployment started | A deployment attempt started |
| Deployment completed | Completed per defined criteria |
| Rollback completed | Reverted to state/version per procedure |
| Post-deploy validation failed | Post-deploy checks did not pass |

Do not emit the same “release succeeded” for every step.

### 6.2. Jenkins integration example

Datadog's Jenkins plugin sends metrics, events, and service checks; it can route via the Agent or HTTP. Events include BuildStarted, BuildCompleted, and other categories. Logs and CI Visibility are separate configuration options. [Jenkins integration](https://docs.datadoghq.com/integrations/jenkins/).

Before relying on the data:

```text
Confirm the right Jenkins instance.
Choose the right Datadog site.
Check the delivery path.
Check which jobs are included/excluded.
Reconcile one completed run.
Inspect tags and actual outcomes in the event.
```

A job excluded in configuration will not automatically produce milestones just because the plugin is installed.

### 6.3. A build event is not automatically a deployment record

Suppose a pipeline build finishes yet the deploy step is skipped due to branch conditions. Emitting “deployment completed” when the build finishes writes false history into the timeline.

Self-constructed rule for this lesson:

```text
Only record a deployment milestone after:
  knowing the target service and environment;
  an actual deployment occurred;
  knowing the artifact or version;
  confirming the result of the deploy step.
```

If a pipeline fails midway, reflect failure or incomplete status. Do not let a branch that only emits success produce biased history.

### 6.4. Dedicated deployment paths

DORA Metrics supports deployment data sources from APM Deployment Tracking or the DORA API/CLI. For API/CLI, service info and start/end timestamps are required; Git metadata adds change-analysis capabilities. [Set up DORA Metrics](https://docs.datadoghq.com/delivery_performance/dora_metrics/setup/).

A generic record in Events Explorer does not automatically become complete DORA data.

Similarly, to track runtime deployments via APM, naming and version tags matching that source are required. Choose the collection path based on the product and question you intend to answer, rather than treating every endpoint containing the word “event” as interchangeable.

## 7. Sending config or feature flag changes from applications

### 7.1. Choose events with investigative value

Examples:

```text
Connection pool:
  limit changed from 20 to 40.

Feature flag:
  enabled for a user cohort.

Routing:
  shifted a portion of traffic to another backend.

Job:
  a data sync run transitioned to failed status.
```

Do not send entire config blobs full of details unhelpful for investigation. A concise description plus a link to view the change is usually clearer than a huge payload.

### 7.2. Current Events API v2

The v2 submission endpoint uses `event-management-intake.<DD_SITE>/api/v2/events`, supporting categories `change` and `alert`. For change, `changed_resource.type` accepts `configuration` or `feature_flag`. Timestamps use ISO 8601 with an 18-hour age limit. [Post an event](https://docs.datadoghq.com/api/latest/events/post-an-event/).

Do not invent `deployment` into that enum. For deployments, use the dedicated path or specifically designed milestone mechanism.

### 7.3. Illustrative payload for connection pool configuration

```json
{
  "data": {
    "type": "event",
    "attributes": {
      "category": "change",
      "integration_id": "custom-events",
      "title": "Checkout connection pool updated",
      "message": "CHG-DEMO-091: pool limit changed after approval.",
      "tags": [
        "service:checkout-api",
        "env:staging",
        "team:checkout-platform",
        "event_origin:config-controller"
      ],
      "attributes": {
        "author": {
          "name": "config-controller",
          "type": "automation"
        },
        "changed_resource": {
          "name": "checkout-db-pool",
          "type": "configuration"
        },
        "impacted_resources": [
          {
            "name": "checkout-api",
            "type": "service"
          }
        ],
        "prev_value": {
          "max_connections": 20
        },
        "new_value": {
          "max_connections": 40
        },
        "change_metadata": {
          "change_id": "CHG-DEMO-091",
          "run_url": "https://ci.example.com/runs/091"
        }
      }
    }
  }
}
```

Structure verified against [Events API v2](https://docs.datadoghq.com/api/latest/events/post-an-event/). The example omits timestamp to use ingestion time; delayed data needs the accurate occurrence time.

Resource names, service, and contents in the payload are invented by this lesson. In practice, `impacted_resources` should reflect actual affected services, not just the sending tool.

### 7.4. Illustrative HTTP command

Suppose the payload is prepared in a practice file:

```bash
curl --fail-with-body --request POST \
  "https://event-management-intake.${DD_SITE}/api/v2/events" \
  --header "Content-Type: application/json" \
  --header "DD-API-KEY: ${DD_API_KEY}" \
  --header "DD-APPLICATION-KEY: ${DD_APP_KEY}" \
  --data-binary @event.json
```

Variables must be supplied from the sending environment's appropriate configuration. Never put credentials inside an event.

This is an example for reading, not an executed operation. Use your practice organization's site; even a successful HTTP response must be verified by locating the ingested event.

### 7.5. Do not mix schemas across ingestion paths

DogStatsD and Custom Agent Checks have their own field names, not the v2 JSON structure above. When migrating from an old example or another library, stick strictly to the contract of the active path.

A sender should have brief documentation:

```text
Delivery path:
  Events API v2.

Category:
  change for confirmed configuration changes.

Source:
  config-controller.

Time:
  explicitly chosen occurrence time or ingestion time.

Verification:
  valid schema and event appears in right scope.
```

Avoid turning an unfamiliar field into a tag merely to make the request pass validation.

## 8. Sending application events via DogStatsD or Custom Agent Check

### 8.1. When DogStatsD fits

If the application already has a DogStatsD path to the Agent, the event client can emit milestones. DogStatsD events use alert types such as error, warning, success, and info; priority is normal or low. [Events with DogStatsD](https://docs.datadoghq.com/events/guides/dogstatsd/).

Below is a Java fragment assuming the client is already configured:

```java
Event event = Event.builder()
    .withTitle("Reconciliation job failed")
    .withText("Run reconcile-042 failed. See the job runbook.")
    .withAlertType(Event.AlertType.ERROR)
    .withTags(
        "service:reconciliation-worker",
        "env:staging",
        "team:finance-platform",
        "event_origin:application"
    )
    .build();

statsd.recordEvent(event);
```

`Event` types and client belong to the corresponding DogStatsD library. Use SDK-appropriate setup and client lifecycle rather than treating the fragment as a complete program.

### 8.2. Emit on meaningful state transitions

A worker polls status every few seconds. If it sends the same “job failed” event after every poll, one failure can generate hundreds of records.

Design pseudocode:

```text
when receiving the result of a job run:
    compare against the known state of that run
    if there is a transition worth recording:
        create event with run identity and outcome
        pass to the chosen sender
    keep detailed logs in the logs pipeline
```

This is a design choice of the example, not a guarantee that every library deduplicates automatically.

### 8.3. Custom Agent Check for local sources

A Custom Agent Check can emit events via `self.event` with a dictionary following the check schema; Agent status shows whether the check ran and how many events it produced. [Events with a Custom Agent Check](https://docs.datadoghq.com/events/guides/agent/).

Suitable when a check already reads local state and needs to record a notable change.

Distinguish between:

```text
Check ran:
  collection process executed.

Check created event:
  a milestone was emitted.

Event appeared in Datadog:
  delivery path and intake verified.

Event is useful:
  context is right and readers can act on it.
```

A check reporting OK status does not mean event content accurately reflects the system.

### 8.4. Applications should not hard-depend on successful delivery

A design proposal for systems needing durability:

```text
Business operation:
  records outcome and change identifier.

Sender:
  reads recorded milestones to forward.

On send failure:
  records state and retries under a bounded policy.

Observe delivery path:
  tracks failures and latency.
```

Implementation depends on architecture. Do not assume a client call guarantees durable storage at the receiving end.

For purely contextual events, a team may accept partial loss per policy. For milestones critical to internal audit or release analysis, durability requirements may differ.

## 9. Normalizing events from multiple sources

### 9.1. Build a minimal contract

Proposal for the practice exercise:

| Element | What to define |
| --- | --- |
| Producer | Which integration or sender generated the data? |
| Event meaning | Which action/state does the milestone describe? |
| Resource | What is the related technical object? |
| Service/environment | Which application scope is impacted? |
| Occurred at | When did the event occur? |
| Outcome | What was confirmed? |
| Reference | Where is the original run, change, or doc? |
| Correlation identity | Which activity do related records belong to? |

This is a contract for humans and emitters. It does not claim every API has identical field names.

### 9.2. Label with consistent semantics

Example conventions:

```text
env:staging
env:prod

service:checkout-api

event_origin:kubernetes
event_origin:release-pipeline
event_origin:application
```

Values must be standardized. If the same environment is written as `production`, `prd`, and `prod`, investigators easily miss data.

However, do not blindly rename source fields. Know which queries and systems depend on existing conventions before changing them.

### 9.3. Use Event Management Pipelines when enrichment is needed

Event pipelines can normalize tags, parse fields, and add context. A pipeline's filter is evaluated before that pipeline's own processors. [Pipelines and Processors](https://docs.datadoghq.com/events/pipelines_and_processors/).

Design example:

```text
Input:
  legacy source writes environment=production.

Normalization:
  maps per agreed convention.

Output:
  env:prod while preserving original source needed for investigation.
```

If a field is only created inside a downstream processor, do not use it in the pipeline selection filter upfront.

One pipeline edit can affect many events. Prepare sample inputs and expected outputs for both target sources and control samples.

### 9.4. Choose detail level suited to investigation

Frequently filtered info like service, environment, and source type should have consistent formatting.

A unique run identifier or long URL can live in appropriate structured attributes. Not every unique string needs to become a grouping tag for statistics.

A small, clear set of tags is usually easier to verify than a payload stuffed with unused CI environment variables.

## 10. Designing retries and correlation without erasing milestones

### 10.1. Two forms of duplication to distinguish

```text
Transport duplicate:
  the exact same source record resent after a timeout.

Multiple milestones:
  started, failed, retried, and completed
  belonging to the same run or change.
```

Sharing the same `run_id` does not mean every record is a duplicate. They can describe distinct state transitions.

### 10.2. Keep source record identity separate from grouping semantics

Example internal plan:

```text
Operation:
  release-042.

Transition:
  deployment-completed.

Source record:
  release-042/deployment-completed/attempt-1.

Related references:
  commit, artifact, and deployment run.
```

The sender must know which field identifies the same record and which groups related milestones. Do not swap in a fresh timestamp on every retry and treat it as a new event.

### 10.3. Do not treat aggregation_key as an exactly-once guarantee

An aggregation or correlation key must be designed per the active mechanism. Inspect outcomes in Explorer and corresponding alert layers rather than assuming a key prevents every duplicate across every product.

Test cases to include:

- Resending the same source record.
- Two state transitions of the same run.
- Two different runs of the same service.
- Two different resources with the same error type.
- Recovery after a failure.

A key using only the service name can merge distinct activities on-call responders need to separate. Conversely, a random key per retry breaks intended correlation.

### 10.4. Bounded retries with evidence

Handling proposal for a sender:

| Result | Step to consider |
| --- | --- |
| Invalid payload | Fix contract or data; do not endlessly resend the same error |
| Invalid credential/site | Fix sender configuration |
| Rate limit or transient error | Retry with backoff per policy |
| Timeout with unknown receipt | Preserve source identity and check duplicate behavior |
| Past age limit for old timestamps | Log condition and pick appropriate handling process |

Never replace occurrence time with “now” just so an old record bypasses timestamp validation. Doing so corrupts investigation timelines.

## 11. Verifying events in Events Explorer

### 11.1. Start with a narrow scope

Event search supports `key:value`, Boolean operators, and `@` for attributes. [Events Explorer Search Syntax](https://docs.datadoghq.com/events/explorer/searching/).

Example using self-set payload tags:

```text
service:checkout-api env:staging
```

Narrow by agreed origin:

```text
service:checkout-api env:staging event_origin:config-controller
```

For integration sources, take actual source values or attributes from an ingested event before writing filters. Do not assume job names, kinds, or reasons live under the same path as logs.

### 11.2. Inspect details, not just result counts

A found event should be read carefully:

```text
Title:
  does it describe the right milestone?

Time:
  matches source timestamp or shows delay?

Service/environment:
  right object and scope?

Resource/outcome:
  enough detail to distinguish from other events?

Reference:
  opens original run or change?

Producer:
  clear which path sent it?
```

“One result found” only proves data matched the filter used. Compare contents against the source.

### 11.3. End-to-end verification table

| Hop | Practice evidence |
| --- | --- |
| Source emitter | Run/resource/change existed |
| Payload | Content and timestamp follow contract |
| Forwarding | Delivery result or sender logs/metrics |
| Intake and processing | No schema errors or unexpected transforms |
| Explorer | Exact event located |
| Investigation | Event links to source and related telemetry |

If a hop is missing, mark what remains unverified. Do not equate “HTTP success” with “event has complete context”.

### 11.4. Place events alongside charts while respecting inference limits

Events can be used in dashboards and overlays to view milestones alongside data trends. [Using Events](https://docs.datadoghq.com/events/guides/usage/).

Example timeline:

```text
14:00  Deployment started.
14:03  Rollout completed.
14:05  Latency increased.
14:07  Logs show database timeouts.
14:10  Configuration adjustment applied.
14:13  Latency decreased.
```

This sequence suggests investigative directions. Concluding root cause still requires data on traffic scope, versions, dependencies, and post-change behavior.

An event sent by a user may describe an assessment. Distinguish human descriptions from source-confirmed facts.

## 12. Investigating when data does not match expectations

### 12.1. Event not found

Check in order:

```text
Right Datadog site and organization?
Search range covers occurrence time?
Did the source actually generate an event?
Does payload satisfy the delivery path's contract?
What outcome or error did the sender report?
Is any integration/pipeline filter involved?
Do actual tags match the query used?
```

Gradually remove uncertain filters to locate where the event sits. Do not build a second sender before knowing why the first path did not work.

### 12.2. Event exists yet has the wrong service

Check where service is set:

- Integration configuration.
- Pipeline or application payload.
- Resource-to-service mapping.
- Normalization processors.
- Relevant naming or remapping rules.

If one pipeline deploys multiple services, do not hardcode all events to the first service in the list.

### 12.3. Event appears at the wrong timestamp

Inspect:

```text
Source timestamp and timezone.
Seconds vs milliseconds if delivery path uses epoch.
Occurrence time vs send time.
Queue or sender latency.
Any timestamp remapping rules.
```

With the v2 payload in this lesson using ingestion time, a sender delayed by several minutes will not automatically preserve the exact occurrence milestone. Decide timestamps based on purpose.

### 12.4. Sudden spike in event volume

Hypotheses:

- A check repeatedly emits the same state.
- CI retries and re-emits milestones.
- Integration and custom sender both report the same activity.
- Source rule broadened unexpectedly.
- A real incident triggers many resource transitions.
- Correlation key or source labels no longer distinguish records properly.

Inspect source, run/resource count, and timestamps before cutting collection. Increased data may reflect real behavior needing investigation.

### 12.5. CI/CD milestone exists yet deployment does not appear in the intended product

Confirm you sent the right data type for the target use case. A generic application event does not automatically carry full DORA deployment semantics or runtime deployment tracking.

Read the target product's schema and setup docs, keeping a source-mapping record to avoid sending the same JSON to multiple different endpoints.

## 13. Controlling volume by usage value

### 13.1. Collect milestones; keep details in the right sources

Proposal for Checkout:

```text
Events:
  deployments, config changes, feature flags,
  critical job state transitions.

Logs:
  step-by-step execution details and errors.

Metrics:
  activity volume and impact level.

Traces:
  execution paths and dependencies.
```

This split keeps the event stream readable with clear milestones while preserving links to detailed evidence.

### 13.2. Monitor the delivery path as an operational component

A critical sender needs an owner and regular checks:

- When was the last successful delivery?
- Are there recurring send failures?
- What is the latency from source to destination?
- Are queues or records waiting too long?
- Who manages credentials and endpoints?
- Who fixes the contract when the source tool changes?

Checking only the count of source-emitted events is insufficient if the forwarding path can fail.

### 13.3. Avoid turning every event into a notification

Collection preserves context. Alerting decisions require separate conditions and handlers.

Event monitors can alert on events matching a query; they do not alert on monitor events to avoid loops. [Event Monitor](https://docs.datadoghq.com/monitors/types/event/).

A valid config change may only belong on a timeline. A production deployment failure may need an on-call responder. Do not assign the same urgency to every milestone.

## 14. Three-source practice exercise

### 14.1. Prepare scope

Use a test environment:

```text
Service: checkout-api
Environment: staging

Source A:
  an existing Kubernetes event.

Source B:
  a CI run with a known outcome.

Source C:
  a hypothetical connection pool config change.
```

No real deployment or fault injection is needed if the exercise is design-only. Historical data and illustrative payloads may be used.

### 14.2. Write a mapping table

| Source | Source time | Resource/run | Service | What was confirmed | Delivery path |
|---|---|---|---|---|---|
| Kubernetes | Taken from event | Specific resource | Identified if present | Reason and status | Integration |
| CI/CD | Run/deploy milestone | Run ID | checkout-api if accurate | Separate build/deploy | Plugin or dedicated path |
| Application | Config change milestone | checkout-db-pool | checkout-api | Before/after values | Events API |

For each row, note missing fields. Do not put placeholders into verification results and report the data link as verified.

### 14.3. Prepare acceptance criteria

```text
Source:
  generates the right milestone.

Content:
  accurately describes action and outcome.

Identity:
  service, environment, and resource match.

Time:
  occurrence milestone and any delay are known.

Query:
  retrievable with designed filters.

Investigation:
  can open original source and related data.

Duplicates:
  understands difference between retries and state transitions.
```

### 14.4. Test control scenarios

Before expanding, check:

1. Staging events are not mistaken for production.
2. Successful builds without deploys do not create fake deploy milestones.
3. Two distinct runs are not merged into one activity.
4. Retries of the same record follow policy.
5. Late-arriving events still have accurately interpreted timestamps.
6. Temporarily interrupted sources provide evidence for investigating the delivery path.

Automation for every case is not needed immediately. Know expected outcomes and owners when discrepancies occur.

### 14.5. Handoff template

```text
Event source and owner.
Collected milestone types.
Resource/service/environment.
Collection path and contract version.
Timestamp convention.
Source identity and correlation method.
Verification query in Explorer.
Links to original run or documentation.
Completed reconciliation results.
Limitations and remaining work.
```

## 15. Common misconceptions

| Misconception | Appropriate understanding |
| --- | --- |
| Installing the Agent provides every needed event | Check integrations and actually collected event types |
| Every event is an error | Many events simply record normal changes or results |
| Events replace logs/traces | They provide milestones and links to details |
| Build success means deployment succeeded | Confirm the actual deployment step |
| Generic events automatically populate complete DORA metrics | Product-supported deployment sources are required |
| Tagging service with the CI tool name is always right | Separate producer from impacted service |
| Catalog names automatically fix event tags | Check naming and payload/normalization |
| Every event schema uses the same fields | API, DogStatsD, and Agent Checks have distinct contracts |
| aggregation key guarantees never duplicating | Design and test the specific correlation mechanism |
| HTTP success finishes verification | Locate and read the actual event at destination |
| Not seeing events means no changes occurred | Could be source, forwarding, or query issues |
| Event before latency spike proves causality | Additional evidence of scope and progression is needed |
| Sending as many milestones as possible is always helpful | Pick data that serves investigative questions |

A valuable Events pipeline connects **emitter → accurate identity and time → meaningful content → queryable result**. When infrastructure, CI/CD, and application milestones share context with metrics, logs, and traces, operations teams gain a clearer foundation for investigating errors and assessing change impact.
