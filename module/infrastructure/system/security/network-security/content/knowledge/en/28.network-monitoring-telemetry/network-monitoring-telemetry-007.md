# Network Path Metrics, Logs, and Traces

A user reports that the ordering application is “occasionally very slow.” The HTTP dashboard for the Orders service still shows low average latency. Meanwhile, the network team sees no saturated interfaces, yet the gateway logs several requests terminating with 504. Did the failure happen during DNS resolution, TCP/TLS setup, across the load balancer, inside the service mesh, in the backend API, or during a database call?

Answering this requires looking beyond a **single CPU metric** or **a single HTTP access log line**. You need to observe the **network path** through three complementary signals: **metrics** for trends and magnitude; **logs/events** for specific decisions and occurrences; and **traces** for causality and timing across contextualized operations. In many situations, you also need **flow records, packet/transport diagnostics, and topology** to pinpoint the exact network segment.

This lesson belongs to the **Network Monitoring and Telemetry** chapter of the **SECURITY_NETWORK_SECURITY** module. Its concepts connect with network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, Kubernetes/cloud networking, threat modeling, and intrusion monitoring.

> **Principle:** **Metrics reveal what changed; logs record which events or decisions occurred; traces show which components a task traversed and where time went.** No single signal can always see every hop a packet took or establish exact root cause on its own.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Define a request's **network path** across DNS, routing, firewalls, proxies, TLS, Kubernetes Services/CNIs, and backend hops.
2. Distinguish **metrics, logs, events, distributed traces, network flow records, and packet captures**; know which question each signal answers.
3. Select appropriate network metrics: **throughput, packets/bytes, drops, errors, RTT, TCP retransmissions, connection failures, DNS latency, TLS handshakes, HTTP latency**, and saturation.
4. Design labels/tags with safe cardinality, distinguish counters/gauges/histograms, and understand histogram quantiles.
5. Interpret **access logs, DNS logs, firewall/CNI flow logs, IDS/IPS alerts, and cloud flow logs** in context, avoiding mistaking “no log” for “no traffic.”
6. Understand traces/spans, trace context, client/server spans, sampling, and why **TCP hops or network devices may not appear in a distributed trace**.
7. Correlate all three signals by **time window, resource/service identity, request/trace ID, 5-tuple, and NAT mapping**, with confidence and limits stated explicitly.
8. Build dashboards, SLOs, alerting, and an evidence-backed investigation workflow for network path failures.
9. Control sensitive data, telemetry cost, retention, and observation access rights.
10. Construct a positive/negative test matrix to verify the telemetry pipeline works before a real incident hits.

## 2. What Is a Network Path?

A **network path** is the sequence of steps, components, and boundaries traffic traverses from client to destination. A single application can generate **multiple network paths**: client→gateway, gateway→API, API→other service, API→database, plus DNS, identity provider, telemetry, and OCSP/PKI paths depending on architecture.

Illustrative example:

~~~mermaid
flowchart LR
    B["Browser / client"]
    DNS["DNS resolver"]
    EDGE["CDN / WAF / LB"]
    GW["Ingress / API gateway"]
    NET["CNI / Service routing"]
    API["Orders API"]
    MESH["Mesh proxy"]
    DB[("Database")]
    B -.->|"DNS query"| DNS
    B -->|"TCP/TLS or QUIC"| EDGE
    EDGE -->|"TLS hop / proxy routing"| GW
    GW -->|"Ingress rules / service VIP"| NET
    NET -->|"To selected Pod"| API
    API -->|"Service-to-service flow"| MESH
    MESH --> DB
~~~

This diagram does not imply every deployment uses a CDN, WAF, gateway, sidecar, or database, nor that each arrow represents a single TCP connection. **Proxies commonly terminate one connection and open a fresh one**; each segment carries its own source/destination, timing, TLS peer, and failure modes.

### 2.1. Three Perspectives on the Path

| Perspective | Question | Unit of Observation |
|---|---|---|
| **Packet/flow** | Which interface/source did an IP flow cross toward which destination, and was it allowed or dropped? | L3/L4, 5-tuple, bytes/packets, flow verdict |
| **Connection** | How did DNS, TCP/TLS/QUIC handshakes, and sessions behave? | Endpoint, handshake, RTT, retransmissions, connection state |
| **Request/transaction** | Where did an API, gRPC, or business call spend time? | HTTP/gRPC request, span, trace, business operation |

An **HTTP request** is not synonymous with a **TCP connection**: HTTP/2 multiplexes multiple requests on one connection; keep-alive reuses connections; one business call can trigger retries and sub-requests. Conversely, a TCP flow may carry neither HTTP nor tracing.

### 2.2. Boundaries and Measurement Questions

| Hop | Start/End Points | What Can Happen |
|---|---|---|
| Client → DNS resolver | OS/browser → resolver | NXDOMAIN, SERVFAIL, timeout, cache miss, DNS poisoning |
| Client → edge | Client IP → public VIP/CDN | Packet loss, network congestion, TLS handshake failure |
| Edge/WAF → gateway | Reverse proxy → upstream | Block rules, wrong origin selection, 502/504, TLS mismatch |
| Gateway → Service/Pod | Ingress → CNI/LB/Pod | NetworkPolicy deny, stale endpoints, NAT/routing issues |
| Pod → another service | Mesh/tunnel → upstream | Service AuthZ deny, mTLS failure, retry storm |
| Service → DB | App connection pool → DB | Pool exhaustion, DB auth/lock/query delay |
| App → telemetry | SDK/agent → collector/backend | Dropped spans/logs, exporter queue full |

**Application errors can mimic network errors.** A gateway 504 can occur because the backend is unreachable on the network, or simply because the backend stalled on a slow database. You must isolate **which component emitted the 504 and on which hop the timeout occurred**.

## 3. Comparing Metrics, Logs, and Traces

| Signal | Nature | Answers Well | Cannot Answer Alone |
|---|---|---|---|
| **Metrics** | Time series values; aggregates or gauges/counters/histograms | When did errors jump, how did p95 latency shift, is a NIC saturated? | Which specific user request failed and why? |
| **Logs** | Timestamped event records with attributes and details | Who hit a firewall deny, which TLS alert fired, which upstream returned 503? | How do all logs of a request form a causal chain? |
| **Distributed traces** | Parent/child or linked spans representing workflow operations | How long did request A take across gateway→orders→payment? | Every router/packet hop or packet loss on uninstrumented links? |
| **Flow records** | Connection metadata like src/dst IP/port, protocol, bytes, decision | Which endpoints exchanged traffic, or hit a policy deny? | API payloads and user identity without enrichment |
| **Packet capture** | Sampled packet headers/payloads at capture point | TCP handshakes/retransmits, DNS queries, low-level protocol issues | Business intent, encrypted content, network-wide view from one tap |
| **Topology/config events** | Route, DNS, policy, deployment, and endpoint updates | Which change coincided with onset? | Causality without supporting flow/request evidence |

A **flow log** may be indexed inside a log store, yet conceptually it remains **flow-level telemetry**, not a trace. A **span event** inside a trace carries log-like attributes while staying bound to trace context. A **metric exemplar** can link a histogram sample to a trace ID (where supported); an exemplar does not mean every metric data point was traced.

### 3.1. Three Questions for the Same Failure

Suppose 5xx errors spike at 14:05:

1. **Metrics:** how far above baseline did the gateway 5xx rate climb, and how long did it last?
2. **Logs:** were the 5xx responses generated by the gateway on upstream timeout, by WAF policy, or returned by the backend?
3. **Traces:** among contextualized sampled requests, which hop consumed the bulk of wall-clock time?

Then cross-check **CNI/network flow verdicts, TCP RTT/retransmissions, DNS errors, and change events** to separate transport delays from app/DB slowness.

## 4. Choosing Signals at the Right Measurement Point

In network observability, measurement placement dictates what numbers actually mean:

~~~mermaid
flowchart TB
    subgraph SOURCE["Client / endpoint"]
      D["DNS timing, connect timing, TLS timing"]
    end
    subgraph MIDDLE["Network / gateways"]
      F["Interface counters / flow verdicts / RTT samples"]
      P["WAF, LB, proxy access logs and latency metrics"]
    end
    subgraph APP["Workload / application"]
      S["Client and server spans"]
      L["App logs / response outcome"]
      X["DB call spans and metrics"]
    end
    D --> F --> P --> S --> L --> X
    D -.-> COL["Telemetry collector / correlation"]
    F -.-> COL
    P -.-> COL
    S -.-> COL
    L -.-> COL
    X -.-> COL
~~~

