# AJP Connector and Its Role in Web Server Integration

Apache Tomcat can receive HTTP directly from browsers, yet in many production deployments a web server sits in front to accept public connections. Apache HTTP Server can handle TLS, serve static content, enforce access policies, and forward requests requiring Java execution to Tomcat. One protocol used between Apache HTTP Server and Tomcat is **AJP (Apache JServ Protocol)**, which Tomcat receives through an AJP Connector.

AJP is useful in architectures that already use Apache HTTP Server and need to integrate Tomcat behind it. However, AJP carries higher trust than a regular HTTP request and transmits data in cleartext. Operators must therefore understand the request path, bind the Connector to the right address, synchronize the shared secret between both ends, and restrict connections to trusted networks. This lesson explains AJP/1.3, the web server's role, the two common integration methods `mod_proxy_ajp` and `mod_jk`, Tomcat configuration, load balancing, security, and troubleshooting.

## 1. What is AJP?

**AJP (Apache JServ Protocol)** is a binary protocol used to forward requests and responses between a web server and a servlet container. The common version is **AJP/1.3**. Apache HTTP Server can use `mod_proxy_ajp` or `mod_jk` to forward requests to Tomcat's AJP Connector.

AJP is not simply renamed HTTP. Both ends must speak the AJP packet format; a browser cannot send raw HTTP directly to an AJP port. Within an AJP request, the web server can pass information such as:

- HTTP method, URI, protocol, and query string;
- hostname, server port, and headers;
- client IP/port as seen by the web server;
- TLS information handled by the web server, if configured to forward it;
- certain request attributes for container integration;
- request body via AJP's packet/chunk mechanism.

Tomcat receives packets through the AJP Connector, passes the request into Catalina, and processes it like a regular web request. Servlets, Filters, Listeners, Sessions, and application components execute inside the web application just as when requests arrive via an HTTP Connector.

### What need does AJP solve?

Suppose a system places Apache HTTP Server at the network edge with Tomcat running behind it:

- Apache HTTP Server accepts HTTPS connections from users and manages TLS certificates.
- Apache can serve CSS, JavaScript, images, and static content directly.
- URLs requiring Servlet/JSP execution are forwarded over AJP to Tomcat.
- Tomcat executes Java business logic and sends the response back to Apache.
- Apache sends the response over the HTTPS connection to the browser.

This model separates web server and servlet container responsibilities. Apache manages edge HTTP duties while Tomcat focuses on executing the Java application.

## 2. Request architecture through the AJP Connector

A request passes through components in order:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Apache HTTP Server
    participant J as AJP Connector
    participant C as Catalina
    participant S as Servlet

    B->>A: HTTPS request
    A->>A: TLS, virtual host, access rules
    alt Static content
        A-->>B: Static response
    else Request requiring Java execution
        A->>J: AJP/1.3 request
        J->>C: Pass request into container
        C->>S: Filter chain and Servlet mapping
        S-->>C: HTTP response data
        C-->>J: Response
        J-->>A: AJP response packets
        A-->>B: HTTPS response
    end
~~~

Here, the browser speaks HTTP/HTTPS only to Apache. AJP is an internal link between Apache and Tomcat. Tomcat does not need to open a public HTTP port if all requests go through the web server, though it may keep a separate HTTP Connector for internal health checks or defined operational needs.

### Participating components

| Component | Role |
|---|---|
| Browser/client | Sends HTTP or HTTPS requests to the web server |
| Apache HTTP Server | Terminates TLS, selects virtual host, applies rules, and routes URLs |
| `mod_proxy_ajp` | `mod_proxy` extension module supporting AJP/1.3 forwarding |
| `mod_jk` | Apache Tomcat Connector (JK), using workers to connect and load-balance to Tomcat |
| AJP Connector | Tomcat socket endpoint receiving AJP packets |
| Catalina | Routes requests to Host, Context, Filter, and Servlet |
| Servlet/application | Executes business logic and produces responses |

## 3. Comparing AJP Connector with HTTP Connector

Tomcat supports both HTTP and AJP Connectors. Choosing between them should be based on system architecture and operational capabilities.

