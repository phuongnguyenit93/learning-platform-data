# Declaring Storage Backends and Referencing Store Names from Write and Read Sides

Jaeger requires a data store to persist traces and serve queries. In Jaeger v2, storage configuration is organized by logical names: the backend declaration section defines one or more named stores, the trace-writing exporter references the target store name, and Jaeger Query references the store name to read from. This organization decouples storage connection details from the OTLP ingestion pipeline and allows a single configuration to manage multiple backends by role.

Consistency requires using the exact same store name on both sides. If the exporter writes to `traces_primary` while Jaeger Query reads from `traces_archive`, traces may still be ingested and written successfully yet fail to appear in regular search screens. This article explains the Jaeger v2 configuration structure, how to declare backends, how to wire write/read references, and how to troubleshoot when data cannot be queried as expected.

## 1. Distinguishing Backend Declarations from Store References

In Jaeger v2, storage configuration serves three roles:

1. **Backend declaration:** describes the store type and its connection details or options. For example, a test backend may store traces in memory; production environments typically use a persistent storage backend supported by the distribution.
2. **Write-side reference:** the exporter receives traces from the pipeline and specifies the name of the store that will receive the data.
3. **Read-side reference:** Jaeger Query specifies the store containing the traces it needs to search and read in detail.

Overview diagram:

```mermaid
flowchart TB
    A["OTLP receiver"] --> B["Trace pipeline"]
    B --> C["Jaeger storage exporter"]
    D["jaeger_storage extension"] --> E["Declared backend<br/>name: traces_primary"]
    C -->|"trace_storage: traces_primary"| E
    F["Jaeger Query extension"] -->|"storage.traces: traces_primary"| E
    E --> G["Jaeger UI / Query API"]
```

The name `traces_primary` in the diagram is an alias chosen by the operator in the configuration. It does not have to be the database name, cluster name, or Kubernetes Service name. The underlying backend holds the storage type and connection details. Exporter and Query use the alias to point together to the declared backend.

This structure allows changing the backend without modifying application instrumentation logic. Applications still send OTLP to the receiver; the pipeline still exports through the exporter; the backend configuration decides where traces are stored and where Query reads from.

## 2. Storage Configuration Components in Jaeger v2

A Jaeger v2 configuration typically uses the following components:

| Component | Role | Key Reference Field |
|---|---|---|
| `jaeger_storage` extension | Declares storage backends by logical name | `backends` |
| Backend name | Alias of a storage configuration | E.g., `traces_primary` |
| Backend implementation | Specific store type and its configuration | E.g., `memory` in test configurations |
| `jaeger_storage_exporter` | Writes traces from the Collector pipeline to storage | `trace_storage` |
| `jaeger_query` extension | Provides trace querying | `storage.traces` |

Backend declarations typically reside under `extensions.jaeger_storage.backends`. Each key under `backends` is a store name that other components can reference. Beneath that key is the configuration of the corresponding storage implementation.

The write side uses the `jaeger_storage_exporter` exporter with the `trace_storage` field. The read side uses the `jaeger_query` extension with the `storage.traces` field. Both fields must point to the same backend name if the goal is to read back the data just written to that store.

Do not confuse component names with backend names. `jaeger_storage` is the extension managing storage configuration; `jaeger_storage_exporter` is the data-writing exporter; `jaeger_query` is the query extension. `traces_primary` is only a store name defined by configuration. Renaming an alias requires updating every place that references that alias.

## 3. Minimal Example with a Memory Backend

The following example uses the `memory` backend to illustrate how to declare a store named `traces_primary`, then reference that name from the write exporter and read Query:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: traces_primary

receivers:
  otlp:
    protocols:
      grpc:
      http:

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
```

This configuration demonstrates the relationship between components:

- `extensions.jaeger_storage.backends.traces_primary` creates a backend named `traces_primary`.
- `memory` selects the in-memory trace storage implementation; `max_traces` limits the number of retained traces according to backend configuration.
- `exporters.jaeger_storage_exporter.trace_storage` points the exporter to the `traces_primary` backend.
- `extensions.jaeger_query.storage.traces` points Query to the same `traces_primary` backend.
- `service.extensions` activates the configured extensions.
- `service.pipelines.traces` connects the OTLP receiver to the trace-writing exporter.

The memory backend is useful for testing, learning configuration structure, or checking an end-to-end pipeline. Data exists only in the process's memory; when Jaeger restarts, data can be lost. This is not a durable storage option for production. In real deployments, replace the memory implementation with a durable backend supported by the Jaeger v2 image in use, while configuring endpoints, authentication, TLS, indexes, and retention policies per operational requirements.

The alias name can remain unchanged when swapping implementations, as long as write and read references still point to that alias. Consequently, changing backends does not force applications to change OTLP endpoints or service names.

## 4. Referencing the Store from the Write Side

The exporter is the component that writes traces from the Collector pipeline to storage. In Jaeger v2, `jaeger_storage_exporter` takes the store name via `trace_storage`. The value of this field must match a key declared under `jaeger_storage.backends`.

For example, if the backend is declared as:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_primary:
        memory:
          max_traces: 100000
```

