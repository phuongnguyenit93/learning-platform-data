# Using Traces to Pick Failing Requests and Verify With Network Data

## 1. Opening Scenario: One HTTP 504 Among Millions of Successful Requests

The `checkout-api` application handles thousands of requests per second. The dashboard shows the HTTP 504 rate climbing from 0.1% to 2.4% over 15 minutes, yet `curl /healthz` and `ping` from the on-call engineer's laptop both succeed. A reverse proxy log reports “upstream request timeout”; the operations team wants to raise all timeouts, restart DNS, and open the firewall.

Instead of changing configs by guesswork, the engineer picks **one distributed trace of a 504 request**, reconstructs the call chain, inspects timings at the suspect hop, and gathers **network evidence for the exact same flow, source, and time window**.

~~~text
Incident: INC-428, 10:14:30–10:29:30 UTC
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Root span: HTTP POST /checkout, status=504, duration=4.99 s

child: checkout-api -> inventory-api HTTP, 21 ms, success
child: checkout-api -> payment-api HTTP, 4.82 s, timeout
  service instance: checkout-api-7d9, Pod IP: 10.42.7.18
  remote service: payment-api, resolved target: 10.58.3.27:8443
  protocol: HTTP/2 over TLS; connection reused?
  missing: connect, TLS, remote socket tuple, backend receipt

Observed:
  app timeout 4.82 s
  proxy access log has upstream time ~4.80 s
  no decision yet whether network loss or backend stall
~~~

**Traces tell you which request was slow and which span had trouble; they do not by themselves prove where packets were lost.** A span named `HTTP GET` lasting 4.82 seconds can include pool wait, DNS, TCP SYN, TLS handshake, proxy queueing, server processing, streamed bodies, retries, or application timeouts. You need logs, metrics, socket state, TCP captures, and destination-side data.

This lesson belongs to the **Observability Correlation** chapter of the `NETWORK_TROUBLESHOOTING` module. The content trains the workflow from symptoms/blast radius to DNS, IP, routing, TCP, TLS, and HTTP, using traces to select **meaningful failing samples** and then verifying with network evidence at the right boundaries. This is a self-contained technical lesson; it assumes no fixed APM tool or cloud provider.

### Learning Objectives

After this lesson, you can:

1. Select representative failing traces by **status, latency, error type, route, source Pod, availability zone, and timestamp**, avoiding cherry-picking.
2. Understand **trace ID, span ID, parent/child, links, span attributes, events, status, and sampling**, separating span duration from network transit time.
3. Use W3C `traceparent` and application request IDs to bridge hops without equating one trace with one TCP connection.
4. Derive **service instance, destination IP:port, network namespace, proxy hops, time window, and candidate 5-tuple** from a failing span.
5. Interpret DNS, route, TCP SYN/SYN-ACK/RST/retransmission, TLS, HTTP/2/gRPC, NAT/conntrack, Kubernetes/CNI, proxy, and remote backend evidence.
6. Design **filter- and time-bounded captures** and two-sided verification to confirm loss, delay, no-route, policy deny, reset, or backend non-response.
7. Avoid false conclusions caused by **sampling bias, clock skew, async spans, retries, multiplexing, NAT/source port reuse, and encryption**.
8. Write an RCA with confidence levels, hypothesis verification, and narrow proposed changes with approval/rollback.

> **Safety and data handling:** Traces can contain user IDs, URLs, SQL, IPs, baggage, and exception text; packet captures/logs can contain PII, tokens, and authentication material. Measure only on authorized resources, bound duration/size, and redact data before sharing; never disable mTLS, collect private keys, open all firewall rules, or enable full-body tracing in production without approval. Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in examples are documentation ranges.

## 2. What Is a Distributed Trace and What Is It Not?

### 2.1. Trace, Span, Event, Attributes, and Context

- **Trace:** describes one unit of work across steps and services, identified by `trace_id`.
- **Span:** an operation with `span_id`, start/end timestamps, and context; child spans typically reference a parent. Not every system forms a neat tree; there are links and async continuations.
- **Span attributes:** metadata describing the operation such as `service.name`, HTTP method/route, server address/port, peer/service instance, and error type.
- **Events:** milestones inside a span like retry, DNS lookup, exception, or connection acquired; present only if instrumentation explicitly records them.
- **Span status:** success/error/unset per semantic conventions/instrumentation; does not map identically to HTTP status codes across all SDKs.
- **Trace context:** propagated data linking parent/child across processes/networks; commonly W3C Trace Context.
- **Links:** relationships other than parent/child, useful for queues/batches/fan-in; chronological order may not follow a simple tree.

**Span duration is not network RTT by default.** A 4-second HTTP client span may spend 3.5 seconds in a client pool and 0.5 seconds on network + server; a 10-second DB span may be waiting on a lock without sending a single packet for most of that time.

### 2.2. Traces and Network Evidence Answer Different Questions

| Signal | Answers Best | Cannot Answer Alone |
| --- | --- | --- |
| Distributed trace | Which request failed, which branch took latency, which services ran | Which firewall a packet crossed, or whether TCP retrans actually happened |
| Application log | Exceptions, request ID, business outcome, pool timeout | Where SYN-ACK got lost on the path |
| Metrics | Error/latency rates, saturation, breakdowns by cohort | Exactly which packets belonged to a failing request |
| Proxy/LB access logs | Downstream/upstream outcomes, route/cluster, retries | End-to-end packet/payload delivery |
| OS socket states | `SYN-SENT`/`ESTABLISHED`, RTO, retrans, and tuples | Client request ID unless instrumented |
| Packet capture | TCP flags, sequences, ACKs, timestamps, ICMP/TLS records at capture point | Whether business logic completed |
| VPC/CNI/flow logs | Flow/policy/route verdicts, NAT/source-dest evidence | Whether HTTP 200 / full response body arrived |
| Server-side trace/log | Server received and processed the operation, backend wait | Packets that never arrived may leave zero logs |

Traces serve as the **sample selector and application map**; packet/flow/log data serve as **independent verification** to distinguish competing theories.

### 2.3. Two-Sided End-to-End Model

~~~mermaid
flowchart LR
  U["User request / Trace root"] --> A["Checkout client span"]
  A --> P["Proxy / ingress span"]
  P --> B["Payment server span"]
  A -. "correlate by instance, time, socket" .-> C["Client TCP capture"]
  C --> N["CNI / NAT / firewall logs"]
  N --> D["Server TCP capture"]
  D -. "match receipt and request ID" .-> B
~~~

This diagram **does not mean proxies always emit spans** or every hop forwards `traceparent`. A missing hop in a trace can be due to instrumentation/sampling, non-propagating protocols, non-tracing proxies, or requests never arriving; always verify coverage.

## 3. Ask the Exact Question Before Selecting Traces

### 3.1. Symptoms Must Include Denominator and Scope

Instead of “payment timeout,” report:

~~~text
Metric window: 10:14:30–10:29:30 UTC
Eligible requests: 120,000
Error requests: 2,880 (2.40%)
Previous comparable window: 0.10%
Route: POST /checkout
Error types: 504 from gateway; client deadline exceeded
Affected: checkout-api version 2.9, zone-b more than zone-a
Unaffected: GET /catalog; inventory-api calls from same service
~~~

Figures are illustrative. Never use cherry-picked sample traces to estimate **error rates** without knowing sampling: one error trace does not mean 100% of requests failed, and the fraction of error traces does not equal the population error rate.

### 3.2. Select Traces by the Question to Distinguish

Collect controlled cohorts:

1. **Error trace:** HTTP 504, gRPC `DEADLINE_EXCEEDED`, network exceptions, high-latency requests.
2. **Slow success trace:** requests above p99 that still completed; compares phase timings rather than just success vs error.
3. **Normal control:** same route/destination/instance/zone/protocol, yet fast.
4. **Cross-zone/instance contrast:** same payload, one failing Pod/zone vs one healthy Pod/zone.
5. **Before/after contrast:** same service version/source/target before and after a rollout or incident window.

If slow traces occur only on one service instance, local thread/conntrack/CNI issues are likely; if all zones slow down while backend spans lengthen, a server bottleneck is more likely. **Compare only equivalent samples.**

### 3.3. Selecting Traces Does Not Mean Blindly Picking the “Slowest” One

A p99.999 trace might be a cold start, GC pause, client cancellation, or sampling outlier rather than representing the majority of failures. Select by **error class, route, source, time, and frequency**, plus at least one control sample. Prefer traces with rich context, while documenting **selection bias**: a clean, complete-looking trace is not guaranteed to be representative.

## 4. Sampling: Why No Trace Does Not Mean No Request

### 4.1. Sampling Mechanisms

- **Head-based sampling:** decides early at request/context start; may drop requests that later fail.
- **Parent-based sampling:** follows parent context decision; when upstream is not sampled, downstream usually skips recording full spans per config.
- **Tail-based sampling:** decides after observing trace outcome/error/latency; captures more failures at the cost of buffering/timeouts, resources, and trace completeness tradeoffs.
- **Adaptive/probabilistic sampling:** adjusts rates by traffic/source/route; without knowing weights, sampled traces cannot compute incidence directly.
- **Exemplars:** links a metric observation to a trace (when supported), helpful for picking an anomaly trace without guaranteeing capture of all errors.

### 4.2. Sampling Bias Easily Misleads Conclusions

~~~text
Real traffic: 100,000 requests, 500 errors (0.5%)
Sampling: 1% of normal requests; 100% of error requests retained
Collected traces:
  success sampled ≈ 995
  error sampled = 500
Error fraction among stored traces ≈ 33.4%
~~~

**33.4% is not the true 0.5% error rate.** Obtain rates from request metrics/counters with known denominators, using traces as evidence on specific flows. Tail sampling can lag or drop entire traces if collector memory/timeouts overload; watch collector drop and ingest-latency metrics.

### 4.3. “Missing Span” Has Multiple Explanations

| Observation | Explanations Besides Network Drop |
| --- | --- |
| No server span | Server uninstrumented, sampling, propagation failure, server never received |
| Child span unfinished | Request still in flight, exporter delay, async instrumentation bug |
| Trace missing several hops | Proxy uninstrumented, exporter dropped, baggage/tracecontext stripped |
| Parent finished before child | Async tasks, clock skew, orphan spans |
| Span status unset despite HTTP 504 | Instrumentation status mapping differs from expectations |
| Error trace dropped | Head sampler already decided not to sample |

When the root issue is a **missing trace**, verify the tracing pipeline works rather than assuming a firewall blocked traffic. Use independent logs, proxy metrics, and packets.

## 5. Trace ID, Span ID, and W3C Trace Context

### 5.1. Structure of `traceparent`

Example header format:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             ^^ ^------------------------------^ ^--------------^ ^^
             v    trace-id (16 bytes / 32 hex)  parent-id (8 B)  flags
~~~

In W3C version `00`, `traceparent` has **version-trace-id-parent-id-trace-flags**. `trace_id` links spans in the same trace, while `span_id` differs per operation. The **sampled flag** does not guarantee all spans were stored; exporters/drops/samplers still govern retention.

`tracestate` can hold vendor-specific state, and `baggage` can carry application key-values across hops. **Never put secrets, tokens, emails, or sensitive data into baggage/headers just for correlation**, as they may leak to external systems.

### 5.2. A Trace Is Not a TCP Connection

An HTTP/1.1 keep-alive connection can serve many request IDs/traces sequentially. HTTP/2 multiplexes many traces/streams on one socket. Long-lived gRPC channels can stream a trace over a connection opened hours earlier. Conversely, one request can spawn **multiple TCP connections** via retries, redirects, hedging, failovers, or proxy fan-out.

