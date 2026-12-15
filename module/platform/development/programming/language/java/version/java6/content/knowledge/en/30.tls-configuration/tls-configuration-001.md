# SSLParameters and Centralizing Configuration for an Endpoint

## 1. Why Does a Java Application Using TLS Need SSLParameters?

When a Java application establishes a TLS connection, we often need to decide simultaneously: **which TLS versions are accepted**, **which cipher suites are allowed**, **which server identity must be verified**, whether to use **SNI/ALPN**, and whether the server **requires a client certificate (mTLS)**. If configuration operations are scattered across multiple handlers, they easily become inconsistent: endpoint A uses TLS 1.3 only while endpoint B inadvertently supports legacy protocols; endpoint C has a valid truststore but forgets hostname verification.

**`javax.net.ssl.SSLParameters`** groups the **TLS negotiation parameters of an endpoint** into a single object. This API was introduced in **Java 6 (Since: 1.6)** and **remains current in Java SE 26**. Modern applications should use it alongside `SSLContext` and connection objects such as `SSLSocket`, `SSLServerSocket`, `SSLEngine`, or HTTP clients/servers that support JSSE configuration.

**Important distinction:** `SSLParameters` **does not contain private keys, certificate chains, or truststores**. Those belong to `SSLContext`, `KeyManagerFactory`, and `TrustManagerFactory`. `SSLParameters` only describes part of the **handshake policy**. A connection is considered secure when **identity/trust is correct, the hostname is checked, algorithms are appropriate, constraints/expiry/revocation are handled properly**, and the application deploys it on the right endpoint.

~~~text
        KeyStore / keys                    TrustStore / trusted anchors
                |                                    |
                v                                    v
       KeyManagerFactory                   TrustManagerFactory
                \                                    /
                 \                                  /
                  +---------- SSLContext ----------+
                                |                  |
                                |                  +--> SSLServerSocket / SSLSocketFactory
                                |                  +--> SSLEngine
                                |
                  New SSLParameters for EACH endpoint
                                |
           +--------------------+-----------------------+
           |                    |                       |
     protocols/ciphers    hostname/SNI/ALPN        clientAuth policy
           |                    |                       |
           +--------------------+-----------------------+
                                |
                  apply BEFORE TLS handshake
                                |
                                v
                   TLS handshake + peer validation
                                |
                                v
             SSLSession negotiated protocol/cipher/identity
~~~

### Learning Outcomes

After this lesson, you can:

1. Distinguish `SSLContext`, `SSLParameters`, and `SSLSession`, as well as **key material** from **TLS handshake policy**.
2. Compare `getDefaultSSLParameters()` and `getSupportedSSLParameters()`, without enabling algorithms automatically just because the provider reports them as supported.
3. Choose TLS 1.3 or TLS 1.2 when an approved compatibility requirement exists; avoid **SSLv3/TLS 1.0/1.1** and cipher suites prohibited by policy.
4. Apply a consistent configuration using `SSLSocket.setSSLParameters`, `SSLServerSocket.setSSLParameters`, and `SSLEngine.setSSLParameters` **before the handshake**.
5. Use `setEndpointIdentificationAlgorithm("HTTPS")` in client mode to verify the hostname, without confusing SNI with hostname verification.
6. Configure `setServerNames(...)` using `SNIHostName`, and `setApplicationProtocols(...)` for ALPN when supported by the endpoint.
7. Distinguish `setNeedClientAuth(true)`, `setWantClientAuth(true)`, and no-client-auth; know that mTLS requires both a client key and server trust.
8. Understand why `HttpClient.Builder.sslParameters(...)` may **ignore some parameters such as the application protocol list**, and why an HTTPS client must not disable hostname checks.
9. Consolidate policy per endpoint into a configuration object that creates **new `SSLParameters`**, avoiding reuse of mutable state across connections.
10. Run two Java 17+ programs covering policy testing and a **real TLS 1.3 loopback handshake**, with SAN, truststore, ALPN, and a negative hostname test.

## 2. APIs and Version Origins

| API | Module/package | Role |
| --- | --- | --- |
| `SSLParameters` | `java.base/javax.net.ssl` | Consolidates protocol/cipher/identity/SNI/ALPN/client-auth policy |
| `SSLContext` | `java.base/javax.net.ssl` | Context creating TLS sockets/engines, combining key/trust material |
| `KeyManagerFactory` | `java.base/javax.net.ssl` | Provides identity private key + certificate chain |
| `TrustManagerFactory` | `java.base/javax.net.ssl` | Provides trust managers for verifying peer certificates |
| `SSLSocket` | `java.base/javax.net.ssl` | TLS over TCP in client/server mode |
| `SSLServerSocket` | `java.base/javax.net.ssl` | TLS listening socket; parameters apply to **newly accepted** connections |
| `SSLEngine` | `java.base/javax.net.ssl` | TLS with non-blocking, transport-agnostic buffers |
| `SSLSession` | `java.base/javax.net.ssl` | Negotiated protocol, cipher suite, and peer/session info after handshake |
| `SNIHostName` | `java.base/javax.net.ssl` | Hostname-type TLS Server Name Indication |
| `SNIMatcher` | `java.base/javax.net.ssl` | Server-side SNI recognition/restriction if needed |
| `HttpsURLConnection` | `java.base/javax.net.ssl` | HTTPS API with default hostname verification |
| `HttpClient.Builder.sslParameters` | `java.net.http` | Configures `SSLParameters` for Java `HttpClient` (some parameters are managed by the implementation) |
| `HttpsConfigurator` / `HttpsParameters` | `jdk.httpserver` | Configures each HTTPS connection of JDK `HttpsServer` |
| `keytool` | JDK utility | Creates/imports/exports keys and certificates for testing |

### 2.1. "API Since Java 6" Does Not Mean Every Method Existed in Java 6

`SSLParameters` has existed since Java 6. However:

- `setEndpointIdentificationAlgorithm("HTTPS")`: available since **Java 7**.
- `setServerNames(...)` / `SNIHostName`: used since **Java 8**.
- `setApplicationProtocols(...)` / ALPN: available since **Java 9**.
- `java.net.http.HttpClient`: available since **Java 11**.
- Some setters such as `setSignatureSchemes` or `setNamedGroups` have availability depending on the JDK version; **do not assume every JDK 17 has newer methods**.

This lesson uses **Java 17+** so examples can compile/run on supported JDKs. It does not recommend legacy TLS/SSL usage for new applications; legacy cipher/protocol lists are only mentioned to **explain why they must be eliminated**.

## 3. What Does SSLContext Contain, and What Does SSLParameters Not Contain?

`SSLContext` represents a TLS provider context initialized with:

- `KeyManager[]`: selects the private key/certificate when the endpoint needs to present a certificate (TLS server or mTLS client).
- `TrustManager[]`: validates the peer's certificate, typically from a truststore or PKIX/enterprise policy.
- `SecureRandom`: source of randomness for the TLS engine per provider.

~~~java
SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, new SecureRandom());
~~~

**Snippet:** `keyManagers` and `trustManagers` must be constructed beforehand; `null` means the provider uses an appropriate default selection, **not "trust all certificates"**. Training scenarios that only check the API may use a context without server keys, but to **run a real TLS server**, a private key + certificate are required. A client verifying a self-signed cert in a test environment needs an explicitly configured trust anchor, and must not install a trust-all manager.

### 3.1. SSLParameters Is Policy, Not a Trust Anchor

~~~java
SSLParameters params = context.getDefaultSSLParameters();
params.setProtocols(new String[] {"TLSv1.3"});
params.setCipherSuites(new String[] {"TLS_AES_128_GCM_SHA256"});
~~~

