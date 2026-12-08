# HTTP/2, ALPN, and Protocol Upgrade Choices

HTTP/2 is a version of HTTP that improves how data is transferred between client and server. The protocol uses binary framing, multiplexes multiple requests/responses over a single connection, and compresses headers with HPACK. With HTTPS, client and server usually negotiate HTTP/2 during the TLS handshake via ALPN (Application-Layer Protocol Negotiation). In Apache Tomcat, HTTP/2 is configured on an HTTP Connector using an `UpgradeProtocol`; Servlet applications continue receiving requests through the familiar API without handling HTTP/2 frames directly.

Protocol upgrades must be evaluated at both ends of a connection. A browser may speak HTTP/2 to a reverse proxy while the proxy still forwards HTTP/1.1 to Tomcat. If TLS terminates at Tomcat, ALPN and HTTP/2 configuration must work on Tomcat's Connector. Understanding these two cases helps verify the right hop, avoiding the mistake of assuming enabling HTTP/2 at one layer means the entire path uses HTTP/2.

This article belongs to the Connector chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. It connects Connector configuration with TLS, proxies, performance, logging, and production troubleshooting.

## 1. HTTP/1.1 and the problems HTTP/2 solves

HTTP/1.1 is a text-based protocol. A connection can be reused via keep-alive, yet traditional request/response serialization and browser connection management often cause clients to open multiple parallel connections to the same origin. With many small assets, establishing and managing multiple connections adds TCP, TLS, and repeated header overhead.

HTTP/2 changes how messages are framed and multiplexed:

- **Binary framing:** data is split into structured binary frames rather than plain HTTP/1.1 text lines.
- **Multiplexing:** multiple independent streams can share a single TCP connection simultaneously.
- **HPACK:** headers are compressed and reference a dynamic/static table to reduce repeated header data.
- **Flow control:** caps in-flight data so the receiver can pace transfer rates.
- **Stream lifecycle:** each request/response is represented as a stream with corresponding frames.

HTTP/2 does not alter the meaning of HTTP methods, status codes, URIs, or business headers. Servlet applications still process requests/responses under the Servlet model. Tomcat handles converting HTTP/2 frames into internal request/response objects.

### 1.1. Multiplexing does not mean unlimited parallel requests

HTTP/2 allows multiple streams to coexist over one connection. That removes HTTP/1.1 protocol-level blocking where one waiting request stalls subsequent HTTP requests behind it on the same connection. However, the application remains constrained by:

- Permitted concurrent streams.
- Threads or executor used to process requests.
- CPU, heap, direct memory, and bandwidth.
- Connections to databases, caches, and external services.
- Limits at reverse proxies, load balancers, and clients.

Multiplexing also does not eliminate transport-layer head-of-line blocking: HTTP/2 still runs over TCP, so losing one TCP segment can stall data for multiple streams on the same connection until the segment is retransmitted. HTTP/2 therefore does not guarantee every workload will run faster; measure on the actual path.

### 1.2. HTTP/2 does not require changing Servlet code

An HTTP/2 request still maps to a request processed by the Servlet container. Servlets, Filters, Listeners, authentication, sessions, and URL mappings continue working under the web application model. Applications do not read `HEADERS` frames, `DATA` frames, or HPACK directly.

Differences observable to the application include the request protocol, concurrent request volume, and connection characteristics. Do not assume one HTTP/2 connection maps to one application thread or a single request.

## 2. What is ALPN and where does it operate?

ALPN is a TLS extension allowing the client to advertise the application protocols it supports during the handshake. The server selects a shared protocol, and both sides use that negotiated protocol over the TLS connection.

For example, a browser may advertise:

~~~text
h2
http/1.1
~~~

If the server picks `h2`, application data after TLS uses HTTP/2. If the server picks `http/1.1`, the client continues with HTTP/1.1. ALPN happens before ordinary HTTP requests are exchanged; it is neither an HTTP request header nor an HTTP Upgrade header payload.

