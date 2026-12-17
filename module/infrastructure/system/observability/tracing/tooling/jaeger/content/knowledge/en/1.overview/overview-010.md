# Preparing Foundational Knowledge in HTTP, Containers, and Distributed Tracing

To deploy and operate Jaeger v2 effectively, you first need to understand how requests travel across services, how applications run inside containers, and how tracing information passes across service boundaries. These three knowledge areas connect directly: HTTP drives calls between services, containers host applications and observability components, and distributed tracing links those calls into an analyzable journey.

Jaeger v2 is a tracing backend built on the OpenTelemetry Collector. It ingests traces via OTLP, processes data through a pipeline, and provides storage, querying, and visualization through the corresponding deployment components. Jaeger does not automatically generate complete traces for uninstrumented applications. Applications need an OpenTelemetry SDK or appropriate instrumentation libraries to create spans and propagate context; the Collector and Jaeger receive, process, and store that data.

## 1. The Big Picture

Consider a request to view an order. A browser sends an HTTP request to `frontend`; `frontend` calls `orders-api`; the API queries a database and calls `payment-api`. Each service may run in a separate container or Kubernetes Pod. Looking solely at each container's logs forces operators to manually match timestamps, request IDs, and messages to piece together the whole flow. Distributed tracing produces a trace containing linked spans, showing where the request went and how much time was spent at each step.

```mermaid
flowchart LR
    U[Client or browser] -->|HTTP| F[frontend container]
    F -->|HTTP + trace context| O[orders-api container]
    O -->|HTTP + trace context| P[payment-api container]
    O --> D[(Database)]
    F -. telemetry .-> C[OpenTelemetry Collector / Jaeger v2]
    O -. telemetry .-> C
    P -. telemetry .-> C
    C --> S[(Trace storage)]
    S --> Q[Jaeger Query and UI]
```

The HTTP arrows represent the business request flow. The telemetry arrows represent observational data flowing to the backend. These two flows are related yet independent: a business request can succeed while trace export fails, or traces can export successfully even when the business request returns an error.

After this lesson, learners should be able to read an HTTP request/response, understand how containers communicate over networks, explain traces/spans and context propagation, identify the role of the OpenTelemetry Collector, and know what to check when traces fail to appear in Jaeger.

## 2. Essential HTTP Knowledge

HTTP is the ubiquitous application protocol for client-server communication. An HTTP request typically has a method, URL/path, headers, and optionally a body. The server processes the request and returns a status code, response headers, and optionally a response body.

