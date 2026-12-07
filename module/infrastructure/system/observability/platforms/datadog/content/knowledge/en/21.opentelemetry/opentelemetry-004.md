# OTLP Ingestion via the Datadog Agent

An application already using the OpenTelemetry SDK can send telemetry to the Datadog Agent's OTLP endpoint and let the Agent forward the data to Datadog. This path does not require running a separate OpenTelemetry Collector just to ingest OTLP, but it still requires proper configuration on both the receiver and exporter sides.

This lesson uses a Java/Spring Boot lab sending traces via OTLP HTTP/protobuf on the same host as the Agent, then expands to metrics, logs, and container/Kubernetes topologies. Paths, service names, and versions in the examples should be adjusted for your actual environment.

## 1. Identify the exact data path

```text
Application with OTel instrumentation + SDK
    ↓ OTLP/gRPC or OTLP/HTTP
OTLP receiver inside the Datadog Agent
    ↓ processed and forwarded per Agent configuration
Datadog
    ├─ Trace Explorer
    ├─ Metrics Explorer
    └─ Log Explorer when logs are enabled and retained appropriately
```

The OTLP endpoint is a capability of the core Datadog Agent; it is not a standalone Collector process. Datadog documentation requires deploying the OTLP-receiving Agent on the host generating the data, rather than using an Agent on an arbitrary other host as a centralized gateway. [Datadog Agent OTLP Endpoint documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/).

Both sides must be right simultaneously:

| Side | Condition |
| --- | --- |
| Agent | Has a supported receiver listening on the right protocol/endpoint |
| Application | Has a working SDK/instrumentation, with the exporter targeting the right receiver |

Enabling the receiver does not automatically make the application emit telemetry. Setting an exporter in the application does not automatically open a port on the Agent.

## 2. Pick one signal and protocol to verify first

Start with a small, explainable flow. For example, send only traces over HTTP/protobuf, verify end to end, and only then enable the remaining signals.

| Protocol | Typical port | What must match |
| --- | --- | --- |
| OTLP/gRPC | 4317/TCP | gRPC exporter to gRPC receiver |
| OTLP/HTTP | 4318/TCP | HTTP exporter, encoding, and per-signal URL |

Do not assume port 8126 of the traditional Datadog trace receiver accepts arbitrary OTLP payloads. Nor should you use a TCP port-open check to conclude the receiver has decoded and forwarded data successfully.

Each signal has its own export pipeline and prerequisites. Traces arriving does not prove metrics and logs are enabled. Logs also require separate ingestion configuration on the Agent alongside log instrumentation in the application.

OTLP/HTTP JSON should not be assumed equivalent to HTTP/protobuf across every SDK/receiver version. Choose a protocol confirmed supported by both sides.

## 3. Prepare the Agent and application

Before changing configuration, record:

```text
Datadog Agent version and deployment method
Application runtime/SDK/instrumentation version
Signals to send
Protocol and endpoint
Service/env/version
Host or node of the application and Agent
Source of Agent credentials/site
Parallel telemetry paths already running
```

The Agent must support OTLP ingest for the signal in use and be configured to send to the right Datadog site. Supported Agent versions for traces/metrics and logs are not necessarily identical; verify current requirements per signal.

The application must have a working SDK implementation and exporter. Depending only on the OTel API is insufficient to emit data; merely writing application logs to stdout does not mean the SDK creates OTLP log records.

For this lesson's Java lab, use the chosen upstream `opentelemetry-javaagent.jar` and verify compatibility. Do not load `dd-java-agent.jar` into the same JVM in an example meant solely to send to the Datadog Agent. Two overlapping Java agents/instrumentation pipelines can produce duplicate data or unintended context. [OpenTelemetry Java Agent documentation](https://opentelemetry.io/docs/zero-code/java/agent/).

## 4. Enable the OTLP HTTP receiver on the host Agent

Illustrative configuration snippet in the Agent's `datadog.yaml`:

```yaml
otlp_config:
  receiver:
    protocols:
      http:
        endpoint: 127.0.0.1:4318
  logs:
    enabled: false
```

This snippet must be merged into the existing Agent configuration, not replace the entire file containing site, credentials, and other integrations. Avoid creating two adjacent `otlp_config` keys in YAML and expecting them to merge cleanly.

Binding to loopback is only appropriate when the application accesses the same network namespace/local path. If the application runs in a separate container, review the topology section before using this address.

After making changes, restart/roll out the Agent using your deployment mechanism. Inspect the effective configuration and the logs/status of the relevant Agent processes. In deployments separating the core Agent and trace Agent into containers/processes receiving separate env vars, ensure OTLP configuration is supplied to the components per deployment guidance.

