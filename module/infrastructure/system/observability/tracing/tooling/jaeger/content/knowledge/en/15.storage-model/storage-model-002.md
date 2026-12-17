# Backend Selection Criteria by Scale, Search, Cost, and Operations

The storage backend determines how many traces Jaeger can retain, how fast queries return, how much it costs per day, and how many components the operations team must manage. A backend suited for a local environment or small system can become a bottleneck when traffic grows, retention lengthens, or multiple teams search traces concurrently.

With Jaeger v2, trace data is typically ingested via OpenTelemetry/OTLP, passes through a traces pipeline, and is written by a storage exporter to the configured backend. The Query Service reads data from the backend to support searching by trace ID, service, operation, time, and indexed attributes. Therefore, choosing a backend requires evaluating the write path, read path, indexing approach, scalability, and operational model together.

There is no single best backend for every system. The decision should start from the workload and how users search for traces, and then compare cost, availability, security, and operational capability. Specific storage extensions and features may vary across Jaeger v2 distributions; always verify the components included in the image and the configuration supported by the deployed version.

## 1. Start from the Real Workload

Before selecting a backend, describe the amount of data the system produces. Key figures include:

- New traces per second after sampling.
- Average and high-percentile spans per trace.
- Average span size after serialization.
- Percentage of traces retained by head sampling or tail sampling.
- Number of retention days.
- Traffic growth during peak hours and bursts.
- Number of concurrent querying users.
- Ratio of trace ID lookups versus searches by service, operation, tag, and time range.

Do not use application requests per second alone to estimate storage. A single request may produce one span, or it may produce tens or hundreds of spans across multiple services, databases, and message brokers. A trace with many events and attributes can also be significantly larger than a simple trace.

### Units to Distinguish

| Unit | Meaning | Example |
|---|---|---|
| Request rate | Business requests per second | 2,000 request/s |
| Trace rate | New traces per second sent/stored | 400 trace/s |
| Span rate | Spans per second | 8,000 span/s |
| Average spans per trace | Average number of spans in a trace | 20 span/trace |
| Stored bytes per span | Actual storage size per span, including measured overhead | 1.5 KB/span |
| Retention | Duration the backend keeps data | 7 days |

Numbers must share the same scope. If trace rate is measured before sampling while span rate is measured after sampling, the calculation will be wrong. Clearly identify whether each metric is taken at the SDK, collector receiver, processor, or storage exporter.

## 2. Initial Capacity Estimation

A simple estimate helps rule out backend options that are too small before benchmarking.

~~~text
spans_per_day =
  traces_per_second × average_spans_per_trace × 86,400

raw_data_per_day =
  spans_per_day × measured_stored_bytes_per_span

capacity_estimate =
  raw_data_per_day × retention_days
  × index_overhead_factor
  × replication_factor
~~~

This is a planning model, not an exact sizing formula for every storage engine. Stored bytes per span should be measured on representative data after serialization and after applying compression if the backend performs compression. Index overhead and replication factor must come from benchmarks or backend documentation, rather than using a single generic factor across all systems.

### Rough Calculation Example

Suppose the pipeline is expected to store 400 trace/s, each trace averages 20 spans, and measured storage size is 1.5 KB/span:

~~~text
spans_per_day = 400 × 20 × 86,400
              = 691,200,000 span/day

raw_data_per_day = 691,200,000 × 1.5 KB
                 ≈ 1.04 TB/day (decimal units)
~~~

If retention is 7 days, raw span data alone is roughly 7.26 TB before accounting for indexes, replication, compaction overhead, snapshots, and reserve capacity. Actual figures may be lower or higher depending on compression, schema, backend, and the size of attributes/events.

This example shows why span size and sampling rates must be measured before deciding. A small change in spans per trace or retention can make capacity grow very rapidly.

### Plan Headroom for Bursts and Growth

Do not size solely on daily averages. Measure:

- Peak span rate during busy hours.
- Bursts when a failing dependency drives up retries.
- Traffic after rollouts or when sampling policies change.
- Growth in services and number of attributes over time.
- Capacity needed for shard relocation, compaction, repair, or index rebuilds.

The backend needs sufficient resources to ingest peak load without pushing query latency outside targets. If there is only enough capacity for average storage with no headroom for maintenance operations, the system can lose recoverability when a node fails.

## 3. Identify Required Query Patterns

Trace storage typically serves multiple different query patterns. A backend with high write speed is not guaranteed to search well by tags or service/operation. Conversely, a backend with rich search capabilities may require substantial RAM, CPU, and index capacity.

