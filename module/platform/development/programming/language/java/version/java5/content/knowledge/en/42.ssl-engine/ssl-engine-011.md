# Verifying Peer Identity, Certificates, and TLS Parameters

## 1. Identity verification is part of the TLS handshake

SSLEngine allows Java applications to perform TLS handshakes and encrypt data in a non-blocking I/O model. When the handshake completes, both sides may have established session keys and negotiated a protocol/cipher suite. However, the application still needs to understand under which policy the peer's identity was authenticated.

There are three separate questions:

1. **Is the certificate path trusted?** Was the certificate chain verified up to a trust anchor that the application trusts?
2. **Is the peer the expected endpoint?** Does the certificate represent the hostname or service identifier the application is connecting to?
3. **What is the peer allowed to do?** Is the verified identity mapped to an appropriate account, service, or business permission?

A valid trust chain alone is not enough to conclude the connection reached the right hostname. A matching hostname also does not grant business permissions. The application must perform all steps appropriate to the connection type.

This lesson belongs to chapter **SSLEngine** of module **JAVA_VERSION_JAVA5**. The content focuses on TrustManager, PKIX path validation, hostname verification, SAN, SNI, client authentication, TLS parameters, certificate lifecycle, and identity mapping. SSLEngine was introduced in Java 5 and remains the current standard API; APIs and protocols added after Java 5 have their versions explicitly noted. In real deployments, use a supported JDK and TLS 1.2/1.3 per runtime capabilities, without downgrading to obsolete protocols or algorithms.

## 2. Three layers of verification to keep separate

| Layer | Question | Primary mechanism |
|---|---|---|
| Certificate verification | Who issued the certificate and is the chain valid? | TrustManager, PKIX, trust anchors |
| Endpoint verification | Does the certificate match the requested hostname/service? | Endpoint identification, SAN |
| Application authentication and authorization | Which principal does the peer identity correspond to and what is it allowed to do? | Principal mapping, business policy |

Example of a client connecting to api.example.com:

- TrustManager verifies the server certificate has a valid trust chain, signatures, and validity period.
- Endpoint identification verifies the certificate's SAN matches api.example.com.
- The application can then check the service identity or tenant allowed to call the API.

If only the CA chain is checked, a valid certificate for other.example.com could still be trusted by a public CA. That does not prove the connected peer is api.example.com.

If only the subject DN or an arbitrary name string is compared, the application may bypass TLS hostname and certificate path verification rules.

## 3. Roles of SSLContext, KeyManager, and TrustManager

SSLContext holds the TLS configuration used to create SSLEngines. When initializing it, the application can supply:

- KeyManager[]: selects the application's own private key and certificate chain when needing to prove local identity.
- TrustManager[]: verifies peer certificates.
- SecureRandom: cryptographic randomness source for the provider.

KeyStore is commonly used to store private keys/certificate chains or trust anchors, though those two purposes differ:

| Store | Typical contents | Purpose |
|---|---|---|
| Identity keystore | Application's private key and certificate chain | Proving local identity |
| Truststore | Trusted CA certificates or trust anchors | Verifying peer identity |

Do not put private keys into a truststore just because you want to trust a CA. Do not treat every certificate sent by the peer as a trust anchor. Peers typically send a leaf certificate and intermediate certificates; trust anchors must come from the application's trusted configuration.

TrustManagerFactory creates a TrustManager via the provider. For normal applications, use a standard TrustManager initialized from a controlled truststore rather than writing signature and certificate path verification logic yourself.

## 4. Trust chain and PKIX path validation

A certificate chain typically has this structure:

~~~text
Leaf certificate của endpoint
          |
          | được ký bởi
          v
Intermediate CA
          |
          | được ký bởi
          v
Root CA / Trust Anchor
          |
          v
Truststore của ứng dụng
~~~

PKIX path validation checks the path from the end-entity certificate up to an accepted trust anchor. Verification includes multiple factors depending on policy and provider:

- Signatures on each certificate.
- Issuer/subject relationships in the chain.
- notBefore and notAfter validity period.
- Basic Constraints and CA role.
- Key Usage and Extended Key Usage.
- Path constraints and policy constraints.
- Prohibited algorithms/signatures per security policy.
- Revocation status if configured.

