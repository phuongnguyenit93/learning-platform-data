# HTTP Load Balancing and Selective AJP Integration

When a Java web application must serve high concurrency or cannot depend on a single Tomcat instance, systems typically place a **reverse proxy/load balancer** in front of multiple Tomcat instances. The proxy accepts client requests, picks a healthy backend, forwards the request to the right Connector, and returns the response. The **proxy → Tomcat** connection can use HTTP/1.1, HTTPS, or **AJP**; whichever protocol is chosen must coordinate with `HttpSession`, public URL config, health checks, connection limits, and security policies.

In most modern deployments, **an HTTP reverse proxy is simpler and easier to operate**: it readily supports internal TLS when required, WebSocket/HTTP Upgrade, tracing, diagnostic tooling, and a broad ecosystem of proxies. **AJP (Apache JServ Protocol)** remains useful in certain Apache HTTP Server/`mod_jk` or `mod_proxy_ajp` integrations, but carries a distinct trust model requiring strict network isolation, shared secrets, and attribute restrictions. Never pick AJP merely assuming it is automatically faster than HTTP.

This lesson sits in the module on operating **Apache Tomcat as a servlet container**, connecting Connector/Coyote, Servlets, and sessions with WAR deployment, TLS, logging, monitoring, and production troubleshooting.

## Learning objectives

After this lesson, you will be able to:

- Diagram the client → load balancer → Tomcat → servlet path over both HTTP and AJP.
- Distinguish reverse proxying, load balancing, SSL termination, session affinity, and session replication.
- Configure HTTP load balancing with Apache httpd `mod_proxy_balancer` and understand a straightforward Nginx alternative.
- Use `Engine.jvmRoute` and `JSESSIONID` to explain sticky sessions, route mismatches, and failover.
- Design health/readiness checks, timeouts, connection reuse, draining, and rolling deployments.
- Explain AJP13 and when integrating with `mod_proxy_ajp` or `mod_jk` has practical justification.
- Configure an AJP Connector securely via `address`, `secretRequired`, `secret`, and attribute filtering.
- Configure `RemoteIpValve` and forwarded headers without trusting client-spoofed input.
- Verify TLS, redirects, URLs, cookies, sessions, 502/503/504 errors, and operational metrics.
- Recommend criteria for choosing HTTP/HTTPS vs. AJP in production systems.

## 1. High-level Tomcat load-balancing architecture

Suppose application `/catalog` runs on two separate Tomcat instances. The reverse proxy terminates public HTTPS and balances requests across two backends on an application network.

```text
                          Internet / Browser
                          HTTPS app.example.test
                                   |
                                   v
                         +--------------------+
                         | Reverse proxy / LB |
                         | TLS, routing, WAF  |
                         | health, retry      |
                         +--------------------+
                             |           |
            HTTP(S) / AJP    |           |   HTTP(S) / AJP
                             v           v
                       +-----------+ +-----------+
                       | Tomcat A  | | Tomcat B  |
                       | nodeA     | | nodeB     |
                       | /catalog  | | /catalog  |
                       +-----------+ +-----------+
                             |           |
                             +-----+-----+
                                   |
                                   v
                         Database / shared services
```

Separated roles:

| Component | Primary responsibilities | What it does NOT solve alone |
|---|---|---|
| Client | Sends HTTPS requests, holds cookies/tokens | Does not know which Tomcat instance was picked if hidden by proxy |
| Reverse proxy | TLS termination, routing, load balancing, health checks, request limits | Does not automatically copy `HttpSession` between two Tomcats |
| Tomcat HTTP/AJP Connector | Accepts requests from proxy, passes to Coyote/Catalina | Does not automatically fail over to another backend |
| Tomcat Context/Servlet | Runs business logic, builds responses, optionally uses sessions | Does not provide external LB by itself |
| Database/session store | Stores durable data or distributed state | Does not replace authorization or application health checks |

**Load balancing** distributes requests; **high availability** also requires fault detection, removing unhealthy nodes, sufficient surviving capacity, and data/state management. Two Tomcats behind one proxy are not automatically HA if they share a single un-redundant DB or sit behind a single proxy.

## 2. Choosing the protocol for the proxy → Tomcat hop

| Option | Strengths | Key caveats | When to use |
|---|---|---|---|
| Internal HTTP/1.1 | Ubiquitous, easy to debug, broad proxy support | Unencrypted if plain HTTP | Private network hop adequately protected by policy |
| Internal HTTPS | Encrypted; supports backend cert verification/mTLS | Requires CA, cert, rotation management and TLS overhead | Untrusted network segments, zero-trust, or compliance mandates |
| AJP13 | Fits certain Apache httpd/`mod_jk` setups and AJP metadata | **Cleartext**, secret does not replace TLS, request attributes must be constrained | Specific Apache/AJP integration approved under security review |

HTTP/2 on **client → proxy** does not force **proxy → Tomcat** to run HTTP/2. A proxy can terminate HTTP/2/TLS and speak HTTP/1.1 to Tomcat while the app processes the same Servlet requests. Likewise with AJP, client HTTP/2 ends at the proxy—AJP does not become HTTP/2.

### 2.1. HTTP load balancing vs. HTTP proxying

**Reverse proxying a single backend** simply forwards requests to one Tomcat. **Load balancing** selects from a multi-backend pool using an algorithm (round-robin, weighted, least-connections, request-count…). When sessions live in RAM, distribution algorithms interact with affinity/cookies; enabling plain round-robin alone can make users lose sessions when subsequent requests hit another node.

### 2.2. When does AJP have clear justification?

- You operate Apache HTTP Server with `mod_proxy_ajp` or `mod_jk`, backed by established AJP configuration and operational expertise.
- Existing integrations rely on passing specific request metadata via AJP after reviewing allowed attributes.
- You are migrating a legacy system and keeping the backend protocol temporarily under change control.

