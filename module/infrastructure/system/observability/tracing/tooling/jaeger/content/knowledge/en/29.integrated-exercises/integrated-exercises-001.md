# Deploying Jaeger v2 and Observing the First Trace from a Java Application

In this hands-on exercise, you will run Jaeger v2 locally, configure a Java application to send traces via OpenTelemetry Protocol (OTLP), generate requests, and find the first trace in the Jaeger UI. The goal is to observe the entire path of a span: the application creates a span, the Java agent exports the data, Jaeger receives and stores the trace, and the Query service returns the data to the UI.

Jaeger v2 uses a component and pipeline architecture based on the OpenTelemetry Collector. Therefore, you need to distinguish the OTLP port used for receiving traces from the Query/UI HTTP port used for viewing traces. This lab uses in-memory storage to learn the data flow; traces are lost when the Jaeger process restarts. Do not use this configuration for production.

## 1. Expected Outcomes

After completing this exercise, you can:

- Start a local Jaeger v2 instance.
- Distinguish between OTLP/gRPC, OTLP/HTTP, and the Query UI.
- Attach the OpenTelemetry Java agent to a Java application with a supported framework.
- Configure the service name and OTLP endpoint using environment variables.
- Send requests to generate a server span.
- Search for traces by service and time range in the Jaeger UI.
- Read trace ID, span ID, operation, duration, status, and resource attributes.
- Diagnose common errors when traces do not appear.

## 2. Lab Architecture

~~~text
Java application
  |
  | OpenTelemetry Java agent
  v
OTLP/HTTP :4318
  |
  v
Jaeger v2 receiver
  |
  v
batch processor
  |
  v
jaeger_storage_exporter
  |
  v
in-memory storage
  |
  v
Jaeger Query service :16686
  |
  v
Jaeger UI
~~~

| Port | Function | Usage |
|---|---|---|
| 4317 | OTLP over gRPC | Applications send traces over gRPC |
| 4318 | OTLP over HTTP/protobuf | Applications send traces over HTTP |
| 16686 | Jaeger Query/UI HTTP | Open the UI and query traces |

The application in this lab sends OTLP/HTTP to port 4318. The browser opens the Jaeger UI on port 16686. Do not configure the Java agent to send traces to port 16686 because that is the Query/UI port, not an OTLP receiver.

## 3. Preparing the Environment

You need Docker Engine or Docker Desktop, a JDK compatible with the Java application, a Java application with an HTTP endpoint, and permission to download the OpenTelemetry Java agent from the official release source. Local ports 16686, 4317, and 4318 must not already be occupied by other applications.

~~~powershell
docker version
java -version
~~~

If using Maven, identify the path to the built JAR. This lab does not require adding any Jaeger-specific client library when using the Java agent.

Choose a Jaeger v2 release and an OpenTelemetry Java agent release compatible with your JDK and framework. Pin a specific tag instead of using a floating tag. Record the Jaeger image tag, Java agent version, and Java runtime so the results can be reproduced. Replace the placeholders in the following commands with the chosen releases.

## 4. Creating the Local Jaeger v2 Configuration

Create the `jaeger-v2.yaml` file in your working directory:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory: {}
  jaeger_query:
    storage:
      traces: local_memory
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
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

This illustrative configuration creates a memory backend named `local_memory`, enables the Query HTTP endpoint, and connects the OTLP receiver through a batch processor to the storage exporter. Component IDs must match between the declaration section and the pipeline. Schema, component availability, and fields may vary across Jaeger v2 releases or custom distributions; if the chosen image does not recognize a field, check the sample configuration for that exact release instead of guessing other component names.

The memory backend keeps traces only in RAM. Restarting or recreating the container causes data loss. The goal here is to verify the OTLP-to-Query-UI path, not to practice durability.

## 5. Starting Jaeger v2 with Docker

In PowerShell, enter the chosen image tag and run the container with the configuration you just created:

~~~powershell
$jaegerVersion = Read-Host "Enter the chosen Jaeger v2 image tag"
$jaegerImage = "jaegertracing/jaeger:" + $jaegerVersion
$jaegerConfig = (Resolve-Path .\jaeger-v2.yaml).Path
docker run --rm --name jaeger-v2 -p 16686:16686 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$jaegerConfig,target=/etc/jaeger/config.yaml,readonly" $jaegerImage --config=/etc/jaeger/config.yaml
~~~

