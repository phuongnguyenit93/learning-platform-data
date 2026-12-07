# Persistent Queuing with the Storage Extension When Components Support It

## Learning Objectives

After this lesson, learners can:

- Distinguish an exporter's in-RAM sending queue, persistent queue, retries, and receiver checkpoints.
- Describe the journey from a Java/Spring Boot application through the OTLP Receiver to the exporter and backend.
- Identify the requirements: **a component that supports storage**, a Collector distribution containing the extension, and a writable filesystem.
- Configure `file_storage` for an exporter with `sending_queue.storage` and enable the extension in `service.extensions`.
- Estimate queue capacity, outage tolerance duration, drain rate, disk space, and retries.
- Explain why a persistent queue improves recovery capability but does not guarantee exactly-once delivery or zero data loss.
- Distinguish exporter backlog from the `filelog` Receiver's offset checkpoint.
- Test restarts, disk full, queue full, backend outages, and monitor the Collector's internal telemetry.

## Context

This lesson belongs to the **Export Reliability** chapter in the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context; designing spans, propagation, sampling, semantic conventions, and exporting telemetry through the Collector to diagnose cross-service request flows.

A Spring Boot application may run normally while the telemetry storage backend experiences an outage. If the Collector only has an in-RAM sending queue, pending backlog can be lost when the process is killed or the pod is replaced. The `file_storage` extension allows **components that have integrated the Storage API** to persist state to the filesystem. A typical case is an exporter using a persistent sending queue: when the Collector restarts with the same storage, incomplete backlog can continue to be processed.

Simply declaring `file_storage` does not make every receiver, processor, and exporter automatically durable. A component must support the specific `storage` option, reference the exact extension ID, and have a filesystem that persists across restarts. Therefore, verify each component's actual support scope before relying on persistent queuing.

## 1. Potential Telemetry Loss Points

```mermaid
flowchart LR
    A[Java / Spring Boot SDK] -->|OTLP| B[Collector Receiver]
    B --> C[Processors]
    C --> D[Exporter sending queue]
    D --> E[Exporter workers + retry]
    E -->|Network| F[Backend]
    S[(Persistent volume)] <-->|Storage when supported| D
```

Each point in the pipeline has its own limits:

1. **Before the Collector:** the SDK may head-sample, drop when its buffer is full, or exit before flushing; a Collector disk queue cannot recreate data that never arrived.
2. **Receiver and processors:** the memory limiter or another processor may refuse/drop data; a queue on the exporter does not protect data dropped earlier.
3. **Waiting in the exporter:** an in-RAM queue is lost if the process dies; a persistent queue can read back written items if storage remains intact.
4. **In flight:** timeouts, backend errors, expired retries, or permanent errors can still cause items to be dropped.
5. **After sending:** the backend may have written the data while the ACK was lost; the exporter retries and creates duplicates.

Distinguish **Collector received successfully**, **exporter enqueued**, and **backend confirmed storage**. These are distinct milestones.

## 2. How Do Queues, Retries, and Checkpoints Differ?

| Mechanism | Where stored | Solves | Does not solve |
|---|---|---|---|
| `batch` processor | RAM | Groups multiple records into efficient batches | Not a durable queue |
| Sending queue without `storage` | RAM | Absorbs bursts and short-term errors | Does not preserve backlog if the process dies |
| `retry_on_failure` | Request resend logic | Tolerates transient network/backend errors | Full queue, permanent errors, expired retries |
| `sending_queue.storage` | Configured storage backend | Recovers items in the exporter queue after restart | Layers before the queue, disk failures, exactly-once |
| `filelog.storage` | Offsets and file identity | Resumes reading files after restart | Does not persist every LogRecord already in the pipeline |

An exporter usually needs **both a sending queue and retries**: the queue holds waiting items; retries handle failed send attempts. Enabling persistence on the queue adds recovery across restarts, but does not increase the backend's processing capacity.

### 2.1. A Persistent Queue Is Not an Independent Backup RAM Queue

Under the general `exporterhelper` mechanism, if `sending_queue.storage` points to a storage extension, the persistent queue uses that backend instead of a pure RAM queue. However, receivers, processors, workers, and in-flight requests still use memory. Do not omit `memory_limiter` just because the sending queue lives on disk.

### 2.2. The "When the Component Supports It" Condition

