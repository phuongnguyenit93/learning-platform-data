# Choosing Between Bottom-Up, Top-Down, or Divide-and-Conquer

## 1. One Incident, Many Ways to Start Diagnosing

In network operations, the statement “cannot access the application” may originate from Wi-Fi, IP configuration, routing, DNS, access filters, TCP connections, TLS handshakes, proxies, HTTP, or the application itself. If you try changing DNS, rebooting a router, or adjusting a firewall before gathering evidence, you can erase traces and introduce additional faults.

**Fault isolation** is the process of progressively reducing the number of components that could cause an error using tests capable of discriminating between hypotheses. The three foundational strategies of the **NETWORK_TROUBLESHOOTING** module are:

1. **Bottom-up:** verify the connectivity foundation first, then move gradually up to protocols and the application.
2. **Top-down:** start with the actual failing application behavior, then decompose backward through network dependencies.
3. **Divide-and-conquer:** select a checkpoint with high splitting value between source and destination, or between groups of protocol layers; use the result to narrow the scope of subsequent checks.

All three serve one goal: **observe → hypothesize → measure → eliminate or confirm → narrow the fault domain**. No single strategy is always right for every incident.

### After this lesson, you will be able to

- Choose and explain why to use bottom-up, top-down, or divide-and-conquer in a specific situation.
- Map the dependency path from the user device to the service, identifying intermediate verification points.
- Use DNS, IP/routing, TCP, TLS, and HTTP tests to determine **which step is already working** and **which step remains unproven**.
- Avoid confusing ICMP response loss with loss of application traffic forwarding capability.
- Deliver conditional conclusions and a report template that can be handed off across on-call shifts.

## 2. Before Choosing a Strategy: Precisely Define the “Fault”

Separate **symptoms**, **impact scope**, and **evidence** right from the start.

For example, “VPN is broken” is a premature judgment. Replace it with:

> From 14:05–14:19 (UTC+7), 12 users at branch B accessing https://app.example.com/health over VPN experienced timeouts; the same URL from the datacenter network returned HTTP 200. Pinging the gateway at the branch succeeded, and TCP/443 connectivity from the branch to the service IP is currently under inspection. The failing segment has not yet been identified.

An initial incident ticket should answer:

| Question | What to record | Why it is needed |
| --- | --- | --- |
| What is failing? | Name resolution failure, connection failure, TLS failure, HTTP 5xx, slow response, incomplete download | Each symptom points to a different layer to inspect. |
| Who is affected? | One device, one VLAN, one branch, all users, or only one group of accounts | Avoid investigating the entire system when the fault belongs to a single scope. |
| Which application? | One hostname/URL or all services; does it depend on proxy/VPN/CDN | Identify the true destination and path. |
| When? | Start time, duration, timezone, frequency, recently deployed changes | Find correlations with load, configuration events, and logs. |
| What is the control? | A normally working machine, another network, another protocol, the same destination | Control measurements help distinguish hypotheses. |
| How was it measured? | Source/destination, protocol/port, tool, sample count, load conditions, measurement time | Allows others to reproduce the test. |

**Distinguish “no error observed” from “cause ruled out.”** A single successful ping only confirms probe responses at that moment; it does not prove that DNS, TLS, or HTTP is working.

Nor is the path a simple linear chain in every application. For example, an HTTPS request has a **DNS resolution branch**, a **data connection branch**, and may pass through a **VPN, proxy, load balancer**, or downstream backend services:

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS resolver"]
    D --> A["Returns IP address"]
    A --> C
    C --> L["Wi-Fi/Ethernet, IP, gateway"]
    L --> N["LAN / VPN / Internet"]
    N --> P["Firewall / proxy / load balancer"]
    P --> H["TCP + TLS + HTTP"]
    H --> S["Application / dependent services"]
~~~

The diagram above only depicts **logical dependencies**. DNS may travel over a different network or use cache; TCP/TLS may be terminated at a reverse proxy; the client may prefer IPv6 over IPv4; outbound and return traffic may follow two different routes. Therefore, you must check the **actual path** rather than assuming every request follows a single exact route.

