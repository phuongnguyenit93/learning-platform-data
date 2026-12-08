# JSSE and Native TLS Implementations

When Apache Tomcat terminates HTTPS directly, the Connector must perform the TLS handshake, select certificates, verify security constraints, and encrypt/decrypt traffic before HTTP requests enter the servlet container. Tomcat can perform this using **Java's JSSE** or **OpenSSL integrated through a JSSE-compatible layer**. Both serve the same HTTPS goal, yet differ in cryptographic libraries, native deployment, certificate handling, and diagnostic tooling.

A common misconception is that **the OpenSSL TLS implementation means the APR/Native HTTP Connector**. Modern Tomcat branches run NIO/NIO2 HTTP Connectors paired with various TLS implementations. The legacy APR Connector was removed in Tomcat 10.1, whereas **OpenSSL via Tomcat Native remains supported**. On Tomcat 11 running in a compatible environment, OpenSSL can also be accessed via the **Foreign Function & Memory (FFM) API from Java 25**.

This lesson focuses on choosing and configuring the right implementation, without assuming "native is always faster" or "having OpenSSL installed means Tomcat automatically uses it."

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the TLS protocol, NIO/NIO2 HTTP Connectors, JSSE, Java security providers, and native OpenSSL.
- Trace the path of a TLS handshake and HTTPS data before entering Coyote/Catalina.
- Identify `sslImplementationName` classes corresponding to Java JSSE, Tomcat Native, and Tomcat 11 FFM.
- Configure TLS using PKCS12 Java keystores and PEM certificates/private keys.
- Understand the independence between **TLS implementation** and **configuration style** on `SSLHostConfig`/`Certificate`.
- Recognize the role of `AprLifecycleListener`, `OpenSSLLifecycleListener`, and how they differ from the removed APR Connector.
- Explain relationships among SNI, ALPN, HTTP/2, mTLS, protocol/cipher policies, and certificate trust.
- Verify the active runtime implementation and diagnose handshake, native library, certificate, and performance issues.
- Plan safe operations, certificate rotation, and Tomcat/JDK/OpenSSL upgrades.

## 1. Separating Three Layers: HTTP Connector, TLS Implementation, and Crypto Library

Tomcat does not turn HTTPS into a separate Servlet API. Requests still traverse the HTTP Connector and Tomcat processing pipeline once TLS decrypts them into valid HTTP bytes.

```text
Browser/HTTP client
     |
     | TCP + TLS records
     v
Tomcat HTTP Connector: Http11NioProtocol / Http11Nio2Protocol
     |
     +---- Socket/Endpoint orchestrates I/O and TLS handshake
     |           |
     |           +---- Java JSSE implementation
     |           |          |
     |           |          +---- JDK JSSE/JCA/JCE provider
     |           |
     |           +---- OpenSSL implementation
     |                      |
     |                      +---- Tomcat Native (JNI/APR -> OpenSSL)
     |                      +---- Or Tomcat 11 + Java 25 FFM -> OpenSSL
     |
     v
TLS decrypted into HTTP request bytes
     |
     v
Coyote HTTP parser -> CoyoteAdapter -> Catalina
     |
     v
Engine / Host / Context / Filter / Servlet
```

| Component | Primary Role | Do Not Confuse With |
|---|---|---|
| `Http11NioProtocol`, `Http11Nio2Protocol` | HTTP/TCP endpoint and request handling | Choice of TLS cryptographic library |
| `SSLImplementation` | Tomcat's internal abstraction selecting the TLS backend | JVM-wide Java `Security Provider` |
| `JSSEImplementation` | Uses the JDK's JSSE mechanism | A standalone APR Connector |
| `OpenSSLImplementation` | Integrates OpenSSL behind a JSSE-compatible interface | Requiring `Http11AprProtocol` |
| `SSLHostConfig` and `Certificate` | TLS/certificate settings per TLS virtual host | Automatically picking native vs. Java backend |
| `AprLifecycleListener` | Initializes/detects Tomcat Native/OpenSSL | Resurrecting the removed APR HTTP Connector |

In Tomcat, `org.apache.tomcat.util.net.SSLImplementation` is the extension point for TLS implementations. It does not require applications to supply custom `SSLContext` objects or write encryption code in Servlets.

### 1.1. The TLS Handshake Happens Before the Servlet

A typical HTTPS exchange looks like:

```text
Client                             Tomcat TLS endpoint
  |                                          |
  | ClientHello (TLS versions, SNI, ALPN)    |
  |----------------------------------------->|
  |                              Select SSLHostConfig/certificate
  | ServerHello, certificate, key exchange   |
  |<-----------------------------------------|
  | Verify hostname, CA, certificate         |
  | Establish keys and complete handshake    |
  |<========================================>|
  | HTTP/1.1 or HTTP/2 inside TLS            |
  |----------------------------------------->|
  |                              Decrypt -> HTTP parser
  |                              -> Servlet request processing
  | Encrypted HTTP response                  |
  |<-----------------------------------------|
```

Simplified diagram: exact message counts and ordering depend on TLS 1.2/1.3, session resumption, certificate type, and client authentication settings. Servlets normally see only post-TLS requests; `request.isSecure()` or TLS request attributes do not replace verifying real network-layer security.

