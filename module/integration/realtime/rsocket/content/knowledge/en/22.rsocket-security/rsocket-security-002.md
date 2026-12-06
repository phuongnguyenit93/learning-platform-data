# Protecting Transport with TLS, WSS, and Certificate Verification

## Lesson Objectives

RSocket transmits data over byte-stream transports such as TCP and WebSocket. If a connection traverses an untrusted network, the transport layer must encrypt traffic and authenticate peers. For TCP, you can wrap the connection with TLS. For WebSocket, use WebSocket Secure (WSS), which is WebSocket running over TLS.

After this lesson, you will be able to:

- Distinguish RSocket TCP with TLS from RSocket running over WSS.
- Explain how the TLS handshake occurs before RSocket `SETUP`.
- Configure certificates and private keys for an RSocket server with Spring Boot.
- Configure WSS for an integrated WebFlux server and a standalone WebSocket server.
- Configure clients to trust a CA and verify hostname/SAN.
- Explain SNI, certificate chains, trust stores, and mutual TLS (mTLS).
- Inspect certificates with OpenSSL and troubleshoot common handshake errors.
- Plan certificate renewal, rotation, and private key protection.

## Which Layer Does TLS Protect in RSocket?

RSocket is an application protocol. It defines `SETUP`, request-response, fire-and-forget, stream, channel, metadata, backpressure, and other frames. TCP or WebSocket is the transport carrying RSocket bytes.

TLS establishes an encrypted channel between two peers before RSocket begins exchanging frames. Therefore, when TLS is configured properly:

- RSocket data payloads and metadata are protected while in transit over the connection.
- Routes, tokens, correlation IDs, and business contents cannot be read directly by eavesdroppers on the wire.
- TLS verifies the server's certificate so the client knows it is connecting to a trusted endpoint.
- If mTLS is enabled, the server also requires and verifies the client's certificate.

TLS does not replace business-level authentication and authorization at the RSocket layer. Server certificates prove endpoint identity at the transport layer; JWT or RSocket Authentication Metadata identifies which user or service is allowed to invoke which route.

## Comparing TCP+TLS, WS, and WSS

| Connection Type | Transport | Transport Protection | Addressing |
|---|---|---|---|
| RSocket TCP | Direct TCP | No TLS unless configured | Host and port |
| RSocket TCP+TLS | TCP wrapped in TLS | TLS handshake directly on socket | TLS host and port |
| RSocket WebSocket | HTTP Upgrade then WebSocket | No TLS if using WS | WebSocket URL |
| RSocket WSS | WebSocket over TLS | TLS protects HTTP handshake and WebSocket frames | Secure WebSocket URL |

WSS is not a different RSocket interaction type. Once the WebSocket upgrade succeeds and RSocket `SETUP` completes, the application still uses the same request-response, fire-and-forget, request-stream, and request-channel models.

For browser clients, HTTPS pages should connect to WSS endpoints. Unencrypted WS connections from an HTTPS page are typically blocked by browsers as mixed content.

## Connection Sequence with TLS

The TLS handshake completes before the two sides exchange RSocket `SETUP`. If the certificate is invalid, RSocket never gets a chance to process business routes or payloads.

~~~mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    C->>S: TCP connect
    Note over C,S: TLS ClientHello / ServerHello
    S-->>C: Server certificate chain
    C->>C: Verify CA, validity, and hostname/SAN
    opt mTLS
        C->>S: Client certificate
        S->>S: Verify CA and client identity
    end
    S-->>C: TLS handshake complete
    C->>S: RSocket SETUP (encrypted)
    S-->>C: Session ready
    C->>S: REQUEST_* and PAYLOAD (encrypted)
~~~

Key steps:

1. The client connects to the server's address and port.
2. Both sides negotiate the TLS version, cipher suite, and related parameters.
3. The server sends its certificate and required certificate chain.
4. The client verifies whether the certificate chain leads to a trusted CA.
5. The client verifies the certificate is within its validity period and the endpoint name matches the hostname the client called.
6. If mTLS is used, the server requests the client certificate and verifies it.
7. After the TLS handshake, RSocket sends `SETUP` and starts exchanging frames.