| Query Pattern | Purpose | Backend Support Needed |
|---|---|---|
| Trace ID lookup | Open a trace with a known ID | Fast exact-key lookup |
| Service + time range | Find traces for a service within a time window | Service and timestamp indexing |
| Service + operation | Narrow down by operation | Queryable operation metadata |
| Tag/attribute search | Filter by status, route, error, or attributes | Indexing of required keys and appropriate data types |
| Duration filter | Find slow traces | Efficient duration querying or filtering within reasonable bounds |
| Trace detail read | Load all spans of a trace | Consistent latency when reading data by trace ID |
| Aggregation/analytics | Summarize trends or percentiles | Aggregation support or integration with metrics/analytics systems |

Gather actual queries from operators instead of merely asking whether a backend supports search. You need to know if they usually look up traces by ID from logs, search error requests by service, find slow endpoints, or explore an infrequently used attribute.

### Trace ID Lookup vs. Exploratory Search

Querying by trace ID is typically a read operation with an explicit key. Exploratory search by service, operation, duration, and tags may require indexing a lot of metadata and scanning a wider time range.

If most investigations start from a trace ID in logs, the backend can prioritize point lookups and keep indexes lean. If users frequently search by arbitrary tags or need multi-dimensional queries, you must evaluate the backend's indexing capabilities and cardinality costs.

Do not index every attribute just because you can. Some attributes that vary per request—such as user ID, order ID, or URLs containing unique IDs—can create very high cardinality. Only index fields that serve frequent queries and have a clear data policy.

## 4. Backend Categories and Characteristics to Evaluate

Jaeger v2 uses storage extensions/exporters compatible with the distribution. The backend categories below represent an architectural classification for evaluation; it does not mean every type or every component is built into every Jaeger v2 image.

### Search- and Indexing-Oriented Backends

Search/index systems such as Elasticsearch or OpenSearch are often considered when users need to search by service, time, operation, and indexed fields. They can provide sharding, replicas, metadata querying, and index lifecycle management.

Points to evaluate:

- Index size can exceed raw span data.
- RAM, heap, CPU, and storage I/O strongly impact both ingest and query.
- Mapping/schema and attribute cardinality must be controlled.
- Shard count, replicas, and index rollover affect performance as well as cost.
- Cluster upgrades and mapping changes require clear procedures.
- Wide queries across time ranges or tags can be resource-intensive.

This backend category fits when exploratory search is important and the organization can operate a search cluster. Benchmark both ingest and query under the same workload; do not evaluate based on write speed alone.

### Key- and Time-Oriented Distributed Storage Backends

Wide-column or distributed database systems like Cassandra are often considered when data distribution and horizontal capacity scaling across nodes are needed. Schema design, partition keys, and clustering keys determine which queries are efficient.

Points to evaluate:

- Does the data model fit trace ID lookups and the Jaeger queries that must be executed?
- Can partitions become too large or unevenly distributed?
- How do replication, consistency levels, and topology affect latency/durability?
- Do compaction, repair, tombstones, and node replacement create heavy operational load?
- Does adding nodes improve both ingest and query under real workloads?
- Arbitrary search capabilities may be more limited than in search/index backends.

This category fits when query patterns match the schema and the team has experience operating distributed databases. Do not choose a backend simply because it is marketed as horizontally scalable; verify real Jaeger queries and repair/compaction overhead.

### Simple or In-Memory Backends

In-memory storage is useful for demos, local development, and quick testing. It reduces the number of components to install, but data is typically lost on process restart and capacity is bounded by RAM.

Do not use ephemeral storage as a production backend if requirements call for preserving traces across restarts, HA, long retention, or multiple querying users. Clearly document in demo environments that data does not have production-grade durability guarantees.

### Intermediate Queues or Logs

A message broker or durable log can decouple producers and consumers, absorb bursts, or support replay when downstream systems are temporarily unavailable. However, a queue does not by itself replace Jaeger's trace query backend. A consumer/pipeline is still needed to process and write data into storage that the Query Service can read.

When adding a queue, account for queue retention, lag, retries, dead-letter handling, ordering, duplicate delivery, and replay capacity. A queue improves burst resilience but also introduces another component to operate.

### Object Storage and Archive

Object storage can fit snapshots, backups, or long-term archives at a low cost per GB. However, archiving does not mean the data is directly searchable via the Jaeger UI. You must define how to restore, rehydrate, or build a separate query layer if old traces need to be investigated.

