# Isolation Workflow from Network to Application

A request to Apache Tomcat traverses multiple components before touching a `doGet`, `doPost`, or Java controller method: DNS, TCP networking, TLS, reverse proxy/load balancer, Connector, Mapper, Engine/Host/Context, Filter/Realm, Servlet, JVM, and dependencies such as databases, Redis, or message brokers. When users only report “the site is slow,” “502,” or “logins drop occasionally,” immediately tweaking `maxThreads` or restarting Tomcat is usually **a guess** that can wipe out evidence and prolong the outage.

An effective troubleshooting workflow turns symptoms into **testable hypotheses**, step by step locating **the first boundary where the request stops behaving properly**. This narrows incident scope quickly and avoids “fixing” the wrong component.

This lesson belongs to the **Troubleshooting** chapter of the Apache Tomcat architecture and operations module for Java applications. It uses the Tomcat 10.1 / Jakarta Servlet 6.0 model to describe the HTTP flow, focusing on low-intrusion observation commands, signals distinguishing network from application, interpreting 502/503/504, session/Context/Filter behavior, JVM/GC/JDBC, decision trees, authorized labs, and a production runbook.

> **Rule:** Each step must produce an **observed result**, **eliminated/strengthened hypotheses**, and a **next check**. “Ping succeeds” does not mean HTTPS works; “Tomcat process is alive” does not mean the Context is ready; “HTTP 200 from a health endpoint” does not prove business requests or the database are healthy.

## 1. Isolation Goals and Hypotheses

The goal is not to run as many commands as possible, but to answer four questions in order:

1. **Impact:** Which users, endpoints, networks/regions, since when, and at what rate?
2. **Boundary:** Does failure occur before DNS, at TCP/TLS, at the LB, Connector, Context, or after the app calls a dependency?
3. **Evidence-backed cause:** Which measurements, logs, and timelines support it, and what alternative hypotheses remain?
4. **Safe recovery:** Mitigate impact first, preserve essential evidence, then fix the root cause and verify non-recurrence.

An incident can involve **multiple interacting causes**: DB latency climbs → Servlet threads stay busy → LB waits too long on upstream → returns 504 → clients retry → load spikes. Observing 504 alone is never enough to conclude the proxy is misconfigured.

### 1.1. Distinguishing Symptoms from Causes

| Observed symptom | What cannot yet be concluded |
|---|---|
| DNS lookup returns `NXDOMAIN` | Whether Tomcat has any error |
| `Connection refused` at upstream | App exception vs. missing listener |
| TLS handshake fails | Whether Servlet mappings are right |
| LB returns 502 | Tomcat dead vs. invalid response protocol |
| LB returns 504 | Tomcat slow vs. network dropping packets |
| Tomcat access log records 404 | Context path, Servlet mapping, or rewritten request |
| 403 after login | Authentication, authorization, CSRF, WAF, or Valve |
| 200 with wrong body | Cache, session, version drift, app logic, or stale data |

**Never equate HTTP status with root cause.** Which layer emitted the status code is a fact you must establish first.

## 2. End-to-End Request Map

~~~mermaid
flowchart TD
    B["Browser / API client"] --> DNS["DNS / resolver"]
    DNS --> NET["Network / TCP route / firewall"]
    NET --> TLS["TLS handshake / ingress"]
    TLS --> LB["Load balancer / reverse proxy"]
    LB --> UP["Upstream network to Tomcat"]
    UP --> CON["Tomcat Connector / HTTP parser"]
    CON --> MAP["Engine / Host / Context / Mapper"]
    MAP --> FIL["Valves / Filters / Auth"]
    FIL --> APP["Servlet / controller / services"]
    APP --> DEP["DB / cache / queue / external API"]
    APP --> JVM["JVM / GC / threads / memory"]
~~~

Every segment can introduce errors or latency. A client may speak HTTPS to the LB while the LB speaks HTTP or AJP to Tomcat; verifying the public endpoint's certificate does not prove internal hops are right.

### 2.1. Naming Boundaries to Avoid Confusion

| Hop | Check | Example failures |
|---|---|---|
| Client → DNS | Does the domain resolve to the expected endpoint? | NXDOMAIN, stale record |
| Client → edge TCP | Can it connect to the right IP/port? | Timeout, reset/refused |
| Client → TLS | SNI, certificate, TLS version, handshake duration | Expired cert, wrong virtual host |
| Edge → LB route | Rules, target group, health, path rewrite | No healthy upstream |
| LB → Tomcat | Listener, firewall, connect/read timeouts | Proxy 502/504 |
| Connector → Context | URI parsing, Host/Context mapping | 400, 404 |
| Container → Servlet | Valve, Filter, security, lifecycle | 401/403/500 |
| Servlet → dependency | DB pool, slow SQL, cache/network | 500/timeout |
| JVM / OS | GC, CPU, RSS, threads, FD/disk/cgroup | Stall, OOM, restart |

## 3. Data to Capture Immediately During an Incident

Before changing config or restarting, record an **incident snapshot** (when the system is safe to observe):

~~~text
Incident ID: INC-2026-EXAMPLE
Time window: 14:10-14:25 UTC; specify timezone clearly
Public URL / method: GET /shop/orders
Client vantage: external region A / internal runner B
Affected users / proportion: ...
Symptom: status=504, latency p99=...
Request ID (not session ID): req-...
Release / config version: build-...
LB route / target group: ...
Tomcat node / Connector: ...
Last known good: ...
Recent deploy / network / certificate / DB changes: ...
Controls applied: ...
Current hypothesis / next check: ...
~~~

### 3.1. Golden Signals and Blast Radius

- **Traffic:** RPS, active connections, retries.
- **Errors:** 4xx/5xx rates by route, node, and response-generating layer.
- **Latency:** p50/p95/p99 and per-hop durations.
- **Saturation:** Connector threads/connections, JVM CPU/GC, DB pool waiters, disk/FD, queue backlog.

Compare a failing node with a healthy node, a failing route with another route, or pre-deploy vs. post-deploy behavior. Always keep time ranges consistent across logs and metrics.

### 3.2. Protecting Investigation Data

Never post into public chat or tickets: raw `JSESSIONID`, bearer tokens, `Authorization` headers, full `Cookie` headers, DB passwords, heap dumps containing PII, or access logs with secret query strings. Use request IDs, node IDs, and sanitized data. Packet captures, thread dumps, and heap dumps must have strict access controls and retention limits.

## 4. Decision Tree: Finding the First Failing Layer

~~~mermaid
flowchart TD
    A["Request fails"] --> B{"Does DNS return the right IP?"}
    B -- "No" --> D["DNS / split-horizon / cache"]
    B -- "Yes" --> C{"Does TCP connect succeed?"}
    C -- "No" --> E["Route / firewall / listener / port"]
    C -- "Yes" --> F{"Does TLS handshake succeed?"}
    F -- "No" --> G["SNI / cert / CA / protocol / clock"]
    F -- "Yes" --> H{"Does LB have healthy upstreams?"}
    H -- "No" --> I["Health/readiness / target group"]
    H -- "Yes" --> J{"Does LB -> Tomcat connect/read succeed?"}
    J -- "No" --> K["Upstream network/Connector/overload"]
    J -- "Yes" --> L{"Did Tomcat match right Context/Servlet?"}
    L -- "No" --> M["Host / Context / rewrite / mapping"]
    L -- "Yes" --> N{"Are app and dependencies healthy?"}
    N -- "No" --> O["Filter/auth/threads/GC/DB/service"]
    N -- "Yes" --> P["Compare response/cache/session/client behavior"]
~~~

This is an **initial triage tree**, not a rule that every outage affects only one layer. For instance, TLS can fail at Client→LB or LB→Tomcat, and an LB can return an internal error when the connection never reached Tomcat.

### 4.1. Stopping Search Early

Once you prove:

- Client→edge works from two vantage points;
- LB→Tomcat fails to connect to one target;
- peer targets succeed;

prioritize investigating that upstream target, network, or process—do **not** waste time debugging public DNS. Keep open the hypothesis of “two concurrent issues” whenever evidence conflicts.

## 5. Step 0: Reproduce with a Minimal Request and Timeouts

Example using an **authorized health/readiness endpoint** containing no customer data:

~~~bash
curl --silent --show-error \
  --connect-timeout 3 --max-time 12 \
  --output /dev/null \
  --write-out 'http=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://shop-staging.example.test/shop/health/ready
~~~

Timings printed by `curl` are cumulative timestamps measured from request start, **not independent additive durations**. Subtract consecutive milestones to compute individual phase lengths when needed. For example, `time_connect` includes the DNS lookup portion that already elapsed, and `time_appconnect` is the timestamp when TLS finishes.

### 5.1. Choosing a Representative Request

- `GET /health/live` proves the process answers, not that databases or business Contexts are healthy.
- `GET /health/ready` may check dependencies, though it should avoid expensive checks.
- A read-only business request using valid test data proves end-to-end health.
- Do not substitute `HEAD` for `GET` if the endpoint does not support `HEAD`.
- Never replay mutating `POST` requests in an incident without verified idempotency and authorization.

### 5.2. Comparing At Least Two Vantage Points

Send the same URL, method, dummy credentials, and time window from:

1. An external client (hitting the public domain).
2. An authorized internal host traversing the same LB.
3. If authorized, a vantage directly hitting the upstream (bypassing LB) to isolate the path.