When using Nginx or standard cloud load balancers without AJP requirements, **HTTP/HTTPS is usually more practical**. Never leave an AJP Connector enabled "just in case"; disable or remove unused Connectors from `server.xml`.

## 3. Designing HTTP load balancing with Apache httpd

Apache HTTP Server 2.4 provides `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer`, and balancing methods such as `mod_lbmethod_byrequests` to pool multiple Tomcat HTTP backends.

### 3.1. Lab topology

| Component | Illustrative private address | Role |
|---|---|---|
| Apache httpd | `10.50.0.5:443` | TLS reverse proxy and load balancer |
| Tomcat A | `10.50.0.11:8080` | `/catalog` app, route `nodeA` |
| Tomcat B | `10.50.0.12:8080` | `/catalog` app, route `nodeB` |
| Public hostname | `app.example.test` | Browser HTTPS hostname |

Addresses `10.50.0.x` illustrate a private network only. Substitute real IPs and configure appropriate firewalls; never assume lab nodes exist as written.

### 3.2. Configuring Tomcat HTTP Connectors

In **Tomcat A**'s `server.xml`:

```xml
<!-- Tomcat A: inside existing Service -->
<Connector address="10.50.0.11"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           maxThreads="200"
           maxConnections="8192"
           redirectPort="8443" />
```

**Tomcat B** uses the same layout with `address="10.50.0.12"`. Setting `address` binds the Connector to the intended backend interface; firewalls must still **restrict access exclusively to trusted proxies/health checkers**. Never expose port 8080 to the Internet.

`maxThreads`, `maxConnections`, `acceptCount`, and `connectionTimeout` govern distinct limits. Never raise `maxThreads` blindly when latency climbs: the bottleneck could be the DB pool, upstream queueing, or proxy TLS CPU.

### 3.3. Configuring httpd balancer with stickiness

Example VirtualHost fragment (requires `mod_ssl`, `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer`, `mod_lbmethod_byrequests`, and `mod_headers`; substitute real cert paths, hosts, and backends):

```apache
<VirtualHost *:443>
    ServerName app.example.test
    SSLEngine on
    SSLCertificateFile /etc/httpd/tls/fullchain.pem
    SSLCertificateKeyFile /etc/httpd/tls/privkey.pem

    ProxyRequests Off
    ProxyPreserveHost On

    # Example only when httpd is the edge proxy receiving clients directly.
    # Strip forged forwarded headers before mod_proxy appends fresh metadata.
    RequestHeader unset X-Forwarded-For
    RequestHeader unset X-Forwarded-Host
    RequestHeader unset X-Forwarded-Server
    RequestHeader set X-Forwarded-Proto "https"
    ProxyAddHeaders On

    <Proxy "balancer://catalog-http">
        BalancerMember "http://10.50.0.11:8080" route=nodeA
        BalancerMember "http://10.50.0.12:8080" route=nodeB
        ProxySet lbmethod=byrequests stickysession=JSESSIONID
    </Proxy>

    ProxyPass        "/catalog/" "balancer://catalog-http/catalog/" connectiontimeout=3 timeout=30
    ProxyPassReverse "/catalog/" "balancer://catalog-http/catalog/"
</VirtualHost>
```

This is a **lab/staging example**, not a complete copy-paste production file. SSL certificates must be valid, the proxy must block `/manager` and unauthorized admin URLs, and health checks, request limits, logging, and timeouts must be added. If sticky sessions are unnecessary, omit `stickysession` and favor externalized state or stateless apps.

Note that `ProxyPassReverse` rewrites redirect headers to match the proxy URL when backends emit internal locations; it **does not rewrite URLs inside HTML/JSON**, does not rewrite every `Set-Cookie` `Path`/`Domain`, and does not fix apps manually building broken absolute links. Keep the same `/catalog` path at both proxy and backend to minimize these headaches.

### 3.4. Protecting forwarded headers at the edge

Proxies add `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`. Malicious clients can send them too. Therefore:

1. The edge proxy must **strip or overwrite** forwarded headers from untrusted sources before forwarding.
2. Only proxies with trusted IPs may influence client IP and scheme inside Tomcat.
3. With multiple hops, define the first trusted proxy, intermediate proxies, and IP ordering inside `X-Forwarded-For`.
4. Never trust client-declared headers for authentication, origin security, or allowed IPs.

Even when the proxy receives public HTTPS, Servlets can still see internal HTTP/8080—producing `http://...` redirects or cookies lacking `Secure`—unless scheme/forwarding is configured. The `RemoteIpValve` section below addresses this under a trust model.

## 4. An HTTP option with Nginx

Nginx works well as an HTTP reverse proxy with standard upstream algorithms. Example **without session affinity**, suited for stateless APIs or apps with externalized session state:

```nginx
upstream catalog_backends {
    least_conn;
    server 10.50.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.50.0.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location /catalog/ {
        proxy_pass http://catalog_backends;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        # Nginx is the edge proxy here: do not append client-sent XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

Nginx `least_conn` selects backends by active connection count per Nginx rules; `max_fails` and `fail_timeout` provide passive failure detection, **not equivalent to active application readiness probes**. This snippet assumes Nginx is the direct edge proxy; behind another edge proxy, `$scheme` and `$remote_addr` reflect **only the local hop**, not public HTTPS or true client IP. In that case, configure trusted real-IP/forwarding per topology instead of trusting arbitrary sources.

Do not assume Nginx `ip_hash` provides bulletproof session affinity: multiple clients behind NAT share a node, client IPs change, and `ip_hash` does not parse `jvmRoute` suffixes from `JSESSIONID`. Cookie-route stickiness requires proxy features supporting it or a distributed session store.

## 5. Sticky sessions and Tomcat's `jvmRoute`

When Tomcat A holds a session in RAM, subsequent requests must return to Tomcat A to preserve state unless sessions are replicated or stored externally. **Sticky sessions / session affinity** prioritize sending requests for the same client/session back to the same backend.

Tomcat supports `Engine.jvmRoute`: a route suffix appended to container-generated session IDs. Example:

```text
JSESSIONID=ABCD1234.nodeA
                      ^^^^^
                       route
