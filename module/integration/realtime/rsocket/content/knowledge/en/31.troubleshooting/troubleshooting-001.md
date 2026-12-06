# Connection Failures: Wrong Port, Transport, Path, or Certificate

When an RSocket client cannot connect to the server, the error can occur at several layers: DNS fails to resolve the host, TCP cannot open the port, the client uses the wrong transport, WebSocket calls the wrong path, a proxy blocks connection upgrades, or TLS rejects the certificate. There are also cases where TCP/WebSocket connects, but RSocket `SETUP` fails because the client and server do not agree on configuration.

Diagnose from the outside in, in order:

1. **Host and DNS**: Does the hostname resolve to the right address?
2. **Port and network**: Is the server listening on the right port, and do firewalls and proxies allow the connection?
3. **Transport**: Is the endpoint using TCP or WebSocket, and has the client chosen the matching type?
4. **Path and HTTP upgrade**: If using WebSocket, does the path match `mapping-path`, and does the handshake return `101 Switching Protocols`?
5. **TLS/certificates**: Are the scheme, certificate chain, hostname/SAN, validity period, truststore, and mTLS valid?
6. **RSocket SETUP**: After the transport opens, does the server accept the `SETUP` frame?

Do not start by changing the port, path, and certificate all at once. Check one layer at a time, record the result, and preserve the error evidence to pinpoint the root cause.

## 1. Understand the Connection Layers

RSocket runs over a byte-stream transport such as TCP or WebSocket. The two transports open connections differently:

```text
RSocket over TCP
Client ── DNS/TCP host:port ──> RSocket server ── SETUP ──> Ready

RSocket over WebSocket
Client ── DNS/TCP/TLS ──> HTTP endpoint/path
       ── Upgrade: websocket ──> 101 Switching Protocols
       ── RSocket SETUP ──> Ready
```

With TCP, the client connects directly to the host and port of the RSocket server. There is no HTTP URL path or HTTP Upgrade.

With WebSocket, the client opens an HTTP(S) request to the configured endpoint. After the server upgrades to WebSocket, RSocket frames are exchanged over that connection.

Therefore, a successful TCP connection does not guarantee RSocket `SETUP` succeeds; an HTTP `101` does not prove RSocket `SETUP` has been accepted by the server either.

## 2. Identify the Exact Server Endpoint

Before testing the network, gather four pieces of information from the deployment configuration:

- The hostname or IP address the client needs to reach.
- The actual listening port after deployment, including port mappings or Kubernetes Services.
- Whether the transport is TCP or WebSocket.
- If WebSocket: the scheme (`ws`/`wss`) and path.

Two common Spring Boot configuration styles have different endpoints.

### Standalone RSocket TCP Server

With a standalone server, RSocket listens on its own port:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
```

The client must connect to port `7000`:

```java
RSocketRequester requester = RSocketRequester.builder()
    .tcp("rsocket.internal.example", 7000);
```

Spring Boot Web's `server.port` does not determine this standalone RSocket TCP port. If the application also serves a REST API, the HTTP port and RSocket port may differ.

### RSocket WebSocket Mounted on a WebFlux Server

In a WebFlux application using Reactor Netty, Spring Boot can mount RSocket onto the existing HTTP server:

```yaml
server:
  port: 8080

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

The client connects to the WebSocket endpoint on the web server port:

```java
URI endpoint = URI.create("http://api.example.com:8080/rsocket");

RSocketRequester requester = RSocketRequester.builder()
    .websocket(endpoint);
```

In this configuration, `server.port` is the HTTP/WebSocket port. `spring.rsocket.server.mapping-path` is the path for the WebSocket handshake; it is not the route of individual RSocket requests. Mounting onto the web server is supported by Spring Boot for WebFlux with Reactor Netty.

In the Java example, `RSocketRequester.Builder.websocket(URI)` uses an HTTP/HTTPS URI as shown in Spring Framework documentation (`http://` for non-TLS connections, `https://` for TLS). In WebSocket URLs shown to browsers or general WebSocket tools, the two corresponding cases are typically written as `ws://` and `wss://`.

### Standalone WebSocket Server