If external fails while internal-via-LB passes, prioritize DNS/CDN/edge/network. If direct upstream fails, the defect is closer to Tomcat/the app. Always confirm identical `Host` headers, contexts, and protocols to avoid false comparisons.

## 6. DNS Layer: What Does the Domain Resolve To?

DNS decides which IP/endpoint clients try to reach. Stale records or split-horizon views can send a cohort of users to decommissioned infrastructure.

Observation commands (where authorized):

~~~bash
# Linux: DNS resolution via system resolver.
getent ahosts shop-staging.example.test

# Query DNS records from a resolver.
dig shop-staging.example.test A
dig shop-staging.example.test AAAA
dig shop-staging.example.test CNAME

# To query a specific authorized resolver:
dig @192.0.2.53 shop-staging.example.test A
~~~

Use **authorized lab or internal domains/IPs**. `192.0.2.0/24` is a documentation example range, not a real DNS server to query outside a lab.

### 6.1. Common DNS Failures

- `NXDOMAIN`: resolver finds no record in the active view.
- `SERVFAIL`: resolver or upstream resolution failure.
- TTL/cache: clients cling to stale records.
- Split-horizon: VPN returns private IPs while external returns public IPs.
- Divergent A and AAAA records: IPv6 path fails while IPv4 is healthy.
- Dangling CNAME pointing to a deleted endpoint.
- DNS updated properly, yet an app node caches downstream addresses.
- Container `/etc/resolv.conf` differs from host DNS config.

### 6.2. Proving DNS vs. TCP

`dig` returning the right IP only means the name resolves. Next test connectivity to that **IP:port**. To target a specific IP while preserving Host/SNI, use `curl --resolve` in an authorized environment:

~~~bash
curl --silent --show-error --connect-timeout 3 \
  --resolve shop-staging.example.test:443:192.0.2.44 \
  https://shop-staging.example.test/shop/health/ready
~~~

`--resolve` overrides DNS **for that `curl` call**, while the URL hostname still drives HTTPS SNI and certificate validation. Never declare a public service healthy if the tested IP does not belong to the managed deployment. Never pass `-k`/`--insecure` to “skip cert errors” in acceptance tests.

## 7. TCP Layer: Routing, Firewalls, and Listeners

After DNS, verify TCP connectivity to the target IP/port.

~~~bash
# From an authorized client or runner.
nc -vz -w 3 192.0.2.44 443

# On the Tomcat host: listening sockets and PIDs where authorized.
ss -lntp

# Inspect the OS-selected route to an upstream.
ip route get 10.20.0.11
~~~

`nc`, `ss`, and `ip` are standard Linux tools where installed; exact flags vary across distros. Never scan third-party IP ranges or ports; test only approved endpoints.

### 7.1. Distinguishing Common TCP Failures

| Observation | First hypothesis | Next check |
|---|---|---|
| Fast `Connection refused` | No listener, wrong bind IP, firewall reject | `ss -lntp` and startup logs |
| Connect timeout | Firewall drop, routing, ACL, dead target, packet loss | Network path / flow logs |
| Connect OK, no HTTP response | TLS mismatch, overloaded server, app not reading | TLS / Connector / threads |
| Connection reset | Peer/proxy forced close, protocol mismatch | Logs on both sides, TCP phase |
| IPv6-only failure | AAAA/IPv6 route/NIC/firewall | Compare A/AAAA and `curl -4`/`-6` |
| Single-node failure | Node-specific process/firewall/security group | Compare healthy vs. unhealthy peer |

### 7.2. Listener on the Wrong Interface

If the Connector binds `127.0.0.1:8080`, a load balancer on another machine cannot connect to the host's private IP even while the Tomcat process keeps running.

Conversely, binding `0.0.0.0` can expose too broadly if firewalls do not restrict access. Audit `Connector.address` and network policies by design; **do not blindly switch to binding all interfaces just to stop timeouts**.

## 8. TLS Layer: SNI, Certificates, and Handshakes

If TCP connects yet HTTPS fails, verify:

- The client sends the right SNI hostname.
- The certificate is unexpired and its SAN includes the public hostname.
- The certificate chain and CA trust are valid.
- TLS versions, ciphers, and ALPN match across both sides.
- Host clocks are accurate.
- Which hop terminates TLS.
- Whether LB→upstream TLS uses a different hostname than the public hostname.

Illustrative read-only command:

~~~bash
openssl s_client \
  -connect shop-staging.example.test:443 \
  -servername shop-staging.example.test \
  -verify_return_error </dev/null
~~~

This prints certificate and handshake details; restrict sharing output if it contains sensitive metadata. `openssl s_client` and `curl` may use different trust stores; compare CA and client policies.

### 8.1. Do Not Confuse Public TLS with Upstream TLS

~~~mermaid
flowchart LR
    C["Client HTTPS"] --> LB["LB TLS termination"]
    LB -->|"HTTP or HTTPS/AJP per config"| T["Tomcat Connector"]
~~~

- Public TLS fails → cannot yet conclude Tomcat servlets failed.
- Public TLS passes → does not prove LB→Tomcat upstream TLS passes.
- If the proxy requires SNI or certificates toward the backend, test that hop independently.
- Spring Boot `server.ssl.*` configures embedded Tomcat; external Tomcat TLS lives in Connector/`SSLHostConfig` or the edge, and is not altered by WAR properties.

### 8.2. Symptoms and Remedies

| Symptom | What to verify |
|---|---|
| `certificate verify failed` | CA/chain/SAN, validity dates, hostname |
| SNI mismatch | Client hostname, vhost, default certificate |
| `wrong version number` | Sending TLS to a plain-HTTP port or vice versa |
| Handshake timeout | Packet drops, TLS offload saturation, backend down |
| HTTP↔HTTPS redirect loop | Proxy forwarded scheme/Host vs. app redirects |
| Failures in one region only | Edge POP/cert/config drift or regional DNS |

Never resolve production incidents by disabling certificate verification; that merely hides a security failure.

## 9. Load Balancer and Reverse Proxy: Who Returned the Response?

When clients receive an HTTP status, you still must establish whether the edge, load balancer, Tomcat, or application generated it.

Minimum data to collect:

- Target group and healthy upstream list at failure time.
- Matched Host/path/priority/routing rule.
- LB access/error logs: request ID, upstream address, connect time, response time, origin status.
- Health checks: protocol, path, expected status, timeout/thresholds.
- Proxy connect/read/idle timeouts and retry policy.
- Request volume, connection reuse, queueing, and saturation.
- Non-sensitive response headers and correlation IDs.

### 9.1. Comparing Via-LB vs. Direct Upstream

Lab example: public route `/shop/health/ready` at `https://shop-staging.example.test` proxies to private Tomcat `http://10.20.0.11:8080/shop/health/ready`.

~~~bash
# Through TLS ingress.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'public=%{http_code} total=%{time_total}\n' \
  https://shop-staging.example.test/shop/health/ready

# From an authorized internal host reaching Tomcat directly:
curl -sS --connect-timeout 3 --max-time 10 \
  -H 'Host: shop-staging.example.test' \
  -o /dev/null -w 'upstream=%{http_code} total=%{time_total}\n' \
  http://10.20.0.11:8080/shop/health/ready
~~~

Test only in lab/staging or authorized systems. **Never send production tokens over plain HTTP** in direct tests. And do not assume internal URIs equal public URIs if the proxy strips or rewrites prefixes.

### 9.2. Inference Table

| Via LB | Direct to upstream | Investigation direction |
|---|---|---|
| Fail | Pass, same request/context | LB route, health, rewrite, upstream TLS, proxy policy |
| Fail | Fail | Node/Connector/app/dependency or shared network |
| Pass | Fail | Likely hit a **different node**, cache, or different path |
| Only one target fails | That node fails | Node-specific deployment/config/health drift |
| Only public URL fails | Internal URL passes | Host routing, forwarded prefix, certs, CDN/WAF |

This provides **directional evidence**, not final proof if the two requests were not truly equivalent or were run at different times.

## 10. Reading 502, 503, and 504 in Context

Under HTTP semantics, 502/503/504 do not uniquely identify one component; both proxies and applications can emit some of these codes.

| Status | General meaning | Common hypotheses |
|---|---|---|
| 400 | Bad Request | Request line/header parsing, invalid syntax |
| 401 | Unauthorized | Authentication required or invalid credentials |
| 403 | Forbidden | Authorization/CSRF/WAF/Valve |
| 404 | Not Found | LB rewrite, Context/Servlet mapping, app route |
| 408 | Request Timeout | Server waited too long for incomplete request |
| 413 | Content Too Large | Proxy/Tomcat/app body/form/multipart cap |
| 429 | Too Many Requests | Rate limiting at edge or app |
| 500 | Internal Server Error | Servlet/filter/app exception/container error |
| 502 | Bad Gateway | Proxy received invalid upstream response or connection failure |
| 503 | Service Unavailable | Overload/maintenance/no healthy target or app-returned 503 |
| 504 | Gateway Timeout | Proxy did not receive timely upstream response |

**Never conclude the fault source from status alone.** For instance, Nginx can log `upstream timed out` returning 504 while Tomcat finishes moments later and logs 200 in its access log after the client already disconnected.

### 10.1. 499 and Non-Standard Codes

