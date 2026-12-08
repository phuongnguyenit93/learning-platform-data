# Running Multiple Tomcats Behind a Load Balancer

A single Apache Tomcat instance can serve multiple Java web applications, but when you need higher throughput, reduced maintenance impact, or resilience against a single-node failure, you typically deploy **multiple Tomcat instances behind a load balancer (LB)**. This pattern is more than adding two IP addresses to a proxy config. The system must also decide: which request goes to which node, where user sessions live, what data survives when a node fails, how rolling deployments avoid interrupting in-flight requests, who checks node health, and how the original client address/HTTPS scheme reaches the Servlet.

This lesson belongs to the **Clustering and Availability** chapter of the Apache Tomcat module: servlet container architecture, connectors, WAR deployment, sessions, TLS, logging, monitoring, and production operations. The content targets Tomcat 11 running on Java 17+ alongside reverse proxies/LBs such as HAProxy, NGINX, Apache httpd, or equivalent hardware/cloud LBs. Several examples use private IPs and the domain `app.example.test` for illustration; **do not use them as fully hardened production configurations**.

Most importantly: **load balancing, high availability, session affinity, and session replication are four distinct concerns**. Adding two Tomcats can increase processing capacity; only when health checks, failure routing, session strategy, dependency availability, rollouts, and monitoring are properly designed does the architecture achieve the desired availability.

## 1. Architecture of Two Tomcats Behind a Load Balancer

~~~mermaid
flowchart TD
    U["Browsers / API clients"] --> DNS["DNS: app.example.test"]
    DNS --> LB["Load balancer / reverse proxy<br/>TLS + routing + health checks"]
    LB -->|"Internal HTTP or HTTPS"| A["Tomcat A: 10.20.0.11:8080"]
    LB -->|"Internal HTTP or HTTPS"| B["Tomcat B: 10.20.0.12:8080"]
    A --> DB[("Database")]
    B --> DB
    A --> S[("Shared sessions / cache / broker if needed")]
    B --> S
    A -.-> OBS["Metrics + logs + tracing"]
    B -.-> OBS
    LB -.-> OBS
~~~

Standard flow:

1. Clients connect to a single public address, such as `https://app.example.test`.
2. The LB terminates TLS or forwards TCP/TLS to backends according to the architecture.
3. The LB selects a **healthy/ready** backend based on its distribution algorithm and affinity policy.
4. Tomcat processes the Servlet/Filter, session, and JDBC/JNDI work and returns the response through the LB.
5. The LB records errors, request latency, and pool status; Tomcat emits logs/JMX/app metrics.
6. When node A can no longer accept new requests, the LB can route subsequent requests to B; **this does not guarantee that A's session exists on B**.

### Components Not Automatically Managed by Tomcat

| Component | Role | Who Is Typically Responsible? |
|---|---|---|
| Public DNS, public VIP, TLS certificate | Stable single entry point | Network/platform/LB |
| Request routing, health checks, sticky cookies | Distributes traffic and removes failed backends | LB |
| Servlet container, WAR, HTTP Connector | Processes requests | Each Tomcat instance |
| `HttpSession` storage | Holds user state | Tomcat Manager or session framework |
| Session replication | Propagates/replicates state | Tomcat cluster or external session system |
| Database, files/uploads, cache, message broker | Shared business state | Systems external to Tomcat |
| Deploy/rollback and node draining | Controlled node replacement | CI/CD, orchestrator, operations |
| Metrics, traces, incident alerts | Identifies which backend failed and why | Observability stack |

If both WARs are identical yet node A writes uploaded files to local disk, node B **does not automatically see those files**. If a job scheduler runs inside both JVMs without coordination, jobs may execute twice. If a WebSocket is connected to node A, the LB cannot automatically migrate that open connection to B while keeping the socket alive. These issues must be solved at each respective layer.

## 2. L4 vs. L7 Load Balancing: Choosing Based on Needs

A Layer 4 (L4) LB typically makes decisions based on TCP/UDP metadata and connections; a Layer 7 (L7) LB understands HTTP requests, hosts, paths, cookies, and status codes.

| Criterion | L4 TCP | L7 HTTP/HTTPS |
|---|---|---|
| Routing basis | IP/port, connections, flow hash | Host/path/header/cookie/method and backend health |
| TLS | Can pass through or terminate if LB supports it | Usually terminates TLS to inspect HTTP |
| Cookie-based affinity | Not available in pure TCP mode | Can insert/read affinity cookies |
| HTTP path health checks | Appliance-dependent; not default in TCP-only | Directly supported |
| HTTP/2/WebSocket | Forwards TCP streams or proxy-aware depending on product | Must handle protocol/Upgrade/tunneling properly |
| Client IP at Tomcat | May see directly or only LB IP | Usually needs forwarded headers / PROXY protocol |
| Advantage | Simple, minimal HTTP semantics dependency | Fine-grained policy, observability, routing |

**A successful TCP connection does not mean the application is ready.** Tomcat might accept a SYN and return HTTP 500 on every endpoint because its DB pool is uninitialized. An L7 LB should probe a readiness endpoint that verifies the actual required serving state.

### Distribution Algorithms

- **Round robin:** alternates requests/connections; works well for roughly equal nodes, but ignores session size or request duration.
- **Least connections / least outstanding requests:** favors nodes with fewer active connections/requests, useful when request durations vary; be aware that HTTP/2 and WebSocket make connection counts unequal to request counts.
- **Weighted distribution:** stronger nodes take more traffic; requires measuring actual throughput/CPU/memory and capacity.
- **Consistent hash:** stabilizes key-to-node mapping across partial topology changes, but does not replace shared state or guarantee a session exists on a new node.
- **Sticky session:** routes the same client/session to the same backend for an appropriate duration; it is an affinity policy that can pair with an initial distribution algorithm.

No single algorithm fits every workload. Measure per-node RPS, request duration, long-lived connections, session distribution, and CPU/GC before deciding.

## 3. Defining Availability and Failure Domains Before Configuring

Two backends inside the same VM or on the same physical host still share a common point of failure. Two Tomcats in two availability zones sharing one single database can both fail when the database goes down. A single non-HA LB can become a single point of failure.

| Scenario | How Two Tomcats Help | What Else Is Needed |
|---|---|---|
| One JVM crashes | LB removes failed node; other serves new requests | Health detection, session policy, capacity |
| One host fails | Only helps if the two Tomcats are on separate hosts/failure domains | Independent host/network infrastructure |
| LB process/host fails | Backends are healthy but unreachable | HA LB, managed LB, or failover VIP |
| DB fails | Both apps may fail | DB HA and dependency resilience |
| New WAR has a bug on all nodes | Multiple nodes fail together | Canary, staged rollout, rollback |
| ISP/AZ outage | Depends on topology | Multi-AZ, network routing, quorum/consistency |
| Session only on node A | B serves requests but users may lose sessions | Sticky + session replication/shared store, or accept re-login |

A realistic availability model requires explicit targets, such as a 99.9%/99.95% SLO, **RTO** (recovery time), and **RPO** (acceptable data loss). RPO for a shopping cart, draft form, and payment operation may differ. You cannot claim "zero downtime" simply by enabling round-robin.

### A Simple Capacity Rule: N-1

When designing to survive a single-node failure, calculate capacity with **N-1 nodes** remaining:

\[
\text{Peak request load}
\leq (N-1)\times \text{safe sustainable load per node}
\]