Spring Boot also supports starting a standalone RSocket WebSocket server. In that case, clearly identify the RSocket server's port and the WebSocket endpoint the server actually exposes; do not infer the port from another HTTP server's `server.port`. Verify the transport and mapping path configuration according to the Spring Boot version in use.

## 3. Build an Endpoint Table Before Running Checks

| Deployment type | Client endpoint | Server configuration to verify |
|---|---|---|
| RSocket TCP | `host:7000` | `spring.rsocket.server.transport=tcp`, `spring.rsocket.server.port=7000` |
| RSocket TCP with TLS | `host:7001` or chosen TLS port | TCP transport must enable TLS; client must also use TLS and trust the right CA |
| WebSocket on WebFlux | `ws://host:8080/rsocket` | `server.port=8080`, `transport=websocket`, `mapping-path=/rsocket` |
| TLS-protected WebSocket | `wss://host:8443/rsocket` | HTTPS web server with TLS, matching WebSocket mapping path |
| Behind reverse proxy/ingress | Public host and port with path after rewrite | Proxy forwards to the right upstream port and preserves WebSocket Upgrade headers |

Record both the internal and public endpoints. For example, the application might listen on `0.0.0.0:8080/rsocket`, while external clients access `wss://realtime.example.com/socket` because ingress rewrites `/socket` to `/rsocket`.

## 4. Check DNS and Hostname

If the hostname fails to resolve or resolves to the wrong IP, every subsequent port/TLS check can be misleading.

On Windows:

```powershell
Resolve-DnsName rsocket.internal.example
nslookup rsocket.internal.example
```

On Linux/macOS:

```bash
dig +short rsocket.internal.example
getent hosts rsocket.internal.example
```

Verify:

- Does the DNS record point to the IP or load balancer of the right environment?
- Is the client mistakenly using a staging/production hostname?
- Does DNS cache or `/etc/hosts` hold an old address?
- In Kubernetes, does the service name match the right namespace and cluster domain?
- Does a client running in a container use a different DNS resolver than the development machine?

If connecting by IP works while connecting by hostname fails, check both DNS and the certificate: TLS certificates usually verify the hostname in the SAN, not just the resolved IP address.

## 5. Check TCP Port and Firewall

### From the Client Machine

Windows PowerShell:

```powershell
Test-NetConnection rsocket.internal.example -Port 7000 -InformationLevel Detailed
```

Linux/macOS if netcat is available:

```bash
nc -vz rsocket.internal.example 7000
```

A result of `TcpTestSucceeded: True` or `succeeded` only proves the TCP handshake reached the endpoint. It does not check RSocket `SETUP`, the WebSocket path, or the certificate chain at the application layer.

### On the Server Machine

Linux:

```bash
ss -lntp
```

Windows:

```powershell
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, OwningProcess
```

Verify that the server is listening on the right port and interface. If the server only binds to `127.0.0.1`, clients from other machines or containers will not be able to reach it. In container environments, check both published ports and the service `targetPort`.

### Distinguishing Network Errors

| Symptom | Common possibilities | Next check |
|---|---|---|
| `Connection refused` | No listening process, wrong port, service not ready, or proxy rejected | `ss`/`Get-NetTCPConnection`, service port, container mapping |
| `Connection timed out` | Firewall drop, network route, security group, NetworkPolicy, or unresponsive endpoint | DNS, route, firewall, ingress, network policy |
| `UnknownHostException` | Wrong DNS/hostname or resolver failure | `Resolve-DnsName`, `dig`, service discovery |
| `No route to host` | No network path or firewall returning unreachable | Route table, subnet, VPN, NetworkPolicy |
| Connected then reset | Wrong protocol/port, proxy closing socket, server restart, or TLS/SETUP rejected | Server logs, transport, TLS, and RSocket setup |

## 6. Distinguish Mismatched TCP and WebSocket

TCP and WebSocket are not directly interchangeable simply by changing the port.