| Measurement Point | Measurable Signals | Common Misinterpretations |
|---|---|---|
| **Client/browser** | DNS, connect, TLS, TTFB, request duration per client API | Connection reuse/caching makes DNS/TLS timings 0 on subsequent requests |
| **OS/network interface** | Bytes, packets, errors/drops, link state | Interface drops do not prove which request dropped |
| **Firewall/CNI** | Allow/deny verdicts by interface/identity/policy | Logs may be sampled; host traffic may sit out of scope |
| **Load balancer/proxy** | Request count, 4xx/5xx, upstream connect/response time | Proxy-generated 502/504 differs from backend-generated 5xx |
| **Service mesh** | TLS/peer identity, per-service connection/request stats | Blind to flows bypassing sidecars or excluded from capture |
| **Application instrumentation** | Request/operation spans, error semantics, dependencies | Cannot directly see uninstrumented switches/routers |
| **Database** | Connections, query latency, locks, rejected auth | Fast DB queries do not mean the network to the DB is fast |
| **Collector/backend** | Export lag, ingest drops, gaps | Cannot diagnose source causes without self-telemetry |

### 4.1. Time Reference and Clocks

Combining multi-host telemetry requires **clock synchronization** and timestamp discipline:

- **Event occurrence time** differs from **collector receipt time**.
- Clock skew can make downstream logs appear to arrive “before” the incoming request.
- Trace spans record start/end using local process clocks; cross-host subtraction errs under severe skew.
- **Monotonic clocks** inside each process/SDK accurately measure elapsed duration; synchronized wall clocks enable cross-system correlation.
- DNS caching, rate aggregation, and flow log delivery add observational lag.

Never deduce strict causal ordering from timestamps across two hosts unless **clock sync has been verified**.

## 5. Network Metrics: Definitions and Choosing the Right Type

### 5.1. Counter

A **counter** is a cumulative value that normally only increases, resetting only on process restart/counter reset—such as transmitted packets, TCP retransmission events, HTTP requests, or failed TLS handshakes.

Evaluate rates via **rate/increase over a window** instead of directly comparing raw counter totals across hosts with differing uptimes.

~~~text
net_tx_bytes_total{node="worker-a",interface="eth0"}
net_rx_packets_total{node="worker-a",interface="eth0"}
tcp_retransmissions_total{node="worker-a"}
http_requests_total{service="orders",status_code="503"}

These are HYPOTHETICAL metric names for illustration,
not default names from node_exporter/Prometheus/OTel.
~~~

Logic example:

~~~text
Bytes sent in 60s = counter(t1) - counter(t0)
Bytes/s = delta_bytes / 60
Bits/s = (delta_bytes * 8) / 60

Use direct subtraction ONLY when NO counter reset occurred.
Metric systems require reset-aware rate functions.
~~~

Before comparing utilization to line rate, verify **interface speed, duplex, framing overhead, bonding, tunnels**, and which protocol layer the byte metric counts. 100 Mbps reported by an app metric does not mean a 100 Mbps NIC is saturated.

### 5.2. Gauge

A **gauge** can rise or fall: active connections, queue depth, active sessions, link state, or healthy upstream count.

~~~text
active_connections{service="orders"}
proxy_pending_requests{gateway="edge-gw"}
available_upstreams{service="payments"}
collector_export_queue_length{pipeline="traces"}

Illustrative names; map to actual vendor telemetry.
~~~

Instantaneous gauges can miss **brief spikes** if scrape intervals are coarse. Never assume zero congestion merely because queue depth read 0 at poll time.

### 5.3. Histogram

A **histogram** groups observations into buckets—commonly used for DNS query duration, TCP connect time, TLS handshakes, HTTP request duration, and proxy upstream latency.

~~~text
network_path_request_duration_seconds_bucket{service="orders",le="0.1"} ...
network_path_request_duration_seconds_bucket{service="orders",le="0.5"} ...
network_path_request_duration_seconds_bucket{service="orders",le="+Inf"} ...
network_path_request_duration_seconds_sum{service="orders"} ...
network_path_request_duration_seconds_count{service="orders"} ...

Illustrative names following classic Prometheus histograms;
buckets are cumulative, not per-interval counts.
~~~

Never estimate “fleet p95” by averaging per-replica p95s. With classic histograms, **aggregate buckets across replicas first before computing quantiles**.

### 5.4. PromQL Examples on Hypothetical Metrics

Use these patterns only after verifying matching metric names and labels; never paste them assuming default exporters match.

~~~promql
# HTTP requests/second per service:
sum by (service) (
  rate(http_requests_total[5m])
)

# 5xx response percentage per service:
100 *
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)

# Estimate p95 over classic histogram buckets:
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(network_path_request_duration_seconds_bucket[5m])
  )
)

# TCP retransmission events per second per node:
sum by (node) (
  rate(tcp_retransmissions_total[5m])
)
~~~

**Caution:** PromQL outputs are meaningful only when exporters preserve proper labels, histogram buckets offer sufficient resolution, series have no gaps, and traffic is not double-counted. In particular, **retransmission rate** does not equal “packet loss rate” by simple division: a packet can retransmit multiple times, overlapping with congestion and reordering, so inspect complementary counters.

### 5.5. Organizing Metrics with RED and USE

| Framework | Dimension | Network Path Examples |
|---|---|---|
| **RED (service requests)** | Rate | Requests/s at API gateway or service |
| | Errors | 5xx, timeouts, TLS handshake failures, rejected upstream requests |
| | Duration | End-to-end or per-upstream p50/p95/p99 |
| **USE (resources)** | Utilization | NIC bandwidth utilization, proxy CPU, connection pool usage |
| | Saturation | Backlogs, queue occupancy, pending connections, drops |
| | Errors | NIC errors, interface drops, socket resource errors |

RED fits **request-oriented services**; USE fits **resource and interface capacity**. Not every path speaks HTTP requests: for DNS, track query rate/errors/latency; for VPNs, track tunnel up/down states, session counts, packet loss, and appropriate layer throughput.

## 6. Metrics Along Each Hop of the Network Path

A single generic **“network latency”** chart rarely suffices. Clarify **where** latency is measured, whether it includes app/DB processing time, and which connection pattern applies.

### 6.1. DNS Resolution

| Signal | Interpretation | Caution |
|---|---|---|
| DNS queries/second | Load on resolver | Caching cuts queries without reducing app requests |
| Query duration p95/p99 | Resolution time at measurement point | Client timeout differs from server response latency |
| NXDOMAIN rate | Nonexistent domains | Can stem from app configs/typos rather than attacks |
| SERVFAIL rate | Resolver failed to resolve | Can come from upstreams, DNSSEC, timeouts, or configs |
| Timeouts/retries | Timely reply missed | Does not pinpoint which link dropped packets |
| Cache hit rate | Resolver cache efficiency | High hit rates do not prove returned records are valid |
| DNS answer changes | Endpoint IP/CDN/policy changes | Can be routine scaling/GSLB |

**Example:** DNS p95 rises while HTTP latency stays low for connection-reusing calls. Because only **new connections** resolve DNS, you cannot conclude from average HTTP latency that DNS “had zero user impact.”

### 6.2. TCP Connections and Transport

| Signal | Suggested Meaning | Do Not Directly Infer |
|---|---|---|
| SYN attempts/connection failures | Ability to open connections | Timeouts could be firewalls, routing, dead servers, or backlogs |
| SYN retransmits | Handshake stalled on retry | Does not isolate which hop dropped SYN/SYN-ACK |
| Smoothed RTT / RTT samples | Round-trip estimate at one socket/sensor | Does not equal full HTTP request duration |
| TCP retransmissions | Segments retransmitted | Not an exact packet loss ratio |
| Receive/send queues | Endpoint buffering/congestion | Root cause unclear without CPU/app/network context |
| Reset (RST) events | Connections aborted via RST | Legitimate apps, proxies, or clients emit RSTs too |
| Connections in TIME_WAIT/ESTABLISHED | Socket state and churn | High TIME_WAIT alone is not a fault |
| Interface drops/errors | Drops/errors at NIC/queue/driver | Does not identify affected users or requests |

Rising TCP retransmissions paired with **p99 RTT, SYN timeouts, and interface queue drops** point toward transport stress, yet still require checking routes, backend saturation, proxy retries, and sensor location. If packet loss occurs on an uninstrumented hop, endpoint counters show only the **symptom**, not the failing link.

### 6.3. TLS and mTLS

| Signal | Causes to Investigate | Supporting Evidence |
|---|---|---|
| TLS handshake failures | Expired certs, SAN mismatches, wrong trust roots, protocol/cipher mismatches, missing client certs | TLS alerts, peer configs, cert metadata |
| Handshake duration | Fresh-connection latency, CA/crypto overhead, CPU pressure | Connection reuse rates, CPU/proxy stats |
| mTLS authorization rejects | Peer identity denied by policy | Service principals, policy IDs, AuthZ verdicts |
| Certificate expiry horizon | Upcoming expiration outage risk | Issuer inventory, cert age, rotation state |
| Proxy connection resets | Upstream TLS/transport faults or proxy policy | Separate upstream vs downstream reset causes |

**Never** set `verify=false` or bypass hostname verification just to make telemetry turn “green.” Valid TLS success requires **verified peer identity and trust chains** within policy.

