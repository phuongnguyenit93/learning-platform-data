# Separating Checks Across Client, Transit, Intermediary, and Server

An error report such as “cannot open the page,” “API is slow,” or “connection works intermittently” does not tell you where the incident lies. The same symptom can stem from a client application using the wrong proxy, DNS resolving to an old IP, an intermediate network dropping packets, a load balancer routing to a faulty backend, or a server with no listening process. To isolate faults quickly, **divide the path into zones with verifiable boundaries**, then measure on the right side of each boundary.

This lesson belongs to the **Fault Isolation Workflow** chapter of `NETWORK_TROUBLESHOOTING`. After completing it, you will be able to:

- Sketch the actual path of a request from the client through transit networks and intermediate devices/services to the server.
- Choose observation points and tests suited to each zone: DNS, IP addressing, routing, TCP, TLS, HTTP, packets, and logs.
- Compare results from both sides of a boundary to tell whether the fault occurs **before**, **at**, or **after** that boundary.
- Write clearly scoped conclusions separating facts, hypotheses, confirmed causes, and next checks.
- Verify recovery by repeating the original test instead of changing configuration by guesswork.

> **Principle:** “Works at point A” does not automatically imply “the entire path works.” Assert only what the test at point A actually proved.

## 1. Four Zones of a Request Flow

Consider an application calling `https://api.example.net/orders` over HTTPS. A common path looks like:

```text
[Client]                [Transit]                   [Intermediary]               [Server]
App / OS / DNS cache -> LAN / VPN / NAT / route -> FW / proxy / LB / WAF -> Backend / OS / app
    |                         |                         |                             |
  Point A                  Point B                   Point C                       Point D
    |------------------- TCP/TLS/HTTP may terminate at different points ----------------------|
```

The diagram is an **inspection model**, not a claim that every system includes all these components. A proxy may perform its own DNS lookup; a reverse proxy may terminate TLS and open a separate connection to the backend; a CDN may serve cached content without contacting the origin; a VPN may select routes and DNS per domain; HTTP/3 runs over QUIC/UDP instead of TCP.

| Zone | What falls in scope? | Signs to look for | Useful observation points |
|---|---|---|---|
| **Client** | Application, OS, DNS/cache/hosts, source IP, proxy, VPN, trusted certificates, client firewall | Only one app/machine fails; equivalent URL works with another tool; machine picks a different IP or proxy | Browser/curl, network and proxy config, client system logs |
| **Transit** | Physical/Wi-Fi link, subnet, gateway, route, NAT, ACL, VPN, links between source and destination networks | TCP timeout, path loss/latency, wrong route, differing behavior across two source networks | Route from source, TCP connect, dual-ended captures, authorized device counters/logs |
| **Intermediary** | Forward proxy, L7 firewall, WAF, CDN, ingress, gateway, load balancer, TLS terminator | 407/502/503/504, different backend chosen, differing TLS/Host/SNI, per-upstream-node errors | Access/error logs, request ID, health checks, upstreams, ingress/egress captures |
| **Server** | Host NIC/route/firewall, listening port, origin TLS, web/app, queue, connection pool, dependencies | No listener, full backlog, hung app, returning 5xx, database or resource errors | `ss`, app logs, OS logs, loopback access and off-host access |

The four zones do not necessarily map 1:1 to four OSI layers. **Partitioning is based on ownership, measurement points, and real connection boundaries**, because those are where evidence can be gathered or handed off to the responsible operations team.

## 2. Before Testing: Identify the Exact Failing Flow

### 2.1. Write a Reproducible Incident Description

Replace “the network is very flaky” with:

> From `client-17` on VPN, 6/20 `GET https://api.example.net/orders` requests between 09:10–09:15 ICT returned 504 after about 5 seconds. The remaining attempts returned 200. From a non-VPN control machine, 20/20 attempts returned 200 during the same window. Expected HTTPS destination is port 443.

Also note the path, HTTP method, required authentication context, protocol version, start time, and impact. If the endpoint holds user-specific data, keep comparison conditions equivalent while **keeping tokens, cookies, or sensitive payloads out of reports**.

### 2.2. Sketch the Path and Identify Connection Termination Points