### 2.1. Distinguishing ALPN from HTTP Upgrade

These two mechanisms are often confused because Tomcat configures HTTP/2 using an element named `UpgradeProtocol`.

| Mechanism | Timing | Purpose |
|---|---|---|
| ALPN | During TLS handshake | Negotiate application protocol, e.g., `h2` or `http/1.1` |
| HTTP/1.1 Upgrade | After an HTTP/1.1 connection exists | Request switching an active HTTP/1.1 connection to another protocol, e.g., `h2c` or WebSocket |

For HTTPS, modern browsers typically use ALPN to negotiate `h2`. For unencrypted HTTP, HTTP/2 can use `h2c` (HTTP/2 cleartext) via upgrade or prior knowledge depending on client and server. Do not assume `h2c` for public browser traffic; browser HTTP/2 is normally deployed over TLS.

### 2.2. ALPN is negotiated per TLS connection

If a browser connects over HTTPS to a reverse proxy, ALPN is negotiated between the browser and the proxy. If the proxy opens a separate TLS connection to Tomcat, that second connection performs a separate ALPN negotiation. The two connections do not automatically use the same protocol.

Therefore, when verifying HTTP/2, be explicit about whether you are checking:

1. Client to reverse proxy/load balancer.
2. Reverse proxy/load balancer to Tomcat.
3. Client connecting directly to Tomcat.

## 3. HTTP/2 on Apache Tomcat

Tomcat supports HTTP/2 via an HTTP/1.1 protocol handler paired with an `Http2Protocol` element. This configuration applies to a specific Connector; adding HTTP/2 to one Connector does not automatically enable it for other Connectors in the same Server.

With Tomcat 10.1, an HTTPS Connector using NIO can be configured as follows:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    maxThreads="200">

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol"
        maxConcurrentStreams="100" />

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="/etc/tomcat/keys/site.p12"
            certificateKeystorePassword="INJECT_SECRET_AT_RUNTIME"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This is a structural example illustrating where `UpgradeProtocol` sits. Use certificate paths, certificate types, passwords, and attributes appropriate for your environment. Never commit real passwords into `server.xml` or repositories. Secret provisioning must align with the service manager, container secret store, or property source your system uses.

Key points:

- The Connector still uses an HTTP/1.1 protocol handler such as `Http11NioProtocol`.
- `SSLEnabled` enables TLS on the Connector.
- `UpgradeProtocol` registers HTTP/2 support for that Connector.
- `SSLHostConfig` holds certificate and TLS protocol settings.
- ALPN is used to select `h2` when supported by client and TLS implementation.
- `maxConcurrentStreams` caps concurrent streams the server accepts on a single HTTP/2 connection; tune this value to match load.

You can use the NIO2 protocol handler if your environment already uses NIO2 and compatibility has been tested. Switching from NIO to NIO2 does not inherently yield performance gains; measure before changing.

### 3.1. TLS configuration is a prerequisite

HTTP/2 over TLS requires a TLS stack that supports ALPN. In newer Tomcat branches, the minimum supported JDK already includes ALPN APIs via JSSE. Older branches may have different requirements depending on JDK and Tomcat Native/OpenSSL. Always check the HTTP/2 and TLS guides for your exact Tomcat branch.

In production environments:

- Use TLS 1.2 or TLS 1.3 per policy and client requirements.
- Install a valid certificate chain with matching hostnames and valid expiration dates.
- Allow only cipher suites compatible with HTTP/2 and target clients.
- Keep JDK, Tomcat, and TLS providers patched for security updates.
- Verify SNI if one Connector serves multiple hostnames.

Do not treat an open port 8443 as proof ALPN selected `h2`. A TLS handshake can succeed while negotiating `http/1.1`.

### 3.2. Configuring HTTP/2 cleartext (h2c)

A non-TLS HTTP Connector can also be configured for HTTP/2 cleartext if clients and the Tomcat version support the corresponding connection method:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol">
    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