This is an ideal bound for uniform nodes, excluding affinity skew, long-lived connections, GC pauses, and downstream bottlenecks.

For example, with three nodes, each load-tested to **400 stable RPS** under SLO and a peak of **600 RPS**: after losing one node, the remaining two nodes split roughly 300 RPS/node (75% of safe capacity), leaving hypothetical headroom. If the peak were 900 RPS instead, two nodes only provide 800 RPS and fall short. Never treat throughput measured under ideal conditions as safe capacity without checking p99 and errors.

## 4. Health Checks: Liveness vs. Readiness

The LB must know **when to send traffic to each instance**. Two health concepts are frequently confused:

- **Liveness:** Is the process/JVM alive enough for the supervisor to keep it running rather than restarting it?
- **Readiness:** Can the instance **currently accept new requests** according to the application's contract?

A TCP health check only confirms the Connector is listening. An HTTP `GET /internal/ready` can reflect that the Context has started, config is loaded, drain state is clear, and critical dependencies are reachable. However, if that endpoint runs an expensive database query every 2 seconds, the health checker itself creates load pressure.

### Requirements for a Readiness Endpoint

1. Return **200** when the node is ready per policy, and **503** when it should not accept new requests.
2. Do not create an `HttpSession`; do not perform logins, DB writes, or data creation.
3. Keep it cheap, idempotent, short-timeout, and accessible only from the LB/monitoring network.
4. Do not leak secrets, sensitive configuration, or internal endpoint lists.
5. Do not report healthy simply because the Java process is alive if the WAR failed to deploy or a critical dependency is broken.
6. Provide a way to flip `ready=false` before a rolling restart to stop new traffic.
7. Do not treat a single random failure as a dead node immediately: configure sensible rise/fall/timeout thresholds.

### Minimal Readiness Servlet

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/ready")
public class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        boolean ready = Boolean.TRUE.equals(getServletContext().getAttribute("ready"));
        resp.setStatus(ready ? 200 : 503);
        resp.setContentType("text/plain; charset=UTF-8");
        resp.getWriter().write(ready ? "ready" : "not-ready");
    }
}
~~~

**This illustrates only the contract.** The application must supply lifecycle management for the `ready` attribute, setting it to `true` after initialization completes and resetting it to `false` before draining; otherwise this example continuously returns 503. Where a platform or framework already provides a managed readiness endpoint with proper security and reliability, prefer using that.

### Do Not Let a Non-Critical Dependency Drop Every Node

If an email-sending feature breaks, the app may still serve catalog lookups. Readiness should only fail when the node **cannot serve the traffic the LB sends to it**, while non-critical dependencies should emit separate degraded metrics/alerts. Conversely, if every request requires the DB and the DB is unavailable, readiness rejecting traffic may be accurate, yet it will cause **all backends to go unhealthy**; you need an LB fallback policy and a dependency outage runbook.

## 5. Sticky Sessions Are Affinity, Not Session Replication

With `StandardManager` keeping `HttpSession` in Tomcat A's heap, requests from the same user should return to A to read the right attributes. The LB can use an affinity cookie or route suffix. With random routing:

~~~text
Request 1: Browser -> LB -> Tomcat A
           A creates HttpSession S123 with cart=2 items

Request 2: Browser -> LB -> Tomcat B
           B does not know S123; app may treat it as a new session
~~~

**Sticky sessions** mitigate this during **normal operation**, but when Tomcat A crashes, the LB must fail requests over to B where session S123 may not exist. As a result, users get logged out, lose their cart/draft, or get a fresh session, depending on application logic.

### Two Easily Confused Affinity Cookies

1. **LB-issued cookie:** e.g., `TOMCAT_ROUTE=a`, helping the proxy remember the backend. It is not an `HttpSession` and carries no session attributes.
2. **Tomcat-issued `JSESSIONID`:** identifies the webapp session. If `Engine.jvmRoute` is configured, Tomcat can generate session IDs with a route suffix like `<random>.nodeA` so route-aware LBs (such as `mod_jk`) recognize the backend.

If the HAProxy example in this lesson uses a dedicated `TOMCAT_ROUTE` cookie, setting `jvmRoute` is **not required** for HAProxy to understand that cookie. Conversely, setting `jvmRoute` alone **does not make every LB automatically parse the `JSESSIONID` suffix**. Choose one clear strategy and verify it against your actual LB.

### When Is Sticky Routing Unnecessary?

When an API is truly stateless or session/auth state resides in a shared store with suitable consistency, the LB can distribute requests freely. Still, check:

- Security state, CSRF, OAuth authorization flows, and session fixation protection.
- Whether local caches and background jobs differ across nodes.
- Whether file uploads/drafts and WebSocket subscriptions hold local state.
- Whether every node has the same WAR/schema/config and identical signing logic/keys deployed.

Stateless HTTP does not automatically solve WebSocket connection affinity **while the socket is open**, nor does it guarantee background jobs will not run twice.

## 6. `Engine.jvmRoute` and Session Route Suffixes

Tomcat allows setting `jvmRoute` on `Engine` to append a route suffix to session IDs when using a `JSESSIONID`-based LB mechanism:

~~~xml
<!-- Fragment in Tomcat A's server.xml, not the entire file. -->
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">
    <!-- A's Host, Realm, Valves... -->
</Engine>
~~~

On Tomcat B, use `jvmRoute="nodeB"`. **Each node must have a unique route ID** within the pool; Tomcat's ID must match the worker config of a route-aware LB (e.g., `mod_jk`). Never reuse the same `jvmRoute` on both nodes.

~~~text
JSESSIONID=5D8F...nodeA
                \______/ route suffix (illustrative)
~~~

In practice, the session ID contains a secret random component; never log the full ID in access logs or treat the session ID as a username. The route suffix only helps the LB pick a backend—it is not an authentication token for backend systems.

### Failover and `JvmRouteBinderValve`

In a Tomcat cluster + `mod_jk` setup with session replication, `JvmRouteBinderValve` can help rewrite the route suffix when a failed node's session is served by a surviving node. This scenario **only makes sense if B already has or can recover the session state**, and the valve configuration matches the cluster. It does not create replicas on its own or switch every kind of LB's own cookie.

Tomcat 11 documents specific usage of `JvmRouteBinderValve` with `mod_jk`. With a separate HAProxy cookie, follow HAProxy's health/affinity failover mechanics rather than assuming the `mod_jk` valve handles everything.

## 7. `HttpSession` Strategies Across Multiple Nodes

| Strategy | When Node A Dies, Does B Have State? | Primary Cost | Use Case |
|---|---|---|---|
| **Stateless** (no server-side `HttpSession` to maintain) | Business state lives outside the node or client re-authenticates | External store/token design | APIs, services with out-of-JVM state |
| **Sticky + local `StandardManager`** | **No**, unless sourced elsewhere | Re-login and session loss on failover | Apps that tolerate session loss |
| **Tomcat `DeltaManager`** | Possibly, if replication completed and app `<distributable/>` is valid | All-to-all network + heap + serialization | Small clusters |
| **Tomcat `BackupManager`** | Possibly, if primary/backup and failover work properly | One backup per session, membership/consistency | Clusters needing fewer copies |
| **`PersistentManager` + Store** | Depends on store, restore policy, and failover design | Disk/DB latency, serialization, shared path/store | Explicit persistence requirements |
| **External session system** (e.g., framework Redis integration) | Possibly, if store is reachable and semantics hold | Network, serialization, dependency HA | Framework-driven horizontal scaling |

