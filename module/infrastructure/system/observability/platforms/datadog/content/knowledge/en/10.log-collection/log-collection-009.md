# Ingesting Logs from AWS, Azure, and Google Cloud

Logs from cloud services typically land first in the provider's own logging or storage systems. Getting them into Datadog requires selecting sources, configuring a forwarding route, granting permissions at each hop, and confirming new records flow end-to-end.

Connecting a cloud account for metrics or metadata does not guarantee logs are collected. Logs may need to be enabled on each source service, selected by category, routed via subscriptions/sinks, or shipped through a dedicated forwarder component.

This lesson outlines common routes for AWS, Azure, and Google Cloud. These are architectural patterns; always verify exact source capabilities, Datadog site support, templates, and component versions before deploying.

## 1. General model for cloud logs

```mermaid
flowchart LR
    S[Cloud service emits logs] --> P[Cloud log sink or storage]
    P --> R[Selection and routing rules]
    R --> B[Stream, queue, or trigger]
    B --> F[Supported forwarder/processor]
    F --> D[Datadog]
```

Specific routes may combine or swap hops. The core questions remain constant:

1. Does the source emit the required log types?
2. What exact scope do routing rules select?
3. Where is data buffered if downstream delivery slows?
4. Who has permissions to read, publish, subscribe, and send outbound?
5. How does the forwarder preserve timestamps and origin metadata?
6. Which Datadog organization and site receive the data?
7. Can delivery be proven with a fresh record?

### 1.1. Three account boundaries

Distinguish:

| Boundary | Purpose |
| --- | --- |
| Cloud account/project/subscription | Where cloud resources and IAM policies are managed |
| Forwarding scope | Topic, hub, stream, function/job, and identity of the log pipeline |
| Datadog organization/site | Where observability telemetry is ingested and queried |

Permission to view source logs does not imply permission to create forwarding routes. A Datadog API key does not grant permission to read cloud logs. Verify every authentication relationship independently.

## 2. AWS: CloudWatch Logs and S3 sources

### 2.1. CloudWatch Logs via forwarder

A common pattern:

```text
AWS service or application
  → CloudWatch Logs log group
  → configured subscription/filter
  → Datadog Forwarder deployed via supported method
  → Datadog
```

The forwarder is typically deployed as a Lambda function using the corresponding integration mechanism. It receives batches from configured sources, unwraps event envelopes, and forwards logs to Datadog.

Not every log group automatically connects simply because a forwarder exists. Confirm subscriptions, log group scope, invoke permissions, and destination settings.

### 2.2. Sources from S3

Several services export logs directly to S3. A typical forwarding pattern:

```text
Service supporting log export
  → S3 object
  → supported notification/trigger mechanism
  → forwarder
  → Datadog
```

Verify which log types and formats the forwarding component supports. Never assume every arbitrary object in a bucket is a valid log or should be forwarded.

Scope can be narrowed by bucket/prefix, event notifications, or source config. Keep selection specific enough to avoid reading unrelated data outside observability scope.

### 2.3. AWS checklist

| Hop | What to confirm |
| --- | --- |
| Source | Desired log types enabled and routed to target destination |
| CloudWatch/S3 | Right account, region, log group/bucket/prefix |
| Trigger/subscription | Active link to forwarder matching intended records |
| Source permissions | Component can read/receive required data |
| Invoke permissions | Source is permitted to trigger or push events to target component |
| Secrets | Forwarder retrieves Datadog credentials via chosen secret mechanism |
| Egress | DNS, TLS, proxy/network if applicable, and site-matching endpoint |
| Result | New records appear with accurate metadata in Datadog |

Data sitting in a log group does not prove the subscription works. A successful Lambda invocation likewise must be checked against processed record counts and outbound responses, not function status alone.

### 2.4. EC2 or container apps may have multiple paths

An application might emit the same logs via the Agent and through CloudWatch plus a forwarder. Running both simultaneously risks duplicate records.

Pick one primary route per source and goal. If overlapping intentionally to test a migration, bound duration and scope and document expected duplicates.

For serverless or managed workloads, use a route supported by the service. Never assume you can install an Agent inside every managed cloud offering.

## 3. Azure: Diagnostic settings and Event Hubs

### 3.1. Typical route

An Azure log collection pattern:

```text
Azure resource or Activity Log scope
  → appropriate diagnostic/export settings
  → Event Hubs
  → supported log forwarding component, e.g., corresponding Azure Function
  → Datadog
```

