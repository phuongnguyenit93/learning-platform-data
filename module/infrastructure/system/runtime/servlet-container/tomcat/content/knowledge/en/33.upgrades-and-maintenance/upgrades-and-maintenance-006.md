# Comparing Native Libraries and TLS Features

Apache Tomcat can terminate HTTPS connections using Java's JSSE or OpenSSL through a native integration layer. Both options serve TLS for the HTTP Connector, but they differ in cryptographic libraries, library loading, certificate formats, scalability, and operational requirements. During Tomcat maintenance or upgrades, understanding the active choice is essential to preserve TLS behavior, avoid library-loading failures, and properly leverage features of new releases.

In this lesson, "native library" refers to Apache Tomcat Native, typically packaged as `libtcnative-2` on Linux or `tcnative-2.dll` on Windows. It is the JNI layer connecting Tomcat to native libraries such as APR and OpenSSL. It is not a Java library that web applications need to add to their classpath.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish JSSE, Tomcat Native, and OpenSSL in the TLS processing path.
- Compare practical differences in protocols, ciphers, certificates, OCSP, performance, and operations.
- Choose appropriate configurations for NIO/NIO2 and recognize changes when upgrading Tomcat.
- Verify TLS after switching backends, detect library-loading errors, and troubleshoot handshake failures.

## 1. Where Does TLS Sit in Tomcat's Architecture?

When Tomcat directly terminates HTTPS, the Connector accepts the TCP connection, performs the TLS handshake, decrypts data, and passes the HTTP request into Catalina. The Servlet application processes the request after TLS is complete. The TLS backend therefore affects handshaking, encryption, certificate validation, and certain connection features; it does not alter the Servlet API or application business logic.

The processing flow can be illustrated as follows:

~~~mermaid
flowchart LR
    C[Browser or client] --> TCP[TCP connection]
    TCP --> NIO[Tomcat NIO or NIO2 Connector]
    NIO --> TLS[SSL implementation]
    TLS -->|JSSE| JDK[JSSE provider in JVM]
    TLS -->|OpenSSL| NAT[Tomcat Native JNI]
    NAT --> APR[APR and native OpenSSL]
    JDK --> HTTP[Decrypted HTTP request]
    APR --> HTTP
    HTTP --> CAT[Tomcat Catalina and application]
~~~

Two aspects must be kept separate:

1. **Connector I/O** determines how Tomcat accepts and processes sockets, such as NIO or NIO2.
2. **SSL implementation** determines which library performs TLS, such as JSSE or OpenSSL.

NIO does not mean JSSE. Both NIO and NIO2 Connectors can use JSSE or OpenSSL. Therefore, installing Tomcat Native does not mean you must switch to the legacy APR Connector.

If Tomcat sits behind a reverse proxy or load balancer that already terminates TLS, the upstream device negotiates TLS with the client. In that case, configure the correct scheme, port, and trusted proxy addresses in Tomcat; changing Tomcat's TLS backend may not affect external HTTPS connections.

## 2. Three Common Options

### 2.1 Java's JSSE

JSSE (Java Secure Socket Extension) is the built-in TLS API and implementation in Java. Tomcat uses the JVM's default JSSE provider—usually the provider bundled with the JDK—or another provider if the JVM is configured accordingly.

Characteristics:

- Does not require installing Tomcat Native or a separate OpenSSL library.
- Works with both NIO and NIO2.
- Keys and certificates are typically configured via a Java KeyStore, such as PKCS12 or JKS.
- Algorithms, TLS versions, and ciphers depend on the JDK version, provider, and security policy.
- Simpler deployment with fewer native dependencies and fewer CPU architecture or library-path issues.

JSSE is often the right starting point when the operations team wants fewer components to patch, or when certificates are stored in a Java KeyStore or the Windows Certificate Store.

### 2.2 OpenSSL via Tomcat Native

Tomcat Native provides the JNI layer for Tomcat to call OpenSSL. Depending on packaging and operating system, the native library may depend on separately installed APR and OpenSSL, or a binary package may bundle them together.

Characteristics:

- NIO/NIO2 can use OpenSSL as the TLS implementation.
- Can use PEM format for certificates and private keys.
- Supported protocols and algorithms depend on the loaded OpenSSL version, build options, and configuration.
- Can provide features available only in certain OpenSSL configurations, such as OCSP in Tomcat-supported setups.
- Adds operational requirements for managing native libraries, private key permissions, loader paths, 32/64-bit architecture, and OpenSSL security patches.