| Criterion | HTTP Connector | AJP Connector |
|---|---|---|
| Protocol | HTTP/1.1 | AJP/1.3 |
| Transport format | HTTP messages | Binary AJP packets |
| Typical clients | Browsers, API clients, reverse proxies | Web servers or AJP-capable connectors |
| TLS | Can terminate TLS directly at Tomcat | AJP is unencrypted; TLS typically terminates at the front-end web server |
| Apache integration | `mod_proxy_http` or HTTP proxy config | `mod_proxy_ajp` or `mod_jk` |
| Request metadata | HTTP headers and data | Can pass request attributes and proxy metadata |
| Security config | TLS, bind address, firewall, header trust | Bind address, firewall, secret, request attribute allowlist, trusted network |
| Compatibility | Broadly supported by nearly all reverse proxies | Requires a web server/module with AJP support |

An HTTP Connector is usually simpler when proxy-to-Tomcat traffic crosses networks or requires TLS on the backend leg. AJP offers advantages when systems already rely on Apache HTTP Server and need AJP integration features, at the cost of stricter network protection and configuration synchronization.

Do not choose AJP just because port 8009 looks familiar from an older config. Without a specific integration requirement, consider an HTTP reverse proxy first because it is easier to inspect and more widely compatible.

## 4. AJP Connector in server.xml

The AJP Connector is declared in Tomcat's configuration file, usually `CATALINA_BASE/conf/server.xml`. In modern setups, the protocol is typically `AJP/1.3` with the Java NIO implementation.

Example Connector listening only on loopback:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_LONG_RANDOM_ASCII_SECRET" />
~~~

This is an illustrative configuration when Apache HTTP Server and Tomcat run on the same host. Replace `secret` with a strong random string stored and distributed via your environment's secret management mechanism. Never use placeholder strings in production.

Important attributes:

| Attribute | Meaning |
|---|---|
| `protocol` | Selects the AJP protocol; standard value is `AJP/1.3` |
| `address` | IP address the Connector binds to for listening |
| `port` | TCP port; `8009` is conventionally used for AJP |
| `secret` | Shared secret the worker must send correctly in requests |
| `secretRequired` | Controls whether the Connector starts when no `secret` is configured |
| `packetSize` | Maximum AJP packet size, defaulting to 8192 bytes in current configs |
| `maxThreads` | Maximum request-processing threads when the Connector uses an internal pool |
| `maxConnections` | Number of concurrent connections accepted and processed |
| `connectionTimeout` | Wait time for initial request data in milliseconds |
| `allowedRequestAttributesPattern` | Regex allowing custom request attribute names forwarded by the proxy |

Tomcat 11 uses AJP NIO/NIO2, and current documentation highlights `secret`, `secretRequired`, `address`, and `allowedRequestAttributesPattern` as attributes needing special attention. By default `secretRequired` is `true`; when enabled, the Connector only starts if a non-empty `secret` is configured. Once a `secret` is configured, workers must still send the matching secret even if `secretRequired` is set to `false`. See [AJP Connector configuration reference](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html).

### Choosing address and port

Do not let AJP listen on all interfaces if only a local Apache server needs access. Set an explicit `address`:

- `127.0.0.1` when Apache and Tomcat are on the same host, connecting over IPv4 loopback.
- A private interface address when Apache is on another host inside an internal network.
- Never bind to a public IP without a specialized network design and protective controls.

Default `address` behavior can differ across Tomcat branches and implementations. Declaring it explicitly avoids relying on version defaults. If Apache and Tomcat sit on separate hosts, the Tomcat host's firewall should permit only the source IPs of approved Apache or proxy nodes to reach the AJP port.

### Secret and secretRequired

These two attributes serve distinct purposes:

- `secretRequired="true"` requires `secret` to be declared for the Connector to start.
- `secret="..."` is the shared secret value the worker must include in each request.

`secretRequired="false"` does not disable secret validation when a `secret` is configured. If a `secret` is set, requests missing the secret or sending a wrong secret are still rejected. Only consider secretless mode in genuinely isolated networks where the version and protection model have been evaluated. Tomcat security docs stress that AJP is a cleartext protocol and the secret can be observed on the wire. See [Tomcat Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html).

