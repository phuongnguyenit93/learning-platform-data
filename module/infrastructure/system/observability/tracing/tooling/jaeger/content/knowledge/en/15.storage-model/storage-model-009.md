# How Read, Write, Search, and Dependency Aggregation Capabilities Differ Across Backends

Jaeger v2 can store traces across many types of backends, yet implementing the same Jaeger interface does not mean every backend shares identical read, write, search, and aggregation capabilities. Each database brings its own data model, indexing approach, write-acknowledgment mechanics, retention, and scaling behavior. These differences directly impact Trace ID lookups, searching traces by service/tag/time, rendering dependency graphs, handling heavy load, and diagnosing missing data.

Cassandra fits a distributed key-value model and excels at reading traces by ID, whereas general search is constrained by how Jaeger builds indexes and filters application-side. Elasticsearch and OpenSearch deliver stronger search, filtering, and aggregation through document indexing, yet require managing shards, bulk writes, refreshes, and index lifecycles. Badger persists locally on disk but fits only a single node; memory storage is handy for demos yet loses data when the process stops. ClickHouse is a columnar backend with strong analytical potential, yet remains experimental in Jaeger v2.23. Kafka acts as a buffer between collector and real storage rather than a store Jaeger Query searches directly.

This lesson compares backends across four operation groups: writing traces, reading traces, searching, and aggregation. You will learn to pick a backend for your load and operational requirements, understand differences in durability and search capabilities, distinguish raw trace storage from dependency/metrics aggregation, and inspect each layer when ingested traces cannot be queried as expected.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish write, read-by-ID, search, and aggregation in the trace lifecycle.
- Explain why different backends produce different query behavior and operational costs.
- Compare memory, Badger, Cassandra, Elasticsearch, OpenSearch, and ClickHouse.
- Distinguish a Kafka buffer from the storage backend Query reads.
- Understand the impact of indexes, shards, bulk writes, refreshes, and TTL.
- Distinguish data acknowledged as written by the backend from data visible in search results.
- Explain why dependency graphs require separate aggregation jobs on distributed storage.
- Distinguish SPM's metrics backend from trace storage.
- Describe the services in the gRPC Remote Storage API for custom backends.
- Design layer-by-layer write/read/search/aggregation checks and failure diagnostics.

## 1. The Four Storage Operation Groups

When an application sends spans to Jaeger, data passes through the collector pipeline and storage exporter. Jaeger Query then reads data to serve Search, Trace details, Dependencies, or APIs. This lifecycle splits into four operation groups:

| Operation | Question to Answer | Example |
|---|---|---|
| Write | How does the backend accept and store spans? | Writing span batches via OTLP pipeline |
| Read | By which identifier can a trace be retrieved? | Fetching a trace by Trace ID |
| Search | Which filter conditions are possible and at what cost? | Service, operation, tag, time, duration |
| Aggregation | Into what structures can data be aggregated? | Service dependency graph, RED metrics |

These four operations are related yet distinct. A backend may write traces fast while multi-tag searches are expensive. A backend may persist data durably yet only surface results in Search after a refresh cycle. A system may read individual traces cleanly while dependency graphs appear empty because the aggregation job has not run.

```mermaid
flowchart LR
    A["OTLP Application"] --> B["Collector pipeline"]
    B --> C["Storage exporter"]
    C --> D["Trace backend"]
    D --> E["Read by Trace ID"]
    D --> F["Search by service/tag/time"]
    D --> G["Aggregation jobs or Query"]
    E --> H["Jaeger Query / UI"]
    F --> H
    G --> H
```

### Write Does Not Equal Searchable

A span may be acknowledged as written by the backend without yet appearing in search results. For instance, Elasticsearch acknowledges that a bulk request is durably written, yet documents do not enter the search view until the next index refresh. Conversely, a write may be accepted by the collector before the backend confirms storage if the pipeline uses a queue or async write mode.

When investigating "sent trace but cannot find it", pinpoint the last component that confirmed success: receiver, processor, exporter, backend write, refresh/index, and Query. Looking solely at an HTTP response from the OTLP receiver does not prove spans are durable and searchable.

### Read by ID Differs from Search

Read by ID starts from a specific identifier and can leverage direct keys or partitioning. Search must locate traces matching multiple conditions across a broader dataset. Therefore, a backend optimized for key lookups is not automatically optimal for combined service, operation, tag, and time queries.

### Aggregation Is a Separate Layer

Dependency graphs and RED metrics do not appear automatically just because raw traces are stored. They require mechanisms to compute and store derived data: on-demand calculation, batch jobs, streaming jobs, metrics connectors, or backend aggregation queries. Inspect both raw traces and aggregated data.

## 2. Backend Capability Matrix

