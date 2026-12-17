# In-Memory Graph Computation vs. Aggregation Jobs for Distributed Storage

Jaeger can display a service dependency graph from collected traces. Each edge in the graph represents a calling relationship between two services, such as `frontend → checkout` or `checkout → payment`. How the graph is generated depends on the storage type in use: with memory storage, Jaeger can compute the graph on demand from traces still residing in RAM; with distributed storage such as Cassandra, Elasticsearch, or OpenSearch, scanning all traces every time the Dependencies page is opened is too expensive. In that case, a separate aggregation job is needed to read traces over a time range, compute the edges, and write results to storage for Query/UI consumption.

This difference directly affects graph freshness, computation cost, scalability, and how to diagnose an empty Dependencies page. Memory graphs are convenient for learning and demos, whereas distributed storage requires scheduled or streaming aggregation workflows. A graph only reflects relationships observable from traces that were sampled and successfully stored; it is not automatically a complete map of every call in the system.

This lesson explains how Jaeger generates the System Architecture graph, why memory and distributed storage require two different mechanisms, how the Spark Dependencies job aggregates data by day, the role of the experimental Flink streaming job, and how to verify data quality before relying on the graph for architectural analysis.

## Learning Objectives

After this lesson, you will be able to:

- Explain a node and an edge in a service dependency graph.
- Distinguish the System Architecture graph from the Deep Dependency Graph.
- Describe how Jaeger computes graphs on-demand from memory storage.
- Understand graph limitations when traces are constrained by RAM, sampling, or retention.
- Explain why all distributed trace storage should not be scanned every time a user opens the UI.
- Describe the batch aggregation workflow using the Spark Dependencies job.
- Understand the characteristics and experimental status of Flink streaming jobs.
- Identify input data, UTC windows, peer service tags, and output dependency links.
- Choose an aggregation approach suited to update latency and system scale.
- Diagnose an empty Dependencies page, missing edges, or figures that do not match actual traffic.

## 1. What Does a Service Dependency Graph Represent?

A service dependency graph is a directed graph describing calling relationships between services observed in traces. Nodes represent services; an edge from A to B indicates that traces observed an operation of A calling an operation belonging to B.

Example of a request passing through frontend, checkout, and payment:

```mermaid
flowchart LR
    F["frontend"] --> C["checkout"]
    C --> P["payment"]
    C --> I["inventory"]
```

The graph above shows direct relationships:

- frontend calls checkout.
- checkout calls payment.
- checkout calls inventory.

This graph does not necessarily prove every request traverses the entire chain. It aggregates observed relationships from many traces within the processed time period or dataset.

### Nodes and Edges Are Inferred from Spans

A trace contains spans with parent-child relationships. When a parent span belongs to service A and a child span corresponds to a call in service B, analysis can create edge A → B. Across many traces, identical edges are grouped and counted.

For example:

| Trace | Parent Span | Child Span | Edge |
|---|---|---|---|
| T1 | frontend | checkout | frontend → checkout |
| T1 | checkout | payment | checkout → payment |
| T2 | frontend | checkout | frontend → checkout |
| T3 | checkout | inventory | checkout → inventory |

After aggregation:

| Caller | Callee | Observed Relationship Count |
|---|---|---:|
| frontend | checkout | 2 |
| checkout | payment | 1 |
| checkout | inventory | 1 |

This number is the edge count inferred from traces within the processing scope, not by default the total real requests in the system. If the SDK only samples 10% of traces, the graph is also based only on that sampled data. Retries, spans missing parents, or inconsistent instrumentation also affect results.

### Conditions for Recognizing Relationships

For the graph to be meaningful, trace data needs:

- Stable `service.name` on span resources.
- Spans representing calls between services.
- Trace context propagated across service boundaries to preserve parent-child relationships.
- Valid Span IDs and parent span IDs, not dropped when passing through gateways or message brokers.
- Consistent client/server instrumentation to distinguish calling and receiving operations.

Jaeger can use peer service metadata in some cases to identify the service on the other side. The Spark Dependencies job has a `PEER_SERVICE_TAG` configuration, defaulting to `peer.service`. If instrumentation uses a different attribute name, configure it accordingly and verify against actual data.

## 2. System Architecture Graph and Deep Dependency Graph

Jaeger UI has two graph types to distinguish.

### System Architecture

System Architecture is the traditional service dependency graph. It shows one-hop relationships between services and uses nodes at the service level without separating individual endpoints.