| Client | Server | Typical outcome |
|---|---|---|
| TCP RSocket | TCP RSocket | Can proceed to RSocket `SETUP` |
| WebSocket RSocket | WebSocket endpoint | HTTP Upgrade followed by RSocket `SETUP` |
| TCP RSocket | HTTP/WebSocket port | TCP may open, but RSocket bytes are misinterpreted or closed by the HTTP server/proxy |
| WebSocket RSocket | TCP RSocket port | HTTP handshake fails or receives non-HTTP response data |
| TLS client | Plain TCP endpoint | TLS handshake fails, possibly reporting `wrong version number` or record error |
| Plain client | TLS endpoint | Server usually closes the connection or reports a handshake error |

Do not conclude the transport is correct just because `Test-NetConnection` succeeds. Match the server's `transport` with the client method:

```java
// TCP server: client uses TCP
RSocketRequester tcpRequester = RSocketRequester.builder()
    .tcp("rsocket.internal.example", 7000);

// WebSocket server: client uses WebSocket URI
RSocketRequester wsRequester = RSocketRequester.builder()
    .websocket(URI.create("https://api.example.com:8080/rsocket"));
```

Do not call `.tcp(...)` against an HTTP port just because that port is open. Likewise, do not call `.websocket(...)` against an RSocket TCP port.

## 7. Diagnose Wrong WebSocket Path

The WebSocket endpoint path is part of the HTTP handshake. With Spring Boot WebFlux, the path is declared by `spring.rsocket.server.mapping-path`.

Server example:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

The client must use that path after accounting for ingress/proxy rewrites:

```java
URI endpoint = URI.create("https://realtime.example.com/rsocket");
RSocketRequester requester = RSocketRequester.builder().websocket(endpoint);
```

Common mistakes:

- Client calls `/` while the server registers `/rsocket`.
- Client calls `/rsocket/`, but the proxy or server only maps `/rsocket` and does not normalize trailing `/`.
- Ingress strips a prefix while upstream expects the full path, or rewrites twice.
- Proxy routes to the HTTP API port instead of the WebSocket/RSocket port.
- Client calls a REST endpoint such as `/api/rsocket` while the mapping path is `/rsocket`.
- Proxy does not forward `Upgrade` and `Connection` headers.

### Check WebSocket Upgrade

You can test the HTTP handshake using `curl`:

```bash
curl -i --http1.1 --max-time 5 \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://app.example.com" \
  https://realtime.example.com/rsocket
```

If the endpoint allows that origin and the path is right, the WebSocket handshake typically returns `101 Switching Protocols`. Other outcomes should be interpreted by status:

| HTTP status | Possibilities to check |
|---|---|
| `101` | Upgrade succeeded; proceed to test RSocket `SETUP` with an RSocket client |
| `301`/`302` | Redirect, canonical host, or HTTP-to-HTTPS; WebSocket clients may not follow redirects like HTTP browsers |
| `400` | Invalid handshake headers, proxy does not support upgrade, or malformed request |
| `401`/`403` | Authentication, authorization, or origin policy rejected the handshake |
| `404` | Wrong path, mapping path, or proxy rewrite |
| `426` | Server/proxy requires protocol upgrade, but the request was not handled properly |
| `502`/`503`/`504` | Gateway cannot reach upstream, upstream is not ready, or timeout |

`curl` tests the HTTP upgrade; it does not send an RSocket `SETUP` frame. A WebSocket handshake returning `101` while the RSocket client still fails can be a post-handshake issue: the server did not receive valid frames, SETUP was rejected, or RSocket configuration is incompatible.

## 8. Check Proxies, Ingress, and Load Balancers

If direct connections to the server succeed while the public endpoint fails, focus on the proxy/ingress:

- Do the upstream host and port point to the right service?
- Does the HTTP version support WebSocket Upgrade?
- Are `Upgrade: websocket` and `Connection: Upgrade` forwarded?
- Does the path rewrite match `mapping-path`?
- Is the idle timeout shorter than the keepalive or stream lifetime?
- Does the load balancer distribute long-lived connections to healthy backends?
- Is there a policy blocking WebSocket or limiting connection duration?
- Does the proxy terminate TLS at the edge or forward TLS to upstream?