## 3. The Three Strategies and When to Choose Each

| Strategy | Starting point | Best suited when | Advantages | Risks if applied mechanically |
| --- | --- | --- | --- | --- |
| **Bottom-up** | Link/Wi-Fi/NIC → IP/gateway → routing → DNS/TCP → TLS/HTTP | Multiple applications fail together, device has no IP, local network loss, signs of foundational connectivity failure | Finds infrastructure faults early; each step has clear pass/fail criteria | Wastes time checking low layers when only one application endpoint is failing. |
| **Top-down** | Application behavior → HTTP/logs → TLS/TCP → DNS/IP | A single URL/API or function fails, HTTP returns 4xx/5xx, UI is slow while general network is normal | Stays close to user impact, leverages logs/request IDs | May waste effort debugging backend when the entire access network has an issue. |
| **Divide-and-conquer** | Test boundaries between domains or layers to halve hypotheses | Long path, multiple managing teams, reliable observation points available, need to isolate client/network/server side | Reduces number of tests and helps route to the right team | Easy to misjudge when tests from two sides are not equivalent or path is asymmetric. |

### Quick Selection Rules

- **No link, missing IP address, multiple services down simultaneously:** usually start **bottom-up**.
- **Foundational connectivity is healthy, only one business flow/URL is slow or returns errors:** usually start **top-down**.
- **Multiple hops requiring responsibility isolation (LAN → firewall → VPN → proxy → server):** usually choose **divide-and-conquer**, using a reliable intermediate verification point.
- **Scope unknown:** run a few low-cost orienting tests (source/destination, gateway, name resolution, TCP port, HTTP endpoint), then pick the direction most likely to eliminate the largest number of hypotheses.

Strategies can **shift during the investigation**. For example, top-down reveals a TCP timeout; from there switch to bottom-up on the failing device, or bisect at the VPN gateway. There is no need to stick to an approach solely because it was chosen initially.

~~~mermaid
flowchart TD
    A["Record symptoms, scope, time, and control"] --> B{"Signs of foundational connectivity loss or multiple apps failing together?"}
    B -->|Yes| C["Start bottom-up"]
    B -->|No| D{"Is the fault focused on a specific URL, function, or app response?"}
    D -->|Yes| E["Start top-down"]
    D -->|Unclear| F["Pick a path-splitting checkpoint"]
    C --> G["Gather evidence, eliminate hypotheses"]
    E --> G
    F --> G
    G --> H{"Is the fault domain isolated?"}
    H -->|No| I["Choose next discriminating test or switch strategy"]
    I --> G
    H -->|Yes| J["Confirm with logs/capture/counters and re-verify"]
~~~

## 4. Bottom-Up Strategy: Verify the Foundation First

Bottom-up proceeds from physical connectivity and the link layer upward to the components that rely on them. The idea is that if a prerequisite has already failed, testing dependent components above it can be hard to interpret.

### 4.1. Access and Link Layer

Check observable signs first, such as:

- Does the device have an Ethernet link? Is the switch port down, or showing abnormal errors, discards, or speed/duplex changes?
- For Wi-Fi: is the device connected to the right SSID/VLAN? Did signal, retries, roaming, or channel utilization change right when the fault occurred?
- Does the error appear on one NIC or all devices on the same access point/switch? Is there a control machine plugged into the same network?

Use information from the client, switch, and AP when authorized to access them. **Do not infer a fault from a single incrementing counter:** look at rates, trends over time, and correlation with symptoms.

On Windows PowerShell:

~~~powershell
Get-NetAdapter
Get-NetIPConfiguration
~~~

On Linux:

~~~bash
ip -br link
ip -br addr
~~~

These are status-reading commands and do not modify configuration. When Wi-Fi shows a link but communication is intermittent, continue measuring to the gateway and compare against an Ethernet-connected machine, rather than treating “connected” as proof of a healthy network.

### 4.2. IP Address, Gateway, and Routing

Once the link is active, verify the **IP/prefix**, default gateway, and selected route:

~~~powershell
# Windows PowerShell
Get-NetIPConfiguration
Get-NetRoute
~~~

~~~bash
# Linux
ip -br addr
ip route
ip route get 198.51.100.40
~~~

The address **198.51.100.40** is an example address from the documentation range; replace it with an actual destination IP authorized for testing. Check whether the source and gateway match the expected VLAN/VPN, whether the route selects the wrong interface, and whether VPN policies create an unexpected path.

Use ping to check ICMP responses at points permitted to reply. On Windows:

~~~powershell
ping -n 20 192.0.2.1
ping -n 20 198.51.100.40
~~~

On Linux/macOS:

~~~bash
ping -c 20 192.0.2.1
ping -c 20 198.51.100.40
~~~

In the examples above, **192.0.2.1** is an illustrative gateway. Record packets sent/received, RTT, timestamp, and load conditions. If the gateway does not reply to ICMP, verify policy and gather alternative evidence: ARP/neighbor table, counters, or actual service traffic. **An unpingable gateway is not sufficient to prove the gateway is not forwarding packets.**

When checking a path across multiple routers, you can use:

~~~powershell
# Windows
tracert 198.51.100.40
~~~

~~~bash
# Linux (when installed and permitted)
traceroute 198.51.100.40
~~~

Traceroute uses TTL probes; asterisks or RTT at a hop only reflect **probe responses**, not directly the packet loss rate of application traffic. Routers may rate-limit ICMP; probe packet paths may not match TCP/443 exactly due to ECMP, policy, or NAT.

### 4.3. DNS: A Dependency Separate from the Data Path

An application accessed by **domain name** needs a valid name resolution result. DNS can be checked early or after IP depending on symptoms; do not rigidly force DNS into the OSI layer order.

~~~powershell
# Windows PowerShell
Resolve-DnsName -Name app.example.com -Type A
Resolve-DnsName -Name app.example.com -Type AAAA
~~~

~~~bash
# Linux/macOS, if dig is available
dig app.example.com A
dig app.example.com AAAA
~~~

Compare the failing machine with the control machine: resolver in use, A/AAAA results, response time, TTL/cache, NXDOMAIN or SERVFAIL errors, and VPN/split DNS conditions. A valid DNS answer **does not prove TCP to the returned address works**; conversely, succeeding at pinging an IP while failing name lookup points to a fault in the DNS branch. For applications using CDN/load balancing, different IPs across measurement points can be valid behavior.

### 4.4. TCP Connection, TLS, and HTTP Requests

Test TCP to the service’s exact **host and port**:

~~~powershell
# Windows PowerShell
Test-NetConnection -ComputerName app.example.com -Port 443
~~~

~~~bash
# Linux/macOS, if netcat is available
nc -vz -w 5 app.example.com 443
~~~

A successful TCP connect proves a TCP connection can be established to that endpoint under test conditions; it does **not** confirm that TLS certificates, HTTP, application authorization, or business operations succeeded. A failed TCP connect may be caused by routing, ACLs, firewalls, nothing listening at the destination, load balancing, or protection policies.

Next, run an actual HTTPS request:

~~~bash
curl --connect-timeout 5 --max-time 15 -sS -o /dev/null \
  -w 'code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

On Windows use **curl.exe** (to avoid the alias in older PowerShell versions):

~~~powershell
curl.exe --connect-timeout 5 --max-time 15 -sS -o NUL -w "code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" https://app.example.com/health
~~~

The timing fields in curl are **cumulative milestones from the start of the request**. For example, time_appconnect = 0.10 s and time_starttransfer = 1.20 s mean roughly 1.10 s from TLS completion to the first byte, **not** adding 0.10 + 1.20. With reused connections, proxies, or caches, some milestones may not represent a fresh handshake. Always record the HTTP code and test the exact URL relevant to the expected business action.

**Stopping condition for bottom-up:** a specific point where failure begins has been identified, e.g., link down → no IP; IP/route healthy → cannot connect TCP to a destination; TCP succeeds → TLS handshake fails; TLS succeeds → HTTP 503. Then switch to detailed tests **right at the fault boundary**, avoiding mechanically re-testing every layer.