This command keeps the container in the foreground to view startup logs. Depending on the image release, the entrypoint or the way configuration is passed may differ; verify the config flag in the documentation for the chosen image. If startup reports an unknown component or invalid configuration, check whether the image packages `jaeger_storage`, `jaeger_query`, `jaeger_storage_exporter`, and the corresponding memory backend.

In another terminal, verify the container and open the UI:

~~~powershell
docker ps --filter "name=jaeger-v2"
docker port jaeger-v2
~~~

~~~text
http://localhost:16686
~~~

Being able to open the UI only confirms that the Query/UI endpoint is working; it does not prove that the OTLP receiver has received any spans.

## 6. Downloading the OpenTelemetry Java Agent

The Java agent automatically instruments supported frameworks and libraries, such as certain HTTP servers/clients, JDBC, and messaging libraries. This lets you generate spans without adding a Jaeger-specific SDK to the application code.

Download the agent from the official OpenTelemetry Java instrumentation release page. PowerShell example:

~~~powershell
$agentVersion = Read-Host "Enter the chosen OpenTelemetry Java agent version"
$agentUrl = "https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/download/v" + $agentVersion + "/opentelemetry-javaagent.jar"
Invoke-WebRequest -Uri $agentUrl -OutFile .\opentelemetry-javaagent.jar
~~~

Verify the downloaded file and record the version/checksum according to your organization's supply-chain procedure. Do not download the agent from untrusted mirrors or use a version incompatible with the Java runtime.

## 7. Preparing the Java Endpoint

If you already have a Java application, choose a simple HTTP endpoint that can be called repeatedly and returns a successful response. Spring Boot application example:

~~~java
@RestController
class DemoController {
    @GetMapping("/hello")
    String hello() {
        return "hello from Java";
    }
}
~~~

This is an illustrative controller snippet; it must live inside a Spring Boot application with the web starter and appropriate startup configuration. The Java agent can create a server span if the framework/server version is supported.

To observe multiple spans in the same trace, you can also call a downstream service using an HTTP client or query a database through an agent-supported library. If you only have a simple endpoint, the first trace may contain only a single server span; that is sufficient to verify OTLP ingestion.

## 8. Configuring the Java Agent to Send OTLP/HTTP

Run the application from a terminal with the following environment variables:

~~~powershell
$env:OTEL_SERVICE_NAME = "orders-java"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=local,service.version=1.0.0"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4318"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "http/protobuf"
$env:OTEL_TRACES_EXPORTER = "otlp"
$env:OTEL_METRICS_EXPORTER = "none"
$env:OTEL_LOGS_EXPORTER = "none"
java -javaagent:.\opentelemetry-javaagent.jar -jar .\target\orders.jar
~~~

Replace the JAR path with your application's actual artifact. `OTEL_SERVICE_NAME` sets the service name; `OTEL_RESOURCE_ATTRIBUTES` adds environment and version; `OTEL_EXPORTER_OTLP_ENDPOINT` specifies the base endpoint; `OTEL_EXPORTER_OTLP_PROTOCOL` selects HTTP protobuf; and `OTEL_TRACES_EXPORTER` enables the trace exporter.

For OTLP/HTTP, the Java agent uses the base endpoint and appends the appropriate signal path, typically sending traces to `/v1/traces`. Do not manually append `/v1/traces` to this generic endpoint variable. If using a trace-specific endpoint variable, check the URL rules of the Java agent release you are running.

## 9. Calling the Endpoint to Generate Traces

Once the Java application has started, call the endpoint from another terminal. Adjust the port and path to match your actual application:

~~~powershell
curl.exe -i http://localhost:8080/hello
~~~

Send several requests to have data that is easy to find:

~~~powershell
1..5 | ForEach-Object { curl.exe -sS http://localhost:8080/hello }
~~~

Each successful request can create a server span. If the application calls a downstream service or an instrumented database, the trace may include additional client spans and spans on the target service.

## 10. Finding the First Trace in the Jaeger UI

Open `http://localhost:16686`. On the Search page:

1. Select the service `orders-java`.
2. Select a recent time range, such as `Last 15 minutes`.
3. If needed, select the operation corresponding to the endpoint.
4. Click `Find Traces`.
5. Open a result whose timestamp matches when you just called the endpoint.

If the service does not appear, Jaeger may not have received any spans with that service name yet. If the service appears but there are no traces in the time range, check the time range, operation filter, sampling, and ingestion.

## 11. Reading the Trace and Verifying Spans

When opening the trace, check:

- Trace ID: the shared identifier of the trace.
- Service name: must be `orders-java` as configured.
- Operation name: reflects the HTTP route or operation created by instrumentation.
- Span kind: the server span represents the incoming request to the application.
- Start time and duration: matches the time the request was sent.
- Status: `OK` or `ERROR` depending on the processing outcome.
- Attributes: HTTP method, route, status code, and resource metadata if provided by instrumentation.
- Parent/child: accurate if the application calls downstream services.

Span names and semantic conventions may vary by instrumentation/version. Use the actual data in the trace to understand how the application is instrumented.

~~~text
Trace: orders-java request
|
+-- SERVER  GET /hello
    service.name = orders-java
    http.request.method = GET
    status = OK
    duration = ...
~~~

If the endpoint calls downstream dependencies:

~~~text
Trace: orders-java request
|
+-- SERVER  GET /orders/42
    |
    +-- CLIENT  GET inventory-service
    |
    +-- CLIENT  SELECT order
~~~

This diagram is illustrative only. Specific spans depend on the HTTP client, JDBC driver, framework, and instrumentation in use. If child spans are missing, check whether the library is instrumented by the agent and whether context propagation is working.

## 12. Using OTLP/gRPC Instead of HTTP

If you want to use gRPC, change the Java agent configuration:

~~~powershell
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
~~~

| Protocol | Local endpoint |
|---|---|
| http/protobuf | http://localhost:4318 |
| grpc | http://localhost:4317 |

Do not use the `http/protobuf` protocol with the gRPC port or the `grpc` protocol with the HTTP port. If deploying with TLS, the endpoint scheme and certificate trust must match the receiver configuration. This local lab uses unencrypted HTTP only to reduce configuration steps; do not apply it directly over untrusted networks.

## 13. Running the Application in Docker or Kubernetes

If the Java application runs in another container, `localhost` inside the application container points to that container itself, not the Jaeger container. With Docker Desktop, you can use `host.docker.internal` if Jaeger publishes the OTLP port to the host. If both containers are on the same Docker network, use the service/container name resolvable via DNS in that network, such as `http://jaeger-v2:4318`.

In Kubernetes, use the Jaeger/Collector Service name:

~~~text
http://jaeger.observability.svc.cluster.local:4318
~~~

The Service name, namespace, and port must match the actual manifests. If the deployment separates the receiver/collector from the Query service, the OTLP endpoint must point to the receiver Service. The Query UI can be exposed via a separate Ingress.

Check Service ports/targetPorts, Pod readiness, NetworkPolicy, DNS, TLS, and authentication. Do not use `localhost` if the receiver runs in another Pod.

## 14. Troubleshooting: No Traces Visible

| Symptom | Possible cause | How to check |
|---|---|---|
| UI does not open | Query service is not running or port 16686 is not published | Check container logs and port mapping |
| UI opens but no service appears | No spans sent or wrong endpoint | Check Java agent startup and OTLP endpoint |
| Connection refused to 4318 | Receiver is not listening or port is not published | Check receiver config and Docker port |
| HTTP/protocol error | Protocol does not match port | Use `http/protobuf` with 4318 or `grpc` with 4317 |
| Service exists but no traces | Wrong time range/filter or sampling | Expand the time range and check the sampler |
| Trace has only one span | Only server request instrumentation is active | Check downstream client/JDBC instrumentation |
| Incorrect service name | `OTEL_SERVICE_NAME` was not applied | Check the Java process environment |
| Traces appear late | Batching, retry, or storage visibility | Check exporter/receiver logs and re-query |
| 404 at OTLP endpoint | Wrong path sent or Query port used by mistake | Check endpoint and signal-specific path |

## 15. Troubleshooting the Java Agent

Check in the following order:

1. The agent file exists and is a valid JAR.
2. The JVM command includes the `-javaagent` argument pointing to the correct file.
3. The agent version is compatible with the JDK.
4. The framework/server/library has supported instrumentation.
5. The endpoint is called after the application has started.
6. The environment variables are present in the Java process.
7. Agent logs do not report instrumentation or exporter failures.
8. The sampling policy retains the trace.

If the application runs under a service manager, container, or IDE, the environment variables must be set in the proper process context. Setting variables in one terminal does not update a process that was already started earlier.

## 16. Trace Exists but Child Spans Are Missing

A server span may be generated automatically while child spans do not appear because:

- The HTTP client or JDBC driver is not instrumented by the agent.
- The library is not in the list of supported instrumentations.
- Context propagation is lost across threads or async boundaries.
- The downstream request is not actually invoked.
- Child spans are filtered or sampled differently than expected.
- The downstream service does not export traces.

Correlate logs from both services, inspect W3C trace context propagation, and verify that the trace ID is passed in headers. A multi-service trace appears complete only when all participating services are instrumented and send spans to a queryable tracing backend.

## 17. Extended Exercises

**Generate an error trace:** create a test endpoint that returns HTTP 500 or throws a controlled exception. Check the span status, HTTP status attribute, and exception event if provided by instrumentation.

**Add a downstream call:** have the endpoint call an HTTP service or a database. Inspect parent-child spans, service names, and the duration of each dependency.

**Stop Jaeger briefly:** in the local lab, stop the container and send requests from the application. Observe exporter retry/failure logs. Start Jaeger again and inspect new traces. With the memory backend, old data is lost when the container is recreated; do not expect pre-restart traces to reappear automatically.

**Compare OTLP HTTP and gRPC:** send the same workload using both protocols, verifying the port, exporter protocol, and resulting traces. Restart the application after changing environment variables so the process picks up the new configuration.

## 18. Moving from a Local Lab to a Shared Environment

The local memory configuration is suitable for learning and verifying connectivity. Before deploying for a team:

- Choose a storage backend with appropriate durability and retention.
- Separate receiver, Query, and storage according to required topology/scale.
- Enable TLS and authentication at appropriate network boundaries.
- Restrict access to the Query UI/API.
- Configure resource requests/limits and autoscaling according to load.
- Monitor receiver, processor, exporter, storage, and Query metrics.
- Design sampling intentionally.
- Verify backups, retention, and recovery.
- Manage secrets outside public configuration files.
- Pin Jaeger image and Java agent versions.

Do not expose the OTLP receiver or Query API to the Internet without network and identity protection. Traces can contain sensitive information in attributes, events, and exceptions.

## 19. Cleaning Up the Lab Environment

When finished, stop Jaeger:

~~~powershell
docker stop jaeger-v2
~~~

A container run with `--rm` is removed after stopping. Keep the configuration file and Java agent if you need to reproduce the lab; if deleting them, follow workspace policy.

## 20. Checklist to Confirm the First Trace

- The Jaeger v2 container starts without configuration errors.
- Query/UI is accessible on port 16686.
- The OTLP receiver listens on port 4317 and/or 4318.
- The Java agent is loaded when the JVM starts.
- `OTEL_SERVICE_NAME` has an easily recognizable value.
- The OTLP endpoint and protocol match the receiver port.
- The application handles test requests successfully.
- The Jaeger UI finds the service within the appropriate time range.
- The Trace ID and span count are displayed.
- The server span has a reasonable operation, duration, and status.
- Resource attributes reflect the correct service/environment/version.
- If there is a downstream call, child spans and trace context are verified.
- It is noted that memory storage is temporary and not for production use.

## 21. Conclusion

To observe the first trace from Java, you need to connect three parts properly: the Java agent creating spans, Jaeger v2 receiving OTLP, and Query/UI reading traces from storage. For a local lab, use OTLP/HTTP on port 4318, the Jaeger UI on port 16686, and a memory backend for quick verification. Service name and resource attributes help identify the application; a simple HTTP request is enough to create the first server span.

When traces do not appear yet, check in order that the agent is loaded, endpoint/protocol, receiver, sampling, time range, and storage. After succeeding, expand with downstream calls, error traces, and other services to observe parent-child relationships. Before shared or production use, replace memory storage with a persistent backend and add security, retention, monitoring, and recovery procedures.
