# Badger: Embedded Storage, Volumes, and Single-Node Deployment Limits

Badger is an embedded key-value database integrated into Jaeger. Instead of sending traces to an external Elasticsearch, OpenSearch, or Cassandra cluster, Jaeger writes data to directories on the local filesystem. This deployment model reduces the number of services to install and can achieve solid throughput on a single machine, making it suitable for development, testing, or moderate-traffic systems.

The critical point is that Badger persists data on disk, yet remains tied to a single process and a single storage node. It is not a distributed database and does not automatically replicate data across Pods. For data to survive container or Pod recreation, you must mount the Badger directories on a persistent volume. To separate Collector and Query into distinct processes, you must add a Remote Storage component as a shared access point; otherwise, Badger can only be used directly in all-in-one mode.

## 1. What Is Badger and How Does Jaeger Use It?

Badger is an embedded persistent key-value database. The Jaeger binary builds in this backend, so no separate database service is required. When spans arrive, the Jaeger storage exporter writes data into Badger; Jaeger Query reads the same backend to find traces and display them in the UI.

In Jaeger v2 configuration, Badger is declared under `extensions.jaeger_storage.backends`. Each backend has a name so other components can reference it. Badger uses two data directories:

- `directories.keys`: stores the database's key/index structures.
- `directories.values`: stores the value log containing data.

These two directories are parts of the same logical database. They must be protected, backed up, and restored as a consistent set. Do not copy only one of the two directories and treat it as a complete backup.

Abbreviated configuration example:

```yaml
extensions:
  jaeger_storage:
    backends:
      badger_local:
        badger:
          directories:
            keys: /var/lib/jaeger/badger/keys
            values: /var/lib/jaeger/badger/values
          ephemeral: false
          ttl:
            spans: 48h

  jaeger_query:
    storage:
      traces: badger_local

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: badger_local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is an illustrative configuration for all-in-one. `badger_local` is the backend name declared once and referenced from Query and the storage exporter. `ephemeral: false` selects persistent storage in the configured directories rather than temporary storage. `ttl.spans: 48h` sets span retention as an example; choose retention based on capacity and real investigative needs.

Configuration keys and backend packages depend on the Jaeger v2 version. Cross-check the sample config of the exact release you are running before deploying. Do not copy legacy Jaeger v1 configurations with old environment variables or command-line flags into Jaeger v2; v2 uses YAML files following the OpenTelemetry Collector model.

## 2. Why Does Badger Need a Persistent Volume?

`ephemeral: false` only instructs Badger to use the configured storage directories. It does not automatically turn a container's filesystem into persistent storage. If the directories lie inside the container's writable layer or a Pod's ephemeral filesystem, data can still be lost when the container is deleted or the Pod is recreated on another node.

For data to survive across container lifecycles, mount a persistent volume at the parent path containing both `keys` and `values`:

```text
Jaeger process
    |
    +-- /var/lib/jaeger/badger/keys
    |
    +-- /var/lib/jaeger/badger/values
              |
              v
       Persistent volume
              |
              v
       Disk / block storage
```

In Docker, you can use a bind mount or named volume. In Kubernetes, use a PersistentVolumeClaim (PVC) and attach it to the Pod. When the Pod is rescheduled, the volume must reattach to the new Pod at the same path. Using `emptyDir` means data only lives for the Pod's lifetime and fails the persistence goal when the Pod is deleted.

A persistent volume protects data against container or Pod recreation within the capabilities of the storage platform. It does not protect against all failures such as disk failure, accidental PVC deletion, losing a node with a local disk, filesystem corruption, or volume deletion. Separate backups and restore procedures are still required.

## 3. Configuring Badger with a Docker Volume

Suppose the Jaeger configuration file declares Badger with both directories under `/var/lib/jaeger/badger`. You can mount the data directory from the host into the container:

```bash
mkdir -p ./jaeger-data

docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  -v "$PWD/jaeger-data:/var/lib/jaeger/badger" \
  -v "$PWD/config.yaml:/etc/jaeger/config.yaml:ro" \
  jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