## 5. Top-Down Strategy: Start from Application Behavior

Top-down works well when **general network connectivity appears normal**, yet only a specific application, URL, or action fails. Start with a reproducible request and observe its processing chain.

### 5.1. Record Symptoms at the Application Layer

Answer concrete questions:

- Was an **HTTP status code** received? 401/403 may relate to authentication/authorization or a security layer, 404 to routing/resources, 429 to rate limiting, and 502/503/504 to proxy/gateway/backend. An HTTP code indicates which component responded if corresponding logs and headers exist; it **does not by itself identify the root cause**.
- Does the failure happen during **login**, **request submission**, **waiting for the first byte**, **data transfer**, or **UI rendering**?
- Is there an application request ID/correlation ID or error code? Does only one account or tenant fail?
- Do other endpoints on the same hostname work? Can the same request, permissions, and payload be reproduced from a control machine?

For example, an API returns HTTP 503 for one group of requests while the /health endpoint returns 200: you cannot conclude from the health check that the entire application is healthy. You must compare the state of the **affected user function** and its corresponding dependencies.

### 5.2. Use Per-Phase Timings and Logs

Separate the stages:

| Observation | What to check next |
| --- | --- |
| Unable to resolve name | Resolver, records, VPN split DNS, cache, DNS policy |
| DNS returns address but TCP times out | Route, ACL/firewall, proxy, destination address/network zone, listening service |
| TCP succeeds, TLS fails | Certificate, SNI/hostname, trust chain, version/cipher, proxy/TLS termination, system clock |
| TLS succeeds, HTTP returns 502/503/504 | Proxy/gateway, upstream, backend pool, timeout, server resources, logs |
| HTTP 200 but operation is slow | TTFB, payload size, DB queries, cache, host load, browser processing |
| Only specific user/tenant fails | AuthN/AuthZ, data configuration, policy, quota, backend mapping |

For example, curl measures DNS = 0.012 s, TCP = 0.040 s, TLS = 0.090 s, TTFB = 1.260 s, total = 1.300 s. This hypothetical data shows the wait after connection is worth inspecting. If logs for the same request ID record a DB query taking 1.05 s, the server-side processing hypothesis is stronger than “high network latency.” You still need to cross-check gateway logs, tracing, and load status to confirm.

If you have log access, correlate **timestamps in the same timezone**, **request ID**, **hostname/endpoint**, **status code**, and **latency**. Avoid drawing conclusions from a single log line belonging to a different request; multiple layers of reverse proxies or microservices have different clocks and measurement boundaries.

### 5.3. When to Move Down to Lower Layers?

Move down to network layers when application evidence points to a **connection/setup failure**:

- DNS lookup fails → inspect policy and path to the resolver.
- TCP connect timeout/retransmissions → inspect IP routes, ACLs, intermediate connections, and network metrics.
- TLS alert or certificate error → inspect SNI, CA chain, versions, TLS termination point, and certificate changes.
- HTTP 5xx while backend logs show no request → inspect ingress/load balancer and the proxy → upstream path.

**Do not add certificate-verification bypass options** just to “push past it”: that alters test conditions and can mask the real cause. If you need to separate DNS issues from the TCP path, you can use curl’s `--resolve` option with a verified IP while keeping the original hostname for SNI/Host; document clearly that this is a controlled test because it can bypass normal DNS/CDN routing.

## 6. Divide-and-Conquer Strategy: Test at High-Value Boundaries

Divide-and-conquer is often explained via **binary search**: instead of testing every point end-to-end, measure at a midpoint and pick the suspect half. In real networks, you must understand precisely **what is being divided**.

### 6.1. Divide by Protocol Layer Groups

If the browser reports “unable to connect,” you can ask a question at the middle layer:

1. **Does TCP/443 to the right address/hostname connect successfully?**
2. If **no**, prioritize hypotheses around IP/routing/ACL/firewall/service listener, then pick another boundary test.
3. If **yes**, prioritize TLS/HTTP/application; execute an HTTPS request and examine the result.
4. If **TLS fails**, investigate certificate/SNI/proxy; if **TLS succeeds but HTTP returns 5xx**, move to gateway/backend logs.

