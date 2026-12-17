# Wrong Port, Wrong OTLP Protocol, Wrong Path, and Content-Type Errors

Within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers diagnosing errors that prevent applications from sending traces to Jaeger v2 or cause requests to succeed at the network layer without data appearing in queries. Common causes include clients calling the wrong port, sending gRPC to an HTTP listener or vice versa, ingress stripping the OTLP path, a Content-Type mismatch with the payload, a body that does not conform to the OTLP schema, or a Kubernetes Service forwarding traffic to the wrong `targetPort`.

Jaeger v2 ingests traces using the OpenTelemetry Collector model. The two common OTLP transports are gRPC and HTTP/protobuf or HTTP/JSON. They use different contracts, framing, headers, and routing rules. Ports `4317` for OTLP/gRPC and `4318` for OTLP/HTTP are common OpenTelemetry defaults, not a guarantee that every Jaeger v2 deployment exposes both ports out of the box. Listeners, Services, Ingresses, TLS, and pipelines must be verified against the active running configuration.

## 1. Classify the Error Before Changing Configuration

An OTLP request crosses multiple boundaries:

~~~text
Application / OpenTelemetry SDK
          |
          | DNS, TCP, TLS
          v
Service / Load Balancer / Ingress
          |
          | port, protocol, path, headers
          v
Jaeger v2 OTLP receiver
          |
          | decode, validate, partial success
          v
Traces pipeline
          |
          | processors, queue, exporter
          v
Storage backend
          |
          | indexing / refresh
          v
Jaeger Query API
~~~

Do not conclude “Jaeger is not receiving traces” just because data does not show up in the UI. Determine at which layer the request stops:

| Layer | Error symptom | Question to verify |
|---|---|---|
| DNS/TCP | NXDOMAIN, connection refused, timeout | Do hostname and port reach the right endpoint? |
| TLS | Handshake failure, certificate error | Is the client using the right scheme, CA, hostname, and mTLS? |
| Protocol | HTTP sent to gRPC port or gRPC sent to HTTP port | Do the listener and client share the same transport? |
| Route | 404 or 405 | Are the path and method valid for the OTLP endpoint? |
| Content | 400, 415, or decode error | Do the Content-Type and payload encoding match? |
| Receiver/pipeline | Partial success, rejected spans, processor drops | Did the receiver accept all spans and the pipeline process them? |
| Export/storage | Retries, timeouts, bulk item failures | Can the exporter and backend write data? |
| Query | Trace not yet found or index not updated | Is data persisted and query-visible? |

Error codes are clues, not sole proof. Proxies, ingresses, service meshes, and receivers can return different statuses for the same underlying cause. Always correlate responses with access logs, receiver logs, and metrics at the same timestamp.

## 2. Identify the Right OTLP Transport

OTLP has two common transports:

| Property | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Transport | gRPC over HTTP/2 | HTTP request/response |
| Common default port | 4317 | 4318 |
| Trace submission | `TraceService` Export RPC | `POST` to `/v1/traces` |
| Content type | `application/grpc` | `application/x-protobuf` or `application/json` |
| Payload | gRPC-framed protobuf message | OTLP protobuf bytes or OTLP JSON mapping |
| Testing | `grpcurl`/compatible gRPC client | `curl` or HTTP client |

Ports can be changed in receiver config, container ports, Kubernetes Services, load balancers, or ingresses. Do not look only at the public port; trace the complete mapping from the client to the listener inside the Pod.

A common mistake is putting an HTTP endpoint into a gRPC exporter configuration. For example, a gRPC client pointing to port `4318` may report protocol errors or unexpected HTTP statuses. Conversely, sending an HTTP POST to port `4317` does not turn that request into OTLP/gRPC.

Inspect the SDK/Collector configuration to confirm the actual transport. In OpenTelemetry SDKs, gRPC and HTTP endpoints can be configured via environment variables or code; variable names, endpoint interpretation, and paths depend on the SDK and language. Do not copy Java configuration to Go, .NET, or Python without verifying the corresponding SDK documentation.

