# Migrating from In-Memory Storage to a Persistent Backend and Verifying Across Restarts

## Objective

Jaeger v2 can use in-memory storage for quick experimentation. This backend stores traces inside the process's memory and has a capacity limit; when the process restarts, the Pod is replaced, or the instance hits OOM, data held in memory is lost. This behavior works well for short labs, but it does not satisfy requirements for preserving traces across restarts.

This hands-on exercise migrates a Jaeger v2 configuration from memory storage to a persistent backend such as Elasticsearch or OpenSearch, then verifies that traces remain queryable after restarting Jaeger. The backend itself needs its own durable storage mechanism: a managed cluster or nodes backed by persistent volumes, replicas, and backups. Simply pointing Jaeger's configuration to an Elasticsearch/OpenSearch endpoint does not make data durable if the storage cluster itself runs on ephemeral disks.

One point to settle before starting: traces already sitting in memory storage are not automatically copied to the new backend simply by changing the backend name in YAML. Define a cutover time and a policy for older data. If historical traces in memory must be preserved, establish a separate supported and verified export/re-ingest process; otherwise, treat cutover as the starting point for persistent storage.

After this lesson, you can:

- Explain why memory storage loses data when the process restarts.
- Prepare Elasticsearch/OpenSearch as persistent trace storage.
- Configure the Jaeger v2 storage extension, exporter, and Query extension to point to the same backend.
- Execute a controlled cutover, avoiding writing to or reading from mismatched backends.
- Send a canary trace and verify it by Trace ID before and after a restart.
- Distinguish persistence, replication, refresh visibility, and backup/restore.
- Inspect Kubernetes volumes, storage health, index lifecycle, and write errors.
- Document test boundaries so a restart test is not mistaken for disaster recovery testing.

## Distinguishing Memory Storage from Persistent Storage

| Property | Memory storage | Elasticsearch/OpenSearch |
|---|---|---|
| Data location | Memory of the Jaeger process | Indices/shards on the storage cluster |
| After Jaeger restarts | Traces in memory are lost | Traces already written to the backend normally remain |
| Primary limits | Process RAM and capacity | Disk, shards/replicas, cluster capacity, and retention |
| Search | Data available inside the instance | Depends on index, mapping, refresh, and Query backend |
| Scaling | Limited by process memory and topology | Cluster can scale by shards/nodes, requiring sizing |
| Durability | Not durable across restarts | Depends on write acknowledgement, replicas, disk, and backups |
| Suitable for | Demos, local development, short tests | Environments needing trace retention across restarts and long-term ops |

Memory storage is useful for verifying the OTLP and Query pipeline without deploying an external backend. However, it is not a recoverable cache. Raising `max_traces` only increases how many traces fit in memory; it does not make data persistent.

A persistent backend does not mean absolute data safety either. A single-node cluster using ephemeral disk can still lose data when its node is replaced. Replicas protect against certain node/shard failures, while snapshots/backups enable recovery after major failures or accidental deletions. Evaluate all three layers: persistent disk, replication, and backups.

## Architecture Before and After Cutover

### Before: Memory Storage

```mermaid
flowchart LR
    A[OTel SDK] -->|OTLP| B[Jaeger v2]
    B --> C[In-process memory storage]
    C --> D[Jaeger Query / UI]
    B -. restart .-> E[Memory data lost]
```

The Collector pipeline and Query extension share the same storage backend in Jaeger's configuration. When the process terminates, memory holding traces is freed; the next startup initializes an empty store.

### After: Persistent Backend

```mermaid
flowchart LR
    A[OTel SDK] -->|OTLP| B[Jaeger v2 Collector]
    B -->|storage exporter| C[(Elasticsearch / OpenSearch)]
    C --> D[Jaeger Query]
    E[Jaeger restart] --> B
    E --> D
    D --> C
```

After cutover, the Collector writes traces to the out-of-process backend and Query reads from the same backend. Restarting Jaeger does not delete indices in the storage cluster. If the storage cluster also restarts, data persists only when data nodes use persistent volumes or managed storage with appropriate durability.

## Preparing the Lab Environment

Run this in a controllable lab or staging environment. Do not use a production Elasticsearch/OpenSearch cluster without authorization and a capacity plan.

Required components:

1. Jaeger v2 running with an OTLP receiver and Query API/UI.
2. An Elasticsearch or OpenSearch endpoint reachable from Jaeger over the network.
3. Storage indices/mappings and appropriate read/write permissions.
4. TLS/authentication for non-local-lab environments.
5. An OTel client capable of sending canary traces with known Trace IDs.
6. Access to Jaeger logs, storage logs, and Kubernetes Pod/volume events.

Record the current configuration before changing anything:

- Jaeger image/version and config path.
- Current storage backend set to memory.
- OTLP endpoint/port and Query endpoint/port.
- Service name of canary traces.
- Memory storage `max_traces` if declared.
- Active processors, exporters, extensions, and receivers.
- Deployment replicas, resource requests/limits, and restart policy.

Do not change receiver, sampling, processors, and storage in the same step. Keep the ingest path unchanged and swap only storage so any error can be isolated cleanly.

## Baseline Memory Storage Configuration

A minimal Jaeger v2 configuration using memory storage looks conceptually like this:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        memory:
          max_traces: 100000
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
      exporters: [jaeger_storage_exporter]
```

This is a structural example for Jaeger v2; merge it into your actual configuration while keeping any other required receivers, processors, and extensions. `primary_store` is an operator-chosen backend name. Both the trace-writing exporter and the Query extension must reference the exact same backend name.

Send a trace with multiple spans, record its Trace ID, and confirm it appears in Jaeger. Then restart Jaeger and query the same Trace ID again. With memory storage, the expected outcome is that the trace is gone. This baseline proves ephemeral behavior before migrating.

## Preparing Elasticsearch or OpenSearch

### Selecting the Backend and Topology

Elasticsearch and OpenSearch are common choices for Jaeger storage. You can use a managed cluster or self-operate on Kubernetes. Before connecting, verify:

- The Jaeger v2 binary/image includes the corresponding backend component.
- Endpoint, DNS, port, and TLS certificate are reachable from the Jaeger Pod.
- The user/service account has permission to create/write indices per policy, and Query has read access.
- Disk capacity covers ingest rate, retention, and index overhead.
- Shard/replica topology fits throughput and availability targets.
- Snapshot/backup policies have a schedule and a repository independent from the primary cluster.
- Index lifecycle/retention matches the required investigation window.

Do not place usernames/passwords directly in a ConfigMap or Git. Use Kubernetes Secrets or a secret manager, restrict RBAC, and enable TLS with server validation. If using managed storage, obtain endpoints, CA certs, and credentials through official provisioning workflows.

### Kubernetes: Persistent Volumes for the Storage Cluster

When self-hosting Elasticsearch/OpenSearch in Kubernetes, data nodes need volumes with an appropriate lifecycle. Illustrative PVC snippet:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: search-data
  namespace: observability
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 100Gi
```

This PVC illustrates volume requirements only. Bind claims to data-node StatefulSets per your chart or operator. Never use `emptyDir` for index data that must survive Pod replacement. Verify `StorageClass`, reclaim policy, zone placement, snapshot support, and volume access permissions.

A single PVC does not provide high availability. For production, design node counts, shard replicas, anti-affinity/zone awareness, and snapshot lifecycles to meet RPO/RTO requirements. Managed storage may handle parts of these layers, but verify the provider's durability guarantees.

## Configuring Jaeger v2 for Elasticsearch

When migrating to Elasticsearch, declare the backend under `jaeger_storage`, and reference it from `jaeger_query.storage` and `jaeger_storage_exporter`:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch.observability.svc:9200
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
      exporters: [jaeger_storage_exporter]
```

This sample configuration omits auth/TLS for a lab. In real environments, add TLS, authentication, index prefix, timeout, bulk/queue settings, and backend options per the schema of your Jaeger version. Never copy plaintext HTTP endpoints into production.

### OpenSearch Configuration

If using OpenSearch, swap the backend type and configure the corresponding endpoint:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        opensearch:
          server_urls:
            - http://opensearch.observability.svc:9200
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
      exporters: [jaeger_storage_exporter]
```

Do not declare two backends simultaneously and assume data replicates automatically. Pick one clear primary backend for both the exporter and Query. If the architecture requires migration or dual-write, design routing/fan-out explicitly, define duplicate Trace ID handling, and test consistency.

### Key Configuration Principles

