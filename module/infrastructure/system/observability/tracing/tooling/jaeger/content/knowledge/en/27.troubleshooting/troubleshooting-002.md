# No Services or Traces: Verifying That Instrumented Requests Were Generated

When the Jaeger UI shows no services or traces, the cause does not necessarily lie in Jaeger. No actual request may have passed through the application, the route may not be instrumented, the SDK may not have created spans, the sampler may have dropped the trace, the exporter may have failed to send OTLP, the Collector may have rejected the data, Jaeger may have failed to write to storage, or the query may be using the wrong time range and filters.

A reliable investigation follows one reproducible request from end to end. First confirm the request reached the right application and generated spans. Next inspect each data-transfer hop all the way to storage, and finally examine how Jaeger Query searches for the trace. Each step needs observable evidence such as access logs, trace IDs, SDK/exporter logs, receiver metrics, exporter metrics, or data returned by the Query API.

## Understanding What the Service List and Trace Search Mean

Jaeger is not a service discovery registry. The service list in the Jaeger UI is built from spans ingested and stored in the trace storage read by the Query Service. A running Deployment, Kubernetes Service, or process does not guarantee its name appears in Jaeger.

Likewise, trace search only finds traces that reached storage, remain within retention, and match the query criteria. An application can run normally without producing traces if instrumentation is disabled, SDK sampling drops the data, or the exporter fails to send spans.

| Observation | What you can conclude | What you cannot conclude yet |
| --- | --- | --- |
| Kubernetes Pod Ready | Pod passed its readiness probe | Application received instrumented requests |
| HTTP access log shows request | Request reached the logging layer | SDK created a span or exported successfully |
| SDK created span | Instrumentation generated span data | Span was sent to Collector/Jaeger |
| Collector accepted spans increased | Receiver accepted spans | Spans were successfully written to storage |
| Exporter sent spans increased | Exporter reported sending along pipeline | Query Service is reading the right storage |
| Service appears in UI | Service span data exists within Query scope | Every instance or every request is traced |
| Trace opens | Trace is stored and queryable | Every downstream span of the request is present |

Distinguishing these milestones prevents fixing the wrong layer. For instance, scaling Jaeger replicas will not fix an application that never creates spans; widening the time range will not help if the exporter is sending to the wrong endpoint.

## Overall Workflow: Following a Specific Request

~~~mermaid
flowchart TD
    A["Select a route that actually has instrumentation"] --> B["Send request and confirm HTTP response"]
    B --> C["Confirm SDK creates spans and service.name"]
    C --> D["Check sampling and OTLP exporter"]
    D --> E["Check Collector receiver / processor"]
    E --> F["Check exporter to Jaeger ingest"]
    F --> G["Confirm storage writes data"]
    G --> H["Search trace in Jaeger Query"]
    H --> I["Open trace by trace ID and inspect spans"]
~~~

Record the request timestamp, hostname/route, HTTP status, and trace ID if the application logs trace context. Use a simple, reproducible request and avoid generating heavy load during diagnosis.

## Step 1: Verify That Requests Actually Occurred

First identify which application should appear in Jaeger, which route is instrumented, and which environment is under test. Do not start on the Search page by picking a guessed service name.

### Send a Request to the Right Instance and Route

Call an instrumented business endpoint rather than defaulting to a health check endpoint. Many applications exclude health, readiness, and liveness routes from tracing to avoid generating constant spans.

Example:

~~~bash
curl --verbose \
  --header "Accept: application/json" \
  "https://app.example.internal/api/orders"
~~~

Replace the hostname and path with your environment's actual endpoint. Confirm DNS, TLS, HTTP status, and response body. If the request is blocked at ingress, served from cache, or routed to another instance, it may never run through the process you are inspecting.

If there are multiple replicas, note which Pod handled the request from access logs or ingress logs. A single request hits only one replica; inspecting one Pod does not prove all replicas share identical configuration.

### Cross-Check Access Logs and Application Logs

At the time of sending the request, check:

- Did the access log record the right route, method, and status?
- Did the request reach the expected namespace, Deployment, and Pod?
- Were there exceptions or timeouts halting the request before instrumented code?
- Was a trace ID/span ID or `traceparent` logged?
- Did the application log any exporter, sampler, or SDK shutdown errors?

If the access log has no request, investigate DNS, ingress, Service, NetworkPolicy, routing, and the application first. If the access log shows the request but there are no spans, move to checking instrumentation and the SDK.