~~~text
Trace A -> HTTP2 stream #1 ----+
Trace B -> HTTP2 stream #3 ----+--> same TCP 5-tuple
Trace C -> HTTP2 stream #5 ----+

Trace D -> retry attempt #1 via 10.58.3.27:8443
        -> retry attempt #2 via 10.58.3.28:8443
        -> two different TCP sockets and maybe distinct proxy hops
~~~

Therefore **do not filter a pcap by trace ID** over encrypted TLS payloads expecting a single TCP flow. Correlate via **instance, request/connection ID, timestamps, actual socket 5-tuple, stream ID, attempt index**, and network path when available.

### 5.3. Header Propagation Can Break

API gateways, service mesh sidecars, proxies, and async messaging can:
- Omit forwarding `traceparent`/`tracestate` per config;
- Start a new trace at a trust boundary;
- Batch messages or use links instead of simple parent/child trees;
- Rewrite `Host`/`:authority` or downstream/upstream connection IDs;
- Mix B3/vendor headers concurrently, causing duplicate or mismatched context;
- Strip/limit baggage to protect metadata.

**Never blindly trust client-supplied trace IDs from the Internet** as reliable identifiers for security or rate-limiting. Validate/normalize tracing context at the gateway and keep authentication context separate from trace correlation.

## 6. From Failing Trace to Network Target: Identifying Instance and Flow

### 6.1. Turning “payment-api Is Slow” Into a Concrete Measurement Target

A failing span may carry service/operation attributes, though many fields are **not instrumented by default**. Extract the following and mark UNKNOWN if absent:

~~~text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id: 00f067aa0ba902b7
span kind: CLIENT
service.name: checkout-api
service.instance.id: checkout-pod-7d9 (if configured)
k8s.namespace.name: shop
k8s.pod.name: checkout-7d9f
k8s.pod.uid: <UID at event time>
host.name / host.id: node-b-14
source Pod IP: 10.42.7.18
server.address: payment-api.shop.svc
server.port: 8443
actual backend IP: 10.58.3.27 (requires verification)
transport: TCP + TLS/HTTP2; connection reused?
start/end: 10:21:31.100–10:21:35.920 UTC
error: deadline/timeout, not yet verified network loss
~~~

`service.name`, `service.instance.id`, `k8s.pod.uid`, `server.address`, and `server.port` are examples of OpenTelemetry resource attributes/semantic conventions, **not automatically populated by every SDK**. `server.address` is often a logical hostname rather than the actual socket remote IP. Attributes like `net.peer.*` or `peer.service` in older schemas/SDKs differ in meaning and version. Never invent metadata from inference and present it as observed evidence.

### 6.2. Prefer Pod UID and Identity at Failure Time

Pod names, Pod IPs, and endpoint IPs can change after rollouts. Preserve **Pod UID, container ID (if known), node, namespace, deployment version, creation/deletion timestamps, and exact UTC window**. A Kubernetes Service ClusterIP load-balances across multiple endpoints; a current EndpointSlice snapshot is not a snapshot of the exact minute the failing request ran.

### 6.3. Logical Destination Is Not Necessarily the Actual TCP Peer

~~~text
Client trace logical:
  https://payment-api.shop.svc:8443

DNS:
  payment-api.shop.svc -> Service VIP 10.96.13.22

Kubernetes Service datapath:
  10.96.13.22:8443 -> Pod endpoint 10.58.3.27:8443

Mesh/proxy example:
  app -> local intercepted socket
  Envoy opens independent upstream TCP to 10.58.3.27:8443
~~~

Each hop may alter **source/destination IP:port**, TLS termination, connection ID, and network namespace. Filtering only VIP `10.96.13.22` on a node uplink after DNAT will return nothing; do not conclude the request bypassed the path just because the capture point was wrong. Conversely, if no proxy exists, never draw a sidecar into the path simply because Envoy runs elsewhere in the cluster.

### 6.4. Build an Identity Table for Every Boundary

| Hop | Identifiers and Tuples to Retain | Verification Source |
| --- | --- | --- |
| Client app | Trace ID, request ID, service/Pod UID, logical URI | App traces/logs and runtime |
| Client socket | Netns, local ephemeral IP:port, peer IP:port | Socket events, `ss`, pcap |
| Sidecar/node proxy | Downstream/upstream connection IDs, cluster/host | Proxy telemetry/config and app intercept |
| Node/CNI/NAT | Pre/post NAT source/dest tuples, verdict | Conntrack/flow logs/eBPF telemetry |
| Backend socket | Remote peer source IP:port and server destination IP:port | Server sockets/pcap/access logs |
| Backend handler | Server span, request ID, processing stages | Server traces/app logs |

If a hop lacks evidence, mark **UNKNOWN** and measure further. Never infer “the request went through a proxy” solely from the presence of proxy Pods or service-mesh labels.

## 7. Time: Avoiding Turning Clock Skew Into Network Latency

### 7.1. Span Duration vs. Wall-Clock Across Different Hosts

Distributed spans carry timestamps from multiple processes. If node A is 120 ms ahead of node B, a server span can appear to start before the client sent the request. **One-way latency cannot be calculated by subtracting two hosts' timestamps when clock accuracy is unknown.**

- Within a process, durations typically rely on monotonic time when supported by the implementation; event timestamps may use wall-clock time.
- Across hosts, record UTC timezone, NTP/chrony quality, and known offsets when available.
- Clock steps/slews can scramble log ordering; per-process request IDs/sequences and span durations help cross-check.
- Network RTT is a round-trip measurement; do not infer RTT by subtracting uncalibrated client start and server start timestamps.

### 7.2. Capture Windows Need Safety Margins

~~~text
Client span: 10:21:31.100–10:21:35.920 UTC
Clock uncertainty: source ±50 ms, backend ±100 ms

Suggested narrow capture window:
  10:21:30.500–10:21:36.500 UTC
Include prior connection metadata if reused.
~~~

If a socket was reused from 10 minutes earlier, seeing no SYN in a 6-second window is expected. Inspect data/ACKs and the client connection ID of the existing socket; testing a handshake requires capturing before connection setup or running a separate controlled new-connection test.

### 7.3. Child Spans Can Run in Parallel or Have Clock Skew

~~~text
Parent client operation: 5.0 seconds
  pool acquire duration: 0.8 seconds
  TCP connect duration: 0.04 seconds (new socket)
  TLS setup: 0.03 seconds
  server processing span: 3.8 seconds
  response read: 0.3 seconds
~~~

Do not blindly sum all child span durations: they may **overlap, run concurrently, have missing gaps, retries, or clock skew**. Two parallel downstream spans each taking 3 seconds may contribute just over 3 seconds to root latency, not 6 seconds.

### 7.4. Read-Only Commands to Check Time Context

~~~bash
# Observe only, do not alter system clocks
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
chronyc tracking   # only when chrony is installed/authorized
~~~

`timedatectl` reports overall sync state, not proof of 1 ms precision. Windows provides `w32tm /query /status` (if the service runs); never trigger a resync or change time settings during read-only inspection.

## 8. Four Keys to Join Traces With Network Evidence

### 8.1. Identity, Time, and 5-Tuple

Reliable correlation requires at least:

1. **Request key:** `trace_id`, `span_id`, application `request_id`, gRPC call ID.
2. **Workload key:** service instance, Pod UID/node/container, process, version, proxy identity.
3. **Flow key:** L4 protocol, source IP:port, destination IP:port **at a specific capture point**, direction, and IP family.
4. **Time key:** UTC window, clock quality, capture/log sampling coverage.

Trace IDs normally do not appear inside encrypted packets; an HTTP/2 socket carries multiple traces; source/destination tuples change across NAT/proxies. **Any single key alone is insufficient to prove end-to-end mapping.**

### 8.2. Evidence Source Cross-Reference Table

| Key | Trace | App/Proxy Logs | Network Capture/Flow |
| --- | --- | --- | --- |
| Trace ID | Root and child spans | Log correlation if propagated | Absent in TLS encrypted payloads |
| Request ID | Span attr/event depending on app | Access log, `x-request-id` if used | Not in TCP headers |
| Time | Span start/end | Log wall-clock | Pcap timestamps |
| Source | Service resource attributes | Pod UID, connection ID | Local socket/ENI source IP:port |
| Destination | Logical service/route | Upstream cluster/host | Actual dst IP:port |
| Protocol | HTTP/gRPC attrs | TLS/ALPN/HTTP version | TCP/UDP/TLS records |
| Attempts | Retry events/spans if instrumented | Proxy per-attempt status | One or more TCP sockets or streams |
| Outcome | Span status, error type | HTTP/gRPC code, exception | SYN loss, RST, retrans, PTB |

Correlated evidence must state a **certainty level**: VERIFIED when connection/request IDs and tuples map completely; LIKELY when relying on time+instance+IP; UNKNOWN when coverage is unverified.

### 8.3. Metrics Pick the Window, Traces Pick the Sample, Logs and Pcap Prove It

~~~mermaid
flowchart TD
    A["Metrics: error/latency spike by route, zone"] --> B["Trace: error sample + success control"]
    B --> C["Logs: Pod UID, target, retries, connection ID"]
    C --> D["Socket/CNI/proxy: actual 5-tuple and route"]
    D --> E["Packet/flow capture: SYN, TLS, data, ACK, RST"]
    E --> F["Backend: request receipt and work timeline"]
    F --> G["H1/H2 supported or falsified"]
~~~

Never use sampled trace counts to compute error rates under sampling bias. Request counter metrics require valid denominators and labels; proxy logs missing a request ID do not prove a request never arrived.

### 8.4. Negative Evidence Must Declare Coverage

A server lacking logs for a failing trace could result from:
- Never receiving the request due to network/route/proxy;
- Logging disabled/sampled or exporter lag/drops;
- Trace ID not propagated or proxy rewriting request ID;
- Request routed to a different replica or sitting in an ingress queue;
- Process crash before writing logs;
- Wrong retention or UTC search window.

To conclude “the request never reached the server,” you must prove **exact instance, exact window, logging captures 100% of eligible requests**, or hold a server-ingress network capture confirming absence with verified filters and coverage.

## 9. DNS, IP, and Routing: Check Before Calling It a TCP Timeout

### 9.1. Logical Hostname in a Trace Does Not Reveal Actual DNS Answer

A span with `server.address=payment-api.shop.svc` does not prove which IP the JVM/runtime resolved, A vs AAAA, TTL/cache state, or route. Apps can use hosts overrides, split DNS, JVM DNS caches, HTTP proxy resolution, DNS over HTTPS, service discovery, or Kubernetes Service VIPs.

~~~bash
# Read-only inside the target workload environment, if commands and permissions exist
getent ahosts payment-api.shop.svc
dig payment-api.shop.svc A
dig payment-api.shop.svc AAAA
ip -4 route get 10.58.3.27
ip -6 route show
~~~

`dig` queries DNS directly and can differ from `getent` (NSS)/app resolvers. `ip route get` only reports kernel routing in the current netns, hiding cloud SDN routing, CNI eBPF, firewalls, or proxy interception. **A correct DNS response now does not refute a DNS failure during the incident** if endpoints/TTLs/routes changed afterward.

### 9.2. Record Actual Destination During the Incident Window

