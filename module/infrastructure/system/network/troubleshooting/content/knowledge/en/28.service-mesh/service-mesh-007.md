# Analyzing Resets or Protocol Errors at Each Side's Proxy

## Learning Objectives

In the **Service mesh** chapter of the **NETWORK_TROUBLESHOOTING** module, the same "connection reset" error can originate from the client application, the source-side outbound proxy, the network between two workloads, the destination-side inbound proxy, or the server application. Errors such as HTTP 503, gRPC `UNAVAILABLE`, TLS alerts, HTTP/2 `RST_STREAM`, and TCP `RST` are frequently lumped together as "proxy reset", even though **they occur at different layers and mean different things**.

Another very common mistake: an operator sees `upstream_reset_before_response_started` in the source Pod's Envoy access log and immediately concludes "the destination application actively reset the connection". Yet **upstream from the source proxy's perspective** is simply the next hop it connects to—which could be the destination proxy, a gateway, a waypoint, or another upstream. You cannot blame the destination application from a single log line.

This lesson builds a method for **analyzing resets or protocol errors at each side's proxy** using hop maps, TCP/TLS/HTTP/2/gRPC states, access-log field sets, timelines, traces, and bounded packet captures. The goal is to **collect evidence and isolate the cause**, without disabling mTLS, changing protocol policies, raising timeouts, or restarting proxies by guesswork.

After this lesson, you can:

1. Distinguish **downstream** and **upstream** accurately at **each proxy**, never confusing them with the final client/server.
2. Map the path from source application → outbound proxy → network → inbound proxy → destination application, including sidecar, gateway, waypoint, ambient mesh, and proxy-bypass cases.
3. Distinguish TCP `RST`/`FIN` from TLS alerts, HTTP/1.1 connection closes, HTTP/2 `RST_STREAM`/`GOAWAY`, and gRPC status codes; understand which layer actually broke.
4. Read conditional Envoy indicators such as `response_flags`, `response_code_details`, `upstream_transport_failure_reason`, `upstream_cluster`, `upstream_host`, connection IDs, routes, and request IDs.
5. Isolate failures occurring **before connect, during TCP/TLS handshake, while sending the request, before response headers, mid-response body/stream, or during drain/close**.
6. Investigate differences across HTTP/1.1 ↔ HTTP/2, gRPC/h2c, TLS/mTLS, ALPN, SNI, SAN, HTTP Host/:authority, protocol sniffing, and proxy configs.
7. Distinguish resets caused by **timeouts, retry budgets, max streams/overload, connection pools, policy/auth, stale pooled connections, or deploy draining**.
8. Correlate logs across **source, source proxy, destination proxy, and destination app**, alongside Kubernetes Service/EndpointSlice, DNS, IP, routing, and two-sided captures.
9. Propose **low-impact checks**, noting cautions around raising log levels/captures or changing mesh policies.
10. Write reports with **UTC timestamps, the hop detecting the error, where RST/alert/RST_STREAM was observed, and unproven hypotheses**.

> **Principle:** "Proxy logged an upstream reset" means one proxy **observed a failure on its own upstream leg**; it does not automatically mean "the remote application sent a TCP RST". You must identify the **logging proxy**, the **specific connection/stream**, the **next hop**, and **corroborating logs**.

## 1. Two Proxies, at Least Three Connections: Draw Before Reading Logs

A relatively common sidecar model in a service mesh:

~~~text
Source Pod (web)                                 Destination Pod (api)
+----------------------------+                   +-----------------------------+
| Application client         |                   | Application server          |
|       |                    |                   |           ^                 |
|       v                    |                   |           |                 |
| Outbound proxy Psrc        |                   | Inbound proxy Pdst          |
|    downstream = app web    |                   |   downstream = peer Psrc    |
|    upstream   = proxy/api  |                   |   upstream = app api        |
+---------|------------------+                   +-----------^-----------------+
          |                                                   |
          +------------ mesh / CNI / L3-L4 network -----------+
                      mTLS, H2/H1, TCP, etc.
~~~

The terms **downstream/upstream are relative roles per proxy**, not fixed system-wide labels:

| Observation point | Proxy's downstream | Proxy's upstream |
| --- | --- | --- |
| Outbound proxy `Psrc` | `web` application, local app socket | Inbound proxy `Pdst`, waypoint, gateway, or routed endpoint |
| Inbound proxy `Pdst` | Proxy `Psrc` or a client-side peer | `api` application inside destination Pod |
| Ingress gateway | External client/LB | Backend Service/sidecar/waypoint |
| Egress gateway | Source workload/mesh client | Out-of-mesh upstream |
| Waypoint/ambient proxy | Preceding workload/gateway/ztunnel | Next backend/waypoint/peer |

This has an important consequence: `upstream_remote_reset` at `Psrc` may be **Pdst or a gateway** resetting/terminating the stream; `upstream_remote_reset` at `Pdst` may involve the **Pdst → api app** connection. You cannot infer which hop failed without the proxy name and route/upstream host.

### 1.1. Not Every Cluster Has Two Sidecars

- **Sidecar mesh:** usually has a source outbound proxy and destination inbound proxy, though bypasses or intermediate gateways can exist.
- **Ambient mesh:** may use ztunnel/waypoints with no sidecars in individual Pods; paths and proxy processes differ from the diagram above.
- **One side uninjected:** source or destination may lack a sidecar or exclude traffic.
- **Application uses an explicit HTTP proxy:** the path may include an independent proxy before the mesh.
- **Service called via ingress/egress gateway:** adds one or more separate connections.

**Always verify the actual topology first**, such as Pod containers, mesh mode, waypoints/gateways, port capture/exclusions, and policies. Never rely on a product name to assume two sidecars always exist.

### 1.2. App Response, Proxy-Generated Response, and Socket Reset Are Three Different Things

An HTTP 503 can be returned by the backend itself, by a local reply from the inbound proxy, by a local reply from the outbound proxy, or by a gateway. A TCP RST can be generated by a kernel/proxy/remote host/middlebox; an HTTP/2 stream reset might not close the TCP connection. Classify before assigning responsibility.

## 2. Separating Control Plane from Data Plane in a Service Mesh

~~~text
Mesh control plane:
  Service discovery, endpoints, routes, clusters, listeners,
  mTLS certificates, authorization and traffic policies
            |
            v
  Proxy/ztunnel/waypoint active configuration

Data plane:
  Application socket --> proxy connection/stream --> next hop
                                   |
                           TCP/TLS/HTTP/gRPC events
~~~

The control plane updates Envoy xDS/config, routing to endpoints, mTLS certs, and policies. Yet **proxies process packets/streams in the data plane**—the control plane does not send individual HTTP requests to servers.

If proxy access logs record `no_healthy_upstream` or `route_not_found`, ask which routes/clusters/endpoints the **proxy's active config held at the time of failure**, rather than assuming Service YAML or Kubernetes EndpointSlices propagated in time.

### 2.1. A Ready Kubernetes Service Does Not Prove the Proxy Has Healthy Endpoints

Kubernetes Service/EndpointSlice may report ready backends, yet the proxy may see a different endpoint set due to discovery lag, mesh health, outlier detection, subset routing, workload identity, locality, or stale config. Conversely, a local proxy may still hold cached endpoint metadata after Kubernetes objects changed.

### 2.2. Proxy Admin/Config and Kubernetes API Are Two Different Sources

- The Kubernetes API describes **desired/current control-plane objects**.
- Envoy config dumps or `istioctl proxy-config` show **what the proxy actually knew** at measurement time (subject to product/version/RBAC).
- Access logs/stats/packet captures describe **data plane events** that occurred.
- Application logs describe **request processing** after passing the earlier layers.

Never treat one source as a complete substitute for the other three.

## 3. Table Distinguishing Resets by Protocol Layer

| Signal | Scope affected | Where observed | Do not assume automatically |
| --- | --- | --- | --- |
| TCP `RST` | TCP connection | Pcap TCP flags, socket error | Which HTTP/2 stream actively reset |
| TCP `FIN` | Orderly close of one TCP direction | Pcap/connection lifecycle | That it is a failure |
| TLS fatal alert | TLS session/handshake | TLS/proxy logs, capture when alert visible | Router dropping packets |
| HTTP/1.1 close / parser error | HTTP connection/request | Proxy details, headers/logs | Backend definitely sent RST |
| HTTP/2 `RST_STREAM` | **One stream**; TCP connection may remain open | H2 frames/proxy debug logs | Entire TCP connection reset |
| HTTP/2 `GOAWAY` | Connection stops accepting new streams past cutoff | H2 frames/proxy lifecycle logs | All in-flight streams failed |
| HTTP/2 `PING` timeout | Connection/proxy liveness | Proxy timer/log, H2 frame trace | A specific router dropped packets |
| gRPC status `UNAVAILABLE` (14) | RPC status | gRPC client/server logs/trailers | TCP RST occurred |
| gRPC `DEADLINE_EXCEEDED` (4) | RPC deadline | Client/server logs and timeout config | Backend itself was slow |
| HTTP 502/503/504 | HTTP response code, possibly proxy-generated | Access logs + details | Backend directly returned that code |

**Crucial distinction:** TCP RST closes a **connection**, HTTP/2 RST_STREAM closes a **stream**, and gRPC status describes the **application-layer RPC outcome**. They can appear together in the same incident yet are not 1:1 equivalents.

### 3.1. TCP RST and FIN

**RST** is an abnormal/abrupt TCP connection reset under TCP semantics. RST can occur when no listener exists, a socket closes abortively, a middlebox actively resets, or a sidecar/proxy/kernel emits RST. **FIN** is an orderly half-close of a TCP send direction; receiving FIN does not automatically mean timeout or failure.

Do not infer "port is open yet RST = firewall block" without checking the RST source IP, packet sequence, socket/process logs, and NAT.

