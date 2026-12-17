# Converting v1 CLI Flags and Environment Variables to v2 YAML

When upgrading Jaeger from v1 to v2, configuration is often the easiest part to overlook. A v1 deployment may be controlled by per-binary CLI flags, Deployment environment variables, storage config files, agent parameters, and version defaults. Jaeger v2 moves to an OpenTelemetry Collector-based configuration model: receivers ingest telemetry, processors process spans, exporters forward data, extensions provide auxiliary capabilities, and `service` declares which pipelines run.

Therefore, conversion is not simply renaming each v1 flag into a similar-looking YAML key. You must determine what function each legacy setting controlled, locate the responsible v2 component, move secrets to secure providers, and verify behavioral equivalence afterward. Some flags map directly by function; some become pipeline structures; and some are runtime launch parameters or application instrumentation settings that do not belong in the v2 server YAML.

This article explains how to inventory v1 configuration, classify flags and environment variables, map them into v2 YAML, manage secrets, organize per-environment configs, and validate equivalence before migrating production.

## 1. Configuration Model Differences Between Jaeger v1 and v2

Jaeger v1 provides binaries or run modes with relatively clear roles, such as all-in-one, agent, collector, query, and ingester. Each process accepts its own set of flags; storage backends, listener ports, sampling, queues, logging, and queries are typically set via flags, environment variables, or auxiliary files. Flag sets vary by version and packaging.

Jaeger v2 relies on the OpenTelemetry Collector configuration model. A YAML file defines:
- **Receivers:** endpoints receiving OTLP or other telemetry formats supported by the distribution.
- **Processors:** batching, memory limiting, filtering, sampling, or other processing steps.
- **Exporters:** targets receiving traces, such as storage or intermediate systems.
- **Extensions:** non-pipeline capabilities such as storage/query integration, health checks, or authentication extensions if present.
- **Service:** the list of enabled components and pipelines connecting receivers, processors, and exporters.

This shifts how you think about configuration. Rather than hunting for a matching flag for every v1 feature, trace the data path and declare the components that form it. For instance, OTLP port settings belong to a receiver; batching belongs to a processor; trace storage belongs to storage extensions/exporters; Query belongs to the query extension and storage reader.

## 2. Inventorying Effective v1 Configuration Before Converting

Do not read only a startup command line. Effective configuration can be assembled from Deployments/StatefulSets, Helm values, ConfigMaps, Secrets, container args, environment variables, mounted files, wrapper scripts, and image defaults.

Build an inventory for each v1 process:

| Group | Data to Capture | Questions to Answer |
|---|---|---|
| Runtime | Binary, image tag, args, command, entrypoint | Which process is running and which version? |
| Network | Listener, port, protocol, bind address | Which clients call this endpoint? |
| Storage | Backend type, URL, index prefix, credentials, TLS | Where is data written and read? |
| Ingestion | OTLP, Jaeger protocols, batch, queue, workers | How are traces received and forwarded? |
| Sampling | Strategy source, remote sampling, default rate | Do keep/drop decisions happen in SDK or Collector? |
| Query | HTTP endpoint, base path, archive, search limits | How do UI and API read data? |
| Reliability | Retries, queue size, timeouts, shutdown flush | How does it behave when the backend slows down or process stops? |
| Security | Token, user/password, CA, certificates, auth proxy | Which identities authenticate at each hop? |
| Operations | Log level, metrics, health, profiling | How do on-call teams observe and probe the process? |

Record actual values after merging all configuration sources. Tag the origin of each value: command line, environment, ConfigMap, Secret, file mount, or default. Never record plaintext secrets in the sheet; only list Secret/key names and how they are referenced. Preserve exact units, durations, formats, and defaults because subtle differences can alter behavior even when YAML keys look similar.

## 3. Classifying v1 Flags Before Mapping

Split legacy flags and environment variables into four categories:

1. **Functional configuration:** listeners, storage, sampling, query, queues, batching, TLS. These usually map to v2 YAML components.
2. **Process parameters:** config file paths, log output, profiling, feature gates, or bootstrap flags. Some remain on the v2 command line, while others move into `service.telemetry` or extensions.
3. **Client configuration:** agent/collector endpoints, service names, propagation, samplers, and exporters inside applications. These belong to application SDKs/agents, not Jaeger v2 server YAML.
4. **Secrets or environment-specific values:** passwords, tokens, certificates, per-cluster endpoints. Keep these in Secrets or secret managers and inject them at runtime.