The table below summarizes operational traits of Jaeger v2.23 backends. This serves as a comparative guide rather than an absolute benchmark; real throughput and latency depend on workload, schema, configuration, hardware, and database version.

| Backend | Trace Write | Trace Read | Search | Aggregation and Key Limits |
|---|---|---|---|---|
| Memory | Writes straight to RAM | Reads traces still in RAM | Searches trace set held in memory | Dependency graph computed on-demand; data lost on process stop |
| Badger | Writes to local disk | Reads from embedded key-value store | Fits single node; no scale-out capability | Local store cannot be shared across standalone collector/query without remote storage |
| Cassandra | Distributed writes via CQL | Efficient Trace ID reads | Search built by Jaeger on key-value/secondary indexes; more limited than ES/OS | Native TTL; dependency graph requires separate job on distributed storage |
| Elasticsearch | Bulk document writes | Reads by ID and queries index | Strong search/filter via indexes and mappings | Flexible aggregation; requires managing shards, refreshes, rollover, and durability mode |
| OpenSearch | Bulk document writes, shared implementation with Elasticsearch | Reads by ID and queries index | Strong search/filter with analytics support | Fits distributed search; requires managing indexes, shards, retention, and write mode |
| ClickHouse | Writes to columnar tables with materialized views | Reads via queries on tables | Potential for querying/analytics over large datasets | Experimental in Jaeger v2.23; schema subject to change |
| Kafka | Writes messages to topic | Ingester consumes messages from topic | Not a Search backend for Jaeger Query | Buffer and hook for post-processing; requires a backing trace store |

Jaeger v2.23 treats Cassandra, Elasticsearch, and OpenSearch as its primary distributed storage backends; ClickHouse is experimental. Jaeger documentation recommends OpenSearch over Cassandra for large-scale production deployments, primarily due to search differences and index/write amplification costs. Final selection still depends on your organization's workload and operational strengths.

## 3. Memory: Simple, Fast to Start, Non-Durable

Memory storage keeps traces in the RAM of the Jaeger process. It requires no external database and is convenient for local development, demos, or testing an OTLP -> Query flow.

Example:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: local_memory
```

### Capabilities by Operation

- **Write:** collector writes spans to process memory. No durable commit to a database occurs.
- **Read:** Query reads traces currently retained in RAM.
- **Search:** search criteria match only against the trace set currently in memory.
- **Aggregation:** dependency graphs can be computed on-demand from in-memory traces when users open the Dependencies tab.

### Limits

Data is lost when the process exits or restarts. Memory storage is not designed for production workloads. `max_traces` bounds the number of traces kept in RAM; once traces are evicted from memory, users can neither read nor search them.

Memory fits when quickly validating a config or demonstrating features. It does not fit when long-term retention, multiple independent Query/Collector replicas, or restart recovery are needed.

### When to Choose It?

- Local development or workshops.
- Simple OTLP flow demos.
- Testing configurations and instrumentation.
- Temporary environments without trace persistence requirements.

Do not use memory storage as a baseline to measure retention, durability, or production scalability.

## 4. Badger: Durable on Local Disk, Single-Node Bounded

Badger is an embedded key-value database compiled into the Jaeger binary. Data lives on the filesystem, surviving process restarts unlike memory storage.

### Capabilities by Operation

- **Write:** Jaeger writes to a local database on disk.
- **Read:** Jaeger reads data from the same local store.
- **Search:** query capabilities are constrained by the single-node model and scope; do not treat it like a distributed search cluster.
- **Aggregation:** does not natively provide distributed dependency aggregation; aggregation needs must fit the specific topology and storage capabilities.

### Important Deployment Constraints

Badger fits single-node deployments only and cannot scale horizontally for capacity or throughput. A local database is not shared automatically between two separate Jaeger processes. If Badger is enabled inside a collector, a standalone Query process cannot open the same local store directly; Jaeger docs list two practical patterns:

- All-in-one, where collector and query run in one process.
- Pairing with the Remote Storage component to expose the backend over gRPC.

Badger requires a persistent volume and proper filesystem permissions for the Jaeger user. If a container is replaced without remounting the volume, data will not be present where the new process reads.

### When to Choose It?

Badger suits single-node environments needing data survival across restarts without horizontal scaling requirements. If multiple collector/query replicas or distributed storage are needed, pick a more suitable backend.

## 5. Cassandra: Distributed Key-Value and Jaeger-Built Search

Cassandra is a wide-column/key-value distributed database. Jaeger uses its own schema to store spans and query structures. Cassandra distributes data across nodes, supporting replication and database-level TTL.

### Capabilities by Operation

- **Write:** Jaeger writes spans and secondary indexes to Cassandra via CQL. One ingest event can trigger multiple writes rather than a single span record.
- **Read:** reading traces by Trace ID is a core strength of the key-value model.
- **Search:** queries by service, operation, time, and tags are built by Jaeger atop secondary indexes/queries; the backend lacks general-purpose search like Elasticsearch/OpenSearch.
- **Aggregation:** dependency graphs should not be built by scanning all of Cassandra on every UI load; a dedicated aggregation job is required.

### Why Search Has Trade-Offs

Cassandra optimizes for lookups by known partition/keys. Finding every trace matching a tag or combining multiple conditions differs greatly from fetching one trace by ID. Jaeger must maintain secondary indexes for service names, operation names, and tags, then merge/filter on the Jaeger backend side. Jaeger's FAQ warns this approach can be limited and occasionally yield inconsistent results compared to OpenSearch search.

Indexing service, operation, and each tag also increases write amplification. Thus, even though single writes are fast, overall trace write cost can exceed expectations when tag counts are high.

### TTL and Schema

Cassandra supports native TTL. Jaeger configures lifetimes for traces and dependency data via schema. Illustrative example:

```yaml
extensions:
  jaeger_storage:
    backends:
      cassandra_store:
        cassandra:
          schema:
            create: true
            keyspace: jaeger_dc1
            datacenter: dc1
            trace_ttl: 48h
            dependencies_ttl: 48d
            compaction_window: 2h
            replication_factor: 3