### 3.2. HTTP/2 RST_STREAM

One HTTP/2 TCP/TLS connection can carry **many concurrent streams**. `RST_STREAM` with a stream ID and error code ends only that stream; the connection can continue serving other streams. Codes such as `CANCEL`, `REFUSED_STREAM`, `INTERNAL_ERROR`, `PROTOCOL_ERROR`, and `FLOW_CONTROL_ERROR` must be read alongside **who emitted the frame, stream ID, and timestamp**.

Do not treat `CANCEL` as a definite server error: the client may cancel an RPC after its deadline expires, or a proxy may cancel an upstream request when downstream disconnects.

### 3.3. HTTP/2 GOAWAY

`GOAWAY` tells the peer not to open new streams past `last_stream_id`; it commonly occurs during draining/connection lifecycle and **is not an error by default**. A healthy client/proxy can open a new connection and retry eligible streams. Inspect GOAWAY error code, last stream ID, active streams, rollout timing, and retry handling.

### 3.4. TLS Alerts

TLS alerts such as `unknown_ca`, `bad_certificate`, `certificate_required`, `handshake_failure`, and `protocol_version` belong to the **TLS handshake/session**. They differ from TCP RST and H2 RST_STREAM; a TLS error can cause the proxy to close TCP afterward, so a pcap showing only a final close/RST does not reveal the initial cause.

With TLS 1.3, most alerts after ServerHello are encrypted, so **alert codes are not always readable from external packet captures**. Use endpoint TLS/proxy logs when authorized.

## 4. Marking Five Connection/Stream Boundaries

One `web → api` call can span multiple contexts:

~~~text
[1] Application web
     |
     | local TCP/Unix socket or transparent interception
     v
[2] Source outbound proxy Psrc
     |
     | upstream TCP connect + TLS/mTLS + HTTP/2 streams
     v
[3] In-between network / gateway / ztunnel (if present)
     |
     | downstream TCP/TLS at destination proxy
     v
[4] Destination inbound proxy Pdst
     |
     | local TCP/Unix, H1/H2/h2c depending on config
     v
[5] Application api
~~~

Each hop can have its own **connection ID, 4-tuple, TLS identity, HTTP protocol version, idle/stream timeouts, and retry policy**. Never collapse everything into one TCP connection or a single `response_code_details` string.

### 4.1. Defining a Flow Well Enough to Correlate Evidence

Record:

- Request UTC timestamp on both source and destination.
- Pod/namespace/node/source IP and port.
- Proxy name/container/process/version and direction **inbound/outbound**.
- Client protocol: HTTP/1.1, HTTP/2, h2c, gRPC, raw TCP, or TLS passthrough.
- SNI/`:authority`/Host, route name, upstream cluster, upstream host.
- HTTP request ID / trace ID / gRPC method and stream ID if present.
- Connection ID and local/remote socket tuples when logged by the proxy.
- Response status, response flags/details, reset reason, and duration.

Request IDs may not exist in raw TCP, may be regenerated by proxies, dropped by apps, or lost on errors before HTTP parsing. A log missing a request ID **does not prove the request never crossed the TCP/TLS hop**.

### 4.2. Avoid a Conceptual Trap

In an outbound proxy, `downstream_remote_disconnect` usually refers to the **web app/downstream side** leaving the connection/stream; in an inbound proxy, downstream is the **preceding mesh peer**, not the api app. Therefore the exact same details string in two access logs can refer to **two completely different sides**.

## 5. Timeline: Did Failure Occur Before Headers or After Response Started?

The timing of a reset determines what can be logged or returned via HTTP:

~~~text
T0  App initiates request
T1  Psrc receives request/headers
T2  Psrc connects to Pdst/gateway
T3  TCP established; TLS/mTLS negotiated
T4  Pdst receives request and forwards to api
T5  Api processes, first response headers return
T6  Response body / gRPC streams
T7  Stream completes or resets/times out/closes
~~~

| Failure point | Possible symptoms | Sources to read |
| --- | --- | --- |
| Before T1 | App DNS/connect/sidecar capture issue | App logs, outbound listener, sockets |
| T2 (connect) | Upstream connect failure/refused/timeout | Psrc upstream cluster/host, SYN trace |
| T3 (TLS) | mTLS cert/SNI/ALPN mismatch | Psrc/Pdst transport failure reasons, TLS logs |
| T4 (request forwarding) | HTTP parser/protocol/method, policy | Pdst downstream access logs, auth logs |
| Before T5 | No response headers, upstream reset/timeout | Both proxy logs, backend listener |
| After T5 | Response started, stream truncated/reset | H2 stream logs, response bytes, backend logs |
| T6–T7 | Stream idle, deadline, flow control, client cancel | gRPC deadlines, H2 frames, timers |

### 5.1. Responses Before Headers vs. After Headers Differ

When upstream fails **before response headers**, the proxy can generate a local HTTP reply (e.g., 503/504) since downstream has received no response yet. When upstream fails **after headers/body already started streaming**, the proxy cannot simply replace the response with a new HTTP 503 on the same stream; instead it may **reset the downstream stream or close the connection**. Thus clients can see gRPC `UNAVAILABLE` or truncated responses without a clean HTTP 503.

### 5.2. Multiple Independent Clocks Run Concurrently

- TCP connect timeout and retransmission timers.
- TLS handshake timeout.
- Proxy per-try timeout, route timeout, request/response idle timers.
- gRPC application deadline.
- HTTP/2 connection idle/stream idle.
- Backend processing timeout/DB deadline.

**"Timeout" alone does not identify which clock expired.** Record exact observed durations (e.g., 1s, 5s, 30s), the config on the exact hop, and the first failing event rather than blindly increasing every timeout.

### 5.3. UTC Timestamps and Clock Skew

Source proxy logs at `02:10:03.200Z` and destination proxy logs at `02:10:03.250Z` may differ by tens of milliseconds due to NTP/time sync, buffering, log flushing, or timestamp capture hooks. Correlate by **request ID, upstream host, connection/stream ID, and duration**; do not assert absolute causal ordering from timestamps across different nodes without knowing clock skew.

## 6. Envoy Access Logs: Fields Needed to Isolate

Envoy or equivalent proxies can emit the following fields when configured in the access-log format. Not every distribution/Istio setup logs all fields by default; some values may be `-`/null/empty. **Fields and detail strings depend on proxy version and filter chain.**

| Field/concept | What it helps determine | Limitations |
| --- | --- | --- |
| `start_time` | Pin down UTC timestamp | Clock skew/log buffering |
| `downstream_remote_address` | Peer the proxy treats as downstream | NAT/proxy/sidecar may alter address |
| `downstream_local_address` | Listener receiving the request | Not automatically app PodIP |
| `upstream_cluster` | Proxy routing/cluster target | Not automatically Kubernetes Service name |
| `upstream_host` | Selected endpoint host/port | May be absent if never selected/connected |
| `upstream_local_address` | Proxy's upstream local socket | May be SNATed externally |
| `protocol` | HTTP/1.1 or HTTP/2 when recognized | May differ from next hop's protocol |
| `response_code` | HTTP code if any | May be a proxy local reply |
| `response_flags` | Proxy-classified error/condition flags | Codes and semantics vary by version |
| `response_code_details` | Specific HTTP-layer reason | Not the final root cause |
| `upstream_transport_failure_reason` | Upstream transport/TLS error if supplied | May be empty even when transport failed |
| `connection_termination_details` | Downstream connection close details if supported | Not present for all errors |
| `duration`, `upstream_service_time` | Compare total vs. backend time | Field semantics depend on timing/logging |
| `bytes_received`/`bytes_sent` | Observed traffic volume | Does not replace packet traces |
| `request_id`, trace ID | Correlate requests across hops | May be absent or overwritten |
| `route_name` | Actual matched route | Does not prove backend received it |

### 6.1. Selective JSON Log Example

~~~json
{
  "ts": "2026-12-08T02:10:03.200Z",
  "pod": "web-7a",
  "proxy_direction": "outbound",
  "request_id": "req-abc",
  "authority": "api.shop.svc.cluster.local:8080",
  "protocol": "HTTP/2",
  "upstream_cluster": "outbound|8080||api.shop.svc.cluster.local",
  "upstream_host": "10.244.2.21:8080",
  "response_code": 503,
  "response_flags": "UC",
  "response_code_details": "upstream_reset_before_response_started{connection_termination}",
  "upstream_transport_failure_reason": "",
  "duration_ms": 33
}
~~~

**This is an illustrative log**, not real data or a guarantee that every Envoy version emits identical strings. Verify the exact log format, protocol, and flags from your cluster.

### 6.2. How to Read the Sample Log Cautiously

- **web outbound** proxy emitted 503, not necessarily the api application returning 503.
- `UC` can represent upstream connection termination in Envoy; it does not identify who at the application layer initiated the close.
- `upstream_host=10.244.2.21:8080` is the endpoint selected by the proxy in context; determining whether that is Pdst/ztunnel/gateway or the direct app requires checking mesh topology.
- Details **before response started** suggest no upstream response headers arrived; inspect destination logs and handshake/connection traces.
- `duration_ms=33` is not a TCP timeout; a duration that short can come from close/reset, policy, TLS, or a race.

## 7. Common Envoy Response Flags and Interpretation Limits

The following table gives **reference interpretations**; do not assume all flags appear or keep identical semantics across every Envoy, Istio, or proxy version:

