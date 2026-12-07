# Choosing Between Agent, Cloud Forwarder, HTTP API, or Intermediate Collector

Applications can write logs to files, container stdout, cloud logging services, or send them directly over the network. Datadog requires a collection path that matches where the records actually appear. Choosing the collection path affects metadata, latency, resilience, permissions, and the volume of data you have to operate.

There is no single route that fits every source. The Agent is usually convenient near hosts or containers; a cloud forwarder integrates with platform log sources; the HTTP API lets systems push logs directly; and an intermediate collector helps centralize and process multiple sources. These options can be combined, as long as you avoid accidentally collecting the same record multiple times.

The goal of this lesson is to select a route based on the source contract and operational requirements, and then prove that new records arrive in the right organization, at the right timestamp, and under the right service.

## 1. Start from where logs are generated and stored

Before choosing a tool, describe the source:

| Question | Examples to determine |
| --- | --- |
| Where do logs appear? | Host file, container stdout, cloud log stream, in-application buffer |
| Who manages that location? | Application team, platform team, or cloud provider |
| How long does the source live? | Long-lived host, replaced container, very short-lived job |
| Can it be re-read? | Persistent file/stream vs. transient memory buffer only |
| What structure does the data have? | Single-line JSON, plain text, multiline stack traces |
| What metadata is required? | Service, environment, host, container, cluster, region |
| What are the timing requirements? | Near real-time vs. acceptable batch arrival |
| Who handles data loss? | Source owner, collector owner, and delivery pipeline operator |

The fact that an application called a logging function does not prove that the collector can read it. A file containing data does not prove that the source has read permissions or remains available long enough.

## 2. Four typical collection routes

```mermaid
flowchart LR
    F[File or workload stdout] --> A[Datadog Agent]
    C[Cloud logging service] --> W[Cloud forwarder or forwarding mechanism]
    P[Application/system actively pushing] --> H[Ingestion HTTP API]
    S[Multiple sources needing centralized processing] --> K[Intermediate collector]
    A --> D[Datadog]
    W --> D
    H --> D
    K --> D
```

This diagram only illustrates roles. An Agent, forwarder, or collector can also use HTTP for outbound delivery. In this choice, "HTTP API" emphasizes that the sender is directly responsible for building and transmitting the payload, rather than denoting a different type of data.

## 3. Collecting via the Datadog Agent

### 3.1. Role

The Agent can collect supported log sources in the deployment environment, such as files or container sources, and send them to Datadog. It can also use platform metadata to enrich context according to configuration and source discovery capabilities.

```text
Application → file/stdout → Agent → Datadog
```

This option should be considered when the source runs near a managed Agent or when you need to observe host/container telemetry alongside logs.

### 3.2. Conditions to verify

- Agent log collection is enabled according to the deployment method.
- Configuration selects the right source or uses a supported discovery mechanism.
- The Agent account has read access to the required files, directories, or container sources.
- The delivery path reaches the right Datadog site and organization.
- Service, source, and tags are assigned accurately.
- Handling for log rotation, multiline entries, and source lifecycle is appropriate.

Enabling logs at the Agent level does not automatically mean every application file is read.

### 3.3. File source example

A global configuration snippet can enable logs:

```yaml
logs_enabled: true
```

An illustrative file source in the appropriate source configuration:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - env:lab
```

The path and source must match the actual source. `source` helps identify the data type along with its configured processing; it does not guarantee every custom format is automatically parsed correctly.

The configuration snippet must be placed in the actual source managed by the Agent, not merely saved as a file in an arbitrary location.

### 3.4. Considerations

The Agent is an operational component: it requires managing versions, configuration, permissions, resources, and delivery status. For files, you need to understand read positions, rotation behavior, and what happens when files disappear.

Short-lived containers or jobs may terminate before data is read or shipped. Do not assume all buffers durably persist every log when a process or machine stops unexpectedly.

## 4. Collecting via a cloud forwarder

### 4.1. Role

A cloud source can send logs into the provider's logging or storage service. A supported forwarder, subscription, or forwarding mechanism pulls data from there and delivers it to Datadog.

```text
Cloud source
  → cloud logging/streaming/storage service
  → forwarding mechanism
  → Datadog
