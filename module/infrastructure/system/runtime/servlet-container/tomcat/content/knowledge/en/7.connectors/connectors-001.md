# Choosing an HTTP Connector Based on Deployment Needs

The HTTP Connector is the entry point for HTTP/HTTPS connections in Apache Tomcat. Choosing a Connector affects how Tomcat accepts sockets, processes requests, uses threads, terminates TLS, and integrates with a reverse proxy. Selecting the right configuration helps the system handle expected load, keep the attack surface small, and remain easy to operate.

When making this choice, separate three decisions: **the protocol used by clients** (HTTP/1.1 or HTTP/2), **the Connector's I/O implementation** (NIO or NIO2), and **where TLS is terminated** (at Tomcat or at the reverse proxy). These aspects are related, but they are not the same concept.

## 1. Where does the HTTP Connector sit?

In Tomcat, the Connector accepts connections from a client or reverse proxy, reads protocol data, creates the request/response, and passes the request into Catalina for routing to the Engine, Host, Context, and Servlet.

A Service can have multiple Connectors attached to the same Engine. For example, one Connector can accept HTTPS directly from users while another accepts internal HTTP from a reverse proxy. Both can still serve applications inside the same Engine.

General flow:

```text
Browser / API client
        |
        | HTTP or HTTPS
        v
   HTTP Connector
        |
        v
      Engine
        |
        v
       Host
        |
        v
      Context
        |
        v
      Servlet
        |
        v
   HTTP response
```

The Connector is neither a Servlet nor an application thread pool. It manages network communication, HTTP parsing, and coordination with the container's execution mechanism.

## 2. Distinguishing HTTP protocol from I/O implementation

There are two separate questions when choosing a Connector:

- Which HTTP protocol do clients use to communicate?
- Which implementation does Tomcat use to accept and handle connections?

| Option | Which layer? | Meaning |
|---|---|---|
| HTTP/1.1 | Application protocol | Request/response following the HTTP/1.1 model |
| HTTP/2 | Application protocol | Multiple streams can coexist over a single connection |
| NIO | Connector implementation | Uses Java NIO to handle sockets |
| NIO2 | Connector implementation | Uses Java NIO2 (Asynchronous I/O API) |
| APR/native in older versions | Connector implementation | Native/APR-based Connector; availability depends on Tomcat version |

NIO is not HTTP/2. An HTTP Connector using NIO still serves HTTP/1.1 and can be configured to support HTTP/2 if the Tomcat version and configuration meet the requirements. Similarly, choosing NIO2 does not automatically enable HTTP/2.

For modern Tomcat releases, Java NIO is usually the sensible default for most deployments. NIO2 is an option to evaluate when there is a technical reason and benchmark results proving a benefit. Do not assume NIO2 is always faster than NIO across every workload.

Class names and supported implementations vary across Tomcat branches. Older releases had a dedicated APR/native Connector; in newer releases, the Connector model and the way Tomcat Native/OpenSSL integrates have changed. Tomcat Native can still provide OpenSSL-based TLS capabilities for NIO/NIO2 without meaning the application is running an APR Connector. Check the documentation for your exact version instead of copying a protocol class from an old server.

## 3. Quick selection table

| Deployment need | Usually suitable option | Reason |
|---|---|---|
| Standard Java web application, medium or high load | HTTP/1.1 with NIO | Common, stable, simple to configure and operate |
| HTTP/2 needed for browsers or API clients | NIO/NIO2 HTTP Connector with HTTP/2 configuration | Leverages multiplexing over a single connection |
| Tomcat behind Nginx, Apache HTTP Server, or a load balancer | Internal HTTP/1.1, restricted interface and firewall | The proxy handles TLS, routing, and edge policies |
| Evaluating NIO2 | Run comparative benchmarks on realistic workloads | Choose only if there is a measurable gain without excessive complexity |
| Legacy system running APR Connector | Check the upgrade path for the Tomcat version | Avoid relying on implementations removed in newer releases |
| Legacy proxy requiring AJP | Use AJP only with a clear compatibility reason | AJP is a separate protocol, not an HTTP Connector |

This table is a starting point. The final decision should account for Tomcat version, JDK, TLS, network topology, actual load, and the team's operational capability.

## 4. HTTP/1.1 with NIO: the baseline choice

For applications without special requirements, HTTP/1.1 using NIO is an easy configuration to start with. You can explicitly declare the implementation for consistent behavior across environments:

```xml
<Connector
    port="8080"
    address="127.0.0.1"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxConnections="8000"
    maxThreads="200"
    acceptCount="100" />
```

These numbers are illustrative only, not an optimal configuration for every system. Adjust them based on CPU, memory, request processing time, database pool, connection count, and operating system limits.