Do not manually splice an arbitrary certificate into a chain just because the issuer DN looks right. An issuer name does not prove a valid signature.

Root CAs usually do not need to be sent by the peer during the handshake; the application must have the corresponding trust anchor in its truststore. Intermediate certificates may be sent by the peer or supplied via an appropriate certificate management mechanism.

## 5. Configuring TrustManagerFactory with a truststore

The example below loads a dedicated truststore and creates a standard TrustManager:

~~~java
import java.io.FileInputStream;
import java.io.InputStream;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

KeyStore trustStore = KeyStore.getInstance(
    KeyStore.getDefaultType()
);

InputStream input = new FileInputStream("trusted-cas.jks");

try {
    trustStore.load(input, trustStorePassword);
} finally {
    input.close();
}

TrustManagerFactory trustManagerFactory =
    TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm()
    );

trustManagerFactory.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");

sslContext.init(
    null,
    trustManagerFactory.getTrustManagers(),
    null
);
~~~

The truststore in the example must be managed as part of security configuration. Only import CA certificates after verifying their fingerprint or issuing source through a trusted channel. Do not import a certificate sent by an untrusted peer and immediately treat it as a trusted CA.

You can call trustManagerFactory.init(null) to use the default truststore per provider/runtime. When strict control over the trusted CA set is needed, use an application-managed truststore.

A truststore password does not replace protecting private keys. If an application only uses a truststore containing public CAs, there are no client/server private keys inside it.

## 6. Creating a client SSLEngine and enabling hostname verification

SSLEngine does not automatically turn every client connection into a hostname-verified HTTPS connection. The application must enable the endpoint identification algorithm before starting the handshake.

Example for a client connecting to an HTTPS endpoint:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

String host = "api.example.com";
int port = 443;

SSLContext context = createConfiguredSslContext();

SSLEngine engine = context.createSSLEngine(host, port);

engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");

engine.setSSLParameters(parameters);

engine.beginHandshake();
~~~

setEndpointIdentificationAlgorithm("HTTPS") tells JSSE to perform endpoint identity verification according to HTTPS rules during certificate verification. This API has existed since Java 7.

Set it before beginHandshake(). If endpoint identification fails, the handshake must fail; the application must not continue using the connection as if the peer had been authenticated.

createSSLEngine(host, port) supplies peer host information to the engine and provider, but simply passing the hostname to the factory method does not replace endpoint identification. An appropriate checking algorithm must be configured.

For non-HTTPS protocols, apply protocol-appropriate endpoint identification rules or the application's identity policy. Do not mechanically apply the HTTPS label to every type of TLS connection.

## 7. Hostname verification and Subject Alternative Name

Hostname verification answers the question: does the certificate represent the hostname the client intends to connect to?

For modern server certificates, DNS names or IP addresses need to be expressed in Subject Alternative Name (SAN):

- dNSName for hostnames.
- iPAddress for IP addresses.
- Other SAN types such as URI or email may be used for custom identity policies.

DNS SAN example:

~~~text
Subject Alternative Name:
    DNS:api.example.com
    DNS:api.internal.example.com
~~~

IP SAN example:

~~~text
Subject Alternative Name:
    IP Address:192.0.2.10
~~~

Do not rely on Common Name (CN) as the primary mechanism for hostname verification. Modern rules rely on SAN; CN fallback is obsolete and should not be used as the foundation of new identity policies.

Wildcard certificates must obey the matching rules of the TLS provider and issuing policy. Do not write custom string comparisons like endsWith(".example.com"), as that can accept wrong hostnames or unexpected subdomain levels.

The HTTPS endpoint identification algorithm enables JSSE to apply the corresponding checks. If the application has its own service identity rules, clearly define the accepted SAN types and compare exact formats rather than merely searching for a text snippet in the subject.

## 8. Distinguishing SNI from hostname verification

Server Name Indication (SNI) is an extension in ClientHello allowing the client to announce the hostname it wants to connect to. A server can use SNI to select the appropriate certificate or virtual host.

SNI does not verify the server. It only sends the server name the client intends to reach.

| Mechanism | Role |
|---|---|
| SNI | Tells the server which hostname the client is requesting |
| Endpoint identification | Client verifies the certificate matches the hostname |
| TrustManager | Verifies certificate chain up to a trust anchor |
| Application identity mapping | Maps verified peer to a business principal |

