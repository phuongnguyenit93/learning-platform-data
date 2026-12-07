# Network Flows, Connections, and Client-Server Relationships

A service that sends few bytes yet opens many new connections may face a different problem than a service downloading a large file over one stable connection. A slow request can also stem from application processing even while TCP round-trip time remains low. To read network data in Datadog, you first need to know what unit each row, edge, and metric represents.

This lesson explains packets, connections, requests, and aggregated flows; how to identify client–server roles; and how to apply those concepts to dependency investigation. The lab uses HTTP between two separate machines to observe addresses, ports, connection reuse, and application-induced wait time.

## 1. Four units to distinguish

| Unit | Meaning in this lesson | Example |
|---|---|---|
| Packet | A unit of data transmitted at the network layer | A packet carrying a piece of data or control information |
| TCP connection | A byte-stream session between two endpoints | Client `10.20.1.10:51042` to server `10.20.2.20:8080` |
| Application request | An operation at the application protocol layer | `GET /lab` or an SQL query |
| Flow/aggregated stream | Exchanged data grouped by key and observation window | Traffic from a client service group to a server service group |

TCP provides an ordered byte stream with retransmission mechanisms; packet boundaries are not request boundaries. A single request may span multiple packets, and a single connection may carry multiple requests. [TCP specification, RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html).