**Snippet:** the configuration above specifies **TLS version and cipher-suite policy**; it does not create keys, read a truststore, or automatically enable TLS before being applied to a socket/engine. An endpoint with an expired certificate or mismatched hostname must still be rejected, even if the version and cipher suite are both valid.

### 3.2. SSLSession Reflects the Actual Handshake

After `startHandshake()` on an `SSLSocket`:

~~~java
String negotiatedTls = socket.getSession().getProtocol();
String negotiatedCipher = socket.getSession().getCipherSuite();
String negotiatedAlpn = socket.getApplicationProtocol();
~~~

This is a **snippet**; the socket must have completed the handshake successfully. `SSLParameters.getProtocols()` indicates the **allowed list**, whereas `SSLSession.getProtocol()` indicates the **actual negotiated version**. Do not log "connected with TLS 1.3" merely because `params` allows TLS 1.3.

## 4. Default Differs from Supported: Controlling TLS Algorithms Properly

`SSLContext.getDefaultSSLParameters()` contains the choices **enabled by default** according to the provider and JDK security policy; `getSupportedSSLParameters()` contains the set that the **provider technically recognizes/supports**. A protocol/cipher suite may be supported but **not enabled**, and policies such as `jdk.tls.disabledAlgorithms`/`jdk.certpath.disabledAlgorithms` can forbid it during the handshake even if the application tries to configure it.

### 4.1. Do Not Enable All Supported Ciphers to "Increase Compatibility"

~~~java
SSLParameters supported = context.getSupportedSSLParameters();
// Anti-pattern: blindly allowing all supported suites.
params.setCipherSuites(supported.getCipherSuites());
~~~

This is an **anti-pattern**, not a production approach. `supported` may be broader than `enabled` and inconsistent with security policy. A safer choice is an **explicit allowlist**, intersected with default-enabled/supported, failing closed if the intersection is empty.

### 4.2. Illustrative TLS 1.3 Selection

~~~java
private static void requireEnabled(SSLContext context,
                                   String protocol, String cipher) {
    SSLParameters defaults = context.getDefaultSSLParameters();
    SSLParameters supported = context.getSupportedSSLParameters();
    if (!Arrays.asList(defaults.getProtocols()).contains(protocol)
            || !Arrays.asList(supported.getProtocols()).contains(protocol)
            || !Arrays.asList(defaults.getCipherSuites()).contains(cipher)
            || !Arrays.asList(supported.getCipherSuites()).contains(cipher)) {
        throw new IllegalArgumentException("TLS policy not enabled/supported");
    }
}
~~~

**Snippet:** requires `java.util.Arrays` and `SSLContext/SSLParameters`. The example picks **`TLSv1.3`** and **`TLS_AES_128_GCM_SHA256`** because they are enabled on the tested OpenJDK 24, **not to force all applications to use only that single cipher**. Production needs a flexible policy with an allowlist of multiple secure cipher suites, meeting client compatibility and compliance requirements.

### 4.3. Do Not Use Dangerous Fallbacks

If a peer only supports TLS 1.0/1.1, do not downgrade to legacy protocols to avoid an exception. Reject the handshake and require upgrading the peer. For practical TLS 1.2 compatibility requirements, choose current AEAD cipher suites, keep insecure algorithms disabled per JDK/provider, and test interoperability. **Do not disable `jdk.tls.disabledAlgorithms` just to make a non-compliant connection succeed**.

### 4.4. Security Properties and Provider Policy Can Override Code

TLS security is the combination of:

- protocols/cipher suites allowed by `SSLParameters`;
- algorithms the provider actually supports;
- JDK `java.security` properties such as `jdk.tls.disabledAlgorithms`;
- certificate validity, PKIX trust, key usage, and certificate path constraints;
- TLS client/server options, authentication, and endpoint identity;
- TLS termination / proxy behavior and the deployed JDK provider.

If the policy fails closed immediately when TLS 1.3 or a required cipher suite is missing, the system should not attempt to enable SSLv3 or weak ciphers on its own.

## 5. Key SSLParameters Getters and Setters

| Property | Getter/setter | Meaning and notes |
| --- | --- | --- |
| TLS protocols | `getProtocols/setProtocols` | List of allowed versions, e.g., `TLSv1.3` |
| Cipher suites | `getCipherSuites/setCipherSuites` | List of cipher suites for handshake |
| Endpoint identity | `getEndpointIdentificationAlgorithm/setEndpointIdentificationAlgorithm` | Client verifies peer hostname; use `"HTTPS"` |
| Required client auth | `getNeedClientAuth/setNeedClientAuth` | Server **rejects** clients without a valid certificate when enabled |
| Wanted client auth | `getWantClientAuth/setWantClientAuth` | Server requests a certificate but may accept clients without one |
| SNI names | `getServerNames/setServerNames` | Client sends desired hostname in `ClientHello` |
| SNI matcher | `getSNIMatchers/setSNIMatchers` | Server-side selection/checking of names from `ClientHello` |
| ALPN protocols | `getApplicationProtocols/setApplicationProtocols` | List of application protocols advertised/selected |
| Cipher order | `getUseCipherSuitesOrder/setUseCipherSuitesOrder` | Prefers local side's cipher order per provider |
| Algorithm constraints | `getAlgorithmConstraints/setAlgorithmConstraints` | Adds constraints on top of runtime security constraints |
| Packet size | `getMaximumPacketSize/setMaximumPacketSize` | Limits/hints maximum TLS/DTLS packet size, not request body quota |
| Signature schemes/named groups | `getSignatureSchemes/setSignatureSchemes`, `getNamedGroups/setNamedGroups` | Use only if supported by the running JDK/provider version |

**Null defaults exist:** a `new SSLParameters()` does not necessarily have `protocols`/`cipherSuites` set; `getProtocols()` and `getCipherSuites()` may return `null` on an unpopulated object. `context.getDefaultSSLParameters()` is suitable as a baseline for endpoint configuration to avoid accidentally clearing other defaults.

### 5.1. SSLParameters Is Mutable

~~~java
SSLParameters template = context.getDefaultSSLParameters();
template.setProtocols(new String[]{"TLSv1.3"});
socket.setSSLParameters(template);
template.setProtocols(new String[]{"TLSv1.2"});
~~~

**Snippet:** mutating `template` **should not be used as a way to modify an already configured socket**. Setter/getter methods typically copy lists/arrays at the API boundary, and the socket/engine keeps its own configuration; **create a separate `SSLParameters`** and apply it to a new endpoint, rather than sharing a mutable template across threads.

### 5.2. Centralizing Configuration Without Mixing Responsibilities

A sound design may include:

- `TlsIdentityConfig`: alias/keystore/key manager, certificate lifecycle.
- `TlsTrustConfig`: trust anchors/certificate pinning if truly needed, PKIX/revocation.
- `TlsHandshakePolicy`: allowlisted protocols/ciphers, SNI/ALPN, clientAuth/hostname verification.
- `EndpointConfig`: endpoint hostname/port, server/client role, timeouts, allowed application protocols.

**`SSLParameters` only represents the handshake policy of an endpoint, not all other configurations.** Apply a function that constructs a fresh policy from immutable configuration instead of taking a global `SSLParameters` and mutating it per request.

## 6. Hostname Verification: Preventing Connections to the Wrong Machine

### 6.1. Raw SSLSocket and SSLEngine Do Not Check Hostname by Default

For a TLS client built directly on `SSLSocket` or `SSLEngine`, even if the certificate chain is accepted by the trust manager, you still must require that the **peer hostname matches the certificate**. The Oracle JSSE guide warns that omitting endpoint verification can allow connections to another server to be trusted solely because its certificate is trusted.

~~~java
SSLParameters params = socket.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(params);
socket.startHandshake();
~~~