Tomcat clustering **is not automatically enabled** merely by having multiple backends and a sticky cookie. Using session replication requires configuring the cluster, Manager, `<distributable/>` on the application, serializable attributes, and reliable network membership/replication.

**Critical business transactions should never live solely in `HttpSession`.** Orders, balances, payment states, or inventory must have an authoritative store and proper idempotency/concurrency protocols. Session replication does not replace database transactions or distributed consistency.

## 8. HAProxy Example: Two Backends, HTTPS, Readiness, and Affinity

HAProxy is a popular L7 option. The following example illustrates **TLS termination at HAProxy**, two Tomcats running HTTP on a private network, probing `GET /shop/internal/ready`, and the LB issuing its own affinity cookie. Addresses, certificate paths, backend names, and Context names are **hypothetical**.

~~~haproxy
global
    log stdout format raw local0
    maxconn 10000

defaults
    mode http
    timeout connect 5s
    timeout client 60s
    timeout server 60s
    timeout http-request 10s

frontend https_app
    bind :443 ssl crt /etc/haproxy/certs/app.example.test.pem

    # Restrict the Host header instead of reflecting arbitrary values.
    acl expected_host hdr(host) -i app.example.test
    http-request deny unless expected_host

    # Do not trust client-supplied forwarded headers.
    http-request del-header Forwarded
    http-request del-header X-Forwarded-For
    http-request del-header X-Forwarded-Proto
    http-request del-header X-Forwarded-Host
    http-request set-header X-Forwarded-For %[src]
    http-request set-header X-Forwarded-Proto https
    http-request set-header X-Forwarded-Host %[req.hdr(Host)]

    default_backend tomcat_pool

backend tomcat_pool
    balance roundrobin
    option httpchk
    http-check send meth GET uri /shop/internal/ready ver HTTP/1.1 hdr Host app.example.test
    http-check expect status 200
    default-server inter 2s fall 3 rise 2

    # LB cookie distinct from Tomcat's JSESSIONID.
    cookie TOMCAT_ROUTE insert indirect nocache secure httponly

    # For WebSocket/tunnel connections, dedicated timeouts must be tested.
    timeout tunnel 1h

    server nodeA 10.20.0.11:8080 check cookie a
    server nodeB 10.20.0.12:8080 check cookie b
~~~

### What Does the Sample Above Actually Do?

1. Clients connect over TLS to the LB on port 443; the LB parses HTTP requests.
2. The LB allows only the permitted `Host` value (adjust if multiple valid hostnames or `:443` appear).
3. The LB strips untrusted forwarded headers and generates them from verified sources.
4. Each backend must return **200** on the readiness path; `fall 3` and `rise 2` govern marking a node down/up after consecutive check results.
5. The LB distributes new connections/requests via round-robin, then issues the `TOMCAT_ROUTE` cookie so subsequent requests prefer the chosen backend.
6. If a backend is not ready, the LB selects another backend per policy. **The LB cookie does not replicate `HttpSession`**.

### Additions Required Before Production

- HA for HAProxy itself (managed LB, active/passive, or equivalent).
- Restrict port 8080 with firewalls/security groups, allowing traffic only from the LB.
- If the LB → Tomcat network is untrusted or policy mandates encryption in transit, use backend HTTPS/mTLS with certificate verification instead of plain internal HTTP.
- TLS version/cipher policies, certificate rotation, key protection, and OCSP if required by organizational standards.
- Tuned `timeout http-keep-alive`, queue limits, maxconn/backend limits, and tested retries/circuit breakers.
- Verify affinity cookie attributes/path/domain/SameSite against browsers and the app; `TOMCAT_ROUTE` does not replace the `JSESSIONID` session cookie.
- Restrict access to the readiness URL at the network/LB layer. In a deployment with `/shop` as the Context, the health path must exist at that exact path.
- Design access logging, metrics, a restricted admin status socket, and rate limiting/WAF policies.
- Apply changes through a pipeline with `haproxy -c -f <config>`, rollback support, and failover testing. **Never reload production directly from this example.**

**Note:** this example uses L7 HAProxy with a **dedicated** affinity cookie. It does not depend on Tomcat `Engine.jvmRoute`. If deploying with `mod_jk`/`mod_proxy_balancer` or a cloud LB with different cookie stickiness, routing and failover configuration must match that product.

## 9. Tomcat Behind a Reverse Proxy: Seeing True HTTPS and Client IP

When the LB terminates TLS and connects to Tomcat over HTTP, Servlets may see:

~~~text
request.getRemoteAddr()     = 10.20.0.10    (LB's IP)
request.getScheme()         = "http"
request.isSecure()          = false
request.getServerPort()     = 8080
~~~

Meanwhile, the true public URL is `https://app.example.test/shop`. If the application builds redirects, absolute URLs, or checks `isSecure` based on wrong values, you will hit redirect loops, HTTP links inside HTTPS pages, broken `Secure` cookie policies, OAuth callback errors, or CSRF origin/scheme mismatches.

Tomcat supports `RemoteIpValve` to derive original request metadata from **forwarded headers set by a trusted proxy**. Example `Engine` fragment on Tomcat A:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10.20.0.10/32"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           requestAttributesEnabled="true" />

    <Host name="localhost"
          appBase="webapps"
          autoDeploy="false">
        <Alias>app.example.test</Alias>
        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="access."
               suffix=".log"
               pattern="%a %t %m %U %s %D"
               requestAttributesEnabled="true" />
    </Host>
</Engine>
~~~

This is **an explanatory fragment only** and does not replace a full `server.xml`; on a real instance, preserve the required Service/Engine/Host/Realm/Valve hierarchy and configure ports and Contexts properly. The `10.20.0.10/32` range is a hypothetical LB IP—**do not** use it if your LB has multiple egress IPs or a different proxy chain.

### Why Never Trust `X-Forwarded-For` Directly?

An HTTP client can forge `X-Forwarded-For: 127.0.0.1` or `X-Forwarded-Proto: https`. If Tomcat trusts headers regardless of who the TCP peer is, an attacker can spoof IPs, bypassing access policies, rate limits, audit logs, or scheme redirects.

Mandatory conditions:

1. The LB/edge **strips or overwrites** client-supplied forwarded headers per policy.
2. Tomcat applies `RemoteIpValve` only for proxies whose peer IP matches valid `internalProxies`/`trustedProxies`.
3. Backend Connectors are not exposed directly to the Internet where clients could bypass the LB.
4. Do not trust `X-Forwarded-Host`/`Forwarded` from untrusted hops when generating URLs.
5. Test IPv4, IPv6, multi-hop proxies, and `Host` headers containing ports.
6. When pairing `RemoteIpValve` with `AccessLogValve`, verify `requestAttributesEnabled="true"` in access logs to confirm the resolved client IP is recorded.

Tomcat 11's default `internalProxies` broadly trusts many private ranges; in environments with specific threat models, configure exact proxy ranges rather than assuming every host on a private network is a trusted proxy.

### `proxyName`/`proxyPort` vs. `RemoteIpValve`

`<Connector>` supports `proxyName`, `proxyPort`, and scheme/secure attributes. They can fit static single-host/port proxy setups, but **do not automatically process client IP chains** and can conflict when a single Connector serves multiple public hosts or multiple TLS termination layers. Never configure competing sources of "truth" for HTTPS/Host without testing URLs, redirects, and cookies.

## 10. Connector Configuration and Network Limits on Each Tomcat

On Tomcat A, the backend Connector can use:

~~~xml
<!-- Fragment within the active Service. IP must exist on node A. -->
<Connector address="10.20.0.11"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           maxThreads="200"
           maxConnections="8192" />
~~~

On B, change `address` to match interface `10.20.0.12`. If a containerized process lacks that IP as a local interface, bind as appropriate for the container (often `0.0.0.0` inside the namespace) and restrict access via NetworkPolicy/firewall/security groups. **Do not bind directly to a sample IP that does not exist on the host.**

Set `maxThreads`/`maxConnections` based on load, Servlet async, HTTP/2, DB pool size, and memory headroom. If the Connector uses a shared Executor, `maxThreads` on the Connector may not control the actual pool as it does by default. Scaling from one to many nodes increases total DB pool connections—verify database `max_connections` to avoid saturating the shared backend.

### Checking Health Against the Exact Backend

In an internal lab, once the readiness URL exists:

~~~bash
# Only probe authorized test nodes; never skip TLS verification on public HTTPS.
curl -i --connect-timeout 2 --max-time 5 \
  -H 'Host: app.example.test' \
  http://10.20.0.11:8080/shop/internal/ready

curl -i --connect-timeout 2 --max-time 5 \
  -H 'Host: app.example.test' \
  http://10.20.0.12:8080/shop/internal/ready
~~~

Both nodes should share the same route/Host/Context path unless routing is intentionally asymmetric. When direct backend checks return 200 yet the LB still marks nodes down, inspect the health request Host/method/path, firewalls, timeouts, TLS mode, proxy route, 301/302 redirects, and expected status codes.

## 11. Tomcat Cluster Replication: When and How to Start

Tomcat includes a clustering module built on Apache Tribes. In an **isolated, trusted** lab to observe behavior, the Tomcat documentation shows a simple configuration:

~~~xml
<!-- Simple demo config, NOT a secure production baseline. -->
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"/>
~~~

Place this inside `Engine` or `Host` depending on topology. With this minimal setup, Tomcat typically defaults to `DeltaManager` and **multicast discovery** — which does not work on every cloud/Kubernetes network and is unsafe on untrusted networks lacking cluster traffic protection.

The application must explicitly mark its sessions as distributable:

~~~xml
<!-- Fragment in WEB-INF/web.xml for Jakarta Servlet 6.1 -->
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
</web-app>
~~~

This is only a skeleton; in real apps, keep existing Servlet/Filter/Listener/security mappings in `web.xml` and add `<distributable/>` in a valid location.

### Operating Conditions

- Tomcat nodes run compatible versions/modules and deploy compatible WARs/Contexts.
- Session attributes are stored in serializable form per cluster manager requirements.
- Nodes discover one another via appropriate membership (multicast or static membership).
- Replication ports, receiver bind addresses, and advertised addresses must pass through firewalls.
- Clocks are synchronized to prevent anomalies in expiry/timelines/audits.
- Sticky routing is enabled to reduce request hopping, even when sessions are replicated.
- Security protects membership and replication traffic; cluster service ports are never exposed to the Internet.
- Test mutable session attributes: mutating an object internally without calling `setAttribute` again may not be detected and replicated as expected.

### `DeltaManager`, `BackupManager`, and External Stores

**`DeltaManager`** replicates session deltas to **every member**. It usually suits small, homogeneous clusters; Tomcat documentation advises against all-to-all replication for large clusters (roughly above four nodes). With many nodes, replication bandwidth and replica heap grow rapidly.

**`BackupManager`** stores a backup copy on **one node** rather than all nodes, knows which nodes have the corresponding Context deployed, and fits better when reducing replica counts. Still, it depends on accurate membership, failover routing, and the chosen consistency guarantees.

**An external session store** managed by a framework allows scaling independently of Tomcat clustering, but adds a network dependency and store HA requirements. Never enable both Tomcat replication and independent framework session replication on the same logical session without clear ownership.

### Synchronous vs. Asynchronous

| Replication Mode | Cost | Risk / Limitation |
|---|---|---|
| Sync/ack | Request may wait for replication acknowledgment | p99 latency increases with network/backup latency |
| Async | Typically lowers request-path latency | RPO may exceed 0 if node dies before replica updates |

Even synchronous mode does not turn HTTP sessions into distributed database transactions. Concurrent requests mutating the same attribute across nodes can race, and storing business state without idempotency remains error-prone. Test login, cart, logout, failover, and duplicate POSTs before selecting a mode.

### Protecting the Cluster Channel

Tomcat clustering assumes a **trusted network**. Use a private LAN, VPN, IPsec, or channel TLS per supported version/features; configure appropriate discovery/trust rules. **Never copy JMX or cluster examples with `authenticate=false`/`ssl=false` onto untrusted networks.** Tomcat documentation also warns that `EncryptInterceptor` is legacy and no longer recommended; do not treat it as a substitute for a trusted network.

## 12. State Outside `HttpSession`: Things Easily Missed

A cluster with session replication can still fail due to other types of state:

| State | If Stored Locally on A | Design Solution |
|---|---|---|
| Uploaded files, images, reports | B cannot see the file or sees a different version | Object storage/shared store with ACLs/permissions, atomic publish |
| Local in-memory cache | Data may diverge between A and B | Cache TTL + invalidation, distributed cache when needed |
| Scheduled jobs | Job may run **twice** | Leader election, distributed lock, singleton scheduler, or idempotent jobs |
| Database schema migrations | Two nodes alter schema together or version mismatch | Backward-compatible migrations ahead of/alongside rollout |
| WebSocket room membership | Exists only in process A | Broker/pub-sub; reconnect and resubscribe on B |
| Per-node rate limits | Clients switch backends to bypass limits | Shared counter/bucket or edge protection at LB/gateway |
| Authentication/signing secrets | Node B cannot verify cookies/tokens issued by A | Controlled secret distribution/synchronized rotation |
| JNDI DataSource config | Mismatched URL/pool/credentials between A/B | Config management, secret store, and validation |
| Background message consumers | Duplicate processing when scaling replicas | Consumer groups/offsets/idempotency and broker contracts |

**Principle:** identify the owner of every piece of state (request, session, JVM, database, broker, object store); never call a system "stateless" simply because Controllers skip `HttpSession` while libraries maintain critical local caches, locks, or secrets.

## 13. TLS Termination, Cookies, and Security in a Proxy Architecture

External connections typically use `https://app.example.test`, while backends may use internal HTTP or HTTPS re-encryption. Choose according to your threat model:

| Model | Advantage | Risk / Verification Point |
|---|---|---|
| Terminate TLS at LB, internal HTTP | Simple, offloads TLS cost from nodes | Only appropriate if network path is trusted and policy allows |
| Terminate TLS + TLS to Tomcat | Protects traffic on every hop | Requires cert verification, trust chain, SNI/mTLS, and rotation |
| TLS pass-through (L4) | Tomcat manages TLS directly | LB cannot perform cookie/path-based HTTP routing without decryption |

`JSESSIONID` (if the app uses `HttpSession`) and LB affinity cookies must be properly secured: `Secure` over public HTTPS, `HttpOnly` when JavaScript access is unnecessary, `SameSite`/domain/path aligned with login/SSO flows, session ID rotation after authentication, logout/invalidation, and CSRF protection.

### Minimum Network Policy

- Expose only public port 443 on the LB; never expose backend 8080, JMX, Manager, Host Manager, or AJP publicly.
- LB talks only to designated backend IPs/ports; Tomcat accepts connections only from authorized proxy networks/systems.
- All forwarded headers are validated at the edge; never accept client-sent headers as proof of IP/HTTPS.
- Encrypt cluster replication and shared session store traffic whenever the network is untrusted.
- Never log raw `JSESSIONID`, `Authorization`, or secrets in proxy/Tomcat access logs.
- Isolate certificates, signing keys, CI credentials, and backend service accounts per environment.
- Enable appropriate rate limiting/bot controls at the edge so one backend outage does not cascade into a traffic storm on surviving nodes.

Tomcat Manager and Host Manager carry powerful deploy/host-management privileges: expose them only over a dedicated administrative channel, and never route `/manager/*` through a public virtual host just because the backend shares a Connector.

## 14. HTTP Keep-Alive, HTTP/2, Servlet Async, and WebSocket

Not every request traversing the LB shares the same lifespan or backend binding semantics.

### HTTP/1.1 Keep-Alive

The LB can maintain pooled connections for client ↔ LB and LB ↔ Tomcat to reuse TCP/TLS. **Do not equate connection affinity with session affinity**: one client can open multiple TCP connections; a new HTTP request can land on a different backend connection; HTTP keep-alive between LB and Tomcat can serve requests from multiple clients depending on implementation.

A server with many idle connections does not necessarily have many busy request threads. With Tomcat's NIO Connector, request worker threads are not held for the entire lifetime of an open keep-alive TCP socket.

### HTTP/2

HTTP/2 multiplexes multiple streams over a single client ↔ LB connection. If the LB terminates HTTP/2 and forwards HTTP/1.1 to Tomcat, measure connection pooling and concurrency across both hops. If the LB speaks HTTP/2 to the backend, configure ALPN/`h2` or `h2c` properly and verify the actual connector/protocol behavior.

Never select "least connections" and assume one connection equals one request: HTTP/2 carries multiple concurrent requests, WebSocket holds long-lived connections, and streaming requests have varying lifetimes.

### Servlet Asynchronous Requests

`AsyncContext` lets a Servlet request temporarily release its container thread while waiting on async work. However, the request remains active and needs that backend to finish its response. When draining/stopping a node, async requests, server-sent events (SSE), and streams must fit inside the **grace period** or support reconnection.

### WebSocket

WebSocket begins with an HTTP Upgrade (typically HTTP/1.1), transitioning into a long-lived bidirectional connection. The LB picks a node for the **handshake**, and the established WebSocket remains pinned to that node until closed. Node A dies → the socket drops; the LB cannot "move a live socket" to B.

The application needs:

- Client auto-reconnect with exponential backoff and jitter.
- Re-authentication and re-subscription to rooms/topics upon reconnect.
- Pub/sub or a broker so B receives events intended for clients previously on A.
- Sequence/ACK/replay if messages cannot be lost; `HttpSession` replication does not replay WebSocket messages.
- Appropriate idle/ping-pong, read/write timeouts, and connection caps at both LB and Tomcat.
- Bounded draining and close frames when possible; when a node crashes, clients must handle reconnecting.

NGINX example for a **single WebSocket path**, assuming the upstream is defined and the backend path exists:

~~~nginx
http {
    upstream tomcats {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
    }

    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;
        # ssl_certificate and ssl_certificate_key must be configured.

        location /shop/ws/ {
            proxy_pass http://tomcats;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_read_timeout 3600s;
        }
    }
}
~~~