```

Values above only illustrate structure; keyspace, datacenter, replication factor, TTL, and compaction window must match actual topology. Do not use replication factor 3 if the cluster lacks sufficient nodes/racks for the replication plan.

### When to Choose It?

Cassandra fits when the organization operates Cassandra well, needs distributed storage, and has workloads prioritizing Trace ID lookups. If users regularly run multi-tag, service, and combined searches, carefully weigh search limits and indexing costs before choosing.

## 6. Elasticsearch: Search Indexes, Bulk Writes, and Durability Management

Elasticsearch stores spans as documents in indexes. Jaeger uses custom mappings and dedicated indexes for spans, services, operations, and dependencies. This lets Query leverage Elasticsearch's search/filter and aggregation engine.

### Capabilities by Operation

- **Write:** Jaeger uses the Elasticsearch Bulk API to write spans in batches.
- **Read:** reads documents and queries traces by Trace ID.
- **Search:** indexes support efficient filtering by service, operation, time, tags, and other criteria better than pure key-value stores.
- **Aggregation:** Elasticsearch supports aggregations; Jaeger can also use this backend directly for certain metrics/SPM needs when configured.

### Two Write Modes

Jaeger v2.23 supports `async` and `sync`:

| Mode | Behavior | Trade-Off |
|---|---|---|
| `async` (default) | Appends spans to a client-side buffer; background worker sends Bulk requests later | Better pipeline throughput and latency, yet flush failures may only be logged/counted after the pipeline already acknowledged receipt |
| `sync` | Each batch waits for Bulk API acknowledgment; errors return to the pipeline | Write failures can trigger retries/backpressure, at the cost of added per-batch latency |

Example:

```yaml
extensions:
  jaeger_storage:
    backends:
      es_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: fail
          bulk_processing:
            max_bytes: 5000000
