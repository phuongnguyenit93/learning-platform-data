# Apache NiFi and the Dataflow Orchestration Model

## 1. What Problem Does Apache NiFi Solve?

In a data system, information often traverses many sources and destinations: file directories, APIs, message brokers, databases, object storage, and internal services. Each flow may need to read data, validate formats, enrich metadata, filter, route, transform, retry, and write results. If these steps are scattered across separate scripts or services, tracking where data goes and troubleshooting incidents becomes difficult.

**Apache NiFi** is a platform for automating and orchestrating data flows using a graph model. Operators design flows by connecting Processors via Connections. Each Processor performs one task; Connections store FlowFiles awaiting processing; Process Groups encapsulate sub-flows; Controller Services provide shared resources such as database connections or access configurations.

NiFi focuses on moving data from place to place, transforming and routing data, throttling load, tracking lineage, and operating flows. It provides a visual design UI, queuing mechanisms, and provenance so operators can observe where data is going, where it is backed up, and which steps it has passed through.

This lesson belongs to the **Tools and Ecosystem** chapter of the **DATAFLOW_PROGRAMMING** module. We will explore the FlowFile–Processor–Connection model, how NiFi schedules and throttles data, ProcessSession semantics, error handling, cluster execution, and building a controlled file-ingestion flow.

After this lesson, you will be able to:

1. Explain the flow-based programming model used by NiFi.
2. Distinguish FlowFile, Processor, Relationship, Connection, and Process Group.
3. Describe the roles of the FlowFile Repository, Content Repository, and Provenance Repository.
4. Design data paths using Processors and Connections.
5. Configure backpressure, queue prioritizers, and scheduling.
6. Understand ProcessSession commit/rollback and its limits regarding external side effects.
7. Design retries, dead-lettering, and idempotency.
8. Use provenance to trace lineage and investigate errors.
9. Recognize operational issues when running a NiFi cluster and Site-to-Site.
10. Design secure, observable, and maintainable flows.

## 2. The Flow-Based Programming Model

NiFi represents data processing as a directed graph. Nodes are processing components or communication ports; edges are data pathways, typically backed by a queue.

```mermaid
flowchart LR
    S["Source"] --> Q1["Connection / Queue"]
    Q1 --> P1["Processor: Validate"]
    P1 --> Q2["Connection / Queue"]
    Q2 --> P2["Processor: Transform"]
    P2 --> Q3["Connection / Queue"]
    Q3 --> D["Destination"]
    P1 --> E["Failure route"]
```

Data moves through the flow as FlowFiles. A Processor receives a FlowFile, performs an operation, and transfers it to one or more Relationships. Connections link output Relationships to the next Processor or receiving port.

This model separates:
- **Processing logic:** what a Processor does to data.
- **Data control flow:** where Connections carry FlowFiles.
- **Buffering:** queues hold data when producer and consumer speeds differ.
- **Operations:** the scheduler decides when and how many tasks run.
- **Observability:** provenance and metrics show which steps data has passed through.

NiFi does not require designers to write an overarching control program that calls each step sequentially. Instead, you declare the topology and configure relationships between steps; the runtime orchestrates execution.

## 3. Core Components

| Component | Role | Example |
|---|---|---|
| FlowFile | Unit of data moving through a flow | A CSV file or a JSON event |
| Processor | Performs a processing step | GetFile, UpdateAttribute, RouteOnAttribute |
| Relationship | Outcome branch of a Processor | success, failure, unmatched |
| Connection | Links components and holds a queue | Queue between Validate and Transform |
| Process Group | Encapsulates a sub-flow | Ingest or archive group |
| Input/Output Port | Entry/exit point of a Process Group | Port receiving data from another flow |
| Funnel | Merges multiple data paths | Combining multiple branches |
| Controller Service | Shared configuration/resource | DB connection pool, Record Reader |
| Parameter Context | Configuration parameters for a Process Group | URL, directory, environment value |
| Reporting Task | Sends metrics or operational events | Reports status to a monitoring system |