This is a **snippet**. `"HTTPS"` is the standard name for the endpoint identification algorithm, instructing JSSE to check host identity during the handshake. **Set it before `startHandshake()`**, and do not begin transmitting sensitive data before verification succeeds.

### 6.2. Hostname Must Match SAN

Suppose a client connects to `api.example.com`; the certificate needs `subjectAltName DNS:api.example.com`, or a valid wildcard SAN according to the rules. For an **IP literal** `127.0.0.1`, the certificate should have `iPAddress SAN:127.0.0.1`; CN does not substitute for the SAN IP check.

In the local TLS demo, the generated certificate has both **DNS:localhost** and **IP:127.0.0.1**. Connecting to the loopback IP is verified using `setEndpointIdentificationAlgorithm("HTTPS")`; the negative test uses `wrong.example.test` and **is rejected by the handshake**.

### 6.3. SNI Does Not Replace Hostname Verification

**SNI** (*Server Name Indication*) allows the client to indicate the desired server name directly in the TLS `ClientHello`, so one IP can serve multiple virtual hosts/certificates. For example:

~~~java
SSLParameters params = socket.getSSLParameters();
params.setServerNames(List.of(new SNIHostName("api.example.com")));
params.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(params);
~~~

**Snippet**; import `javax.net.ssl.SNIHostName` and `java.util.List`. The server receiving SNI only helps select the identity/virtual host; it **does not prove that the returned certificate actually belongs to that host**. SNI can expose the hostname in `ClientHello` if ECH is not used, and it is not an authentication mechanism.

On a TLS client, distinguish between:
- Target host that the application expects to verify;
- SNI hostname advertised by the client;
- IP address used to open the TCP connection;
- actual hostname/certificate identity after the handshake.

These can differ due to DNS, reverse proxies, or virtual hosting, but must align with the **trust policy**; do not skip hostname checking simply because you are connecting by IP.

### 6.4. HttpsURLConnection and HttpClient Have Their Own Defaults

`HttpsURLConnection` performs HTTPS hostname verification by default. **Do not** use `setDefaultHostnameVerifier((host, session) -> true)` or a custom trust-all `TrustManager` in production.

`java.net.http.HttpClient` also has HTTPS TLS identity checks and its own implementation policies. When calling `HttpClient.Builder.sslParameters(...)`, do not rely on setting an empty/null `EndpointIdentificationAlgorithm` to disable hostname validation; the application must keep HTTPS authentication active. With raw `SSLSocket`/`SSLEngine`, configure it explicitly as shown in the example.

## 7. Client Authentication: Want and Need on a TLS Server

A standard TLS server only requires a **server certificate**, while clients authenticate via HTTP cookies/tokens/headers. With **mutual TLS (mTLS)**, the server also verifies the **client certificate**. `SSLParameters` provides:

~~~java
SSLParameters serverParams = context.getDefaultSSLParameters();
serverParams.setNeedClientAuth(true); // Require client certificate.
~~~

If the client does not provide a certificate matching the server's trust anchors, the handshake will not complete.

~~~java
SSLParameters serverParams = context.getDefaultSSLParameters();
serverParams.setWantClientAuth(true); // Desired, but optional.
~~~

**Need** and **Want** are not two independent parallel flags: calling `setNeedClientAuth(true)` can override a previous want mode; calling `setWantClientAuth(true)` changes need mode in turn. Choose **one** clear policy.

### 7.1. NeedClientAuth Does Not Create or Trust Client Certificates Automatically

For mTLS to work properly, you need:

- The server to have a `KeyManagerFactory` providing the **server key/certificate**, and a `TrustManagerFactory` validating client certificates against the organization's CA/trust policy.
- The client to have a `KeyManagerFactory` providing the **client key/certificate**, and a `TrustManagerFactory` validating the server certificate.
- Proper certificate profiles (`KeyUsage`/`ExtendedKeyUsage`), path validity, revocation if required by policy, rotation, and authorization mapping (client identity -> role/scope).
- Even when the mTLS handshake succeeds, the application must still enforce request authorization.

**The TLS loopback demo in Section 11 does not enable mTLS**, as it only tests server certificate + hostname verification. `TlsPolicyParametersDemo` demonstrates configuring `NeedClientAuth=true` in a policy object, without pretending to have executed an mTLS handshake.

### 7.2. WantClientAuth Is Unsuitable When a Client Certificate Is Mandatory

If a production API requires mTLS, do not merely set `wantClientAuth(true)` and treat a client without a certificate as authenticated. Set `needClientAuth(true)` or also enforce application certificate policy when an upstream proxy/TLS terminator handles mTLS.

## 8. ALPN: Application-Layer Protocol Negotiation

**ALPN** (*Application-Layer Protocol Negotiation*) is an extension allowing both sides to agree on the application-layer protocol running over TLS, such as `h2` or `http/1.1`.

~~~java
SSLParameters client = socket.getSSLParameters();
client.setApplicationProtocols(new String[]{"h2", "http/1.1"});
socket.setSSLParameters(client);
socket.startHandshake();
System.out.println(socket.getApplicationProtocol());
~~~

This is a snippet, not a standalone file. `getApplicationProtocol()` after the handshake reflects the **selected protocol**, not just the first element in the configuration; it may be empty if nothing was negotiated, depending on the provider/peer.

### 8.1. ALPN Does Not Change the SSL Protocol Version

`getApplicationProtocol() == "h2"` refers to **HTTP/2**, whereas `getSession().getProtocol() == "TLSv1.3"` refers to the **TLS version**. They are two different layers. Do not call `setApplicationProtocols(new String[]{"TLSv1.3"})`, because `TLSv1.3` is not an application protocol name.

### 8.2. An Application Layer That Truly Understands ALPN Is Required

Just because a socket negotiates `h2` does not mean your handler speaks HTTP/2. A raw TLS socket sending arbitrary text lines **must not** advertise `h2` unless it implements HTTP/2 framing. In the demo in Section 11, both sides negotiate **`lesson/1`** — a custom hypothetical protocol for this lab — and exchange `ping/pong`. Do not claim it is an industry standard.

### 8.3. Java HttpClient Manages ALPN Internally

The `HttpClient.Builder.sslParameters(SSLParameters)` Javadoc notes that certain parameters managed by the HTTP client implementation, such as the **application protocol list**, **may be ignored**. When using Java `HttpClient`:

~~~java
HttpClient client = HttpClient.newBuilder()
    .sslContext(trustedContext)
    .sslParameters(clientTlsParameters)
    .version(HttpClient.Version.HTTP_2)
    .build();
~~~

This is a snippet; `trustedContext` and `clientTlsParameters` must be initialized beforehand. `version(HTTP_2)` is the preferred HTTP version, **not a guarantee** that the server must use HTTP/2; the implementation is still subject to negotiation/constraints. Do not rely on `clientTlsParameters.setApplicationProtocols` to override the HTTP client's internal behavior.

## 9. How to Apply SSLParameters to the Right Endpoint

### 9.1. SSLSocket (Client)

~~~java
try (SSLSocket socket = (SSLSocket)
        clientContext.getSocketFactory().createSocket(host, port)) {
    SSLParameters params = clientContext.getDefaultSSLParameters();
    params.setProtocols(new String[]{"TLSv1.3"});
    params.setEndpointIdentificationAlgorithm("HTTPS");
    params.setServerNames(List.of(new SNIHostName(host)));
    socket.setSSLParameters(params);
    socket.startHandshake();
    // Process sensitive application data only after the handshake succeeds.
}
~~~

**Snippet:** variables `clientContext`, `host`, and `port` already exist, and the client context must be configured with proper trust. If `host` is an IP literal, `SNIHostName` does not accept an IP address as an SNI hostname; set SNI only when a **valid DNS hostname** is present, and check IP SAN if the endpoint is accessed via IP.