Depending on account and product offerings, native integration options or other supported deployment paths may apply. Identify your actual pipeline instead of lumping everything under "Azure integration".

### 3.2. Enable the right data types

Resource logs, Activity Logs, and metrics cover different scopes. Enabling metric export does not turn on all resource logs.

Supported log categories depend on the resource type. Before configuring, list the event types needed for observability and where they originate. A running resource does not guarantee detailed logs are enabled.

### 3.3. Event Hubs is an operational hop

Know which hub receives data, which consumer reads it, and how read progress/checkpoints are managed in your deployment.

| Item | Question |
| --- | --- |
| Hub scope | Which namespace/hub receives logs from the source? |
| Send permissions | Do diagnostic/export settings have send rights? |
| Read permissions | Is the forwarder authorized to consume from that hub? |
| Consumer progress | Is there a backlog or repeated processing errors? |
| Retention | Does hub retention outlast temporary downstream outages? |
| Forwarder | Does it have adequate capacity and correct output settings? |

An Event Hubs namespace is an Azure resource grouping, distinct from a Kubernetes namespace or a metric namespace.

### 3.4. Configure at the right scope

Resource diagnostic settings and subscription-level configs can govern different log streams. Configuring one location does not automatically cover every log type across a subscription.

As environments grow, monitor whether newly created resources receive required diagnostic settings per org policy. Seeing a resource in metrics does not guarantee its logs are enabled and routed.

### 3.5. Avoid overlapping forwarding

One resource can hold multiple diagnostic/export settings or overlapping routes. Sending identical records to multiple hubs that all ship to Datadog inflates log counts unexpectedly.

Audit source rules, hubs/consumers, and destinations—especially after changing forwarders or migrating from manual config to centralized automation.

## 4. Google Cloud: Cloud Logging, Pub/Sub, and Dataflow

### 4.1. Typical route

A common Google Cloud log pattern:

```text
Service or application
  → Cloud Logging
  → log sink with filter
  → Pub/Sub topic and subscription
  → Dataflow template or supported Datadog forwarding component
  → Datadog
```

Choose a template or mechanism compatible with your environment and current support matrix. Do not build a custom raw API payload from cloud messages while skipping standard envelope handling if a supported forwarding path already exists.

### 4.2. Sinks define the input set

Sink inclusion filters decide which logs are routed. Verify project/org/folder scope, resource types, log names, severities, and attributes against observability needs.

Too narrow a filter drops critical events. Too broad a filter ingests noisy data and increases volume.

Creating a sink should not be assumed to backfill historical Cloud Logging records automatically. Historical processing capabilities must be verified separately.

### 4.3. Writer identity vs. processor identity

The sink needs permissions to publish to the destination per platform rules. The processing component needs permissions to read the subscription, access secrets, and manage pipeline resources.

The sink writer identity and the job runtime identity do not have to be the same principal. Separating them helps distinguish publish failures from consume failures.

### 4.4. Pub/Sub backlog is key evidence

If sources continue publishing while the subscriber/forwarder falls behind, subscription backlog and oldest unacked message age rise. Recovery depends on retention configuration, retries, and processing throughput.

Do not check only that a Dataflow job state says "running". Verify it actively pulls, parses, and ships records at the incoming data rate.

### 4.5. Three distinct locations

A single log can involve:

- The region of the log-producing resource.
- The region where the forwarding job runs.
- The Datadog site receiving the telemetry.

Never stamp the forwarder's region as the application's region if doing so misleads investigations. Source tags and destination endpoints must be governed separately.

## 5. Comparing typical routes

| Aspect | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Common intermediate store | CloudWatch Logs or S3 per service | Diagnostic/export settings to Event Hubs | Cloud Logging sink to Pub/Sub |
| Typical forwarder | Datadog Forwarder for supported sources | Function or equivalent forwarding mechanism | Dataflow template or supported component |
| Selection point | Log group/filter, bucket/prefix, or source scope | Resource/category/settings | Sink scope/filter |
| Progress to monitor | Triggers, event handling, errors/retries | Ingress, consumer/checkpoint, backlog | Publish, subscription, backlog, job output |
| Permission boundaries | Read source / invoke forwarder / fetch secret | Export source / read hub / fetch secret | Sink publish / job subscribe / fetch secret |

This table is a conceptual map. Do not treat it as complete implementation specs for any single source or assume these are the only supported paths.

## 6. Preserve the log contract across cloud envelopes

Cloud sources typically wrap individual logs or batches inside an envelope. The forwarder must unwrap that envelope cleanly while preserving payload contents and key metadata.