- `backends.primary_store` defines the storage backend.
- `jaeger_storage_exporter.trace_storage` selects the backend used for writing.
- `jaeger_query.storage.traces` selects the backend used for reading traces.
- The backend name must match identically in both the exporter and Query.
- Never let the Collector write to Elasticsearch while Query still reads from memory.
- Never point Query to a different index prefix or cluster than the exporter.
- Keep the OTLP receiver and unrelated processors identical to before cutover.

If Query and the exporter diverge, ingestion may succeed while the UI stays empty. This configuration mismatch is frequently mistaken for data loss.

## Checking the Backend Before Cutover

Before switching traffic, verify the storage cluster independently:

1. DNS resolution from the Jaeger namespace.
2. TCP connectivity to the backend port.
3. TLS certificate and hostname validation.
4. Authentication and read/write permissions.
5. Cluster health and node capacity.
6. Index templates/mappings supported by your Jaeger version.
7. Write tests and search tests using the provisioned account.
8. Disk watermarks, shard allocation, and replica status.

In Elasticsearch/OpenSearch, `green` generally means primary and replica shards are allocated; `yellow` can mean primaries are allocated while some replicas remain unassigned. Do not assume `yellow` always prevents writes, but understand why replicas are unallocated before entering production. `red` means at least one primary shard is unallocated and can impact data availability/queries.

Do not manually create indices with mappings that differ from Jaeger and point the exporter at them without checking the schema. Use Jaeger's index template/mapping mechanism or documented index management workflow for your running version.

## Controlled Cutover Procedure

### Phase 1: Establish the Baseline

1. Send a canary trace over OTLP to Jaeger in memory mode.
2. Record Trace ID, service name, span count, status, and timestamp.
3. Query the trace back to confirm baseline functionality.
4. Restart Jaeger in the lab and confirm the in-memory trace disappears.
5. Record the restart timestamp and result.

### Phase 2: Prepare the Persistent Backend

1. Provision the Elasticsearch/OpenSearch cluster.
2. Configure disks/PVCs, replicas, snapshots, and retention.
3. Create least-privilege credentials.
4. Issue TLS CA/certificates and verify connectivity.
5. Verify cluster health, index templates, and write/search paths.

### Phase 3: Update Storage Configuration

1. Back up the current configuration and note the image/version.
2. Replace the memory backend with the Elasticsearch or OpenSearch backend.
3. Point both `jaeger_storage_exporter.trace_storage` and `jaeger_query.storage.traces` to the new backend.
4. Leave the OTLP receiver, processors, sampling, and Service endpoints unchanged.
5. Update Secret/volume mounts for auth/TLS if needed.
6. Verify the updated config mounts properly into new Pods.

### Phase 4: Send Canary and Verify

1. Start one Jaeger instance or roll out in staging.
2. Check startup logs, storage connection, and exporter initialization.
3. Send a canary trace with a known Trace ID.
4. Wait for write/refresh visibility per backend and configuration.
5. Query directly by Trace ID.
6. Verify span count, parent-child links, service name, attributes, and status.
7. Send additional successful traces, error traces, and multi-service traces.

### Phase 5: Shift Traffic

Only shift production traffic after canary and storage checks pass. For multi-replica deployments, roll out in a controlled manner and verify each Pod uses the same config/secrets. Monitor exporter failures, storage write latency, index rejections, Query latency, disk usage, and OTLP error rates.

Traces sitting in the memory backend prior to cutover will not automatically appear in the persistent backend. If that data must be kept, do not terminate old instances before confirming a viable export/re-ingest option. If no supported path exists, clearly communicate the start time of persistent storage and the retention of old data.

## Verifying After Restarting Jaeger

This is the core verification step of the exercise. The objective is to prove traces were written to the out-of-process backend and Query still reads the same data after a restart.

### Creating an Identifiable Canary Trace

Send a test request with:

- A stable `service.name`, e.g., `jaeger-persistence-lab`.
- A clear operation, e.g., `persistence.check`.
- A marker attribute containing no secrets, e.g., `test.run_id=storage-cutover-01`.
- One root span and at least two child spans.
- Trace ID recorded on the client/test harness.

Do not use sensitive production data as a canary. Record the Trace ID and UTC send timestamp.

### Verification Before Restart

1. Call Trace ID lookup from Jaeger Query.
2. Confirm the trace contains the expected number of spans.
3. Inspect root/child relationships and durations.
4. Verify the marker attribute and service name.
5. Confirm logs show no exporter/storage errors.