The first question is not “which firewall is broken?” but:

1. Which DNS resolver does the client actually use and which IP does it connect to? Does it pick IPv4 or IPv6?
2. Are there any forward proxies, VPNs, split tunnels, service meshes, CDNs, ingresses, or load balancers?
3. Which component receives the TCP or QUIC connection? Where does TLS terminate? Which upstream receives the HTTP request?
4. At which observation points can safe tests run, and who owns logs/captures at each point?

Being unable to measure at one point does not mean ignoring that point. You can gather traces from the two nearest accessible sides and note the unobserved gap explicitly.

### 2.3. Establish Controls, Holding Key Variables Constant

Valuable controls include **same machine + different endpoint**, **different machine + same endpoint**, **same hostname + different backend IP** (when permitted), or **same request before/after a recorded change**.

| Variable | What to record or hold constant when comparing |
|---|---|
| Destination | Hostname, actual IP, port, protocol, path/API, HTTP method |
| Source | Machine, source IP, VLAN/subnet, VPN/proxy, IPv4/IPv6 |
| Time | Timestamp, timezone, close measurement window, clock synchronization |
| Application | Client version, headers, auth state, cache/connection reuse |
| Network conditions | Route, DNS resolver, load level, LB/upstream node if traceable |

Two tests that differ in hostname, source network, and account make it hard to tell which variable changed the result.

## 3. Boundary-Based Isolation Workflow

Use the loop **measure at source → confirm arrival at next point → match at receiving end → move to next boundary**.

```mermaid
flowchart TD
    A["Identify failing request and control sample"] --> B["Measure on client: DNS, dest IP, TCP/TLS, HTTP"]
    B --> C{"Does client reach first intermediary/destination?"}
    C -- "No" --> D["Check client, local gateway, route, and transit path"]
    C -- "Yes" --> E["Correlate receiving-side logs/capture and request ID"]
    E --> F{"Does intermediary forward properly?"}
    F -- "No" --> G["Check policy, proxy, TLS, upstream, health checks"]
    F -- "Yes" --> H["Check server: listener, app, dependencies, response"]
    D --> I["Place discriminating test on both sides of suspect boundary"]
    G --> I
    H --> I
    I --> J["Record evidence, update hypothesis, re-verify"]
```

**Key takeaway:** the same command yields different results depending on where it runs. `curl` run on a laptop measures laptop → service; `curl` run on a gateway measures gateway → service. The result of a later test does not replace the result of an earlier one.

### 3.1. Client Zone: Determine Actual Configuration and Behavior

Start on the affected machine or container itself. Gather the bare minimum:

- IP address, subnet, default gateway, interface/VPN, and route to the destination IP.
- DNS result from the default resolver; the address that **the application actually selects**.
- Proxy settings, `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` environment variables, hosts file, or DoH config if relevant.
- Failure broken down by stage: DNS resolution, TCP connect, TLS handshake/verification, HTTP status/response.

On Linux (commands available depend on distribution):

```bash
ip -br addr
ip route
ip route get 203.0.113.20
getent ahosts api.example.net
dig api.example.net A +time=2 +tries=1
dig api.example.net AAAA +time=2 +tries=1
env | grep -iE '^(http_proxy|https_proxy|no_proxy)='
```

On Windows PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Resolve-DnsName api.example.net -Type A
Resolve-DnsName api.example.net -Type AAAA
Test-NetConnection api.example.net -Port 443 -InformationLevel Detailed
Get-ChildItem Env:*proxy*
```

The address `203.0.113.20` belongs to the documentation example range; replace it with an actual verified IP. `ip route get` reports the route and source IP the kernel **intends to choose**; it does not confirm downstream forwarding succeeds. `dig` queries DNS its own way, whereas an application may use cache, hosts file, DoH, or a proxy. Therefore, also look at the address used by `curl -v`, the browser, or application logs.

Measure HTTPS from the client with explicit timeouts:

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/orders
```

The timing fields from `curl -w` are **cumulative timestamps from request start**, not independent stage durations. For instance, standalone TLS time on a new connection can be approximated as `time_appconnect - time_connect`, though proxy and connection type must be considered; if there is no TLS, `time_appconnect` may be 0. `code=000` means no valid HTTP status was received, so read the specific error message. On Windows use `curl.exe` and replace `-o /dev/null` with `-o NUL`.