If the TLS handshake fails, investigate the trust store, hostname, validity period, certificate chain, TLS protocol, and mTLS configuration before inspecting RSocket handlers.

## Components of an X.509 Certificate

A server certificate typically contains:

- **Subject:** identity information of the entity the certificate represents.
- **Issuer:** the CA that signed the certificate.
- **Validity:** start and end timestamps of validity.
- **Subject Alternative Name (SAN):** list of DNS names or IP addresses the certificate represents.
- **Key Usage / Extended Key Usage:** permitted key usages, e.g., TLS server authentication.
- **Public key:** the public key used by peers during authentication and session key establishment.
- **Signature:** the issuer's signature confirming the certificate has not been tampered with.

The client must verify the chain from the server certificate through intermediate CAs to a trust anchor it trusts. The server should send all necessary intermediate certificates. Sending the root CA is usually unnecessary because the root is already in the client's trust store.

### SAN and Hostname Verification

The certificate must have a SAN matching the hostname used by the client:

- If the client connects to `rsocket.example.com`, the SAN needs `DNS:rsocket.example.com` or a valid wildcard per hostname rules.
- If the client connects by IP address, the certificate needs a matching IP-type SAN.
- Do not rely on Common Name (CN) as a substitute for SAN.

Two distinct checks occur:

1. **Chain validation:** the certificate is signed by a CA trusted by the client, is unexpired, and satisfies constraints.
2. **Hostname verification:** the certificate was issued for the exact host the client is calling.

Checking only the CA while skipping hostname verification can cause the client to accept a valid certificate belonging to a different host.

### SNI Does Not Replace Hostname Verification

SNI (Server Name Indication) allows the client to send the desired server name during TLS ClientHello. The server can use this name to select the appropriate certificate when multiple domains share one IP address.

SNI helps the server pick the right certificate; hostname verification helps the client confirm the presented certificate matches the server name. Both serve separate roles.

## Configuring TLS for an RSocket TCP Server in Spring Boot

Spring Boot supports SSL for the RSocket server via `spring.rsocket.server.ssl.*` properties. You can use an SSL bundle to manage certificates and private keys under a named configuration.

Example using a PEM certificate chain and private key:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        rsocket-server:
          keystore:
            certificate: file:/etc/rsocket/server-chain.pem
            private-key: file:/etc/rsocket/server-key.pem

  rsocket:
    server:
      transport: tcp
      port: 7001
      ssl:
        bundle: rsocket-server
        enabled-protocols:
          - TLSv1.3
          - TLSv1.2
~~~

In this example:

- `server-chain.pem` contains the server certificate and required intermediate certificates.
- `server-key.pem` is the corresponding private key, which must be protected as a secret.
- `spring.ssl.bundle.pem.rsocket-server` defines the trust material bundle named `rsocket-server`.
- `spring.rsocket.server.ssl.bundle` attaches the bundle to the RSocket server.
- `enabled-protocols` restricts accepted TLS versions.

Spring Boot also supports JKS or PKCS12 keystores. PEM is convenient for certificates issued by CAs or secret management systems; PKCS12 is convenient when certificates and private keys are already packaged in a keystore.

Example PKCS12 configuration:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7001
      ssl:
        key-store: file:/etc/rsocket/server.p12
        key-store-password: <LOAD_FROM_SECRET>
        key-store-type: PKCS12
        key-alias: rsocket-server
        protocol: TLS
        enabled-protocols:
          - TLSv1.3
          - TLSv1.2
~~~

Never commit keystore passwords or private keys to Git. Use a secret manager, secret mounts, or your deployment platform's secret management mechanism.

### Common RSocket Server SSL Properties

| Property | Meaning |
|---|---|
| `spring.rsocket.server.ssl.bundle` | Name of the declared SSL bundle |
| `spring.rsocket.server.ssl.certificate` | Path to PEM certificate |
| `spring.rsocket.server.ssl.certificate-private-key` | Path to PEM private key |
| `spring.rsocket.server.ssl.key-store` | Keystore containing certificate and private key |
| `spring.rsocket.server.ssl.key-store-password` | Keystore password |
| `spring.rsocket.server.ssl.key-store-type` | Keystore type, e.g., PKCS12 |
| `spring.rsocket.server.ssl.trust-store` | Trust store used to verify client certificates in mTLS |
| `spring.rsocket.server.ssl.client-auth` | Policy requiring client certificates |
| `spring.rsocket.server.ssl.enabled-protocols` | Allowed TLS versions |