If Tomcat accepts connections directly from another host, do not use `127.0.0.1`; bind to the required network address and restrict access sources with a firewall. If the reverse proxy runs on the same host, loopback can be appropriate. If the proxy is on a separate host, use a private interface and allow only the proxy's IP to connect.

You can use the shorthand form:

```xml
<Connector port="8080" protocol="HTTP/1.1" />
```

The shorthand lets Tomcat pick the default implementation for the release and environment. Specifying the full class name is useful when you want to pin the implementation explicitly, provided that class exists in the installed version.

## 5. When to consider NIO2?

NIO2 uses Java's Asynchronous I/O API. You can test NIO2 if the system has many concurrent connections, an I/O-wait-heavy workload, or a requirement to evaluate a different I/O model.

Example declaration:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11Nio2Protocol"
    connectionTimeout="20000"
    maxConnections="8000"
    maxThreads="200"
    acceptCount="100" />
```

NIO2 does not automatically turn synchronous servlets into asynchronous ones. If a servlet makes blocking JDBC calls, waits on a blocking HTTP client, or holds locks for a long time, the request-processing thread can still remain occupied. NIO2's effectiveness depends on how the workload uses I/O, the JDK, OS, Tomcat version, and application libraries.

Before switching from NIO to NIO2:

1. Keep the application version, JDK, load profile, and test environment identical.
2. Run the same scenario with NIO and NIO2.
3. Measure throughput, p50/p95/p99 latency, CPU, heap, thread count, errors, and timeouts.
4. Test steady load, traffic spikes, and a sufficiently long soak duration.
5. Test TLS, keep-alive, large uploads, and long-running requests.
6. Switch only when there is a clear benefit and no new operational issues appear.

Do not pick an implementation just because its name contains the word "asynchronous". Choose based on measured data.

## 6. Enabling HTTP/2 when clients need multiplexing

HTTP/2 allows multiple request/response streams to share a single TCP connection. This mechanism reduces the need to open many parallel connections and can improve transfer efficiency for pages with many assets or APIs making many requests.

HTTP/2 is a protocol feature, not a separate Connector type. In Tomcat, you can add `Http2Protocol` to an HTTP Connector:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />

    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="conf/server-keystore.p12"
            certificateKeystoreType="PKCS12"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

This is an illustrative HTTPS configuration. The keystore file must exist at the configured path, and the Tomcat account needs read permission. The keystore password must be managed via an environment-appropriate secret mechanism; do not write real passwords into repositories or shared documentation.

With modern browsers, HTTP/2 is usually negotiated via TLS ALPN. Verify that your JDK or TLS provider supports ALPN as required by your Tomcat version. If TLS terminates at a reverse proxy, clients can use HTTP/2 to the proxy while the proxy uses HTTP/1.1 to Tomcat. This is a common model and does not require the backend to use HTTP/2 as well.

To verify HTTP/2 capability, use a `curl` build with HTTP/2 support:

```bash
curl -V
curl --http2 -I https://app.example.com/
```

The `Features` line in `curl -V` should list HTTP2. Then check the negotiated protocol using an appropriate tool or inspect the handshake:

```bash
openssl s_client \
  -connect app.example.com:8443 \
  -servername app.example.com \
  -alpn h2,http/1.1
```

An ALPN result of `h2` indicates that both sides negotiated HTTP/2. If the result is `http/1.1`, check the TLS provider, ALPN, proxy, and `UpgradeProtocol` configuration.

HTTP/2 does not make every application faster in all situations. For an API with few requests, large payloads, or a database-bottlenecked backend, the benefit may be small. Measure on both client and server sides before deciding.

## 7. Terminating TLS at Tomcat or the reverse proxy?

This is a more important architectural decision than choosing between NIO and NIO2.

### Terminating TLS at Tomcat

Clients connect over HTTPS directly to the Connector. Tomcat manages certificates, private keys, TLS protocols, and SNI configuration. This model fits when Tomcat is allowed to accept public connections or the system has few proxy layers.

The advantage is a simpler path where Tomcat sees the original TLS connection. In return, you must manage certificates, key rotation, ciphers, and TLS updates on every instance.

### Terminating TLS at the reverse proxy

Clients connect over HTTPS to the proxy. The proxy handles TLS and forwards requests to Tomcat's internal HTTP Connector.

Example:

```text
Browser -- HTTPS --> Reverse proxy -- Internal HTTP --> Tomcat
                         |
                         +-- TLS certificate
                         +-- Domain routing
                         +-- Rate limit / WAF
```

The backend Connector can bind to loopback if the proxy runs on the same host:

```xml
<Connector
    port="8080"
    address="127.0.0.1"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