With `h2c`, clients may use HTTP/1.1 Upgrade or prior knowledge depending on tooling and configuration. Test the exact mechanism used by your client/proxy. Do not enable `h2c` on public networks without an explicit requirement; internal backends still require network restrictions and proper authentication.

## 4. Choosing where to terminate TLS and HTTP/2

A major architectural decision is whether TLS terminates at Tomcat or at the reverse proxy/load balancer.

### 4.1. Clients connect HTTPS directly to Tomcat

~~~text
Browser
   |
   | TLS handshake + ALPN: h2
   v
Tomcat HTTPS Connector
   |
   v
Http2Protocol -> Engine -> Host -> Context -> Servlet
~~~

In this model, Tomcat presents the certificate and negotiates ALPN directly with clients. HTTP/2 is handled on the HTTPS Connector configured with `UpgradeProtocol`. This model makes protocol verification straightforward, though Tomcat directly assumes responsibility for certificates, TLS policy, Internet exposure, traffic limits, and endpoint protection.

### 4.2. TLS terminates at the reverse proxy

~~~text
Browser
   |
   | TLS + ALPN: h2
   v
Reverse proxy / Load balancer
   |
   | HTTP/1.1 or separate TLS to backend
   v
Tomcat Connector
   |
   v
Engine -> Host -> Context -> Servlet
~~~

In this model, browsers can speak HTTP/2 to the proxy while the proxy forwards HTTP/1.1 to Tomcat. This is a common and completely valid architecture. You do not need to enable HTTP/2 on the backend if the proxy handles client-side protocol negotiation and HTTP/1.1 backend connections meet requirements.

If you want the proxy to speak HTTP/2 to Tomcat, confirm the proxy supports HTTP/2 upstream, configure TLS/`h2` or `h2c` appropriately, and configure Tomcat's Connector accordingly. ALPN on the client-to-proxy connection does not prove the proxy-to-Tomcat connection is also HTTP/2.

When TLS terminates at a proxy, configure forwarded headers accurately and trust headers only from trusted proxies. The application must see the real original scheme, host, and client IP per topology. Do not allow Internet clients to spoof forwarded headers that Tomcat mistakes for trusted proxy metadata.

## 5. Benefits and limits when upgrading to HTTP/2

| Aspect | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Framing | Text-based | Binary frames |
| Multiplexing | Does not multiplex independent streams per HTTP/2 model | Multiple streams on one connection |
| Headers | Repeats substantial header data | HPACK header compression |
| Connections | Clients often open multiple parallel connections | Can reuse fewer connections |
| Flow control | No HTTP/2 stream-level flow control | Stream- and connection-level flow control |
| Servlet application | Servlet request/response | Still Servlet request/response |

Common benefits:

- Fewer TCP/TLS connections when fetching many assets.
- Reduced repeated header overhead.
- Allows multiple requests to progress concurrently on one connection.
- Can reduce latency when loading many small resources.

Limitations to understand:

- HTTP/2 does not make databases faster or add processing threads.
- One HTTP/2 connection can carry many streams, allowing a single client to generate substantial concurrent load.
- Flow control and stream limits must be configured properly.
- TCP packet loss can still affect multiple streams on the same connection.
- Reverse proxies, WAFs, CDNs, or load balancers may translate protocols between hops.
- Workloads with few requests or backend bottlenecks may show little improvement.

Do not claim a fixed percentage speedup merely from enabling HTTP/2. Measure latency percentiles, throughput, CPU, memory, connections, streams, reset errors, and database load before and after the change.

## 6. Limits and parameters to consider

HTTP/2 changes how many requests can coexist on a single connection. Therefore, Connector and `Http2Protocol` limits must be evaluated alongside thread pools and connection pools.