To separate DNS resolution issues from issues at a known IP, run **one isolated test**:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.example.net:443:203.0.113.20 \
  https://api.example.net/orders
```

`--resolve` keeps the hostname in the URL, HTTP Host, and TLS SNI while directing the connection straight to the specified IP. **Check proxy settings first**: when `curl` uses a forward proxy, the specified IP might not be the IP the proxy connects to. A difference between the two tests only suggests the next investigation direction; it does not prove DNS is the root cause.

**Interpreting at the client zone:**

- Only the browser fails while `curl` on the same machine succeeds: prioritize checking browser proxy/trust store/cache/policies/extensions, while ensuring both follow an equivalent flow.
- One machine fails while multiple machines on the same subnet work: raise priority on local config, source IP, identity-based ACLs, endpoint security; do not yet rule out intermittent path faults.
- DNS resolution fails: confirm resolver, cache, and DNS path before concluding the web server is down.
- TCP connect succeeds: confirms only the **TCP segment to the measured IP:port**; does not confirm TLS, HTTP, or upstream.

### 3.2. Transit Zone: Check Reachability and Inspect Packets at Both Ends

Once you know the **actual destination IP** and source IP, inspect routing and the service port. Avoid relying solely on `ping`: ICMP echo may be filtered or rate-limited even when HTTPS works.

On Linux:

```bash
ip route get 203.0.113.20
nc -vz -w 3 203.0.113.20 443
traceroute -T -p 443 203.0.113.20
```

On Windows:

```powershell
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
tracert 203.0.113.20
route print
```

`traceroute -T` requires tool support and may need elevated privileges; `tracert` on Windows uses a different probe type. Hops showing `*` are **not sufficient** to conclude that router drops traffic to the destination: the router might simply not return ICMP TTL exceeded while still forwarding packets. Load-balanced paths can also alter the observed hop sequence.

For TCP, signals must be interpreted accurately:

| Observation at source | Closest meaning | Not sufficient to infer |
|---|---|---|
| Receives SYN-ACK then sends ACK | TCP three-way handshake to that IP:port succeeded | TLS, HTTP, and application data are healthy |
| Receives RST on connect | Some entity replied rejecting/resetting the connection | Definitely the target process generated the RST; a firewall/NAT can also return RST |
| Retransmits SYN, no reply | Did not complete handshake within test window | Definitely firewall blocking; could also be routing, host, loss, ACL, or return path |
| Matching ICMP unreachable | Indicator of forwarding or policy failure | Entire network is down; must inspect ICMP type/code and origin |
| Increasing RTT, retransmissions appear | Delay/packet loss or receiver behavior needing analysis | Immediately pinpointing the exact faulty link from single-end observation |

When operationally authorized, take a **small capture** on both sides of the boundary, scoped by host and port:

```bash
# On an appropriate sender/device
sudo tcpdump -ni any -tttt -c 40 'host 203.0.113.20 and tcp port 443'
```

If server-side analysis is needed, capture on the interface **where traffic actually enters**, recording timestamps, source/dest IPs, source/dest ports, and TCP flags. Remember that NAT/proxies can **rewrite addresses and ports**, so 5-tuples on both sides need not match identically. Matching must also rely on timestamps, NAT mappings, session logs, or request IDs.

For example, if the sender sees repeated `SYN`s while the capture at the destination interface **does not see** `SYN` at that timestamp, the fault lies in the unobserved segment between the two points or in an incorrect capture setup. If the destination receives `SYN` but does not emit `SYN-ACK`, focus on the host firewall, listener state, kernel, and host policies. If the destination emits `SYN-ACK` but the source never sees it, check the **return path** and NAT/asymmetric routing. These conclusions must be corroborated further rather than blaming a device by name from a single capture.

### 3.3. Intermediary Zone: Identify What Proxy/Gateway Receives and Forwards

Intermediary devices/services can act simultaneously as the **destination of the client connection** and the **client of a new connection** to the backend. This boundary is easily confused:

```text
Client --TCP/TLS--> Ingress / reverse proxy --TCP/(TLS)--> Backend
         Flow 1                                  Flow 2