- Exporters integrating `exporterhelper` and supporting `sending_queue.storage` can use a persistent sending queue.
- Some exporters have custom configurations, disable queuing by default, or do not support storage: read the exact component/version documentation.
- The `filelog` receiver uses storage for checkpoints, which differs from an exporter queue.
- `tail_sampling` holds pending traces in memory via its own mechanism; an exporter queue does not automatically persist processor state.
- Custom components built by an organization must genuinely integrate the Storage API. You cannot add an arbitrary YAML key to gain durability.

## 3. Verifying Support Before Deployment

1. Identify whether you are running Collector Core, Contrib, Kubernetes, or a custom distribution.
2. Check that the binary/image includes the `file_storage` extension and the required exporter. Core or custom builds might omit this extension.
3. Verify the exporter exposes `sending_queue.storage` in the running version.
4. Check component IDs, `service.extensions`, and `service.pipelines`.
5. Prepare a writable disk/volume that persists across restarts; verify user/group ownership and disk quotas.
6. Define outage targets, retry policies, and acceptable duplicate/loss limits.

Command to validate configuration when the executable supports it:

```bash
otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml
```

Commands, exporter names, and configuration schemas can change between versions; test with the actual release binary. Valid YAML syntax alone does not prove the extension exists in the distribution.

## 4. Complete Example: OTLP Exporter and Persistent Queue

```yaml
extensions:
  file_storage/export_queue:
    directory: /var/lib/otelcol/export-queue
    create_directory: true
    timeout: 10s

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 400
    spike_limit_mib: 100

exporters:
  otlp_grpc/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false
    timeout: 10s
    sending_queue:
      enabled: true
      storage: file_storage/export_queue
      sizer: requests
      queue_size: 20000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 30m

service:
  extensions: [file_storage/export_queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [otlp_grpc/backend]
```

This is an illustrative configuration for a traces pipeline. Replicate it to metrics/logs only after verifying the exporter supports those signals; some earlier Collector versions use the name `otlp` instead of `otlp_grpc`. The backend endpoint is only an example; production needs a real hostname and proper CA/mTLS. The directory must reside on a writable persistent volume.

### 4.1. Three Links That Must Match Exactly

| Configuration location | Value | Effect |
|---|---|---|
| `extensions` | `file_storage/export_queue` | Declares the storage instance |
| `exporters.otlp_grpc/backend.sending_queue.storage` | `file_storage/export_queue` | Instructs the exporter queue to use the storage |
| `service.extensions` | `[file_storage/export_queue]` | Enables the extension in the Collector |

Declaring the extension without referencing it from an exporter will not create a persistent queue. Pointing the exporter to `file_storage` when the actual ID is `file_storage/export_queue` is also wrong. Components must appear in a pipeline to receive and send telemetry.

### 4.2. Why Does `memory_limiter` Still Sit Before the Exporter?

A persistent queue does not protect the RAM of receivers, processors, batchers, or exporter workers. `memory_limiter` bounds memory pressure before the pipeline processes data. When the pipeline returns errors or refuses data, the SDK/upstream may retry if configured and supported by its implementation; that does not guarantee all data will be resent.

### 4.3. Retries and Timeouts

- `timeout` limits the duration of a single send attempt to the backend.
- `initial_interval` and `max_interval` tune backoff.
- `max_elapsed_time` limits total retry duration for an item/request; per exporterhelper, a value of `0` may request unlimited retries. This does not overcome permanent errors, a full queue, or disk failures.

If the backend is disconnected for 45 minutes while retries only allow 10 minutes, items can be dropped even though the queue sits on disk. Choose the retry window together with queue capacity to cover the target outage duration.

## 5. Lifecycle of Data in a Persistent Queue

```mermaid
flowchart TD
    A[Exporter receives request] --> B{Can queue and storage accept?}
    B -->|No| C[Enqueue failure / backpressure]
    B -->|Yes| D[Write item to persistent queue]
    D --> E[Worker pulls item to export]
    E --> F{Send result}
    F -->|Success| G[Delete confirmed item]
    F -->|Transient error| H[Retry with backoff within limits]
    H --> E
    F -->|Permanent error or retry expired| I[Cannot deliver successfully]
    D --> J[Collector restart]
    J --> K[Open same volume and component ID]
    K --> E
```

