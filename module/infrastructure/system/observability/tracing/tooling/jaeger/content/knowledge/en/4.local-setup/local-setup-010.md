# Restarting and Observing the Difference Between Ephemeral Memory and Persistent Storage

A trace appearing in the Jaeger UI does not mean data will remain after Jaeger restarts. The outcome depends on the storage backend and where that backend writes data. With the default all-in-one configuration, Jaeger v2 keeps traces in RAM; when the process stops, data vanishes. When using Badger with its data directory placed on a persistent volume, traces can be queried again after the process or container is recreated.

This lab builds two local environments for comparison. The first uses the default memory storage. The second uses Badger with a Docker named volume. The same trace generator sends data before a restart; afterward, you check the Jaeger UI to confirm whether data survived or disappeared.

Scope within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module: Jaeger v2 is a distributed tracing backend that ingests traces via OpenTelemetry/OTLP, runs ingestion and processing pipelines, stores data, and serves queries. This exercise focuses on data lifecycle on a developer machine and is not a substitute for production storage, backup, or high-availability design.

## 1. Understanding Process Lifecycle vs. Data Lifecycle

Two lifecycles must be distinguished:

- **Process/container lifecycle:** Jaeger can stop, restart, or be recreated when images or configurations change.
- **Storage lifecycle:** data can reside in process RAM, in the container's writable filesystem layer, in a Docker volume, or in an external storage service.

If storage resides only in RAM, restarting the process loses traces. If storage writes to a filesystem outside the container lifecycle and that filesystem remains intact, a new process can read the existing data. Simply attaching a volume to a container does not guarantee persistence: Jaeger must be configured to write into the exact mounted path.

### 1.1. Memory Storage

Jaeger v2's default all-in-one configuration uses temporary in-memory storage. It is the fastest way to run Jaeger on a personal machine, but data is not persisted as durable storage.

| Event | Outcome with Memory Storage |
|---|---|
| Closing the Jaeger UI browser tab | Traces remain in RAM as long as the process runs |
| Restarting the process/container | Traces stored in RAM are lost |
| Removing and recreating the container | Old traces are gone |
| Rebooting the host or Docker Desktop | Traces in RAM are gone |
| Scaling replicas | Each process has separate memory; replicas do not share traces automatically |

The key observation is that closing the browser does not erase traces. Data disappears when the Jaeger process stops or its in-memory storage is reinitialized.

### 1.2. Badger Storage

Badger is an embedded key-value database storing data on the local filesystem. Jaeger v2 embeds Badger so it can be used without deploying a separate database. When Badger is configured in non-ephemeral mode and its data directory is retained, data survives process restarts.

Badger has important limitations:

- Suitable for single-node deployments; it does not scale horizontally by having multiple Jaeger nodes write to the same local Badger store.
- Jaeger v2 only supports using Badger directly in an all-in-one setup or via a remote storage component; you cannot split collector and query into two independent processes directly accessing the same Badger backend.
- Requires managing filesystem write permissions, disk capacity, TTL, backups, and recovery.