### 9.2. SSLServerSocket (Server)

~~~java
SSLServerSocket server = (SSLServerSocket)
        serverContext.getServerSocketFactory().createServerSocket(8443);
SSLParameters params = serverContext.getDefaultSSLParameters();
params.setProtocols(new String[]{"TLSv1.3"});
params.setNeedClientAuth(true); // Enable only if the server has client trust and requires mTLS.
server.setSSLParameters(params);
try (SSLSocket client = (SSLSocket) server.accept()) {
    client.startHandshake();
    // Handle request...
}
~~~

**Snippet**, not a complete server: `server` must be closed with try-with-resources and threads/timeouts/concurrency must be managed; `serverContext` requires a key manager. According to the Javadoc, `SSLServerSocket.setSSLParameters` applies the policy to **newly accepted connections**, and does not retroactively configure already accepted or handshaked sockets.

### 9.3. SSLEngine (Client/Server)

~~~java
SSLEngine engine = context.createSSLEngine("api.example.com", 443);
engine.setUseClientMode(true);
SSLParameters params = engine.getSSLParameters();
params.setProtocols(new String[]{"TLSv1.3"});
params.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(params);
~~~

**Snippet**, not a runnable `SSLEngine` handshake. With `SSLEngine`, the application must perform `wrap/unwrap`, handle `NEED_TASK`, buffer expansion, connection close, and the event loop. Set the policy before the handshake; do not confuse configuring `SSLEngine` with **having connected successfully**.

### 9.4. HttpsServer: HttpsConfigurator per Connection

`com.sun.net.httpserver.HttpsServer` uses `HttpsConfigurator`. Per the Javadoc, override `configure(HttpsParameters)` and call **`HttpsParameters.setSSLParameters`**:

~~~java
httpsServer.setHttpsConfigurator(new HttpsConfigurator(serverContext) {
    @Override
    public void configure(HttpsParameters exchange) {
        SSLParameters params = getSSLContext().getDefaultSSLParameters();
        params.setProtocols(new String[]{"TLSv1.3"});
        params.setCipherSuites(new String[]{"TLS_AES_128_GCM_SHA256"});
        params.setNeedClientAuth(true); // Only when mTLS is intended and configured.
        exchange.setSSLParameters(params);
    }
});
~~~

This is a **snippet**, requiring imports `com.sun.net.httpserver.*` and `javax.net.ssl.*`, with `httpsServer/serverContext` already available. Create **a new `SSLParameters` per `configure()`** instead of mutating a shared static object. If only server-auth TLS is desired, do not call `setNeedClientAuth(true)`.

Do not treat a minimal `HttpsServer` as a full replacement for a production reverse proxy/HTTP framework: TLS certificate lifecycle, request limits, authorization, timeouts, logging, HTTP security policy, and monitoring are still required.

### 9.5. Distinguishing HTTP Client and HTTP Server

An application may simultaneously operate an **inbound HTTPS endpoint** and an **outbound HTTPS client**. The two roles need **different** policies:
- Inbound server: server private key, cert chain, protocol/cipher policy, optional `clientAuth` requirement, SNI matchers per deployment.
- Outbound client: trust anchors for the server, hostname verification, SNI for DNS name, connection deadline, ALPN/HTTP version per client implementation.
- Do not reuse the same mutable `SSLParameters` object and set `needClientAuth` when acting as client and `endpointIdentificationAlgorithm(null)` when acting as server; this is error-prone and fails to express security boundaries clearly.

## 10. Java 17+ Runnable: SSLParameters Policy and SSLEngine

The program `TlsPolicyParametersDemo.java` demonstrates **without opening a socket**:
- `SSLContext.getDefaultSSLParameters()` and `getSupportedSSLParameters()` are checked to allow only TLS 1.3 and AES-128-GCM.
- Creates a client policy with HTTPS hostname verification, SNI `api.example.com`, and ALPN preferring `h2`.
- Applies it to a client-mode `SSLEngine`; modifying the policy object afterward does not alter the engine's configuration.
- Creates a server policy with `setNeedClientAuth(true)`.
- Rejects a fake cipher suite `TLS_FAKE_CIPHER_NOT_SUPPORTED` via explicit validation.
- **This program only checks configuration**; it does not verify a handshake or certificates. The second program performs a real handshake.

### 10.1. File TlsPolicyParametersDemo.java

~~~java
import java.security.SecureRandom;
import java.util.*;
import javax.net.ssl.*;

public final class TlsPolicyParametersDemo {
    static final String PROTOCOL = "TLSv1.3";
    static final String CIPHER = "TLS_AES_128_GCM_SHA256";

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void requireEnabled(SSLContext context, String protocol, String cipher) {
        SSLParameters enabled = context.getDefaultSSLParameters();
        SSLParameters supported = context.getSupportedSSLParameters();
        if (!Arrays.asList(enabled.getProtocols()).contains(protocol)
                || !Arrays.asList(supported.getProtocols()).contains(protocol)
                || !Arrays.asList(enabled.getCipherSuites()).contains(cipher)
                || !Arrays.asList(supported.getCipherSuites()).contains(cipher)) {
            throw new IllegalArgumentException("TLS policy not enabled/supported");
        }
    }

    static SSLParameters clientPolicy(SSLContext context) {
        requireEnabled(context, PROTOCOL, CIPHER);
        SSLParameters params = context.getDefaultSSLParameters();
        params.setProtocols(new String[] { PROTOCOL });
        params.setCipherSuites(new String[] { CIPHER });
        params.setEndpointIdentificationAlgorithm("HTTPS");
        params.setServerNames(List.of(new SNIHostName("api.example.com")));
        params.setApplicationProtocols(new String[] { "h2", "http/1.1" });
        return params;
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, new SecureRandom());

        SSLParameters policy = clientPolicy(context);
        check(Arrays.equals(policy.getProtocols(), new String[] { PROTOCOL }),
                "not TLS 1.3 only");
        check(Arrays.equals(policy.getCipherSuites(), new String[] { CIPHER }),
                "cipher not restricted");
        check("HTTPS".equals(policy.getEndpointIdentificationAlgorithm()),
                "hostname verification missing");
        check(((SNIHostName) policy.getServerNames().get(0))
                .getAsciiName().equals("api.example.com"), "wrong SNI");
        check(policy.getApplicationProtocols()[0].equals("h2"), "ALPN");

        SSLEngine engine = context.createSSLEngine("api.example.com", 443);
        engine.setUseClientMode(true);
        engine.setSSLParameters(policy);
        policy.setProtocols(new String[] { "TLSv1.2" });
        check(Arrays.equals(engine.getSSLParameters().getProtocols(),
                new String[] { PROTOCOL }), "policy leaked through copy");

        SSLParameters server = context.getDefaultSSLParameters();
        server.setProtocols(new String[] { PROTOCOL });
        server.setCipherSuites(new String[] { CIPHER });
        server.setNeedClientAuth(true);
        check(server.getNeedClientAuth() && !server.getWantClientAuth(),
                "mTLS required policy");

        boolean invalid = false;
        try {
            requireEnabled(context, PROTOCOL, "TLS_FAKE_CIPHER_NOT_SUPPORTED");
        } catch (IllegalArgumentException expected) {
            invalid = true;
        }
        check(invalid, "unsupported suite must fail closed");

        System.out.println("tls13-enabled=true");
        System.out.println("cipher-enabled=true");
        System.out.println("client-hostname-check=HTTPS");
        System.out.println("client-sni=api.example.com");
        System.out.println("client-alpn-first=h2");
        System.out.println("engine-effective-protocol=" + engine.getSSLParameters().getProtocols()[0]);
        System.out.println("per-endpoint-policy-isolated=true");
        System.out.println("server-mtls-required=" + server.getNeedClientAuth());
        System.out.println("unsupported-suite-rejected=" + invalid);
        System.out.println("tests=PASS");
    }
}
~~~