| Component | Role | Example |
| --- | --- | --- |
| Method | Describes the operation requested by the client | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` |
| Path | Identifies the resource or endpoint | `/api/orders/42` |
| Request headers | Carries metadata and control information | `Content-Type`, `Accept`, `traceparent` |
| Request body | Payload sent to the server, typically for write operations | JSON containing order details |
| Status code | Indicates the processing outcome at the HTTP layer | `200`, `201`, `404`, `503` |
| Response headers | Metadata about the response | `Content-Type`, `Cache-Control` |
| Response body | Content returned to the client | Order JSON or error payload |

### 2.1. Methods and Status Codes

Common HTTP methods include:

- `GET` reads a resource; conventionally not used to ask the server to make business state changes.
- `POST` submits data for processing or resource creation per API convention.
- `PUT` replaces the resource state at a URI; `PATCH` applies a partial update.
- `DELETE` requests deleting a resource.

Status codes fall into groups:

| Group | Meaning | Example |
| --- | --- | --- |
| 2xx | Request handled successfully | `200 OK`, `201 Created`, `204 No Content` |
| 3xx | Redirection or cached response applies | `301`, `302`, `304` |
| 4xx | Request has an issue or is not permitted by server context | `400`, `401`, `403`, `404`, `429` |
| 5xx | Server or intermediary failed to complete the request | `500`, `502`, `503`, `504` |

Status codes are a helpful signal when inspecting spans, yet you should not infer full business outcomes purely from HTTP codes. For instance, an API may return `404` on an existence check as a normal flow; conversely, a `200` response may still carry a business-level failure per the application's contract. Combine status codes, span status, attributes, and application logs during investigations.

### 2.2. Headers and Context Propagation

Headers carry metadata without modifying the body. In tracing, the most important header is typically `traceparent` under the W3C Trace Context standard. This header carries the information needed for a receiving service to continue the exact trace instead of starting a disconnected trace.

A `traceparent` value looks like:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Its parts are version, a 16-byte trace ID encoded as 32 hex characters, an 8-byte parent span ID encoded as 16 hex characters, and trace flags. Flag `01` in this example marks the trace as sampled per W3C conventions. IDs must have exact lengths and cannot be all zeros. This is an illustrative example; application instrumentation generates valid values for each request.

`tracestate` can carry additional vendor-ecosystem information. `baggage` can carry business key/value pairs across services. Put only genuinely necessary data into baggage; avoid passing personal details, tokens, secrets, or sensitive data since baggage can traverse multiple services and appear in telemetry.

Example sending a request with trace context via `curl`:

```bash
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://localhost:8080/api/orders/42
```

This command illustrates how a client forwards context. For the trace to continue, the server must have instrumentation reading the header, creating a proper server span, and propagating context to downstream calls. Merely sending a header with `curl` does not generate telemetry if the application is uninstrumented.

### 2.3. Timeouts, Retries, and Nested Calls

An HTTP request can involve DNS lookup, connection establishment, TLS handshake, sending the request, waiting for the server, and receiving the response. Timeouts bound waiting time at one or more stages. Retries issue additional attempts when errors are deemed transient.

In traces, each downstream call or retry attempt can produce its own span depending on instrumentation. This distinguishes a slow service from a client retrying multiple times. Retries must be designed carefully: retrying non-idempotent operations carelessly can cause duplicate transactions. When analyzing traces, inspect call counts, individual durations, status codes, and intervals between attempts.

## 3. Essential Container Knowledge

Containers package an application alongside its runtime and required dependencies to run in an isolated environment. A container image is an immutable template built from layers; a container is a running process instantiated from that image, with its own writable layer and runtime configuration.

| Concept | Operational Meaning |
| --- | --- |
| Image | Deployment package containing filesystem and metadata to launch the app |
| Container | Running instance from an image, with its own lifecycle and state |
| Port mapping | Exposes a container port onto the host, e.g. `8080:80` |
| Environment variable | Configures an app at runtime, e.g. OTLP endpoint or service name |
| Volume | Persists data beyond container lifecycle or shares files |
| Container network | Lets containers communicate via network names and addresses |
| stdout/stderr | Output streams typically collected by the runtime as container logs |

A container can be recreated during new deployments, failures, or scheduler rescheduling. Data written to a container's ephemeral filesystem layer is lost when the container is removed. Therefore, data requiring persistence must use suitable storage. Jaeger trace storage must likewise be configured per deployment architecture; never treat temporary container filesystems as durable storage.

### 3.1. Networking and Addressing in Containers

A common misconfiguration is using `localhost` to connect two containers. Inside a container, `localhost` points to that container itself. If `orders-api` needs to send OTLP to a Collector in another container, the endpoint must use a hostname resolvable on the container network, such as `otel-collector:4317` or `otel-collector:4318`, matching the active protocol and setup.

Port mappings like `4318:4318` let processes on the host reach port 4318 inside the container. They do not automatically connect containers that are not on the same network or lack routing. In Kubernetes, Pods typically communicate via Service DNS; service name and namespace determine the internal address.

### 3.2. Configuring Application Observability

Common OpenTelemetry environment variables include:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

This example shows an app using OTLP/HTTP reaching the Collector at hostname `otel-collector`. Exact variable names, support, and endpoint interpretation can vary by SDK or exporter. For OTLP/gRPC, the common default port is `4317`; OTLP/HTTP typically uses `4318`. Verify which protocol the receiver enables and whether the endpoint is reachable from the application's network namespace.

`OTEL_SERVICE_NAME` defines the service name in the Resource. Choose a stable, recognizable name such as `orders-api` or `payment-api`; avoid using Pod IDs as service names because Pods rotate constantly. If individual instance identification is needed, use appropriate instance attributes alongside the service name.

### 3.3. Foundational Kubernetes Concepts

When running on Kubernetes, these concepts routinely appear in Jaeger and application deployments:

- **Pod:** the smallest deployable unit, hosting one or more containers sharing a network namespace and selected resources.
- **Deployment:** manages Pod replicas and rollout/rollback for stateless applications.
- **Service:** provides a stable network address for other Pods to reach a set of backend Pods.
- **ConfigMap:** supplies non-secret configuration; **Secret** holds sensitive data managed under cluster security policies.
- **Readiness probe:** signals when a Pod is ready for traffic; **liveness probe** detects processes needing restart.
- **Resource requests/limits:** govern scheduling and CPU/memory bounds for containers.

Applications and Collectors in a cluster normally communicate over Service DNS. If the Collector runs in a different namespace, use the appropriate DNS name or cluster FQDN. Never assume `localhost` inside an application Pod reaches a separate Collector Pod. When Pods restart, IP addresses can change; Services keep endpoints stable.

## 4. Distributed Tracing Fundamentals

Distributed tracing tracks a request or activity across multiple components. A trace is a collection of related spans. A span describes a unit of work with a start time, duration, name, attributes, and relationships to other spans.

| Component | Meaning |
| --- | --- |
| Trace ID | Shared identifier of a trace |
| Span ID | Identifier of a single span within a trace |
| Parent span ID | Identifier of the direct parent span, if any |
| Span name | Operation name, e.g. `GET /orders/{id}` |
| Span kind | Role such as `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` |
| Attributes | Key/value pairs describing the request or resource |
| Events | Point-in-time occurrences within a span |
| Status | Completion status of a span: `Unset`, `Ok`, or `Error` in OTel |
| Resource | Metadata about the telemetry-producing entity, e.g. `service.name` |

A trace typically starts with a root span at the entry point. When one service calls another, client and server spans are created depending on instrumentation; context is propagated so downstream spans join the same trace. A trace can have parallel branches, so not all spans lie along a single sequential chain.

### 4.1. Context Propagation

Trace context carries the data required to connect spans across process boundaries. Over HTTP, instrumentation usually injects context into request headers and extracts it on the server. With message queues or async jobs, producers must inject context into message metadata and consumers must extract it when processing.

If a service fails to inject or extract context, a trace can break into multiple separate traces. If application code creates spans manually yet forgets to activate the current span in context, child spans can inadvertently become root spans. When debugging broken trace trees, check both sides of the communication boundary.

Span links represent relationships between spans without requiring one span to be a direct child of another. Links are useful for batch processing, fan-in/fan-out, or asynchronous workers consuming multiple messages. Distinguish links from parent-child edges when reading trace diagrams.

### 4.2. Sampling

Sampling decides which traces are recorded and transmitted. Head sampling decides early, usually when the root span is created. It saves resources, though it may discard a trace before knowing whether the request ultimately fails or runs slowly. Tail sampling decides after the Collector has received enough data to evaluate the trace—for instance, keeping error or long-duration traces. Tail sampling requires memory, wait windows, and routing so spans of the same trace are evaluated together.

Sampling can cause missing traces or partial spans if components enforce inconsistent policies. When troubleshooting missing data, check whether sampling occurs in the SDK or Collector, what policies are active, and whether all spans of a trace reach the evaluator.

## 5. OpenTelemetry and Jaeger v2's Role

OpenTelemetry provides APIs, SDKs, instrumentation, and telemetry transport formats. Applications use SDKs or instrumentation to produce spans. Data can be sent directly to a backend or routed through an OpenTelemetry Collector for centralized processing.

A Collector pipeline for traces typically has three component groups:

1. **Receiver** ingests telemetry, such as an OTLP receiver for gRPC or HTTP.
2. **Processor** processes data, such as batching, memory limiting, filtering, or tail sampling when configured.
3. **Exporter** forwards data to storage or a destination backend.

```mermaid
flowchart LR
    A[App + OTel SDK] -->|OTLP gRPC or HTTP| R[Receiver]
    R --> P[Processors]
    P --> E[Exporter]
    E --> S[(Trace storage)]
    S --> J[Jaeger Query / UI]