## 2. What Is JSSE?

**Java Secure Socket Extension (JSSE)** is the Java platform's TLS API and implementation suite. Representative interfaces and classes:

- `javax.net.ssl.SSLContext`: configures TLS context with key/trust managers and providers.
- `javax.net.ssl.SSLEngine`: TLS engine decoupled from blocking sockets, suited to asynchronous I/O.
- `javax.net.ssl.SSLSocket`: socket-based TLS API.
- `javax.net.ssl.KeyManagerFactory`: loads private keys and certificate chains for server/client identity.
- `javax.net.ssl.TrustManagerFactory`: verifies peer chains the application chooses to trust.
- `java.security.KeyStore`: key/certificate store abstraction, typically backed by PKCS12 or provider-supported stores.

**The `javax.net.ssl` package name remains valid on Tomcat 10/11.** Changing `javax.servlet` to `jakarta.servlet` affected Servlet/Jakarta EE APIs, not Java Standard Edition TLS APIs.

### 2.1. Java Security Provider vs. TLS Backend

The JVM maintains a list of `java.security.Provider` entries supplying JCA/JCE/JSSE algorithms and implementations. A standard JDK ships a default TLS provider, though enterprises may plug in custom providers for HSMs or compliance.

When Tomcat selects:

```text
org.apache.tomcat.util.net.jsse.JSSEImplementation
```

Tomcat uses the default or JVM-configured JSSE provider. Seeing `JSSEImplementation` **does not guarantee the exact same cryptographic library across every JDK**. Check the JDK vendor, version, providers, `java.security`, and disabled-algorithm policies.

TLS 1.3, ALPN, algorithm/provider availability, and cipher suites depend simultaneously on Tomcat, the JDK, and security providers. Upgrading Java can alter supported or disabled algorithms even when `server.xml` stays unchanged.

### 2.2. Strengths and Considerations of JDK JSSE

| Strengths | Considerations |
|---|---|
| Needs no separate Tomcat Native library for HTTPS | Depends on JDK/provider TLS support |
| Aligns cleanly with JVM security policies | Provider/JDK updates can change ciphers and disabled algorithms |
| Integrates with Java KeyStore, TrustStore, HSM/providers | Some private keys in hardware/OS stores need specific providers |
| Diagnosable via JDK JSSE logs | Handshake debug logs are huge; guard sensitive output |
| Deployment is usually simpler than native OpenSSL | Not automatically faster across every workload |

JSSE is the predictable default when an application has no specific requirement for OpenSSL features, providers, or benchmark-proven gains.

## 3. What Is OpenSSL via Tomcat Native?

Apache Tomcat Native is an optional native library. On supported platforms, it bridges Tomcat to OpenSSL via a native/JNI layer. With NIO or NIO2 Connectors, Tomcat keeps Java's HTTP endpoint model while offloading TLS records and cryptographic operations to OpenSSL.

Usually configured via:

```text
org.apache.tomcat.util.net.openssl.OpenSSLImplementation
```

Potential benefits include OpenSSL algorithms/features, native library optimizations, or consistency with OpenSSL-based infrastructure. However, you must also manage:

- A `tomcat-native` version compatible with your running Tomcat version.
- OpenSSL versions, CVE patches, crypto policies, and ABI compatibility.
- Native library discovery via OS/JVM library paths.
- CPU architecture, OS, library read permissions, and runtime dependencies.
- Deployment, rollback, and testing whenever Java, Tomcat, or OpenSSL changes.

### 3.1. Do Not Confuse with the APR/Native HTTP Connector

Older Tomcat releases included `org.apache.coyote.http11.Http11AprProtocol` and APR-specific HTTP/AJP Connectors. Those Connectors were deprecated in Tomcat 10.0 and **removed in Tomcat 10.1**. That does not mean OpenSSL support was removed.

| Combination | Historical Tomcat 9/10.0 | Tomcat 10.1/11 |
|---|---|---|
| NIO HTTP + JDK JSSE TLS | Yes | Yes |
| NIO/NIO2 HTTP + OpenSSL via Tomcat Native | Yes | Yes |
| APR/Native HTTP Connector (`Http11AprProtocol`) | Legacy/deprecated | **Removed** |
| OpenSSL via Java FFM instead of JNI | Not standard in those branches | **Tomcat 11 + Java 25+** per version docs |

When upgrading an older `server.xml` containing `Http11AprProtocol`, change `protocol` to `Http11NioProtocol` or `Http11Nio2Protocol`, then configure `sslImplementationName` accordingly. Copying old APR attributes verbatim onto NIO without checking current docs can cause attributes to be ignored or break startup.

### 3.2. Native Initialization Listener

When using Tomcat Native, the `Server` section of `server.xml` may declare:

```xml
<Listener className="org.apache.catalina.core.AprLifecycleListener" />
```

The Listener initializes and detects the native library. Once loaded and properly configured, Tomcat can automatically select the OpenSSL backend for Connectors. You can also **explicitly pin the implementation** per Connector to prevent unexpected backend changes.