The split point is **an observable condition** (TCP connect succeeds), not an absolute claim that everything “below layer 4” is flawless. A successful TCP connection does not rule out transient faults, failures with large payloads, alternate flow paths, or MTU issues.

### 6.2. Divide by Network Segment and Administrative Domain

Suppose the connection path is:

~~~mermaid
flowchart LR
    C["Branch client"] --> G["LAN gateway"]
    G --> F["Branch firewall"]
    F --> V["VPN/WAN link"]
    V --> P["DC proxy"]
    P --> A["Application"]
~~~

Potential checkpoints include the LAN gateway, firewall, remote VPN endpoint, proxy, and server. Prioritize checkpoints **between two administrative domains** that can be tested from both sides and have independent telemetry (flow logs, interface counters, synthetic probes, tracing).

A viable bisection workflow:

1. **Prove the failure end-to-end:** the branch client sends an actual HTTPS request to the application and records the outcome.
2. **Test from the destination side:** from an authorized test host near the proxy/app, send the **same request** under equivalent conditions. If the destination side succeeds while the source fails, the differing segment usually lies before that test point or within configuration differences between the two vantage points.
3. **Pick a midpoint boundary:** compare client-to-gateway/firewall against counters/flows at the VPN endpoint; if an active probe exists on the far side of the VPN, test the same IP/port/URL to bisect further.
4. **Iterate purposefully:** each step should eliminate a clear category of causes. Stop once a domain is narrow enough to inspect captures/logs/counters.

Example:

| Checkpoint | Example result | Provisional meaning |
| --- | --- | --- |
| Branch client → app HTTPS | Timeout | Reproduces the fault |
| Synthetic agent at DC → same app HTTPS | HTTP 200 | DC side **can** serve the request under agent conditions |
| Client → LAN gateway | Valid link/IP, traffic exchanged | Rules out basic LAN access faults |
| Branch firewall → remote VPN endpoint | Tunnel reports up; flow logs show no expected TCP/443 session | Investigation points to policy/route/observation point before or at firewall |
| On client: route to app IP | Selects an interface different from expected VPN | Concrete evidence for misrouting hypothesis; confirm with packet trace/flows |

**A tunnel reporting “up” is not enough to prove application traffic actually traverses the tunnel.** Likewise, TCP/443 succeeding from the DC does not mean the issue definitely lies on the WAN: the two sources might use different DNS, backend IPs, ACLs, and egress paths.

### 6.3. Conditions for Meaningful Bisection

The strategy only saves time when the intermediate test can cleanly **classify** hypotheses:

- Both sides measure the exact same protocol/port and destination **or** know precisely which difference is being controlled.
- Actual visibility exists at the boundary; you know whether the device responds to probes.
- Same incident time window, same request type, with clear source/destination.
- Path is stable enough to reason about; if ECMP, NAT, proxy, or asymmetric routing exists, inspect per-flow.
- Do not assume only a single fault exists when evidence shows multiple components degrading together.

**“Pinging an intermediate hop” is not valid bisection** if that hop blocks ICMP. Traceroute/mtr provides supporting hints, but does not give the “first half definitely good / second half definitely bad” property of pure binary search.

## 7. Decision Table by Symptom Type