The secret should be a random ASCII string without spaces or Unicode characters. Both ends must share the exact value. Never commit secrets to public repositories, log secrets, or leave config files broadly readable. When rotating secrets, update Tomcat and the web server synchronously within a controlled deployment window.

Attribute names changed across Tomcat generations. Very old releases prior to the 2020 AJP hardening used `requiredSecret`; modern configs use `secret` and `secretRequired`. When maintaining legacy systems, check the exact version's docs and plan upgrades rather than copying old guide snippets verbatim.

### allowedRequestAttributesPattern

AJP can pass certain request attributes from the web server to Tomcat. Standard attributes for SSL, certificates, or load balancers are recognized by Tomcat. Arbitrary attributes outside the recognized set are rejected with HTTP 403 unless their names match `allowedRequestAttributesPattern`.

Do not set an overly broad regex like `.*` merely to silence 403 errors. First identify exactly which module sends which attributes, then allow only the specific names required. If the application needs no custom request attributes, keep the default rejecting arbitrary names.

## 5. TLS at the web server and forwarding HTTPS info to Tomcat

A common architecture has browsers connect via HTTPS to Apache HTTP Server, after which Apache sends AJP to Tomcat. In this setup:

1. Apache manages certificates, private keys, TLS protocols, and cipher suites on public connections.
2. Apache passes TLS connection state and certain SSL metadata inside the AJP request.
3. Tomcat needs to recognize the original request as HTTPS to generate accurate redirects, `Secure` cookies, and absolute URLs.

The AJP Connector has `scheme` and `secure` attributes. However, when the `is_ssl` field in an AJP forwarded request is set, Tomcat treats `scheme` as `https` and `secure` as `true`; in that case, those two attributes are ignored. Therefore, verify that the web server actually forwards accurate SSL state when TLS terminates at Apache. See [AJP Connector proxy support](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html).

For instance, if the web server does not send SSL state in AJP, you can configure static proxy attributes:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_LONG_RANDOM_ASCII_SECRET"
    scheme="https"
    secure="true"
    proxyName="www.example.com"
    proxyPort="443" />
~~~

Only configure `scheme`, `secure`, `proxyName`, and `proxyPort` to match your exact topology. If a single Connector receives both HTTP and HTTPS requests from different virtual hosts or proxies, static values can misidentify requests. In that case, prefer accurate metadata forwarding from the proxy and test real requests in the application.

AJP does not encrypt backend connections by itself. A secret is not TLS and does not protect confidentiality. If AJP traffic crosses a network between two machines, use a controlled private network, firewall, VPN, or appropriate network encryption. If end-to-end encryption on the backend hop is required, consider an HTTP Connector with HTTPS instead of AJP.

## 6. Integration via mod_proxy_ajp

`mod_proxy_ajp` is an Apache HTTP Server extension module working alongside `mod_proxy` to forward requests to backends using AJP/1.3. It is a direct and relatively compact integration method when proxying to a single Tomcat or configuring a proxy balancer.

### Enabling required modules

On Apache HTTP Server, both `mod_proxy` and `mod_proxy_ajp` are needed. How modules are enabled depends on the Apache installation. Example:

~~~apache
LoadModule proxy_module modules/mod_proxy.so
LoadModule proxy_ajp_module modules/mod_proxy_ajp.so
~~~

On some distributions, these modules are already loaded via dedicated config files. Check active modules before adding `LoadModule` to avoid duplicate loading.

### Proxying an application

Example where Apache receives `/shop/` and forwards to Context `/shop` on Tomcat:

~~~apache
ProxyPass        "/shop/" "ajp://127.0.0.1:8009/shop/" secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
~~~

