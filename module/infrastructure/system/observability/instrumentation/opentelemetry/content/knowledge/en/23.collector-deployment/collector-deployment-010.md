# Restarts, Rolling Upgrades, and Controlled Shutdowns

OpenTelemetry Collector sits directly on the telemetry transport path between applications and backends. Restarting or upgrading Collector improperly can lose in-memory batches, interrupt scrapes, cause log files to be re-read, or split a trace across multiple tail-sampling instances. Therefore, prepare alternate ingestion paths, grant Collector adequate shutdown time, understand which state is durably persisted, and verify data after the process restarts.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications send traces, metrics, and logs over OTLP to Collector. This lesson covers procedures for restarts, rolling upgrades, and controlled shutdowns across Collector agents, sidecars, and gateways; traffic draining, flushing/retries, persistent queues, and filelog checkpoints; Kubernetes rollout settings; managing tail-sampling state; and preparing safe rollbacks.

## 1. Why Does Collector Need Controlled Shutdowns?

Collector can hold in-flight data in several places:

- Receivers actively processing requests or scrape responses.
- Processors buffering batches or state, such as `batch` and `tail_sampling`.
- Exporters sending data or waiting to retry.
- Sending queues holding batches in RAM or persistent storage.
- The `filelog` receiver tracking offsets of source files.
- `k8sattributes` and other components holding temporary caches/state.

If the process is killed abruptly, data residing solely in RAM can be lost. Persistent queues can preserve batches already written durably if exporters and storage extensions are configured properly. Filelog checkpoints allow receivers to resume from saved offsets, though checkpoints do not replace exporter queues. Tail-sampling state typically resides in memory and can be lost on Collector restart.

The goal of a controlled shutdown is to minimize in-flight data, stop sending new traffic to the terminating instance, let components complete lifecycle shutdown, and preserve unexported data via verified durability mechanisms.

## 2. Distinguishing Restart, Rolling Upgrade, and Controlled Stop

| Operation | Purpose | Scope of Impact |
|---|---|---|
| Restart | Restart the same version/config to recover the process or apply changes | One instance or a group of instances |
| Rolling upgrade | Replace versions instance by instance while keeping partial capacity serving traffic | Entire Deployment/DaemonSet in waves |
| Controlled stop | Stop Collector when telemetry ingestion is no longer needed | One instance or the entire system |

All three operations require validating configs beforehand and verifying telemetry afterward. Rolling upgrades also require compatibility across concurrently running versions, routing stability, and storage state compatibility.

## 3. Preparation Before Restarting or Upgrading

Before stopping a Collector, identify its role and topology:

- **Agent/DaemonSet:** receives telemetry from node workloads and may read local files.
- **Sidecar:** receives telemetry from a specific pod or application.
- **Gateway:** receives traffic from many services and may enrich, route, or tail-sample.
- **Standalone Collector:** may be a single point of ingestion requiring an alternate endpoint or an approved maintenance window.

Pre-operation checklist:

1. Identify the instance, version, image digest, and active configuration.
2. Check that backends and upstream/downstream Collectors are healthy.
3. Record baseline throughput, exporter failures, retry rates, queue utilization, refused/dropped data, and memory.
4. Identify which queues live in RAM versus persistent storage.
5. Confirm whether filelog checkpoints and source log files persist across restarts.
6. Check whether `tail_sampling` holds pending trace decisions.
7. Confirm applications have fallback Collector endpoints, retries, or adequate buffering.
8. Verify the new version supports current components/configurations and validate configs with the exact new binary.
9. Prepare rollback images and configurations.
10. Pick a canary instance or small batch to upgrade first.

Do not start a rollout while queues are climbing continuously, backends suffer sustained errors, or Collector is hitting memory/disk limits. Understand and clear current backlogs first.

## 4. Draining Traffic Before Stopping an Instance

Draining stops routing new traffic to the terminating instance while giving existing connections or in-flight work a chance to finish.

For a gateway behind a load balancer or Kubernetes Service:

1. Mark the instance unready for new traffic or remove it from the upstream pool.
2. Wait for endpoint/routing updates to propagate.
3. Monitor connection counts and receiver ingestion rates to confirm new traffic drops.
4. Wait for in-flight requests to finish within a bounded window.
5. Send the shutdown signal.

For an agent/DaemonSet, applications typically send to the local agent. While the agent restarts, application exporters may hit temporary errors and retry per their config. Verify the Java agent/Spring Boot SDK has appropriate retry/buffering and do not assume applications persist telemetry durably.