```

In `async` mode, the pipeline has already moved on after buffering spans. If a subsequent flush fails, the sender receives no error to trigger retries. In `sync` mode, Jaeger waits for Elasticsearch to acknowledge the request and returns an error if documents fail to store.

### Durability Differs from Search Visibility

A successful Bulk response generally confirms documents were durably written per translog settings, yet does not mean they appear in Search yet. Searchability depends on the index refresh interval; Elasticsearch typically refreshes on a roughly one-second cycle by default. Jaeger does not force a refresh on every write because forced refreshes degrade throughput.

Thus, this sequence can occur:

1. Collector sends spans.
2. Elasticsearch returns Bulk success.
3. Spans are durable.
4. Immediate Query does not find the spans yet.
5. After refresh, Search sees the documents.

When investigating ingest lag, distinguish normal refresh delay from actual write failures.

### Poison Pills and Invalid Documents

A span with an attribute type conflicting against mappings can be repeatedly rejected by Elasticsearch. In `sync` mode, `poison_pill_handling` determines behavior:

- `fail`: batch returns an error to retry; the bad record can block subsequent spans until the mapping or document is fixed.
- `drop`: rejected documents are dropped and logged; the pipeline keeps moving, though those spans are lost.
- Dead-letter pipeline: routes rejected spans to a separate processing branch if supported by the configured topology.

The choice must fit zero-data-loss goals and error-handling workflows. Do not set `drop` merely to keep pipelines green if keeping all spans is required.

### Index Lifecycle

Jaeger supports time-based indices, manual rollover, and Elasticsearch ILM. Design:

- Shard and replica counts at index creation.
- Daily/hourly indices or rollover aliases.
- Retention and cleanup.
- Mappings and templates.
- Read/write aliases when using rollover.

Index lifecycle governs write costs, query speed, and historical trace availability. If an index is detached from a read alias or purged by retention cleanup, traces become unfindable even though applications sent them successfully earlier.

## 7. OpenSearch: Distributed Search with Similar Implementation to Elasticsearch

OpenSearch is a distributed search/analytics engine natively supported by Jaeger. In Jaeger v2, the OpenSearch implementation mirrors Elasticsearch; most discussion around bulk write modes and poison-pill handling applies equally.

### Capabilities by Operation

- **Write:** writes spans via bulk document indexing.
- **Read:** fetches traces by ID and reads spans from indexes.
- **Search:** leverages indexes to filter by service, operation, tags, time, and query criteria.
- **Aggregation:** supports aggregations and analytics; Jaeger Query also supports certain direct metrics features when properly configured.

Jaeger v2.23 docs list OpenSearch 1.x, 2.x, and 3.x as supported versions. Check the compatibility matrix of the exact Jaeger release and backend before upgrading.

### Why Does Jaeger Recommend OpenSearch at Large Scale?

Jaeger's FAQ compares OpenSearch against Cassandra on two points:

- OpenSearch delivers stronger search, whereas Cassandra forces Jaeger to implement much of search application-side over key-value/secondary indexes.
- Cassandra may execute individual writes fast, yet secondary indexes for service, operation, and tags raise write amplification. Real total throughput may not beat OpenSearch as one might assume from single-write speeds.

This is the Jaeger project's recommendation for large-scale deployments, not a guarantee that OpenSearch wins under every workload. Benchmark with actual span sizes, attribute counts, service counts, retention, and queries.

### Reference Configuration

```yaml
extensions:
  jaeger_storage:
    backends:
      os_store:
        opensearch:
          server_urls:
            - http://opensearch:9200
          # Add TLS, authentication, indexes, and timeouts
          # matching the deployment environment.
  jaeger_query:
    storage:
      traces: os_store
```

Do not copy a sample configuration while skipping authentication, TLS, shards, or retention. In production, endpoints, credentials, and certificates must follow cluster security policies.

## 8. ClickHouse: Experimental Columnar Analytical Backend

ClickHouse is a columnar database optimized for high ingestion throughput and fast queries over huge datasets. Its columnar format, compression, and vectorized execution can suit trace analytics.

Jaeger v2.23 supports ClickHouse as experimental. Schemas can introduce breaking changes across versions. Release docs list ClickHouse 26.x.

### Capabilities by Operation

- **Write:** Jaeger writes spans into tables; auxiliary tables update via materialized views as new spans arrive.
- **Read:** Query reads data from Jaeger's tables and schema.
- **Search:** offers analytical query potential over large datasets, though you must verify which queries are supported by the Jaeger backend in the exact release.
- **Aggregation:** ClickHouse excels at database-level analytics and aggregation; however, do not assume every Jaeger aggregation or dependency graph works identically to Elasticsearch/OpenSearch out of the box.

Configuration/startup examples must follow the sample file of the exact Jaeger version. Schemas can auto-create when `create_schema: true` is set; tables and materialized views are provisioned per configuration.

### When to Consider It?

ClickHouse is worth testing when workloads need high ingestion and columnar analytics. Because the backend remains experimental in Jaeger v2.23, adopt it only after testing compatibility, performance, backup/restore, upgrades, and schema migrations. Do not pick it for production based solely on standalone ClickHouse benchmarks without testing Jaeger Query and the Jaeger storage implementation.

## 9. Kafka: Buffer Between Collector and Real Storage

Kafka appears frequently in Jaeger diagrams, yet should not be confused with the trace storage backend queried directly by Query. Kafka is an intermediate message broker: collectors push trace data into a topic, and ingesters read messages and write them into the actual storage backend.

```mermaid
flowchart LR
    A["Applications"] --> B["Jaeger Collector"]
    B -->|Kafka exporter| C["Kafka topic"]
    C -->|Kafka receiver| D["Jaeger Ingester"]
    D --> E["Cassandra / Elasticsearch / OpenSearch / ..."]
    E --> F["Jaeger Query"]