### Choose a Route Capable of Creating Spans

A route only creates spans if framework instrumentation or manual code attaches a tracer to that execution path. For example, HTTP server instrumentation may create a span for incoming requests without automatically instrumenting every database library, message queue, or HTTP client.

Check:

1. Are the agent or OpenTelemetry SDK initialized inside the process?
2. Is instrumentation for the framework/server installed and enabled?
3. Is the called route in an exclude/ignore list?
4. Is the span created at the start of the request or only on a specific code branch?
5. Does the application use an SDK version compatible with its runtime/framework?

Do not use a single health check request as your only test if health routes are excluded from tracing by design.

## Step 2: Verify Resource Attributes and `service.name`

Jaeger groups spans by the service name recorded in the data. In OpenTelemetry, the service name typically comes from the `service.name` resource attribute. If that attribute is missing, incorrect, or varies per Pod, the service list may not behave as expected.

### Check `service.name`

Ensure every application has a stable, recognizable name. Example:

~~~text
service.name = checkout-api
service.namespace = commerce
deployment.environment.name = production
service.version = 2.4.1
~~~

Additional attributes help distinguish namespaces, environments, and versions when querying. They do not replace `service.name`.

For SDKs supporting resource configuration via environment variables:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=2.4.1
~~~

Variable names and how resource attributes are merged must be verified against your language SDK. If configured in code, inspect the final resource attached to the tracer provider.

### Common Naming Mistakes

| Mistake | Consequence |
| --- | --- |
| Not setting `service.name` | Service may carry a default name or unexpected value |
| Each Pod uses hostname as `service.name` | One logical service fragments into many services |
| Using Deployment name in one environment and a different name in another | Hard to compare and query |
| Overwriting resource during SDK initialization | Configured attributes disappear from spans |
| Using different names across service replicas | Fragmented service list |
| Confusing `service.namespace` with `service.name` | Querying by service name fails to match |

Do not put Pod UIDs, request IDs, or user IDs into `service.name`. High-cardinality values belong elsewhere if actually needed, and should not be used as the service identifier.

## Step 3: Verify the SDK Creates and Keeps Spans

Once you confirm the request reached the application and the resource has `service.name`, check whether the SDK creates spans.

### Check the Sampler

The sampler decides which spans/traces are recorded and exported. If SDK head sampling keeps only a small fraction of requests, an arbitrary test request can be dropped even though instrumentation works.

In an isolated test environment, you can temporarily use a sampler that keeps all traces to verify the pipeline. For OpenTelemetry SDKs supporting environment variables:

~~~bash
OTEL_TRACES_SAMPLER=always_on
~~~

Do not arbitrarily enable `always_on` in high-traffic production. After testing, restore the approved sampling policy.

Scenarios to check:

- The SDK uses a parent-based sampler and the request inherits the sampling decision from upstream.
- The parent span has its sampled flag set to false so downstream does not export the trace.
- The SDK uses a low-probability ratio sampler; a single test request may not be selected.
- Sampler configuration in code overrides environment variables.
- Tail sampling in the Collector drops the trace after the SDK exported it.

Head sampling in the SDK and tail sampling in the Collector are two separate stages. If a trace is dropped in the SDK, the Collector cannot recover spans that were never sent.

### Check Span Context

For an instrumented request, verify the span has:

- Valid Trace ID.
- Valid Span ID.
- Appropriate Parent Span ID if it is a child span.
- Span name reflecting the route or operation.
- Reasonable start time and duration.
- Resource attributes including `service.name`.
- Status and events recorded on error.

If the root span exists while downstream spans do not, check context propagation across HTTP, gRPC, message brokers, or thread/task boundaries. That may be an isolated propagation problem rather than the entire Jaeger ingest failing.

## Step 4: Verify the OTLP Exporter and Endpoint

The SDK only sends spans to the endpoint configured on the exporter. A wrong endpoint, wrong protocol, or closed port prevents data from reaching Jaeger/Collector.

### Distinguish OTLP gRPC and OTLP HTTP

Common default ports:

| Protocol | Default port | Notes |
| --- | ---: | --- |
| OTLP gRPC | 4317 | Uses HTTP/2 and gRPC |
| OTLP HTTP/protobuf | 4318 | HTTP request with protobuf payload |

Ports can change by configuration. Protocol must match across the SDK, receiver, and Service/Ingress.

