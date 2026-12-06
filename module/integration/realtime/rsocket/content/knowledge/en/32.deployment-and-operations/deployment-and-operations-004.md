# Configuring TLS, Certificate Management, and Rotating Secrets

RSocket creates connections that can live for a long time and carry multiple interaction types: request-response, fire-and-forget, request-stream, and request-channel. Therefore, protecting connections starting at the transport layer is a foundational operational requirement. TLS encrypts data in transit, authenticates the server, and, when needed, authenticates the client as well using mutual TLS (mTLS). Certificates and private keys must be provisioned, distributed, rotated, and revoked as operational assets with clear lifecycles.

This lesson focuses on Java/Spring Boot services using RSocket over TCP or WebSocket. The two transport types have different TLS termination points, yet both require managing trusted CAs, verifying hostnames, protecting private keys, handling certificate replacement, and testing failure cases. TLS protects the transport channel; the application must still authenticate users, authorize routes, and protect metadata or tokens at the protocol level.

## 1. Where Does TLS Sit in an RSocket Connection?

TLS establishes an encrypted channel before RSocket exchanges frames. During the handshake, both sides negotiate the TLS version and cipher suite, validate certificates per configuration, and derive session keys. With standard one-way TLS, the client verifies the server's certificate. With mTLS, the server also requests and verifies the client's certificate.

| Transport Type | TLS Termination Point | Operational Considerations |
| --- | --- | --- |
| RSocket TCP | TLS wraps the TCP connection before RSocket frames are exchanged | Configure TLS directly on TCP client/server or at a TLS-terminating device; load balancers must support TCP pass-through if TLS terminates at the application |
| RSocket WebSocket over `wss://` | TLS protects the HTTPS/WebSocket connection and the HTTP Upgrade handshake | Certificates are typically configured at the web server or ingress; preserve the WebSocket path, Upgrade, timeouts, and proxy policy |

With TCP, the client connects to a TLS-protected RSocket TCP endpoint. There is no outer HTTP handshake. With WSS, the client starts with HTTPS and then upgrades the connection to WebSocket; RSocket frames are carried inside WebSocket. If the ingress terminates TLS, the hop from ingress to application may continue using TLS or reside inside a controlled private network. Do not assume that TLS at the ingress automatically means the entire internal network path is encrypted.

The diagram below illustrates the two common paths:

```mermaid
flowchart LR
    C1[RSocket client] -->|TCP + TLS| S1[RSocket server]
    C2[RSocket client] -->|HTTPS handshake + WebSocket Upgrade| I[Ingress / Web server]
    I -->|Internal WebSocket or re-encrypted TLS| S2[RSocket handler]
```

Choose the TLS termination point based on trust boundaries. Terminating at the application gives the application direct control over certificates and enables mTLS verification. Terminating at the ingress centralizes certificate issuance and TLS configuration, but client identity from a certificate is only usable by the application if the proxy forwards the authenticated identity over a trusted internal channel. When both the proxy and backend authenticate each other with TLS, configure both directions explicitly.

## 2. Distinguishing Keystore and Truststore

These two stores serve different purposes:

| Store | Primary Contents | Typically Used By |
| --- | --- | --- |
| Keystore | Private key and corresponding certificate chain representing the endpoint's own identity | Server presenting its certificate; client presenting a client certificate when using mTLS |
| Truststore | CA certificates or trusted certificates used to verify peers | Client verifying server; server verifying client in mTLS |

The server keystore must contain the private key matching the leaf certificate and the intermediate chain to send to the peer. The truststore typically contains root CAs or internal CAs authorized to issue peer certificates. Never put private keys in a truststore. Never use a trust-all setting or disable certificate verification to work around environment errors; doing so reduces TLS to an encrypted channel without identity verification.

Prefer the PKCS#12 format (`.p12` or `.pfx`) for modern Java systems. JKS still appears in legacy systems, but new ones should not be created without a compatibility reason. Protect the store file, store password, and backups. A keystore password is only one layer of data-at-rest protection; file permissions, secret manager access, and process execution privileges must still be restricted.