```

### Role of Kafka

- Absorbs bursts when collectors ingest faster than storage can write briefly.
- Decouples ingest speed from backend write speed.
- Enables scaling ingesters across partitions.
- Provides an attachment point for post-processing data pipelines.
- Retains messages per Kafka retention so consumers can replay within offset/retention bounds.

### Capabilities by Operation

| Operation | Handled by Kafka? |
|---|---|
| Receive messages from collector | Yes |
| Buffer and distribute messages | Yes |
| Read traces by Trace ID for Jaeger UI | No; requires a backing trace store |
| Search by service/tag/time for Jaeger Query | No |
| Store traces in Jaeger schema for Query reads | No; ingester must write to storage |
| Serve as source for post-processing | Yes |

### Delivery Guarantees Must Be Configured

Under default settings, the Kafka receiver may commit offsets once the pipeline receives a record, before backend storage finishes writing. If the backend suffers an outage, Kafka may consider messages processed while spans are not yet durable in storage.

To strengthen guarantees, align receiver message marking, exporter queue `wait_for_result`, retries, and storage write modes. For Elasticsearch/OpenSearch, Jaeger docs require `sync` write mode so storage returns errors on write failures; Cassandra and ClickHouse report write errors per backend design. Verify specific settings rather than assuming enabling Kafka makes data loss impossible.

Partition counts govern parallelism and batch sizes. Adding ingester replicas increases capacity up to the partition count, yet does not automatically make each batch larger. If storage is the bottleneck, adding collector replicas alone will not fix the root cause.

## 10. Detailed Comparison Across Read, Write, Search, and Aggregation

### Write: Throughput and Write Acknowledgment

| Backend | Write Characteristics | Risks to Understand |
|---|---|---|
| Memory | Writes to RAM | Not durable across restarts |
| Badger | Writes to local disk | Tied to a single node and filesystem |
| Cassandra | Distributed writes plus secondary indexes | Write amplification from service/operation/tag indexes |
| Elasticsearch | Bulk API, async or sync | Async can hide flush errors upstream; sync adds latency |
| OpenSearch | Bulk writes following ES implementation | Needs batch, shard, mapping, and durability tuning |
| ClickHouse | Columnar inserts and materialized views | Experimental schema; inspect error paths and upgrades |
| Kafka | Writes messages to topic | No trace search until ingester writes to storage |

Do not compare throughput using a single generic figure without fixing payload size, span attributes, batch size, concurrency, replication, disk, network, and durability mode. A speed-tuned config can reduce write-failure visibility or inflate retry volumes.

### Read: Single-Trace Reads and History

Reading a trace by ID is commonly used once investigators extract a Trace ID from logs or incidents. Cassandra excels at this key-value lookup. Elasticsearch/OpenSearch also support reading documents and assembling traces from indexed spans. Memory and Badger read only data within their local stores.

Read performance also depends on trace size. A trace with thousands of spans can require reading many documents/records, stitching parent-child links, and converting to the UI model. Latency thus depends on more than a single lookup.

### Search: Filtering and Indexing Capabilities

| Search Criterion | Memory | Badger | Cassandra | Elasticsearch/OpenSearch | ClickHouse |
|---|---|---|---|---|---|
| Known Trace ID | Yes, within retained set | Yes, on local store | Key-lookup strength | Yes, via index/document | Yes, per implementation |
| Service/operation | Searches in-RAM data | Bounded to local store | Via Jaeger-managed secondary indexes | Index search | Depends on Jaeger query/schema |
| Multi-condition tags | Small dataset, RAM cost | Single-node fit | More constrained; may filter Jaeger-side | Strong search/filter support | Analytical potential; needs verification |
| Time range | Only in-RAM data | Data on local disk | Depends on schema/indexes | Time-based indexes and queries | Depends on table/schema |
| Large-scale search | Unsuitable | Cannot scale horizontally | Marked trade-offs | Primary strength | High potential yet experimental |

This table does not mean every query type behaves identically across all versions. Jaeger Query defines a shared query interface, while backend adapters translate it into database operations. Queries not natively supported by the backend may need extra indexes, multi-step reads, or Jaeger-side filtering.

### Aggregation: Dependency Graph and SPM

Aggregation must be analyzed separately:

- **Memory:** Jaeger can compute dependency graphs on-demand from traces held in RAM.
- **Cassandra/Elasticsearch/OpenSearch:** scanning the entire distributed store whenever Dependencies opens is too expensive; use Spark Dependencies batch jobs or experimental Flink streaming jobs to generate the graph.
- **ClickHouse:** the database has strong analytical aggregation capabilities, yet check the exact Jaeger integration; do not assume dependency graphs are generated and stored via the exact same mechanism.
- **Custom remote storage:** if Query should load dependency graphs from a custom backend, the backend must implement `DependencyReader`.
- **SPM metrics:** can be generated via the SpanMetrics Connector and stored in a Prometheus-compatible backend, or by configuring Elasticsearch/OpenSearch directly as the metrics backend per Jaeger capabilities.

Dependency graphs and RED metrics are derived data. If raw traces exist while aggregation jobs/connectors have not run or the metrics backend is unreferenced, Search works while Monitor/Dependencies remain blank.

## 11. Dependency Graphs Do Not Automatically Follow Raw Traces

Jaeger Dependencies displays caller/callee relationships across services. With memory storage, graphs can be computed on the fly from in-memory traces. With distributed storage like Cassandra, Elasticsearch, or OpenSearch, scanning the full database on every Query call is prohibitively costly.

Jaeger offers two aggregation paths:

- Periodic Spark Dependencies batch jobs, typically processing traces by UTC day.
- Flink streaming jobs in the `jaeger-analytics` project, currently documented as experimental.

High-level batch workflow:

```mermaid
flowchart TD
    A["Trace storage"] --> B["Spark Dependencies job"]
    B --> C["Group spans by Trace ID"]
    C --> D["Reconstruct parent-child relationships"]
    D --> E["Generate caller/callee edges"]
    E --> F["Aggregate edge counts"]
    F --> G["Dependency storage"]
    G --> H["Jaeger Query / Dependencies UI"]