| Flag | Phenomenon commonly associated with Envoy | What to cross-check |
| --- | --- | --- |
| `UF` | Upstream connection failure | TCP connect, TLS handshake, endpoint/listener |
| `UC` | Upstream connection termination | Remote close/RST, connection reuse, draining |
| `UR` | Upstream remote reset (in some versions/logging) | RST_STREAM vs. connection, next proxy hop |
| `URX` | Upstream retry limit exceeded | Per-try timeout, resets/circuit breaker, attempt count |
| `UH` | No healthy upstream | Cluster endpoints/health/outlier, discovery |
| `UO` | Upstream overflow/circuit breaker | Connection pool, pending requests, resource limits |
| `UT` | Upstream request timeout | Route/per-try timeout, deadline, backend latency |
| `DC` | Downstream connection termination | Client/downstream proxy disconnect and timeline |
| `LR` | Local reset | Proxy itself terminated request/connection; check details |
| `NR` | No route configured/matched | Host/:authority/path/route config |
| `NC` | Upstream cluster not found | Cluster discovery/routing config |
| `DPE` | Downstream protocol error | HTTP parser, H1/H2 framing, client/proxy protocol |
| `UPE` | Upstream protocol error | Backend/proxy upstream framing/headers |
| `FI` | Fault injection/filter-induced failure when present | Fault policy/filter config and logs |

**Do not memorize a flag and stop investigating.** A flag is simply how that proxy **classified the symptom locally**. Check `response_code_details`, transport failures, route/cluster/host, logs on both sides, and exact proxy version.

### 7.1. Which Fields Matter More Than HTTP 503?

`response_code` only tells you what downstream saw; `response_flags` + `response_code_details` usually reveal **local reply vs. upstream failure**. For example, two HTTP 503s can be completely different:

- `no_healthy_upstream`: could not pick a backend.
- `upstream_reset_before_response_started`: proxy selected an upstream path yet hit a reset/termination before headers.
- `via_upstream` or other details representing a normal upstream response, when present.

### 7.2. Flags Are Neither TCP Flags Nor gRPC Status Codes

`UC` is not a TCP flag; `URX` is not a gRPC status. **Do not map an Envoy code directly to a TCP RST packet** without wire evidence. Nor assume gRPC status 14 always equals `UC`: mapping depends on protocol, filters, and proxy behavior.

## 8. Resets at Source Proxy vs. Destination Proxy: Correlating Logs in the Right Direction

Suppose web outbound proxy Psrc logs:

~~~text
Psrc outbound:
  req=req-abc upstream=10.244.2.21:8080
  response=503 flags=UC
  details=upstream_reset_before_response_started{connection_termination}
~~~

Trace to the corresponding destination proxy or next hop:

| Psrc reports | Pdst reports at same time/flow | Hypotheses strengthened/weakened |
| --- | --- | --- |
| `UC`, before headers | Pdst has no HTTP access log | Possible TCP/TLS error before HTTP parsing; or logging off/sampled/wrong instance |
| `UF` | Pdst sees no connection | Possible route/firewall/connect failure before Pdst |
| `UC` | Pdst logs downstream disconnect/local reset | Pdst may have closed stream/connection; identify trigger |
| `UR` | Pdst reports upstream reset to app | Error on Pdst→app leg may have caused Pdst to reset downstream |
| `UT` | Pdst backend still processing without headers | Compare timeout budgets across the two proxies |
| `UH` | Pdst receives no request | Psrc cluster unhealthy / did not select peer |
| No log at Psrc | Pdst has the request | Request took another path, log missing, or source uninjected |

**Missing Pdst access logs do not prove Pdst never received TCP**: TLS handshake may fail before HTTP logging, logs may be disabled/sampled, proxy instance/route may differ, or requests hit another waypoint/gateway.

### 8.1. Same Request ID Still Needs Address/Connection Correlation

Request IDs can pass via `x-request-id` or trace headers, yet can also be overwritten, absent, or lost before HTTP headers. Correlate with time window, upstream host/port, downstream peer identity, and connection/stream context. Do not print headers containing auth tokens in reports.

### 8.2. Do Not Just Count HTTP Errors

Psrc may retry upstream before returning one downstream response. One client request can spawn **multiple attempts to multiple endpoints**, with each destination proxy logging one attempt. Thus Psrc and Pdst access log counts do not always match. Inspect attempt counts, response flags, retry policies, and per-endpoint logs.

### 8.3. Two Proxies Can Have Different Timeouts

Source proxy has a 1s per-try timeout while destination backend has a 5s read timeout. When Psrc cancels the upstream request at 1s, Pdst can log a downstream reset/disconnect while the backend keeps processing. That sequence is **source proxy timed out first → destination proxy saw client leave**, not proof that the backend initiated a reset.

## 9. HTTP/1.1, HTTP/2, h2c, and gRPC Errors Between Proxies

A mesh can receive HTTP/1.1 from the source app, convert to HTTP/2 or HTTP/1.1 on the mesh hop, and speak HTTP/1.1 to the backend. Protocols on **each hop** can differ:

~~~text
App web -- HTTP/1.1 --> Psrc -- mTLS + H2 --> Pdst -- HTTP/1.1 --> Api

App gRPC -- h2c --> Psrc -- mTLS + H2 --> Pdst -- h2c --> gRPC server
~~~

If protocol mismatch occurs, resets can come from parsers, handshakes, or the backend closing connections. **Do not assume every gRPC flow in a mesh runs end-to-end H2 over one continuous connection.**

### 9.1. What Can Go Wrong

| Config/packet point | Failure mechanism | Symptom |
| --- | --- | --- |
| Client sends HTTP/2 prior knowledge to H1 server | Backend doesn't understand H2 preface | Parser/protocol error, close/RST |
| Proxy assumes upstream is HTTP/2 yet backend is H1-only | Wrong protocol selection/upgrade | `UPE`, upstream reset/truncated response |
| h2c (cleartext H2) misclassified as H1 | ALPN doesn't apply without TLS | 400/505, parser error, GOAWAY/RST_STREAM |
| TLS ALPN negotiates `http/1.1` while app needs H2 | gRPC H2 requirement unmet | gRPC transport error / protocol mismatch |
| Invalid HTTP/1 headers or H2 pseudo-headers | HTTP parser rejects | DPE/UPE or local reply |
| gRPC transformed improperly by HTTP proxy | Trailers/content-type/method altered | HTTP 200 yet invalid/error grpc-status |
| H2 connection has low max concurrent streams | Stream queueing/backpressure/resets | RESOURCE_EXHAUSTED, reset/timeout per implementation |
| H2 header list size/frame/flow-control violation | Protocol-level stream/connection error | RST_STREAM/GOAWAY with error code |

### 9.2. H2, h2c, and ALPN

- **HTTP/2 over TLS:** ALPN normally negotiates `h2`; `http/1.1` is a different protocol.
- **h2c:** HTTP/2 cleartext, using prior knowledge or upgrade; TLS ALPN **does not operate on cleartext hops**.
- **Standard gRPC over HTTP/2:** requires HTTP/2 framing and proper trailer/status semantics. If a proxy supports only H1 upstream, gRPC usually fails unless a compatible transcoder exists.
- **Protocol sniffing/auto detection:** proxies may infer HTTP vs. TCP from payload/port naming; mTLS, encryption, or non-standard streams can cause unexpected classification.

When investigating, check **Service port name/appProtocol**, proxy listener/cluster protocol config, and request logs. Do not mechanically rename a port to `http` or `grpc` without knowing proxy/version and backend protocol.

### 9.3. HTTP/2 RST_STREAM Does Not Mean TCP Socket Reset

If the backend proxy sends `RST_STREAM(CANCEL)` for stream ID 17, streams ID 19/21 on the same TLS connection can continue. A pcap filtering only TCP `rst` will **not see H2 stream resets**. With H2 inside mTLS, frames are encrypted; inspect proxy/HTTP2 debug telemetry rather than expecting plaintext decoding in normal pcaps.

### 9.4. Is GOAWAY During Rollout an Error?

Not necessarily. When a proxy drains, it can send `GOAWAY` telling peers to stop starting new streams on that connection. A healthy client/retry-aware proxy opens a new connection and continues requests. Treat it as an incident only when **resets/unprocessed streams/user errors** align with drain time and reveal poor client retry/timeout handling.

## 10. TLS/mTLS Between Proxies: Isolate Each Handshake

One call can involve three separate TLS contexts:

~~~text
App web --> Psrc:
  Plain HTTP / app-originated TLS / intercepted stream

Psrc --> Pdst:
  Mesh mTLS with workload identity, SNI, ALPN, peer verification

Pdst --> App api:
  Plaintext local HTTP, TLS origination/passthrough, or app mTLS
~~~

Do not assume all connections are end-to-end TLS established by the application. In common sidecar meshes, **proxy-to-proxy** mTLS differs from TLS initiated by the app itself.

### 10.1. Handshake Failure Causes by Side

| Issue | Commonly involved leg | Observational evidence |
| --- | --- | --- |
| Trust root/CA mismatch | Psrc↔Pdst mesh mTLS or proxy↔app TLS | TLS alert, transport failure reason, cert chain |
| SNI mismatches virtual host/cert | Proxy upstream TLS | Handshake failure, routing/SAN mismatch |
| SAN/peer identity rejected | mTLS auth/trust | Proxy identity/verification log |
| Missing or expired client cert | mTLS handshake | TLS alert, secret/cert status |
| Incompatible TLS protocol/cipher | TLS connection setup | Handshake negotiation failure |
| ALPN fails to pick `h2` | gRPC/H2 over TLS | Protocol negotiation, gRPC transport error |
| Plaintext sent to TLS listener | Client→proxy or proxy→backend | Wrong version/record type, disconnect/reset |
| TLS sent to plaintext listener | Proxy→backend | Parser error/connection close |
| Unsynchronized cert rotation/drain | Old/new proxy sides | Time-correlated intermittent handshake failures |

**In each direction, know who is TLS client and who is TLS server.** On Psrc→Pdst, Psrc is typically TLS client and Pdst is TLS server; on Pdst→app with TLS origination, roles swap for that leg.