~~~text
Trace logical hostname/URI:
Client DNS resolver/cache and selected A/AAAA if known:
Selected IP and port per connection attempt:
Kubernetes Service VIP and endpoint IP:
Source netns, PodIP/node IP, egress route:
Proxy configuration and actual upstream peer:
IP family, TCP vs UDP transport:
Time window, TTL, change/audit events:
~~~

A CDN hostname has many IPs; two traces for the same FQDN may pick different targets. If only zone-b fails, inspect resolver answers and endpoint placement per zone instead of lumping everything under “DNS is fine.”

### 9.3. ICMP Echo Is No Substitute for HTTPS

Ping uses separate policies, return paths, and rate limits, and does not test TCP/8443, TLS SNI/mTLS, HTTP/2 flow control, gRPC deadlines, or backend transactions. “Ping OK” does not refute TCP connect/read failures, and “ping fail” does not prove TCP packet loss. Test using the exact **protocol, source identity, IP family, port, and path**.

## 10. TCP Packet Evidence: SYN, Retransmission, ACK, and RST

### 10.1. TCP Milestones to Correlate With Spans

- Client kernel sends **SYN for a new connection** (absent if reused);
- SYN-ACK reaches client and ACK completes establishment;
- TLS ClientHello/ServerHello for encrypted HTTP;
- Request data, ACK progression, and TCP retransmissions;
- Server response data, receive window, zero-window, or RTO;
- FIN/RST, who initiated it, and idle duration;
- Peer/proxy upstream tuple and NAT-translated tuple.

**A trace is a logical request; a packet capture describes transport over a connection.** Because HTTP/2 multiplexes streams on one TCP socket, socket-level loss cannot be attributed to a single trace without stream-level instrumentation.

### 10.2. `ss` Inside the Right Network Namespace

~~~bash
# Read-only, on an authorized node/Pod. Filter target when known.
ss -tani state syn-sent
ss -tani state established
ss -ti dst 10.58.3.27
ip -4 route get 10.58.3.27
~~~

- Prolonged `SYN-SENT` + retrans suggests TCP connect failure; inspect captures/routes.
- `ESTABLISHED` with rising RTO/retrans suggests loss/congestion/return-path issues, **without identifying the dropping hop**.
- `ESTABLISHED` with negligible retrans and slow backend spans points toward backend processing.
- Seeing no socket in the app may mean a sidecar holds the upstream connection or you inspected the wrong netns.
- Seeing no SYN in the trace window is normal when connections are reused.

### 10.3. Scoped, Layer-Appropriate TCP Capture

~~~bash
# Interface eth0 is illustrative; do not assume every Pod/VM uses this name
sudo tcpdump -ni eth0 -tttt -s 160 -c 180 \
  'host 10.58.3.27 and tcp port 8443'

# When suspecting RST, SYN, or ICMP PTB; adapt filter to environment
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  '(tcp[tcpflags] & (tcp-rst|tcp-syn) != 0) or icmp or icmp6'
~~~

Bound `-c`/snaplen/time and check pcap drop counters. When Service VIPs are DNATed, proxies use loopback/sidecars, sources are SNATed, or traffic uses IPv6 or QUIC UDP/443, the filter above may **miss the real flow**. `tcpdump -i any` can record duplicates across veth/lo/tunnels; host captures with GSO/TSO/GRO show super-packets larger than wire MTU.

### 10.4. Repeated SYNs With No SYN-ACK

~~~text
10:21:31.200  10.42.7.18:49312 -> 10.58.3.27:8443 SYN
10:21:32.224  10.42.7.18:49312 -> 10.58.3.27:8443 SYN retry
10:21:34.240  10.42.7.18:49312 -> 10.58.3.27:8443 SYN retry
client trace span ends: deadline exceeded
~~~

At the source, this is evidence that **a new TCP connect failed to complete**. If the server capture sees no SYN in the same window, packets may be dropped before the server; verify routes/CNI/ACL/NAT and capture coverage. If the server sees SYN and emits SYN-ACK while the client never receives it, suspect return routing/asymmetry/ACLs. If the client sees SYN-ACK and sends ACK, TCP connect succeeded; move on to TLS/HTTP.

### 10.5. TCP Succeeds Yet Response Is Slow

~~~text
Client TCP ESTABLISHED, request data ACKed
Backend server span starts promptly
Server waits SQL lock for 4.5 seconds
No meaningful TCP retransmission
Gateway deadline 5 s -> HTTP 504
~~~

Evidence favors **server-side wait** over packet loss. Still, an established TCP connection does not prove the HTTP response body reached the client; obtain request IDs and concurrent server/proxy logs.

## 11. TLS, HTTP/2, gRPC, and Streaming: Not All Evidence Lives in Pcaps

### 11.1. TLS Handshake Differs From TCP Connect and HTTP Read

A typical HTTPS flow:

~~~text
DNS -> new TCP handshake (or reuse)
    -> TLS ClientHello / ServerHello / certificate validation (if new)
    -> HTTP request headers/body
    -> HTTP response headers/body
~~~

A TLS `unknown_ca` alert or certificate name mismatch is a **trust/identity issue**, not TCP packet loss. If ClientHello goes out without receiving ServerHello/certificates, check both-sided captures, SNI, ALPN, MTU/PMTUD, proxies/WAFs, and TLS timeouts. Never use `curl -k` or disable hostname verification to mask the cause.

### 11.2. Encrypted Pcaps Normally Hide `traceparent`

W3C `traceparent` is an HTTP header (header field in HTTP/2), encrypted inside TLS/QUIC on the wire. Without keys, a pcap only reveals **TCP/UDP metadata, visible TLS handshake fields, and packet lengths/timings**, not HTTP status, stream IDs, or trace IDs directly.

Never export private keys to decrypt traffic arbitrarily; if deep inspection is authorized, enforce proper security and retention. App/sidecar/proxy traces and logs are the safer way to link request IDs to encrypted flows.

### 11.3. HTTP/2 Multiplexing Makes 5-Tuples Insufficient

~~~text
TCP 10.42.7.18:49312 -> 10.58.3.27:8443
   HTTP2 stream 3 : trace A, GET /healthz, success
   HTTP2 stream 5 : trace B, POST /pay, deadline
   HTTP2 stream 7 : trace C, GET /config, success
~~~

TCP retransmissions on the connection can impact multiple streams; determining whether stream B failed due to **backend processing, HTTP/2 flow control, or network** requires per-stream timings/windows/server spans and connection events. If a proxy terminates HTTP/2 upstream and opens another TCP socket, split request correlation into two legs.

### 11.4. gRPC Deadlines Do Not Prove Network Timeouts

`DEADLINE_EXCEEDED` can occur:
- Before the RPC hits the network due to wait-for-ready, resolver, or channel queueing;
- After sending, while the server/DB waits;
- On proxy timeout/cancellation;
- Under flow-control/backpressure;
- From TCP/QUIC packet loss or path MTU;
- During application CPU/GC pauses.

Record channel target, subchannel pick, stream creation, request/response bytes, server traces, proxy upstream timings, and deadlines. A reused gRPC channel can run for hours without emitting a single TCP SYN.

### 11.5. HTTP Success Codes Do Not Prove Full Body Delivery

A proxy may log status 200 once headers are sent, even if a 200 MB body later stalls or the client cancels; a server may log “request complete” before the client receives all bytes. Measure **response body bytes received, stream closure, TCP ACK progression, gRPC trailers/status, and client completion**. Trace spans may end at response headers depending on instrumentation, not when the body finishes draining.

### 11.6. QUIC/HTTP3 and UDP Require Different Observation Tools

When traffic uses **HTTP/3 over QUIC UDP/443**, do not look for TCP SYNs or TCP retransmissions and claim traffic bypassed the path. Inspect QUIC connection IDs (subject to rotation/migration), UDP 5-tuples, loss recovery/PMTU probing, NAT rebinding, and qlog if enabled and authorized. **Connection IDs can change and must not be treated as a single immutable identifier**; IPs/ports can migrate. Confirm the actual protocol via ALPN/browser/SDK telemetry rather than assuming from an `https://` URL.

## 12. Proxies, Load Balancers, NAT, and Mesh: One Trace Across Many Flows

### 12.1. Full Proxies Create Separate Connections

~~~mermaid
flowchart LR
    A["Java app<br/>client trace"] --> P["Envoy sidecar<br/>downstream socket"]
    P --> G["Ingress/LB<br/>upstream/downstream"]
    G --> B["Backend Pod<br/>server trace"]
    A -. "app network evidence" .-> C["Pod TCP pcap"]
    P -. "proxy metrics" .-> D["Proxy upstream connection IDs"]
    G -. "NAT/flow logs" .-> F["Translated 5-tuples"]
~~~

At an L7 proxy, requests and trace contexts are forwarded, yet **TCP source ports and sequence numbers change**. Never match outer TCP sequences across a proxy as the same connection. Bridge via **request ID/trace ID + proxy downstream→upstream mapping, target host, timestamps, and retries**.

### 12.2. NAT Changes Source IP/Port Without Creating Trace Spans

~~~text
Before node SNAT:
  10.42.7.18:49312 -> 10.58.3.27:8443 TCP

After node SNAT in a hypothetical setup:
  10.30.0.12:52114 -> 10.58.3.27:8443 TCP

After public SNAT (if traversing cloud NAT):
  198.51.100.12:40107 -> 203.0.113.40:8443 TCP
~~~

This **illustrates multi-layer SNAT**, not a claim that all Pod-to-Pod flows traverse public NAT. Intra-cluster traffic may use only CNI DNAT/masquerade or direct routing. Check source sockets/conntrack, cloud flow logs, and remote observed sources to verify the **actual path**. NAT mappings have TTLs and port reuse; identical 5-tuples later in time can belong to **different connections**.

### 12.3. Proxy Request Logs Must Capture Both Sides

A useful log includes:

~~~text
UTC timestamp:
downstream remote/local address:
request-id / traceparent if allowed:
method, path template, host/:authority, protocol:
selected upstream cluster and host:
upstream local/remote address and connection ID:
attempt count / retry reason:
downstream response code:
upstream response code, connect time, request duration:
response bytes sent and reset flags:
~~~

Not every Envoy/nginx/HAProxy setup exposes all fields; check the **actual log format**. Access logs written only at request completion may omit in-flight or pre-L7 dropped operations. **Never enable full headers/bodies** or dump `traceparent` into public logs without a data review.

### 12.4. “No Healthy Upstream” Differs From “Lost TCP SYN”

If a proxy returns an immediate 503 with “no healthy upstream” / empty endpoint cluster, the Java client receives HTTP 503 **without ever opening a TCP connect to a backend** for that request. The client span fails while no server span exists. Inspect proxy routes/clusters/endpoints and load-balancing configs; running `tcpdump` looking for SYNs at the server and blaming a firewall drop is wrong.

### 12.5. Reused Upstream Connections and Retries

A proxy can retry an HTTP request to a different upstream without changing the downstream TCP socket. The trace may show one client span despite 2–3 upstream attempts. If backend 1 returns 503 and backend 2 finishes with 200, the client sees 200; diagnosing intermittent backend errors requires **per-attempt proxy logs** rather than taking the final client outcome as representative of all hops.

## 13. Kubernetes/CNI: Choosing the Right Capture Point for a Failing Request

### 13.1. Distinguish Pod IP, Service VIP, Node, and Endpoint

~~~bash
# Read-only, requires correct kube context/namespace
kubectl config current-context
kubectl get pod -n shop checkout-7d9f -o wide --show-labels
kubectl get pod -n shop payment-5c4a -o wide --show-labels
kubectl get service -n shop payment-api -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payment-api -o wide
~~~

