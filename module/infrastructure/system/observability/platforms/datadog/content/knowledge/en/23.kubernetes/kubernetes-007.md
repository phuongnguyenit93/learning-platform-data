# Collecting Logs and APM from Application Pods

A pod having logs does not mean it has APM. An Agent with its trace receiver enabled is also not enough for an application to emit traces. To investigate a request from an error in a log down to a slow dependency call, you must properly configure the log path, the trace path, and the correlation metadata.

This lesson uses an illustrative Java application on Linux Kubernetes: the application writes JSON logs to stdout, the Datadog Agent reads logs on the node, and the Java tracing SDK sends traces to the Agent over a Unix Domain Socket. Configuration pieces are clearly separated so you can swap in the runtime or instrumentation mechanism suited to your environment.

## 1. Two Independent Collection Paths, One Investigation Context

```mermaid
flowchart LR
    R[Request to application] --> A[Process inside app container]
    A --> J[JSON log to stdout/stderr]
    J --> K[Log files managed by runtime/Kubernetes]
    K --> L[Datadog Logs Agent on node]
    A --> S[Tracing SDK]
    S --> U[Unix Domain Socket of Agent on same node]
    U --> T[Datadog Trace Agent]
    L --> D[Datadog logs]
    T --> P[Datadog APM]
    D -. env, service, version and trace context .-> P
```

Kubernetes handles container stdout/stderr and stores logs per node/runtime configuration; centralized logging requires a dedicated collector component. [Kubernetes logging architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/).

| Path | Data Producer | Receiver Near Application | Specific Prerequisites |
|---|---|---|---|
| Logs | Logging framework or stdout/stderr | Chosen Logs Agent/collector | Log source, read permissions, discovery |
| APM | Tracing SDK/instrumentation | Agent trace receiver | SDK loaded and endpoint reachable |
| Correlation | Request context and metadata | Datadog pipeline and UI | IDs written/parsed accurately, data available |

Do not modify both paths simultaneously just because one side lacks data. Identify which path is missing and verify stage by stage from the producer.

## 2. Scope and Prerequisites of the Example

The example assumes:

- The Datadog Agent is already deployed on the nodes to observe.
- The Agent sends data to the right organization and Datadog site.
- The Agent namespace is `observability`.
- The application namespace is `payments`.
- The application has a team-managed image.
- The image holds the app at `/app/checkout.jar` and the Datadog Java agent at `/opt/datadog/dd-java-agent.jar`.
- Compatible versions of the Java SDK and logging dependencies are chosen.
- The environment allows the application to access UDS via the corresponding mount config.

This is an implementation example, not a public sample image to pull as-is. Replace the image, paths, and test endpoints for your actual application.

| Responsibility | Typical Owner |
|---|---|
| Agent, socket, node log read permissions | Platform |
| Image, logging, instrumentation | Application |
| Tags, filtering, retention | Application and Operations |
| Datadog credentials | Secret management team |
| Verification and troubleshooting | Joint effort between teams |

In environments restricting `hostPath` or using other collection mechanisms such as managed/serverless platforms, select a platform-supported connection path. Do not assume every cluster allows this Linux UDS pattern.

## 3. Enabling Logs and the Trace Receiver on the Agent

Choose the schema matching how your Agent is managed; do not apply both snippets below simultaneously as two new deployments.

### If Using Datadog Operator

Fragment to merge into the existing `DatadogAgent`:

```yaml
spec:
  features:
    logCollection:
      enabled: true
      containerCollectAll: false
    apm:
      enabled: true
      unixDomainSocketConfig:
        path: /var/run/datadog/apm.socket
```

### If Using the Agent Chart Directly

Fragment in values for the `datadog/datadog` chart:

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: false
  apm:
    socketEnabled: true
    hostSocketPath: /var/run/datadog/
    socketPath: /var/run/datadog/apm.socket
