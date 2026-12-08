# Securing Connections with TLS and Hostname Verification

TLS protects data in transit over the network through encryption, integrity checks, and peer identity authentication. For a Netty application, adding SslHandler to the pipeline is only part of the configuration. The client must also trust the server's certificate chain and verify that the certificate was issued for the exact hostname the application intends to connect to.

This lesson builds a secure TCP connection using Netty 4.1 and Java 11 or later, explaining how to configure client/server, monitor the TLS handshake, test certificate errors, and handle common issues. The examples use the JDK TLS API to clearly demonstrate hostname verification; if an application selects a native OpenSSL provider, confirm the Netty/provider version supports the same endpoint verification mechanism before deploying.

## 1. Protection Goals and Verification Layers

A properly configured TLS session provides three key properties:

- **Confidentiality:** application data is encrypted in transit, limiting third parties from reading content.
- **Integrity:** TLS records are protected to detect unauthorized tampering.
- **Peer authentication:** the client can verify the server via digital certificates; the server can also verify the client when using mutual TLS (mTLS).

TLS does not replace user authentication, business authorization, or input validation. A valid certificate for api.example.com proves the peer holds the corresponding TLS identity along a trust chain; it does not prove the API caller has permission to read a specific account.

When verifying a server, the client must perform two independent checks:

| Check | Question to Answer | Component Usually Performing It |
|---|---|---|
| Certificate chain verification | Does the certificate chain back to a trusted CA, is it unexpired, and is it valid for this purpose? | TrustManager |
| Hostname verification | Does the certificate represent the exact hostname the client intends to connect to? | Endpoint identification of the TLS engine |

Checking only the certificate chain is not enough. A valid certificate for other.example.com can still be signed by a trusted CA, yet must not be accepted to impersonate api.example.com. Conversely, merely comparing the hostname against a string in the certificate while ignoring the trust chain does not provide secure authentication either.

Hostname is normally checked against the **Subject Alternative Name (SAN)** field. For a DNS hostname, the certificate needs a matching DNS SAN. For an IP address, the certificate needs a matching IP SAN; a DNS SAN containing the string 127.0.0.1 does not substitute for an IP SAN. A wildcard such as *.example.com only matches according to TLS wildcard rules and must not be assumed to match arbitrary subdomain depths.

## 2. Where Does TLS Sit in a Netty Pipeline?

Netty represents a connection as a Channel and processes data through a chain of ChannelHandlers. SslContext holds reusable TLS configuration; each connection requires its own SslHandler to manage TLS state, handshake, and encryption/decryption for that channel.

Place SslHandler before handlers that process the application protocol:

- Inbound data travels from the head of the pipeline to the tail. SslHandler receives encrypted TLS bytes, processes records, and forwards plaintext to the frame decoder or next handler.
- Outbound data travels backward from the data-emitting handler toward the head. Encoders produce application protocol data, and SslHandler encrypts it before writing to the socket.

~~~mermaid
flowchart LR
    A["TCP socket"] -->|"TLS records"| B["SslHandler"]
    B -->|"plaintext"| C["Frame decoder"]
    C --> D["Application handler"]
    D -->|"application message"| E["Frame encoder"]
    E --> F["SslHandler"]
    F -->|"encrypted TLS records"| A
~~~

Therefore, a typical TCP pipeline has the order:

1. SslHandler
2. Frame decoder and protocol decoders.
3. Protocol encoders.
4. Business handler.

Do not decrypt TLS again inside application handlers. Downstream of SslHandler, subsequent handlers work with plaintext data formatted per the application protocol. ByteBuf ownership rules still apply: release exactly once when the handler is responsible for freeing; if passing a buffer to an async task after the callback ends, manage reference counts properly.

## 3. Creating a Client TLS Context

Create SslContext once during application startup and reuse it across multiple connections. Creating a context involves loading certificates, keys, and provider settings; do not repeat this on every request or on the event loop.

The example below uses the JVM's default truststore. The trust manager checks server certificate chains against the CAs trusted by the runtime:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.security.KeyStore;
import javax.net.ssl.TrustManagerFactory;