With Elasticsearch/OpenSearch, documents may not be immediately searchable after a write ACK due to the refresh interval. Wait for normal visibility latency before evaluating; do not force continuous refreshes in production. Measure the time from OTLP send to Search visibility.

### Restarting Jaeger Collector/Query

In the lab, restart the Jaeger Pod after confirming the canary in storage:

```bash
kubectl rollout restart deployment/jaeger -n observability
kubectl rollout status deployment/jaeger -n observability
kubectl get pods -n observability -l app=jaeger
```

Deployment name, namespace, and labels are examples; adjust to match your actual manifests. If Collector and Query are separate Deployments, restart each role per plan and verify Service endpoints after each step. Do not restart the storage cluster at the same time in this test; isolate scope so you know which layer caused any issue.

Once the new Pod is Ready:

1. Call the same Query endpoint again.
2. Query the exact previous canary Trace ID.
3. Confirm span count and attributes are unchanged.
4. Send a new trace to confirm ingestion works after restart.
5. Compare Query timing and exporter metrics before and after restart.

If the old trace remains queryable and the new trace is also recorded, the persistent backend has passed the Jaeger process restart test. This does not prove storage node failure or disaster recovery has been tested.

### Restarting an Individual Storage Node

In staging, you can test restarting a single data node following Elasticsearch/OpenSearch operational procedures. Beforehand:

- Verify replica allocation and cluster health.
- Confirm the latest snapshot and restore capability.
- Check the storage operator's `PodDisruptionBudget`/maintenance policy.
- Restart only one node at a time in the sequence supported by the backend.
- Monitor shard relocation, write rejections, and Query availability.

After the restart, re-query the canary Trace ID and verify cluster health. Do not restart all data nodes simultaneously to "prove persistence"; that is a separate disaster recovery exercise requiring its own plan and environment.

## Persistence, Replication, and Backups Are Not the Same

| Protection layer | Protects against | Does not fully protect against |
|---|---|---|
| Persistent volume | Pod/process restarts and node replacement per storage platform capabilities | Accidental index deletion, corruption, loss of entire zone/region |
| Replica shards/nodes | Certain node/shard failures and improves read availability | Replicated accidental deletion, logic bugs, full-cluster loss |
| Snapshots/backups | Data recovery after accidental deletion or major failure within snapshot scope | Data newer than the last snapshot; untested backup restores |
| Cross-zone/region replication | Certain zone/region failures per topology | Misconfiguration or destructive actions that replicate |

A Jaeger restart test only confirms the process is no longer the sole holder of data. Proving backups requires restoring into an isolated cluster/namespace and verifying canary traces are queryable. Proving HA requires testing node failure/failover under a separate procedure.

## Checking Retention and Capacity

Persistent storage grows continuously without retention controls. Initial estimate:

```text
required_disk ≈ daily_ingested_bytes × retention_days × index_overhead × replica_factor
```

This is a rough model; account for compression, shard/segment overhead, translogs, merge headroom, snapshot staging, and traffic growth. Use measurements from the cluster rather than extrapolating solely from span counts.

Verify:

- Retention matches incident investigation windows.
- ILM/ISM policies do not delete indices prematurely.
- Index rollover and aliases are managed consistently.
- Disk watermarks and shard allocation have alerts.
- Snapshots run on schedule with separate retention and a repository outside the cluster's failure domain.
- A restore procedure has been rehearsed.

If retention is shorter than your investigation window, traces may survive restarts only to vanish a few days later. Persistence does not mean indefinite retention.

## Kubernetes: Checking Configuration and Pod Status

When deploying Jaeger on Kubernetes, check these layers:

| Layer | What to verify |
|---|---|
| ConfigMap/Secret | Updated Jaeger config is mounted; credential/TLS secrets are the right version |
| Deployment | Image/version, args, replicas, and rollout status |
| Service | Query/OTLP ports point to the right Pods and port names |
| NetworkPolicy | Jaeger Pods are permitted to reach the storage endpoint |
| DNS | Elasticsearch/OpenSearch Service name resolves properly |
| PVC/storage | Storage nodes use PVCs, claims are `Bound`, and volumes were not replaced by `emptyDir` |
| Resources | Jaeger has enough CPU/memory to encode/export; storage nodes have capacity |
| Probes | Readiness reports Ready only after components initialize properly; liveness does not depend on storage outages in a way that triggers restart loops |