### 10.2. TLS Fatal Alert Differs from HTTP Authorization Errors

A peer can complete the mTLS handshake and then be rejected at the HTTP/identity layer by **mesh authorization policy**, returning 403 or a reset depending on filter. Conversely, a certificate handshake failure never reaches HTTP authorization. Check the sequence **TCP established → TLS negotiated → HTTP headers/filter decision**.

### 10.3. Do Not Use openssl from a Toolbox to Prove Mesh mTLS

An `openssl s_client` call from a debug container may lack the **workload certificate/identity** used by Psrc, or bypass sidecar interception. It can fail while proxy-to-proxy mTLS is healthy, or succeed via an alternate path. Use it to check a **known TLS endpoint** when authorized, not as a substitute for the real proxy's logs and cert state.

### 10.4. Bounded TLS Command When Endpoint and CA Match

~~~bash
# Use only against an authorized TLS listener with right hostname/certificate.
# Without a client cert, this does NOT reproduce proxy-to-proxy mTLS.
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1 \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

**Never use `curl -k` or disable peer verification as your primary measurement.** If the proper CA is unavailable, report that as a test limitation instead of declaring the backend cert wrong.

## 11. Timeouts, Retries, and Cancellations Create Cascading Resets

Many incidents follow a causal chain like this:

~~~text
T0 App web sends request via Psrc
T1 Psrc opens upstream attempt 1 to Pdst
T2 Backend api processes slowly
T3 Psrc per-try timeout / app deadline expires
T4 Psrc cancels upstream stream (H2 RST_STREAM/CANCEL)
T5 Pdst logs downstream remote reset / disconnect
T6 Api finishes work yet reply has no receiver
T7 App web reports DEADLINE_EXCEEDED or 504
~~~

Here **Pdst logging a downstream reset does not prove Pdst caused the initial error**. Psrc stream cancellation or the client deadline may be the initiating event that made Pdst observe a downstream disconnect.

### 11.1. Ordering Time Budgets

Suppose:

| Timer | Example | Meaning |
| --- | --- | --- |
| Application gRPC deadline | 2 s | Client may cancel after 2 s |
| Psrc route timeout | 5 s | Proxy may cancel request per route policy |
| Psrc per-try timeout | 1 s | Single upstream attempt |
| Pdst upstream request timeout | 10 s | Destination proxy waits for app per policy |
| Pdst/mesh idle timeout | 60 s | No activity/progress under specific semantics |

If the first attempt cancels at 1 s and retries, Pdst may log multiple cancellations for one app request. If the client deadline expires at 2 s, subsequent errors may stem from **downstream client cancellation**, not Pdst's 10 s timeout.

Numbers are **examples**; check active proxy configs and actual elapsed times. Do not assume route/per-try timeouts apply identically to streaming gRPC and unary HTTP; behavior has version/config exceptions.

### 11.2. Retries Can Amplify Errors and Break Idempotency

Retrying after resets/connect failures creates extra attempts and adds backend load. For non-idempotent POST/writes, retries can **duplicate side effects** if upstream processed the request before connection reset. Never increase retry counts or enable retry-all by guesswork. Verify idempotency, request IDs, and attempt counts.

### 11.3. Idle Timeouts Differ from Request Deadlines

- **Connection idle timeout:** typically applies when a connection has no active streams/requests.
- **Stream idle timeout:** measures periods without stream activity/progress per HTTP/2 proxy.
- **Route request timeout:** typically an end-to-end budget for an HTTP request.
- **gRPC deadline:** belongs to the application RPC, propagated via metadata while proxies/sidecars still enforce their own timers.
- **TCP keepalive:** probes at the TCP layer; does not prove an HTTP/gRPC stream is making progress.

A gRPC stream with legitimate long idle gaps may be reset by proxy stream-idle timers if misconfigured. Do not solve this by disabling all timeouts; evaluate heartbeats, stream semantics, and security/resource caps.

## 12. Connection Pools, Stale Keepalives, Max Streams, and Circuit Breakers

Envoy proxies typically use **pools** to reuse upstream TCP/TLS connections. This is efficient yet creates races when peers close idle connections or drain.

### 12.1. Stale Connection Reuse

~~~text
Psrc holds idle upstream connection in pool
Pdst closes idle connection (FIN or GOAWAY)
Psrc nearly simultaneously reuses the old connection
New request hits close/reset before headers
Psrc logs upstream connection termination
~~~

Not every case is a network fault: it can be **unsynchronized idle timeouts, close/reuse races, or draining**. Inspect FIN/GOAWAY timelines, pool reuse stats, proxy uptimes/restarts, and retry configs. Rare intermittent errors as connections expire differ sharply from continuous failures caused by bad certificates.

### 12.2. Upstream Overflow

`UO` or circuit-breaker/pending-overflow stats indicate **connection pool/queue/resource limits were reached**, not necessarily a TCP socket reset in transit. Check cluster pending requests, active connections, overflowed requests, CPU/memory/worker saturation, upstream health, and retry storms.

### 12.3. Max Concurrent Streams

H2 supports multiplexing yet enforces per-connection concurrent stream caps advertised/enforced by each peer. Exceeding limits or hitting flow-control backpressure can queue, reject streams, raise latency, or reset. Do not take low TCP connection counts as proof of low request rates; one TCP connection can carry many streams.

### 12.4. Outlier Detection and Unhealthy Endpoints

Consecutive failures can cause a proxy to temporarily eject an endpoint from load balancing. Afterward, Psrc starts logging `UH` or `no_healthy_upstream` even though the endpoint remains in Kubernetes EndpointSlice. Inspect outlier ejections, active health checks, subset routing, xDS endpoint sets, and config on that exact proxy.

## 13. Deploy Drain, preStop, Readiness, and Termination Races

During rolling updates, a backend or sidecar can begin draining while clients still hold long-lived connections:

~~~text
T0 Pod api-b marked terminating / readiness changes
T1 EndpointSlice/control plane propagates updates
T2 Psrc has existing TCP/H2 pool connection to api-b
T3 Pdst enters drain, may send GOAWAY / close idle connection
T4 App api exits or closes listener
T5 New/old streams encounter reset depending on timing
~~~

Kubernetes readiness and EndpointSlice propagation **do not immediately close established connections**. Inspect `terminationGracePeriodSeconds`, `preStop`, sidecar shutdown ordering, Envoy drain behavior, retry handling, and server graceful shutdown.

### 13.1. Common Drain Signals

- H2 `GOAWAY` with matching last stream ID.
- Connection closes/RSTs clustered around deploy/Pod termination times.
- `upstream_reset_before_response_started` rising while pools reuse old upstreams.
- Proxy uptime recently reset or sidecar Pod restart count incremented.
- Backend Pod Ready flips while long-lived streams remain on older connections.

**Do not conclude "GOAWAY = fault".** Draining can be handled cleanly. Prove user-visible request failures and insufficient retry/graceful shutdown handling.

### 13.2. Do Not Restart Sidecars to "Fix Resets" Before Saving Evidence

Restarting a proxy/Pod clears pooled connections and may briefly reduce symptoms, while simultaneously erasing timelines, causing extra resets, and hiding root cause. Before any change, save configs/stats/logs, inspect proxy release and rollout conditions, and confirm owner and rollback.

## 14. When the Proxy Actively Rejects Rather Than Upstream Resetting

A request can be **rejected by Psrc/Pdst itself** upon reading headers/policies, rather than reset by a remote backend:

| Policy/filter type | Symptom | Traces to check |
| --- | --- | --- |
| Authorization/RBAC deny | HTTP 403 or reset/local reply per filter | Authz filter, workload identity, principal |
| Rate limiting | HTTP 429, local reply, possibly reset per config | Rate-limit service/logs, tokens/counters |
| WAF/ext_authz | Local reject/timeout | External authorization upstream, filter chain |
| Route not found | `NR`, 404/503 per config | Host/:authority, path, SNI, routes |
| Cluster not found | `NC` | Active xDS cluster/routing config |
| Payload/header limit | 413/431 or parser rejection | Header size/body limits, details |
| HTTP protocol parsing failure | `DPE`/`UPE` or H2 reset | Request/response header framing |
| Fault injection | Policy-driven delays/aborts | Fault config and feature flags |

**An HTTP 503 does not guarantee an upstream network connection existed.** If the proxy emits a local reply before choosing a cluster/endpoint, backend packet captures will see no HTTP request—and that can be expected. Before hunting for dropped SYNs, check **response flags/details and active routes**.

### 14.1. Server Returning HTTP 503 Differs from Proxy Generating HTTP 503

If the upstream server returns a valid HTTP 503, the proxy forwards it downstream, typically showing details like `via_upstream`; if the proxy lacks healthy endpoints or fails to connect, it emits a **local 503**. Compare backend access logs and `response_code_details`. HTTP status alone cannot distinguish them.

### 14.2. Authz Errors After mTLS Handshake

A peer identity can have a valid certificate yet be denied a specific method/namespace by **mesh authorization policy**. That is **authorization**, not a TLS handshake failure. Do not remove or downgrade mTLS modes just because a filter returns 403/reset.

## 15. Commands to Read Kubernetes Logs and Proxy Config on the Right Side

Commands below collect **evidence only**; verify context, namespace, pod/container names, and RBAC permissions first. Examples use the **Envoy-based Istio sidecar** model; ambient clusters or other meshes have different inspection mechanisms. If container `istio-proxy` does not exist, **do not conclude the mesh is broken**—it may be ambient/waypoint or an uninjected sidecar.

### 15.1. Confirming Both Pods and Containers

~~~bash
# Do not create/modify resources.
kubectl config current-context
kubectl -n shop get pods -o wide