Do not assume every standard-looking v1 environment variable works in v2. Some variables are read only by a specific binary or wrapper script; some belong to Jaeger client libraries; some are converted into flags by Helm charts. Verify what reads each variable in the exact running image and version.

## 4. Functional Mapping Matrix

The following table describes corresponding config locations by function. Exact component names and fields must be confirmed against your deployed Jaeger v2 distribution.

| v1 Configuration | Role in v1 | Typical v2 Config Location |
|---|---|---|
| OTLP/gRPC or HTTP listener flags | Trace ingest ports | `receivers.otlp.protocols.grpc/http.endpoint` |
| Batch/flush flags | Grouping spans before sending | `processors.batch` |
| Memory limits | Protecting Collector from OOM | `processors.memory_limiter` if bundled in build |
| Storage backend and URL flags | Selecting trace destination | `extensions.jaeger_storage.backends` and `exporters.jaeger_storage` |
| Query storage flags | Selecting Query read store | `extensions.jaeger_query.storage` |
| Query listener flags | API/UI port | Query extension HTTP config or corresponding server config |
| Sampling/remote sampling flags | Supplying sampling strategies | Corresponding sampling processor/extension or separate SDK config |
| Metrics/health flags | Observing and probing process | `service.telemetry` and health extension if supported |
| TLS/auth flags | Securing endpoints | Receiver, exporter, or gateway TLS/authenticator config |
| Storage password env vars | Backend credentials | Secret referenced via env expansion or file mount |
| Log level flags | Runtime verbosity | `service.telemetry.logs.level` if supported |

This is a semantic mapping, not an automated flag-renaming table. If a v1 flag has no equivalent component in v2, document it as a gap to handle rather than adding arbitrary YAML keys. The Collector rejects configs referencing unbundled components or invalid fields.

## 5. Receiver and Processor Configuration Example

Suppose v1 ingests traces over OTLP/gRPC and OTLP/HTTP, then batches spans before writing. In v2, receivers and processors are declared separately and wired inside a pipeline:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 2s
    send_batch_size: 1024
```

This is an illustrative fragment. `memory_limiter` should be placed ahead of processors that can increase memory usage, and its limit must fit container memory limits. Batch timeout and batch size should be tuned to span sizes, throughput, and trace visibility targets. If v1 did not use a memory limiter or equivalent batching, do not copy example numbers blindly; define operational requirements first.

## 6. Converting v1 Storage Settings to v2 Storage Extensions/Exporters

In v1, storage is typically chosen via a backend flag plus parameters such as endpoint, user/password, index prefix, TLS, timeout, or shard/replica counts depending on backend. In v2, Jaeger storage is declared inside a storage extension; pipeline exporters reference the declared backend name.

Conceptual fragment for an Elasticsearch-compatible backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - ${env:ES_SERVER_URLS}
          username: ${env:ES_USERNAME}
          password: ${env:ES_PASSWORD}

exporters:
  jaeger_storage:
    trace_storage: primary
```

Specific keys like server URLs, TLS, index options, and backend tuning must match the storage extension schema in your Jaeger v2 release. This fragment demonstrates decoupling backend definitions from exporters; it does not replace checking versioned config docs. If v1 uses another backend, locate the distribution-supported storage extension/exporter or plan an architectural change.

Never commit plaintext passwords in YAML. Use environment variables populated from Kubernetes Secrets or secret managers, or mount files as supported by the component. Check startup logs and error responses to confirm credentials load properly without exposing values.

## 7. Converting Query Configuration

Query in v1 typically configures listeners, base paths, storage, archiving, query limits, and UI settings. In v2, Query is configured as an extension referencing a declared storage backend.