Some proxies terminate TLS at the edge and use plain HTTP/WebSocket to upstream. In that setup, clients use `wss://` externally while the backend may receive non-TLS WebSocket connections. This is valid if the architecture is intentionally configured that way; do not require the backend to use TLS just because clients use `wss` at the edge.

With TCP RSocket, standard HTTP ingress cannot automatically proxy connections like WebSocket. You need a TCP load balancer or gateway supporting TCP passthrough/proxy configured with the right port and protocol.

## 9. Separate TLS Errors from RSocket Errors

TLS happens before RSocket `SETUP` is exchanged. If the TLS handshake has not completed, the server cannot process RSocket requests yet. Determine where the endpoint uses TLS:

- `wss://` uses TLS for the HTTP/WebSocket handshake and WebSocket data.
- RSocket TCP with TLS requires TLS enabled directly on the TCP transport.
- For a standalone RSocket server managed by Spring Boot, TLS can be configured with `spring.rsocket.server.ssl.*`.
- Plain TCP does not automatically have TLS just because the port is `443` or `7001`.
- A reverse proxy may terminate TLS at the edge and forward plain traffic to upstream according to a separate network architecture.

### TLS for WebSocket Mounted on an HTTPS WebFlux Server

Example of a Spring Boot web server serving HTTPS and RSocket WebSocket:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:server.p12
    key-store-type: PKCS12
    key-store-password: ${SERVER_KEYSTORE_PASSWORD}
    key-alias: rsocket

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

Client uses `wss://`:

```java
RSocketRequester requester = RSocketRequester.builder()
    .websocket(URI.create("https://realtime.example.com:8443/rsocket"));
```

`server.ssl.*` configures TLS for the web server. It does not automatically enable TLS for a standalone RSocket TCP server listening on another port.

### TLS for Standalone RSocket TCP

For a standalone RSocket server managed by Spring Boot, use the `spring.rsocket.server.ssl.*` namespace; `server.ssl.*` belongs to the web server and does not replace this configuration:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7001
      ssl:
        enabled: true
        key-store: classpath:rsocket-server.p12
        key-store-type: PKCS12
        key-store-password: ${RSOCKET_KEYSTORE_PASSWORD}
        key-alias: rsocket
```

If enabling mTLS, also configure `client-auth` and a trust store according to the server's policy. The client must trust the CA that signed the server certificate; when the server requires a client certificate, the client must also present an appropriate certificate.

At a lower level or when customizing Reactor Netty, TLS is enabled directly on the TCP transport. Reactor Netty supports `TcpServer.secure(...)` and `TcpClient.secure(...)`; RSocket Java uses the corresponding transports to wrap TCP connections.

Example checking TCP TLS from a client using Reactor Netty:

```java
import io.rsocket.transport.netty.client.TcpClientTransport;
import reactor.netty.tcp.TcpClient;
import reactor.netty.tcp.TcpSslContextSpec;

TcpClient client = TcpClient.create()
    .host("rsocket.example.com")
    .port(7001)
    .secure(spec -> spec.sslContext(TcpSslContextSpec.forClient()));
```

`forClient()` uses the default trust of the TLS provider/JVM. If the server uses an internal CA, configure a trust store or `SslContext` that trusts that CA; do not disable certificate or hostname verification to bypass errors.

Pass the TLS-enabled TCP client to the RSocket requester:

```java
RSocketRequester requester = RSocketRequester.builder()
    .transport(TcpClientTransport.create(client));
```

The server side must also enable TLS on the TCP transport. Example with Reactor Netty and RSocket Java:

```java
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import reactor.netty.tcp.TcpServer;
import reactor.netty.tcp.TcpSslContextSpec;

TcpServer tcpServer = TcpServer.create()
    .host("0.0.0.0")
    .port(7001)
    .secure(spec -> spec.sslContext(
        TcpSslContextSpec.forServer(certificateFile, privateKeyFile)
    ));

RSocketServer.create(acceptor)
    .bind(TcpServerTransport.create(tcpServer))
    .block();
