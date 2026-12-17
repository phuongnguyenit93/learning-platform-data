# Sending Test Traces with a Sample App or Data Generator

After launching Jaeger v2 locally, the next step is sending a batch of test traces to confirm the entire data pipeline works. A test trace verifies whether the application generates spans, the OTLP receiver ingests the data, the pipeline processes it, and the exporter writes it to storage. Once traces appear in the Jaeger UI, you can open them to inspect services, operations, durations, and span relationships.

There are two convenient ways to generate initial data:

- Use **OpenTelemetry `telemetrygen`** to generate structured traces without writing an application.
- Use an **OpenTelemetry-instrumented sample app** to test trace flows closer to real application behavior.

Both methods send traces over OTLP. In Jaeger v2, the OTLP receiver usually listens for gRPC on port `4317` and HTTP on port `4318`; the Jaeger UI is typically accessed on port `16686`. These ports are common defaults and should be cross-checked against the Jaeger config and port mappings in your running local environment.

## 1. Checking Jaeger v2 Before Sending Traces

First, confirm that the Jaeger v2 process started with a configuration enabling the OTLP receiver and a traces pipeline. A basic pipeline requires an OTLP receiver, appropriate processors, and an exporter writing to storage. The Query component must read from the exact same backend used by the exporter.

Abbreviated configuration example illustrating ingestion and processing:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is only the pipeline portion for illustration; a complete configuration also requires declaring the exporter, storage, and Query corresponding to the chosen backend. If Jaeger runs inside Docker, Kubernetes, or a virtual machine, the endpoint seen by the application may differ from `localhost`. Use the address and port published or exposed by that environment.

Open the Jaeger UI locally:

```text
http://localhost:16686
```

If the page fails to load, inspect the Jaeger process/container, mapped Query port, startup logs, and health check status if configured. Opening the UI only confirms the Query service is reachable; it does not prove the OTLP receiver or storage is working.

### Checking OTLP Ingestion Endpoints

| Protocol | Default Port | Typical Endpoint from Host |
|---|---:|---|
| OTLP/gRPC | `4317` | `localhost:4317` |
| OTLP/HTTP | `4318` | `http://localhost:4318` |

The application and Jaeger must agree on protocol, address, port, and TLS settings. For example, a gRPC client usually requires insecure mode when connecting to a local receiver without TLS; an HTTP client must send to the proper OTLP traces path per protocol. Do not send arbitrary JSON to an OTLP port expecting the receiver to treat it as a trace: OTLP/HTTP uses a protocol-specified payload format and content type.

## 2. Generating Traces with OpenTelemetry telemetrygen

`telemetrygen` is a CLI tool from the OpenTelemetry Collector Contrib ecosystem. It can generate synthetic traces, metrics, or logs and send them via OTLP. For this lab, you only need to generate traces to verify the data flow.

If Go is installed, you can install the tool with:

```bash
go install github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen@latest
```

Ensure Go's binary installation directory is in `PATH`, then verify:

```bash
telemetrygen --help
telemetrygen traces --help
```

Generate a batch of test traces via OTLP/gRPC:

```bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --traces 10 \
  --service jaeger-local-demo
```

The command tells the tool to send 10 traces to the gRPC receiver at `localhost:4317`, using a non-TLS connection for the local environment and setting the service name to `jaeger-local-demo`. Specific flags and options may vary by `telemetrygen` version; check `telemetrygen traces --help` on your installed binary if flag names differ. Do not use insecure mode for production endpoints requiring TLS.

If your installed version of `telemetrygen` lacks the `--service` option, omit it and find the default service name that the tool writes into resource attributes. The goal is to confirm the actual service name in the data rather than assuming the displayed name based solely on the command run.

### Sending Traces Continuously for a Short Window

To observe multiple results over a period of time, you can use rate and duration mode if supported by your tool version:

```bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --rate 2 \
  --duration 15s \
  --service jaeger-local-demo
```

This example produces a low-rate test load over a short interval. Start at a small rate, especially when storage uses memory or machine resources are constrained. Verify `--rate` and `--duration` via `--help` on your installed version. Do not run high-volume load generation on shared environments without determining resource limits and storage policies first.

Once the command finishes, read the output message and exit code. Completing without errors indicates the client sent the data, but you still need to verify that Jaeger received and stored the spans successfully.

## 3. Using an OpenTelemetry-Instrumented Sample Application

`telemetrygen` is helpful for quickly checking the receiver and pipeline. To test behavior closer to a real service, use a sample application integrated with the OpenTelemetry SDK or a multi-service demo application.