```

Jaeger v2 uses an architecture built on the OpenTelemetry Collector. Accordingly, when reading configs or operating Jaeger v2, identify the receivers, processors, exporters, and storage declared in the deployment config. Exact capabilities depend on bundled components and active configuration. Do not assume every receiver or exporter found in an arbitrary Collector distribution is available inside your running Jaeger build.

Jaeger fulfills the role of tracing backend and trace query/inspection experience. Applications still need instrumentation to emit data. Collector or Jaeger pipelines must be wired properly to receive OTLP, process, and write traces to storage. If applications target the wrong endpoint, use an unenabled protocol, or fail to resolve the Collector hostname, Jaeger will receive no traces even while business requests keep succeeding.

## 6. Putting HTTP, Containers, and Traces Together in One Request

Consider request `GET /api/orders/42` traversing `frontend` and `orders-api`. `frontend` receives the user request and creates a server span. When calling `orders-api`, it creates a client span and injects `traceparent` into HTTP headers. `orders-api` extracts context, creates a child server span, and creates an internal span when querying the database.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as frontend
    participant O as orders-api
    participant DB as Database
    participant OT as Collector / Jaeger v2
    C->>F: GET /orders/42
    Note over C,F: trace context initialized or continued
    F->>O: HTTP GET + traceparent
    O->>DB: Query order
    DB-->>O: Result
    O-->>F: HTTP 200
    F-->>C: HTTP 200
    F-->>OT: Export span over OTLP
    O-->>OT: Export span over OTLP
```