then the exporter references it with:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary
```

If `trace_storage` points to a non-existent alias, the configuration cannot bind the exporter to a valid backend. If multiple backends exist, the trace-receiving backend must be explicitly chosen. Do not use a similar name or assume the exporter will automatically pick the first backend.

The traces pipeline must list the exporter in `service.pipelines.traces.exporters`. Merely declaring the exporter without wiring it into the pipeline means data from the receiver will not pass through that exporter. Likewise, specifying `trace_storage` does not create the backend automatically; the backend must still be declared and the storage extension must be enabled.

In operations, distinguish configuration errors from data-writing errors. Configuration errors usually prevent Jaeger from starting or prevent the pipeline from building. Data-writing errors may appear after the process is running—for instance, the backend is unreachable, out of space, rejects authentication, or encounters an indexing error. Check exporter logs and Collector metrics to determine whether traces reached the write step.

## 5. Referencing the Store from the Read Side

Jaeger Query needs to know which backend contains traces to perform searches and load trace details. In Jaeger v2 configuration, the `jaeger_query` extension uses the `storage.traces` field to reference the trace store.

Example:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: traces_primary
```

If the exporter writes to `traces_primary` and Query also reads `traces_primary`, data can be queried through Jaeger Query once the backend completes its write and indexing operations according to its mechanism. If Query reads another backend, the UI may show no results even though the write pipeline is working.

The read side also depends on whether the backend supports the operations Jaeger Query requires. Search capabilities by service, operation, tag, time, or other fields can vary across storage implementations and index configurations. Do not assume all backends support the same query set or have identical indexing latency.

If the configuration includes an archive store or another dedicated backend for different data, clearly define the role of each store and the corresponding query fields supported by that Jaeger v2 version. Do not add configuration fields based solely on naming intuition; check the schema and components of the exact deployed Jaeger v2 version. For typical trace workloads, start with a single primary trace store shared by both write and read sides.

## 6. Using Multiple Backends and Meaningful Naming

Jaeger v2 allows defining multiple backends under different names. This is useful when isolating test environments, separating data by operational domain, or performing controlled backend migrations. However, defining multiple backends does not automatically replicate data between them. Each exporter and Query instance only interacts with the backend referenced in its configuration.

Conceptual example of two backends:

| Alias | Intended Role | Referencing Components |
|---|---|---|
| `traces_primary` | Active trace store | Exporter writes and Query reads current traces |
| `traces_archive` | Dedicated archive store if deployment has supporting config | Corresponding archive write/read components |

Alias names should describe the role rather than encode hostnames or passwords. Names such as `traces_primary`, `traces_archive`, or `traces_test` help operators understand the backend's purpose when reading the configuration. If you rename an alias, find and update all references in exporters, Query, and related components.

Avoid declaring two aliases pointing to the same backend with the intention of creating redundancy when there is no actual synchronization or failover process. An alias is merely a reference name; it does not provide replication, backup, data sharding, or failover. Those capabilities must be configured at the backend or external storage architecture layer.

In multi-tenant environments, do not use aliases as an authorization mechanism. Separating backends by name does not authenticate tenants or prevent cross-access. Combine authentication, authorization, endpoint configuration, and isolation mechanisms supported by the storage backend.

## 7. Choosing a Backend and Configuring Connections

The right backend depends on trace scale, retention requirements, operational capacity, and components bundled in the Jaeger v2 image. When selecting a backend, evaluate:

- **Durability:** does data need to survive restarts or node loss?
- **Capacity and retention:** spans per second, trace size, and required retention duration?
- **Search and indexing:** do queries by service, operation, tag, and time meet desired latency?
- **Scalability:** can the backend handle growth in writes, reads, and storage volume?
- **Availability:** are replication, backup, restore, and recovery procedures available?
- **Security:** are TLS, authentication, secret management, and authorization available as required?
- **Compatibility:** does the running Jaeger v2 distribution include the corresponding storage component and exporter?

Do not treat older Jaeger version storage configurations as copy-paste compatible with Jaeger v2. Jaeger v2 uses the Collector architecture and distribution-packaged components; component names, schemas, and options may vary by version. Before putting a backend into production, check configuration documentation for the exact release and verify the component exists in the running image.

Sensitive details like passwords, tokens, and certificates should not be written directly into committed configuration files. Use a secret store or platform secret-injection mechanism, restrict file permissions, and protect environment variables. When configuring TLS, verify both server certificates and trusted CAs; do not disable TLS verification just to make a test connection succeed.