```

The path `./jaeger-data` lives on the host; `/var/lib/jaeger/badger` is the mount point inside the container. When the container is removed and recreated with the same bind mount, Badger data remains on the host. Tag `2.23.0` is an example; pin a tested image tag or digest rather than using `latest`.

If running the image as a non-root user, that user must have read, write, and file-creation permissions inside the mounted directory. Current Jaeger container images run as a non-root user; Jaeger image documentation notes UID/GID `10001` for the documented setup. Verify the actual user of the image tag in use and grant matching ownership/permissions on the host. Do not resolve permission errors by running Jaeger long-term as root.

Example directory inspection on Linux:

```bash
ls -ld ./jaeger-data
ls -ln ./jaeger-data
```

If ownership needs adjustment, perform it using an administrative account on the host per environment policy, then verify Jaeger can create files in both the `keys` and `values` directories. Do not apply overly permissive permissions like `chmod 777` on shared volumes.

## 4. Deploying Badger on Kubernetes with a Single Replica

Badger fits a model where one Jaeger instance owns a local database. In Kubernetes, a StatefulSet with one replica and a dedicated PVC is typically used to maintain stable Pod identity and volume binding. Do not scale the StatefulSet `replicas` to multiple Pods mounting and opening the same Badger directory.

Example PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: jaeger-badger-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
```

Example key StatefulSet snippet:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: jaeger
spec:
  serviceName: jaeger
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          volumeMounts:
            - name: badger-data
              mountPath: /var/lib/jaeger/badger
            - name: jaeger-config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
  volumeClaimTemplates:
    - metadata:
        name: badger-data
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 20Gi
```

These are illustrative configuration fragments and must be combined with your environment's ConfigMap, Service, probes, resource requests/limits, and security context. If using `volumeClaimTemplates`, the StatefulSet creates a PVC bound to the Pod ordinal; you do not need to simultaneously declare a standalone static PVC named `badger-data` as in the earlier example. Pick one PVC provisioning method suited to your operational workflow.

`ReadWriteOnce` generally restricts a volume to being mounted read-write on one node at a time; it is not a multi-process database lock mechanism. The goal remains having only a single Jaeger process access the Badger dataset. If the Pod is rescheduled, the storage class must support detaching/attaching the volume to a new node. With a local PersistentVolume pinned to a single node, accept the node failure risk and maintain a separate recovery plan.

### Do Not Scale Horizontally by Increasing Replicas

Badger does not synchronize data between Pods and does not support multiple Jaeger instances opening one directory like a clustered database. Increasing replicas causes each Pod to have its own volume and database, fragmenting data: the Collector writes to one Pod's volume while Query may read from a different volume. If multiple processes attempt to open the same database files, access conflicts or lock errors can occur.

Therefore, with Badger:

- Keep one database owner and one Jaeger all-in-one replica.
- Do not load balance across multiple independent Badger Pods expecting Search to unify traces.
- Do not attach a shared Badger directory across multiple Pods to fake HA.
- If Collector and Query must be separated, use the Remote Storage component as described in the next section.
- If horizontal storage scaling and HA are needed, move to a distributed backend such as Elasticsearch/OpenSearch or Cassandra as required by the system.

## 5. All-in-One vs. Remote Storage When Separating Collector/Query

Badger is embedded in-process. If Badger is enabled directly in the Collector, a separate Query process cannot directly open the same local backend; the reverse is also true. Hence, direct Badger configuration is only suited for all-in-one mode, where Collector and Query reside in the same Jaeger process.

If you want to keep a single Badger backend while splitting Collector and Query roles into separate processes, you can deploy **Jaeger Remote Storage**:

```text
Applications
   |
   v
Collector replicas
   |
   | Jaeger Remote Storage gRPC API
   v
jaeger-remote-storage (single Badger owner)
   |
   v
Badger on persistent volume
   ^
   |