Specific Processor names and properties may vary across versions, installed NARs, and deployment configurations. In real deployments, check the documentation for the exact NiFi version running.

## 4. FlowFile: Metadata and Content

A FlowFile is the basic unit of data a Processor receives and forwards. It consists of two conceptual parts:

- **Attributes:** key/value metadata, such as `filename`, `mime.type`, `source.system`, `ingest.timestamp`, `correlation.id`.
- **Content:** the actual payload, such as the bytes of a CSV file, JSON, or binary data.

Example FlowFile:

```text
Attributes:
  filename = orders-2026-12-06.csv
  source.system = order-export
  mime.type = text/csv
  ingest.batch = batch-42

Content:
  order_id,account_id,amount
  1001,ACC-10,125.50
  1002,ACC-20,80.00
```

Attributes are suited for routing, filtering, and passing metadata between Processors. Content holds the business data. Some Processors only modify attributes; some read/write content; others merely route FlowFiles to different branches.

### 4.1. Do Not Confuse Attributes with Content

RouteOnAttribute typically decides branches based on attributes and NiFi Expression Language. It does not automatically parse every field inside JSON/CSV content.

If you need to inspect or transform structured data, use Processors supporting Record Reader/Writer or Processors specialized for that format. Do not convert a large JSON file into a string or try to infer its inner contents from a filename expression.

### 4.2. FlowFile and Immutability

Processors interact through a ProcessSession and receive a new FlowFile reference when modifying attributes or content. This approach allows the framework to version metadata/content and commit changes per session. Do not store FlowFile references in static variables or use them outside the ProcessSession provided by the framework.

## 5. Processor and Relationship

A Processor is the node performing work. Each Processor typically has:
- Properties to configure behavior.
- Relationships describing outcome branches.
- Scheduling configuration controlling how it runs.
- Input requirements and output behavior.
- Controller Service dependencies if shared resources are needed.

Examples:
- `GetFile` reads files from a directory.
- `UpdateAttribute` adds or updates attributes.
- `RouteOnAttribute` routes based on metadata conditions.
- `ConvertRecord` converts records using a Record Reader/Writer.
- `PutFile` writes files to a directory.
- `PublishKafka` or `PutDatabaseRecord` sends data to target systems when the corresponding NAR is available.

### 5.1. Relationships Are Routing Contracts

A Processor may have Relationships such as `success` and `failure`. The Processor routes each FlowFile to the corresponding Relationship; Connections bind that Relationship to the next step.

Every Relationship must be handled explicitly. An unconnected or non-auto-terminated Relationship can make a Processor invalid or prevent data from taking the intended path, depending on Processor configuration.

### 5.2. Separate Success and Error Branches

An operable flow typically has a success path, a bounded retry path, and a dead-letter/reject path. Avoid looping all errors back to the start of the flow indefinitely, as this can create a hot loop and cause queues to grow continuously.

## 6. Connection and Queue

A Connection serves as both a graph edge and a queue holding FlowFiles between two components. Queues create temporal decoupling: the upstream Processor can enqueue data while the downstream Processor pulls it when the scheduler permits.

Connections typically provide:
- Queue size by FlowFile count.
- Queue size by total data size.
- Backpressure object threshold.
- Backpressure data size threshold.
- FlowFile expiration.
- Prioritizers to order how data is dequeued.
- Load balancing configuration when clustered, depending on version.

### 6.1. Queues Are Not Long-Term Business Storage

NiFi queues are in-flow buffers managed by repositories. They absorb rate differences between Processors, but should not replace a data lake, message broker, or long-term archive.

If long-term retention, archiving, or durable storage is required, route data to an appropriate storage system and define explicit deletion/retention policies.

### 6.2. Queue Prioritizers

Without a configured prioritizer, queues are generally processed in a default order. You can prioritize oldest FlowFiles, newest FlowFiles, or by attribute depending on version capabilities. Changing prioritizers can affect fairness: continuously prioritizing newest data can starve older data.

Only alter queue ordering when business requirements permit and when you monitor data age.

## 7. Process Group, Port, and Controller Service