Conceptual structure example:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
```

Query must read the same logical backend that Collector/Ingester writes to. If Query points to a different backend name, index prefix, or cluster, data may be written successfully yet remain invisible in the UI. HTTP endpoint, base path, archive, and auth options vary across extension versions; inspect the release schema instead of guessing key names.

If v1 puts Query behind a reverse proxy with a path prefix, preserve routing behavior during migration. Update ingress/rewrite rules and test both UI and API endpoints. Protect the API on par with the UI; do not leave internal Query ports exposed as unauthenticated backdoors.

## 8. Converting Sampling and Remote Sampling Flags

Sampling can happen in the SDK, the Collector, or both depending on architecture. Determine which type the v1 flags control:
- Head sampling in the SDK decides whether to keep a trace when the root span starts.
- Remote sampling serves strategies from the server to SDKs or agents.
- Tail sampling in the Collector decides after observing part or all of a trace, typically based on errors, latency, or attributes.
- Filter processors can drop spans by condition, which is not synonymous with a sampling strategy.

Do not convert a v1 sampling rate into `processors.tail_sampling` just because both reduce data volume. They have different semantics, statefulness, and routing needs. If v1 apps use remote sampling, verify whether the Jaeger v2 distribution ships a corresponding extension and how new SDKs fetch strategies. If changing SDKs/agents in the same wave, separate client-side changes from server config changes for easier debugging.

When comparing before/after results, measure retained trace rates by service, error status, and latency. Changed sampling can lower trace counts even when the OTLP receiver works properly. Document policies and cutover timestamps so expected changes are not mistaken for ingestion outages.

## 9. Converting Logs, Metrics, Health, and Profiling

v1 flags for log levels, metrics listeners, health endpoints, and profiling do not necessarily live in one single v2 component. Collector logging and internal telemetry are usually configured under `service.telemetry`; health checks may use a dedicated extension; profiling may depend on build or runtime options.

Example fragment for internal telemetry:

```yaml
service:
  telemetry:
    logs:
      level: info
    metrics:
      address: 0.0.0.0:8888
```

Confirm exact addresses, structures, and telemetry fields against the Collector version bundled in Jaeger v2. Do not expose metrics or profiling endpoints on public networks. Allow only Prometheus or authorized management systems via NetworkPolicies and proper bind addresses.

When migrating health checks, align Kubernetes probes with real endpoints. Readiness should reflect readiness to accept traffic; overly aggressive liveness probes can restart the Collector during brief storage slowdowns and wipe out in-memory queues.

## 10. Environment Variables: Config Values vs. Secret Sources

Environment variables play two distinct roles: providing values referenced by YAML, or configuring external application SDKs/agents outside the Jaeger server. Keep this boundary crisp.

Example of v2 using environment expansion inside config:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls: [${env:ES_SERVER_URLS}]
          username: ${env:ES_USERNAME}
          password: ${env:ES_PASSWORD}
```

Collector configurations support environment expansion syntax depending on version and config provider. Verify exact syntax, data types, and missing-value behavior. A field expecting a list of URLs may reject an arbitrary string; confirm field parsing and supply the right format.

In Kubernetes, environment variables can come from Secret keys or ConfigMap keys. Secrets should never be printed in CI logs or committed to Git. If a component supports reading credentials from files, mounting Secret files can ease rotation; however, processes only pick up new values if they support reload or undergo controlled restarts.

Do not move every v1 environment variable into server YAML. Variables like `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT`, or SDK propagators belong to application workloads. The Jaeger server does not use those client variables to configure its receivers or Query.

## 11. Separating Server Config from Application Config

Backend migration often runs alongside instrumentation migration, yet the two must be tracked separately.

| Configuration | Owner | Example Responsibility |
|---|---|---|
| OTLP receiver endpoint | Jaeger v2 Collector | Listening ports and protocols |
| OTLP exporter endpoint | Application/SDK or upstream Collector | Target where clients send traces |
| `service.name` | SDK/agent or Resource processor | Identity of the span-emitting service |
| Propagator | SDK/agent and middleware | Passing trace context across HTTP/gRPC/messages |
| SDK sampling | SDK/agent or remote sampling integration | Client-side trace creation/retention decisions |
| Storage backend | Jaeger v2 storage extension/exporter | Trace persistence destination |
| Query storage | Jaeger Query extension | Trace read source |

If collector endpoints change, update application configurations in the matching namespaces and environments. If you update server YAML while applications still send to legacy v1 endpoints, traces will not reach Jaeger v2. Conversely, switching applications before the v2 receiver is ready causes OTLP export failures or prolonged retries.

## 12. Configuration Precedence and Scope

In v1, values could come from defaults, flags, environment, and files. In v2, YAML describes components, while environment expansion and launch args can still supply inputs. Never assume a universal precedence rule across every component or chart.

To migrate accurately:
1. Capture exact commands and environment variables of v1 containers.
2. Identify which variables the binary reads vs. which are consumed by charts/wrappers.
3. Record effective values after applying defaults and overrides.
4. Author v2 YAML explicitly specifying critical behaviors.
5. Externalize secrets and environment-specific endpoints to secure runtime sources.
6. Identify arguments still required on the v2 command line, such as the config file path if required by the binary.
7. Inspect rendered manifests and actual pod environments.
8. Compare rendered configs against running pods to avoid out-of-band drift from Git.

