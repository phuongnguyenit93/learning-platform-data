# OpenSearch and Elasticsearch for Distributed Storage and Search

Jaeger requires a storage backend capable of ingesting high volumes of spans, retaining data according to expiration policies, and returning search results by service, operation, time, or attributes. OpenSearch and Elasticsearch are two distributed search systems commonly used as storage backends for Jaeger. They store traces as documents in indexes, distribute data across shards and replicas, and provide search capabilities along with data lifecycle management.

In Jaeger v2, traces are ingested via OpenTelemetry/OTLP, pass through a Collector pipeline, and are written to storage through an exporter. The Query component reads traces from the same backend to serve search and detail views. Therefore, storage configuration must remain consistent between the write path and read path. This article covers OpenSearch/Elasticsearch architecture, connecting Jaeger v2, index, shard, and replica organization, retention management, security, query optimization, and common error troubleshooting.

## 1. Role of OpenSearch and Elasticsearch in Jaeger

OpenSearch and Elasticsearch are distributed document storage and search systems. Jaeger transforms trace data into documents following the backend's storage schema. These documents are written into indexes according to the rules of the storage plugin version, and the Query service then searches and loads traces by trace ID.

General data flow:

```mermaid
flowchart LR
    A["Application / OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Jaeger v2 Collector pipeline"]
    C --> D["Jaeger storage exporter"]
    D --> E["OpenSearch / Elasticsearch"]
    E --> F["Jaeger Query"]
    F --> G["Jaeger UI"]
```

The search backend handles several functions:

- Receives trace documents from the exporter and stores them in indexes.
- Distributes indexes across multiple shards to scale storage and query capacity.
- Uses replicas to increase fault tolerance and serve reads.
- Searches traces by service, operation, time, and supported attributes.
- Returns full traces by trace ID so Jaeger can render the span tree.
- Applies retention or lifecycle policies to delete old data.

Jaeger still manages the trace, span, service, and parent-child relationship model. OpenSearch/Elasticsearch provides document storage and search mechanics. Do not treat this backend as another Jaeger UI or expect it to understand all trace concepts natively unless documents are written following the Jaeger schema.

## 2. OpenSearch and Elasticsearch: Similarities and Differences

The two systems share similar architectures around documents, indexes, shards, replicas, and search APIs. However, they are two distinct products with different release cycles, licenses, plugins, security features, and compatibility matrices.

| Aspect | OpenSearch | Elasticsearch |
|---|---|---|
| Origin | Open-source project forked from Elasticsearch 7.10.2 and Kibana 7.10.2 | Product developed by Elastic |
| API | Compatible with many Elasticsearch APIs, depending on version | Proprietary/versioned API per Elastic release |
| Management UI | OpenSearch Dashboards | Kibana |
| Security | OpenSearch Security plugin often bundled in distributions | Security features depend on version and deployment tier |
| Lifecycle | Index State Management (ISM) | Index Lifecycle Management (ILM) |
| Jaeger Compatibility | Depends on storage plugin and OpenSearch version | Depends on storage plugin and Elasticsearch version |

Do not infer that every OpenSearch version is fully compatible with every Elasticsearch or Jaeger version. Certain APIs and mapping types may differ; new features in one product do not necessarily appear in the other. Before upgrading, verify the compatibility matrix of the Jaeger storage plugin, backend version, and client library bundled in the Jaeger v2 build.

Select a backend based on the organization's existing operational standards, governance capability, security policy, platform support, and cost. Avoid switching backends solely based on similar API names; test writes, search, retention, and data recovery on the exact version slated for production.

## 3. Indexes and Trace Documents

In a search backend, an index is the organizational unit for documents. The Jaeger storage plugin determines how indexes are created, index naming, mappings, and how data is distributed over time. Depending on version and configuration, trace, service, and operation data may be stored in separate index groups.

A document typically contains information for searching or reconstructing traces, such as:

- Trace ID and related identifiers.
- Service name and operation name.
- Start timestamp and duration.
- Span kind, status, and parent relationship.
- Resource attributes, span attributes, events, and links per backend schema.
- Auxiliary fields for service/operation queries or trace filtering.

Mappings define data types and how each field is indexed. For example, timestamps need a date type for range filtering; duration needs a numeric type for comparisons; service name typically needs a `keyword` field for exact matching and aggregations; text content may need a `text` type if full-text search is required.

