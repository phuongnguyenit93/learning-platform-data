# Process Termination, Graceful Shutdown, and Data Remaining in Buffers

Jaeger v2 and OpenTelemetry components typically process traces as a continuous stream: applications create spans, SDKs batch them, Collectors receive OTLP, processors may further buffer data, and exporters send to storage or Kafka. When a process stops, data can reside in multiple locations. If the process is killed abruptly, in-RAM buffers can be lost before being written to a durable tier. With a controlled shutdown, components get an opportunity to stop accepting new work, finish or flush pending data, and close connections.

Graceful shutdown does not mean every span is guaranteed to be saved. The degree of assurance depends on shutdown ordering, timeouts, queues, persistent storage, exporter responses, and how the next tier acknowledges data. You must design and test end-to-end across the pipeline to know which data flushes, which remains buffered, and which can be lost.

## 1. Where Can Trace Data Reside?

Before analyzing shutdown, map the buffers along the path:

~~~text
Application
  |
  +-- SDK BatchSpanProcessor (RAM)
  |
  v
OTLP exporter / in-flight request
  |
  v
Jaeger v2 / OpenTelemetry Collector
  |
  +-- receiver and in-flight processors
  +-- batch processor buffer (RAM)
  +-- exporter sending queue (RAM or persistent queue)
  |
  +----------------------+----------------------+
  |                                             |
  v                                             v
Kafka producer/broker                    Storage backend
  |                                             |
  v                                             v
Consumer lag / offset                    Written traces
~~~

These locations carry different semantics:

| Data location | Storage medium | What happens when the process stops? |
|---|---|---|
| SDK batch buffer | Typically RAM | Can be lost unless ForceFlush/Shutdown completes |
| In-flight OTLP request | Client, network, and server memory | Can time out or leave outcome unknown if connection breaks |
| Collector batch processor | RAM | Can flush on shutdown if supported by component and time allows |
| Exporter in-memory queue | RAM | Lost on abrupt process/node stop |
| Persistent exporter queue | Disk/volume per implementation | Can survive restarts if volume and queue format stay intact |
| Broker-acknowledged Kafka record | Broker storage | Can be re-read by consumers within retention |
| Record currently processed by consumer | Consumer RAM | Can be replayed depending on offset commit timing |
| Write-acknowledged storage backend | Backend storage | Retained per backend durability and retention |

Never equate "sent", "received", "enqueued", "broker-acknowledged", "written to storage", and "queryable". Each milestone represents a distinct progression stage.

## 2. How Graceful Shutdown Differs from Abrupt Termination

Graceful shutdown is the process where a process receives a stop signal and executes teardown steps in order. A process can stop accepting new requests, let in-flight requests finish, flush batches, drain queues within a timeout, close exporters, and exit.

Abrupt termination happens when a process has no opportunity to finish those steps, for example:

- Killed by `SIGKILL`.
- Terminated by the OOM killer.
- Machine or node power failure.
- Container runtime or host crash.
- Pod force-deleted or node lost.
- Process terminated before lifecycle handlers finish.

`SIGTERM` is typically the signal requesting graceful shutdown on Linux, yet receiving `SIGTERM` does not automatically guarantee the application flushed its data. The program must register a shutdown handler, have enough execution time, and use components that properly implement flush/shutdown. `SIGKILL` cannot be caught to run cleanup handlers.

| Scenario | Opportunity to flush? | Primary risk |
|---|---|---|
| Graceful shutdown completes | Yes, per component capability | Timeouts or lingering exporter errors |
| Graceful shutdown hits deadline | Partial only | Buffers/queues not fully drained |
| `SIGTERM` without proper handler | Not guaranteed | Process exits with data still in RAM |
| `SIGKILL` or OOM kill | No | In-memory buffers lost |
| Node/power failure | No | RAM lost and potentially unpersisted local data |
| Restart after persistent queue flushed | Queue recoverable | Depends on volume, fsync, and queue compatibility |

## 3. Shutdown Ordering in a Tracing Pipeline

Teardown order must preserve the ability to push data from upstream to downstream. A general sequence:

1. Stop accepting new traffic or remove the instance from load balancers/readiness.
2. Wait for in-flight requests to finish within a bounded drain window.
3. Application invokes `ForceFlush` or `Shutdown` on the tracing SDK per language API.
4. Collector stops accepting new telemetry.
5. Collector flushes processors/batches and drains exporter queues as supported by components.
6. Exporters complete in-flight sends or persist pending items to a persistent queue if supported.
7. Close connections and exit the process.