| Initial symptom | Initial priority | First discriminating test | Next step based on result |
| --- | --- | --- | --- |
| Machine just changed location, cannot reach any service | Bottom-up | Link, VLAN/SSID, IP, gateway | If IP is wrong: check provisioning/config; if IP is right: verify routes and service reachability |
| Only one URL returns HTTP 504, others are normal | Top-down | Reproduce exact URL; check status, TTFB, request ID/gateway logs | Check upstream timeout, backend pool, application timing |
| One branch cannot open app, other DCs work | Divide-and-conquer | Compare same request from branch and DC; measure at VPN/proxy boundary | Narrow LAN/VPN/WAN/ingress domain and move to corresponding logs/captures |
| Pinging external Internet works, browser shows certificate error | Top-down | Inspect TLS error, hostname/SNI, chain, and system time | Check cert, TLS proxy, and endpoint; do not change DNS arbitrarily |
| All apps over Wi-Fi are intermittent while Ethernet is normal | Bottom-up | Gateway RTT/loss at same time; Wi-Fi retries/roaming | Focus on wireless access layer, correlate with AP load |
| TCP/443 works from LAN, fails over VPN | Divide-and-conquer | Compare route, source IP, firewall/VPN flows, NAT, and ACL | Pick verifiable boundary between LAN/VPN/destination |
| Large file downloads are slow while small requests are fast | Data-driven, usually top-down then segment | Connect vs transfer time, per-direction throughput, retransmissions | Check congestion, MTU/PMTUD, server/disk, rate limiting |

If unsure of the strategy, pick a test that is **safe, read-only, and capable of changing your decision**. You do not have to run the entire tool list before isolating the fault.

## 8. End-to-End Example A — No Access After Switching Wi-Fi

**Context:** a laptop switched from Ethernet to Wi-Fi, then could not reach internal pages, email, or the timekeeping system. Another laptop on Ethernet worked normally.

**Choice:** **bottom-up**, because the fault affects multiple services and coincides with a link change.

**Hypothetical measurement chain:**

1. Inspect adapter: Wi-Fi connects to the expected SSID but receives an IP in the guest range without access to the internal network.
2. Compare IP/gateway/VLAN config with a working corporate Wi-Fi machine; confirm the laptop is in a different network group.
3. Check SSID/access-group policy from the authoritative management system; inspect authentication and VLAN assignment logs.
4. After the responsible team corrects access mapping per procedure, re-verify IP/route, open TCP/443, and access the previously failing apps.

**Evidenced conclusion:** network segmentation configuration for the Wi-Fi connection did not match internal access requirements. The conclusion comes from IP/VLAN, policy, and logs—**not** from “ping didn’t work so Wi-Fi is weak.”

**Lesson on choosing direction:** starting with curl HTTP here would merely return timeouts across all apps. Checking link, IP, and VLAN separates hypotheses faster.

## 9. End-to-End Example B — API Slow Only for One Operation

**Context:** users report order search takes 2–3 seconds, while the home page and login work normally.

**Choice:** **top-down**, because the symptom is isolated to a single application operation.

**Hypothetical measurement chain:**

1. Record exact search endpoint, input data, request ID, timestamp, and application-side latency percentiles.
2. Curl on the same endpoint measures: DNS 0.010 s; TCP 0.042 s; TLS 0.096 s; TTFB 2.100 s; total 2.140 s.
3. Server trace for the same request ID shows the database query step takes roughly 1.85 s; HTTP 200 upon completion.
4. Compare the same query during normal periods and analyze the DB query plan/resources per the application team’s procedure.

**Provisional conclusion:** latency lies primarily in the application phase waiting for the first byte; trace data links the symptom to the query. Checking IP/routing across the entire network first adds less value than inspecting the specific request.

**Note:** high TTFB alone does not prove the DB is slow; in this case, **application tracing** provides the confirming evidence for the investigation direction.

## 10. End-to-End Example C — Only Branch B Cannot Open the Application

**Context:** branch A and DC can access the HTTPS system; branch B times out starting at 10:00. Branch B can still browse several public websites.

**Choice:** **divide-and-conquer** at the LAN → VPN → proxy boundary, because the path crosses multiple administrative domains and impact is limited to one branch.

**Hypothetical measurement chain:**

1. From a branch B machine, requests to the exact hostname/URL time out before TCP is established; from a reference machine in branch A they succeed. Both use the same service IP after DNS verification.
2. Check routes on the branch B machine: traffic to the service subnet points toward the expected VPN gateway; the local gateway works under appropriate tests.
3. Cross-check branch B firewall flow logs and the remote VPN endpoint for the same time and matching 5-tuple (source IP, source port, destination IP, destination port, protocol), accounting for NAT if present.
4. Branch B firewall flow logs show ingress sessions, while the remote VPN endpoint observes no corresponding traffic; simultaneously, tunnel counters show rising discards in the B → DC direction during the fault window.
5. The network team checks policy/MTU/tunnel against recent changes and uses authorized captures on both ends to confirm the exact drop point.