Separating hot data for frequent search from archived data can reduce costs, but the recovery procedure must be tested. An untested backup is not proof of recoverability.

## 5. Comparison Matrix by Requirement

The following matrix is an evaluation framework, not an absolute ranking. Specific features depend on the version, configuration, and supported storage extensions.

| Criterion | Search/index backend | Distributed database | In-memory | Queue + target storage | Object archive |
|---|---|---|---|---|---|
| Ingest throughput | Good if shards/indexes are properly sized | Good when partitions/schema fit | Limited by RAM/process | Can absorb bursts before storage | Depends on object write path |
| Trace ID lookup | Usually well supported | Good if schema is designed for lookup | Depends on storage structure | Not directly queryable | Usually requires restore/query layer |
| Tag search | Rich if fields are indexed | Depends on schema and secondary indexes | Limited by implementation | Determined by target storage | Not supported by default |
| Horizontal scaling | Via shards/nodes | Via nodes/partitions | Limited | Queue and storage scale separately | High storage capacity |
| Retention | Index lifecycle/rollover | TTL or data cleanup mechanisms | Process lifecycle | Separate queue retention and storage retention | Lifecycle/archive policies |
| Operations | Manage shards, mapping, heap, indexes | Repair, compaction, topology | Simple but low durability | Adds queue, lag, and consumers | Manage lifecycle and restore |
| Best-fit goal | Multi-dimensional interactive queries | Schema-driven distributed storage | Local/dev/test | Burst absorption and pipeline decoupling | Backup and long-term retention |

Replace general statements with benchmark results, official documentation, and testing on the actual target version before approval.

## 6. Total Cost Evaluation

License price or price per GB is only part of the cost. Total Cost of Ownership (TCO) should include:

- Compute for ingest, query, and storage nodes.
- RAM/heap and costs of high-memory instances.
- SSD/NVMe or volume types needed for IOPS.
- Capacity for data, indexes, replicas, and snapshots.
- Network traffic between Jaeger, collectors, storage, and query nodes.
- Egress or archive retrieval fees.
- Backups, restore tests, compaction, repair, and upgrades.
- Operational staffing, on-call, and incident response.
- Growth costs as traffic, retention, or cardinality increases.

A backend with a low per-GB storage price that requires many nodes, substantial RAM, and many operational hours can cost more than a managed backend with a higher per-GB rate. Conversely, a managed service can incur high egress, request, or indexing fees under broad queries.

### Separating Write-Path and Read-Path Costs

The write path is driven by span rate, payload size, compression, replication, and index creation. The read path is driven by query volume, time-range width, number of indexed fields, aggregations, and concurrency.

If users frequently search traces by arbitrary tags, indexing costs can be much higher than when mostly querying by trace ID. Measure the ratio of both query patterns and include it in budget estimates.

### Impact of Sampling on Storage Cost

Sampling reduces the number of stored traces, thereby reducing ingest, indexing, and retention footprints. However, sampling too aggressively can lose evidence of rare errors. When comparing backend costs, use the same sampling policy for a fair comparison; then evaluate different sampling scenarios separately.

Tail sampling can retain error/slow traces at a higher rate but requires buffers and memory at the collector. This cost belongs to the ingest pipeline and should not be omitted from TCO when comparing architectures.

## 7. Data Retention and Lifecycle

Retention should reflect how long the operations team needs to investigate incidents, not merely current disk capacity. Questions to answer:

- How long after occurrence are incidents typically detected?
- After how many days are tickets commonly reopened?
- Are there regulatory or contractual data retention requirements?
- Do error traces need to be kept longer than normal traces?
- Can old data be archived and restored only when needed?
- Does the backend support TTL/lifecycle without heavily impacting queries?

For search/index backends, evaluate index rollover, lifecycle policies, shard deletion, and snapshots. For distributed databases, evaluate TTL, tombstones, and compaction. Specific mechanism names and limits depend on the exact backend.

Do not treat increasing retention as a zero-cost operation. Adding one day of retention increases required capacity nearly proportionally to that day's data volume, plus indexes and replicas. If traffic doubles, capacity can also nearly double when sampling and span size remain constant.

### Hot, Warm, and Archive

Some systems tier data:

- **Hot:** recent data, frequently queried, placed on fast storage.
- **Warm:** older data, queried less often, can use cheaper storage or fewer resources.
- **Archive:** long-term data, low cost, may require restore before querying.