Adding the Listener alone does not prove the native library is present or active: check startup logs and verify the live backend. Tomcat 11 with Java 25/OpenSSL FFM uses a different listener (Section 4).

## 4. OpenSSL via Java FFM on Tomcat 11

Tomcat 11 documentation describes another path to OpenSSL: the **Foreign Function & Memory API** in Java 25+. This allows invoking OpenSSL native functions without the traditional JNI/Tomcat Native wrapper.

Implementation class documented in Tomcat 11:

```text
org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation
```

Corresponding Listener in `server.xml`:

```xml
<Listener className="org.apache.catalina.core.OpenSSLLifecycleListener" />
```

This is a **Tomcat/JDK branch-dependent feature**, not a class name usable on Tomcat 10.1 or JDK 17/21. Verify Java version, available OpenSSL libraries, native access policies, and your Tomcat release's prerequisites. If a Java 17/21 deployment lacks an appropriate native setup, running JDK JSSE is completely normal, not an error.

### 4.1. Comparing Both OpenSSL Paths

| Criterion | Tomcat Native/JNI | Tomcat 11 Java FFM |
|---|---|---|
| TLS engine | OpenSSL | OpenSSL |
| Java → native bridge | `tomcat-native` / JNI, APR integration | Java FFM API |
| Implementation class | `org.apache.tomcat.util.net.openssl.OpenSSLImplementation` | `org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation` |
| Listener | `AprLifecycleListener` | `OpenSSLLifecycleListener` |
| Requirements | Compatible Tomcat Native/OpenSSL | Tomcat 11 and Java 25+, compatible OpenSSL |
| Benefits to verify | Features, compatibility, and performance | Features, compatibility, and performance |

FFM **does not** mean TLS runs purely in Java. It still calls native OpenSSL. Track Tomcat and JDK release notes before designing new production systems around FFM.

## 5. How Tomcat Selects the TLS Implementation

`sslImplementationName` is an attribute on NIO/NIO2 Connectors. Three common classes:

| `sslImplementationName` | Backend | Prerequisite |
|---|---|---|
| `org.apache.tomcat.util.net.jsse.JSSEImplementation` | JDK JSSE | Compatible JSSE provider |
| `org.apache.tomcat.util.net.openssl.OpenSSLImplementation` | OpenSSL via Tomcat Native | Native library/OpenSSL loads cleanly |
| `org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation` | OpenSSL via FFM | Tomcat 11 + Java 25+ and compliant OpenSSL |

If `sslImplementationName` is **omitted**, Tomcat auto-selects based on available TLS backends and listener/native initialization. Without native or FFM, JDK JSSE is the normal choice. When OpenSSL native is detected, the default can shift to OpenSSL.

Consequently, two hosts with identical `server.xml` files but differing native libraries **can run two different TLS backends**. When reproducibility is needed for performance comparisons, audits, or HSM/Windows certificate stores, pin the backend explicitly and record verification output.

### 5.1. Do Not Mix Protocol Names and TLS Implementations

```xml
<!-- HTTP protocol/endpoint = NIO, TLS implementation = Java JSSE -->
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
           SSLEnabled="true">
    ...
</Connector>
```

Here, `protocol` chooses HTTP socket handling; `sslImplementationName` chooses the TLS backend. NIO can also use OpenSSL, and NIO2 can also use JDK JSSE. Never guess the TLS implementation solely from `protocol="HTTP/1.1"`.

## 6. Configuring JDK JSSE with a PKCS12 Keystore

Minimal example for Tomcat 10.1/11 serving direct HTTPS. Inside `$CATALINA_BASE/conf/server.xml` under `Service`, configure an NIO Connector:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate type="RSA"
                     certificateKeystoreType="PKCS12"
                     certificateKeystoreFile="conf/tls/site.p12"
                     certificateKeystorePassword="REPLACE_WITH_MANAGED_SECRET"
                     certificateKeyAlias="site" />
    </SSLHostConfig>
</Connector>
```

**This is an illustrative config.** File `conf/tls/site.p12` and alias `site` must exist and contain the private key and certificate chain for the right host; the password must be supplied via controlled secret management without committing literal secrets to Git. `type="RSA"` must match the deployed certificate type; EC certificates require the matching config.

| Component | Role |
|---|---|
| `SSLEnabled="true"` | Enables TLS on the Connector |
| `scheme="https"` / `secure="true"` | Exposes accurate HTTPS metadata to apps; does not encrypt if `SSLEnabled` is off |
| `sslImplementationName` | Pins JDK JSSE rather than auto-selecting |
| `SSLHostConfig` | TLS settings for one TLS virtual host |
| `protocols` | Restricts negotiable TLS versions |
| `Certificate` | Identifies server certificate/private key |
| `certificateKeystoreFile` | Java keystore holding server identity |
| `certificateKeyAlias` | Picks the right entry when multiple keys exist |

`protocols="TLSv1.2,TLSv1.3"` is a modern lab baseline; TLS 1.3 support still depends on the JDK/provider. In production, verify real client lists and organizational policies. Never re-enable SSLv3/TLS 1.0/TLS 1.1 just for one legacy client without a formal risk assessment.

### 6.1. Generating a Lab Certificate with keytool

Lab-only command on a JDK with `keytool`:

```bash
keytool -genkeypair \
  -alias site \
  -keyalg RSA -keysize 3072 \
  -validity 30 \
  -storetype PKCS12 \
  -keystore site.p12 \
  -dname "CN=localhost, OU=Lab, O=Example, C=VN" \
  -ext "SAN=dns:localhost,ip:127.0.0.1"