When preserving the same path on proxy and backend, `ProxyPassReverse` is often unnecessary because AJP forwards the original host in the request. Use response-rewriting rules only when redirects or public URLs require adjustment for a specific mapping. `mod_proxy_ajp` docs also note that the `secret` parameter in `ProxyPass` is supported starting in Apache HTTP Server 2.4.42. See [Apache HTTP Server mod_proxy_ajp](https://httpd.apache.org/docs/2.4/mod/mod_proxy_ajp.html).

The `secret` in `ProxyPass` must match the `secret` in Tomcat's AJP Connector. If Apache HTTP Server is older than 2.4.42 and lacks `ProxyPass` secret support, upgrade Apache or use a compatible connector supporting secrets; do not weaken Tomcat security just to make an old config work.

### Routing static assets

A `ProxyPass` on `/shop/` forwards all URLs under that prefix to Tomcat. If Apache has a `DocumentRoot` holding a separate set of static assets, place an exclusion before the general proxy rule:

~~~apache
ProxyPass "/shop/assets/" "!"
ProxyPass "/shop/" "ajp://127.0.0.1:8009/shop/" secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
~~~

Apache serves assets only if the corresponding files actually exist in `DocumentRoot` or a configured `Alias`. Exclusions must appear before the general `ProxyPass` rule. Test mappings to ensure `WEB-INF`, `META-INF`, or internal web application config files are never inadvertently served directly by the web server.

Do not configure Apache as an open proxy. Explicitly specify target backends, scope proxy rules within appropriate `VirtualHost` blocks, and never let clients arbitrarily dictate the destination hostname/port Apache connects to.

## 7. Integration via mod_jk

`mod_jk` is the Apache Tomcat Connector (JK), a separate module for forwarding requests from web servers to Tomcat. Unlike `mod_proxy_ajp`, `mod_jk` uses a `workers.properties` file to define workers, connection pools, routes, timeouts, and load balancing.

A worker represents a Tomcat instance able to receive requests from the web server. One Apache HTTP Server can define multiple workers for different contexts or to load-balance across Tomcat nodes. See [Apache Tomcat Connectors workers.properties reference](https://tomcat.apache.org/connectors-doc/reference/workers.html).

### Configuring a single worker

Example `workers.properties` file:

~~~properties
worker.list=shopWorker

worker.shopWorker.type=ajp13
worker.shopWorker.host=127.0.0.1
worker.shopWorker.port=8009
worker.shopWorker.secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
worker.shopWorker.socket_timeout=30
worker.shopWorker.connection_pool_timeout=60
~~~

Attributes:

- `worker.list` lists workers JK is permitted to use.
- `type=ajp13` selects an AJP/1.3 worker.
- `host` and `port` identify Tomcat's AJP Connector address.
- `secret` is the shared secret matching the Connector.
- `socket_timeout` sets the connection I/O wait timeout in seconds.
- `connection_pool_timeout` controls how long idle connections stay in the pool in seconds.

Timeout values in `workers.properties` can use different units than Tomcat Connector attributes. Notably, `mod_jk`'s `socket_timeout` is in seconds, whereas `connectionTimeout` in `server.xml` is in milliseconds. Do not copy integers across the two files without converting units.

### Configuring Apache HTTP Server with mod_jk

Example:

~~~apache
LoadModule jk_module modules/mod_jk.so

JkWorkersFile conf/workers.properties
JkLogFile logs/mod_jk.log
JkLogLevel info

JkMount /shop shopWorker
JkMount /shop/* shopWorker
~~~

`JkWorkersFile` points to the worker file, `JkLogFile` and `JkLogLevel` control `mod_jk` logging, and `JkMount` maps URL patterns to a worker. Worker names in `JkMount` must match those defined in `workers.properties`.

You can use `JkUnMount` to exclude static assets from a worker so Apache serves them directly, provided you verify the exact mapping and application asset layout. Ensure files inside `WEB-INF` or `META-INF` never become directly accessible from the web server.

## 8. Load balancing multiple Tomcats with AJP

With multiple Tomcat instances, the web server can distribute requests across several workers. In `mod_jk`, an `lb` worker represents a group of actual AJP workers.

Example:

~~~properties
worker.list=shopLB

worker.node1.type=ajp13
worker.node1.host=10.10.0.11
worker.node1.port=8009
worker.node1.secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
worker.node1.lbfactor=1

worker.node2.type=ajp13
worker.node2.host=10.10.0.12
worker.node2.port=8009
worker.node2.secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
worker.node2.lbfactor=1

worker.shopLB.type=lb
worker.shopLB.balance_workers=node1,node2
worker.shopLB.sticky_session=true
~~~

In Apache:

~~~apache
JkMount /shop shopLB
JkMount /shop/* shopLB
~~~

In Tomcat, set `jvmRoute` on the `Engine` so workers can route sessions consistently:

~~~xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node1">
~~~

The second Tomcat node uses `jvmRoute="node2"`. `mod_jk` worker names usually match the corresponding `jvmRoute`. With sticky sessions enabled, the load balancer prefers routing requests carrying a session ID back to the node that created the session.

Sticky sessions do not equal session replication. If the node holding a session fails, requests may fail over to another node, yet in-memory session data can be lost. To preserve sessions across failover, design session replication, session persistence, or an appropriate shared session store.

### Factors to evaluate when load balancing

- **`lbfactor`:** request distribution weight across workers.
- **`sticky_session`:** keeps requests for the same session on the same node.
- **Worker health:** failing workers can be taken out of rotation and periodically retried for recovery.
- **Timeouts/retries:** must match application processing durations and avoid recklessly retrying non-idempotent requests.
- **Session state:** clearly determine where session data lives and behavior during node failure.
- **Connection pool:** connections from web server to Tomcat must align with backend threads and processing capacity.

Do not set `lbfactor`, connection pools, or retries by guesswork. Measure real load, latency, concurrent requests, AJP connections, and processing durations before tuning.

## 9. packetSize and performance parameters

Normally, the default `packetSize` of 8192 bytes is sufficient. If requests must carry large certificate chains or metadata, packet limit errors can occur. When increasing packet size is necessary:

- `packetSize` on Tomcat's AJP Connector and `max_packet_size` in `mod_jk` must match;
- maximum allowed value is 65536 bytes;
- `mod_jk` requires values to be multiples of 1024;
- increase only when logs or traces prove the current limit is the cause.

Example if a 16384-byte packet is truly required:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_LONG_RANDOM_ASCII_SECRET"
    packetSize="16384" />
~~~

And in `workers.properties`:

~~~properties
worker.shopWorker.max_packet_size=16384
~~~

Do not increase `packetSize` merely to mask certificate or request-attribute misconfigurations. Larger sizes increase memory needed per connection.

### Threads and connection pools

An AJP Connector can use an internal thread pool or a shared Executor. If an Executor is configured, Connector thread attributes like `maxThreads` no longer govern the execution pool directly. Inspect the Executor config and observe JMX to see effective limits.

Apache's connection pool and Tomcat's thread pool must be sized coherently. If Apache opens more AJP connections than Tomcat can process, requests can wait, queues grow, or timeouts occur. If the pool is too small, Apache may wait for a free connection even when Tomcat still has headroom.

Monitor at a minimum:

- current and maximum AJP connections;
- busy/idle threads;
- request queues and wait times;
- latency between Apache and Tomcat;
- connection errors, resets, and timeouts;
- Tomcat CPU, heap, GC, and I/O;
- error logs from `mod_jk` or `mod_proxy_ajp`.

## 10. AJP security and lessons from Ghostcat

AJP must be treated as a high-trust internal channel. Tomcat can accept metadata supplied by the reverse proxy over AJP, including client address, TLS state, and request attributes. If an attacker can reach the AJP port directly, they can inject forged metadata that Tomcat expects only from a trusted web server.

### CVE-2020-1938 (Ghostcat)

In 2020, Apache Tomcat disclosed an AJP Request Injection vulnerability with potential Remote Code Execution known as Ghostcat, CVE-2020-1938. In affected configurations, an attacker able to reach the AJP Connector could read files inside a web application—including internal resources like `WEB-INF`/`META-INF`—or cause files within the application to be processed as JSPs. Code execution depended on deployment conditions, such as the ability to upload files into the web application.

Apache released fixes in Tomcat 9.0.31, with corresponding fixes across other branches. Security advisories noted a major risk factor was legacy AJP Connectors listening on all configured addresses and trusting incoming AJP requests. See [Apache Tomcat 9 security advisories](https://tomcat.apache.org/security-9.html).

Operational lessons:

1. Disable the AJP Connector if the application does not need AJP.
2. Upgrade Tomcat to the latest supported patched release in your branch.
3. Bind the Connector to loopback or a specific private interface.
4. Use a `secret` and keep it synchronized between Tomcat and workers.
5. Firewall the AJP port to allow only authorized web servers.
6. Never expose the AJP port to the Internet or untrusted user networks.
7. Keep `allowedRequestAttributesPattern` narrow.
8. Inspect access logs, network flows, and Connector logs for anomalous connections.

### A secret does not replace network isolation

A secret authenticates the worker, yet AJP remains a cleartext protocol. Anyone able to sniff traffic can observe the secret. Therefore:

- do not transmit AJP over public networks;
- if crossing subnets, restrict via firewalls/ACLs and use private networks or encrypted tunnels;
- use distinct secrets per environment; never share across development/staging/production;
- rotate secrets upon any suspicion of exposure;
- never put secrets into URLs, logs, tickets, or public docs.

Tomcat security documentation recommends using the AJP Connector only on trusted networks. On untrusted networks, a secret limits authorized clients but does not hide the secret from network observers. See [Tomcat 11 Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html).

## 11. Common configuration errors

| Symptom | Common cause | How to check |
|---|---|---|
| Tomcat fails to start AJP Connector | `secretRequired=true` without a non-empty `secret` | Inspect `server.xml` and startup logs |
| Apache reports 502/503 or backend unavailable | AJP port closed, wrong IP/port, firewall, or Tomcat down | Check listener and TCP connectivity from Apache |
| Requests return 403 | Mismatched secret or disallowed custom request attribute | Compare secrets on both ends; check logs and identify attributes |
| Requests return 404 | `JkMount`/`ProxyPass` path mismatch or wrong Context path | Compare public URL, backend path, and mappings |
| Redirect loops or wrong scheme in URLs | Tomcat misses HTTPS metadata or wrong `proxyName`/`proxyPort` | Check `is_ssl`, `scheme`, `secure`, and proxy support |
| Sessions bounce between nodes constantly | `jvmRoute` and worker route mismatch or sticky session disabled | Check `JSESSIONID` suffix, `jvmRoute`, and worker config |
| Sessions lost on node failure | Sticky sessions enabled without replication/persistence | Check Session Manager and failover design |
| Certificate chain or oversized packet errors | `packetSize` differs from `max_packet_size` or too small | Align `packetSize` on both ends when evidenced |
| Random connection resets | Firewall closes idle connections, mismatched timeouts, or stale pooled sockets | Compare `keepAliveTimeout`, `connection_pool_timeout`, and firewall idle timeout |
| Tomcat shows many threads waiting on AJP | Apache holds many connections or pool/thread sizing is misaligned | Monitor connection pools, `maxThreads`, and real load |

### Checking listener on Linux

~~~bash
ss -lntp | grep 8009
~~~

Output should confirm Tomcat listens only on the intended address, such as `127.0.0.1:8009` or a specific private IP. If you see `0.0.0.0:8009` or `[::]:8009`, verify that it is intentional and firewall-protected.

### Checking TCP connectivity from Apache

~~~bash
nc -vz 127.0.0.1 8009
~~~

This command only verifies TCP reachability. It does not confirm the AJP handshake, shared secret, or request mappings work. Do not use a browser or HTTP `curl` directly against the AJP port; AJP uses its own packet protocol.

On Windows PowerShell, test TCP reachability with:

~~~powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8009
~~~

Next, check Apache/`mod_jk` and Tomcat logs. For `mod_jk`, inspect `mod_jk` log level and worker status; for `mod_proxy_ajp`, inspect Apache's error log; for Tomcat, inspect Catalina logs and Connector status.

## 12. Safe AJP deployment procedure

Rollouts should proceed through verifiable steps:

1. Confirm AJP is genuinely required and choose `mod_proxy_ajp` or `mod_jk`.
2. Confirm Tomcat, Apache HTTP Server, and connector module versions are compatible.
3. Generate a random ASCII secret and distribute it securely to both ends.
4. Configure the AJP Connector with appropriate `address`, `port`, `secretRequired`, and `secret`.
5. Configure firewalls allowing only Apache sources to reach the AJP port.
6. Configure workers or `ProxyPass` matching the target context paths.
7. Confirm TLS terminates at the right point and Tomcat sees accurate `scheme`/`secure` state.
8. Validate Apache and Tomcat config syntax before restarting/reloading.
9. Start Tomcat, inspect AJP Connector status and logs.
10. Send requests via the public hostname and verify status codes, redirects, cookies, sessions, and logs.
11. Verify directly from an unauthorized network that the AJP port is unreachable.
12. Monitor connections, threads, latency, and error rates after deployment.

Do not skip testing from unauthorized networks. A secret-protected Connector bound publicly still widens the attack surface and leaks sensitive metadata on the wire.

## 13. When to use AJP vs. HTTP reverse proxy?

| Context | Option to evaluate |
|---|---|
| Apache HTTP Server and Tomcat on same host; system already uses AJP | Loopback AJP with secret may fit |
| Apache and Tomcat on two hosts in a private network | AJP over private network with firewall and secret; or HTTPS HTTP backend |
| Encryption needed on proxy-to-Tomcat hop | HTTP Connector with HTTPS or encrypted network tunnel |
| Multiple types of reverse proxies | HTTP reverse proxy is usually easier to integrate |
| Existing `mod_jk` needing sticky sessions/worker management | Continue with `mod_jk` if maintained and on supported versions |
| Simple single-backend proxy from Apache 2.4.42+ | `mod_proxy_ajp` can fit cleanly |
| No AJP-specific requirement | Prefer evaluating HTTP Connector first |

The final choice should rest on network protection capabilities, module versions, operational requirements, and observability. AJP does not automatically make applications faster in every scenario; benchmark against real workloads and architecture.

## 14. Operations checklist

- [ ] Clearly justified why AJP is needed instead of an HTTP reverse proxy.
- [ ] Tomcat and Apache/modules run supported versions.
- [ ] AJP Connector binds only to loopback or a defined private interface.
- [ ] Firewall allows only trusted web servers to access the AJP port.
- [ ] `secretRequired` and `secret` configured properly per Tomcat version.
- [ ] Shared secret matches between Tomcat and `mod_proxy_ajp`/`mod_jk`.
- [ ] Secret stored in secret management and absent from logs/public repositories.
- [ ] `allowedRequestAttributesPattern` permits only strictly needed attribute names.
- [ ] Public TLS configured on web server; Tomcat recognizes accurate `scheme` and `secure` state.
- [ ] `ProxyPass`/`JkMount` matches context paths and does not create an open proxy.
- [ ] `packetSize` and `max_packet_size` match if modified.
- [ ] `jvmRoute`, worker routes, and sticky sessions aligned if load-balancing.
- [ ] Session replication/persistence designed if sessions must survive failover.
- [ ] Apache, `mod_jk`, and Tomcat logs suffice to diagnose connection errors.
- [ ] Tested TCP reachability and end-to-end requests through the web server.
- [ ] Confirmed untrusted networks cannot reach the AJP port.

## Conclusion

The AJP Connector lets Apache HTTP Server forward requests to Tomcat over the AJP/1.3 protocol. Apache can handle TLS and static assets up front while Tomcat focuses on executing Servlets and Java applications. Two common integration methods exist: `mod_proxy_ajp` for compact reverse proxy setups and `mod_jk` for dedicated workers, mappings, and load balancing.

The most important aspect of operating AJP is enforcing the trust boundary. Bind to internal addresses, enforce firewalls, require a shared secret, keep request attributes tightly scoped, synchronize settings on both ends, and keep Tomcat patched against security advisories. If AJP is unnecessary or the backend hop requires encryption, an HTTP reverse proxy over TLS may be a better fit.

## References

- [Apache Tomcat 11.0 - AJP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html)
- [Apache Tomcat 11.0 - Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat Connectors - workers.properties Reference](https://tomcat.apache.org/connectors-doc/reference/workers.html)
- [Apache HTTP Server 2.4 - mod_proxy_ajp](https://httpd.apache.org/docs/2.4/mod/mod_proxy_ajp.html)
- [Apache Tomcat 9 Security Advisories - CVE-2020-1938](https://tomcat.apache.org/security-9.html)