If the proxy is on a different host, bind to a private IP and use a firewall to allow access only from the proxy. Do not leave the backend HTTP connector publicly exposed when the architecture requires accepting traffic only from the proxy.

When TLS terminates at the proxy, Tomcat needs the original scheme and client IP reliably if the application uses redirects, Secure cookies, auditing, or IP logging. You can configure `RemoteIpValve` and appropriate proxy headers. Only trust headers rewritten by a trusted proxy; do not trust values sent directly by clients.

Do not set `scheme="https"` or `secure="true"` mechanically if multiple access paths exist. Keep Connector, `RemoteIpValve`, proxy configuration, and application cookie policy aligned.

## 8. Important parameters when sizing a Connector

Common attributes address different limits:

| Attribute | Effect | What to check when tuning |
|---|---|---|
| `maxConnections` | Limits the number of concurrent connections managed by the endpoint | Sockets, file descriptors, memory, and OS limits |
| `maxThreads` | Limits request-processing threads when the Connector uses an internal pool | Processing time, blocking I/O, CPU, and database pool |
| `acceptCount` | Queue for incoming connections when the endpoint cannot accept more immediately | Traffic bursts, proxy/client timeouts, and OS backlog |
| `connectionTimeout` | Time to wait for request data after a connection is accepted | Slow clients, network conditions, and timeout strategy |
| `keepAliveTimeout` | Time to wait for the next request on a keep-alive connection | Connection reuse rate and idle sockets |
| `maxKeepAliveRequests` | Maximum number of requests on a keep-alive connection | Client behavior and load balancing |
| `maxHttpHeaderSize` | Limits the size of HTTP header data | Cookies, proxy headers, and risk of abnormal requests |

Points to remember:

- `maxConnections` is not requests per second. A single keep-alive connection can carry many requests.
- `maxThreads` is not the number of open connections allowed. With NIO, many sockets can wait for data without each socket occupying a thread.
- If the Connector uses a shared Executor, size the thread pool on that Executor; the Connector's `maxThreads` may not govern the actual thread limit.
- `acceptCount` does not increase processing capacity. A longer queue only absorbs short bursts; if sustained load exceeds processing capacity, latency and timeouts will rise.
- Increasing `maxThreads` can intensify contention on the database pool. Downstream limits must be factored in alongside the Connector.

Size based on the total number of Tomcat instances. If each instance has a maximum database pool of 40 connections and there are 5 instances, the theoretical ceiling from this application can reach 200 connections, excluding other clients. Likewise, total threads and sockets across multiple instances must fit within the server's CPU, RAM, and file descriptor limits.

## 9. Considering AJP and proxy protocols

AJP (*Apache JServ Protocol*) is a binary protocol commonly used between Apache HTTP Server and Tomcat. AJP is not an HTTP Connector and should not be enabled simply because the server uses Apache HTTP Server.

If the reverse proxy supports an HTTP backend, an HTTP Connector is usually simpler and easier to inspect. Only consider AJP when there is a clear compatibility requirement, such as an existing module or architecture that depends on AJP.

If AJP must be used:

- Restrict the bind address to loopback or a private interface.
- Use the mandatory secret required by your Tomcat version.
- Configure the firewall to allow only authorized proxies to connect.
- Never expose AJP directly to the Internet.
- Monitor logs and upgrade Tomcat according to security advisories.
- Verify the secret configuration and supported attributes in the current version.

Do not confuse `mod_proxy_http` with `mod_jk` or `mod_proxy_ajp`; each integration method uses a different backend protocol and way of forwarding proxy metadata.

## 10. Security and limiting the attack surface

Before moving a Connector to production, review:

- Bind only to necessary interfaces; do not leave internal ports listening on all interfaces without a reason.
- Use firewalls or security groups to restrict access sources.
- Enable TLS at the right layer and verify certificates, SNI, and trust chains.
- Disable unused Connectors, especially AJP.
- Do not expose management ports, JMX, or the shutdown port to untrusted networks.
- Limit header, body, and parameter sizes according to application needs to reduce resource exhaustion risks.
- Align timeouts across client, proxy, Connector, and dependent services.
- Do not log secrets in access logs or header logs.
- Ensure the proxy strips or overwrites forwarded headers sent directly by clients.

Even behind a reverse proxy, network-layer firewalls and bind configuration remain necessary. Relying on "the application does not publish the URL" does not establish a security boundary.

## 11. Testing and selecting a Connector with metrics

There is no single `maxThreads` or `maxConnections` value optimal for every application. Before changing a Connector, characterize the workload:

- Are requests short or long?
- What is the database read/write ratio?
- Do requests upload/download large files?
- Are there many idle keep-alive connections?
- Do TLS handshakes account for a significant share?
- Is there a reverse proxy, and how many network hops?
- What are the normal, peak, and expected burst load levels?

When benchmarking NIO vs. NIO2 or comparing HTTP/1.1 vs. HTTP/2, hold other factors constant and measure:

| Metric | What to observe |
|---|---|
| Throughput | Completed requests per second |
| Latency p50/p95/p99 | Typical and tail latency |
| Error rate | HTTP 4xx/5xx, resets, timeouts, and TLS errors |
| Active threads | Threads actively processing requests |
| Connection count | Open connections and new connection rate |
| Queue | Queue length and rejected tasks |
| CPU/heap/GC | Resource utilization and pauses |
| Database pool | Active/idle connections and wait time |
| Network | Bandwidth, retransmissions, and socket errors |

Run steady load, step-up load, burst, and soak tests. Only compare runs when request mix, data, client count, TLS, caching, and downstream limits are equivalent. If the database is already saturated, a Connector benchmark may merely measure database wait time rather than Connector I/O performance.

## 12. Quick checks after configuration

After modifying a Connector, verify the configuration and live state.

Confirm the listening port:

Linux:

```bash
ss -ltnp
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Test HTTP/1.1:

```bash
curl --http1.1 -i http://127.0.0.1:8080/health
```

Test HTTPS:

```bash
curl --fail --show-error https://app.example.com/health
```

Test HTTP/2 if supported by the client:

```bash
curl --http2 -I https://app.example.com/
```

Then cross-check Tomcat logs, access logs, thread pool, and connection count. A single `curl` command returning a success status only confirms a basic request; also test authenticated requests, uploads, redirects, cookies, sessions, and critical application dependencies.

## 13. Troubleshooting common issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Tomcat fails to start Connector | Port already in use, protocol class does not exist, invalid XML | Startup logs, port listeners, version, and protocol class |
| Client cannot connect | Bound to wrong interface, firewall, or proxy pointing to wrong port | `address`, `port`, routing, and firewall |
| HTTPS reports wrong certificate | Mismatched SNI/SSLHostConfig, wrong keystore, or expired cert | TLS config, SAN, chain, and OpenSSL |
| HTTP/2 not negotiated | ALPN unavailable, proxy only uses HTTP/1.1, or unsupported client | JDK/TLS provider, `UpgradeProtocol`, proxy, and curl features |
| Many requests time out | Saturated thread pool, slow downstream, or overly long queue | Active threads, queue, database pool, and latency |
| High connection count but low CPU | Many idle keep-alive sockets or clients holding connections open | Connection count, `keepAliveTimeout`, and proxy behavior |
| Increasing `maxThreads` worsens latency | Database or dependent service is overloaded | Database pool, wait time, and concurrent request count |
| App receives wrong scheme or client IP | Proxy headers and `RemoteIpValve` misconfigured | Proxy trusted list, forwarded headers, and Connector |

When errors occur, determine whether the issue lies in network connectivity, TLS handshake, HTTP protocol, execution queue, or application processing. Do not raise thread or connection limits before knowing which limit is actually being hit.

## 14. Decision workflow

You can select an HTTP Connector in sequence:

1. Determine whether Tomcat receives traffic directly or through a reverse proxy.
2. Choose where TLS terminates and determine how scheme/client IP are passed.
3. Determine whether clients need HTTP/1.1 or gain a clear benefit from HTTP/2.
4. Start with NIO for most deployments; test NIO2 only with a technical hypothesis and benchmarks.
5. Choose port, bind address, and firewall rules according to the network topology.
6. Size `maxConnections`, thread pool, `acceptCount`, and timeouts according to load and downstream limits.
7. Disable unused connectors/protocols; use AJP only when there is a specific compatibility requirement.
8. Run `configtest`, staging tests, benchmarks, and smoke tests.
9. Monitor latency, error rate, threads, connections, and database pool after deployment.
10. Document the approved configuration and keep a rollback plan.

For most Java web applications, HTTP/1.1 over NIO is a sound starting point. HTTP/2 should be enabled when clients and workloads can benefit from multiplexing; NIO2 should be chosen based on empirical measurements. A good Connector is one that fits the system's network architecture, resource limits, and real-world operational practices.

# Choosing an HTTP Connector Based on Deployment Needs

The HTTP Connector is the entry point for HTTP/HTTPS connections in Apache Tomcat. When choosing a Connector, you need to determine the protocol and protocol handler, where TLS terminates, how Tomcat receives traffic from a reverse proxy, the number of concurrent connections, and the request-processing thread budget. A suitable configuration must meet the application's actual network and load requirements while remaining observable and tunable in production operations.

A single Tomcat `Service` can have multiple Connectors feeding requests into one `Engine`. For example, an internal HTTP Connector can serve traffic from a reverse proxy while another HTTPS Connector serves a direct endpoint. A Connector does not represent an individual application: Hosts and Contexts are selected at downstream layers based on hostname and URL.

## 1. Where does the HTTP Connector sit in Tomcat?

The Connector belongs to a `Service` and is responsible for listening on an address and port, handling the transport protocol, accepting requests, and passing them into the Service's Engine. In `server.xml`, Connectors typically reside inside the `<Service>` element at the same level as `<Engine>`.

```mermaid
flowchart LR
    CLIENT[Client / Reverse Proxy] --> CONNECTOR[HTTP Connector]
    CONNECTOR --> SERVICE[Service]
    SERVICE --> ENGINE[Engine]
    ENGINE --> HOST[Host]
    HOST --> CONTEXT[Context]
    CONTEXT --> SERVLET[Servlet]