Process Groups encapsulate part of a flow into a unit with clear boundaries. Examples:
- `ingest-orders`: receives and validates orders.
- `normalize-orders`: normalizes records.
- `publish-orders`: writes to a broker or database.
- `archive-errors`: stores failed records and diagnostic metadata.

A Process Group can contain Processors, Connections, Funnels, Ports, and child Process Groups. Input/Output Ports connect an internal flow to external flows or other Process Groups.

### 7.1. Controller Service

A Controller Service provides shared resources or configuration to multiple Processors. Examples:
- Database connection pool.
- Record Reader/Writer.
- SSL Context Service.
- Distributed cache client.
- Schema access service.

A service must be configured and enabled before dependent Processors run. Scope and lifecycle depend on the service type and NiFi structure.

### 7.2. Parameter Context

Parameter Contexts separate environment values from flow configuration. Parameters can be used for:
- Input/output directories.
- Database URLs.
- Topic names.
- Endpoints.
- Batch sizes or thresholds.
- Protected sensitive parameters.

Using parameters allows moving flows across dev, staging, and production without editing individual Processor logic. Never hard-code credentials in flow definitions or place secrets into attributes that may appear in provenance.

## 8. Repositories and Data Provenance

NiFi persists state and data across repositories with distinct roles. Exact names, implementations, and configurations depend on the version, but fall into three main categories:

| Repository | Conceptual Role |
|---|---|
| FlowFile Repository | Tracks FlowFile and queue metadata and state |
| Content Repository | Stores the content bytes of FlowFiles |
| Provenance Repository | Stores events recording data origin and processing history |

Separating metadata, content, and provenance allows the runtime to manage queues, payloads, and lineage for distinct operational needs.

### 8.1. Data Provenance

Provenance records events such as FlowFile creation, reception, attribute/content modification, routing, cloning, merging, sending, or dropping. Depending on event types and configuration, operators can trace:
- Which source a FlowFile came from.
- Which Processor processed it.
- When events occurred.
- Where the FlowFile was routed.
- Whether forks/clones or merges happened.
- How content/attributes changed at each step, when events and access permissions allow.

### 8.2. Provenance Aids Investigation

When a record is incorrect or missing, provenance helps identify its path and where the issue arose. However, provenance does not replace business logs, audit databases, or distributed tracing across systems outside NiFi.

Provenance retention and indexing must be sized for disk capacity. FlowFile content may contain sensitive data; grant view/download access to provenance content strictly on a need-to-know basis.

## 9. ProcessSession and Transaction Boundaries

Processors interact with FlowFiles through a `ProcessSession`. The session provides operations such as:
- `get` to retrieve FlowFiles from input queues.
- `read` content.
- `write` content.
- `putAttribute`/`removeAttribute`.
- `create`, `clone`, or `merge` FlowFiles.
- `transfer` to a Relationship.
- `remove` a FlowFile.
- `penalize` a FlowFile when delaying retries.

When a Processor invocation completes successfully, the framework commits the session and applies corresponding FlowFile/queue updates. If the Processor fails in a way that rolls back the session, changes inside the session are not committed and the FlowFile can return to its prior state per framework mechanics.

### 9.1. A Session Is Not a Distributed Transaction

If a Processor calls an HTTP service, writes to a database, or sends a message to an external system, those side effects do not automatically roll back simply because `ProcessSession` rolls back.

Example:
1. Processor sends a payment request to an external service.
2. The service processes it successfully.
3. The Processor crashes before the session commits.
4. The FlowFile is reprocessed.
5. The payment request may be sent a second time.

Therefore, use idempotency keys, target-system transactions, upserts, or reconciliation mechanisms. Never infer end-to-end exactly-once solely from NiFi managing `ProcessSession`.

### 9.2. Design Commit Boundaries Deliberately

Define when a FlowFile is considered complete, when the source can be acknowledged, and how to recover if the sink received data before NiFi committed the session. This is a pipeline-wide semantic decision, not merely a Processor setting.

## 10. Backpressure and Data Throttling

Backpressure is the ability to slow upstream components when downstream lacks capacity. In NiFi, Connections define backpressure thresholds by FlowFile count and/or data size.