OpenSSL is not automatically faster than JSSE under every workload. Tomcat documentation notes that OpenSSL may be more optimized depending on the processor; performance decisions should rely on benchmarks of the actual system.

### 2.3 OpenSSL via Java Foreign Function and Memory API

In Tomcat 11, an additional option integrates OpenSSL via the Java Foreign Function and Memory (FFM) API on Java 25 or later. This approach uses:

- Implementation: `org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation`
- Global listener: `org.apache.catalina.core.OpenSSLLifecycleListener`

FFM allows Java to invoke native libraries without the traditional Tomcat Native JNI layer. This option is specific to Tomcat 11 and compatible Java versions; you cannot copy this configuration to Tomcat 10.1 or older JDKs. Using FFM also does not remove the need to install and patch the OpenSSL library that the implementation links against.

## 3. Comparison Table: JSSE vs. OpenSSL

| Criterion | JSSE in JVM | OpenSSL via Tomcat Native | OpenSSL via Java FFM |
|---|---|---|---|
| TLS component | JVM JSSE provider | OpenSSL invoked via JNI | OpenSSL invoked via Java FFM |
| Primary requirements | JDK with JSSE | Tomcat Native and compatible native libraries | Tomcat 11, Java 25+, and suitable OpenSSL library |
| Connector | NIO or NIO2 | NIO or NIO2 | NIO or NIO2 |
| Common key formats | JKS, PKCS12, platform cert stores | PEM or supported JSSE-style configuration | OpenSSL or JSSE-style config per version support |
| Algorithm source | JDK and JSSE provider | OpenSSL version and build | OpenSSL version and build |
| OCSP in Tomcat | Not supported for JSSE implementation | Yes, if Native is built with OCSP and OpenSSL-style config is used | Yes, if OpenSSL-style config is used and FFM requirements are met |
| Native dependencies | Low | Higher; must track JNI, APR/OpenSSL, and loader | Native OpenSSL present, without Tomcat Native JNI wrapper |
| Operations | Fewer components, familiar to Java teams | Requires managing OS-level native libraries | Requires managing newer JDK and OpenSSL library |
| Best suited for | Simplicity, compatibility, pure-Java operations | OpenSSL requirement or OpenSSL-specific features | Already on Tomcat 11 and wanting OpenSSL via FFM |

Do not infer feature support solely from the backend name. TLS 1.2, TLS 1.3, ciphers, signature algorithms, and key groups also depend on the specific JDK or OpenSSL build, security configuration, and connecting clients. Verify with actual handshakes on the exact deployment version.

## 4. TLS Differences to Evaluate

### 4.1 TLS Versions and Cipher Suites

JSSE derives protocol and algorithm capabilities from the JDK and its provider. OpenSSL derives them from the OpenSSL version and configuration loaded by Tomcat. Two servers with identical `server.xml` files can still negotiate TLS differently if their JDK or OpenSSL versions differ.

In new environments, generally allow TLS 1.2 and TLS 1.3 if all clients support both. Do not enable SSLv3, TLS 1.0, or TLS 1.1 just to preserve compatibility with legacy clients without a risk assessment. When legacy clients must be supported, identify the exact clients, narrow the compatibility scope, and establish a retirement plan.

Example restricting protocols in `SSLHostConfig`:

~~~xml
<SSLHostConfig protocols="TLSv1.2,TLSv1.3">
    <!-- Declare Certificate here -->
</SSLHostConfig>
~~~

TLS 1.2 and TLS 1.3 cipher lists use different configuration mechanisms. With OpenSSL, Tomcat also supports `OpenSSLConf` and `OpenSSLConfCmd` to invoke OpenSSL's `SSL_CONF` API. Use these commands only when standard `SSLHostConfig` attributes do not meet requirements; valid commands depend on the OpenSSL version.

### 4.2 Certificates and Private Keys

With JSSE, configuration usually references a KeyStore:

~~~xml
<Certificate
    certificateKeystoreFile="${catalina.base}/conf/server.p12"
    certificateKeystoreType="PKCS12"
    certificateKeystorePassword="REPLACE_WITH_SECRET"
    type="RSA" />
~~~

With OpenSSL, configuration can reference PEM files directly:

~~~xml
<Certificate
    certificateFile="${catalina.base}/conf/server.crt"
    certificateKeyFile="${catalina.base}/conf/server.key"
    certificateChainFile="${catalina.base}/conf/chain.crt"
    type="RSA" />
~~~

In these examples, `REPLACE_WITH_SECRET` is just a placeholder. Supply passwords through a configured, protected secret manager or property source; never commit real passwords to Git. Restrict private key read permissions to the Tomcat service account. Verify SANs, expiration, certificate chain, and certificate-to-private-key match before deployment.

When using OpenSSL, do not assume every private key from an OS certificate store can be read as a file. For instance, private keys in the Windows Certificate Store are not exposed by Java in encoded form to the OpenSSL implementation; in such cases, pin JSSE via `sslImplementationName`.

### 4.3 SNI and Multiple Virtual Hosts

SNI allows clients to send the hostname in the TLS ClientHello so the server selects the matching certificate configuration. Tomcat uses `SSLHostConfig` to declare per-host settings. When switching backends, test both the default hostname and every secondary hostname using clients that send proper SNI.

If a client omits SNI or sends an unmatched hostname, Tomcat may fall back to the default configuration. Returning the wrong website's certificate is often a host-selection configuration issue rather than a certificate defect.

### 4.4 ALPN and HTTP/2

HTTP/2 over TLS requires application-protocol negotiation via ALPN. ALPN capability depends on the JDK or OpenSSL version, Connector, and Tomcat's HTTP/2 configuration. After changing backends, verify that clients actually negotiate `h2`; simply loading a web page over HTTPS does not prove HTTP/2 is active.

### 4.5 Mutual TLS and Trust Stores

For mutual TLS (mTLS), clients also present certificates for Tomcat to authenticate. Verify:

- The CA used to validate client certificates is properly configured in the trust store or corresponding OpenSSL configuration.
- The `certificateVerification` mode matches application requirements.
- Client certificate chains can be validated and revocation policies are appropriate.
- The application trusts only certificate details supplied after Connector verification.

Do not confuse the server certificate with the client-authentication trust store. The two serve different purposes and lifecycles.

### 4.6 OCSP and Certificate Status Checking

OCSP checks client certificate status via a responder. According to Tomcat documentation, OCSP support is limited to NIO/NIO2 with the OpenSSL implementation—either Tomcat Native built with OCSP enabled or OpenSSL via FFM on Java 25+—and requires OpenSSL-style configuration. OCSP is not supported with the JSSE implementation or JSSE-style configuration.

Therefore, if a system relies on OCSP for mTLS, switching from OpenSSL to JSSE can break that capability. Review the authentication architecture and alternatives before converting.

### 4.7 FIPS and Compliance Requirements

You cannot conclude a system is FIPS-compliant merely because it uses OpenSSL or JSSE. Compliance depends on a certified cryptographic module, version, operating mode, deployment method, configuration, and audit scope. If FIPS is required, verify the exact approved provider/module and how Tomcat uses it, and record configuration and version evidence in operational records.

### 4.8 Performance

TLS performance encompasses handshake cost, data encryption, memory allocation, and Connector interaction. Results vary by CPU, JDK, OpenSSL, cipher suite, certificate size, new-connection rate, session resumption, and keep-alive ratio.

Do not switch to OpenSSL based solely on generic benchmarks. Measure at least:

- Throughput and latency under steady load.
- New handshakes per second and session reuse ratio.
- CPU, heap, native memory, and concurrent connections.
- Behavior during traffic spikes and across clients using different TLS versions.

Keep the machine, JDK, cipher suites, certificates, and load profile identical between measurements so results remain comparable.

## 5. Differences by Tomcat Version

When upgrading, distinguish the legacy APR Connector from NIO/NIO2 OpenSSL integration:

| Tomcat Line | Points to Note |
|---|---|
| Older versions with APR Connector | May contain `Http11AprProtocol` or `AjpAprProtocol`; verify support status of the exact branch before upgrading. |
| Tomcat 10.0 | APR/Native HTTP and AJP Connectors were deprecated. |
| Tomcat 10.1 | APR/Native HTTP and AJP Connectors were removed. Tomcat Native can still provide OpenSSL for NIO/NIO2. |
| Tomcat 11 | Continues OpenSSL support via Tomcat Native; adds OpenSSL via Java FFM on Java 25+. |