```

Key Connector configuration decisions include:

- Protocol handler: how I/O and HTTP are handled, such as Java NIO or NIO2.
- `address` and `port`: listening network address and port.
- TLS: whether the Connector accepts HTTPS directly or only HTTP from a trusted proxy.
- Connection management: connection limits, keep-alive, and wait timeouts.
- Request processing: thread pool or Executor, accept queue, and related limits.

## 2. Choosing a protocol handler: NIO, NIO2, and version-specific options

The `protocol` attribute determines which protocol handler the Connector uses. You can use the `HTTP/1.1` alias or specify a concrete class. For modern Java deployments, the two commonly considered options are NIO and NIO2.

| Protocol handler | High-level operation | When to consider |
|---|---|---|
| `Http11NioProtocol` | Uses Java NIO and selectors to manage many connections | General-purpose choice, common for most Tomcat deployments |
| `Http11Nio2Protocol` | Uses Java NIO.2 with the asynchronous channel API | When the environment and workload fit, and you can benchmark against NIO |
| `Http11AprProtocol` | Native connector based on APR/Tomcat Native in supported versions | Only when a specific Tomcat version still supports it, native libraries are compatible, and measurements prove a benefit |

Explicit NIO declaration example:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000" />
```

NIO2 example:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11Nio2Protocol"
           connectionTimeout="20000" />
```

When setting `protocol="HTTP/1.1"`, Tomcat selects the default implementation based on version, configuration, and available native components. If you need consistent behavior across environments, you can specify the protocol handler class explicitly after checking the documentation for your exact version.

NIO2 is not inherently faster than NIO. Performance also depends on the OS, JDK, connection count, keep-alive ratio, TLS, payload size, application logic, and dependencies. Keep NIO as the baseline, then benchmark NIO2 in a production-like environment if there is a reason to optimize.

APR/native is a version-dependent topic. Older Tomcat releases may support the APR Connector; support status and deprecation timelines change by major release. Do not choose APR just because an old guide recommends it. Check the Connector documentation for the deployed version and evaluate whether Tomcat Native/OpenSSL is actually needed for your workload.

## 3. HTTP/1.1, HTTPS, and HTTP/2 are separate decisions

The NIO/NIO2 protocol handler describes how the Connector handles I/O. HTTP/1.1 and HTTP/2 describe the application protocol. TLS describes the transport security layer. These three aspects are related but not identical.

- An `HTTP/1.1` Connector can use NIO or NIO2.
- HTTPS is HTTP over TLS; the Connector must be configured with SSL/TLS if Tomcat terminates TLS directly.
- HTTP/2 requires corresponding HTTP/2 support configuration, usually via `Http2Protocol` and ALPN when running HTTP/2 over TLS.

Do not assume that switching the protocol handler to NIO2 enables HTTP/2. Also do not treat `redirectPort` as an HTTPS Connector: `redirectPort` only specifies the target port for certain security redirect mechanisms; it does not open a TLS port.

## 4. Choosing where to terminate TLS

There are two common deployment models.

### 4.1. Tomcat receives HTTPS directly

Clients establish TLS directly with the Connector. Tomcat is responsible for loading certificates, performing the TLS handshake, and passing decrypted requests into the Engine.

Condensed configuration example:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig>
        <Certificate certificateKeystoreFile="/etc/tomcat/tls/server.p12"
                     certificateKeystoreType="PKCS12"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
```

This is a structural example. Provide the keystore password via a secret mechanism appropriate for your Tomcat version, restrict read permissions on the private key, configure the certificate chain and protocol/cipher policy, and verify certificate renewal. Never commit real keystores or passwords to source control.