In multi-tier systems, stop upstream first and downstream last. Stopping storage or Kafka before the Collector drains its queue leaves the Collector unable to export pending data. Stopping the Collector before applications flush their SDKs leaves application batches with no destination.

Exact ordering depends on deployment architecture. Keep Kafka and storage running throughout draining, and keep OTLP receivers open for shutting-down applications. Never apply a single fixed order to every architecture without identifying which components are still emitting data.

## 4. Flushing in the OpenTelemetry SDK

Many SDKs use `BatchSpanProcessor` to group spans and export in batches or periodically. If the application exits before batches export, buffered spans can be lost. The `ForceFlush` API asks processors/exporters to push received data to the next layer; `Shutdown` typically performs cleanup and may include flushing per SDK semantics.

Applications should:

- Invoke the proper SDK shutdown API on application stop.
- Set timeouts appropriate for pending span counts and Collector latency.
- Ensure shutdown runs before closing network clients or event loops needed by the exporter.
- Avoid exiting the process immediately after starting an asynchronous flush.
- Log flush/shutdown outcomes and timeouts.

Java example with OpenTelemetry SDK:

~~~java
import io.opentelemetry.sdk.OpenTelemetrySdk;
import java.time.Duration;

public final class TelemetryLifecycle {
  private final OpenTelemetrySdk openTelemetry;

  public TelemetryLifecycle(OpenTelemetrySdk openTelemetry) {
    this.openTelemetry = openTelemetry;
  }

  public void stopTelemetry() {
    openTelemetry.getSdkTracerProvider()
        .forceFlush()
        .join(Duration.ofSeconds(10));
    openTelemetry.close();
  }
}
~~~

This illustrates lifecycle API usage; handling outcomes, timeouts, and closing the SDK must match your OpenTelemetry Java SDK version. In real applications, place the call inside the framework's lifecycle hook and ensure errors/timeouts are logged. If the framework already manages SDK shutdown, avoid duplicate cleanup calls that could race.

`ForceFlush` only asks the SDK to push buffered data to the exporter. It does not prove Jaeger storage wrote durably if the exporter merely enqueues or the Collector acknowledges before storage writes.

## 5. Jaeger v2 and OpenTelemetry Collector Shutdown

Jaeger v2 builds on the OpenTelemetry Collector's component/pipeline architecture. When the process receives a termination signal, the host invokes shutdown across components according to the lifecycle implemented by the distribution and component framework. Some processors/exporters support flushing or draining; some buffers exist only in RAM.

Before deploying, verify:

- How your exact Jaeger v2 image/tag handles `SIGTERM`.
- When the receiver stops accepting requests.
- Whether the batch processor flushes remaining spans on shutdown.
- Whether exporters wait for in-flight requests or drain queues.
- Whether sending queues are in-memory or persistent.
- Whether persistent storage extensions close cleanly and retain data across restarts.
- Total shutdown timeout and per-component timeouts.
- Which logs/metrics indicate clean shutdown completion vs. unexported data remaining.

Do not infer Jaeger v2 behavior solely from configs of a different Collector version. Check docs and packaged component/source versions in your deployed image. If running a custom distribution, verify lifecycle behavior for that specific build.

### Batch Processor

The batch processor holds spans in memory until reaching batch size or timeout. On shutdown, the component may attempt to flush the final batch. If shutdown time is shorter than what the exporter needs, or downstream is unavailable, batches may fail to send.

### Exporter Queue

The exporter queue decouples request acceptance from sending. With an in-memory queue, process crashes can lose all unexported items. With a persistent queue, data can survive restarts if the queue flushed to the volume and components can reopen the same queue state.

### Memory Limiter

The memory limiter can reject data when crossing thresholds to protect the process. If shutdown occurs during memory pressure, some spans may already have been refused before draining began. Flushing cannot recover spans that were already refused or dropped.

## 6. Shutdown Timeouts and Drain Duration

Drain time must be long enough to finish in-flight requests, flush batches, and process queues within practical bounds. If set too short, orchestration systems may kill the process before cleanup completes. If set too long, rollouts and failovers can be delayed.

Initial drain time can be estimated as:

\[
\text{Drain time} \approx
\frac{\text{pending bytes}}{\text{effective export bytes/sec}}
+ \text{flush overhead}
+ \text{retry allowance}
\]