Do not rely on v1 precedence rules when designing v2. Verify docs and runtime behavior for your exact v2 binary release. One setting might be overridden by YAML while environment expansion only performs string substitution—which differs from a runtime flag overriding component config.

## 13. Example v2 Pipeline Combining Receiver, Processor, Storage, and Query

The fragment below illustrates the overall structure for a process receiving OTLP, batching spans, writing storage, and enabling Query. It is not a complete production file; adapt backends, credentials, TLS, endpoints, and component lists to your distribution.

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 50000
  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 2s
    send_batch_size: 1024

exporters:
  jaeger_storage:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage]
```

This example uses the memory backend to illustrate reference wiring across the storage extension, exporter, and Query. Memory storage suits short-lived testing, not durable production workloads. When moving to a real backend, replace the backend block with the matching extension config and keep referenced backend names consistent.

A single v2 process can enable multiple components, while split-role deployments can use distinct config profiles. Collector-only deployments do not need Query extensions if they do not serve queries; Query-only deployments do not need OTLP receivers if they only read storage. Declare only components supported by the distribution and actually required by the role.

## 14. Adapting Configuration Across Kubernetes Environments

Avoid maintaining static YAML files hard-coding endpoints and credentials per cluster. Keep a shared structure and use Helm values, Kustomize overlays, or your team's standard templating to substitute namespaces, endpoints, sampling, resources, and replicas.

| Setting | ConfigMap or YAML | Secret / Secret Manager |
|---|---|---|
| OTLP receiver port | Yes | No |
| Batch timeout/size | Yes | No |
| Non-sensitive storage endpoint | Possible | Possible if required by policy |
| Storage username/password | No | Yes |
| TLS private key/client certificate | No | Yes |
| Log level/metrics address | Yes | No |
| Non-sensitive sampling policy | Yes | No |

Example Kubernetes environment variable injection structure:

```yaml
env:
  - name: ES_SERVER_URLS
    valueFrom:
      configMapKeyRef:
        name: jaeger-backend
        key: server-urls
  - name: ES_USERNAME
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-credentials
        key: username
  - name: ES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-credentials
        key: password
