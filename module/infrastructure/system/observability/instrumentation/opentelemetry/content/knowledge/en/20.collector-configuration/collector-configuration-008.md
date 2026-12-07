# Extensions for Auxiliary Tasks Outside the Data Processing Flow

The OpenTelemetry Collector does not only receive traces, metrics, and logs and forward them to backends. In operations, the Collector also needs a health check endpoint so the platform knows whether the process is alive, diagnostic tools to inspect memory and internal state, a mechanism to persist queues to disk across restarts, or an authentication extension to protect OTLP connections.

These auxiliary capabilities are usually provided via **extensions**. An extension is a component declared at the Collector level and enabled in the **service.extensions** section. It can open management endpoints, provide storage for exporters, or supply an authenticator for receivers/exporters. An extension is not a receiver, processor, or exporter in a telemetry pipeline; pipelines only reference an extension when they need a specific capability.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, the Collector is the ingestion and routing point for telemetry from Java/Spring Boot applications. Extensions help operate the Collector safely and reliably: monitoring health, investigating incidents, protecting ingestion, and preserving queues when a backend is temporarily unavailable.

## 1. Where Do Extensions Sit in Collector Configuration?

A Collector configuration typically has these top-level sections:

- **receivers**: receive telemetry from applications or other Collectors.
- **processors**: process telemetry inside pipelines.
- **exporters**: send telemetry to backends or the next destination.
- **connectors**: connect pipelines or convert data between signals depending on the component.
- **extensions**: declare auxiliary components such as health check, pprof, zPages, storage, or authenticators.
- **service**: enable pipelines and extensions, and configure the Collector's internal telemetry.

An extension declared only under **extensions** is not necessarily running. It must be listed in **service.extensions**:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check, pprof]
~~~

The **extensions** section defines the component configuration; **service.extensions** instructs the Collector to initialize and manage the lifecycle of those components. If an extension is missing from the activation list, its endpoint or capability will not be started.

## 2. How Do Extensions Differ from Receivers, Processors, and Exporters?

| Component | Role | Part of a signal pipeline? | Examples |
|---|---|---|---|
| Receiver | Receives telemetry | Yes | OTLP receiver |
| Processor | Processes received telemetry | Yes | `batch`, `memory_limiter` |
| Exporter | Sends telemetry out | Yes | OTLP exporter |
| Connector | Connects or transforms data between pipelines | Yes, in a pipeline-bridging role | `spanmetrics` connector |
| Extension | Supports the Collector or provides shared services | Not directly | `health_check`, `pprof`, `file_storage`, authenticator |

For example, **health_check** does not filter or transform spans; it opens an endpoint so management systems can check the Collector. **file_storage** is not an exporter; an exporter can reference the storage extension to persist its queue. An authenticator extension is not a receiver; a receiver or exporter references it to authenticate connections.

## 3. Health Check Extension

**health_check** provides an HTTP endpoint for management systems to check whether the Collector is responsive. Kubernetes liveness/readiness probes, load balancers, or monitoring systems can call this endpoint.

Example configuration:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

When the extension is active, the endpoint can be probed from the same network namespace or via an allowed management service. In Kubernetes, probes typically call the HTTP endpoint on container port **13133**.

Health checks report the status published by the extension; they do not by themselves prove that every pipeline is successfully exporting telemetry to backends. A Collector may respond on its health endpoint while an exporter is retrying or a backend is down. Therefore, combine health checks with internal metrics, exporter error logs, and end-to-end checks.

### Liveness and Readiness Are Not Identical

- **Liveness:** whether the process is still alive or needs a restart because it is stuck.
- **Readiness:** whether the instance is ready to accept more telemetry from upstream.

Do not configure liveness to be overly sensitive to transient backend errors. If a backend loses connectivity for a few minutes, the Collector can still stay alive and hold its queue; repeated restarts can make things worse. Readiness policies should match the architecture: if the Collector can ingest and buffer telemetry while a backend is down, it does not necessarily need to be marked unready immediately when an exporter retries.

Advanced health check options and how pipeline status is represented vary by extension version. Check the schema of the deployed Collector version before enabling pipeline checks or setting exporter failure thresholds.