Example:
- Object threshold: max 10,000 FlowFiles.
- Data size threshold: max 2 GB.

These are illustrative values. Real thresholds must reflect heap, Content Repository capacity, payload sizes, downstream speeds, and SLAs.

When a queue reaches its threshold, NiFi throttles further admissions into that Connection; upstream Processors may be prevented from transferring more FlowFiles into that queue until it drains. Exact scheduling behavior depends on topology, Relationships, and version.

### 10.1. Set Size Thresholds, Not Just Object Counts

10,000 small FlowFiles may take little space; 100 large FlowFiles can consume significant disk. Configure both object count and data size thresholds when workloads have variable record sizes.

### 10.2. Backpressure Works Only with an End-to-End Capacity Policy

If a source cannot pause, data can still pile up elsewhere such as in an upstream broker, filesystem, or API. Determine:
- Can the source slow down or pause?
- What is the maximum NiFi queue capacity?
- When the queue is full, will the source retry, reject, or retain data?
- Does downstream impose rate limits?
- Is there an external durable buffer?
- What alerts fire as queue age rises?

### 10.3. Queue Age Is Often More Informative Than Count Alone

A queue with 500 FlowFiles is not necessarily a problem at high throughput. However, if the oldest FlowFile has waited 30 minutes, an SLA may already be violated. Monitor oldest FlowFile age, queue bytes, queued count, and processing latency together.

## 11. Scheduling and Parallelism

The NiFi scheduler decides when a Processor is invoked and how many tasks can run concurrently.

Common settings include:
- Scheduling strategy, e.g., Timer-driven or CRON-driven.
- Run Schedule.
- Concurrent Tasks.
- Run Duration or per-invocation execution time limits, depending on version.
- Yield Duration.
- Execution node, such as running on all nodes or primary node only if supported by the Processor.

### 11.1. Concurrent Tasks

Increasing concurrent tasks can increase throughput when a Processor is independent and downstream has capacity. However, it can also:
- Increase concurrent requests to APIs.
- Increase database contention.
- Increase memory and connection usage.
- Build larger downstream queues.
- Make data ordering less predictable.

Do not set concurrency solely by CPU core count. Account for limits on sources, sinks, connection pools, rate limits, and FlowFile sizes.

### 11.2. Timer-Driven and CRON-Driven

Timer-driven fits Processors triggered at regular intervals. CRON-driven fits deterministic calendar schedules. Available strategies and options may vary by version and Processor.

For continuous processing, balance target latency, run schedule, and queue behavior. For scheduled runs, clarify timezone and behavior if a node is down at the scheduled time.

### 11.3. Yield

Yield pauses scheduling for a Processor when there is no useful work or to avoid tight error loops. Yield does not replace a retry policy and should not mask a persistently failing dependency without alerting.

## 12. Retries, Penalization, and Dead-Lettering

A production flow must explicitly define how to handle FlowFiles that cannot be processed immediately.

General pattern:

```mermaid
flowchart TD
    A["Process FlowFile"] --> B{"Outcome"}
    B -->|Success| C["Success sink"]
    B -->|Transient failure| D["Retry counter + delay"]
    D --> E{"Retry budget left?"}
    E -->|Yes| A
    E -->|No| F["Dead-letter / reject"]
    B -->|Invalid data| F
```

### 12.1. Bounded Retries

You can increment an attribute such as `retry.count`, use a dedicated retry queue, and apply delay/penalization to prevent tight retry loops. Once retries exceed the threshold, route the FlowFile to a dead-letter destination for operator inspection.

Classify failures:
- Transient errors: timeouts, rate limits, service unavailable.
- Data errors: missing fields, invalid schemas, parse failures.
- Configuration errors: credentials, endpoints, or permissions.
- Programming errors: violated invariants.

Do not infinitely retry data errors or configuration errors.

### 12.2. Dead-Letter Needs Sufficient Context