# Inspect container names and owner from Pod spec.
kubectl -n shop get pod web-7a -o yaml
kubectl -n shop get pod api-a -o yaml

# Service/EndpointSlice backend metadata.
kubectl -n shop get svc api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
~~~

Keep output minimal and never post env/token/secret volumes to public channels. `Pod Ready` does not prove Envoy's active cluster config matches the endpoint set.

### 15.2. Reading Outbound Proxy Logs at Source

~~~bash
# Only when the Pod has a sidecar named istio-proxy.
# Bound to 10 minutes / 200 lines; do not tail -f indefinitely.
kubectl -n shop logs web-7a \
  -c istio-proxy --since=10m --tail=200
~~~

Filter by time window, request ID, upstream cluster/host, `response_flags`, and response details. If the default log format omits those fields, **do not invent values**; request access to existing telemetry or an approved procedure to adjust access-log fields.

### 15.3. Reading Inbound Proxy Logs at Destination

~~~bash
kubectl -n shop logs api-a \
  -c istio-proxy --since=10m --tail=200

# Application logs to determine whether request reached app.
kubectl -n shop logs api-a \
  -c app --since=10m --tail=200
~~~

Correlate UTC timestamps, request IDs, and endpoints. Note a Service may have chosen **api-b** instead of `api-a`; do not treat missing requests in api-a logs as Pdst not receiving traffic when the flow hit another Pod.

### 15.4. Inspecting Active Proxy Config If istioctl Is Available and Permitted

~~~bash
# Syntax/support varies by Istio version.
istioctl proxy-status

istioctl proxy-config listeners web-7a -n shop
istioctl proxy-config routes web-7a -n shop
istioctl proxy-config clusters web-7a -n shop
istioctl proxy-config endpoints web-7a -n shop

# Cross-check inbound on backend side.
istioctl proxy-config listeners api-a -n shop
istioctl proxy-config clusters api-a -n shop
~~~

These commands are for **reading config/diagnostics**, yet can query admin endpoints over the control channel. They require matching versions/syntax and permissions, and do not automatically work on ambient meshes or non-Envoy proxies. Never dump full secrets or sensitive material; when checking cert expiration, use authorized tools/status **without sharing private keys**.

### 15.5. Do Not Run a Config Dump "Long After the Incident" and Claim Certainty

xDS config changes with service discovery, endpoints, cert rotation, and rollouts. A current config dump shows only **current state**, not proof of what was active during an older incident unless snapshots/audit logs exist. Record capture timestamp and proxy version in reports.

## 16. Bounded TCP/HTTP/TLS Tests from the Exact Source

If reproducing a request from an authorized source Pod is needed, use `kubectl exec` or an ephemeral container noting caveats about UID/certs/mesh path. These commands generate real traffic, so use safe endpoints and minimal counts.

### 16.1. cURL Distinguishing HTTP/1.1 from HTTP/2

~~~bash
# Inside an authorized container with an HTTP/2-capable curl build.
# Endpoint is hypothetical; substitute an authorized real endpoint.
curl --http1.1 \
  --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  https://api.example.test/health

curl --http2 \
  --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`--http2` requires a cURL build with HTTP/2 support, and you **must check negotiated protocol/ALPN** rather than assuming H2 was definitely used. With TLS, cURL can fall back depending on server; with h2c, a different option (`--http2-prior-knowledge`) applies and requires backend support.

**Never send mutating payloads** or open bursts of connections to "watch resets climb" without approval.

### 16.2. Preserving SNI/Host When Testing a Known IP

~~~bash
# Example only against a real authorized HTTPS endpoint with a valid cert for this hostname.
curl --resolve api.example.test:443:198.51.100.20 \
  --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`--resolve` pins DNS for a specific hostname:port while keeping the URL hostname for SNI/Host and TLS verification. However, **it does not bypass** service mesh interception or mTLS identity; a debug process may take a different path from the app.

### 16.3. Record Timings Without Treating Them as RST Indicators

~~~bash
curl --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`time_connect`, `time_appconnect`, and `time_starttransfer` are timings of the **cURL process/socket path**. In a transparent proxy/mTLS mesh, they are not necessarily durations of the remote sidecar-to-sidecar handshake. Correlate Envoy upstream connect/handshake telemetry before concluding.

### 16.4. gRPC Requires Appropriate Tools and Trailers

If `grpcurl` or an approved gRPC diagnostic client is available, use valid endpoints/services/methods and credentials. `grpcurl` does not automatically replicate an application client's mTLS/tokens/deadlines; many gRPC servers disable reflection. For gRPC, record **grpc-status, grpc-message, deadlines, H2 resets/GOAWAY, and peer identity**—HTTP status 200 alone can accompany `grpc-status != 0`.

### 16.5. Do Not Use a Mesh-Bypass Test to Declare the Mesh Healthy

Calling a PodIP directly can skip Service names, routes/authority, mTLS policies, or waypoints. If PodIP-direct succeeds while Service VIP fails, Service/mesh routing is suspect, yet you must still examine **Host/SNI/protocol** and active routes. Compare identical request semantics before assigning root cause.

## 17. Packet Capture: Distinguishing TCP Resets from HTTP/2 Stream Resets

Packet captures are valuable to **prove which interface saw actual TCP packets and when**, yet in a service mesh they have key limits: TLS/mTLS encrypts H2 frames, traffic can bypass sidecars/ztunnels, CNI translates IPs via DNAT/SNAT, and proxies open separate connections.

### 17.1. Map Capture Points Before Running

~~~text
Pod web (source)                  Network                    Pod api (destination)
+--------------------+                                     +-----------------------+
| Application         |                                     | Application           |
|  point A: local app |                                     | point F: local app    |
|        |            |                                     |     ^                 |
|        v            |                                     |     |                 |
| Psrc outbound       |                                     | Pdst inbound          |
|  point B: upstream  |-- point C: node/underlay ---------->| point D: downstream   |
+--------------------+                                     +-----------------------+
                                    ^ 
                             gateway/ztunnel?
                                    |
                             point E if exists
~~~

**Points A/F** may be loopback/Unix sockets or transparent interception, not necessarily standard NICs. **Points B/D** can be proxy-to-proxy TCP/TLS connections. If gateways/ambient mesh sit between them, add those hops. Match actual CNI/mesh topology and namespaces before choosing capture interfaces.

### 17.2. TCP RST Filters Do Not See HTTP/2 RST_STREAM

~~~bash
# Example only on a valid interface, when authorized.
# Bounded to 10 seconds or 100 packets, narrow snaplen.
sudo timeout -s INT 10 tcpdump -ni eth0 -c 100 -s 128 \
  'tcp and host 10.244.2.21 and (tcp[tcpflags] & tcp-rst != 0)'
~~~

This command catches TCP RSTs on the network, yet **never catches TLS-encrypted HTTP/2 RST_STREAM frames**. If a stream resets inside an intact H2 connection, zero TCP RSTs may appear. Use proxy HTTP/2 telemetry, access-log details, or authorized plaintext capture/decoding at an unencrypted boundary.

### 17.3. Underlay Captures Show Only Node IPs

With VXLAN/Geneve/IP-in-IP or overlay networks, outer packets carry **node IPs** while inner packets carry Pod IPs/proxy ports. A BPF filter by PodIP on a physical NIC may match nothing. Also, same-node traffic may never leave the node; **absent wire traffic is not automatically a drop**. Pick the right tunnel/virtual interface for your CNI.

### 17.4. RST Source IP Alone Does Not Prove Which Process Sent It

A TCP RST carrying the destination IP can be generated/rewritten by the remote kernel, a proxy/sidecar, SNAT/conntrack, or a middlebox. NAT and sidecars change 4-tuples. Correlate **RST sequence numbers, TTL/hop context, two-point captures, socket logs, and process lifecycles** to pinpoint origin rather than reading one IP in a single pcap.

### 17.5. SYN/SYN-ACK/RST Separates Connect Failures from Post-Connect Resets

- **SYN never reaches peer:** suspect routing/ACL/CNI, checking capture drops first.
- **SYN reaches peer, RST returned:** suspect no listener/active rejection or middlebox; check peer listeners.
- **TCP established, then TLS alert/close:** suspect TLS/protocol config or pre-HTTP policy.
- **TCP established and H2 stream reset:** may show no TCP RST; inspect stream-level data.
- **HTTP response headers sent, then body cut off:** suspect mid-stream reset, deadline, flow control, or upstream close.

### 17.6. Technical and Safety Limits

Never capture full plaintext mesh payloads in production when TCP flags suffice, never run `tcpdump -i any` unbounded, and never add `NET_ADMIN`/`NET_RAW`/privileged containers yourself. Short snapshots and tight filters reduce data exposure, CPU load, and kernel packet drops. Record `packets dropped by kernel`, keeping in mind NICs/drivers/SPAN can also drop packets upstream of the collector.

## 18. Evidence Correlation Matrix: Which Proxy Owns the Fault?

A credible report needs **at least two independent sources** before attributing blame to a hop. Use this matrix to choose the next check, not as an automated verdict:

| Source observation | Destination observation | Well-founded hypothesis | Must still rule out |
| --- | --- | --- | --- |
| Psrc `NR`/no route | No request at Pdst | Psrc route/Host/:authority mismatch | Another gateway, log sampling |
| Psrc `UH` | Kubernetes endpoints Ready | Proxy discovery/health/subset skewed | Outlier ejection, stale xDS |
| Psrc `UF` + connect refused | Pdst no listener or restarting | Proxy-to-proxy connect failure | Route, IP/port, middlebox RST |
| Psrc `UF` + TLS transport failure | Pdst TLS alert/cert log | mTLS/SNI/SAN/trust mismatch | Config/cert rotation, app-level TLS |
| Psrc `UC` before headers | Pdst close/GOAWAY during drain | Idle pool reuse/drain race | Backend/local reset, policy |
| Psrc `UR` | Pdst inbound protocol reject | H2/H1/headers mismatch | Peer/mesh version/route |
| Psrc `UT` at 1 s | Pdst still waiting on backend | Psrc timer/cancel fired first | Clock skew, retry attempts |
| Psrc `URX` | Pdst sees multiple attempts | Retry budget exhausted | Retry amplification, backend overload |
| Psrc `UO` | Pdst sees few/no attempts | Circuit breaker/queue saturation at Psrc | Cluster stats, worker capacity |
| Psrc HTTP 503 local reply | Pdst sees no request | Psrc filter/route/circuit breaker | Gateway route, logging disabled |
| Psrc downstream `DC` | Pdst later logs downstream cancel | Client/web app disconnected or hit deadline | Event ordering, retries |
| Psrc status 200 | Client gRPC error | gRPC trailers/stream reset/protocol | Do not read HTTP status alone |
| Pdst upstream reset to app | App logs receipt/abrupt close | Pdst→app leg/protocol/timeout | App shutdown, worker crash |

**If observations conflict**, do not "pick the closest row" to apply a fix. Verify identical request/attempt, actual proxy instance, time window, connection ID, and log format/version.

### 18.1. When Psrc Sees No Pdst Log

Four main possibilities:

1. **Never reached Pdst:** connect failure, route/firewall, wrong endpoint IP/port.
2. **Reached TCP/TLS yet not HTTP:** mTLS handshake failed, parser rejected before HTTP access logging.
3. **Hit a different Pdst:** Service picked another endpoint, waypoint/gateway, or retry target.
4. **Arrived yet telemetry is missing:** access logging disabled, sampling, log drop, clock skew, or misfiltered query.

Only call it "packets did not reach destination" with matching transport/capture evidence.

### 18.2. When Both Proxies Log Opposite Resets

Psrc may log **upstream remote reset** while Pdst logs **downstream remote disconnect** during a cancellation triggered by an application client deadline—or Pdst genuinely reset first and Psrc reacted. Attributing responsibility requires **first event timestamps + stream/connection IDs + reset reasons**, not merely comparing "upstream" vs. "downstream".

### 18.3. When Pdst Logs the Request Yet the App Does Not

Check Pdst local reply filters, authentication/authorization, downstream HTTP parser, mTLS/route mismatch, or Pdst→app connect/reset. **Missing app logs** can also reflect incomplete app access logging or worker crashes, so do not automatically conclude Pdst dropped the request.

## 19. Nine-Step Two-Sided Incident Analysis Workflow

### Step 1 — Frame Symptoms and Scope

Record verbatim client error: `ECONNRESET`, `connection reset by peer`, HTTP 503/504, gRPC UNAVAILABLE/DEADLINE_EXCEEDED, TLS handshake error. Record URL/method, protocol, UTC time, source/destination apps, affected request volume, and whether errors cluster by node/endpoint/rollout.

### Step 2 — Draw All Proxy Hops and Directions

List outbound Psrc, inbound Pdst, and any gateway/waypoint/ztunnel. Label **downstream/upstream separately for each proxy**, avoiding calling the app server "upstream of the whole mesh" as a fixed label.

### Step 3 — Inspect Kubernetes Service, EndpointSlice, and Pod Lifecycle

Verify DNS A/AAAA, Service port/targetPort, endpoints/nodes, Pod readiness, proxy injection/mode, restarts/terminating states, sidecar health, and labels. Do not blame CNI when the active proxy holds routes/clusters differing from metadata.

### Step 4 — Collect Bounded Logs from Exact Instances

Gather Psrc, Pdst, source/dest apps, and mesh gateway if any, over the exact UTC window and request ID. Pay special attention to response flags/details, upstream cluster/host, transport failures, protocol, timeouts/retries, and connection termination details.

### Step 5 — Identify Which Layer the Reset Belongs To

If TCP RST appears in pcap, identify the leg and sender side. If H2 stream reset, inspect stream ID/error/GOAWAY and HTTP/2 telemetry. If TLS alert, inspect handshake/SNI/ALPN/peer identity. If gRPC status, inspect trailers, deadlines, and HTTP/2 events.

### Step 6 — Identify the First Event on the Timeline

Compare Psrc/Pdst request timestamps/durations, retry attempts, app deadlines, per-try timeouts, drain timestamps, and backend logs. Ask "who cancelled first?" and "which proxy merely reported the downstream/upstream consequence?" Never assert causal order from timestamps across unsynchronized nodes.

### Step 7 — Inspect Active Config and Protocol Contract

Read route/cluster/endpoint/protocol settings on failing proxies, mTLS certs/identities and policies, H1/H2/h2c, SNI/:authority, and circuit-breaker/timeout/retry/drain configs. If xDS changed after the incident, note the inability to reconstruct exact past state with certainty.

### Step 8 — Choose One Small Discriminating Test

Examples:

- From the exact source context, test TCP/HTTP to the Service with matching hostname/port.
- Compare H1 vs. H2 when the endpoint permits.
- Compare errors across backend node A vs. node B.
- Check Pdst proxy logs/sockets when Psrc reports connect failures.
- Take short two-sided SYN/RST captures if network proof is required.

Do not dump verbose TLS secrets, disable mTLS/filters, raise retries/timeouts before measuring, or run load tests in production.

### Step 9 — Report Evidence, Limitations, and Change Decisions

Separate **observed**, **configured**, and **hypothesis**, stating clearly which hops observed events and which remain unproven. Changes to routes/policies/TLS/proxy timeouts/draining require owner/approval, baseline, canary, monitoring metrics, and rollback.

## 20. Sixteen Practice Scenarios with Solutions

### Scenario A — Psrc Reports Upstream Reset, Pdst Reports Downstream Disconnect

**Facts:** Psrc logs `UT` after 1 s. Pdst subsequently logs downstream reset/cancel while the backend keeps processing for >2 s. The app client has a 1 s deadline.

**Explanation:** Matches **source-side deadline/timeout cancelling upstream first**, causing the destination proxy to see downstream disconnect. Do not blame Pdst as the originator solely from "downstream reset". Inspect gRPC deadlines, per-try/route timeouts, and retry attempts.

### Scenario B — Psrc HTTP 503, Pdst Has Zero HTTP Request Logs

**Facts:** Psrc logs `UF` and a handshake-related transport failure reason; Pdst logs no HTTP requests.

**Explanation:** TLS/mTLS can fail **before HTTP parsing**, so absent HTTP access logs at Pdst do not prove packets failed to arrive. Inspect TLS logs/cert state and bounded handshake captures at Psrc/Pdst.

### Scenario C — Untrusted mTLS Certificate

**Facts:** Psrc logs certificate verification failure with a trust error in `upstream_transport_failure_reason`; Pdst logs a TLS alert. No HTTP request logs in app.

**Explanation:** Suspect root CA, workload cert SAN/identity, expiry/rotation, or SNI. Inspect cert chain/mesh trust policy and rotation timing; do not switch mTLS to permissive to "test".

### Scenario D — h2c Sent to an H1 Backend

**Facts:** Pdst's upstream cluster is configured for HTTP/2 cleartext, while the api app only parses HTTP/1.1. TCP connect succeeds, followed by parser errors/closes and Psrc logging reset before headers.

**Explanation:** Wrong **HTTP protocol contract** on the Pdst→app leg, not CNI packet loss. Compare app protocol support, H2/h2c settings, port naming/appProtocol, and Envoy cluster config.

### Scenario E — H2 RST_STREAM(CANCEL) Without TCP RST in Pcap

**Facts:** gRPC client reports UNAVAILABLE; Psrc logs show HTTP/2 stream resets while other streams continue on the same connection. TCP pcap shows no RST.

**Explanation:** Stream resets **do not close the TCP connection**. Inspect stream ID/H2 error codes and downstream cancellation/retries; TCP RST filters cannot verify H2 stream resets.

### Scenario F — GOAWAY During Sidecar Rollout

**Facts:** Pdst just restarted/drained, Psrc receives H2 GOAWAY; most requests retry cleanly while a few streaming RPCs fail.

**Explanation:** GOAWAY can be normal during draining. Check last stream ID, unprocessed streams, retry semantics, shutdown grace, and gRPC stream recovery; do not treat every GOAWAY as a proxy crash.

### Scenario G — No Healthy Upstream Despite Ready Pods

**Facts:** EndpointSlice lists 3 Pods with ready=True, yet Psrc logs `UH` with no upstream_host.

**Explanation:** The proxy's active cluster endpoints can diverge from Kubernetes metadata due to xDS lag, outlier ejection, subset/locality routing, or mesh health. Inspect Psrc's proxy-config endpoints/stats and data sync timestamps.

### Scenario H — Upstream Overflow

**Facts:** Psrc logs `UO` with rising pending overflow, and Pdst sees no matching requests. The web app opens many concurrent streams.

**Explanation:** Circuit breaker/connection pool/pending queue thresholds were likely hit **at Psrc**, not a TCP reset by Pdst. Inspect stats, pool limits, backend capacity, and retry storms. Do not raise limits indefinitely by guesswork.

### Scenario I — Stale Pooled Connection After Idle Close

**Facts:** `UC` before headers occurs occasionally on the first request after 60 s idle; Pdst idle timeout is 55 s while Psrc pools connections for ~60 s.

**Explanation:** Suspect a stale keepalive/idle close race. Inspect FIN/GOAWAY/pool reuse timelines and retry handling. Do not blame firewall packet drops when errors cluster on the first request after idle periods.

### Scenario J — Psrc Retries Cause Duplicate Backend Processing

**Facts:** One client POST with request ID R triggers three upstream attempts, backend logs show R processed twice, and Psrc ultimately returns 503 `URX`.