If the graph has A — B — C, it means some traces show A calling B and some traces show B calling C. It does not prove there is a complete trace going from A through B to C, nor does it automatically prove A has a direct transitive dependency on C.

System Architecture can be built on-demand from memory storage or pre-generated by Spark/Flink jobs when using distributed storage.

### Deep Dependency Graph

Deep Dependency Graph, also called Transitive Dependency Graph, represents transitive dependency paths through a service selected as the focal point (focal service). For example, A → B → C can show that A has a transitive dependency on C through B.

This graph differs from System Architecture:

- Requires selecting a focal service.
- Only displays paths passing through the selected service.
- Allows switching node granularity between service and service endpoint.
- In endpoint mode, the same service may appear as separate nodes such as `checkout::POST /checkout` and `checkout::GET /orders`.

According to Jaeger v2.23 documentation, the Deep Dependency Graph is currently built from traces in search results. Aggregating all traces into a transitive graph using Flink is described as a future direction. Therefore, do not confuse Flink jobs generating the System Architecture graph for distributed storage with a globally aggregated Deep Dependency Graph.

## 3. Why Can Memory Storage Compute Graphs On-Demand?

In an all-in-one configuration using memory storage, Jaeger keeps traces in the process's RAM. When a user opens Dependencies, Query can scan traces currently in memory, find parent-child span relationships, and compute service edges at query time.

Simple flow:

```mermaid
flowchart LR
    A["Application sends OTLP"] --> B["Jaeger collector"]
    B --> C["Memory storage"]
    C --> D["Query computes dependency graph"]
    D --> E["Jaeger UI"]
```

This approach is convenient because there is no need to deploy a separate batch system. Traces already in memory serve as input to compute the graph; results are built on demand without waiting for an aggregation job to run.

### Advantages

- Quick setup, suitable for demos and hands-on practice.
- No Spark cluster, Flink job, or separate schedule required.
- The graph reflects traces currently in memory at query time.
- Instrumentation changes can appear in results as soon as new traces are received and stored.
- Suitable for small systems, test data, and development environments.

### Limitations

Memory storage only holds the trace set currently retained by the process. When a `max_traces` limit is configured, older traces may be evicted from the dataset according to storage policy. When the process restarts, data in memory is lost.

Example memory backend configuration:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
```

The limit above is the number of retained traces, not the number of spans or dependency graph edges. Large traces with many spans can still consume significant memory. When RAM grows or trace count is large, scanning and recomputing the graph can make queries slow.

Therefore, memory graphs are not a durable aggregation mechanism for production. They do not guarantee long-term history retention, do not distribute computation across workers, and do not create a set of dependency links independent of the memory storage lifecycle.

## 4. Why Does Distributed Storage Need a Separate Aggregation Job?

Cassandra, Elasticsearch, and OpenSearch store large trace volumes across multiple nodes or shards. These backends are optimized for storing and querying by specific conditions, such as Trace ID, service, operation, tag, or time. To build the entire service graph, the system must read a massive number of spans, group them by trace ID, follow parent-child relationships, and aggregate edges.

If every time a user opens the Dependencies page the system scans all data, read cost, CPU, network, and memory usage will spike sharply. This also competes for resources with trace search queries used for incident investigation.

Jaeger solves this by pre-computing dependency links and storing the aggregated results. Query/UI only needs to read the generated set of edges instead of re-analyzing all traces.

```mermaid
flowchart TB
    A["Applications / OTLP"] --> B["Jaeger collector"]
    B --> C["Distributed trace storage"]
    C --> D["Spark batch job or Flink stream job"]
    D --> E["Aggregated dependency links"]
    E --> F["Jaeger Query"]
    F --> G["Dependencies UI"]
```

Trace storage and dependency data serve different roles:

| Data | Purpose | Read By |
|---|---|---|
| Raw spans/traces | Investigating individual requests, timelines, and span details | Jaeger Query, dependency job |
| Dependency links | Displaying aggregated caller/callee relationships | Jaeger Query and Dependencies UI |

Dependency links are derived data. If the job has not run, failed, or could not write results, traces can still be stored and searched normally in Jaeger while the Dependencies page remains empty.

## 5. Batch Aggregation with the Spark Dependencies Job

Spark Dependencies is a batch job used to read traces from storage, analyze relationships between services, and write dependency links for UI display. It is the long-standing option mentioned in the Jaeger FAQ for production deployments using distributed storage.

At a high level, the job performs:

1. Select the time period or date to process.
2. Read spans belonging to that time period from storage.
3. Group spans by Trace ID.
4. Construct relationships from parent-child references.
5. Convert span relationships into service caller/callee pairs.
6. Merge duplicate edges and count observations.
7. Write results to the dependency storage area for Jaeger Query to read.

```mermaid
flowchart TD
    A["Select UTC date"] --> B["Read spans from distributed storage"]
    B --> C["Group by traceId"]
    C --> D["Build parent-child relationships"]
    D --> E["Convert span edges to service edges"]
    E --> F["Aggregate caller / callee / count"]
    F --> G["Write dependency links"]
    G --> H["Jaeger Query / Dependencies UI"]