An instrumented application performs these main steps:

1. Initializes the OpenTelemetry SDK and tracer provider.
2. Sets the `service.name` resource attribute so Jaeger identifies the service.
3. Configures an OTLP exporter pointing to the Jaeger v2 receiver.
4. Creates spans for operations to observe; if calling other services, propagates trace context via the appropriate protocol.
5. Ends spans and flushes/shuts down the SDK properly so buffered data is sent.

Example environment variables commonly used with apps supporting OpenTelemetry configuration:

```bash
export OTEL_SERVICE_NAME=checkout-demo
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

These environment variables follow common OpenTelemetry SDK conventions. With OTLP/HTTP, the SDK can append the signal path automatically; with some libraries or custom exporter setups, you must supply the full traces endpoint per SDK docs. If using OTLP/gRPC, configure the endpoint and protocol for port `4317`; do not use an HTTP URL for a gRPC client.

A sample app might be a small API that creates a span for an incoming request and child spans for business operations or database calls. A multi-service demo is even more useful for observing propagation and service dependencies, as a trace can contain spans from a gateway, business service, and dependency. When running a demo, check its documentation to identify the supported OTLP port and environment variables.

### Why Are Service Name and Trace Context Needed?

`service.name` is an essential resource attribute used by Jaeger to group spans by service. If missing or left as a generic default, multiple apps may appear under the same service. Use short, stable names such as `checkout-demo` or `payment-demo`; avoid putting pod IDs, request IDs, or personal data into the service name.

Trace context carries `trace_id` and `span_id` across components. When one service calls another, instrumentation injects context into the request and the receiving service extracts it to create child spans or spans linked to the same trace. Without context propagation, Jaeger may display two separate traces even though they belong to the same business flow.

## 4. Finding and Verifying Traces in the Jaeger UI

After generating data, return to the Jaeger UI and follow these steps:

1. Open the **Search** page.
2. Pick a time range covering when `telemetrygen` or the sample app ran. Start with a short range like the last 15 minutes.
3. Select the `jaeger-local-demo` service if configured; otherwise select the actual service name sent by the tool or SDK.
4. Leave Operation and Tags empty on the first search to avoid filtering out results accidentally.
5. Click search and open a trace.

When opening a trace, verify the following details:

- The Trace ID is populated and all spans in the trace share the same trace ID.
- The service name matches the application's resource.
- Span/operation names reflect the operations generated by the tool or instrumentation.
- Start times and durations align with when the data was sent.
- Span status, attributes, and parent–child relationships contain expected data.

If `telemetrygen` creates a simple single-span trace, the waterfall still displays that span. If the sample app creates multiple spans, inspect the tree structure and verify related spans are grouped into the same trace. A trace may appear with a slight delay due to the batch processor, network, or storage write latency.

You can use the Trace ID to share investigation findings internally per team policy. A Trace ID does not replace access control; recipients still need access to Jaeger and the backend storing that trace.

## 5. Testing OTLP/HTTP or Running the Generator in a Container

If the application only supports OTLP/HTTP, configure the exporter to send to Jaeger's HTTP receiver, usually on port `4318`. The standard OTLP/HTTP path for traces is `/v1/traces`; some SDKs append this path to the base endpoint automatically. Confirm how your library constructs endpoints to avoid duplicate or missing paths.

If the data generator runs inside a container while Jaeger runs on the host, `localhost` inside the container points to that container itself. On Docker Desktop, containers can typically reach host services via `host.docker.internal`; on Linux, you may need a host-gateway setting or place both containers on the same Docker network. If both the generator and Jaeger are on one Docker network, use Jaeger's service/container name and internal port.

Example address choices by client location:

| Where Generator/App Runs | Illustrative gRPC Endpoint |
|---|---|
| Directly on host, Jaeger publishes ports to host | `localhost:4317` |
| Container on Docker Desktop, Jaeger runs on host | `host.docker.internal:4317` |
| Container on same network as Jaeger | `<jaeger-service-name>:4317` |
| Pod in Kubernetes | `<service-name>.<namespace>.svc.cluster.local:4317` or appropriate Service DNS |

Addresses in the table are examples. Substitute your actual Service name, namespace, port, and network policy. In Kubernetes, apps normally send to the ClusterIP Service of the Jaeger receiver; traffic does not need to go through an Ingress for intra-cluster communication.

## 6. Generating Multi-Span Data to Check Relationships

A single-span trace verifies ingestion and storage, but does not fully test propagation. To observe relationships across services, use a demo app with at least two services or a sample app that produces parent and child spans.

Example of a simple journey:

```text
Trace: create order
|
+-- checkout-demo : POST /orders
    |
    +-- checkout-demo : validate-order
    |
    +-- inventory-demo : reserve-stock
    |
    +-- payment-demo : authorize-payment