A Service can have multiple EndpointSlices, ports, and readiness/terminating states; a proxy might route to a subset. `kubectl get` is a **current** snapshot, not the endpoint selection from a trace 20 minutes ago if a rollout occurred. Pull rollout/audit timestamps from authorized sources.

### 13.2. CNI eBPF, NetworkPolicy, and Service Mesh

Kubernetes NetworkPolicies/CNI can drop L3/L4 traffic before an L7 sidecar/waypoint can log it. A proxy pod may exist while a **specific flow is not intercepted** due to protocol/port/exclusions/ambient enrollment. In a service mesh, trace source outbound, node tunnel, L7 waypoint, and destination inbound **hop by hop**.

A CNI flow verdict of **DENY** is evidence of policy enforcement at that hook. Missing proxy access logs could mean pre-proxy drops or disabled/sampled logging; **never treat absent L7 logs as absolute proof**. Check effective policies, CNI flow logs, proxy downstream receipts, and backend server traces.

### 13.3. Debug Containers Can Change Source Identity

If an app container lacks `ss`/`tcpdump`, use an approved ephemeral/debug container or process/host telemetry per policy. However, a **different diagnostic Pod** has a different source IP, service account, NetworkPolicy/mesh identity, DNS, and route; a successful test from a debug Pod does not prove the original source is healthy. Document all context differences.

### 13.4. Isolate by Flow Verdict Instead of Jumping to Policy Edits

~~~text
Trace client: payment span fails, no server span
Pod app socket: SYN to Service VIP
CNI: source workload identity -> destination endpoint:8443, DROPPED
Proxy upstream: no record for request
Server pcap: no SYN
~~~

When all fields align on request, time, and identity, a **CNI/NetworkPolicy drop** is strongly supported over HTTP/2 server latency. Still verify CNI verdict semantics, hook ordering, alternate routes/flows, and log coverage before applying narrow approved rule fixes.

## 14. Flow Logs, Firewall Counters, and NAT: Hop Evidence, Not App Success

### 14.1. Flow Log `ACCEPT` Does Not Prove HTTP 200

Cloud VPC/VNet flow logs, firewall flow records, and CNI eBPF telemetry typically record **flow direction, source/dest, protocol/ports, action, and time window**. Yet they can aggregate/sample over intervals, have gaps, and omit payloads and request IDs.

| Flow Log Entry | Valid Conclusion | Invalid Conclusion |
| --- | --- | --- |
| `ACCEPT` at source ENI | Flow was not rejected by that policy at the logging point | Remote server received SYN or HTTP |
| `DENY/REJECT` at CNI hook | Policy blocked flow by identity/tuple at hook | Application definitely emitted a server span |
| NAT connection/mapping record | Translated tuple or state existed per product semantics | TCP/HTTP request completed |
| No record at NAT gateway | Traffic may have bypassed or log was missed | Gateway definitely dropped it |
| SYN at backend ingress | Packet reached capture point | Handler received / trace context propagated |
| HTTP 504 at gateway | Gateway returned timeout response | Definite underlay packet loss |
| TCP RST from gateway address | RST observed from that source at capture point | Gateway logic originated it without checking NAT/proxy |

An `ACCEPT` at the source can coexist with downstream NAT port allocation failures. A `DENY` at CNI stops SYNs from reaching proxies/backends, leaving server traces absent **as designed by policy**.

### 14.2. Map Original and Translated Tuples

Example hybrid network with outbound SNAT:

~~~text
Original, at Pod before SNAT:
  10.42.7.18:50214 -> 203.0.113.40:443 TCP

At node after SNAT:
  10.30.0.12:58022 -> 203.0.113.40:443 TCP

At remote after public NAT:
  198.51.100.12:41005 -> 203.0.113.40:443 TCP
~~~

These three tuples **correspond to the same flow only if mapping state/connection IDs/timings confirm it**. One public IP can serve thousands of Pods; do not link trace A to translated port 41005 merely from nearby request times. With NAT port reuse, verify connection lifetimes and protocols/destinations to prevent false matches.

### 14.3. Timestamp Aggregation and Rate Deltas

~~~text
App errors:
  10:21:30.100–10:21:31.100 (1-second buckets)
VPC flow logs:
  10:21:00–10:22:00 (aggregated 60-second interval)
Firewall counters:
  sampled at 10:20 and 10:25
Trace:
  10:21:31.100–10:21:35.920
~~~

Never compare buckets as if they shared resolution. For cumulative counter \(C(t)\), take the delta across the window:

\[
\Delta C=C(t_2)-C(t_1)
\]

If a counter resets/restarts or overflows, a negative delta does not mean “negative drops”; audit counter state. Cloud log timestamps can be **flow start/end/aggregation interval/ingest time**, distinct from packet capture time. Check exact schemas before correlating.

### 14.4. A NAT/Firewall Without a Trace Span Is Still a Hop

A NAT gateway typically neither propagates `traceparent` nor emits application spans. A trace may span logically across NAT at HTTP while **the trace tree omits the NAT device**. Observe that hop via resource IDs, routes, original/translated tuples, allocation/drop counters, and flow logs.

## 15. Trace-First Playbook for a Multi-Layer Incident

~~~mermaid
flowchart TD
    A["Alert: error/latency rate increases"] --> B["Fix scope and denominator"]
    B --> C["Pick failing trace and matched success control"]
    C --> D["Inspect critical path, stage events, retries, missing spans"]
    D --> E["Map exact Pod UID, source/target and time"]
    E --> F["Determine real path: DNS, VIP, proxy, CNI, NAT"]
    F --> G{"Did caller obtain a socket/connection?"}
    G -->|Unknown| H["Client pool/connection events and thread stack"]
    G -->|Yes or no, measured| I["Targeted socket/CNI/proxy flow evidence"]
    H --> I
    I --> J{"SYN/TLS/HTTP data reached next boundary?"}
    J -->|No| K["Capture upstream/downstream, policy, route, PTB"]
    J -->|Yes| L["Backend request and processing/response bytes"]
    K --> M["Hypotheses with falsification tests"]
    L --> M
    M --> N["Approved minimal change and same-path retest"]
~~~

### Step 1 — Quantify Symptoms and Blast Radius

Record status/errors, eligible request counts, p50/p95/p99, route, zone, version, source IP/Pod UID, user-visible symptoms, time window, and recent changes. If 5% of `payment-api` calls fail in zone-b vs 0.1% in zone-a, start with **one failing zone-b source** and one matching zone-a control—never capture the entire cluster.

### Step 2 — Pick Failing Traces and Controlled Comparisons

Pick at least one error trace (504/`DEADLINE_EXCEEDED`/connect timeout) and one success control matching method/route/payload, source service/version, target IP/protocol, and comparable load. Avoid comparing a failed 20 MB upload against a successful 1 KB `/healthz`.

### Step 3 — Map the Critical Path Inside the Trace

Inspect root spans, child spans/links, parallel branches, stage events, retries, cancellations, pool wait, DNS/connect/TLS, and first response bytes. If a span runs 4.8 s with no network sub-events, label it **“unknown inside client span”**, never TCP RTT.

### Step 4 — Identify Exact Instance/Process and Remote Endpoint

From trace resource attributes, logs, and Kubernetes/cloud metadata, determine **source Pod UID/node/container**, connection reuse, client library, logical hostname, actual resolved IP, target port, proxy/sidecar/ingress path, backend Pod UID, and per-direction routes. One Service name has many endpoints; pin the failing trace's exact instance.

### Step 5 — Verify Propagation and Coverage

Verify tracecontext forwarding across hops, sampling policies, exporter queues/drop counts, and server logging. A missing child span may be due to **sampling**, not an undelivered request. Where coverage lacks, rely on authorized proxy access logs/flow metrics/captures rather than declaring packet loss.

### Step 6 — Gather Application and Proxy Logs in the Same Window

Join by trace ID/request ID across source app errors, pool acquisition timings, connect/read timeouts, Envoy/nginx upstream clusters/hosts, retries, and backend request logs. For gateway HTTP 503/504, inspect **upstream failure reason** and response send time rather than treating status alone as a network verdict.

### Step 7 — Inspect Sockets/Tunnels at the Exact Location

Use `ss`, route/NAT/CNI telemetry, and local/destination 5-tuples; if connect fails, look for `SYN-SENT`, `SYN-ACK`/`RST`; if read fails, look for request data ACKs, response bytes, retrans, and windows. With reused HTTP/2/gRPC, check stream/channel IDs and **do not expect SYNs in the trace window**.

### Step 8 — Capture at the Minimal Two Boundaries Needed to Discriminate

Pick **source** and **next boundary** (e.g., proxy upstream or server ingress); if packets vanish between them, add CNI/firewall/NAT flow logs. Narrow BPF filters by protocol/port/destination, cap time/size, check clocks/capture drops, and retain outer/inner tuples. **Never capture all production traffic just to hunt one request.**

### Step 9 — Formulate Hypotheses With Falsification Tests

Example:

~~~text
H1: CNI egress policy drops payment-api TCP/8443 in zone-b.
Predicted:
  source Pod sends SYN
  CNI deny verdict matches source UID/dest/port/time
  backend ingress no SYN despite adequate capture coverage
  source in zone-a with allowed policy succeeds
Falsify:
  failing flow reaches backend TCP ingress and gets SYN-ACK;
  or CNI action verified ACCEPT and drops are elsewhere.

H2: Payment backend SQL lock causes gateway 504.
Predicted:
  TCP/TLS established, request reaches server handler
  server trace/log shows SQL lock wait ~4.5 s
  no relevant TCP retransmission spike
  gateway times out after configured deadline
Falsify:
  backend never receives request with verified coverage;
  or source SYN is dropped before backend in failing flow.
~~~

Avoid invasive tests; **read logs and captures first**, changing configs only per incident/change policy.

### Step 10 — Lock the Boundary and Report Conclusions With Confidence Levels

Report **last confirmed successful boundary**, **first failing/unknown boundary**, causal evidence, and alternative hypotheses. If traces are sampled and backend logs missing, confidence may be LIKELY, not VERIFIED. If captures on both sides show the server sent a packet the client missed under verified clocks/tuples, loss between capture points is strongly supported.

### Step 11 — Choose Narrow Remediation With Rollback

Modify CNI policies, proxy timeouts, routes, server queries, pool concurrency, or NIC/MTU/PMTUD only once isolated. Define owner/approval, change object, canary source/zone, expected effect, abort thresholds, rollback, and shared-infrastructure impact.

### Step 12 — Re-Measure the Same Request Class and Coverage

Compare before/after for identical source identity/zone, route, destination IP/protocol, payload, load, and sample count. Monitor user error rates, request latency, proxy upstream/connect errors, TCP retrans/packet drops, backend duration, and collector sampling. One `curl` HTTP 200 after a restart is not an RCA for intermittent traffic.

## 16. Querying Failing Traces and Metadata: Conditional Query Patterns

### 16.1. Conceptual Pseudo-Query in Tracing Systems

Each backend (Jaeger, Tempo/Grafana, OpenSearch, vendor APM) has **different query languages and capabilities**. Never copy pseudo-queries as universal syntax:

~~~text
Conceptual search filter:
  service.name = checkout-api
  span.kind = CLIENT
  http.route = POST /checkout
  error/status = error or http.response.status_code >= 500
  timestamp within 10:14:30–10:29:30 UTC
  resource.zone = zone-b