```

### Processing Window by UTC

The Spark Dependencies job processes traces by UTC date. According to the project's README, by default the job processes the current day; another date can be passed in `YYYY-MM-DD` format. Using UTC ensures runs have consistent day boundaries even when workers and operators are in different timezones.

For example, to process data for UTC date `2026-12-07`, pass that date to the job using the execution method supported by the image/JAR. Do not interpret the date using the host machine's local timezone.

### Example Running with OpenSearch

Spark Dependencies provides separate images for each backend. The example below illustrates OpenSearch connection variables; replace the version tag with the job version compatible with the running Jaeger version and backend:

```bash
docker run --rm   --env OS_NODES=http://opensearch:9200   --env OS_TIME_RANGE=24h   ghcr.io/jaegertracing/spark-dependencies/spark-dependencies:<version>-opensearch
```

For Elasticsearch, the image variant and configuration variables differ; for Cassandra, use the Cassandra variant and corresponding contact points. Do not mix image variants across backends.

The job supports the `SPARK_MASTER` setting; the default is `local[*]`. When running in a Spark cluster, set master to the cluster address and allocate appropriate executor/driver resources. Variables `ES_NODES`, `OS_NODES`, `CASSANDRA_CONTACT_POINTS`, or authentication credentials must match the storage environment.

### Notable Parameters

| Parameter | Meaning |
|---|---|
| `DATE` | UTC date to generate dependency links, formatted `YYYY-MM-DD` |
| `SPARK_MASTER` | Spark master; default `local[*]` |
| `PEER_SERVICE_TAG` | Tag name used to identify peer service; default `peer.service` |
| `ES_NODES` | List of Elasticsearch endpoints |
| `OS_NODES` | List of OpenSearch endpoints |
| `CASSANDRA_CONTACT_POINTS` | List of Cassandra nodes |
| `ES_TIME_RANGE` / `OS_TIME_RANGE` | Time range read by the job per backend configuration |

The list of variables and default values depends on the Spark Dependencies job version. Check the README of the exact image tag before putting it into a scheduled run.

### Schedule and Freshness

Batch jobs are typically scheduled after most of the day's traces have arrived in storage. If run too early, late-arriving traces or spans ingested after the job reads data may be excluded from that run's results.

An operational schedule needs to specify:

- Which UTC date is processed.
- After what time the job runs to minimize the impact of late-arriving spans.
- Whether to backfill prior days when the job fails.
- How to handle re-running the same date.
- How to observe that results were written successfully.

Do not assume the job succeeded simply because the container exited. Check the exit code, logs, trace storage read permissions, and dependency data write permissions.

## 6. Flink Streaming Jobs for Distributed Storage

The Jaeger v2.23 FAQ also mentions Flink streaming jobs in the `jaeger-analytics` project. Unlike the Spark batch job that runs daily, these jobs are described as running continuously and building service graphs over smaller time intervals.

Flow concept:

```mermaid
flowchart LR
    A["Trace stream"] --> B["Flink streaming job"]
    B --> C["Aggregate edges by time window"]
    C --> D["Dependency storage"]
    D --> E["Jaeger Query / UI"]