**Reasonable conclusion at step 4:** evidence points to the VPN/link domain between the two endpoints; do not pinpoint a specific device or cause before cross-checking captures, counters, and configuration. If branch B uses NAT, translate addresses and ports to match the exact session.

**Lesson on choosing direction:** merely pinging an intermediate router and seeing “100% loss” lacks value for assigning responsibility. Session-matched flow logs and metrics at both ends provide a much sharper discriminating check.

## 11. How Do You Know When Isolation Is Narrow Enough?

“Finding a log line” does not equal “identifying the root cause.” Distinguish:

- **Symptom:** what the user experiences, such as an HTTP timeout.
- **Fault domain:** where evidence points, such as the segment between the branch firewall and the remote VPN endpoint.
- **Failure mechanism:** for instance, an ACL denying the session, an overloaded backend service, a routing error, or PMTUD failure.
- **Root cause:** the change or condition that caused the mechanism to appear, verified through data and controlled testing/recovery.

Evidence is generally sufficient to **hand off investigation responsibility** when:

1. There is a reliable test that reproduces the exact symptom.
2. There is a control or boundary test separating two causal domains.
3. Logs, counters, captures, or traces corroborate the hypothesis at the same timestamp.
4. Unproven items, the receiving owner, and the next verification test are explicitly stated.

Once verified and authorized to remediate, change only **one controlled variable**, record the timestamp, re-run the exact test, and compare against baseline. An incident disappearing after a restart **does not by itself prove** that restarting is a durable fix or the root cause.

### Traps to Avoid

| Trap | Consequence | How to reframe your thinking |
| --- | --- | --- |
| “Ping to the Internet works, so there is no network fault” | Misses route to the app, TCP port, DNS, VPN, TLS | Measure the application’s exact host, port, protocol, and path |
| “Intermediate router doesn’t reply to ICMP, so router is broken” | Misattributes fault due to ICMP rate-limiting or filtering | Measure at destination, inspect forwarding behavior and logs/counters |
| “TCP connect succeeds, proving HTTPS works” | Overlooks certificates, SNI, proxy, HTTP errors | Test TLS and an actual HTTP request |
| “HTTP 200 on /health proves search works” | Health check does not test the function’s dependencies | Test the actual failing operation with matching request and data |
| “Working from DC means 100% WAN fault” | The two points may differ in DNS, ACLs, VPN, and backends | Keep conditions equivalent and document every difference |
| “Mtr loss at hop 3 = network dropping 30% of packets” | Intermediate devices deprioritize ICMP | Look at destination and subsequent hops; verify with application protocol |
| “No packet in capture means packet was definitely not sent” | Capture may use wrong interface, wrong filter, or drop under load | Verify capture point, filter, direction, counter metrics, and clocks |
| “Change DNS/MTU/firewall back-to-back to test” | Loses evidence and may impact many users | One hypothesis, one test or documented change |

## 12. Self-Practice: Choosing Strategies and Designing Discriminating Tests

### Exercise 1 — Choosing the Starting Approach

For each scenario, pick one priority strategy and one first test:

1. After migrating to a new switch, 18 machines fail to obtain an IP address and cannot reach internal services either.
2. A checkout endpoint returns HTTP 502, while catalog and auth endpoints on the same website still work.
3. Users on the office network access the app normally, while remote VPN access fails; logs are available on the firewall and VPN gateway.
4. A generic fault is reported as “Internet is slow,” with unknown app, source, time, and no measurements.

**Suggested solution:**