### 6.1. Message count does not equal log count

One function invocation can carry many log records. One queue message can hold a batch of records. Invocation or job execution counts must not be equated directly to application log counts.

When verifying delivery, count individual records per source format rather than invocations or outbound HTTP requests.

### 6.2. Timestamps

Multiple timestamps may exist:

```text
Event occurs at application
  → written to cloud logging system
  → forwarded
  → ingested by Datadog
```

Confirm which timestamp pipelines select as the official log timestamp. Processing lag or backlog delays should not be masked by overwriting every timestamp with forwarding time.

### 6.3. Service, source, and resource context

Preserving `service`/`env`/`version` where applicable alongside account/project/subscription, region, and resource identifiers makes logs easy to locate.

`source` must match the intended integration/pipeline. Unwrapping a cloud envelope does not automatically mean inner application messages were parsed completely.

Never replace every log's `service` with the forwarder's name. The forwarder is transport infrastructure; records must retain the originating application or service identity per contract.

## 7. Permissions, secrets, and data boundaries

### 7.1. Grant permissions per hop

A route typically requires distinct permission sets:

- Enabling/exporting logs at the source.
- Routing or publishing events.
- Reading sources/streams/subscriptions.
- Running functions/jobs and auxiliary pipeline resources.
- Reading credentials needed for outbound delivery.
- Sending data to the Datadog organization.

Scope permissions to the intended accounts, resources, and log types by design. When failures occur, isolate the failing principal and action rather than widening all permissions at once.

### 7.2. Datadog credentials

The forwarder needs a supported mechanism to fetch keys/credentials. Never store real keys in documentation or diagnostic logs.

When rotating keys, know when the component refreshes secrets and whether workloads or configs must be redeployed. Updating a secret reference in a template does not guarantee running processes switched to the new key.

### 7.3. Filter data before forwarding

Cloud logs can include application payloads or sensitive administrative audit details. Select categories, filters, and processing rules deliberately.

If a field must never cross a boundary, scrub it before that boundary. Non-indexing policies on the receiving side do not mean the field was never transmitted.

Never use real keys or customer records as test fixtures. Schema-accurate synthetic strings are enough to verify the route.

## 8. Buffering, retries, and late-arriving data

Intermediate cloud services buffer and retry within configured limits. Those capabilities do not provide infinite buffering or universal exactly-once guarantees.

Determine:

| Question | Impact |
| --- | --- |
| At which hop is data retained? | Defines recovery window when downstream fails |
| What are retention time/size limits? | Extended backlogs may exceed replay limits |
| Do retries happen at source or forwarder? | Multiple retry layers may interact |
| How are ambiguous outcomes handled? | Risk of resending an already-received record |
| Where do unparseable records go? | Must not vanish silently |
| Are dropped-data signals emitted? | Helps assess completeness |

Once outputs recover, older backlogged logs can arrive mixed with new logs. Dashboards, searches, and monitors must account for event timestamps and real ingestion lag.

A function/job reporting "running" does not prove backlogs are shrinking. Check input/output rates, errors, and oldest data age where telemetry exists.

## 9. Prevent duplicate collection across multiple routes

Typical overlap scenarios:

| Scenario | Risk |
| --- | --- |
| Agent collects app logs while cloud log stream ships identical content | Duplicate copies of every event |
| Multiple subscriptions/rules forward the same log group | Duplicate forwarding |
| Overlapping diagnostic settings | Same logs enter multiple hubs all shipping to Datadog |
| Multiple sinks match the same logs | Records published/forwarded multiple times |
| Keeping the old route active after migrating to a new one | Unexpected spikes in volume and counts |

Slightly different metadata does not turn two copies into distinct business events. Define one primary route per source and record set.

When running parallel routes briefly to validate a cutover, document timeframe, scope, and test markers. Never assume Datadog automatically deduplicates logs with matching messages.

## 10. End-to-end verification with a synthetic record

Emit a new synthetic event in an authorized source, for example:

```json
{
  "event_name": "cloud_log_route_test",
  "sequence": 1,
  "service": "learning-checkout-api",
  "env": "lab",
  "message": "Synthetic cloud log forwarding test"
}
```

This is an illustrative application payload, not a trigger envelope or provider API schema.

### Step 1: verify in the source cloud system

Locate the new record in the corresponding log group, resource log, or Cloud Logging view. Record timestamp, resource, and account/project/subscription scope.

If missing at the source, verify log/category enablement or application emission before touching Datadog pipelines.

### Step 2: verify routing rules