For a sidecar, stopping the sidecar alongside the pod can cut off the application's export path. Coordinate app and sidecar lifecycles with the platform; if the app keeps emitting telemetry after the sidecar stops, batches may buffer in the SDK or be lost depending on config.

## 5. `SIGTERM` and Graceful Shutdown

In Linux/container environments, the standard approach is sending `SIGTERM` to request a controlled stop. Collector's runtime runs component lifecycle shutdown per the running version. Once a timeout expires, the orchestrator or process manager may send `SIGKILL`, leaving the process no chance to flush or close state cleanly.

Key principles:

- Use `SIGTERM` or the official stop command of the process manager.
- Grant enough shutdown time for workloads and exporter queues.
- Inspect shutdown logs to see which components finished or errored.
- Do not treat a clean process exit code as proof all telemetry reached backends.
- Verify shutdown/flush semantics for your Collector version and exporter components.

Graceful shutdown does not guarantee delivery of every byte. In-RAM batches, non-persistent queues, incomplete retries, or tail-sampling state may not survive restarts. Use persistent queues when written batches must be preserved and test restart behavior with your exact exporter/storage version.

## 6. Flushing, Retries, and Persistent Sending Queues

Exporters typically implement retries for transient errors and may include sending queues. An in-memory queue absorbs slow backends while Collector remains alive; it does not survive process restarts automatically.

A persistent queue uses a storage extension such as `file_storage` to keep batches on disk where supported by the exporter helper/component:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
```

This is an illustrative configuration. Confirm the exporter supports persistent queues, verify version-specific schema, ensure the directory is writable, and mount durable storage. Persistent queues retain batches already written to storage; they do not guarantee persisting data sitting in receivers, processors, or batch buffers.

### 6.1. Checking Queues Before and After Shutdown

Before stopping:

- Check queue utilization and growth trends.
- If the backend is healthy, wait for queues to drain low or stabilize.
- If the backend is failing, verify the persistent queue has spare capacity and healthy volumes.
- Avoid restarting multiple replicas simultaneously while queues are nearly full.

After restarting:

- Verify the exporter reloads the persistent queue.
- Monitor queue drain rates and retry failures.
- Confirm the backend receives both new telemetry and old backlogs.
- Check dropped/refused counters and storage errors.

A full queue or full volume can still cause new batches to be rejected or lost. Persistent queues are a protection layer, not an exactly-once delivery guarantee.

## 7. Filelog Checkpoints and Log Rotation During Restarts

When Collector uses `filelog`, the receiver stores offsets tracking read progress. If checkpoint storage is configured and survives restarts, the receiver can resume from the saved offset. If checkpoints are lost, the receiver may re-read or skip older data depending on `start_at`, file state, and rotation behavior.

Before restarting a file-reading Collector:

1. Confirm source log files are retained while Collector is down.
2. Confirm the checkpoint directory sits on a durable volume if resuming is required.
3. Verify volume permissions and ownership after pod/container recreation.
4. Ensure applications do not delete/rotate files faster than Collector can read.
5. Avoid running two Collectors reading the same file/offset without an explicitly supported state-sharing design.

Checkpoints and exporter queues serve different roles. Checkpoints track file read positions; exporter queues hold batches awaiting send. If the receiver updates a checkpoint before batches finish exporting without a persistent queue, restarts can still drop those batches depending on timing and component semantics.

## 8. Tail Sampling and State Lost on Restart

Tail sampling keeps trace spans in memory to wait for complete data before applying policies. When Collector restarts, pending decision state can be lost or traces can miss spans.

For gateways running tail sampling:

- Use trace-aware routing so all spans of a trace hit the same sampling instance.
- Drain new traffic before stopping an instance.
- Give held traces time to complete and pass `decision_wait` where architecture allows.
- Avoid upgrading multiple replicas simultaneously, which splits traces across old and new versions.
- Verify tail-sampling state/metrics and trace completeness after rollout.

Do not assume a persistent exporter queue preserves tail-sampling state. Queues only hold batches already handed to exporters; they do not replace in-memory trace state awaiting policies.

## 9. Kubernetes Rolling Upgrades for Gateway Deployments

For a Collector gateway running as a Deployment, `RollingUpdate` creates new pods before deleting old pods. `maxSurge` and `maxUnavailable` control extra pods and unavailable pod counts during rollout.

Abbreviated configuration example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-gateway
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  selector:
    matchLabels:
      app: otel-gateway
  template:
    metadata:
      labels:
        app: otel-gateway
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: otel-collector
          image: otel/opentelemetry-collector-contrib:0.x.y
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: health
              containerPort: 13133
          readinessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            failureThreshold: 3
```