```

A client completing TCP/TLS and receiving HTTP 504 from the gateway **does not prove** the gateway can connect to the backend. You must measure and read logs on both **Flow 1** and **Flow 2**.

Practical questions:

1. Did traffic actually reach the expected gateway? From what IP/identity was the request logged? Is there an end-to-end request ID?
2. What policies did the gateway apply (ACL, WAF, authentication, rate limit)? Was the response cached or generated at the gateway itself?
3. Do hostname, SNI, HTTP Host, and routing rules lead to the right upstream? Which backend node was selected?
4. Did the gateway open a connection to the upstream? What are the timeout, retry, circuit breaker, connection pool, and health check settings?
5. Do gateway logs report `connect timeout`, `read timeout`, `connection refused`, or `upstream closed connection`? These errors occur at different stages.

Common status codes:

| Code / symptom | What can be observed | What to check next |
|---|---|---|
| HTTP 407 | Proxy requires authentication at the proxy hop | Forward proxy config and permissions; do not mistake for target application error |
| HTTP 502 | Gateway/proxy received no valid response from upstream or hit a communication error | Error log, connect/reset, upstream TLS, Host/SNI, selected backend |
| HTTP 503 | Responding component reports temporary inability to serve request | Health checks, upstream pool, overload, maintenance, quota; identify issuing component |
| HTTP 504 | Gateway/proxy timed out waiting for upstream response in a stage | Gateway→backend connectivity, timeouts, processing latency, logs and traces |
| TLS alert or certificate error | Failure at the observed TLS hop | TLS termination point, SNI, certificate, CA, and hostname at that exact hop |

HTTP codes have standard general meanings, yet **how gateways are configured to emit them varies**. Never treat `502 = dead backend` or `504 = broken network` without reading the issuing component and upstream details.

To test TLS on the client→gateway edge:

```bash
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error -brief </dev/null
```

Depending on the OpenSSL installation, certificate verification depends on the runtime environment’s trust store; note the environment and exact verification error. If the gateway terminates TLS and opens TLS to the backend, test **upstream TLS via a separate check from the gateway side** using the expected SNI and CA. Never disable TLS verification and consider the system fixed.

For logs, stitch the story together using **request ID**: status returned to client → gateway access log → upstream selection record → backend log. Watch out for clock skew, request IDs overwritten after proxies, retry mechanisms generating multiple upstream requests, and requests blocked at the gateway leaving no backend log.

### 3.4. Server Zone: Separate Host, Listener, Application, and Dependency Faults

Reaching the server’s interface does not equal reaching the application. Check from the outside in:

1. Does the host receive packets on the right IP/port? Is the return-path route appropriate?
2. Is a process listening on the expected port, bound to the right interface/address?
3. From loopback, does the endpoint respond? From **another** machine in the same network zone, does it respond?
4. Did the application receive the request? Is slowness in internal processing, database, queue, outbound DNS, or a dependency?
5. Are there signs of resource exhaustion, file descriptor errors, backlog overflow, connection pool exhaustion, or restarts at the failure timestamp?

On a Linux host running an application on port 8080:

```bash
ip -br addr
ip route
ss -lntp '( sport = :8080 )'
curl -sS -i --connect-timeout 2 --max-time 8 \
  -H 'Host: api.example.net' http://127.0.0.1:8080/health