### 6.4. Gateways, WAFs, Load Balancers, and Service Meshes

- **Request rate and status code distribution:** separate **gateway-generated** statuses from **upstream-returned** ones where products expose origin.
- **Upstream connect time:** time to open the backend connection, distinct from upstream response duration.
- **Request duration / time to first byte:** verify whether queuing, TLS setup, and response streaming are included.
- **Active/pending connections:** reveal backlogs, pool exhaustion, and fail-open/fail-closed transitions.
- **Retry count and attempts per request:** retries turn one client call into multiple upstream calls.
- **Routing decisions:** matched route, cluster/backend, endpoint, canary version, gateway policy.
- **WAF/IPS deny events:** rule ID, action, source context, false-positive baseline.
- **Mesh peer identity/mTLS:** service/workload principals and policy verdicts—covering only traffic traversing the mesh dataplane.

**A downstream 504 often means the upstream missed a deadline**, not that the upstream emitted HTTP 504. If a **gateway 502** came from failed upstream TLS handshakes, backend application logs will show no incoming request at all.

### 6.5. Kubernetes CNI / NetworkPolicy / Services

Characteristic nuances:

- Pod IPs and endpoints churn during rollouts and autoscaling.
- **ClusterIP** Services translate via dataplane NAT/load balancing to Pod endpoints.
- NetworkPolicy enforcement depends on the active CNI plugin and datapath.
- HostNetwork Pods, node-local DNS, egress gateways, and secondary interfaces may follow different enforcement paths.
- SNAT/DNAT alters source/destination IPs seen at different hops.

A CNI flow record may capture **source/destination Pod identity, namespace, policy verdict, and TCP port** depending on implementation; never assume all CNIs share identical schemas. Always check **actual plugin capabilities**, configs, and whether captures occur **pre- or post-NAT**.

### 6.6. Databases and Downstream Dependencies

When Orders → DB slows down, track:

- Database **connection pool wait time**, in-use vs idle connections.
- TCP connect time to DB and TLS errors where applicable.
- DB query execution time, lock waits, and active query concurrency.
- Auth failures, connection caps, and resource saturation.
- Client/proxy retries inflating real calls hitting the DB.

If a trace reports `db.query` took 450 ms, **that alone does not prove 450 ms of network latency**; it may include pool waiting, SQL execution, locks, or payload transfer. Separate transport metrics from DB internals.

## 7. Logs and Events: Event-Level Answers

During an incident, a log is actionable only when you know **where it originated**, **whether timestamps are accurate**, **whether it records an action or only an outcome**, and **whether collection was complete**.

### 7.1. Log Sources Along the Network Path

| Source | Typical Fields | Interpretation Risks |
|---|---|---|
| DNS resolver | qname, qtype, response code, latency, resolver identity | Caches or client DoH can bypass the monitored resolver |
| Host OS/kernel | Link state changes, routes, socket errors, kernel counters | Kernel does not log every individual packet |
| Firewall | Allow/deny, rule ID, src/dst/protocol/port | Policy logging may be disabled or sampled |
| VPC/VNet flow logs | Aggregated flow metadata, actions, interval bytes/packets | Aggregated records are not per-packet |
| Kubernetes CNI | Flow verdicts, src/dst Pod identities/policies | May omit node/hostNetwork traffic |
| L4/L7 LB | Backend picks, connect failures, resets, status codes | One proxied request generates two separate flows |
| API gateway/WAF | HTTP route, status, upstream timing, block rule | L7 logs absent if TCP/TLS fails prior to HTTP |
| Service mesh | mTLS principal, policy rejections, retries, routes | Misses traffic outside mesh sidecars |
| Application | Business errors, auth decisions, request IDs | Invisible to network drops occurring upstream |
| IDS/IPS | Detection signatures, confidence, drop actions | An alert does not prove an attack succeeded |

### 7.2. Sanitized Sample Log

~~~json
{
  "timestamp": "2026-11-28T07:05:12.340Z",
  "observed_at": "2026-11-28T07:05:12.410Z",
  "source": "api-gateway",
  "environment": "lab",
  "event_type": "http_upstream_timeout",
  "service": "orders",
  "route": "GET /orders/{orderId}",
  "status_code": 504,
  "status_origin": "gateway",
  "upstream_service": "orders-api",
  "upstream_connect_ms": 12,
  "upstream_response_ms": 800,
  "request_id": "req-lab-7f21",
  "trace_id": "a3a3a3a3a3a3a3a3b4b4b4b4b4b4b4b4",
  "policy_decision": "allow",
  "diagnostic_note": "synthetic-example"
}
~~~

**Assumption:** this record is synthetic, not from live production systems. `trace_id` helps only if both the gateway and downstream services propagate trace context accurately. Gateway logs show **gateway timeout**, yet cannot prove the 800 ms went to wire transit time.

### 7.3. Recommended Fields

| Field | Reason | Caution |
|---|---|---|
| Event timestamp, ingest timestamp | Time correlation, pipeline lag tracking | UTC alignment, clock skew |
| Service, environment, region/zone | Isolate failure domain | Avoid exposing sensitive internal host info publicly |
| Request ID / trace ID / span ID | Link workflow logs and spans | IDs never replace authN; validate formatting |
| Source/destination logical identity | Understand service-to-service topology | Pod UID/namespace outlast ephemeral Pod IPs |
| Source/destination IP:port + protocol | Reconcile flows and firewall verdicts | Requires NAT and port-reuse context |
| Direction/measurement point | Clarify ingress vs egress vantage | Never conflate upstream and downstream |
| Outcome/reason | Allow/deny/reset/timeout; HTTP status origin | WAF “deny” differs from firewall deny |
| Policy/rule ID and version | Prove rule evaluation at event time | Watch for policy drift across nodes/regions |
| Sampling/drop indicators | Clarify sampled vs complete counts | Never extrapolate exact totals blindly from samples |
| Sanitized error class | Categorize failures cleanly | Never log raw credentials or secrets |

### 7.4. Never Log Raw Credentials for Debugging Convenience

Never log access tokens, cookies, Authorization headers, API keys, TLS private keys, user passwords, or sensitive full request bodies. **IPs, hostnames, user IDs, and DNS query names can also constitute sensitive or personal data** depending on context.

Design for safety:

- **Standardize schemas** across network and application logs.
- Apply **redaction/tokenization** before storage and restrict log sources prone to secrets.
- Enforce **RBAC**, tight retention, encryption, and access auditing.
- Use **field allowlists** instead of dumping full HTTP headers/bodies.
- Tag **test/synthetic events** separately so probes never corrupt production incident stats.

### 7.5. Flow Log Aggregation and Sampling

Cloud flow records summarize traffic over capture windows rather than logging individual packets. Some platforms emit ACCEPT/REJECT verdicts at infrastructure points disconnected from application outcomes. Telemetry engines may also sample or filter flows.

**Missing flow logs** can happen because traffic bypassed that interface, logging was off, sampling skipped the flow, pipelines dropped records, filters excluded it, or routing took an unmonitored path. Monitor **pipeline health metrics** alongside positive controls before asserting “zero traffic.”

## 8. Distributed Tracing: From One Request to Multiple Spans

A **trace** captures linked operations in a workflow under a shared **trace ID**. Each **span** records an operation with start/end timestamps, parent/links, attributes, status, and optional events. Over HTTP/gRPC, trace context propagates via standard protocol headers or metadata.

### 8.1. Example Multi-Service Request

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway
    participant O as Orders API
    participant P as Payments API
    participant D as Database
    B->>G: GET /checkout (request context)
    G->>O: Upstream HTTP/gRPC + trace context
    O->>P: Charge/order verification
    P->>D: Query/update
    D-->>P: Result
    P-->>O: Payment result
    O-->>G: HTTP response
    G-->>B: HTTP response
~~~

Sample trace breakdown:

~~~text
Trace: 8c8c... (illustrative)
  gateway.handle_request            920 ms
    orders.http_server              875 ms
      orders.authz                   18 ms
      payments.http_client          810 ms
        payments.http_server         790 ms
          payments.db_pool_wait      500 ms
          payments.db_query         245 ms
~~~

Child span durations can **overlap**, so never blindly sum children to equal parent duration. When suspecting network latency, separate **client span duration**, **server span duration**, cross-host clock offsets, retries, and queues. Gaps between spans can come from the wire, proxies, queuing, or **instrumentation overhead**—never blame all gaps on packet transit.

### 8.2. W3C Trace Context and Propagation

HTTP stacks commonly propagate trace context using `traceparent` and `tracestate` headers. Example `traceparent` layout:

~~~text
traceparent: 00-a3a3a3a3a3a3a3a3b4b4b4b4b4b4b4b4-1111111111111111-01

version-trace_id(16-byte)-parent_span_id(8-byte)-flags
~~~

**Critical rules:**