Retain:
- Original FlowFile or an appropriate policy-compliant copy.
- Error code and error message scrubbed of secrets.
- Processor/stage where the error occurred.
- Timestamp.
- Retry count.
- Correlation ID and source identity.

Dead-letter handling is part of operations. Establish retention, alerting, and a replay workflow once the root cause is fixed.

### 12.3. Replay Requires Idempotency

When re-injecting a FlowFile from dead-letter back into the main flow, know whether the sink already wrote the data earlier. Use a business key or idempotency key to prevent duplicates.

## 13. Clustering and Data Distribution

NiFi can run standalone or in a cluster. In a cluster, nodes coordinate to execute the flow; flow configuration is synchronized through NiFi's clustering mechanism, while actual FlowFiles and tasks are processed across nodes according to topology and scheduling configuration.

Key concepts:
- **Cluster Coordinator:** coordinates cluster membership state.
- **Primary Node:** elected node for tasks requiring primary-only execution.
- **Node:** member executing Processors and handling FlowFiles.
- **Site-to-Site:** protocol for exchanging FlowFiles between NiFi instances/Process Groups.
- **Connection load balancing:** distributes FlowFiles across nodes using supported strategies.

### 13.1. Primary Node Does Not Mean All Work Runs on One Node

Some Processors must run on the primary node—for example, when only one instance should poll a source lacking consumer coordination. Many other Processors can run on all nodes. Choose execution placement according to source/sink semantics to avoid duplicate reads or excessive consumers.

### 13.2. Load Balancing and Partition Keys

If records with the same key must reach the same node, a partition-by-attribute strategy can help when supported and properly configured. Round-robin spreads load but does not preserve key affinity. Single-node routing concentrates data on one node and can create a bottleneck.

### 13.3. Local Filesystems in a Cluster

A local path on one node is not automatically the same directory on another node. Flows using `GetFile`/`PutFile` must clarify whether files live locally, on a shared filesystem, or via a distributed mechanism. If all nodes poll a shared directory, prevent duplicate processing using appropriate coordination.

## 14. Site-to-Site and Inter-NiFi Connectivity

Site-to-Site enables exchanging FlowFiles between NiFi instances or Process Groups. It is useful when:
- Separating ingestion flows from processing flows.
- Moving data across network zones.
- Splitting ownership across teams.
- Connecting edge NiFi instances to a central data center.
- Enforcing security and operational boundaries.

A Remote Process Group represents a remote endpoint inside a flow. Configure the endpoint, transport, authentication, authorization, and network routes appropriately.

Site-to-Site is a mechanism for transferring FlowFiles between NiFi endpoints; it does not automatically replace a message broker for every workload. Choose based on retention, replay, fan-out, consumer independence, and operability requirements.

## 15. Flow and Data Security

Flows routinely handle sensitive data and credentials, so security must be designed alongside topology.

Key practices:
- Enable TLS for appropriate communications across browsers, nodes, clients, and remote endpoints.
- Manage identities, users/groups, and least-privilege policies.
- Restrict who can view, edit, start/stop Processors, or access provenance.
- Store credentials in Sensitive Parameters or appropriate secret providers, never hard-coded in plain properties.
- Never write tokens/passwords into FlowFile attributes, logs, or error messages.
- Control provenance content access and retention since it may hold sensitive payloads.
- Manage certificate rotation and trust configuration.
- Separate flow administration permissions from data-content viewing permissions.

### 15.1. Parameter Contexts Do Not Automatically Protect All Data

Parameters separate configuration from flow logic. Only parameters marked sensitive receive corresponding protection. Do not treat every parameter or attribute as a secret store.

### 15.2. Provenance Access Control

Provenance aids investigation, yet it can also expose data payloads. Grant role-based access, bound retention, and follow organizational data policies.

## 16. Hands-On Example: Ingesting and Routing CSV Files

We build a simple flow on a single NiFi instance:

```mermaid
flowchart LR
    A["GetFile<br/>/data/inbox"] --> B["UpdateAttribute<br/>source.system"]
    B --> C{"RouteOnAttribute<br/>filename endsWith .csv"}
    C -->|csv| D["PutFile<br/>/data/accepted"]
    C -->|unmatched| E["PutFile<br/>/data/rejected"]
    D --> F["Success"]
    D -->|failure| G["Error queue"]
    E --> H["Review queue"]
```