**This fragment illustrates Upgrade/tunneling only, not a complete production NGINX config**: it omits certificate paths, trusted forwarded headers, remaining HTTP routes, health checks (per your NGINX edition), authentication/authorization, and session affinity. `proxy_read_timeout` must pair with traffic/heartbeats rather than setting a huge value and abandoning zombie connection control.

## 15. Retries, Timeouts, and Avoiding Duplicates on Backend Failure

Suppose a client sends:

~~~http
POST /shop/orders HTTP/1.1
Host: app.example.test
Content-Type: application/json

{"sku":"item-123","quantity":1}
~~~

The LB forwards this to Tomcat A. A creates the order and commits to the DB, but **the link between A and the LB breaks before the response reaches the client**. If the LB automatically retries the POST to B, B may create a duplicate order. Whether the end user sees success or error does not determine whether the business transaction executed exactly once.

### Retry Classification

| Request | When Retries Can Be Considered | Risk |
|---|---|---|
| Strictly idempotent GET/HEAD | Backend did not process or failure is clearly defined; bounded retries | Dangerous if backend GETs violate standards and have side effects |
| Idempotent-by-design PUT/DELETE | Per business contract and auth | Concurrent updates, version checks |
| Order/payment POST | Only with an idempotency key and durable deduplication | Duplicate charges/orders on blind retries |
| File upload / streaming | Requires resume/part IDs | Partial uploads, corrupted files, or duplicates |
| WebSocket/SSE | Reconnect then resume per protocol | Missed or duplicated events |

**Do not enable retries for all 5xx or broken connections without classifying methods and commit states.** A timeout on one hop does not prove the app never processed the request. For critical POSTs, pass a client-generated `Idempotency-Key` or request ID backed by unique/durable business storage, transaction logic, and an appropriate TTL.

### Timeouts Form a Chain

~~~text
Client deadline
    |
    +-- LB timeout (connect / queue / backend response / tunnel)
          |
          +-- Tomcat Connector timeout and async timeout
                |
                +-- JDBC/HTTP client timeout to dependencies
~~~

If an outer layer's timeout is shorter than downstream execution time, the LB may return 504 while the backend keeps running. Design proper **deadline propagation/cancellation** and idempotent completion rather than blindly raising timeouts from 30 seconds to 5 minutes. For WebSocket/SSE, configure tunnel/read timeouts separately from short HTTP requests.

## 16. Rolling Deployment and Graceful Drain

"Zero-downtime deployment" takes more than restarting two JVMs sequentially. Before shutting down node A, the LB must stop sending **new requests** to A before A finishes its in-flight requests. You must also decide what happens to **sticky sessions**, WebSockets, and background jobs.

A typical deployment sequence:

~~~mermaid
sequenceDiagram
    participant Ops as Release controller
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    participant C as Clients

    Ops->>A: Switch to readiness/draining state
    A-->>LB: Readiness 503 or LB API state change
    LB->>LB: Stop picking A for new traffic per policy
    LB->>B: Route new requests
    Ops->>A: Wait for in-flight requests / sessions up to deadline
    Ops->>A: Stop A cleanly
    Ops->>A: Deploy new artifact/config and start
    A-->>LB: Readiness 200 after validation
    LB->>A: Gradually shift traffic to A
    Ops->>Ops: Observe p99, errors, session loss
~~~

**No single Tomcat command guarantees every component stops gracefully.** Draining mechanics depend on the LB, framework, and orchestrator; `catalina.sh stop`/`SIGTERM` have specific lifecycles, and long-running requests/WebSockets may be cut off once the grace period expires.

### Ten Controlled Deployment Steps