- Incoming headers from clients are **untrusted input**; never treat them as authentication or authorization evidence.
- Trace IDs should be unpredictable when collision resistance matters and **must never embed user IDs, tokens, or secrets**.
- Across trust boundaries, gateways should normalize or re-seed context per policy and sampling rules, stopping clients from forcing 100% sampling uncontrolled.
- Govern `tracestate` and `baggage` (if enabled) to prevent leaks or cardinality explosions; never put PII or bearer tokens in baggage.
- Arbitrary TCP/UDP protocols do not natively carry trace headers; instrumentation or proxy support is required.

### 8.3. What Do Client Spans vs Server Spans Answer?

| Span | Typically Measured Duration | Limitations |
|---|---|---|
| HTTP client span at Orders | Time waiting for Payments, potentially including retries/pool wait | Does not automatically isolate RTT, wire queuing, and server work |
| HTTP server span at Payments | Time the server handler observed the request | Excludes upstream proxy/accept queues before server entry |
| DB client span | End-to-end driver/SDK call | Often combines pool wait, connect setup, query, and transfer |
| Ingress proxy span | Gateway downstream request handling | May combine client read/write, upstream retries, and buffering |
| Mesh proxy span | L7 proxy span if instrumented | L4-only flows typically lack HTTP spans |

**Distributed tracing is not traceroute.** It observes **instrumented application operations**, not individual routers, switches, physical links, or mid-path packet drops.

### 8.4. Missing Traces and Sampling

A request may lack a trace because:

- Head or tail sampling dropped it before or after capture.
- A client or service failed to propagate `traceparent`.
- The gateway stripped or reset untrusted incoming trace headers per security policy.
- Collector/exporter queues overflowed, backends lagged, or retention expired.
- Services lacked instrumentation or spoke an opaque L4 protocol.
- Propagation hit unsupported protocols or version mismatches.

Never interpret “missing trace for a failed request” as “the request never hit the service.” Cross-check **request IDs, access logs, flow counters, and collector health**.

### 8.5. Tracing and Retries

One incoming gateway request may trigger **multiple upstream attempts**. Well-instrumented traces distinguish:

- The original downstream request.
- Each individual upstream retry attempt.
- Selected backend instances/regions per attempt.
- Timeouts vs resets occurring between attempts.
- Network/request latency attributable to each attempt.

Counting retry attempts as client requests inflates traffic metrics and distorts user-facing error budgets.

## 9. Weaving Metrics, Logs, and Traces into One Narrative

### 9.1. Correlation Keys

| Key | Useful For | Limitations |
|---|---|---|
| **Trace ID / Span ID** | Linking spans with app/proxy logs | Absent from raw packets and unpropagated services |
| **Request ID** | Joining gateway and backend logs | Proxies may overwrite unless explicitly preserved |
| **Workload identity** | Service/namespace/SA topology pairs | Labels rotate on rollouts; not a human identity |
| **5-tuple** | Protocol, src IP:port, dst IP:port | NAT and ephemeral port reuse introduce ambiguity |
| **Connection ID** | Proxy/network socket events | One connection multiplexes many HTTP requests |
| **Timestamp + observation point** | Narrowing same window and hop | Clock skew, delivery lag, bucket aggregation |
| **Deployment/policy version** | Correlating with change rollouts | Time coincidence alone never proves causation |
| **Metric exemplar** | Pivoting from latency histograms to sample traces | Exemplars are samples, not exhaustive coverage |

### 9.2. 5-Tuples and NAT: Avoiding Misjoins

A **5-tuple** consists of protocol, source IP, source port, destination IP, and destination port. Example:

~~~text
Pre-SNAT:
  TCP 10.1.4.25:51042 -> 198.51.100.20:443

Post-SNAT (illustrative):
  TCP 203.0.113.9:62001 -> 198.51.100.20:443

Behind reverse proxy:
  TCP 10.2.3.10:42881 -> 10.2.5.17:8080
~~~

The IPv4 examples above use private or **documentation ranges**. These represent **two or three separate connection segments**; never join them solely by destination IP and port. Use **NAT translation logs, connection IDs, precise timestamps, proxy request IDs, host/interface context, and topology**.

### 9.3. Strong vs Weak Correlation Conditions

~~~text
STRONG (within same workflow):
  Properly propagated Trace ID
  + matching gateway request ID
  + backend span / access log
  + matching proxy upstream target & valid time window

MEDIUM:
  service identity + source/destination ports
  + tight timestamps + route/policy version

WEAK:
  "Both logs happened in the same minute"
  or "Same public IP behind NAT"
~~~

**State confidence clearly in incident reports**: “evidence confirms” differs sharply from “suspected due to timestamp overlap.” Never force a sampled flow log onto a sampled trace to claim they represent the identical request without binding keys.

## 10. Telemetry Pipeline: From Instrumentation to Analysis

A typical pipeline connects:

~~~mermaid
flowchart TB
    subgraph SOURCES["Instrumentation / sources"]
      NET["Host / CNI / firewall / cloud flow"]
      HTTP["Gateway / service / proxy"]
      DNS["DNS / PKI / TLS logs"]
      APP["Application traces / logs"]
    end
    NET --> AGENT["Local agents / exporters"]
    HTTP --> AGENT
    DNS --> AGENT
    APP --> AGENT
    AGENT --> COL["Collectors: receive, batch, enrich, filter, sample"]
    COL --> MET["Metric backend + dashboards"]
    COL --> LOG["Log store / search"]
    COL --> TRACE["Trace backend / service graph"]
    COL --> HEALTH["Pipeline self-telemetry / alerts"]
    MET --> SOC["SRE / SOC triage"]
    LOG --> SOC
    TRACE --> SOC
~~~

**OpenTelemetry** defines **metrics, logs, traces, resource attributes, and the Collector** to unify pipelines. However, **network interface counters, firewall flow logs, and CNI policy verdicts do not magically become distributed spans**—they require appropriate exporters, agents, adapters, and source-specific field mappings.

### 10.1. What Enrichment Adds Value?

- Cluster, environment, region/zone, node, namespace, and workload/ServiceAccount identity.
- Service name/version, deployment revision, and gateway route/policy ID.
- Network segment/subnet, interface, direction, and observation point.
- Trace/request IDs when propagation actually took place.
- Sampling metadata and collector version.

Never turn raw user IDs, full URLs with object IDs, dynamic IP:ports, or trace IDs into **metric labels** for every request due to **cardinality explosions**. Keep high-cardinality attributes in **logs and traces** governed by sampling and retention.

### 10.2. Collectors Can Become Failure Points

When queues fill, exporters time out, or backends saturate:

- **Metrics lag or develop gaps**.
- Logs and spans drop silently or arrive truncated.
- Sampling policies may skew which requests survive.
- Node/collector CPU/memory spikes can starve co-located workloads.

Monitor self-telemetry covering **accepted/refused records, dropped items, queue utilization, export failures, retries, ingest lag, and collector CPU/memory** using the exact metric names of your deployed stack.

### 10.3. Prevent Telemetry from Causing Incidents

Never turn on full payload logging, 100% tracing, or unrestricted packet capture across production interfaces without evaluating:

- Telemetry backend throughput and storage capacity.
- Agent and proxy CPU/RAM overhead.
- Retention, encryption, and privacy exposure.
- Sensitive payloads leaking into packets or bodies.
- Sampling caps, filtering rules, and backpressure behavior.
- Kill-switches or throttling steps if collectors threaten application SLOs.

## 11. Sampling, Cardinality, and Observation Gaps

### 11.1. Why Sampling Is Necessary Yet Risky

At millions of requests per day, capturing **100% of spans, access logs, and flow records** overwhelms cost/bandwidth and collects excessive data. Sampling retains a subset.

| Mechanism | Concept | Analytical Risk |
|---|---|---|
| **Head-based trace sampling** | Decides keep/drop near request entry | Easily misses rare errors happening downstream |
| **Tail-based trace sampling** | Buffers spans and selects traces by outcome | Needs state/routing/memory; missing spans distort selection |
| **Probabilistic flow sampling** | Captures a fraction of flows/packets | Rare attacks or short flows can disappear completely |
| **Log filtering** | Retains only specific event classes/severities | Can strip low-level context needed to diagnose failures |
| **Metric aggregation** | Summarizes instead of storing raw requests | Cannot reconstruct individual request details |

With tail sampling across multiple collector instances, trace routing must keep all spans of a trace together. Dropping half the spans yields **misleading trace graphs about where latency occurred**.

### 11.2. Sampling Bias in Investigations

Suppose the true error rate is **0.1%**. A 1% head sample may retain almost zero error traces over short windows, especially at modest QPS. Never conclude “no errors happened” simply because error traces are absent—verify against **total error counters, gateway logs, and CNI flow metrics**.

Conversely, a trace store dominated by errors via tail sampling **does not reflect global traffic latency**. Never compute global p95 by averaging spans inside an error-biased trace sample.

### 11.3. High Cardinality from Network Identifiers

A metric carrying labels like:

~~~text
request_duration_seconds{
  user_id="random-user",
  source_ip="dynamic-ip",
  source_port="ephemeral",
  request_id="unique",
  path="/orders/123456"
}
~~~