This model fits when Tomcat is permitted to terminate TLS directly, such as in a controlled internal network or a setup without a TLS-terminating reverse proxy. Ensure firewall rules, certificate lifecycle, and TLS policies are managed consistently.

### 4.2. TLS terminates at a reverse proxy or ingress

Clients connect via HTTPS to the proxy; the proxy decrypts TLS and forwards HTTP or HTTPS to Tomcat. In this model, the Connector behind the proxy can listen only on an internal address or loopback.

```text
Browser --HTTPS--> Reverse Proxy / Ingress --Internal HTTP--> Tomcat Connector
```

Example Connector bound only to loopback:

```xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000" />
```

If the proxy and Tomcat run in two separate containers or hosts, `127.0.0.1` may not be appropriate; bind to a private interface or network address with firewall rules restricting access sources.

Tomcat needs to know that the original request used HTTPS and the real client IP when the application generates redirects, absolute URLs, or logs. You can use `RemoteIpValve` to process forwarded headers from trusted proxies, or configure `proxyName`, `proxyPort`, `scheme`, and `secure` for simple fixed-proxy setups.

Illustrative `RemoteIpValve` example:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10\.20\.0\.10|10\.20\.0\.11"
           remoteIpHeader="X-Forwarded-For"
           protocolHeader="X-Forwarded-Proto" />

    <Host name="localhost" appBase="webapps" />
</Engine>
```

The addresses in `internalProxies` are examples only. Limit this strictly to trusted proxies; if Tomcat accepts `X-Forwarded-For` or `X-Forwarded-Proto` from arbitrary clients, clients can spoof their IP or original protocol. Do not allow the internal Connector port to be reachable directly from untrusted networks.

## 5. Baseline configuration for an HTTP Connector

A basic HTTP/1.1 NIO Connector can start as follows:

```xml
<Connector address="0.0.0.0"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           connectionTimeout="20000"
           keepAliveTimeout="15000"
           maxKeepAliveRequests="100"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100" />
```

The numbers above are illustrative values to explain parameters, not a production baseline. Tune them according to Tomcat version, OS limits, CPU, RAM, connection count, processing time, and traffic characteristics.

### 5.1. `address` and `port`

`port` is the port the Connector listens on. `address` restricts the interface address the Connector binds to. If omitted, bind behavior depends on the Connector's default and the OS; verify the actual socket using network tools.

When Tomcat sits behind a reverse proxy on the same host, binding to loopback reduces network exposure. When the proxy is on another host or in a private network, bind to the proper interface and restrict access with firewalls/security groups.

### 5.2. `connectionTimeout`

`connectionTimeout` specifies how long the Connector waits after accepting a connection for the client to send request data as handled by Tomcat. Too long a value can tie up resources for slow clients; too short can cause errors for clients or high-latency networks.

This is not an overall timeout for the entire business operation. Database queries, HTTP client calls, or servlet execution need separate timeouts at the application/dependency layer.

### 5.3. `keepAliveTimeout` and `maxKeepAliveRequests`

HTTP keep-alive allows one TCP connection to serve multiple consecutive requests. `keepAliveTimeout` limits how long Tomcat waits for the next request on a persistent connection; `maxKeepAliveRequests` limits the number of requests served on one connection before closing it.

Keeping connections open longer reduces TCP/TLS handshake overhead, but also occupies sockets and connection slots. Lowering the timeout excessively can increase new connection rates. Consider browser, reverse proxy, and API client behavior before adjusting.

## 6. Distinguishing `maxThreads`, `maxConnections`, and `acceptCount`

These three parameters control three different limits and are not interchangeable.

| Parameter | What does it limit? | When the limit is reached |
|---|---|---|
| `maxThreads` | Concurrent request-processing threads when the Connector uses an internal executor | New requests may wait for a free thread; latency increases |
| `maxConnections` | Concurrent connections the Connector can manage | New connections are throttled; some may wait in backlog or be refused depending on platform |
| `acceptCount` | Queue length of pending connections when the connection limit is reached | New connections are queued in the socket backlog per OS capacity; if the backlog fills, they may be refused |

`acceptCount` is neither an application request queue nor the number of processing threads. Increasing `acceptCount` does not make the application process faster; it may merely hold more waiting connections and increase latency.

`maxConnections` and `maxThreads` also do not have a one-to-one relationship. A keep-alive connection can exist without an active request running. With Servlet async, a request may be awaiting a result while its initial processing thread has already been returned to the pool; the connection can still count toward the connection limit.

If a shared Executor is configured, for example:

```xml
<Executor name="tomcatThreadPool"
          namePrefix="catalina-exec-"
          maxThreads="200"
          minSpareThreads="25" />