```

Potential benefits:

- Dependency graphs are updated more frequently than daily batch runs.
- Can aggregate over smaller time windows.
- Continuous processing fits systems with high trace volume needing high freshness.
- Offloads analytics work from Jaeger UI's interactive query path.

However, Jaeger documentation marks Flink streaming jobs as experimental. Before choosing it, verify repository status, compatible versions, deployment methods, checkpointing, state backends, data sources, and how dependency links are written. Do not treat experimental Flink jobs as having stability guarantees like the Jaeger Query API.

### Choosing Batch or Streaming?

| Criterion | Spark Batch | Flink Streaming |
|---|---|---|
| Processing model | Reads an existing time range of data | Ingests stream and updates continuously |
| Update frequency | On schedule, usually daily | Smaller windows, near continuous |
| Operational complexity | Requires Spark runtime and job scheduler | Requires streaming runtime, state/checkpointing, and continuous monitoring |
| Re-run capability | Can re-run a specific date or range | Requires managing offsets, checkpoints, and replay |
| Status in Jaeger docs | Long-standing batch job | Flink jobs are described as experimental |
| Best suited for | Systems accepting scheduled updates | Systems needing frequent fresh graphs and having streaming operational capability |

The choice is not solely about speed. If the dependency graph only serves periodic architectural reviews, batch may suffice. If operations teams need to detect changing service relationships within short timeframes, streaming may be suitable after evaluating maturity and supportability.

## 7. How Edges Are Aggregated from Spans

To understand why an edge appears or disappears, you must understand the rules converting span relationships into service relationships.

Suppose a trace has two spans:

| Attribute | Span A | Span B |
|---|---|---|
| Service | frontend | checkout |
| Span ID | `a1` | `b1` |
| Parent Span ID | None | `a1` |
| Operation | `POST /cart` | `POST /checkout` |

Span B references span A as its parent. Because spans A and B belong to two different services, the job can create the edge:

```text
frontend -> checkout
```

If multiple traces have the same relationship, the count increments according to the number of edges observed in the data read by the job.

### Role of `peer.service`

Some instrumentation creates client spans with a `peer.service` attribute to indicate the target service. The Spark Dependencies job has the `PEER_SERVICE_TAG` parameter to specify the tag used when identifying a peer service. The default value is `peer.service`.

If an application only has client spans or lacks corresponding server spans, peer service metadata can help identify the target side. If the tag is missing, uses the wrong name, or contains unstable values, the graph may miss edges or create unwanted nodes.

Inspect sample spans in Jaeger UI to see what instrumentation emits:

- `service.name` of the calling service.
- `peer.service` or equivalent attribute.
- Client/server span kind.
- Parent Span ID and Trace ID.
- Operation name.

Do not arbitrarily change `PEER_SERVICE_TAG` in the job without confirming applications are writing the corresponding tag.

### Internal Spans and Cross-Service Calls

A service can create many child spans for internal operations. Not every parent-child span represents a network call. The dependency graph must reflect relationships between services, so span kind, service identity, and peer metadata must be interpreted properly.

For example, an internal span in checkout calling a validation function does not create a new dependency between two services. Conversely, a client span calling payment and a server span in payment can create the relationship `checkout → payment`.

## 8. How Sampling Affects Graph Accuracy

The service graph is generated from stored traces. Traces not sampled do not appear in storage and cannot contribute to edge counts.

If checkout only samples 5% of requests while payment samples under a different policy, observed edge counts are not a complete measurement of traffic. If a parent span is recorded but a child span is lost due to inconsistent sampling or export errors, the relationship may not be reconstructed.

Common sources of bias:

- Head sampling drops traces before export.
- A service fails to propagate trace context.
- Spans are lost at the collector or exporter.
- Instrumentation creates only client spans or only server spans.
- `service.name` is inconsistent across deployment versions.
- Spans arrive late after the batch job already processed that day.
- Traces expire past retention before the job reads them.
- Operation or peer service metadata is not emitted consistently.

Therefore, use the dependency graph to understand topology and observed relationships, and do not treat edge counts as absolute request numbers without adjusting for sampling and coverage.

## 9. Storage and Dependency Data

Jaeger supports distributed storage backends such as Cassandra, Elasticsearch, and OpenSearch; ClickHouse is marked experimental in v2.23 documentation. Using a backend for traces does not automatically mean a dependency graph has been generated.

For custom storage via Remote Storage API v2, the gRPC backend must support the contracted services. Specifically:

- `TraceReader` serves reading traces.
- `TraceService` receives trace data.
- `DependencyReader` serves reading the service dependency graph.

If custom storage only saves traces without providing dependency data through the required interface, the Query service cannot load the graph from that backend as expected.

### Primary Trace Storage and Dependency Links

Distinguish between:

- Raw trace storage stores spans for querying individual traces.
- Dependency storage stores aggregated edge results to serve the graph.
- Spark/Flink jobs are where derived data is produced.
- The Query service is where data is read and returned to the UI.

When switching storage backends, verify both the trace write flow and the dependency links write flow. A job might still read traces from the old backend while writing dependency data to a different backend, causing the running Jaeger UI to see no results.

## 10. API and Accessing the Dependency Graph

Jaeger has an internal endpoint `/api/dependencies` to retrieve the service dependency graph. This endpoint accepts:

- `endTs`: end timestamp in Unix epoch milliseconds.
- `lookback`: duration of the time window in milliseconds.

The response is a list of edges in the form:

```json
[
  ["frontend", "checkout", 125],
  ["checkout", "payment", 73],
  ["checkout", "inventory", 52]
]
```

This is an API marked Internal in Jaeger v2.23 documentation and should not be used as a long-term integration contract from external systems. If programmatic integration is needed, use Jaeger's recommended gRPC/Protobuf interfaces or implement the appropriate Remote Storage API; verify the exact services/APIs available in the running version.

For users, the Dependencies UI is the simplest way to inspect the graph. Internal APIs may change between releases without backward compatibility guarantees.

## 11. Reading the Graph and Avoiding Misconceptions

A graph containing edge A → B indicates there is trace data showing A calling B in the aggregated dataset. It does not automatically prove:

- Every request of A calls B.
- A calls B in a fixed order.
- B is the root cause of errors in A.
- An edge with a low count is an unimportant service.
- Absence of an edge means no calls exist in the system.

An edge may be absent because traces were sampled out, instrumentation is missing, or data lies outside the processing window. High edge counts may reflect high traffic, a higher sampling rate, or better trace coverage.

When analyzing an incident, combine the graph with:

- Concrete traces and span timelines.
- Service/operation filters.
- Error rates and latency.
- Logs and metrics.
- Deployment or routing changes.
- Sampling policies and instrumentation coverage.

The graph is a relationship map to guide investigation. Concrete traces are what provide evidence for an individual request and actual processing order.

## 12. Diagnosing an Empty Dependencies Page

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Memory all-in-one has traces but graph is empty | Traces lack inter-service relationships or service identity is missing | Open traces, check parent spans, `service.name`, and peer service |
| Distributed storage has traces but graph is empty | Dependency job not deployed or has not run | Check Spark/Flink schedule and logs from the most recent run |
| Job succeeded but graph misses services | Wrong service name, missing parent references, or peer tag | Check sample spans and `PEER_SERVICE_TAG` configuration |
| Graph has only partial edges | Low sampling, dropped traces, or job has not processed enough days | Cross-check sampling, ingestion, and aggregated UTC dates |
| Graph does not update after deployment | Batch job has not re-run or streaming job stopped | Check dependency data timestamps and job status |
| Graph disappears after switching backends | Dependency links are not written to the new backend | Check storage configs of both the job and Query |
| Edges exist but counts differ from traffic | Counts are based on observed traces, not total requests | Cross-check sampling and request rate metrics |
| Spark job reads very slowly | Large time range, loaded index/backend, or Spark lacks resources | Check time range, storage metrics, and executor logs |
| Job cannot connect to storage | Wrong endpoint, TLS, credentials, or network | Check connection variables and backend access permissions |
| One service appears as multiple nodes | `service.name` inconsistent across versions/pods | Normalize resource attributes and deployment metadata |

### Investigation Workflow

1. **Confirm traces exist.** Find a trace showing a call between two expected services.
2. **Check span relationships.** Confirm parent-child relationships and Trace ID propagation across services.
3. **Check service identity.** Confirm `service.name` is stable and peer service tags are correct.
4. **Identify storage type.** Memory can compute on-demand; distributed storage requires aggregated dependency data.
5. **Check the job.** Confirm the Spark/Flink job ran, processed the right date/window, and wrote successfully.
6. **Check the backend.** Ensure dependency links are written to the storage Query reads.
7. **Check the time window.** Batch jobs run by UTC date; late-arriving traces may require backfilling.
8. **Check sampling.** Determine whether traces are dropped prior to storage.
9. **Reopen Dependencies UI.** Once aggregated data is ready, reload the graph and compare with sample traces.

## 13. Operating Batch Aggregation at Production Scale

A batch pipeline must be operated as an independent analytics workload. Users opening the UI should never trigger scanning the entire distributed storage.

Principles:

- Run the job on a schedule with explicit UTC dates.
- Set resource limits for the Spark driver/executors.
- Avoid running multiple jobs with overlapping windows on the same storage unnecessarily.
- Retain logs, exit codes, and processing status per date.
- Monitor trace read duration, aggregation duration, and dependency links write duration.
- Have retry and backfill mechanisms for failed days.
- Verify behavior when re-running the same date to avoid duplicate data or wrong counts.
- Use dedicated credentials with least-privilege trace read and dependency storage write permissions.
- Monitor capacity and index/TTL of raw trace storage.
- Verify the graph after every Jaeger or Spark Dependencies job upgrade.

### Data Latency

If batch runs daily, the graph can lag by nearly one run cycle. For example, if the job processes day D's data after day D ends, the UI does not immediately reflect relationships newly emerging during the day. For ongoing incidents, use trace search to investigate first; do not wait for the batch graph to update.

### Backfilling

When a job fails or storage is temporarily unavailable, keep a history of processed dates for backfilling. Before re-running, confirm the job supports overwriting or updating results safely. Do not assume every job is idempotent unless release documentation confirms it.

## 14. Practice: Comparing Memory Graph and Distributed Aggregation

Goal: understand how the same set of trace relationships is processed differently between memory and distributed storage.

### Part A — Memory Storage

1. Run Jaeger all-in-one with the memory backend.
2. Send traces involving at least two services with clear parent-child relationships.
3. Open a trace in the UI and confirm spans belong to the two services.
4. Open the Dependencies page.
5. Confirm the edge between the two services appears if trace data and storage meet conditions.
6. Send more traces with the same relationship and observe graph results.
7. Restart Jaeger, then inspect traces and the graph to see the effect of the memory lifecycle.

Expected outcome: the graph is computed from traces currently in memory, without needing a separate batch job.

### Part B — Distributed Storage

1. Deploy Jaeger collector/query with a configured distributed backend.
2. Send traces via OTLP and confirm traces are stored and searchable in the UI.
3. Deploy a Spark Dependencies job compatible with the backend.
4. Run the job for the UTC date containing test traces.
5. Check job logs and confirm dependency links were written successfully.
6. Reopen Dependencies UI and inspect the edge.
7. Try an unprocessed date to observe differences in freshness.
8. Re-run the job under a controlled backfill procedure.

Expected outcome: traces are searchable before the graph has data; the graph only appears after the aggregation job finishes and Query can read dependency links.

### Self-Assessment Questions

- Why can memory storage compute the graph when a user opens the UI?
- Why should distributed storage not scan every trace on each query?
- Does Spark Dependencies process data by UTC date or per UI request?
- If a trace has a parent-child relationship but lacks service name, how is the graph affected?
- Why is edge count not synonymous with actual request rate?
- When is a streaming job more advantageous than a batch job?
- If trace search works yet Dependencies is empty, which component should be checked first?

## 15. Deployment Checklist

- [ ] Determined whether using memory graph or distributed aggregation.
- [ ] Service graph is understood as one-hop relationships between services.
- [ ] System Architecture is not confused with Deep Dependency Graph.
- [ ] Spans have stable `service.name` and valid parent-child references.
- [ ] Peer service tag is emitted consistently if used by the job.
- [ ] Sampling policy and trace coverage are accounted for when interpreting edge counts.
- [ ] For memory storage, RAM limits, `max_traces`, and data loss on restart are understood.
- [ ] For distributed storage, appropriate Spark/Flink dependency aggregation is deployed.
- [ ] Spark job uses the right image variant for the backend.
- [ ] Processing dates and time ranges are defined in UTC.
- [ ] Scheduling, retries, and backfilling are in place.
- [ ] Dependency links are written to the storage Query reads.
- [ ] Job logs, exit codes, and status are monitored.
- [ ] Flink streaming is treated as experimental per Jaeger v2.23 documentation.
- [ ] Internal `/api/dependencies` is not used as a stable integration API.
- [ ] Cross-checked the graph with concrete traces and metrics before drawing conclusions.

## Conclusion

Jaeger computes the service dependency graph in two ways depending on storage. With memory storage, Query can build the graph on-demand from traces held in RAM, suitable for demos and small environments. With distributed storage, scanning all traces every time the UI is opened is too costly, so a separate aggregation job is needed. Spark Dependencies processes traces by UTC date and writes dependency links for Query to read; Flink streaming jobs are described by Jaeger documentation as an experimental approach for updates over smaller time intervals. Regardless of the method used, the graph only reflects relationships inferable from traces that were sampled, ingested, and stored successfully.

## References

- [Jaeger v2.23 — Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/)
- [Jaeger v2.23 — Features and Topology Graphs](https://www.jaegertracing.io/docs/2.23/features/)
- [Jaeger v2.23 — APIs and DependencyReader](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger Spark Dependencies — README and Job Design](https://github.com/jaegertracing/spark-dependencies)
- [Jaeger Analytics — Streaming Analytics Project](https://github.com/jaegertracing/jaeger-analytics)