creates a distinct time series for virtually every request, blowing up index size, memory/CPU, and slowing dashboards/alerts. **Never put request ID, trace ID, tokens, or unparameterized URLs with object IDs into metric labels**.

Instead:

~~~text
request_duration_seconds{
  service="orders",
  route="GET /orders/{orderId}",
  environment="production",
  status_class="5xx"
}
~~~

Keep detailed identifiers in **logs/traces** under tighter retention and access policies. Watch **host/pod UID** labels under heavy autoscaling too, as they still generate sizable churn.

### 11.4. Understanding “Telemetry Gaps”

A healthy collector process does not prove **all upstream sources are delivering data**. Monitor:

- **Source heartbeats** and ingestion delay per telemetry type.
- Expected vs observed event rates by service, namespace, and region.
- Collector receiver/exporter drop and retry counters.
- Active sampling configs and configuration change records.
- Clock sync status and timestamp anomalies.
- Gaps from log rotation, agent restarts, throttling, or egress policies blocking exporters.
- TLS/authentication on telemetry transport to prevent spoofing or bogus events.

**If logs vanish during an incident, never assume “no suspicious traffic occurred.”**

## 12. SLIs, SLOs, and Alerting for the Network Path

Avoid applying one rigid threshold across every path. Real-time APIs, nightly VPN backups, and checkout flows carry very different latency and loss budgets.

### 12.1. Distinguishing User Outcomes from Infrastructure Health

| Indicator | Layer | Question |
|---|---|---|
| Successful HTTP requests / eligible requests | End-user/request SLI | Can users complete their operations? |
| Ingress request p95 latency | End-user/request SLI | How fast does the service feel to users? |
| DNS query success/duration | Dependency SLI | Is service discovery working reliably? |
| TCP connect success/RTT | Transport SLI | Are connections establishing cleanly? |
| Gateway upstream timeout rate | Proxy SLI | Are upstreams responding within deadlines? |
| CNI policy deny count | Security/flow metric | Are policies blocking connections? |
| TLS/mTLS handshake failure rate | Security/connectivity | Are peer validation or trust failing? |
| NIC drops/retransmissions | Infrastructure symptom | Are links/buffers dropping packets? |
| Collector export success/delay | Observability SLI | Is monitoring data trustworthy right now? |

**Never equate p95 HTTP request latency with “network-only latency”**: it encompasses queuing, compute, API auth, DB queries, retries, and payload transfer.

### 12.2. Illustrative SLO Example

~~~text
Sample Lab SLO (NOT a universal standard):
  Over a rolling 28-day window,
  at least 99.9% of "eligible" requests to Checkout API
  return business-defined success
  and the majority meet the agreed latency target.

Definition of "eligible" must state:
  - Included request types and routes.
  - Whether client-caused 4xx input errors are excluded.
  - How gateway timeouts are counted.
  - Whether synthetic probes are excluded.
  - Separation of health/readiness probes from business traffic.
~~~

Numbers here are exercises; each team anchors SLOs to product goals and measurement methodology. Counting **HTTP 403 from unauthorized users** as an “availability outage” corrupts SLIs, while stripping gateway 5xx errors falsely inflates success rates.

### 12.3. Symptom + Impact Alerting

Strong alerts combine:

1. **User impact:** error rate or latency breaching threshold persistently.
2. **Failure domain:** cluster, region, gateway route, Service, or node pool.
3. **Diagnostic clues:** DNS errors, TLS failures, TCP retransmissions, CNI denies, backend pool pressure.
4. **Telemetry trustworthiness:** pipeline gaps, counter resets, or sampling shifts.
5. **Runbook:** direct links to correlated logs, traces, verification steps, and owners.

Never page engineers simply because `CNI denied flows > 0`: default-deny policies are supposed to block unapproved traffic. Evaluate against baselines, source workloads, policy changes, and actual service impact.

### 12.4. Organizing Dashboards by Perspective

**Dashboard A — End-user/edge:** request rate, 4xx/5xx by origin, p95/p99 latency, TLS errors, origin connect time, upstream retries.

**Dashboard B — Network path:** DNS p95/RCODEs, TCP connect/RTT/retransmissions, NIC utilization/drops, firewall/CNI verdicts, VPN tunnel state, NAT gateway errors.

**Dashboard C — Dependencies:** service versions, DB pool wait, backend queues, mesh mTLS/AuthZ, EndpointSlice changes, retries, database errors.

**Dashboard D — Telemetry health:** collector queues/drops/export lag, source heartbeats, sampling settings, clock sync, pipeline uptime.

Separating views stops teams from conflating **user impact** with **underlying symptoms**. Keep shared timezones, aligned time pickers, and correlated drill-downs across all dashboards.

## 13. Case Study: Gateway 504 While API CPU Stays Normal

### 13.1. Scenario Description

At 14:00, traffic in a lab cluster follows:

~~~text
Browser → DNS → Edge LB → Ingress gateway
  → Orders API (Kubernetes)
  → Payments service (mesh)
  → Payments DB
~~~

Symptoms:

- Gateway HTTP 504 errors surge during checkout.
- Orders API CPU stays normal.
- Node NIC bandwidth remains low.
- Average latency looks calm, yet p99 climbs sharply.
- At 13:58, a Payments connection pool configuration change landed.

**Never conclude the 13:58 pool change caused the outage solely by timestamp overlap.** Treat it as a hypothesis requiring verification.

### 13.2. Gathering All Three Signals

**Metrics:** Gateway `5xx_rate` climbs; `upstream_connect_duration` stays steady; `upstream_response_duration` and `payments_db_pool_wait_p99` spike; node `tcp_retransmission_rate` barely moves in that failure domain.

**Logs:** Gateway logs `upstream_response_timeout`, route `POST /checkout`, upstream `orders-api`, and request IDs. Orders logs timeouts calling Payments. Payments logs DB pool acquisition timeouts and pool saturation; DB server health checks stay green.

**Traces:** Sampled traces show Orders waiting on Payments client spans; Payments spans show long `db_pool_wait` preceding `db_query`. TCP connects and TLS handshakes on instrumented paths look normal.

### 13.3. Evidence-Backed Interpretation

~~~mermaid
flowchart TD
    A["Gateway 504 spike"] --> B["Did gateway upstream connect time rise?"]
    B -->|"Negligible change"| C["Gateway upstream response time rose"]
    C --> D["Traces show Orders → Payments slow"]
    D --> E["Payments DB pool wait p99 surged"]
    E --> F["Hypothesis: pool sizing, leak, or DB issue"]
    F --> G["Inspect DB pool metrics, logs, load, and change diff"]
    G --> H["Canary fix; verify 5xx/p99/queue afterward"]
~~~

**Conditional conclusion:** evidence **strongly favors Payments connection pool saturation** over node packet loss. Still confirm metric sources, trace samples, and control probes without blindly ruling out network faults if coverage had gaps.

### 13.4. Common Anti-Patterns

- Looking only at gateway 504s and blindly bumping timeouts to several minutes.
- Seeing normal Orders CPU and clearing all dependencies of suspicion.
- Inspecting one error trace and blaming every 5xx on the DB pool.
- Checking retransmissions on **one node** and declaring the whole network path lossless.
- Seeing a 13:58 change event and rolling back immediately without checking impact metrics.
- Turning on unlimited full access logs, trace bodies, and PCAP across production just to “get data.”

### 13.5. What to Measure Post-Remediation

- End-to-end request success/errors and p95/p99 latency per route.
- Payments DB pool wait histogram and in-use vs available connections.
- Gateway retry attempts and upstream timeouts.
- Queue saturation and DB query/lock durations if relevant.
- Collector ingestion completeness confirming spans/logs were not dropped.
- Canary regressions verifying service identities and authorization still pass.

## 14. Symptom-Driven Triage Workflow (Not Tool-Driven)

### Step 1 — Confirm Real Impact

Identify affected routes, user cohorts (without storing unneeded PII), failure window, impact percentage, error origin, and SLO impact. A failing synthetic probe might reflect test setup rather than users; an API returning HTTP `200` can still deliver broken business data.

### Step 2 — Locate the First Hop Showing Failure Evidence

Trace client → DNS → TCP/TLS → edge/gateway → CNI/service → application → dependencies. Compare **points immediately before and after the suspect hop** rather than lumping everything into “the network.”

### Step 3 — Verify Telemetry Health Itself

Audit time ranges, clocks, pipeline lag, labels, sampling, and dropped records. Absent logs never prove packets failed to arrive.

### Step 4 — Separate Transport from Application