**Explanation:** Retries amplified attempts and caused duplicate side effects. Check idempotency keys, per-try timeouts, retry conditions, and attempt logs; do not raise retry counts to boost success before fixing semantics.

### Scenario K — Protocol Mismatch Between HTTP/1.1 and gRPC

**Facts:** Psrc connects using H1 to a backend route expecting H2 for gRPC; TCP handshake succeeds, gRPC status errors, Pdst logs protocol errors.

**Explanation:** **gRPC over H2 contract/ALPN/route protocol mismatch**, unfixable by tuning TCP keepalive. Check service port naming/appProtocol, cluster protocol, and gRPC trailers.

### Scenario L — Pdst Denies Authorization Despite Successful mTLS

**Facts:** Mesh mTLS handshake succeeds, Pdst emits local reply HTTP 403, backend app sees no request, and Psrc surfaces 403.

**Explanation:** Suspect **authorization filter/RBAC identity**, not certificate mismatch or a down server TCP listener. Check principal, path/method, and policy matches; do not disable mTLS.

### Scenario M — HTTP 503 Returned by the Backend Itself

**Facts:** Psrc logs HTTP 503 with details indicating response via upstream; Pdst/app logs show the matching request ID and the backend explicitly returning 503.

**Explanation:** Application or backend dependency error, not a proxy-generated local 503. Pivot to app/DB/downstream dependency logs; do not tweak mesh timeouts without evidence.

### Scenario N — Reset After Response Headers

**Facts:** Client already received HTTP 200 headers before the body cut off mid-stream; proxy logs upstream reset after response started.

**Explanation:** Proxies cannot simply swap to a clean HTTP 503 on an already-started stream; they reset the stream or close the connection. Check response bytes sent/received, H2 error codes, backend crashes/stream idle/client cancels. Never trust HTTP 200 headers alone as proof of success.

### Scenario O — Source Mesh Proxy Bypassed, Destination Proxy Still Active

**Facts:** Web Pod is uninjected or outbound port is excluded; investigator searches Psrc access logs and finds nothing. Pdst sees connections directly from the web PodIP.

**Explanation:** Live topology bypasses outbound Psrc for that flow. Map the actual direct web→Pdst path and matching policy/mTLS mode; do not claim "Psrc lost logs" when Psrc is not on the data path.

### Scenario P — TCP RST from Host Firewall or Sidecar?

**Facts:** Psrc sees an RST source IP matching the remote endpoint after NAT; Pdst app logs are empty, and a single-sided capture shows RST. Operator wants to blame the destination sidecar for sending RST.

**Explanation:** Source IP in a pcap **does not identify the originating process**: it could be Pdst/kernel, a middlebox, conntrack, or SNAT. Gather two-sided captures, socket/listener logs, and NAT mappings before assigning RST origin.

## 21. Falsification Rules Before Concluding

A skilled investigator does not only gather evidence confirming their first guess; they actively look for observations that could **falsify** it.

| Hypothesis | Supporting data | Falsifying data |
| --- | --- | --- |
| "Pdst actively reset" | Pdst local reset on same flow occurred earlier | Psrc deadline cancelled stream first; Pdst only logged downstream cancel |
| "CNI dropped SYN" | SYN leaves source, absent at destination with healthy capture | SYN reaches Pdst and TLS alert is emitted |
| "Backend app crashed" | Process restart at exact time, Pdst upstream close | App logs still processing and replying in window; reset from Psrc |
| "Cert mismatch" | TLS verification failure/alert/SNI mismatch | Handshake/mTLS completed; auth filter denied afterward |
| "HTTP/2 broken" | H2 protocol errors/RST_STREAM frames | Both H1/H2 fail at TCP connect before TLS |
| "Proxy pool overloaded" | UO/circuit breaker stats and queues rising | Pool stats normal, zero upstream endpoints |
| "Only rollout causes failures" | Errors match drain/GOAWAY | Errors persist outside deploys and on non-draining endpoints |
| "503 returned by app" | App logs 503 for request ID, via_upstream | Proxy local reply with no healthy upstream, never picked backend |
| "DNS broken" | NXDOMAIN/SERVFAIL/timeout in source Pod | DNS returns right VIP, TCP fails afterward |
| "Missing retries" | Transient upstream fail before headers, safe idempotent request | Non-idempotent side effects duplicated, backend overloaded by retries |

### 21.1. Do Not Run Destructive Changes to "Falsify" Hypotheses

Disabling mTLS, deleting AuthorizationPolicies/NetworkPolicies, flushing iptables, setting infinite timeouts, restarting all sidecars, or running heavy traffic replays changes the system and can destroy evidence. Prefer bounded configs/stats/logs/captures and approved canary tests.

### 21.2. Checking Multiple Layers in One Incident Is Not "Overkill"

An incident can begin with DB latency, triggering Psrc timeout, generating H2 RST_STREAM, causing Pdst to log downstream reset, and presenting gRPC UNAVAILABLE to the client. **Root cause is at the DB**, while proxies merely logged valid consequences. Never stop investigating at the layer that first **surfaced the error to the user**.

## 22. Twenty Self-Assessment Exercises with Answers

### Exercise 1 — Who Is Downstream of Pdst?

Psrc outbound calls Pdst inbound, and Pdst forwards to app api. Who are Pdst's downstream and upstream?

**Answer:** Pdst's downstream is the **peer sending to Pdst**, typically Psrc/gateway/ztunnel; Pdst's upstream is **app api** that it forwards to. Do not assume downstream always means the web app in every Pdst log.

### Exercise 2 — Does UC at Psrc Identify Which Process Reset?

Psrc logs `UC` before response headers. Can you conclude app api sent a TCP RST?

**Answer:** No. It is an upstream connection termination event from Psrc's perspective; identify the upstream host and check Pdst/next-hop logs to distinguish TCP closes, proxy draining, retries, and app errors.

### Exercise 3 — Does HTTP/2 RST_STREAM Mean a TCP RST?

Pdst sends `RST_STREAM(CANCEL)` for stream 13. Did the TCP connection definitely close?

**Answer:** No. RST_STREAM terminates only that specific stream; other streams can keep running on the same HTTP/2 connection. TCP captures may show zero RST flags.

### Exercise 4 — GOAWAY During Rollout

Psrc receives `GOAWAY` while the destination proxy is draining. Is it definitely an outage?

**Answer:** No. It can be graceful shutdown. Check last stream ID, active streams, retry/connection re-establishment, and user-visible failures.

### Exercise 5 — TLS Alert and TCP RST

Psrc logs `unknown_ca` before TCP closes. Should you fix routes or raise TCP keepalive first?

**Answer:** Not yet. A TLS trust/verification failure happened first. Inspect CA chains, SNI, peer identities, cert rotation, and mTLS policies on that exact hop.

### Exercise 6 — What Does H2 Over TLS Require?

gRPC requires HTTP/2 on an upstream TLS hop. ALPN only negotiates `http/1.1`. What to check?

**Answer:** Client/server H2 support, ALPN `h2`, proxy cluster protocol, Service port naming/appProtocol, and TLS settings. TCP established does not prove gRPC over H2 works.

### Exercise 7 — Does h2c Use TLS ALPN?

Pdst→api is cleartext HTTP/2 (h2c). Can you rely on TLS ALPN to debug that leg?

**Answer:** No. h2c is cleartext; inspect HTTP/2 preface/prior knowledge/upgrade, parsers, and proxy upstream protocol; TLS ALPN does not apply on unencrypted hops.

### Exercise 8 — Psrc Times Out Before Pdst

Psrc per-try timeout is 1 s; Pdst upstream timeout is 10 s. At 1 s Psrc cancels the request, and Pdst logs downstream disconnect. Who likely triggered the first event?

**Answer:** Psrc per-try timeout or the app client deadline. Pdst may simply be observing the downstream disconnect afterward, not proving Pdst initiated the reset.

### Exercise 9 — Local 503 vs. Backend 503?

Client gets HTTP 503. How do you distinguish a proxy local reply from app api returning 503?

**Answer:** Read `response_flags`/`details`, upstream cluster/host, and backend access logs with matching request IDs. `no_healthy_upstream` differs from an actual 503 sent by the app.

### Exercise 10 — UC During Connection Reuse

The first request after 60 s idle often hits UC before headers, and retries succeed. Plausible hypothesis?

**Answer:** Stale pooled connection, race between idle close/GOAWAY and reuse, or draining. Inspect connection lifetimes/timers, FIN/GOAWAY logs, and proxy pool stats.

### Exercise 11 — Many HTTP Requests Still Hit One Endpoint

Client sends 100 gRPC requests over one H2 connection and all hit api-a. Does that prove load balancing is broken?

**Answer:** No. H2 multiplexing and connection pooling can keep many streams on one upstream endpoint. Check connection/attempt counts, policies, and multiple flows.

### Exercise 12 — Is URX a TCP Packet?

Psrc access log shows `URX`. Can you call it a TCP RST packet?

**Answer:** No. URX in Envoy normally represents upstream retry limit exceeded. Check attempt counts, retry policy, per-try timeouts, and each attempt's cause; it is not a TCP flag.

### Exercise 13 — UH While EndpointSlice Is Ready

Kubernetes EndpointSlice has 2 Pods with ready=True, yet Psrc logs `UH`. What to compare?

**Answer:** Proxy's active xDS endpoint set/cluster, health/outlier ejection, subset routing, locality, sync lag, and proxy version. Kubernetes readiness does not guarantee Envoy has healthy upstreams.

### Exercise 14 — Pcap Has No TCP RST

Client gets gRPC UNAVAILABLE and H2 logs show RST_STREAM. TCP pcap has no RST. Is the capture definitely broken?

