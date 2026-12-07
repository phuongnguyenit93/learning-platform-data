# Collecting Metrics, Events, Tags, and Logs from the Cloud

A cloud service can provide CPU charts, maintenance notices, environment labels, and error logs. These signals describe the same system, yet they differ in how they are generated, transported, and verified.

In Datadog, a successfully connected cloud integration does not mean metrics, events, tags, and logs have all arrived completely. For instance, you might see VM CPU without application logs, see an integration error event without resource-change events, or have metrics without expected business tags.

This lesson belongs to the **Cloud and Serverless** section of the Datadog curriculum. You will design collection paths, verify data from source to destination, and correlate signals to investigate the system. The focus is operational data quality: knowing what data exists, where it comes from, when it arrives, and what is still missing.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish the roles of metrics, events, tags, and logs in a cloud investigation scenario.
- Map separate paths for each data type from AWS, Azure, or Google Cloud into Datadog.
- Understand why collecting metrics via cloud APIs does not automatically create log paths or application instrumentation.
- Verify metrics, events, tags, and logs using evidence at the source.
- Distinguish non-emission of data from data loss, delayed data, and faulty queries.
- Reduce redundant collection, detect duplicate delivery paths, and monitor pipeline health.

You can practice on a single cloud. Comparisons across the three clouds highlight common patterns without assuming they share identical architectures or configuration syntax.

## 2. Four Data Types Answer Four Groups of Questions

| Data Type | Primary Question | Examples | Key Reminder |
|---|---|---|---|
| Metrics | What is the level, trend, or rate? | CPU, queue depth, error count, processing duration | Understand unit, metric type, and aggregation |
| Events | What notable change or occurrence happened? | Maintenance, deployment, config change, integration error | An event needs a clear source, timestamp, and target |
| Tags | Which resource, environment, or team does the data belong to? | Production env, project, region, owning team | Provide filtering/grouping context; support varies by source |
| Logs | What are the details of each operation or error? | Exception message, task result, access record | Need a log producer, forwarding path, and matching processing config |

Suppose a payment queue grows continuously:

- Metrics show when queue depth started rising.
- Events may show a deployment change just occurred.
- Tags narrow the view to the relevant service and environment.
- Logs reveal tasks rejected due to a specific permission or data error.

No single data type proves the full root cause on its own. They corroborate one another.

### 2.1. One Activity Can Be Represented by Multiple Signals

A configuration change can appear in an audit log and also be ingested into Datadog as an event if the corresponding event path is configured.

However, **a log record describing an event** and **an event in Events Explorer** are two different ways of storing and using data. Forwarding audit logs into Log Management does not prove you will find each of those records in Events Explorer.

Similarly, a metric counting deployments does not replace the details of each deployment. The number “3” does not tell you who deployed, which version, or what changed.

## 3. Map Data Paths Before Enabling Collection

The diagram below shows categories of paths, not a guarantee that every cloud exposes every branch identically:

```mermaid
flowchart LR
    A[Cloud resources and services] --> B[Cloud monitoring API]
    B --> C[Cloud integration]
    C --> D[Metrics and metadata]

    A --> E[Notification or change source]
    E --> F[Appropriate event collection path]
    F --> G[Events Explorer]

    A --> H[Log source]
    H --> I[Router or forwarder]
    I --> J[Log intake and processing]
    J --> K[Log Management]

    D --> L[Investigation by resource and time]
    G --> L
    K --> L
```

For each path, record five elements:

1. **Source:** which service emits the data?
2. **Permissions:** which identity reads or forwards the data?
3. **Scope:** which account, subscription, project, region, and resource types are selected?
4. **Transport:** which API polling, stream, topic, storage, or forwarder is involved?
5. **Verification target:** where will the metric, event, or log be looked up?

For instance, a log path can operate even if cloud metrics are disabled, because logs are forwarded by an independent forwarder. Conversely, metrics can keep working when the log path's credentials are wrong.

Without separating these paths, it is easy to use one component's status to draw conclusions about the whole system.

## 4. Prepare a Source and Purpose Table

You do not need to collect all available data. Start from an operational question.

Suppose the checkout team needs to determine why payment-processing tasks are slow. A planning table could be:

| Signal | Initial Selected Source | Purpose | Verification Method |
|---|---|---|---|
| Metrics | Queue service and worker execution service | Distinguish queue buildup from insufficient processing capacity | Cross-check resource metric in cloud console |
| Events | Related deployment or configuration changes | Place changes on the same timeline | Trigger or pick a recorded change |
| Tags | Cloud identifiers and operational labels | Scope investigation to checkout production | Compare source tags with received data |
| Logs | Task execution errors for selected resource group | Find specific error messages and codes | Emit a verification log with marker ID |

The table should also include owners. A metric-reading identity and a log forwarder may be managed by two different teams.

In phase one, pick one active resource and one out-of-scope control resource. This tests both “getting what is needed” and “not accidentally collecting what was excluded.”

Do not use display names as unique identifiers. Record account ID, subscription ID, or project ID alongside the cloud-appropriate resource ID.

## 5. Collecting Metrics: Check Semantics Before Comparing Charts

### 5.1. Cloud-Pulled Metrics Differ from In-App Metrics

Cloud metrics reflect what the cloud service publishes. They are useful for VMs, managed databases, queues, load balancers, or serverless functions.

In AWS, the integration can collect CloudWatch metrics without installing the Agent on EC2. That data differs from in-workload observability provided by the Agent or instrumentation. The AWS integration also supplies supported event types and tagging details per configuration. [Datadog AWS Integration](https://docs.datadoghq.com/integrations/amazon_web_services/).

For example, cloud-published CPU can show a resource under load, yet cannot directly indicate which Java method consumes CPU. Answering that requires appropriate in-application signals such as tracing or profiling.

For serverless, do not expect a traditional host to always exist for filtering data. Use the function, service, project, subscription, or resource ID identifiers the collection path actually supplies.

### 5.2. Verify Five Properties of a Metric

| Property | Verification Question |
|---|---|
| Name and source | Which measurement does the metric represent and which integration produced it? |
| Unit | Percent, bytes, seconds, milliseconds, or counts? |
| Metric type | Is it displayed as gauge, count, rate, or another type? |
| Interval and statistic | Average, sum, maximum, or percentile over what interval? |
| Dimensions/tags | Which resources and dimensions make up this series? |

Metric type affects querying and visualization. For example, count describes occurrences in an interval, whereas rate describes frequency over time. Do not manually alter metric type metadata just to make a chart resemble the cloud console; changing the type can affect existing queries. [Metric Types](https://docs.datadoghq.com/metrics/types/).

Example of a comparison mistake:

```text
Cloud console:
  total requests in 5 minutes

Datadog:
  requests per second over the same period

Correct conclusion:
  Bring both representations to the same meaning before comparing values.
```

For latency, do not average p95 values across multiple resources and call that the system-wide p95. If the source only emits pre-aggregated statistics, preserve that limitation in your interpretation.

### 5.3. Latency Is a Property of the Entire Path

A data point typically passes through several milestones:

```text
t0: activity occurs
t1: cloud provider publishes data
t2: integration or stream collects data
t3: data arrives and becomes usable in Datadog
```

According to Datadog documentation, the default crawler is described as roughly 10 minutes for AWS (around 3 minutes for RDS), around 2 minutes for Azure, and around 5 minutes for Google Cloud. These are collection intervals, not guaranteed end-to-end latencies. Source publication times and API limits also affect visible data. [Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

When testing, record both the sample timestamp and when you observe it appear. Do not treat a lack of new points seconds after saving configuration as a failure.

A metric emitted only during activity is also unsuitable for verifying a collection path by waiting on an idle system.

## 6. Key Collection Paths per Cloud

### 6.1. AWS: Polling and Metric Streams

CloudWatch metrics can be collected via API polling or CloudWatch Metric Streams with Amazon Data Firehose. Streaming aims to lower latency, yet it does not eliminate the need to pull tags and metadata via APIs.

During transition from polling to streaming, Datadog automatically detects the stream and adjusts polling for the corresponding namespaces. Overlap windows can occur; some slowly published metrics still rely on polling. Therefore, keep integration settings per guidance and verify the transition period rather than turning off all API permissions. [AWS CloudWatch Metric Streams with Amazon Data Firehose](https://docs.datadoghq.com/integrations/guide/aws-cloudwatch-metric-streams-with-kinesis-data-firehose/).

When deciding to use streams, explicitly document:

- Which accounts and regions need lower latency.
- Which namespaces or metrics to include.
- How to confirm the stream is actually delivering data to the destination.
- Which transition period may affect comparisons.
- Who owns Firehose and related components.

Do not look only at a “running” status. A component that is running yet failing to deliver data still creates an observability gap.

### 6.2. Azure: Metrics and Metadata by Granted Scope

The Azure integration discovers resources within permitted scope, collecting Azure Monitor metrics and corresponding metadata, including supported Azure tags. Metrics and resource configuration are separate aspects to distinguish when checking collection outcomes. [Azure Advanced Configuration](https://docs.datadoghq.com/integrations/guide/azure-advanced-configuration/).

Use a sample subscription and resource to verify. If metrics exist while business tags are missing, check the metadata path before concluding metrics for the entire subscription are broken.

In addition, critical Azure integration errors can generate events in Events Explorer, such as when authentication or API calls are impacted. These are **integration health** events; they do not mean all Azure activity has been exported as events. [Monitor the Azure Integration Status](https://docs.datadoghq.com/getting_started/integrations/azure/#monitor-the-integration-status).

### 6.3. Google Cloud: Cloud Monitoring and Independent Log Path

The Google Cloud integration pulls metrics from the Cloud Monitoring API. Required APIs must be enabled on each observed project, along with identity permissions on that scope. Logs use a separate collection path. [Getting Started with Google Cloud](https://docs.datadoghq.com/getting_started/integrations/google_cloud/).

In the lab, do not use “service account authenticates” as proof that every project has metrics. Also verify target projects, read permissions, APIs, and a source metric.

If one project aggregates metrics from multiple projects via a metrics scope, document the source architecture to avoid unknowingly connecting overlapping paths carrying the same resource's data.

## 7. Collecting Events: Define Type and Direction Clearly

### 7.1. Choose Events with Investigative Value

Useful event groups can include:

| Group | Operational Value |
|---|---|
| Maintenance or service health | Explains impact from the cloud platform |
| Resource or configuration changes | Correlates with when the system began behaving abnormally |
| Application deployments | Relates a release to changes in errors or latency |
| Integration errors | Detects when observability itself is impacted |

Do not assume an integration supports all groups. Check the events section and setup path of the specific service in use.

In the manifest, write concrete group names: “resource change events for resource group A” is clearer than “enable cloud events.”

### 7.2. AWS Example: Events Into Datadog vs. Notifications Out to AWS

For AWS App Runner, documentation describes forwarding service state-change and operation events from EventBridge into Datadog using an API Destination and appropriate rule. This is an event path that must be configured separately. [AWS App Runner Integration](https://docs.datadoghq.com/integrations/amazon-app-runner/).

Meanwhile, the integration named Amazon EventBridge also supports sending alert notifications from Datadog to an AWS event bus. Therefore, never infer data direction solely from the word “EventBridge.” [Amazon EventBridge Integration](https://docs.datadoghq.com/integrations/amazon-event-bridge/).

When reading diagrams, always draw the arrow:

```text
Change source in AWS → Datadog Events Explorer

or

Datadog monitor notification → AWS EventBridge
```

Both directions can coexist, yet their acceptance checks and required permissions differ.

### 7.3. Google Cloud Example: Resource Change Events

The Google Cloud integration has a path to collect resource changes from a Cloud Asset Inventory feed via Pub/Sub. You must configure the feed and subscription per guidance, grant the integration identity read access on the subscription, and enable Resource Changes Collection. Corresponding events can be verified under source `google_cloud_asset_inventory`. This is a separate setup to verify, not implied by metrics arriving. [Google Cloud Resource Changes Collection](https://docs.datadoghq.com/integrations/google_cloud_platform/#resource-changes-collection).

For test scope, select a specific resource type or group. You do not need to open a feed for every resource just to prove one event can traverse the pipeline.

### 7.4. Verify an Event

A good check includes:

1. A known change or event.
2. Related resource identifier.
3. Timestamp at the source.
4. Expected event type and data direction.
5. Event received in Datadog with matching verification details.

Seeing many events without correlating one specific event only proves “some event data exists,” not that the path under test works properly.

An event occurring near a metric spike is a causal hypothesis. Use logs, config checks, or other data to corroborate the conclusion.

## 8. Collecting Tags: Keep Context Accurate per Signal

### 8.1. Tags Are Used for Filtering, Grouping, and Correlation

Datadog uses tags as contextual dimensions. Keys like `service`, `env`, and `version` organize application data; `team` denotes ownership. The `key:value` format makes meaning explicit and simplifies grouping. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/).

Illustrative shared team vocabulary:

```text
env:production
service:checkout
team:payments
cost_center:commerce
```

This is an illustrative convention, not a guarantee every cloud source automatically creates all four tags.

Distinguish three activities:

- Applying tags or labels in the cloud.
- The integration fetching and attaching that context to appropriate data.
- Log pipelines or application instrumentation setting needed fields for their signals.

Completing the first step does not prove the latter two are right.

### 8.2. Do Not Force Clouds to Share Identical Source Field Names

A system may span an AWS account, an Azure subscription, and a Google Cloud project. All identify scope, yet they are not the same kind of object.

You can use shared business conventions to group data while keeping native cloud identifiers for investigation. Do not erase or overwrite source identifiers just to make every screen look identical.

The Google Cloud integration adds `project_id` to metrics; other tags depend on metric type and available metadata. Hence, do not assume every metric carries all resource labels. [Google Cloud Integration Tags](https://docs.datadoghq.com/integrations/google_cloud_platform/#tags).

### 8.3. Verify Tags with a Controlled Change

Pick a test resource, note its current tags, and perform an authorized label change in that environment. Then check:

| Checkpoint | What to Record |
|---|---|
| Cloud console/API | Has the new tag actually been saved? |
| Resource metadata in Datadog | Has the new information been discovered? |
| New metrics | Does the tag appear on the target data? |
| New logs | Does the log path carry or enrich that context? |
| Queries | Are you filtering by the exact actual key name and value? |

Do not assume paths update tags simultaneously or rewrite all history. A newly edited tag does not mean older logs must carry the new tag.

If a tag acts as a collection filter, changing the tag can also include or exclude the resource from collection. Treat it as a scope change, not merely a presentation tweak.

## 9. Collecting Logs: Verify Source, Route, and Processing

A complete log path raises at least these questions:

1. Is the service configured to emit the desired log types?
2. Do logs appear at the cloud source?
3. Do the router, subscription, diagnostic setting, or sink select them?
4. Does the forwarder read and send successfully?
5. Does data reach the right Datadog site and organization?
6. After processing, are timestamp, `service`, `status`, and attributes right?
7. Do search and retention policies allow seeing the log in the viewed window?

Creating a forwarder without wiring a source will not make logs appear. Enabling logging at the source without a route to Datadog does not complete the collection path either.

### 9.1. AWS Logs

The Datadog Forwarder is a Lambda used to forward logs from supported sources such as CloudWatch Logs or S3. A log source and matching trigger must exist. For telemetry inside Lambda itself, current guidance prefers the Datadog Lambda Extension for modern serverless capabilities; do not pick the Forwarder simply because everything involves the word “Lambda.” [Datadog Forwarder](https://docs.datadoghq.com/logs/guide/forwarder/).

Another option is Amazon Data Firehose with the Datadog destination, worth considering for high-volume CloudWatch logs. Configure the site-specific endpoint, credentials, buffering, and error or backup handling properly. [Send AWS Services Logs with Amazon Data Firehose](https://docs.datadoghq.com/logs/guide/send-aws-services-logs-with-the-datadog-kinesis-firehose-destination/).

In the source inventory, designate one primary path for the same log set. If both Forwarder and Firehose receive the same source, clearly understand branching rules or potential duplicate delivery.

### 9.2. Azure Logs

For Azure commercial cloud, current automated log forwarding uses components such as Azure Container Apps jobs and storage to orchestrate log forwarding, plus a control plane managing diagnostic settings and forwarders. This approach has evolved across deployment generations; do not treat Event Hub plus Function as the default architecture for every new deployment. [Azure Automated Log Forwarding Setup](https://docs.datadoghq.com/logs/guide/azure-automated-log-forwarding/).

During acceptance, check that the source has diagnostic settings or an appropriate log export mechanism, correct region and intermediate storage, and that the forwarding resource actually processes data.

If a control plane already exists, updating configuration can affect managed scopes. Record affected subscriptions and log sources before making changes.

Do not assume all Azure log types share one setup. Resource logs, application logs, and identity-related sources may need separate configuration steps.

### 9.3. Google Cloud Logs

The path described in Datadog documentation uses Cloud Logging, Pub/Sub, and Dataflow to bring logs into Datadog. Inclusion or exclusion filters govern which logs enter that path. Dataflow handles forwarding with batching and compression using the supported template. [Google Cloud Log Forwarding Setup](https://docs.datadoghq.com/logs/guide/google-cloud-log-forwarding/).

When checking, separate the stages:

```text
Do logs exist in Cloud Logging?
    ↓
Are logs selected into the export sink?
    ↓
Does Pub/Sub receive data and have a consumer?
    ↓
Does Dataflow process and send successfully?
    ↓
Does Datadog receive and display them properly?
```

Investigate whichever stage shows missing data. Do not create a second sink or consumer before diagnosing the failure on the existing path.

### 9.4. Data Arrived Yet Is Hard to Find

Datadog can parse JSON logs and use pipelines and processors to parse and enrich context. If pipeline filters do not match or fields sit inside an unexpected envelope, an attribute might not appear where you are looking. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

In addition, indexes have their own filter rules, retention, and quotas. Not finding a log in indexed logs does not prove intake never received it. Distinguish ingestion, processing, and queryability under current policy. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

An archive is not created automatically just because you have a forwarder either. If archiving and rehydration are needed, verify that architecture separately.

## 10. Generate Traceable Verification Data

### 10.1. A Log Sample with a Marker ID

A test application can emit a JSON log like:

```json
{
  "timestamp": "2026-11-29T10:00:00Z",
  "status": "info",
  "service": "checkout",
  "env": "staging",
  "message": "Cloud collection probe",
  "obs_probe_id": "cloudprobe20261129a",
  "cloud_resource_ref": "resource selected for the lab"
}
```

This is an illustrative log body, not a required cloud API payload. In practice, replace timestamp with current time and use a real, non-sensitive resource identifier.

Confirm the log exists at the source first. Then search for the marker ID in Datadog. If JSON is parsed and `obs_probe_id` is a searchable attribute, use:

```text
@obs_probe_id:cloudprobe20261129a
```

Once `service` mapping is verified, narrow with:

```text
service:checkout @obs_probe_id:cloudprobe20261129a
```

The `@` syntax searches log attributes; you do not need to create a facet just to search an attribute. Reserved fields like `service` have their own query rules. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

If the log sits inside an unparsed text field, an attribute query will not match. Inspect the received record before changing the entire transport path.

### 10.2. A Metric Sample with a Source Reference

Select a cloud service metric with current data. Record:

```text
Resource:
Cloud/account or subscription/project:
Source metric name:
Datadog metric name:
Unit:
Statistic and aggregation interval:
Time window:
Tags used to search:
Timestamp when sample appeared in Datadog:
```

This is a record template, not a literal query to enter.

Start with a specific resource. Once confident you have found the right series, group multiple resources and build dashboards.

### 10.3. A Known Event Sample

Use a small, authorized, traceable change in a test environment, or pick an already recorded event.

Never make production changes just to produce a verification event. The goal is testing the event path appropriately for the environment without introducing incidents.

Record expected event type, source, resource ID, source timestamp, and received event. If the new path does not backfill history, choose an event generated after setup instead of waiting for an old change to appear.

## 11. Prove Completeness Using Appropriate Metrics

Not every source supports simple absolute count comparisons.

For example:

- A source log may span multiple lines yet be ingested as a single record.
- A transport batch can carry multiple records.
- Retries can cause re-delivery depending on path mechanics.
- An event can be aggregated or repeated per integration behavior.
- Metrics are usually interval-aggregated figures rather than individual operations.

Therefore, before comparing “100 at source” with “95 at destination,” confirm whether 100 and 95 count the same object, time window, and filters.

An acceptance table should separate:

| Check | How to Evaluate |
|---|---|
| Data present | Known sample found |
| Right identity | Cloud and resource identifiers match |
| Right semantics | Unit, data type, and timestamp are correct |
| Right context | Needed tags or attributes appear |
| Right scope | Control resource handled as designed |
| Adequate freshness | Measured latency fits operational need |
| No unintended duplicates | Inspected co-sourced routes and sample records |
| Clear owner | Know who handles collection failures |

A successful test only verifies the tested path and scope. It does not prove every other account, region, or resource type works.

## 12. Monitor Collection Path Health

The data collection pipeline is itself a system that needs observability.

### 12.1. Points to Monitor

| Point | Signals to Watch |
|---|---|
| Cloud integration | API errors, authentication, permissions, and throttling |
| Log source | Logging remains enabled, source still emits data |
| Router or queue | Incoming volume, backlog, age, and errors |
| Forwarder or job | Processing errors, retries, capacity, and delivery status |
| Datadog destination | Data actually appearing, usage, and verification checks |
| Context | Rate of missing identifiers or required tags |

Prefer evidence of data flowing through successfully, not just that a process is running.

On idle systems, zero error logs can be completely normal. If you need regular log-path checks, design an appropriate probe or heartbeat and keep it distinct from business logs.

### 12.2. Do Not Equate “No Errors” with “Healthy”

These situations differ:

```text
Requests exist, no error logs:
  Application may be operating normally.

No requests, no error logs:
  Cannot evaluate the error path from this data.

Logs at source, no logs at destination:
  Need to inspect collection path and processing policy.

No new metrics from any resource:
  Integration may be failing, though source and latency must be checked.
```

Missing-data monitors must rely on signals expected to report regularly. Do not place a no-data alert on an event type occurring only a few times a month and treat it as a continuous health check.

### 12.3. Prepare for Transport Failures

Depending on architecture, determine:

- Where data is held when the destination is temporarily unavailable.
- How long retries run and which component executes them.
- When data is dropped or routed elsewhere.
- Who checks undelivered data.
- How redelivery causing duplicates is detected.
- Time limits for recovery under retention policies.

Do not assume backup storage data will auto-reingest, or that restoring a forwarder automatically backfills the entire gap. That behavior must be confirmed in your path's design.

## 13. Control Cost at the Right Filtering Location

There are multiple places to reduce data, with different impacts:

| Location | Impact to Understand |
|---|---|
| Disabling unnecessary log sources | Reduces data generation at source, depending on service |
| Pre-forwarding filters | Shrinks dataset entering downstream hops |
| Processing at forwarder or intermediate pipeline | Can shrink payloads or drop records before intake |
| Indexing policy | Controls indexed portion and corresponding search retention |
| Dashboard query filters | Restricts only query-time viewing |

A dashboard displaying only production does not stop staging logs from being collected.

Data groups should be evaluated by purpose:

- Error logs and logs critical for investigation.
- Informational logs supporting activity tracing.
- Debug logs scoped tightly by environment or timeframe.
- Change events needed for incident correlation.
- Operational metrics at appropriate cadence and latency.
- Tags valuable for grouping data and identifying owners.

Do not turn request IDs, transaction IDs, or per-record varying values into cloud metric dimensions just because they are useful in logs. Each data type has different cost and usage patterns.

Evaluate usage across cloud, transport components, and Datadog. Falling log volume in Datadog alongside steadily rising cloud storage or backlog may indicate a broken collection path rather than successful optimization.

## 14. Procedure for Investigating Missing, Delayed, or Duplicate Data

### 14.1. Start with One Concrete Sample

Pick one resource ID, one log probe, or one known event. Fix the time window and note the time zone.

Then walk from source to destination:

1. Confirm data exists at the source.
2. Confirm the source sits inside selected scope.
3. Inspect permissions and errors at the read stage.
4. Check router, queue, storage, or stream.
5. Check forwarder and destination per site.
6. Check processing, timestamps, and search policies.
7. Check the final query.

### 14.2. Quick Triage Table

| Symptom | Hypothesis to Test |
|---|---|
| Metrics present, no logs | Log path unconfigured, source disabled, or forwarder failing |
| Logs present, expected events absent | Log not routed via event path; source event or scope mismatch |
| Data present, missing tags | Metadata not yet fetched, unsupported type, or unexpected mapping |
| Data appears in a different timeframe | Timestamp or time zone interpreted differently |
| Metric differs from cloud console | Different unit, statistic, dimensions, interval, or metric type |
| Sudden spike in log count | New source, logging level change, or multiple routes on same source |
| Same probe appears multiple times | Check retries, redelivery, multiple subscriptions/sinks, or two forwarders |
| Resource name still visible after exclusion | Distinguish historical data, metadata, and new data from other paths |
| No fresh signals at all | Check source, identity, site, recent changes, and pipeline health |

Fix the exact hop backed by evidence. If logs reached intake yet were searched in the wrong index or time range, adding another forwarder usually complicates matters further.

## 15. Practical Scenario: Queue Grows After a Change

Suppose the checkout dashboard shows queue depth climbing while processing throughput drops.

### 15.1. Narrow Down with Metrics and Tags

The team filters by verified environment and queue resource. They check that the metric did not change unit or aggregation during the incident window.

Next, they compare worker execution component data over the same time window. Tags or cloud identifiers prevent mixing staging with production.

### 15.2. Put Events on the Timeline

The team finds a configuration change event near the time throughput dropped.

This is a lead. They compare resource IDs and change contents to determine whether the event relates to the worker component or merely another resource in the same project.

### 15.3. Use Logs to Test the Hypothesis

Worker logs contain access errors calling a dependent service. The team confirms errors began after the change and appear on the exact resource group.

At this point, evidence is more specific:

| Evidence | What It Supports |
|---|---|
| Queue rising | Tasks arrive faster than completion capacity |
| Throughput dropping | Processing component is impacted |
| Configuration change event | A specific change warrants inspection |
| Access error logs | Concrete failure along the dependency path |
| Matching resource IDs and tags | Signals belong to the same investigation scope |

If they need to know which span slowed a request, the team adds APM traces via application instrumentation. Cloud metrics and logs do not automatically produce traces.

### 15.4. What Happens If a Signal Is Missing?

- Missing events: hard to identify which change to inspect first.
- Missing logs: metrics show impact without concrete error messages.
- Missing tags or identifiers: easy to conflate data across two environments.
- Metrics arriving too slowly for requirements: must adjust detection method or choose a suitable collection path.

The scenario's takeaway is picking signals by investigative question while knowing each collection path's limits.

## 16. Lab Exercise and Completion Criteria

### Task

Choose one cloud service available in your lab environment. Build the table below and verify selected paths:

| Data Type | Source | Collection Path | Verification Sample | Result |
|---|---|---|---|---|
| Metrics | Specific service and resource | Polling or stream | One metric with source data | Unverified/verified |
| Events | Supported event type | Integration or separate route | One known event | Undeployed/unverified/verified |
| Tags | Source tags or labels | Corresponding metadata/mapping | One confirmed key and value | Unverified/verified |
| Logs | Specific log source | Chosen router and forwarder | Log with probe ID | Undeployed/unverified/verified |

Execute in order:

1. Record cloud identifier, resource, and collection goal.
2. Map the data path for each signal.
3. Confirm identity, permissions, scope, and Datadog site.
4. Select a positive resource and a control resource.
5. Cross-check one metric against the cloud console.
6. Verify one tag or label on received data.
7. If an event path exists, cross-check one known event.
8. If a log path exists, trace the probe from source to Datadog.
9. Measure time to appear rather than only writing “fast” or “slow.”
10. List duplicate-delivery risks, filter locations, and failure owners.

If you lack an environment, complete the design portion and clearly mark status “unverified.” Do not change status simply from reading documentation or drawing a diagram.

### Completion Criteria

The lab is complete when:

- An operational question explains why selected signals are needed.
- Every signal has a clear source, collection path, and owner.
- Sample metric is reconciled by unit, statistic, and time window.
- Tags are verified on actual ingested data, not just on the cloud resource.
- Events and logs are accepted independently along their paths.
- Control resources evaluate exclusion scope.
- A method exists to detect collection loss or stalled forwarding.
- Unimplemented data and remaining limitations are noted.

This output builds the foundation for dashboards, alerts, and investigations: every chart or record has a clear source, sufficient context, and proof the collection path works as intended.