```

Apache httpd `mod_proxy_balancer` reads the suffix after the dot in `JSESSIONID` to route requests to the worker with `route=nodeA`.

### 5.1. Setting distinct `jvmRoute` values on each Tomcat

Inside the existing `<Engine>` in `server.xml`, add `jvmRoute` rather than creating a second Engine:

```xml
<!-- Tomcat A, excerpt of existing Engine opening tag -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="nodeA">
    <!-- Existing Host/Context elements remain unchanged. -->
</Engine>
```

Tomcat B uses `jvmRoute="nodeB"`. These values must match `route=nodeA` and `route=nodeB` on the proxy's `BalancerMember` entries and must be **unique** across every instance eligible for the same requests.

`jvmRoute` is not a DNS hostname and does not enable session copying. When Tomcat A dies, the LB can fail over to B, yet **B will not find that session ID** if state lived solely in RAM.

### 5.2. Cookie routing and URL rewriting

A request may carry:

```http
GET /catalog/cart HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=ABCD1234.nodeA
```

With `stickysession=JSESSIONID`, `mod_proxy_balancer` extracts `nodeA` and prefers Tomcat A while available. If cookie `Path`, `Domain`, or `Secure` is wrong, browsers omit the cookie and the proxy loses affinity info.

Tomcat also supports `;jsessionid=...` URL rewriting, though putting session IDs in URLs exposes them via logs, browser history, and `Referer`. Prefer HTTPS cookies and, where suitable, set tracking mode to `COOKIE` rather than leaving URL tracking on for unclear legacy reasons.

### 5.3. Session affinity is not session replication

| Scenario | Sticky session, RAM state | Sticky + session replication | External session store |
|---|---|---|---|
| Normal requests | Usually hit same node | Usually hit same node | Any node can serve if store/locking permits |
| One node crashes | Sessions on that node lost | Recoverable on peers if synced | Recoverable depending on store HA |
| Rolling deploy | Requires draining / session window | Needs serialization & deploy compatibility | Needs data schema / format compatibility |
| Cost | Simple | Replication network & memory overhead | Store I/O & operational complexity |

Tomcat clustering offers `DeltaManager`, `BackupManager`, and replication components; clustering requires `<distributable/>`, serializable attributes, and real failover tests. Enabling sticky sessions does not enable clustering, and enabling clustering does not automatically replicate in-place mutations inside a mutable session attribute.

## 6. Backend selection algorithms and affinity trade-offs

| Strategy | How it selects | Benefits | Risks / trade-offs |
|---|---|---|---|
| Round-robin / request-count | Distributes turns or request counts | Simple for stateless apps | Same-session requests bounce across nodes |
| Weighted | Higher-capacity nodes take more load | Fits uneven hardware | Weights ignore DB contention or real latency |
| Least connections | Picks node with fewest connections | Helpful for long requests/connections | HTTP keep-alive connections ≠ active tasks |
| Cookie/session affinity | Pins backend by route | Keeps RAM sessions on-node | Hotspots and session loss on node failure |
| Consistent hashing | Hashes key to stabilize mapping on pool changes | Reduces key churn in caches | Does not automatically guarantee state or key security |

Never judge balance purely by a 50/50 split. A node carrying heavy sessions, a tight DB pool, or long GC pauses can stall even with equal request counts. Pair load testing with backend telemetry to size capacity.

### 6.1. Session affinity can create hotspots

Suppose several heavy-traffic sessions stick to `nodeA`. Even if `nodeB` sits idle, those requests keep hitting `nodeA`. Under overload, adding new nodes will not automatically rebalance already-pinned sessions; you need draining, expiration, external session stores, or controlled re-routing.

## 7. Health checks and readiness govern LB eligibility

A backend accepting TCP on port 8080 is not necessarily ready to serve requests. Tomcat may bind its Connector before the Context finishes initializing, while the `DataSource` is disconnected, or while draining.

Distinguish:

- **Liveness:** is the process/runtime alive; should avoid over-reacting to brief DB hiccups.
- **Readiness:** is the node ready for **new business requests**, checking mandatory dependencies and drain flags.
- **Startup:** initial boot still in progress, often needing a longer grace window.

Design `GET /catalog/health/ready` to return success only when ready to serve; it should not create a new `HttpSession` and must never leak sensitive data. If health endpoints require auth/allowlists, make sure the LB has credentials or private-network access.

### 7.1. Active vs. passive health checks

| Type | How it works | Strengths | Limitations |
|---|---|---|---|
| Active | Proxy periodically polls `/health/ready` | Detects issues before real user traffic hits | Depends on proxy module/features and accurate endpoint |
| Passive | Watches connect timeouts, 502/503, failure counts | Needs no separate endpoint | May require real user requests failing first |
| External control | Orchestrator explicitly disables/drains backends | Integrates cleanly with deploy/autoscaling | Must sync config with proxy and live state |

Apache httpd supports `mod_proxy_hcheck` for active checks on compatible versions; never mistake `BalancerMember` `retry` or `status` alone for a full readiness probe. Nginx open source provides passive failure detection by default in many setups; active HTTP checks depend on edition, third-party modules, or external controllers.

### 7.2. Graceful draining before stopping a node

A sound rolling deployment:

1. Signal the proxy not to send **new requests/sessions** to the target node.
2. Keep serving in-flight requests—and existing sticky sessions if needed—up to a defined drain deadline.
3. Wait for active requests/WebSockets to finish or close per contract.
4. Stop, deploy/upgrade WAR, and restart Tomcat cleanly.
5. Run startup/readiness checks, smoke tests, and error checks.
6. Re-enable the node in the pool gradually while watching p95/p99, errors, and active sessions.

Never combine "disable backend" with "kill process immediately" while requests or sessions remain active. With RAM-only sessions, draining alone cannot preserve sessions indefinitely past the timeout; either accept re-login or adopt state replication/external stores.

## 8. What is AJP13?

**AJP13** is a binary TCP protocol between a front-end web server and a servlet container. It carries HTTP method, URI, headers, SSL metadata, remote user details, and selected request attributes inside AJP packets.

```text
Browser HTTPS
      |
      v