Property names and capabilities depend on the Spring Boot version. Check the Common Application Properties reference for the exact version in use before deploying.

## Configuring WSS for an Integrated WebFlux Server

A Spring Boot WebFlux application can mount RSocket WebSocket onto its existing HTTP server. In this model, RSocket shares WebFlux's HTTPS listener; TLS is configured on the web server using `server.ssl.*` or an SSL bundle.

Example:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        web-server:
          keystore:
            certificate: file:/etc/rsocket/web-chain.pem
            private-key: file:/etc/rsocket/web-key.pem

  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket

server:
  port: 8443
  ssl:
    bundle: web-server
~~~

Clients connect to the secure WebSocket endpoint at:

~~~text
https://rsocket.example.com:8443/rsocket
~~~

In the Spring `RSocketRequester.Builder.websocket(URI)` API, Spring documentation illustrates secure WebSocket endpoints using a URI with the `https` scheme. Plain WebSocket clients typically express the equivalent endpoint using the `wss://` scheme.

Key prerequisites for integrated mode:

- The application must be a WebFlux reactive application.
- RSocket is mounted on the web server at `mapping-path`.
- Spring Boot supports this integration mode with Reactor Netty.
- TLS belongs to the HTTP/WebFlux listener; there is no need to open a separate RSocket TCP port.

## Configuring WSS for a Standalone WebSocket Server

If you want the RSocket WebSocket server to have its own port, set the server transport to `websocket`, and declare the port and SSL bundle under the RSocket server properties:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        rsocket-ws:
          keystore:
            certificate: file:/etc/rsocket/ws-chain.pem
            private-key: file:/etc/rsocket/ws-key.pem

  rsocket:
    server:
      transport: websocket
      port: 8443
      ssl:
        bundle: rsocket-ws
~~~

This is a dedicated embedded WebSocket listener. It does not share WebFlux's HTTPS port. When deploying, open the corresponding TCP port on firewalls, load balancers, or container services.

Do not confuse the two models:

| Model | Where TLS Is Configured | Port |
|---|---|---|
| Integrated WebFlux WSS | `server.ssl.*` or `server.ssl.bundle` | Web server's HTTPS port |
| Standalone WSS | `spring.rsocket.server.ssl.*` | RSocket server's dedicated port |
| Standalone RSocket TCP+TLS | `spring.rsocket.server.ssl.*` | RSocket's dedicated TCP port |

## RSocket TCP+TLS Client and Trust Store

The client must trust the CA that signed the server certificate. For certificates issued by public CAs, the JVM default trust store usually includes the corresponding root CA. For internal CAs or private PKIs, add that CA to the trust store or configure dedicated trust material for the client.

The example below uses Reactor Netty to create a TCP transport with TLS that trusts only the specified internal CA:

~~~java
import java.io.File;

import io.rsocket.transport.netty.client.TcpClientTransport;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.netty.tcp.TcpClient;
import reactor.netty.tcp.TcpSslContextSpec;

class SecureRSocketClientFactory {

    RSocketRequester connect(RSocketRequester.Builder requesterBuilder) {
        TcpSslContextSpec sslContext = TcpSslContextSpec.forClient()
            .configure(builder -> builder
                .trustManager(new File("certs/internal-root-ca.pem"))
                .endpointIdentificationAlgorithm("HTTPS")
            );

        TcpClient tcpClient = TcpClient.create()
            .host("rsocket.example.com")
            .port(7001)
            .secure(ssl -> ssl.sslContext(sslContext));

        return requesterBuilder.transport(
            TcpClientTransport.create(tcpClient)
        );
    }
}
~~~

Points to note:

- `trustManager(...)` specifies the CA used to verify the server certificate chain.
- `endpointIdentificationAlgorithm("HTTPS")` enables client-side hostname/SAN verification.
- `TcpClient.secure(...)` enables TLS on the TCP transport.
- `TcpClientTransport.create(tcpClient)` adapts the Reactor Netty configuration into a transport used by RSocket.
- `RSocketRequester.Builder.transport(...)` allows using the configured transport instead of the default TCP helper.

If using Netty 4.1, do not assume hostname verification is enabled by default. Netty 4.2 changed the default toward enabling endpoint verification, but declaring it explicitly keeps the configuration clear and avoids version-specific surprises.

If the server uses a public CA, the JVM default trust store can be used. If using an internal CA, do not replace the entire default trust store with a single CA if the same JVM also needs to connect to other public services; manage trust anchors appropriately for the application.

## WSS Client with RSocketRequester

For a WSS endpoint whose certificate is trusted by the JVM, a Spring client can create a requester using the secure WebSocket URI:

~~~java
import java.net.URI;

import org.springframework.messaging.rsocket.RSocketRequester;

class SecureWebSocketRequesterFactory {

    RSocketRequester connect(RSocketRequester.Builder requesterBuilder) {
        URI endpoint = URI.create(
            "https://rsocket.example.com/rsocket"
        );

        return requesterBuilder.websocket(endpoint);
    }
}
~~~

Spring Framework uses the secure URI to establish WebSocket over TLS. If the endpoint uses a public CA, the default trust store usually suffices. If the endpoint uses a private CA, configure trust material on the underlying HTTP/WebSocket client or the JVM trust store.

With a custom Reactor Netty HTTP client, SSL is configured via `HttpClient.secure(...)`; when providing a custom `SslProvider`, ensure hostname verification is enabled. Do not replace it with a trust-all manager.

In browser environments, clients connect using `wss://` URLs. The browser uses the operating system or platform certificate store and performs certificate/hostname checks during the TLS handshake.

## Mutual TLS: Authenticating Both Client and Server

Standard TLS authenticates the server to the client. Mutual TLS (mTLS) requires the client to also present a certificate so the server verifies its identity at the transport layer.

mTLS fits when services on an internal network need to authenticate each other using certificates managed by a private CA. It is often paired with application-layer authorization.

The server needs:

1. Its own certificate and private key.
2. A trust store containing CAs allowed to issue client certificates.
3. Configuration requiring client certificates.

Example using a PEM SSL bundle:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        rsocket-mtls:
          keystore:
            certificate: file:/etc/rsocket/server-chain.pem
            private-key: file:/etc/rsocket/server-key.pem
          truststore:
            certificate: file:/etc/rsocket/client-ca.pem

  rsocket:
    server:
      transport: tcp
      port: 7001
      ssl:
        bundle: rsocket-mtls
        client-auth: need
~~~

Common client authentication modes:

| Value | Behavior |
|---|---|
| `none` | Server does not request a client certificate |
| `want` | Server requests a certificate but may accept a client that does not send one |
| `need` | Client must send a valid certificate; otherwise the handshake fails |

An mTLS client must send its own certificate chain and private key. With Reactor Netty TCP:

~~~java
TcpSslContextSpec sslContext = TcpSslContextSpec.forClient()
    .configure(builder -> builder
        .trustManager(new File("certs/server-ca.pem"))
        .keyManager(
            new File("certs/client-chain.pem"),
            new File("certs/client-key-pkcs8.pem")
        )
        .endpointIdentificationAlgorithm("HTTPS")
    );
~~~

The client private key must match the client certificate and be in a format supported by Netty, typically PEM PKCS#8 as in this example.

mTLS authenticates the peer's identity at the connection level. If a connection is shared among multiple users, the client certificate does not identify the end user of each request. JWT, RSocket Authentication, or a business identity mechanism is still needed if the application requires per-user authorization.

## TLS, mTLS, and RSocket Security Solve Different Problems

| Mechanism | What Does It Verify? | Primary Protection |
|---|---|---|
| One-way TLS | Client verifies server | Encryption, data integrity, and server authentication |
| mTLS | Both sides verify each other's certificates | Encryption and transport-level service/client identity authentication |
| RSocket Authentication | Requester's identity or credentials | Authentication at the RSocket layer |
| RSocket Authorization | Permission to perform an operation or access a route | Business access control |