A few `keytool` commands illustrating store preparation:

```bash
# Generate a key pair and initial CSR for testing environments.
# Production environments should obtain certificates from an organization-approved CA.
keytool -genkeypair \
  -alias rsocket-server \
  -keyalg RSA -keysize 3072 \
  -storetype PKCS12 \
  -keystore server.p12 \
  -dname "CN=rsocket.example.com" \
  -ext "SAN=dns:rsocket.example.com" \
  -validity 90

# Create a truststore and import the CA used to verify peers.
keytool -importcert \
  -alias internal-ca-2026 \
  -file internal-ca.pem \
  -storetype PKCS12 \
  -keystore truststore.p12

# Inspect aliases, validity dates, and certificate chains in the store.
keytool -list -v -storetype PKCS12 -keystore server.p12
```

The key pair generation command above only demonstrates store operations. In practice, generate a CSR, submit it to an approved internal or public CA, receive a certificate with the appropriate SAN, and import the leaf and intermediate certificates in the proper chain order. Do not use quickly generated self-signed certificates as production identities without a managed trust and trust-anchor distribution process.

Server certificates must include a Subject Alternative Name (SAN) containing the DNS name or IP address the client actually uses to connect. Do not rely on Common Name (CN) in place of SAN. Verify the appropriate Extended Key Usage (`serverAuth` for servers, `clientAuth` for clients) and ensure the server sends all intermediate certificates. A certificate with a valid signature can still fail the handshake if it lacks SANs, has the wrong key usage, or omits intermediates.

## 3. Enabling TLS for RSocket TCP

With RSocket TCP running on Reactor Netty, you can configure an `SslContext` on `TcpServer` and `TcpClient`, then pass the configured transport into the RSocket server or connector. The examples below illustrate configuration structure; file paths, passwords, and secret loading must come from the deployment environment.

### 3.1. One-Way TLS on the Server

```java
SslContext serverContext = SslContextBuilder
    .forServer(serverCertificateChainFile, serverPrivateKeyFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();

TcpServer secureTcpServer = TcpServer.create()
    .secure(ssl -> ssl.sslContext(serverContext));

RSocketServer.create()
    .acceptor(applicationAcceptor)
    .bind(TcpServerTransport.create(secureTcpServer))
    .block();
```

The server presents its certificate and proves possession of the private key during the handshake. Only enable TLS versions still permitted by your organization's security policy; the example above restricts to TLS 1.2 and 1.3. Netty/Reactor Netty versions, TLS providers, and deployment settings can affect exact APIs, so verify against the library version in use.

### 3.2. Client TLS and Hostname Verification

The client must trust the CA that issued the server certificate and verify the endpoint it connects to. Verifying only the certificate chain without hostname verification can still allow connecting to a different server holding a certificate issued by the same CA.

```java
SslContext clientContext = SslContextBuilder
    .forClient()
    .trustManager(serverCaCertificateFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();

TcpClient secureTcpClient = TcpClient.create()
    .secure(ssl -> ssl
        .sslContext(clientContext)
        .handlerConfigurator(sslHandler -> {
            SSLEngine engine = sslHandler.engine();
            SSLParameters parameters = engine.getSSLParameters();
            parameters.setEndpointIdentificationAlgorithm("HTTPS");
            engine.setSSLParameters(parameters);
        }));

RSocket client = RSocketConnector.create()
    .connect(TcpClientTransport.create(secureTcpClient))
    .block();
```

`HTTPS` here is the endpoint identification algorithm name used by JSSE; it can be used to enforce hostname verification for a non-HTTP TCP TLS channel. Exact configuration depends on the Reactor Netty version and how `SSLEngine` is constructed. Test with a certificate whose SAN does not match the hostname to confirm the client rejects the connection. Do not infer that hostname verification is enabled just because the client loaded the truststore successfully.