```

`certificateFile`, `privateKeyFile`, and `acceptor` are application-provided configuration/objects. Both peers must agree on the CA, hostname/SNI, and mTLS policy if mutual authentication is enabled.

## 10. Check Certificate Chain, SAN, and Expiration

Common certificate errors:

- The certificate is expired or not yet valid (`Not Before`).
- The certificate does not contain the hostname the client is calling in its Subject Alternative Name (SAN).
- The server does not send the required intermediate certificates.
- The client does not trust the internal CA that signed the certificate.
- SNI sends a different hostname, causing the server to return a certificate for another virtual host.
- The certificate and private key on the server do not match.
- TLS versions or cipher suites do not intersect.
- mTLS requires a client certificate, but the client does not send one or the server does not trust it.

### Inspect Remote Certificates

```bash
openssl s_client \
  -connect rsocket.example.com:7001 \
  -servername rsocket.example.com \
  -verify_hostname rsocket.example.com \
  -verify_return_error \
  -showcerts
```

If using an internal CA, add `-CAfile /path/to/internal-ca.pem`. For HTTPS/WebSocket, replace the port with the actual HTTPS port. Read `Verify return code` and verify whether the server sends the complete intermediate certificate chain.

If you have saved the certificate to a file:

```bash
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
```

The hostname in the URL must match the SAN. If the client calls an IP address, the certificate needs a matching IP SAN; a DNS SAN does not automatically match an IP address.

### Check the Java Truststore

```bash
keytool -list -v -keystore client-truststore.p12 -storetype PKCS12
```

Confirm that the required CA or certificate is present in the truststore the application actually uses. Do not confuse the truststore with the keystore: the truststore holds trusted CAs/certificates; the server's keystore typically holds the server's private key and certificate chain.

## 11. SNI, Hostname Verification, and mTLS

TLS clients typically send Server Name Indication (SNI) so the server selects the certificate matching the hostname. If connecting by IP or through a proxy without the right SNI, the server may return a certificate that does not match the hostname.

Do not disable hostname verification as a "quick fix" for certificate errors. Use a hostname included in the SAN, configure SNI properly, and issue a valid certificate.

With mutual TLS (mTLS), verify both directions:

- The client trusts the CA that signed the server's certificate.
- The server trusts the CA that signed the client's certificate.
- The client sends an appropriate certificate when requested by the server.
- The client certificate has valid EKU/key usage and has not expired.
- Does the proxy terminate TLS or pass it through; is mTLS authenticated at the edge or the backend?

If only one environment fails, compare truststores, keystores, certificate chains, SNI, hostnames, and secret mounts across environments. Ensure pods/processes have loaded the new certificate after rotation.

## 12. Enable Controlled TLS Logging

When investigating TLS with the JSSE/JDK provider, you can enable debug logging in a test environment:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager -jar app.jar
```

Logs can become very large and contain handshake details. Disable it after investigating. If Reactor Netty uses the Netty OpenSSL provider, JSSE debug may not show the full handshake; use Reactor Netty/Netty logs and check the actual provider in use.

Do not enable trust-all mode or disable hostname verification in production. Those settings mask certificate errors and remove server authentication protection.

## 13. Check RSocket SETUP After the Transport Opens

Once TCP connects or WebSocket returns `101`, the client still has to send the `SETUP` frame. The server may reject setup due to:

- Unsupported data MIME type or metadata MIME type.
- Invalid authentication/connection-level metadata.
- Incompatible protocol version or extensions.
- Server shutting down or not ready to accept setup.
- Client sending RSocket frames to an endpoint that only supports HTTP/WebSocket without establishing RSocket properly.

Distinguish setup errors from route errors:

- `SETUP` fails: no RSocket session is ready; no subsequent requests can run normally.
- Route does not exist: connection and setup may have succeeded, but a specific request cannot find a handler.
- Payload decode fails: the session may still work, but the request fails due to MIME type/codec/schema.

Do not change `@MessageMapping` or routes when the TCP/HTTP handshake has not succeeded yet. An RSocket route resides in per-request metadata, not in the port or WebSocket path.

## 14. Test Connectivity with RSocketRequester

Create a simple probe request to verify the full path once the transport is chosen:

```java
RSocketRequester requester = RSocketRequester.builder()
    .tcp("rsocket.internal.example", 7000);

Mono<HealthReply> probe = requester
    .route("health.check")
    .data(new HealthRequest("connectivity-probe"))
    .retrieveMono(HealthReply.class)
    .timeout(Duration.ofSeconds(3));
```

The server needs a corresponding handler:

```java
@Controller
class HealthController {

    @MessageMapping("health.check")
    Mono<HealthReply> check(@Payload HealthRequest request) {
        return Mono.just(new HealthReply("UP", request.probeId()));
    }
}
```

The probe must use the exact transport/endpoint under investigation. A TCP probe cannot test WebSocket ingress; an internal probe cannot verify certificates or rewrites on a public endpoint.

If `.tcp(...)` or `.websocket(...)` only creates a requester without sending a request, the connection may be established lazily on the first interaction. Subscribe/await the probe and inspect the terminal error; do not just check that the requester object was created.

## 15. Symptom and Cause Matrix

| Symptom/log | Likely error layer | Priority check |
|---|---|---|
| `UnknownHostException` | DNS | Resolve hostname from the actual runtime/container |
| `Connection refused` | Port/listener/service | Check port, bind address, service targetPort |
| `ConnectTimeoutException` | Firewall/route/network | Test TCP from the right subnet, check NetworkPolicy/security group |
| `Connection reset by peer` | Wrong protocol, proxy, or server closing | Verify TCP vs WebSocket, port, and server logs |
| HTTP `404` when opening WebSocket | Path/rewrite | Compare URL path with `mapping-path` and ingress rewrite |
| HTTP `401`/`403` | Auth/origin policy | Check cookie/token, handshake filter, and Origin allowlist |
| HTTP `502`/`504` | Proxy/upstream | Check upstream service, health, timeout, and port |
| `WebSocketHandshakeException` | HTTP Upgrade/path/proxy | Inspect HTTP status and response headers |
| `NotSslRecordException` or `wrong version number` | TLS/plaintext mismatch | Check scheme and TLS listener on the port |
| `SSLHandshakeException: PKIX path building failed` | Trust chain | Check CA/intermediate and truststore |
| `No subject alternative DNS name matching ...` | SAN/hostname mismatch | Use valid hostname or reissue certificate with proper SAN |
| `certificate_expired` | Expired certificate | Check dates, secret rotation, and clock |
| `bad_certificate`/`certificate_required` | mTLS | Check client certificate and server trust |
| RSocket setup rejected | SETUP/MIME/auth/protocol | Check server logs and setup metadata/config |
| Connected, but request reports route not found | Route/handler | Check `@MessageMapping` and route metadata after setup succeeds |

Exception names may vary across Reactor Netty, Netty, JDK, or proxy versions. Read the root cause (`Caused by`) and HTTP status/TLS alert instead of relying solely on the outer exception.

## 16. Diagnostic Decision Tree

```mermaid
flowchart TD
    A[Client cannot connect] --> B{DNS resolves correctly?}
    B -->|No| C[Fix hostname / DNS / service discovery]
    B -->|Yes| D{TCP port open?}
    D -->|No| E[Check listener, firewall, route, port mapping]
    D -->|Yes| F{Transport matches?}
    F -->|No| G[Choose TCP or WebSocket matching endpoint]
    F -->|Yes| H{WebSocket?}
    H -->|Yes| I{HTTP Upgrade returns 101?}
    I -->|No| J[Check path, proxy, Origin, Upgrade headers]
    I -->|Yes| K[Perform RSocket SETUP]
    H -->|No: TCP| L{TLS required?}
    L -->|Yes| M{TLS handshake succeeds?}
    L -->|No| K
    M -->|No| N[Check scheme, CA, SAN, expiry, SNI, mTLS]
    M -->|Yes| K
    K --> O{SETUP accepted?}
    O -->|No| P[Check MIME type, auth metadata, protocol, and server logs]
    O -->|Yes| Q{Request route runs?}
    Q -->|No| R[Check route, handler, and codec]
    Q -->|Yes| S[Connection works]
```

## 17. Two-Sided Investigation Process

To avoid fixing the wrong side, collect evidence from both the client and server at the same time:

**Client side**