If the old configuration uses `Http11AprProtocol`, you cannot simply upgrade JARs or DLLs and keep the Connector as-is. Switch to `Http11NioProtocol` or `Http11Nio2Protocol`, then choose the JSSE or OpenSSL implementation. To keep using OpenSSL on Tomcat 10.1, verify and configure Tomcat Native for NIO/NIO2.

The name `AprLifecycleListener` still appears in Tomcat Native integration configs in current releases. That does not mean the old APR HTTP Connector still exists. The listener initializes native integration; the HTTP Connector remains NIO or NIO2.

## 6. Sample Configurations

The examples below illustrate the core structure for a test HTTPS Connector. Adjust ports, paths, certificate types, and secrets to match your environment. Do not copy sample passwords into production.

### 6.1 NIO with JSSE

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This configuration uses JSSE by default unless overridden and Tomcat does not auto-select OpenSSL. To pin JSSE even when Tomcat Native is installed, declare:

~~~xml
sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
~~~

Place that attribute on the `Connector` element.

### 6.2 NIO with OpenSSL via Tomcat Native

First install Tomcat Native along with dependencies compatible with the OS, CPU architecture, and JDK. Then configure the Connector:

~~~xml
<Listener className="org.apache.catalina.core.AprLifecycleListener" />

<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="${catalina.base}/conf/server.crt"
            certificateKeyFile="${catalina.base}/conf/server.key"
            certificateChainFile="${catalina.base}/conf/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

The listener initializes Tomcat Native. The `sslImplementationName` attribute explicitly selects the OpenSSL implementation so behavior does not depend on automatic selection. When deploying multiple Connectors, review listener settings and implementation selection in the documentation for your exact version.

### 6.3 NIO with OpenSSL via FFM on Tomcat 11

Use this example only when Tomcat 11 runs on Java 25 or later and the environment has a qualifying OpenSSL library:

~~~xml
<Listener className="org.apache.catalina.core.OpenSSLLifecycleListener" />

<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="${catalina.base}/conf/server.crt"
            certificateKeyFile="${catalina.base}/conf/server.key"
            certificateChainFile="${catalina.base}/conf/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Do not mechanically declare both `AprLifecycleListener` and `OpenSSLLifecycleListener` together. Select the listener matching the OpenSSL integration method in use.

### 6.4 Do Not Mix Two Certificate Attribute Styles

Tomcat supports JSSE-style and OpenSSL-style configuration. For example, `certificateKeystoreFile` belongs to JSSE style, whereas `certificateFile` and `certificateKeyFile` belong to OpenSSL style. Do not mix attributes from both styles within the same `SSLHostConfig` or `Certificate` block. If trust and certificate stores have distinct requirements, verify consistency rules for the exact Connector version before deploying.

## 7. Upgrade or Backend-Switch Process

Any TLS upgrade should have a recorded current state and a rollback plan.

1. **Capture baseline.** Record Tomcat, JDK, Connector, SSL implementation, OpenSSL version, protocols, ciphers, certificate types, trust store, mTLS, OCSP, and SNI hostnames.
2. **Inspect active configuration.** Review `server.xml`, included files, system properties, and secret injection. Look for `Http11AprProtocol`, `sslImplementationName`, `SSLHostConfig`, and certificate attributes.
3. **Check compatibility.** Cross-reference Tomcat Native version against Tomcat branch and JDK; check CPU architecture, ABI, APR/OpenSSL libraries, loader paths, and file permissions.
4. **Select target backend.** Pick JSSE if reducing native dependencies; pick OpenSSL if there is a verified technical need; pick FFM only when Tomcat and Java meet requirements.
5. **Convert configuration.** If retiring the legacy APR Connector, switch to NIO/NIO2. Pick one consistent certificate configuration style while preserving SNI, trust store, mTLS, protocols, and approved ciphers.
6. **Verify in staging.** Start Tomcat and read library-loading and handshake logs; test hostnames, chain, protocols, ciphers, ALPN, OCSP, and legacy clients that must be supported.
7. **Load test and roll out carefully.** Compare CPU, latency, throughput, and handshake errors. Roll out instance by instance or in small batches, monitoring before expanding.
8. **Maintain rollback capability.** Keep the old configuration, matching libraries, and artifact versions. Roll back only if you can restore both compatible configuration and compatible libraries together; do not pair new native libraries with an old Tomcat without verifying compatibility.