This is only an estimate. Actual throughput varies with backend latency, compression, batch size, network, and concurrency. Use measurements taken during peak load or slow-backend conditions to pick timeouts.

Timeouts that must align:

- Application shutdown timeout.
- SDK ForceFlush/Shutdown timeout.
- HTTP/gRPC exporter request timeout.
- Collector shutdown timeout.
- Exporter retry budget and queue drain behavior.
- Kubernetes `terminationGracePeriodSeconds` or systemd stop timeout.
- Rollout manager deadlines.

Outer-layer timeouts must leave enough time for inner layers to finish. If Kubernetes allows only 30 seconds while the Collector can drain for up to 60 seconds, the Collector will be killed before its internal timeout expires.

## 7. Kubernetes: SIGTERM and terminationGracePeriodSeconds

When Kubernetes terminates a Pod, kubelet normally sends `SIGTERM` to container processes and waits `terminationGracePeriodSeconds`. If processes have not exited when the grace period expires, kubelet can send `SIGKILL`. The default is typically 30 seconds if unspecified on the Pod; configure it explicitly for your workload.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-v2
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-v2
  template:
    metadata:
      labels:
        app: jaeger-v2
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
~~~

This illustrates grace period configuration, not a complete production manifest. Pin image tags to tested versions; align image names and ports with your distribution. If a container runs multiple processes, verify PID 1 and how signals propagate to the Jaeger process. Entrypoints or shell wrappers that fail to forward `SIGTERM` can prevent handlers from running properly.

### Readiness and Stopping Incoming Traffic

Readiness probes should remove an instance from Service endpoints once draining begins, shifting new traffic to healthy replicas. However, readiness turning false does not automatically wait for in-flight requests to finish. Applications or proxies must support bounded connection draining.

A `preStop` hook can signal an application to start draining before kubelet sends `SIGTERM`, though hooks consume the same termination grace period. Never add arbitrary long sleeps; budget hook duration within the shutdown allowance.

### Rolling Updates

For multi-replica Deployments:

- Maintain enough ready replicas while one pod drains.
- Configure readiness and appropriate `maxUnavailable`/`maxSurge`.
- Check `PodDisruptionBudget` for voluntary disruptions.
- Monitor exporter queues and ingestion rates during rollouts.
- Avoid scaling down many replicas simultaneously if each holds a large in-memory queue.
- Ensure Collectors/Jaeger do not lose ingestion endpoints before SDKs finish flushing.

## 8. Systemd and Process Managers

Outside Kubernetes, Jaeger/Collectors can run as services on VMs or bare metal. Systemd sends `SIGTERM` per stop configuration and waits a bounded period before force-killing. Check:

- Whether `ExecStart` invokes the process directly or via a shell wrapper.
- Whether `SIGTERM` forwards to the right process.
- Whether `TimeoutStopSec` allows adequate drain time.
- Whether `KillSignal` and `KillMode` match the process tree.
- Whether service restarts preserve persistent queue volumes.
- Whether shutdown logs confirm flush completion.

Example unit fragment:

~~~ini
[Service]
ExecStart=/usr/local/bin/jaeger --config=/etc/jaeger/config.yaml
KillSignal=SIGTERM
TimeoutStopSec=90s
Restart=on-failure
~~~

This is a structural example. Exact binary names, flags, and service settings depend on installation. Never adjust `TimeoutStopSec` without checking internal process timeouts; systemd can force-kill when its limit expires.

## 9. Kafka: Flushing Producers and Draining Consumers

When pipelines use Kafka, shutdown involves at least two roles:

**Producer:** before stopping, flush records remaining in producer buffers and await acknowledgements per configuration. Exiting before flushing can lose records not yet acknowledged by brokers.

**Consumer:** stop accepting new work, finish in-flight records, write cleanly to Jaeger storage, and then commit offsets per chosen semantics. Committing before storage writes risks losing records on crash. Committing after storage writes risks reprocessing if a crash occurs between the two steps.

A safe consumer sequence is typically:

1. Stop taking new assignments or initiate shutdown via the consumer API.
2. Finish or cleanly cancel in-flight work.
3. Write span batches to storage and wait for outcomes.
4. Commit offsets after the defined processing milestone.
5. Leave the consumer group and close connections.

Exact behavior depends on the Kafka receiver and commit mode. Never assume the Jaeger v2 Kafka receiver automatically follows one specific sequence without verifying the component version. Test restarts while a consumer is mid-record to confirm whether records replay or are lost.