Sort / sample:
  high latency errors and normal success controls
  preserve trace ID, span ID, timestamps, Pod UID, destination
~~~

In OpenTelemetry semantic conventions, HTTP attributes and status semantics vary by **instrumentation/schema version**; `http.route` is a server-span route template in many SDKs and may be absent on client spans. `http.response.status_code` reflects newer conventions, whereas older systems use `http.status_code`. Inspect a real trace to verify attribute names before writing filters.

### 16.2. Metric Exemplars Help Pick Traces Without Guaranteeing Full Coverage

A latency histogram with exemplars can link to a p99 observation trace, making it easy to jump from a **metric spike** to a **concrete request**. However:
- Exemplars do not guarantee the sampled trace still exists in backend retention;
- Tail sampling may favor errors, introducing selection bias;
- An exemplar represents one measurement in a bucket, not “the single trace causing the spike”;
- Trace exemplars must never serve as SLO denominators.

### 16.3. SQL/Pseudocode to Join Logs by Trace ID

~~~sql
-- Pseudocode: adapt field names to actual log storage/schema
SELECT
    ts_utc,
    service_name,
    instance_id,
    trace_id,
    span_id,
    request_id,
    peer_ip,
    peer_port,
    error_class,
    message
FROM app_logs
WHERE trace_id = '4bf92f3577b34da6a3ce929d0e0e4736'
  AND ts_utc >= '2026-12-08T10:21:30Z'
  AND ts_utc <  '2026-12-08T10:21:37Z'
ORDER BY ts_utc;
~~~

This query is **illustrative** and does not assume an `app_logs` table or those exact columns exist. **Never log raw HTTP headers, tokens, or SQL parameters** just to aid correlation.

### 16.4. When Traces Lack Peer IPs: Where Should Apps Instrument?

Events can be added to **connection acquired / new connect** in client SDKs, attaching actual remote address/connection ID, client pool name, and route key to the span/request context where supported and safe for cardinality/privacy. OkHttp provides `EventListener`, Reactor Netty provides connection/pool metrics, and Java HTTP clients/gRPC have their own hooks; there is no single universal hook across runtimes. When proxies run separate upstream TLS, use **matching proxy access logs** rather than reading an app socket peer and assuming it is the backend.

## 17. Choosing Verification Methods Across Three Suspect Categories

### 17.1. When Suspecting **DNS/Route/Connect**

~~~text
Trace: client span timeout, no server span
Evidence desired:
  app resolver selected actual IP? source route?
  client pool wait or TCP connect?
  SYN and SYN-ACK at source and destination?
  CNI/firewall verdict or cloud flow record?
  proxy upstream connect error?
Next test:
  same Pod identity, same dest IP:port, bounded TCP attempt
~~~

If the caller never acquired a connection from an HTTP/JDBC pool, seeing no TCP SYN for that request **is not a route drop**. First prove the caller entered the connect phase.

### 17.2. When Suspecting **TLS/Proxy/MTU**

~~~text
Trace: client span lasts, server span missing
Source TCP: SYN handshake completes
TLS: ClientHello seen, ServerHello/alert missing or fragmented
Proxy: handshake error, SNI or certificate mismatch?
Path: ICMP PTB/Fragmentation Needed, retransmissions?
Next test:
  verify TLS chain/SNI/ALPN and packet-size dependent failure
~~~

An explicit TLS certificate validation failure differs from a silent MTU black hole; if a certificate validation error is clear, do not tweak MSS/routes to fix trust. If only large TLS flights fail, capture **both sides** and check ICMP PTB; never disable TLS.

### 17.3. When Suspecting **HTTP/Server/Read/Queue**

~~~text
Trace: client payment span ~5 s, timeout
TCP: connection ESTABLISHED; request bytes ACKed
Server: request ID found, processing starts
Backend: SQL lock/CPU/proxy queue ~4.7 s
Network: no significant retransmission or reset
Next test:
  compare server wait timeline with proxy/client deadline
~~~

Evidence supports backend processing; fix SQL/transactions/queues/backpressure rather than raising firewall limits. If the server sends response data while the client fails to ACK with heavy retransmissions, pivot to the **return path** instead of focusing only on backend queues.

### 17.4. Evidence and Insufficiency Matrix

| Hypothesis | Supporting Evidence | Insufficient Alone | Falsification Test |
| --- | --- | --- | --- |
| Wrong DNS lookup | Actual client resolver returns wrong IP, trace target mismatch | `dig` from another machine | Actual client picks right IP and succeeds on same path |
| TCP SYN blocked | Source SYN, CNI DENY, or server no-receive with coverage | Missing server span | Backend receives SYN/SYN-ACK cleanly |
| Broken TCP return path | Backend emits SYN-ACK/data, client never receives | Single-sided capture | Paired captures confirm client receives cleanly |
| TLS trust failure | TLS alert/cert verify error, SNI mismatch | Slow client span | Valid handshake completes and HTTP starts |
| Proxy upstream route fault | Proxy 503/no healthy upstream, empty cluster | Client HTTP 503 | Proxy sends to healthy endpoint and server handles it |
| Backend SQL lock | Server trace/query wait and healthy TCP | Long span duration | Server never received request or query ran fast |
| NAT/conntrack exhaustion | Flow allocation failures/`insert_failed` matching time/tuple | Single aggregate drop counter | Failed request had healthy NAT mapping and response |
| Sampling dropped server span | Collector drops/propagation/log mismatch | Missing server span | Verified full trace coverage and packets never reached server |

Falsification requires data for the **same source/destination/time** with adequate coverage. Missing telemetry should be recorded as UNKNOWN; never turn “unobserved” into “did not happen.”

## 18. Ten Trace-First Diagnostic Cases With Counter-Evidence

### Case A — No Server Span, Yet the Request Reached the Server

**Symptom:** Client HTTP 500 trace shows only an 850 ms outbound `payment-api` span; no server span appears. On-call concludes a network/firewall blocked the request before the backend.

**Evidence:** Server access log contains `request_id=req-717` with HTTP 500 from a validation bug. Server trace instrumentation runs 1% sampling while client error spans are tail-sampled at 100%; proxy downstream/upstream logs confirm delivery in the same UTC window. The server omitted the span due to sampling/collector drops.

**Conclusion:** **Missing server span is a coverage issue**, not packet-loss evidence. Classify as application 500 and tracing completeness; fix validation logic with owner and review sampling/propagation consistency. **Falsify network drop** using backend request logs/captures matching request ID/connection mapping.

### Case B — CNI NetworkPolicy Blocks SYN After Rollout in One Namespace

**Symptom:** `POST /checkout` fails only on new Pods in namespace `shop-v2`; client spans hit `connect timeout` with no server span.

**Evidence:** Failing trace maps to source Pod UID and IP `10.42.7.18`; DNS selected `10.58.3.27:8443`, app socket stuck in `SYN-SENT`. CNI flow verdict on source node logs **DENY** matching workload identity, dest PodIP:8443/TCP, and timestamp; server ingress capture shows zero SYNs while source capture shows SYN attempts. Older Pods in namespace `shop` have an allow policy and succeeding control traces.

**Conclusion:** Strong evidence of an **L3/L4 policy drop** at the CNI hook; apply approved rule fix by source identity/destination/port instead of raising HTTP read timeouts. **Avoid:** attributing the trace to a CNI verdict belonging to a different flow sharing the IP/window.

### Case C — Stale DNS Cache Selects a Retired Endpoint

**Symptom:** Most requests succeed, yet one JVM instance suffers connect timeouts to backend after a rolling deploy. Failing traces share the same target hostname as healthy instances.

**Evidence:** JVM/client socket events show selected IP **`10.58.3.19`**, which no longer exists in the current EndpointSlice; service discovery/DNS TTL/cache behavior was stale. Source SYN to `10.58.3.19:8443` gets no SYN-ACK; healthy instances pick `10.58.3.27`. Shell `dig` from a laptop returns the new IP but does not refute the JVM's stale cache.

**Conclusion:** Classify as **stale resolution/discovery or stale connection target** (verify JVM resolver/service discovery) rather than cluster-wide routing failure. Inspect app-specific DNS caching, TTL, endpoint updates, and connection reuse; canary lifecycle fixes per approval. **Falsify:** if the failing JVM flow actually picked the new IP, inspect routes/policies/backends instead.

### Case D — Return Path Drops SYN-ACK, Not Server “Unresponsive”

**Symptom:** Client span reports TCP connect timeout; backend server creates no HTTP span.

**Evidence:** Source pcap shows SYN retransmissions. Server ingress pcap sees SYN on the matching candidate tuple and server kernel emits SYN-ACK, yet source never receives SYN-ACK. Cloud stateless ACL/route logs on the return path show DENY/misrouted next hop after a subnet route change; both capture points have verified clocks and clear path mapping.

**Conclusion:** Fault lies on the **SYN-ACK return path**, not “backend failing to process HTTP” since HTTP never started. Fix the reverse route/ACL with approval; do not enlarge application pools. **Limitation:** if NAT/proxies alter tuples, mapping state is required; never join solely by nearby sequences/timestamps.

### Case E — TLS SNI/Certificate Mismatch Mistaken for Network Outage

**Symptom:** Java `payment` client throws `SSLHandshakeException`; client trace fails yet TCP connect duration is tiny. Engineer proposes opening port 443 in the firewall.

**Evidence:** Source capture shows TCP handshake completing followed by a TLS alert; client logs cite certificate name mismatch, sending SNI `api-old.example.test` while the endpoint presents a certificate for `api-new.example.test`. Server logs confirm virtual-host selection matching SNI; no TCP retrans spike.

**Conclusion:** **TLS name/trust misconfiguration**, not TCP blocking. Fix endpoint/SNI/certificate mapping with security approval; **never disable hostname verification**. **Falsify:** if TLS handshake verified and the app request was sent, investigate the HTTP layer instead.

### Case F — One Failing HTTP/2 Stream on a Shared Connection With Succeeding Streams

**Symptom:** One gRPC `GetBalance` trace returns `DEADLINE_EXCEEDED` after 3 s, while concurrent `GetConfig` and `CheckHealth` traces succeed.

**Evidence:** All three streams share TCP/TLS connection `10.42.7.18:50214→10.58.3.27:8443` with no new SYN. TCP retrans is low. Server trace for `GetBalance` shows it received the request and waited 4 s on a DB lock, while the other two handlers finished in 30 ms. Proxy stream timings show no connection-level packet loss.

**Conclusion:** **Per-stream RPC/server-processing timeout**, not a TCP connect outage. Inspect DB locks/queries and gRPC deadlines; do not add SNAT ports or blindly multiply HTTP/2 connections. **Falsify:** if all streams stalled together with a TCP RTO spike, examine connection-level network issues.

### Case G — Retry Storm Escalates NAT/Conntrack Pressure While Final Span Hides Attempts

**Symptom:** `payment-api` error rate spikes during downstream SaaS instability; overall client trace shows only one HTTP 504 after 5 s. Proxy logs show three upstream attempts.

**Evidence:** Attempts #1–#3 open multiple TCP flows to `203.0.113.40:443`. Node conntrack insertion failures and cloud NAT allocation errors climb alongside new connection attempts/s. Some requests reaching remote return HTTP 429, others never finish TCP. Client retry policy lacks jitter, synchronizing Pod attempts.

**Conclusion:** **Concurrent bottlenecks**: SaaS throttling + NAT/conntrack pressure causing amplification. Investigate per-attempt behavior and first-failure resources; never rely on a single final trace span to blame remote 504 alone. Mitigate via controlled retry budgets/backoff/concurrency and NAT/conntrack sizing once quota limits are verified.