In an HTTP system using connection reuse, 100 requests do not necessarily create 100 TCP connections. With HTTP/2, multiple exchanges can even share the same connection concurrently. [HTTP/2, RFC 9113](https://www.rfc-editor.org/rfc/rfc9113.html).

Conversely, a business operation with retries, redirects, or calls to multiple dependencies can generate multiple requests and connections. Do not use TCP connection count as a direct substitute for request rate, nor packet count for successful transactions.

The word "flow" does not share the same grouping key across all products. Before interpreting, check whether data comes from the host Agent, a NetFlow-exporting device, or another tool; verify protocol, endpoints, direction, aggregation window, and tags in use.

## 2. Reading endpoints and transmission direction on a connection

Consider a client actively calling a server:

```text
TCP
Client: 10.20.1.10:51042
Server: 10.20.2.20:8080
```

The address and port of both sides distinguish sockets. When identifying a network exchange, operators typically include the protocol to form a tuple of source IP, source port, destination IP, destination port, and protocol.

```text
Request data:  10.20.1.10:51042 -> 10.20.2.20:8080
Response data: 10.20.2.20:8080  -> 10.20.1.10:51042
```

Responses travel in the reverse byte direction, yet the server does not become the initiator of a new connection just because it sends a response. Client/server are roles on the connection; source/destination in a packet depend on which packet is inspected.

In this example, `51042` is the port used by the client for this connection; `8080` is the port on which the server serves. A lower port number is not conclusive proof of role. A program may choose an unusual port; proxies and forwarding mechanisms also alter what each observation point sees.

Datadog Network Analytics defines the client as the connection initiator and the server as the responder. Therefore, a row `client A → server B` does not need a mirror row `B → A` merely to represent responses on the same connection. [Network Analytics: traffic direction](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#understanding-client-and-server-roles-in-relation-to-traffic-direction).

For example, A calls B 1,000 times and receives substantial return data. If B does not actively open connections to A, the absence of a `B-client → A-server` dependency does not prove responses were lost.

## 3. Roles are bound per hop, not fixed to a machine

An API can act as both a server to users and a client to a database:

```mermaid
flowchart LR
    U[User: client] -->|Connection 1| A[API: server on hop 1]
    A -->|Connection 2| D[(Database: server on hop 2)]
```

On connection 2, the API process acts as the client. If the API also calls DNS, cache, and a payment service, it holds separate relationships with each of those endpoints.

| Hop | Initiator | Responder | Operational question |
|---|---|---|---|
| Browser → API | Browser | API or gateway | Can users reach the entry point? |
| API → database | API | Database endpoint | Are connections, waits, or queries abnormal? |
| API → resolver | API/OS resolver | DNS resolver | Is the target name being resolved? |
| Worker → external service | Worker | External API | Which part of the dependency lies within observability? |

Hence, "machine A is a server so it only has inbound traffic" is usually oversimplified. Write relationships by individual hop and operation type before filtering data.

### UDP requires an appropriate reading method

UDP delivers datagrams without a TCP connection lifecycle or TCP-like delivery guarantees. Tools may group datagrams by endpoint and time to represent flows, but this should not be read as a TCP session with handshakes or TCP retransmits. [UDP, RFC 768](https://www.rfc-editor.org/rfc/rfc768.html).

For DNS, identify the client sending queries and the resolver replying. If resolution fails before calling HTTP, there may be no TCP connection to the target HTTP server at all. A missing flow to the API in this case does not by itself prove the API firewall blocked the connection.

## 4. From raw connections to dependencies in Datadog

Cloud Network Monitoring (CNM) aggregates data at the IP, port, and process levels into relationships between meaningful entities such as services, containers, or availability zones. This lets you investigate by application identity instead of memorizing IPs. [Cloud Network Monitoring](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/).

An illustrative row:

```text
client_service = orders-api
server_service = inventory-api
Observation interval = selected time window
Metrics = volume, throughput, and available TCP signals
```

This row may aggregate traffic across multiple processes, pods, or connections. It is not a trace and does not automatically map to the specific user request reporting an error.

Changing the grouping changes the question:

| Client grouping | Server grouping | Question |
|---|---|---|
| Service | Service | Which application depends on which? |
| Host | Host | Which machine pair shows anomalies? |
| Pod | Pod | Is the issue concentrated on a specific workload? |
| Availability zone | Availability zone | Does traffic or latency differ across zones? |
| Service | Domain | Which external endpoints is the application calling? |

CNM provides `client_*` and `server_*` tags to filter/group both ends. Use available facets to select exact tag names and inspect data coverage. [CNM tags reference](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/).

If grouping by service when an endpoint lacks service metadata, it may appear in an unresolved group. Do not strip out all unnamed traffic at the outset: you might be discarding the exact dependency under investigation.

Network Map helps visualize topology and narrow a region of relationships. Edges on the map reflect the data and grouping within the current scope; it is neither the full system design blueprint nor a per-router routing diagram. [Network Map](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_map/).

## 5. Observation perspectives do not replace one another

| Signal source | Primary focus in this lesson | When another source is needed |
|---|---|---|
| CNM connection data | Endpoint relationships and network behavior where covered | Need transaction contents or root cause in code |
| APM traces | Path and timing of instrumented operations | Need transport visibility for untraced traffic |
| Logs | Errors and events emitted by components | Need aggregated trends or actual endpoint verification |
| NetFlow from devices | Traffic through exported devices/interfaces | Need attribution down to specific processes/applications |
| Network Path | Path and probes from source to destination | Need to prove a specific business request succeeded |

NetFlow Monitoring ingests flow data from devices like routers or firewalls; its source and aggregation differ from host-based CNM. Do not arbitrarily add bytes from both sources into a total traffic figure without checking for overlap. [NetFlow Monitoring](https://docs.datadoghq.com/network_monitoring/netflow/).

Network Path uses host-level probes to show routes to destinations. This is supplementary evidence for path issues, not a substitute for an application's response to a specific request. [Network Path](https://docs.datadoghq.com/network_monitoring/network_path/).

When TLS is present, connection metadata remains useful, but do not deduce from byte counts and TCP metrics alone that HTTP returned 200, the database committed, or the business payload was valid. Those questions require signals at their respective layers.

## 6. Proxies, load balancers, and NAT change the vantage point

Not every logical call path is a single TCP connection. Consider a reverse proxy terminating the external connection and then opening a connection to the backend:

```mermaid
flowchart LR
    C[Client A] -->|TCP hop 1| P[Reverse proxy]
    P -->|TCP hop 2| S[Backend B]
```

The proxy is the server on hop 1 and the client on hop 2. The two hops may differ in ports, TLS, connection pools, and lifetimes. A backend error does not necessarily produce the same TCP symptom on the client–proxy connection.

This is an example of a connection-terminating proxy. Do not assume all load balancers behave identically to this diagram; you need to know the forwarding mechanism, termination, and which addresses are preserved or rewritten.

NAT can translate addresses/ports between observation points. The client sees its local private endpoint, while the external service may see the NAT address. To reconcile, record both the observation point and expected topology; do not conclude two records are unrelated simply because source IPs differ.

Combined example:

```text
Workload side: 10.20.1.10:51042 -> external endpoint:443
External side: NAT address:62011 -> external endpoint:443
```

Service names and metadata aid context correlation, yet tags do not prove every step was mapped accurately. If the server only sees the proxy IP, add access logs or tracing to identify the logical request source. Do not treat an application header like `X-Forwarded-For` as evidence of the socket address observed by the kernel.

With a service mesh, there may also be local proxies or loopback paths. Draw the `application–proxy` and `proxy–destination` hops before summing bytes, comparing RTT, or attributing responsibility to a service.

## 7. Reading metrics by unit and time window

Network data must be read alongside workload and baseline. Keep both endpoints, protocol, time window, and grouping consistent when comparing.

| Signal | Question raised | Follow-up verification |
|---|---|---|
| Volume sent/received | Which side is transmitting more data? | Response size, batching, retries, or file transfers |
| Throughput | How is transmission speed changing? | Compare with link capacity and prior load levels |
| Connections established/closed | Is the client opening connections frequently? | Pooling, keep-alive, deploys, and timeouts |
| TCP RTT | How does transport-observed send–ACK round trip change? | Endpoint pair, zone, route, and host conditions |
| Retransmits | Is more data being retransmitted? | Traffic scale, congestion, and relevant error sources |
| Refusals/resets/timeouts | At which stage or side did failure occur? | Listener, proxy, policy, logs, and timestamps |

CNM represents TCP latency using smoothed RTT; metrics and coverage have version/platform limits. Verify column definitions, units, and measurement side in the actual environment before setting thresholds. [Network Analytics TCP metrics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#tcp).

### Volume is not request count

Suppose within a window, a client sends 2 MiB and receives 40 MiB. That fits an application sending small requests and receiving large responses; byte directions do not need to be balanced.

If 40 MiB transfers in 20 seconds, the illustrative average rate is 2 MiB/s. When converting to bit/s, you must convert bytes to bits and clarify binary versus decimal prefixes. Keep units consistent with the chart being read.

Also do not treat one dependency's volume as a complete cloud bill. You need measurement sources, billing boundaries, metering points, and overlap checks before estimating cross-zone or egress costs.

### RTT is not request processing time

A server can ACK TCP data quickly and then spend 400 ms on business processing before sending the HTTP response. Thus, low RTT and high request latency are not contradictory.

Conversely, RTT rising at the same time requests slow down is a clue to investigate, not sufficient to pinpoint a specific faulty router or host. Aggregated metrics may blend multiple endpoints or routes. Narrow the scope, then verify with logs, traces, and host metrics.

### Retransmits must be placed beside traffic scale

Comparing two bursts with different total traffic, absolute retransmits may rise alongside exchange volume. To compute a ratio, define the denominator appropriate for the metric used; do not use requests as the denominator and call it packet loss rate.

A single retransmit also does not indicate which side is at fault. Avoid actions like changing firewall rules or scaling server capacity from a single chart. Pair the hypothesis with required supplementary evidence.

## 8. Preparing lab coverage

Use two lab machines or two observable workloads:

```text
Client host: runs curl, has appropriate Agent/CNM.
Server host: runs lab HTTP server, has appropriate Agent/CNM.
Connection path: server private IP, TCP 8080, allowing only expected lab source.
Data: small synthetic response, no credentials.
```

Assign distinguishable identities, such as client `service:flow-client`, server `service:flow-server`, both with `env:lab`. Tags must be configured via mechanisms supported by the Agent and environment; script filenames or URLs do not automatically become service tags.

CNM requires supported platforms and collection components. Linux uses eBPF; Windows uses a network driver, and support varies across container types. Check the setup guide for the exact OS, kernel, Agent, and deployment method. [Cloud Network Monitoring setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

On a supported host Agent, network-enabling configuration may include the following in `system-probe.yaml`:

```yaml
network_config:
  enabled: true
```

This is a configuration snippet, not a replacement for full installation steps or platform privilege requirements. Apply via your lab's deployment method, then verify Agent/`system-probe` status and fresh data before testing. Do not assume CNM works merely because the Agent collects host CPU.

If only one machine is available, you can study with local sockets, though results do not represent a two-host path. `localhost` inside containers also depends on network namespaces. In this lesson, two hosts keep observation points and endpoints distinct.

## 9. Lab HTTP server with application-side delay

Node.js example using the built-in `http` module. The server only serves a fixed response; query parameters are clamped for delay testing and execute no real business operations.

```javascript
// flow-server.js
const http = require('node:http');

const bindAddress = process.env.LAB_BIND_IP || '127.0.0.1';

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://lab.invalid');
  const requested = Number(url.searchParams.get('delay_ms') || 0);
  const delayMs = Number.isFinite(requested)
    ? Math.min(1000, Math.max(0, requested))
    : 0;

  const peer = {
    remote_address: req.socket.remoteAddress,
    remote_port: req.socket.remotePort,
    local_address: req.socket.localAddress,
    local_port: req.socket.localPort,
  };

  setTimeout(() => {
    const body = JSON.stringify({ ok: true, delay_ms: delayMs });
    res.writeHead(200, {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    });
    res.end(body);
    console.log(JSON.stringify({
      stage: 'lab_response_sent',
      delay_ms: delayMs,
      ...peer,
    }));
  }, delayMs);
});

server.keepAliveTimeout = 10000;
server.listen(8080, bindAddress, () => {
  console.log(JSON.stringify({
    stage: 'lab_server_listening',
    address: bindAddress,
    port: 8080,
  }));
});
```

Run with an environment-appropriate Node.js runtime. Set `LAB_BIND_IP` to the server's private interface address so a separate lab client can reach it; the loopback default only works from the corresponding local environment. Apply network policies restricting to lab scope, and never expose delay-testing endpoints to the Internet.

Logs record endpoints observed by the server socket. They do not confirm that this is the original user IP if proxy/NAT is present. The HTTP module provides the request/socket and response mechanisms needed for this example. [Node.js HTTP API](https://nodejs.org/api/http.html).

## 10. Calling one request and recording actual endpoints

On the lab client, replace `<SERVER_PRIVATE_IP>` and call the endpoint. Linux shell example:

```sh
curl --http1.1 --connect-timeout 2 --max-time 5 --silent --show-error --output /dev/null --write-out 'local=%{local_ip}:%{local_port} remote=%{remote_ip}:%{remote_port} code=%{http_code} new=%{num_connects} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' 'http://<SERVER_PRIVATE_IP>:8080/lab?delay_ms=0'
```

On PowerShell, you can use `curl.exe` and replace `/dev/null` with `NUL`. Keep placeholder IPs in URLs until a specific lab target is set; do not probe IP ranges or scan ports outside the exercise.

The curl values report local/remote endpoints, number of new connections, and transfer timing milestones. `time_connect` and `time_starttransfer` are elapsed times from the start, not two independent durations to add together. [curl write-out reference](https://curl.se/docs/manpage.html#-w).

Record the timestamp, lab URL, exit result, and measured output; cross-check the client's local endpoint against `remote_address`/`remote_port` in the server log. If addresses differ, inspect topology before assuming the log is wrong.

Run another call with `delay_ms=400`. Compare time-to-first-byte and total time against the zero-delay run. You are intentionally making the application wait, not injecting network latency. If CNM RTT stays near baseline while the request takes roughly 400 ms longer, that is an expected result to explain at the right layer.

With endpoints using an environment proxy, curl's remote endpoint may be the proxy. Record this in the results; if the lab goal is a direct path, use a proxy-bypass configuration selected for the test environment and re-verify endpoints rather than assuming the URL is the destination socket.

## 11. Comparing connection reuse with new connections

Execute two sequential requests within the same curl process so the client has the opportunity to reuse the connection. Linux shell example:

```sh
curl --http1.1 --silent --show-error --connect-timeout 2 --max-time 5 --write-out 'local_port=%{local_port} new=%{num_connects} code=%{http_code}\n' --output /dev/null 'http://<SERVER_PRIVATE_IP>:8080/lab?delay_ms=0' --output /dev/null 'http://<SERVER_PRIVATE_IP>:8080/lab?delay_ms=0'
```

When reuse occurs, the second transfer may report `new=0` and the same local port. The server log still records two requests. If the server, proxy, or client closes the connection, results may differ; verify via output instead of assuming reuse is always guaranteed.

Then run the single-request command from the previous section using two separate curl processes. Two processes do not share a connection pool, so results will differ from two sequential transfers in one process with reuse. You do not need thousands of requests to observe this concept.

Compare using explicit units:

| Evidence | What it can confirm |
|---|---|
| Two server log entries | The server received two HTTP requests in the lab |
| Curl reporting new connections per transfer | Whether the client opened an additional connection for that transfer |
| Unchanged endpoint across two requests | Consistent with reusing the same socket, when viewed with timing |
| CNM connections/volume in the window | Aggregated picture of captured traffic |

Do not expect request count and CNM connection count to be equal. Keep lab traffic scoped separately so Agent, SSH, DNS, or other application connections are not mixed in.

### Inspecting current sockets if needed

On a Windows client, you can inspect TCP connections to the lab port:

```powershell
Get-NetTCPConnection -RemotePort 8080 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

On a Windows server, filter `-LocalPort 8080` to view server-side sockets. This is a point-in-time snapshot that can miss very short-lived connections; do not treat it as a complete historical record. [Microsoft Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection).

When viewing OS `Established` state, you are counting sockets at a single instant. A chart in connections/second describes an event rate over a window. Those two numbers cannot be compared directly without considering how each is measured.

## 12. Reconciling in Datadog across detail levels

Open Network Analytics, select the time range covering your test runs, and start with the lab environment. If appropriate tags exist, an illustrative query is:

```text
client_env:lab client_service:flow-client server_service:flow-server
```

Group client and server by service to see the overall relationship. Then switch to host or IP to verify the exact machine pair. Use available port/protocol facets in the actual data to narrow down to lab HTTP traffic.

If service mapping is not yet present, use IP/host to locate the raw evidence first. A missing service name does not mean traffic does not exist; it may be a metadata issue. Also, do not manually tag a dynamic IP while ignoring when the IP was reassigned.

Follow this order:

1. Identify the endpoint pair observed via curl and server logs.
2. Locate traffic for that pair in the exact window and protocol.
3. Check bytes sent/received and available TCP signals.
4. Compare normal runs with runs where the server intentionally delays.
5. Compare reuse runs with runs using separate client processes.
6. Document metrics lacking sufficient data rather than treating missing values as 0.

In low-traffic lab data, metrics may be tiny and some signals may not appear. If no flows appear, first check send time, scope, CNM status, and where the Agent observes; do not generate heavy load merely to make a line on the map thicker.

Network Analytics can support pivoting to related logs, processes, or traces when those signals are already collected. Traces are not created simply by enabling CNM. If you want to analyze HTTP operations inside a request, instrument the application and verify APM separately.

### Using DNS to isolate an early failure

The initial lab uses IPs to keep testing simple. When switching to hostnames, add the questions: which IP did the hostname resolve to, via which resolver, and at what time?

DNS Monitoring helps investigate client–DNS server relationships and resolution signals. That is a separate dependency from the HTTP relationship to the application server. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

A hostname resolved from cache may not generate a new DNS request during the lab window. An HTTP request reusing a connection may not repeat the connect step. When comparing timing, note what actually ran fresh instead of assuming every request performs full DNS, TCP, and TLS handshakes.

## 13. Diagnosing with testable hypotheses

| Symptom | Hypothesis to consider | Additional evidence needed |
|---|---|---|
| Connect refused quickly | No listener or an intermediary actively rejecting | Target listener, route/proxy, and logs at the same time |
| Connect timeout | Path, policy, host, or load condition | Actual endpoint, probe from source, and target-side signals |
| Connect succeeds, slow first byte | Server processing/queuing or downstream dependency | Server logs/traces and resources |
| Slow request, RTT rises concurrently | Part of delay is transport-related | Narrow by host/zone, retransmits, and path evidence |
| Many new connections, relatively steady request rate | Pooling/keep-alive or client lifecycle changed | Client config/version, logs, and connection duration |
| Service group shows N/A | Missing metadata or endpoint outside coverage | Raw IP/port, where Agent runs, and resource identity |
| Volume increases, connection count stays similar | Larger payloads or more data transferred over existing connections | Response sizes and operation types |
| A server IP disappears after rollout | Endpoint/pod replaced or traffic shifted source | Inventory over time and new workload status |

Do not treat `timeout` as the name of a single root cause. Connect timeout, response read timeout, and total application deadline bound different stages. Read client errors alongside timing milestones before identifying the next hop.

Absence of traffic in CNM also does not prove no call was attempted. It could happen prior to connection, outside observation points, due to filters, or because a collector failed to capture. Combine lab positive controls with client/server logs to narrow down.

When traffic is visible on only one side, note which side has the Agent and which metrics are available. Do not compare byte counts from two observation points as if they were guaranteed to be counted at the same layer, window, and deduplication method.

For downstream services outside your management control, you still have client-side evidence and partial metadata. Stop conclusions at the observed boundary; coordinate with the provider or remote telemetry to explain server internals.

## 14. Practice exercise and handoff template

Complete the following test runs with small request counts and distinct timestamps:

| Run | Variation | Result to explain |
|---|---|---|
| A | One direct HTTP request | Client/server roles and endpoints on both sides |
| B | Server delay 400 ms | Application time can rise without a corresponding TCP RTT increase |
| C | Two transfers in one process with reuse | Two requests do not necessarily create two new connections |
| D | Two separate client processes | Different connection pool lifecycle compared to run C |
| E, optional | Call through an existing lab proxy | How TCP hops and observed addresses change |
| F, optional | Call by hostname | DNS dependency and hostname/IP used |

Do not inject firewall drops, packet loss, or routing changes on shared resources to complete the exercise. If no lab proxy is available, draw the topology and describe the evidence you would inspect for run E.

Result recording template:

```text
Timestamp / environment:
Client source / process:
Logical URL and actual remote endpoint:
Server listener / endpoint seen in logs:
Protocol and port:
Observation points with Agent/CNM:
Client and server tags in use:
Number of requests generated:
New connections / verified reuse:
Volume / throughput / RTT: units and scope:
Client-side connect / first byte / total times:
Related proxy, NAT, mesh, or DNS:
Facts matching / differing from expected topology:
Hypothesis and next probe:
Coverage limitations:
```

After the lab, stop the test server process cleanly, restore temporary observation configs if any, and remove lab network rules once unused per ownership scope. Retain summary findings while keeping real credentials or payloads out of the handoff record.

You have met the objective when you can look at an `A → B` edge and state clearly which connection role it represents, how many requests were verified, which metrics describe transport versus application, and where observation points are missing. From that foundation, the dependency map in Datadog becomes a tool for forming hypotheses and verifying failures, rather than merely a diagram of machines exchanging data.