TrustManagerFactory trustManagerFactory =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());

// null instructs the provider to use the JVM's default truststore.
trustManagerFactory.init((KeyStore) null);

SslContext clientSslContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .trustManager(trustManagerFactory)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

If the system uses an internal CA, load the organization-managed CA or truststore and pass it to trustManager(...). Do not arbitrarily add an individual server's certificate into a shared truststore without clearly defining the trust model. Trusting a root CA has a broader scope than trusting a single certificate.

The example restricts protocols to TLS 1.3 and TLS 1.2. Only enable versions supported by the running JDK and provider. In production environments, prefer the provider's secure default configuration for cipher suites; only specify an explicit cipher list when compatibility requirements or evaluated security policies demand it.

## 4. Enabling Hostname Verification Per Connection

When creating a client handler, pass the service hostname the application expects. This is the identity to verify in the certificate. It may differ from the IP address used by the network layer to open the socket, such as when DNS resolves to an internal IP.

With the JDK SSLEngine, set the endpoint identification algorithm to HTTPS to instruct the engine to verify endpoint identity during the handshake:

~~~java
import io.netty.buffer.ByteBufAllocator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLEngine;

static SslHandler newVerifiedClientHandler(
        SslContext context,
        ByteBufAllocator allocator,
        String expectedHost,
        int port) {

    // expectedHost is the service hostname to verify,
    // not necessarily the IP the socket connected to.
    SslHandler sslHandler =
            context.newHandler(allocator, expectedHost, port);

    SSLEngine engine = sslHandler.engine();
    SSLParameters parameters = engine.getSSLParameters();

    // Enable endpoint identity verification during the TLS handshake.
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    engine.setSSLParameters(parameters);

    return sslHandler;
}
~~~

Set endpoint identification before the channel begins the handshake. In this example, SslProvider.JDK grounds behavior directly in JSSE's endpoint identification mechanism. If switching to a native provider, verify via integration tests that the provider actually enforces hostname verification with the corresponding configuration; never assume that passing expectedHost to newHandler automatically enables hostname verification.

expectedHost also supplies the TLS engine with peer info needed for SNI when applicable. SNI tells the server which hostname the client is requesting so the server can select the right certificate or virtual host. SNI and hostname verification serve two distinct purposes: SNI helps server-side configuration selection, while hostname verification decides whether the client accepts the identity in the certificate.

If the client connects to 192.0.2.10 but the service is published as api.example.com, use api.example.com as expectedHost and keep the IP address in the socket connection setup. Do not replace expectedHost with the IP merely because DNS has already been resolved. If the application genuinely uses an IP address as the service identity, the certificate must contain an exact matching IP SAN.

## 5. Attaching SslHandler to the Client Pipeline

The following example shows the placement of the TLS handler in a TCP client using 4-byte length-prefixed frames:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslHandler;

ChannelInitializer<SocketChannel> initializer =
        new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        SslHandler sslHandler = newVerifiedClientHandler(
                clientSslContext,
                channel.alloc(),
                "api.example.com",
                443);

        channel.pipeline().addLast("tls", sslHandler);
        channel.pipeline().addLast(
                "frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        1_048_576, 0, 4, 0, 4));
        channel.pipeline().addLast(
                "frameEncoder",
                new LengthFieldPrepender(4));
        channel.pipeline().addLast(
                "application",
                new ClientApplicationHandler());

        // Handshake is asynchronous. Close channel if handshake fails.
        sslHandler.handshakeFuture().addListener(future -> {
            if (!future.isSuccess()) {
                channel.close();
            }
        });
    }
};
~~~

ClientApplicationHandler represents the application protocol handler. Frame limits in the decoder must match the system's message size limits. TLS protects records in transit but does not replace size bounds, framing checks, or protection against excessive memory consumption at the protocol layer.

When the client calls Bootstrap.connect(...), the TCP connection and TLS handshake happen asynchronously. Only send business messages after the handshake succeeds. You can use a listener on handshakeFuture() to update connection state or trigger the next step. Do not call sync(), await(), or wait on futures in a way that blocks the event loop.