Do not manually create mappings for Jaeger indexes if the storage plugin already manages the schema. Incorrect mappings can cause exporter write failures or prevent Query from finding data. When custom attributes are needed, check how the plugin stores attributes and which data types the backend supports. Avoid sending the same key sometimes as a string and other times as a number or object, as mapping conflicts can cause documents to be rejected.

## 4. Shards and Replicas in Distributed Storage

An index is divided into primary shards. Each shard is a subset of data that can be distributed to different nodes in the cluster. A replica shard is a copy of a primary shard, allowing the cluster to continue serving reads and maintaining availability when a node fails.

```mermaid
flowchart TB
    I["Jaeger Index"] --> P1["Primary shard 0"]
    I --> P2["Primary shard 1"]
    I --> P3["Primary shard 2"]
    P1 --> R1["Replica shard 0"]
    P2 --> R2["Replica shard 1"]
    P3 --> R3["Replica shard 2"]
    P1 --> N1["Node A"]
    P2 --> N2["Node B"]
    P3 --> N3["Node C"]
```

The number of primary shards affects data distribution, query parallelism, and cluster management overhead. Too few shards can make individual shards oversized and limit scalability. Too many shards increase memory overhead, file descriptors, metadata, and administrative load. There is no single optimal shard count for all workloads.

Replicas improve fault tolerance and can distribute read queries. Replicas do not replace backups: accidentally deleting an index or writing bad data replicates to replicas too. You still need a snapshot repository and an independent recovery procedure.

In production, place replicas on different nodes or availability zones from their corresponding primaries. If a cluster has only one node, replicas remain in an unassigned state; that does not necessarily lose primary data, but eliminates fault tolerance. Choose replica counts based on availability requirements, node count, and storage cost.

## 5. Estimating Capacity and Index Growth

Storage capacity depends on trace count, spans per trace, size of attributes/events, retention period, and index overhead factors. A trace with many spans or long strings can be substantially larger than a simple trace.

A rough estimate:

```text
Storage capacity ≈ spans per day × average size per span
                 × retention days × overhead factor
```

This is only a planning model. Actual document sizes depend on mapping, compression, segments, replicas, and how the Jaeger storage plugin organizes indexes. Measure data in a test environment or from an existing cluster to calibrate.

For example, if the system receives 8 million spans/day, average post-index size is 1.5 KB/span, and retention is 7 days, raw primary data is estimated at roughly 84 GB before overhead, replicas, and headroom. With one replica, physical storage can nearly double the primary portion, not counting segment merges, metadata, and snapshots.

Do not provision disk tightly to the estimate. The cluster needs free space for segment merges, shard relocation, recovery, and write bursts. Monitor the backend's disk watermarks and alert before the cluster hits read-only thresholds or cannot allocate new shards.

## 6. Connecting Jaeger v2 to OpenSearch or Elasticsearch

Jaeger v2 uses OpenTelemetry Collector-based configuration, though specific storage extensions and exporters must be present in the deployed distribution. With Elasticsearch-style Jaeger storage configuration, the backend is typically declared in the `jaeger_storage` extension, and then the same backend name is referenced by the storage exporter and Query extension.

Illustrative configuration structure example:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - https://search.example.internal:9200
          index_prefix: jaeger
          username: <from-secret>
          password: <from-secret>

  jaeger_query:
    storage:
      traces: primary_store

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is a structural example illustrating the relationship between backend, exporter, and Query; exact configuration fields may vary by Jaeger v2 version and bundled storage components. Verify the schema of the running Jaeger version before applying, especially for TLS, authentication, index templates, timeouts, and bulk queues.

The crucial point is that the write exporter and read Query must reference the same logical backend. If the exporter writes to `primary_store` while Query reads another backend, data can be written successfully without appearing in the Jaeger UI.

For OpenSearch, the storage component may use Jaeger's Elasticsearch-compatible configuration if the plugin version supports the deployed OpenSearch version. Do not rename the component or assume a separate `opensearch` block exists unless the build's schema declares it. Check the documentation and compatibility matrix of the exact version before deploying.

## 7. Endpoint, TLS, and Authentication Configuration

In production, backend endpoints should use HTTPS and identity authentication. The account Jaeger uses should only have the permissions needed to create, write, read, and manage indexes owned by Jaeger. Do not use administrator or superuser accounts for application processes.