Not every Jaeger backend natively supports hot/warm/archive in the same way. Storage lifecycle features or a separate export workflow may be required. Before using this model, verify whether the Query Service can read those tiers or if data must be rehydrated.

## 8. Scalability and Availability

A production backend must handle both normal load and node failures, upgrades, or maintenance.

### Scaling Ingest

Check whether the backend increases throughput when adding nodes/shards, and whether bottlenecks lie in CPU, disk I/O, network, indexing, or partition skew. Measure sustainable write rates with replicas enabled, not just throughput on a single test node.

### Scaling Queries

Measure query latency when multiple users search concurrently. Trace ID lookups and wide service/time-range searches can have very different load characteristics. Check p50, p95, p99, timeouts, and error rates while the backend is ingesting at peak.

### High Availability

Evaluate:

- Replica count and failure domains.
- Behavior when a node or zone is lost.
- Ability to continue writing and reading when a replica is unavailable.
- Backend RPO/RTO and restore procedures.
- How rolling upgrades and shard/partition movement affect queries.
- Whether the system can recover after bursts or disk full events.

HA is not just having multiple replicas. You must verify whether acknowledged writes survive node loss, and whether the Query Service can continue serving during recovery.

## 9. Operational Requirements to Plan Ahead

A backend that is easy to deploy initially but hard to upgrade or recover creates a long-term burden. Before selecting, define who is responsible for:

| Activity | Operational Question |
|---|---|
| Provisioning | Who provisions clusters, volumes, networking, and credentials? |
| Scaling | Who decides when to add nodes, shards, or partitions? |
| Monitoring | Are there metrics for ingest, query, disk, heap, queue, and replication? |
| Backup | How often are backups taken and where are they stored? |
| Restore | Has full or partial data restoration been tested? |
| Upgrade | Is there a zero-downtime upgrade process or is maintenance downtime acceptable? |
| Schema/index | Who manages mappings, migrations, and rollovers? |
| Retention | Who verifies that TTL/lifecycle runs correctly? |
| Security | Who manages auth, TLS, encryption, and read/write permissions? |
| Incident response | Who is on call and are there runbooks for disk full, lag, and node failure? |

If using a managed backend, the provider handles part of the operations, but responsibility for schema, permissions, retention, cost, and restore testing still belongs to the team using the service. Read the shared responsibility boundary clearly rather than assuming "managed" means zero operations.

## 10. Security and Data Isolation

Traces can contain internal endpoints, service names, errors, SQL metadata, and business attributes. The backend must be protected as sensitive operational data.

Criteria:

- TLS between Jaeger and storage when communicating over the network.
- Separate authentication for writers and readers.
- Least-privilege permissions for collectors/Jaeger writing data and the Query Service reading data.
- Encryption at rest if required by the environment.
- Tenant/project controls when multiple teams share a backend.
- Network policies or firewalls restricting direct access.
- Secret management via a secret store; never commit credentials to YAML.
- Data deletion and backup policies aligned with security requirements.

Do not assume Jaeger v2 automatically provides RBAC or multi-tenancy for every backend. Some models require a gateway, proxy, or separate authorization layer. Both the UI, Query API, and direct storage access must be verified.

## 11. Benchmark Backends with Representative Workloads

Do not select a backend solely from spreadsheets or generic benchmarks on the Internet. Build a test with data and queries close to production.

### Data Preparation

- Use traces representing normal requests, error requests, and slow requests.
- Keep spans-per-trace ratios close to the real system.
- Include attributes/events with production-like sizes and cardinality.
- Use the same sampling policy and resource attributes.
- Inject data at both average and expected peak rates.

### Measuring the Write Path

Record:

- Accepted spans and refused spans.
- Export success/failure, retries, and queue lag.
- Sustainable ingest throughput.
- CPU, RAM, disk IOPS, network, and storage growth.
- Time from export until the trace becomes queryable.

### Measuring the Read Path

Run representative queries:

1. Trace ID lookup.
2. Search by service and time range.
3. Search by service and operation.
4. Search by commonly used tags/attributes.
5. Search slow traces by duration.
6. Open a trace with a large number of spans and events.
7. Run multiple concurrent queries during peak ingest.

Record p50/p95/p99 latency, timeouts, error rates, and resource consumption. Do not record only average times, as tail latency is usually what degrades trace search experience.

### Measuring Recovery and Retention

- Simulate losing a node or replica.
- Perform a rolling upgrade if supported by the environment.
- Test backup and restore.
- Verify retention deletes expired data properly.
- Check queries during shard/partition movement or compaction.