Useful inspection commands:

```bash
kubectl get deploy,pods,svc -n observability
kubectl describe pod <jaeger-pod> -n observability
kubectl logs deploy/jaeger -n observability --tail=200
kubectl get pvc -n observability
kubectl get events -n observability --sort-by=.lastTimestamp
```

If using an operator or Helm chart, inspect rendered manifests and CR status. Do not patch Pods directly since edits disappear on the next reconcile/rollout; update the authoritative configuration source per cluster workflow.

## Diagnosing Post-Cutover Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Jaeger starts but traces are not written | Exporter points to wrong backend or storage auth/network fails | Check config, DNS, TLS, credentials, and exporter logs |
| New traces missing while old traces remain | New receiver/pipeline/exporter is failing | Send a new canary, check OTLP receiver and storage write metrics |
| Traces lost after restart | Query/exporter still uses memory or backend data path is ephemeral | Confirm both exporter and Query point to persistent backend; check PVC/disk |
| Ingest succeeds but Query is empty | Query extension points to different backend/index than exporter | Compare `trace_storage` and `storage.traces` backend names |
| Traces appear slowly | Index refresh, async write buffer, or Ingester lag | Measure write-to-search visibility; check bulk queue and refresh |
| Storage returns 401/403 | Missing/insufficient credentials or stale secret mount | Check auth, secret version, and role permissions |
| TLS handshake error | CA/hostname/SNI or protocol mismatch | Check certificate chain, endpoint DNS, and TLS config |
| Index writes rejected | Mapping conflict, disk watermark, or oversized bulk request | Check per-item errors, disk health, and span payloads |
| Cluster `yellow` | Unallocated replica shards | Check node count, allocation rules, and replica settings |
| Cluster `red` | Unallocated primary shard | Prioritize restoring shards/data per backend runbook |
| Jaeger Pod restart loops during storage outage | Liveness probe depends on backend or startup config fails | Decouple process liveness from dependency health; check events |
| Data lost after node replacement | Storage uses ephemeral volume or wrong PVC reclaim/lifecycle | Check StatefulSet/PVC, PV reclaim policy, and snapshots |
| Old traces disappear after a few days | Retention/ILM/ISM deleted indices | Check retention and archive/snapshot policies |
| Canary trace missing spans | Sampling, exporter failure, or incomplete request | Check sampling, span count, and client export status |

### Isolation Procedure

1. Confirm the Jaeger Pod runs the expected config version and image.
2. Verify exporter backend name and Query backend name match.
3. Verify storage DNS, TLS, auth, and cluster health.
4. Send a new canary trace and save its Trace ID.
5. Inspect exporter/storage write logs and metrics.
6. Wait for backend search visibility, then query by Trace ID.
7. Restart the Jaeger process in lab/staging and re-query the old trace.
8. If the trace is lost, check memory backend, ephemeral disks, PVCs, and index lifecycle.
9. If the trace survives restart, run a separate restore test to verify backups.

## Integrated Exercises

### Exercise 1: Proving Memory Storage Is Ephemeral

1. Start Jaeger v2 with a memory backend.
2. Send a trace with a root span and two child spans.
3. Record the Trace ID and verify it in Query UI/API.
4. Restart the Jaeger process/Pod.
5. Re-query the old Trace ID and confirm the data is gone.
6. Send a new trace to confirm the receiver works after restart.

### Exercise 2: Provisioning a Persistent Backend

1. Create an Elasticsearch/OpenSearch lab cluster.
2. Use persistent volumes for data nodes if running in Kubernetes.
3. Configure networking, TLS, and credentials.
4. Verify cluster health and index permissions.
5. Confirm snapshot repository or backup service is configured.

### Exercise 3: Cutting Over Jaeger v2

1. Back up the current memory config.
2. Declare the new `jaeger_storage` backend.
3. Switch `jaeger_storage_exporter.trace_storage` to the new backend.
4. Switch `jaeger_query.storage.traces` to the same backend.
5. Keep the OTLP receiver and other pipelines unchanged.
6. Roll out Jaeger and check logs/probes.

### Exercise 4: Verifying Traces After Restart