On the normal path, an item is added to the persistent queue before sending. After the backend confirms success, the queue removes the completed item. If the Collector dies mid-way, items still on disk can be reprocessed after restart.

**Exactly-once is not guaranteed.** For example, the backend saved the span but the acknowledgement response was lost; the exporter treats the send as failed and retries, so the backend may receive two records. Conversely, a full disk, write failure, or expired retry causes data loss. Consumers/backends must understand duplicate possibilities and RPO limits.

### 5.1. When the Queue Runs Out of Space

With `block_on_overflow: false` (often the exporterhelper default), enqueueing can reject immediately when `queue_size` is reached. If `block_on_overflow: true` is enabled on a supporting exporter/version, the request may wait until space opens in the queue; upstream experiences backpressure and may still time out. A full queue cannot be rescued by retries because the data has not entered the queue.

### 5.2. Failures That Can Occur Outside Queue Scope

- Head sampling already dropped the span.
- A processor filtered or refused data before the exporter.
- The backend returned a permanent error that is not retried.
- The storage DB failed to open or suffered I/O errors.
- The PVC/volume was deleted when the pod was replaced.
- A changed component ID prevented old state from being found properly.

## 6. `file_storage` Options

`file_storage` is currently commonly backed by bbolt; implementation details can vary by release. Options to know:

| Option | Role | Considerations |
|---|---|---|
| `directory` | Where the database is stored | Must exist or be creatable, on the right volume with write permissions |
| `create_directory` | Auto-create path on supporting versions | Parent directory still needs create permissions |
| `timeout` | Wait limit for file lock | Lock contention usually signals improper shared storage |
| `fsync` | Sync writes per extension mechanism | Improves durability against host/disk crashes but increases I/O latency |
| `max_size` | Limit **per database file** in bytes | Does not equal total volume size or queue capacity |
| `compaction.on_start` | Compact on startup | Can increase startup time and temporary disk demand |
| `compaction.on_rebound` | Reclaim space after DB grows sharply then shrinks | Depends on thresholds, version, and I/O |
| `recreate` | Handle some DB corruption cases by creating a new DB | Can lose old backlog and produce duplicates |

### 6.1. `fsync` Differs from Merely Writing to the Filesystem

A persistent queue on disk does not mean every write is durable against power loss. `fsync` can increase the likelihood that data is synced at the cost of I/O overhead. Process `SIGKILL`, kernel crashes, power outages, and losing the entire volume are distinct failure modes; test against real RPO requirements.

### 6.2. Why Doesn't the Database Shrink After the Backlog Drains?

The database can retain allocated file regions for future writes even after items are deleted. Compaction can reclaim space under suitable conditions. Never delete storage files directly just because the filesystem shows high disk usage without confirming the queue has drained and accepting state loss.

### 6.3. Do Not Let Multiple Replicas Write to Shared Storage

The storage extension stores state by component identity. Never point two Collector instances to write into the same bbolt database directory unless a sharing mechanism is proven and supported. When upgrading, keep exporter IDs and storage paths stable; changing `otlp_grpc/backend` to another ID can prevent the old queue from opening as expected.

## 7. Calculating Queue and Disk Capacity

Backlog to hold when the backend accepts nothing:

```text
backlog_requests ≈ requests_per_second × outage_seconds
disk_payload ≈ backlog_requests × average_serialized_request_bytes
```

Units of `sending_queue`:

- `sizer: requests`: `queue_size` is the number of requests/batches, **not spans or MiB**.
- `sizer: items`: counts spans, metric data points, or log records.
- `sizer: bytes`: based on serialized data size, costing extra CPU to measure.
- `sending_queue.batch` and the batch processor can change requests/second; measure actual counts after batching.

Example: a system sends 60 requests/second to the exporter, averaging 96 KiB per request. The backend needs to tolerate a 15-minute outage:

```text
outage_seconds = 15 × 60 = 900
backlog_requests = 60 × 900 = 54.000
payload = 54.000 × 96 KiB ≈ 4,94 GiB
```

This is only the estimated payload size, excluding metadata, indexes, storage overhead, compaction, bursts, and request size distribution. Leave headroom and measure p95/p99. A queue of 20,000 requests in section 4 only covers roughly 333 seconds at 60 requests/second if nothing can be sent.