Apache HTTP Server (TLS + routing)
      |
      | AJP13 frames over private network
      v
Tomcat AjpNioProtocol :8009
      |
      v
Coyote -> Catalina -> Servlet
```

AJP is not text HTTP, not TLS, and not WebSocket. Never test an AJP endpoint with `curl http://host:8009`: HTTP curl does not speak valid AJP frames. Test through the fronting proxy or an authorized AJP diagnostic tool.

### 8.1. Which tools use AJP?

- **`mod_proxy_ajp`** in Apache HTTP Server: uses `ajp://backend:8009` in `ProxyPass` or `BalancerMember`.
- **`mod_jk`** (Apache Tomcat Connectors): uses separate worker and balancer configs; suited to legacy environments with existing `mod_jk` standards.
- Other specialized servers/connectors where still project-supported.

Modern Tomcat versions use NIO/NIO2 AJP Connectors. **Legacy APR/native HTTP/AJP Connectors were removed in Tomcat 10.1**, while AJP NIO/NIO2 remain available. Never copy old APR protocol classes into Tomcat 10.1/11 configs.

### 8.2. Why must AJP security be strict?

AJP lets the proxy transmit privileged internal metadata to Tomcat, including request attributes consumed by the container or application. If an untrusted client connects directly to the AJP port, the trust boundary collapses. Historical AJP vulnerabilities (such as Ghostcat) demonstrated how severe exposing AJP to the Internet is.

Per Tomcat docs, strictly control `address`, `secret`, `secretRequired`, and `allowedRequestAttributesPattern`. **AJP runs in cleartext**; secrets can be sniffed if the network link is unprotected. Secrets **do not replace** VPN/IPsec/private networks or firewalls.

## 9. Configuring a secure AJP Connector on Tomcat

Enable AJP only when an actual AJP proxy is present. Example for Tomcat A on `10.50.0.11`:

```xml
<Connector protocol="org.apache.coyote.ajp.AjpNioProtocol"
           address="10.50.0.11"
           port="8009"
           secretRequired="true"
           secret="REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET"
           packetSize="8192"
           maxThreads="200" />
```

Tomcat B uses `address="10.50.0.12"` and a matching secret per your distribution/rotation policy. **The string `REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET` is a placeholder—never use it literally.** Inject strong secrets via secret management/deployment automation; note Tomcat AJP requires valid ASCII characters for `secret`.

| Attribute | Meaning | Notes |
|---|---|---|
| `protocol` | Selects AJP NIO/NIO2 implementation | Never use removed APR connector classes |
| `address` | Bind IP/interface for AJP | Bind specific private IP/loopback; avoid careless `0.0.0.0` |
| `port` | AJP port, typically `8009` | Reachable only by authorized proxies |
| `secretRequired` | Requires non-empty `secret` for Connector startup | **Defaults to `true`** on modern Tomcat |
| `secret` | Shared secret proxy must send to Tomcat | Must match; does not encrypt AJP payload |
| `allowedRequestAttributesPattern` | Regex for allowed additional request attributes | Never use `.*`; allow only exact required names |
| `packetSize` | Max packet size, usually `8192` bytes | If changed, must match proxy/`mod_jk` config |
| `maxThreads` | Concurrent AJP request processing threads | Size alongside DB pool, executor, and workload |

### 9.1. Exact meaning of `secretRequired`

With `secretRequired="true"`, Tomcat **refuses to start** the AJP Connector unless a non-empty `secret` is set. Once `secret` is configured, the proxy **must transmit the matching secret**; otherwise requests are rejected regardless of `secretRequired`.

**Never set `secretRequired="false"` just to make AJP work** when hitting proxy config errors. If AJP is required, upgrade/configure the proxy to send the secret, enforce IP/network restrictions, and verify properly.

In secure-by-default Tomcat packages, AJP often binds loopback. When the proxy sits on another machine and you bind a private interface, explicitly set `address` and firewall rules. Even on a private port, never assume arbitrary request attributes are harmless.

### 9.2. `allowedRequestAttributesPattern`

AJP defines standard request attributes such as SSL/client-certificate info. **Additional/unknown request attributes** are restricted by Tomcat. Never open a permissive regex just to silence a `403`.

If a library/app legitimately needs an extra proxy-supplied attribute, verify the exact attribute name and write an **anchored regex** (`^...$`) matching only that list. Check logs to see which attribute was rejected; never copy untrusted HTTP headers into security-significant AJP attributes.

If no extra attributes are needed, **omit `allowedRequestAttributesPattern`** so Tomcat enforces its strict default.

## 10. Integrating AJP with Apache httpd `mod_proxy_ajp`

Apache HTTP Server 2.4 supports `mod_proxy_ajp` to reverse-proxy to Tomcat via `ajp://`. Worker parameter `secret` has been supported by `mod_proxy_ajp` since **Apache httpd 2.4.42**. If running older httpd, upgrade rather than disabling secret verification on Tomcat.