Configure an appropriate handshake timeout for the Netty version in use. Timeouts free connections when peers fail to complete the handshake. When a handshake fails, retain the cause for logging at an appropriate level and diagnostics; never log private keys, truststore passwords, or secret data.

## 6. Configuring Server TLS and Mutual TLS

The server requires a certificate along with its matching private key. Example server configuration with PEM certificates:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

SslContext serverSslContext = SslContextBuilder
        .forServer(serverCertificateChainFile, serverPrivateKeyFile)
        .sslProvider(SslProvider.JDK)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

In the server's ChannelInitializer, add the TLS handler before decoders and business handlers:

~~~java
SslHandler sslHandler = serverSslContext.newHandler(channel.alloc());
channel.pipeline().addLast("tls", sslHandler);
channel.pipeline().addLast("frameDecoder", frameDecoder);
channel.pipeline().addLast("frameEncoder", frameEncoder);
channel.pipeline().addLast("application", serverHandler);
~~~

The server must protect read permissions on private keys, handle certificate renewal and rotation, and serve the complete required certificate chain. The server certificate must have a SAN matching the hostname the client uses. The server sending the right certificate does not keep a client safe if the client skips chain or hostname verification.

**Mutual TLS (mTLS)** adds certificate-based client authentication. The server requires the client to present a certificate and checks that certificate against a configured CA:

~~~java
import io.netty.handler.ssl.ClientAuth;

SslContext mutualTlsServerContext = SslContextBuilder
        .forServer(serverCertificateChainFile, serverPrivateKeyFile)
        .trustManager(clientCaCertificateFile)
        .clientAuth(ClientAuth.REQUIRE)
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

An mTLS client must additionally configure its own certificate chain and private key via keyManager(...). Only enable ClientAuth.REQUIRE once certificate identities have been provisioned and managed for valid clients. After the handshake, the application still needs to map the certificate identity to a principal or business permissions per system policy.

## 7. Tracking the Handshake and Connection Lifecycle

The TLS handshake negotiates protocol version, cipher suite, session keys, and authenticates certificates before the application exchanges protected data. In Netty, SslHandler manages this process and provides handshakeFuture() so the application receives the result asynchronously.

A connection lifecycle should be structured as follows:

1. Create or retrieve the SslContext configured at application startup.
2. When creating a channel, create a new SslHandler for that channel and set the exact hostname to verify.
3. Place SslHandler ahead of application protocol handlers.
4. Listen to handshakeFuture() using a listener; only mark the connection ready on success.
5. On failure or timeout, record the cause and close the channel according to the application's retry policy.
6. On normal connection close, allow SslHandler to handle the TLS close notification per channel lifecycle; avoid abruptly cutting the socket while the application still needs to finish flushing data.

Do not instantiate one SslHandler and share it across multiple channels. This handler holds session state and is bound to a specific channel. Conversely, SslContext is configuration that can be reused across many connections.

Reading certificate files, loading secrets, or building truststores should complete outside the event loop, typically during startup. Handlers should not perform synchronous I/O, slow file access, or wait on external tasks. Keep handshake callbacks brief so the event loop continues serving other channels.

## 8. Testing TLS and Hostname Verification

EmbeddedChannel is useful for testing handler ordering, message forwarding, and ByteBuf handling rules. However, testing EmbeddedChannel in isolation does not prove the full TCP/TLS handshake, CA chain verification, SNI, and hostname verification of a deployed environment.

For TLS, maintain integration tests using a loopback TCP server and a dedicated test certificate suite. You can create a test CA along with certificates having explicit SANs so results are repeatable. Never use test certificates or trust-all managers in production configurations.