keytool -list -v -storetype PKCS12 -keystore site.p12
```

`keytool` prompts for passwords; never type production passwords on command lines or into shell history. Self-signed certificates are **not trustworthy for production**. Browsers or `curl` will reject them unless the cert/CA is added to a test trust store. On public endpoints, use trusted-CA certificates with exact Subject Alternative Names, complete intermediate chains, and renewal schedules.

### 6.2. Keystores Other Than PKCS12

JSSE/JCA can also use JKS, DKS, OS keystores, or HSMs depending on provider/JDK. For instance, Windows `Windows-MY-LOCALMACHINE` needs no PKCS12 file. When private keys sit in a Windows certificate store and cannot be exported as raw bytes, OpenSSL implementations may **not be able to use those keys**. In that case, pin `JSSEImplementation` and verify the Tomcat account has read permission on the private key.

Never copy a `certificateKeystoreFile` containing private keys across machines without access controls, auditing, backup protection, and rotation.

## 7. Configuring OpenSSL via Tomcat Native with PEM

Once the matching Tomcat Native/OpenSSL version is installed and verified loaded, an NIO Connector can use the OpenSSL backend:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           scheme="https"
           secure="true"
           sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate type="RSA"
                     certificateFile="conf/tls/site-cert.pem"
                     certificateKeyFile="conf/tls/site-key.pem"
                     certificateChainFile="conf/tls/site-chain.pem" />
    </SSLHostConfig>
</Connector>
```

Relative paths resolve from `CATALINA_BASE`. The certificate file holds the server certificate; the key file holds its private key; the chain file holds intermediate certificates **without repeating the server certificate**. If placing a full chain in the certificate file, check your exact Tomcat version's parser rules and avoid duplicating chains in both places.

Set OS permissions so only the Tomcat service account can read the private key and operators can manage/rotate it. Never put certificate private keys inside a WAR or webapp static content directories. Avoid passing secrets directly on shell command lines when safer mechanisms exist.

### 7.1. Does Native Support Java Keystores?

**Yes, potentially.** The key distinction Tomcat makes is:

1. **TLS implementation:** Java JSSE or OpenSSL.
2. **Configuration style:** JSSE-style attributes (keystore/truststore) or OpenSSL-style attributes (PEM files/keys/CAs).

Tomcat aims to support both configuration styles on modern TLS Connectors. Using `OpenSSLImplementation` does not force PEM files; using JDK JSSE does not forbid all PEM configs. However, **never mix JSSE keystore attributes and OpenSSL PEM private-key attributes in the same configuration group**—for example, setting both `certificateKeystoreFile` and `certificateKeyFile` inside one `Certificate`. Cross-style behavior also depends on providers and key types; verify after deployment.

Trust attributes form a separate group from certificate/key attributes. Connector docs specify per-group consistency rather than requiring the entire Connector to be strictly JSSE-only or OpenSSL-only.

### 7.2. OpenSSLConf: Use Only When Genuinely Needed

Tomcat supports `OpenSSLConf` and `OpenSSLConfCmd` inside `SSLHostConfig` when the OpenSSL backend is active. These directives call OpenSSL's `SSL_CONF` API and can **override** settings defined in `SSLHostConfig`/`Certificate`.

Use them only when standard Tomcat attributes cannot express a requirement, and verify against the loaded OpenSSL version's documentation. Under JDK JSSE, `OpenSSLConf` will not take effect as expected. Avoid copying native directives from old blog posts into production without checking OpenSSL 1.1.1/3.x differences and current security policies.

## 8. Installing and Identifying Tomcat Native Libraries

On Linux, Tomcat Native uses native libraries tied to APR/OpenSSL; on Windows, Tomcat Native ships matching binaries. Exact installation varies by OS distribution, Tomcat package, and CPU architecture.

Check in order:

1. Identify the **exact versions** of Tomcat and Java running, not just expected package names.
2. Pick a Tomcat Native version compatible with your Tomcat branch from a trusted source.
3. Ensure the OpenSSL version is supported, patched for CVEs, and compliant with crypto policy.
4. Install native libraries and dependencies per platform docs; never copy `.dll`/`.so` files from unverified sources.
5. Configure `AprLifecycleListener` or the OpenSSL activation mechanism supported by your Tomcat version.
6. Restart the **right instance** and read startup logs to confirm native loading and OpenSSL initialization.
7. If pinning `OpenSSLImplementation`, confirm the Connector starts and accepts handshakes.

`openssl version -a` reports the **OpenSSL command-line binary** version; it does not prove Tomcat's JVM loaded that same library. Cross-check Tomcat logs, the actual native library path loaded, and live Connector tests.

### 8.1. When Native Fails to Load

