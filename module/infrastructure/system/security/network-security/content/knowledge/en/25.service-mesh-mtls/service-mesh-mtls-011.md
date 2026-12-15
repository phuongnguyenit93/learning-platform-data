# Request Observability via Telemetry in a Service Mesh and mTLS

**Request observability via telemetry** is the process of collecting, correlating, and interpreting signals emitted as a request traverses the **client, ingress gateway, workload proxy, service-to-service hops, application, egress gateway**, and external dependencies. In a service mesh, telemetry answers key questions: where did a request originate, which services did it traverse, where did it spend time, how did it fail, were mTLS authentication and authorization enforced properly, did the error come from the network, proxy, or application code, and are security controls functioning across every path?

This lesson, **Request Observability via Telemetry**, belongs to the **Service Mesh and mTLS** chapter in the **SECURITY_NETWORK_SECURITY** module. It connects closely with segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, cloud networking, and secure network architecture. Telemetry is an **observation and evidence-collection mechanism**, not a firewall or authorization engine on its own. A green dashboard does not prove a system is secure, and a successful trace does not prove every request was handled properly.

This lesson centers on the **lifecycle of a request** and three complementary signal types: **metrics** (counts, error rates, latency distributions), **logs** (events, decisions, and context), and **distributed traces** (span chains across request processing). Examples draw on Istio/Envoy, OpenTelemetry, Prometheus, and observability backends. **Metric names, fields, configuration syntax, and L7 capabilities depend on mesh version, datapath, protocol, and exporter**, so do not assume every example is a drop-in production configuration. `.example` domains and sample identifiers are illustrative only and not real assets.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **metrics, access logs, application logs, distributed traces, network flow logs, and control-plane audit logs**.
2. Map a request path through **ingress, sidecar or ambient datapath, application, gateways, and dependencies**.
3. Compute **Rate, Errors, Duration (RED)** signals, read latency histograms, and distinguish HTTP, gRPC, and TCP/TLS errors.
4. Explain **trace ID, span ID, `traceparent`, `tracestate`, baggage, sampling, and W3C Trace Context**.
5. Correlate telemetry by **service, namespace, workload, revision, trace ID, request ID, and timestamp**.
6. Distinguish **network reachability, mTLS peer authentication, mesh authorization, and application authorization**.
7. Analyze **retry amplification, timeouts, circuit breaking, connection resets, TLS handshake failures**, and policy denies.
8. Design a **proxy/SDK → OpenTelemetry Collector → metrics/logs/traces backends** pipeline.
9. Mitigate **high cardinality, sampling bias, telemetry loss, sensitive data leakage**, and double-counting across multiple proxies.
10. Build **SLIs/SLOs, dashboards, alerts, test matrices, and incident runbooks** for request telemetry.

## 2. What Does Request Observability Mean in Practice?

A single request can generate telemetry across multiple hops:

- **Client / edge / ingress gateway:** incoming request, TLS termination, routing, and response returned to client.
- **Source proxy:** outbound HTTP/TCP request from the calling workload when traffic passes through the mesh datapath.
- **Destination proxy:** inbound request, upstream handling, TLS peer metadata, and authorization decisions where emitted by a trusted engine.
- **Application SDK:** business logic, database calls, queues, user/tenant authorization, and domain errors.
- **Egress gateway:** traffic leaving the mesh toward external networks through a controlled boundary.
- **CNI/node/cloud firewall:** L3/L4 flow metadata, packet drops, or routing telemetry at their respective scopes.
- **Control plane / CA:** configuration pushes, certificate issuance/rotation, proxy readiness, and policy changes—generally not per-request data.

~~~mermaid
flowchart LR
    C[Client] --> G[Ingress Gateway]
    G --> P1[Orders proxy]
    P1 --> A[Orders app]
    A --> P2[Inventory proxy]
    P2 --> B[Inventory app]
    B --> DB[(Database)]
    G -.Metrics / logs / spans.-> COL[Telemetry Collector]
    P1 -.Telemetry.-> COL
    P2 -.Telemetry.-> COL
    A -.App spans.-> COL
    B -.App spans.-> COL
    COL --> M[Metrics backend]
    COL --> L[Log backend]
    COL --> T[Trace backend]
~~~

Telemetry paths above are **logical**: Prometheus may *scrape* metrics while traces/logs are *pushed* to collectors. Components may use local agents, centralized collectors, or separate backends.

### 2.1. One Request Is Not One Record

A single user request can emit 1 gateway access log, 2 outbound proxy logs, 2 inbound proxy logs, several application logs, and multiple spans. Summing all records to count **user requests** causes double counting. Choose a **canonical measurement point** for SLIs and use trace/log correlation to inspect the remaining hops.

### 2.2. Path-Dependent Coverage Limits

A service mesh does not automatically see all traffic:
- Workloads outside the mesh, failed sidecar injection, or routes bypassing a waypoint.
- `hostNetwork`/node-level traffic or bypass via alternate gateways.
- TLS passthrough or opaque TCP suppressing L7 visibility.
- Uninstrumented database queries, background jobs, or message queues.
- Direct connections to private endpoints, VPC peering, or network paths skipping proxies.
- Requests dropped before reaching the telemetry collection point.

**Absence of a trace does not prove a request never occurred.** Cross-check proxy config, CNI/cloud flow logs, application logs, and telemetry pipeline health.

## 3. How Telemetry Types Complement One Another

| Signal | Best At Answering | Limitations |
|---|---|---|
| **Metrics** | Throughput, error rate, latency distribution, saturation | Lacks full per-request history |
| **Proxy access logs** | Request/connection metadata, proxy route, status, duration, response flags | Lacks business logic without application logs |
| **Application logs** | Business actions, domain validation, authorization decisions | Secret/PII exposure risk; relies on instrumentation |
| **Distributed traces** | Span chains and per-hop timing | Subject to sampling, propagation gaps, and missing spans |
| **Network flow logs** | IP/port, allow/deny, byte counts within scope | Does not interpret HTTP bodies, users, or TLS payloads |
| **Control-plane audit** | Who changed mesh policies, certs, or datapath config | Does not prove runtime traffic hit the policy |

**Metrics spot trends; traces isolate bottlenecks and hop failures; logs/audit confirm decisions; flow data reconciles network paths.**

### 3.1. Structured Attributes

Fields such as `service.name`, `k8s.namespace.name`, `deployment.environment.name`, `http.request.method`, and `http.response.status_code` enable consistent queries. Attribute names and semantics evolve across **OpenTelemetry Semantic Conventions versions**, so pipelines should track schema versions and maintain migration plans.

Never place user emails, bearer tokens, session cookies, or full query strings in metric labels because they create **data leaks and cardinality explosions**.

## 4. What Does a Service Mesh Collect Automatically?

A mesh proxy **can** emit request metrics, access logs, and tracing spans when enabled. However:

1. Not every environment enables all three signal types by default.
2. Proxies only inspect L7 when protocol-aware handling is configured for compatible traffic.
3. Opaque TCP, UDP, or TLS passthrough removes HTTP route/status visibility.
4. Proxies have no native visibility into database transactions or business rules.
5. Proxies do not automatically propagate trace context across async jobs or queues.
6. In ambient architectures, the **L4 component** captures connection/workload identity signals, whereas an **L7 waypoint** emits HTTP telemetry only for traffic actually routed through it.
7. Control-plane certificate renewals, config updates, and proxy reconnects belong to infrastructure telemetry rather than per-request signals.

| Component | Observation Point | What Not to Infer |
|---|---|---|
| **Sidecar proxy** | Inbound/outbound traffic traversing the sidecar | That every Pod connection necessarily traversed the sidecar |
| **Ambient L4 datapath** | Connection metadata and secure transport where supported | That HTTP paths or L7 spans are automatically available |
| **Waypoint/L7 proxy** | L7 routing, authz, and request telemetry for routed traffic | That every service has a waypoint on path |
| **Ingress/egress gateway** | Traffic crossing that boundary | That internal application spans are known |
| **OTel application SDK** | Methods, DB calls, queues, custom business spans | Network-hop visibility without proxy instrumentation |

## 5. Which Hops Does an HTTP Request Traverse?

Suppose a Client calls the Orders API, and Orders calls the Inventory API and a database.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders proxy/app
    participant I as Inventory proxy/app
    participant D as Database
    C->>G: POST /v1/orders + traceparent
    G->>O: Ingress to Orders
    O->>I: GET /v1/stock + trace context
    I->>D: Query stock
    D-->>I: Result
    I-->>O: HTTP 200
    O-->>G: HTTP 201
    G-->>C: HTTP 201
    Note over G,I: Metrics, logs, and spans emitted at configured hops
~~~

### 5.1. Per-Component Perspective

- Gateway measures HTTP 201 and client-facing latency.
- Orders inbound proxy measures the application response and peer connection.
- Orders outbound proxy measures requests toward Inventory, including retries if any.
- Inventory inbound proxy measures actual requests arriving at Inventory.
- Application SDK measures business spans, cache/DB calls, and domain errors.
- The database may keep its own logs/metrics, but **does not emit mesh spans automatically**.

If Orders retries Inventory twice, **one user request** can produce **three upstream attempts** (or two retries added). Consequently, request rates at the gateway and downstream services do not necessarily match.

### 5.2. Success Depends on Perspective

A gateway HTTP 201 does not prove an async event finished processing; a proxy HTTP 200 does not prove a gRPC `OK` status; an app log stating "created" does not prove the client received the response. Define **SLIs around user intent** and keep them separate from hop-local counters.

## 6. RED and the Golden Signals

**RED (Rate, Errors, Duration)** structures request-workload observability:

- **Rate:** requests per second or upstream attempts per second over the measurement window.
- **Errors:** fraction of requests failing contract criteria (not necessarily identical to HTTP 5xx).
- **Duration:** latency distribution, commonly tracked via p50/p95/p99.

The Four Golden Signals also add **saturation**, such as active connections, request queues, CPU, worker threads, connection pools, or Envoy pending requests.

### 6.1. Numerical Example

Suppose the gateway records 15,000 user-facing requests in 5 minutes, with 120 matching the defined failure class:

\[
R=\frac{15000}{300}=50\ \text{request/s}
\]

\[
\text{Error rate}=\frac{120}{15000}\times100\%=0.8\%
\]

This calculation is illustrative. Formal SLO definitions must specify **exact numerators/denominators and rules for health checks, 4xx/429, gRPC statuses, and client cancellations**.

### 6.2. Source vs. Destination Reporters

Many standard Istio metrics include a **reporter** label distinguishing `source` vs. `destination` perspectives. Summing both double-counts the same request. Select the canonical reporter for your SLI and reconcile against gateway and application counters.

## 7. Request Metrics: Names and Labels

Common metric families in Istio deployments include:
- **`istio_requests_total`**: request counter.
- **`istio_request_duration_milliseconds`** and histogram buckets (where supported by config/exporter).
- **`istio_request_bytes`**, **`istio_response_bytes`**: payload size distributions.
- **`istio_tcp_sent_bytes_total`**, **`istio_tcp_received_bytes_total`**: TCP byte throughput on supported datapaths.

**Metric names, units, labels, histogram types, and availability vary by version and sidecar/ambient mode**, so always inspect actual scrape target output.