### 10.1. Single AJP backend

```apache
# Internal VirtualHost/Location fragment, not a complete config.
ProxyRequests Off
ProxyPass "/catalog/" "ajp://10.50.0.11:8009/catalog/" secret=REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET
```

Requirements: `mod_proxy` and `mod_proxy_ajp` loaded; host/port reachable from httpd; `ProxyPass` secret matches the AJP Connector. If public URL paths differ from backend paths, redirect/URL rewriting may be needed; keeping identical Context paths is much cleaner.

### 10.2. Two-node AJP balancer

```apache
<Proxy "balancer://catalog-ajp">
    BalancerMember "ajp://10.50.0.11:8009" route=nodeA secret=REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET
    BalancerMember "ajp://10.50.0.12:8009" route=nodeB secret=REPLACE_WITH_STRONG_RANDOM_ASCII_SECRET
    ProxySet lbmethod=byrequests stickysession=JSESSIONID
</Proxy>

ProxyPass "/catalog/" "balancer://catalog-ajp/catalog/" connectiontimeout=3 timeout=30
```

AJP workers need matching secrets per Tomcat backend. `route=nodeA/nodeB` must match `jvmRoute` on Tomcat A/B for cookie routing. This snippet **omits TLS VirtualHost, certificates, IP ACLs, and health checks**; add all of those in real deployments.

Per `mod_proxy_ajp` docs, `ProxyPassReverse` is often unnecessary when public and backend paths match because AJP conveys original host details. If the proxy maps `/apps/catalog` to `/catalog` or the app builds manual absolute redirects, test and rewrite explicitly.

### 10.3. How does `mod_jk` differ?

`mod_jk` defines AJP workers, routes, and LBs in `workers.properties`. Here Tomcat Engine's `jvmRoute` typically matches **the worker name** in `mod_jk`, with `sticky_session` configured on the balancer worker. Setup, timeouts, and health/status differ from `mod_proxy_ajp`.

Do not copy `BalancerMember` syntax from `mod_proxy_ajp` into `workers.properties`. On legacy `mod_jk` deployments, verify supported Tomcat Connectors JK versions, protect AJP secrets/networks, weigh maintenance costs, and consider migrating to HTTP proxying when practical.

### 10.4. `packetSize` and connection limits

Tomcat AJP `packetSize` defaults to **8192** bytes; maximum documented value is `65536`. Large client certificate chains or heavy metadata can exceed the default packet size.

When raising `packetSize`, adjust the proxy client to match (`max_packet_size` in `mod_jk`, or equivalent limits in other AJP clients). Never max out `packetSize` to hide malformed payloads; inspect header sizes, metadata, and memory impact.

## 11. Comparing HTTP and AJP across key scenarios

| Scenario | HTTP/HTTPS backend | AJP backend |
|---|---|---|
| Testing directly with `curl` | Standard `curl` HTTP(S) works | No; requires fronting proxy or AJP tool |
| End-to-end encryption proxy → Tomcat | Supports HTTPS and mTLS | AJP itself **has no TLS** |
| WebSocket / HTTP Upgrade | Widely supported via HTTP Upgrade | Do not use AJP as a WebSocket channel |
| Public HTTP/2 | Terminate at proxy, forward HTTP/1.1 | Terminate at proxy, forward AJP |
| Passing remote IP / SSL metadata | Forwarded headers with trust policy | AJP fields/attributes, requires strict AJP trust |
| Session affinity | Proxy cookie/hash/route | `jvmRoute` routing supported too |
| Observability tooling | Rich HTTP metrics/`curl` tooling | Requires proxy and AJP Connector monitoring |
| Network isolation & hardening | Private network, header sanitization | IP allowlist, AJP secret, restricted attributes |
| Proxy support | Apache, Nginx, Envoy, cloud LBs... | Mostly Apache `mod_proxy_ajp`/`mod_jk` and select connectors |

AJP is sometimes touted as "binary so always faster." Both HTTP and AJP have framing, connection pooling, buffering, and security overhead. Before picking AJP for speed, benchmark under identical network, hardware, payload, TLS placement, concurrency, and session patterns.

## 12. `RemoteIpValve`, HTTPS offloading, and public URLs

If clients hit HTTPS at the LB while the LB forwards HTTP to Tomcat, Servlets may see:

```text
request.getScheme()      -> "http"
request.isSecure()       -> false
request.getServerPort()  -> 8080
request.getRemoteAddr()  -> proxy IP
```

If the application generates absolute redirects, OAuth callbacks, or scheme-sensitive cookies, missing HTTPS awareness causes `http://` redirects, mixed content, or cookies without `Secure`.

### 12.1. `RemoteIpValve` with a trusted proxy list

Inside the appropriate `Engine`/`Host`/`Context` in Tomcat:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10.50.0.5/32"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       httpsServerPort="443"
       httpServerPort="80" />
```

`internalProxies` must point to **the real IP of your trusted LB**, never "all private IPs" if untrusted internal clients share the network. Newer Tomcat versions accept CIDR lists; older versions require compatible `RemoteIpValve` syntax.

Mandatory prerequisite: **the edge proxy strips/overwrites client-supplied forwarded headers**; headers are trusted only when received from a network-authenticated proxy. Tomcat's built-in default `internalProxies` is broader; override it whenever your infrastructure does not trust all private subnets.

`RemoteIpValve` populates request attributes consumed by `AccessLogValve`. To record resolved IPs/schemes in access logs, enable `requestAttributesEnabled="true"` on `AccessLogValve` and verify the output. Never trust raw `X-Forwarded-For` without a trust chain.

### 12.2. `proxyName`, `proxyPort`, `scheme`, and `secure`

Another option when **every request on a Connector** arrives from one fixed HTTPS proxy is setting on the Connector:

```xml
<Connector port="8080"
           address="10.50.0.11"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           proxyName="app.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