| Symptom | Where to Investigate |
|---|---|
| DNS errors spike; TCP not attempted | Resolvers, records, NodeLocal DNS, egress policies |
| SYN timeouts, TCP connect errors | Firewalls, routing, backend listeners, capacity, packet loss |
| TLS handshake failures | Certificates, hostnames, trust roots, mTLS policies, protocols |
| Gateway connect fast, response time slow | Backend queues, app code, DB locks, retries |
| CNI denies match error timestamps | Policies, Pod labels, namespaces, ports, asymmetric rules |
| App HTTP 403 while network flows allow | App AuthZ or service mesh L7 policies |
| Elevated DB pool wait | Pool configuration, leaks, DB capacity, backend blocking |
| Traces missing while logs/metrics exist | Sampling, context propagation, collector queues |

### Step 5 — Cross-Check Changes

Audit deployments, NetworkPolicies, firewall rules, DNS/PKI rotations, gateway configs, mesh policies, autoscaling, and cloud route tables inside the window. **Temporal correlation is a lead, never proof of causation.**

### Step 6 — Test Hypotheses Safely

Use lab traffic, canaries, or approved probes requiring both a **positive control** (healthy path) and a **negative/control case**. Proving a NetworkPolicy deny requires an explicit **flow deny verdict**, not merely a failed connect attempt.

### Step 7 — Minimal Remediation, Monitoring, and Rollback

Fix the exact failing endpoint, route, policy, certificate, or pool. Require approval, versioning, canary validation, SLO tracking, and rollback readiness. Never disable TLS verification, delete default-deny rules, or open all egress ports simply to make dashboards look green.

### Step 8 — Postmortem and Targeted Observability Improvements

Add whichever spans, fields, metrics, or health checks were **missing to disambiguate the failure**, without indiscriminate over-collection. Document root cause, evidence quality, timeline, and owners.

## 15. Security Monitoring Along the Network Path

Metrics, logs, and traces also surface security risks, though **network security requires policy and behavioral context** rather than raw spikes.

| Signal | Security Question | Limitations |
|---|---|---|
| Firewall/CNI denies jump from a workload | Is a workload attempting lateral movement? | Could be legitimate service discovery or probes |
| NXDOMAIN jumps on one host | Misconfiguration/typo or DNS abuse? | Does not prove tunneling or exfiltration on its own |
| Invalid TLS peer/cert errors | Misconfiguration, broken rotation, or impersonation? | Does not prove a compromise succeeded |
| Unexpected egress dest/port | Calling outside dependency inventory? | Shared CDN IPs and NAT create false alarms |
| Login/AuthZ rejects inside trace/request | Which layer denied the service/user? | Network allow differs from user permission |
| Outbound flow volume spikes to another region | Legitimate backup or exfiltration? | Needs data classification, owner, timing, approval |
| Policy config versions drift across nodes | Did rule drift widen access? | Needs effective rule/flow tests |
| Trace from benign service to rare admin API | Possible service-identity abuse? | Traces exist only where instrumented |

### 15.1. When “No Trace/Log” Is a Critical Finding

Suppose a database receives traffic from an unfamiliar network, yet CNI flow logs show zero matching entries. Possible explanations include: the DB sits outside CNI scope, traffic arrived via hostNetwork, flow sampling dropped it, logs failed, or another route exists. **Observability gaps require investigation**, yet are not proof of “policy bypass” until topology and enforcement paths are verified.

### 15.2. Telemetry Does Not Replace Enforcement

Logging an unauthorized request without blocking it is observation, not prevention. In Zero Trust and service-mesh architectures:

- **NetworkPolicy/firewalls** constrain network reachability.
- **TLS/mTLS** authenticates peers and protects hop transport.
- **Service/app AuthZ** restricts allowed operations and objects.
- **Telemetry** audits activity, validates controls, and alerts anomalies.

All layers must work together; an alerting dashboard never replaces ACLs, certificate verification, or authorization enforcement.

## 16. Safe Observation Commands on Hosts and Kubernetes

The commands below target **machines and clusters you are authorized to inspect**. They do not alter firewalls, escalate privileges, open ports, or run packet captures. Outputs often expose sensitive IPs, routes, service names, and namespaces; **never paste raw outputs into public channels**.

### 16.1. Linux: Interfaces and TCP Sockets

~~~bash
# List interfaces and addresses.
ip -br address

# View interface packet/byte/drop/error statistics.
ip -s link

# Read IPv4/IPv6 routes for default and custom paths.
ip -4 route show
ip -6 route show

# Summarize socket states without modifying sockets.
ss -s

# List TCP sockets and states; may expose internal IPs.
ss -tan

# Kernel TCP counters (field names vary by OS/version).
cat /proc/net/snmp
cat /proc/net/netstat
~~~

**How to read outputs:** `ip -s link` shows interface counters, not HTTP p95 latency. `ss -tan` reflects sockets only on that host; routed or proxied flows passing through separate nodes/Pods will not appear. `/proc/net/snmp` and `/proc/net/netstat` hold cumulative kernel counters that reset on reboot and demand checking field semantics before computing ratios.

### 16.2. Linux: Inspecting Existing TCP Socket Details

~~~bash
# Read-only TCP socket diagnostics; may include rtt, rto, retrans
# for kernel-tracked sockets depending on version.
ss -ti
~~~

This command **never sends ping probes to targets**; it reads existing kernel TCP diagnostic state locally. A single socket's RTT does not equal latency for all clients, and values vary by TCP stack implementation and socket health.

### 16.3. Windows PowerShell: Network Counters and Sessions

~~~powershell
# Read-only network adapters and counters.
Get-NetAdapter
Get-NetAdapterStatistics
Get-NetIPConfiguration

# List active TCP connections; handle exposed IPs carefully.
Get-NetTCPConnection | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

# Read-only routing table.
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
~~~

On locked-down machines, commands may require specific OS roles or modules. If access is restricted, **never escalate privileges just to complete an exercise**; ask an administrator for sanitized outputs.

### 16.4. Kubernetes: Resource and Topology State

~~~bash
# Avoid confusing test clusters with production.
kubectl config current-context

# List Pods/Services/EndpointSlices within RBAC permissions.
kubectl get pods -A -o wide
kubectl get services -A
kubectl get endpointslices -A

# Inspect NetworkPolicy objects; existence does not prove CNI enforcement.
kubectl get networkpolicies -A

# Read-only cluster events within permitted scope.
kubectl get events -A --sort-by='.lastTimestamp'
~~~

**Kubernetes events are not full audit logs**; they have short retention, collapse repeated items, and omit most CNI/firewall decisions. Pods stuck in `Pending` or `CrashLoopBackOff`, or shifting `EndpointSlice` targets, are signals to cross-check against metrics, logs, and traces.

### 16.5. Traffic Probes Strictly Inside Authorized Labs

Test a **lab HTTP endpoint** listening on loopback without dumping response bodies:

~~~bash
# Run ONLY if the lab service at localhost:8080 is configured.
# This probe sends a live HTTP request; it is NOT strictly read-only.
curl --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code} total=%{time_total}s connect=%{time_connect}s tls=%{time_appconnect}s\n' \
  http://127.0.0.1:8080/health
~~~

Because the scheme is **HTTP**, `time_appconnect` normally reports 0; never conclude “TLS handshake was super fast.” Latency measured by `curl` reflects **the probe client's vantage**, not remote users. On lab HTTPS endpoints, supply valid certificates and **never pass `-k`** to disable verification.

**Never turn on `tcpdump`/pcap full packet capture in production as a routine first step**: packets can capture credentials, PII, or secrets, and wrong interfaces mislead analysis. Any needed capture requires explicit scope/approval, tight filters, bounded duration, and encrypted storage.

## 17. Privacy and Securing the Telemetry Pipeline

Telemetry is never harmless merely because it is labeled “technical logs.” IPs, DNS queries, URL paths, service maps, principals, HTTP headers, and traces reveal users, internal architectures, tenants, business patterns, and sensitive operations.

### 17.1. Threat Model of the Monitoring Platform Itself

- **Confidentiality:** who can read logs, traces, and flow records containing internal topologies and user metadata?
- **Integrity:** can an attacker inject fake logs, skew metrics, erase trails, or silence alerts?
- **Availability:** will collector/backend overload degrade production services?
- **Privilege:** what host capabilities do DaemonSets or network agents hold (e.g., host networking, runtime sockets)?
- **Data lifecycle:** how are retention, privacy rules, encryption, and compliance governed?
- **Cross-tenant isolation:** can operators for Tenant A read traces belonging to Tenant B?

### 17.2. Corresponding Controls

| Risk | Control |
|---|---|
| Leaked tokens/secrets | Field allowlists, redaction, secret scanning, payload limits |
| Spoofed telemetry | Agent identity, mTLS/authN to collectors, ingress ACLs |
| Log deletion/tampering | Storage IAM, append-only/immutable retention where required, audit trails |
| Data exfiltration via collectors | Egress allowlists, private endpoints, network segmentation |
| Over-privileged collectors | Least privilege, avoid mounting Docker/CRI sockets unless strictly required |
| Cardinality/volume explosions | Label hygiene, rate limits, sampling, cost/budget alerts |
| Multi-tenant topology/IP leaks | Data partitioning, RBAC/ABAC, pseudonymization where appropriate |
| Data loss during incidents | Queuing/backpressure, source health monitoring, bounded local buffers |