## 4. `pprof` Extension for Collector Performance Diagnostics

**pprof** opens a profiling endpoint for the Collector process. It supports collecting CPU profiles, heap profiles, goroutine dumps, and runtime statistics to investigate when the Collector shows high CPU, high memory usage, or excessive goroutines.

Example:

~~~yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [pprof]
~~~

The endpoint is bound to loopback so it is only accessible from the same host/container network namespace. If remote access is needed, use an authenticated management path, firewall, or controlled port-forward rather than exposing the profiling endpoint directly to the Internet.

A CPU/memory investigation workflow may include:

1. Confirm the Collector is experiencing an issue via internal metrics and host metrics.
2. Collect profiles over a short window, recording load and timestamps.
3. Compare profiles against a healthy baseline or previous captures.
4. Identify the component, pipeline, or operation consuming resources.
5. Disable the profiling endpoint or restrict access after the investigation.

Profiles can contain function names, packages, paths, and internal process details. Treat profile files as sensitive operational data.

## 5. `zPages` Extension to Inspect Internal State

**zpages** provides runtime diagnostic pages for the Collector, useful when inspecting pipeline state, spans, or internal operations without querying the telemetry backend. It is a tool for quick investigations in development environments or management networks.

Example:

~~~yaml
extensions:
  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [zpages]
~~~

`zPages` does not replace an observability backend and should not be treated as telemetry storage. Displayed data serves live diagnostics on the running Collector; it is lost on process restart and does not replace a trace backend or metrics dashboards.

Keep the endpoint on loopback or a private management network. Do not expose `zPages` through a public ingress without proper authentication and access control.

## 6. Comparing `health_check`, `pprof`, and `zPages`

| Extension | Question answered | Usage |
|---|---|---|
| `health_check` | Is the Collector responding per its health contract? | Liveness/readiness probes and health monitoring |
| `pprof` | How are CPU, heap, or goroutines being used? | Profiling during performance investigations |
| `zpages` | What internal state is the Collector observing? | Diagnosing pipelines and runtime activity |

All three extensions can be enabled together, though not all need to be exposed in every environment. `health_check` is usually helpful for production deployments; `pprof` and `zPages` should be restricted to management interfaces, opened only when needed, or protected with network policies.

## 7. File Storage Extension for Persistent Queues

Some exporters use an in-memory sending queue. If the Collector restarts or loses power, data still in the RAM queue can be lost. **file_storage** provides disk-backed storage for other components to use, such as an exporter sending queue. It is a storage backend extension; it does not directly ingest or send telemetry.

Example declaring the storage extension:

~~~yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue
    timeout: 1s

service:
  extensions: [file_storage/queue]
~~~

An exporter can reference that storage extension for its sending queue:

~~~yaml
exporters:
  otlp:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
    retry_on_failure:
      enabled: true
~~~

The extension name in the **storage** field must match the declared component ID, including the instance name if present. Queue/storage syntax and retry fields depend on the Collector and exporter version; verify the schema of the deployed distribution.

### Key Considerations for File Storage

- The directory must exist or be creatable with the Collector process's permissions; the user running the Collector needs read/write permissions.
- Use a persistent volume if queues must survive container replacement; an ephemeral filesystem does not guarantee data persists after a pod is replaced.
- Monitor disk usage and set appropriate limits/cleanup procedures.
- Avoid having multiple Collector instances write to the same storage directory unless shared access is supported.
- Plan backup/restore if queued data has special operational requirements.
- File queues help survive restarts and backend outages within configured limits, but do not guarantee exactly-once delivery.

File storage does not replace queue capacity, retry policies, or backpressure. If a backend remains down longer than the volume's capacity allows, the queue can still fill up and new telemetry may be refused or lost.

## 8. Authenticator Extensions

Some extensions provide authenticators so receivers can verify clients or exporters can authenticate with backends. For example, **bearertokenauth** can validate bearer tokens on the receiving side or attach tokens on the sending side, depending on integration.

Conceptual model:

~~~mermaid
flowchart LR
    A[Java Agent] -->|OTLP + Authorization| B[OTLP receiver]
    C[Authenticator extension] --> B
    B --> D[Traces / Metrics / Logs pipelines]