### 7.1. Drain Rate After Backend Recovery

If the exporter receives 60 new requests/second while the backend can only process 70 requests/second, the net drain is 10 requests/second. A backlog of 54,000 requests takes roughly 90 minutes to clear. Increasing `num_consumers` can help when the backend/network has capacity, but can also trigger 429 throttling errors. Monitor actual throughput rather than blindly adding workers.

### 7.2. Choosing Queue Size and Retry Window Together

A sufficiently large queue with too short a `max_elapsed_time` can still lose data. Infinite retries without enough disk will trigger enqueue failures. Set queue size, disk, retry duration, rate limiting, and backpressure policy as one unified parameter set.

## 8. Persisting Storage Across Restarts Across Environments

### 8.1. Linux Hosts and systemd

Choose a directory on a filesystem with appropriate durability, granting permissions only to the Collector service account:

```bash
sudo install -d -o otelcol -g otelcol -m 0750 /var/lib/otelcol/export-queue
```

In systemd, when using `ProtectSystem=strict` hardening, allow writes to the exact directory using `ReadWritePaths`. Verify mount options, disk quotas, free space, and backup/snapshot policies. Do not use temporary directories like `/tmp` for queues that must survive OS restarts or periodic cleanups.

### 8.2. Docker Compose: Named Volumes

Example of a Collector Contrib configured with a dedicated volume:

```yaml
services:
  collector:
    image: otel/opentelemetry-collector-contrib:<pinned-version>
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./collector.yaml:/etc/otelcol/config.yaml:ro
      - collector-queue:/var/lib/otelcol
    restart: unless-stopped

volumes:
  collector-queue:
```

Replace `<pinned-version>` with a concrete version. The `/var/lib/otelcol/export-queue` directory in the Collector config will be stored inside the named volume. Verify the process UID/GID has write permissions. `docker compose down` normally preserves named volumes; `docker compose down -v` or deleting the volume will lose the backlog. If Java apps in the same Docker network need to send to the Collector, configure the endpoint using the service DNS name instead of `localhost`.

### 8.3. Kubernetes: PVCs, Lifecycle, and Replicas

`emptyDir` can survive container restarts within the same Pod, but is deleted when the Pod disappears. To preserve the queue across pod recreation, use a PVC or storage with equivalent durability. Example Pod spec snippet:

```yaml
spec:
  containers:
    - name: collector
      image: otel/opentelemetry-collector-contrib:<pinned-version>
      args: ["--config=/etc/otelcol/config.yaml"]
      volumeMounts:
        - name: queue-data
          mountPath: /var/lib/otelcol
  volumes:
    - name: queue-data
      persistentVolumeClaim:
        claimName: collector-queue-pvc
```

This is an illustrative manifest snippet, not a full Deployment/StatefulSet. The PVC must exist with an appropriate storage class and write permissions; the YAML config mount must also be added. With multiple replicas, each Collector needs its own state/volume, typically using a StatefulSet with volume claim templates or an equivalent storage strategy. A single shared PVC written by multiple Collectors does not create a distributed queue.

When Kubernetes reschedules a Pod onto another node, the PVC must be re-attachable. With node-local storage, a new Pod on another node may not reach the old backlog. If data HA is required, consider a dedicated external queue mechanism and appropriate storage replication.

### 8.4. Securing Data on Disk

A persistent queue can contain `LogRecord` bodies, span attributes, or business context data. You should:

- Enforce least-privilege read/write permissions and encryption at rest where appropriate.
- Define backup/snapshot, retention, volume deletion, and sensitive-data handling policies.
- Avoid placing tokens, passwords, or unnecessary personal data in telemetry in the first place.
- Control access to backups, volume snapshots, and database debugging tools.
- Keep the queue isolated from data directories shared among untrusted tenants.

## 9. Same Storage Extension, Different Purposes

### 9.1. Exporter Backlog

```yaml
exporters:
  otlp_grpc/backend:
    endpoint: telemetry-backend.example:4317
    sending_queue:
      enabled: true
      storage: file_storage/export_queue
```

`storage` on the exporter stores requests waiting to be exported and supports recovery after restarts when the exporter integrates it. This is the primary focus of this lesson.

### 9.2. Filelog Receiver Checkpoint