### Case H — HTTP 200 Headers Delivered, Streaming Body Cut Off

**Symptom:** Client downloads 500 MB via API; server trace span shows OK and gateway access log shows HTTP 200, yet client reports truncated body/timeout.

**Evidence:** Server emitted response headers and body chunks; gateway forwarded 200, client received 120 MB before TCP receive-window/cancellation events. An upstream proxy reset the stream on body idle timeout alongside a large client read gap; one-sided packet capture shows RST with unverified origin. Backend span closed upon enqueuing body without waiting for full client consumption.

**Conclusion:** **Stream completion / response body path** must be diagnosed separately; HTTP 200 and OK server spans do not prove the client received the full body. Check proxy per-stream resets/timeouts, bytes received, two-sided TCP captures, and reader backpressure. Do not touch DNS when most of the body already transferred.

### Case I — PMTUD Black Hole Only on VPN Path for Large Payloads

**Symptom:** `POST /upload` traces fail from on-prem over IPsec, while small requests to the same host return 200. Staff see missing server spans and say “firewall blocked the route.”

**Evidence:** TCP handshake, TLS ClientHello, and small HTTP headers succeed; large data segments retransmit repeatedly. Outer ESP/NAT-T packets exceed underlay PMTU; ICMPv4 Fragmentation Needed/PTB is dropped at a gateway firewall. Remote ingress never sees large data packets; MTU-size threshold reproduces on that exact tunnel/direction.

**Conclusion:** **PMTUD black hole** evidenced by payload-size and boundary behavior, not no-route or server refusal. Fix PTB allowance or inner MTU/MSS on the exact tunnel with approval, checking relevant TCP/UDP/IPv6 paths and large transfers before/after.

### Case J — Clock Skew Makes Backend Appear to Process Before Client Sends

**Symptom:** Client span starts at 10:21:31.100 UTC, backend server span starts at 10:21:30.990 UTC; dashboard suggests “negative network latency.” On-call suspects mismatched trace IDs.

**Evidence:** `chronyc tracking` on backend shows wall-clock offset ~−150 ms relative to trusted reference during that window; request IDs/HTTP headers and proxy connection maps match, and capture ordering confirms the server received after the client sent. Per-process server handler duration is 75 ms and network RTT is a few ms; only cross-host wall-clock ordering inverted.

**Conclusion:** **Clock skew / telemetry timestamp mismatch**, not packets traveling backward in time. Fix time sync via owner, record offset/uncertainty, and never use cross-host start-time deltas as network delay. **Falsify:** if trace IDs/connection IDs truly mismatch, investigate propagation bugs instead of blaming clocks.

### 18.1. General Takeaway From the Ten Cases

Cases A–J span instrumentation/sampling, DNS, CNI/ACLs, reverse routing, TLS, gRPC/HTTP2, NAT/conntrack, streaming, VPN PMTU, and clock skew. **Traces select the request and rank hypotheses**; root cause is proven only when independent data from logs, flows, captures, and servers align on exact source, time, tuple, and attempt.

## 19. Ten Practice Exercises With Worked Solutions

### Exercise 1 — Distinguishing True Error Rate From Sampled Trace Error Rate

**Prompt:** One hour sees **200,000 HTTP requests**, including **1,000 failing requests**. Tracing retains **100% of error traces** and **2% of success traces**. Someone reports “trace error rate is nearly 20%” and demands a full site rollback. Compute the true error rate and the error fraction among stored traces (assuming exact sampling as stated and full retention).

**Solution:**

\[
\mathrm{ErrorRate}_{\mathrm{requests}}=\frac{1000}{200000}=0.5\%
\]

Success requests = 199,000; sampled successes ≈ \(199000\times0.02=3980\). Stored traces total ~1,000 errors + 3,980 successes = 4,980. Hence:

\[
\mathrm{ErrorFraction}_{\mathrm{stored\ traces}}\approx
\frac{1000}{4980}=20.08\%
\]

True error rate is **0.5%**, not 20.08%. **Use traces to see how errors happen; use metrics/request counters to measure error rates.** If sampling also depends on zone/route or export drops, a dedicated model is needed.

### Exercise 2 — Selecting an Equivalent Control Trace

**Prompt:** Failures occur on 20 MB `POST /upload` from Pod `edge-7` in zone-b over HTTPS/HTTP2 via VPN. Three control candidates exist:
- A: 1 KB `GET /healthz` from a zone-a laptop;
- B: 20 MB `POST /upload` from `edge-8` in zone-b, same backend IP/protocol within the same minute;
- C: 20 MB `POST /upload` from zone-a using a different proxy.

**Answer:** **B is best**, matching source zone, backend/protocol/payload, and time. C helps check **zone/path differences**, though the proxy difference must be noted; A does not represent large transfers. To compare zone A vs B, use C as a **single-variable-changed control**, never conflated with B.

### Exercise 3 — Picking a Capture Window Under Clock Skew

**Prompt:** Client span runs 10:00:00.200 to 10:00:04.800 UTC. Source uncertainty is ±80 ms, backend ±150 ms. To capture packets for a request across both hosts, is 10:00:00.200–10:00:04.800 sufficient?

**Answer:** **Not reliably.** Cross-host wall-clock stamps cannot align tightly given 230 ms worst-case combined skew. Pick a wider window—e.g., **09:59:59.5–10:00:05.5 UTC**—subject to buffers/clock sources, preserving request ID and actual connection tuple. If the socket was reused earlier, no SYN will appear in the window; use connection IDs to map data to the request. Results still cannot yield millisecond-exact one-way network latency.

### Exercise 4 — Does a Trace ID Map to a Single TCP Socket?

~~~text
trace A -> payment HTTP2 stream 3
trace B -> payment HTTP2 stream 5
trace C -> payment HTTP2 stream 7
All share 10.42.7.18:49312 -> 10.58.3.27:8443 TCP
~~~

**Answer:** No. **One TCP 5-tuple can carry many HTTP/2 streams/traces**; TCP packet sequences alone do not identify which stream is failing. You need HTTP/2 stream metrics, server traces, and proxy per-request logs. When trace A fails, never attribute a nearby TCP retransmission solely to A without stream/connection correlation.

### Exercise 5 — NAT Changes Ports; Correlate by Stage

~~~text
P1 client: 10.42.7.18:49312 -> 203.0.113.40:443
P2 node:   10.30.0.12:58022 -> 203.0.113.40:443
P3 remote: 198.51.100.12:41005 -> 203.0.113.40:443
~~~

**Question:** Are these definitely the same TCP flow? At remote, which IP should you filter?

**Answer:** They could be **three views of one flow across two SNAT layers**, yet time/hostname alone is inconclusive without conntrack/NAT mappings or correlated connection IDs/timings/TCP signatures. Remote sees **public source `198.51.100.12:41005`**, not the private Pod IP. When a gateway shares one IP across many Pods, public IP alone cannot deduce the source request ID.

### Exercise 6 — SYN Reaches Backend, Yet Client Hits Connect Timeout

**Prompt:** Client pcap shows SYN retries; backend pcap records SYN and emits SYN-ACK; client pcap sees no SYN-ACK. Backend has no HTTP span. What should you inspect next?

**Answer:** The **reverse TCP path** is the top suspect: asymmetric routing, stateless return ACLs, NAT mappings, firewall state, or capture mismatch. Because the handshake never finished, an absent backend HTTP span is expected; do not blame backend processing when the server handler never ran. Verify **exact post-NAT tuples**, clocks/capture quality, and flow direction; traces do not pinpoint which router dropped packets.

### Exercise 7 — Missing Server Span Despite Request in Server Logs

**Prompt:** Client trace times out with no server span. Server access log has the same request ID as the client returning HTTP 503; tail collector reports dropped spans and server instrumentation samples at 1%.

**Answer:** Never conclude the request missed the server. A matching request ID in the server log **confirms L7 arrival** if correlation is reliable; missing server spans are explained by instrumentation/sampling. Investigate the **HTTP 503 root cause** and tracing completeness; pcaps can supplement, though wide captures are unwarranted just because a span was missing.

### Exercise 8 — HTTP 200 Yet Incomplete Body Delivery

~~~text
Server trace: status OK, duration 200 ms
Proxy: HTTP 200, 100 MiB response started
Client: received 14 MiB then read timeout at t=12 s
TCP: connection reused, ACK progress stops after t=5 s
~~~

**Answer:** Investigate the **response body path/read/stall**, not DNS or a fresh TCP connect. Inspect proxy upstream/downstream byte counts, stream reset flags, client body consumption/backpressure, bidirectional TCP windows/retransmissions, and server body generation. HTTP status 200 headers only show the response started/succeeded per log semantics, **not that the full body was received**.

### Exercise 9 — Estimating Impact From Sampled Error Traces

Zone-b saw 50,000 eligible requests in 5 minutes and 1,500 HTTP 504s. Trace retention uses uniform 2% head sampling for zone-b. On-call finds **29 traces with 504**. Questions: Can you say the error rate is 29/1,000 = 2.9% out of 1,000 sampled traces? Do those 29 traces guarantee covering all root causes?

**Answer:** Per request metrics, error rate is \(1500/50000=3.0\%\). \(29/1000=2.9\%\) is a **sample estimate**, close to 3% by chance, and cannot replace the true metric denominator; sampling/exemplars/collector drops can skew samples. **29 traces do not guarantee covering all failure modes**: stratify by source/zone/backend IP, HTTP status, retries, and protocol. If head sampling is not truly uniform, trace fractions cannot directly estimate rates.

### Exercise 10 — Building a Trace-to-Evidence Playbook for HTTP 504

**Prompt:** In a K8s cluster, 2% of `POST /checkout` return 504, mostly in zone-b. Failing traces show a 4.8 s client `payment-api` span with zero DNS/connect/TLS child events; backend server spans are absent in most failures. The app uses HTTP/2, service mesh sidecars, eBPF CNI, and cloud NAT for Internet egress. Design measurement steps without altering production.

**Guided solution:**

1. Record UTC incident window, eligible request/error counts, and route/version/zone.
2. Pick 2–3 failing zone-b traces and matched success controls (same method/payload/source version/protocol/backend).
3. Inspect span critical path, retries, request IDs, and status; **never call 4.8 s “TCP latency.”**
4. Check sampling/collector drops, server instrumentation, and `traceparent` propagation.
5. Collect Pod UID, node, app source identity, logical hostname, and actual selected IP.
6. Inspect Service VIP, EndpointSlices, CNI redirects, and sidecar downstream/upstream clusters/hosts.
7. Check app HTTP client pool / HTTP/2 channel reuse and request/stream-level timings.
8. Cross-check proxy access logs with trace/request IDs, upstream attempts, and HTTP statuses.
9. Run `ss` in the exact netns for `SYN-SENT`/`ESTABLISHED`/retrans; check whether a **new socket** opened for the request.
10. If connect is suspect, run bounded pcaps at source and backend/next hop; map pre/post-NAT tuples and CNI verdicts.
11. If read is suspect, check backend request IDs/DB wait/proxy queues/body bytes and TCP ACKs/retrans.
12. If external SaaS traverses NAT, read NAT gateway allocation/drop metrics—never assume public NAT applies to Pod-to-Pod traffic.
13. Formulate at least H1 (policy/connect drop) and H2 (backend response delay) with falsification tests for each.
14. Document data gaps (sampling, missing logs, clock offsets) and confidence levels.
15. Propose narrow changes only with owner/approval/canary/rollback, re-measuring on identical source/path/protocol/load.