## 3. Check Listeners in Jaeger v2

Jaeger v2 uses OpenTelemetry Collector receiver components. The OTLP receiver only works if configured, included in the distribution, and wired into a traces pipeline. Illustrative configuration snippet enabling both transports:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [<storage-exporter>]
~~~

This is a fragment to explain listeners and pipelines, not a complete Jaeger v2 file. The exporter name must be a component present in the distribution and match the actual storage configuration. If the receiver is not listed under `service.pipelines.traces.receivers`, the listener may not start or data will not follow the intended processing path.

Check:

- Is the OTLP receiver declared?
- Are both `grpc` and `http` protocols enabled?
- Which address is each endpoint bound to?
- Is the receiver listed in `service.pipelines.traces.receivers`?
- Are processors and exporters valid for the Jaeger v2 distribution?
- Do startup logs report unknown component, invalid config, or bind errors?
- Is another process occupying the port?

If an endpoint binds to `127.0.0.1` inside a container, Services outside the Pod usually cannot reach that listener. For traffic from other Pods, you typically bind to an address reachable on the Pod network, such as `0.0.0.0`, paired with appropriate NetworkPolicies.

## 4. Cross-Check Container, Service, and Ingress Ports

In Kubernetes, three port fields serve different roles:

- **Container listener port:** the port the process actually binds inside the Pod.
- **Service port:** the stable port called by other workloads.
- **`targetPort`:** the destination port in the container to which the Service forwards traffic.

Example mapping:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

Selectors and `targetPort` values in the example are illustrative. If Pods use different labels, the Service may have no endpoints. If `targetPort` points to the wrong port, connections can be refused or time out even though the Service exists.

Inspection commands:

~~~bash
kubectl -n <namespace> get svc jaeger-otlp -o yaml
kubectl -n <namespace> get endpointslices -l kubernetes.io/service-name=jaeger-otlp
kubectl -n <namespace> get pods -l app=jaeger -o wide
kubectl -n <namespace> describe pod <jaeger-pod>
~~~

Confirm the Service has an EndpointSlice containing Ready Pods, matching selectors, and port names/`targetPort` matching the listeners. If Pods are not Ready, a normal Service generally will not route traffic to them.

For Ingress or Gateway, also check:

- Are the backend service and service port configured properly?
- Does the Ingress preserve the `/v1/traces` path?
- Do rewrite rules unintentionally strip or add prefixes?
- Does the Gateway support HTTP/2 and gRPC for the gRPC route?
- Are timeout and body size limits suitable for the payload?
- Where is TLS terminated and does the backend expect HTTP or HTTPS?
- Are NetworkPolicies or service mesh rules blocking ports/protocols?

One hostname can serve both UI and OTLP via different routes. Do not assume the UI route automatically proxies OTLP. If using a path prefix, client endpoints and gateway rewrites must be configured consistently.

## 5. OTLP/HTTP Paths Must Be Exact

For OTLP/HTTP traces, the standard route is typically:

~~~text
POST /v1/traces
~~~

This is the trace ingest route. Sending `GET` to this route is not a valid ingest test; sending `POST` to root or Jaeger Query's `/api/traces` is also not an OTLP write endpoint.

Common mix-ups:

| Client calls | Issue |
|---|---|
| `POST /` | Wrong OTLP route |
| `POST /api/traces` | Confusing Query API with ingest |
| `GET /v1/traces` | Wrong HTTP method |
| `POST /v1/metrics` | Wrong signal; not a trace endpoint |
| `POST /prefix/v1/traces` when receiver has no prefix | Path mismatch |
| `POST /v1/traces` when gateway rewrites to `/traces` | Receiver receives wrong path |

If the endpoint is configured with a base URL containing a path prefix, check how the SDK appends the signal path. Some SDKs append `/v1/traces` automatically; if operators also include the path in the base URL, it can produce a doubled path such as `/v1/traces/v1/traces`. Conversely, a gateway may strip a prefix the client sent.