```yaml
receivers:
  filelog/orders:
    include: [/var/log/orders/*.log]
    start_at: beginning
    storage: file_storage/file_offsets
```

`filelog` uses storage for file identity, fingerprints, and read positions (offsets), allowing it to resume reading after restarts. It **does not persist a copy of every LogRecord that has left the file receiver**. When the receiver uses `start_at: end` and loses its checkpoint, logs generated while the Collector was stopped may be skipped; with `beginning`, it may re-read from the start and create duplicates. Check rotation/truncation handling and the receiver's own `retry_on_failure` support.

### 9.3. Two Separate Storage Instances

```yaml
extensions:
  file_storage/file_offsets:
    directory: /var/lib/otelcol/file-offsets
    create_directory: true
  file_storage/export_queue:
    directory: /var/lib/otelcol/export-queue
    create_directory: true

service:
  extensions: [file_storage/file_offsets, file_storage/export_queue]
```

Two extensions with separate directories isolate permissions, disk usage, checkpoints, and exporter backlog. In a full configuration, the receiver needs `storage: file_storage/file_offsets` and the exporter needs `sending_queue.storage: file_storage/export_queue`. Each extension instance must also be enabled in `service.extensions`.

### 9.4. States That Are Not Automatically Persisted

- Data inside the `batch` processor before reaching the sending queue.
- Pending traces in `tail_sampling` if the processor lacks a verified storage integration.
- Caches or aggregations in other processors without the Storage API.
- Telemetry already sampled or dropped by the SDK/agent before export.

Do not describe `file_storage` as "persisting the entire Collector state." Each component must support and configure it individually.

## 10. Incident Recovery and Data Limits

### 10.1. Restarting with the Same Volume, Path, and Component ID

If the process restarts on the same intact storage, with the same component ID and compatible configuration, the exporter can reopen queued records and continue sending. Renaming `otlp_grpc/backend` to another ID, moving the path, or attaching a new PVC can prevent old state from being accessed as intended.

When upgrading the Collector version, check the storage extension's data format and backward-compatibility if a backlog exists; do not assume every upgrade is fully compatible. A canary with a small backlog helps catch issues before a broad rollout.

### 10.2. Failure Modes

| Scenario | What a persistent queue can help with | What can still be lost |
|---|---|---|
| Normal restart, volume preserved | Continues exporting incomplete backlog | Un-enqueued data, requests whose retries expired |
| Process killed | Recovers items written durably enough | Payloads in RAM/processors, unsynced writes |
| Pod replaced, same PVC | Can reopen storage | Backlog on `emptyDir` or deleted volumes |
| Disk full or I/O error | Cannot enqueue new requests | Data refused/dropped if upstream does not retry |
| Database corrupted | May require intervention or recovery | Queue contents, duplicates from replay |
| Backend ACK lost | Retries item still on queue | Backend may receive duplicate records |

Some versions of `file_storage` offer `recreate` to rename a corrupted DB and create a new file on supported errors. This keeps the Collector running, **not recover data from a corrupted DB**. Only enable it when you understand the RPO and backlog recovery path.

### 10.3. Authentication Context on Replay

`exporterhelper` documentation notes that persistent queues can retain request context, but context from authentication extensions is not persisted the same way. If export relies on per-request or tenant auth metadata, verify credential provisioning on the outbound hop; do not rely on auth context lost after writing to disk.

### 10.4. When a Dedicated Message Broker Is Needed

If the system requires retaining data for hours/days, surviving loss of an entire node/disk, large-scale replays, or centralized topic processing, Kafka or another message broker can sit between two Collector tiers. That is a separate component with its own retention, replication, and operations. A local storage extension helps with short/medium outages and restarts on the same volume, but does not replace all HA capabilities of a dedicated broker.

## 11. Monitoring the Persistent Queue

Monitor export path health across both the Collector and the storage system:

| Signal | Meaning | Action |
|---|---|---|
| `otelcol_exporter_queue_size` | Units currently in the queue per `sizer` | Continuous growth indicates slow backend or outage |
| `otelcol_exporter_queue_capacity` | Configured capacity | Alert before the queue fills |
| `otelcol_exporter_enqueue_failed_*` | Unable to add data to queue | Check disk, `queue_size`, block/timeout, I/O |
| `otelcol_exporter_send_failed_spans` and metrics/logs equivalents | Failed downstream sends/items | Check responses, TLS, auth, throttling, retries |
| `otelcol_exporter_sent_spans` and equivalents | Successfully sent data | Check drain rate and post-outage recovery |
| Disk space, inodes, I/O errors, volume attach | Ability to keep accepting data | Prevent disk full, filesystem failures |
| Collector restart/OOM/recovery logs | Lifecycle events | Compare queue before/after restart |

Exact metric names, labels, units, and stability depend on the Collector internal telemetry version. When running multiple exporters, filter by exporter ID and signal. `queue_size` is not automatically span count if `sizer: requests`.

Operational alerts can include sustained queue utilization above 70–80%, high backlog age, low free disk space, non-zero `enqueue_failed_*`, rising send failures, or a queue not draining even after backend recovery. Separately monitor the memory limiter and SDK export errors to catch drops before the queue.

## 12. Fault Injection Testing

Test using the exact binary/image, exporter configuration, and storage mount planned for release. Generate data with searchable markers rather than checking only health endpoints.

### 12.1. Backend Outage

1. Send test telemetry with a fixed service name and marker from Java/Spring Boot.
2. Disconnect the backend or use a test endpoint returning transient errors.
3. Continue emitting an amount within calculated capacity.
4. Confirm the queue grows and storage holds data.
5. Restore the backend, and observe retries and draining.
6. Query the backend by marker, recording missing/duplicate items (accounting for sampling).

A file existing on disk does not prove data was delivered after the outage.

### 12.2. Collector Restart

1. Make the backend unavailable, build up a backlog, and measure queue size.
2. Restart the Collector while **preserving volume, directory, extension ID, and exporter ID**.
3. Read startup logs and verify the storage database opens cleanly.
4. Restore the backend and confirm the pre-restart backlog is sent.
5. Repeat with an abrupt process kill in a test environment to contrast with graceful shutdown.

### 12.3. Disk Full and Queue Full

In an isolated environment, cap disk or queue capacity, increase send rate, and make the backend unavailable. Inspect `enqueue_failed_*`, receiver responses, SDK retries, and `block_on_overflow` behavior if supported. Restore disk space and check whether remaining backlog still exports. **Never run disk-exhaustion fault injection on a production Collector.**

### 12.4. Rolling Upgrade and Pod Replacement

Build a queue backlog in canary, update the Collector version or replace the Pod per your real topology. Verify the PVC reattaches to the proper instance and storage data is compatible. If using `emptyDir`, explicitly note that backlog is lost when the Pod is deleted. Test the rollback path if an upgrade changes storage format.

### 12.5. Required Assertions

- Receiver returns proper errors when the queue is full rather than reporting false success.
- Backlog grows when the backend is unavailable and shrinks upon recovery.
- Queued items survive restart and continue processing on the same volume.
- Lost/duplicate counts remain within acceptable limits, accounting for retries and sampling.
- Storage corruption/lock/disk errors are surfaced via logs and metrics.
- No sensitive data is exposed via permissions, backups, or debugging.

## 13. Troubleshooting

| Symptom | Possible causes | Action |
|---|---|---|
| `file_storage` not found | Distribution lacks extension or wrong name | Verify image/binary and version |
| `sending_queue.storage` reports unknown field | Exporter/version unsupported or schema changed | Read component docs and validate config |
| Queue lost after restart | Ephemeral volume, changed component ID/directory | Check mounts, extension ID, and exporter ID |
| Storage DB fails to open | Write permissions, directory, lock, or corruption | Check UID/GID, shared storage processes, and logs |
| Queue full despite free disk | `queue_size` or `sizer` hit limit | Inspect queue size/capacity and units |
| Disk does not shrink as queue drains | Database retains allocated space | Check compaction and version/thresholds |
| Data lost after long outage | `max_elapsed_time` expired or permanent error | Check retry policy and downstream responses |
| Data still lost despite queue | Dropped at SDK, processor, enqueue failure, or disk error | Observe every pipeline layer |
| Backend receives duplicates | Lost ACK, retry, or replay | Accept downstream deduplication/reconciliation |
| Collector OOM despite disk queue | Receivers/processors/workers still use RAM | Sizing, memory limiter, `num_consumers` |
| Queue does not shrink after backend recovery | Low drain rate, TLS/auth error, backend throttling | Check sent/failed, workers, and backend capacity |
| Filelog re-reads/misses logs after restart | Missing or lost receiver checkpoint | Configure dedicated `filelog.storage`; check offsets and rotation |
| Two replicas contend for storage lock | Unsupported shared DB/volume | Isolate volume and component state per replica |