## 10. Persistent Queues and Volumes

Persistent queues can retain data across restarts when supported by components and queue state resides on durable volumes. To be effective:

- Queue paths must point to persistent volumes, not ephemeral filesystems.
- Volumes must survive Pod replacement.
- Permissions and capacity must be sufficient.
- Components must flush queue state per documented semantics.
- Newer versions must read older queue formats or provide clear migration paths.
- Multiple replicas must not concurrently open the same queue files unless multi-writer is supported.
- Monitor disk usage and queue backlogs.

Example PVC:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: jaeger-queue
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
~~~

This PVC merely illustrates volume provisioning. Mount it at the exact queue path supported by your exporter/component. Never mount the same queue directory across multiple replicas to share queues unless the implementation supports it. Typically each replica requires its own queue state and lifecycle-matched volume.

Persistent queues do not replace Kafka or storage replication. They protect specific per-process buffers; they do not protect against lost volumes, full disks, joint node+volume failures, or failures occurring before requests are written into the queue.

## 11. What Data Can Be Lost During Shutdown?

| Data in state | Graceful shutdown | SIGKILL/node failure |
|---|---|---|
| Unexported SDK batch | Can flush if SDK shutdown finishes | Can be lost |
| In-flight OTLP request | Can complete or return error | Outcome may be unknown |
| Batch processor buffer | Can flush if component supports it | Can be lost |
| In-memory exporter queue | Can drain if time suffices | Can be lost |
| Persistent exporter queue | Can retain unsent items | Recoverable if volume/queue state intact |
| Broker-acknowledged Kafka record | No longer depends on producer process | Preserved per replication/retention |
| Kafka record committed before storage | Risks loss if not yet written to storage | Not replayed in normal group consumption |
| Uncommitted Kafka record | Can be reprocessed | Normally replayed when consumer group resumes |
| Write-acknowledged trace storage | Per backend durability | Per backend durability |

This table is a general model. Exact outcomes depend on components, offset modes, queue implementations, backends, and failure domains. Test on your exact image/configuration rather than treating the table as a version-specific guarantee.

## 12. Designing Draining for Instrumented Applications

Applications should follow a clear lifecycle:

1. Transition readiness so no new requests arrive.
2. Stop accepting new background work or pulling messages from queues.
3. Wait for in-flight requests to finish within deadlines.
4. Call `ForceFlush` on the tracing SDK.
5. Wait for the exporter to finish or return error/timeout.
6. Shut down tracer providers and exporters.
7. Close dependencies required by instrumentation.
8. Exit the process.

Closing HTTP clients or executors before the SDK flushes prevents the exporter from sending its final batch. If the application runs Kafka/message-queue workers, stop fetching new messages first, wait for active workers to finish, and then flush traces generated by those workers.

Never wait infinitely. If flushing fails, log trace counts or errors if exposed by the SDK, note the deadline, and exit per policy. A hung shutdown can trigger orchestrator force-kills and cause greater data loss.

## 13. Choosing Shutdown Timeouts from Outage and Throughput Data

Suppose a Collector holds a 200 MB pending queue and effective export throughput when the backend is healthy is 20 MB/s. Minimum theoretical drain time is roughly 10 seconds, excluding retries, latency, and batch overhead. If the backend is failing, throughput can approach 0 and no finite timeout guarantees draining the whole queue.

Therefore, define:

- Maximum acceptable rollout duration.
- Queue volume drainable within that window.
- Whether remaining queue items can stay on a persistent volume.
- When the backend is unavailable, whether processes should wait, exit preserving the queue, or be replaced.
- Alerts when queues fail to shrink before starting a rollout.

Base termination grace periods on peak measurements and failure tests. Never use huge timeouts to mask chronic queue backlogs; fix throughput, storage availability, and autoscaling instead.

## 14. Diagnosing Spans Lost After Restart

When a trace fails to appear after an application or Collector restart:

1. Collect trace ID, span ID, and generation timestamp.
2. Verify whether the SDK created the span and whether the exporter ran `ForceFlush`/`Shutdown`.
3. Check SDK exporter errors and timeouts in logs.
4. Verify whether the OTLP receiver accepted the final requests.
5. Determine whether spans sat in the batch processor, exporter queue, or Kafka.
6. Check shutdown signals, grace periods, and any `SIGKILL` timestamps.
7. If queuing persistently, confirm the volume remounted and queue backlog remained intact.
8. If using Kafka, inspect records, consumer lag, and committed offsets.
9. Check storage exporter write outcomes.
10. Search by trace ID in Jaeger and widen the time range if needed.