Nginx commonly logs 499 when a client closes the connection before the proxy sends a response. **499 is not a standard HTTP status required across all servers.** Do not treat 499 as primary proof of a Tomcat bug: client timeouts, network drops, browser navigation, or app latency can all cause client disconnects.

### 10.2. Finding the “First Bad Response”

For a single request ID / timestamp:

~~~text
Client saw: 504
LB generated: 504 (upstream timeout)
Tomcat access log: 200, 12.4s
Application trace: SQL took 11.8s
~~~

In this illustrative trace, 504 is the LB's response, while the bottleneck began in the SQL dependency. Raising the proxy timeout alone lets slow requests keep piling up and exhaust Servlet workers; evaluate root cause and SLOs instead.

## 11. `Host`, Forwarded Headers, and Path Rewrites

Reverse proxies commonly transform public requests into internal ones:

~~~text
Public:  https://shop.example.test/api/orders
Internal: http://10.20.0.11:8080/shop/orders
                  ^ private HTTP hop
~~~

Verify:

- Which `Host` header Tomcat actually receives.
- How public paths are rewritten.
- Whether `X-Forwarded-For`, `X-Forwarded-Proto`, or `Forwarded` are sanitized by the proxy.
- Whether context path `/shop` exists on the target node.
- Whether redirect `Location` headers return public or internal URLs.
- Whether session cookie `Path`/`Domain`/`Secure` attributes match.

### 11.1. `RemoteIpValve` and Trust Boundaries

Tomcat provides `RemoteIpValve` to map client IP and scheme from trusted proxy headers. However, forwarded headers are HTTP data that attackers can forge unless stripped at the edge.

- The first trusted edge proxy must strip or overwrite forwarded headers arriving from untrusted clients.
- Configure `internalProxies`/`trustedProxies` to match real network paths.
- Verify `request.isSecure()` and `getScheme()` through public HTTPS.
- When `RemoteIpValve` updates request attributes, `AccessLogValve` needs `requestAttributesEnabled="true"` to log the forwarded client IP per Tomcat docs.

### 11.2. Illustrative Fragment on External Tomcat

~~~xml
<!-- Replace proxy IP policy for your real topology.
     This is not a complete server.xml. -->
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10\.20\.0\.[0-9]{1,3}" />

<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="requests"
       suffix=".log"
       requestAttributesEnabled="true"
       pattern="%t %a %m %U %s %D" />
~~~

Use this regex only if `10.20.0.x` hosts are genuinely authorized proxies; never trust an entire private network blindly. Pattern `%U` (path) avoids accidentally logging query strings via `%r` or `%q`. `%a` still constitutes personal data under many regulations, requiring retention and access controls.

## 12. Tomcat Connector: Process Alive Yet HTTP Unusable

Once LB→Tomcat traffic reaches the host, inspect the HTTP Connector:

- Is the Tomcat process alive and listening on the right `address:port`?
- Does `server.xml` declare the right `Service/Connector` and protocol?
- Did the listener bind the wrong IP, or was the port already occupied?
- Did the JVM or app crash/restart after container startup?
- Were HTTP/1.1 ↔ HTTPS ↔ AJP protocols mismatched?
- Were LB upstream ports updated during rollouts or scale-ins?
- Does request-line/header parsing fail for specific clients?

Example `server.xml` fragment:

~~~xml
<Connector port="8080"
           address="10.20.0.11"
           protocol="HTTP/1.1"
           connectionTimeout="20000"
           keepAliveTimeout="10000"
           maxConnections="4000"
           maxThreads="200"
           acceptCount="100" />
~~~

Numbers are illustrative, not production tuning defaults. In embedded Spring Boot, Boot's factory owns the Connector, configured via `server.tomcat.*` or customizers; for WARs in external Tomcat, the external Connector ignores `application.yml` inside the WAR.

### 12.1. Protocol Mismatch Matrix

| LB sends | Tomcat listening port | Symptom |
|---|---|---|
| HTTPS | Plain HTTP | TLS handshake fail / wrong version |
| HTTP | HTTPS | No valid HTTP response received |
| HTTP | AJP | Proxy failure or malformed protocol response |
| AJP | HTTP | Communication fails |
| Right HTTP, wrong Context path | HTTP Connector | 404/wrong redirect, not a TCP error |

With AJP, enforce `secretRequired`, internal interface binding, and proxy configuration aligned to your Tomcat version. **Never expose an AJP Connector** to Internet clients.

## 13. Distinguishing `maxThreads`, `maxConnections`, and `acceptCount`

Three distinct concepts:

| Attribute | Definition | When limit is reached |
|---|---|---|
| `maxThreads` | Cap on request-processing threads managed internally by the Connector | Requests wait for a worker |
| `maxConnections` | Concurrent connections managed by the Connector | Cannot accept/process unbounded connections |
| `acceptCount` | OS listen backlog when the Connector cannot accept more connections immediately | New connects wait or are refused |
| `Executor.maxThreads` | Shared pool when the Connector references an Executor | Replaces the Connector's internal thread limit |
| `connectionTimeout` | Deadline to receive initial request line after accept | Not a business controller deadline |

~~~mermaid
flowchart LR
    CL["Clients"] --> OS["OS listen backlog"]
    OS --> CON["Connector sockets / maxConnections"]
    CON --> TH["Worker pool / Executor"]
    TH --> APP["Application / DB"]
~~~

This diagram is conceptual; Tomcat NIO keep-alive and async processing differ from “one request = one socket = one thread.”

### 13.1. Connectors Using a Shared Executor

When `Connector.executor` references an `<Executor>`, many thread pool attributes on the Connector **are ignored**. Tomcat may report `maxThreads=-1` via JMX in that setup to signify the worker limit comes from the Executor.

**Never bump `maxThreads` on the Connector and claim saturation is fixed** when the runtime actually uses a shared Executor.

### 13.2. Sessions, Keep-Alive, and Connections Are Not 1:1

One keep-alive connection can serve many requests, one client can open multiple connections, and one Servlet session can span many TCP connections. Never equate `activeConnections` with active users or active sessions.

## 14. Tomcat HTTP Parser and Request Limits

The Connector can reject requests **before they ever reach a Servlet**:

- Invalid request line, method, or target.
- Oversized headers or header count exceeding limits.
- Invalid percent-encoding or disallowed path characters.
- Form parameters exceeding `maxParameterCount` or form-size caps.
- Truncated body or aborted connection.
- Charset errors or HTTP methods unsupported by the app.
- Reverse proxy rewriting URLs contrary to Tomcat parser expectations.

If a request is absent from access logs, **do not assume it never reached Tomcat**: `AccessLogValve` may skip certain parser failures, be filtered, or log elsewhere. Check Connector and network logs plus metrics too.

### 14.1. Do Not Confuse `connectionTimeout` with Controller Timeout

`connectionTimeout` primarily governs reading the initial request data after accepting a connection. A SQL query hanging 30 seconds after the Servlet is invoked **will not automatically abort** just because `connectionTimeout="5000"`.

| Timeout | Layer |
|---|---|
| Client total timeout | HTTP client |
| LB connect timeout | LB→backend TCP |
| LB read/upstream timeout | LB waiting on backend response |
| Tomcat `connectionTimeout` | Initial request/connection phase |
| Tomcat `keepAliveTimeout` | Next request on an idle connection |
| Servlet async timeout | `AsyncContext` lifecycle |
| JDBC connect/query/socket timeout | Database driver/pool |
| Application deadline | Business logic and cancellation |

Never set all timeouts to the exact same number without understanding transaction deadlines. A client timeout can trigger retries and create duplicate side effects if the app lacks idempotency.

## 15. Mapper Layer: Engine, Host, Context, and Servlet

If Tomcat accepts HTTP yet returns 404 or wrong redirects, check path mapping first:

~~~text
Connector 8080
   |
   v
Engine Catalina
   |
   v
Host shop.internal
   |
   v
Context /shop (WAR)
   |
   v