<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           executor="tomcatThreadPool"
           maxConnections="8192"
           acceptCount="100" />
```

The Connector uses the declared Executor; the Executor's thread settings govern the pool. Do not adjust `maxThreads` on the Connector and assume it will cap a shared Executor. Check the Tomcat version's documentation to see which attributes apply or are ignored in a given setup.

## 7. Choosing a Connector for common deployment patterns

| Deployment need | Usually suitable configuration | Rationale and what to verify |
|---|---|---|
| Standard Java web application | HTTP/1.1 with NIO | General-purpose choice, easy to operate and widely observable |
| Many keep-alive connections and high I/O load | NIO, then benchmark NIO2 if needed | Compare connection capacity, CPU, latency, and memory on real workloads |
| Tomcat receives traffic only from an internal reverse proxy | HTTP Connector bound to private interface, firewall-restricted | Proxy handles TLS and edge policy; configure trusted forwarded headers |
| Tomcat serves HTTPS directly | HTTPS Connector with `SSLHostConfig` | Tomcat manages certificates, TLS policy, and renewal |
| HTTP/2 needed | HTTP Connector with compatible HTTP/2/ALPN configuration | NIO/NIO2 protocol handlers alone do not automatically enable HTTP/2 |
| System running legacy APR connector | Evaluate upgrade and support per Tomcat release | Do not keep legacy connectors without a clear compatibility reason |

Do not choose NIO2 just for the word "asynchronous" or APR based on a benchmark from a different environment. For database-bound or CPU-bound workloads, changing the protocol handler may not improve throughput.

## 8. One Connector or multiple Connectors?

A Service can have multiple Connectors to serve multiple endpoints. For example:

```xml
<Service name="Catalina">
    <Connector address="127.0.0.1"
               port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <SSLHostConfig>
            <Certificate certificateKeystoreFile="/etc/tomcat/tls/server.p12"
                         certificateKeystoreType="PKCS12" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

This snippet illustrates one internal HTTP endpoint and one HTTPS endpoint; when applying it, determine whether both are genuinely needed and configure appropriate bind addresses and firewalls. Both Connectors belong to the same Service and therefore share the Engine and its Hosts/Contexts.

Cases where multiple Connectors make sense:

- Internal HTTP and direct HTTPS require different network policies.
- Two endpoints need to bind to different interfaces or ports.
- A dedicated connector is needed for special traffic, such as a specific client group or a separate TLS policy.

Do not create a separate Connector per application merely to distinguish URLs. Hosts and Contexts already handle routing by hostname and context path. Too many Connectors increase the number of endpoints, configurations, and resource limits to manage.

## 9. Resource limits and protecting the Connector

The Connector is a critical edge boundary. Configure reasonable limits to prevent one client or an abnormal traffic spike from exhausting resources.

Aspects to review:

- **Connection limit:** set `maxConnections` according to file descriptors, sockets, heap, and OS limits.
- **Thread pool:** set `maxThreads` based on CPU, I/O wait time, and dependency pools; too many threads increase context switching and stack memory.
- **Accept backlog:** set `acceptCount` according to burst tolerance and target latency; a large backlog does not solve sustained overload.
- **Request size:** review header, parameter, POST, and multipart limits by application type to prevent abnormal requests from consuming excessive memory or CPU.
- **Timeout:** bound request read time, keep-alive, and dependency timeouts; prevent Slowloris-style clients from holding resources indefinitely.
- **Network exposure:** bind only to required interfaces and use firewalls/security groups to restrict access sources.
- **TLS policy:** enable only protocols/ciphers matching security policy and required client compatibility.

Attribute names and defaults can change across versions. In particular, some request or header limit attributes have specific effects on HTTP and multipart parsing; read the release-specific documentation before raising limits significantly.

## 10. Measuring and tuning by workload

There is no universal optimal Connector parameter set. Start from a stable baseline, measure, and adjust one parameter group at a time.

Useful metrics:

| Metric | Question to answer |
|---|---|
| Current connections | How many connections are open and how are they trending? |
| Busy threads / current thread count | Is the thread pool frequently hitting its limit? |
| Request count and processing time | How do throughput and latency change with load? |
| Error count / 4xx / 5xx | Does raising limits increase errors or timeouts? |
| Keep-alive connections | Are many idle sockets holding resources? |
| CPU, heap, GC, native memory | Which limit is the Connector or JVM hitting? |
| Database/HTTP connection pool | Are threads waiting on dependencies instead of processing requests? |

Tomcat can expose Connector and ThreadPool data via JMX. MBean names depend on Connector name, protocol handler, and version; inspect the actual MBeans instead of hardcoding a generic name. You can combine JMX with reverse proxy, JVM, and application metrics.