```

Datadog supports sending traces over UDS, TCP, or a Kubernetes Service and recommends UDS for suitable environments. The application SDK must still be installed and configured to create/send traces. [Kubernetes APM trace collection](https://docs.datadoghq.com/containers/kubernetes/apm/).

For logs, disabling collect-all means only sources with explicit log configuration are collected. [Kubernetes log collection](https://docs.datadoghq.com/containers/kubernetes/log/).

### Checks After Changing Configuration

- The Agent on the node hosting the target workloads/containers is healthy.
- Log collection is enabled.
- The trace receiver is listening on the selected socket.
- The actual host directory and socket path match the application side.
- Active filters do not exclude the test workload.
- No second Agent set is unintentionally collecting from the same sources.

These fragments do not replace credentials, site, or the rest of the existing configuration. Apply through the proper management source to prevent reconciliation from overwriting temporary edits.

## 4. The Application Must Actually Be Instrumented

Three common approaches:

| Approach | Where Managed | Key Points to Confirm |
|---|---|---|
| Single Step Instrumentation | Agent/platform policy | Is the workload in scope and is the runtime supported? |
| Local SDK injection | Pod labels/annotations | Are new pods mutated and is the library loaded? |
| SDK packaged in image | Application build and startup | Are artifact, path, and startup order right? |

Datadog recommends SSI when appropriate; manual setup remains documented for cases needing self-managed SDKs. For Java, tracing requires loading `dd-java-agent.jar` via a supported mechanism such as `-javaagent`. [Tracing Java applications](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/java/).

In the main example, the image and startup command own instrumentation. Do not simultaneously ask another injection mechanism to inject an extra SDK into the same process.

An environment variable like `DD_SERVICE=checkout` only sets identity configuration. It does not install the SDK, instrument the HTTP framework, or generate spans.

### The SDK Needs Work to Observe

After startup, send requests or run an instrumented task. A startup log stating "tracer initialized" proves the SDK started, not that a trace reached Datadog.

Frameworks and libraries vary in support levels. If HTTP requests have spans while a custom library call lacks spans, check integration coverage before concluding the export path is broken.

## 5. Choosing How the Pod Connects to the Agent

### UDS in This Example

The application uses:

```text
DD_TRACE_AGENT_URL=unix:///var/run/datadog/apm.socket
```

The Pod must see the corresponding socket on the node where it runs. The Agent on that node must create and listen on the socket, and filesystem permissions must allow the app process to access it.

Do not use `http://localhost:8126` solely because the Agent runs in the same cluster. In a standard pod, `localhost` belongs to the pod's network namespace and does not automatically route to the node Agent.

### Other Options

| Option | Typical App Config | Receiver Requirement |
|---|---|---|
| UDS | `DD_TRACE_AGENT_URL=unix://...` | Matching socket and mount |
| Host IP + TCP | `DD_AGENT_HOST` from `status.hostIP` | Agent accepts TCP and network path permitted |
| Kubernetes Service | Endpoint/DNS per chosen config | Matching Service, endpoints, and receiver |
| Admission Controller | Injects URL/host and volumes | Right webhook, scope, and mode |

