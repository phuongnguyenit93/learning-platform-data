# Investigating Latency, Retransmissions, and Connection Failures

A request timeout can stem from name resolution, an unestablished TCP connection, TLS handshake, or a server that received the request yet has not replied in time. Rising retransmissions can degrade user experience, yet retransmit counts alone do not point to a faulty device. Effective investigation requires identifying the exact stage, endpoint pair, and impact scope before choosing an action.

This lesson uses Datadog Cloud Network Monitoring (CNM), logs, APM, and client-side probes to build a chain of evidence. You will practice creating controlled HTTP lab scenarios while also analyzing a synthetic retransmission dataset. The goal is to separate observed events, causal hypotheses, and next verification steps.

## 1. Lock the scope of an investigation

Before opening multiple charts, record what is being reported:

```text
Symptom: requests to inventory have high p95 or are timing out.
Time: start, end, and timezone.
Client: affected service/version/pod or host.
Logical destination: hostname, port, and protocol.
Actual destination: IP/proxy the client connects to when failing.
Scope: all clients or one zone, all endpoints or a specific group.
Recent changes: deploy, DNS, routing, proxy, policy, or capacity.
```

Do not just write "slow network." Two clients using the same URL may reach different IPs, traverse different proxies, or reuse existing connections. A successful probe from a laptop also does not prove workloads in another subnet share the same path.

In Datadog, start with a narrow time window covering the incident and a single environment. Compare against a stable period with similar load. Only then expand to related services or regions.

A missing-data state must be kept distinct from the value 0. If the client has not established a connection, there may be no RTT sample for the target hop. Do not interpret blank RTT as "zero network latency."

## 2. Break a request down into stages

For a fresh HTTPS exchange, a simple model is:

```mermaid
flowchart LR
    A[Start operation] --> D[DNS if needed]
    D --> C[TCP connect]
    C --> T[TLS handshake]
    T --> S[Send request]
    S --> W[Wait for first byte]
    W --> B[Receive response body]
```

Connection reuse, caching, proxies, and specific protocols can alter these steps. Requests on an open connection skip repeating full connect/TLS. A business operation with retries may also traverse this chain multiple times.

| Observation | Stage to inspect first | Cannot conclude yet |
|---|---|---|
| Hostname fails to resolve | DNS/resolver | Application server firewall is blocking |
| Connect fails | Target socket, route, or component on path | Handler code has a bug |
| TLS error | Certificate, target name, trust, and handshake | TCP never succeeded |
| Connect succeeds, no first byte | Request delivery, proxy, or downstream processing | Bandwidth is definitely insufficient |
| Headers received, body slow | Payload, data transfer, or server/client behavior | Entire duration is due to RTT |
| HTTP 500/503 | Application-layer or proxy response | TCP connection failed |

Library error messages are only helpful when read alongside the stage. For instance, `deadline exceeded` can mean the overall budget expired after waiting on a connection pool, multiple retries, or server processing. Find where the deadline starts and what scope it covers.

If the application uses a pool, wait time to acquire a connection may occur before the database/HTTP client span depending on instrumentation. Inspect pool signals or spans wrapping the operation rather than asking TCP data to explain time spent before anything reached a socket.

## 3. CNM latency and application latency are not the same measurement