## 14. Production Rollout Process

1. **Define the failure model:** backend outage, Collector crash, pod recreation, or disk loss.
2. **Identify what needs persistence:** exporter queue, receiver checkpoint, or another state.
3. **Verify component storage support:** inspect schema and extensions in the distribution/version.
4. **Prepare the volume:** durable filesystem, write permissions, encryption, backup/retention, and disk alerts.
5. **Declare the extension accurately:** identical ID in `extensions`, `sending_queue.storage`, and `service.extensions`.
6. **Calculate capacity:** requests/items/bytes, outage duration, payload size, and drain rate.
7. **Configure retries:** choose duration, backoff, timeout, and backpressure mechanism.
8. **Limit resources:** memory limiter, disk quota, and exporter workers.
9. **Validate with the real binary:** ensure config and component IDs are valid.
10. **Fault injection:** backend outage, restart, queue full, disk full, volume reuse, and upgrades.
11. **Continuous monitoring:** queue utilization, enqueue/send failures, disk usage, retries, and recovery.

## 15. Common Misconceptions

- **Having `file_storage` persists the entire Collector.** Only components that integrate and explicitly configure it use it.
- **Enabling the `batch` processor gives a disk queue.** Batching normally holds data temporarily in memory.
- **Enabling `sending_queue` is automatically durable.** Without `storage`, the queue typically lives in RAM.
- **Queue size 5000 means 5000 spans.** Check `sizer`: requests/items/bytes.
- **A large queue replaces retries.** Requests can still be dropped when retries expire or permanent errors occur.
- **Infinite retries mean zero data loss.** Storage can still fill up or fail; data can be dropped before the exporter.
- **`filelog.storage` stores all logs.** It tracks file offsets/checkpoints, not an exporter sending queue.
- **Persistent queues guarantee exactly-once.** Resending after a lost ACK can create duplicates.
- **A shared PVC turns the queue into a distributed queue.** Local storage does not automatically synchronize multiple Collector writers.
- **Enabling a disk queue also protects tail sampling state.** Processors require their own persistence mechanisms if available.
- **When the backend recovers, backlog instantly hits 0.** Draining depends on spare throughput above incoming traffic.

## 16. Self-Assessment Checklist

- [ ] I can distinguish an in-RAM queue, persistent queue, retries, and receiver checkpoints.
- [ ] I verified the exporter has `sending_queue.storage` and the distribution includes the storage extension.
- [ ] I declared the extension instance and `service.extensions` accurately.
- [ ] I understand `queue_size` and `sizer` in requests/items/bytes.
- [ ] I can calculate outage tolerance duration and disk budget.
- [ ] I configured retries and timeouts matching reliability goals.
- [ ] I use volumes that persist across restarts for the deployment topology.
- [ ] I keep receiver file offsets separate from exporter backlog.
- [ ] I understand limits around disk failures, DB corruption, and duplicates.
- [ ] I monitor queue utilization, enqueue failures, and send failures.
- [ ] I tested backend outages, Collector restarts, and recovery on existing storage.
- [ ] I keep exporter IDs/volumes stable during upgrades.

## Conclusion

`file_storage` is a useful building block for improving OpenTelemetry Collector reliability when an exporter or receiver **actually supports the Storage API**. For an exporter with `sending_queue.storage`, pending data can be stored on disk and resumed after restarts if the volume, configuration, and component identity remain intact. This mechanism must work alongside retries, backpressure, sizing, monitoring, and filesystem protection. It cannot rescue telemetry already dropped at the SDK or processors, does not solve every disk failure, and does not guarantee exactly-once delivery. Realistic testing with outages, restarts, and full queues is required to validate the reliability of the Java/Spring Boot → Collector → backend pipeline.

## References

- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Exporter Helper](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/exporterhelper)
- [OpenTelemetry Collector Contrib — File Storage Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
- [OpenTelemetry Collector Contrib — File Log Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/filelogreceiver)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)