A backend should only be accepted when it meets write, read, durability, and operational targets.

## 12. Scenario-Based Decision Matrix

| Scenario | Preferred Direction | What to Verify |
|---|---|---|
| Local learning or demo | In-memory or simple setup | Whether data loss on restart is acceptable |
| Small production, few querying users | Backend with simple deployment and operations | Retention, backup, trace ID lookup, and capacity limits |
| Heavy exploratory tag search | Search/index backend | Index cost, cardinality, query p95/p99, and shard sizing |
| High volume, stable query schema | Distributed database with matching schema | Partitioning, repair, compaction, and real Jaeger queries |
| Heavy ingest bursts | Queue/buffer ahead of target storage if pipeline supports | Queue lag, replay, duplicates, and trace visibility delay |
| Low-cost long-term retention | Hot storage combined with archive | Restore/rehydration process and retrieval time |
| Multiple teams or tenants | Backend and query layer with suitable isolation model | Authorization, isolation, and zero cross-tenant data leakage |

This serves as guidance for building a shortlist. If a backend is not supported by the Jaeger v2 distribution in use, it cannot be selected solely because it fits in theory; verify supported extensions/exporters or integration architectures.

## 13. Backend Selection Examples Across Three Scales

### Personal Development Environment

The goal is learning OTLP, viewing traces, and testing pipeline configurations. Volume is low, data does not need to be retained long, and it can be regenerated. In-memory storage or a simple local option may suffice.

Acceptance criteria:

- The learner understands data can be lost on restart.
- Not used to store production traces.
- HA or long retention is not required.
- Storage can be swapped when moving to a shared environment.

### Medium Production with Frequent Search Needs

The system handles a few hundred traces per second after sampling, a one-week retention, and the operations team regularly searches by service, operation, duration, and error attributes. A search/index backend can be a suitable candidate if the team can operate it and benchmarks prove queries meet targets.

Before choosing, measure bytes/span, index overhead, shard sizing, heap, ingest peak, and p95 query latency. Verify lifecycle/rollover and restore. If queries are primarily by trace ID, evaluate whether a simpler backend meets needs at lower cost.

### Large System, Multiple Clusters, and Multiple Teams

The system handles thousands of spans per second, multiple environments, long retention, and many concurrent users. Dedicated design is needed for ingest gateways, routing, storage clusters, the Query Service, tenancy/security, and archives.

At this scale, the decision is no longer picking a single database. You must benchmark multiple backends against the same workload, measure system-wide costs, define operational ownership, and test failure/restore. Data may need to be separated by environment or tenant to control noisy neighbors and access permissions.

## 14. Impact of Schema and Cardinality

The schema determines which fields the backend must store and index. Resource attributes like `service.name`, `service.version`, and `deployment.environment.name` are typically useful for querying and classification. Span attributes like HTTP method, route, and response status can aid searching by operation.

High cardinality occurs when a key has very many distinct values, such as user ID, order ID, session ID, or URLs containing unique IDs. Indexing every value can increase term counts, index size, memory footprint, and query time.

A practical policy:

- Define an allowlist of attributes needed for frequent searches.
- Keep service and environment identifier fields consistent.
- Normalize routes to prevent dynamic URLs from creating millions of values.
- Keep trace ID and span ID for correlation, but avoid arbitrary extra indexing if the backend does not need it.
- Strip or sanitize sensitive data before storing.
- Measure the impact when adding new fields to the schema/index.

Do not delete every high-cardinality attribute if they are needed for investigation. Evaluate operational value, query patterns, and cost before deciding whether to index, store unindexed, hash, or drop.

## 15. Integrating with Jaeger v2: Verifying the Right Storage Component

Jaeger v2 uses OpenTelemetry Collector-style configuration and components/extensions packaged in the distribution. Before selecting a backend, verify:

1. Does the Jaeger v2 image in use include the required storage extension/exporter?
2. Do component names and configuration schemas match the version?
3. Is the storage exporter wired properly into the traces pipeline?
4. Is the Query Service configured to read the same backend that ingest writes to?
5. Are credentials, TLS, endpoints, and network policies properly aligned?
6. Are backend health checks, metrics, and logs being collected?
7. Are retention and lifecycle configured at the responsible layer?

Do not copy a configuration from Collector Contrib or another Jaeger version without verifying the component exists in the image. Syntactically valid YAML does not guarantee the component is built in or the configuration is supported by the Jaeger v2 distribution.

### Ingest and Query Logic Diagram