This sets **static request metadata**; it does not encrypt proxy → Tomcat. It is unsuitable if the same Connector also accepts direct HTTP clients or serves varying public hosts/schemes; in those cases `RemoteIpValve` with a trust policy is more flexible.

Never mix conflicting settings across both approaches without testing. Verify `getScheme()`, `getServerName()`, `getServerPort()`, `isSecure()`, and live redirects through the proxy.

## 13. URL paths, `Location` headers, cookies, and session tracking

To keep requests and responses clean, keep the public path identical to Tomcat's Context path:

```text
Browser:  https://app.example.test/catalog/items
Apache:   ProxyPass /catalog/ -> http://10.50.0.11:8080/catalog/
Tomcat:   Context path = /catalog
```

When a proxy maps `/shop` to Tomcat `/catalog`, complications arise:

- `Location: /catalog/login` mismatches public `/shop/login`.
- Cookie `JSESSIONID; Path=/catalog` is not sent by browsers to `/shop`.
- HTML links, form actions, and asset URLs embed the wrong Context path.
- Auth callbacks/OAuth redirect URIs fail exact matching.
- WebSocket `ws://`/`wss://` URLs can get rewritten wrong.

`ProxyPassReverse` rewrites matching redirect headers; `ProxyPassReverseCookiePath` and `ProxyPassReverseCookieDomain` adjust cookies in Apache httpd when paths differ. Still, complex rewrites break easily—especially inside HTML/JSON—so deploy at the public Context path whenever possible.

Prevent `;jsessionid` URL rewriting where application policy allows. Test `Secure` and `SameSite` cookies from the **public HTTPS hostname**, not only `localhost:8080`.

## 14. Timeouts, keep-alive, and retries behind proxies

Distinguish multiple bounds:

| Layer | Example parameters | Effect |
|---|---|---|
| Client → proxy | Client idle/header/body timeouts | Drops slow/incomplete clients |
| Proxy → backend | Connect timeout | Caps TCP connect wait to Tomcat |
| Proxy → backend | Read/request timeout | Waits for backend response or next chunk |
| Tomcat Connector | `connectionTimeout` | Waits for request data in designated phases |
| Tomcat Connector | `maxConnections`, `acceptCount` | Caps concurrent connections / accept queue |
| Tomcat worker/Executor | `maxThreads`, pool queue | Caps concurrent execution |
| Application | DB timeout, HTTP client timeout, async timeout | Bounds downstream waits |

Never set proxy read timeouts lower than valid long business requests unless using async/polling/streaming. Conversely, infinite timeouts hold connections and workers until exhaustion.

### 14.1. Retries can trigger duplicate side effects

Retrying safe `GET`s carries low business risk. Retrying an order-creation or payment `POST` can execute the action **twice** if Tomcat processed it before the response link broke.

- Retry only methods/requests permitted by semantics.
- Never auto-retry non-idempotent requests without idempotency keys and server deduplication.
- Bound retry counts/budgets with overall deadlines to avoid amplifying load during DB/node brownouts.
- Monitor both retry counts and business outcomes, not HTTP codes alone.

### 14.2. WebSocket, SSE, and long-lived requests

WebSockets use HTTP Upgrade (or protocol-specific extensions) over long-lived sockets. HTTP reverse proxies handle Upgrade paths far more cleanly than AJP. SSE and long polling require aligned timeouts and buffering rules; proxies that buffer responses delay SSE events even after Servlets flush.

For long connections, plan explicit draining deadlines or close notifications. Never confuse `Connection: keep-alive` with session affinity: socket reuse across a pool does not guarantee a user's requests stay on one Tomcat node.

## 15. Health, failover, and session behavior on node failure

Consider this sequence:

1. Browser receives `JSESSIONID=abc.nodeA` from Tomcat A.
2. Proxy pins requests to Tomcat A via `jvmRoute=nodeA`.
3. Tomcat A crashes; proxy marks it unhealthy.
4. Proxy routes the next request to Tomcat B.
5. Tomcat B lacks `abc` in its RAM without replication/external store, treating the user as logged out.

Thus **an LB working fine while users lose sessions** does not mean load balancing broke. Decide system requirements upfront:

- Re-login acceptable after node crash: sticky + RAM sessions may suffice.
- Must retain login/cart across failover: adopt session replication or external session store, testing serialization/consistency.
- Stateless APIs: signed tokens and external state eliminate node affinity dependency.

When using Tomcat cluster replication, verify `<distributable/>`, `Serializable` attributes, compatible class versions, cluster membership, post-failover route updates, and split-brain risks. Tomcat provides `JvmRouteBinderValve` in clustering setups to rewrite route suffixes after failover; never enable it casually without a full replication/failover design.

## 16. Network security and separation of privileges

### 16.1. HTTP backend

- Permit only the LB/proxy to reach port 8080 via host firewalls, security groups, or Kubernetes NetworkPolicies.
- If proxy → Tomcat crosses an untrusted network, use HTTPS/mTLS or encrypted tunnels instead of plaintext HTTP.
- Distrust `X-Forwarded-*` outside the proxy allowlist; sanitize host/path/headers per security policy.
- Block `/manager`, `/host-manager`, JMX, and sensitive diagnostics at the LB; obscurity is not security.
- Enforce header/body sizes, connection limits, timeouts, and rate limits at both proxy and Tomcat.

### 16.2. AJP backend

- Bind AJP strictly to a specific private IP/loopback; never open `8009` publicly.
- Keep `secretRequired=true`, use a strong secret, distribute securely, and plan rotation.
- Disallow arbitrary request attributes; avoid `allowedRequestAttributesPattern=".*"`.
- Remember AJP is **cleartext**—secrets can be sniffed on shared wires; protect links with network isolation/VPN/IPsec where needed.
- Patch both Tomcat and front connectors promptly; remove AJP Connectors once migrated fully to HTTP.
- Never allow untrusted operators to edit proxy configs to inject AJP attributes or reach backends arbitrarily.