| Parameter / limit group | Role | What to evaluate |
|---|---|---|
| `maxConcurrentStreams` | Limits concurrent streams on a connection | Clients can send many requests; cap according to resources |
| `maxConnections` | Connector connection limit | One connection can hold many streams; do not equate directly with request count |
| `maxThreads` / Executor | Request execution threads | Multiplexing does not make the thread pool infinite |
| Header size/count | Input header limits | Guard against oversized or excessive headers |
| Connection/stream timeouts | Limits read/write and hold times | Prevent slow clients from holding resources indefinitely |
| Flow-control window | Paces in-flight data | Balance throughput, memory, and slow clients |
| TLS settings | Secures connections and enables ALPN | Protocol/cipher/certificate compatibility with clients |

Specific attributes and defaults depend on the Tomcat version. Do not copy a `maxConcurrentStreams` or timeout value from a blog without reading the documentation for your deployed branch.

### 6.1. maxConcurrentStreams is not maxThreads

`maxConcurrentStreams` limits how many streams a peer may maintain concurrently on one HTTP/2 connection. `maxThreads` limits processing threads in the Connector/executor. These two limits act on different layers.

For example, a client can open one connection with many streams. If the application requires the database for every request while the DB pool has only 20 connections, raising `maxConcurrentStreams` to several hundred will not make the database respond faster. Requests may wait longer on the pool, increasing latency and timeouts.

When tuning, inspect simultaneously:

- Clients and HTTP/2 connections.
- Average and peak concurrent streams.
- Busy threads, request queues, and executor state.
- Database connection pool usage and wait times.
- Heap, direct memory, CPU, and network.

### 6.2. Header and request limits

HTTP/2 uses HPACK to compress headers, yet the server must still decompress and validate the data. Header count/size limits must still be enforced to protect resources. Do not loosen limits just to let a single abnormal request pass; determine whether the application is sending reasonable headers.

Large request bodies, slow uploads, and long-lived streams also require timeouts and limits at the proxy/Connector. Multi-layer protection prevents any single client from consuming resources too long.

## 7. Verifying HTTP/2 negotiation

Testing must follow the actual connection path users traverse. If there is a reverse proxy, test the public hostname to check the protocol between browser and proxy; to test the backend, call the backend directly from an administrative network.

### 7.1. Checking whether curl supports HTTP/2

~~~bash
curl --version
~~~

Under `Features` or `Protocols`, confirm your `curl` build supports HTTP/2. If not, use another client with HTTP/2 support or install a suitable `curl` build.

### 7.2. Testing HTTPS with HTTP/2

~~~bash
curl -v --http2 https://app.example.test/health
~~~

In verbose output, look for ALPN proposals from the client and acceptance by the server. When negotiation succeeds, `curl` typically displays output similar to:

~~~text
ALPN: server accepted h2
using HTTP/2
< HTTP/2 200
~~~

Exact messages vary by `curl` version. If `curl` falls back to HTTP/1.1, inspect ALPN and server/proxy config. Use `--http1.1` to confirm the HTTP/1.1 compatibility path still works:

~~~bash
curl -v --http1.1 https://app.example.test/health
~~~

### 7.3. Checking ALPN with OpenSSL

~~~bash
openssl s_client -connect app.example.test:8443 -servername app.example.test -alpn h2 -tls1_2
~~~

In the output, look for `ALPN protocol: h2`. If no protocol is selected, check the TLS endpoint, `UpgradeProtocol` configuration, and the TLS provider's ALPN capability. Pass the real hostname via SNI so the server picks the right `SSLHostConfig`/certificate.

### 7.4. Checking in browser and access logs

In browser Developer Tools, open Network and enable the Protocol column if supported. Requests over HTTP/2 typically show `h2`. If requests go through a CDN/proxy, this reflects the browser-to-edge protocol.

Tomcat's `AccessLogValve` can log the request protocol using the appropriate pattern token, typically `%H`. Adding this field to logs helps distinguish HTTP/1.1 and HTTP/2 requests arriving at Tomcat. Check `AccessLogValve` formatting in the documentation for your exact version.

## 8. Common errors when enabling HTTP/2