| Case | Strategy | Useful first test |
| --- | --- | --- |
| 1 | Bottom-up | Link/VLAN, IP/DHCP lease, and gateway; compare with a machine on the old switch |
| 2 | Top-down | Reproduce exact checkout request; check HTTP 502, request ID, proxy/upstream logs |
| 3 | Divide-and-conquer | Measure same hostname/port over VPN and LAN; compare routes and flows at the VPN boundary |
| 4 | Don’t rush to pick | Scope the fault and build baseline: exact source, destination, failure time, impact; then pick direction |

### Exercise 2 — Reading an Evidence Table

Given hypothetical results:

| Test | Result |
| --- | --- |
| Resolve app.example.com | Succeeds, IP matches control machine |
| TCP to app.example.com:443 | Succeeds |
| TLS with app.example.com | Succeeds |
| GET /orders/slow | HTTP 504 after ~30 s |
| GET /health | HTTP 200 after 80 ms |
| API gateway log for /orders/slow | Timeout when calling downstream service |

**Question:** keep measuring Wi-Fi signal or inspect the downstream service first? Can you say “the network has zero errors”?

**Answer:** prioritize **top-down at gateway/downstream**, because the same hostname succeeds at TCP/TLS and health checks; logs show the specific request times out calling a dependency. However, you cannot rule out all network errors, especially on the **gateway → downstream path**. Next test: compare request IDs, timeouts, connect/response timings, and measurements between the gateway and upstream/downstream.

### Exercise 3 — Designing a Bisection Checkpoint

The system path is: **client → LAN gateway → branch firewall → VPN → DC ingress → API**. Only clients at the branch experience TCP/443 timeouts to the API. You can read firewall flow logs at both ends and ingress metrics, but cannot change configurations.

Propose:

1. An observation point or first test that distinguishes “fault before branch firewall” from “fault after branch firewall.”
2. One additional piece of evidence to separate “VPN not transporting session” from “ingress rejecting session.”
3. One factor that can distort results when correlating logs.

**Suggested approach:** inspect branch firewall flow logs by matching **timestamp and 5-tuple** to see whether sessions from the client arrive and what policy decision is made. If traffic passes the firewall, compare against flows at the remote VPN endpoint and ingress logs/metrics for the same session to determine whether it reaches the DC or is rejected afterward. Watch out for **NAT changing IP/port, return-path asymmetry, clock skew, capture filters, and log sampling**; normalize these factors before concluding.

## 13. Shift-Ready Incident Log Template

~~~text
Title / Incident ID:
User symptom and impact scope:
Start time, end time, timezone:
Source / destination / hostname / IP / port / protocol:
Connection path: LAN, Wi-Fi, VPN, proxy, IPv4/IPv6:
Baseline and control:
Initial strategy: bottom-up / top-down / divide-and-conquer
Why this strategy was chosen:
Hypotheses under test:
  H1:
  H2:
Test 1 (timestamp, vantage point, tool, conditions, result):
Test 2 (timestamp, vantage point, tool, conditions, result):
Boundaries confirmed working:
Boundaries with abnormal evidence:
Related logs / counters / captures / request IDs:
Unproven items and interpretation risks:
Next discriminating test:
Handling team / assignee:
Approved changes (if any), timestamp:
Post-change verification results and remaining impact:
~~~

A good report does not just state “ran ping/traceroute” but explains **why that test eliminated or strengthened a hypothesis**. In particular, separate observed facts (“TCP to port 443 times out at branch B”) from speculation (“ISP is blocking connections”).

## 14. Key Takeaways

- **Bottom-up** fits when signs show foundational connectivity is broken or multiple services are affected together; move through link, IP, route, DNS, TCP, then up to TLS/HTTP based on real evidence.
- **Top-down** fits when the fault is specific to an API/website/function; start from an actual request, status code, per-phase timings, and logs carrying request IDs.
- **Divide-and-conquer** fits when multiple domains need isolation; choose checkpoints at measurable boundaries, compare the same session/destination/protocol, and narrow down further.

The right strategy is whichever yields **the highest-value discriminating measurement at the lowest cost and risk** at that moment. When new data emerges, switch strategies if needed. The endpoint of diagnosis is a sufficiently narrow fault domain, a hypothesis backed by independent evidence, and a clear verification step—not a configuration change made by guesswork.