### 16.3. Preventing request smuggling/normalization mismatches

Reverse proxies and Tomcat must agree on request targets, `Content-Length`/`Transfer-Encoding`, header normalization, and URI decoding. If one hop evaluates security on one URI interpretation while the backend routes another, auth/path restrictions can be bypassed.

Never relax `allowBackslash`, encoded slashes, header parsing, or non-standard quirks just to "fix a 404" without auditing the full proxy → Tomcat path. Stay patched and test request parsing against security advisories for every layer.

## 17. Observability and performance measurement

A load-balanced cluster needs metrics from **both the proxy and every Tomcat node**, not just total domain requests:

| Metric group | At the proxy | At Tomcat |
|---|---|---|
| Traffic | RPS, bytes, active connections | Request count, response time, access logs |
| Errors | 499/502/503/504, backend connect errors, retries | App 4xx/5xx, exceptions, Context status |
| Latency | Upstream connect/header/response time, p95/p99 | Servlet/DB timings, worker utilization |
| Capacity | Healthy/unhealthy backends, worker queues, pools | Busy `maxThreads`, `maxConnections`, accept queue, GC/heap |
| Sessions | Sticky route mismatches, route shifts | Active sessions, created/expired rates |
| AJP-specific | AJP connect errors, secret mismatches, packet errors | AJP Connector logs/JMX, rejected request attributes |
| Security | Forwarded-header anomalies, rejected hosts/IPs | `RemoteIpValve` outputs, authenticated principals |

Never log raw `JSESSIONID` or AJP secrets. To debug stickiness, log **the short route label** (`nodeA`/`nodeB`) or proxy environment variables like `BALANCER_SESSION_ROUTE`/`BALANCER_WORKER_ROUTE` rather than full cookies. Avoid `;jsessionid` in logged URLs where legacy tracking still exists.

### 17.1. Fair HTTP vs. AJP load testing

To compare fairly:

1. Use the same WAR, JDK/Tomcat, DB, test dataset, and two-node layout.
2. Keep TLS termination point, ciphers, certificates, cookies, sticky routing, and health checks identical.
3. Run the same request mix: `GET`, `POST`, uploads, small/large payloads, and HTTP keep-alive.
4. Capture an HTTP proxy baseline: throughput, p95/p99, CPU, bytes, memory, and errors.
5. Switch **only** the backend hop to AJP (and matching parameters for parity).
6. Retest during node loss, rolling drain, and traffic bursts.
7. Weigh performance alongside **security/operational overhead**, not just a microbenchmark on one simple request.

If differences are negligible or inconsistent, HTTP is typically easier to operate.

## 18. Troubleshooting common issues

| Symptom | Suspected cause | What to check |
|---|---|---|
| `502 Bad Gateway` | Proxy cannot reach Tomcat, backend reset, wrong protocol/port | Bind IP/firewall, Connector, proxy error logs |
| `503 Service Unavailable` | No healthy backends left or pool disabled | Readiness/health probes, backend membership, capacity |
| `504 Gateway Timeout` | Slow backend response, DB pool/GC/timeout mismatch | Correlate upstream timings with Tomcat/DB metrics |
| Intermittent login failures | Cookie dropped or sticky route mismatch | `JSESSIONID` suffix, `jvmRoute`, proxy route |
| Failover logs users out | Sessions stored only in RAM on dead node | Add replication/store or accept re-login |
| Redirects to HTTP instead of HTTPS | Tomcat unaware of public scheme, wrong forwarded headers | `RemoteIpValve`, `X-Forwarded-Proto`, proxy config |
| Redirects to `backend:8080` | Wrong `Host`/`proxyName`/`proxyPort` or URL rewrite | Inspect `Location`, proxy host preservation |
| Browser omits cookie | Wrong `Path`/`Domain`/`Secure`/`SameSite` | Browser DevTools on public hostname |
| AJP Connector fails to start | `secretRequired=true` without `secret`, or port bind error | Tomcat startup logs, Connector attributes |
| AJP requests rejected | Secret mismatch or disallowed request attribute | Proxy & AJP connector logs, tighten attribute rules |
| AJP packet size error | Metadata/SSL chain exceeds max packet size | Align `packetSize` across Tomcat and proxy |
| WebSocket fails to upgrade | Proxy/backend lacks support or drops `Upgrade` | Use HTTP proxy, verify `101` handshake and timeouts |
| One node overloaded despite LB | Sticky hotspots, DB/GC issues, skewed weights | Check route distribution and per-node timings |
| 404 on only one node | Divergent WAR version or Context path | Verify artifact checksums, Context names, readiness |

### 18.1. Hop-by-hop investigation workflow

1. Capture timestamp, public URL, HTTP status, and correlation/request ID at the client (omit full cookies).
2. Inspect certificates, DNS, LB listener, and proxy access/error logs.
3. Identify which backend was picked, whether retries fired, or if routes mismatched.
4. Check backend health, IP/port/protocol, and connect/read timings.
5. For HTTP, test `curl` from the proxy to the **internal health endpoint** if permitted; for AJP, test through the fronting connector—never run HTTP `curl` against an AJP port.
6. Correlate Tomcat Connector/Catalina/Host/Context logs by timestamp.
7. Compare request `Host`, scheme, path, trusted forwarded headers, and cookie flags.
8. For sessions, verify route and state-owning node; in clusters, check replication lag/failover.
9. Identify recent changes to proxy, Tomcat, WAR, DB, TLS, or network policies.
10. Recover by draining/rolling back to a safe state, then re-verify RPS, p95, errors, and sessions.