| Symptom | Possible cause | How to check |
|---|---|---|
| HTTPS works but curl uses HTTP/1.1 | ALPN did not select `h2` or Connector lacks HTTP/2 registration | Check `UpgradeProtocol`, ALPN output, and TLS provider |
| No ALPN protocol line shown | Client did not send ALPN, server lacks support, or TLS terminates elsewhere | Check curl/OpenSSL, proxy topology, and JDK/native TLS |
| TLS handshake fails | Incompatible certificate, SNI, protocol, or cipher | Check `SSLHostConfig` and test TLS handshake independently of HTTP/2 |
| Tomcat fails to initialize Connector | Misconfigured `UpgradeProtocol` or TLS config | Read Catalina startup logs |
| Browser uses `h2` while backend access log shows HTTP/1.1 | Reverse proxy terminates HTTP/2 and uses HTTP/1.1 upstream | Check per-hop protocols; this may be intentional design |
| HTTP/2 requests reset or GOAWAY | Closed connection, stream limit, timeout, proxy, or protocol error | Compare client, proxy, and Tomcat logs; inspect limits |
| HTTP/2 has higher latency than expected | Backend/thread/database bottleneck or unsuitable tuning | Measure streams, executor, pools, CPU, memory, and network |
| Only one hostname fails to negotiate `h2` | Different SNI/`SSLHostConfig` or proxy virtual host | Check hostname, certificate, and per-host TLS settings |

### 8.1. Configured UpgradeProtocol but do not see h2

Check the following:

1. `UpgradeProtocol` is placed inside the right `Connector`.
2. The `Connector` has `SSLEnabled` enabled if HTTP/2 over HTTPS is desired.
3. The `Connector` is bound to the exact port clients call.
4. The TLS provider and JDK support ALPN.
5. A reverse proxy may be terminating TLS before Tomcat.
6. The client actually supports HTTP/2 and sends ALPN.

If a proxy terminates TLS, testing Tomcat via the public URL does not reveal the backend protocol. Use proxy logs or test the backend from a management network.

### 8.2. HTTP/2 works but the application returns 500

Successful ALPN negotiation of `h2` only proves protocol negotiation and connection setup entered HTTP/2. A 500 error can still stem from servlets, filters, frameworks, databases, or business logic. Read application logs and access logs just as with HTTP/1.1; do not blame the protocol itself for every error after enabling HTTP/2.

## 9. Protocol upgrade rollout plan in production

Do not enable HTTP/2 simultaneously with multiple other changes such as upgrading the JDK, swapping TLS certificates, switching NIO to NIO2, and upgrading frameworks. Isolating changes makes root-cause identification straightforward if issues arise.

A controlled rollout plan:

1. **Map topology:** document whether TLS terminates at CDN, load balancer, reverse proxy, or Tomcat; identify the protocol on every hop.
2. **Verify compatibility:** cross-check Tomcat version, JDK, TLS provider, proxy, WAF, clients, and TLS policy.
3. **Prepare Connector:** add `UpgradeProtocol` to the intended Connector, configure certificates/TLS, and set necessary HTTP/2 limits.
4. **Test in staging:** use curl/OpenSSL/browsers to confirm ALPN, `h2`, HTTP/1.1 fallback, and business endpoints.
5. **Load test:** compare latency percentiles, throughput, connections, streams, threads, database pool, CPU, and memory.
6. **Canary deploy:** enable on a subset of instances or a test hostname if supported by architecture.
7. **Monitor:** watch TLS errors, stream resets, GOAWAY, timeouts, 4xx/5xx, and proxy logs.
8. **Expand or roll back:** widen rollout only when metrics pass; keep HTTP/1.1 configuration ready as a fallback path per architecture.

When rolling back, know whether the change resides on the proxy or Tomcat. If you only disable HTTP/2 on the proxy, Tomcat may still serve `h2` to internal clients. If you remove `UpgradeProtocol` from the Connector, all clients hitting that Connector stop negotiating HTTP/2.

## 10. Security and operations