**Never let the telemetry stack become a backdoor host-control plane.** If an agent requires eBPF, host PID/network namespaces, or runtime sockets, threat-model and tightly scope those privileges. Collecting application logs rarely requires Docker daemon access.

### 17.3. Aligning SOC and SRE

SRE focuses on availability, latency, and capacity, whereas SOC focuses on identity, policy drift, lateral movement, and data misuse. Both teams should share **consistent topology definitions, synchronized timestamps, request/policy IDs, and incident timelines**, while enforcing least-privilege access over granular payloads.

SOC should not require reading every user request body, nor should every application developer browse security investigations just to debug latency.

## 18. Threat Modeling: 22 Common Network Path Monitoring Pitfalls

| ID | Risk | Symptom / Blind Spot | Verification and Mitigation |
|---|---|---|---|
| T01 | **Watching only CPU and bandwidth** | Network path fails while resource graphs look green | Track RED + DNS/TCP/TLS/proxy/dependency metrics |
| T02 | **Calling any HTTP 504 “packet loss”** | Gateway timed out waiting on backend pool | Check traces + upstream timings + DB pool metrics |
| T03 | **Treating traces as packet routes** | Assuming missing router hops mean direct paths | Keep application spans distinct from L3/L4 telemetry |
| T04 | **Broken trace context** | Client/server spans fail to stitch together | Verify W3C propagation and gateway trust boundaries |
| T05 | **Sampling drops rare failures** | No error traces despite climbing 5xx metrics | Pair tail sampling with total error metrics and logs |
| T06 | **Biased trace samples** | Computing global p95 from error-skewed trace sets | Measure latency SLIs via full-population histograms |
| T07 | **Exploding metric labels** | TSDB melts down from user_id/request_id labels | Keep labels low-cardinality; push IDs to logs/traces |
| T08 | **Counter resets read as negative traffic** | Negative byte deltas after process restarts | Use reset-aware rate functions |
| T09 | **Wrongly aggregating replica p95s** | Averaging pre-computed percentiles | Sum histogram buckets before computing quantiles |
| T10 | **NAT hides original client** | Misjoining 5-tuples across hops | Use NAT logs, proxy request IDs, time/location |
| T11 | **Clock skew scrambles timelines** | Downstream logs appear before requests | Enforce NTP/sync; compare event vs ingest times |
| T12 | **Missing logs read as zero traffic** | Flow sampling or dead collectors go unnoticed | Monitor heartbeats, queue health, synthetic controls |
| T13 | **Ambiguous HTTP status origin** | Unclear if 502/504 came from gateway or app | Log status_origin and upstream connect/response times |
| T14 | **CNI blind to hostNetwork paths** | Flow gaps around host-networked Pods | Document host-level controls and test explicitly |
| T15 | **DNS caches hide resolver faults** | Probes hit cached records while cold clients fail | Run cache-aware client DNS tests |
| T16 | **IPv6 neglected in monitoring** | IPv4 looks green while IPv6 clients fail | Monitor and test dual-stack DNS/routes/flows |
| T17 | **Retries double-count user traffic** | Upstream retry storms inflate request totals | Log gateway vs upstream attempt counts separately |
| T18 | **Pipeline silently drops telemetry** | Blank charts during overload incidents | Alert on collector queues, drops, and export lag |
| T19 | **Logs store raw tokens/PII** | Access logs dump headers or request bodies | Enforce redaction, allowlists, RBAC, short retention |
| T20 | **Untrusted client trace headers** | External clients force 100% sampling or abuse baggage | Sanitize and enforce gateway sampling boundaries |
| T21 | **Over-privileged observability agents** | Monitoring agents hold root/CRI socket power | Enforce least privilege, hardening, permission audits |
| T22 | **Correlation mistaken for causation** | Blaming the 14:00 deploy without tests | Pair change correlation with positive/negative controls |

### 18.1. Prioritizing by Failure Domain

Prioritize based on **user impact, blast radius, data sensitivity, available evidence, and rollback speed**. Losing all flow logs while firewall rules change carries far greater security urgency than a 5 ms latency bump on a low-traffic internal route.

### 18.2. Distinguishing Visibility Gaps from Security Bypasses

Absent CNI logs do not automatically prove CNI bypass. Verify:

1. Did traffic actually cross an interface/Pod datapath covered by the CNI?
2. Is logging enabled for both allow and deny verdicts on that flow class?
3. Are sampling, filters, or collector queues dropping records?
4. Did traffic take hostNetwork, node interfaces, VPNs, LBs, or cloud private paths?
5. Do firewalls, endpoints, or application logs hold independent evidence?

Only after verifying physical/logical paths and enforcement engines can a true bypass be claimed.

## 19. Quality Test Matrix for Metrics, Logs, and Traces

Run tests strictly in **lab environments or authorized test systems**. Pair negative tests with a **healthy positive control**; a probe failing because a backend service does not exist proves nothing about firewall enforcement.

| ID | Test | Expected Outcome | Evidence |
|---|---|---|---|
| P01 | Valid HTTP request to lab Orders | Request metrics rise; gateway/app logs share request ID | Counter rates, request ID |
| P02 | Traced request across gateway→Orders | Client and server spans link in one trace | Trace graph, context propagation |
| P03 | Valid DNS lookup to managed resolver | DNS duration and RCODE captured | Resolver metrics and logs |
| P04 | Valid TLS handshake to lab endpoint | Succeeds with verified peer identity | Client certificate verification status |
| P05 | Healthy TCP connection | Clean connect and matching socket states | Client + OS telemetry |
| N01 | Controlled timeout producing 504 in lab | Gateway logs identify gateway upstream timeout | Gateway upstream event |
| N02 | DNS NXDOMAIN on test domain | NXDOMAIN event recorded without exposing secrets | Resolver logs |
| N03 | Lab policy-denied flow | CNI/firewall logs deny while positive control stays healthy | Rule ID + positive control |
| N04 | Wrong TLS cert hostname in lab | Client aborts handshake without skipping validation | TLS alert, error category |
| N05 | Unauthorized mTLS identity | Mesh/service AuthZ denies at right layer | Peer principal + verdict |
| N06 | Service stops propagating trace context | Broken trace chain surfaced clearly | Trace IDs, app/proxy logs |
| N07 | Simulated collector queue saturation / exporter fail | Pipeline health alerts fire without crashing app | Queue/drop/export metrics |
| N08 | Metric counter reset in lab | Rate queries show no false negative dips | Reset-aware PromQL outputs |
| N09 | Deliberately sampled/dropped synthetic flows | Dashboards reveal sampling/coverage caveats | Sampling settings, source counts |
| N10 | Attempt adding request_id metric label | Linter/CI review rejects high cardinality | Schema/cardinality check |
| N11 | User-supplied traceparent header | Cannot bypass auth or force unbounded logging | Gateway trace sanitizer config |
| P06 | Histogram with ample buckets/samples | Global p95 computed across summed buckets | Bucket counts, query math |
| N12 | Synthetic secret injected in test log | Redacted before hitting persistent storage | Sanitized log line |
| N13 | Source agent stops shipping telemetry | Heartbeat/gap alert triggers promptly | Agent health, ingest lag |
| P07 | CNI flow matched to workload labels | Source/destination workload identity populated | CNI telemetry fields |
| N14 | NAT rewrites source IP/port | Correlation explicitly logs translation or ambiguity | Pre/post NAT records |
| N15 | IPv6 test flow in lab | Visible across dual-stack capable telemetry | IPv6 counters and logs |
| P08 | Canary config change tagged with version | Metrics, logs, and traces align with rollout tag | Deploy/policy version tags |
| N16 | Retries generate multiple upstream calls | Client request count stays distinct from upstream attempts | Proxy attempt metadata |
| P09 | DB call spans separate pool wait vs query | Distinguishes pool saturation from transport delay | Trace span breakdown, DB metrics |
| N17 | Unauthorized role tries viewing security traces | Rejected by RBAC/ABAC | Audit access denial |
| N18 | hostNetwork path skipped by CNI | Gap documented and covered by host telemetry | Host flow/firewall records |
| P10 | Correlated multi-source dashboard view | Timestamps align within acceptable skew | Event vs ingest timestamps |
| N19 | Temporarily stop telemetry backend in lab | Collectors queue/shed per runbook | Export retry/drop metrics |
| N20 | App AuthZ denies despite network allow | Logs pinpoint app 403 rather than firewall deny | Flow allow + app HTTP 403 |
| P11 | Compare user-facing SLO vs backend spans | Distinction between ingress and internal timing clear | Ingress histogram + trace |
| N21 | Route/cert/policy drift in one region | Monitoring detects regional mismatch or errors | Config diff + regional metrics |

### 19.1. Expectations for Validation Tests