1. Verify N-1 capacity: B and remaining nodes must handle full load while A is out of the pool.
2. Confirm B is currently healthy and schema/data models are compatible with the new release.
3. Disable **selecting A for new sessions/requests** using tested LB drain/weight/health policies. Decide whether sticky clients stay on A during the drain window or shift elsewhere; behavior varies by LB.
4. Flip A's readiness to false before stopping, without assuming the LB notices instantly — health checks have intervals and fall thresholds.
5. Wait for in-flight, async, streaming, cluster session sync, and background jobs up to a deadline.
6. For WebSockets: emit controlled reconnect/close signals; clients must support retry and resubscribe.
7. Stop A; deploy the approved WAR/config/image artifact.
8. Start A and verify bootstrap, Context/readiness, DB compatibility, JMX/GC, and functional smoke checks.
9. Return A to the pool and ramp weights/traffic gradually; monitor 4xx/5xx, p99, and session loss.
10. Repeat for B, with rollback ready if canary A fails; never replace all nodes simultaneously.

### The Sticky Session Problem During Draining

If sessions live **only in A's heap**, avoiding session loss requires one of:

- Waiting for clients to log out or sessions to expire within a long maintenance window, or
- Accepting re-logins when routing shifts, or
- Implementing a tested shared session/replication strategy.

There is no magic to "finish draining in 30 seconds with zero session loss" for an app holding local sessions with a 30-minute TTL and no migration mechanism. If the LB supports "no new sessions, keep serving existing sticky clients," consider session lifespans and timeouts: mobile clients might return tens of minutes later, and you cannot keep old node A around indefinitely just to avoid a re-login.

## 17. Kubernetes and Container Orchestration

In Kubernetes, Deployment replicas run multiple Tomcat Pods, while Service/Ingress/Gateway provide routing. However, **a standard Kubernetes Service is not an HTTP cookie-aware load balancer**.

| Component | Behavior to Understand |
|---|---|
| Deployment replicas | Tomcat Pod count, rolling update strategy, resource requests/limits |
| Service (ClusterIP) | Distributes at the connection/flow level depending on implementation |
| Service `sessionAffinity: ClientIP` | Source-IP affinity; **not browser `HttpSession` affinity**; NAT/proxies can collapse many users |
| Ingress/Gateway | HTTP Host/path/TLS routing; may support cookie affinity depending on controller |
| `ReadinessProbe` | Removes unready pods from Service endpoints once propagated |
| `LivenessProbe` | Restarts pods on failure; avoid checking flaky DBs directly |
| `StartupProbe` | Allows slow startup without premature liveness kills |
| `preStop` / `SIGTERM` / `terminationGracePeriodSeconds` | Application drain/shutdown window |
| `PodDisruptionBudget` | Reduces risk of voluntary disruptions dropping too many replicas |

### Probe Snippet in a Deployment

This YAML **is not a complete Deployment manifest**:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.example.test/shop/tomcat:release-2026-11-28
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /shop/internal/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /shop/internal/live
              port: 8080
            periodSeconds: 15
            timeoutSeconds: 2
          startupProbe:
            httpGet:
              path: /shop/internal/live
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
~~~

You must implement both `/shop/internal/live` and `/shop/internal/ready`; the earlier readiness Servlet demo **does not** automatically create a liveness route. `registry.example.test` is an example registry; use verified images from a trusted pipeline. Thresholds like 60s/5s/30 are illustrative, not fixed best practices.

### Pod Rolling Notes

- Endpoint removal is not instantaneous across all kube-proxy/Ingress implementations. Allow propagation time with `preStop`/lifecycle hooks and proper graceful shutdown.
- When all Pods share a DB/shared store, test N-1 capacity and total DB connection limits.
- Pod-local disk and JVM `HttpSession` **do not persist** across pod restarts; design HA state externally if needed.
- Default Tomcat Tribes multicast discovery often fails on cloud CNIs; intentionally configure static discovery and network policies, or use an external state system.
- `Service.sessionAffinity: ClientIP` does not prevent session loss across node/pod replacements.
- HPA scale-out takes time; an OOMKilled pod can dump traffic onto remaining pods before replacements become ready.

## 18. Monitoring Backend Pools and Tomcat Clusters

A multi-node system needs two perspectives: **how the LB sees each backend** and **how each node's JVM/application is actually behaving**.

| Layer | Signals to Collect | Question Answered |
|---|---|---|
| LB frontend | Requests/s, 4xx/5xx/502/503/504, p95/p99, connections | Are users experiencing general errors? |
| LB backend | Health state, rise/fall, active/queued requests, retries, timeouts | Which node is dropped/slow; does the pool have headroom? |
| Affinity | Cookie distribution, backend hit ratio, failover count | Is there sticky skew or session flapping? |
| Tomcat Connector | `currentThreadsBusy`, `maxThreads`, connections, request/error counts | Is the JVM worker pool saturated? |
| JVM | CPU, GC pauses, heap/Metaspace, threads, file descriptors | Are there OOM/GC spikes after failover? |
| Application | Login/logout, active/expired/rejected sessions, HTTP route errors | Are user state and functions healthy? |
| Session replication | Cluster members, replication bytes/latency/failures | Are backups actually receiving sessions? |
| Dependencies | DB pool, SQL latency, Redis/cache availability, broker backlog | Are both Tomcats failing from the same upstream issue? |
| Rollout | WAR/image version, deploy ID, readiness transitions | Are old/new nodes compatible and healthy? |
| WebSocket | Open connections/node, disconnect/reconnect, replay backlog | Did draining disrupt realtime clients? |

### Why Cluster-Wide Aggregates Are Not Enough

Suppose 2 nodes handle 800 RPS total, averaging 400 RPS/node. If sticky cookies concentrate 80% of active sessions onto A, node A can overload while B sits idle. A cluster-wide RPS/CPU dashboard hides this imbalance.

Always provide drill-down by `instance`/`backend`/`availability_zone` along with deploy annotations. Avoid labeling metrics with `JSESSIONID` or user IDs due to cardinality and privacy risks; use bucketed distributions or aggregated counts.

### JMX Is a Sensitive Cluster Channel

Tomcat cluster/Manager components expose MBeans for observation. However, remote JMX grants broad control; never enable JMX servers with `authenticate=false`/`ssl=false` on production networks. Use secured exporters/monitoring agents, read-only access where appropriate, network isolation, and administrative privilege separation.

## 19. Common Incident Scenarios

### A. Users Are Logged Out When a Node Fails

~~~text
Before failure:
  Browser --TOMCAT_ROUTE=a--> Tomcat A, HttpSession holds login

Tomcat A dies:
  LB shifts request --TOMCAT_ROUTE=a--> Tomcat B
  B lacks the matching session → app treats user as unauthenticated
~~~

This is typically **expected behavior for sticky + local `StandardManager`**, not a load-balancing bug. Make a deliberate choice: accept re-login (session RPO > 0), use Tomcat replication, or use a shared session store. If replication is already enabled, inspect `<distributable/>`, `Serializable` attributes, Manager, membership, networking, session IDs, and replication timing. Never force the LB to keep sending requests to a dead node.

### B. A Node Returns 200 on Health Checks While Every API Returns 500

The health check only hits `GET /` or a static page, failing to exercise the WAR/DB needed for real traffic. Steps:

1. Verify status codes and response sources from both the LB and individual nodes.
2. Align the readiness route with critical business dependencies.
3. Inspect Context deployment, DB pools, secrets/config, and logs.
4. Per policy, mark the node unhealthy or return a monitored degraded response.
5. Validate probes using controlled failure injection on staging.

Overly heavy health checks can also mark every node unhealthy during a brief dependency blip; distinguish a **global dependency outage** from a **node-specific failure** so the LB does not trigger restart/health-flapping loops.