### 16.1. Configuring the Source

Use `GetFile` to read files from `/data/inbox`. Ensure the OS user running NiFi has read permissions on the directory. If originals must be kept, configure source-file handling according to your archive policy.

This example runs on a single instance. In a cluster deployment, explicitly decide which node reads the directory or use a safe distributed source; never assume a local directory is shared across nodes.

### 16.2. Adding Metadata

Connect `GetFile`'s `success` Relationship to `UpdateAttribute`. You can add:
- `source.system = legacy-export`
- `ingest.kind = file`
- `data.classification = internal`

Only attach metadata with clear provenance. Never place secrets or credentials into attributes.

### 16.3. Routing by Filename

In `RouteOnAttribute`, add a dynamic property:
- Property name: `csv`
- Value: a NiFi Expression Language expression checking whether `filename` ends with `.csv`.

Connect the `csv` Relationship to the accepted directory. Connect the `unmatched` Relationship to the rejected directory. Note that this check inspects only the filename; it does not validate that the file content is valid CSV.

### 16.4. Writing Files

Configure two `PutFile` Processors:
- Accepted directory: `/data/accepted`
- Rejected directory: `/data/rejected`

Route `success` and `failure` Relationships per policy. Add a dedicated queue for write failures to perform bounded retries or dead-lettering.

### 16.5. Verifying the Flow

1. Place a valid `.csv` file in the inbox.
2. Verify the FlowFile routes via `csv` and appears in accepted.
3. Place a `.txt` file in the inbox.
4. Verify the FlowFile routes via `unmatched` and appears in rejected.
5. Check queue count, queue bytes, and provenance.
6. Temporarily stop the destination Processor and observe queue growth.
7. Restart the Processor and confirm the queue drains.
8. Test duplicate filenames and `PutFile`'s conflict resolution settings.

To validate actual CSV structure, extend the flow with a Record Reader and a schema/record-validation Processor. Extension-based routing is only an initial classification step.

## 17. Record-Oriented Processing and Schemas

When processing JSON, CSV, Avro, or schema-backed records, use NiFi's Record API when supported by Processors.

A record-oriented flow can:
1. Read content via a Record Reader.
2. Validate fields and schemas.
3. Transform or enrich fields.
4. Filter/route per record or per FlowFile depending on the Processor.
5. Write output via a Record Writer.

Controller Services typically configure Record Reader/Writer and schema access. Align on:
- Schema version.
- Field types and nullability.
- Timestamps/timezones.
- Decimal precision/scale.
- Unknown field policy.
- Invalid record policy.
- Encoding and delimiters for CSV.

Not every Processor supports record-level routing. Some Processors route entire FlowFiles; others split records into separate FlowFiles. Read specific Processor semantics before designing queues and backpressure.

## 18. Versioning, Deployment, and Flow Changes

A flow is configuration that directly affects production data. Manage changes as reviewed artifacts:
- Split Process Groups by responsibility.
- Name Processors, Relationships, and queues clearly.
- Use Parameter Contexts for environment-specific values.
- Version flows using your deployed version control / Registry mechanism.
- Review changes to connections, retries, and backpressure.
- Test with representative data before promoting.
- Maintain a rollback or flow-version recovery plan.
- Document NAR/extension requirements and Controller Service dependencies.

A small change to a Relationship or queue can divert data onto a different branch. When deploying a new version, verify how FlowFiles sitting in existing queues will be handled and whether schemas remain compatible.

## 19. Monitoring and Troubleshooting