Values are examples; replace them with a tested version/image and a health endpoint matching Collector's `health_check` config. `maxUnavailable: 0` keeps ready replicas intact during rollouts if cluster capacity allows surge pods. `terminationGracePeriodSeconds` caps pod termination duration before forced kill.

The readiness probe determines whether the pod is marked ready to serve per probe config. It does not prove exporters are delivering data or queues have drained. Supplement it with operational checks on internal metrics and backends.

### 9.1. Readiness, Liveness, and Startup Probes

- **Readiness:** removes pods from Service endpoints when unready; useful during startup or draining.
- **Liveness:** detects hung processes so kubelet can restart them; overly aggressive settings can cause restart loops under heavy load.
- **Startup:** gives Collector time to initialize components/caches before liveness checks start.

Never use liveness to check whether a telemetry backend is reachable if backend glitches would cause Collector to restart continuously. Readiness should reflect serving readiness rather than relying on external backends outside your control if doing so would pull all Collectors from service unintentionally.

### 9.2. PodDisruptionBudget Does Not Replace Rollout Strategy

A PodDisruptionBudget (PDB) limits disruptions from voluntary events such as node drains/evictions. A PDB does not replace Deployment `maxUnavailable`/`maxSurge` settings for rolling updates. Configure both rollout strategy and PDBs according to availability targets and actual replica counts.

Example PDB:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: otel-gateway
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: otel-gateway
```

With three replicas, `minAvailable: 2` allows at most one pod to face voluntary disruption at a time. Ensure remaining replicas handle full load; if two replicas lack capacity, a PDB preserves pod count without preserving throughput.

## 10. Rolling Upgrades for DaemonSets and Sidecars

### 10.1. DaemonSet Agent

A Collector DaemonSet typically runs one pod per node. When upgrading:

- Choose `RollingUpdate` and cap how many nodes/pods update concurrently.
- Check whether node workloads can retry OTLP while the agent restarts.
- Preserve filelog source files and checkpoint storage across node/volume lifecycles.
- Monitor available node agents and receiver/exporter errors during rollout.
- Do not upgrade all nodes simultaneously if the agent is the sole telemetry path.

DaemonSet rolling updates can use `maxUnavailable` or `maxSurge` depending on Kubernetes version and supported strategies. Pick settings matching cluster capacity and node agent availability requirements.

### 10.2. Sidecar Collector

Sidecars generally upgrade alongside application pods. Changing the sidecar image can trigger a rollout across all application pods, so account for both application and telemetry pipeline impacts.

- Use pod readiness to avoid accepting app traffic before required containers are ready.
- Configure shutdown order/lifecycle aligned with the platform and how the app exports telemetry.
- Ensure the app does not keep exporting to an already-stopped sidecar.
- Consider persistent queues or out-of-pod agents/gateways if data must survive pod replacement.

Do not assume Kubernetes always terminates sidecars in the exact order applications expect across all configurations. Verify actual behavior against your cluster version and sidecar lifecycle mechanism.

## 11. Version Upgrades and Configuration Compatibility

Before changing a Collector image:

1. Pin a specific version or image digest; avoid `latest` in production.
2. Read release notes and migration notes between the current and target versions.
3. Verify receivers/processors/exporters/connectors/extensions remain supported.
4. Check for changed, deprecated, or removed config fields.
5. Validate config files using the binary of the new version.
6. Run staging with representative trace/metric/log payloads.
7. Verify persistent queue/checkpoint compatibility before reusing storage state.
8. Keep prior configs and images ready for rollback.

A YAML file valid for an older Collector may fail validation on a newer Collector. Conversely, a newer version may accept the config while altering component behavior or defaults. Read release notes and verify actual output.

### 11.1. Never Let Two Versions Write to the Same State Directory

When using `file_storage`, each Collector replica needs dedicated storage or a sharing model explicitly supported by the component. Never mount the same state directory for concurrent writes by two processes unless the storage implementation supports multi-writer access. During upgrades, prevent old and new pods from opening the same queue/checkpoint directory simultaneously.

Before reusing a persistent queue after an upgrade or rollback, verify storage format and version compatibility. If uncertain, keep backups/snapshots of volumes/state per tested backup procedures; do not delete old state immediately upon rollout completion.

## 12. Canary Upgrades and Verification Before Full Rollout

For gateways, deploy a canary instance running the new version, route a portion of test traffic to it, and compare against the current version.

The canary should verify:

- Collector starts with the new config and all required components.
- OTLP receivers ingest traces, metrics, and logs properly.
- Exporters deliver successfully to backends.
- CPU/RAM/disk and queue utilization remain within budget.
- Resource attributes, semantic conventions, and sampling behavior match expectations.
- Tail sampling receives complete spans via trace-aware routing.
- No duplicate telemetry appears from routing one source to both versions.

Once canary criteria pass, ramp traffic gradually or proceed with phased rollouts. If errors arise, halt rollout and shift traffic back to the stable version.

## 13. Rollback

A rollback must restore both a compatible binary and configuration. Do not just revert the image tag if the config uses newer fields unrecognized by the older version.

Rollback procedure:

1. Halt further rollout progression.
2. Remove failing canaries from traffic.
3. Select the last verified image and config version pair.
4. Restore endpoints/routing if traffic shifted.
5. Inspect queues and storage state before restarting the older version.
6. Confirm receivers/exporters work and backlogs drain.
7. Check dropped/refused telemetry and duplicates after rollback.
8. Preserve logs, metrics, and failing configs for root-cause analysis.

If the new version wrote persistent queues in a backward-incompatible format, rolling back directly onto the same state directory may be unsafe. Verify compatibility beforehand, or use snapshots/backups and tested state migration procedures.

## 14. Controlled Full-System Collector Shutdown

When shutting down the entire Collector fleet, follow topology dependency order:

1. Shift applications to an alternate endpoint or accept a planned telemetry ingestion pause.
2. Stop sending new traffic to terminating gateways/agents.
3. Wait for in-flight requests and exporter queues to drain within allowed time.
4. Confirm persistent queues remain intact if backends have not received everything.
5. Send `SIGTERM` or run the process manager's stop command.
6. Wait for processes to exit before the deadline; avoid `SIGKILL` unless terminating a hung process or after grace period expiration.
7. Verify backends, queue state, filelog checkpoints, and shutdown logs.
8. Stop telemetry-producing applications once Collectors are no longer targets.

If Collector stops before application endpoints shift, the Java SDK/agent may retry or buffer within configured limits. Once buffers fill or retries expire, telemetry can be lost. Test application exporter behavior rather than assuming clients buffer indefinitely.

## 15. Configuring Shutdown Grace Periods Across Environments

### 15.1. Docker Compose

Compose provides `stop_grace_period` to set how long to wait for a container to exit after sending a stop signal:

```yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:0.x.y
    stop_grace_period: 90s