TLS protects all bytes on the transport, including RSocket metadata and data. RSocket Security can authenticate at `SETUP` or per request depending on the connection model. If a connection is shared by multiple users, per-request authentication is usually more appropriate than binding a single user token to the whole connection.

## Inspecting Certificates Before Deployment

You can use OpenSSL to inspect certificate details:

~~~bash
openssl x509 -in server-chain.pem -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
~~~

Check:

- Whether Subject and Issuer are correct.
- Whether the certificate has expired or is not yet valid.
- Whether SAN contains the DNS name or IP address the client uses.
- Whether Extended Key Usage permits TLS server authentication.

Test the TLS handshake against an RSocket TCP server:

~~~bash
openssl s_client \
  -connect rsocket.example.com:7001 \
  -servername rsocket.example.com \
  -CAfile internal-root-ca.pem \
  -verify_hostname rsocket.example.com \
  -verify_return_error
~~~

Parameters:

- `-connect` selects host and port.
- `-servername` sends SNI so the server picks the certificate.
- `-CAfile` specifies the CA used to verify the chain.
- `-verify_hostname` verifies the endpoint name.
- `-verify_return_error` causes verification errors to be returned explicitly.

This command tests the TLS handshake. It does not send RSocket `SETUP` or call business routes. After TLS succeeds, use an RSocket client to test `SETUP` and end-to-end requests.

For WSS, you can test TLS on the HTTPS port by invoking OpenSSL against that port in the same way. Then use a WebSocket/RSocket client to verify HTTP Upgrade, WebSocket subprotocol, and RSocket `SETUP`.

## Inspecting the Java Trust Store

You can view trust store contents:

~~~bash
keytool -list -v -keystore client-truststore.p12 -storetype PKCS12
~~~

Add an internal CA to the trust store:

~~~bash
keytool -importcert \
  -alias internal-root-ca \
  -file internal-root-ca.pem \
  -keystore client-truststore.p12 \
  -storetype PKCS12
~~~

If the application uses this trust store via JVM system properties, configure it at startup:

~~~bash
-Djavax.net.ssl.trustStore=/etc/rsocket/client-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<LOAD_FROM_SECRET>
~~~

These JVM properties affect clients using the default JSSE trust manager in the process. For applications connecting to multiple different systems, dedicated SSL bundles or per-client trust stores isolate trust policies better.

## Common TLS Errors and How to Investigate

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| `PKIX path building failed` | Client does not trust CA, missing intermediate, or invalid chain | Check trust store and the full chain sent by the server |
| `No subject alternative DNS name` | SAN does not match hostname called by client | Reissue certificate with the correct DNS SAN |
| `CertificateExpiredException` | Certificate expired | Renew and deploy new certificate |
| `NotBefore` not yet effective | Wrong system clock or certificate not yet valid | Sync clock and check validity dates |
| `unknown_ca` during mTLS | Server does not trust the CA that issued the client certificate | Check server-side trust store |
| `bad_certificate` | Client certificate invalid, does not match private key, or missing chain | Check key pair, EKU, chain, and validity |
| `handshake_failure` | Incompatible TLS version, cipher, SNI, or mTLS settings | Enable appropriate TLS logs and inspect both sides' configurations |
| TCP connects but RSocket `SETUP` fails | TLS passed, but RSocket MIME types, protocol, or setup are incompatible | Check RSocket client/server after TLS |
| WSS TLS succeeds but WebSocket Upgrade fails | Wrong path, proxy doesn't support Upgrade, or subprotocol mismatch | Check mapping path, reverse proxy, and handshake |

Do not fix certificate errors by disabling certificate checks, bypassing hostname verification, or using a trust-all trust manager. Fix the actual trust chain, SAN, key pair, or TLS configuration.

## TLS Termination at a Reverse Proxy

In deployment environments, TLS may terminate at a load balancer or reverse proxy:

~~~mermaid
flowchart LR
    C[Client] -->|WSS / TLS| P[Load balancer / Proxy]
    P -->|RSocket over WS or TCP| A[Spring Boot application]
~~~

When a proxy terminates TLS:

- The client verifies the proxy's certificate, not the backend certificate.
- The hop from proxy to application may be plaintext unless further TLS is configured.
- If end-to-end encryption between proxy and backend is required, configure TLS or mTLS for the internal hop.
- The proxy must support WebSocket Upgrade and long-lived connections.
- If using raw RSocket TCP, the proxy must support TCP pass-through or TCP proxying; standard HTTP reverse proxies do not inherently understand RSocket TCP.

Document trust boundaries clearly in the architecture. WSS from client to proxy does not automatically encrypt the proxy-to-backend segment.

## Certificate Renewal and Rotation

Certificates have expiration dates. Operational procedures must prevent expired certificates from disrupting all clients simultaneously.

A safe rotation procedure typically includes:

1. Monitor expiration dates of server and client certificates.
2. Generate a new key pair and issue a new certificate with matching SAN/EKU.
3. If changing CAs, deploy the new trust anchor to clients before the server swaps certificates.
4. Maintain an overlap period accepting both old and new CAs when migrating.
5. Deploy the new certificate chain to the server.
6. Restart or reload the SSL context depending on version capabilities and configuration.
7. Test handshake, hostname verification, mTLS, and RSocket `SETUP`.
8. Revoke or remove the old trust anchor once all peers have migrated.

Private keys must be managed as secrets: restrict read permissions, never commit to repositories, never write to logs, and never bake into public container images. With mTLS, maintain processes for issuing, revoking, and replacing certificates for both clients and servers.

## Testing Transport Security

An integration test suite should cover:

1. Client connects successfully with a valid certificate and hostname matching SAN.
2. Client rejects a certificate issued by an untrusted CA.
3. Client rejects an expired or not-yet-valid certificate.
4. Client rejects a certificate whose SAN does not match the hostname.
5. Server rejects a client without a certificate when mTLS uses `need`.
6. Server rejects a client certificate issued by an untrusted CA.
7. A valid mTLS client can complete the handshake.
8. WSS performs HTTP Upgrade on the correct path and subsequently succeeds at RSocket `SETUP`.
9. Certificate rotation does not break client verification.
10. TLS failures are distinguished from RSocket route or business errors.

In local tests, dedicated test CAs and self-signed certificates may be used. Never ship test CAs or trust-all configurations to production.

## Deployment Checklist

Before bringing RSocket TCP+TLS or WSS to production, answer:

1. Is the transport TCP+TLS, standalone WSS, or WebFlux-integrated WSS?
2. Is TLS terminated at Spring Boot or at a reverse proxy?
3. Does the server certificate include the complete intermediate chain?
4. Does the SAN match the exact hostname or IP the client uses?
5. Does the client have a trust store containing the valid CA?
6. Is hostname verification enabled?
7. Is SNI sending the correct domain name when needed for certificate selection?
8. Is mTLS required, and which trust store does the server use to verify clients?
9. Are RSocket Authentication and Authorization configured separately as needed?
10. Are certificate expiration monitoring, rotation procedures, and handshake tests in place?

TLS secures RSocket TCP connections; WSS secures RSocket over WebSocket. Clients must verify both the CA chain and hostname/SAN, while mTLS adds client certificate authentication at the transport layer. By cleanly separating TLS, RSocket Security, and business authorization while managing the certificate lifecycle carefully, realtime systems can protect data and peer identities throughout the connection lifecycle.

## References

- [Spring Boot Reference: RSocket server auto-configuration](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot Reference: SSL bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [Spring Boot 3.5: Common Application Properties — RSocket SSL](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Framework Reference: RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Reactor Netty Reference: TCP Client SSL/TLS](https://projectreactor.io/docs/netty/release/reference/tcp-client.html)
- [Reactor Netty Reference: TCP Server SSL/TLS](https://projectreactor.io/docs/netty/release/reference/tcp-server.html)
- [Netty API: SslContextBuilder and endpoint identification](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html)
- [Spring Security Reference: RSocket Authentication](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