~~~

Illustrative configuration showing a receiver using an authenticator:

~~~yaml
extensions:
  bearertokenauth:
    scheme: Bearer
    token: ${env:OTEL_INGEST_TOKEN}

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: bearertokenauth

service:
  extensions: [bearertokenauth]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
~~~

This example assumes the Collector distribution includes **bearertokenauth** and the version supports this syntax. Do not hardcode tokens directly in committed configuration files; use environment/secret injection. Check exact authentication syntax and attachment points against the component version.

An authenticator does not automatically provide TLS. If tokens are transmitted over the network, use TLS to protect credentials. Also define policies for issuer, expiration, scopes, tenants, and rate limits; validating a token does not automatically mean a client is authorized to send every kind of telemetry.

## 9. Mutual References Between Extensions and Pipelines

Extensions can be used in two ways:

1. **Enabled for the Collector:** listed in **service.extensions** so the Collector initializes and manages their lifecycle.
2. **Referenced by another component:** for example, an exporter using **file_storage/queue** for its sending queue, or a receiver using an authenticator to validate requests.

Therefore, configuring an extension usually requires both declaring the component and enabling it in **service.extensions**. If another component references an extension that is not initialized, the Collector may reject the configuration at startup.

Do not place extensions in a pipeline's **processors** or **exporters** list. Pipelines only list components matching their respective roles.

## 10. A Collector Configuration Combining Auxiliary Extensions

The example below illustrates a Collector ingesting OTLP, batching traces, and exporting to a backend, while enabling health check, pprof, zPages, and file storage for the exporter queue:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

  pprof:
    endpoint: 127.0.0.1:1777

  zpages:
    endpoint: 127.0.0.1:55679

  file_storage/queue:
    directory: /var/lib/otelcol/queue
    timeout: 1s

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
    retry_on_failure:
      enabled: true