```

The value is illustrative. If Collector does not exit within the grace period, the runtime forcibly stops the container. Size the timeout based on queues, throughput, and tested shutdown behavior.

### 15.2. Kubernetes

`terminationGracePeriodSeconds` defines how long Kubernetes waits for a pod to exit after termination starts. Any `preStop` hook also consumes time out of that grace period. Do not add arbitrary long `sleep` delays without counting them against total shutdown time left for Collector.

Example:

```yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: otel-collector
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

This `preStop` snippet illustrates only a brief delay so routing/load balancers can update in certain topologies. It is not a Collector-specific drain command. If the image lacks a shell or your environment does not need this delay, omit the hook. Remaining time after the hook must suffice for the process to receive `SIGTERM` and complete shutdown.

### 15.3. systemd or Process Managers

For Collectors running directly on VMs/bare metal, use the service manager to send stop signals and set suitable timeouts. Ensure Collector runs in the foreground under the service manager, shutdown logs are preserved, and the service does not auto-restart unexpectedly during maintenance.

## 16. Post-Restart and Post-Upgrade Checks

After each instance or rollout wave, check these categories:

| Category | Evidence to Verify |
|---|---|
| Process | New pod/process runs expected image/version with no restart loops |
| Receiver | OTLP requests, Prometheus scrapes, or filelog ingestion active |
| Processor | No abnormal spikes in refused/dropped/error counts |
| Exporter | Send successes, retry failures, and queue utilization stable |
| Storage | Persistent queues/checkpoints mounted, writable, and within capacity |
| Resources | CPU, RAM, and disk I/O within budget |
| Traces | Cross-service traces unbroken and free of unexpected missing spans |
| Metrics | No prolonged gaps or unexpected duplicate series |
| Logs | No log gaps or unintended duplicate replays |
| Availability | Ready replica counts and Service endpoints accurate |