It is a practical choice for labs or small deployments needing traces to survive restarts. It does not replace distributed storage when HA or multi-node scaling is required. [Jaeger v2 Badger documentation](https://www.jaegertracing.io/docs/2.23/storage/badger/).

### 1.3. Volumes Determine Whether Data Survives Container Recreation

A Docker container has its own filesystem. Data written to the container writable layer can be lost when the container is removed and recreated. A Docker volume has a lifecycle independent of the container; a named volume persists after the container is removed unless explicitly deleted by the operator.

In this lesson, Badger directories inside the container are mounted to a named volume:

~~~text
Jaeger process
    |
    +-- Badger keys   -> /var/lib/jaeger/badger/keys
    |
    +-- Badger values -> /var/lib/jaeger/badger/values
                              |
                              v
                    Docker named volume
                              |
                              v
                   Host disk / Docker storage
~~~

Storage configuration and volume mounts must match. If Badger writes to `/tmp/jaeger` while the volume mounts at `/var/lib/jaeger`, data will not be stored in that volume.

## 2. Preparing the Lab Environment

Requirements:

- Docker Engine or Docker Desktop running.
- Docker Compose plugin.
- Network access to pull the Jaeger v2 image.
- Tool to send traces over OTLP. This lab uses **telemetrygen** from OpenTelemetry Collector Contrib.

Install telemetrygen with Go:

~~~bash
go install github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen@latest
~~~

Open a new terminal if Go's binary installation directory is not yet in PATH. Verify the tool works:

~~~bash
telemetrygen traces --help
~~~

`telemetrygen` creates synthetic traces and sends them over OTLP. Use OTLP/gRPC on port 4317 to avoid configuring an HTTP path. The **--service** flag sets the service name so traces are easy to find in the Jaeger UI. [telemetrygen guide](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen).

Examples below use the Jaeger v2.23.0 image for reproducible results. When switching versions, re-check storage configuration and bundled components in the image. [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/).

## 3. Experiment A: Confirming Memory Storage Loses Data After Restart

Start Jaeger all-in-one with the default configuration:

~~~bash
docker run -d --name jaeger-memory -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Wait for the container to start, then send a few traces:

~~~bash
telemetrygen traces --otlp-endpoint localhost:4317 --otlp-insecure --traces 3 --service jaeger-memory-restart-lab
~~~

Open **http://localhost:16686**. In the service list, select **jaeger-memory-restart-lab**, find the new traces, and open one to verify spans were stored in Jaeger. Record a Trace ID or send timestamp to compare after restart.

Check the running container:

~~~bash
docker ps --filter name=jaeger-memory
docker logs --tail 50 jaeger-memory
~~~

Restart the container:

~~~bash
docker restart jaeger-memory
~~~

Wait for Jaeger to become ready, reload the UI, and search for **jaeger-memory-restart-lab** over the appropriate time window. Traces sent before the restart will no longer be in memory storage. To confirm ingestion still works, send a fresh batch with `telemetrygen`; new traces will appear.

Expected results:

| Moment | Result |
|---|---|
| After initial trace send | Traces appear in the UI |
| Before restart | Recorded Trace ID can be found |
| After restart | Old traces are gone |
| After sending a new batch | New traces appear |

This outcome shows that the UI and receiver can operate normally while historical data is not retained. That is expected behavior for memory storage, not a query bug.

Clean up the test container before the next experiment:

~~~bash
docker rm -f jaeger-memory
~~~

## 4. Experiment B: Configuring Badger to Persist Traces on a Volume

In a new working directory, create two files: **jaeger.yaml** and **compose.yaml**. The Jaeger config instructs Badger to write into `/var/lib/jaeger/badger`; Compose mounts a named volume at that exact path.

### 4.1. Creating the Jaeger Configuration

Contents of **jaeger.yaml**:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        badger:
          directories:
            keys: /var/lib/jaeger/badger/keys
            values: /var/lib/jaeger/badger/values
          ephemeral: false
          ttl:
            spans: 168h

  jaeger_query:
    storage:
      traces: local
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Key parts:

- **jaeger_storage.backends.local.badger** declares a Badger backend named `local`.
- **directories.keys** and **directories.values** specify where index/keys and span values are stored.
- **ephemeral: false** tells Badger to use persistent filesystem storage instead of temporary storage.
- **ttl.spans: 168h** sets span time-to-live to seven days. Old traces can expire per TTL even while the volume stays intact.
- **jaeger_query.storage.traces: local** directs Query to read from the `local` backend.
- **jaeger_storage_exporter.trace_storage: local** directs the pipeline to write to the same backend.

This configuration is based on the Jaeger v2.23.0 Badger sample. Backend names in Query and exporter sections must match the name declared in `jaeger_storage`. [Jaeger v2.23.0 Badger sample configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-badger.yaml).

### 4.2. Creating Docker Compose with a Named Volume

Contents of **compose.yaml**:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/jaeger.yaml"]
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
    volumes:
      - ./jaeger.yaml:/etc/jaeger/jaeger.yaml:ro
      - jaeger-data:/var/lib/jaeger
    restart: unless-stopped

volumes:
  jaeger-data:
~~~

The first mount puts the configuration into the container as read-only. The second mount attaches the `jaeger-data` named volume to the Badger data directory. Containers can be recreated while the volume persists.

Start the service:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail 100 jaeger
~~~

Inspect logs to confirm Jaeger loaded the configuration, initialized Badger, and opened receivers. If the container exits immediately, check YAML syntax, component names, paths, and volume write permissions.

### 4.3. Sending Traces and Confirming Before Restart

Send traces with a distinct service name to separate experiments:

~~~bash
telemetrygen traces --otlp-endpoint localhost:4317 --otlp-insecure --traces 5 --service jaeger-badger-restart-lab
~~~

Open **http://localhost:16686**, select **jaeger-badger-restart-lab**, and open a trace. Record the Trace ID and send timestamp. Wait for the exporter to finish and confirm the trace appears in the UI before restarting.

Inspect containers and volumes:

~~~bash
docker compose ps
docker volume ls
~~~

Actual volume names are usually prefixed by Compose with the project name. You do not need to know Docker Desktop's physical path to confirm the volume is declared and attached to the service; inspect mount details via Docker Desktop or `docker inspect`.

### 4.4. Restarting the Process and Re-Checking Traces

Restart the service:

~~~bash
docker compose restart jaeger
docker compose logs --tail 100 jaeger
~~~

Wait for endpoints to become ready, then reopen the Jaeger UI. Search for **jaeger-badger-restart-lab** and the recorded Trace ID. Traces should still be present if data was written cleanly, Badger reopened the same directory, and the volume was not deleted.

Continue testing by removing and recreating the container while keeping the volume:

~~~bash
docker compose down
docker compose up -d
~~~

`docker compose down` deletes the project's containers and network while preserving named volumes. Once the service starts again, older traces remain queryable from Badger on that volume.

| Action | Default Memory | Badger + Named Volume |
|---|---|---|
| Send traces and open UI | Traces appear | Traces appear |
| Restart container | Old traces lost | Old traces remain |
| Remove and recreate container | Old traces lost | Old traces remain if volume is kept |
| Delete volume | Not applicable to RAM | Badger data deleted |
| TTL expiration | Memory evicted per storage limit | Spans can expire per TTL |

## 5. Testing Volume Deletion and Understanding Persistence Limits

After confirming traces survive restarts, test volume deletion to observe storage boundaries. **The following command deletes the Compose project's volume data:**

~~~bash
docker compose down -v
~~~

When starting again:

~~~bash
docker compose up -d
~~~

Jaeger initializes a fresh Badger store, so old traces are gone. This is an intentional data-reset operation; never use this command when traces must be retained.

A named volume lets data outlive containers, but does not automatically create backups. If the volume is deleted, Docker's data root is corrupted, or the host disk fails, data can still be lost. For critical data, establish backup/restore procedures and appropriate high-availability storage. Badger is single-node local storage, not a distributed store.

### 5.1. Distinguishing Restart, Recreate, and Volume Deletion

| Action | Container | Named Volume | Traces in Badger |
|---|---|---|---|
| **docker compose restart** | Restarts existing container | Unchanged | Preserved |
| **docker compose down** then **up -d** | Deletes and recreates container | Unchanged | Preserved |
| **docker compose down -v** | Deletes container | Deletes project volume | Lost |
| Delete volume via Docker CLI | Does not necessarily remove container immediately | Deletes volume | Lost or Jaeger fails to reopen store |
| Filesystem/host disk loss | Container may be lost | Volume may be lost | May be lost |

With memory storage, every newly created process starts with an empty memory region. With Badger, recreating the process preserves data as long as the new process reads the same directory and data has not exceeded TTL.

## 6. Checking Configuration and Data When Results Differ from Expectations

If traces still vanish when using Badger, trace systematically from configuration down to the filesystem:

| Symptom | Common Cause | Check and Resolution |
|---|---|---|
| Jaeger fails to start | Malformed YAML or component absent from image | Check **docker compose logs jaeger**, compare with sample config for the same version |
| Badger write error reported | Container lacks write permission on directory | Check image user/UID and permissions on volume or bind mount |
| UI loads yet no traces appear | SDK not sending, wrong endpoint, or sampler dropping spans | Check `telemetrygen`, port 4317, logs, and traces pipeline |
| Traces exist before restart but vanish after recreate | Badger writes outside the mounted volume path | Compare `directories.keys`, `directories.values` against mount path |
| Traces vanish after down then up | Volume removed or Compose project name changed volume name | Check `docker volume ls`, project name, and commands executed |
| Traces disappear after a few days | Spans reached TTL | Check `ttl.spans` and send timestamps |
| Jaeger opens a fresh store or lock error | Multiple processes opening same Badger store or data corruption | Allow only one owner per Badger directory; stop extra processes and inspect filesystem |
| New traces appear yet older ones missing | Querying wrong time range or service | Widen time range, search by Trace ID, and verify service name |

### 6.1. Filesystem Permissions

Badger needs read/write permissions on both the `keys` and `values` directories. When running a container as a non-root user, a volume may be created with incompatible ownership. The usual symptom is a permission denied error when Jaeger initializes or writes data.

How to resolve:

1. Read logs to identify the denied path.
2. Determine the UID/GID the image runs under.
3. Grant ownership or minimal write permissions on the specific volume directory.
4. Restart and send a new trace to verify.

Avoid fixing this by granting broad write access to all users. When using bind mounts on Windows, check folder sharing settings in Docker Desktop; with named volumes, check ownership and permissions inside the volume for the container user. [Troubleshooting Badger permissions](https://www.jaegertracing.io/docs/2.23/storage/badger/).

### 6.2. Ensuring Traces Are Written Before Restart

A trace-generation command exiting is not proof the backend has flushed data to disk. In this lab, wait until exporter logs show no errors, confirm the trace appears in the UI, and record the Trace ID before restarting.

When production systems need strict guarantees on when a span is considered persisted, read Jaeger v2's Data Durability docs and configure storage exporter queuing/acknowledgement appropriately. For example, a queue might acknowledge as soon as a span is enqueued; waiting on storage write completion has different semantics. Do not infer durability solely because an OTLP client received an HTTP/gRPC response. [Jaeger v2 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/).

## 7. TTL, Retention, and Backups

Data residing on a volume is not retained indefinitely. TTL governs how long spans are kept. In the lab configuration, **168h** equals seven days. Once TTL expires, spans can be purged from storage during data maintenance.

Distinguish these concepts:

- **Persistence:** data survives process/container restarts or recreation.
- **Retention/TTL:** how long the backend keeps data before expiration.
- **Backup:** an independent copy used to recover after volume or host loss.
- **High availability:** ability to keep serving when a node or component fails.

Badger provides local filesystem persistence, not built-in backups or HA. For multi-node deployments, high throughput, or strict recovery requirements, choose a Jaeger-supported distributed backend and design retention, backup, restore, and capacity monitoring. [Jaeger v2 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/).

## 8. Extended Exercises

After completing both experiments, try these additional exercises:

1. Lower TTL from seven days to one hour, send new traces, and observe how TTL affects queryability after the retention window.
2. Replace the named volume with a bind mount to a specific host directory, then verify whether data survives container recreation.
3. Create two Compose projects with two separate volumes to demonstrate two independent Badger stores.
4. Change the volume name or mount directory while keeping Jaeger's config unchanged; observe why the process opens a new empty store.
5. Create a backup copy while Jaeger is stopped, seed a new volume from the backup, and confirm traces are queryable after recovery.
6. Compare single-node Badger behavior with a distributed backend when multiple collector/query replicas are needed.

For the backup exercise, stop Jaeger before copying the Badger directory to avoid copying files mid-write. In real systems, use backend-supported snapshot or backup procedures and test restores periodically.

## 9. Completion Checklist

- [ ] Ran Jaeger v2 all-in-one with default memory storage.
- [ ] Sent OTLP traces and located them in the Jaeger UI.
- [ ] Restarted Jaeger and confirmed old in-memory traces disappeared.
- [ ] Configured Badger with **ephemeral: false**.
- [ ] Mounted the Badger directory to a Docker named volume.
- [ ] Sent new traces and recorded a Trace ID prior to restart.
- [ ] Restarted the container and confirmed Badger traces persisted.
- [ ] Recreated the container with **docker compose down** then **up -d** and confirmed the volume retained data.
- [ ] Understood that **docker compose down -v** deletes the volume and its data.
- [ ] Checked TTL, filesystem permissions, and Badger's single-node limitations.
- [ ] Distinguished persistence, retention, backup, and high availability.

## References

- [Jaeger v2 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 — Badger Storage](https://www.jaegertracing.io/docs/2.23/storage/badger/)
- [Jaeger v2 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23.0 — Sample Badger configuration](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-badger.yaml)
- [OpenTelemetry Collector Contrib — telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen)
- [Jaeger v2 — Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