```

Because this is derived data, monitor job status, processed UTC dates, and output destinations independently. Trace search can function normally even when dependency graphs hold no data.

Do not interpret edge counts as exact total traffic if traces are sampled or spans are dropped. The graph reflects relationships inferred from stored and aggregated traces.

## 12. SPM Metrics Also Have Their Own Backend

Service Performance Monitoring aggregates request rates, error rates, and durations from spans. Jaeger v2 supports two models:

1. SpanMetrics Connector turns spans into metrics and exports them to Prometheus or a PromQL-compatible backend. Jaeger Query reads the separately declared metrics backend.
2. Elasticsearch/OpenSearch can serve directly as the metrics backend so Query computes RED metrics from trace data without a separate connector and metrics pipeline.

Therefore, never assume trace storage and metrics storage are the same thing. `jaeger_query.storage.traces` specifies where traces are read; `jaeger_query.storage.metrics` specifies where metrics are read. Both names can point to one backend or two distinct backends depending on architecture.

If Search finds traces while Monitor shows no data, inspect the metrics pipeline, metrics backend, Query references, and UI configuration before blaming trace storage.

## 13. Primary Storage vs. Archive Storage

Jaeger distinguishes primary storage and archive storage:

- **Primary:** stores all ingested traces; generally requires scalability and relatively short retention to control cost.
- **Archive:** stores traces users deliberately archive from the UI; does not automatically receive every trace and can carry much longer retention.

The two backends do not have to be the same type. For instance, primary can be OpenSearch while archive is another backend, provided the configuration is compatible with Query.

Reference example:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary_store
      traces_archive: archive_store
```

Saving a trace to archive is an explicit user action, not a substitute for backing up all of primary storage. Define trace selection criteria, access controls, retention, and recovery procedures.

## 14. Custom Backends via gRPC Remote Storage API v2

If an organization has its own database or wants to integrate an unsupported storage engine, it can implement the gRPC Remote Storage API v2.

The remote backend must expose the services Jaeger requires:

| Service | Role |
|---|---|
| `TraceService` | Accepts trace data to write to the backend |
| `TraceReader` | Allows Jaeger to read traces from the backend |
| `DependencyReader` | Supplies the service dependency graph |

These services form a clear contract between Jaeger and custom storage. A backend implementing only writes without `TraceReader` cannot serve Query reads. Without `DependencyReader`, the dependency graph feature cannot retrieve data from that backend over this interface.

Likewise, implementing `TraceReader` does not automatically guarantee fast queries across all filters. Backend developers must design schemas, indexes, and query implementations matching the API. Some conditions may require dedicated indexes or multi-step queries.

Jaeger configures the `grpc` storage type and remote server address. Illustrative example:

```yaml
extensions:
  jaeger_storage:
    backends:
      custom_store:
        grpc:
          endpoint: storage-service:17271

  jaeger_query:
    storage:
      traces: custom_store
```

TLS, authentication, and client options must match the schema of the exact Jaeger version. The remote storage server can run separately and expose `TraceService` on another port if required by the architecture.

## 15. Choosing a Backend by Workload

No single backend wins across all use cases. Start with requirements for reads, writes, search, retention, and aggregation.

| Primary Need | Backends/Architectures to Consider | What to Evaluate |
|---|---|---|
| Demo or local learning | Memory | Data loss on restart, RAM limits |
| Single-node with persistence | Badger | Filesystem, backups, horizontal scaling limits |
| Existing Cassandra and Trace ID lookup priority | Cassandra | Multi-filter search and write amplification |
| Service/tag/time search and analytics | Elasticsearch/OpenSearch | Indexes, shards, refreshes, retention, bulk writes |
| Large-scale distributed search per Jaeger recommendation | OpenSearch | Workload benchmarks, cluster operations |
| Columnar analytical workloads | ClickHouse | Experimental status, schemas/upgrades |
| Buffering ingest and decoupling collector/ingester | Kafka + a trace backend | Delivery guarantees, partitions, consumer lag |
| Custom database | gRPC Remote Storage API | `TraceService`, `TraceReader`, `DependencyReader`, and query semantics |