Servlet /orders/*
~~~

### 15.1. Different Sources of 404

- LB rewrites `/api/shop/orders` to `/orders`, while the app expects `/shop/orders`.
- `Host` header mismatches `<Host name>`, falling through to `defaultHost` or another vhost.
- WAR deployed as `/shop-v2` due to artifact name rather than `/shop`.
- Context startup failed so no webapp is mounted.
- Servlet mapping `/orders/*` differs from called `/order/*`.
- Filter, security, or app intentionally masks missing/unauthorized resources with 404.
- Static resource missing from the WAR; `DefaultServlet` settings.
- Parallel deployment running a different version or stale WAR still receiving traffic.

### 15.2. Verifying Mappings Without Code Changes

1. Send `GET` to a health endpoint **inside the target Context**, not just `/`.
2. Identify the target node in LB logs.
3. Inspect Tomcat Context startup logs and deployment status.
4. Check effective `Host`, `defaultHost`, and Context path.
5. Compare responses from public paths and normalized internal paths.
6. Inspect `Location` on 301/302/307/308 responses.
7. If using annotations, `web.xml`, or SCIs, confirm the WAR was scanned and initialized cleanly.

**A Tomcat 404 and a Spring MVC 404 can look identical.** Use response ownership, logs, and traces to prove whether the request reached the Servlet/controller.

## 16. Container Security Layer: Valves, Filters, Realms, and Sessions

If requests pass Connector/Context yet hit 401, 403, or login loops:

- Is `RemoteIpValve`, an access-control Valve, or a WAF blocking the IP?
- Does authentication use a Tomcat Realm, Spring Security `FilterChain`, or both?
- Does a Servlet `<security-constraint>` require a role?
- Are CSRF tokens or session IDs valid?
- Do cookie `Path`, `Domain`, `Secure`, and `SameSite` match the public URL?
- Did load balancer sticky routing send the request to a node without that session?
- Did login session ID rotation get handled properly by LB and cookies?
- Do timeouts, session replication, or stores cause premature invalidation?

### 16.1. Safe Verification Matrix

| Scenario | Inference |
|---|---|
| No cookie sent → 401 | Likely normal auth requirement |
| User with valid session gets 401 | Cookie withheld, session expired, node switched, or identity config |
| GET passes, POST returns 403 | CSRF, method constraints, or security filters |
| 403 from one IP/network only | `RemoteCIDRValve`, WAF, or allowlist |
| HTTP works, HTTPS hits login loop | `Secure` cookie, forwarded scheme, or redirects |
| Users logged out only on failover | Missing session replication or shared store |
| Admin/Manager page returns 403 | Manager restrictions and roles—do not bypass |

Never disable authentication/CSRF or expose Manager just to “diagnose faster.” Use test accounts and PII-redacted security events, auditing rules at the blocking layer.

## 17. Servlet / Application Layer: Did the Request Reach Code?

Once you prove the request passed Connector, Host, and Filters, determine:

1. Did it reach `Servlet.service` or the controller handler?
2. Did input validation or auth middleware reject it?
3. What exception was thrown, and did a handler map it to 4xx/5xx?
4. Did it call DB, cache, or external services, and how long did they take?
5. Were threads blocked on locks or queued outside Servlet workers?
6. Had the response already committed before the exception occurred?
7. Did retry logic amplify downstream calls?

### 17.1. Use Request IDs Instead of Session IDs

**Sanitized** log example:

~~~text
time=2026-11-28T14:12:08Z
request_id=req-7bf2
node=tomcat-b
route=GET:/shop/orders
status=504_seen_at_edge
app_stage=fetch-order
dependency=orders-db
duration_ms=11840
error_category=db_timeout
~~~

Request IDs must be generated or normalized at trust boundaries; if clients send arbitrary IDs, never treat them as credentials and sanitize them before logging. When propagation crosses asynchronous executors, pass context explicitly; thread-local logging contexts disappear across thread hops.

### 17.2. Distinguishing App Errors from Container Errors

| Log / trace | Interpretation |
|---|---|
| Servlet exception with request ID | Request entered the app or filter |
| Filter returns 403 before Servlet | No need to debug business handler |
| Context deployment failure | Endpoint may return 404/503 even while JVM runs |
| App logs lack request ID | Never reached app **or** instrumentation is incomplete |
| `AccessLogValve` logs 200 while client gets 504 | Proxy likely timed out before Tomcat finished |
| DB pool borrow wait climbs | Latency likely stems from downstream resource contention |

Inspect both **timestamps and node IDs**; never use logs from one node to explain a request the LB sent to another node.

## 18. Thread Dumps: Seeing What Requests Are Waiting On

When Tomcat responds slowly with either high or low CPU, thread dumps reveal:

- Servlet workers inside JDBC socket reads.
- Threads waiting to borrow from a DB connection pool.
- Blocking HTTP client calls.
- `synchronized`/lock contention.
- Deadlocks (where detected by the JVM).
- Threads running CPU-bound handlers.
- Tomcat acceptor/poller threads and executor worker pools.

### 18.1. Read-Only Diagnostics Where Authorized

~~~bash
# List JVMs to verify the exact PID and ownership.
jcmd -l

# Single thread stack snapshot; incurs overhead and may contain sensitive data.
jcmd <JAVA_PID> Thread.print -l
~~~

`<JAVA_PID>` is a placeholder—**never copy angle brackets literally into a shell command**. Syntax and flags vary across JDKs and OSes.

Capture multiple snapshots spaced briefly apart **when production policy permits** to see whether threads stay pinned on the same stack/lock or make progress. Never declare a deadlock just because a thread shows `WAITING`: idle thread pool workers wait normally.

### 18.2. Interpretation Clues

| Signal | Hypothesis | Further verification |
|---|---|---|
| Many threads in JDBC execute/read | Slow SQL, DB, or network | DB waits, query tracing |
| Pool borrow waits | Exhausted connections, leaks, or long transactions | Hikari/JDBC pool metrics |
| Multiple `BLOCKED` on the same monitor | Lock contention | Lock owner and code path |
| 100% CPU, many `RUNNABLE` in one method | Hot loop, serialization, heavy compute | Authorized CPU profiling / JFR |
| Mostly `WAITING` workers while clients time out | Bottleneck upstream of app or on another pool | LB/Connector/network/async metrics |
| Thread count climbs without dropping | Thread leak or load/tuning | Thread history, classloaders/lifecycle |

**Thread dumps can contain class names, queries, URLs, and PII in stacks/messages.** Store them with access controls and retention limits, sharing only sanitized excerpts.

## 19. JVM: CPU, GC, Heap, Metaspace, and OOM

An alive Tomcat process can still **stop serving effectively** due to GC pauses, CPU starvation, memory pressure, or exhausted native resources.

Distinguish these phenomena:

| Phenomenon | Symptom | Next check |
|---|---|---|
| Sustained high JVM CPU | p99 climbs, process CPU saturated | Policy-approved CPU profiling / JFR |
| Long GC pauses | Simultaneous latency spikes across endpoints | GC logs, pause histogram |
| Full heap, frequent Major GCs | Throughput drops, allocation pressure | Heap trend, allocation profiling |
| `java.lang.OutOfMemoryError: Java heap space` | JVM stalls or fails | Heap config, authorized dumps |
| `OutOfMemoryError: Metaspace` | Class metadata / classloader churn | Class counts, redeploy history |
| Container `OOMKilled` | Process killed by kernel/cgroup and restarted | Orchestrator events, RSS vs. limits |
| Native/direct memory exhaustion | Normal heap while RSS or native allocs fail | Direct buffer metrics, NMT if enabled |
| Thread exhaustion | Cannot spawn threads / requests stall | Thread count, OS process limits |

### 19.1. JVM Metrics Do Not Replace OS Metrics

- `-Xmx` caps **Java heap**, not total JVM RSS.
- Metaspace, direct buffers, code cache, thread stacks, and native allocations consume off-heap memory.
- Container memory limits can be exceeded even before Java heap reaches `-Xmx`.
- Cgroup CPU throttling can delay heartbeats and health checks even when a single CPU metric looks underutilized.

Never blindly “bump the heap” upon seeing 503 or timeouts. If the bottleneck is JDBC pool waiting or proxy routing, raising `-Xmx` solves nothing.

### 19.2. Lightweight Diagnostic Commands First

~~~bash
# Pick the right JVM PID and verify permissions.
jcmd -l

# Heap summary (not a full heap dump).
jcmd <JAVA_PID> GC.heap_info

# Runtime/JVM flags if permitted.
jcmd <JAVA_PID> VM.flags
~~~

`jcmd` introduces overhead, especially heavier commands like `GC.class_histogram`, JFR, and heap dumps. Avoid dumping production heaps merely for a slow request; heap dumps pause the JVM, can fill disks, and contain credentials/PII.

### 19.3. When to Take a Heap Dump?

Only when you have a memory-leak/retained-object hypothesis, safe disk space, authorization, and an incident procedure. Write dumps to protected paths with clear sharing, retention, and cleanup rules. If the kernel **OOMKilled** the JVM, there may be no Java `OutOfMemoryError` or dump at all; check cgroup/Kubernetes events rather than hunting for an HPROF file.

## 20. Dependency Layer: DB, Cache, Queues, and External APIs

Once requests enter the application and thread stacks show downstream waits, shift focus away from the Connector.

~~~mermaid
flowchart TD
    R["HTTP request"] --> S["Servlet/service"]
    S --> POOL["JDBC connection pool"]
    POOL --> DB["Database"]
    S --> CACHE["Redis/cache"]
    S --> API["HTTP client / upstream API"]
    S --> MQ["Queue/message broker"]
    DB --> LAT["Latency / errors / pool waits"]
    CACHE --> LAT
    API --> LAT
    MQ --> LAT
~~~

### 20.1. JDBC: Pool Wait vs. Slow SQL

| Symptom | Hypothesis | Evidence |
|---|---|---|
| Connection acquire timeout | Pool out of free connections | Active/idle/pending, leaks/long txns |
| Query takes 20s | Slow SQL, lock, DB network | DB execution plan, lock waits |
| DB connect refused | DB endpoint/listener or ACL | DB host/port/network diagnostics |
| Only one node fails DB | Node DNS/route/firewall/credential mismatch | Per-node config/connection tests |
| DB latency climbs after deploy | Query regression, schema, or txn load | Tracing / query metrics |
| Pool active always max, DB CPU low | App holds connections too long / leaks | Thread dumps, transaction boundaries |

**Tomcat `maxThreads` and JDBC `maximumPoolSize` are different.** With 200 Servlet workers and 20 DB connections, requests queue on the pool even while Tomcat accepts traffic.

### 20.2. Caches and Session Stores

Redis/cache timeouts can slow or break logins, carts, or auth even while MySQL stays healthy. Check latency, evictions, TTLs, reconnect storms, and serialization compatibility. Never flush a production cache to “test” without assessing user impact.

### 20.3. External HTTP Calls

HTTP clients have separate connect and read/response timeouts. When outbound calls slow down together, inspect DNS, TLS, circuit breakers, retries, and connection pools on **Tomcat's outbound path**, not solely inbound client traffic.

### 20.4. Retry Storms

~~~text
DB slow -> App waits
    -> LB 504 -> Client retries
    -> App starts more DB queries
    -> DB becomes slower
    -> More 504
~~~

Mitigations can include rate limiting, bounded retries with jitter, circuit breakers, load shedding, and idempotency. Production changes must follow incident commander/change protocols; never add unbounded retries.

## 21. OS and Container Limits: Healthy “On Paper” Processes

Metrics to check outside the JVM:

- CPU quota / cgroup throttling.
- RSS, container memory limits, and OOM events.
- Open file descriptors and process/thread limits.
- Socket states: `ESTABLISHED`, `TIME_WAIT`, SYN backlog.
- Disk usage/inodes and ability to write logs/temp/uploads.
- Network RX/TX drops, retransmissions, connection tracking.
- Differing DNS resolvers or cgroup namespaces between host and container.
- Node/pod rescheduling, readiness/liveness probes, and termination grace periods.

Read-only examples on a Linux lab:

~~~bash
# Listening sockets; never guess PID from filenames.
ss -lntp

# Filesystem space and inodes.
df -h
df -i

# File descriptor limits of the current shell,
# not necessarily the limits of the JVM service:
ulimit -n
~~~

`ulimit -n` in an operator's shell **does not prove** the systemd/container JVM shares that limit. Inspect effective process/service limits per policy.

### 21.1. Subtle Failures

Tomcat can keep returning `/health/live` while uploads return 500 because the temp directory is full. Or access logs stop writing because `logs/` ran out of permissions or disk while Servlets keep running. Never conclude “no requests arrived” simply because a log file stopped growing.

### 21.2. Kubernetes / Container Context

Observation commands (strictly in authorized namespaces):

~~~bash
kubectl get pods -n shop-staging -o wide
kubectl describe pod shop-tomcat-0 -n shop-staging
kubectl logs shop-tomcat-0 -n shop-staging --since=15m
~~~

These are lab/staging examples, not real Pod names. Logs can contain PII; inspect and store strictly within policy. Watch `RESTARTS`, readiness transitions, image/version, `OOMKilled`, and liveness probe failures. A Ready Pod does not guarantee the database, session replication, or business endpoints are healthy.

## 22. Reading Tomcat Logs by Layer and Time

Tomcat writes across multiple distinct log sources:

| Source | What it records | Limitations |
|---|---|---|
| `catalina`/JULI lifecycle logs | Engine/Host/Context startup, warnings/errors | Not a complete per-request log |
| `localhost`/webapp logs | Deployment/Context errors per logging config | May omit successful requests |
| `AccessLogValve` | HTTP request method/path/status/duration | Records only configured fields, rarely root cause |
| Application logs | Handlers, services, business logic, stack traces | Misses requests blocked before the app |
| Proxy/LB logs | Downstream/upstream status, latency, target | Cannot see internal Servlet failures |
| JVM GC/JFR diagnostics | Pauses, CPU/allocs/threads | Not automatically tied to request IDs |
| DB/cache logs/metrics | Downstream operation state | Do not always carry trace IDs |

### 22.1. Privacy-Conscious `AccessLogValve` Sample

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="requests"
       suffix=".log"
       pattern="%t %a %m %U %s %D" />
~~~

- `%t` timestamp.
- `%a` client address per Valve/access-log configuration.
- `%m` HTTP method.
- `%U` URL path **without query string**.
- `%s` response status.
- `%D` elapsed request processing time (milliseconds per Tomcat 10.1 docs).

Never log `%S` (session ID), full headers/cookies, or `%q` when tokens or PII may appear. When using `RemoteIpValve`, check `requestAttributesEnabled` in `AccessLogValve` so logs capture the right client address.

### 22.2. Reading Timelines Instead of Hunting for One “Pretty” Exception

Example:

~~~text
14:00:00 deploy build b72
14:00:15 DB connection acquisition p99 climbs
14:00:23 Servlet busy threads hit limit
14:00:28 LB upstream read timeouts begin
14:00:30 User-facing 504s rise
14:01:10 client retries amplify traffic
~~~

This is an illustrative timeline. Fixing only the final Tomcat error in the chain misses the root layer. Align timestamps to UTC, verify synchronized clocks, and account for log buffering.

## 23. Tracing and Per-Hop Timing

A request can be broken down into:

~~~text
total_client
  ├── DNS + connect + TLS (client -> edge)
  ├── edge routing/queue
  ├── LB -> upstream connect
  ├── Tomcat request parsing/queue
  ├── Filter/auth
  ├── business code
  │     ├── DB borrow wait
  │     ├── SQL execution
  │     └── external API latency
  └── response serialization/network
~~~

Never sum metrics with overlapping semantics (e.g. `curl time_starttransfer` is an elapsed timestamp from start, not isolated upstream time).

### 23.1. Spans and Request IDs

- Use W3C Trace Context (`traceparent`) per deployed instrumentation.
- Normalize/sanitize incoming trace IDs; never treat them as authentication.
- Tag node ID, release, route template, status, and dependency call category.
- Never put raw user IDs, tokens, or sessions into span attributes.
- Propagate context explicitly across async executors, threads, and processes using framework support.

### 23.2. Separating Queueing from Processing

A trace starting inside the controller misses LB queueing, Tomcat backlog, and pre-handler Filters. If the client sees 12s while the app trace shows 1s, do not immediately declare the app innocent: compare edge, upstream, network, and clock alignment.

## 24. Controlled Comparisons to Separate Boundaries

Before finding root cause, choose comparison pairs holding as many variables constant as possible:

| Comparison | Hold constant | Difference measured |
|---|---|---|
| Public URL vs. approved direct upstream | Method/path/body/Host | LB/rewrite/TLS/upstream hop |
| Node A vs. Node B | Release/route | Host-specific config/network/GC |
| New release vs. prior release | Traffic/test fixtures | Regressions/dependencies/API |
| HTTP vs. HTTPS | App route | TLS/proxy/scheme headers |
| IPv4 vs. IPv6 | Hostname/endpoint | AAAA/IPv6 routing |
| Authenticated vs. anonymous | Route/method | Session/CSRF/Realm/Filter |
| Read-only vs. write | Dependency | DB locks/transactions/idempotency |
| Health endpoint vs. business endpoint | Public path | App/dependency behavior |

### 24.1. “Change One Variable” Is a Priority, Not an Absolute Law

In production, LBs rebalance across nodes, autoscalers launch new instances, caches shift, and DB load fluctuates. Document concurrent changes and confidence levels. Avoid spawning multiple ad-hoc config tweaks during an incident so you always know which change restored service.

## 25. Reading Tomcat JMX Metrics Accurately

Common ObjectNames (varying by version, Connector, service, domain, and Executor):

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
Catalina:type=Manager,host=...,context=...
~~~

Useful metrics:

- `currentThreadsBusy`, `currentThreadCount` for platform-worker pools.
- Connection count / `maxConnections` per Connector/ProtocolHandler.
- `RequestCount`, `ErrorCount`, `ProcessingTime` (check units carefully).
- Active session count, created/expired counters.
- Servlet/Context processing errors.
- Framework/provider JDBC pool metrics.
- GC pauses, heap/non-heap usage, classloading.
- OS CPU/RSS/FDs and LB upstream latencies.

With shared Executors or virtual threads, Connector `maxThreads` may not reflect actual workers; inspect the Executor or runtime thread model. Protect remote JMX with authentication, encryption, and network ACLs; never expose JMX publicly to debug.

### 25.1. Minimum Triage Dashboard

| Chart | Question |
|---|---|
| LB 4xx/5xx by target | Failing on all nodes or one node? |
| Upstream connect/read latency | Stalled before HTTP or waiting on app? |
| Tomcat busy threads/connections | Is the Connector saturated? |
| JVM GC pause/CPU/RSS | Is the JVM stalling or OOMing? |
| DB active/idle/waiters | Pool or SQL bottleneck? |
| Route-level p95/p99 | Which endpoint slowed down? |
| Deployment/config events | Do errors align with a change? |
| Session/login errors | Cookies, SSO, or failover? |

## 26. When to Roll Back, When to Restart, When to Keep Diagnosing

### 26.1. Mitigate Impact Without Flying Blind

With strong evidence a new release triggered 5xx right after rollout, rollback or canary traffic shifting can cut errors fast. If the DB primary is down, rolling back the app will not help. If nodes repeatedly `OOMKilled`, restarting will not cure a memory leak and can trigger a restart storm.

Before major interventions:

1. Identify the decision owner/incident commander per organizational policy.
2. Save timelines, release/config diffs, and key metrics.
3. Assess blast radius and rollback risk.
4. Pick reversible mitigations: drain bad nodes, disable evidenced feature flags, cap retries, roll back releases.
5. Execute under authorized change control; measure error rate and latency afterward.
6. Never delete logs/dumps or silence monitoring just to “clean up.”

### 26.2. Restart Is Mitigation, Not Diagnosis

Restarting can:

- Wipe in-memory sessions.
- Erase thread deadlock, queue, and leak states.
- Destroy timing evidence.
- Trigger cold-cache and DB connection storms.
- Worsen container health flapping.

If you must restart to restore users, document the decision, capture low-intrusion snapshots while safe, and finish root-cause analysis after stability returns.

## 27. Case Study 1: 502 from Upstream `Connection refused`

**Assumed context:** Post-deploy, roughly 25% of `/shop/orders` requests return 502 while the rest return 200.

~~~text
Public: GET /shop/orders -> 502
LB target set: A, B, C, D
LB error: connect() refused to 10.20.0.13:8080
Tomcat C PID: running
ss -lntp on C: 127.0.0.1:8080 LISTEN
Tomcat A/B/D: 10.20.0.x:8080 LISTEN
~~~

### 27.1. Isolation

1. Public DNS and TLS pass from the same vantage.
2. LB target history shows failures concentrated on node C.
3. LB→C connect refused: no reason to debug Servlets yet.
4. `ss` proves C bound loopback only, blocking an LB on another host.
5. This is **Connector address/interface configuration**, not a business exception.

### 27.2. Recovery and Acceptance

- Following approved procedure, drain C from traffic while fixing bind/firewall settings.
- Do not switch blindly to `0.0.0.0` if that creates public exposure; use private NICs and ACLs.
- Restart/apply container config per procedure.
- Verify LB→C connect, HTTP Context readiness, and a read-only business request.
- Return C to the pool via canary; watch 502s, latency, and target balance.
- Add post-deploy preflight assertions for effective listener addresses.

**Lesson:** A live process and listening port do not prove the interface the LB uses has a listener.

## 28. Case Study 2: 504 from Database Pool Waits

**Assumed context:** `GET /shop/orders` p99 suddenly jumps past 10 seconds; LB upstream read timeout is 10 seconds.

~~~text
LB: status=504 upstream_read_timeout=10s
Tomcat: busy workers increased to limit
JVM: CPU moderate, GC pauses normal
Thread dumps: many request threads waiting for JDBC pool
DB pool: active=20, pending=170
DB slow query/locks: increased since 14:04
Deploy event: new query path enabled at 14:03
~~~

### 28.1. Layered Reasoning

1. DNS/TCP/TLS pass.
2. LB connects to Tomcat; timeouts occur waiting for the response.
3. Tomcat Connector has requests in flight; not a 404 route error.
4. Thread dumps show workers waiting on the pool: bottleneck sits in a dependency.
5. DB metrics confirm slow queries/locks matching the timestamp.
6. New feature timing aligns, warranting query regression review (while remembering correlation ≠ causation).

### 28.2. Mitigation

- If authorized, roll back or canary-disable the regressing query path after verification.
- Cap retries/concurrency per incident procedure to prevent storms.
- Optimize queries, transactions, and locks after execution plan and DB owner review.
- Raising `maxThreads` or LB timeouts **does not replace fixing the DB bottleneck**.
- Audit idempotency for timed-out requests that may still have completed on the backend.

### 28.3. Recovery Criteria

p99 and error rates return to target; JDBC pending returns to baseline; requests enforce sensible deadlines; zero duplicate writes; query regression tests added.

## 29. Case Study 3: 503 Due to Zero Healthy Upstreams

**Assumed context:** LB returns 503 after a rolling deployment. Tomcat PIDs exist, yet readiness probes fail.

~~~text
LB: no healthy targets
LB probe: GET /health/ready -> 404
Tomcat Context: deployed at /shop
Working endpoint: /shop/health/ready -> 200
~~~

### 29.1. Isolation

1. Public DNS/TLS pass, so certificates are fine.
2. LB rejects targets because the health check path lacks the Context prefix.
3. Direct Tomcat `/shop/health/ready` passes while `/health/ready` returns 404.
4. This is **LB health routing/config** and a Context path mismatch, not a heap/memory leak.

### 29.2. Recovery

- Fix the health path to match public/internal routing and ownership.
- Keep readiness semantics meaningful without turning liveness into a full downstream sweep.
- Add deployment gates verifying Context paths prior to rollout.
- Re-admit targets only when ready; monitor 503s and traffic distribution.

**Caution:** LB 503s can also come from overload/maintenance, and apps can return 503 directly. Never blame every 503 on health paths.

## 30. Case Study 4: 404 from Proxy Context Rewrite Bug

**Assumed context:**

~~~text
Public request:
  GET https://shop.example.test/api/orders

LB rewrite currently:
  /api/orders -> /orders

Tomcat deployed:
  Context /shop
  Servlet mapping /orders

Expected upstream:
  /shop/orders
Actual upstream:
  /orders
~~~

### 30.1. Controlled Verification

- Public URL returns 404.
- Direct backend `GET /shop/orders` with the right `Host` returns 200.
- Direct backend `GET /orders` returns 404.
- Tomcat logs show the request hit `Host` without selecting `/shop` Context.

Do not blame Servlet mappings when evidence shows the Context prefix was stripped.

### 30.2. Safe Fix

Adjust **one** proxy rewrite rule under change control, then test redirects, cookie `Path`s, error routes, and other endpoints. Never change the entire WAR's Context path just to appease one broken rewrite if existing clients rely on the current Context.

## 31. Case Study 5: HTTPS Login Loop from Forwarded Scheme/Cookies

**Assumed context:** `GET /shop` loads, yet login enters a 302 loop between HTTP and HTTPS after an ingress change.

~~~text
Browser public URL: https://shop.example.test/shop
LB terminates TLS
Tomcat Connector: internal HTTP
App observes scheme=http, isSecure=false
Redirect Location: http://shop.example.test/login
Session cookie: Secure/Path settings inconsistent
~~~

### 31.1. Isolation

1. Public TLS passes and the Servlet/app itself is responding.
2. Wrong-scheme 302 redirects occur because the app/container does not know the original scheme was HTTPS.
3. Verify trusted proxy headers: `X-Forwarded-Proto` or `Forwarded`.
4. Inspect `RemoteIpValve`/Spring forwarded headers and trust boundaries.
5. Check cookie `Secure`/`SameSite`/`Path` across the auth flow.
6. Test in a real browser if cross-site SSO is involved, since `curl` does not enforce `SameSite` like browsers.

Never trust arbitrary forwarded headers or strip `Secure` from cookies to “fix login loops.” Fix proxy sanitization and container/framework settings within the trusted boundary.

## 32. Case Study 6: Only Some Users Lose Sessions

**Assumed context:** UI works normally overall, yet 10% of users are forced to re-login whenever one Tomcat node restarts.

Check:

- Does the failure rate align with a specific target node or zone?
- Are sessions stored in local RAM, Tomcat Cluster, or an external store?
- Does LB sticky routing use `JSESSIONID.jvmRoute` or a separate cookie?
- Are sessions replicated/readable on the new node?
- Are session attributes `Serializable` and compatible?
- Do cookie `Path`/`Secure` flags prevent browsers from sending them?
- Are the replication channel, Redis/session store, and auth framework healthy?

### 32.1. Testing Without Exposing Tokens

Using a test account and a harmless session marker in staging, create state on node A, fail over to B via an approved drill, and assert both the marker and auth state. **Never log raw `JSESSIONID`s** or session contents. If the marker disappears even when the LB routed cleanly, the bug is not merely load balancer routing.

### 32.2. Availability vs. Consistency

Sticky sessions merely route normal traffic back to one node; replication or an external store determines whether state survives node loss. You cannot claim RPO=0 without testing whether last-second updates are lost right as node A dies.

## 33. Production Runbook: 10-Step Triage

Below is a template workflow adaptable to your organization's roles and incident policies.

### Step 1 — Assess Urgency

- Incident severity, impacted SLOs/error budgets, service owner.
- Current phase: newly detected or actively recovering?
- Any data loss, duplicate writes, or security impact?
- Who holds authority to modify LB, Tomcat, DB, and infrastructure?

### Step 2 — Freeze or Inventory Related Changes

List deploy, config, certificate, DNS, network, and DB schema changes inside the time window. If a feature rollout is ongoing and elevating errors, the incident owner decides on pause/rollback per risk review.

### Step 3 — Build a Minimal Reproducer

Pick an authorized endpoint, exact method, prepared test account/fixture, and finite timeouts. Capture public status, timings, request ID, and node ID following privacy rules.

### Step 4 — Verify DNS, TCP, and TLS

- DNS A/AAAA/CNAME/TTL and resolver view.
- TCP connect to exact IP/port and listener.
- TLS SNI, certificate, chain, and expiry.
- If these fail, stop chasing Servlet code for that request.

### Step 5 — Compare LB and Upstream

Verify target health, routing/rewrites, upstream connect/read timeouts, and who generated 502/503/504. Compare identical requests across public vs. approved direct nodes.

### Step 6 — Check Tomcat Connector and Context

- Listeners, bindings, and protocols.
- Connections, busy workers/Executor, accept backlog.
- Context startup/deployment, Host/Servlet mappings.
- Check whether access logs contain the request; keep logged fields sanitized.

### Step 7 — Check Filters, Servlets, and JVM

- Auth/CSRF/cookies/sessions.
- Exceptions and application traces.
- JVM CPU/GC/heap/RSS.
- Thread dumps/JMX where appropriate and authorized.

### Step 8 — Check Downstream Dependencies

DB pool/waits/SQL, cache/Redis/session stores, message queues, external HTTP clients, and egress DNS/TLS. Identify the first slow/failing dependency with evidence.

### Step 9 — Apply Reversible Mitigation and Re-Measure

Pick the lowest-risk authorized action: traffic shift, canary disable, rollback, load shedding, capacity scaling, or fixing broken health checks. Measure user-visible error rates, p95/p99, and session continuity afterward; never treat restarts as root causes.

### Step 10 — Document Findings and Prevention

Write the timeline; distinguish trigger, root cause, contributing factors, impact, and detection gaps. Add alerts, regression tests, runbook updates, and audit artifacts for secret exposure.

## 34. Lab 1: DNS → TCP → TLS → HTTP

**Goal:** distinguish DNS failure, TCP refusal/timeout, TLS validation failure, and HTTP error responses.

**Scope:** managed lab/staging only. Prepare `shop-staging.example.test` mapped to a team-owned test system exposing an HTTPS health endpoint. Hostnames/IPs here are placeholders; never run commands against them outside a provisioned lab.

### 34.1. Steps

1. Record expected DNS records and upstream IP.
2. Run `getent ahosts` or `dig` and compare against expected records.
3. Run a short-timeout TCP connect probe to port 443.
4. Run `openssl s_client` with `-servername` and certificate verification.
5. Run `curl` GET with `--connect-timeout` and `--max-time`.
6. Compare the public endpoint against the test IP via `--resolve` while keeping the URL hostname.
7. Record method/path, HTTP status, and connect/TLS/TTFB timings.
8. Fault-inject one factor **in the lab** (wrong test DNS record, stopped listener, intentionally wrong staging cert) and observe differing symptoms.
9. Restore the lab and confirm health passes.

### 34.2. Sample Results Table

| Lab fault | Expected evidence | Layer to investigate |
|---|---|---|
| Missing DNS record | Resolver error, no IP returned | DNS |
| Valid host, no listener | TCP refused | Listener/port |
| Network policy drop | Connect timeout | Route/ACL/network |
| Server returns wrong-SNI cert | TLS verification fails | TLS/SNI/certificate |
| TLS passes, HTTP 404 | HTTP response received | Route/Context/application |
| TLS passes, HTTP 200 | Basic path to endpoint works | Still needs functional checks |

**Lesson:** Do not edit Servlets to fix a DNS `NXDOMAIN` or certificate SAN mismatch.

## 35. Lab 2: Broken Proxy Route and 503 Health Check

Two-hop topology:

~~~text
Test client
    |
    v
Reverse proxy :443
    |
    v
Tomcat :8080, Context /shop
    |
    v
GET /shop/health/ready
~~~

### 35.1. Scenario A — Path Rewrite

1. In the lab reverse proxy, add a rule rewriting `/api/orders` to `/orders`.
2. Tomcat serves `/shop/orders`.
3. GET via proxy returns 404; direct GET to the right Context returns 200.
4. Capture evidence from proxy access logs, Tomcat `AccessLogValve`, and Context startup logs.
5. Fix the rewrite to `/shop/orders` and retest.
6. Also inspect redirects and cookies if authentication is enabled.

### 35.2. Scenario B — Health Path

1. LB probes `/health/ready` by mistake while the app serves `/shop/health/ready`.
2. Confirm the LB marks targets unhealthy.
3. Confirm direct correct path returns 200 while wrong path returns 404.
4. Update the probe path to the right internal URL with approval.
5. Wait for the LB to mark targets healthy and assert traffic routes properly.
6. Add a regression test asserting the health path in the deploy contract.

### 35.3. Pass Criteria

- Explain why 503 came from the LB while 404 appeared at the upstream probe.
- Avoid blaming DB or GC when evidence shows a path mismatch.
- Never delete Contexts or disable health checks to hide errors.

## 36. Lab 3: 504 from Slow Upstream and Dependency Bottleneck

**Goal:** demonstrate an end-to-end timeout chain without touching production DBs. Use an internal mock dependency with a bounded delay or a prepared lab app.

### 36.1. Topology

~~~text
Client timeout 5s
       |
       v
Reverse proxy timeout 7s
       |
       v
Tomcat lab app -> Fake downstream API delay 9s
~~~

Timeout numbers are **practice assumptions**, not production SLOs.

### 36.2. Procedure

1. Enable a bounded-delay test endpoint using no real tokens or data.
2. Cap concurrency and total requests to avoid self-DoS.
3. Send a request with a 5-second client timeout.
4. Observe the client timing out while Tomcat/app may continue running.
5. Send another request allowing the client to wait longer than the proxy; observe the proxy returning 504 at 7 seconds.
6. Record fake dependency duration and backend completion time in app logs/traces.
7. Lower dependency delay from 9s to 100ms and re-measure responses.
8. Test a small lab concurrency cap and watch queueing/p99.
9. Disable the fault-injection endpoint and clean up afterward.

### 36.3. Pass Criteria

- Distinguish client timeout, proxy 504, and Tomcat `connectionTimeout`.
- Never assume “proxy 504” means the Connector cannot accept TCP.
- Explain why non-idempotent retries worsen outages.
- Produce a timezone-aligned timeline across at least two layers.
- Avoid raising `maxThreads` or proxy timeouts endlessly to dodge the root cause.

## 37. Lab 4: JVM/Connector Health and Thread Dumps

**Goal:** observe differences between CPU-bound work, blocking dependencies, and idle workers in a Tomcat lab without impacting production.

### 37.1. Setup

- Test Tomcat server with Context `/shop` and a bounded synthetic-work endpoint.
- Monitoring for JVM CPU/GC, Connector busy threads, requests, and latency.
- Permission to run `jcmd` against the test JVM.
- Zero non-lab traffic.

### 37.2. Observations

1. While idle, record baseline `currentThreadsBusy`, thread count, CPU, and GC.
2. Run bounded blocking fake downstream calls; record pending waits and thread dumps.
3. Run bounded CPU calculations; compare CPU against latencies/traces.
4. If using a shared Executor, inspect the Executor MBean rather than assuming Connector `maxThreads`.
5. Capture `jcmd Thread.print` in the lab and identify waiting vs. running stacks.
6. Stop load and watch metrics return to baseline.
7. Confirm threads, processes, and ports are cleaned up.

### 37.3. Self-Check Questions

- If busy threads are high yet CPU is low, what causes fit (DB waits, locks, network)?
- If CPU is high yet busy threads are low, could GC, background jobs, or another task be running?
- If RSS exceeds container limits while heap is not full, what native regions must you check?
- If the JVM is `OOMKilled`, why might no Java OOME appear?
- If the worker pool uses an Executor or virtual threads, how does interpreting `maxThreads` change?

Never take heap dumps on a live user JVM for a lab exercise; use authorized dummy data only.

## 38. Lab 5: Sessions, Authentication, and Cookie Paths

**Goal:** isolate login loops/403s and session drops across proxy, Servlet, and Session Manager.

### 38.1. Test Scenarios

1. Use a staging app with `/shop/login` and `/shop/profile` plus a harmless test account.
2. Verify auth responses, cookie flags, and redirect paths over HTTPS.
3. Verify the app sees accurate `getScheme()`/`isSecure()` behind the proxy.
4. Test both public and internal URLs with consistent Host/path; **never print raw cookies**.
5. Send GET/POST requests with test CSRF tokens per framework; separate 401 from 403.
6. With two Tomcat nodes, verify sticky routing/session store or replication using a synthetic session marker.
7. Run a planned failover drill in the lab and confirm whether the marker survives.
8. Restore configs, remove test accounts/cookies, and close debug endpoints.

### 38.2. Results to Record

| Transition | Outcome | Analysis direction |
|---|---|---|
| Public HTTP→HTTPS | Redirects to right public host/scheme | Proxy / `RemoteIpValve` |
| Successful login | Session cookie sets proper flags | Security / Servlet |
| Next request | Browser sends cookie on right Path | Cookie scope |
| POST with invalid token | 403 per policy | CSRF |
| Node A→B | State matches replication design | Session continuity |
| Logout | Session invalidated per contract | App / security |

If testing with `curl` alone, note that `curl` does not fully validate browser `SameSite` rules. For cross-site SSO, add authorized browser testing.

## 39. Quick Lookup Matrix: Symptom → Next Diagnostic Check

| Initial symptom | Least-intrusive next check | Do not jump to conclusions |
|---|---|---|
| `Could not resolve host` | DNS A/AAAA/CNAME and resolver view | Tomcat crashed |
| `Connection refused` | Inspect listener IP:port and target group | App threw an exception |
| Connect timeout | Network route/ACL, LB target health | DNS only |
| TLS verify error | SNI/SAN/CA/chain/expiry | Disabling cert verification is safe |
| TLS `wrong version number` | Does protocol match the port? | Bad Servlet mapping |
| HTTP 502 | LB upstream connect/response logs | Tomcat is definitely down |
| HTTP 503 | Identify 503 emitter and healthy target count | Overload only |
| HTTP 504 | Compare LB read timeout, Tomcat access log, DB trace | Proxy timeout simply too short |
| HTTP 404 | Host/Context/Servlet mappings and proxy rewrites | App code missing |
| HTTP 400 | Connector parser/logs and sanitized request bytes | App validation |
| HTTP 401 | Credentials/session/auth chain | Network blocked |
| HTTP 403 | CSRF/Realm/Filter/WAF/`RemoteCIDR` | Open all permissions to test |
| HTTP 413 | Proxy limits, Tomcat form parsing, multipart | One property fixes everything |
| Login loop | Public scheme, forwarded headers, Cookie Path/SameSite | Just turn off `Secure` cookie |
| 200 with wrong body | Cache/version/session/route-specific behavior | Incident is over |
| p99 climbs, CPU low | Thread dump, JDBC waits, network latency | Need more CPU |
| p99 climbs, CPU high | GC logs, CPU sampling, hot code paths | Need larger heap |
| Constant restarts | `OOMKilled`, probes, crash logs | Definitely JVM heap OOME |
| PID alive, port closed | Connector startup/bind errors | App is ready |
| Silent app logs | LB/access logs/Connector path, logging config | Request never reached host |
| Single Pod failing | Compare version/config/port/network/CPU/GC | Roll back the whole cluster |
| Sessions lost post-deploy | Sticky/replication/store/cookies | Proxy route definitely wrong |
| Only POST fails | CSRF/multipart/body limits/idempotency | TCP failure |
| Only IPv6 fails | AAAA/IPv6 routes/ACLs | Turn off IPv6 everywhere |
| Only uploads fail | Proxy size, temp disk, multipart parser | Business logic uninvolved |

Use this matrix to pick the **next check**, not to replace incident investigation. When two symptoms coincide across distinct request paths, correlate timelines and node IDs before assuming a single cause.

## 40. Production Checklist Before and During Incidents

### Pre-Incident Readiness

- [ ] Request path diagram from client to database covering DNS, TLS termination, LB, Connector, Context, and dependencies.
- [ ] Inventory of Hosts, Contexts, Connectors/ports, app versions, and owners.
- [ ] Known health endpoints, readiness vs. liveness semantics, and LB thresholds.
- [ ] Correlation request IDs flowing across proxy, Tomcat, app, and downstream.
- [ ] Access logs capturing status, route, duration, and node ID under privacy policy.
- [ ] Dashboards for errors, p95/p99 latency, traffic, and saturation.
- [ ] Metrics for Connector workers/connections/Executor and JVM CPU/GC/RSS.
- [ ] Metrics for DB pool active/idle/pending, slow queries, and cache/session stores.
- [ ] Security policies governing diagnostics/heap/thread dumps and JMX access.
- [ ] Runbooks for rollback/canary, health checks, session drain, and escalation.
- [ ] Synthetic tests for public HTTPS, read-only business flows, and auth.
- [ ] Alerts when LB unhealthy targets rise or Tomcat Contexts fail to start.

### During an Incident

- [ ] Record time window, timezone, user impact, route, request ID, release, and node.
- [ ] Never guess root cause from an HTTP status alone.
- [ ] Verify DNS/TCP/TLS before diving into Servlets.
- [ ] Compare public routes against approved direct upstreams using equivalent requests.
- [ ] Determine which layer emitted 502/503/504.
- [ ] Inspect listener bindings, protocols, health targets, and proxy rewrites.
- [ ] Inspect Context/Host/Servlet mappings and Filter/Realm/session state.
- [ ] Correlate app logs with proxy/access logs by request ID and timestamp.
- [ ] Inspect JVM threads/GC/memory only when evidence points there.
- [ ] Inspect dependencies and connection pools if threads are waiting.
- [ ] Distinguish client, proxy, Connector, Servlet, and DB timeouts.
- [ ] Never disable TLS verification, auth/CSRF, or expose AJP/JMX to debug.
- [ ] Never print cookies, tokens, raw session IDs, or confidential bodies.
- [ ] Bound all test commands with timeouts and approved scope to protect production load.
- [ ] Ensure mitigations are authorized and rollback-ready.
- [ ] Measure user-visible health and error rates after each change.

### Post-Recovery

- [ ] Document **trigger**, **root cause**, and contributing factors backed by evidence.
- [ ] Produce a “last known good → first bad → mitigation → recovered” timeline.
- [ ] Add regression tests covering the routing, timeout, Servlet, or dependency root cause.
- [ ] Plan metric/trace additions where evidence was missing.
- [ ] Audit saved logs/dumps against retention and access policies.
- [ ] Never treat a restart or rollback as a root-cause explanation.
- [ ] Update runbooks, ownership, and alerts from real lessons learned.

## 41. Postmortem and Isolation Report Template

~~~markdown
# Incident Review: INC-EXAMPLE

## Impact
- Service / SLO:
- Start/end timestamps (UTC):
- Proportion of requests/users affected:
- Data integrity / security impact:

## Observed Symptoms
- Public status/latency:
- Affected methods/routes:
- Affected nodes/regions:

## Hop-by-Hop Evidence
- DNS:
- TCP and listeners:
- TLS:
- LB route/health and upstream timings:
- Tomcat Connector/Context:
- Filter/Servlet/application:
- JVM/GC/threads:
- Database/cache/external services:

## Timeline
- Last known good:
- First bad:
- Deployment or configuration changes:
- Mitigation:
- Recovery verified:

## Analysis
- Trigger:
- Root cause:
- Contributing factors:
- Hypotheses ruled out:

## Recovery and Prevention
- Actions taken / owner:
- Validation / metric comparison:
- Regression tests:
- Monitoring improvements:
- Follow-ups and due dates:
~~~

Never fabricate numbers in a real incident report. Where evidence is missing, write **“unverified”** and specify the follow-up check rather than presenting hypotheses as facts.

### 41.1. What Makes Evidence Strong Enough?

A credible root-cause finding normally has:

1. A matching timeline.
2. A mechanism explaining the symptom.
3. Direct evidence observed at the failing layer.
4. A control comparison or targeted change making the symptom disappear.
5. No major competing hypotheses left unaddressed.
6. A follow-up test reproducing or preventing recurrence.

For example, “502 caused by Connector binding loopback only” is far stronger than “502 because Tomcat was weak,” because `ss`, LB connect errors, and changing the bind address are independently verifiable.

## 42. Learning Outcomes

Learners can:

1. Trace requests from DNS/TCP/TLS through LB, Tomcat Connector/Mapper/Filter/Servlet to JVM and dependencies.
2. Separate symptoms from root causes and record time windows, request IDs, and blast radius.
3. Run `dig`, `getent`, `ss`, `curl`, and `openssl s_client` minimally and safely in authorized environments.
4. Explain why `curl` DNS/TCP/TLS/TTFB/total outputs are cumulative timestamps rather than additive durations.
5. Distinguish `Connection refused`, connect timeouts, TLS handshake failures, and HTTP statuses.
6. Pinpoint where 400/401/403/404/502/503/504 originated using proxy, access, and app logs.
7. Compare public URLs against approved direct upstreams to spot proxy route/rewrite/health bugs.
8. Interpret `maxThreads`, `maxConnections`, `acceptCount`, shared Executors, and timeouts accurately.
9. Locate Context path/Host/Servlet mapping bugs without blindly editing business code.
10. Analyze login loops, CSRF/Realm/Filter rules, and cookie/session/failover failures.
11. Know when to take thread dumps/JMX and separate GC/heap/native OOMs from DB pool waits.
12. Inspect cgroups/containers, CPU throttling, FDs, disks, and ports even when processes stay alive.
13. Use tracing/correlation without leaking secrets and compare pre/post-deployment metrics.
14. Explain why rollbacks/restarts are mitigations rather than root-cause diagnoses.
15. Execute five isolated fault-injection labs and write an evidence-backed runbook/postmortem.

**Conclusion:** Isolating failures from network to application is a sequence of **targeted measurements**: prove where requests fail, prove prior hops work, collect evidence at the next hop, tie symptoms to changes and metrics, recover with authorization, and validate against SLOs. Done right, operators avoid blindly raising `maxThreads`, disabling TLS verification, restarting JVMs, or patching code solely on seeing 502/504 without knowing why.

## References

- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, `keepAliveTimeout`, request parsing, and limits.
- [Apache Tomcat 10.1 — Valve Component](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `AccessLogValve`, `RemoteIpValve`, access restrictions, forwarded metadata, and log patterns.
- [Apache Tomcat 10.1 — Executor Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared Executor, worker threads, and limits.
- [Apache Tomcat 10.1 — Engine](https://tomcat.apache.org/tomcat-10.1-doc/config/engine.html): Engine/`defaultHost` and request routing.
- [Apache Tomcat 10.1 — Host](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): virtual host mapping and deployments.
- [Apache Tomcat 10.1 — Context](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context path, lifecycle, and deployment config.
- [Apache Tomcat 10.1 — SSL/TLS How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): certificates, TLS Connectors, and `SSLHostConfig`.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX metrics and runtime diagnostics.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, application, and container logging.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): Connector exposure, trusted networks, and hardening.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet dispatch, Filters, Sessions, and lifecycle.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status code semantics.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `--connect-timeout`, `--max-time`, timing fields, and TLS options.
- [OpenSSL s_client documentation](https://docs.openssl.org/3.0/man1/openssl-s_client/): inspecting TLS SNI/peer certificates.
- [JDK 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM diagnostics, thread dumps, heap info, and safety.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): Pod logs, restart reasons, and liveness/readiness diagnostics.