- Actual endpoint after resolving configuration/environment variables.
- Transport, scheme, host, port, and WebSocket path.
- Failure timestamp, root exception, HTTP status, or TLS alert.
- DNS result and TCP connectivity from the exact container/process.
- Truststore, keystore, SNI, and client certificate if using TLS/mTLS.

**Server side**

- Listening port/interface and initialized transport.
- Active Spring Boot profile/config.
- Whether the WebFlux server mounts RSocket WebSocket mapping.
- Access/proxy logs for HTTP Upgrade and status.
- TLS certificate being served, chain, and expiration date.
- RSocket server logs for `SETUP` rejection or protocol errors.
- Pod/instance health/readiness and service endpoints.

Synchronize clocks between client, proxy, and server to correlate logs. Do not paste private keys, tokens, passwords, or entire truststores into tickets/logs; share only fingerprints, issuer, subject, dates, and redacted errors.

## 18. Common Spring Boot Configuration Mistakes

| Configuration | Mistake | Outcome |
|---|---|---|
| `spring.rsocket.server.port` | Confusing `server.port` with standalone RSocket TCP | Client calls the HTTP port instead of the RSocket port |
| `server.port` | Assuming this is the RSocket TCP port | WebSocket/HTTP opens, but TCP clients hit the wrong listener |
| `transport` | Server is WebSocket while client uses `.tcp(...)` | Transport/protocol mismatch |
| `mapping-path` | Configured path differs from client URL | WebSocket handshake returns 404 or is rejected by proxy |
| `mapping-path` | Thinking this is an `@MessageMapping` route | Connection works, but request route finds no handler |
| `server.ssl.*` | Assuming it enables TLS for standalone RSocket TCP | TCP endpoint remains plaintext or TLS is configured on the wrong layer |
| `spring.rsocket.server.ssl.*` | RSocket TLS configured, but client calls wrong port/transport | TLS may be valid, yet connection still fails due to endpoint mismatch |
| Certificate | Issued for a different hostname than the endpoint client calls | Hostname verification fails |
| Truststore | Leaf certificate imported into the wrong place or missing intermediate CA | PKIX path building failed |
| Proxy | Not forwarding Upgrade headers or timeout too short | Handshake fails or connection closes after a while |

After changing configuration, confirm the right profile is active and containers/pods have rolled out. Read configuration from the live runtime environment rather than only inspecting `application.yml` in source control.

## 19. Pre-Closure Incident Checklist

- [ ] Hostname resolves to the right address from the actual client environment.
- [ ] Server is listening on the right port and interface.
- [ ] Firewall, security group, NetworkPolicy, service port, and targetPort allow traffic.
- [ ] Client and server both use TCP or both use WebSocket.
- [ ] If WebSocket, URL path matches `mapping-path` after proxy rewrites.
- [ ] WebSocket handshake returns `101 Switching Protocols`.
- [ ] Client uses `ws://`/`wss://` appropriate for TLS termination.
- [ ] Certificate is valid, chain is complete, and SAN matches hostname.
- [ ] SNI and truststore are correct; mTLS includes a client certificate if required.
- [ ] TLS is configured at the right layer: web server or TCP transport.
- [ ] Standalone TCP RSocket uses `spring.rsocket.server.ssl.*` or custom TLS on the TCP transport.
- [ ] RSocket `SETUP` is accepted by the server.
- [ ] Request routes and codecs are only investigated after setup succeeds.
- [ ] Client probe executes a real request and reads the terminal result/error.
- [ ] Client/server/proxy logs are correlated over the same timeframe.

## References

- [Spring Boot — RSocket server auto-configuration](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot — RSocket application properties](https://docs.spring.io/spring-boot/appendix/application-properties/)
- [Spring Framework — RSocket and RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Reactor Netty — TCP Client and SSL/TLS](https://projectreactor.io/docs/netty/release/reference/tcp-client.html)
- [Reactor Netty — TCP Server and SSL/TLS](https://projectreactor.io/docs/netty/release/reference/tcp-server.html)
- [Reactor Netty — HTTP Server and SSL/TLS](https://projectreactor.io/docs/netty/release/reference/http-server.html)
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/)