If connecting by DNS name, the certificate must have a matching DNS SAN. If connecting directly by IP, the certificate must have a matching IP SAN. When using a proxy or service discovery, determine which hostname the TLS client actually verifies and keep SNI aligned with that endpoint.

## 4. Enabling TLS for RSocket over WebSocket (`wss://`)

With WebSocket, TLS is typically configured at the HTTP server or ingress serving the WebSocket endpoint. Example Spring Boot configuration with the WebSocket transport:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket

server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/rsocket-server.p12
    key-store-type: PKCS12
    key-store-password: ${RSOCKET_KEYSTORE_PASSWORD}
```

This is an example for a Spring Boot application whose embedded web server handles TLS. Property names and mTLS capabilities may vary depending on the Spring Boot version, web server, and RSocket deployment model. If TLS terminates at the ingress, certificates must be configured at the ingress; the application must be protected by internal TLS or an appropriate network boundary and proxy authentication. Do not blindly configure TLS in two places when the ingress is already the TLS termination point.

The client connects via a `wss` URI to the exact mapping path:

```java
URI endpoint = URI.create("wss://rsocket.example.com/rsocket");

RSocket client = RSocketConnector.create()
    .connect(WebsocketClientTransport.create(endpoint))
    .block();
```

The WebSocket client must also use the truststore/SSL context matching its WebSocket transport library and keep hostname verification enabled. Do not use options that skip hostname verification in production configurations. If WSS passes through a reverse proxy, verify the proxy allows HTTP Upgrade, forwards the right `Host` and path, does not buffer or unexpectedly close long-lived connections, and has idle timeouts compatible with RSocket keepalives.

A successful WebSocket Upgrade test only confirms the WebSocket layer. It does not prove RSocket SETUP, metadata, routes, or interaction models work. Add a smoke test using a real RSocket client to verify the protocol handshake and at least one meaningful request.

## 5. Mutual TLS and Client Identity

In mTLS, the server requires the client to present a certificate. The server validates the client certificate chain against its own truststore, validity dates, key usage, and revocation policy if CRL or OCSP is deployed. Simultaneously, the client verifies the server certificate just as in one-way TLS.

Example mTLS configuration for RSocket TCP with Netty:

```java
SslContext serverMtlsContext = SslContextBuilder
    .forServer(serverCertificateChainFile, serverPrivateKeyFile)
    .trustManager(clientCaCertificateFile)
    .clientAuth(ClientAuth.REQUIRE)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();