```

If the app only binds `127.0.0.1:8080`, loopback tests succeed while connections from the gateway to the server’s network IP fail. Conversely, binding `0.0.0.0:8080` only indicates a listener exists on relevant IPv4 interfaces; it does not guarantee firewalls or routes permit remote access.

On systemd-based hosts, if appropriately authorized:

```bash
systemctl status api-service --no-pager
journalctl -u api-service --since '2026-12-08 09:00:00' --until '2026-12-08 09:30:00' --no-pager
```

`api-service` and the time range are examples; replace with actual service and timestamps. In containers/Kubernetes, `127.0.0.1` refers to the loopback of the **network namespace** running the command: commands inside a container/pod and commands on the host may traverse different paths. Always document where the test ran and avoid inferring across wrong namespaces.

If loopback returns 200 while calls from the gateway time out, prioritize host ingress, bind IP/port, network policy, routing, NAT, and firewall; if the gateway connects via TCP but requests are slow, inspect processing logs/traces and application dependencies. HTTP 200 from `/health` only proves that endpoint replies under test conditions; it does not confirm all business flows or databases are healthy.

## 4. Isolation Matrix: Which Test Distinguishes Which Zone?

| Initial symptom and evidence | Next discriminating test | Priority zone if result matches |
|---|---|---|
| One app fails while another tool on the same machine works | Compare target IP, proxy, SNI, cert trust, HTTP version, and headers between tools | Client / application |
| Timeouts from VPN, works from external network | Record source/dest IP, route, NAT, TCP SYN at both ends; inspect source-based ACLs | Transit or intermediary policy |
| Internal DNS returns different IP than public DNS | Verify split DNS design, **actually used** IP, test pinned IP under controlled conditions | DNS / client / target orchestration; different IP is not automatically wrong |
| TCP/443 succeeds, TLS handshake fails | Read certificate error, SNI, CA, protocol, and TLS termination point | Client TLS or TLS-terminating device/host |
| TLS succeeds, HTTP 403 from WAF | Inspect policy, rule ID, request ID, headers, and issuing component | L7 intermediary, then evaluate policy validity |
| HTTP 504 from gateway, request ID shows upstream timeout | Test gateway→upstream, check gateway/backend logs/captures in same window | Connectivity/app on intermediary→server hop |
| TCP to backend refused and host has no listener | Check process and bind address on backend | Server / process |
| Backend loopback is fast; gateway→backend is fast; full request still slow | Match actual request, gateway timing, body/headers, dependencies, load | Possibly gateway or an application flow not yet tested equivalently |

What matters is that **each test can eliminate at least one hypothesis**. If you run a command without knowing which outcome leads to which investigation branch, redesign the test.

## 5. End-to-End Walkthrough: Intermittent HTTP 504

### 5.1. Hypothetical Context

System architecture:

```text
Office / VPN ----> HTTPS gateway 203.0.113.20:443
                         |
                         +----> backend A 10.30.0.11:8080
                         |
                         +----> backend B 10.30.0.12:8080