TCP RTT describes the send–ACK round trip at the transport layer. CNM uses smoothed RTT for TCP latency metrics; check the metric definition and measurement side in your version. [CNM TCP metrics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#tcp).

A server can receive and ACK a request, then wait 700 ms on a database before sending the HTTP response. Connection RTT remains low while user wait time is high.

Synthetic example:

```text
TCP RTT before/after:         2 ms / 3 ms
HTTP time to first byte:      40 ms / 740 ms
Server dependency span:       8 ms / 690 ms
```

This evidence supports the hypothesis that added time sits in downstream processing. It does not prove the database always causes every request slowdown; inspect traces and the investigated timeframe.

If RTT jumps from 3 to 80 ms alongside retransmits and request latency, transport becomes a stronger investigation lead. Still narrow by host, zone, protocol, and endpoint: a service average can blend healthy paths with faulty ones.

Do not subtract RTT from request duration and label the remainder "server CPU." That remainder may include queue waits, multiple round trips, dependencies, payload transfer, or client/proxy work. Subtraction is only meaningful when measurement boundaries are proven compatible.

## 4. Understand retransmissions before reading charts

TCP retransmits data when the transport mechanism determines unacknowledged segments need recovery. Investigations must distinguish the forward data path, the return ACK path, and conditions causing misinterpretation of receipt timing.

One mechanism is the retransmission timeout (RTO). TCP computes a timer based on RTT estimates and variance; upon timer expiration it retransmits and backs off. Do not assume all connections share a single fixed RTO duration. [RFC 6298: TCP retransmission timer](https://www.rfc-editor.org/rfc/rfc6298.html).

TCP also has fast retransmit/fast recovery tied to ACK feedback and congestion control. Therefore, not every retransmission waits for a full RTO. [RFC 5681: TCP congestion control](https://www.rfc-editor.org/rfc/rfc5681.html).

Operationally, high retransmits can accompany loss, congestion, host conditions, or other phenomena needing verification. It does not pinpoint the specific router, firewall, or service dropping packets. Do not blame the server side merely because the metric is filtered by server name.

### Place retransmits beside traffic volume

Two hypothetical windows with the same measurement source and counting method:

| Window | Packets sent | Retransmits | Retransmits/packets sent ratio |
|---|---:|---:|---:|
| A | 100,000 | 100 | 0.1% |
| B | 1,000,000 | 1,000 | 0.1% |

Retransmits rose tenfold in B, yet traffic also rose tenfold. Before declaring an incident, check whether application latency and errors changed. This illustrative ratio should not be called an exact packet loss rate: numerator and denominator must follow actual definitions, which may count transmissions differently.

When the denominator is very small, a few retransmits can swing the ratio wildly. When traffic is huge, a low ratio can still impact many requests. Review absolute counts, an appropriate rate/ratio, traffic levels, and user impact together.

TCP retransmission also differs from application retries. One HTTP request can still be sent once at the application layer even while TCP retransmits segments. Conversely, client retries generate extra requests/connections and can amplify load on a dependency.

## 5. Distinguish types of connection failures

| Symptom type | Initial interpretation | Follow-up probe |
|---|---|---|
| Refusal | Connection actively rejected rather than completing normally | Listener, IP/port, and intermediary components |
| Connect timeout | Connection phase did not finish within budget | Path, policy, host state, and load |
| Reset | Connection terminated abruptly via reset mechanism | Which side signaled, proxy timeouts, and logs |
| Host/network unreachable | Explicit signal that host/network is unreachable | Routing, gateway, and error originator |
| TLS failure | Could not complete/verify the TLS layer | Hostname/certificate/trust/protocol |
| Response timeout | Application did not receive full response in time | Whether server received request, processing, and dependencies |

This is a triage guide, not a one-to-one mapping from one error to a single cause. A refusal can indicate a missing listener, or an intermediary actively rejecting. A timeout does not immediately reveal where packets were dropped.

Check proxies and load balancers: a client connecting to a proxy and the proxy failing to reach a backend are two distinct hops. HTTP 502/504 from a gateway can be a gateway-upstream signal, not a client–gateway TCP failure.

Raising timeouts can alter symptoms without fixing the system. Before doing so, determine latency budgets, pending concurrency, and retry/side-effect risks. For operations with uncertain outcomes like writes, a client timeout does not prove the server did not execute the work.

## 6. Narrowing-down workflow in Datadog

Start with the affected service and move from an aggregated view to specific endpoints. Illustrative CNM query when matching tags exist:

```text
client_env:prod client_service:orders-api server_service:inventory-api
```

Use your environment's actual facets to group by host/pod, availability zone, IP, or port. Every endpoint does not need a service tag before starting an investigation; unresolved groups may hold the failing dependency.

Follow these steps:

1. Pick the incident window and a comparison baseline.
2. Confirm client, server, protocol, port, and whether proxy/NAT is present.
3. Place RTT, retransmits, connection failures, and traffic side by side under the same scope.
4. Break down by zone or host to locate concentrated anomalies.
5. Open dependency details and cross-check available processes, host metrics, logs, and traces.
6. Record the hypothesis, falsifying evidence, and one next probe.

CNM aggregates connections by selected tags; one row is not a specific request. Analyzing by service and then drilling down to host/zone narrows the scope needing verification. [Detecting Application Availability using Network Insights](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/guide/detecting_application_availability/).

If only one zone fails, compare clients in that zone calling the same server against clients in other zones. If one server fails for all clients, compare it against sibling backends with the same role. If every dependency of one client degrades together, check host/network on the client side as well.

Datadog recommends reading network data alongside process resources, traces, and logs to avoid guessing causes from a single metric. [Detecting a Network Outage](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/guide/detecting_a_network_outage/).

A low cluster-wide CPU chart does not rule out a throttled pod or a stalled process. A normal service average can also mask one broken backend. Always retain enough granularity to inspect the group reporting trouble.

## 7. Measuring from the client with a bounded probe

Run a probe from the same workload or an environment with an equivalent network path to an authorized lab GET endpoint or health endpoint. Disable retries on the first measurement pass to preserve a single attempt.

Linux shell example for a lab HTTPS endpoint:

```sh
curl --connect-timeout 2 --max-time 5 --silent --show-error --output /dev/null --write-out 'remote=%{remote_ip}:%{remote_port} code=%{http_code} new=%{num_connects} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' 'https://<LAB_HOSTNAME>/<LAB_GET_PATH>'
```

With PowerShell, you can use `curl.exe` and replace `/dev/null` with `NUL`. Never place tokens or credentials in sample measurement URLs. If a real endpoint requires authentication, use an appropriate credential mechanism and strip secrets from shared output.

Curl timings are cumulative timestamps from start. On a fresh connection without redirects or complex proxies, differences between milestones can orient stage inspection; do not sum all milestones together. `time_starttransfer` includes request setup and waiting for the server to generate a response. [curl write-out timing](https://curl.se/docs/manpage.html#-w).

Hypothetical example, in seconds:

```text
dns=0.010 connect=0.030 tls=0.070 first_byte=0.770 total=0.790
```

This evidence shows the first byte arrived roughly 0.7 seconds after the TLS milestone. It points toward examining request delivery, proxies, and server processing; do not automatically attribute that entire gap to CPU or database.

With connection reuse, connect/TLS steps may not run fresh. With proxies, `remote_ip` may be the proxy rather than the origin. Record actual observations before comparing timings against a flow in Datadog.

### Read both exit result and HTTP status

A transfer may receive HTTP 503 while `curl` still completes communication normally unless configured to treat HTTP errors as failures. Conversely, `http_code=000` is not an HTTP status returned by the server; inspect the error message and exit result to see why no expected HTTP response arrived.

Codes for host resolution failure, connect failure, timeout, or certificate verification errors belong to distinct categories. Record the tool's error description with timestamp and endpoint rather than keeping only a generic number. [libcurl error codes](https://curl.se/libcurl/c/libcurl-errors.html).

Do not use `--insecure` as the default fix for TLS failures. Inspect hostname, CA, certificate, system clock, and TLS terminator; succeeding after disabling verification only proves you bypassed a check.

## 8. Lab distinguishing slow server, HTTP error, and client timeout

Prepare Node.js and a lab environment. When observing flows between two machines in CNM, use a lab client/server with proper coverage, permitting only the lab source to port 18080. If using loopback, note explicitly that scope is local path only.

The server below generates only synthetic responses:

```javascript
// network-investigation-lab.js
const http = require('node:http');

const routes = {
  '/ok': { delay: 0, status: 200 },
  '/slow': { delay: 400, status: 200 },
  '/error': { delay: 0, status: 503 },
};

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://lab.invalid').pathname;
  const selected = routes[path] || { delay: 0, status: 404 };
  const startedAt = Date.now();

  console.log(JSON.stringify({
    stage: 'request_received',
    path,
    peer: req.socket.remoteAddress,
    peer_port: req.socket.remotePort,
  }));

  res.on('close', () => {
    console.log(JSON.stringify({
      stage: 'response_closed',
      path,
      finished: res.writableFinished,
      elapsed_ms: Date.now() - startedAt,
    }));
  });

  setTimeout(() => {
    if (res.destroyed) return;
    const body = JSON.stringify({ status: selected.status });
    res.writeHead(selected.status, {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    });
    res.end(body);
  }, selected.delay);
});

server.listen(18080, process.env.LAB_BIND_IP || '127.0.0.1');
```

If the client is on another machine, set `LAB_BIND_IP` to the server's private interface within the lab environment. Never expose fault-testing endpoints publicly. This uses plain HTTP without TLS to isolate transport and response checks; do not assume this validates certificates for another HTTPS endpoint.

Measure with the same `curl` command, changing the URL to `http://<LAB_SERVER>:18080/ok`, `/slow`, and `/error`. Before each run, record the timestamp and generate only a small request count.

| Run | Probe configuration | Expectation to verify |
|---|---|---|
| `/ok` | Total timeout 2 seconds | Connect and response complete |
| `/slow` | Total timeout 2 seconds | First byte arrives later; RTT does not necessarily rise proportionally |
| `/error` | Total timeout 2 seconds | HTTP 503 can return rapidly over an active connection |
| `/slow` | `--max-time 0.1`, connect timeout still bounded | Client exhausts budget before response; server may already have received the request |

In the short-timeout run, cross-check `request_received` and response status in server logs. Do not expect CNM TCP timeouts to increase matching application timeouts: client deadlines can expire before OS TCP timeouts. The server may also abort work upon detecting connection close; results depend on application behavior.

To test connecting with no listener, stop the lab server cleanly and call the exact same IP/port while no other process listens there. You may observe a refusal or other behavior depending on policies and network path. Do not probe multiple ports or disable shared firewalls to force a specific result.

There is no need to inject loss onto real networks to learn retransmissions. The next section uses a synthetic dataset; if your organization operates a dedicated fault-injection environment, injecting faults requires its own scope, baseline, and recovery plan.

## 9. Analyzing a rising-retransmission scenario

Suppose a dependency has the following hypothetical data over comparable windows:

| Client → server group | Baseline → incident RTT | Retransmits | Traffic | Request p95 |
|---|---|---|---|---|
| Zone A → Zone C | 3 → 45 ms | Sharp jump relative to traffic | Near baseline | 80 → 600 ms |
| Zone B → Zone C | 4 → 5 ms | Near baseline | Near baseline | 90 → 95 ms |
| Zone A → other dependencies | 3 → 4 ms | Near baseline | Near baseline | Near baseline |

The data narrows the issue to a specific relationship group `A → C`. It weakens the hypothesis "all Zone C servers are broken," since client B remains relatively stable. However, the two groups might reach different backend IPs; verify this before concluding the inter-zone route is the cause.

Useful follow-up probes:

1. Split by server IP to see whether A and B hit the same backends.
2. Compare individual client hosts, versions, and proxy paths.
3. Check host metrics and related errors on the specific endpoints.
4. If Network Path is available, compare paths from corresponding sources to the same destination/port during the error window.
5. Record routing or infrastructure changes matching the timeline, then verify after adjustment.

A remediation action should have explicit criteria: group `A → C` returns errors/latency to baseline, traffic continues completing, and other groups do not degrade. Merely seeing retransmits drop after traffic drops to 0 does not prove recovery.

## 10. Using Network Path and DNS within proper scope

Network Path provides probes from a source to a destination to observe routes and latency. Keep source, destination, protocol, and port aligned with the investigated direction where tool capabilities allow. A probe from an Agent in another region may not traverse the same path as the failing workload. [Network Path](https://docs.datadoghq.com/network_monitoring/network_path/).

Compare before/after routes and end-to-end reachability in the appropriate window. One non-responding hop is insufficient to confirm it is dropping application traffic. Check subsequent hops, the final destination, and application signals before pinpointing a fault location.

Traceroute has ICMP, UDP, and TCP variants; network policies may treat them differently. A failed ICMP check does not equal proof that TCP to the application port failed. [Network Path traceroute variants](https://docs.datadoghq.com/network_monitoring/network_path/guide/traceroute_variants/).

If an anomaly appears at one hop, treat it as a clue to cross-check the corresponding device, interface, or provider. Do not sum per-hop latencies as independent segments if the measurement method does not support that arithmetic. Do not treat one hop's probe response rate as business request packet loss.

For failures prior to TCP, open the DNS angle: which resolver received queries, which names failed, and were there record/cache changes? DNS Monitoring provides client–resolver data, response times, and error types to narrow down. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

If a hostname resolves to multiple addresses, record the exact IP chosen by the client on each attempt. When testing a single IP directly, preserve `Host`/SNI and proper verification for HTTPS; calling a raw IP can produce a different certificate error than the original failure.

## 11. Combining traces, logs, and socket evidence

A practical chain of evidence has three layers:

| Layer | Evidence | Purpose |
|---|---|---|
| Application | Traces, request outcomes, and timeout stage | Determine real user/business impact |
| Endpoint | Listener, connection lifecycle, process/host metrics | Find bottlenecks at either end |
| Network path | RTT, retransmits, path, and policy evidence | Verify transport/route hypotheses |

If APM is present, inspect affected requests and dependency client spans. Check retries, pool wait time, endpoints, and exact errors. Do not use one healthy trace to dismiss an incident on another traffic slice, nor treat sampled traces as total request counts.

On the server, locate matching requests or lab markers. "No logs" can happen because the logger/collector failed to emit, so verify logging before concluding requests never reached the server. For failures before HTTP, access logs may not record connection attempts; use listener and appropriate transport data.

In the Node.js lab, `writableFinished` describes server-side response stream state, not proof the caller successfully processed the payload. Read it alongside client outcomes and connection close timestamps. [Node.js HTTP response API](https://nodejs.org/api/http.html#responsewritablefinished).

If packet capture is needed to inspect handshakes, ACKs, or resets, restrict it to the exact endpoint pair/port and time window in an authorized environment. Captures can contain metadata or payloads; establish protection, retention, and sharing rules before collecting. You do not need network-wide captures to explain a synthetic HTTP lab.

When traffic is encrypted, packet evidence can still describe transport yet does not reveal business outcomes. Use application context to bridge both layers rather than assuming packet visibility equates to full request visibility.

## 12. Selecting remediation actions from evidence

| Verified hypothesis | Potentially appropriate action | Confirmation criteria |
|---|---|---|
| Wrong endpoint or listener not bound to port | Fix discovery, bind address, or target config | Right endpoint, connections, and requests complete |
| Client creating unnecessary connections | Fix lifecycle/pooling/keep-alive per protocol | Churn drops, requests stay valid, latency improves |
| Server processing bottleneck | Address measured bottleneck or capacity | Queue/duration and errors drop under comparable load |
| Wrong policy/route | Fix rule or route within defined scope | Target source/destination work without over-broadening access |
| TLS trust/hostname error | Fix certificate/CA/endpoint | TLS verification passes without skipping checks |
| Anomalous network path | Coordinate with network team/provider using concrete facts | Path and end-to-end experience improve |

Change one variable at a time when operations permit, recording timestamps and watching control groups. If shedding traffic for temporary recovery, separate load reduction from fixing the root cause.

Retries need bounded budgets and limits. Aggressive retries can increase connection churn and load on a struggling dependency. For operations with side effects, check idempotency and ambiguous outcomes before allowing client retries.

Do not treat "restart fixed it" as a complete explanation. It may clear a transient error state without identifying bugs in pooling, resources, DNS caches, or elsewhere. Preserve enough before/after evidence to continue investigation without prolonging the outage.

## 13. From investigation to useful alerts

Create monitors only after understanding the dependency's metrics, scope, and baseline. CNM monitors let you select queries, client/server groups, and metrics to alert on. [Cloud Networking Monitor](https://docs.datadoghq.com/monitors/types/cloud_network_monitoring/).

Design alerts around these questions:

- Which client/server and environment should be tracked?
- Is the unit a count, rate, or aggregated latency?
- Are the window and minimum traffic volume meaningful?
- Is an application error/latency indicator needed to gauge priority?
- How is missing data handled when workloads stop or Agents lose coverage?
- Which hop will the responder check first?

Do not copy one RTT threshold across all dependencies: same-host, same-zone, and cross-region traffic have different baselines. Do not alert on every single retransmit if it yields no actionable signal.

Alert messages should include both endpoints, port/protocol if helpful, timestamps, baseline, and a link to the scoped view. Attach appropriate check steps for listener/pool/server/path, and avoid putting unconfirmed root causes in the alert title.

Keep dashboards focused on critical dependencies. Group by host/pod during investigation, and by service/zone for summaries; avoid adding separate metric tags per ephemeral local port or request ID without clear need and strict volume control.

## 14. Handing off investigation findings

A report can separate four parts: impact, events, hypotheses, and post-change verification. Use this template for labs or real incidents:

```text
Impact: who encountered errors/slowness and severity:
Time range / timezone:
Client service / version / host or pod:
Logical destination and actual endpoint:
Protocol / port / proxy or NAT:
Failure stage: DNS / connect / TLS / response / unknown:
RTT, retransmits, and traffic: unit, scope, baseline:
Probe results and timeout budget:
Server-side evidence:
Related traces/logs/paths:
Facts falsifying initial hypotheses:
Confirmed cause or remaining hypotheses:
Changes applied and timestamps:
Recovery criteria met:
Coverage gaps or missing data:
Next steps and owner:
```

For the lab, complete at least three comparisons: server delay versus RTT, HTTP 503 versus connect failure, and client deadline versus TCP timeout. For retransmissions, explain why both traffic volume and control groups are needed in the synthetic dataset, then propose a probe to distinguish between different backends versus different network paths.

Finish by cleanly stopping the lab server, restoring temporary configurations, and keeping summary evidence free of secrets. You have met the goal when a "timeout" message or rising retransmits chart leads directly to a concrete verification step instead of an ungrounded broad network change. Latency, transport recovery, and application outcomes are then read together while preserving each measurement's exact meaning.