SslContext clientMtlsContext = SslContextBuilder
    .forClient()
    .trustManager(serverCaCertificateFile)
    .keyManager(clientCertificateFile, clientPrivateKeyFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();
```

A server configured with `ClientAuth.REQUIRE` rejects clients that fail to supply a valid certificate. `OPTIONAL` mode is only appropriate when there is a clear business reason and the application safely handles missing certificates. Do not confuse `OPTIONAL` with mandatory client authentication.

Once the handshake succeeds, the TLS layer holds the peer identity from the client certificate. The application must map that identity to a principal or stable workload identifier, for example based on a SAN URI/DNS following organizational conventions. Avoid using free-form CN strings as authorization keys. Authorization still happens at the application layer: which client can call which route, send which metadata types, and access which resources.

TLS does not automatically turn every certificate field into a Spring Security `Principal`. Peer certificate information from the transport or web server must be integrated into the security context in a framework-supported way. With WSS where TLS terminates at the ingress, the backend does not see the original TLS session. If the ingress forwards identity via a header, external client-supplied headers must be stripped, only trusted ingresses may set that header, the ingress-backend path must be protected, and the sender must be verified. If these conditions cannot be guaranteed, do not use that header as identity proof.

Workload identity certificates do not replace user tokens or user authentication mechanisms when a single connection serves multiple end users. An mTLS connection typically proves the identity of the application or device holding the private key; end-user identity may need to be passed in metadata and verified separately. Never place private keys or passwords inside RSocket metadata.

## 6. Managing Secrets and Private Keys

Secrets in this context include private keys, keystore/truststore passwords, secret manager credentials, application tokens or credentials, and sometimes internal CA materials. Public certificates are not secret, though their integrity and issuing source must still be controlled.

Operational principles to apply:

- Store private keys and passwords in an approved secret manager or deployment platform secret mechanism. Use workload identity or equivalent authorization so the application retrieves only the secrets it needs.
- Never commit `.p12`, `.pfx`, private keys, passwords, or tokens to Git; never embed them in Docker images, build artifacts, logs, traces, exception messages, or unprotected tickets.
- Apply least privilege: only the process that needs a secret may read it; mount read-only when appropriate; restrict who can read, download, back up, and rotate secrets.
- Separate development, staging, and production environments. Never reuse private keys or passwords across environments.
- Encrypt secrets at rest and in transit; enable audit logging for read, create, update, and revoke operations. Have an incident procedure if a secret is compromised.
- Never pass passwords via command-line arguments if the OS or tooling can record process arguments. Prefer secret files, file descriptors, or supported secret manager integrations.
- Do not dump full TLS configurations or secret contents to logs on startup. Log aliases, secret versions, or certificate fingerprints only as needed for diagnostics.

Environment variables are convenient for configuration, but have limitations: values are typically inherited at process startup and do not automatically update inside a running process. If a secret is updated in the secret manager while the application only reads environment variables at startup, the application continues using the old value until restarted. Secret volumes updated by the platform also do not guarantee the application reloads files automatically. There must be a tested reload mechanism or a controlled rolling restart.

Decouple secret lifecycles from certificate lifecycles where possible. For example, keystore passwords can be rotated independently; application tokens should support overlapping validity windows for two credentials; private keys must be replaced on schedule or upon suspected compromise. Every rotation must record the version, timestamp, operator, and verification result.

## 7. Rotating Certificates Without Downtime

RSocket often maintains long-lived connections. Certificates are verified during the TLS handshake; an already-established connection does not automatically recheck a new certificate when files on disk change. Therefore, replacing certificate files alone does not guarantee running connections are using the new identity. Truststores, servers, clients, and reconnect workflows must all be coordinated.

### 7.1. Rotating a Leaf Certificate Under the Same CA

When the new certificate is issued by the same CA and clients already trust that CA, the workflow typically involves:

1. Generate a new private key and CSR; obtain the new certificate with the right SAN, EKU, and validity. Verify the intermediate chain and that the private key matches the certificate's public key.
2. Push the new certificate and private key to the secret manager as a new version. Verify read permissions, format, and password with an independent check process.
3. Update servers via a rolling deployment or a supported TLS reload mechanism. Each new instance must pass readiness checks before old instances stop accepting new connections.
4. Open new RSocket connections from clients and verify the new certificate at the endpoint. Monitor handshake failures, reconnects, SETUP errors, and live traffic.
5. Drain old connections within the allowed window. Clients must retry with backoff and jitter; the server must stop accepting new connections before closing old ones at the drain deadline.
6. After confirming no instances or connections still depend on the old certificate, revoke or retire the old certificate per CA policy.

### 7.2. Rotating a CA

Replacing a CA carries higher risk because peers must trust the new CA before receiving new certificates. Use an overlapping trust phase:

```mermaid
flowchart TD
    A[Issue new CA or chain] --> B[Distribute trust bundle containing old and new CAs]
    B --> C[Confirm all clients and servers loaded the new bundle]
    C --> D[Deploy leaf certificates signed by the new CA]
    D --> E[Reconnect and verify handshakes across all flows]
    E --> F[Drain old connections and observe stability]
    F --> G[Remove old CA from trust bundle]
```

Do not remove the old CA from truststores before all endpoints have moved to the new chain and old connections have been handled. During the overlap window, the truststore can hold both old and new CAs; issuance policies must still restrict which CAs are authorized to issue identities for each service.

### 7.3. Rotating mTLS Client Certificates

With mTLS, the server must trust the new CA issuing client certificates before clients switch to those certificates. Update the server trust bundle first, then rotate client certificates by workload group. Verify that the new principal/SAN still maps to the expected permissions. Once all clients have migrated and old connections have drained, remove the old CA or certificate from the trust policy. If a client can hold connections for a long time, set a maximum connection age or schedule reconnects to complete the transition.

### 7.4. Zero-Downtime Deployment

A safe procedure requires these conditions:

- At least one instance remains ready to serve throughout the rolling update; readiness reflects actual ability to accept RSocket connections.
- Old instances can stop accepting new connections, allow in-flight requests to finish within a defined drain window, and close remaining connections at the deadline.
- Clients handle `onClose`, transport errors, and timeouts; reconnect using exponential backoff and jitter to avoid a thundering herd.
- In-flight interactions have clear recovery policies. Request-response calls can retry if idempotent; streams or channels may need application-level resume/checkpointing. Do not assume reconnecting automatically restores every frame or side effect already sent.
- Maintain compatibility during transitions: old/new trust bundles coexist, and new endpoints are ready before old ones are removed.
- Monitor TLS errors, connection counts, reconnect counts, request success rates, and latency throughout the rollout. Define pause or rollback criteria if metrics breach operational thresholds.

With WSS, an ingress may support reloading certificates without restarting the backend, yet open WebSocket connections still use the old TLS session. If you must guarantee all connections switch to the new certificate, drain or close old WebSockets in a controlled manner. With TCP TLS terminating directly at the application, check whether the library and listener management support reloading `SslContext`. If not, rolling replacement is usually easier to control than mutating files in place.

## 8. Verifying Certificates and Connections from the Operations Environment

Inspect certificate files before deploying:

```bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

Verify the TLS handshake to a TCP endpoint:

```bash
openssl s_client \
  -connect rsocket.example.com:7000 \
  -servername rsocket.example.com \
  -CAfile internal-ca.pem \
  -verify_return_error \
  -showcerts
```

For mTLS, add the provisioned client certificate and private key:

```bash
openssl s_client \
  -connect rsocket.example.com:7000 \
  -servername rsocket.example.com \
  -CAfile server-ca.pem \
  -cert client.crt \
  -key client.key \
  -verify_return_error
```

You can force individual TLS versions with `-tls1_2` or `-tls1_3` to confirm compatibility policies. `openssl s_client` checks the TLS handshake and certificate chain; it does not send RSocket SETUP or verify routes. Follow this step with a smoke test using a real RSocket client.

For WSS, use a WebSocket tool to verify DNS, TLS, and HTTP Upgrade on the exact path, then use an RSocket client to verify the protocol. A plain WebSocket tool may not construct valid RSocket frames. If TLS terminates at the ingress, test both the public endpoint and the ingress-to-backend connection according to the trust model.

## 9. Security and Operational Test Matrix

Do not test only the happy path. Negative tests confirm the system genuinely rejects invalid identities or misconfigurations.

| Case | Expected Outcome | Layer to Verify |
| --- | --- | --- |
| Valid server certificate, matching SAN, trusted CA | TLS handshake succeeds | TCP TLS or WSS |
| Server certificate issued by untrusted CA | Client rejects handshake | Client truststore |
| Hostname does not match SAN | Client rejects connection | Endpoint identification / hostname verification |
| Certificate expired or not yet valid | Handshake fails | System clock and validity check |
| Missing intermediate certificate | Client fails to build chain and rejects per policy | Server/proxy chain configuration |
| Client sends no certificate under required mTLS | Server rejects handshake | `ClientAuth.REQUIRE` or equivalent |
| Client sends certificate issued by disallowed CA | Server rejects handshake | Server truststore and trust policy |
| Client certificate has wrong EKU or unmapped identity | Rejected per authentication/authorization policy | TLS validation and application security |
| CA rotation during overlap phase | Both old and new certificates work in transition window | Trust bundle and rollout |
| Old CA removed after migration | Old certificates rejected; new certificates work | Post-rollout truststore |
| Instance restart or connection closed during rollout | Client reconnects with backoff; requests follow retry policy | RSocket lifecycle and resilience |
| WebSocket Upgrade wrong path or proxy strips Upgrade | WSS connection fails clearly | Ingress, web server, and mapping path |

Integration tests should cover both TCP TLS and WSS if production uses both. For each transport type, verify RSocket SETUP, request-response, fire-and-forget, needed stream/channel flows, `onClose` handling, timeouts, and reconnects. Confirm TLS errors are distinguishable from route authentication or business errors so operations can diagnose root causes accurately.

## 10. Monitoring and Troubleshooting

Track these signals, labeled by endpoint, transport, and certificate version without exposing secrets:

- Successful/failed TLS handshakes, failure reasons, and negotiated TLS versions.
- Active RSocket connections, new connections, closed connections, reconnects, and drain duration.
- Remaining time until expiration for server and client certificates; alert ahead of expiry per organizational SLA.
- SETUP success rate, route errors, timeouts, failed requests, and latency by interaction model.
- Secret/certificate version active on each instance, reload timestamps, and reload outcomes.

When a handshake fails, check in order: system clock; DNS and the actual hostname the client connects to; SAN and certificate validity; issuer and intermediate chain; truststore loaded by the process; EKU; mTLS policy; permitted TLS versions and ciphers; and finally proxy or load balancer configuration. Never work around errors by disabling certificate verification. Collect TLS logs at an appropriate level, avoiding prolonged sensitive tracing or logging private keys, passwords, or tokens.

Common symptoms and checks:

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `PKIX path building failed` | Missing trusted CA or missing intermediate | Inspect chain sent by server and truststore used by client |
| Hostname verification failed | SAN does not match DNS/IP used by client | Reissue certificate with correct SAN; verify SNI and service discovery |
| `bad_certificate` or client certificate handshake alert | Client sent no certificate, untrusted chain, or wrong EKU | Check key manager, client certificate, trust policy, and EKU |
| Only some instances fail handshakes after rollout | Instances use different secret/trust bundle versions or did not reload | Compare certificate fingerprints/secret versions and rollout status per instance |
| Old connections stay alive after replacing certificate files | TLS session was established before file replacement | Actively drain/reconnect per rotation plan |
| WSS 400/404/502 errors or early close | Wrong mapping path, Upgrade not proxied, timeout, or unhealthy backend | Check HTTP Upgrade, routes, timeouts, and backend health |

## 11. Short Runbook for a Certificate Rotation

Before rotating, operators confirm the new certificate has valid SAN/EKU/dates, a complete chain, matching private key, and that the secret has been distributed to the target workloads. If rotating a CA, confirm the new trust bundle is present on all peers before switching leaf certificates.

During rollout, update instances in batches, wait for readiness, open a new RSocket connection, and verify both the handshake and a business request. Monitor handshake failures, reconnects, request errors, and latency. Proceed to the next batch only when metrics stay within defined thresholds. On error, pause the rollout, retain the overlapping trust bundle, and roll back to the previous certificate/secret version if the old certificate is still valid.

After rollout, verify all instances use the new certificate fingerprint or version; drain old connections by the deadline; re-verify with a production-like client; only then revoke the old certificate or remove the old CA. Record the timestamp, old/new versions, operator, test results, and any exceptions to monitor.

TLS, certificates, and secrets are part of the RSocket connection lifecycle. Correct configuration is only the starting point: the system must verify identity on both sides where appropriate, control access to private keys, roll out trust bundles with an overlap phase, drain long-lived connections, and test rejection scenarios. When these steps are embedded into release workflows and runbooks, certificate rotation can proceed smoothly without disrupting realtime services.