A controlled tuning process:

1. Record a baseline: throughput, p50/p95/p99 latency, error rate, CPU, heap, threads, and connection count.
2. Generate representative load: short requests, DB-waiting requests, large payloads, keep-alive, and concurrent connections.
3. Identify the bottleneck before changing parameters.
4. Change one parameter group, such as thread pool or connection limit.
5. Re-run the same workload, comparing latency and error rate—not just throughput.
6. Keep the configuration only when results remain stable under both normal and burst load.

If you increase `maxThreads` while the database pool remains small, many threads may simply wait for database connections and worsen latency. If you increase `maxConnections` without sufficient heap/native memory, a large socket count can strain the system. Tuning must consider the entire request chain.

## 11. Common mistakes when choosing or configuring a Connector

| Symptom | Possible cause | What to check |
|---|---|---|
| Cannot bind port | Port is already used by another process or wrong `address` | Check sockets, PID, `address`, and Connector logs |
| HTTPS handshake fails | Wrong keystore/certificate, incompatible TLS policy, or missing `SSLHostConfig` | Check certificate chain, key, protocols, ciphers, and TLS logs |
| App generates HTTP redirects even though clients use HTTPS | Tomcat does not recognize the original scheme behind reverse proxy | Check `RemoteIpValve`, forwarded headers, and proxy trust |
| Requests time out under higher load | Thread pool, dependency pool, or timeouts are misaligned | Compare busy threads, database pool, processing time, and error logs |
| Many queued connections but throughput does not rise | Large `acceptCount` masks overload; workers or dependencies are saturated | Check queue time, threads, CPU, and dependency pools |
| NIO2 does not improve performance | Workload is bottlenecked by application/database or other overhead | Benchmark under identical load and measure end-to-end bottlenecks |
| New requests rejected when many idle keep-alive connections exist | `maxConnections` is occupied by open connections | Check `keepAliveTimeout`, connection reuse, and proxy pooling |
| A Connector receives unexpected direct traffic | Overly broad bind address or firewall | Restrict interface, security group, and network policy |

When investigating, read startup logs to confirm the actual protocol handler created. Then check listening ports, TLS state, Connector metrics, and access logs. Do not rely solely on XML config; runtime values can be affected by property substitution, shared Executors, or automation-generated configurations.

## 12. Production checklist for choosing an HTTP Connector

- Identify Tomcat and Java versions, then check supported protocol handlers.
- Choose NIO as the general baseline; switch to NIO2/native only when benchmarks and release documentation support it.
- Decide whether TLS terminates at Tomcat or a reverse proxy.
- Restrict `address` and network access to match the architecture.
- Choose `maxConnections`, `maxThreads`, and `acceptCount` based on load and resource budgets.
- Set `connectionTimeout`, `keepAliveTimeout`, and request limits appropriate for clients/proxies.
- If using an Executor, configure the thread pool on the Executor and verify the Connector references the right name.
- If HTTP/2 is needed, configure `UpgradeProtocol`/ALPN per version; do not confuse it with choosing NIO/NIO2.
- Enable JMX/metrics securely to monitor connections, threads, request times, and errors.
- Test TLS, proxy headers, keep-alive, burst load, and long requests before rollout.
- Document the baseline and configuration changes so you can roll back if latency or error rate degrades.

## 13. Self-check questions

1. How many Connectors can a Service have, and how do those Connectors relate to the Engine?
2. What is the core difference between `Http11NioProtocol` and `Http11Nio2Protocol`? Why can't you assume NIO2 is always faster?
3. Why does `protocol="HTTP/1.1"` not mean the Connector has enabled HTTP/2?
4. When TLS terminates at a reverse proxy, what information does Tomcat need to recognize the original scheme and client IP?
5. Distinguish `maxThreads`, `maxConnections`, and `acceptCount` using an overload scenario.
6. When a Connector uses a shared Executor, where should the thread pool be configured?
7. Why does increasing `acceptCount` not solve a database bottleneck?
8. An HTTPS request returns an HTTP redirect. List the proxy/Connector components you should inspect.

## 14. Conclusion

Choosing an HTTP Connector starts with the Tomcat version, protocol handler, TLS termination point, and how traffic enters the instance. NIO is the general baseline; NIO2 or native should only be chosen after verifying support and benchmarking on real workloads. When tuning, distinguish connection limits, worker threads, and backlog, while also considering reverse proxies, keep-alive, timeouts, TLS, and dependency pools. A good Connector fits the network architecture, resource limits, and latency goals of the application, with metrics for observability and a testing process for safe adjustments.