Java 8 added SNI APIs in javax.net.ssl, including SNIHostName and SSLParameters.setServerNames().

Example when the hostname is a DNS name:

~~~java
import java.util.Collections;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SNIServerName;
import javax.net.ssl.SSLParameters;

SSLParameters parameters = engine.getSSLParameters();

parameters.setServerNames(
    Collections.<SNIServerName>singletonList(
        new SNIHostName(host)
    )
);

parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
~~~

SNI host name uses a DNS name; do not pass a literal IP address into SNIHostName. If connecting directly to an IP, inspect IP SANs and handle SNI per appropriate protocol/provider rules.

## 9. Selecting still-supported TLS protocols

A valid certificate does not make a connection using a weak protocol secure. The application must restrict protocols per current policy.

Typical deployment targets:

- TLS 1.3 on JDKs supporting TLS 1.3, commonly from JDK 11 onward.
- TLS 1.2 when compatibility is needed with systems not yet supporting TLS 1.3.
- Do not enable SSLv3, TLS 1.0, or TLS 1.1 for new connections.

Protocols can be selected from the runtime-supported set:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> enabled = new ArrayList<String>();
List<String> supported = Arrays.asList(
    engine.getSupportedProtocols()
);

if (supported.contains("TLSv1.3")) {
    enabled.add("TLSv1.3");
}

if (supported.contains("TLSv1.2")) {
    enabled.add("TLSv1.2");
}

if (enabled.isEmpty()) {
    throw new IllegalStateException(
        "Runtime không hỗ trợ TLS protocol theo chính sách"
    );
}

engine.setEnabledProtocols(
    enabled.toArray(new String[enabled.size()])
);
~~~

The supported list only indicates that the provider is capable of supporting a protocol; it does not mean every protocol should be enabled. Pick from the policy allowlist and test on the actual runtime.

Do not downgrade to older protocols just to make a handshake succeed with a peer failing minimum security requirements. Upgrade the peer or adjust compatibility policy in a controlled way.

## 10. Cipher suites and algorithm constraints

The cipher suite determines the set of algorithms used for key exchange, authentication, and data protection. Applications should rely on the secure defaults of a supported JDK/provider and the organization's security policy.

Principles:

- Do not enable a cipher suite solely because it appears in getSupportedCipherSuites().
- Do not allow suites using banned or no longer suitable algorithms.
- Do not hard-code an old list and keep it indefinitely.
- Evaluate TLS 1.2 and TLS 1.3 cipher suites separately because naming conventions and structures differ.
- Track JDK/provider security updates and update policies.

SSLParameters allows configuring cipher suites and algorithm constraints. SSLParameters.setAlgorithmConstraints() has existed since Java 7. Security properties such as jdk.tls.disabledAlgorithms are used by the JDK to exclude protocols, ciphers, or algorithms no longer permitted by configuration.

Do not disable algorithm constraints just to connect to a legacy server. If an exception is needed, it must have a risk assessment, narrow scope, expiration date, and deprecation plan.

## 11. Inspecting the peer certificate after handshake completion

After a successful handshake, peer information can be retrieved from SSLSession:

~~~java
import java.security.Principal;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import javax.net.ssl.SSLPeerUnverifiedException;
import javax.net.ssl.SSLSession;

SSLSession session = engine.getSession();

try {
    Certificate[] peerCertificates = session.getPeerCertificates();
    Principal peerPrincipal = session.getPeerPrincipal();

    X509Certificate leaf =
        (X509Certificate) peerCertificates[0];

    System.out.println("Peer principal: " + peerPrincipal);
    System.out.println("Leaf subject: " + leaf.getSubjectX500Principal());
    System.out.println("Issuer: " + leaf.getIssuerX500Principal());
    System.out.println("Serial: " + leaf.getSerialNumber());
} catch (SSLPeerUnverifiedException e) {
    throw new IllegalStateException(
        "Peer chưa được xác thực",
        e
    );
}
~~~

Only perform the step of reading peer info after the engine has successfully completed the handshake. getSession() can return a placeholder session before the handshake completes; obtaining an SSLSession object does not prove the peer was authenticated.