## 8. Post-Configuration Verification

### 8.1 Verifying the KeyStore

For JSSE configurations, use `keytool` to inspect aliases, certificate types, validity dates, and certificate chains:

~~~bash
"$JAVA_HOME/bin/keytool" -list -v   -keystore "$CATALINA_BASE/conf/server.p12"   -storetype PKCS12
~~~

Do not expose real passwords in shell history or shared logs. If a password prompt is needed, prefer interactive entry or the environment's secret manager.

### 8.2 Verifying the OpenSSL Library

Checking the OS OpenSSL version is only a reference step:

~~~bash
openssl version -a
~~~

This command's output does not prove Tomcat loaded that exact library. Tomcat may load a different OpenSSL build via the native library or loader path. Check Tomcat startup logs to identify the actual native library, OpenSSL version, and SSL implementation.

On Linux, you can check native library dependencies with OS tools, for example:

~~~bash
ldd /path/to/libtcnative-2.so
~~~

If any dependency reports `not found`, install the proper library or fix the loader configuration before restarting. On Windows, use a DLL dependency checker and confirm DLL architecture matches the JVM process.

### 8.3 Testing Handshakes from a Client

Check SNI, certificate chain, and verification result:

~~~bash
openssl s_client   -connect app.example.com:8443   -servername app.example.com   -showcerts   -verify_return_error   -CAfile ca-bundle.pem
~~~

Test TLS 1.2 and TLS 1.3 individually:

~~~bash
openssl s_client -connect app.example.com:8443   -servername app.example.com -tls1_2

openssl s_client -connect app.example.com:8443   -servername app.example.com -tls1_3
~~~

Test ALPN:

~~~bash
openssl s_client -connect app.example.com:8443   -servername app.example.com   -alpn h2,http/1.1
~~~

Read the output to verify the negotiated protocol, cipher, server certificate, verification status, and selected ALPN protocol. If the OpenSSL CLI is too old to support TLS 1.3 or ALPN, use a current client; a test tool limitation does not prove the server lacks the feature.

You can test HTTP from a client:

~~~bash
curl -v https://app.example.com/
~~~

Use `-k` only during intentional diagnostics because it skips certificate verification. A passing check must verify both the certificate chain and hostname.

### 8.4 Checking Inside Tomcat

After startup:

- Review logs to confirm the Connector bound to the right port and the intended SSL implementation initialized.
- Check for warnings regarding native libraries, dependencies, certificates, private keys, and ciphers.
- Call each SNI hostname and mTLS endpoint if applicable.
- Test HTTP/2 if enabled.
- Monitor handshake failures, connection counts, CPU, heap, and native memory under representative load.

Do not rely solely on Tomcat starting successfully. A Connector can start yet fail to serve the protocol, certificate, or hostname required by clients.

## 9. Common Failures and Remediation

| Symptom | Possible Cause | Investigation and Fix |
|---|---|---|
| Tomcat fails to load Tomcat Native | Wrong loader path, missing dependency, wrong architecture, or file permissions | Read startup logs, check DLL/SO dependencies, confirm 32/64-bit match and read permissions |
| OpenSSL implementation not found | Tomcat version does not support configured class or native library not loaded | Cross-reference class with the exact Tomcat branch docs; verify native initialization |
| TLS handshake fails | No common protocol/cipher, wrong certificate, or client sends wrong SNI | Use `openssl s_client`, read alerts, and inspect protocols, ciphers, and hostname |
| Private key unreadable | Wrong path, access permissions, or unsupported key format | Check Tomcat service user, file permissions, PEM/KeyStore format, and key-certificate match |
| Wrong certificate returned | SNI mismatch or default configuration selected | Inspect `server_name` sent by client, `SSLHostConfig` names, and default config |
| Switching to JSSE breaks OCSP | OCSP in Tomcat does not support JSSE implementation or JSSE-style config | Verify backend, OpenSSL configuration, and redesign certificate status checking |
| TLS 1.3 not negotiated | JDK/OpenSSL or client lacks support, or protocol restricted | Check actual loaded versions and test handshake with a compatible client |
| HTTP/2 falls back to HTTP/1.1 | ALPN not negotiated or incomplete HTTP/2 config | Inspect ALPN result, TLS provider version, and HTTP/2 configuration |
| Failure after upgrading to Tomcat 10.1 | Config still uses removed APR HTTP/AJP Connector | Switch to NIO/NIO2 and reconfigure SSL implementation |