### Questions Before Selecting

1. Do Trace ID lookups or searches by service/tag/time dominate?
2. What are average and peak write volumes?
3. Is losing a batch of spans acceptable?
4. Must durable writes be confirmed before the collector reports success?
5. How long is retention and who manages TTL/index cleanup?
6. Are dependency graphs or SPM needed?
7. Can separate Spark/Flink or Prometheus components be operated?
8. Must collectors and queries scale independently?
9. Is the backend supported and routinely upgraded by the operations team?
10. Do important traces need long-term archival?

Do not select a backend purely from write benchmarks. In tracing systems, operators usually search by service, operation, tags, and time while an incident is unfolding; search latency and result consistency can matter just as much as ingest throughput.

## 16. Testing Capabilities Layer by Layer

When deploying or swapping backends, run a repeatable test suite rather than simply checking that the Jaeger process started.

### Write Checks

- Send test traces with known Trace IDs.
- Check receiver accepted/refused spans.
- Check exporter errors, retries, and queue utilization.
- Check backend write metrics/logs.
- For Elasticsearch, distinguish async/sync and inspect Bulk item failures.
- For Kafka, compare producer successes, topic retention, and consumer-group lag.

### Read Checks

- Take a recently sent Trace ID.
- Call Query API v3 or open the trace from the UI.
- Confirm all spans and parent-child relationships are intact.
- Test a large trace with many spans to observe latency and payload size.
- Verify read permissions and archive access if configured.

### Search Checks

- Search by service and operation.
- Search by a known tag.
- Narrow the time range.
- Combine two or more conditions.
- Cross-check results against the known Trace ID.
- Measure the delay between write acknowledgment and search visibility.

### Aggregation Checks

- Open Dependencies and confirm the graph contains data.
- If using distributed storage, inspect Spark/Flink aggregation jobs.
- If using SPM, verify the metrics backend has time series and Query points to it properly.
- Compare aggregated metrics against raw traces and sampling policies.
- Check older data following retention or rollover.

### Test Results Table

Record results per backend in an operational table:

| Test | What to Record |
|---|---|
| Write latency | p50/p95 of export/write time |
| Write failures | Failed, retried, and dropped span/batch counts |
| Read-by-ID latency | p50/p95 when fetching Trace ID |
| Search latency | p50/p95 by service/tag/time |
| Search consistency | Time from write acknowledgment to search visibility |
| Dependency freshness | Timestamp of most recent successful aggregation job |
| Retention | Duration traces actually remain queryable |
| Recovery | Behavior after restarts, node failures, or backend outages |

Use the exact same trace set and queries when comparing backends. Changing payloads, sampling rates, or retention windows across tests invalidates comparisons.

## 17. Diagnostics by Symptom

| Symptom | Likely Layer at Fault | Investigation Path |
|---|---|---|
| OTLP receiver returns success but traces missing | Exporter or backend write | Check queues, write mode, bulk errors, and storage logs |
| Trace ID lookup works yet service search is weak/slow | Search/index capability | Check backend type, tag indexes, query plans, and Cassandra client-side filtering |
| Elasticsearch acknowledged yet Search misses it | Refresh/search visibility | Check refresh interval and index state |
| Some spans lost under ES async write | Async flush failure | Check bulk buffer logs/metrics; consider sync if error propagation is required |
| Cassandra writes more than expected | Index write amplification | Review tag counts, service/operation indexes, and schema |
| Badger works in collector yet standalone Query sees no traces | Unshared local store | Use all-in-one or Remote Storage component |
| Traces exist yet Dependencies empty | Unbuilt aggregation | Check Spark/Flink jobs and `DependencyReader` |
| Traces exist yet Monitor empty | Metrics backend/pipeline | Check SpanMetrics or ES/OS metrics configuration |
| Kafka consumer lag growing | Ingester or storage bottleneck | Check partitions, ingester capacity, storage latency |
| Kafka offsets committed yet traces missing | Commit before durability | Check message marking, `wait_for_result`, and storage error handling |
| ClickHouse upgrade breaks schema | Experimental backend | Cross-check schema/migrations for the exact Jaeger release |
| Old traces vanish | TTL, index cleaner, or retention policy | Check TTL, rollover, ILM, and cleanup jobs |

### General Troubleshooting Workflow