~~~text
OpenTelemetry SDKs
       |
       | OTLP
       v
Jaeger v2 / Collector pipeline
  receiver -> processors -> storage exporter
                              |
                              v
                        Trace backend
                              ^
                              |
                        Query Service
                              |
                              v
                         Jaeger UI
~~~

Ingest and query are two separate paths, yet they must point to the same data and same tenant scope. If the exporter writes to backend A while the Query Service reads from backend B, traces may be ingested successfully but never appear in the UI.

## 16. Migrating or Changing Backends

Changing storage backends can affect historical data, queries, retention, and operations. Before migrating:

1. Identify what data must be retained and mandatory retention durations.
2. Check export, snapshot, or schema conversion capabilities from the old backend.
3. Verify the new backend supports required queries and is compatible with Jaeger v2.
4. Load a representative sample of traces and compare search results.
5. Measure ingest/query latency and post-index capacity.
6. Test backup/restore and inspect data after recovery.
7. Plan cutover, rollback, and the window during which data may exist in both backends.
8. Confirm the UI/Query Service reads the right backend after cutover.

Do not delete the old backend immediately after switching writers. Historical traces, links from logs/tickets, and investigative needs may remain within the retention period. If all data cannot be migrated, clearly document the accessible historical range and cutover timestamp.

## 17. Common Backend Selection Mistakes

| Choice or Assumption | Risk | How to Check |
|---|---|---|
| Choosing by price per GB | Ignores index, replica, compute, and staffing | Calculate TCO on real workload |
| Benchmarking ingest only | Search may be slow or time out | Benchmark ingest and query simultaneously |
| Sizing by average instead of peak | Bursts fill queues or cause storage write rejections | Measure peak and headroom |
| Indexing every attribute | Cardinality and costs escalate quickly | Allowlist fields and measure index size |
| Choosing a backend just for horizontal scale | Schema/query patterns may not fit | Benchmark specific Jaeger queries |
| Using in-memory in production | Data loss on restart, lacks HA | Define durability and failure requirements |
| Treating a queue as trace storage | Query Service cannot read directly from a plain queue | Add consumer and target storage |
| Treating archive as searchable | Old traces do not appear in UI | Test restore/rehydrate and measure duration |
| Increasing retention without budgeting | Out of disk or cost overrun | Compute daily storage and replication |
| Not testing restore | Backups may be unusable | Perform periodic restore tests |

## 18. Decision Checklist

Before approving a backend, answer:

- What are average and peak trace and span rates after sampling?
- Have spans/trace and bytes/span been measured on representative data?
- What is the retention period and one-year growth rate?
- Do users mainly look up by trace ID or explore by service, operation, and tags?
- Which attributes need indexing and what is their cardinality?
- What are the targets for ingest throughput, query p95/p99, and availability?
- Is the backend supported by the current Jaeger v2 distribution?
- What are the costs including compute, RAM, disk, index, replicas, network, backup, and staffing?
- Who owns scaling, upgrades, repair, retention, and incident response?
- Have backup/restore, node failures, and rolling upgrades been tested?
- Are environment/tenant isolation and read access controls needed?
- Are archive, migration, and rollback plans in place?

If workload data or benchmarks are not yet available, record the decision as a provisional choice and define what must be measured before scaling production. Avoid turning an initial sizing assumption into a long-term capacity commitment.

## 19. Key Takeaways

- Choose a backend based on real trace rate, span rate, bytes/span, retention, and query patterns.
- Estimate span data, indexes, replicas, snapshots, and headroom for peaks/maintenance.
- Search/index backends fit multi-dimensional search when indexing and operations are sized properly.
- Distributed databases only fit when schema and Jaeger queries align and the team has operational capability.
- In-memory fits demos/local; queues help with buffering; archives serve long-term storage but are not inherently searchable.
- Compare TCO rather than comparing storage price per GB alone.
- Benchmark ingest, query, retention, failures, and restore simultaneously using representative workloads.
- Control cardinality and index only attributes with clear query value.
- Verify the storage component is present in the Jaeger v2 image and the Query Service reads the correct backend.
- Verify security, tenant isolation, backup, restore, and operational ownership before going to production.

The right backend is one that meets write load, search patterns, retention window, and availability targets at an operational cost the organization can sustain. Measure the workload first, benchmark on representative data, verify component compatibility with Jaeger v2, and include backup, index, replica, and staffing costs. Decisions grounded in these measurements will hold up better than picking by brand name or a single capacity number.