Monitor both Processor state and queue/repository health.

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Queue grows continuously | Downstream slow or source too fast | Check processor latency, backpressure, and sink |
| Queue age increases | FlowFiles waiting too long | Check oldest age, scheduling, and blocked relationships |
| Processor not running | Disabled, invalid, yielding, or no input | Check bulletins, schedule, and input queues |
| Many failures | Schema, credentials, endpoint, or bad data | Classify failures and inspect provenance |
| Content Repository grows | Large payloads, high queues/retention | Check queues, content claims, and retention |
| Provenance grows rapidly | High event volume | Tune retention/indexing to requirements |
| Cluster node disconnects | Network, TLS, or node health | Check coordinator, heartbeats, and certificates |
| Low sink throughput | Rate limits, DB contention, or network | Measure latency and downstream limits |

### 19.1. Start from the Queue with the Highest Data Age

Queue count only tells you how many FlowFiles are waiting. Queue age tells you how long data has been waiting. Find the queue with the highest oldest FlowFile age, trace its upstream and downstream Processors, and inspect:
- Are Processors running and valid?
- Are there repeating bulletins or exceptions?
- Has a backpressure threshold been hit?
- Is downstream rate-limiting or timing out?
- Is one partition/node unusually slow?

### 19.2. Trace a FlowFile with Provenance

Locate the relevant FlowFile or event, follow its lineage, and identify the last Processor that handled it. Compare before/after attributes, event types, and timestamps. If content is sensitive, inspect it only with proper authorization and need.

### 19.3. Metrics to Observe

- Input/output FlowFile counts.
- Bytes read/written.
- Processing duration and task counts.
- Queue object count, data size, and oldest age.
- Backpressure state.
- Repository disk usage.
- JVM heap, GC, and CPU.
- Cluster node status.
- Failure/retry/dead-letter counts.
- Sink response latency.

## 20. NiFi in the Data Ecosystem

NiFi usually complements other tools rather than replacing all of them.

| Tool / Tool Group | Primary Role | How It Pairs with NiFi |
|---|---|---|
| Apache Kafka | Durable event log and pub/sub | NiFi ingests, transforms, and publishes/consumes topics |
| Apache Flink | Stateful stream processing and event-time | NiFi collects/routes; Flink performs continuous computation |
| Apache Spark | Batch and distributed analytics | NiFi prepares/moves data into processing zones |
| Apache Airflow | Task/DAG workflow orchestration | Airflow orchestrates batch jobs; NiFi runs continuous dataflows |
| Object storage / Data lake | Long-term data storage | NiFi lands data into buckets/tables per policy |
| Schema Registry | Schema/version management | Readers/Writers and producers/consumers share compatible schemas |

NiFi focuses on data movement, routing, transformation, and flow operations. Kafka focuses on log/event distribution; Flink/Spark focus on distributed computation; Airflow focuses on task/workflow orchestration. Boundaries can overlap in practice, yet picking the right tool avoids building an oversized runtime purely out of manual flows.

## 21. Practice Lab: Building an Ingest Flow with Retry and Dead-Letter

### Context

A system receives order files from multiple partners. Files must be classified, schema-validated, enriched with source metadata, and sent to a downstream API. The API may time out or return transient errors.

### Requirements

Design a flow capable of:
- Receiving files while preserving source metadata.
- Classifying formats.
- Validating schemas.
- Sending data to the API.
- Retrying transient errors with bounded attempts.
- Routing data errors to a dead-letter queue.
- Tracking lineage and queue age.
- Preventing duplicate writes on replay.

### Implementation Steps

1. Create a Process Group `partner-order-ingest`.
2. Add an input Processor suitable for the file/API source.
3. Use `UpdateAttribute` to attach partner ID, ingest timestamp, and correlation ID.
4. Use a Record Reader/Writer to parse and normalize records.
5. Route valid and invalid records according to Processor semantics.
6. Send valid records to the API using an appropriate Processor.
7. Classify transient errors vs. permanent errors.
8. Increment a retry count and apply delay/penalization for transient errors.
9. Move FlowFiles exceeding the retry budget to a dead-letter destination.
10. Use an idempotency key derived from partner ID and business record ID.
11. Set backpressure thresholds on queues between stages.
12. Inspect provenance to verify source and processing history.
13. Stop downstream temporarily and observe queue growth and backpressure.
14. Restore downstream and verify data resumes flowing.
15. Replay a FlowFile from dead-letter after fixing an issue and verify duplicate handling.