```

Office users report `GET /orders` occasionally returns HTTP 504 after 5 seconds. Users outside VPN rarely see the error. IPs belong to documentation and private ranges; all logs and metrics below are **hypothetical data used to learn reasoning**.

### 5.2. Ordered Evidence Gathering

| Timestamp | Vantage point | Hypothetical observation | Scoped conclusion |
|---|---|---|---|
| 09:10–09:12 ICT | VPN client and control client | VPN fails 4/12 times; non-VPN fails 0/12 times | Difference by source group or request distribution; 12 samples are still small |
| 09:13 ICT | VPN client | DNS picks `203.0.113.20` on both good/bad runs; TCP and TLS succeed on 504 runs | Failing runs still reach gateway TLS/HTTP termination; deprioritize client→gateway DNS/TCP/TLS |
| 09:14 ICT | VPN client | One run returns `504` after 5.03 s, header `x-request-id: ex-204` | Code comes from HTTP layer; have identifier to trace backward |
| 09:14 ICT | Gateway | `ex-204` routed to backend B, logs `upstream connect timeout`; runs to A succeed | Isolates gateway→B flow, drop point unknown |
| 09:15 ICT | Gateway | TCP connect to B:8080 times out; to A:8080 succeeds | Difference lies in hop/termination at B |
| 09:16 ICT | Captures on gateway and B | Both show SYN from gateway entering B:8080; B emits no SYN-ACK | Packet reached captured interface on B; inspect host stack, ingress policy, and listener |
| 09:17 ICT | Backend B | Listener exists on `0.0.0.0:8080`; host firewall logs DROP matching gateway source, dest B:8080, and SYN timestamp | Matching request/tuple/time strongly supports host B firewall blocking connection |

**Conclusion after the check sequence:** client→gateway path and TLS completed on the 504 attempts. The gateway chose B but could not open TCP to B. SYN arriving at B’s interface, absence of reply, and host B firewall logs matching tuple/timestamp provide strong evidence of an ingress policy on B. Only **after** confirming the corresponding rule is active should it be named the confirmed cause for these attempts.

If firewall logs were missing or capture on B were unreliable, the conclusion would have to stop at **“TCP to B did not complete; further investigation needed on host B or return path”** without naming the firewall.

### 5.3. Before/After Remediation Separation

Once operations confirms this is an erroneous rule, all changes must follow system change management. Verification tests include:

- Gateway establishes TCP to **both A and B** consistently across multiple timeout-bounded attempts.
- Backend B logs real requests and returns valid HTTP, not merely an open port.
- VPN client re-runs the same `GET /orders`, recording target IP, status, latency, error rate, and request ID; non-VPN control still works.
- Monitor over a duration long enough relative to the initial incident; confirm no new 504s from upstream B and no regressions on upstream A.

A single 200 response is not enough to confirm an intermittent fault is resolved.

## 6. Edge Cases That Easily Mislead Fault Location

### 6.1. TCP Connects, but Server Receives No HTTP Request

The request may be blocked before reaching the application: TLS terminates at the gateway, WAF rejects it, proxy fails reading the body, Host/SNI mismatches, or a cache serves the response. Verify TCP/TLS termination points and inspect the **access logs of the exact component**. Absence of backend logs is only meaningful once you verify logging works and correlate timestamps/identifiers.

### 6.2. Ping Fails While Web Works Normally

Some systems block ICMP echo or do not return TTL-expired messages. Test the application port and protocol; do not treat asterisks in `tracert` as proof the path is broken at that hop.

### 6.3. Works Sometimes, Fails Sometimes

Identify **which IP, backend, IPv4/IPv6 stack, fresh or reused connection, and proxy** each attempt used. Per-node behavior differs sharply from route-wide randomness. A control sample should include timestamps and enough attempts, while capping request count to avoid straining an already overloaded system.

### 6.4. Backend Works on Loopback While Gateway Times Out

A `127.0.0.1` check does not exercise NIC ingress or network namespace boundaries. Check listener bind address, host firewall, container policy, ingress, return routing, and whether the gateway connects to the right IP/port. Avoid jumping to “backend app error” before verifying TCP to the external interface.

### 6.5. HTTPS Certificate Fails After Changing Proxy

Each TLS hop has its own CA chain, SNI, and hostname verification. If TLS interception is legitimately deployed by the organization, clients may see a proxy-issued certificate; cross-check configuration and trust policy. **Never use `-k`/`--insecure` as a solution**, because it disables certificate verification and alters the nature of the test.

### 6.6. Requests Traverse NAT or Asymmetric Routes

Both ends of the path may see **different source IPs/ports**. NAT mapping/flow logs or forwarding device records are needed to correlate connections. If the server sends SYN-ACK yet the client never receives it, inspect the return path; do not claim the server connected successfully merely because it emitted a reply.

### 6.7. QUIC/HTTP/3 or Non-TCP Protocols

`nc` commands targeting 443/TCP only check TCP; they do not verify UDP/443, QUIC, or HTTP/3 sessions. Confirm which protocol the client actually uses and pick matching tools/captures—for instance, checking HTTP version negotiation in `curl -v` or the browser. If forcing HTTP/1.1 to isolate, explicitly note **that it tests a different protocol**.

## 7. Handover-Ready Fault Isolation Log Template

A scientific conclusion needs **evidence provenance**: who measured, where, when, what command, raw output, and what was/was not proven. Example log entry:

```text
Incident: api-orders intermittent HTTP 504
Time: 2026-12-08T09:14:02+07:00 (UTC+07:00)
Request: GET https://api.example.net/orders
Client: vpn-client-17 | client IP: [redacted]
Resolved/connected IP: 203.0.113.20:443
Proxy/VPN/HTTP: no forward proxy / VPN on / HTTP/1.1
Result: HTTP 504, 5.03 s, x-request-id=ex-204
Client evidence: DNS success, TCP success, TLS verified, HTTP gateway 504
Gateway log: ex-204 -> upstream 10.30.0.12:8080, connect timeout
Gateway test: TCP to B timeout; to A success
Backend B: SYN received; firewall DROP matches gateway source and port 8080
Assessment: failure isolated to gateway->backend B ingress policy
Next action: review exact rule, authorized correction, repeat both client tests
```

Retain raw logs per organizational access rules, protecting tokens, cookies, sensitive addresses, and customer data. Machine clocks must be synchronized; if skewed, note the offset so events are not misordered. When taking packet captures, bound duration, protocol, and packet count; capture packets and inspect logs only on systems where operationally authorized.

A good three-sentence conclusion template:

1. **Proven:** “Request `ex-204` completed TLS with the gateway, which returned 504 and logged an upstream connect timeout to B.”
2. **Not yet confirmed:** “Whether other failures share the same rule; consistent time-series results are still needed.”
3. **Next check:** “Correlate the DROP rule against fresh attempts and verify recovery from both gateway and client.”

## 8. Self-Practice

**Exercise 1 — Only one client fails.** Laptop A accesses `https://portal.example.net` and receives proxy error `407`; laptop B on the same Wi-Fi receives HTTP 200. `curl` on A with current proxy settings also returns 407. What is the best conclusion and next test?