**Failing approach:** “No server span so firewall blocked it; open all outbound, raise timeouts, restart pods.” That lacks flow/path evidence and can destroy RCA evidence.

## 20. Read-Only Observation Commands to Follow a Trace to the Exact Flow

### 20.1. Kubernetes Context and Workload Source

~~~bash
# Read-only; substitute cluster and workload names under inspection
kubectl config current-context
kubectl get pod -n shop checkout-7d9f -o wide --show-labels
kubectl get pod -n shop checkout-7d9f \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.spec.serviceAccountName}{"\n"}'
kubectl get service -n shop payment-api -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payment-api -o wide
~~~

**Remember:** `kubectl config current-context` confirms which cluster you are querying; Pod UID must match the **time of the request** if rollouts occurred. Live API reads do not reconstruct past state; use retained audit/metrics for older traces. Never dump cluster secrets/tokens or kubeconfigs into tickets.

### 20.2. Logs by Request ID and Timestamp

~~~bash
# App container example; substitute verified Pod/namespace/container
kubectl logs -n shop checkout-7d9f -c app \
  --since=15m --tail=250 --timestamps

# If the Pod actually has a sidecar container, use the real container name
kubectl logs -n shop checkout-7d9f -c istio-proxy \
  --since=15m --tail=250 --timestamps

# Server-side app logs if authorized
kubectl logs -n shop payment-5c4a -c app \
  --since=15m --tail=250 --timestamps
~~~

Some proxies do not write access logs to stdout, or sample them. **Absence from `kubectl logs` does not prove a request bypassed the proxy.** For large logs, query the log backend by trace ID/request ID and time window; redact tokens/PII. Running `kubectl logs` after an old Pod is deleted may yield no historical logs.

### 20.3. From Application to Socket

~~~bash
# Only if container image includes tools; never install packages during read-only steps
kubectl exec -n shop checkout-7d9f -c app -- ss -tani
kubectl exec -n shop checkout-7d9f -c app -- \
  sh -c 'ip route get 10.58.3.27'
~~~

If the image lacks a shell/`ss`, use an approved debug container, socket/JFR metrics, or node telemetry matching the **exact namespace/source identity**, documenting any differences. `kubectl exec Forbidden` is an RBAC restriction, not a network failure. Avoid `kubectl debug --privileged` in production without approval.

### 20.4. Bounded TCP Capture

~~~bash
# Requires capture privileges, exact netns/interface; stops after 200 packets
sudo tcpdump -ni eth0 -tttt -s 128 -c 200 \
  'tcp and host 10.58.3.27 and port 8443'

# Only if checking ICMP PTB/route errors
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'icmp or icmp6'
~~~

If saving pcaps, use managed storage, name files with incident IDs (never user identities), set size/time limits and access/retention; the commands above **do not write files**. Watch for TCP offloads, duplicate captures, and packet drops. For HTTP/3/QUIC, capture UDP/443/QUIC evidence per path and privacy policy rather than hunting TCP SYNs.

### 20.5. Windows Source Host

~~~powershell
# Read-only, on the authorized host running the app
Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric

Resolve-DnsName payment-api.shop.svc
Test-NetConnection payment-api.shop.svc -Port 8443 -InformationLevel Detailed
~~~

`Test-NetConnection` tests TCP reachability from the **host running the command**, not HTTP/gRPC/TLS or Pod/proxy source identity. Windows tracing with `pktmon`/ETW depends on OS version/privileges and generates output files; enable only under security procedures when needed.

### 20.6. Actions *Unsuitable* for Read-Only Steps

~~~text
Require separate authorization:
- Restart all workloads/sidecars or database
- Patch NetworkPolicy/firewall/route/CNI configs
- Flush conntrack/NAT mappings
- Disable TLS or mTLS; export TLS private keys
- Turn on full payload capture across production fleet
- Increase trace/log sampling to 100% without scope/retention assessment
- Open Envoy admin interface externally to inspect data
- Run unbounded load tests against third-party endpoints
~~~

These actions can mask faults, destroy connection states, spike CPU/log costs, or leak data. If emergency remediation is approved, save baseline evidence first and note root cause remains uncertain if multiple variables changed simultaneously.

## 21. Quantitative Measurement: Avoid Equating Span, TCP, and Server Latency

### 21.1. Waterfall Example With Missing Spans

~~~text
Trace total: 5,000 ms
Client payment HTTP span: 4,820 ms
  connection acquisition: 600 ms
  DNS: cached
  new TCP connect: 30 ms
  TLS: 40 ms
  request sent: t=760 ms
  response headers: none by t=4,820 ms
Server payment span: unavailable
Proxy logs: upstream request timeout after ~4,000 ms
~~~

Here you can state **600 ms in pool acquisition** and that the gateway timed out over most of the remaining window, yet you cannot call all 4.82 s **network RTT**. Inspect proxy/server logs and TCP data ACKs to see whether the request reached the backend or queued in the proxy.

### 21.2. Two-Sided Correlation With Verified TCP Timings

~~~text
Source capture:
  10:21:31.200 SYN client -> server
  10:21:31.210 SYN-ACK server -> client
  10:21:31.211 ACK client -> server
  10:21:31.250 TLS handshake done (application event)
  10:21:31.270 HTTP request written

Server:
  10:21:31.290 request handler started
  10:21:35.900 response generated

Client:
  10:21:35.920 HTTP gateway 504
~~~

**Do not directly subtract 20 ms as client→server one-way delay** from two wall-clock timestamps if clocks are unsynchronized. These events establish ordering once request IDs/flows match; per-host durations, TCP RTT, or calibrated clocks are needed for trustworthy latency claims.

### 21.3. Distinguishing RTT, Retransmission, and Request Latency

RTT is round-trip time at TCP/ICMP/transport; 4.5 s of server processing can coexist with a 2 ms TCP RTT. Conversely, rising RTT from queueing can push HTTP p99 up even while server processing stays flat. `ss -ti`/`TCP_INFO` exposes `rtt`/`rto`/`retrans` depending on kernel and permissions, yet snapshots cannot identify **which request** stalled on a multiplexed connection.

### 21.4. Distinguishing Timeouts by Timing and Packet Evidence

| Observation | Suspect Boundary | Not Yet Proven |
| --- | --- | --- |
| Pool wait 2 s, no new socket | Client resource acquisition | Network outage |
| SYN retries 3 s, no SYN-ACK | TCP establishment/path | Which router dropped |
| TCP established, TLS alert bad certificate | TLS trust/identity | DNS/TCP connect problem |
| Request ACKed, server DB wait 4 s | Server processing | Packet loss |
| Server response sent, client never ACKs | Return-path loss/window/proxy | Request handler never ran |
| Proxy 503 no healthy upstream | Discovery/route/cluster | Backend TCP attempted |
| Client read timeout 5 s, partial body | Body/stream lifecycle | Full HTTP success |
| No server span, 1% sampling | Unknown instrumentation coverage | Firewall blocked |
| Tail collector queue overflow | Trace loss | Application request loss |

Use this table to rank questions, **never as a replacement for timeline and flow correlation**.

### 21.5. How Head/Tail Sampling Affects Observation Probability

If each failing trace is independently head-sampled with probability \(p\) across \(n\) failing requests, the expected number of retained error traces is:

\[
E[\mathrm{sampledErrors}]=np
\]

With `n=300`, `p=0.01`, expectation is just **3 error traces**; chance can yield anywhere from 0 to more than 3. If tail sampling retains 100% of errors yet drops under collector overload, the expectation changes. Check **sampling config, collector drop metrics, and trace retention** to assess missingness—never treat “no error traces found” as “errors stopped.”

### 21.6. Relationship Between Latency and Concurrent In-Flight Work

A system with request rate \(\lambda\) and mean end-to-end latency \(W\) maintains average in-flight requests:

\[
L\approx\lambda W
\]

For example, 500 req/s at 0.2 s mean → ~100 in-flight requests. If mean climbs to 2 s at the same arrival rate → ~1,000 in-flight; this can saturate **client pools, proxy queues, server threads, or conntrack tables**, creating an amplification loop. This assumes **steady state**; bursts, retries, async fan-out, and long-lived streams require refining the model. **Never plug sampled trace p99 into \(W\).**

## 22. Security, Permissions, and Observability Data Quality

### 22.1. Data Inside Traces Is Not Harmless by Default

Traces can contain full URL query strings, HTTP headers, `user.id`, account IDs, SQL text, database connection strings, JWT claims, and exception stack traces. Fields unnecessary for network diagnosis should be **minimized, hashed/redacted per policy, and access/retention restricted**. Never copy tokens/credentials/PII into tickets or dashboards just “for correlation.”

### 22.2. Trace Propagation Is Metadata Crossing Trust Boundaries

`traceparent`/`tracestate`/`baggage` sent by clients can be forged. Applications must not treat trace IDs as authorization tokens or trusted identities; gateways should normalize/constrain headers per trust domain. Baggage forwarded to upstreams/vendors can leak sensitive data, so restrict it to approved safe metadata.

### 22.3. Raising Sampling or Enabling Debug Carries Cost and Risk

- Tail sampling demands buffer memory and can yield incomplete traces.
- Full tracing/stack traces increase CPU/network/storage overhead and PII exposure.
- High-cardinality metric labels like raw request IDs, full URLs, or dynamic IPs cause cost explosions.
- Proxy HTTP header/body logging can capture Authorization bearer tokens and user payloads.
- Production packet captures carry TLS ciphertext alongside sensitive metadata and potential internal cleartext hops.
- JFR/heap dumps can expose application internals and sensitive references.

Enable elevated capture **scoped by route/instance/time** with approval, retention, and a stop condition. Never downgrade mTLS or export keys just to “see packets clearly.”

### 22.4. Evidence Quality Rubric in Reports

| Attribute | PASS Criteria | If Unmet |
| --- | --- | --- |
| Scope | Exact source instance, destination/path, protocol | Mark UNKNOWN, do not generalize fleet-wide |
| Time | UTC window, clock quality/offset recorded | Do not compute one-way latency |
| Capture | Right interface/netns/filter, negligible drops | Negative packet evidence is weak |
| Trace | Sampling/collector coverage and propagation known | Missing span ≠ packet drop |
| Proxy | Effective route/cluster and access log coverage known | Empty log does not prove bypass |
| NAT | Original/translated tuple mapping by time | Do not join requests solely by public IP |
| Backend | Exact request ID/attempt, verified replica | “No server log” is insufficient |
| Privacy | PII/tokens redacted and stored per ACLs | Do not share raw data |
| Retest | Same source/path/protocol/load with sufficient samples | Do not claim fix is stable |

### 22.5. Prioritize Falsifiable Evidence

A solid hypothesis specifies “expected if true” and “expected if false.” For example, “network packet loss” predicts TCP retrans/ACK mismatches, A/B captures, or interface drop counters for that flow/time; if the backend instead stalled 4.5 s with clean TCP, that falsifies packet loss for the **verified request**. Without per-request packet mapping, state lower confidence.

## 23. Thirty Misconceptions That Corrupt Trace-Driven RCA