Symptoms include library not found, wrong bitness/architecture, missing dependencies, ABI mismatch, blocked file permissions, or an OpenSSL version below minimum requirements. Without `sslImplementationName`, Tomcat may fall back to JSSE depending on config; when **pinning** an unavailable native implementation, the Connector fails to initialize.

Never work around failures by removing TLS, disabling certificate checks, or downgrading protocols. If service must continue while investigating, intentionally switch to a tested `JSSEImplementation` config and restart cleanly, recording the backend change in your runbook.

## 9. SSLHostConfig, SNI, and Certificate Selection

One HTTPS Connector can serve multiple hostnames. During the TLS handshake, clients usually send **SNI (Server Name Indication)** so the server selects the right certificate/`SSLHostConfig` before HTTP decryption.

Example with two TLS virtual hosts sharing one Connector:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true"
           defaultSSLHostConfigName="api.example.test"
           sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation">
    <SSLHostConfig hostName="api.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/tls/api.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_API_SECRET"
                     type="RSA" />
    </SSLHostConfig>
    <SSLHostConfig hostName="admin.example.test"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/tls/admin.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_ADMIN_SECRET"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
```

`defaultSSLHostConfigName` must match a declared `hostName`. If a client omits SNI or sends an unmatched hostname, the default SSL host is used; that default cert may not match the client's hostname, triggering client-side hostname verification failures. SNI **does not replace Tomcat's `Host` header routing** once HTTP is decrypted.

One `SSLHostConfig` can offer multiple certificates of different types (e.g., RSA and EC) where version/implementation allows. Never place two `Certificate` entries of the same `type` under one host arbitrarily; certificate choice depends on the handshake, supported signature algorithms, and configuration.

### 9.1. ALPN and HTTP/2

**ALPN (Application-Layer Protocol Negotiation)** is a TLS extension letting client/server pick the application protocol, such as `h2` or `http/1.1`. The TLS implementation provides negotiation, while HTTP/2 must be enabled and handled by the HTTP Connector.

Example:

```xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig>
        <Certificate certificateKeystoreFile="conf/tls/site.p12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>
    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
```

Having `UpgradeProtocol` does not guarantee HTTP/2 works on every JDK/provider. Verify ALPN and cipher/TLS version compatibility on both sides. NIO/NIO2 with Java JSSE on modern JDKs runs HTTP/2 natively; it is no longer true that native libraries are **mandatory** just to get HTTP/2.

## 10. mTLS: Server Certificate vs. Client Trust

Standard TLS servers present a certificate so clients authenticate the server. With **mutual TLS (mTLS)**, the server also requests a client certificate and validates its chain. Key distinction:

- **Server key material:** private key and certificate chain configured via `Certificate`.
- **Server trust material:** trusted CAs/certificates used to validate **clients** in mTLS.
- **Client trust material:** CAs trusted by the client to verify the **server**; configured on the client, not in Tomcat's `truststoreFile`.

Example `SSLHostConfig` using a JSSE-style truststore:

```xml
<SSLHostConfig protocols="TLSv1.2,TLSv1.3"
               certificateVerification="required"
               truststoreType="PKCS12"
               truststoreFile="conf/tls/client-ca-trust.p12"
               truststorePassword="REPLACE_TRUSTSTORE_SECRET">
    <Certificate certificateKeystoreType="PKCS12"
                 certificateKeystoreFile="conf/tls/server.p12"
                 certificateKeystorePassword="REPLACE_SERVER_SECRET"
                 type="RSA" />
</SSLHostConfig>
```

`certificateVerification="required"` requires valid client certificates per configured trust policy. `optional` requests one if the client offers it; `none` is the default for most public HTTPS. Tomcat also supports `optionalNoCA` on supporting backends, though it alters CA checking and is unsuitable for casual production use.

In OpenSSL configuration style, the trust source may be `caCertificateFile` or `caCertificatePath`. **Do not** assume JSSE `truststoreFile` and OpenSSL `caCertificateFile` can be combined arbitrarily; pick a consistent style and verify trust attributes and live handshakes.

Remember that Connector-level mTLS can affect the entire virtual host/port, not just a single servlet. In some setups, `CLIENT-CERT` security constraints interact with client certificate prompting. Test with valid certs, missing certs, and certs from untrusted CAs.

## 11. Cipher Suites and Protocol Policies

Tomcat 10.1/11 lets you configure protocols via `SSLHostConfig.protocols` and corresponding cipher settings. Key attributes to distinguish:

| Attribute | Meaning |
|---|---|
| `protocols` | Enabled TLS versions, e.g., `TLSv1.2,TLSv1.3` |
| `ciphers` | Cipher suites for TLS 1.2 and below in Tomcat/OpenSSL notation |
| `cipherSuites` | Cipher suites specifically for TLS 1.3 |
| `honorCipherOrder` | Influences preference order as supported by the backend |
| `certificateVerification` | Client certificate requirement policy |
| `OpenSSLConf` | Specialized native OpenSSL directives; can override other attributes |

Do not copy old cipher strings like `HIGH:!aNULL:...` from a blog post assuming all TLS 1.3 ciphers are applied. TLS 1.3 uses its own suite set, and JDK providers enforce JVM disabled algorithms. When unsupported ciphers are configured, Tomcat may ignore them and log startup warnings.

Recommended process:

1. Start from the secure defaults of an up-to-date Tomcat/JDK.
2. Customize ciphers only for concrete compatibility, compliance, or measured requirements.
3. Test TLS 1.2/1.3, actual negotiated ciphers, certificate algorithms, and ALPN.
4. Ensure you neither accidentally enable weak suites nor eliminate every shared client cipher.
5. Re-test after OpenSSL/JDK updates: default and provider behaviors can shift.

## 12. Verifying Live TLS with OpenSSL and curl

**Do not treat a clean startup as sufficient.** Verify the chosen backend in logs and test handshakes from a real client.

### 12.1. Commands for Testing TLS and Certificates

In a lab environment (substitute actual hostnames/ports):

```bash
# Test TLS 1.3, certificate, and SNI
openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_3 -showcerts