```

This is an illustrative structure. In real systems, child spans can execute sequentially or concurrently; each service must configure its own name and propagate trace context. After sending a request, search by any service in the journey and open the trace to confirm spans from the remaining services appear in the same trace.

If you only see spans from the first service, check:

- Whether the called service has instrumentation and a working OTLP exporter.
- Whether the request carries trace context using a propagation format supported by both sides.
- Whether the target service receives and extracts context before creating its span.
- Whether sampling in the SDK or Collector drops spans for one service.
- Whether Collectors/backends share consistent ingestion and storage policies.

## 7. Diagnosing When Traces Do Not Appear

Inspect along the data path, from client to UI:

| Symptom | Common Cause | Check and Resolution |
|---|---|---|
| Generator reports connection failure | Wrong host/port, Jaeger receiver not open, port not published | Check Jaeger logs, OTLP receiver, port mapping, and address from client environment |
| gRPC reports TLS or handshake error | Client uses TLS while local receiver is plaintext, or vice versa | Align TLS settings; use `--otlp-insecure` only in local non-TLS environments |
| HTTP returns error | Wrong protocol, URL, path, or content type | Verify OTLP/HTTP, `/v1/traces` path, and SDK exporter settings |
| UI loads but Search has no traces | Receiver/pipeline inactive, processor dropped spans, exporter error, or Query reads another backend | Check accepted/refused spans, processors, exporter sent/failed metrics, and storage/query config |
| Traces have strange service or `unknown_service` | SDK missing `service.name` | Configure `service.name` resource attribute and resend traces |
| Only part of a trace appears | Broken context propagation, sampling, or inconsistent processing pipeline | Check context inject/extract, sampling, and logs of each service |
| Traces appear then vanish after restart | Local backend uses memory or short retention | Use persistent storage when data must survive process lifecycles |
| Trace found but missing tags | Attribute not created, stripped by processor, or backend does not index/query that tag | Open span to inspect raw attributes; check pipeline and storage query capabilities |

An effective diagnostic workflow is:

1. Confirm the generator/app runs and targets the right endpoint.
2. Check whether the receiver accepted spans via logs or internal metrics.
3. Check whether processors filter or sample out data.
4. Check whether the exporter writes successfully to storage.
5. Verify Jaeger Query reads the matching backend and the search time range falls within retention.
6. Remove extra Search filters and search again by the actual service name.

Collector metrics often distinguish these steps: `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, and `otelcol_exporter_send_failed_spans`. Exact metric names may vary by Collector version or internal telemetry configuration; check the list of metrics exposed in your running environment.

## 8. Notes When Generating Test Data

- Generate only a small batch of traces initially; ramp up rate only after verifying Jaeger and storage handle the load.
- Never put real user data, tokens, passwords, or personal information into span attributes.
- Use stable service and operation names; avoid embedding unique IDs in span names because that increases cardinality.
- Record the endpoint, protocol, send timestamp, and service name so tests can be reproduced.
- When using a memory backend, data can disappear on process restart; do not use this test setup to evaluate production retention.
- When finished, stop the generator or sample app so it stops producing traces. Only stop Jaeger if it is a local process you started yourself and is not shared.

## 9. Complete Lab Exercise

Perform the lab in this order:

1. Start Jaeger v2 with the OTLP receiver and trace storage backend configured.
2. Open `http://localhost:16686` and confirm the Jaeger UI is accessible.
3. Run `telemetrygen` to send 10 traces via gRPC to `localhost:4317`.
4. Find the `jaeger-local-demo` service in Search, open a trace, and record the Trace ID, span count, operation, and duration.
5. If you have a multi-service demo app, send a business request and confirm spans from involved services belong to the same trace.
6. Introduce a controlled failure test, such as sending to the wrong local port in a separate run, observe the client error, and then restore the proper endpoint.
7. If traces do not appear, trace through receiver → processor → exporter → storage → Query and note the first failing stage.

The exercise passes when you can demonstrate that the app or generator sent OTLP, Jaeger ingested and stored the traces, Search located traces by service, and the trace view displayed spans with timing details. With a multi-service app, also verify trace context propagation placed related spans into a single trace.

## References

- [OpenTelemetry Collector - Telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen)
- [OpenTelemetry - OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