```

This route fits when logs already reside in the cloud platform or when you cannot install an Agent on a managed service.

### 4.2. There is more than one forwarder model

Each provider and source uses different mechanisms: forwarding function invocations, event streams, subscriptions, reading storage objects, or other components. You must identify the specific path and its support conditions.

Connecting a cloud account for metrics/metadata does not guarantee logs from every service are forwarded. Logs typically have separate sources, permissions, and configuration.

### 4.3. Points to document explicitly

| Component | Details |
| --- | --- |
| Source | Which service or log stream emits the data |
| Scope | Account/project/subscription, region, and resources |
| Forwarding trigger | Subscription, trigger, or equivalent mechanism |
| Permissions | Reading the source, invoking the forwarding component, and retrieving required secrets |
| Destination | Appropriate organization/site and endpoint |
| Error handling | Retries, queues, and dead-letter/failed data handling if supported |
| Context | How service/env and resource identifiers are preserved |

A running forwarder does not prove it is triggered by the right source. Metadata read permissions may not be enough to read log contents.

### 4.4. Latency and replayability

Latency can arise from batched cloud log publishing, queues, trigger schedules, forwarder throughput, and egress paths. Observe actual behavior instead of expecting the same timing as tailing a local file.

Replayability depends on source retention, checkpoints, and tooling. Do not assume you can replay all historical logs after enabling a forwarder; verify historical data scope and related ingestion limits.

## 5. Sending directly via HTTP API

### 5.1. Role

An application or an existing log-producing system constructs payloads and calls a Datadog-supported ingestion API.

```text
Application/collector with records → HTTP API → Datadog
```

This can be useful when the environment does not run an Agent or when the source can send directly. In exchange, the sender takes responsibility for many operational mechanisms.

### 5.2. Sender responsibilities

- Correct site endpoint and compatible payload schema.
- Authentication and secret protection.
- Timestamps, service/source, and tags.
- Batching within API-supported limits.
- Timeouts, retries, backoff, and rate-limit handling.
- Buffering and behavior when buffers fill up or the process exits.
- Visibility into rejected or dropped data.
- Impact of duplicate records when delivery outcomes are ambiguous.

A successful API response only confirms one hop according to endpoint semantics. Afterward, you still need to query new records and verify context and parsing.

### 5.3. Keep telemetry decoupled from business request paths

If a user request must wait on remote log delivery per record, logging can become a source of latency or failures. Asynchronous libraries/buffers reduce impact but carry the risk of data loss on shutdown.

Choose the trade-off based on requirements, enforce clear limits, and measure overhead. Never retry indefinitely on the main serving path.

### 5.4. Keep credentials in the right place

A controlled backend process or collector has a different secret-management model than an untrusted client. Never embed privileged ingest keys in publicly distributed code just so any source can call the endpoint freely.

Select a collection method suited to the source environment and product capabilities rather than sharing the same key indiscriminately across all clients by assumption.

## 6. Collecting via an intermediate collector

### 6.1. Role

An intermediate collector sits between multiple sources and the destination platform. It can receive supported protocols, parse, normalize, filter, redact, buffer, and route logs based on configuration.

```text
Source A ─┐
Source B ─┼→ intermediate collector → Datadog
Source C ─┘
```

A single collector does not automatically include every capability on that list. You must pick a product, version, receivers, processors, and outputs compatible with the intended pipeline.

### 6.2. When an intermediate layer helps

- Multiple sources or protocols need normalization.
- Data needs processing before leaving an infrastructure boundary.
- Centralized routing, buffering, or forwarding control is required.
- Multiple teams share a common metadata contract.
- Applications should be decoupled from destination endpoint details.

### 6.3. Additional operational overhead

A collector is a system that needs capacity, fault tolerance, upgrades, and monitoring. If many sources depend on a single intermediate tier, that point can become a bottleneck or cause widespread data loss.

You must design:

- Instance counts and load distribution based on supported capabilities.
- Queue, memory, or disk limits.
- Behavior when outputs slow down and sources cannot be blocked.
- Processing order and how timestamps/metadata are preserved.
- Diagnostic channels when the collector fails to ship.

Adding another layer does not inherently make collection more reliable. It adds value only when it solves a concrete requirement and is operated properly.

## 7. Scenario-based selection table

| Source / Scenario | Route to consider | Deciding conditions |
| --- | --- | --- |
| Log file on a host that already has the Agent | Agent | Read permissions, rotation, and source configuration |
| Container stdout | Agent or supported container collection mechanism | Container discovery, metadata, and workload lifecycle |
| Managed cloud service logs | Source-appropriate cloud forwarding | Subscription/trigger, permissions, and data cadence |
| System that only exports logs via API/HTTP push | HTTP API or suitable collector | Buffer/retry responsibility and secret management |
| Multiple sources needing pre-intake processing | Intermediate collector | Processing needs, capacity, and ownership |
| Very short-lived job | Route matching platform and job lifecycle | Flushing, persistence source, and exit loss risk |
| Legacy source using a proprietary network protocol | Supported collector/receiver | Protocol, security, reliability, and field mapping |

A system can use multiple routes for different sources. There should be one defined primary route per source or record set, unless intentionally overlapping during a controlled test.

## 8. Shared log contract across all routes

Regardless of how logs are collected, each record must carry enough context to be searchable and investigable.

Example synthetic data at the source:

```json
{
  "timestamp": "2026-11-29T03:30:00.100Z",
  "level": "INFO",
  "service": "learning-checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "event_name": "log_route_test",
  "sequence": 1,
  "message": "Synthetic log collection test"
}
```

This is an illustrative application log; it does not claim that the raw JSON itself is the request schema for every API or collector.

### 8.1. Time

Distinguish between event time, collector receive time, and the time when Datadog makes the log queryable. The pipeline must interpret source timestamps according to the chosen format and timezone.

When buffers drain old data, do not automatically overwrite all timestamps with forwarding time if doing so breaks incident correlation. Support for ingesting and searching late-arriving data must be verified for the chosen route.

### 8.2. Service, environment, and source

Service/env locate the workload. Source typically helps identify the data type and corresponding pipeline by design. Host, container, or cloud resource fields add accurate origin context.

Do not assign the collector's host as the application host if it misrepresents identity. A collector receiving logs from multiple machines must preserve the true origin through a supported mechanism.

### 8.3. Structure, encoding, and multiline

Single-line JSON with a stable schema is usually easier to test than free-form text strings. For multiline stack traces, configure proper aggregation rules so one error does not turn into many unintended records.

Check encoding and record boundaries. A route that splits, truncates, or joins lines incorrectly may retain data while breaking parseability.

### 8.4. Sensitive data

Emit only fields needed for observability. Do not log full headers, request bodies, tokens, or process environment variables as a default diagnostic practice.

If masking or filtering steps exist, verify whether they run before or after data crosses each boundary. A copy created before a masking step may still retain original content if misconfigured.

## 9. Buffering, retries, and delivery guarantees

### 9.1. Ask what an ACK actually guarantees

A response may only confirm that the collector accepted data into memory, placed it in a queue, or that an endpoint accepted it for processing. It does not necessarily prove data is stored and queryable at the end of the pipeline.

Understand the boundary each component acknowledges. Never assume every log collection path provides exactly-once processing.

### 9.2. Retries can create duplicates

If the receiver processed a batch but the acknowledgment was lost, the sender may resend it. Duplicate records can result from protocol behavior or from two collectors reading the same source.

A request ID helps correlate related logs, though it does not automatically deduplicate every record. If deduplication is required, design and verify a purpose-built supported mechanism.

### 9.3. Buffers are finite

| Question | Reason |
| --- | --- |
| Stored in RAM or on disk? | Survival across restarts differs |
| What is the maximum capacity? | Cannot hold data indefinitely when outputs fail |
| Block or drop when full? | Impacts the source and risk of log loss |
| How long are retries attempted? | Affects latency and age of backlog data |
| Is there a dead-letter destination for failed data? | Supports investigation/recovery if the product supports it |
| Are dropped-data metrics/logs emitted? | Prevents silent loss |

For sources using UDP or unacknowledged transports, guarantees differ from acknowledged protocols. Understand the transport at every hop, not only the final HTTPS hop.

### 9.4. Global ordering is not always preserved

Multiple sources, batching, retries, and parallel processing can cause records to arrive out of a single global order. Use timestamps and context to reconstruct timelines while keeping clock limitations in mind.

Do not infer that one operation definitely occurred earlier simply because its log appeared sooner at ingestion time.

## 10. End-to-end verification for the chosen route

### Step 1: create a synthetic marker

Use an event with a stable name such as `log_route_test` and a sequence number in the body. This data needs no real user information.

### Step 2: verify at the source

Confirm the file, stdout, cloud stream, or sending system contains the new record. Record the timestamp, expected record count, and specific source.

### Step 3: check the collection hop

- Agent: source is discovered, readable, and free of related errors.
- Cloud forwarding: trigger/subscription is accurate and the forwarding component processed data.
- HTTP sender: payload and request results are handled properly.
- Collector: receiver accepts input, processors do not drop records unintentionally, and output is healthy.

### Step 4: search in Datadog

Open the right organization/site, time window, and service/env. Once parsed appropriately, search by the test event or attribute.

Verify timestamp, status/level, service, source, and metadata. A record that arrives with the wrong service is still a collection-path quality failure.

### Step 5: cross-check data policies

If data is excluded from search results by a post-intake policy, do not immediately conclude transport is broken. Separate intake acceptance, processing, and searchability along the route.

For a test that needs searchable records, choose an appropriate test policy so you can verify delivery without unexpectedly expanding retention across entire sources.

### Step 6: test recovery in the lab

Introduce a controlled fault where permitted, such as pausing a test source or making the output temporarily unavailable via an environment-safe method. Observe buffering/retries and status, then confirm new records flow after recovery.

Document what level of resilience was actually proven. Abrupt-loss scenarios or historical backfill recovery require dedicated tests rather than extrapolating from normal delivery.

## 11. Migrating routes without double collection or gaps

Moving from the Agent to a collector or changing cloud forwarders requires a per-source plan.

1. Inventory sources, old routes, new routes, and owners.
2. Verify service/env/source/timestamp mapping on the new route.
3. Check read state/checkpoints and replay capabilities.
4. Choose a small pilot scope and a clear cutover point.
5. If overlapping routes for comparison, limit scope and duration and account for duplicate records.
6. Verify new records along with metadata, errors, and latency.
7. Decommission the old route as planned, ensuring no lingering forwarders or duplicate read configs remain.
8. Document rollback procedures and historical data coverage at each location.

Do not just stop a process and assume all subscriptions or autodiscovery rules vanished. Likewise, never delete read-position state arbitrarily to "start fresh", as that can cause re-ingestion or skipped logs.

## 12. Monitoring collection health and cost

Useful signals include:

- Which sources are unexpectedly emitting data.
- Read/parse/send error counts.
- Queue depth and age of queued data.
- Retry counts, rate limits, or destination responses.
- Dropped/truncated data per supported telemetry.
- Volume by service, environment, and route.
- CPU, RAM, disk, or forwarder/collector capacity.

Costs can accrue at cloud log sources, forwarding, networking, collectors, and Datadog. Exact billing depends on the services and configuration in use.

Filtering before a hop reduces volume from that hop onward; changing indexing policies at the end does not automatically reduce everything generated and transported upstream. Set concrete goals: eliminate duplicate logs, drop unnecessary fields, control noisy sources, or tune retention/indexing based on need.

The observability channel itself can lose health telemetry when its output fails. Keep local inspection capability or an independent operational check so you do not rely solely on the failing route.

## 13. Common route-selection mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing a tool before knowing where logs live | Configuration cannot read the source | Document source location, lifecycle, and permissions |
| Assuming a cloud integration already delivers all logs | Missing dedicated forwarding route | Verify log sources, triggers, and permissions |
| HTTP sender lacks explicit buffer or retry rules | Data loss or retry storms | Design bounds and delivery state handling |
| Adding a collector without an operational owner | Introduces a new bottleneck | Establish capacity, health monitoring, and ownership |
| Collecting both file and stdout for identical content | Duplicate records and inflated volume | Pick one primary route per record set |
| Assigning collector host as application source | Misleads resource investigation | Preserve true source metadata |
| Dropping source timestamps when forwarding | Breaks timeline correlation | Standardize timestamps via contract |
| Treating "log read" as "parsed properly" | Fields/level/service may still be wrong | Inspect actual records in Datadog |
| Cutting costs only via end-of-pipeline policies | Fails to reduce upstream volume as expected | Review the full route and specific reduction points |

## 14. Practice exercise: select and prove a collection route

Pick one lab source or design routes for three distinct sources:

1. Describe log location, format, and lifecycle.
2. Choose Agent, cloud forwarding, HTTP API, or collector; state the requirement each choice solves.
3. Diagram every hop and where each component runs.
4. Document source permissions, destination connectivity, and secret provisioning.
5. Define service/env/source/timestamp and required fields to keep.
6. Describe buffering, retries, duplicates, and replayability.
7. Generate or design a searchable synthetic record.
8. Prove the record appears with proper context in Datadog, or note any unverified boundaries.
9. State how health/volume are monitored and identify the owners.
10. Write a decommissioning or migration plan that avoids accidental double collection.

The exercise is complete when you can point out where logs originate, which components they traverse, and what evidence proves they arrived in the right place. When route choices align with source characteristics, semantics, and recovery mechanisms, Datadog has a solid log collection foundation for parsing, correlation, and incident investigation.