Do not infer the receiver is working just because the YAML file exists. You need evidence that the listener/config loaded with no bind or parse errors.

## 5. Configure a Java application to send a trace stream

Bash example for a same-host lab, enabling only traces to isolate the initial step:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=dev,service.version=2.7.1 \
OTEL_TRACES_EXPORTER=otlp \
OTEL_METRICS_EXPORTER=none \
OTEL_LOGS_EXPORTER=none \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 \
java -javaagent:/opt/opentelemetry/opentelemetry-javaagent.jar \
  -jar /opt/orders/orders-api.jar
```

This example assumes the Java agent is prepared and the version's autoconfiguration supports these variables. An SDK initialized programmatically in code may require configuring the exporter/provider through its own mechanism.

`none` is deliberately chosen for metrics/logs in this test step; reconfigure when enabling other signals. It is not a general rule that the Agent can only receive traces.

Separating configuration sources aids diagnosis:

| Value | Where does it live in the example? |
| --- | --- |
| Service and resource attributes | Application environment |
| Exporter/protocol/OTLP destination | Application environment or SDK config |
| Listener endpoint | Datadog Agent configuration |
| Backend API key/site | Datadog Agent configuration/secret |

You do not need to put the Datadog API key into the application's exporter variables just to send to the local Agent in this model.

## 6. Understand base endpoint vs. signal-specific endpoint

For exporters following OTLP/HTTP configuration, these two forms handle URLs differently:

```text
Base endpoint:
  OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318

Trace-specific endpoint:
  OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:4318/v1/traces
```

The base endpoint is used to construct per-signal paths, such as `/v1/traces`, `/v1/metrics`, `/v1/logs`. A signal-specific endpoint is used directly per specification; do not assume the SDK always appends a suffix to it. [OTLP Exporter Configuration documentation](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

Common mistakes:

| Configuration | Potential issue |
| --- | --- |
| Base endpoint already has `/v1/traces` and SDK appends the signal path again | URL differs from what the receiver expects |
| Trace-specific endpoint only specifies root while exporter uses the URL verbatim | Sends to `/` instead of the required trace path |
| `grpc` pointing to HTTP receiver | Wrong protocol even though host/port may connect |
| gRPC endpoint with HTTP signal path appended | Incompatible with how gRPC exporters select service methods |
| Old signal-specific endpoint still set | Overrides intent to change the base endpoint |

When seeing 404, 415, gRPC errors, or timeouts, inspect protocol, effective URL, and exporter errors together. Do not simply switch 4317 to 4318 while keeping all other assumptions intact.

## 7. The gRPC option when both sides support it

If choosing gRPC, the Agent receiver can use the corresponding section:

```yaml
otlp_config:
  receiver:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
```

On the application side, match synchronously:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4317
```

Pick just one option for the first verification unless there is a real need to enable both. If enabling both simultaneously, merge `http` and `grpc` under the same `protocols` tree, ensure no listener collision, and point each client to the right target.

TLS/proxy settings must be configured according to the real path and SDK/receiver capabilities. Setting `https` or an insecure flag is not a universal fix for network errors; they change connection behavior and certificate verification.

For this lesson's local lab, unencrypted HTTP runs only over the chosen local path. For inter-workload communication, design networking and endpoint protection to match deployment scope; you do not need to publish the OTLP receiver to the Internet to prove ingest works.

## 8. Verify traces across four layers

### Application layer

Trigger an existing business endpoint and note the timestamp. For example, a demo read route:

```bash
curl --fail http://127.0.0.1:8080/api/catalog/demo
```

Substitute a real route; a non-existent URL only produces a 404 and does not prove the business flow to observe ran. Confirm the SDK is instrumenting the framework/client in use.

### Export layer

Inspect runtime/exporter diagnostics and send errors. Very short-lived processes need proper flush/shutdown lifecycles; a request finishing does not mean its batch exported immediately.

### Agent layer

Verify the Agent received the data type with no related decode, bind, queue, or forwarding errors. If status/logs include relevant counters, observe their change during the test window instead of just checking a "running" status.

### Datadog layer

Search by service/environment/time; verify version and open the trace. Inspect resource/route, parent-child structure, and dependencies. A service card appearing does not prove your specific test request arrived or that context remained unbroken.

A passing test requires a chain of evidence from the new request to a trace with accurate metadata, not merely a successful TCP connection.

## 9. Enable metrics after the trace path is clear

To test metrics, enable the exporter in the SDK via the supported mechanism, such as changing:

```text
OTEL_METRICS_EXPORTER=otlp
```