When investigating, classify failures into three layers: Connector fails to initialize, TLS provider fails to initialize, or client handshake fails. Accurate classification prevents replacing certificates when the actual root cause is an unloaded native library.

## 10. Safe Maintenance Principles

- Track patches for Tomcat, JDK, Tomcat Native, APR, and OpenSSL. Systems using OpenSSL need a dedicated native-library patching process even when Tomcat's version stays unchanged.
- Do not copy native libraries from another host without verifying OS, architecture, ABI, JDK, and Tomcat compatibility.
- Do not leave private keys broadly readable. Restrict directory permissions and control who can modify Connector configs.
- Renew certificates before expiration; re-verify read permissions on the new private key, alias, and intermediate chain after renewal.
- Keep TLS configuration aligned with an approved baseline. Any protocol or cipher change must be tested against real client sets.
- Document the TLS backend and provider versions in operational inventory so incident responders know whether Tomcat uses JSSE or OpenSSL.
- If TLS terminates at a load balancer, manage TLS policy at that termination point and secure proxy-to-Tomcat traffic according to the system's network model.

## 11. Practical Scenario

A system currently runs an older Tomcat with an APR HTTP Connector and OpenSSL. The upgrade plan moves the application to Tomcat 10.1. Operations wants to retain OpenSSL for TLS because they use PEM certificates and require OCSP checking for client certificates.

Approach:

1. Record current protocols, ciphers, SNI, mTLS, OCSP, certificate chains, and handshake results.
2. Verify Tomcat Native compatibility with Tomcat 10.1, JDK, and OpenSSL in the new environment.
3. Replace the APR HTTP Connector with an NIO or NIO2 Connector.
4. Configure the OpenSSL implementation for the Connector and migrate certificate attributes to consistent OpenSSL style.
5. Verify Tomcat Native is built with OCSP enabled and confirm the responder and client certificates meet requirements.
6. Test TLS 1.2, TLS 1.3, SNI, ALPN, mTLS, and OCSP in staging.
7. Load test and roll out instance by instance; monitor handshake errors and certificate verification.

Without an OpenSSL-specific requirement, the team could evaluate JSSE to reduce native dependencies. However, because this scenario depends on Tomcat OCSP, switching to JSSE must be treated as a functional change requiring a verified alternative design.

## 12. Self-Check Exercises

1. What role does Tomcat Native play in TLS processing? Which component performs encryption and decryption?
2. Why can an NIO Connector still use OpenSSL?
3. Name three operational differences between JSSE and OpenSSL via Tomcat Native.
4. When upgrading to Tomcat 10.1, how should you handle `server.xml` if it still uses `Http11AprProtocol`?
5. Why is running `openssl version -a` on the server insufficient to confirm the OpenSSL version Tomcat is using?
6. Why can switching from OpenSSL to JSSE disable OCSP capability in a Tomcat configuration?
7. Which measurements must stay identical when benchmarking two TLS backends?
8. If handshakes succeed but HTTP/2 is not negotiated, what information should you inspect?

## 13. Pre-Production Checklist

- [ ] Exact Tomcat, JDK, Connector, and SSL implementation identified.
- [ ] Native libraries, dependencies, and architecture compatibility verified.
- [ ] Protocols, ciphers, SNI, certificate chain, and hostnames tested.
- [ ] mTLS, trust store, and OCSP verified if used by the system.
- [ ] ALPN and HTTP/2 verified if HTTP/2 is enabled.
- [ ] Private keys protected and Tomcat has proper read permissions.
- [ ] Representative load tested and compared with baseline.
- [ ] Verified rollback configuration, libraries, and procedures in place.

## References

- [Apache Tomcat 10.1 – SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html)
- [Apache Tomcat 10.1 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Apache Tomcat 10.1 – APR/Native Library](https://tomcat.apache.org/tomcat-10.1-doc/apr.html)
- [Apache Tomcat – Migration Guide for 10.1.x](https://tomcat.apache.org/migration-10.1.html)
- [Apache Tomcat 11 – SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)

When applying to a real system, always consult the documentation for the exact Tomcat branch deployed. Connector attributes, implementation classes, and TLS capabilities can vary across branches and updates.