| Misconception | Proper Verification |
| --- | --- |
| “A 5-second client span means 5-second TCP RTT.” | Span may include pool/DNS/connect/TLS/server/retries |
| “No server span means the request never reached the server.” | Check sampling/exporter, server logs, proxies, and captures |
| “One trace ID equals one TCP connection.” | HTTP/2/gRPC multiplexing and connection reuse |
| “One TCP 5-tuple carries only one API request.” | Keep-alive, HTTP/2, retries/streams, and time scope |
| “`traceparent` always appears in HTTPS tcpdump.” | TLS/QUIC encrypts HTTP headers |
| “Client sees 504 means a firewall dropped packets.” | Gateway/backend/read/overall deadlines also cause 504 |
| “Error span `status=unset` means HTTP succeeded.” | Status mapping varies across instrumentation |
| “Trace error percentage equals user error rate.” | Sampling has bias; use request metrics with denominators |
| “One exemplar is the sole trace behind a latency spike.” | Exemplar is just one linked measurement sample |
| “100% error tail sampling never misses traces.” | Collector buffer/queue/export drops still occur |
| “`server.address` is the actual TCP remote IP.” | Could be hostname, Service VIP, or proxy target |
| “Current EndpointSlice shows endpoints from incident time.” | Rollouts, Pod deletions, and DNS caches change |
| “`dig` from laptop succeeds means JVM DNS worked during failure.” | Namespace/resolver/cache/DoH/proxy and time differ |
| “Ping OK proves HTTPS TCP/TLS/HTTP2 is OK.” | ICMP uses different paths, policies, and stacks |
| “No SYN in the trace window means network bypass.” | Socket may have been reused from earlier |
| “SYN at source means backend received the request.” | Still requires handshake completion, TLS, and HTTP |
| “TCP ESTABLISHED means backend received HTTP.” | Proxy queues, TLS, or app writes may remain pending |
| “Client read timeout proves packet loss.” | Server may have stalled sending bytes on locks/CPU |
| “Server returned 200 means client received full body.” | Streaming/resets/cancellations/truncated responses |
| “Server logged the request means all proxies are healthy.” | Downstream hops or return path can still fail |
| “VPC Flow Log ACCEPT proves HTTP 200.” | ACCEPT is a policy verdict at that logging point |
| “No NAT span means request bypassed NAT.” | NAT typically does not emit application spans |
| “Public egress IP uniquely identifies source Pod.” | Many Pods share one SNAT IP |
| “TCP sequences must match across a full proxy.” | Full proxies open sockets with independent sequence spaces |
| “An HTTP/2 retransmission identifies the failing trace.” | Multiplexed streams share one socket |
| “gRPC `DEADLINE_EXCEEDED` is always network.” | Channel waits, server queues, DB, stream flow control |
| “A span starting before its parent proves broken propagation.” | Async tasks or clock skew explain it |
| “Missing trace equals lost packet.” | Sampling/collector/retention/SDK can drop traces |
| “Capturing more data always speeds up RCA.” | Wrong filters/volume/privacy create noise and overload |
| “HTTP 200 after restart proves root cause.” | Restarts simultaneously reset pools, routes, DNS, sockets, load |

### 23.1. Distinguishing Claim Levels

- **OBSERVED:** “Client-side capture saw three retransmitted SYNs in this window.”
- **SUPPORTED:** “CNI DENY record matching source/destination/time supports policy drop.”
- **LIKELY:** “Combining source SYNs and CNI DENY, the fault is likely CNI policy; backend capture still missing.”
- **VERIFIED:** “Paired captures + flow verdict + request/connection mapping for same source/time confirm first drop boundary.”
- **UNKNOWN:** “Cannot map specific HTTP/2 stream to socket packets due to missing instrumentation; read stall vs backend queue remains unseparated.”

**Never promote a LIKELY claim to VERIFIED merely because multiple dashboards repeat the same underlying log.** Only independent evidence and falsification raise confidence.

## 24. Trace-to-Network RCA Investigation & Handoff Template

### 24.1. Summary Template for a Failing Request

~~~text
INCIDENT ID / severity / owner:
UTC time window, local timezone and clock quality:
User-visible error, request route/method, eligible count/error rate:
Affected service/version/source Pod UID/node/zone:
Trace backend, sampling policy, collector drops/retention:
Trace ID and failing CLIENT span ID:
Root/parent span and critical path, links/retries:
Selected success-control trace ID and comparability:
Expected vs actual application HTTP/gRPC outcome:
Instrumentation gaps (DNS/connect/TLS/response/body):
Logical hostname/URI, actual A/AAAA and IP:port if known:
Client library, connection reuse, HTTP1/HTTP2/HTTP3/gRPC:
Source network namespace, socket local IP:port:
Service VIP, endpoint Pod IP, proxy/sidecar/CNI path:
Upstream proxy cluster/host/connection ID and attempts:
Translated pre/post-NAT tuples and mapping evidence:
Backend Pod UID/instance and selected endpoint at event time:
DNS/cache/route/firewall/NetworkPolicy verdict:
Client SYN/SYN-ACK/RST/retrans/TLS/data/ACK evidence:
Capture points, interface, filter, time, snaplen, drops:
Cloud flow logs/NAT counters and provider metric semantics:
Server request ID, handler start, SQL/backend wait:
Proxy status/upstream errors, bytes sent/reset flags:
HTTP body streaming/gRPC trailers/deadline outcome:
Clock offsets and time window uncertainty:
Last confirmed successful boundary:
First confirmed failed boundary or next UNKNOWN boundary:
Hypothesis H1, support evidence, falsification:
Hypothesis H2, support evidence, falsification:
Confidence VERIFIED/LIKELY/UNKNOWN and evidence gaps:
Proposed narrow remediation and rationale:
Change owner/approval/canary/abort/rollback:
Before/after same-source/destination/route/protocol/load:
Application error rate, p95/p99 and network metrics after:
PII/token redaction, evidence permissions and retention:
Next action owner and monitoring improvement:
~~~

### 24.2. Example RCA With Evidenced TCP SYN Drop

> “From 10:14:30 to 10:29:30 UTC, HTTP 504 errors on `POST /checkout` increased on source Pods in zone-b. Error trace `4bf92f...` shows client `payment-api` span ending after ~5 seconds with no server span. After verifying sampling, app socket events show a new TCP connect from the identified Pod UID to endpoint `10.58.3.27:8443`; source pcap sees repeated SYNs while backend ingress pcap receives no SYNs. CNI flow verdict records DENY matching source identity/destination/port/time. Strong evidence supports **L3/L4 policy blocking new connects before the backend**. Proposed scoped rule fix for namespace/workload/port with approval, canary on one Pod monitoring new-connect success and HTTP error rate, with rollback defined.”

This conclusion depends on **verified flow and capture coverage**. If CNI verdicts are 1-minute aggregates across many flows, confidence must be lowered unless mapped to the exact request.

### 24.3. Example RCA With Slow Server Processing

> “A 4.82-second `checkout→payment` error trace was correlated via request ID at the payment backend. Client TCP connection was reused; zero new SYNs in the window is expected. Proxy upstream sent the request to the backend and data was ACKed; server spans/DB metrics show a 4.4-second transaction lock wait. TCP retransmissions did not rise significantly. Proxy returned 504 upon its 5-second deadline. **Immediate symptom:** gateway timeout; **evidenced underlying cause:** backend SQL lock wait, not TCP packet loss. App/DB owners will canary shorter transaction holds and re-measure the same request class; no firewall changes.”

### 24.4. Report When Traces Exist Without Network Data

> “One sampled 4.8-second client span exists, yet whether the connection was reused or new is unknown, actual peer IP is uninstrumented, server span is absent, and collector sampling sits at 1%. Cannot tell if the timeout occurred in pool wait, TCP connect, TLS, or backend read. No concurrent packet captures or flow verdicts exist. Confidence **UNKNOWN**. Next step: collect app connection events and proxy upstream mappings for the exact Pod/time before selecting capture filters. Do not modify network policies or timeouts without evidence.”

This is an **honest and actionable** conclusion: it states data gaps, sets a concrete measurement plan, and avoids guessing root cause from an incomplete timeline.

### 24.5. Handoff Table for Owning Teams

| Evidenced Boundary | Collaborating Team | Minimum Handoff Package |
| --- | --- | --- |
| Tracing/sampling/exporter | Observability/platform | Trace IDs, collector drop stats, propagation coverage |
| App pool/scheduler | Application owner | Instance, pool metrics, stack/stage events |
| DNS/discovery | DNS/Kubernetes platform | Actual selected IP, resolver/cache, endpoint history |
| CNI/firewall/routing | Network/platform/security | Exact 5-tuple, verdict, route, capture window |
| Service mesh/proxy | Mesh/ingress owner | Downstream/upstream IDs, route/cluster, status, retries |
| NAT/conntrack | Cloud/network owner | Source/node/NAT IDs, translation/alloc counters |
| TLS/SNI/mTLS | Security/identity owner | Peer cert/SNI/alert, trust config without secrets |
| Backend/DB | Service/database owner | Request ID, query/lock/queue timings |
| HTTP/2/gRPC streaming | Client/server/proxy owners | Stream ID/timings, body bytes, window/deadline |
| Clock sync | Infrastructure/observability | Source offsets, NTP/chrony status, timestamp quality |

An incident may span teams, yet escalate to the **team owning the evidenced boundary** rather than dumping every 504 onto networking.

## 25. Summary: Traces Pick the Request, Network Data Proves the Boundary

- **Start from denominator-backed metrics**, isolating errors by service, route, zone, instance, and time; pick an error trace alongside a comparable success control.
- **Traces are application maps, not packet captures.** Span latency can contain pool, DNS, connect, TLS, proxy, backend, retries, and body streaming; never equate client span duration with network RTT.
- **Sampling and propagation leave legitimate gaps.** A missing server span can result from tracing instrumentation/collectors rather than dropped packets.
- **Preserve trace/request ID + Pod UID + UTC window + per-hop 5-tuples.** Hostnames/Service VIPs differ from actual backends, NAT alters source IPs/ports, and full proxies open separate sockets.
- **One trace does not equal one TCP connection.** HTTP/2/gRPC multiplexing, keep-alive, retries, and proxies create many-to-many relationships; use connection ID/attempt/stream metadata to bridge them.
- **Check DNS/IP/routes before TCP**, then SYN/SYN-ACK/RST/ACK/retrans, TLS alerts, HTTP response/streaming, and backend processing. `ping`/`curl` from a laptop cannot substitute for the source request.
- **Capture minimally and accurately:** pick exact netns/interface, source/destination/port/protocol, window, and packet caps while checking drops/offloads; use two-sided captures and flow verdicts to pinpoint where packets disappear.
- **Flow log ACCEPT and HTTP 200 are both narrow claims.** ACCEPT does not prove delivery; HTTP 200 headers do not prove full body arrival; server traces do not prove a healthy return path.
- **Clock skew and aggregation distort conclusions.** Never compute one-way latency from unsynchronized timestamps; never read 1-minute flow logs against 1-second metrics as individual packets.
- **Always state two falsifiable hypotheses**, document independent evidence, rate VERIFIED/LIKELY/UNKNOWN, and note blind spots; never claim more certainty than data supports.
- **Never restart, strip security, or raise all timeouts blindly** before collecting data. Apply the narrowest fix with owner/approval/canary/rollback and measure before/after over identical source/path/protocol/load.

**Final rule:** when staring at a failing trace, ask **“at which span did the request stop progressing, which source instance originated the flow, which socket/stream/attempt did it use, what was the tuple at every proxy/NAT, which packets reached or missed the next boundary, and which logs/captures/server records verify it?”** Only once you bridge the **application-layer failure sample** to the **exact network boundary** should you propose a change; otherwise, continue targeted measurement and state your uncertainty clearly.