Datadog Admission Controller supports communication modes such as socket, hostip, and service; it can inject the required environment variables and volumes into new pods. [Datadog Admission Controller](https://docs.datadoghq.com/containers/cluster_agent/admission_controller/).

Pick one primary path to verify. Do not add multiple endpoint variables with conflicting values hoping the SDK picks the right one.

The Agent trace protocol path in this example is not an OTLP endpoint. Do not change the socket URL to port 4318 without also switching the SDK and receiver to a separate OTLP architecture.

## 6. Consistent Metadata Before Sending Data to Datadog

The example uses:

```text
env = staging
service = checkout
version = 2026.11.29
```

Datadog Unified Service Tagging uses these three reserved tags to link and compare telemetry across traces, logs, and metrics. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

In Kubernetes, set labels on the pod template and pass corresponding values into the SDK. You can use the Downward API to read labels instead of maintaining duplicate strings in environment variables.

| Metadata | Purpose |
|---|---|
| env | Separate environments |
| service | Logical service group |
| version | Compare releases |
| namespace/pod/container | Identify instance and placement |
| trace ID/span ID | Link a specific request when context exists |

A shared `service` does not replace trace IDs. It narrows down the dataset, but cannot pinpoint which log belongs to which request.

Do not put request IDs, customer IDs, or unbounded values into pod labels as general tags. Choose bounded, purposeful metadata.

## 7. Illustrative Deployment for the App Container

The following manifest shows the pieces needed to make logs, tags, Java startup, and UDS clear:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: payments
  labels:
    app: checkout
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout
    tags.datadoghq.com/version: "2026.11.29"
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout
        tags.datadoghq.com/version: "2026.11.29"
      annotations:
        ad.datadoghq.com/app.logs: >-
          [{"source":"java","service":"checkout"}]
    spec:
      containers:
        - name: app
          image: registry.example.com/apps/checkout:2026.11.29
          command: ["java"]
          args:
            - "-javaagent:/opt/datadog/dd-java-agent.jar"
            - "-jar"
            - "/app/checkout.jar"
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
            - name: DD_TRACE_AGENT_URL
              value: unix:///var/run/datadog/apm.socket
            - name: DD_LOGS_INJECTION
              value: "true"
          volumeMounts:
            - name: datadog-apm
              mountPath: /var/run/datadog
      volumes:
        - name: datadog-apm
          hostPath:
            path: /var/run/datadog
            type: Directory
```

The example image registry is not a public artifact to run verbatim. Add probes, resources, and security settings suited to real applications; do not blindly copy operational fields from a telemetry example.

### Mount Prerequisites

`type: Directory` requires the directory to already exist on the node. The Agent must be configured beforehand and running on the node where the application is scheduled.

Mounting the directory does not prove the socket exists, a receiver is listening, or connection permissions are valid. Cross-check against the Agent's effective configuration.

Do not place the Datadog API key into this Deployment just to send traces to the Agent. Intake credentials are managed by the Agent per the chosen architecture.

### Annotation Must Match Container Name

The key `ad.datadoghq.com/app.logs` references the container named `app`, not the image or Deployment name. For a Deployment, annotations must be inside `spec.template.metadata` to appear on Pods. [Autodiscovery log annotations](https://docs.datadoghq.com/containers/kubernetes/log/#autodiscovery-annotations).

If you rename the container to `checkout-api`, update the annotation accordingly. Changing the image tag does not change the container name.

## 8. Standardizing JSON Logs in the Application

A log event should be a single JSON record containing message, severity, and necessary context. Stack traces should be formatted inside the same event rather than split into unrelated lines.

Datadog documents JSON configurations for Java logging frameworks to preserve event structure and MDC. [Java log collection](https://docs.datadoghq.com/logs/log_collection/java/).

Logback example using an encoder whose compatible dependency has been added to the app:

```xml
<configuration>
  <appender name="JSON_STDOUT"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
  </appender>

  <root level="INFO">
    <appender-ref ref="JSON_STDOUT"/>
  </root>
</configuration>
```

This is a logger configuration example; it does not install the encoder library. If the image lacks the dependency, logger initialization can fail and alter application behavior.

Verify the actual encoder outputs MDC fields in the expected structure. Do not assume every JSON layout automatically emits all correlation identifiers.

### Illustrative Log Event

```json
{
  "message": "Checkout validation failed",
  "level": "ERROR",
  "checkout.result": "rejected",
  "dependency": "inventory",
  "dd.trace_id": "<TRACE_ID_AS_STRING>",
  "dd.span_id": "<SPAN_ID_AS_STRING>"
}
```

IDs are shape placeholders; never hardcode them into the application. Real values must come from the active tracing context.

Do not build JSON strings manually by concatenating unescaped messages or exceptions. Use a proper logging framework/serializer.

### stdout/stderr vs. Container Files

If the application writes only to an internal file, `kubectl logs` may not show it and this example's stdout pipeline will not collect it.

File collection can be designed using appropriate mounts/sidecars/collectors, but treat it as a separate path. Do not both tail the file and collect stdout containing the same events unless duplicate records are acceptable.

## 9. Correlating Logs with Traces Requires Context and Proper Parsing

The Java tracer supports injecting correlation identifiers into supported logging frameworks. Without an active span, do not expect every log to have a valid trace ID. [Correlating Java logs and traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Check four stages:

1. A span is active when the log is emitted.
2. The logger/bridge receives the right correlation context.
3. The JSON layout writes identifiers as fields.
4. The pipeline recognizes the trace/span attributes properly.

Setting `DD_LOGS_INJECTION=true` does not configure the whole logger or log collection. Nor does it automatically propagate context across every asynchronous task.

### Keep Identifiers as Strings

Trace IDs and span IDs are not numbers for arithmetic. Keep them in the format produced by the SDK and expected by parsers, avoiding numeric conversions that lose precision or alter representation.

If a pipeline renames or nests fields, reserved attribute mappings must match the actual field paths. Do not hardcode IDs or truncate them just to make two screens look similar.

### Why Do Logs Exist Without Linked Traces?

Possible causes:

- The log was emitted outside a span.
- Context was lost when switching executors/threads.
- Fields were not parsed or remapped properly.
- The trace was not exported, kept, or within the query window.
- The query filters the wrong environment/service/version.
- The log and trace belong to two different requests.

Do not take missing correlation as proof that both logs and APM are completely broken. Check each dimension separately: does data exist, and then does linking work.

## 10. Admission Controller and Injection as Alternatives to Manual Bootstrap

If a team chooses local SDK injection, the workload needs the right labels/annotations and Pods must be newly created for mutation to apply.

Pod template snippet for Java:

```yaml
metadata:
  labels:
    admission.datadoghq.com/enabled: "true"
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout
    tags.datadoghq.com/version: "2026.11.29"
  annotations:
    admission.datadoghq.com/java-lib.version: "<APPROVED_SDK_IMAGE_TAG>"
```

This is an alternative to loading `-javaagent` directly in the image as in the main example. Choose a real version matching your repository and SDK compatibility. Do not deploy placeholders verbatim.

Local injection uses the Admission Controller to add SDKs and configs at the pod level; SSI manages instrumentation more broadly through platform policy. [Local SDK injection](https://docs.datadoghq.com/tracing/guide/local_sdk_injection/).

### Checking the Pod After Mutation

Inspect effective init containers, volume mounts, environment, and command/args. The source manifest does not show everything an admission webhook can inject into the Pod.

Seeing `DD_TRACE_AGENT_URL` injected does not prove the SDK loaded. Conversely, having the SDK present with a wrong URL/mount still fails to send traces.

If the platform already enables SSI or OpenTelemetry Operator injection, establish instrumentation ownership before adding manual bootstrap. The goal is one chosen and verified instrumentation path per process.

## 11. Log Scope in Multi-Container Pods

A pod may have an app, a proxy, and a helper container. With collect-all disabled and annotation `app.logs`, the example intentionally configures logs only for the `app` container.

| Container | Source to Define | Question |
|---|---|---|
| app | Per runtime/app | Business errors and requests |
| proxy | Per proxy type | Upstream/downstream and network |
| helper | Per function | Does it emit operationally useful data? |
| log forwarder | Per pipeline | Is it duplicating another source? |

Do not give every container `source: java` merely because it lives in a Java application pod. `source` drives parsing/pipelines; `service` identifies the logical service.

If proxy logs are needed, declare a dedicated config for that container. If using exclusions, confirm they do not unintentionally exclude the app container in the same pod.

Log filters can override explicit collection config. A new logs annotation does not automatically re-enable a workload matched by an exclusion rule. [Log discovery filtering](https://docs.datadoghq.com/containers/kubernetes/log/#filtering).

## 12. Verifying Logs from Source to Datadog

Start with a fresh log carrying a safe, recognizable marker emitted during a test request.

### On Kubernetes

```bash
kubectl get pods -n payments -l app=checkout -o wide
kubectl logs -n payments <APPLICATION_POD> -c app --since=10m
```

Pick the Pod that actually handled the test request. With multiple replicas, inspecting one pod at random may miss the target log.

Verify:

- Is a fresh event present?
- Is it valid JSON with one event per chosen structure?
- Are severity, message, and correlation fields present?
- Are duplicate logs emitted by multiple appenders?

### On the Agent

Find the Agent running on the same node as the application Pod, then inspect status and log collection sources as supported by your installation.

```bash
kubectl get pods -n observability -o wide
kubectl exec -n observability <AGENT_POD> -c agent -- agent status
kubectl exec -n observability <AGENT_POD> -c agent -- agent configcheck
```

Container/binary names must match the real deployment. Do not assume every Agent shares identical container structure.

### In Datadog

Use a timeframe after the test and a filter such as:

```text
env:staging service:checkout
```

Cross-check the marker message, namespace, pod/container, version, timestamp, and severity. Finding old logs does not prove the new path is updating.

If `kubectl logs` shows no events, fix application logging first. If the source has logs yet Datadog lacks them, step through discovery, filters, file permissions, and export.

## 13. Verifying APM Stage by Stage

| Stage | Evidence |
|---|---|
| SDK loaded | SDK startup/configuration diagnostics |
| Instrumentation creates spans | Test request traverses supported framework/operations |
| SDK to Agent | No connection errors, receiver accepts payloads |
| Agent to backend | No auth/egress errors, fresh data arrives |
| UI/query | Accurate service/environment/version |

### Testing with a Meaningful Request

Pick a business endpoint or a test endpoint exposed by the app. A health endpoint might not be instrumented or might be filtered, so do not default to it as proof of full APM.

You can port-forward to send a test request when allowed by the environment:

```bash
kubectl port-forward -n payments deployment/checkout 8080:8080
```

Then call a real application endpoint from the test machine. Do not assume an illustrative path always exists.

A small test suite:

1. Successful request.
2. Controlled slow dependency request.
3. Deliberate error request in learning/staging environment.
4. Log emitted inside the error request's context.
5. If async is used, one cross-thread task observed.

You do not need to trigger production errors to accept a pipeline.

### In APM

Locate the `checkout` service in `staging` at the right version. Pick a test request and verify the server span, dependency call, timing, and expected error details.

Span count does not equal request count. One request produces multiple spans; sampling and retention layers also affect which traces are kept.

Do not use one successful trace to claim complete coverage across all HTTP clients, database drivers, and background workers.

## 14. Investigating an Error Using Logs and Traces

An illustrative investigation flow:

```mermaid
flowchart TD
    E[Checkout reports errors] --> L[Find error logs by service and time]
    L --> C[Check trace context]
    C --> T[Open linked trace]
    T --> D[Inspect slow or failing dependency span]
    D --> H[Cross-check pod, container, and node]
    H --> R[Form and test hypothesis]
```

For example, a log reads `inventory validation failed`. The trace shows checkout waited on inventory for 1.8 seconds out of 2 seconds total. Checkout container CPU is not high.

A reasonable hypothesis points to dependency latency, connection pool, or network, rather than concluding CPU starvation solely from a slow request.

Distinguish:

- What the application message states.
- What scope the span timing measures.
- Whether error status was recorded as expected.
- What pressure the process/container experienced at that time.
- Whether traces/logs carry enough context to link the exact request.

Keep query links with fixed timeframes in incident notes. A screenshot without scope is rarely enough for someone else to re-verify.

## 15. Troubleshooting by Symptom

| Symptom | Check First | Next Step |
|---|---|---|
| No logs in stdout | Logger config, file/console target | Fix producer before collector |
| Stdout present, missing in Datadog | Logs enabled, annotation, filters | File access, Agent source, and export |
| No traces | Is SDK loaded, is there traffic? | Coverage and receiver |
| Tracer reports socket not found | Node, directory, and socket path | Agent receiver, actual mount |
| Permission denied over UDS | UID/GID, socket permissions, policy | Adjust per security model |
| Tracer uses localhost | Actual endpoint | Choose right UDS/hostIP/service |
| Logs and traces exist but unlinked | Active context, JSON fields | Parsing, reserved attributes, sampling |
| Duplicate traces | Overlapping SDK/injection/exporters | Choose instrumentation owner |
| Duplicate logs | Appenders, stdout/file, routers | Keep one source path per design |
| Only some replicas report data | Specific pod/node, rollout | Config/mutation and per-node Agent |
| Data lands in wrong service | Tags/log config/SDK env | Standardize metadata |
| Last events lost on restart | Buffering and shutdown | Lifecycle and proper flush |

Datadog troubleshooting emphasizes checking Agent state, log settings, and deployment environment when data is missing. [Container troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

Do not disable TLS verification or open the entire network just to test an unclassified failure. For UDS, DNS/TCP are not the first stop for a local socket error; for TCP/service, also examine routing and network policies.

## 16. Managing Sensitive Data and Collection Cost

Logs and traces can carry request attributes, URLs, exceptions, or business payloads. Set policy at the source before collecting.

| Data | Suitable Choice for Lab |
|---|---|
| Processing result | Bounded set success/failure/rejected |
| Dependency | Known service name or role |
| Tokens/passwords | Do not log |
| Full payment body | Do not log by default |
| URLs with customer IDs | Normalize routes and sensitive data |
| Message marker | Synthetic, bounded value |

Do not inject the Datadog API key into logs to prove configuration worked. Do not print full environments or Agent configurations containing credentials in CI.

### Measuring Collection Volume

Track log volume per container/source, span counts per workload, and Agent/SDK resource consumption. Compare against throughput to distinguish traffic growth from duplicate collection.

If health logs generate noisy low-value lines, review source config or appropriate filters. If trace volume doubles after a rollout, check for overlapping instrumentation before lowering sampling to mask symptoms.

Collection tuning should preserve data needed for errors, latency, and operations. Reducing volume alone does not prove a pipeline is better.

## 17. Rollout and Pod Lifecycle

Changing the pod template triggers a workload rollout. Mutation/injection applies to new Pods; existing Pods do not gain newly added init containers or mounts on their own.

A practical rollout plan:

1. Record baseline configuration and current SDK/image versions.
2. Test a single canary replica along the intended data path.
3. Verify logs, traces, tags, and correlation.
4. Measure impact on startup, CPU, memory, and latency.
5. Expand based on evidence.
6. Update owner and rollback documentation.

Do not change Agent chart, SDK major version, log format, and network mode simultaneously without a way to isolate each change.

### End-of-Lifecycle Data

Tracing SDKs and logging frameworks may buffer data. Applications need graceful shutdown and adequate time to flush pending data.

Do not assume every log written to an appender is durably stored, or every finished span reached the backend. When validating, test short requests, pod restarts, and shutdowns as permitted by the environment.

When switching from collect-all to selective collection, record the change timestamp. Historical data may remain; data never collected during an excluded window does not reappear on rollback.

## 18. Case Study: Logs Present Yet No APM

The checkout team enables Agent logs and the `app.logs` annotation. Log Explorer displays the app's JSON logs. They add `DD_SERVICE`, `DD_ENV`, and `DD_VERSION`, yet see no APM service.

### Investigation

The image startup command is merely:

```text
java -jar /app/checkout.jar
```

There is no tracing SDK bootstrap and no injection mechanism enabled for the workload. Thus, the log path works while no span producer exists.

### Resolution

The team chooses a supported instrumentation method, confirms the receiver/endpoint, and sends test requests. Only after traces appear do they verify log correlation.

Adding only the endpoint variable without loading the SDK still leaves traces missing. Loading the SDK without mounting the socket shifts the failure to the app–Agent connection stage.

### Completion Evidence

- SDK loaded exactly once.
- Test requests produce traces.
- Fresh logs continue arriving.
- Consistent metadata.
- A log emitted during a request links to the trace via real context.
- Workload and Agent show no unhandled export errors.

## 19. Hands-On Exercise

Use an application with a test endpoint and known logging/tracing mechanisms.

Prepare:

| Deliverable | Contents |
|---|---|
| Diagram | Separate log and trace paths |
| Agent config | Logs enabled and receiver in right mode |
| Pod config | Tags, log annotation/source, endpoint, and mounts |
| Instrumentation | SDK/injection owner and version |
| Log format | JSON with context fields |
| Test suite | Success, error, slow, and async if applicable |
| Evidence | Fresh log, fresh trace, and one correlated pair |
| Limitations | Filtering, sampling, lifecycle, and missing data |
| Rollback | Pre-change config/image and owner |

Deliberately introduce one configuration error in your learning environment, such as a mismatched container name in the annotation or a mismatched socket path. Predict which signal disappears before testing and prove the other half of the pipeline still operates.

A well-accepted pipeline answers: what produces data in the pod, where the Agent reads/receives it, which metadata links the signals, and what evidence proves a real request can be investigated from log to trace.