# Test TLS 1.2 and ALPN
openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_2 -alpn h2,http/1.1

# With a trusted CA to verify the server:
openssl s_client -connect api.example.test:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -CAfile ca-for-test.pem

# View expiry/issuer of a PEM certificate
openssl x509 -in site-cert.pem -noout -dates -subject -issuer
```

`s_client` can print certificate chains or verification details even when overall validation fails; read the **verify return code**, negotiated protocol/cipher, and ALPN. `-servername` is critical for targeting the right SNI virtual host. Never treat a handshake without `-verify_hostname` as proof of valid hostname matching.

### 12.2. Testing HTTP Inside TLS

```bash
# Certificate signed by lab CA; curl verifies hostname and trust.
curl --verbose --cacert ca-for-test.pem \
  https://localhost:8443/

# When HTTP/2 is enabled on the Connector and supported by client:
curl --verbose --http2 --cacert ca-for-test.pem \
  https://localhost:8443/
```

If the lab uses a self-signed certificate, `ca-for-test.pem` must contain the matching certificate/CA. **Never use `curl -k` or `--insecure` to confirm a secure production setup**; those flags bypass client certificate validation and hide trust/hostname faults.

### 12.3. Identifying Which Backend Tomcat Is Using

Combine three pieces of evidence:

1. `server.xml`: explicit `sslImplementationName` vs. auto-selected.
2. Startup logs: Tomcat Native/OpenSSL loaded/initialized vs. JSSE selected, or native load errors.
3. Live TLS handshake results: protocol, cipher, certificate chain, ALPN, and mTLS.

A client observing TLS 1.3 or ECDHE **cannot tell on its own** whether the server runs JDK JSSE or native OpenSSL: both backends can support the same protocols and ciphers. Use configs, logs, and JVM instrumentation to prove the active implementation rather than guessing from `openssl s_client` alone.

## 13. Diagnosing Handshake and Connector Startup Failures

| Symptom | Causes to Check | Action |
|---|---|---|
| Connector fails to bind/listen on 8443 | Port conflict, config error, or unreadable private key | Read startup logs; check which process holds the port |
| `ClassNotFoundException` on OpenSSL implementation | Class absent in version, or wrong native/FFM setup | Verify Tomcat/Java branches and pin a valid backend |
| Native library not found | Wrong library path, missing DLL/`.so`, wrong architecture | Check paths, permissions, and dependencies |
| `UnsatisfiedLinkError` / symbol lookup | Tomcat Native/OpenSSL ABI or version mismatch | Install matching native binary and vendor updates |
| `Keystore was tampered with` / wrong password | Wrong password, keystore file, or store type | Check file, alias, type, and secret injection |
| `No available certificate` | Missing alias, unusable key, or chain/key mismatch | Check keystore/PEM, EKU, and private key |
| `handshake_failure` | No shared protocol/cipher/signature algorithm | Compare TLS versions, cipher lists, certificate algorithms |
| `protocol_version` | No overlapping TLS version between client and server | Upgrade client/JDK; avoid enabling weak TLS |
| `unknown_ca` | Client distrusts server CA or server distrusts client CA in mTLS | Check chains/trust on both sides separately |
| `bad_certificate` / `certificate_required` | Bad client cert or mTLS required | Check truststore, EKU, validity, and client cert |
| Hostname mismatch | SAN misses host, wrong SNI, or default certificate | Check SNI, `SSLHostConfig.hostName`, and SAN |
| HTTP/2 not selected | Missing HTTP/2 `UpgradeProtocol`/ALPN or provider limit | Check NIO, JDK/provider, and client ALPN |
| Native slower than JSSE | Different overhead/cipher/CPU or mismatched workloads | Benchmark fairly with identical TLS policy, certs, and load |

### 13.1. Enabling Controlled JSSE Logging

To diagnose Java JSSE in staging, pass to the JVM:

```text
-Djavax.net.debug=ssl,handshake
```

This is a **JDK JSSE diagnostics flag**, not a full equivalent log switch for native OpenSSL handshakes. Logs grow huge and expose sensitive transcript/certificate details; enable temporarily, restrict access, and turn off after diagnosis.

Inspect Tomcat Connector/Endpoint and native lifecycle logs per your logging setup. When exceptions occur, find the **first root exception** at Connector startup or handshake failure rather than just the final `handshake_failure` line.

### 13.2. Windows Certificate Store Issues

In some Windows certificate stores, private keys cannot be exported in encoded form by Java providers. Java JSSE can use those keys via SunMSCAPI/keystore providers, whereas OpenSSL cannot always access them. Symptoms often appear when the server switches to OpenSSL automatically after installing native libraries.

The fix is pinning:

```xml
sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
```

and verifying the Tomcat service account has permissions on the certificate private key. Never bypass policy by exporting restricted keys from an HSM or Windows Store.

## 14. TLS Termination at a Reverse Proxy: Does Tomcat Need Native?

Many systems place Nginx, Apache HTTP Server, Envoy, or a load balancer in front of Tomcat to terminate TLS:

```text
Client ====== HTTPS ======> Reverse proxy
                                |
                                | Internal HTTP or internal HTTPS/mTLS
                                v
                            Tomcat Connector
                                |
                                v
                            Servlet