- AWS: right log group/subscription or bucket/prefix and trigger.
- Azure: right diagnostic/export settings and target hub.
- Google Cloud: right sink scope/filter and target topic.

Use a test record that clearly satisfies filter conditions. Never widen account-wide filters just because a test fixture failed to match.

### Step 3: check the forwarding component

Inspect permission errors, parsing failures, secrets access, network egress, and output responses. If a backlog or dead-letter queue exists, check item locations and ages.

One successful function run is only partial evidence; confirm via component diagnostics that it actually processed your test record.

### Step 4: search in Datadog

Select the right organization/site, timeframe, and `service`/`env`. Once parsed appropriately, an illustrative query is:

```text
service:learning-checkout-api env:lab @event_name:cloud_log_route_test
```

This syntax assumes `event_name` is parsed as a custom attribute. If content remains inside an unparsed message, check the pipeline before assuming the log never arrived.

### Step 5: inspect content and metadata

Confirm:

- The exact newly emitted event appears, not old historical entries.
- Timestamp is reasonable.
- `service`/`env` and source resource identifiers match.
- `source`/pipeline identified the format properly.
- No unintended duplicates exist.
- No real customer data or secrets appear in test telemetry.

If absent, check Datadog search/retention policies and permissions as well. Absence in Explorer alone does not prove cloud forwarding failed to transmit.

## 11. Monitoring quality and volume in operations

Maintain a route inventory containing:

| Item | Details |
| --- | --- |
| Source | Service, log types, and resource scope |
| Selection rule | Matching subscription/filter/category/sink |
| Forwarding component | Logical name, runtime location, and managed version/template |
| Owners | Source owners and pipeline operators |
| Destination | Target Datadog organization/site |
| Secrets | Secret reference and rotation procedure, never the value |
| Verification | Fixture and query for new records |
| Limits | Latency, intermediate retention, retries, and replayability |

Monitor volume by service/account/route, shipping errors, backlogs, data age, and unexpectedly silent sources.

A silent source might reflect zero activity, disabled logging, revoked permissions, or a broken pipeline. Health telemetry distinguishes idle systems from broken ones instead of assuming zero means healthy.

## 12. View cost across the entire route

Usage costs can accrue at source logging, storage, streams/queues, forwarding functions/jobs, networking, and Datadog. Exact billing depends on providers, products, and active configurations.

Meaningful cost controls:

- Select only log categories needed for operational questions.
- Eliminate overlapping forwarding rules.
- Drop noisy logs or redundant fields at the right boundary.
- Preserve diagnostic visibility for critical errors.
- Watch volume changes when onboarding new categories or resources.
- Understand pre-forwarding filtering vs. post-intake indexing/retention limits.

Do not cut volume blindly by erasing evidence of rare failures. Balance volume against detection and investigation needs.

## 13. Common mistakes

| Symptom | What to check |
| --- | --- |
| Cloud metrics arrive, logs do not | Separate log sources, categories, and forwarding route |
| Logs exist in cloud, never forwarded | Subscriptions/sinks/filters, triggers, and per-hop permissions |
| Function/job runs, no new logs appear | Event selection, parse/output errors, backlog, and destination |
| Growing backlog | Capacity, downstream errors, retries, or limits |
| Logs arrive under wrong service | Source mapping, envelope unwrapping, and pipeline config |
| Region shows forwarder's location | Origin metadata overwritten by transport metadata |
| Higher log count than expected | Overlapping routes, multi-record batches, or retry duplicates |
| Old logs missing after creating route | No automatic historical backfill as assumed |
| Data outside search window | Source timestamp, lag, and date parsing |
| Route breaks right after key rotation | Secret refresh behavior and active process configuration |

## 14. Practice exercise: design a cloud log route

Choose one of the three cloud platforms or an assigned scenario:

1. Identify the source and log types to collect.
2. Diagram every hop from source to Datadog.
3. Document account/project/subscription scope and relevant regions.
4. List selection rules and identities/permissions at each hop.
5. Describe secret provisioning and target site selection.
6. Define buffering, retries, failed-record handling, and replayability.
7. Emit or design a new synthetic record.
8. Verify source, route, forwarder, and ingested record.
9. Identify one duplicate-collection risk and one data-loss risk.
10. Document owners, health signals, and decommissioning/migration steps.

The exercise is complete when you can trace which boundaries each record crosses and cite concrete evidence at each verified hop. While AWS, Azure, and Google Cloud use different primitives, collecting logs into Datadog consistently depends on right sources, right routes, right permissions, and end-to-end verification with new records.