getPeerCertificates() returns the certificate chain presented by the peer and can throw SSLPeerUnverifiedException if the peer has not been authenticated. This certificate chain is not a list of trust anchors. TrustManager already performed chain validation during the handshake; do not replace that step with merely printing the subject or comparing the issuer.

If endpoint identification is enabled, the hostname check is performed during the handshake process. Do not wait until after the handshake to decide to accept a mismatched hostname.

## 12. When does the handshake complete in SSLEngine?

SSLEngine has a non-blocking handshake model. The application exchanges TLS records via wrap() and unwrap(), while handling handshake statuses.

Common statuses:

| Handshake status | Meaning |
|---|---|
| NEED_WRAP | Need to generate TLS bytes to send over the network |
| NEED_UNWRAP | Need to receive and process TLS bytes from the network |
| NEED_TASK | Need to run provider delegated tasks |
| FINISHED | Handshake just completed in wrap/unwrap result |
| NOT_HANDSHAKING | Currently no handshake is in progress |

When receiving NEED_TASK, the application must retrieve and run delegated tasks:

~~~java
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
~~~

In an application with an event loop, time-consuming work should not run directly on the I/O thread if it stalls other connections. Delegated tasks can be offloaded to an appropriate executor and the state machine resumed only once the necessary tasks finish.

FINISHED typically appears in the SSLEngineResult of the wrap/unwrap operation that just completed the handshake. The application must manage the full state machine and only begin processing application data once the handshake succeeds. Do not use a buffer having data or getSession() returning an object as a sign that the handshake has authenticated.

## 13. Certificate path and endpoint verification are two independent checks

TrustManager verifies the certificate chain based on trust anchors, whereas whether the certificate matches the right hostname depends on endpoint identification.

For HTTPS clients, configure before the handshake:

~~~java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
~~~

Do not omit endpoint identification just because the truststore contains public CAs. One CA can issue many certificates for many different hostnames.

Do not replace hostname checking yourself with code like:

~~~java
boolean trusted = leaf.getIssuerX500Principal()
    .getName()
    .contains("Example CA");
~~~

Issuer name is identification data, not proof that the certificate chain is valid or that the hostname matches. Let TrustManager/PKIX perform path validation and endpoint identification perform endpoint checking.

## 14. Mutual TLS: verifying client certificates on the server side

In mutual TLS (mTLS), both server and client present certificates to authenticate each other.

The server must have an identity keystore containing the server's private key and certificate chain. At the same time the server needs a truststore containing CAs allowed to issue certificates to clients.

Configuring the server engine:

~~~java
SSLEngine serverEngine = serverSslContext.createSSLEngine();

serverEngine.setUseClientMode(false);
serverEngine.setNeedClientAuth(true);

serverEngine.beginHandshake();
~~~

setNeedClientAuth(true) requires the client to provide an accepted certificate. If the client lacks a certificate or the chain is untrusted, the handshake fails.

setWantClientAuth(true) only requests a certificate optionally; the server can continue if the client does not send a certificate. Only use this mode when the application has an explicit policy for clients without certificates.

The client engine configuration needs an identity key manager if the server requires mTLS. The client also needs a TrustManager to verify the server certificate just like a normal TLS connection.

## 15. Verifying a client certificate does not mean granting authorization

After an mTLS handshake, the server can retrieve the client's principal:

~~~java
SSLSession session = serverEngine.getSession();

Principal clientPrincipal = session.getPeerPrincipal();
System.out.println("Authenticated client: " + clientPrincipal);
~~~

This is the identity verified by the TLS provider under trust policy. The application still must map the principal or SAN to a business identity:

- Service account.
- Workload identity.
- Tenant.
- Device or agent.
- User or organization.

After mapping, apply a separate authorization policy. For example, a certificate belonging to service billing-worker does not mean that service is allowed to call every administrative API.

Do not rely solely on a subject DN string if a SAN URI or a policy-provisioned identifier can be used. Subject DNs can have different representations and should not be parsed using arbitrary substring matching.

If client certificates are issued from a CA shared across many types of workloads, inspect SAN, EKU, policy OIDs, or additional identity attributes per system convention.

## 16. Checking certificate attributes by intended usage

Certificates have multiple extensions to constrain how they are used:

| Attribute | Meaning |
|---|---|
| Subject Alternative Name | DNS, IP, URI, or other name types of identity |
| Key Usage | Permitted cryptographic key usages |
| Extended Key Usage | Roles such as serverAuth or clientAuth |
| Basic Constraints | Whether the certificate is allowed to act as a CA |
| Validity | Time window during which the certificate is valid |
| Certificate Policies | Policy OIDs related to issuance practices |
| Authority Information Access | Information serving issuer/OCSP per profile |

TrustManager/PKIX checks path conditions and usage purposes according to context. Applications can add business policies, but should not rewrite all of PKIX validation using manual comparisons.

For example, certificates used for server authentication usually need EKU matching serverAuth; client authentication certificates need clientAuth per policy. Do not accept a CA certificate as a leaf identity for a service just because the chain signature is valid.

If an application has its own certificate profile, document the SAN, EKU, key usage, issuer, policy OID, and issuance/revocation process.

## 17. Validity period, revocation, and certificate status

Certificates have notBefore and notAfter validity dates. Expired certificates or certificates not yet valid must be rejected per validation policy.

Certificate revocation is a separate issue from validity period. An unexpired certificate may still have been revoked due to private key compromise, lost device, or invalidated identity.

Common mechanisms:

- CRL (Certificate Revocation List).
- OCSP (Online Certificate Status Protocol).
- OCSP stapling in suitable TLS models.
- PKIX revocation checking per provider configuration.

Do not assume every TrustManager checks revocation in the same way or always queries OCSP/CRL. Behavior depends on JDK, provider, and configuration. Explicitly decide fail-open vs fail-closed when responders are unreachable, weighing availability and latency.

Java 8 added PKIXRevocationChecker to configure revocation checking for PKIX. When strict revocation policy is needed, configure it using the appropriate API/provider, test the network path to the responder, and verify results in the actual runtime.

Do not manually call an arbitrary OCSP URL taken from certificate data and treat an unverified response as trustworthy.

## 18. Certificate pinning: use only when there is a clear reason

Certificate pinning restricts a peer to a pre-known public key or certificate, in addition to normal chain and endpoint checks. It can reduce reliance on the entire CA ecosystem in some threat models, yet creates operational burden.

Risks of pinning:

- Certificate or key rotates while clients have not updated the pin.
- Pin expires or is accidentally removed causing service disconnection.
- Lack of a backup pin makes key rotation disruptive.
- Pinning the leaf certificate requires updating clients on every certificate re-issuance.
- Custom TrustManager skips path validation or hostname verification when a pin matches.

If pinning is truly needed, usually consider pinning the public key/SPKI, having at least one backup pin, a rotation process, and a reliable update channel. Pinning must supplement chain and hostname verification; do not use it as an excuse to accept any other certificate.

Do not implement pinning merely to increase security without a rotation and recovery plan.

## 19. SNI, ALPN, and TLS parameters in newer Java releases

SNI and ALPN solve different problems:

- SNI tells the server which hostname the client wants to access so it can select the certificate/virtual host.
- ALPN negotiates the application-layer protocol, such as HTTP/2 or HTTP/1.1.

ALPN APIs for SSLEngine have existed since Java 9. Example:

~~~java
SSLParameters parameters = engine.getSSLParameters();

parameters.setApplicationProtocols(
    new String[] { "h2", "http/1.1" }
);

engine.setSSLParameters(parameters);
~~~

After the handshake, the negotiated protocol can be read:

~~~java
String applicationProtocol = engine.getApplicationProtocol();

if (applicationProtocol == null
        || applicationProtocol.length() == 0) {
    throw new IllegalStateException(
        "Không thương lượng được application protocol"
    );
}
~~~

Only use ALPN methods on Java 9+ runtimes. If the application relies on HTTP/2, verify ALPN negotiated properly before transferring application data under that protocol.

ALPN does not verify certificates and does not replace endpoint identification. A connection can negotiate h2 and still must verify chain and hostname.

## 20. Do not write a trust-all TrustManager

A dangerous anti-pattern is creating a TrustManager that does nothing in its verification methods:

~~~java
TrustManager[] trustAll = new TrustManager[] {
    new X509TrustManager() {
        public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[0];
        }

        public void checkClientTrusted(
                X509Certificate[] chain,
                String authType) {
            // Không xác minh
        }

        public void checkServerTrusted(
                X509Certificate[] chain,
                String authType) {
            // Không xác minh
        }
    }
};
~~~