```

If the proxy **already decrypts TLS** and forwards plain HTTP to Tomcat, choosing JSSE vs. OpenSSL on Tomcat **has no direct impact on browser-to-proxy TLS**. Therefore, there is no reason to install Tomcat Native just to "speed up client HTTPS" when handshakes terminate entirely at the proxy.

However, proxy → Tomcat may still require HTTPS or mTLS across untrusted networks or security zones. In that case, Tomcat needs a TLS Connector on the internal segment. Define clearly where TLS terminates and who owns certificates, client authentication, cipher policies, and rotation.

`Forwarded`/`X-Forwarded-Proto` headers, `RemoteIpValve`, `proxyName`, `proxyPort`, and `scheme`/`secure` only inform Tomcat of the external scheme when configured properly. **They do not encrypt the internal transport.** Trust proxy headers only from trusted proxies; never let Internet clients spoof headers treated as HTTPS proof or real client IPs.

## 15. Performance: Measure Before Choosing Native

There is no universal rule that "OpenSSL is always faster than JSSE" or "JSSE is always lighter than native." Results depend on:

- JDK/OpenSSL versions, compiler flags, and CPU acceleration (AES-NI, crypto extensions).
- TLS 1.2/1.3, cipher suites, RSA/ECDSA, key sizes, and certificate chains.
- Ratio of full handshakes to session resumption, and HTTP/2 connection reuse.
- New connection rate, requests per connection, payload sizes, and concurrency.
- Native boundary overhead, memory buffers, GC, and NIO/NIO2 scheduling.
- Where TLS terminates (Tomcat vs. proxy), JDK security providers, and TLS extensions.

### 15.1. Designing a Fair Benchmark

1. Fix hardware/VM, Tomcat/JDK, app, keystore/certificate, and TLS policy.
2. Run a JDK JSSE baseline on NIO.
3. Change **only the TLS implementation** to OpenSSL Native; verify it actually loaded.
4. On Tomcat 11/Java 25 where supported, benchmark FFM separately under matching settings.
5. Test both handshake-heavy workloads and reused-connection request workloads.
6. Measure throughput, p50/p95/p99, CPU, native memory, heap, GC, handshake errors, and disconnect rates.
7. Confirm identical negotiated protocols/ciphers/certificates; never compare unequal security levels.
8. Repeat with representative scale and choose the backend offering measurable gains at acceptable operational cost.

`maxThreads`, `maxConnections`, and `acceptCount` govern Connector thread/connection queuing, not direct "crypto acceleration" knobs. Raising them blindly can overload CPU, heap, or downstream pools when TLS handshakes bottleneck.

## 16. Upgrades and Certificate Rotation

Both TLS implementations and certificates have operational lifecycles. When updating:

- Upgrading OpenSSL: verify ABI, cipher/provider behavior, security policies, and Tomcat Native compatibility; plan restarts.
- Upgrading JDK: check JSSE disabled algorithms, TLS 1.3/ALPN, keystore providers, and HSM/OS integrations.
- Upgrading Tomcat: read migration notes for Connectors, `SSLHostConfig`, certificate attributes, and native/FFM backends.
- Rotating certificates: check private key match, SAN, certificate chain, expiry, alias, and read permissions.
- Monitor `notBefore`/`notAfter` of the certificate **actually served**, not just candidate files on disk.

Tomcat 11 includes `org.apache.catalina.security.TLSCertificateReloadListener` to detect nearing expiry and **reload certificate configurations already updated externally** per listener settings. The Listener does not request/renew certificates itself, does not re-read `server.xml`, and does not replace verifying the live cert after rotation. On other versions, verify supported reload mechanisms or use rolling restarts.

When switching backends from JSSE to OpenSSL, certificates may sit in keystores/providers unreadable by the new backend—especially HSMs or Windows OS stores. Verify with live TLS handshakes before returning updated nodes to load balancers.

## 17. Tomcat Version Notes

| Environment | TLS Implementation Notes |
|---|---|
| Tomcat 9 | Supports JDK JSSE and OpenSSL via Tomcat Native; legacy environments may still use APR Connectors |
| Tomcat 10.0 | JSSE/NIO/NIO2 and OpenSSL; APR/Native HTTP Connector deprecated |
| Tomcat 10.1 | APR HTTP/AJP Connector removed; NIO/NIO2 retain Java JSSE or OpenSSL via Tomcat Native |
| Tomcat 11 | Continues NIO/NIO2 and JSSE/OpenSSL; docs add OpenSSL FFM with Java 25+ |
| Older JDK/other providers | TLS 1.3, ALPN, and supported algorithms can vary; never infer from Tomcat config alone |

In Tomcat 10/11, Servlet APIs moved from `javax.servlet` to `jakarta.servlet`, yet Java SE's JSSE APIs remain `javax.net.ssl`. Never alter standard JDK JSSE/JCA class names because of the Servlet namespace change.

## 18. Practice Lab: Comparing JSSE and OpenSSL

Perform entirely in **lab/staging**, never directly on production Connectors:

1. Create a PKCS12 keystore `site.p12` with a matching SAN for `localhost`; configure HTTPS 8443 using `JSSEImplementation` per Section 6.
2. Run Tomcat `configtest`, start the lab instance, and inspect Connector logs.
3. Use `openssl s_client` and `curl --cacert` to verify TLS 1.2, TLS 1.3, certificate validity, and SNI.
4. If JDK/client supports HTTP/2, add `Http2Protocol` and verify ALPN selects `h2`.
5. Prepare the **exact compatible** Tomcat Native/OpenSSL build; switch to `OpenSSLImplementation` using tested PEM certs or keystores.
6. Confirm the native library loads, the Connector starts, and all certificate/protocol tests continue to pass.
7. If running Tomcat 11 + Java 25 with appropriate native access, test the FFM implementation separately.
8. Under a fixed workload, compare p95 latency, CPU, TLS handshake rate, native memory, and errors.
9. Induce controlled failures: bad alias, expired lab cert, missing intermediate, or wrong SNI; record errors and diagnostic steps.
10. Restore safe configs, delete lab keys/certs per policy, and document the recommended backend based on measurements.

The expected outcome is not crowning one "universal best backend," but building an evidence table covering versions, backends, certificate styles, live protocols/ciphers/ALPN, operability, and performance.

## 19. Production Checklist

- [ ] Confirmed whether TLS terminates at Tomcat or a reverse proxy; if Tomcat, identified the exact HTTPS Connector.
- [ ] Pinned `sslImplementationName` where reproducibility/provider control is needed.
- [ ] Not using `Http11AprProtocol` on Tomcat 10.1/11; native TLS distinguished from the removed APR Connector.
- [ ] Verified Tomcat Native/OpenSSL or Tomcat 11 FFM actually loads cleanly when chosen.
- [ ] Not mixing JSSE keystore and OpenSSL PEM attributes across incompatible groups.
- [ ] Certificates have accurate SANs, matching private keys, full chains, and valid dates.
- [ ] Private keys, keystore passwords, and HSM access are protected via OS permissions/secret managers.
- [ ] TLS protocol/cipher policies meet requirements; TLS 1.2/1.3 tested from real clients.
- [ ] SNI virtual hosts and default certificate behave cleanly both with and without SNI.
- [ ] If HTTP/2 is used, ALPN `h2` verified against live connections.
- [ ] If mTLS is used, CA/truststores and all client-certificate scenarios are tested.
- [ ] Startup logs free of TLS init errors, unsupported ciphers, bad aliases, or native load failures.
- [ ] Expiry monitoring and rotation/rollback procedures are in place.
- [ ] Long-term TLS debug logging disabled and logs kept free of keys, cookies, or secrets.
- [ ] Benchmarks never compare two backends under unequal protocols, ciphers, or security levels.
- [ ] Tracking JDK, Tomcat, Tomcat Native, and OpenSSL patches per organizational policy.

## 20. Key Takeaways

- **TLS implementation** is not **HTTP Connector**. NIO/NIO2 can run JDK JSSE or OpenSSL.
- `JSSEImplementation` uses Java's JSSE provider; `OpenSSLImplementation` uses OpenSSL via Tomcat Native; Tomcat 11 adds OpenSSL via Java 25 FFM.
- APR/Native HTTP Connectors were removed in Tomcat 10.1, while OpenSSL TLS integration still works with NIO/NIO2.
- `SSLHostConfig`/`Certificate` manages TLS hosts/certificates; keystore style and PEM style do not lock you to a single backend.
- `sslImplementationName` prevents accidental backend differences across environments.
- TLS policy, SNI, ALPN, mTLS, truststores, and chains must be verified with live handshakes.
- Choosing native vs. Java should rest on compatibility, security, operability, and benchmarks—not technology labels.

## References

- [Apache Tomcat 11 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — HTTP Connector: SSL Support](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 10.1 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html)
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Apache Tomcat — Migration Guide to 10.1](https://tomcat.apache.org/migration-10.1.html)
- [Apache Tomcat — APR/Native Library Documentation](https://tomcat.apache.org/native-doc/)
- [Java SE — Java Secure Socket Extension Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)

Understanding JSSE, Native OpenSSL, and FFM clarifies **where HTTPS is actually processed**, ensures proper certificate/trust configuration, explains cross-deployment differences, and lets you upgrade Tomcat without inadvertently weakening TLS protection.