Items to configure and verify:

- URLs of individual nodes or the load balancer endpoint.
- CA certificate to verify the server certificate.
- Client certificate/key if mutual TLS is used.
- Username/password or authentication mechanism supported by the backend.
- Permissions to create indexes, write bulk documents, read traces, and query metadata.
- Timeouts, retries, and connection limits.
- Network policies, firewalls, and DNS between Jaeger and the backend.

Do not enable skipping TLS verification in production merely to bypass certificate errors. Install the proper CA, verify the hostname in the certificate, and check certificate expiration. If using Kubernetes Secrets, mount or inject credentials via secret management mechanisms; never commit passwords to Git or write them directly into public ConfigMaps.

Separate write and read accounts if the architecture and plugin support it. The writer account does not need cluster administration rights; Query only needs read permissions on relevant indexes. Scope permissions by index prefix to prevent Jaeger from accessing another application's data.

## 8. Retention and Index Lifecycle Management

Traces usually grow quickly while their investigative value declines over time. Retention must be determined from operational requirements, data retention rules, cost, and query capabilities. OpenSearch typically uses Index State Management (ISM), whereas Elasticsearch uses Index Lifecycle Management (ILM) to automatically transition states or delete indexes by age, size, or other conditions.

A simple lifecycle can include:

1. **Hot:** fresh indexes receiving writes and serving frequent queries.
2. **Warm:** less frequently queried data, potentially with reduced replicas or moved to lower-cost nodes if the architecture supports it.
3. **Cold / Archive:** rarely accessed data, prioritizing cost and capacity.
4. **Delete:** deletes indexes once retention expires.

Specific state names and actions depend on the backend, version, and storage type. Not every cluster has warm/cold tiers or searchable snapshots. Only configure actions supported in the current infrastructure.

Illustrative ISM policy example for Jaeger-prefixed indexes:

```json
{
  "policy": {
    "description": "Retain Jaeger trace indices for 14 days",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          { "delete": {} }
        ],
        "transitions": []
      }
    ],
    "ism_template": [
      {
        "index_patterns": ["jaeger-*"],
        "priority": 100
      }
    ]
  }
}
```

This is an OpenSearch ISM policy example, not a configuration for Elasticsearch ILM. For Elasticsearch, create lifecycle policies and index templates using the ILM syntax of the matching version. Before attaching the policy, verify the exact index pattern generated by the Jaeger storage plugin; if the pattern does not match, indexes will go unmanaged and data can exceed retention.

Do not delete actively written indexes based on guessed names. Check aliases, rollovers, index prefixes, and write index status. If the Jaeger plugin manages daily indexes itself, the policy must match the actual naming format. If the plugin uses dedicated aliases or templates, lifecycle policies must be compatible with its rollover behavior.

## 9. Index Templates, Mappings, and Queries

Index templates apply settings and mappings when new indexes are created. This is where settings like shard count, replica count, refresh interval, and field mappings live. However, the Jaeger storage plugin may install its own templates or create mappings per its schema. Do not override Jaeger's templates without understanding the impact on Query.

Principles:

- Keep trace ID, service, operation, timestamp, and duration fields in the exact types expected by the storage plugin.
- Use `keyword` type for fields needing exact matching or aggregations.
- Use `date` type for timestamps and appropriate numeric types for duration.
- Avoid overly broad dynamic mapping on arbitrary attributes if it explodes total field count.
- Check total field limits and document size limits.
- Only index fields truly needed for search; making too many fields indexable increases write cost and storage usage.

Trace attributes can be emitted by multiple languages and instrumentation versions. If a key is sometimes a string and other times a boolean or number, dynamic mapping may pick the type from the first document and reject subsequent documents. Normalize types at the SDK or Collector processor before export. For attributes not needing filtering, consider unindexed storage according to schema and plugin capabilities.

Jaeger Query typically searches by service, operation, time, and supported tags. An attribute appearing in trace details does not guarantee the backend supports querying by that attribute. Check storage plugin docs and field indexing capabilities. When queries are slow, check whether the query uses indexed fields, spans an overly wide time range, or scans too many shards.

## 10. Optimizing Trace Write Performance

Trace exporters usually send documents in bulk requests to reduce overhead compared to writing individual documents. Write throughput depends on batch size, connection count, bulk queue, refresh interval, shard distribution, and cluster disk/CPU capacity.