This configuration accepts certificates without verifying the chain. If combined with disabling hostname verification, the client is vulnerable to man-in-the-middle attacks.

Do not use trust-all in production, integration tests, or a profile packaged into a released application. If testing self-signed certificates is needed, create a dedicated test CA, load the test trust anchor into the test client's truststore, and keep hostname verification enabled.

If a custom trust policy is needed, prefer wrapping a standard TrustManager and adding targeted checks. With SSLEngine, X509ExtendedTrustManager from Java 7 provides overloads accepting the SSLEngine context; this is useful when custom logic needs to know which engine the connection is using.

## 21. Handling verification and handshake errors

Errors can appear at multiple stages:

| Error | Common cause | Handling direction |
|---|---|---|
| SSLHandshakeException | Handshake or certificate validation failed | Check cause and TLS policy |
| CertificateException | Chain, validity, usage, or trust anchor invalid | Check chain/truststore |
| SSLPeerUnverifiedException | Peer not yet verified or no peer principal | Do not use session as authenticated |
| SSLException | Protocol, record, handshake, or engine state error | Check state machine and protocol |
| Hostname mismatch | SAN does not match endpoint | Check hostname/SAN/SNI |
| No trusted certificate | Cannot build path to trust anchor | Check CA/intermediate and truststore |
| No appropriate certificate | KeyManager cannot find suitable identity | Check keystore, alias, key usage/EKU |

Do not log private keys, passwords, session secrets, or sensitive payload data inside TLS records. You may log peer principal, issuer, serial, protocol, cipher suite, application protocol, and error codes per data policy.

When the handshake fails, close the engine and release the channel/buffers per connection lifecycle. Do not continue sending application data through an engine in a failed handshake state.

## 22. Monitoring session and connection info after authentication

After a successful handshake, SSLSession provides information about the connection:

~~~java
SSLSession session = engine.getSession();

System.out.println("Protocol: " + session.getProtocol());
System.out.println("Cipher suite: " + session.getCipherSuite());
System.out.println("Peer: " + session.getPeerPrincipal());
System.out.println("Session valid: " + session.isValid());
~~~

This information is useful for auditing and diagnostics. However:

- session.isValid() speaks about session state, not replacing certificate validation.
- getProtocol() and getCipherSuite() show negotiation results, not proving by themselves that the configuration meets policy.
- Peer principal must be read after the handshake completes.
- Session resumption can alter how much certificate data is exchanged in the handshake; you still must rely on the semantics and policies of the TLS provider.

It is good practice to verify the negotiated protocol/cipher lies within the application's allowlist. If a connection negotiates a level below policy, close the connection and record a configuration/compatibility error.

## 23. Certificate rotation and operations

Certificates and keys have an operational lifecycle. Applications need processes to:

1. Monitor expiration dates of leaf and intermediate certificates.
2. Issue new certificates before old certificates expire.
3. Deploy new chains and verify in staging environments.
4. When changing CAs, support a planned overlap period with both old and new trust anchors.
5. Update truststores under controlled processes.
6. Revoke compromised or no longer permitted certificates/keys.
7. Monitor handshake failure rates and trust/hostname errors after rotation.

Do not replace a truststore with one containing only the new CA before all peers have transitioned if the system needs a compatibility period. Nor retain the old CA indefinitely after migration finishes.

Private keys must be protected with least-privilege access, secret managers, or appropriate HSMs. Do not commit private keys into source control, public container images, or logs.

If an application caches SSLContext/engines, understand the impact scope when certificates or truststores are updated. SSLEngine is a per-connection object; do not use one engine concurrently for multiple connections.

## 24. Comprehensive example: configuring a server-verifying client

The example below uses a dedicated truststore, enables only TLS 1.2/1.3 if supported by the runtime, and enables hostname verification before the handshake. The wrap/unwrap and channel I/O parts are omitted because they depend on the application's network architecture.

~~~java
import java.io.FileInputStream;
import java.io.InputStream;
import java.security.KeyStore;
import java.security.Principal;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.TrustManagerFactory;

public final class VerifiedTlsClient {