When receiving `404`, inspect ingress and receiver access logs to see which component the request reached and what the final path was. If the ingress returns `404`, the receiver may never have seen the request. If the receiver returns `404`, check the exposed routes and components.

## 6. Content-Type Must Match the Payload

OTLP/HTTP supports protobuf or JSON mapping payloads. The header must accurately describe the bytes sent:

| Payload body | Matching Content-Type |
|---|---|
| OTLP protobuf binary | `application/x-protobuf` |
| OTLP JSON mapping | `application/json` |

Some clients also send `Content-Encoding` such as `gzip`. When compression is enabled, the server/gateway must support and decompress it properly. Do not send protobuf binary while declaring `application/json`; likewise, do not send JSON text while declaring `application/x-protobuf`.

Example HTTP/JSON request:

~~~bash
curl -i -X POST "http://jaeger-otlp:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-otlp.json
~~~

`trace-otlp.json` must follow the OTLP JSON mapping, not arbitrary JSON or Jaeger's internal document format. Minimal illustrative structure:

~~~json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": { "name": "checkout-instrumentation" },
          "spans": [
            {
              "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
              "spanId": "00f067aa0ba902b7",
              "name": "POST /orders",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1733652930120000000",
              "endTimeUnixNano": "1733652930220000000"
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is an illustrative JSON mapping example. In real testing, use payloads generated by an OpenTelemetry SDK or known-valid encoder. Check that Trace ID/Span ID lengths and hex formatting, timestamp formats, enums, and `resourceSpans`/`scopeSpans`/`spans` structure are valid.

## 7. Distinguish HTTP Statuses and gRPC Statuses

Error codes help narrow down the cause:

| Result | Common cause | Action |
|---|---|---|
| HTTP 404 | Wrong path, route, or backend service | Check `/v1/traces` and rewrites |
| HTTP 405 | Wrong method, usually not `POST` | Use `POST` for OTLP/HTTP traces |
| HTTP 400 | Invalid JSON/protobuf or schema field error | Check OTLP payload and encoding |
| HTTP 401/403 | Authentication/authorization | Check credentials and policy |
| HTTP 413 | Body exceeds proxy/receiver limit | Reduce batch size or raise limit carefully |
| HTTP 415 | Unsupported Content-Type or body mismatch | Match media type to encoding |
| HTTP 429 | Rate limit or backpressure | Slow down, retry with backoff |
| HTTP 5xx | Receiver, gateway, or downstream error | Correlate logs and metrics per layer |
| gRPC `UNAVAILABLE` | Unreachable endpoint, transport/TLS, or temporary service outage | Check DNS, port, HTTP/2, TLS, and health |
| gRPC `UNIMPLEMENTED` | Service/method not exposed or wrong protocol called | Check OTLP `TraceService` and listener |
| gRPC `INVALID_ARGUMENT` | Invalid request or field | Check protobuf/schema |
| gRPC `RESOURCE_EXHAUSTED` | Resource limit, message size, or quota exceeded | Check queues, limits, and batches |
| gRPC `DEADLINE_EXCEEDED` | Request exceeded deadline | Measure latency, timeouts, and downstream state |

Statuses can be generated by an ingress or service mesh rather than the Jaeger receiver. Compare response headers, proxy access logs, and Pod logs to determine the source. With OTLP, also inspect partial success in responses: an HTTP/gRPC request can be partially accepted and report the number of rejected spans.

## 8. Do Not Confuse OTLP with Query APIs or Legacy Jaeger Protocols

Jaeger has multiple APIs and historical protocols. The Query API serves trace search/retrieval; OTLP is the OpenTelemetry telemetry ingest path. Do not send OTLP payloads to the Query API and do not use Query API responses to judge receiver health.

Legacy Jaeger ports such as Thrift or legacy Jaeger collector gRPC may appear in older docs and deployments. Do not assume those receivers are enabled or included in a Jaeger v2 distribution. If clients still use legacy protocols, verify whether the corresponding receiver is built, configured, and exposed. Prefer OTLP for new integrations when supported by the architecture.

Also avoid confusing:

- OTLP/gRPC with HTTP/JSON.
- OTLP HTTP endpoint `/v1/traces` with Query route `/api/traces`.
- Jaeger UI port with OTLP receiver port.
- Public ingress port with container listener port inside the Pod.
- HTTP 200 with proof that all spans were persisted.

## 9. Check TLS, HTTP/2, and Authentication

If the client uses HTTPS while the backend listener only speaks plaintext, the TLS handshake will fail. If TLS terminates at the ingress, determine whether the ingress-to-Pod connection uses HTTP or HTTPS. For gRPC, proxies must support HTTP/2 end-to-end or be configured with valid translation; simply opening a TCP port does not guarantee gRPC works.

Check:

- Is the client scheme `http` or `https`?
- Does the CA chain trust the endpoint's certificate?
- Does the certificate SAN/CN match the hostname the client calls?
- Does mTLS require a client certificate?
- Does the gateway forward gRPC trailers and HTTP/2?
- Are authentication headers preserved through the proxy?
- Are Secrets mounted and read by the right container?

Do not disable TLS verification as a production workaround. If isolation testing is needed, run temporary checks only in an isolated environment and revert to proper verification. Never log tokens, certificate private keys, or `Authorization` headers.

## 10. Distinguish Receiver Span Acceptance from Storage Span Writes

Even when the endpoint returns success, verify the steps after the receiver:

1. Receiver decodes payload and validates spans.
2. Traces pipeline receives the data.
3. Processors do not drop spans unexpectedly.
4. Batches/queues have capacity and do not drop.
5. Exporter sends data to storage.
6. Storage confirms writes, including per-item results if using a bulk API.
7. Backend updates index/search so Query can find the trace.

Metrics to compare include receiver accepted/refused spans, processor filtered/dropped spans, queue size, exporter sent/failed spans, retry count, storage write latency, and backend rejections. Exact metric names depend on the Collector component and running Jaeger v2 distribution.

If the receiver returns partial success, read the rejected span count and error message. If the exporter retries continuously, check storage credentials, mappings, connection pools, and backend capacity. If storage writes succeed yet Query does not see the trace, measure indexing/refresh delay before concluding data loss.

## 11. Step-by-Step Diagnostic Procedure

Proceed from client to backend to avoid fixing the wrong layer:

1. Record the client's full endpoint, transport, hostname, port, path, scheme, and Content-Type.
2. Verify whether the SDK uses OTLP/gRPC or OTLP/HTTP; do not guess from environment variable names.
3. Inspect the Jaeger v2 config: is the corresponding receiver protocol enabled and wired into the traces pipeline?
4. Check listener bind address and port inside the Pod.
5. Check Kubernetes Service selector, EndpointSlice, `port`, and `targetPort`.
6. Check ingress/gateway rewrites, HTTP/2, TLS, body size limits, and timeouts.
7. Send a small test trace using a client or known-valid OTLP payload.
8. Cross-check receiver logs, accepted/refused spans, and partial success.
9. Monitor processor, queue, and exporter metrics/logs.
10. Check storage acknowledgements and backend errors.
11. Wait for an appropriate visibility delay, then look up by Trace ID via the Query API.
12. Document the verified endpoint and protocol to update SDK/gateway config.

Change only one configuration group at a time. Changing port, path, TLS, and payload simultaneously makes it hard to isolate the true cause.

## 12. Examples for Testing OTLP/HTTP and OTLP/gRPC

For HTTP/JSON, use a known-valid OTLP JSON payload:

~~~bash
curl -v -X POST "http://jaeger-otlp:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-otlp.json
~~~

For HTTP/protobuf, send protobuf bytes and declare the corresponding media type:

~~~bash
curl -v -X POST "http://jaeger-otlp:4318/v1/traces" \
  -H "Content-Type: application/x-protobuf" \
  --data-binary @trace-otlp.pb
~~~

For gRPC, use an OTLP `TraceService`-compatible client. Illustrative `grpcurl` invocation:

~~~bash
grpcurl -plaintext \
  -d @ \
  jaeger-otlp:4317 \
  opentelemetry.proto.collector.trace.v1.TraceService/Export \
  < trace-request.json
~~~

`grpcurl` needs appropriate proto descriptors; reflection may be disabled. Depending on your environment, provide proto files or a descriptor set. The `-plaintext` flag is only suitable for non-TLS gRPC endpoints in test environments; in production configure TLS and proper authentication.

A raw TCP check only proves the port can open—not that the OTLP service/method, path, or payload are valid. Always send a real OTLP request and inspect the response along with logs/metrics.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| gRPC client pointing at HTTP port | Protocol error or request mishandled by proxy | Use the right endpoint/transport |
| HTTP client pointing at gRPC port | HTTP status or connection error | Send OTLP HTTP to the HTTP listener |
| Stripped `/v1/traces` | 404 or route unrecognized | Fix endpoint or ingress rewrite |
| Using `/api/traces` for ingest | Confusing Query API with OTLP receiver | Use the OTLP receiver endpoint |
| Content-Type mismatch with bytes | 400/415 or decode error | Match `application/json` or `application/x-protobuf` to body |
| Sending arbitrary Jaeger JSON | Receiver cannot understand schema | Use OTLP JSON mapping |
| Wrong Service `targetPort` | Connection refused/timeout | Align listener and `targetPort` |
| Receiver bound only to localhost | Other Pods cannot connect | Bind appropriate address and restrict via network policy |
| Ingress lacks gRPC/HTTP2 support | gRPC unavailable or protocol error | Configure gRPC/HTTP2 routing properly |
| Using legacy Jaeger ports from old docs | No listener active | Verify components present in Jaeger v2 distribution |
| Checking only HTTP 200 | Missing partial success or storage failures | Inspect rejected spans, exporter, and Query |
| Retrying continuously without backoff | Creates retry storms and fills queues | Use exponential backoff, jitter, and retry budgets |

## 14. Port, Protocol, and Content Troubleshooting Checklist

- [ ] Identified whether the client uses OTLP/gRPC or OTLP/HTTP.
- [ ] Port called by client matches an enabled listener; do not assume `4317`/`4318` are always open.
- [ ] OTLP receiver is wired into Jaeger v2's traces pipeline.
- [ ] Listener binds to an address reachable from the calling source.
- [ ] Container port, Service port, and `targetPort` are accurately aligned.
- [ ] Service selector has an EndpointSlice pointing to Ready Pods.
- [ ] Ingress/gateway preserves `/v1/traces` and method `POST`.
- [ ] Gateway supports HTTP/2/gRPC when using OTLP/gRPC.
- [ ] TLS, CA, hostname, mTLS, and authentication match on both ends.
- [ ] Content-Type matches protobuf or JSON mapping payload.
- [ ] Payload follows the OTLP schema rather than arbitrary JSON documents.
- [ ] Compression and body size limits checked if in use.
- [ ] HTTP/gRPC status cross-checked with proxy and receiver logs.
- [ ] Partial success and rejected span counts inspected.
- [ ] Processors, queues, exporters, and storage writes verified separately.
- [ ] Query visibility delay distinguished from ingest failure.
- [ ] Sent test trace and queried back by Trace ID.
- [ ] Verified endpoint, protocol, and route documented for client/gateway.

When troubleshooting OTLP in Jaeger v2, verify transport, listener, port, Service mapping, path, Content-Type, and payload in order before investigating storage. A successful TCP connection or HTTP response alone does not prove traces were stored and are queryable. Complete proof must connect a valid OTLP request, receiver acceptance, pipeline/exporter success, storage acknowledgement, and finding the trace via the Query API.