Factors to consider:

- **Batch size:** batches too small increase request count; batches too large create memory pressure and can exceed request size limits.
- **Concurrent bulk requests:** increasing concurrency can boost throughput but can also overload the cluster.
- **Refresh interval:** frequent refreshes make documents searchable sooner at higher indexing cost.
- **Shard count:** too many shards cause overhead; oversized shards hinder recovery and querying.
- **Indexing pressure:** full bulk queues or thread pools trigger rejections.
- **Compression:** saves network bandwidth at the cost of CPU.
- **Replica count:** replicas improve durability and read capacity but increase write cost and storage footprint.

Do not increase batch size or concurrency solely based on a single low-throughput interval. First determine whether the cluster is constrained by CPU, disk I/O, network, indexing pressure, queues, or shard allocation. When bulk rejections occur, raising concurrent requests can make matters worse.

Monitor backend metrics such as indexing rate, search latency, bulk rejections, JVM/heap pressure, disk usage, shard state, segment count, and recovery. Correlate with exporter and Collector metrics to tell whether errors happen upstream or inside the backend. If the Jaeger exporter uses retries, monitor retry queues and wait times to prevent lingering backlogs.

## 11. Optimizing Trace Search and Querying

Trace queries usually combine time conditions, service, operation, and tags. Time range is one of the strongest drivers of query cost because it determines how many indexes and shards must be read.

Practices:

1. Choose a lookback window only as wide as the investigation question requires.
2. Select service and operation before adding multiple tags.
3. Avoid querying across the entire cluster over long windows unnecessarily.
4. Use indexed attributes with stable types.
5. Limit result counts appropriately for the need.
6. Monitor Query latency and backend search thread pools.
7. Correlate query times against the number of shards/indexes hit.

If a tag field cannot be searched, check its name, data type, and mapping. If queries slow down after retention increases, too many indexes or shards may fall within the time window. If queries return fewer traces than expected, check sampling, result limits, unrefreshed indexes, or data written under another prefix.

Do not run broad wildcards or full-text queries across all attributes if the backend is not tuned for that search style. Jaeger Query should stick to fields and conditions supported by the storage plugin. For complex analytics beyond Jaeger's model, build a dedicated analytics pipeline instead of forcing trace search to serve as a general aggregation warehouse.

## 12. Backups, Snapshots, and Recovery

Replicas are not backups. Replicas protect against certain node failures, but not against index deletion, bad mappings, destructive operations, or replicated logical errors. Configure a snapshot repository on the backend and run periodic restore tests.

A backup procedure should define:

- Which indexes belong to Jaeger and require snapshotting.
- Snapshot schedule aligned with RPO.
- Snapshot storage repository and access permissions.
- Encryption, retention, and copy locations.
- How to restore indexes into a new cluster.
- How to verify Query after restore.

Snapshots should be stored outside the primary cluster's failure domain. Keeping snapshots on the same storage or failure zone means infrastructure outages can wipe out both primary data and backups. Test restoring into an isolated environment to confirm indexes, aliases, templates, and policies recover accurately.

After restoring, confirm Jaeger Query reads the proper backend and index prefix. If using aliases or templates, ensure they are restored alongside data. Do not switch production traffic to a restored cluster before verifying permissions, TLS, mappings, and query capability.

## 13. Operating on Kubernetes

When running OpenSearch or Elasticsearch in Kubernetes, pay attention to persistent volumes, anti-affinity, topology spread, resource requests/limits, and volume permissions. Do not run stateful clusters solely on ephemeral storage if traces must survive Pod restarts or rescheduling.

Checklist items:

- PersistentVolumeClaims have suitable capacity and storage classes.
- Pods are spread across nodes/zones matching availability requirements.
- Resource requests/limits fit backend heap and cache needs.
- JVM heap does not consume the entire memory limit; RAM is still needed for filesystem cache and native memory.
- Stable Service endpoints for Jaeger exporter and Query connections.
- NetworkPolicies permit traffic on the correct ports.
- TLS certificates and secrets are mounted securely.
- Appropriate PodDisruptionBudgets and rolling upgrade plans are in place.
- Snapshot repository sits outside Pod and primary volume lifecycles.