service:
  extensions: [health_check, pprof, zpages, file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

This example illustrates component topology, not a complete production configuration. It only declares a `traces` pipeline; if applications send metrics and logs, add corresponding pipelines. Backend endpoints, TLS/authentication, queue limits, and retry settings must be added per environment. The extensions must exist in the running Collector distribution; not every build packages all components.

## 11. Extension Lifecycle

The Collector initializes enabled extensions when the service starts. Some extensions open listeners or prepare resources; others supply storage or authenticators to other components. When the Collector stops, extensions are shut down to close listeners and release resources.

This means:

- Health/pprof/zPages endpoints only work when the extension is enabled and starts successfully.
- A port already occupied by another process can prevent the Collector from starting.
- A file storage directory lacking write permissions can cause the exporter to fail initialization.
- A missing secret or certificate can cause authenticator/TLS components to fail startup.
- Improper shutdown can affect queues currently writing or listeners still open.

Check Collector startup logs to confirm extensions were initialized. Do not just check that the YAML file contains the extension names.

## 12. Securing Administrative Endpoints

Health, profiling, and debug endpoints can reveal internal details or increase operational risk if left publicly accessible.

Principles:

- Bind `pprof` and `zPages` to **127.0.0.1** if only host/container-local access is needed.
- If remote access is required, place them behind a private management network, controlled port-forward, or authenticated proxy.
- Expose `health_check` only on the service/port needed for probes.
- Use NetworkPolicies/firewalls to restrict access sources.
- Do not expose `pprof`/`zPages` through public ingresses.
- Audit who accesses administrative endpoints and when.
- Disable or restrict debug endpoints after investigations end if they are not needed continuously.

The health check endpoint should not be used as an ingest endpoint either. Separate management ports from OTLP ports so network policies remain clear.

## 13. File Permissions and Disk Capacity for `file_storage`

The file storage extension runs with the permissions of the Collector process. In containers, the directory must live on a volume writable by the Collector's user/group. If the volume fills up or the filesystem turns read-only, exporter queues may fail to write additional data.

Monitor:

- Volume usage and queue growth rate.
- Queue item counts and storage write errors if the component exposes metrics.
- Backend outage duration tolerable given actual disk capacity.
- Post-restart behavior and ability to resume reading the queue.
- Disk I/O latency and impact on the Collector process.

Do not place queue storage on a temporary directory if data is expected to survive pod replacement. Do not mount the same queue directory into multiple Collector replicas unless the storage implementation is explicitly designed and supported for concurrent access.

## 14. Verifying Component Availability in the Collector Distribution

The Collector has multiple distributions such as core, contrib, or custom builds. An extension may appear in documentation yet be missing from the running binary.

Before using one:

1. Identify the exact name and version of the Collector image/binary.
2. Check the list of components packaged in that distribution.
3. Confirm the extension type and config schema for that version.
4. Check component IDs when multiple instances of the same type exist.
5. Run config validation using the exact binary to be deployed.
6. Test startup in a staging environment and verify endpoint/extension behavior.

If a needed extension is missing, pick a distribution containing it or build a custom Collector. Avoid switching images to contrib arbitrarily; pin versions and review the component set to minimize deployment surface.

## 15. Troubleshooting Extensions

| Symptom | Possible cause | How to check |
|---|---|---|
| Health endpoint unresponsive | Extension not enabled or port failed to bind | Check **service.extensions**, startup logs, and listeners |
| Kubernetes probe restarts Collector repeatedly | Liveness too sensitive or wrong endpoint | Check probe path/port and separate liveness/readiness |
| `pprof` unreachable | Bound to loopback or wrong port-forward | Check network namespace and bind address |
| `zPages` returns connection refused | Extension not enabled or component missing from distribution | Check binary component list and service config |
| Collector fails to start due to storage | Missing directory, wrong permissions, or read-only volume | Check mount, UID/GID, and filesystem |
| Queue lost after pod replacement | Using ephemeral filesystem | Use an appropriate persistent volume |
| Exporter reports storage not found | Wrong storage extension ID or not enabled | Compare component ID and **service.extensions** |
| OTLP returns 401 | Authenticator header/token mismatch | Check scheme, secret, and auth policy |
| OTLP returns 403 | Valid client but lacks permissions | Check authorization/tenant policy |
| Collector exposes management ports externally | Bound to **0.0.0.0** or overly broad Service exposure | Narrow bind address and NetworkPolicy |

## 16. Testing Extensions Before Deployment

A practical checklist:

1. Validate the configuration using the exact Collector binary and distribution.
2. Start the Collector in a test environment and confirm extensions start cleanly.
3. Call the health endpoint and verify probes return expected status.
4. Verify `pprof`/`zPages` are reachable only from the management network.
5. Test exporting while the backend is temporarily unavailable and observe the file-backed queue.
6. Perform a controlled Collector restart and verify the queue recovers as expected.
7. Test missing write permissions or a full volume in a test environment to understand failure modes.
8. Send OTLP requests with missing, invalid, and valid tokens to verify authentication.
9. Verify administrative endpoints are not exposed through public ingresses.
10. Monitor internal metrics/logs post-deployment to confirm extensions do not introduce abnormal load.

## 17. Workflow for Selecting and Operating Extensions

1. Identify the need: health monitoring, profiling, runtime diagnostics, persistent queues, or authentication.
2. Choose the extension matching that function; do not use extensions in place of receivers/processors/exporters.
3. Verify the component exists in the pinned Collector distribution and version.
4. Declare under **extensions** and enable in **service.extensions**.
5. If another component references the extension, use the exact component ID in the referencing config.
6. Restrict administrative endpoints using bind addresses, network policies, and authentication.
7. For file storage, use persistent volumes, proper file permissions, and monitor disk capacity.
8. For authenticators, manage tokens/certificates as secrets and define authorization policies.
9. Test startup, health, export, restart, and shutdown.
10. Monitor Collector logs/metrics and periodically audit administrative endpoints.

Within **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, extensions provide operational capabilities for the Collector alongside traces, metrics, and logs pipelines. Health checks support probes; `pprof` and `zPages` support diagnostics; `file_storage` helps exporter queues survive restarts within limits; authenticators protect ingestion/export boundaries. When extensions are declared, enabled, access-restricted, and tested against the exact Collector distribution, teams can operate the Collector safely and diagnose issues more easily.