    public static SSLEngine createEngine(
            String host,
            int port,
            String trustStorePath,
            char[] trustStorePassword) throws Exception {

        KeyStore trustStore = KeyStore.getInstance(
            KeyStore.getDefaultType()
        );

        InputStream input = new FileInputStream(trustStorePath);

        try {
            trustStore.load(input, trustStorePassword);
        } finally {
            input.close();
        }

        TrustManagerFactory tmf =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );

        tmf.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), null);

        SSLEngine engine = context.createSSLEngine(host, port);
        engine.setUseClientMode(true);

        List<String> enabled = new ArrayList<String>();
        List<String> supported = Arrays.asList(
            engine.getSupportedProtocols()
        );

        if (supported.contains("TLSv1.3")) {
            enabled.add("TLSv1.3");
        }

        if (supported.contains("TLSv1.2")) {
            enabled.add("TLSv1.2");
        }

        if (enabled.isEmpty()) {
            throw new IllegalStateException(
                "Không có TLS protocol được policy cho phép"
            );
        }

        engine.setEnabledProtocols(
            enabled.toArray(new String[enabled.size()])
        );

        SSLParameters parameters = engine.getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        engine.setSSLParameters(parameters);

        return engine;
    }

    public static void verifyAfterHandshake(
            SSLEngine engine,
            boolean handshakeCompleted) throws Exception {

        if (!handshakeCompleted) {
            throw new IllegalStateException(
                "Chỉ xác minh peer sau khi handshake hoàn tất"
            );
        }

        SSLSession session = engine.getSession();

        Certificate[] peerCertificates = session.getPeerCertificates();
        Principal peerPrincipal = session.getPeerPrincipal();

        X509Certificate leaf =
            (X509Certificate) peerCertificates[0];

        System.out.println("Peer: " + peerPrincipal);
        System.out.println("Subject: " + leaf.getSubjectX500Principal());
        System.out.println("Issuer: " + leaf.getIssuerX500Principal());
        System.out.println("Protocol: " + session.getProtocol());
        System.out.println("Cipher: " + session.getCipherSuite());
    }
}
~~~

The handshakeCompleted flag must be set by the application's SSLEngine state machine when receiving the FINISHED handshake result from wrap/unwrap, and must not be inferred solely from getHandshakeStatus() == NOT_HANDSHAKING because that status also appears before the handshake begins.

The example only illustrates configuration and reading peer info. TrustManager performs chain validation during the handshake; endpoint identification is enabled with the HTTPS algorithm. For DNS hostnames, SNI can be added using the Java 8 API. If using a private CA, the truststore must contain the independently verified CA.

## 25. Testing identity and TLS policy

Do not only test successful handshakes. Test cases are needed to prove connections are rejected when identity or policy is invalid.

| Case | Expectation |
|---|---|
| Chain to trusted CA, SAN matches hostname | Handshake succeeds |
| Valid chain yet SAN belongs to another hostname | Handshake fails |
| Self-signed chain not in truststore | Rejected |
| Expired certificate | Rejected |
| Certificate not yet valid | Rejected |
| Missing intermediate and path cannot be built | Rejected |
| EKU/key usage unsuitable for policy | Rejected |
| Server requires mTLS yet client has no cert | Handshake fails |
| Client cert chain not trusted by server | Handshake fails |
| Valid client cert yet SAN does not map to a service account | TLS may succeed; authorization must reject |
| Peer only supports protocols outside allowlist | Cannot negotiate valid connection |
| Revoked certificate and revocation policy enabled | Rejected per configuration |
| SNI selects another virtual host | Endpoint identification must still detect hostname mismatch |
| ALPN has no protocol supported by application | Do not transfer application data under invalid protocol |

Use dedicated test CAs and certificates in test environments. Do not use production certificates or production private keys to test failure modes.

Also test certificate rotation, trust anchor overlap, and OCSP/CRL outages if the system enables revocation checking. Verify logs do not leak secrets and contain sufficient info to diagnose handshake failures.