Jaeger and the backend can deploy in the same cluster, yet their lifecycles should be managed independently. Storage backends typically have distinct resource demands and upgrade procedures. When the backend is unavailable, Jaeger exporters may retry or queue per config, but full queues drop spans. Monitor backlogs and queue limits in both the Collector and storage client.

## 14. Upgrading and Migrating Between OpenSearch and Elasticsearch

Do not upgrade the backend without verifying compatibility with the Jaeger storage plugin. Major version changes can impact APIs, mappings, authentication, TLS, templates, and lifecycle mechanisms. Test on staging using the same Jaeger configuration and representative data sizes.

Moving from Elasticsearch to OpenSearch or vice versa must be treated as a full data and backend migration:

1. Identify source version, target version, and Jaeger's compatibility matrix.
2. Inventory indexes, aliases, templates, mappings, lifecycle policies, and snapshots.
3. Choose a backend-supported data migration approach, or accept keeping only new traces if historical data is unnecessary.
4. Point both the Jaeger v2 exporter and Query to the target backend.
5. Test writing new traces, searching by service/operation, fetching traces by ID, and retention.
6. Compare latency, bulk rejections, query performance, and storage footprint.
7. Shift traffic following a plan with rollback.
8. Decommission the old backend only after confirming required data is preserved and the target system is stable.

Do not copy raw index files between the two products assuming mappings and metadata are compatible. Use supported migration tools or snapshot/restore paths for the exact version pair. If historical data cannot be migrated, document the cutover point and keep the old backend read-only for as long as needed.

## 15. Troubleshooting Storage and Search Errors

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Jaeger fails to start | Storage extension or config violates schema | Check startup logs and components included in the distribution |
| Exporter cannot connect | DNS, URL, port, TLS, or network policy | Test connectivity from Jaeger Pod to backend endpoint |
| HTTP 401/403 | Wrong credentials or missing index/bulk permissions | Inspect secrets and Jaeger account roles |
| Bulk requests rejected | Full queue, indexing pressure, mapping conflict, or oversized document | Check backend logs, thread pools, and mappings |
| Exporter writes succeed but UI shows no traces | Query points to different backend/prefix, unrefreshed index, or wrong filter | Verify shared backend, indexes, and query |
| Slow search | Too many/large shards, wide lookback, overloaded disk/CPU | Check search latency, shard count, and query |
| Indexes not deleted per retention | Lifecycle policy mismatches index pattern or policy failed | Inspect ISM/ILM policies, aliases, and index names |
| Yellow/red cluster | Unassigned replicas, disconnected node, or shard allocation failure | Check cluster health and allocation explain |
| Disk grows continuously | Retention not running, higher sampling, or rising trace volume | Check index age, policies, and ingestion rate |
| Documents rejected due to mapping | Same attribute sent with multiple data types | Inspect mapping and normalize attributes before export |

Isolation should start from Jaeger exporter logs, then check backend endpoints and access permissions, inspect bulk/indexing status, and finally verify Query. If the exporter reports errors, focus on the write path. If the exporter succeeds while the UI finds nothing, focus on the backend Query reads, index prefix, refresh, and query conditions.

## 16. Production Deployment Checklist

- Select an OpenSearch or Elasticsearch version compatible with the Jaeger storage plugin.
- Use the same logical backend for the write exporter and read Query.
- Verify index prefix, templates, mappings, and attribute data types.
- Size shard and replica counts based on throughput, capacity, node count, and availability.
- Estimate capacity from spans/day, document size, retention, replicas, and headroom.
- Configure ISM or ILM with patterns matching actual Jaeger indexes.
- Configure HTTPS, CA, authentication, and least-privilege roles.
- Use persistent storage and proper node distribution if running on Kubernetes.
- Monitor indexing rate, bulk rejections, search latency, heap, disk watermarks, and shard health.
- Configure a snapshot repository and test restores.
- Test upgrades/migrations in staging before changing production.
- Verify traces can be written, searched by service/operation, and loaded in detail by trace ID.

OpenSearch and Elasticsearch provide a distributed document storage and search foundation for Jaeger, yet operational success relies on compatible versions, index schemas, shard distribution, retention, and security. In Jaeger v2, the exporter and Query must share the same backend, while the Collector pipeline must absorb write load without building excessive backlogs. Combining span-rate sizing, lifecycle policies, snapshots, and cluster monitoring keeps trace storage stable, query performance responsive, and costs predictable over time.