Example SDK configuration:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Example HTTP/protobuf:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

In some SDKs, the general endpoint variable acts as a base URL and the SDK appends signal paths like `/v1/traces`, while trace-specific endpoint variables may require the full URL. Check the SDK documentation to avoid path or scheme errors.

### Check DNS and Connectivity from the Exact Pod

Run checks from the application's namespace/network context, not just from a laptop:

~~~bash
kubectl -n commerce exec deploy/checkout-api -- \
  sh -c 'getent hosts otel-collector.observability.svc'
~~~

Check the TCP port:

~~~bash
kubectl -n commerce exec deploy/checkout-api -- \
  sh -c 'nc -vz otel-collector.observability.svc 4317'
~~~

Commands depend on tools installed in the image. If a minimal image lacks `getent` or `nc`, use an authorized ephemeral debug container or inspect DNS/network with approved administrative tools.

A successful TCP connection only proves the port can be opened; it does not confirm the gRPC handshake, OTLP request, or exporter succeeded.

### Check TLS and Certificates

If the endpoint uses TLS:

- The hostname must match a DNS SAN on the server certificate.
- The SDK must trust the CA that signed the certificate.
- If the receiver requires mTLS, the SDK must present a valid client certificate/key.
- Client/server clocks must be accurate for certificate validity checks.
- Proxies/ingresses must support HTTP/2 when forwarding OTLP gRPC.

Do not disable certificate verification to fix production errors. Read exporter errors and TLS logs to pinpoint incorrect CA, SAN, expiry, or client identity.

### Check Exporter Logs

Look for errors such as:

- Connection refused or DNS lookup failure.
- Deadline exceeded or timeout.
- Unavailable/connection reset.
- Unauthenticated or permission denied.
- TLS handshake failure or unknown authority.
- Invalid content type or protocol mismatch.
- Export failed, retries exhausted, or queue full.

If the exporter has retries and a queue, a brief outage may only create a backlog. Monitor queue size, retry count, and dropped data to tell whether spans were lost.

## Step 5: Verify the Collector Receiver and Pipeline

In an architecture with the OpenTelemetry Collector, trace requests traverse receivers, processors, and exporters. A receiver accepting spans does not mean the exporter successfully wrote them to Jaeger storage.

~~~mermaid
flowchart LR
    A["SDK OTLP exporter"] --> B["Collector OTLP receiver"]
    B --> C["Processors"]
    C --> D["Batch / queue"]
    D --> E["Jaeger v2 or storage exporter"]
    E --> F[("Trace storage")]
~~~

### Check the Receiver

Confirm:

- The OTLP receiver is declared in the traces pipeline.
- Listeners are bound to the right interface and port.
- The Kubernetes Service selects the right Pods and `targetPort`.
- Ingress/gateway forwards the right protocol.
- TLS/authentication matches the client.
- The receiver reports no parse errors or refused spans.

If receiver metrics show accepted spans increasing after a test request, data reached the receiver. If not, return to the SDK endpoint, network, protocol, and receiver configuration.

### Check Processors

Processors can modify or drop data:

- A filter processor can drop spans by attribute or condition.
- Tail sampling can keep or drop traces after gathering spans.
- A transform processor can change resource/span attributes.
- A memory limiter can refuse data under high memory pressure.
- A batch processor groups spans prior to export.

Check processor order in the traces pipeline and filter/sampling rules. In some pipelines, batching before tail sampling or wrong routing can prevent processors from seeing data as intended.

With tail sampling, confirm all spans of a trace route to the same collector instance or stateful sampling tier. If spans scatter across instances, sampling decisions can be incomplete.

### Check Exporters and Queues

Check whether the exporter has:

- The right Jaeger v2 or storage backend endpoint.
- The right protocol and TLS.
- Valid credentials/authorization.
- Appropriate retries and sending queue.
- No backend rejections due to overload, mapping, or disk watermarks.

Monitor sent spans, send failures, queue utilization, retries, and dropped items. Specific metric names depend on Collector version and telemetry config; inspect the actual metrics endpoint rather than assuming every build uses identical names.

## Step 6: Verify Jaeger v2 Ingest and Storage

Jaeger v2 uses a pipeline based on the OpenTelemetry Collector. Actual deployments may combine receiver, processor, and storage exporter in one process or separate gateway/ingester tiers. Identify the OTLP endpoint receiving data and the storage extension in use.