For external backends, DNS endpoints, ports, network policies, and firewalls must permit Jaeger access. In Kubernetes, Service names must match the right namespace and port. If the backend requires index setup or schema migration, perform those steps per backend instructions before enabling the exporter and Query.

## 8. Configuration in Kubernetes

In Kubernetes, Jaeger v2 configuration is typically supplied via a ConfigMap or chart/operator-managed configuration mechanism. Secrets containing credentials should be managed separately. The Jaeger Pod must mount the configuration file properly, receive the required environment variables, and have network access to the backend.

Typical deployment workflow:

1. Prepare the storage backend and confirm the Jaeger pod can resolve DNS and connect to the correct port.
2. Create a Jaeger v2 configuration with a clear backend alias.
3. Declare the same alias in `jaeger_storage_exporter.trace_storage` and `jaeger_query.storage.traces`.
4. Mount the configuration into the Jaeger container and ensure the startup command uses that file.
5. Supply secrets and CA certificates through a secure mechanism; do not place credentials in public ConfigMaps.
6. Check startup logs to confirm the storage extension, exporter, and Query extension were created successfully.
7. Send a test trace via OTLP, then search for the trace in Jaeger UI to verify both write and read paths.

If configuration is updated via ConfigMap, not every process automatically reloads configuration when the file changes. A rollout restart or supported reload mechanism may be required. After rollout, verify that the new pods use the updated configuration and the backend retains existing data as expected.

Allocate appropriate resource requests/limits for Jaeger and the storage client. A slow backend can cause queues to grow, creating memory pressure or increasing export latency. Monitor Jaeger resources alongside backend metrics to pinpoint whether a bottleneck lies in the Collector, network, or storage.

## 9. Diagnosing Write and Read Mismatches

When traces do not appear in Jaeger UI, check step by step instead of only checking Pod status:

| Symptom | Possible Cause | Inspection Direction |
|---|---|---|
| Jaeger fails to start | Non-existent backend alias, component missing from image, or invalid schema | Read configuration error in startup logs; check backend and component names |
| Receiver receives traces but exporter does not write | Exporter references wrong `trace_storage`, backend unreachable, or authentication rejected | Check exporter logs, endpoint, TLS, credentials, and export error metrics |
| Exporter writes successfully but UI finds no traces | Query references different alias or backend index is not ready | Compare `trace_storage` with `storage.traces`; check index status |
| Only some traces appear | Sampling, filtering, full queue, or intermittent write errors | Check sampling processor, dropped span counts, retries, and queues |
| Slow or timed-out queries | Overloaded backend, missing indexes, slow network, or unsuitable retention/volume | Check backend metrics, indexes, latency, and resources |
| Data lost after restart | Using memory backend or non-persistent storage | Verify backend type and persistence policy |

A crucial check is comparing the alias on both sides:

```yaml
# Write side
exporters:
  jaeger_storage_exporter:
    trace_storage: traces_primary

# Read side
extensions:
  jaeger_query:
    storage:
      traces: traces_primary
```

Both values must match a key declared under `jaeger_storage.backends`. If they differ, fix the alias or reconfigure each backend's role according to design. After changing, verify that the exporter writes to the target backend and Query reads that same backend.

To isolate further, send a test trace with a known trace ID. Confirm the SDK exports successfully to the receiver, the pipeline invokes the exporter, the backend confirms data write, and Query searches for that trace ID or service within the corresponding time range. If the exporter reports success yet the trace cannot be found, check the read-side alias, indexing, and clock/time range. If the exporter reports errors, check connectivity, authentication, TLS, write permissions, and backend limits.

## 10. Rules for Managing Storage Configuration

To prevent drift between components, maintain a consistent management convention:

- Each backend has a unique, meaningful alias clearly documented in operational docs.
- Declare a backend before referencing it from an exporter or Query.
- `jaeger_storage_exporter.trace_storage` and `jaeger_query.storage.traces` point together to the backend containing the traces to write/read.
- Never rename an alias on one side and forget to update the other side.
- Distinguish logical aliases from database names, endpoints, and Kubernetes Service names.
- Manage credentials and certificates with secrets and restrict access permissions.
- Check storage components and schemas for the exact Jaeger v2 distribution/version.
- Maintain backup, retention, capacity, and recovery plans for production backends.
- Monitor export errors, queues, latency, disk usage, and index health.
- Run an end-to-end check with a test trace after every configuration change.

By declaring a backend once and referencing its alias consistently from both write and read sides, Jaeger v2 can ingest traces via OTLP, store them in the right store, and serve queries from the same data source. Clear configuration also helps operators distinguish ingestion errors, export errors, reference mismatches, and backend incidents when traces fail to appear in Jaeger UI.