| Label / Attribute | Meaning | Notes |
|---|---|---|
| `source_workload` / `source_workload_namespace` | Caller workload | Not the end-user identity |
| `destination_workload` / `destination_service` | Target service/upstream | Distinguish Pod instance from logical service |
| `response_code` | HTTP status code | Insufficient for gRPC application status |
| `response_flags` | Proxy-local outcome details | Interpret against Envoy flag semantics |
| `request_protocol` | HTTP/gRPC/TCP per schema | Opaque TCP lacks HTTP route attributes |
| `connection_security_policy` | Transport security type per schema | Does not prove end-to-end policy |
| `reporter` | `source` or `destination` | Prevent double counting |
| `canonical_service` / `canonical_revision` | Service and rollout revision | Keep label conventions consistent |
| `request_operation` | Normalized route if supported | Never use raw URLs containing object IDs |

### 7.1. Sample PromQL: Destination Rate

~~~promql
sum by (destination_service) (
  rate(istio_requests_total{reporter="destination"}[5m])
)
~~~

### 7.2. Sample PromQL: HTTP 5xx Ratio

~~~promql
sum(rate(istio_requests_total{
  reporter="destination",
  response_code=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(istio_requests_total{reporter="destination"}[5m])),
  1e-9
)
~~~

This computes an **HTTP 5xx ratio**, not necessarily the business failure rate or gRPC error rate. For SLO tracking, filter by environment/service, separate attempts from user requests, and verify series presence.

### 7.3. Sample PromQL: p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, destination_service) (
    rate(istio_request_duration_milliseconds_bucket{
      reporter="destination"
    }[5m])
  )
)
~~~

This example assumes a **classic millisecond histogram** and matching metric name. If your exporter emits **native histograms** or OTel seconds-based metrics, adjust the query and units accordingly. Never compute service p95 by **averaging per-Pod p95 values**.

## 8. Histograms and SLIs/SLOs

A **counter** accumulates request totals, a **gauge** tracks point-in-time values like active connections/queue depth, and a **histogram** groups latency samples into buckets. With classic histograms, every label combination generates multiple underlying time series (`_bucket`, `_count`, `_sum`).

### 8.1. Tail Latency Matters

If most requests finish in 50–100 ms while a small subset takes 3 seconds, mean latency hides the degradation. **p95/p99** expose tail behavior, though sample counts and statistical confidence still matter during low-traffic windows.

### 8.2. Concrete SLI Definitions

Example definitions:
- **Availability SLI:** share of valid user requests to Orders API returning contract-compliant outcomes, measured at ingress.
- **Latency SLI:** share of requests completing under 800 ms at ingress after applying excluded-request rules.
- **Security signal:** rate of requests rejected by mTLS handshakes or authorization denies, tracked separately instead of folding all 403s into application availability failures.

For a **99.9%** success SLO, the error budget is **0.1% of valid user requests** over the compliance window—not automatically a fixed number of downtime minutes.

### 8.3. Histogram Aggregation

Drop privacy-sensitive labels while preserving the `le` bucket label when aggregating classic histograms. Per-Pod bucket counts can be summed before computing quantiles, whereas **pre-computed per-Pod quantiles cannot be averaged to produce a valid service quantile**.

## 9. High Cardinality: When Telemetry Overloads Systems

Cardinality is the number of unique time series formed by label combinations. For instance, 40 services × 6 status classes × 8 revisions × 10 routes yields **19,200 combinations** before adding region, source workload, Pod, or histogram buckets.

Never place unbounded values into metric labels:
- Raw URLs containing user IDs, order IDs, or query strings.
- Trace IDs, request IDs, session IDs, or JWT tokens.
- User email addresses, individual client IPs, or device fingerprints.
- Exception messages or full stack traces.
- Unbounded user-supplied hostnames.

Prefer **route templates, canonical service names, bounded operation names, response classes, and environments**. Keep trace/request IDs in **access logs and traces governed by retention and RBAC**, not as per-request Prometheus labels.

### 9.1. Histograms Multiply Series Counts

When each latency metric uses numerous buckets, adding 8 dimensions multiplies total time series dramatically. Enable only necessary dimensions, enforce a **cardinality budget**, monitor scrape/storage costs, and review custom dimensions in Telemetry API configs.

### 9.2. Do Not Trade Safety for Ad-Hoc Visibility

Use metrics to aggregate by service and privacy-controlled logs/traces for single-request debugging. If a temporary attribute is needed during an investigation, apply **time-bounded, approved instrumentation** and revert it afterward.

## 10. Proxy Access Logs and Structured Events

A useful access log may capture **timestamp, source/destination workload, route template, method, status, duration, upstream host, response flags, request ID, trace ID**, plus peer identity when verified by mTLS/proxy state.

~~~json
{
  "event_time": "2026-11-28T06:00:00Z",
  "mesh_service": "orders-api",
  "namespace": "orders-prod",
  "revision": "v3",
  "direction": "inbound",
  "method": "POST",
  "route_template": "/v1/orders",
  "response_code": 201,
  "duration_ms": 134,
  "request_id": "example-request-id",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "peer_identity": "spiffe://example.test/ns/edge/sa/ingress",
  "peer_identity_verified": true,
  "authorization_decision": "allow"
}
~~~

**This is an illustrative schema, not Envoy/Istio's default log format.** Peer identity and decision fields must come only from **verified proxy metadata or policy engines**, never client-supplied headers. If verified metadata is unavailable, mark unknown or omit rather than setting `true`.

### 10.1. Separating Failure Layers

An HTTP 503 may originate from:
- the application genuinely returning 503;
- the proxy finding no healthy upstream endpoints;
- an upstream connection reset or refusal;
- a TLS handshake or certificate validation failure;
- a misconfigured gateway route;
- proxy timeout, circuit breaking, or overload.

Inspect **`response_flags`, `transport_failure_reason`, upstream cluster, proxy logs, and app telemetry**. Always map Envoy flags and field names against your running version.

### 10.2. Protecting Log Contents

Do not log `Authorization`, `Cookie`, `Set-Cookie` headers, access tokens, private keys, raw request bodies, signed URLs, full query strings, or PII by default. Enforce **field allowlists, redaction, encryption, RBAC, and retention limits**. Strip sensitive headers/metadata at the source rather than relying purely on dashboard masking.

## 11. Distributed Traces: Traces, Spans, Links, and Timing

A **trace** groups spans belonging to one request or transaction. Each span carries **trace ID, span ID, parent ID, name/kind, start time, duration, attributes, events, and status**, and can reference other traces via **span links** in async or messaging workflows.

~~~text
Trace POST /v1/orders                        240 ms
  |-- gateway inbound                         240 ms
  |-- orders HTTP server                      210 ms
      |-- inventory HTTP client                35 ms
      |-- database query                       80 ms
      |-- publish order event                  12 ms
~~~

This trace layout is **illustrative**. Spans can overlap in parallel or go missing due to async execution, sampling, lost context headers, or collector outages. **Never sum all span durations** to calculate end-to-end latency.

### 11.1. A Broken Trace Is Not Always a Network Bypass

Missing spans can result from:
- an uninstrumented proxy or application;
- a client or service failing to forward trace context headers;
- a message queue dropping context metadata;
- sampling decisions differing at one hop;
- exporter or Collector drops;
- TLS passthrough or opaque TCP transport;
- mismatched propagation header formats;
- an application initiating a fresh request with a new trace ID.

Inspect headers, sampling rules, and pipeline metrics before assuming traffic bypassed the mesh.

## 12. W3C Trace Context and Propagation

W3C Trace Context defines the **`traceparent`** and **`tracestate`** HTTP headers:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-state
~~~

The trace ID is 16 bytes (32 hex characters); the parent span ID is 8 bytes (16 hex characters). The sampled flag is a **propagation hint**, not a guarantee that the trace was stored. Headers must conform to valid formatting and length constraints.

### 12.1. Propagation Chain

1. The edge gateway accepts or generates trace context per trust policy.
2. Gateways/proxies create spans when tracing is enabled.
3. The application server SDK extracts context and starts a server/application span.
4. The application HTTP client injects context into outbound downstream calls.
5. Destination proxies/SDKs receive context and attach child spans.
6. Spans are exported to the Collector subject to sampling and retention rules.

**Sidecars cannot automatically stitch spans across an application that drops trace context.** If the app omits incoming trace headers when calling downstream dependencies, parent–child linkage breaks.

### 12.2. Formats and Trust Boundaries

Some organizations run **B3 or Jaeger propagation** alongside W3C. Migrations require a clear strategy to avoid fragmented traces. **`traceparent` is not authentication**: external clients can craft arbitrary values. Edge proxies must sanitize correlation headers, cap lengths, and prevent **trace poisoning**.

### 12.3. Baggage

Baggage propagates across multiple services and regions, so **never place JWTs, user emails, account secrets, or raw PII** inside baggage. Restrict it to approved, bounded attributes governed by privacy and retention policies.

## 13. Sampling: Cost vs. Coverage Trade-Offs

High-throughput systems cannot always afford storing 100% of spans. **Sampling** reduces collector and storage costs, at the price of **selection bias**: the trace store can no longer serve as an exact request counter.

### 13.1. Head Sampling

Makes the sampling decision at request start, via probability or an incoming sampled flag. Advantage: reduces resource consumption immediately at the source. Limitation: at decision time, the system does not yet know whether the request will fail or become slow.

### 13.2. Tail Sampling

Buffers spans briefly until a request finishes or times out, keeping traces exhibiting **errors, high latency, or critical operations**. Advantage: captures rare failures effectively. Limitations:
- Consumes significant memory/CPU/buffers and requires strict decision timeouts.
- Distributed collectors must route all spans for a trace ID to the same collector instance.
- Late-arriving or missing spans can distort decisions.
- Never equate the error proportion inside tail-sampled traces with the overall traffic error rate.

### 13.3. Numerical Example

Suppose 100,000 user requests/minute undergo **1% head sampling**; the expected trace count is roughly **1,000 traces/minute**. Actual volume fluctuates statistically, and rare failures are not guaranteed to appear at 1%.

When computing SLOs, use **full-traffic counters and histograms**, never sampled trace counts. If metrics themselves undergo sampling or scrape loss, document the gap and monitor data completeness.

### 13.4. Implementation Rules

1. Define spans/second, bytes/second, and storage budgets per service.
2. Align sampling configurations across SDKs, gateways, sidecars, and Collectors.
3. Monitor queue occupancy, exporter errors, and dropped spans.
4. Favor error/slow traces within cost limits.
5. Record sampling policy version and effective timestamps.
6. Test trace continuity across workload autoscaling and collector failovers.
7. Never drive sampling rules directly off PII or secrets.
8. Keep emergency sampling boosts **scoped and time-bounded**, never enabling 100% mesh-wide tracing indiscriminately.

## 14. Observing mTLS: Connection Auth ≠ Business Authorization

**mTLS** authenticates both endpoints of a TLS connection when properly configured. Inside a mesh, proxies use short-lived workload certificates; peer identities often use SPIFFE principals or control-plane-issued equivalents.

### 14.1. Observation Goals