## 26. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Trusting only the certificate chain | Connections to wrong hostname may still be accepted | Enable endpoint identification |
| Thinking createSSLEngine(host, port) verifies hostname itself | Hostname may not have been checked | Set endpoint identification algorithm |
| Confusing SNI with hostname verification | Server receives hostname yet client does not verify certificate | Use SNI and endpoint identification in their proper roles |
| Comparing subject/issuer via substring yourself | Bypasses PKIX and SAN rules | Use standard TrustManager and hostname verification |
| Trust-all TrustManager | Accepts spoofed certificates | Use truststore and standard TrustManager |
| Checking only CN | Ignores SAN and modern rules | Verify DNS/IP SAN |
| Using truststore as identity keystore | Mixes trust anchors with local private keys | Separate identity store and truststore |
| Enabling optional client auth when mandatory is needed | Clients without certificates can still proceed | Use needClientAuth per policy |
| Valid certificate treated as having all permissions | Peer bypasses business permissions | Map identity and authorize separately |
| Not reading peer certificate after handshake | Lacks identity audit | Retrieve peer principal/cert after handshake |
| Treating pre-handshake session as proof | Uses placeholder session | Wait for handshake-completed state |
| Skipping delegated tasks | Handshake may not progress or misses processing steps | Run NEED_TASK per state machine |
| Enabling old TLS protocols for compatibility | Downgrades security level | Only allow TLS 1.2/1.3 per runtime |
| Hard-coding old cipher lists | Uses weak or incompatible suites | Follow provider defaults and updated policy |
| Lacking certificate rotation plan | Connections break when cert expires | Controlled rotation and overlap |
| Assuming revocation is always enabled automatically | Revoked certificates may still be accepted | Configure and test CRL/OCSP policy |
| Pinning without a backup pin | Rotation disconnects all clients | Have backup pins and a recovery process |

## 27. Self-check exercises

### Exercise 1 — Trust chain

What does TrustManager verify in the certificate path?

**Answer:** Verifies that the chain can be built up to a trust anchor and satisfies PKIX conditions such as signatures, validity, constraints, usage, and algorithm policy.

### Exercise 2 — Hostname

Why can a valid certificate chain still be unsuitable for an endpoint?

**Answer:** A CA can issue certificates for many hostnames. The client must check that the certificate's SAN matches the hostname being connected to.

### Exercise 3 — Client SSLEngine

Which API must be configured before the handshake so JSSE checks the hostname according to HTTPS?

**Answer:** Retrieve SSLParameters, call setEndpointIdentificationAlgorithm("HTTPS"), then engine.setSSLParameters() before beginHandshake().

### Exercise 4 — SNI

Does SNI replace hostname verification?

**Answer:** No. SNI tells the server which hostname the client wants to access; endpoint identification verifies that the server certificate represents that hostname.

### Exercise 5 — mTLS

What does setNeedClientAuth(true) mean on a server engine?

**Answer:** Requires the client to present a server-accepted certificate during the handshake.

### Exercise 6 — Authentication and authorization

Does a successfully authenticated client certificate mean the client is allowed to call every API?

**Answer:** No. The application must map the peer identity to a principal and apply a separate authorization policy.

### Exercise 7 — TLS protocol

For new connections, which protocols should be prioritized in modern runtimes?

**Answer:** TLS 1.3 when supported by the runtime and TLS 1.2 when compatibility is needed; do not enable SSLv3 or TLS 1.0/1.1.

### Exercise 8 — Peer certificate

When should SSLSession.getPeerCertificates() be called?

**Answer:** After the handshake completes successfully. Retrieving the certificate chain does not replace TrustManager or endpoint identification.

## 28. Takeaways for applying in modern Java

**TLS identity verification consists of trust chain, endpoint identity, and application identity policy.** TrustManager/PKIX verifies the certificate path to a trust anchor; endpoint identification verifies the SAN matches the hostname; the application maps the peer principal or SAN to a service identity before granting permissions.

With a client SSLEngine, set setEndpointIdentificationAlgorithm("HTTPS") before beginHandshake() for HTTPS connections. SNI helps the server pick the right certificate but does not verify the server. With mTLS, the server uses setNeedClientAuth(true) and its own truststore to verify client certificates; authorization remains an independent step.

Use TLS 1.3/1.2 per runtime and policy, rely on secure cipher/algorithm defaults, and manage revocation and certificate rotation. Only read peer certificates after a successful handshake, handle delegated tasks properly in the state machine, and never use a trust-all TrustManager. SSLEngine has existed since Java 5 and remains suitable for modern Java applications; endpoint identification, SNI, and ALPN APIs added in later releases should be explicitly noted when deploying.