**Suggested answer:** Traffic reached a forward proxy requiring authentication, so prioritize checking A’s proxy config and access permissions, distinguishing an organization-mandated proxy from a misconfigured one. Check proxy URL, identity/session, and proxy logs rather than concluding the Internet or target web server is broken. Do not unilaterally bypass a policy-required proxy.

**Exercise 2 — Client reaches gateway fine, but backend receives no SYN.** Client gets 504; gateway logs `connect timeout` to `10.30.0.12:8080`; gateway capture shows multiple SYNs while backend B capture sees no SYN. Has a blocking firewall been identified?

**Suggested answer:** **No.** Assuming the capture used the right interface, timestamp, and filter, the fault may lie in an unobserved forwarding segment between gateway and backend, including route/NAT/ACL; or the capture point itself may be wrong. Verify actual path, interfaces, and NAT mappings, then capture logs/packets on both sides of the suspect point.

**Exercise 3 — Loopback is fast, outside is slow.** `curl http://127.0.0.1:8080/health` on the host returns 200 in 20 ms; `nc` from the gateway to `10.30.0.12:8080` times out. Why can you not conclude the application’s database is slow?

**Suggested answer:** The gateway test failed before TCP connect completed, meaning it never reached business logic processing. Check listener bind IP, interface, host firewall, network policy, and return routing first. Loopback results only prove the process can answer over loopback.

**Exercise 4 — 200 mixed with 504.** The gateway has two backends, and the client cannot see backend names. Which fields must you add to identify a per-node error?

**Suggested answer:** Record timestamp, request ID, HTTP status, duration, hostname, and destination IP on the client; on the gateway look up the request ID to retrieve upstream address, upstream status, connect/response times, and retries. Group errors by upstream instead of only counting service-wide HTTP codes.

## 9. Pre-Closure Checklist

- [ ] Fault description is clear: users, source, destination, protocol, frequency, time, impact.
- [ ] Actual path diagram exists with known TCP/TLS/HTTP termination points; proxy/CDN/gateway/backend are distinguished.
- [ ] Results collected from failing machine **and** equivalent control case.
- [ ] Client DNS resolver, destination IP, route, proxy/VPN, IPv4/IPv6, and HTTP version are known.
- [ ] Correct protocol/port tested; TCP faults are not inferred solely from `ping` or a single `traceroute` hop.
- [ ] If packet loss is suspected, two measurement points were compared with NAT and return routing considered.
- [ ] If a gateway is involved, request IDs, ingress logs, upstream logs, and backend logs were correlated where possible.
- [ ] If backend is suspected, listener, host firewall, HTTP app, and dependencies were separated.
- [ ] Conclusions clearly separate evidence, open hypotheses, and test time windows.
- [ ] Changes were verified with before/after metrics on both failing and control groups, especially for intermittent faults.

Fault isolation capability depends not on how many commands were run, but on **which investigation directions each test rules out**. By measuring consistently across client, transit, intermediary, and server, operations teams can hand off incidents to the right component, preserve traces, and fix verified causes rather than changing settings by guesswork.