- Did the hop use **plaintext, one-way TLS, or mTLS**?
- Which peer identity was **actually verified by the TLS stack**?
- Are certificates valid against the trust bundle, expiration window, SAN, and security domain?
- Did handshake failures or identity mismatches rise after a deployment?
- Is policy enforcing **STRICT, PERMISSIVE, or DISABLE** (or the mesh's equivalent mode per scope)?
- Is any traffic bypassing mTLS over unintercepted paths?
- Are any destination proxies still holding stale trust bundles or certs?

### 14.2. Four Distinct Questions

| Question | Signal | What Cannot Yet Be Concluded |
|---|---|---|
| Is there TCP connectivity? | Flow logs, TCP connection counters | Whether TLS is used or which peer connected |
| Did the TLS handshake succeed? | Proxy TLS/transport logs and connection stats | Whether the client is authorized for the API |
| Was peer mTLS identity verified? | Verified peer principal / cert metadata | Whether the caller can read a specific resource |
| Was the request authorized? | Mesh authz decision, app authz audit | Absence of deeper application logic flaws |

**mTLS success does not grant API authorization.** A cryptographically valid peer may still lack permission for a given route or tenant's records. That is why mesh `AuthorizationPolicy` and application authorization must work together.

### 14.3. Trusted Telemetry Sources

Only treat mTLS as verified when reported by **TLS peer state / proxy metadata** or post-verification policy engine telemetry. **Never** trust arbitrary incoming headers like `X-Peer-Identity` from external callers as verified identity.

Some metrics include a transport-security label, but note:
- Labels may be absent or change across versions.
- One hop's label says nothing about other hops.
- Metrics cover only proxy-observed paths, not bypasses.
- Gateway inbound TLS and gateway outbound mTLS operate in separate TLS contexts.

## 15. Identity and Policy: Attributing Workloads

A service mesh binds requests to **service accounts, namespaces, workloads, and principals/trust domains**, whereas end users are typically authenticated by an application or API gateway.

### 15.1. Separating Four Identities

- **Network identity:** source IP/port, subject to NAT, overlays, and IP reuse.
- **Transport identity:** mTLS certificate identity proven during peer handshake.
- **Workload identity:** Kubernetes ServiceAccount / SPIFFE principal or cloud IAM identity.
- **End-user identity:** user subject, session, organization/tenant authenticated via IdP/JWT/cookies at the proper layer.

A compromised Pod with a valid workload certificate can still emit requests under that identity. Identity supports **attribution and policy enforcement**, not proof of workload integrity—runtime and supply-chain controls plus least privilege remain essential.

### 15.2. Observing Policy Decisions

A policy engine typically emits outcomes such as:
- **ALLOW:** peer matches allowed role/namespace/path/method.
- **DENY:** disallowed peer, missing privilege, explicit deny, or default deny.
- **UNKNOWN/NOT_EVALUATED:** traffic bypassed the enforcement point or audit telemetry failed to record.

Distinguish **mesh L4/L7 denies** from **gateway 401/403** and **application 403** responses—each enforces against different evidence and trust boundaries.

### 15.3. Sample Security Decision Event

~~~json
{
  "time_utc": "2026-11-28T06:15:00Z",
  "event_type": "mesh_authorization",
  "enforcement_point": "inventory-waypoint",
  "source_principal_verified": "spiffe://example.test/ns/orders-prod/sa/orders",
  "destination_service": "inventory-api",
  "operation": "GET /v1/stock",
  "decision": "deny",
  "policy_revision": "authz-policy-v8",
  "reason_class": "not_authorized",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

This is an **illustrative operational schema**, not Istio AuthorizationPolicy/Envoy's native default JSON. Populate fields strictly from verified engine telemetry; never assume HTTP 403 in an app log means the mesh policy engine denied the call.

## 16. Where Did TLS Fail: Handshake, Identity, or Proxy Route?

Requests failing prior to L7 produce **no HTTP spans or HTTP status codes**. Clues reside in **proxy transport logs, TLS counters, SDS/cert metrics, and network flow logs**.

| Symptom | Possible Cause | Where to Cross-Check |
|---|---|---|
| TCP connection refused | Upstream listener/endpoint closed | Routes, Service endpoints, container ports |
| TLS handshake failure | Bad cert/trust/ALPN/SNI/mTLS mode | Proxy TLS errors, cert validity, SANs |
| Peer cert expired | Broken rotation, clock skew, or secret sync | CA/SDS and node clock metrics |
| Certificate unknown CA | Out-of-sync trust bundle | Control-plane rollout, root anchors |
| Identity mismatch | Client/server principal expectations diverge | Verified SAN, trust domain, policy |
| Plaintext sent to STRICT mTLS endpoint | Caller lacks mesh mTLS sidecar/config | PeerAuthentication / security policies |
| 503 from proxy | No healthy upstream, TLS/route/connect error | Response flags + transport failure reason |
| HTTP 403 after valid TLS | Mesh/gateway/app authorization deny | Layer-specific policy/audit logs |

**Never resolve mTLS handshake failures by disabling certificate verification or switching the whole cluster to PERMISSIVE mode.** Inspect config revisions, issuers, trust roots, system clocks, and identity expectations.

### 16.1. Certificates and Control Plane Signals

Track:
- remaining validity windows of workload certificates;
- rotation success/failure rates and SDS secret delivery;
- control-plane xDS/SDS stream health;
- trust bundle version consistency across regions/clusters;
- proxy version skew during upgrades;
- CA availability and renewal policies.

Never display **private keys or sensitive raw certificate contents** on shared dashboards. Display expiration timestamps, aggregated issuer/trust domain metadata, and rotation status.

## 17. HTTP, HTTP/2, gRPC, and Opaque TCP

Observability needs vary across protocols.

### 17.1. HTTP

L7 proxies normally see method, normalized route, status code, byte counts, and duration when traffic is terminated/inspected at that hop. Keep in mind:
- `POST` is not automatically destructive, and `GET` is not guaranteed safe if misused.
- HTTP 200 does not guarantee business transaction completion.
- 4xx can represent client mistakes or deliberate authorization denials.
- HTTP 499 or vendor-specific client-disconnect codes must be interpreted per proxy implementation.

### 17.2. gRPC

A gRPC call runs over HTTP/2 and can return **HTTP status 200** even while **`grpc-status`** signals an application failure, such as:
- `grpc-status=0`: `OK`.
- `grpc-status=14`: `UNAVAILABLE`.
- `grpc-status=4`: `DEADLINE_EXCEEDED`.
- `grpc-status=7`: `PERMISSION_DENIED`.

Never measure gRPC error ratios solely via **HTTP 5xx**. Use gRPC metrics, trailer telemetry, or SDK instrumentation where supported by your proxy/backend.

### 17.3. TCP and TLS Passthrough

With opaque TCP or TLS passthrough, proxies typically observe only:
- source/destination endpoints and connection attempts;
- bytes transferred, TCP resets, and connection durations;
- peer TLS metadata only when the proxy actually terminates/initiates that TLS hop;
- limited protocol stats if protocol-specific filters exist.

You do not automatically get **HTTP routes, headers, gRPC codes, or L7 request counts** when payloads remain encrypted end-to-end. Rely on application/database instrumentation or an approved L7 gateway.

### 17.4. HTTP/3, QUIC, and UDP

HTTP/3/QUIC uses UDP and differs telemetrically from HTTP/2/TCP sidecars. If mesh/CNI/egress observability monitors only TCP, blind spots arise. Inspect **protocol negotiation, gateway listeners, and network paths** before claiming equivalent coverage.

## 18. How Retries, Timeouts, and Circuit Breaking Distort Metrics

A single user request does not always correspond to one upstream attempt.

### 18.1. Retry Amplification

Suppose a gateway handles 100 user requests to Orders, and each Orders request calls Inventory. If 20 calls trigger two extra retry attempts before succeeding, Inventory observes **140 attempts** while the gateway records 100 user requests:

\[
100 + 20 \times 2 = 140 \text{ attempts}
\]

**Gateway success** and **destination inbound attempts** measure two distinct realities. Inventory 5xx rates can climb sharply while the gateway still returns 200 after retries—hiding downstream overload if you only watch ingress metrics.

### 18.2. Signals to Correlate

- **Retry counts** and retry triggers per upstream cluster.
- **Per-attempt latency** vs. total request duration.
- **Connect timeouts, per-try timeouts, and overall deadlines**.
- **Circuit breaker overflows** and pending request queues.
- **Upstream connection resets and rejections**.
- **Outlier detection/ejections** and healthy endpoint counts.
- **Client cancellations** occurring while upstream continues executing.
- **Idempotency:** retrying a non-idempotent `POST` carelessly can duplicate state mutations.

### 18.3. Hedging and Race Requests

Some architectures fire parallel speculative requests to reduce tail latency; their spans **overlap** in time. Never sum span durations to report user-perceived wait time. Track extra load/cost and guarantee idempotency or deduplication.

### 18.4. Timeouts Without an HTTP Response

If a connection resets before an HTTP response starts, app metrics counting only completed responses may miss the outage. Correlate proxy transport telemetry and client-side error signals for an accurate error SLI.

## 19. Ingress, Egress, and Cross-Mesh Boundaries

A service mesh deployment may span clusters, VM workloads, and egress gateways, shifting identities, routes, and TLS termination points along a single request path.

~~~mermaid
flowchart LR
    C[Internet Client] --> W[WAF / Edge]
    W --> G[Ingress Gateway]
    G --> S[Mesh Service A]
    S --> E[Egress Gateway]
    E --> P[Partner API]
    G -.Edge telemetry.-> OBS[Observability]
    S -.Mesh telemetry.-> OBS
    E -.Egress decision.-> OBS
    P -.Not instrumented by default.-> OBS
~~~

### 19.1. Identity and Traces at Ingress

External clients can submit arbitrary `traceparent` or request ID headers. Ingress gateways should:
- apply validation/trust rules so externally supplied IDs are never confused with authenticated identities;
- record normalized trace IDs and internal correlation IDs;
- reject untrusted `X-Forwarded-For` / `X-User` headers unless traversing a verified trusted proxy chain;
- separate edge TLS termination telemetry from upstream mTLS telemetry;
- cap trace header/baggage sizes to mitigate abuse.

### 19.2. Egress Gateways

Egress telemetry helps:
- identify which internal services call which external partners;
- inspect HTTP/CONNECT/TLS outcomes;
- spot denied outbound attempts and destination drift;
- observe external provider latency and rate limits;
- detect direct-egress bypasses by cross-checking flow logs outside the gateway.

**Seeing traffic at an egress gateway does not prove all egress uses the gateway.** Enforce NetworkPolicy, CNI/cloud firewalls, and run negative tests.

### 19.3. Multi-Cluster and Trust Domains

Traces can cross clusters running distinct **workload identities/trust domains, certificates, and sampling policies**. Verify trace continuity, policy parity, and cross-region data transfers; avoid leaking PII across regions simply because trace context propagates automatically.

## 20. Ambient Datapath: Never Infer L7 Signals from L4

Ambient mesh architectures decouple L4 and L7 layers for different purposes:

- **L4 secure datapath** records connection/byte metrics, workload identity, and transport outcomes where supported.
- **Waypoint/L7 proxies** emit HTTP/gRPC metrics, authorization decisions, and L7 spans strictly for traffic passing through them.
- **Ingress/egress gateways** emit boundary-specific request/connection telemetry.

### 20.1. Common Misconfiguration

If a namespace runs only the L4 datapath while a dashboard queries **HTTP p95 latency per route**, those series will simply be empty. Do not assume an exporter failed when **no L7 proxy sits in the path**.

### 20.2. L7 Policies Bypassing the Waypoint

In waypoint-based L7 authorization, confirm traffic scopes actually traverse the waypoint. Flows taking another path escape both L7 enforcement and L7 telemetry. **Telemetry coverage and enforcement placement must be audited together.**

### 20.3. Sidecar vs. Ambient Reporting Differences

Dashboards built for sidecar metrics may break against ambient L4 metrics or changed workload labels. During transitions:
1. Redefine canonical SLI measurement points before and after migration.
2. Reconcile request counts and HTTP vs. TCP signals.
3. Build test cases checking expected trace/log outputs per mode.
4. Verify waypoint enrollment and service routing.
5. Standardize label and identity migrations.
6. Monitor for false telemetry gaps while migrating namespace by namespace.

## 21. OpenTelemetry Pipeline Architecture

**OpenTelemetry (OTel)** provides SDKs, Collectors, and semantic conventions to process signals from applications and compatible proxies/exporters. Pipelines typically flow **receivers → processors → exporters**, combining local agent Collectors near sources with gateway Collectors for centralized governance.

~~~mermaid
flowchart LR
    P[Envoy access log / trace] --> AG[Agent Collector]
    A[Application OTel SDK] --> AG
    AG --> GC[Gateway Collector]
    GC --> MET[Prometheus-compatible metrics backend]
    GC --> TR[Trace backend]
    GC --> LOG[Log backend]
    GC -.Self metrics and alerts.-> SOC[Telemetry operations]
~~~

For **Envoy/Istio metrics**, Prometheus often scrapes endpoints directly rather than pushing through OTel receivers. Thus the diagram depicts an optional architecture rather than a mandatory topology for every deployment.

### 21.1. Pipeline Roles

| Component | Responsibility | Risk |
|---|---|---|
| **Receiver** | Ingests OTLP, Prometheus, or log streams | Exposed/spoofed endpoints if unauthenticated |
| **Processor** | Batching, memory limits, filtering, redaction, sampling | Dropping data or corrupting semantic labels |
| **Exporter** | Forwards data to backends | Queue backlogs, network/TLS errors |
| **Collector agent** | Local per-node/Pod collection | Node CPU/memory consumption, host privilege |
| **Collector gateway** | Central policy/cross-cluster ingestion | Single bottleneck or failure domain |
| **Storage/query backend** | Long-term persistence and querying | Cost, retention compliance, access control |

### 21.2. Pipeline Pseudopolicy Example

~~~yaml
# Pseudopolicy; NOT a runnable OpenTelemetry Collector configuration.
telemetry_pipeline:
  source: approved-mesh-proxies-and-application-sdks
  transport: authenticated-otlp-with-tls
  processors:
    - memory-limits
    - redact-secrets-and-sensitive-query-fields
    - normalize-service-environment-attributes
    - bounded-batching
  tracing:
    sampling: governed-head-or-tail
    trace_id_field: trace_id
  storage:
    metrics_retention: per-data-classification
    logs_retention: shorter-for-sensitive-data
    traces_retention: cost-and-privacy-controlled
  exporters:
    destination: approved-telemetry-backends
    egress_policy: least-privilege
  monitoring:
    alert_on: [received-vs-exported-gap, dropped-data, queue-overflow, auth-failure]
~~~

A **production Collector config** must match the exact receiver/processor/exporter schemas supported by your Collector distribution and release. Never deploy pseudopolicy directly.

### 21.3. Restrict Privileges on the Telemetry Pipeline

Collectors process request metadata and occasionally encounter sensitive payloads. Harden them with:
- TLS/mTLS or machine authentication across agents, collectors, and backends;
- NetworkPolicy limiting traffic strictly to required ports and peers;
- dedicated workload identities and read-only RBAC where applicable;
- no cluster-wide secret mounts unless strictly needed;
- encryption in transit and at rest, access auditing, and enforced retention;
- tenant isolation preventing cross-tenant log/trace queries;
- **pre-export redaction** or stripping of sensitive attributes whenever possible.

## 22. Istio/Envoy Telemetry: Conceptual Configuration

Meshes typically configure **metrics, access logging, and tracing** via APIs such as Istio's Telemetry API, mesh config, or vendor equivalents—supporting selectors, providers, sampling percentages, custom dimensions, and hierarchical inheritance depending on version.

### 22.1. Why Avoid Arbitrary Mesh-Wide Settings?

A hasty mesh-wide change can:
- turn on access logging across millions of requests and trigger massive cost spikes;
- record raw URLs containing PII if log formatting lacks redaction;
- spawn unbounded metric labels;
- consume excessive CPU/latency across every proxy and collector;
- change sampling behavior and fracture traces;
- multiply log volume during retry storms.

### 22.2. Scoped Logical Example

~~~yaml
# Pseudopolicy; illustrates intent only, NOT a valid Istio Telemetry CRD.
telemetry_policy:
  namespace: orders-prod
  workload_selector:
    app: orders-api
  metrics:
    emit: [requests, errors, latency]
    dimensions: [service, operation_template, response_class, revision]
  tracing:
    provider: approved-otlp-collector
    propagation: w3c-tracecontext
    sampling_strategy: bounded-with-error-priority
  access_logs:
    format: structured-json
    fields: [timestamp, service, route_template, status, duration_ms, trace_id]
    sensitive_headers: redact
  controls:
    identity: workload-service-account
    retention: governed
    rollback: previous-tested-config
~~~

Translate conceptual schemas into **version-accurate Istio Telemetry API or Envoy configuration**, validate in canary, and inspect actual outputs rather than adding unbounded labels or dumping all request headers.

### 22.3. Telemetry Provider Health

Monitor:
- proxy config sync and telemetry provider resolution;
- tracing exporter health and access-log sink errors;
- Prometheus target `up` states, sample age, and scrape durations;
- Collector received, exported, and dropped counts;
- backend ingestion errors and storage/query availability.

An empty dashboard may reflect a **scrape, collector, or configuration failure** rather than idle applications.

## 23. Correlation: Combining Metrics, Logs, and Traces During Incidents

Consider a p99 latency spike alert on Orders API:

1. **Metrics:** isolate the time window, service, revision, and route template showing elevated latency.
2. **Exemplars/trace links** (if enabled): jump to representative traces inside that latency bucket and timeframe.
3. **Distributed trace:** identify whether Inventory or Database accounted for the slowdown.
4. **Proxy logs:** check retries, upstream resets, 503 local replies, and mTLS/authz outcomes.
5. **Application logs:** query by trace ID to inspect business errors or DB query classes.
6. **CNI/cloud flow logs:** inspect network path anomalies, NAT behavior, or packet drops if needed.
7. **Control-plane audit:** check for recent deployments, policy edits, cert rotations, or route updates.
8. **SLO:** verify impact on user-facing availability and latency rather than internal metrics alone.

### 23.1. Timestamps and Clock Skew

- Standardize on UTC timestamps and preserve event time alongside ingest time.
- Synchronize system clocks across nodes and collectors.
- Negative span durations or child spans starting before parents often indicate clock skew or instrumentation bugs.
- Account for SIEM ingestion lag with appropriate time windows and pipeline-lag alerts.
- Never apply arbitrary cluster-wide clock offsets in queries without investigating root cause.

### 23.2. Correlation IDs Are Not Security Identities

Request IDs may originate from clients, gateways, or SDKs; identify **which origin is trusted**. Never rely on client-supplied `X-Request-ID` or `traceparent` headers to grant access or attribute sensitive actions. Security identity must originate from verified tokens, mTLS state, or authenticated sessions with clear provenance.

### 23.3. Exemplars

Exemplars attach trace IDs to histogram buckets so operators can jump from latency spikes straight to real traces. Never turn trace IDs into Prometheus labels, and never assume exemplars cover 100% of requests. Check feature support and privacy policies before enabling.

## 24. Measuring Telemetry Coverage and Quality

Emitting telemetry **does not guarantee completeness or accuracy**.

### 24.1. Coverage Indicators

| Metric | Interpretation | Common Pitfall |
|---|---|---|
| Mesh enrollment | Share of workloads actually traversing the mesh datapath | Uninjected Pods or missing waypoints |
| Proxy metrics coverage | Services actively scraped inside the window | Missing targets or label drift |
| Request log coverage | Hops emitting access logs per policy | Sampling or log sink outages |
| Trace continuity | Traces retaining expected spans across services | Missing app propagation or mismatched sampling |
| Collector delivery | Exported vs. received spans/logs | Queue drops or exporter timeouts |
| Identity coverage | Share of flows with verified peer identity | Opaque/external traffic or missing metadata |
| Policy audit coverage | Whether allow/deny verdicts are logged | Audit disabled or log drops |
| Time freshness | Delay between event emission and query availability | Buffering, SIEM backlog, or clock skew |

### 24.2. Illustrative Coverage Formula

Suppose 80 workloads are in scope, and 72 are verified to traverse the mesh datapath:

\[
\text{Enrollment coverage}=\frac{72}{80}\times100\%=90\%
\]

This is **not 90% request coverage** if the missing 8 workloads process most of the cluster's traffic. Measure coverage by **request volume, criticality, and enforcement paths** when assessing security posture.

### 24.3. Freshness and Lag

A Collector process can stay up while its exporter lags 20 minutes behind. Dashboards querying "last 5 minutes" falsely show zero traffic. Track **latest event timestamps**, received/exported/dropped counters, and ingestion lag; alert explicitly on telemetry loss to avoid flawed incident calls.

### 24.4. Collecting Enough Without Bottlenecking the Mesh

Telemetry must never block request forwarding. Most designs configure non-blocking queues, backpressure, and failure handling for log/trace exporters; verify vendor defaults and explicitly weigh **availability vs. audit completeness** per data criticality. Never tolerate silent drops for mandatory compliance or security logs without compensating alerts.

## 25. Security Monitoring from Request Telemetry

Mesh request observability yields signals supporting attack detection and policy diagnostics, yet it **does not replace IDS/IPS, WAFs, API authorization, or endpoint security**. Sophisticated attacks can abuse valid business logic entirely over valid mTLS channels.

### 25.1. Key Signal Categories

| Category | Example Signals | What to Distinguish |
|---|---|---|
| **mTLS/identity** | Handshake failures, invalid peer certs, trust-domain mismatches, expiring certs | Planned rollout vs. unexpected behavior |
| **Authorization** | Surge in deny decisions, 401/403s, anomalous caller/route pairs | Intended enforcement vs. active probing/attack |
| **Anomalous egress** | Workloads contacting new hostnames/IPs, spikes in outbound bytes | Legitimate integration vs. data exfiltration |
| **Lateral movement** | Dev→Prod attempts, Pods hitting unusual admin endpoints | Blocked attempts proving controls work |
| **Application-layer DoS** | High RPS, concurrent streams, 429s, pending queues, proxy CPU saturation | Planned marketing/flash sale traffic |
| **Retry amplification** | Upstream attempts far exceeding user requests, queue growth | Failover or transient dependency outage |
| **Telemetry evasion** | Missing source/destination reporting, sudden span/log gaps | Exporter failure, bypass route, or deliberate tampering |
| **TLS downgrade** | Plaintext traffic inside mTLS-required boundaries | Migration window vs. misconfiguration |
| **Policy drift** | Unscheduled changes to policy revisions, sidecars, or routes | Approved platform deployment |
| **Sensitive data exposure** | Raw tokens or PII showing up in logs/labels | Redaction regression or misenabled debug mode |

### 25.2. Do Not Equate Denies with Outages

A request **correctly rejected by `AuthorizationPolicy`** proves controls are working. Alerts should weigh **rate, caller, route sensitivity, asset criticality, and baseline deviation**, rather than paging on every HTTP 403 as downtime.

Conversely, if policy intends to block Dev→Prod while telemetry reveals HTTP 200 responses from Prod to Dev sources, suspect a **policy bypass or alternate app path** and investigate immediately. Attribute callers via verified TLS/auth metadata rather than forgeable headers.

### 25.3. Triangulating Security Events

An unauthorized call to a production admin API may leave tracks across multiple layers:
- Gateway log: incoming route and client metadata.
- Destination proxy: verified peer workload identity or deny verdict.
- Application audit: end-user/session authorization failure.
- CNI/cloud flow logs: L3/L4 IPs/ports and network policy verdict.
- Kubernetes/cloud audit: recent policy or deployment edits.

**No single event proves actor, blast radius, and effective privileges.** Correlate across **timestamp, trace/correlation ID, workload UID, verified identity, and policy revision**.

## 26. Threat Model of the Telemetry System Itself

Telemetry is both a high-value dataset and a privileged subsystem—capable of being poisoned, abused, blinded, or leaking sensitive data.

### 26.1. Assets to Protect

- Traces, metrics, and logs revealing internal topology, URLs, endpoints, and workload identities.
- Application logs containing user activity or tenant IDs.
- Collector service accounts, exporter tokens, and dashboard credentials.
- TLS credentials securing proxy–collector–backend links.
- Storage clusters, query APIs, alerting webhooks, and incident tickets.
- Sampling, retention, and redaction configurations plus audit logs.
- Telemetry pipeline availability so SOC/SRE teams remain blind-free during incidents.

### 26.2. Threat Scenarios

| Risk | What Can Happen | Defenses |
|---|---|---|
| **Trace context spoofing** | Clients craft `traceparent` headers to pollute correlation | Trust-boundary validation, edge header regeneration per policy |
| **Log injection** | User inputs containing newlines/escapes corrupt log parsing | Structured logging, escaping, input bounds |
| **High-cardinality attack** | Adversarial URLs/headers generate millions of label values | Route templates, dimension allowlists, cardinality quotas |
| **Telemetry exfiltration** | Logs/traces routed to unauthorized external backends | Egress controls, TLS, IAM, approved endpoints |
| **PII/token leakage** | Proxies log raw headers/URLs or full bodies inside spans | Pre-export redaction, strict retention, data classification |
| **Misleading sampled traces** | Tail samplers retaining errors exaggerate perceived failure rate | Full-traffic metric SLIs, explicit sampling metadata |
| **Audit gap** | Collector queue overflows or backend ingestion drops | Alerts on drops/lag/absence, buffering, HA |
| **Credential/query abuse** | Unauthorized users read cross-tenant logs/traces | RBAC/ABAC, scoped credentials, query auditing |
| **Telemetry tampering** | Attackers alter Telemetry config to suppress audit trails | GitOps, K8s/cloud audit, out-of-band monitoring |
| **Untrusted metadata** | Systems trust incoming `X-User` or `X-Peer-Identity` headers | Derive identity strictly from auth engines / TLS peer state |

### 26.3. Why Trace IDs Are Not Secrets

A trace ID exists for **correlation**, not authorization. It may be returned in response headers or tickets where policy permits, but must never act as a bearer credential granting access to logs or traces. Trace-lookup APIs must enforce **RBAC, tenant scoping, and audit logging**, even when a caller submits a valid trace ID.

### 26.4. Telemetry Tampering and Independent Monitoring

An attacker compromising an application container might alter application logs, whereas independent proxy or collector telemetry at separate enforcement layers still exposes anomalies. However, if a node, CNI, or control plane is compromised, rely on cloud flow logs, immutable audit sinks, or external network telemetry. **"Having logs" does not imply tamper-resistance.**

## 27. Privacy, Retention, and Telemetry Access Controls

Operational telemetry can inadvertently expose:
- private IPs/hostnames and internal namespace topology;
- user transaction timing and sensitive endpoints;
- external partner domains and internal service dependencies;
- user IDs, JWT claims, or business payloads via careless instrumentation;
- source principals and security policy verdicts;
- secrets leaked inside URLs, headers, or stack traces.

### 27.1. Data Minimization

1. **Metrics:** strictly bounded labels; zero user IDs or secrets.
2. **Access logs:** route template, status, duration, and verified identity fields; never raw headers or bodies.
3. **Traces:** sanitized span names and attributes; omit payment details or full payloads.
4. **Security audit:** preserve verified identities and policy outcomes under tight RBAC and compliant retention.
5. **Packet/payload captures:** strictly exception-based, pre-approved, access-isolated, and purged on schedule.

### 27.2. Role-Based Access Separation

| Role | Appropriate Access | Not Granted by Default |
|---|---|---|
| Service developer | Metrics/traces for owned services, redacted logs | Cross-tenant traces or raw PII |
| SRE / on-call | Cross-service debugging scoped to active incidents | Unrestricted secrets or raw payloads |
| SOC | Security alerts, policy verdicts, scoped correlation | Mesh-wide policy mutation rights |
| Privacy / compliance reviewer | Audit metadata and retention compliance | Root shell access on production nodes |
| Telemetry operator | Pipeline health, aggregation, storage tuning | Arbitrary access to end-user business identities |
| Break-glass | Time-limited, ticket-backed emergency access with audit | Standing access for all engineers |

### 27.3. Risk-Based Retention, Not Cost Alone

No universal retention period fits all organizations. Set retention based on **data classification, purpose, legal/regulatory mandates, forensics needs, cost, residency, and deletion guarantees**. If long-term audit storage is mandatory, isolate compact audit records from verbose debug traces.

### 27.4. Responding to Token Leakage in Logs

Follow a disciplined response:
- Stop new leaks at the source via immediate redaction rules or config rollback.
- Restrict log query access and map every replica, index, and cache holding affected records.
- Assess token remaining lifetime and check for suspicious access.
- Revoke/rotate exposed credentials as warranted.
- Purge or isolate leaked copies per data-incident procedures.
- Regression-test log ingestion/export after remediation.

**Deleting a widget from a dashboard does not purge leaked tokens from underlying storage, SIEMs, or backups.**

## 28. Designing Observability for Multi-Cluster / Multi-Region Deployments

Telemetry must clearly tag **cluster, region, environment, mesh trust domain, and service revision**. If everything reports `service.name=orders`, dashboards conflate production with staging or mix distinct regions.

### 28.1. Common Topology

~~~mermaid
flowchart TB
    subgraph REGION_A[Region A]
      A[Mesh workloads A] --> CA[Collector A]
    end
    subgraph REGION_B[Region B]
      B[Mesh workloads B] --> CB[Collector B]
    end
    CA --> BACK[Approved central telemetry backend]
    CB --> BACK
    BACK --> DASH[Scoped dashboards / alerts]
    CTRL[Policy and schema governance] -.Applies.-> CA
    CTRL -.Applies.-> CB
~~~

### 28.2. Key Architectural Decisions

- Must telemetry **remain within a geographic region** for data residency?
- Should backends isolate visibility across cloud accounts or tenants?
- How do trace IDs cross trust boundaries between regions?
- Could collector failovers switch exporter certificates/identities and drop spans?
- Are metric schemas aligned across sidecar/ambient deployments and mesh versions?
- Are time series uniquely keyed by cluster/namespace to avoid collisions?
- If one region goes down, does **independent regional telemetry** remain available to verify DR failover?
- Are telemetry exporters constrained by egress firewalls and private endpoints?

### 28.3. Avoid Unnecessary Cross-Region Forwarding

Shipping every log and span to a remote central collector increases latency, egress transfer bills, blast radius, and privacy exposure. Prefer **regional collectors, local buffering, and federated queries** where appropriate.

### 28.4. Disaster Recovery Requires Observability Parity

A valid failover requires more than HTTP 200 health checks—confirm **mTLS peer identities, authorization denies, metrics/traces, audit log access, alert delivery, and ingest freshness** in the standby region.

## 29. Phased Rollout Process for Safe Telemetry

### Phase 1 — Inventory and SLIs

1. Catalog services, owners, trust boundaries, critical paths, and data classifications.
2. Map primary flows: client → gateway → service → dependency.
3. Designate the **canonical reporter** for user request rate, errors, and latency.
4. Decide where metrics, access logs, traces, app spans, or flow logs are needed.
5. Verify sidecar/ambient/waypoint enrollment and protocol inspection coverage.
6. Baseline current traffic volume, SLOs, and cost/retention budgets before changing configuration.

### Phase 2 — Schema and Privacy Design

1. Pick versioned semantic conventions and naming rules.
2. Standardize `service.name`, `namespace`, `cluster`, `environment`, `revision`, and `route_template`.
3. Enforce strictly bounded metric labels.
4. Establish W3C/B3 trace propagation migration standards.
5. Configure secret redaction at source/collector and prohibit raw payloads.
6. Define access boundaries for SRE, SOC, developers, and tenants.
7. Set sampling rates, freshness expectations, and drop-rate SLOs.
8. Require TLS/mTLS and least-privilege IAM across exporters, collectors, and backends.

### Phase 3 — Lab / Staging Pilot

1. Enable metrics first and confirm RED metrics against the intended reporter.
2. Enable structured access logs with appropriate sampling and retention.
3. Instrument app spans and verify trace propagation across 2–3 chained services.
4. Test HTTP, gRPC, TCP, retry, and timeout handling.
5. Run approved tests verifying mTLS identities and `AuthorizationPolicy` denies.
6. Audit logs to verify zero `Authorization` headers or PII leakage.
7. Measure proxy/app CPU/memory overhead, collector bandwidth, and storage cost.
8. Simulate collector restarts and exporter failures to validate data-loss alerting.
9. Record evidence capturing config versions and observed service topology.

### Phase 4 — Controlled Production Rollout

1. Roll out canary changes per namespace, workload, or region.
2. Watch application SLOs alongside proxy and collector health.
3. Reconcile request counts against gateway/app baselines and explain discrepancies.
4. Monitor cardinality growth and actual sampling ratios.
5. Track exporter queues, dropped spans/logs, and ingestion latency.
6. Verify tenant RBAC scopes before opening dashboards broadly.
7. Keep rollback configs ready; never weaken mTLS or authorization simply to make telemetry show up.
8. Document owners and expiry dates for any temporary exceptions.

### Phase 5 — Continuous Operations

- Audit critical-service telemetry coverage and blind spots regularly.
- Check whether CNI, mesh, gateway, or OTel upgrades rename metrics or labels.
- Rehearse cert rotations, policy denies, upstream timeouts, retry storms, and collector outages.
- Tune sampling and cardinality from empirical usage without discarding mandatory security signals.
- Report periodically on **SLIs, policy drift, telemetry completeness, and retention compliance**.

## 30. Read-Only Practice in an Authorized Kubernetes Lab

The commands below focus strictly on **inspecting configuration, status, and logs**. Never run them against unauthorized clusters; outputs can disclose internal topology, identifiers, or sensitive context requiring redaction prior to sharing.

### 30.1. Inspecting Workload and Proxy Enrollment

~~~bash
# Read Pod labels and containers in an authorized lab namespace
kubectl get pods -n orders-prod -o wide --show-labels

# Inspect details of a Pod you are authorized to view
kubectl describe pod orders-api-lab-0 -n orders-prod
~~~

Under Istio sidecar mode, an **`istio-proxy`** container appears in the Pod spec; under ambient mode, the absence of a sidecar **does not mean the Pod is outside the mesh**. Inspect ambient enrollment and waypoint routing with version-appropriate tooling.

### 30.2. Checking Mesh Proxy Sync State with `istioctl`

~~~bash
# Read-only check of control-plane/proxy synchronization status
istioctl proxy-status

# For an authorized lab Pod, inspect routes known to the proxy
istioctl proxy-config routes orders-api-lab-0 -n orders-prod
~~~

Do not assume both commands apply to every mesh or ambient-only deployment. `proxy-config` output can reveal internal hostnames and routes, so restrict use via RBAC/authorization.

### 30.3. Inspecting Telemetry and Security Policies

~~~bash
# Read CRDs where Istio APIs are installed
kubectl get telemetry -A
kubectl get peerauthentications -A
kubectl get authorizationpolicies -A

# List services and deployments in an authorized namespace
kubectl get svc,deploy -n orders-prod
~~~

If a CRD is absent or permission is denied, **never escalate privileges without authorization**. Seeing a `Telemetry` or `AuthorizationPolicy` object in etcd does not prove proxies synced it or that live traffic actually traverses the enforcement path.

### 30.4. Reading Logs over a Narrow Time Window

~~~bash
# Only where a proxy container exists and log access is authorized
kubectl logs -n orders-prod orders-api-lab-0 \
  -c istio-proxy --since=10m --tail=100

# Application logs for trace/request ID correlation
kubectl logs -n orders-prod orders-api-lab-0 \
  -c app --since=10m --tail=100
~~~

**Access logging may be disabled**, and Pod/container names above are placeholders. Never paste logs containing tokens or PII into public tickets. A missing log line does not prove traffic bypassed the proxy if logging, sampling, or exporters are disabled.

### 30.5. Targeted HTTPS Probe Against an Authorized Lab Asset

~~~bash
# Single time-bounded request against an authorized lab endpoint
curl --silent --show-error --max-time 5 \
  -i https://api.lab.example/health
~~~

This tests **one point-in-time request**. Never pass `--insecure` to bypass TLS verification, never capture traffic belonging to others, and never run bulk probes against unauthorized endpoints.

### 30.6. Diagnosing Empty Metrics Dashboards

1. Did the workload actually receive traffic inside the time window?
2. Is mesh enrollment and proxy config synchronized?
3. Does the configured telemetry provider/exporter emit that signal type?
4. Did HTTP traffic cross an L7 datapath, or only L4/TLS passthrough?
5. Are scrape targets `up` with expected labels?
6. Are Collector receivers, exporters, or backend ingestion experiencing errors?
7. Does the PromQL query use metric names, units, and labels matching the active version?
8. Are dashboard variables filtering the wrong environment, cluster, or namespace?
9. Is a sampling or logging policy dropping records?
10. Do network flow logs reveal traffic taking a direct bypass path?

**Never enable 100% access logging and 100% tracing across production merely to debug a broken dashboard query**; isolate the missing link and capacity impact first.

## 31. Verification Matrix for Request Telemetry and mTLS

The matrix below serves as an **acceptance test plan**, not a claim that every case has executed. Each run must capture **owner, environment, cluster/version, source/destination workloads, sampling policy, timestamp, expected outcome, actual outcome, trace/log/metric evidence, and status (`PASS`/`FAIL`/`BLOCKED`/`NOT_RUN`)**. Disruptive or high-load cases belong strictly in lab/staging or approved maintenance windows.

| ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| T01 | Request traverses ingress gateway | Gateway emits scoped request metric/log | Gateway access log + counter |
| T02 | Request Orders → Inventory via sidecars | Signals emitted at both source and destination | Proxy logs, workload IDs |
| T03 | Both source and destination reporters active | Dashboard avoids double-counting user requests | Metric labels + PromQL review |
| T04 | HTTP 201 returned at gateway | Matches user-facing API success contract | Gateway status + app audit |
| T05 | App returns HTTP 503 | Distinguishable from proxy local replies | Proxy flags + app logs |
| T06 | No healthy upstream available | Proxy-local failure reason captured | Upstream stats / flags |
| T07 | Lab TLS handshake failure | Transport errors captured despite zero HTTP spans | TLS / proxy error counters |
| T08 | Valid mTLS peer identity | Verified principal recorded from TLS state | Proxy trust metadata |
| T09 | Invalid peer certificate | Rejected with verifiable TLS failure evidence | CA/cert/proxy logs |
| T10 | Plaintext request hits STRICT boundary | Rejected per policy without fallback | Mesh policy + handshake metrics |
| T11 | Valid mTLS peer fails app authZ | Application denies cleanly despite valid transport | TLS success + app HTTP 403 |
| T12 | Mesh `AuthorizationPolicy` deny | Rejected and logged where audit enabled | Authz / proxy evidence |
| T13 | Gateway HTTP 401 on missing token | Distinct from mesh mTLS denial | Gateway auth logs |
| T14 | Valid W3C `traceparent` across 3 hops | Consistent trace ID and intact parent–child tree | Trace graph |
| T15 | Service drops trace propagation | Disconnected trace identified without misreporting lost traffic | Headers + app SDK logs |
| T16 | Client injects spoofed `traceparent` | Trust policy never treats trace ID as identity | Edge validation / audit |
| T17 | Lab baggage holds disallowed field | Field stripped before export per privacy policy | Collector sanitization test |
| T18 | 1% head sampling | Trace volume meets budget; metrics still cover full traffic | Sampler + counters |
| T19 | Tail sampling prioritizes errors | Sampled error count never used as SLO numerator | Sampler config + SLI query |
| T20 | Collector exporter down | Alerts trigger on drops, queue growth, and lag | Collector self-metrics |
| T21 | Collector restart | App availability unaffected; data loss monitored | App SLO + telemetry health |
| T22 | Raw URL placed in metric label | Policy flags cardinality and PII risk | Config review |
| T23 | Route template replaces raw path | Bounded labels with zero user IDs | Scrape output labels |
| T24 | Multi-region traces | Proper region/cluster tags and access isolation | Trace attributes + backend RBAC |
| T25 | gRPC returns HTTP 200 with `grpc-status=14` | Recorded as RPC failure per contract | gRPC telemetry |
| T26 | Opaque TCP traffic | Expects L4/TCP stats only; no fabricated L7 spans | Proxy capabilities + flow logs |
| T27 | TLS passthrough | Proxies do not falsely claim plaintext HTTP visibility | Gateway route + logs |
| T28 | QUIC/UDP egress in allowed scope | Measured or restricted along actual datapath | CNI / firewall telemetry |
| T29 | Orders retries Inventory twice | Upstream attempts exceed user request count | Retry counters + traces |
| T30 | Lab per-try timeout | Exact failing hop and timeout class isolated | Proxy flags / trace timestamps |
| T31 | Circuit breaker overflow | Saturation, failures, and pending queue counters visible | Envoy stats |
| T32 | Client disconnects early | Distinct from application HTTP 5xx | Client / proxy disconnect logs |
| T33 | Proxy metrics scrape fails | Telemetry absence alert fires | Prometheus target health |
| T34 | Upgrade renames metric | Dashboard schema check flags regression | Before/after schema diff |
| T35 | Ambient L4-only workload | HTTP route metrics absent as expected | Enrollment + L4 signals |
| T36 | Traffic routed via waypoint | Accurate L7 telemetry emitted at waypoint | Waypoint logs / metrics |
| T37 | Direct egress bypasses gateway | Unapproved path caught by CNI/firewall telemetry | Gateway vs. flow evidence |
| T38 | Gateway applies SNAT | Pod UID/identity attribution preserved | NAT mapping + proxy logs |
| T39 | Lab logs contain `Authorization` header | Redacted before export | Ingestion test with dummy token |
| T40 | Cross-tenant trace lookup attempted | Backend RBAC denies access | Query audit |
| T41 | Unauthorized policy edit | Cloud/K8s audit log and alert emitted | Control-plane events |
| T42 | Cross-cluster cert rotation | Zero sustained mTLS disruption | SDS/CA health + app SLI |
| T43 | Region failover | Parity of SLIs, identity, authz, and telemetry verified | DR checklist + traces |
| T44 | Sampling disabled on one workload | Coverage/continuity drift alert fires | Config drift + telemetry checks |
| T45 | Logging sink backpressured | Mandatory signals never silently discarded | Queue / dropped-log alerts |
| T46 | HTTP errors spike with empty app logs | Isolated to proxy-generated errors | Flags + app log correlation |
| T47 | Async queue messaging | Producer/consumer spans linked appropriately | Span links / propagation |
| T48 | Dashboard p95 mixes ms vs. s units | Unit mismatch detected by review/alerts | Query / unit audit |

Never run **mTLS downgrades, privileged debug pods, load/DoS tests, or deliberate policy breaks** in production outside approved change procedures. Both positive and negative security tests require corroborating evidence from at least two independent layers.

## 32. Symptom-Driven Troubleshooting

### 32.1. Gateway Returns 503 While App Logs Show Nothing

**Likely causes:** proxy emitted a local reply due to no healthy upstream, connection failure, upstream TLS failure, circuit breaker trip, or timeout before reaching the app container.

**Check:** gateway response flags, upstream cluster health, endpoint list, mTLS handshake state, route tables, xDS sync, and CNI/flow logs. Do not assume the application returned 503.

### 32.2. Metrics Look Normal While Users Report Failures

**Likely causes:** metrics measure the wrong hop/reporter, filter out key request classes, ignore client cancellations, look only at HTTP status for gRPC calls, or observe only healthy shards.

**Check:** canonical user-facing SLI at ingress, access logs, gRPC status codes, gateway vs. destination counts, regional slices, and synthetic transactions. HTTP 200 alone never proves business success.

### 32.3. Traces Break After Orders API

**Likely causes:** app SDK fails to inject trace headers, B3/W3C format mismatch, message broker strips context, inconsistent sampling rates, or Collector span drops.

**Check:** trace headers at authorized boundaries, app instrumentation, exporter queue/drop counters, sampling policies, and L7 hop visibility. Diagnose propagation before bumping sampling to 100%.

### 32.4. Dashboard RPS Doubles After Enabling Mesh

**Likely causes:** query sums both `source` and `destination` reporters, adds ingress gateway plus backend counts, or downstream retries inflate upstream attempt totals.

**Check:** query grouping/filters, canonical reporter selection, edge request totals, service call graph, and retry metrics. Never sum every proxy inbound/outbound counter as user RPS.

### 32.5. p95 Latency Increases After Enabling Tracing

**Likely causes:** 100% sampling, synchronous exporters, serialization CPU/IO overhead, oversized span attributes, Collector backpressure—or an unrelated app slowdown.

**Check:** before/after canary comparison, app SLIs, proxy CPU, exporter queues, exported bytes, dropped spans, and traffic shape. Tune sampling and batching safely without stripping mandatory security audit signals.

### 32.6. mTLS Handshake Failures After Certificate Rotation

**Likely causes:** mismatched trust bundles, clock skew, stale SDS state, expired certificates, altered peer identities, or version skew.

**Check:** CA/SDS metrics, cert expiry timestamps, trust domains, proxy xDS sync, principal rules, and TLS transport logs. Never flip the entire mesh to `PERMISSIVE` merely to restore traffic quickly.

### 32.7. Access Logs Show 403 Without Any Mesh AuthorizationPolicy Deny

**Likely causes:** gateway JWT validation, application authorization, WAF rules, upstream partner 403, or a separate policy layer.

**Check:** enforcement point identity, response flags, verified peer metadata, authz audit logs, and app route logs. An HTTP 403 does not automatically implicate mesh `AuthorizationPolicy`.

### 32.8. TCP Metrics Present, Zero HTTP Latency Series

**Likely causes:** ambient L4-only mode, opaque TCP service port naming, TLS passthrough, misdetected protocol, or traffic bypassing waypoints.

**Check:** service port/protocol declarations, L7 gateway/waypoint enrollment, datapath routing, and exporter capabilities. Never expect HTTP metrics on hops that do not parse HTTP.

### 32.9. Traces Contain User Emails in Span Attributes

**Cause:** SDK auto-instrumentation or custom span attributes captured PII. Treat as a **data exposure incident**: stop emitting the attribute, redact prior to export, audit stored indices, restrict query access and retention, and notify privacy/incident owners.

### 32.10. Prometheus Shows Targets `up` but Queries Return Empty

**Likely causes:** proxies emit no metrics, telemetry disabled, renamed metric/labels, wrong scrape path, Collector drop filters, or L4-only traffic not incrementing HTTP counters.

**Check:** authorized scrape output directly, proxy telemetry config, target labels, PromQL filters, and metric types. Target `up` confirms scraping reachability, not schema match.

### 32.11. Trace Duration Disagrees with Gateway Latency

**Likely causes:** sampling bias, missing spans, edge/client queueing time, TCP/TLS handshake setup, parallel child spans, clock skew, or differing SLI boundaries.

**Check:** span start/end timestamps, span kinds, trace completeness, gateway request duration, and retry loops. Never add span durations linearly.

### 32.12. Post-Failover Missing Telemetry in One Cluster Only

**Likely causes:** broken collector exporter TLS/IAM credentials, blocked network egress, drifted Telemetry configs, schema mismatch, or data residency blocks.

**Check:** collector self-metrics, regional exporter endpoints/certs, pipeline drop alerts, independent app SLIs, and DR configuration diffs. Never assume a region is down solely because telemetry stopped arriving.

## 33. Scenario Analysis and Suggested Answers

### Scenario A — One User Request, Four Access Logs

Gateway, Orders source proxy, Inventory destination proxy, and Inventory app all log the request; the team sums all log counts to estimate user traffic.

**Guidance:** those log events represent multiple perspectives of the same user request. Pick a canonical SLI measurement point (such as the ingress gateway), correlate hops using trace IDs, and never sum across layers to count user requests.

### Scenario B — mTLS Succeeds, Yet Cross-Tenant Access Still Works

Orders API carries a valid peer identity and completes mTLS, yet returns another tenant's orders.

**Guidance:** mTLS authenticates workloads/peers, not business object authorization. Enforce tenant/resource authorization in the application, emit audit outcomes, and run negative tests.

### Scenario C — Service Emits Only TCP Metrics

An ambient workload traverses only the L4 datapath; dashboards show zero HTTP `response_code` or p95 latency.

**Guidance:** do not assume an L7 proxy sits in path. Verify waypoint/L7 enrollment or application instrumentation, and rely on L4 TCP metrics accurately where L7 parsing does not occur.

### Scenario D — Gateway Returns 503 While Backends Are Healthy

All Pods report Ready; gateway logs record upstream connect failures and TLS transport errors.

**Guidance:** investigate TLS, routes, certificates, and proxy sync rather than Pod readiness alone. Separate local replies, mTLS handshakes, trust bundle mismatches, and app-originated 503s.

### Scenario E — gRPC Returns HTTP 200 on Business Failure

An RPC finishes with HTTP 200 and `grpc-status=14`, while dashboards count only HTTP 5xx.

**Guidance:** gRPC application status diverges from HTTP transport status. Instrument `grpc-status` telemetry and align SLIs with RPC contracts.

### Scenario F — Traces Break Across a Message Queue

Orders enqueues a message processed later by a worker; the worker span lacks the parent trace.

**Guidance:** propagate trace context inside message headers and connect producer/consumer spans or span links per async semantics. Queues do not preserve W3C context unless applications propagate it.

### Scenario G — Trace IDs Added as Metric Labels

A team attaches every trace ID as a label on latency histograms for clickable graphs.

**Guidance:** causes extreme cardinality explosion. Use exemplars/trace links and keep trace IDs in RBAC-protected logs/traces instead of Prometheus labels.

### Scenario H — Tracing Increased from 1% to 100%

During an outage, responders switch cluster-wide tracing to 100%, overloading proxies and Collectors.

**Guidance:** sampling increases must be scoped, time-bounded, and sized against capacity/retention budgets; favor tail/error sampling or targeted services. Monitor drop rates and app SLOs.

### Scenario I — 403 Surge After Enabling `AuthorizationPolicy`

A new policy blocks Dev→Prod as designed, and dashboards page on all 403s as an outage.

**Guidance:** separate security policy denials from application availability failures; evaluate rates, callers, routes, and policy revisions. Expected denials confirm protective enforcement.

### Scenario J — Access Logs Capture `Authorization` Headers

A proxy log format records all request headers for debugging, leaking JWTs into shared log storage.

**Guidance:** immediately disable sensitive header capture, redact at the source, audit log replicas and access scopes, and rotate/revoke exposed tokens per incident process. Never rely purely on hiding fields in UI queries.

### Scenario K — Service Revision Rollout Breaks Dashboards

Following a rollout, `canonical_service` or `revision` changes while dashboard queries hardcode the previous name.

**Guidance:** check telemetry schema migrations and config diffs, inspect live scrape output, update query filters and region/namespace tags rather than assuming service outage.

### Scenario L — Source Reporter Shows Twice the Destination Count

Orders outbound executes two retries toward Inventory; Inventory logs diverge from gateway counts.

**Guidance:** distinguish user request counts, upstream attempt counts, retry counts, and logging coverage. Do not expect identical numbers at every hop.

### Scenario M — Client Forges a Valid `traceparent`

An external caller sends a `traceparent` matching an ID seen in internal logs.

**Guidance:** trace context is neither identity nor authorization. Trusted edge proxies must enforce validation/trace regeneration policies, while trace backends enforce RBAC and tenant isolation.

### Scenario N — Root Cert Rotated, Standby Region Still Uses Old Bundle

Primary mTLS works cleanly, while the DR region suffers widespread handshake failures.

**Guidance:** verify trust bundles, SDS sync, CA rotation state, proxy config sync, and clock drift; DR regions must maintain full security and telemetry parity. Never disable TLS verification.

### Scenario O — `NetworkPolicy` Drops Traffic with Zero Proxy Access Logs

The CNI drops packets before reaching the proxy; proxy logs stay silent.

**Guidance:** enforcement occurred prior to the mesh proxy. Inspect CNI/cloud flow logs and `NetworkPolicy` verdicts; absence of proxy logs does not mean no connection was attempted.

### Scenario P — Egress Gateway Logs Show Zero SaaS Traffic

The application still reaches external SaaS cleanly, yet egress gateway logs show nothing.

**Guidance:** suspect direct-egress bypass, alternate PrivateLink/routing paths, disabled telemetry, or log drops. Correlate traffic paths, CNI/firewall logs, and enforcement checks.

### Scenario Q — Averaging p95 Across Three Pods

A dashboard averages Pod A, B, and C p95 values to report service p95.

**Guidance:** percentiles cannot be averaged across instances. Aggregate underlying histogram buckets properly and verify consistent units.

### Scenario R — SIEM Ingest Lag Creates False Traffic Drop

Exporter queues back up, delaying logs by 20 minutes and making SOC dashboards look flat.

**Guidance:** distinguish event time from ingest time, monitor scrape/collector freshness and log loss, and alert on telemetry lag. Rely on independent application SLIs to confirm live traffic.

## 34. Runbook for Anomalous Telemetry or Request Security Signals

### Phase A — Verify the Event and Scope

1. Record **incident timestamp**, cluster/region, service, namespace, revision, and route.
2. Classify symptoms: latency/error spike, policy deny, handshake failure, retry storm, missing traces, or data leak.
3. Read metrics from the **canonical reporter** without summing across proxies.
4. Check Collector/Prometheus ingestion health before drawing conclusions from sparse data.
5. Retrieve proxy access logs, traces, and app logs using correlation IDs.
6. Cross-check CNI/cloud flow logs if bypasses or L4 failures are suspected.
7. Audit recent mesh policy, certificate, route, Telemetry config, and workload rollouts.
8. Verify peer identities and end-user entitlements from trusted sources, never self-asserted headers.

### Phase B — Contain and Isolate

- **mTLS failure:** check CA/trust bundles/SDS, cert expiry, peer principals, and ALPN/SNI per service; never drop the cluster to plaintext.
- **Unexpected authorization deny:** identify policy owner, caller, scope, timestamp, and app route; keep valid deny policies active.
- **Retry storm:** inspect per-try timeouts, retry budgets, upstream health, and circuit breakers; never allow unbounded retries.
- **Missing metrics/traces:** inspect exporter queues, sampling, L7 coverage, receiver auth, and backend ingestion.
- **Data leakage:** halt capture of sensitive fields, restrict queries, and follow retention/credential incident procedures.
- **Egress bypass:** audit direct routes, CNI/security groups, gateway logs, source workloads, and alternate endpoints.

### Phase C — Controlled Recovery

1. Roll back faulty Telemetry/mesh edits using an approved, tested baseline.
2. Preserve required mTLS and `AuthorizationPolicy` controls; grant only time-bounded, approved exceptions.
3. Ensure application SLOs are protected from collector overload or tracing overhead.
4. Confirm metrics, access logs, and traces reappear at expected observation points.
5. Verify pipeline self-metrics and telemetry freshness return to healthy targets.
6. Run scoped positive and negative tests for mTLS, authorization, and egress paths.
7. Re-verify sampling ratios, cardinality, costs, and drop rates.
8. Validate DR/standby region policy and telemetry parity if cross-region.

### Phase D — Post-Incident Review

Document:
- root cause, detection timestamp, and customer/security impact;
- gaps in source telemetry, sampling, or schema definitions;
- misunderstood trust boundaries or enforcement points;
- permissions/actions capable of silencing or altering telemetry;
- PII/credential exposure scope and remediation actions;
- missing test cases with assigned owners and deadlines;
- updates to dashboards, SLIs, runbooks, and policy-as-code.

**A green operational dashboard is never enough to close an incident** if logs/traces still leak sensitive data, SLIs remain miscalculated, or egress security boundaries remain bypassed.

## 35. Common Mistakes

1. **Assuming the service mesh understands every business operation.** Proxies have no native awareness of DB transactions or domain logic.
2. **Assuming every request produces one log.** Multi-hop paths produce multiple records.
3. **Summing source and destination request metrics.** Causes double counting.
4. **Treating upstream attempts as user requests.** Retries distort counts.
5. **Checking only HTTP 5xx for gRPC.** `grpc-status` can signal failures inside HTTP 200 responses.
6. **Equating HTTP 200 with business transaction success.** Domain failures can still occur.
7. **Treating HTTP 403 as an outage.** Valid mesh denies indicate working security enforcement.
8. **Assuming verified mTLS grants API access.** `AuthorizationPolicy` and app authZ remain essential.
9. **Trusting client-supplied `X-Peer-Identity`.** It is not verified TLS state.
10. **Treating `traceparent` as a credential.** Trace IDs exist purely for correlation.
11. **Neglecting application context propagation.** Traces break across outbound clients and queues.
12. **Calculating error SLOs from sampled traces.** Sampling bias corrupts percentages.
13. **Assuming 100% tracing is free.** Proxies, collectors, and storage have finite limits.
14. **Assuming no trace means no request occurred.** Sampling or exporter drops may explain the gap.
15. **Putting user IDs, full URLs, or trace IDs in metric labels.** Causes cardinality spikes and PII exposure.
16. **Averaging per-Pod p95 latencies.** Never equals true service p95.
17. **Confusing histogram millisecond vs. second units.** Breaks latency dashboards.
18. **Ignoring client cancellations and transport resets.** Understates real error SLIs.
19. **Assuming every 503 came from the app.** Proxies emit local 503 replies too.
20. **Ignoring `response_flags` and TLS transport errors.** Misses network/proxy root causes.
21. **Instrumenting only ingress and claiming full internal visibility.** Leaves internal hops dark.
22. **Expecting full HTTP telemetry from ambient L4.** Waypoint/L7 must actually be on path.
23. **Expecting proxies to read HTTP headers inside TLS passthrough.** No L7 plaintext visibility exists.
24. **Relying solely on egress gateway logs to prove zero bypass.** CNI/firewall telemetry is required.
25. **Ignoring DNS, IPv6, QUIC, and direct cloud endpoints.** Leaves unmonitored channels open.
26. **Failing to track Collector received/exported/dropped metrics.** Permits silent signal loss.
27. **Omission of telemetry-absence and freshness alerts.** Empty graphs are misread as zero traffic.
28. **Neglecting log retention and tenant access controls.** Creates indirect data leaks.
29. **Logging `Authorization` headers in proxy access logs.** Exposes bearer tokens.
30. **Using raw paths/query strings as span names.** Leaks PII and explodes cardinality.
31. **Assuming mTLS on one hop protects the whole path.** Every boundary enforces its own policy.
32. **Failing to correlate policy revisions with request outcomes.** Slows regression triage.
33. **Ignoring certificate rotation and SDS sync health.** Causes sudden handshake outages.
34. **Conflating end-user identity with workload identity.** Breaks audit attribution.
35. **Replacing network flow logs with application logs.** Pre-app drops never reach app code.
36. **Attributing users strictly by post-NAT client IP.** Requires workload, timestamp, and verified identity context.
37. **Allowing unauthenticated cross-tenant trace lookup by trace ID.** Knowing an ID is not authorization.
38. **Enabling mesh-wide debug tracing to troubleshoot one service.** Wastes resources and raises exposure risk.
39. **Skipping dashboard schema validation after mesh upgrades.** Metric/label renames break alerts silently.
40. **Equating telemetry backend health with application health.** They are separate systems.
41. **Skipping security/telemetry parity tests during DR drills.** Standby regions often miss audit sinks.
42. **Running only positive tests.** Fails to verify denied requests are actually blocked.
43. **Pasting unredacted production logs into public tickets.** Loses control of sensitive copies.
44. **Omitting sampling/coverage uncertainty from reports.** Decisions rely on incomplete data.
45. **Leaving dashboards, alerts, and telemetry policies ownerless.** Encourages long-term config drift.

## 36. Checklist for Service Mesh Telemetry Deployment

- [ ] Request path diagrammed across clients, gateways, source/destination proxies, apps, and dependencies.
- [ ] Mesh enrollment, sidecar/ambient/waypoint usage, and non-mesh traffic inventoried.
- [ ] Canonical SLI reporter designated for user-facing requests.
- [ ] User requests clearly separated from upstream retry attempts.
- [ ] RED metrics (rate, errors, duration) plus saturation signals enabled.
- [ ] Metric units, histogram types, and label schemas standardized by version.
- [ ] PromQL queries and dashboards reviewed against double counting source/destination.
- [ ] gRPC status telemetry and HTTP/2/opaque TCP handling configured.
- [ ] Minimal access log fields defined without raw `Authorization`, cookies, or PII.
- [ ] `traceparent` propagation and required application SDK instrumentation verified.
- [ ] Async queue/message spans and span links designed.
- [ ] Sampling strategies, volume budgets, and dropped-span alerts configured.
- [ ] High cardinality, scrape payload sizes, and telemetry costs monitored.
- [ ] mTLS peer identities read exclusively from verified TLS state.
- [ ] Alerts configured for certificate expiration, SDS/CA health, and handshake errors.
- [ ] Mesh `AuthorizationPolicy` decision/deny events captured within appropriate scopes.
- [ ] Request IDs and trace IDs never treated as identity or authorization proofs.
- [ ] Gateway, mesh, and application authorization verdicts clearly distinguished.
- [ ] Network flow telemetry available when proxies miss or drop packets prior to L7.
- [ ] Direct egress bypasses and private endpoints controlled and audited.
- [ ] CNI/NetworkPolicy/security groups and workload identities applied to the telemetry pipeline.
- [ ] TLS/mTLS and least-privilege credentials enforced across exporters, collectors, and backends.
- [ ] Receiver, processor, exporter health, queues, and drops tracked.
- [ ] Alerts active for telemetry loss, ingestion lag, and missing scrape targets.
- [ ] Pre-export redaction, data classification, and retention enforced.
- [ ] Role- and tenant-scoped log/trace query access audited.
- [ ] Schema versioning, config ownership, and rollbacks established for Telemetry API rules.
- [ ] Sidecar/ambient/waypoint migrations and L7 coverage tested.
- [ ] Multi-cluster/multi-region resource tags and trust-domain boundaries validated.
- [ ] Positive and negative lab tests run for mTLS and authorization policies.
- [ ] Retries, timeouts, resets, and proxy-local 503 replies verified.
- [ ] Trace continuity verified across app HTTP and async workflows.
- [ ] Gateway SLIs tested against both gRPC and HTTP error responses.
- [ ] Log sanitization tested using synthetic dummy values, never real credentials.
- [ ] Negative tests run for egress bypasses and unauthorized callers.
- [ ] Confirmed applications are protected from Collector/trace exporter backpressure.
- [ ] Runbooks maintained for empty dashboards and broken traces.
- [ ] Approved process documented for temporary, scoped sampling increases.
- [ ] DR/failover parity verified for security telemetry and backend access.
- [ ] Teams agree a green chart alone never proves network or data authorization.

## 37. Quick Glossary

| Term | Definition |
|---|---|
| **Telemetry** | Measured/recorded signals used to observe system behavior |
| **RED** | Rate, Errors, Duration |
| **Four Golden Signals** | Latency, Traffic, Errors, Saturation |
| **Metric counter** | Cumulative monotonic metric typically queried with `rate` or `increase` |
| **Histogram** | Sample distribution grouped into buckets or native representations |
| **Cardinality** | Total unique time series created by metric label combinations |
| **Access log** | Per-request or connection event recorded at a proxy or application boundary |
| **Distributed trace** | Collection of spans tracing one end-to-end transaction |
| **Span** | Single timed unit of work within a trace |
| **Trace ID / Span ID** | Correlation identifiers for traces/operations, not credentials |
| **Trace Context** | Standard HTTP context propagation format, typically W3C `traceparent` |
| **Baggage** | Key-value attributes propagated across hops; must remain strictly bounded |
| **Head sampling** | Sampling decision made at request initiation |
| **Tail sampling** | Sampling decision made after observing request outcomes/spans |
| **Exemplar** | Link attaching a sample trace reference to a histogram observation |
| **mTLS** | Mutual TLS authenticating both client and server |
| **Peer identity** | Partner identity verified by TLS/mesh config |
| **SDS / xDS** | Mechanisms delivering secrets/configurations dynamically to proxies in Envoy-based meshes |
| **Sidecar** | Co-located proxy running alongside a Pod/application |
| **Ambient / waypoint** | Split L4 datapath and L7 proxy architecture used in ambient service meshes |
| **Collector** | Service receiving, processing, and exporting telemetry signals |
| **OTLP** | OpenTelemetry Protocol for transporting signals |
| **Reporter** | Source vs. destination vantage point label in mesh metrics |
| **SLI / SLO** | Service Level Indicator and Service Level Objective |
| **Policy deny** | Rejection issued by a policy enforcement point, distinct from application crashes |
| **Response flags** | Product-specific proxy transport/outcome diagnostic codes |
| **Telemetry freshness** | Recency of available telemetry relative to event occurrence time |

## 38. Summary

**Request observability via telemetry** turns service-to-service calls into actionable evidence covering **routing, latency, failures, identity, policy decisions, and change impact**. Inside a service mesh, **metrics** reveal trends and SLO burn, **logs** capture per-hop events and security verdicts, and **distributed traces** stitch instrumented and sampled hops together—yet all three carry constraints around coverage, trustworthiness, sensitive data, and cost.

Effective security observability in **SECURITY_NETWORK_SECURITY** requires separating **HTTP/gRPC/TCP outcomes**, **mTLS peer verification**, **mesh vs. application authorization**, **proxy-local errors**, **retry amplification**, **sidecar vs. ambient visibility**, and **control-plane audit events**. Mature systems do more than display clean charts—they prove **what telemetry sees, what sits in blind spots, whether signals arrive on time, who is permitted to query them, and what evidence proves blocked traffic stays blocked**.

Operationally, the core practice is to **establish a canonical SLI boundary, stitch paths with trustworthy trace/log correlation, protect privacy, control cardinality and sampling, monitor telemetry pipeline health, and run both positive and negative validation tests**. Only then can telemetry reliably detect incidents, localize failures, investigate suspicious network activity, verify mTLS, and support recovery without eroding security boundaries.