### Check the Right Jaeger Instance

In Kubernetes, verify:

- Service endpoints point to Pods of the right deployment.
- Pods run the expected image/version and ConfigMap/Secret.
- The OTLP receiver listens on the expected port.
- The traces pipeline connects receivers to processors and exporters.
- The storage backend has valid config and healthy status.
- Jaeger logs show no initialization errors for extensions, exporters, or storage.

Do not assume every Jaeger v2 image shares identical default ports, components, or pipelines. Check the running deployment's configuration.

### Check Storage

If the Collector reports exporter success yet the UI shows no traces, verify the Query Service and ingest exporter use the same backend, cluster/index/namespace, or tenant.

Check:

- Is the backend receiving new writes?
- Are indexes/collections created and refreshed?
- Are there write rejections, bulk failures, mapping errors, or disk watermarks?
- Is retention/TTL deleting data immediately after ingest?
- Does the Query Service have read permission on the right index/tenant?
- Are span clocks and timestamps outside the query range?

With in-memory storage used for demos, data can vanish on process restart and is not shared across replicas. Do not use in-memory storage to validate durability or cross-replica querying in production.

## Step 7: Search for the Trace in Jaeger UI and Query API

Once you confirm spans were stored, inspect querying:

1. Open the right environment's Jaeger UI/Query Service.
2. Select the service name taken from the actual resource, rather than typing a guessed similar name.
3. Choose a time range covering the request timestamp.
4. Clear unnecessary tag filters on the first search.
5. Inspect the operation list after selecting the service.
6. Widen the time range if clock skew, ingest delay, or retention might affect results.
7. If you have a trace ID in logs, look it up directly by ID.

### Empty Service List

If the service list is empty, the main possibilities are:

- No spans have been saved into the queried storage yet.
- The `service.name` resource attribute is missing or has another name.
- Query Service reads from the wrong backend/index/tenant.
- Time range and UI version storage behavior affect the list.
- Storage query errors or missing permissions.

The service list can be built from stored data and does not necessarily depend on the time range in the same way as trace search across all versions. If the list is empty, check storage and API responses before merely widening the time range.

### Empty Operation List

Verify the right service is selected, along with actual span names, span kinds, and instrumentation. Some operations only appear when requests pass through specific routes or while data for that operation remains in storage.

### Lookup by Trace ID

If application logs contain the trace ID, use trace ID lookup in the UI or the corresponding version's Query API. Common example endpoint:

~~~bash
curl --fail --silent \
  "http://jaeger-query.observability.svc:16686/api/traces/TRACE_ID"
~~~

Replace `TRACE_ID` with the actual value. Endpoint and response schema must match the running Jaeger version. If the API returns not found, verify the trace ID, backend, retention, tenant, and ingest time.

## Step 8: Verify Context Propagation Across Services

If the first service appears yet downstream services have no traces or child spans, inspect context propagation. OpenTelemetry typically propagates trace context via W3C Trace Context, where the `traceparent` header carries trace ID, parent span ID, and sampled flag.

Common errors:

- Uninstrumented HTTP client fails to inject `traceparent`.
- Downstream server is uninstrumented or fails to extract `traceparent`.
- Proxy/gateway strips trace context headers.
- Message producer/consumer fails to propagate context via message metadata.
- Async worker starts a new trace instead of continuing context or linking via span link.
- `ParentBased` sampler inherits `sampled=false`.

Compare trace IDs in the logs of both services. If each service has a different trace ID, check inject/extract and boundaries between frameworks. If they share the same trace ID yet miss some spans, inspect sampling, exporters, and instrumentation in that service.

## Quick Diagnostic Table

| Symptom | First layer to inspect | Evidence to look for |
| --- | --- | --- |
| No access logs | Ingress, Service, application | Did the request reach the right Pod? |
| Access log present but no spans | Instrumentation, SDK | Are tracer provider and server instrumentation active? |
| Local spans exist but not exported | Sampler, SDK exporter | Sampling decision and exporter errors |
| DNS/connection to Collector fails | Network, DNS, Service | Endpoint, port, NetworkPolicy, TLS |
| Collector accepted spans do not increase | Receiver/protocol | Receiver logs, listeners, and OTLP protocol |
| Accepted spans increase but sent spans do not | Processor/queue/exporter | Filters, tail sampling, queue, and exporter errors |
| Exporter succeeds but no trace | Jaeger/storage | Correct backend, write rejections, index/tenant |
| Trace ID found but service list wrong | Resource/query | `service.name`, Query backend, and UI/API version |
| Root span exists but downstream missing | Context propagation/instrumentation | `traceparent`, span kind, downstream sampler |
| Only some requests have traces | Sampling/filtering | Sampled flag, ratio, and filter conditions |
| Trace appears late | Queue/backend/refresh | Retry backlog, ingest delay, storage refresh |
| Old trace not found | Retention/time | TTL, index lifecycle, and time range |