### C. HTTPS → HTTP → HTTPS Redirect Loop

TLS terminates at the LB, the backend sees `request.isSecure=false`, and generates redirects with the wrong scheme. The proxy redirects HTTP back to HTTPS → loop.

Verify:

- Does the LB overwrite forwarded headers properly?
- Does `RemoteIpValve` trust the LB's exact TCP peer IP?
- Do Servlet `getScheme()`, `isSecure()`, and `getServerPort()` return the expected values?
- Do `Host`/`X-Forwarded-Host` match the public hostname/port?
- Are `Secure` cookies, authentication callbacks, and application base URLs consistent?

Never "fix" this by disabling HTTPS redirects or loosening cookie security. Fix the trust chain and scheme/Host configuration first.

### D. One Backend Is Overloaded While the Other Is Idle

Causes include sticky session skew, a hot tenant, connection pinning, long-lived WebSockets, an un-warmed new node, wrong LB weights, or weaker node hardware.

Inspect RPS/node, active sessions/node, request durations, GC, backend connections, queue depth, and affinity cookie distribution. If sticky sessions keep most clients on A, round-robin only balances **new sessions**, not existing ones. Consider moving to shared state + flexible routing, adjusting weights for new sessions, increasing capacity, or partitioning workloads.

### E. Backends Look Healthy, Yet LB Returns 502/503/504

- **502:** LB received an invalid response or hit an upstream connection/protocol error.
- **503:** LB has no ready backends / queue policy triggered, or the application itself returned 503.
- **504:** LB upstream response timeout; the backend may still be processing.

Determine whether the status came from the LB or Tomcat; check proxy logs, backend state, request IDs, connection resets, TLS handshakes, Connector saturation, GC pauses, and dependency latency.

Do not classify every 503 as "Tomcat down"; a readiness endpoint intentionally returning 503 during draining is expected behavior. If the LB drops all backends, however, users experience errors — review your rollout/availability budget.

### F. Rollout Succeeds, Yet WebSocket/SSE Clients Lose Connections

When a node is drained/killed, WebSockets pinned to it close; SSE also relies on an open response stream. Without client reconnect or a broker/resume protocol, users lose real-time updates even while HTTP APIs remain healthy.

Check `101 Switching Protocols` handshakes, LB Upgrade forwarding, `timeout tunnel`/`proxy_read_timeout`, ping/pong heartbeats, reconnect jitter, and subscriptions. Never assume session replication preserves live byte streams or open sockets.

### G. After Scaling Nodes, Jobs or Orders Are Created Twice

A scheduler running inside every WAR can execute a job twice; an LB retrying a POST after timeout can create a duplicate order. Determine whether duplication originates from a scheduler, broker consumer, or retry path. Use idempotent business operations, shared coordination/locks/leases, transactional outboxes, or proper consumer offset protocols rather than relying on a single Tomcat instance to always handle everything.

## 20. Lab Exercise: Setting Up Two Tomcats in a Lab Environment

The goal is to prove **routing and state behavior** through experiments, not just watching two JVMs start. Use authorized lab hosts/VMs/containers.

### Preparation

| Component | Example Description |
|---|---|
| Tomcat A | `10.20.0.11:8080`, env `NODE_ID=A` |
| Tomcat B | `10.20.0.12:8080`, env `NODE_ID=B` |
| Load balancer | `10.20.0.10:443`, domain `app.example.test` |
| WAR | `/shop` on both nodes, identical version/hash |
| Readiness route | `/shop/internal/ready`, creates no session |
| Node diagnostics route | `/shop/internal/whoami`, **enabled only in lab/private network** |
| State test route | `/shop/test-session` to increment a counter in `HttpSession` |

The lab app can return:

~~~json
{
  "node": "A",
  "session_counter": 3,
  "release": "shop-2026.11.28"
}
~~~

**This format is illustrative, not a built-in Tomcat endpoint.** Keep node diagnostics, session details, and build info off the public Internet. Never expose raw `JSESSIONID` or secrets in JSON.

### Step 1 — Verify Each Backend Directly First

~~~bash
# Run from the lab network, verifying the right Host and Context.
curl -i -H 'Host: app.example.test' \
  http://10.20.0.11:8080/shop/internal/ready

curl -i -H 'Host: app.example.test' \
  http://10.20.0.12:8080/shop/internal/ready
~~~

Verify both return 200 with matching WAR versions/hashes. If a backend is not ready, do not add it to the pool just because its TCP port is open.

### Step 2 — Verify HTTPS and Cookie Affinity

In a lab with valid DNS/certificates:

~~~bash
# Use staging URLs/accounts; the cookie jar file can contain secrets.
curl -i --cookie-jar /tmp/tomcat-lab-cookies.txt \
  https://app.example.test/shop/internal/whoami

curl -i --cookie /tmp/tomcat-lab-cookies.txt \
  https://app.example.test/shop/internal/whoami
~~~

With HAProxy cookie affinity, repeated requests carrying the same cookie should prefer the same backend **while that node is healthy**. Keep a dedicated cookie jar for lab use and delete it securely afterward; never paste cookies/session tokens into tickets or public logs. Without cookies, requests may alternate between A and B, though algorithms and connection reuse influence exact distribution.

### Step 3 — Verify Local `HttpSession`

1. Configure local `StandardManager` with replication disabled.
2. Call `/shop/test-session` multiple times with the cookie jar, confirming the counter advances 1 → 2 → 3.
3. Remove the session-holding node from the LB in the lab environment.
4. Send another request with the same cookie; the LB routes it to the remaining node.
5. Observe the session counter resetting or the user being prompted to re-login per app behavior.

This demonstrates that **sticky routing does not guarantee session availability**. Never take down production backends outside an approved change/incident window.

### Step 4 — Verify Replication or Shared Store

In the lab only, enable your chosen state-sharing mechanism with verified auth/serialization:

1. Create a new session and store a few small serializable attributes.
2. Wait for/observe replication ack or store write per policy.
3. Gracefully stop or kill the node holding the primary session.
4. Re-query from the existing client and confirm counter/cart/login state persists within the committed RPO.
5. Send two concurrent requests modifying the same attribute to uncover lost updates.
6. Repeat during a mixed WAR-version rolling deployment window.

Do not declare "PASS" just because a single login survives failover. Test session expiry, invalidation, large objects, concurrent updates, network packet loss, and node restarts.

### Step 5 — Security/Trust Verification

- Send a forged `X-Forwarded-For` header and confirm the LB overwrites it and Tomcat trusts only the proxy.
- Verify `https://` redirects, `Secure` cookies, Host validation, and external URL generation.
- Attempt direct connection to port 8080 from an untrusted client network; firewall policy must block it.
- Verify `/manager`, `/host-manager`, and JMX/AJP are unreachable via public routes.
- With backend TLS/mTLS, test invalid certificates and confirm connections are rejected.

## 21. Availability and Failure-Injection Test Matrix