Spans can be exported in batches after the request completes, so telemetry transmission does not necessarily happen at the exact instant the HTTP response returns. When applications run in containers, the OTLP endpoint must point to a hostname and port reachable from within that container. On Kubernetes, the hostname is typically the Collector Service DNS or Jaeger v2 endpoint.

Once a trace appears in Jaeger, verify:

- Does the service name match `OTEL_SERVICE_NAME` or Resource `service.name`?
- Is the operation name clear and free of dynamic IDs?
- Do client/server spans share the same Trace ID with sensible parent-child links?
- Do attributes give useful context without exposing secrets or personal data?
- Do span status, duration, and events reflect actual execution outcomes?

## 7. Steps to Inspect the Runtime Environment

When working with containers, basic Docker commands help inspect runtime status. The commands below are strictly for inspection:

```bash
# List running containers
docker ps

# View container stdout/stderr logs
docker logs <container-name>

# Inspect network settings, port mappings, and container environment
docker inspect <container-name>

# List Docker networks
docker network ls
```

When working with Kubernetes:

```bash
# Check Pods and Services in a namespace
kubectl get pods,services -n observability

# Inspect Pod details, including events and probe states
kubectl describe pod <pod-name> -n observability

# Read container logs inside a Pod
kubectl logs <pod-name> -n observability

# Inspect Service DNS and ports declared via manifest/describe
kubectl describe service <service-name> -n observability
```

Substitute namespaces and resource names for your actual cluster. For multi-container Pods, specify the container using the appropriate `kubectl logs` flag. Avoid printing full environment variables or Secrets publicly because they may contain credentials.

## 8. Foundational Lab: Tracing a Single Request

This lab checks each layer before moving on to advanced Jaeger configuration.

**Step 1 — Verify HTTP.** Call a test endpoint using `curl -i`. Record method, path, status code, and response time. If redirects or retries happen, determine which request actually executed.

**Step 2 — Verify the containerized app.** Use `docker ps` or `kubectl get pods` to locate the right instance. Read app logs, verify readiness state, and confirm service ports are exposed.

**Step 3 — Verify OTel configuration.** Check service name, OTLP endpoint, and protocol. The endpoint must point to a Collector/Jaeger reachable from the app's network namespace. Never use `localhost` if the Collector runs in a separate container or Pod.