1. Send a canary trace with a marker attribute and save its Trace ID.
2. Query before restart, checking full span count and relationships.
3. Restart the Jaeger Collector/Query Pod.
4. Wait for Pod Ready and storage Search visibility.
5. Re-query the old Trace ID and verify span count/attributes.
6. Send a new trace to confirm ingest continues.
7. Record results and visibility latency.

### Exercise 5: Testing Storage Durability

1. In staging, verify PVCs and shard replica state.
2. Restart one storage node per backend runbook.
3. Monitor cluster health and shard relocation.
4. Re-query the canary trace.
5. Perform a snapshot restore into an isolated environment.
6. Query the trace post-restore and record observed RPO/RTO.

Do not restart the entire storage cluster or delete production indices for an exercise. Use test data and authorized environments.

## Exercise Completion Criteria

| Criterion | Expected result |
|---|---|
| Memory baseline | Trace found before restart and lost after restart as expected |
| Persistent backend | Elasticsearch/OpenSearch cluster healthy with disk/PVC or managed durability |
| Jaeger config | Exporter and Query both point to the new backend |
| Ingest | OTLP canary accepted, storage writes error-free |
| Pre-restart query | Trace ID lookup returns expected span count |
| Post-restart query | Same Trace ID still returns data after Jaeger restart |
| Trace integrity | Span count, service, operation, parent-child, and marker attribute match |
| Storage lifecycle | Retention, rollover, replica, and snapshot policies defined |
| Backup recovery | If in scope, snapshot restore into isolated environment succeeds |
| Handoff | Config, canary Trace ID, test timestamps, and known limits documented |

A test that only restarts the Jaeger process meets persistence across process restarts; it does not satisfy backup recovery until a snapshot restore is executed. Document the exact scope verified.

## Production Checklist

- [ ] Memory storage is used only for labs/tests or workloads accepting data loss on restart.
- [ ] Persistent backend is provisioned and sized for ingest rate and retention.
- [ ] Storage data nodes use persistent volumes or managed storage with verified durability.
- [ ] Replica/shard allocation matches availability targets.
- [ ] An independent snapshot/backup repository and retention schedule exist.
- [ ] Snapshot restore has been tested in an isolated environment.
- [ ] Jaeger storage exporter and Query extension reference the same backend.
- [ ] OTLP receiver, pipeline, and endpoints stay stable across cutover.
- [ ] Credentials are stored in Secrets/secret managers, not hardcoded in ConfigMaps/Git.
- [ ] TLS and network policies protect Jaeger-to-storage connections.
- [ ] Index templates/mappings and rollover/retention match the Jaeger version.
- [ ] Alerts exist for storage cluster health, disk watermarks, shard allocation, and bulk rejections.
- [ ] Alerts exist for Jaeger exporter errors, queues, and Query failures.
- [ ] Canary trace is queried before and after restart using a saved Trace ID.
- [ ] Confirmed that old memory data does not migrate automatically to the persistent backend.
- [ ] Cutover timestamp and policy for historical traces are established.
- [ ] Process restart tests, storage node failure tests, and backup restore tests are tracked separately.
- [ ] Runbook documents endpoints, backend, retention, snapshots, and rollback procedures.

## Key Principles to Remember

Jaeger v2 memory storage holds traces inside the process and loses data upon process restart. To preserve traces across restarts, point both the writing exporter and reading Query to the same persistent backend such as Elasticsearch/OpenSearch, while ensuring the backend itself uses persistent disks/managed durability, replicas, and backups. Data already in memory is not copied automatically when changing config; define the cutover and historical data handling. Verify with a canary Trace ID before and after restart, check span integrity, and separate process restarts, storage failovers, and backup restores.

## References

- [Jaeger v2 Storage](https://www.jaegertracing.io/docs/2.23/storage/) — storage backends, configuration, and storage characteristics.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — `jaeger_storage`, `jaeger_query`, exporters, and service pipelines.
- [Jaeger v2 Elasticsearch Storage](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) — configuring Elasticsearch, write modes, index lifecycle, and retention.
- [Jaeger v2 OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) — configuring the OpenSearch backend.
- [Kubernetes Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC lifecycles and storage classes.
- [Kubernetes StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — managing stateful workloads and persistent identity/storage.
- [OpenSearch Snapshot and Restore](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/index/) — snapshot repositories and restore procedures.
- [Elasticsearch Snapshot and Restore](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html) — backups, snapshot lifecycle, and index recovery.