Never rely solely on readiness or health endpoints. A Collector can report healthy while exporter queues climb or backends reject data.

## 17. Gateway Restart Runbook

Reference operational procedure:

1. Record version, config revision, queue size, export failures, and throughput.
2. Validate config using the exact target Collector binary/version.
3. Confirm backends and peer gateways are healthy.
4. Drain the gateway out of load balancers/Service endpoints.
5. Wait for receiver traffic to drop and in-flight requests to finish.
6. Wait for exporter queues to drain; if unable to drain, verify persistent queues are active.
7. Send `SIGTERM` or let Kubernetes terminate the pod within its grace period.
8. Wait for pod/process exit and inspect shutdown logs.
9. Start the instance with the intended config/version.
10. Wait for readiness and confirm OTLP receiver/exporter activity.
11. Verify queue draining, backend telemetry, and internal metrics.
12. Proceed to the next replica only after this instance stabilizes.

For a single gateway, arrange a fallback endpoint or schedule a maintenance window. With tail sampling, add steps to preserve trace routing and handle pending state before stopping.

## 18. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Telemetry lost after restart | In-memory-only queue or process hit `SIGKILL` | Use suitable persistent queues and tune grace period after measuring |
| Queue stays backlogged after new pod starts | Slow backend, failing retries, or queue state not remounted | Check storage, endpoints, and exporter logs |
| `filelog` re-reads many old lines | Non-persistent checkpoint or `start_at: beginning` | Persist checkpoint storage and check rotation |
| `filelog` skips log segments | Source files rotated/deleted while Collector stopped | Increase retention and drain/recover before deleting files |
| Tail-sampled traces miss spans | In-memory state lost or traces routed to another instance | Drain carefully, preserve trace affinity, and check `decision_wait` |
| Rolling upgrade causes disruption | `maxUnavailable` too high or misconfigured readiness | Tune rollout strategy and probes |
| Pod receives `SIGKILL` | Shutdown exceeded `terminationGracePeriodSeconds` | Measure drain time, increase grace period appropriately, or reduce backlog |
| Rollback fails to start | Old config/image incompatible with new state/config | Restore a verified image-config pair and check storage format |
| Duplicate telemetry after rollout | Same source sending to two pipelines/Collectors concurrently | Check routing, endpoints, and stream ownership |
| Collector healthy yet backend lacks data | Health check does not monitor exporter delivery | Track queues, send failures, and backend ingestion |

## 19. Safe Collector Upgrade Procedure

1. Lock the target version and pin the image digest.
2. Read release notes, migration notes, and component compatibility.
3. Validate configuration with the new binary.
4. Back up critical configs and state per storage policy.
5. Check persistent queue/checkpoint compatibility and volume permissions.
6. Canary one instance with controlled traffic.
7. Verify receivers, processors, exporters, Resources, sampling, and backend data.
8. Drain and upgrade instances one by one per rollout strategy.
9. Maintain sufficient termination grace time for shutdown.
10. Monitor queues, dropped/refused data, resource usage, and trace completeness.
11. Halt rollout if canary/health criteria fail.
12. Roll back with a compatible image-config pair if errors arise.
13. Post-rollout, confirm all replicas run the intended version/config and backlogs stabilize.

## 20. Key Takeaways

- Drain traffic before stopping gateways or telemetry-ingesting instances.
- `SIGTERM` lets Collector execute lifecycle shutdown; `SIGKILL` risks losing in-memory data.
- Graceful shutdown does not guarantee all batches reached backends; check exporter and storage semantics per version.
- Persistent sending queues preserve durably written batches; in-RAM batch buffers and tail-sampling state are not automatically preserved.
- Filelog checkpoints store read offsets, separate from exporter queues and source log retention.
- Kubernetes `terminationGracePeriodSeconds` must cover draining and shutdown; `preStop` consumes time within that grace period.
- Readiness manages traffic routing; liveness should not turn backend outages into restart loops.
- PDBs protect against voluntary disruptions; Deployment/DaemonSet rollout strategies control rolling updates.
- Upgrade sequentially, pin versions, validate configs with the new binary, and check state compatibility.
- Canaries, trace-aware routing, and rollback plans are critical when using tail sampling or persistent queues.
- Verify receivers, processors, exporters, queues, storage, and backend data after every restart/upgrade.