**Answer:** No. RST_STREAM is not a TCP RST; H2 frames may also be encrypted by mTLS, so use stream-level telemetry.

### Exercise 15 — Source IP of an RST

An RST carries Pod api's source IP, yet the path crosses SNAT/sidecars. Is that enough to prove app api sent the RST?

**Answer:** No. You need captures at both ends, NAT mappings, socket logs, and process lifecycles. Source IP in one capture alone never identifies the originating process.

### Exercise 16 — No Pdst Access Log

Psrc logs UF and Pdst has no HTTP access log. Did the network definitely drop packets before the destination Pod?

**Answer:** No. TLS handshakes/parsers can fail before access logging, logging may be disabled/sampled, or requests went to another endpoint or via gateway/ambient mesh.

### Exercise 17 — Which Sidecar Can Return 403?

Psrc receives 403, Pdst logs authorization deny, backend has no log. Is this an mTLS handshake error?

**Answer:** Not yet shown. mTLS may have succeeded while Pdst HTTP/RBAC authorization emitted a local reply. Check workload principal/method/path/policy match; do not disable TLS verification.

### Exercise 18 — Retrying a Non-Idempotent POST

A POST times out, then mesh retries cause the backend to process it twice. Should you increase retries to lower 503s?

**Answer:** Not before checking idempotency/side effects. Inspect idempotency keys, attempt correlation, retry conditions, and backend logs. Retries can amplify load and duplicate writes.

### Exercise 19 — Response Already Started

Client received HTTP 200 headers yet the body cut off due to an upstream reset. Can Psrc swap to a clean HTTP 503 on that same stream?

**Answer:** Usually not. Once headers are sent, the proxy resets the stream or closes the connection; check byte counts, H2 reset reasons, and backend/transport logs. Never treat HTTP 200 as proof of success.

### Exercise 20 — Choosing the Least Invasive Diagnostic Step

During production gRPC UNAVAILABLE, an engineer proposes disabling mTLS, restarting all sidecars, and raising timeouts 10x to "test". What is a better approach?

**Answer:** Gather logs/configs from **Psrc, Pdst, and app** with matching UTC/request IDs; determine reset layer, TLS/ALPN, timers, and flow path; run a small bounded probe from the real source. Any change requires owner, approval, baseline, canary, and rollback.

## 23. Two-Sided Reset/Protocol Error Investigation Report Template

~~~text
Incident ID / collector:
Verbatim client symptom and UTC window:
Application, HTTP method/gRPC service.method, hostname, port:
Namespace, source/dest Pods, nodes, PodIPs, container names:
Mesh mode sidecar/ambient/waypoint/gateway/explicit proxy:
Diagram of Psrc/Pdst/gateway, downstream and upstream of each proxy:
Source app -> Psrc listener, local/remote socket:
Psrc upstream cluster/host, selected endpoint, attempt count:
Psrc response_code, response_flags, response_code_details:
Psrc upstream_transport_failure_reason and duration:
Psrc protocol H1/H2/h2c, TLS/mTLS/SNI/ALPN:
Psrc connection ID/request ID/trace ID, timestamp:
Pdst downstream peer identity/IP:port, negotiated TLS:
Pdst response flags/details, local reply filter:
Pdst upstream to app: IP:port/protocol/connection:
Pdst connection/stream IDs, RST_STREAM/GOAWAY if any:
App api listener, request ID, processing and response:
Service selector/port/targetPort, EndpointSlice readiness:
Proxy active routes/clusters/endpoints/xDS sync state:
Authorization/RateLimit/outlier/health/connection pool:
Route timeout/per-try timeout/stream idle/gRPC deadline:
Retry attempts/circuit breaker/active streams:
Sidecar/proxy uptime, restarts, deploy/drain window:
NetworkPolicy, CNI routing/NAT, return path:
Packet capture points, time, BPF, snaplen, dropped stats:
RST sender point and RST sequence/tuple if determined:
TLS alert source/phase or H2 stream ID/error if known:
Error before/after response headers, bytes sent/received:
Observed O1/O2/O3 with source/timestamp:
Configured C1/C2 with source/timestamp:
Hypotheses H1/H2 and falsifying evidence:
Least-invasive next measurement:
Proposed change, owner, approval, canary, rollback:
What is proven, what is unproven, confidence level:
~~~

### 23.1. Sample Report Avoiding Misplaced Proxy Blame

> "During 02:10:00–02:10:08 UTC, application `web` reported gRPC `DEADLINE_EXCEEDED` at roughly 2 seconds. **Psrc outbound** access logs recorded `UT` for the upstream attempt to `api-a` before response headers arrived. **Pdst inbound** logs on `api-a` recorded downstream stream cancellation afterward, while the backend application logged the request starting and completing after 3 seconds. DNS/Service/endpoints were checked and Pdst did receive the matching request ID. These facts **support the hypothesis of a source-side timeout/deadline cancelling upstream before backend completion**, causing the destination proxy to observe a downstream cancellation. Neither slow backend root cause nor inter-node packet loss is proven yet. Next step is comparing gRPC deadlines, Psrc per-try/route timeouts, backend latency histograms, and database dependencies; no production mTLS or timeout changes made."

This report separates **observed per-proxy errors** from **unproven root causes**. That is the difference between evidence-based analysis and "saw a reset so restarted sidecars".

### 23.2. When Data Is Insufficient, State Limits Explicitly

If Pdst lacks access logging, HTTP/2 frame telemetry is missing, and captures show encrypted TLS, write: "Upstream reset observed at Psrc before headers; remote process initiating stream/connection reset is unverified." Never invent origin from a flag name, and never claim the server app received the request without backend traces.

## 24. Operational Checklist and Final Takeaways

- [ ] Recorded verbatim client error, protocol, URL/method/RPC, UTC time, and request ID.
- [ ] Identified **actual mesh topology**: sidecar, ambient, waypoint, gateway, or bypass.
- [ ] Recorded downstream/upstream **separately for Psrc and Pdst**.
- [ ] Distinguished control-plane Service/xDS config from data-plane packets/streams.
- [ ] Identified Service port, targetPort, EndpointSlice, and actual selected backend Pod.
- [ ] Did not treat HTTP 503 as proof the backend itself returned 503.
- [ ] Recorded response flags, `response_code_details`, and transport failure reasons when present.
- [ ] Verified **proxy name/container/version** corresponding to each log.
- [ ] Confirmed Pdst logs belong to the **exact endpoint/attempt**, not merely the Service name.
- [ ] Distinguished TCP RST, TCP FIN, TLS alerts, H2 RST_STREAM, H2 GOAWAY, and gRPC status codes.
- [ ] Determined whether failure occurred before connect, during TLS handshake, before HTTP headers, or after response started.
- [ ] Checked HTTP/1.1, HTTP/2, h2c, gRPC protocol contracts, and ALPN/SNI.
- [ ] Checked TLS/mTLS identity, trust, SAN/expiry/rotation at the **exact hop**.
- [ ] Considered mesh authorization/filter local replies separately from TLS handshake failures.
- [ ] Recorded app deadlines, proxy route/per-try timeouts, and idle/stream timers separately.
- [ ] Correlated retry attempts and idempotency before considering retry changes.
- [ ] Checked pool connection reuse, stale keepalives, H2 max streams, and circuit breakers.
- [ ] Checked restarts/deploys/draining/GOAWAY, termination grace, and readiness.
- [ ] Did not call missing Pdst HTTP access logs a network drop without checking TLS/logging/gateway paths.
- [ ] Accounted for the fact that an HTTP/2 stream reset can occur **without generating a TCP RST**.
- [ ] Checked CNI/NAT/proxy paths before attributing an RST source IP to a single process.
- [ ] When using pcaps, chose right points, filters, durations, and checked capture drops.
- [ ] Did not treat a current `istioctl proxy-config` snapshot as guaranteed config during a past incident.
- [ ] Did not use a debug cURL with different CA/UID/mesh path to dismiss application errors.
- [ ] Did not disable mTLS, flush conntrack, reset iptables, restart all sidecars, or raise timeouts/retries before saving evidence.
- [ ] Separated **observed / configured / hypothesis**, explicitly noting unproven items.
- [ ] Every proposed policy/protocol/timeout/circuit-breaker edit has owner, baseline, canary, metrics, and rollback.

### 24.1. Five Final Questions Before Concluding

1. **Which proxy logged the error?** Source outbound, destination inbound, gateway, or waypoint?
2. **Who are upstream and downstream in this specific log?** Name sockets/peers/clusters/endpoints rather than abstract terms.
3. **What was the very first event?** Connect failure, TLS alert, HTTP parser error, H2 reset, timeout, client cancellation, or shutdown drain?
4. **Do evidence from both sides match the exact request/attempt/stream?** If not aligned, do not assign reset origin yet.
5. **What is the least invasive measurement that can falsify the leading hypothesis?** Prefer narrow logs/configs/captures instead of arbitrary config changes.

**Lesson Conclusion:** To **analyze resets or protocol errors at each side's proxy** in a service mesh, begin by mapping **source app → outbound proxy → network/gateway → inbound proxy → destination app**, recording downstream/upstream **per proxy**. Next separate **TCP RST/FIN, TLS alerts, HTTP/2 RST_STREAM/GOAWAY, and gRPC status codes**, pinpoint whether failure happens before or after response headers, and correlate `response_flags`, `response_code_details`, upstream cluster/host, and retry/timeout/drain state with the peer proxy's and backend's logs. An `upstream_reset` log means the proxy observed a reset on its leg—**it does not automatically prove the backend sent a TCP RST or CNI dropped packets**. Correlating exact requests, UTC timestamps, active configs, socket/stream telemetry, and bounded two-sided captures lets you isolate the root cause carefully **without guessing at mTLS, policy, route, or proxy timeout changes**.