Query replicas
```

The Remote Storage component implements the Remote Storage gRPC API and proxies operations to a standard Jaeger backend. Collectors and Query connect to this service instead of opening the Badger directory themselves. This allows role separation at the application tier, while storage remains a single-node backend; the Remote Storage service and Badger host remain points to protect for availability and throughput.

Remote Storage does not turn Badger into a distributed database, does not automatically replicate data, and does not remove single-node capacity/I/O limits. If the Remote Storage service stops, dependent components cannot access storage until it is restored. Manage the volume, backups, and monitoring for the process owning Badger as a distinct stateful component.

## 6. TTL and Disk Space Management

Badger supports configuring a TTL for spans. Example:

```yaml
badger:
  directories:
    keys: /var/lib/jaeger/badger/keys
    values: /var/lib/jaeger/badger/values
  ephemeral: false
  ttl:
    spans: 72h
```

`spans: 72h` sets trace/span retention to 72 hours in this configuration. This is an example, not a universal default for every system. Choose TTL based on incident investigation windows, span traffic, volume capacity, compliance requirements, and storage budget.

TTL does not mean expired data vanishes from disk at the exact final second of the deadline. Cleanup and space reclamation may occur on maintenance cycles and internal storage routines. Observe actual filesystem usage over time before finalizing provisioned capacity.

Initial estimate:

\[
\text{Raw capacity} \approx \text{bytes/span} \times \text{spans/second} \times \text{retention seconds}
\]

For example, if an average span takes 1.5 KB, the system ingests 200 spans/second, and TTL is 72 hours:

\[
1.5\text{ KB} \times 200 \times 72 \times 3600 \approx 77.8\text{ GB}
\]

This estimates raw data size only. Actual usage also depends on key/index overhead, value logs, compaction, metadata, trace shape, compression, unreclaimed expired data, and write headroom. Benchmark with real traces, track volume growth, and maintain safe headroom.

### Monitoring the Filesystem

Monitor at minimum:

- Used and free volume space.
- Hourly/daily data growth rate.
- IOPS, read/write latency, and filesystem errors.
- Jaeger restarts, OOMKilled events, or file write failures.
- Badger logs regarding compaction, locks, corruption, or access errors.
- Query lookup times and error conditions when the volume approaches full.

If the volume is nearly full, do not manually delete files inside `keys` or `values` while Jaeger is running. Deleting partial database files can corrupt storage structures. Adjust TTL/capacity via supported procedures, perform a controlled stop before any filesystem-level actions, and take backups prior to changes.

## 7. Backing Up and Restoring Badger

Badger stores data on the filesystem, so backups must consistently preserve both the `keys` and `values` directories. A straightforward approach for single-node environments is to stop Jaeger gracefully, wait for the process to close the database, and then snapshot or copy the entire data directory. Do not use `cp` to copy active database files without a verified consistent snapshot mechanism.

Reference backup procedure:

1. Identify the exact volume and both `keys`/`values` directories.
2. Record the Jaeger version, TTL configuration, and data paths.
3. Stop Jaeger or the Remote Storage owner via graceful shutdown.
4. Take a consistent filesystem/storage snapshot or copy the full directory after the database closes.
5. Store the backup independently from the source volume with restricted access.
6. Record checksums, backup timestamp, and version information.
7. Periodically test restoring into an isolated environment and querying known traces.

In Kubernetes, CSI VolumeSnapshots can be used if supported by the storage class. To avoid snapshotting mid-write state, a simple safe method is scaling Jaeger/Remote Storage to 0 or stopping the stateful process before taking the snapshot, confirming shutdown completion first. If the platform provides a verified, Jaeger/Badger-supported application-consistent snapshot mechanism, follow that procedure instead.

### Restore

1. Create a new volume or restore the snapshot into a separate volume.
2. Ensure both `keys` and `values` directories are restored from the same snapshot.
3. Check ownership and permissions for the user running Jaeger.
4. Mount the volume at the exact path declared in YAML.
5. Start the same Jaeger version or follow a verified compatible upgrade path.
6. Inspect storage logs, open the Jaeger UI, and search for trace IDs recorded prior to the backup.
7. Shift traffic back only after confirming Query reads data and ingestion works.

Do not restore data into a Badger directory currently opened by another process. Do not mix `keys` from one backup with `values` from another backup. Filesystem backups do not automatically convert schemas across Jaeger versions; when upgrading, read release notes and follow migration instructions if storage schema changes exist.

## 8. Filesystem Permissions and Non-Root Execution

`permission denied` errors are common when Jaeger runs as a non-root user while the volume is created with different ownership. The process may read the config file successfully yet fail to create Badger files in the data directory.

Check:

- Actual UID/GID of the container image.
- Ownership and mode of the mount point on the host or PVC.
- Write permissions on both `keys` and `values`, including traverse permissions on parent directories.
- `securityContext.runAsUser`, `runAsGroup`, and `fsGroup` in Kubernetes.
- Whether the CSI driver applies ownership/permission changes via `fsGroup`.

If needed, use an init container with appropriate permissions to create directories and set ownership before starting Jaeger, then run the main process as a non-root user. Init container setups must comply with cluster security policies; do not grant root privileges to the Jaeger process merely to bypass mount errors.

Example check inside a Pod:

```bash
id
ls -ld /var/lib/jaeger/badger
ls -ld /var/lib/jaeger/badger/keys
ls -ld /var/lib/jaeger/badger/values
```

If the current user cannot create files in both directories, Jaeger can fail during storage initialization or trace writes. Fix volume ownership, then restart and check logs.

## 9. Operational Limits of Badger

Badger is simple and can deliver high single-node throughput, yet its single-node constraint must be treated as an architectural boundary:

| Limit | Impact | Mitigation |
|---|---|---|
| No horizontal storage scaling | One node must handle all writes/reads and data capacity | Cap load and retention; migrate to Elasticsearch/OpenSearch/Cassandra when scaling is needed |
| No built-in cluster replication | Node or volume loss can halt Jaeger | Use persistent disks, backups, snapshots, and recovery plans |
| Collector and Query cannot directly share a process-local Badger backend | Splitting roles without remote storage will not work as expected | Use all-in-one or the Remote Storage component |
| Disk I/O becomes a bottleneck | Span writes and queries slow down when disk is busy | Pick fast storage, monitor IOPS/latency, and benchmark |
| Fixed volume capacity | Full disk can break ingestion | Set TTL, capacity alerts, and headroom |
| Single process owns the database | Maintenance/restarts interrupt queries and ingestion | Schedule maintenance, graceful shutdowns, and restore tests |
| Local data tied to a volume | Node migration depends on volume attach capability and storage class | Use block storage supporting reattach or restore from backup |

All-in-one with Badger can run in production at modest data scales, but is unsuitable when multiple storage replicas, database-tier HA, or horizontal capacity growth are needed. To scale Collector and Query independently, consider Remote Storage or switch to a distributed backend. If the goal is surviving node failures and maintaining continuous query availability, standalone Badger does not meet that requirement.

## 10. When to Choose Badger vs. a Distributed Backend?

| Criterion | Badger | Elasticsearch/OpenSearch/Cassandra |
|---|---|---|
| Initial complexity | Low, no separate database service needed | Higher, requires deploying and operating a cluster or managed service |
| Data location | Local filesystem/volume attached to a node | External backend, can be deployed distributed |
| Horizontal scaling | No | Yes, depending on backend and cluster setup |
| Storage HA | No built-in cluster replication | Replication and failover can be designed per backend |
| Best fit | Local, small staging, demos, modest single-node production | Systems requiring scaling, multiple replicas, high traffic, or large retention |
| Backup | Consistent snapshot/copy of local database files | Cluster-native snapshot/export mechanisms |

Choose Badger when simplicity is prioritized, data volume is bounded, a single node handles the load, and downtime during maintenance or recovery is acceptable. Choose a distributed backend when separating roles, scaling storage horizontally, surviving node failures, or serving multiple Query/Collector replicas is required.

## 11. Troubleshooting Badger Issues

| Symptom | Possible Cause | Check and Resolution |
|---|---|---|
| Jaeger starts but traces vanish after container recreation | Data resides in container writable layer or `ephemeral` is enabled | Verify `ephemeral: false`, Badger paths, and actual volume mounts |
| `permission denied` error | Process UID/GID lacks write permission to volume | Check `id`, ownership, mode, and security context; fix permissions for the proper user |
| Jaeger fails to open Badger directory | Wrong path, missing mount, or volume not attached | Check mount points and startup logs |
| Collector receives traces but Query finds none | Collector and Query run Badger in separate processes, or backend names mismatch | Use all-in-one or Remote Storage; check backend names and Query config |
| Data fragmented across Pods | Multiple replicas using independent Badger volumes | Keep a single owner; do not scale horizontally with multiple local Badgers |
| Volume fills rapidly | Long TTL, traffic growth, large span sizes, or unreclaimed expired data | Track growth, inspect TTL, actual usage, and backend scaling plans |
| Slow trace writes | Low disk I/O, throttled volume, or overloaded storage | Check IOPS/latency, node disk pressure, and ingest throughput |
| Database fails to open after restore | Inconsistent backup, missing directory, or wrong permissions | Restore both keys/values from the same snapshot, check ownership and logs |
| New Pod cannot attach PVC | Incompatible storage class, zone, or node affinity | Check PVC/PV events, attach capabilities, and storage topology |

During investigation, preserve the original data directory until the root cause is identified and a backup is taken. Do not manually delete database files to free space or fix open errors. If corruption is suspected, stop the process gracefully, snapshot the volume, and perform recovery on a copy in an isolated environment.

## 12. Lab: Running Jaeger v2 with Badger on a PVC

Perform in a test Kubernetes environment:

1. Create a suitably sized PVC and confirm `Bound` status.
2. Create a ConfigMap with Jaeger v2 YAML configuring Badger with `ephemeral: false`, both `keys`/`values` directories under `/var/lib/jaeger/badger`, and an appropriate TTL.
3. Deploy a single-replica StatefulSet mounting the PVC at `/var/lib/jaeger/badger` and mounting the ConfigMap read-only.
4. Confirm the Jaeger user has write permissions in both data directories.
5. Send traces via OTLP/gRPC or OTLP/HTTP to Jaeger and search for them in the UI.
6. Record a Trace ID to verify across restart.
7. Perform a controlled rollout or Pod deletion keeping the PVC, and wait for the new Pod to remount the volume.
8. Search for the recorded Trace ID again; confirm data persists after Pod recreation.
9. Inspect PVC usage, Badger logs, and query response times.
10. Test taking a snapshot backup after stopping the process, restore into a separate volume, and verify the trace on the restored instance.

Success criteria are met when traces survive Pod recreation via the PVC, Jaeger Query reads data from the same Badger backend, volume permissions are correct, and only one process owns the database. This lab does not demonstrate HA or horizontal scaling; those requirements call for a distributed backend.

## 13. Pre-Production Checklist for Badger

- [ ] Jaeger v2 version supports Badger and config matches the exact release sample.
- [ ] `ephemeral: false` is set when persistent storage is required.
- [ ] `directories.keys` and `directories.values` reside under a persistent volume.
- [ ] Storage exporter and Query reference the same backend name.
- [ ] Only a single process owns the Badger directory; all-in-one or Remote Storage is used properly.
- [ ] Kubernetes deploys only one Badger owner and the PVC supports planned reattachment.
- [ ] Container UID/GID and write permissions align with the volume.
- [ ] TTL, capacity, data growth rate, and headroom have been calculated.
- [ ] Alerts exist for capacity, disk latency, and storage errors.
- [ ] Consistent backups cover both keys and values and are stored independently.
- [ ] Restore has been tested and verified with a known Trace ID.
- [ ] Single-node limits and a migration plan for future scaling/HA have been evaluated.

Badger is a lightweight embedded storage option for Jaeger v2 when one node can handle the load and capacity. For data to survive container lifecycles, you must use a persistent volume, set `ephemeral: false`, and ensure accurate filesystem permissions. Maintain a single database owner, configure TTL, keep consistent backups/restores, and monitor disk health. When multiple storage replicas or true HA are needed, transition to a distributed backend rather than replicating independent Badger Pods.

## References

- [Jaeger v2 - Badger storage](https://www.jaegertracing.io/docs/2.23/storage/badger/)
- [Jaeger v2 - Storage backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2 - Remote Storage component](https://www.jaegertracing.io/docs/2.23/operations/tools/)
- [Jaeger v2 - Badger file permissions as non-root service](https://github.com/jaegertracing/jaeger/blob/v2.23.0/internal/storage/v1/badger/docs/storage-file-non-root-permission.md)