## 19. Hands-on exercise: deployment and failover testing

**Setup:** two standalone lab Tomcats and one lab Apache httpd. Each Tomcat deploys the same `catalog.war` exposing `/catalog/health/ready` and a test-only endpoint printing node ID. Use private IPs/networks with zero real data.

1. Configure Tomcat A/B HTTP Connectors on private IPs with `jvmRoute=nodeA`/`nodeB`.
2. Use `mod_proxy_balancer` for HTTP load balancing with `stickysession=JSESSIONID`.
3. Send multiple cookieless requests: observe distribution in proxy logs.
4. Establish a session with a cookie jar; confirm subsequent requests stick to the same route.
5. Simulate Tomcat A becoming unhealthy via planned drain/stop of the lab node.
6. Send a request with the `nodeA` cookie and watch failover to `nodeB`; document whether the session survived.
7. Enable session replication or shared state in the lab if testing login-preserving failover.
8. Configure `RemoteIpValve` allowlisting only the proxy; verify accurate scheme/IP and confirm forged client headers are distrusted.
9. If testing AJP, configure a secure Connector with private bind + `secret`, set up `mod_proxy_ajp`, and test through the proxy.
10. Deliberately misconfigure the secret in **lab** to confirm rejection, then restore it.
11. Benchmark HTTP vs. AJP under identical load and policies, comparing p95, CPU, and errors.
12. Write a drain/restart/rollback runbook and remove the AJP Connector if no longer needed.

Useful proxy-side HTTP verification commands:

```bash
# Public URL over trusted TLS.
curl -i https://app.example.test/catalog/health/ready

# From the proxy host, only when permitted to reach private backend HTTP.
curl -i http://10.50.0.11:8080/catalog/health/ready
curl -i http://10.50.0.12:8080/catalog/health/ready

# Inspect redirects and cookies from the public host.
curl -I https://app.example.test/catalog/
```

**Never use `curl -k` to declare production TLS safe**, never log raw cookies/session IDs, and never run failover drills on production without explicit approval.

## 20. Production deployment checklist

- [ ] Clearly defined TLS termination: whether client → proxy and proxy → Tomcat are encrypted.
- [ ] Prefer HTTP/HTTPS backends unless an explicit AJP integration requirement exists.
- [ ] Bind HTTP/AJP Connectors to private interfaces; firewalls allow only trusted LBs/proxies.
- [ ] If using AJP, keep `secretRequired=true`, use strong `secret`, block port 8009 externally, and restrict AJP attributes.
- [ ] Verify Apache httpd supports AJP secrets (`mod_proxy_ajp` >= 2.4.42) or use a compatible connector.
- [ ] `jvmRoute` matches worker `route` and is unique per Tomcat; test cookie stickiness end-to-end.
- [ ] Explicitly decide RAM sessions vs. replication vs. external store; never mistake stickiness for HA state.
- [ ] Health/readiness endpoints never create unwanted sessions or leak sensitive details.
- [ ] Drain procedure handles rolling deploys, in-flight requests, WebSockets, and long polling.
- [ ] Timeouts, connection reuse, `maxThreads`/`maxConnections`, and DB pools tested together.
- [ ] Retry only safe or business-idempotent operations.
- [ ] Proxy strips/overwrites untrusted forwarded headers; Tomcat trusts only valid proxies via `RemoteIpValve`.
- [ ] Redirect `Location`, Context path, and `JSESSIONID` `Path`/`Domain`/`Secure`/`SameSite` match public host.
- [ ] `/manager`, `/host-manager`, and JMX are blocked on public LBs.
- [ ] Logs/metrics capture backend, route, latency, and errors without exposing raw cookies/secrets.
- [ ] Tested node crashes, DB failures, network partitions, cert rotation, and rollbacks.
- [ ] Never relax URI/header parsers asymmetrically between proxy and Tomcat without security review.
- [ ] Runbook documents routes, node owners, health states, and failover decisions.

## 21. Key takeaways

- Reverse proxies load-balancing HTTP(S) across multiple Tomcats are the standard, observable choice; enable AJP only for concrete integration needs.
- AJP is a **cleartext** binary protocol, not TLS. Protect it via private networks/firewalls and `secret`; secrets do not encrypt traffic.
- `jvmRoute` appends a route suffix to `JSESSIONID` so `mod_proxy_balancer`/`mod_jk` can perform sticky routing; it **does not replicate sessions**.
- `secretRequired=true` requires a non-empty secret for the AJP Connector to start; proxies must send matching secrets.
- HTTP proxies must manage `X-Forwarded-*` and `RemoteIpValve` to keep public scheme/host/port/path/cookies accurate.
- Health checks, draining, retry policies, and state strategies determine real resilience during faults and releases.
- WebSocket/HTTP Upgrade aligns naturally with HTTP proxies; never try to tunnel WebSockets over AJP.
- HTTP vs. AJP comparisons must weigh p95/p99, CPU, sessions, failure modes, and operational cost—not throughput alone.

## References

- [Apache Tomcat 11 — The AJP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html)
- [Apache Tomcat 10.1 — The AJP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html)
- [Apache Tomcat 11 — The Engine Container (jvmRoute)](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — The Valve Component (RemoteIpValve)](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache HTTP Server 2.4 — mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html)
- [Apache HTTP Server 2.4 — mod_proxy_ajp](https://httpd.apache.org/docs/2.4/mod/mod_proxy_ajp.html)
- [Apache HTTP Server 2.4 — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html)

Recognizing that **load balancing, TLS, session affinity, session replication, and AJP are independent yet interconnected choices** lets you pick sound connection paths, avoid losing sessions or exposing dangerous AJP ports, and operate multi-node Tomcat safely in production.