Then pick a measurement with a known value and verifiable timing. The SDK/instrumentation must actually generate metrics; do not expect flipping the exporter setting to synthesize business counters on its own.

Check:

| Item | Question |
| --- | --- |
| Metric name | Was it renamed/mapped along the ingest path? |
| Type | Do sum/counter, gauge, or histogram match the intended semantics? |
| Temporality | How are delta/cumulative and process restart resets handled? |
| Unit | Seconds, milliseconds, bytes, or business unit? |
| Attributes/resource | Do required analytical tags appear properly? |
| Export timing | Did you wait for the SDK's collection/batch interval? |

Do not sum cumulative points like independent counts, or take another rate derivative of an already processed rate. Check OTel-to-Datadog metric translation before putting metrics into monitors. [OTLP Metric Types documentation](https://docs.datadoghq.com/metrics/open_telemetry/otlp_metric_types/).

Use a tag set with bounded cardinality. Order IDs or URLs containing dynamic IDs should not become tags on every metric just to make finding one request convenient.

## 10. Enabling logs requires both a receiver and a log source

To receive OTLP logs on the host Agent, configuration must enable both log collection and OTLP logs ingestion. Example merged with the HTTP receiver:

```yaml
logs_enabled: true

otlp_config:
  receiver:
    protocols:
      http:
        endpoint: 127.0.0.1:4318
  logs:
    enabled: true
```

On the application side, you need logging instrumentation/bridge or an API path creating OTel log records and the corresponding exporter. Setting:

```text
OTEL_LOGS_EXPORTER=otlp
```

may not capture every `println`, log file, or logging framework if the runtime integration does not support or configure that source.

Generate a test log with non-sensitive content, a clear timestamp, and service/env/version. Check Log Explorer along with appropriate parsing/indexing/retention. If correlation is needed, verify trace/span context actually exists in the OTel log records and is handled properly.

Avoid unintentionally collecting the same log via two paths, such as tailing stdout/files while also exporting the same record via OTLP. Pick one primary path or design a clear separation; otherwise, log counts and usage can double without adding useful evidence.

## 11. Containers: viewing the endpoint from the application side

With an app container and Agent container on the same host/appropriate private network:

```text
Application container
  OTEL_EXPORTER_OTLP_ENDPOINT=http://datadog-agent:4318
  OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

Agent container
  DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT=0.0.0.0:4318
```

`datadog-agent` in the example must be a DNS/service name that actually resolves on the configured network. The receiver binds non-loopback inside the container to accept traffic from another app container; that does not require exposing the port on a public host interface.

If using OTLP logs, the Agent container also needs the corresponding flags:

```text
DD_LOGS_ENABLED=true
DD_OTLP_CONFIG_LOGS_ENABLED=true
```

Env var scope must target the right Agent process/container. In deployments separating the core and trace Agents, follow guidance so receiver settings reach the proper component instead of putting them only on the application container.

If the app still points to `localhost:4318`, it is looking for a receiver inside its own network namespace. Before modifying firewalls, verify where the listener actually lives and which name/IP the app uses.

## 12. Kubernetes: routing data to the same-node Agent per supported architecture

With a Node Agent, you need a path from the application pod to that node's Agent, with the receiver port configured properly. Do not assume a load-balanced Service pointing to an arbitrary Agent on another node satisfies this OTLP endpoint model.

Example application env snippet using node IP:

```yaml
env:
  - name: HOST_IP
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://$(HOST_IP):4318
```

This is only the application side. The Agent chart/operator/DaemonSet must also enable the receiver and provide the node port/network path per deployment guidance. Do not copy this block and expect it to create hostPort, receivers, or network policies automatically.

Check every node hosting a test workload:

```text
Which node is the pod scheduled on?
What is the effective HOST_IP?
Does the Agent on that node have the matching receiver?
Can the pod reach the right node port?
Is container/host metadata identified accurately?
```

When a pod reschedules, the local-to-node path must continue working. A successful test on one node does not prove all node pools or OS/architectures share the same configuration.

## 13. Check service, environment, version, and hostname

OTLP resource attributes and the Agent's identification mechanisms jointly determine how data is attached to a service/host. Receiving payloads does not prove all tags are accurate.

Cross-check:

| Attribute/scope | What to check |
| --- | --- |
| Service | Matches the application, not falling back to a default name |
| Environment | Distinguishes dev/staging/prod in queries |
| Version | Matches the running artifact and rollout |
| Host/node | Does not create duplicate hosts or attach to the wrong host |
| Container/resource identity | Sufficient to link workload and infrastructure when needed |

Use supported resource detectors/attributes for the environment; do not invent a convenient hostname if it breaks linkage with the Agent's host.

If existing dashboards rely on Datadog SDK metrics/tags, verify them against the received OTel data. Names, resource mappings, and semantics may differ. [Hostname and Tagging documentation](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

An empty query result may stem from wrong identity or scope rather than missing data. Broaden the search within the test window in a controlled way, then narrow down using actual metadata.

## 14. Understand APM and feature limits when ingesting OTLP

OTLP ingest solves getting telemetry to Datadog. It does not automatically enable runtime capabilities that the upstream SDK does not provide or this pipeline does not support.

Before replacing the Datadog SDK with the upstream OTel SDK, review capabilities the team relies on: Continuous Profiler, Live Debugger, DBM correlation, remote sampling, runtime metrics, or application protection features. These may have different requirements/limits depending on SDK and ingest path. [Datadog and OpenTelemetry Compatibility documentation](https://docs.datadoghq.com/opentelemetry/compatibility/).

Also check the source of APM metrics and where sampling happens. If the SDK already drops part of traffic before export, the Agent cannot recover dropped spans. Do not treat retained/indexed spans as the denominator for all requests without knowing the semantics.

"Seeing a trace in Datadog" is a basic ingest criterion. Migration acceptance also requires accurate identity, no duplicates, accurate metrics, accurate logs, and any mandatory operational features.

## 15. Diagnostics by symptom

| Symptom | Hypothesis to check |
| --- | --- |
| Connection refused | Receiver not loaded, wrong bind address, wrong port, or process not running |
| Timeout | Wrong route/DNS, network policy, overload, or unreachable endpoint |
| HTTP 404 | Base/signal path, proxy, or receiver protocol mismatch |
| HTTP 415/decode error | Unsupported encoding/content type or payload version |
| gRPC error on HTTP port | Mismatched exporter/receiver pair |
| Traces present, metrics missing | Metric exporter/provider, interval, and mapping |
| Traces/metrics present, logs missing | Log source/exporter, two-layer log enablement on Agent, and indexing/search |
| SDK reports export but backend empty | Agent forwarding, site/credentials, query time, and rate/data limits |
| Only some nodes have data | Inconsistent Agent config or app-to-node path |
| Abnormally inflated counts | Two SDKs/exporters or two collection paths for the same signal |
| Wrong tags or duplicate hosts | Resource detector/hostname mapping and Agent scope |

Read exporter and Agent errors within the same time window. A status code from a proxy is not necessarily the Agent's response. An SDK reporting no errors also does not prove data is indexed and searchable in the backend.

Do not use `curl GET /` against the OTLP HTTP port as a complete data test. OTLP requires protocol-compliant requests/methods/payloads; listener health and telemetry ingest are two distinct checks.

## 16. Monitor volume and reliability of the ingest path

After verifying each signal, measure under representative traffic:

- Agent CPU/memory and restarts.
- Export failures, retries, queues/drops if diagnostics expose them.
- Bytes/spans/metric series/log volume within measurable scope.
- Data appearance latency and any missing data in controlled test cases.
- Impact on the application including startup/flush behavior.

Retries and batching do not guarantee zero data loss in every scenario. Queue limits, process exit, receiver overload, or prolonged outages must be accounted for in operational design.

When adding OTLP logs or metrics, clarify which legacy collection paths remain active. Do not sum two request counters with different semantics or mistake duplicate logs for new error requests.

Increases in metric cardinality and span/log volume should tie back to operational questions. Keep a useful tag set, limit dynamic payloads/IDs, and choose explainable sampling/retention at each layer.

## 17. Hands-on exercise

Use a test application with upstream OpenTelemetry instrumentation alongside the Datadog Agent on a supported topology.

Steps:

1. Record SDK/Agent versions, topology, and signals to send.
2. Enable a local HTTP/protobuf receiver and verify the effective Agent configuration.
3. Configure the application to send only traces, generate a new request, and find the trace with accurate metadata.
4. Induce one endpoint/path error in the lab environment, identify it via exporter/receiver evidence, then fix it.
5. Enable metrics, send a measurement with a known value, and verify type/unit/tags.
6. Enable logs on both the Agent and the OTel logging source, emit a synthetic log, and verify no duplicate collection.
7. If using containers/Kubernetes, explain the network path from the app to the same-host/node Agent.
8. Verify service/env/version along with hostname/container identity.
9. Document proven Datadog features and remaining limitations.
10. Observe volume, export errors, and resource impact over a window with representative load.

The exercise succeeds when you can prove each signal flows accurately from SDK to receiver to Datadog, distinguish export errors from receiver/indexing errors, and explain the topology and limitations of OTLP ingestion via the Agent.