1. **Confirm data entered the collector.** Check receiver and pipeline metrics.
2. **Identify the write path.** Collector writes directly, via Kafka, or via custom remote storage.
3. **Inspect write acknowledgment.** Distinguish queue accepted, backend acknowledged, and durable write.
4. **Read by Trace ID.** If readable, the backend holds the data; move to diagnosing Search.
5. **Run a minimal search.** Start with service and a wide time range, then add tags one by one.
6. **Check index/refresh.** Especially for Elasticsearch/OpenSearch.
7. **Check aggregation separately.** Raw traces may exist while graphs or metrics have not yet been generated.
8. **Check retention.** Confirm traces were not purged by TTL, rollover, or cleanup.
9. **Check replicas and topology.** Ensure Query reads the exact backend and cluster collectors write to.
10. **Save evidence.** Record Trace ID, UTC timestamp, query, backend response, and relevant logs.

Do not immediately scale collector replicas when spans are dropped. If storage is the bottleneck, adding collectors can merely grow queues and heap pressure onto the backend. Pinpoint bottlenecks across writes, indexing, search, ingest queues, or aggregation jobs first.

## 18. Lab: Comparing Read/Write/Search Across Two Backends

Objective: understand why the same set of traces behaves differently between Cassandra and OpenSearch.

**Step 1 — Prepare a fixed trace set.** Generate synthetic traces with identical span counts, service names, operations, tags, and recorded Trace IDs. Use data containing no real sensitive details.

**Step 2 — Write to backend A.** Deploy Jaeger v2 with Cassandra and an initialized schema. Send the trace set via OTLP.

**Step 3 — Write to backend B.** Use an equivalent Jaeger configuration switched to Elasticsearch or OpenSearch. Keep payloads and pipelines identical.

**Step 4 — Check writes.** Measure export duration, write errors, retries, and backend acknowledgment timing.

**Step 5 — Check read by ID.** Use the same Trace IDs to fetch each trace, comparing latency and returned span counts.

**Step 6 — Check search.** Run identical service, operation, tag, and time-range filters. Compare query times, results, and consistency.

**Step 7 — Check aggregation.** Run the dependency aggregation job for distributed storage, then verify graph generation. Do not compare graphs before both backends have aggregated the same time window.

**Step 8 — Check retention.** Set short TTL/index cleanup windows in the test environment and confirm traces vanish per policy.

**Step 9 — Record results.** Compare write, read, search, and aggregation on identical workloads; document shard, replication, TTL, index, and batch configs.

Expected outcome: you understand each backend's trade-offs from empirical evidence rather than throughput claims or isolated benchmarks.

## 19. Operational Checklist

- [ ] Identified which backend serves as primary trace storage.
- [ ] Not confusing a Kafka buffer with the backend Query reads.
- [ ] Verified write acknowledgment and durability modes.
- [ ] Tested reading traces by Trace ID.
- [ ] Tested searching by service, operation, tags, and time range.
- [ ] Distinguished write success from search visibility.
- [ ] Evaluated Cassandra against search limits and index write amplification.
- [ ] Configured Elasticsearch/OpenSearch shards, bulk, refresh, and retention appropriately.
- [ ] Selected Elasticsearch async/sync mode matching durability needs.
- [ ] Restricted Badger to single-node or remote storage topologies.
- [ ] Excluded memory storage from workloads requiring persistence.
- [ ] Treated ClickHouse as experimental per Jaeger v2.23.
- [ ] Established a clear aggregation path for dependency graphs.
- [ ] Verified a separate metrics backend or direct query configuration for SPM.
- [ ] Custom backends implement `TraceService`, `TraceReader`, and `DependencyReader` as needed.
- [ ] Verified backup/restore, TTL, rollover, and recovery.
- [ ] Built dashboards tracking write errors, queues, read/search latency, and aggregation freshness.
- [ ] Benchmarked with a workload representative of the system.

## Conclusion

Read, write, search, and aggregation capabilities in Jaeger depend on the backend's model. Memory is simple yet non-durable; Badger persists on local disk yet fits a single node; Cassandra excels at key lookups and distribution yet carries multi-filter search trade-offs; Elasticsearch/OpenSearch provide strong search and aggregation with index management and write-durability requirements; ClickHouse has analytical promise yet remains experimental in Jaeger v2.23. Kafka acts solely as a buffer ahead of real storage, while dependency graphs and SPM require dedicated aggregation mechanisms. When selecting or diagnosing a backend, test each operation independently and distinguish data that has been received, durably written, made searchable, and aggregated.

## References

- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — APIs and Remote Storage API v2](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Memory Backend](https://www.jaegertracing.io/docs/2.23/storage/memory/)
- [Jaeger v2.23 — Badger Backend](https://www.jaegertracing.io/docs/2.23/storage/badger/)
- [Jaeger v2.23 — Cassandra Backend](https://www.jaegertracing.io/docs/2.23/storage/cassandra/)
- [Jaeger v2.23 — Elasticsearch Backend](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger v2.23 — OpenSearch Backend](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger v2.23 — ClickHouse Backend](https://www.jaegertracing.io/docs/2.23/storage/clickhouse/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