**Step 4 — Send a request along an instrumented path.** Issue a request generating at least one server span and a downstream call if available. If your test client injects `traceparent`, ensure the server is instrumented to extract context.

**Step 5 — Find the trace in Jaeger.** Search by service, operation, or Trace ID. Check timings, parent-child links, attributes, and status. If no results appear, walk the pipeline backward from app to receiver, processor, exporter, and storage.

**Step 6 — Trigger a controlled failure.** Call a test endpoint returning an error or slow down a dependency in a lab environment. Compare healthy and error traces to spot slow spans, statuses, and events. Never generate load or inject faults in production without an approved plan.

Expected outcome: ability to explain which services the request visited, how long each step took, where trace context propagated, and which endpoint exported telemetry to the backend.

## 9. Diagnosing Common Foundational Issues

| Symptom | Check HTTP and Application | Check Containers and Telemetry |
| --- | --- | --- |
| Request does not reach service | URL, DNS, method, status, ingress, or proxy | Pod readiness, Service selector, port mapping, and network policy |
| Request succeeds yet no trace appears | Are instrumentation and SDK provider initialized | OTLP endpoint, protocol, receiver, exporter, and export errors |
| Trace breaks into multiple fragments | Did client inject and server extract `traceparent` | Is any processor or SDK starting a new context or dropping spans |
| Missing downstream spans | Is dependency instrumented; did timeout/retry occur | Can container reach dependency/Collector endpoint |
| Wrong or unknown service name | Does Resource set `service.name` properly | Were environment variables loaded into the right container |
| Trace has only partial spans | Sampling or an error in one service may drop spans | Processor filters, queues, exporter retries, memory limits, and storage |
| Traces appear late | Does SDK batch export and flush on shutdown | Collector queues, backpressure, retries, and storage load |
| Duration or ordering looks strange | Confirm exact spans and request time range | Check clock synchronization across nodes and systems |

During investigations, distinguish three states: the business request failed, the app failed to create spans, or the backend failed to receive/store spans. They can occur simultaneously yet require different fixes. Application logs and Collector metrics reveal which hop dropped data.

## 10. Data Safety When Instrumenting

Traces can carry URLs, query parameters, table names, resource IDs, error details, and business attributes. Before placing data into attributes, events, or baggage, determine what is safe to observe and what must be omitted or masked.

- Do not record access tokens, passwords, cookies, API keys, or authorization headers in span attributes.
- Avoid recording full request/response bodies if they may contain personal data or secrets.
- Do not put email addresses, phone numbers, street addresses, or sensitive identifiers into baggage merely for search convenience.
- Use route templates like `/orders/{orderId}` instead of raw URLs with dynamic IDs when exact IDs are unnecessary for analysis.
- Restrict access to the Jaeger UI and storage by role; enforce appropriate retention windows.
- Review processors/filters or redaction policies before telemetry leaves trust boundaries.

## 11. Foundational Glossary

| Term | Concise Definition |
| --- | --- |
| HTTP request/response | Exchange between client and server via method, headers, status, and body |
| Header | Metadata accompanying a request or response |
| `traceparent` | W3C header carrying trace ID, parent span ID, and trace flags |
| Container image | Filesystem template and metadata used to create containers |
| Container | Running instance instantiated from an image |
| Pod | Kubernetes deployment unit containing one or more containers |
| Service | Stable network endpoint fronting a group of Pods |
| Trace | Collection of spans linked to one execution journey |
| Span | Unit of work with timing, attributes, and relationships |
| Context propagation | Passing trace context across HTTP or message metadata |
| Sampling | Deciding which traces/spans are retained |
| OTLP | OpenTelemetry Protocol for transmitting telemetry |
| Collector pipeline | Sequence of receiver, processor, and exporter processing telemetry |
| Jaeger v2 | Tracing backend based on OpenTelemetry Collector, supporting trace ingestion and querying per deployment configuration |

Once HTTP, containers, and trace context are clear, learners can follow requests from client through services, pinpoint where applications emit spans, and trace OTLP delivery into Jaeger v2. This forms the foundation for deeper study of sampling, storage, querying, Kubernetes deployment, and diagnosing trace loss.