```

This is a Kubernetes manifest fragment, not Jaeger v2 config. Separate ConfigMaps and Secrets by sensitivity. Configure encryption at rest, RBAC, and Secret read permissions; avoid granting the Jaeger ServiceAccount access to read all Secrets in a namespace.

## 15. Differences That Cannot Be Mechanically Converted

Some v1 flags lack a 1:1 mapping because v2 changes architecture or relies on different components:
- v1 sidecar/daemonset agents may be replaced by direct OTLP to Collector or an OpenTelemetry Collector agent/gateway. That is a telemetry path change, not a flag rename.
- v1 worker counts or queues map to Collector exporter queue/concurrency settings. Benchmark them because queue semantics and units differ.
- v1 sampling strategies may involve remote sampling APIs and SDKs. Do not assume the tail sampling processor is an exact equivalent.
- Query archiving or storage archives may require different backend/extension configurations; verify release support.
- Metrics and health endpoints may move to `service.telemetry` or dedicated extensions.
- Debug, profiling, and feature gate flags may be runtime args or deprecated.
- Environment variable names generated by legacy charts may not be read by the v2 binary.

Record non-equivalent items in a migration decision log. For each item, state v1 behavior, business requirement, how v2 addresses it, limitations, and the approver. Do not ignore discrepancies simply because v2 starts up without errors.

## 16. Validating Configuration Before Running

Before deploying, verify the YAML parses cleanly with the exact Jaeger v2 binary and that every component exists in the distribution. Use validate/config check commands if provided by the release; otherwise, boot the container in staging with the target config and inspect startup logs. Never treat valid YAML syntax as proof of valid component configuration.

Checklist:
- All receivers, processors, exporters, and extensions are compiled into the image.
- Component names and fields match the version schema.
- Trace pipelines connect receiver → processor → exporter cleanly.
- Storage backend names match across exporter and Query extension.
- Endpoints bind the right interfaces/ports and match Service `targetPort`.
- Environment variables exist and match expected formats.
- Secrets mount/inject cleanly without printing to logs.
- TLS CAs, hostnames, and client certificates are valid.
- Query reads the right backend/index prefix.
- Health/metrics endpoints are not overexposed.
- Resource limits accommodate batching, queues, and concurrency.

Inspect rendered manifests rather than raw input values files. Helm/Kustomize can alter ConfigMap names, Secret references, commands, and environments. Save rendered config artifacts alongside release records with all secrets redacted.

## 17. Parallel Runs and v1/v2 Behavior Comparison

When possible, run v2 in staging or against a test traffic branch before migrating all of production. Do not allow two systems to write to the same index in unsupported ways; use distinct backends/index prefixes or isolated environments.

Compare:
1. OTLP spans exported by apps vs. received by v2.
2. Sampling rates and filtered/dropped span counts.
3. Export success, retries, timeouts, and queue utilization.
4. Trace IDs, span IDs, parent relationships, and service names for sample requests.
5. Storage indexing latency and time until traces become searchable.
6. Query API/UI, search filters, dependencies, and remote sampling if used.
7. CPU, memory, network, disk, backend indexing, and Query latency.
8. Restart behavior, shutdown flush, and storage outage handling.

Do not expect v1 and v2 trace counts to match identically if sampling policies or instrumentation changed. Compare identical sample requests under identical policies and time windows; document intentional differences.

## 18. Cutover and Rollback

Divide cutover into controlled steps:
1. Complete inventory and mapping; flag flags/env vars without direct equivalents.
2. Deploy Jaeger v2 and verify storage/query paths in a test environment.
3. Point applications or gateways to send OTLP to v2 in small batches.
4. Monitor accepted spans, export errors, storage, and Query visibility.
5. Expand traffic as sample traces and SLOs pass criteria.
6. Retain v1 through the defined rollback window; avoid deleting old backends or configs prematurely.
7. Once stable, revoke v1 credentials, close legacy listeners, and archive final configs.

Rollback requires knowing which v1 endpoint apps revert to, whether the v1 backend remains healthy, whether data generated in v2 needs syncing, and whether old credentials remain valid. Never revert merely by restoring an old flags file without verifying storage and schema state.

## 19. Troubleshooting Configuration Conversion Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Jaeger v2 fails to start | Component/field missing in build or invalid YAML schema | Startup logs, config validation, image version |
| OTLP connection refused | Receiver disabled or wrong endpoint/port | Receiver pipeline, Service, targetPort, bind address |
| Receiver ingests but does not write | Exporter or storage extension references wrong backend name | Pipeline config, exporter logs, backend health |
| Query finds no traces | Query points to wrong backend or index prefix | Query extension storage, storage endpoint, and index |
| Credentials rejected | Missing/malformed env expansion or wrong Secret reference | Pod env/mount metadata, auth logs; never print secrets |
| Sharp drop in trace counts | Sampling/filter policy differs from v1 | SDK policy, processor config, refused/dropped metrics |
| Growing queue and exporter timeouts | Batch/concurrency/backend capacity mismatch | Queue age, retries, bulk rejections, write latency |
| UI broken after base path change | Ingress rewrite and Query route mismatch | UI network requests, ingress rules, Query endpoint |
| Metrics/health missing | Telemetry/extension not enabled or port not exposed by Service | `service.telemetry`, health extension, Service endpoints |

When troubleshooting, distinguish config parsing errors, component initialization errors, connectivity errors, and data errors. A config can start cleanly yet leave pipelines unconnected or Query reading the wrong storage. Always verify end-to-end with a test trace ID from OTLP to Query.

## 20. Checklist for Completing v1-to-v2 Mapping

- Recorded binaries, images, commands, args, and environment variables of every v1 process.
- Recorded the source of every value, distinguishing flags, env, ConfigMaps, Secrets, and defaults.
- Separated server config from application SDK/agent config.
- Mapped listeners to receivers, processing to processors, and persistence to exporters/storage extensions.
- Mapped Query to the correct storage backend and index prefix.
- Evaluated sampling, remote sampling, queues, retries, and shutdown flush under new semantics.
- Moved credentials to Secrets/secret managers and verified rotation.
- Confirmed every component/field exists in the Jaeger v2 distribution.
- Inspected rendered manifests and live pod environments.
- Executed end-to-end trace tests and compared v1/v2 behavior.
- Documented non-equivalent differences and approvers.
- Established clear cutover, rollback, and stop criteria.

Converting v1 CLI flags and environment variables to v2 YAML is a semantic configuration translation, not pattern-based variable renaming. Inventory the effective config of each binary, separate server settings from SDK settings, map across receivers/processors/exporters/extensions/service, keep secrets in secure runtime providers, and verify components against the exact release. Only complete cutover when OTLP ingestion works, pipelines write to the right storage, Query retrieves traces, and differences in sampling, queues, retries, and operational behavior have been evaluated.