## Hands-On Exercise: Tracing a Request from Application to Jaeger

Run in a test environment where logs and metrics are observable.

### Preparation

- An application with the OpenTelemetry SDK and HTTP server instrumentation.
- A business route that creates a request span.
- Configured Collector or Jaeger v2 OTLP receiver.
- Jaeger Query/UI reading from the right storage backend.
- Read access to application logs, Collector logs, and metrics.

### Execution

1. Record the application's `service.name` and OTLP endpoint.
2. Pick an instrumented route, avoiding excluded health checks.
3. Send a request and record timestamp, status, Pod, and trace ID if logged.
4. Confirm access logs and application logs contain the request.
5. Confirm the SDK sampler allows the test request to be exported.
6. Check exporter logs and connectivity to the OTLP receiver.
7. Observe receiver accepted spans and exporter sent spans.
8. Check Jaeger/storage logs and write health.
9. Open the Jaeger UI, select the right service and time range.
10. Look up by trace ID, open the trace, and confirm the root span.
11. If downstream spans are missing, cross-check `traceparent` and the next service's instrumentation.

### Controlled Fault Injection

Make one change at a time in staging and revert after recording results:

- Point the OTLP endpoint to a non-existent hostname to observe exporter errors.
- Use the wrong port/protocol to recognize mismatches.
- Temporarily use a sampler that drops traces to verify how sampling affects results.
- Add a conditional filter dropping spans to verify processor behavior.
- Briefly stop backend storage to observe queues/retries.
- Set the time range too narrow and then widen it to see query impact.

Do not inject faults into production or drop telemetry needed for live incidents. After each test, restore configuration and confirm traces resume normally.

## Checklist Before Concluding Jaeger Is Faulty

- [ ] Request reached the right application and Pod.
- [ ] Route is instrumented and not on an exclude list.
- [ ] SDK/tracer provider is initialized.
- [ ] Resource has the right `service.name`.
- [ ] Sampling decision allowed the trace to be exported.
- [ ] OTLP endpoint, port, and protocol match the receiver.
- [ ] DNS, NetworkPolicy, TLS, and authentication permit the connection.
- [ ] Collector receiver accepts spans.
- [ ] Processors do not unexpectedly drop spans.
- [ ] Exporters have no errors or full queues.
- [ ] Jaeger ingest pipeline and storage backend are healthy.
- [ ] Query Service reads the right backend/tenant/index.
- [ ] UI uses the right service, operation, time range, and trace ID.
- [ ] Context propagation verified if downstream spans are missing.

## Best Practices

- Start with one reproducible request and record its timestamp and trace ID.
- Confirm the request actually reached the right Pod before investigating tracing.
- Pick an instrumented route; do not assume health endpoints generate spans.
- Standardize `service.name` and resource attributes across all replicas.
- Check sampling decisions before assuming the exporter dropped traces.
- Distinguish OTLP gRPC `4317` from OTLP HTTP `4318` and verify the actual protocol.
- Test connectivity from the application's network context to the Collector, not just from a personal machine.
- Monitor receiver accepted, processor refused, exporter sent/failed, and queues.
- Verify Jaeger ingest and Query Service use the same storage backend.
- Query directly by trace ID whenever possible.
- Widen the time range and clear tag filters on the first search.
- Check W3C trace context when the root span is present but downstream spans are missing.
- Never leave `always_on` enabled or TLS verification disabled long-term in production just for testing.
- Save evidence at each hop to hand off cleanly to the right owning team.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/apis/)
- [Jaeger v2 – Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [OpenTelemetry – Getting started](https://opentelemetry.io/docs/getting-started/)
- [OpenTelemetry – SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Protocol – OTLP](https://opentelemetry.io/docs/specs/otlp/)
- [W3C – Trace Context](https://www.w3.org/TR/trace-context/)
- [Kubernetes – Debugging Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