| Scenario | Staging Action | Expectation and Evidence |
|---|---|---|
| All nodes healthy | Load test via LB | RPS/latency meet SLO, low error rate |
| A dies suddenly | Kill a **lab pod/node** | LB removes A within detection budget, B has capacity |
| A draining | Set `readiness=false` and drain | New traffic avoids A per policy; in-flight gets grace period |
| B starting up | Keep `readiness=false` until init completes | LB withholds traffic until ready |
| LB dies | Stop active lab LB or test failover | Public VIP/DNS keeps working per HA design |
| DB down | Inject dependency failure | Degraded/503 policy applies; no infinite restart loop on all nodes |
| Local session + A dies | Existing sticky client | Expected session loss handled cleanly by UX |
| Replicated session + A dies | Wait for replica then fail over | State intact per consistency/RPO tests |
| Replication lag | Delay/drop cluster messages | Lag alert fires; state loss window bounded |
| 50% sticky skew | Skewed session load | Node stays within capacity; skew alert triggers |
| HTTP/2 multi-stream | Multiplexed concurrency | Pool/request metrics accurate, not just TCP counts |
| Open WebSocket | Drain/crash backend | Reconnect, re-auth, resume work |
| POST commits then connection drops | Inject failure at exact boundary | No duplicate created thanks to idempotency |
| Mixed-version rollout | One node old, one node new | DB/schema/session compatibility, rollback capability |
| Header spoofing | Send fake `X-Forwarded-*` from Internet | IP/HTTPS trust cannot be forged |
| TLS cert rotation | Rotate staging cert | No unexpected traffic drop; backend validation intact |
| High GC on A | Trigger pause via lab workload | Health/latency detects it without retry storms |
| HPA scale out/in | Increase/decrease replicas | Readiness, draining, session policy, and DB limits hold |

Every test must record: **failure detection time**, LB node-removal time, request RTO, error rate, p95/p99, session/transaction integrity, and recovery time. A result of "HTTP 200 after 30 seconds" is insufficient if orders were duplicated or users were logged out en masse.

## 22. Operations Runbook When a Node or Pool Fails

1. **Triage scope:** is it just node A, the whole pool, the LB, or a shared dependency? Check LB backend state, RPS, 502/503/504, and app error rates.
2. **Confirm error source:** health paths, TCP connectivity, Catalina/JULI logs, JVM/GC, Connector threads, DB pool, network/TLS.
3. **Protect users:** drain the failing node at the LB or shed traffic per runbook, verifying remaining nodes have N-1 capacity; do not blindly retry non-idempotent POSTs.
4. **Assess session impact:** local sticky setups may lose sessions; verify whether shared state/replication still works. Never claim zero state loss without verification.
5. **Contain blast radius:** if a rollout occurred recently, pause remaining nodes and preserve at least one known-good node.
6. **Collect evidence:** request IDs, LB routing logs, node IDs, release hashes, JMX/heap/GC, proxy headers, and replication/channel events.
7. **Restore node cleanly:** restart/redeploy from an approved artifact with verified Realm/JNDI/Connector config, health/readiness, and TLS/networking.
8. **Canary checks:** verify health, login/session, route status, REST, JSP, WebSocket, and transaction idempotency as applicable.
9. **Reintroduce to pool gradually:** watch p99, GC, threads, sessions, backend queues, and error rates; avoid flooding a cold node.
10. **Postmortem:** document real detection/MTTR/RPO, why alerts fired or missed, and update runbooks and fault-injection tests.

### When All Backends Are Unhealthy

Never "fix" this by disabling health checks and blasting traffic to all nodes before finding the root cause. The probe might have the wrong Host/path, all nodes may be hitting a DB outage, a certificate may have expired, or a bad config rolled out everywhere. Verify app and dependency state first, optionally serve a degraded response/maintenance page at the LB, and ensure actions do not mask a security incident or corrupt data.

## 23. Production Checklist for Multi-Tomcat Deployments

- [ ] At least two Tomcat instances across appropriate failure domains, not just two processes on one host if host fault tolerance is required.
- [ ] LB/public entry point is also HA with managed certificates.
- [ ] L4/L7 routing, algorithm, weights, connection reuse, and sticky policy defined.
- [ ] All nodes deploy compatible WAR versions/hashes across rollout stages with schema compatibility.
- [ ] Ownership defined for `HttpSession`, caches, file uploads, broker messages, schedulers, and business transactions.
- [ ] Clear understanding that sticky sessions **do not replicate** state.
- [ ] If using `jvmRoute`, route IDs are unique and the LB parses the route suffix.
- [ ] If using a dedicated LB affinity cookie, it is not confused with `JSESSIONID`.
- [ ] Readiness is independent of liveness, returns accurate statuses, and creates no sessions.
- [ ] Health path/Host/method/status tested directly from the LB with tuned rise/fall thresholds.
- [ ] N-1 capacity budgeted for peak load alongside matching DB/Redis/backend headroom.
- [ ] TLS/HTTPS scheme, forwarded headers, real client IP, and Host validation verified.
- [ ] Untrusted forwarded headers stripped/overwritten at the edge; `RemoteIpValve` trusts only authorized proxies.
- [ ] Backend/JMX/Manager/AJP/Tribes ports are not publicly exposed.
- [ ] Cookies carry `Secure`/`HttpOnly`/`SameSite` per auth flow and session IDs are never logged.
- [ ] Session attributes are serializable when using Tomcat replication, with mutation/invalidation tested.
- [ ] `DeltaManager`, `BackupManager`, or shared store chosen based on measured RPO/latency/network, not habit.
- [ ] Cluster membership/networking secured and monitored; default multicast avoided on untrusted networks.
- [ ] Session store/DB/cache/messaging configured with HA, timeouts, retries/idempotency, and dedicated credentials.
- [ ] Background jobs prevented from unintended duplicate execution when scaling replicas.
- [ ] WebSocket/SSE clients implement reconnect/resubscribe; critical events have replay/ACK if needed.
- [ ] LB retry rules reviewed per HTTP method and commit state; critical POSTs use idempotency.
- [ ] Rolling deployments include canarying, readiness draining, in-flight grace periods, session policies, and rollback.
- [ ] Containers/Kubernetes define appropriate startup/readiness/liveness probes and shutdown lifecycles.
- [ ] Metrics cover LB frontend/backend, every Tomcat instance, cluster replication, and dependencies.
- [ ] Alerts configured for healthy backend count dropping below threshold, skew, timeouts, queues, 5xx, session loss, or replication failures.
- [ ] Node kills, LB failovers, DB outages, mixed versions, duplicate POSTs, and WebSocket reconnects tested in staging.
- [ ] Recovery runbooks exist with measured RTO/RPO, and on-call engineers know which logs/metrics to check.

## Conclusion

Placing multiple Tomcats behind a load balancer increases throughput and mitigates single-instance failures, **but does not automatically provide full-application high availability**. The LB must select backends based on health/readiness and capacity, the proxy must securely forward HTTPS/client IP context, nodes must run compatible artifacts/configs, and state must reside in layers capable of surviving failover.

For stateful applications, distinguish **sticky sessions (routing back to the same node)**, **Tomcat replication (copying sessions)**, and **external state stores (off-node state)**. Handle HTTP retries/idempotency carefully, implement reconnect/replay for WebSockets, and use readiness draining with realistic grace periods during rolling deploys. Ultimately, only failure-injection tests measuring user impact, RTO, RPO, p99, and correctness prove that the setup is truly reliable.

## References

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — The Cluster object](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — ClusterManager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — The Engine Container: jvmRoute](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Apache Tomcat 11 — Valve Configuration: RemoteIpValve and AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Manager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [HAProxy — Session Persistence](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/proxying-essentials/session-persistence/)
- [HAProxy — Health Checks](https://www.haproxy.com/documentation/haproxy-configuration-tutorials/reliability/health-checks/)
- [NGINX — WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