### 10.2. Compilation/Execution and Actual Stdout

~~~bash
javac -encoding UTF-8 --release 17 TlsPolicyParametersDemo.java
java TlsPolicyParametersDemo
~~~

Successfully run on **OpenJDK 24** targeting Java 17:

~~~text
tls13-enabled=true
cipher-enabled=true
client-hostname-check=HTTPS
client-sni=api.example.com
client-alpn-first=h2
engine-effective-protocol=TLSv1.3
per-endpoint-policy-isolated=true
server-mtls-required=true
unsupported-suite-rejected=true
tests=PASS
~~~

**Interpretation:** `engine-effective-protocol=TLSv1.3` here means **`engine.getSSLParameters().getProtocols()` allows TLS 1.3**, **not** that an `SSLSession` negotiated it; the program has not called handshake. `server-mtls-required=true` is likewise only a flag on server `SSLParameters`, **not proof that a client certificate was checked**. The second example addresses the actual TLS handshake.

## 11. Java 17+ Runnable: TLS Loopback, Truststore, and Hostname Test

The program `TlsEndpointLoopbackDemo.java` is a self-contained JDK integration test:

- **Self-signed 3072-bit RSA** certificate, for lab internal use only, with **SAN DNS:localhost** and **SAN IP:127.0.0.1**, EKU `serverAuth`.
- Server has `identity.p12` containing the private key + certificate chain.
- Client has a **separate `trust.p12`** importing the certificate used in the lab, without using a trust-all manager.
- Server binds `127.0.0.1`, OS-assigned port `0`.
- Both server/client allow only **TLSv1.3** + `TLS_AES_128_GCM_SHA256`, negotiating ALPN `lesson/1`.
- Client enables endpoint identification algorithm `HTTPS` and SNI `localhost`.
- Valid connection sends `ping`, server replies `pong`.
- Second connection intentionally uses hostname `wrong.example.test`, and must be rejected with `SSLHandshakeException`.
- Server runs on a worker thread and accepts two connections; in the negative test, the client actively rejecting the certificate may cause the server to see `SSLException` **or `SocketException`**. The code treats an `IOException` on the second connection as expected; it **does not** ignore errors on the first connection.
- All sockets/executors are closed; demo certificates/keystores must be deleted after testing.

**Mandatory warning:** the password `changeit` is hardcoded for the fixture only; **never copy it into production**. The self-signed certificate created by the lab is not a public CA; importing it into the truststore is an **explicit pin/trust anchor test**, and does not mean trusting arbitrary certificates on the Internet.

### 11.1. Creating the Certificate and Truststore in a Test Directory

Use JDK `keytool` (PowerShell or a terminal supporting command-line programs). Open a **new, dedicated directory for testing**, and do not leave credentials in the repository:

~~~powershell
keytool -genkeypair -alias endpoint -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=localhost, OU=Training, O=Local Test, C=VN" -validity 2 -storetype PKCS12 -keystore identity.p12 -storepass changeit -keypass changeit -ext "SAN=dns:localhost,ip:127.0.0.1" -ext "EKU=serverAuth" -noprompt
keytool -exportcert -alias endpoint -keystore identity.p12 -storepass changeit -rfc -file server-cert.pem
keytool -importcert -alias endpoint -file server-cert.pem -keystore trust.p12 -storetype PKCS12 -storepass changeit -noprompt
~~~

The certificate is valid for **2 days**, for testing only; do not run the demo with an expired certificate. `identity.p12` contains the **private key**, which must be kept private and deleted after testing. `trust.p12` contains the public certificate as a dedicated trust anchor for the local fixture.

**Why separate identity and trust?** The server must prove possession of its private key; the client must trust the right certificate/CA to verify the peer. If you only call `SSLContext.init(null, null, ...)` on the client, an untrusted self-signed certificate will cause the handshake to fail even if the hostname is right. **Do not solve this with trust-all**; import the test cert properly as shown above.

### 11.2. File TlsEndpointLoopbackDemo.java

~~~java
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.*;

public final class TlsEndpointLoopbackDemo {
    static final String PROTOCOL = "TLSv1.3";
    static final String CIPHER = "TLS_AES_128_GCM_SHA256";
    static final String APPLICATION = "lesson/1";

    static void check(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }

    static KeyStore openStore(Path path, char[] password) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(path)) {
            store.load(in, password);
        }
        return store;
    }

    static SSLContext serverContext(Path identity, char[] password) throws Exception {
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(openStore(identity, password), password);
        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(kmf.getKeyManagers(), null, new SecureRandom());
        return ssl;
    }

    static SSLContext clientContext(Path trust, char[] password) throws Exception {
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(openStore(trust, password));
        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(null, tmf.getTrustManagers(), new SecureRandom());
        return ssl;
    }

    static SSLParameters tlsPolicy(SSLContext context) {
        SSLParameters supported = context.getSupportedSSLParameters();
        SSLParameters enabled = context.getDefaultSSLParameters();
        if (!Arrays.asList(supported.getProtocols()).contains(PROTOCOL)
                || !Arrays.asList(enabled.getProtocols()).contains(PROTOCOL)
                || !Arrays.asList(supported.getCipherSuites()).contains(CIPHER)
                || !Arrays.asList(enabled.getCipherSuites()).contains(CIPHER)) {
            throw new IllegalStateException("TLS 1.3 AES-128-GCM not enabled");
        }
        SSLParameters p = context.getDefaultSSLParameters();
        p.setProtocols(new String[]{PROTOCOL});
        p.setCipherSuites(new String[]{CIPHER});
        p.setApplicationProtocols(new String[]{APPLICATION});
        return p;
    }

    static SSLParameters clientParameters(SSLContext context, String sniHost) {
        SSLParameters p = tlsPolicy(context);
        p.setEndpointIdentificationAlgorithm("HTTPS");
        p.setServerNames(List.of(new SNIHostName(sniHost)));
        return p;
    }

    static void runServer(SSLServerSocket server) throws Exception {
        for (int i = 0; i < 2; i++) {
            try (SSLSocket connection = (SSLSocket) server.accept()) {
                connection.setSoTimeout(4000);
                try {
                    connection.startHandshake();
                    if (i == 0) {
                        BufferedReader reader = new BufferedReader(
                                new InputStreamReader(connection.getInputStream(),
                                        StandardCharsets.UTF_8));
                        BufferedWriter writer = new BufferedWriter(
                                new OutputStreamWriter(connection.getOutputStream(),
                                        StandardCharsets.UTF_8));
                        check("ping".equals(reader.readLine()), "expected ping");
                        writer.write("pong\n");
                        writer.flush();
                    }
                } catch (IOException handshakeFailure) {
                    if (i == 0) throw handshakeFailure;
                    // During a rejected client hostname check, the peer can abort TCP.
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2)
            throw new IllegalArgumentException("identity.p12 trust.p12");
        char[] password = "changeit".toCharArray(); // Test-only password!
        SSLContext serverContext = serverContext(Path.of(args[0]), password);
        SSLContext clientContext = clientContext(Path.of(args[1]), password);

        try (SSLServerSocket listener = (SSLServerSocket)
                serverContext.getServerSocketFactory().createServerSocket(
                        0, 10, InetAddress.getByName("127.0.0.1"))) {
            listener.setSoTimeout(5000);
            SSLParameters serverPolicy = tlsPolicy(serverContext);
            serverPolicy.setNeedClientAuth(false);
            listener.setSSLParameters(serverPolicy);
            ExecutorService executor = Executors.newSingleThreadExecutor();
            Future<?> serverTask = executor.submit(() -> {
                try {
                    runServer(listener);
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            });

            try {
                int port = listener.getLocalPort();
                try (SSLSocket client = (SSLSocket)
                        clientContext.getSocketFactory().createSocket(
                                "127.0.0.1", port)) {
                    client.setSoTimeout(4000);
                    client.setSSLParameters(clientParameters(clientContext, "localhost"));
                    client.startHandshake();
                    String version = client.getSession().getProtocol();
                    String suite = client.getSession().getCipherSuite();
                    String alpn = client.getApplicationProtocol();
                    check(PROTOCOL.equals(version), "TLS version");
                    check(CIPHER.equals(suite), "cipher");
                    check(APPLICATION.equals(alpn), "ALPN");
                    check("HTTPS".equals(client.getSSLParameters()
                            .getEndpointIdentificationAlgorithm()), "endpoint-id");
                    BufferedWriter writer = new BufferedWriter(
                            new OutputStreamWriter(client.getOutputStream(),
                                    StandardCharsets.UTF_8));
                    writer.write("ping\n");
                    writer.flush();
                    BufferedReader reader = new BufferedReader(
                            new InputStreamReader(client.getInputStream(),
                                    StandardCharsets.UTF_8));
                    check("pong".equals(reader.readLine()), "echo reply");
                    System.out.println("tls-protocol=" + version);
                    System.out.println("cipher-suite=" + suite);
                    System.out.println("alpn=" + alpn);
                    System.out.println("endpoint-identification=HTTPS");
                    System.out.println("round-trip=pong");
                }

                boolean wrongHostRejected = false;
                try (Socket transport = new Socket("127.0.0.1", port);
                        SSLSocket bad = (SSLSocket)
                                clientContext.getSocketFactory().createSocket(
                                        transport, "wrong.example.test", port, true)) {
                    bad.setSoTimeout(4000);
                    bad.setSSLParameters(clientParameters(
                            clientContext, "wrong.example.test"));
                    bad.startHandshake();
                } catch (SSLHandshakeException expected) {
                    wrongHostRejected = true;
                }
                check(wrongHostRejected, "wrong hostname should fail handshake");
                serverTask.get(8, TimeUnit.SECONDS);
                System.out.println("wrong-hostname-rejected=" + wrongHostRejected);
                System.out.println("tests=PASS");
            } finally {
                executor.shutdownNow();
                executor.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }
}
~~~

### 11.3. Compilation and Execution

From the directory containing `TlsEndpointLoopbackDemo.java`, `identity.p12`, and `trust.p12`:

~~~powershell
javac -encoding UTF-8 --release 17 TlsEndpointLoopbackDemo.java
java TlsEndpointLoopbackDemo identity.p12 trust.p12
~~~

**Exact stdout** on OpenJDK 24, targeting Java 17:

~~~text
tls-protocol=TLSv1.3
cipher-suite=TLS_AES_128_GCM_SHA256
alpn=lesson/1
endpoint-identification=HTTPS
round-trip=pong
wrong-hostname-rejected=true
tests=PASS
~~~

### 11.4. Reading the Results Properly

- `tls-protocol=TLSv1.3` is the **actually negotiated** version, not just the allowed list.
- `cipher-suite=TLS_AES_128_GCM_SHA256` is read from `SSLSession` after the handshake.
- `alpn=lesson/1` is the protocol layer selected by both endpoints via ALPN.
- `endpoint-identification=HTTPS` confirms that the client enabled hostname verification.
- `round-trip=pong` proves application bytes sent over the TLS socket completed successfully.
- `wrong-hostname-rejected=true` proves that a certificate with SAN `localhost`/`127.0.0.1` **does not accept** the hostname `wrong.example.test`. This is an important negative test: a valid truststore **is not enough** if the hostname is wrong.
- `tests=PASS` verifies only the tested JDK/provider and this fixture. Do not treat a self-signed/test-password demo as a production TLS configuration.

### 11.5. Why Might the Negative Test Report an Exception on the Server Side?

When the client receives the certificate and fails hostname verification, it may **send a TLS alert or close TCP**. The server, while handshaking or writing a response, may observe an `SSLException` or `SocketException`. This is a side effect of the client **actively rejecting a mismatched identity**; do not assume it is a bug in `SSLParameters`. The test program ignores `IOException` only on the **second connection intentionally created to fail**; the first connection still fails fast.

### 11.6. Deleting Keys After Testing

After testing, delete `identity.p12`, `trust.p12`, and `server-cert.pem` from the test directory, since `identity` contains a **private key**. Do not commit keystores or demo passwords, and do not use a two-day-old self-signed certificate as a trust anchor for production systems.

## 12. Designing an EndpointTlsPolicy Usable in Applications

### 12.1. Separating Immutable Configuration from Mutable SSLParameters

In production, you can represent a policy with an immutable `record` (Java 17+), for example:

~~~java
public record EndpointTlsPolicy(
        String[] protocols,
        String[] cipherSuites,
        boolean requireClientCertificate,
        String expectedHost,
        String[] applicationProtocols) {
    public EndpointTlsPolicy {
        protocols = protocols.clone();
        cipherSuites = cipherSuites.clone();
        applicationProtocols = applicationProtocols.clone();
    }

    @Override public String[] protocols() {
        return protocols.clone();
    }
    @Override public String[] cipherSuites() {
        return cipherSuites.clone();
    }
    @Override public String[] applicationProtocols() {
        return applicationProtocols.clone();
    }

    public SSLParameters newClientParameters(SSLContext context) {
        SSLParameters p = context.getDefaultSSLParameters();
        p.setProtocols(protocols());
        p.setCipherSuites(cipherSuites());
        p.setEndpointIdentificationAlgorithm("HTTPS");
        if (expectedHost != null && !expectedHost.isBlank()) {
            p.setServerNames(List.of(new SNIHostName(expectedHost)));
        }
        p.setApplicationProtocols(applicationProtocols());
        return p;
    }

    public SSLParameters newServerParameters(SSLContext context) {
        SSLParameters p = context.getDefaultSSLParameters();
        p.setProtocols(protocols());
        p.setCipherSuites(cipherSuites());
        p.setNeedClientAuth(requireClientCertificate);
        p.setApplicationProtocols(applicationProtocols());
        return p;
    }
}
~~~

This is a **design pattern (code snippet)**, not an independently tested runnable class: it needs imports `javax.net.ssl.*`, `java.util.List`, constructor validation, and full security policy. In particular, for IP literals, do not create `SNIHostName(IP)`; `expectedHost` in this snippet must be a valid DNS name if used for SNI. **You must validate the protocol/cipher allowlist** when constructing/applying the policy, without blindly trusting arrays from untrusted JSON; `TlsPolicyParametersDemo` illustrates validation.

Because Java arrays are mutable, this `record` pattern **clones input/getter arrays** instead of exposing the underlying arrays. Each call to `newClientParameters/newServerParameters` returns **a fresh object**, limiting races across multiple endpoints/threads.

### 12.2. Responsibilities Outside the Record

The policy object above **does not read keystores/truststores, validate certificates, check expiry/revocation, or configure TCP timeouts**. Those responsibilities belong to `SSLContext`, the PKI/cert lifecycle, and the application/transport layer. Therefore, **do not try to cram all TLS settings into every `SSLParameters` object**.

### 12.3. Using One Configuration for Two Roles Can Be Dangerous

If an outbound client and an inbound server share the same `requireClientCertificate` value without distinguishing roles, code may accidentally enable or disable mTLS. It is better to separate them:
- `ClientTlsPolicy`: **mandatory** hostname verification, SNI DNS host, trust config, ALPN/HTTP client behavior.
- `ServerTlsPolicy`: server identities, need/want/no clientAuth, server SNI policy, ALPN app protocols.
- `EndpointTlsPolicy`: shared immutable algorithm allowlists when genuinely identical.

**Never automatically unset the endpoint identification algorithm for a client**, even during integration tests; use a test-cert truststore and proper SANs instead.

## 13. Important Operational Considerations

### 13.1. Handshake Timeout, Connect Timeout, and Read Timeout

`SSLParameters` does not have a single universal "TLS handshake timeout" across all transports. With raw `SSLSocket`, use transport connect timeout and `setSoTimeout`/deadlines per application design; with asynchronous `SSLEngine`, the event loop must have its own timer/cancellation; with Java `HttpClient`, use `connectTimeout` and an appropriate request timeout, understanding how the implementation accounts for handshake time.

Do not use `setMaximumPacketSize` as a request-size limit; it relates to TLS/DTLS packet-size expectations, and **does not bound HTTP body memory**.

### 13.2. Certificate/Key Rotation

When a server rotates its certificate, you must update the key material/`SSLContext` or alias selection strategy in line with the provider and connection lifecycle. An `SSLParameters` object does not hold certificates, so it **does not automatically reload certificates**. Manage trust anchors and certificate expiry/revocation according to PKI policy, with advance expiry alerts, graceful migration, and safe rollback.

### 13.3. SNI and Reverse Proxies

If HTTPS is terminated at a reverse proxy/load balancer, the backend Java application may **not receive TLS directly**. In that case, `SSLParameters` on an internal socket does not replace the proxy's TLS policy. For end-to-end TLS, both proxy -> backend, certificates, and trust/hostname verification must be configured at each hop.

### 13.4. Secure Logging

You may log the **negotiated TLS protocol**, cipher suite, ALPN, normalized certificate identity fingerprints, or trust decisions (without logging private keys/session secrets). Avoid logging full TLS session tickets, HTTP `Authorization` headers, or credential values. Use `javax.net.debug=ssl,handshake` only in controlled test/troubleshooting environments; debug logs can contain sensitive operational data and become extremely large.

### 13.5. "Safe" Cipher Suites Still Need Policy Updates

Do not hardcode a single cipher suite and treat it as permanent dogma. TLSv1.3 already provides a selection of strong AEAD cipher suites; Java runtimes may add or remove defaults due to vulnerabilities, provider changes, or compliance. Pin the **policy**, not an old benchmark result; retest compatibility whenever JDK/certificate policies change.

## 14. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only creating `new SSLParameters` without applying it | Socket/engine does not use the new configuration | Call `setSSLParameters` **before handshake** |
| Configuring after `startHandshake()` | Does not change the completed handshake | Create a new connection with the right policy |
| Treating `getSupported` as `enabled` | May select legacy/disabled algorithms | Use default-enabled + explicit allowlist |
| Allowing all supported ciphers | Expands attack surface | Allowlist modern suites only |
| Enabling TLS 1.0/1.1 to clear errors | Uses deprecated protocols | Upgrade peer; TLS 1.2/1.3 per policy |
| Calling `SSLContext.getInstance("TLS")` and assuming defaults are a complete policy | Enabled algorithms/keys/trust/hostname remain unverified | Configure a verifiable policy |
| Creating a trust-all `X509TrustManager` | Accepts forged certificates | Use `TrustManagerFactory`/PKIX trust |
| Checking only certificate chain, not hostname | Vulnerable to spoofing/MITM | `setEndpointIdentificationAlgorithm("HTTPS")` |
| Using SNI as identity proof | SNI is only the requested hostname | Perform endpoint hostname validation |
| Setting SNI with an IP literal | `SNIHostName` rejects IP host names | Use DNS hostname or omit SNI when only IP is available |
| Certificate missing IP SAN | Connecting via IP fails with hostname mismatch | Issue certificate with proper SAN or use DNS |
| Thinking ALPN selects the TLS version | Confuses application and TLS layers | Use `getApplicationProtocol` vs `SSLSession.getProtocol` |
| Advertising `h2` without implementing HTTP/2 | Violates application protocol contract | Advertise only actually supported protocols |
| `HttpClient` `sslParameters` ALPN having no effect | HTTP client has internal ALPN policy | Let `HttpClient` manage ALPN/HTTP version |
| Enabling `wantClientAuth` and treating mTLS as mandatory | Client may omit certificate | Use `needClientAuth` + trust client CA |
| Enabling `needClientAuth` without server trust for client CA | Handshake fails | Configure server `TrustManagerFactory` |
| Enabling mTLS without mapping cert -> permissions | Handshake succeeds but authorization is missing | Enforce separate business authorization |
| Sharing mutable `SSLParameters` across threads | Races/cross-role config leaks | Immutable policy, fresh `SSLParameters` |
| Modifying `SSLServerSocket` after `accept` | Existing sockets unchanged | Apply policy before `accept` |
| Thinking `SSLParameters` replaces the truststore | Still trusts wrongly or lacks identity | Separate `SSLContext` `KeyManager`/`TrustManager` |
| Ignoring JDK `disabledAlgorithms` | Accidentally requests forbidden algorithms | Fail closed, update policy |
| Ignoring handshake timeout/DoS limits | Hung connections or overload | Deadlines, connection limits, quotas |
| Hardcoding `changeit` in production | Exposes private key | Secret manager/protected keystore passwords |
| Using self-signed demo cert in production | Lacks CA/trust governance | Proper PKI, rotation/revocation |
| Thinking a TLS socket is HTTP | Broken app framing | Layer the application protocol properly |
| Logging full `javax.net.debug` in production | Information disclosure, log flooding | Controlled tracing |

## 15. Integration Test Checklist for a TLS Endpoint

| Test | What to verify |
| --- | --- |
| Context default vs supported | Default-enabled is restricted per policy |
| Allowlist TLSv1.3 | Only TLS 1.3 succeeds in fixture |
| Cipher allowlist | Negotiated cipher matches |
| Unsupported cipher | Fails closed before socket/handshake |
| TLSv1.2 legacy peer | Connection rejected if policy is TLSv1.3-only |
| Server certificate valid SAN | Raw client `SSLSocket` verifies true |
| Server certificate wrong hostname | Handshake fails |
| Server certificate untrusted | Handshake fails |
| Server certificate expired | Handshake fails |
| Chain validity/key usages | Appropriate PKIX policy |
| SNI valid DNS name | Server can select the right virtual identity |
| SNI differs from expected host | Must not replace hostname check |
| ALPN with common protocol | Negotiated app protocol is correct |
| ALPN without common protocol | Handshake/application behavior is clear |
| App does not support `h2` | Does not advertise `h2` |
| `NeedClientAuth` server | Client lacking/untrusted cert is rejected |
| `WantClientAuth` server | Optional behavior clear; anonymous not treated as mTLS |
| Config before/after handshake | Only before-handshake affects current connection |
| `SSLServerSocket` params | Applies to new connections, not retroactively |
| `SSLEngine` params | Buffers/tasks/handshake/timers work properly |
| `HttpClient.Builder.sslParameters` | Do not assume internal ALPN override |
| `HttpsConfigurator` callback | Each HTTPS connection receives fresh policy |
| Concurrent endpoint setup | No race on mutable `SSLParameters` |
| Multiple endpoints | Client/server roles stay distinct |
| Rotated certificate | No loss of trust/identity |
| JDK upgrade | Security properties and cipher sets revalidated |
| Slow handshake | Deadlines/connection quotas enforced |
| TLS session reuse | Identity/policy constraints remain intact |
| Loopback test output | Protocol/cipher/ALPN/session checks accurate |
| Cleanup | Sockets/executor and demo keystores cleaned after test |

### 15.1. Rely on the Handshake, Not Just Getters

A test that only checks `params.getProtocols()` will not detect a server missing TLS 1.3 support, a certificate with the wrong SAN, or a truststore missing a CA. Hence this lesson uses **two testing levels**: one program verifying the policy object/`SSLEngine` state and a second program actually opening a TLS connection and verifying `SSLSession`, ALPN, data round-trip, and wrong hostname.

### 15.2. Do Not Substitute a Self-Signed Lab for Production Testing

The demo binds only to localhost; production must be tested with real certificate chains, multi-hostname DNS/SNI, load balancers, OCSP/revocation/pinning policies, mTLS client certificates, and key rotation. Self-signed tests prove the **mechanics** of JSSE, not real-world trust governance.

## 16. Self-Assessment Questions

**1.** How do `SSLParameters` and `SSLContext` differ?

**Answer:** `SSLContext` holds the provider context and key/trust managers; `SSLParameters` holds the handshake policy for an endpoint.

**2.** Does `getSupportedSSLParameters` mean every algorithm should be enabled?

**Answer:** No. Supported may include algorithms that are not enabled and are prohibited by security policy.

**3.** Is calling `setProtocols({"TLSv1.3"})` enough to prove a TLS 1.3 handshake succeeded?

**Answer:** Not yet. You must perform the handshake and inspect `SSLSession.getProtocol()`.

**4.** Why must a raw `SSLSocket` client set an endpoint identification algorithm?

**Answer:** To match the expected hostname against the peer certificate, avoiding accepting a different server even when its chain is trusted.

**5.** Does `SNIHostName` prove server identity?

**Answer:** No. SNI only sends the desired host name to the server; it does not verify the certificate.

**6.** When connecting via IP `127.0.0.1`, what does the certificate need?

**Answer:** An IP-address SAN for `127.0.0.1`, or connecting via a DNS name with a matching DNS SAN.

**7.** How does ALPN differ from the TLS protocol?

**Answer:** ALPN selects the application protocol such as `h2`/`http/1.1`; the TLS protocol is `TLSv1.2`/`TLSv1.3`.

**8.** Does `setNeedClientAuth(true)` mean the server already has a client truststore?

**Answer:** No. A `TrustManagerFactory` with client trust anchors is required; the client also needs a matching certificate/key.

**9.** Does `setWantClientAuth(true)` enforce mandatory mTLS?

**Answer:** No. It is an optional request; the client may omit a certificate.

**10.** Does `SSLServerSocket.setSSLParameters` apply to already accepted sockets?

**Answer:** No; the Javadoc states it applies to **newly accepted connections**.

**11.** Does `HttpClient.Builder.sslParameters` guarantee custom ALPN will be used?

**Answer:** No. The Javadoc allows internal parameters such as the application protocol list to be ignored.

**12.** Why should a fresh `SSLParameters` be created for each endpoint?

**Answer:** It is mutable; creating a fresh object from an immutable policy reduces races and client/server role mix-ups.

**13.** What does a truststore containing a self-signed localhost certificate prove?

**Answer:** Only that the test fixture client trusted that specific test certificate; it does not create a public CA or production trust.

**14.** Should HTTPS hostname checking be skipped for a self-signed test certificate?

**Answer:** No. Import the test cert into the truststore properly and generate the proper SAN; keep endpoint identification enabled.

**15.** If the provider does not support TLS 1.3 required by policy, should it fall back to TLS 1.0?

**Answer:** No. Fail closed and update the peer/requirements; do not enable deprecated protocols.

**16.** Does modifying `SSLParameters` after the handshake update an existing connection?

**Answer:** You should not rely on that. Create a new endpoint/connection and verify a fresh handshake.

### Practice Exercises

1. Run `TlsPolicyParametersDemo` and explain every stdout line.
2. Change the fake cipher to a cipher that is not default-enabled and confirm the policy fails closed.
3. Compare default-enabled and supported protocols/ciphers of your JDK in a test environment; do not use all supported values as your policy.
4. Create a DNS SAN certificate and test connecting by DNS host, comparing it to IP SAN.
5. Try a certificate missing the IP SAN for `127.0.0.1` and confirm hostname verification fails.
6. Change SNI to another DNS name while keeping the expected peer identity; test and explain why SNI must be distinguished from hostname checking.
7. Change `APPLICATION` from `lesson/1` to a value not shared between client/server and inspect ALPN behavior.
8. Add an allowlisted TLS 1.2 suite if business compatibility requires it, and test connections for each version.
9. Build a **separate** mTLS server with a client certificate, `TrustManagerFactory`, `needClientAuth=true`, and a negative test without a client cert.
10. Change `needClientAuth` to `wantClientAuth` and examine the behavioral difference and security implications.
11. Create an `HttpsServer` with `HttpsConfigurator`, applying `SSLParameters` in the callback for each connection.
12. Use Java `HttpClient` and custom `SSLParameters`, recording the negotiated ALPN/HTTP version rather than assuming custom ALPN is used.
13. Write an immutable policy class with defensive copies that validates protocol/cipher allowlists.
14. Create 100 endpoints concurrently using the policy class, ensuring no races on `SSLParameters`.
15. Write deadline/timeout tests for connect/handshake/data read.
16. Test certificate rotation and PKIX truststore updates without trust-all.
17. Measure handshake latency, connection reuse, and TLS session tickets without logging secrets.
18. Run the suite on JDK 17/21/26 or another provider and check how default policies change.
19. Test TLS termination via a proxy to see where configuration is managed at each TLS hop.
20. Write a health/report check for negotiated TLS versions/cipher suites that alerts on weak protocols.

## 17. Current Official Documentation

- [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): full policy API, Since Java 6, methods/versions.
- [Oracle Java SE 17 — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html): Java 17 target method availability.
- [Oracle Java SE 26 — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): keys/trust/default/supported parameters.
- [Oracle Java SE 26 — SSLSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): `setSSLParameters`, `startHandshake`, `getSession`.
- [Oracle Java SE 26 — SSLServerSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLServerSocket.html): server parameters for newly accepted connections.
- [Oracle Java SE 26 — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): non-blocking TLS machinery.
- [Oracle Java SE 26 — SSLSession](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSession.html): negotiated protocol/cipher.
- [Oracle Java SE 26 — SNIHostName](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SNIHostName.html): DNS hostname in SNI.
- [Oracle Java SE 26 — SNIMatcher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SNIMatcher.html): server-side SNI matching.
- [Oracle Java SE 26 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): private key/cert chains.
- [Oracle Java SE 26 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): trust anchors/certificate validation.
- [Oracle Java SE 26 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `sslContext`, `sslParameters`, and implementation-managed ALPN.
- [Oracle Java SE 26 — HttpsConfigurator](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsConfigurator.html): per-connection configure.
- [Oracle Java SE 26 — HttpsParameters](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpsParameters.html): apply `SSLParameters` to HTTPS endpoint.
- [Oracle Java SE 26 — Security Developer's Guide / JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/): endpoint identification, trust, and TLS configuration.
- [Oracle Java SE 26 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): protocol/algorithm names.
- [Oracle JDK 26 — keytool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): PKCS12 test certificates/trust anchors.
- [IETF RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): security and negotiation.
- [IETF RFC 7301 — TLS Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301.html): ALPN semantics.

**Key takeaway:** `SSLParameters` consolidates **protocols, cipher suites, endpoint identification, SNI, ALPN, and client-auth** for **an endpoint**, but does not store private keys/truststores and does not replace `SSLContext`. Configure it **before the handshake**, create a fresh policy object per role/endpoint, do not enable all supported suites, **always verify the hostname on raw TLS clients**, do not equate SNI with server authentication, and verify the **negotiated version/cipher** via `SSLSession`. For Java `HttpClient`, ALPN may be managed by the implementation. Both programs demonstrated TLS 1.3 configuration and rejecting a wrong hostname during a real handshake — without downgrading protocols or trusting all certificates to make tests pass.