Indicators:

| Symptom | Possible cause | Check |
|---|---|---|
| Final spans lost right before app exit | SDK batch not flushed | Check lifecycle hooks and `ForceFlush` |
| Batches lost on Collector restart | Batch/in-memory queue not drained | Check shutdown timeout and queue type |
| Persistent queue returns empty after rollout | Volume not retained or path changed | Check PVC mount and queue directory |
| Pod receives `SIGKILL` after `SIGTERM` | Grace period too short or process did not exit | Compare drain duration vs. termination grace |
| Kafka lag spikes after consumer restart | Consumer not keeping up or rebalancing | Check lag, partition assignment, and throughput |
| Records do not replay despite missing storage data | Offsets committed prior to storage write | Check commit semantics and offset history |
| Traces exist in storage but UI misses them | Index/query visibility delay | Check backend refresh, query service, and time range |
| Trace missing some spans | Partial success, sampling, or processor drops | Check refused/dropped spans and pipeline metrics |

## 15. Testing Graceful Shutdown and Crash Recovery

Test in staging using traces with known trace IDs. Generate continuous load, then stop individual components under multiple scenarios:

| Scenario | How to test | What to observe |
|---|---|---|
| App graceful stop | Send `SIGTERM` or invoke lifecycle shutdown | SDK flush, missing span counts |
| App killed | `SIGKILL` after creating spans | Data loss from SDK RAM buffers |
| Collector graceful stop | Stop Collector with queued backlog | Batch flush, exporter drain, shutdown duration |
| Collector force kill | `SIGKILL` with queued data | In-memory losses vs. persistent queue retention |
| Storage unavailable at shutdown | Make backend reject writes | Retries, timeouts, and queue persistence |
| Kafka producer shutdown | Stop producer with unacked batches | Flush outcome and surviving records |
| Kafka consumer shutdown | Stop consumer mid-record processing | Offset commits and replays |
| Kubernetes rollout | Update Deployment with configured grace period | Readiness drain, `SIGTERM`, `SIGKILL`, and trace loss |
| Volume remount | Restart Pod using persistent queue | Whether queue reopens and resumes exporting |

On each run, compare:

- Spans created.
- Spans reported exported by SDK.
- Spans accepted/refused by receiver.
- Queue depth before and after shutdown.
- Kafka records acknowledged/read/committed.
- Spans successfully written to storage.
- Spans found by trace ID.

Never check only whether the process exited with code 0. A process can exit cleanly after dropping spans earlier; reconcile data across all milestones.

## 16. Pre-Rollout and Scale-Down Checklist

Before stopping applications or Jaeger/Collectors:

- Identified every buffer and data acknowledgement layer.
- Readiness/traffic draining triggers before closing receivers.
- Applications invoke `ForceFlush`/`Shutdown` per SDK lifecycle.
- In-flight requests/workers drain with bounded timeouts.
- Batch processors and exporter queues have verified shutdown behavior.
- Downstream Kafka/storage remain available throughout draining.
- SDK, Collector, and orchestrator shutdown timeouts are aligned.
- Persistent queues use PVCs or suitable durable storage.
- Kafka producer flushing and consumer offset semantics have been tested.
- Metrics/logs exist for pending queues, export failures, and shutdown timeouts.
- `PodDisruptionBudget` and rollout strategies preserve sufficient capacity.
- Recovery procedures exist if processes receive `SIGKILL` or nodes fail.
- Sample trace IDs are reconciled after restarts.

## 17. Conclusion

Stopping processes safely requires knowing whether data resides in SDK buffers, Collector batches, exporter queues, Kafka, or storage. Graceful shutdown provides an opportunity to flush and drain, yet guarantees extend only as far as component support, timeouts, and downstream availability permit. `SIGKILL`, OOMs, or node failures can wipe in-RAM buffers; persistent queues protect only data already durably written to volumes that remains compatible across restarts.

In Jaeger v2, design shutdown upstream-first and downstream-last; coordinate readiness, SDK `ForceFlush`, Collector shutdown, exporter queues, Kafka offsets, and storage availability. Base grace periods on measurements, observe pending data, and test both graceful stops and crash recovery. Only post-restart trace ID reconciliation confirms how far along the pipeline data was safely preserved.