### Acceptance Criteria

- The flow has clear Process Groups and component names.
- Every Relationship is explicitly connected or intentionally auto-terminated.
- Queues have both object-count and data-size backpressure thresholds.
- Data errors and transient errors follow two distinct policies.
- Retries are bounded and dead-letter retains diagnostic context.
- The sink uses idempotency or duplicate prevention.
- Provenance traces FlowFiles from source to sink.
- Queue age, bytes, and failure metrics are monitored.
- Stopping/restoring downstream does not lose queued FlowFiles.
- Cluster mode addresses local sources and node failures.

## 22. Common Design Mistakes

**Treating a FlowFile as merely a file on disk.** A FlowFile is a runtime-managed abstraction comprising metadata and content.

**Putting large payloads into attributes.** Attributes suit small metadata; payloads belong in content.

**Assuming RouteOnAttribute parses JSON bodies.** It evaluates attributes/Expression Language; use Record Processors to inspect content fields.

**Leaving Relationships unconnected.** Flows can become invalid or drop/stall data on unhandled branches.

**Allowing infinite retries.** Permanent errors loop endlessly and consume queue capacity.

**Configuring backpressure only by object count.** Large payloads can exhaust disk even when FlowFile counts are low.

**Increasing Concurrent Tasks arbitrarily.** Downstream can be overwhelmed or suffer contention.

**Treating ProcessSession as a distributed transaction.** External side effects do not roll back automatically.

**Using provenance instead of business auditing.** Provenance records flow history, not the target system's business audit records.

**Having all nodes poll the same local directory.** Causes duplicate processing or inconsistent behavior in a cluster.

**Storing secrets in attributes.** Secrets can leak into provenance or logs.

**Using queues as long-term storage.** Queues require capacity limits and retention bounds; long-term data belongs in dedicated archive storage.

## 23. Pre-Production Checklist for NiFi Flows

1. **Topology:** Are Process Groups and source-to-sink paths clear?
2. **FlowFile:** Are attributes and content used appropriately?
3. **Relationships:** Are success, failure, unmatched, and other branches handled?
4. **Connections:** Do queues enforce object-count and data-size limits?
5. **Prioritizer:** Does queue ordering affect fairness or SLAs?
6. **Backpressure:** Do sources react properly when downstream slows down?
7. **Scheduling:** Are run schedule, concurrent tasks, and yield appropriate?
8. **Session:** Are commit/rollback semantics properly understood?
9. **External effects:** Does the sink support idempotency or appropriate transactions?
10. **Retry:** Do transient errors have bounded budgets, delays, and limits?
11. **Dead-letter:** Does it preserve record identity and error context?
12. **Provenance:** Are retention and access controls appropriate?
13. **Repositories:** Are disk capacity, persistence, and cleanup monitored?
14. **Controller Services:** Are service dependencies enabled and lifecycle-managed?
15. **Parameters:** Are endpoints, directories, and secrets separated from flow logic?
16. **Security:** Are TLS, user/group policies, and sensitive parameters configured?
17. **Cluster:** Have primary execution, node placement, and local filesystems been addressed?
18. **Site-to-Site:** Are remote endpoints, identities, and network policies clear?
19. **Versioning:** Is the flow reviewed, versioned, and backed by a rollback plan?
20. **Observability:** Are queue age, throughput, failures, repositories, and node metrics alerted?
21. **Recovery:** Have replay and duplicate handling been tested?
22. **Compatibility:** Are Processors/NARs and properties verified on the target NiFi version?

Apache NiFi turns data flows into an operable graph: FlowFiles carry metadata and content, Processors perform discrete steps, and Connections maintain queues that enforce throttling boundaries. ProcessSession manages FlowFile changes within internal transaction boundaries; provenance supports lineage tracing; and backpressure, scheduling, and clustering control runtime load. To make flows reliable, pair these with bounded retries, dead-lettering, idempotency, security, and queue monitoring. NiFi plays a vital role in the dataflow ecosystem, particularly for moving, routing, and operating data across heterogeneous systems.