- **Metrics tests:** confirm exporter behavior, label schema, counter resets, and aggregation windows.
- **Logs tests:** confirm source identity, event timestamps, status/policy origin, sampling flags, and redaction.
- **Traces tests:** confirm client/server spans, propagation across proxies, sampling ratios, and service coverage.
- **Network tests:** confirm active enforcement point and explicit flow verdicts.
- **Security tests:** confirm no raw secrets leak into telemetry and unauthorized roles get blocked.

**Do not treat “a chart renders on a dashboard” as validation**, since cached, demo, or stale metrics can populate panels. Inject a **tagged synthetic event** in the lab to verify end-to-end ingestion.

## 20. Phased Telemetry Rollout

### Step 1 — Map Dependencies

Diagram client → DNS → gateway → service → DB across nodes/clusters/regions, trust boundaries, NAT/Service VIPs, CNIs, and telemetry paths. Assign owners and data sensitivity per hop.

### Step 2 — Choose User-Facing SLIs and Key Signals

Start with **end-to-end availability and latency** at ingress/client edges, then add DNS/TCP/TLS/proxy/DB metrics explaining probable bottlenecks. Avoid collecting arbitrary metrics without clear investigative use cases.

### Step 3 — Standardize Resource Attributes and Log Schemas

Unify service, environment, region, policy version, request/trace IDs, timestamps, and measurement points. Keep logical workload identities distinct from post-NAT IPs.

### Step 4 — Instrument Representative Flows with Traces

Pick critical HTTP/gRPC flows propagating trace context end to end. Verify sampling policy, proxy trust boundaries, connection reuse, retries, and child span accuracy.

### Step 5 — Add Flow/DNS/TLS Telemetry and Pipeline Health

Ensure firewall/CNI/host/cloud logs cover actual traffic routes. Monitor exporter queues, sampling drops, clock drift, and backend ingestion lag.

### Step 6 — Govern Data Protection, Access, and Cost

Audit PII/tokens, RBAC, retention limits, label cardinality, CPU/RAM footprint, and spend. Throttle or scale down collection immediately if agents threaten SLOs.

### Step 7 — Run Canary and Negative Tests

Simulate DNS failures, TLS errors, policy denies, broken traces, and collector outages **in the lab**, verified against positive controls. Never inject failures in production without approved change controls.

### Step 8 — Tune Alerting, On-Call, and Postmortems

Ensure alerts link user impact, rule owners, dashboards, logs/traces/flows, and runbooks. Postmortems should grade **telemetry evidence quality**, not solely mean-time-to-recovery.

## 21. Scenario Exercise: From “Network Is Slow” to Evidenced Root Cause

**Hypothetical setup:** requests enter via CDN and API gateway to a Kubernetes backend using a CNI with NetworkPolicies; Orders calls Payments across a service mesh, and Payments talks to a DB.

During a 10-minute window:

- API gateway p95 climbs and some requests return 504.
- Resolver DNS query latency stays flat.
- CNI flow denies spike from an unrelated `debug-agent` Pod.
- Mesh TLS handshake failures spike on a small subset of newly rolled-out Pods.
- Traces use 1% head sampling; many failed requests have no trace.
- Payments DB pool wait climbs in one node pool.
- Collectors report rising dropped spans due to full queues.

### 21.1. Questions

1. Which signals indicate **actual user impact**, and which are only **security/infrastructure symptoms**?
2. Can you blame the `debug-agent` CNI denies for the 504s? What evidence would be needed?
3. Why does normal resolver latency not automatically rule out DNS issues on all clients?
4. Do Pod-subset TLS failures impact all requests or only a cohort? Which labels/versions/routes narrow this?
5. How do 1% head sampling and dropped spans affect trace reliability here?
6. If traces reveal high `db_pool_wait`, what corroborating evidence rules out network packet loss toward the DB?
7. How do you distinguish a gateway-generated 504 from a backend-generated 504?
8. Which of these make safe metric labels: `service`, `region`, `request_id`, `source_port`, `route_template`?
9. Propose 3 positive and 5 negative tests covering this pipeline and its controls.
10. Which remediations take priority based on user impact and risk?

### 21.2. Reference Analysis Hints

- Gateway p95/504 are **user-impact indicators**. Debug-agent CNI denies show no link to checkout traffic yet; the policy may simply be doing its job.
- Narrow the TLS failure subset by **service version, Pod/namespace, CA/identity, route, and gateway/mesh mode**. Avoid blaming all p95 latency on TLS if most traffic reuses established sockets.
- Healthy central resolver metrics do not prove client caches, OS paths, or NodeLocal DNSCache are healthy everywhere.
- 1% head sampling combined with dropped spans introduces **severe trace missingness bias**; rely on total counters and gateway logs as ground truth.
- Elevated `db_pool_wait` points toward **DB client pool saturation**; verify with DB metrics, connection states, network RTT, and recent config diffs.
- Exclude `request_id` and `source_port` from metric labels to prevent cardinality meltdowns; `service`, `region`, and `route_template` are appropriate once values are bounded.
- Base remediation on **corroborated evidence**: fix/roll back the broken TLS rollout if causing auth errors, tune the DB pool if saturation is confirmed, expand collector capacity/sampling if blinding observability—never drop firewall rules or turn off TLS blindly.

## 22. Network Path Metrics, Logs, and Traces Checklist

- [ ] Network path mapped end to end: client → DNS → TLS/transport → gateway → Service/CNI → app → dependencies.
- [ ] Network flows, TCP connections, HTTP/gRPC requests, and business transactions kept conceptually distinct.
- [ ] Measurement point documented for every metric, log, and trace, including pre/post NAT and proxy boundaries.
- [ ] User-facing SLIs separated from network/resource metrics; never label aggregate app latency as “network latency.”
- [ ] Counters, gauges, and histograms chosen accurately, handling counter resets and bucket aggregation properly.
- [ ] Fleet-wide p95 never estimated by averaging per-Pod p95 values.
- [ ] RED/USE, DNS latency/RCODEs, TCP RTT/retransmissions, TLS errors, and gateway upstream timings tracked appropriately.
- [ ] TCP retransmission counts never treated directly as absolute packet loss ratios.
- [ ] Proxy/gateway logs separate downstream vs upstream, status origin, retries, and connection attempts.
- [ ] Firewall/CNI flow logs specify policy verdicts and vantage points, with sampling and coverage verified.
- [ ] Service/EndpointSlice, Pod labels, namespaces, policy/deploy versions, and node/region context available.
- [ ] 5-tuples, NAT translations, ephemeral ports, connection reuse, and source IP provenance understood clearly.
- [ ] Trace ID / request ID propagated along instrumented paths, never abused for authentication.
- [ ] Distributed tracing distinguished from packet traceroute; uninstrumented network hops never guessed from spans.
- [ ] Trace sampling strategies, collection gaps, and missing spans surfaced transparently.
- [ ] Sampled error traces never used to represent latency across the entire request population.
- [ ] Metric labels exclude user_id, request_id, ephemeral source ports, and raw object IDs.
- [ ] Collector/agent self-telemetry tracks queues, drops, export errors, ingest lag, and heartbeats.
- [ ] Clocks synchronized or skew bounded, distinguishing event time from observed/ingest time.
- [ ] Cross-layer correlation joins gateway logs ↔ traces ↔ app logs ↔ flow/DB metrics where supported.
- [ ] Negative test evidence paired with positive controls proving healthy backends and real policy denies.
- [ ] IPv4/IPv6, node-local/hostNetwork, and cloud/mesh paths tested to match real topology.
- [ ] Logs/traces exclude raw Authorization headers, cookies, passwords, private keys, and unnecessary payloads.
- [ ] Telemetry pipelines enforce encryption/authN, RBAC, bounded retention, and access audits.
- [ ] Host/cluster agents denied excessive Docker/CRI/socket permissions beyond observation needs.
- [ ] Alerts separate failure symptoms, intentional security denies, and telemetry pipeline outages.
- [ ] Agent, proxy, sampling, and storage performance/cost overhead measured continuously.
- [ ] Triage runbooks step systematically through DNS → TCP/TLS → proxy → app → dependencies without guessing.
- [ ] Canary rollouts, config/version tracking, change reviews, and rollbacks govern telemetry changes.
- [ ] Incident reports document **evidence, measurement points, confidence levels, alternative hypotheses, and verification outcomes**.

**Key takeaway:** **Metrics, logs, and traces provide three complementary views of a network path—not three copies of the same data.** Metrics reveal **trends and user impact**, logs record **discrete events and policy decisions**, and traces stitch **operations and elapsed durations together**, while flow records and transport diagnostics illuminate **L3/L4 routing and socket health**. Only by accounting for **vantage points, NAT/proxy boundaries, sampling, clocks, identities, and coverage** can teams distinguish **packet loss, proxy timeouts, DNS/TLS faults, NetworkPolicy denies, and app/DB bottlenecks** with hard evidence. True observability requires **the right signals, strict data hygiene, pipeline self-monitoring, and active control verification**—not simply piling on more dashboards.