HTTP/2 can allow a single client to send many concurrent streams over one connection. Therefore, security configuration must consider both connections and streams:

- Keep Tomcat, JDK, TLS providers, reverse proxies, and WAFs patched with security updates.
- Limit concurrent streams, connections, header size/count, and request bodies according to requirements.
- Set read/write timeouts and upstream timeouts to prevent slow connections from holding resources indefinitely.
- Use modern TLS, valid certificates, and verified ALPN.
- Restrict backend ports to trusted networks; never expose management ports or internal Connectors.
- Monitor stream reset rates, GOAWAY frames, timeouts, TLS errors, and thread/memory usage.
- Keep secrets, cookies, authorization headers, and personal data out of logs.

HTTP/2 does not replace authentication, authorization, CSRF protection, or application input validation. Nor does a newer protocol make a sensitive endpoint safer if that endpoint lacks access controls.

## 11. Choosing configurations by scenario

| Scenario | Suitable option to evaluate |
|---|---|
| Tomcat serves HTTPS directly to clients | Enable `Http2Protocol` on the HTTPS Connector and verify ALPN on Tomcat |
| CDN or reverse proxy terminates TLS | Check HTTP/2 at the edge; HTTP/1.1 backend is often sufficient |
| Proxy needs HTTP/2 to Tomcat | Confirm upstream `h2`/`h2c` support and configure both ends |
| Internal backend needs `h2c` | Enable only on internal networks, verify client upgrade/prior knowledge |
| Application is database-bound | Measure pool and latency first; HTTP/2 does not fix database bottlenecks |
| Some legacy clients only support HTTP/1.1 | Maintain proper fallback and test compatibility |

Not every system needs HTTP/2 end-to-end. The goal is improving experience and efficiency on hops with measurable benefit while preserving compatibility with existing clients and infrastructure.

## 12. Checklist before enabling HTTP/2

- [ ] Identified whether TLS terminates at Tomcat or a proxy/load balancer.
- [ ] Identified protocols on each hop: client-to-edge and edge-to-backend.
- [ ] Tomcat branch, JDK, and TLS provider support ALPN per version documentation.
- [ ] Configured `Http2Protocol` inside the correct `Connector`.
- [ ] Verified certificates, SNI, TLS protocols, and cipher suites.
- [ ] Confirmed clients negotiate ALPN `h2` via `curl` or OpenSSL.
- [ ] Tested HTTP/1.1 fallback.
- [ ] Tested target context paths and business endpoints.
- [ ] Tuned `maxConcurrentStreams`, connections, threads/executor, timeouts, and header limits for load.
- [ ] Tested through the actual reverse proxy/WAF/CDN.
- [ ] Dashboards/logs exist to track protocol, latency, resets, GOAWAY, and errors.
- [ ] Clear canary and rollback plan is ready.

## 13. Official references

- [Apache Tomcat 10.1 - HTTP/2 How-To](https://tomcat.apache.org/tomcat-10.1-doc/http2.html): configuring HTTP/2, ALPN, and h2c in Tomcat.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector and protocol handler configuration.
- [Apache Tomcat 10.1 - SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): configuring TLS, certificates, and secure connectors.
- [RFC 7301 - TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): ALPN specification in TLS.
- [RFC 9113 - HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): framing, streams, multiplexing, and current HTTP/2 requirements.

Configuration examples use Tomcat 10.1 as a baseline. Attributes, defaults, and TLS requirements can vary across Tomcat branches and JDKs; consult the documentation for your exact version before deploying.

HTTP/2 is an upgrade at the HTTP transport protocol layer, while Servlet applications continue handling requests/responses as before. In Tomcat, register `Http2Protocol` on the right Connector and ensure the TLS stack negotiates ALPN when using HTTPS. Before deploying, map the protocol on every hop, measure stream/thread/dependency limits, and verify with client tooling. This approach helps enable HTTP/2 in the right place, maintain compatible fallback, and operate the new protocol safely.