| Scenario | Expected Result | What Is Verified |
|---|---|---|
| Certificate has trusted chain and SAN matching hostname | Handshake succeeds | Valid TLS configuration |
| Certificate signed by untrusted CA | Handshake fails | Trust manager rejects chain |
| Valid certificate but SAN does not match hostname | Handshake fails | Hostname verification is enabled |
| Expired certificate | Handshake fails | Certificate validity period check |
| Client uses IP while certificate only has DNS SAN | Handshake fails | IP identity matching rules |
| Server requires mTLS but client sends no valid certificate | Handshake fails | Client certificate authentication |
| Sending plaintext to a TLS-only port | Connection rejected or handshake fails | Client/server using matching mode and port |

Beyond failure cases, test the actual negotiated TLS protocol and cipher suite, handshake timeout, connection closure, concurrent load, and retry behavior. When testing hostname mismatch, keep a valid CA chain to prove the failure comes from hostname verification rather than the trust manager. When testing an untrusted CA, use the right hostname to isolate the two checks.

## 9. Diagnosing Common Errors

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| PKIX path building failed | Missing trusted CA, server omitted intermediate certificate, or wrong truststore | Inspect truststore and the certificate chain sent by the server |
| No subject alternative DNS name matching ... | SAN lacks the hostname the client requested | Check SAN entries and expectedHost value |
| Certificate expired or not yet valid | Certificate past expiration, before start date, or system clock skewed | Check certificate validity dates and time synchronization |
| NotSslRecordException | Client sent plaintext to a TLS port or connected to the wrong port | Check TLS configuration on both sides and target address |
| handshake_failure or protocol/cipher error | Peers share no compatible version or cipher suite, or auth policy unsatisfied | Check TLS versions, ciphers, certificates, and mTLS requirements |
| Handshake timeout | Peer unresponsive, blocked in transit, or handshake processing too slow | Check network, timeouts, server load, and TLS logs |

Do not resolve errors by swapping the trust manager for a mode that accepts all certificates. That hides configuration mistakes and permits connections to forged peers. Fix the CA, chain, hostname, or certificate per the actual root cause.

## 10. Design Mistakes to Avoid

- **Trusting every certificate:** InsecureTrustManagerFactory.INSTANCE bypasses trust chain verification. Only use in isolated experiments if truly necessary; never put into real runtime configs.
- **Skipping hostname verification:** an encrypted connection can still reach the wrong server. Enable endpoint identification and test hostname mismatch cases.
- **Confusing SNI with hostname verification:** sending the right SNI does not mean the client verified the certificate.
- **Creating context per request:** increases engine creation, file reading, and TLS initialization overhead; reuse SslContext and create SslHandler per channel.
- **Blocking the event loop waiting for handshake:** use listeners and timeouts; never call synchronous wait methods on the event loop.
- **Using TLS handler for UDP:** SslHandler serves TLS over TCP byte streams. UDP needs an appropriate datagram solution such as DTLS or an equivalent secure transport; you cannot attach a TLS stream handler to UDP and consider the connection protected.
- **Treating mTLS as authorization:** client certificates authenticate identity at the transport layer. Applications must still enforce authorization per operation.
- **Lacking a certificate rotation plan:** track expiration dates, distribute new chains, and update truststores through a controlled rollout.

## 11. Pre-Production Checklist

- [ ] Client uses a trust manager backed by a managed truststore.
- [ ] Hostname verification is enabled and uses the exact service hostname.
- [ ] Certificates have DNS SAN or IP SAN matching the identity checked by the client.
- [ ] TLS only enables versions supported by the runtime and permitted by policy.
- [ ] SslContext is reused; each channel has its own SslHandler.
- [ ] SslHandler precedes application protocol decoding handlers.
- [ ] Handshake has a timeout, listeners handle success/failure, and do not block the event loop.
- [ ] Integration tests cover untrusted CA, wrong hostname, expired certificate, and mTLS if used.
- [ ] Private keys and truststore credentials are protected; logs contain no secrets.
- [ ] Processes exist for certificate renewal, revocation, and rotation.

Once these steps are complete, Netty connections can authenticate server identity by both trust chain and hostname while preserving the EventLoop's asynchronous processing model. This forms the foundation for securing application protocols before adding business-layer authentication and authorization policies.
