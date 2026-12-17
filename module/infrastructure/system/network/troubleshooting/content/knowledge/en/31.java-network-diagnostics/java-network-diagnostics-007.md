# Comparing Trust Stores, Key Stores, and SNI Between Java and Command-Line Tools

## Learning Objectives

After this lesson, you will be able to:

- Explain accurately the roles of **trust store**, **key store**, **TLS server certificate**, **client certificate**, **private key**, **trust anchor**, and **certificate chain** in Java JSSE.
- Diagram an HTTPS/mTLS connection session from a Java application through DNS, TCP, TLS ClientHello/SNI, certificate validation, optional client authentication, ALPN, and then to HTTP/gRPC; separate network errors from TLS errors.
- Distinguish **trustworthiness/path validation** (a certificate chain leading to a trust anchor) from **hostname verification** (the SAN matching the name the application intends to connect to) and **SNI** (the name placed in ClientHello for the server to select a certificate/backend).
- Identify which trust store/key store a Java runtime actually uses: `java.home`, default `jssecacerts`/`cacerts`, JVM `-Djavax.net.ssl.*`, custom `SSLContext`, SSL bundles, framework HTTP clients, and container runtimes.
- Compare the same target using **`curl`, `openssl s_client`, `keytool`, and a Java HTTPS client** without unintentionally altering SNI/Host/proxy/CA trust.
- Safely read `javax.net.debug`, `java.security.debug=certpath`, Java exception chains, certificate fingerprints, SAN, validity, EKU, key usage, and issuer/intermediate CA to diagnose errors with evidence.
- Diagnose scenarios: `curl` PASS/Java `PKIX path building failed`; Java trusted chain yet `No subject alternative DNS name matching`; IP literal missing SNI; server missing intermediate; mTLS missing client key; wrong alias selected; wrong runtime truststore; proxy TLS inspection; TLS version/algorithm restrictions; clock skew.
- Design a test matrix holding **FQDN, IP, TCP port, SNI, URL authority, trust anchors, client certificate, proxy, Java version, and timestamp** constant, then write a report with observed/hypothesis/not proven, minimal controlled comparisons, and rollback.

This lesson belongs to the **Java Applications** chapter of the **NETWORK_TROUBLESHOOTING** module: diagnosing from symptoms and impact scope down to DNS, IP, routing, TCP, TLS, HTTP/gRPC using measurement tools, packet captures, and logs, rather than modifying certificates or disabling security checks by guesswork.

> **Safety Note:** Names `api.partner.example.test`, `internal-api.example.test`, and addresses `203.0.113.20`/`192.0.2.10` are illustrative only, not real endpoints. All connection commands generate traffic; run them only against authorized systems. Do not use `curl -k`, `openssl ... -verify 0`, `-Dcom.sun.net.ssl.checkRevocation=false`, trust-all custom TrustManagers, always-true hostname verifiers, removing all CA constraints, or switching to HTTP to "fix TLS." Do not post private keys, keystore passwords, sensitive client certificates, JVM command lines containing secrets, or full `javax.net.debug` logs to public tickets.

## 1. Identify the Right Failure Before Reading Certificates

### 1.1. "Java cannot connect over HTTPS" spans multiple layers

~~~text
Java application / HTTP or gRPC client
        |
        | A. Resolve FQDN -> A/AAAA, DNS cache
        v
Destination IP/port + route/source interface
        |
        | B. TCP SYN -> SYN/ACK -> ACK
        v
TLS ClientHello
  - SNI hostname
  - supported versions/cipher suites
  - optional ALPN (h2 / http/1.1)
        |
        | C. ServerHello, server Certificate chain
        | D. Validate chain/trust anchor
        | E. Verify server identity against URL hostname
        | F. optional CertificateRequest -> client cert/key for mTLS
        v
TLS Finished / encrypted application data
        |
        | G. HTTP Host/:authority, path, headers
        | H. HTTP response/gRPC status
        v
Application result
~~~

**Different failure scopes lead to different tools and owners:**

| Java Symptom | Layer to Check First | Cannot Yet Conclude |
| --- | --- | --- |
| `UnknownHostException` | DNS name, resolver/cache, proxy behavior | CA or SNI error |
| `ConnectException: Connection refused` | TCP listener/port/REJECT | Untrusted trust store |
| `SocketTimeoutException: Connect timed out` | IP route/firewall/SYN/return path | Server certificate expired |
| `SSLHandshakeException: PKIX path building failed` | Server chain, Java trust anchors, constraints | DNS or IP routing is definitely broken |
| `CertificateException: No subject alternative DNS name matching` | URL host/SAN and SNI-selected certificate | Only missing CA in truststore |
| `SSLHandshakeException: Received fatal alert: bad_certificate` | Peer certificate/mTLS, server logs, and TLS phase | Always caused by Java truststore |
| `SSLProtocolException` / `protocol_version` | TLS versions/handshake, proxy/mTLS, provider | Always caused by SNI |
| Generic `SSLHandshakeException` | Exception `Caused by`, JSSE handshake timeline | A single fixed root cause |
| TLS success, HTTP 401/403 | Auth, gateway policy, certificate identity at L7 | PKIX path validation failed |
| TLS success, HTTP 502/504 | Proxy/backend/timeout/connection pooling | Java truststore is definitely wrong |
| TLS success, gRPC `UNAVAILABLE` | HTTP/2/ALPN/route/proxy/backend | TLS definitely failed |

**Rule:** Conclusions must be based on the **stage where failure begins**. If TCP has not connected yet, do not add a root CA. If JSSE has already built the trust path successfully and failed on hostname mismatch, adding more CAs will usually not solve it.

### 1.2. Sample Symptom Description with Sufficient Detail

Instead of writing "Java SSL error," write:

> "At 10:20 +07:00, a Java 21 JVM on Pod `billing/worker-a` called `https://api.partner.example.test:443/v1/status`; DNS returned `203.0.113.20`; TCP connect succeeded; `java.net.http.HttpClient` threw `javax.net.ssl.SSLHandshakeException`, cause `SunCertPathBuilderException: unable to find valid certification path`. From the same Pod, `curl --cacert ...` succeeded. Need to verify trust anchors, intermediate chain, SNI, proxy, and the actual Java SSLContext before making changes."

This is a hypothetical example, **not evidence from a real system**. The fact that `curl --cacert` PASSES only confirms that curl trusts the **selected CA file**, not that Java trusts the same CA.

### 1.3. The Unit of Verification Is One Flow and One TLS Identity

A valid comparative test must keep constant:

- **FQDN in the URL**, scheme, and port.
- Actual destination IP (DNS/CDN/load balancers can return multiple A/AAAA records).
- TLS **SNI** sent, certificate chain received, ALPN/TLS version if relevant.
- Name used for **hostname verification** (not just the HTTP Host header).
- Trust anchors/CRL/OCSP/algorithm policies of each tool.
- Client certificate/key and alias for mTLS.
- Proxy, VPN, service mesh/gateway, source Pod/node/host, and IP family.
- Timestamp, hostname cache/connection reuse, retries.

If `openssl` runs from a corporate laptop via a different proxy while the JVM runs in a private-subnet container, conflicting results **do not prove a Java bug**. First place the tools into the same network context or explicitly record the differences.

## 2. Trust Store, Key Store, and Certificate Chain: Easily Confused Concepts

### 2.1. Trust Store: "Which servers do I trust?"

When a Java application acts as a **TLS client**, the trust store supplies material for `TrustManager` to evaluate the **server's certificate chain** under validation policy. It typically contains:

- Certificates of trusted **root CAs** (trust anchors).
- Possibly intermediate CAs or directly trusted certificates depending on design.
- Alias/entry type metadata and keystore container format (JKS, PKCS12, PKCS11/provider...).

A trust store **does not necessarily contain any private keys**. If the issue is trusting the server, you need to know the trust anchors actually used by the TLS client.

Java may use the JDK's default trust store, `-Djavax.net.ssl.trustStore=...`, or a trust manager/`SSLContext` built by a framework. **Never assume importing a CA into one `cacerts` file always fixes every Java HTTP client.**

### 2.2. Key Store: "What do I present as my identity?"

When Java acts as a **TLS client in mTLS**, the key store typically contains:

- `PrivateKeyEntry`: **private key** and the client certificate chain (client leaf + required intermediate CAs).
- An alias for the key manager to select the appropriate certificate.
- Possibly `trustedCertEntry` items in the same store, which do not replace a private-key entry.

If the server requires a **client certificate**, merely adding a CA to the truststore is insufficient: the client needs key material accepted by the server and permission to use the private key. Java is commonly configured via `javax.net.ssl.keyStore` or a framework/app keystore.

### 2.3. Roles Reverse When Java Acts as a TLS Server

| Java Role | Java's Trust Store Is Commonly Used To | Java's Key Store Is Commonly Used To |
| --- | --- | --- |
| **Java TLS client** | Verify the server certificate | Send client certificate+private key when server requires mTLS |
| **Java TLS server** | Verify client certificates when client auth is enabled | Present server certificate+private key |
| **TLS proxy/mesh in front of Java** | Proxy has its own trust config | Proxy has its own identity cert/key |
| **Java app behind a TLS-terminating proxy** | May not touch external TLS at all | May not need an external client cert in Java |

Do not assume a Java client's `javax.net.ssl.keyStore` is where root CAs live to trust servers; nor conclude a Java server needs a key store solely because client trust validation failed.

### 2.4. Trust Anchor, Leaf, Intermediate, and Chain

~~~text
TLS server sends (example):
   [0] Leaf: CN=api.partner.example.test
       SAN=DNS:api.partner.example.test
       Issuer=Example Intermediate CA 2026
             |
   [1] Intermediate CA: Example Intermediate CA 2026
       Issuer=Example Root CA
             |
Java trust store:
   [R] Trusted Example Root CA (trust anchor)
             |
  PKIX path building + validation -> PASS if constraints are valid
~~~

Servers normally **do not need to send the root** in the TLS Certificate message. What matters is that the client can build/verify a path from the leaf through intermediate(s) to an available trust anchor. Some clients can download intermediates from AIA depending on configuration/provider; **do not rely on AIA download as a guaranteed solution** because network egress and security policies differ.

When a server omits a required intermediate, `curl` on the OS might PASS thanks to a different cache/store, whereas Java FAILS because it cannot build the chain. That is not evidence that Java should "trust a self-signed leaf" or disable validation.

### 2.5. Being "Unexpired" Is Not Enough

When analyzing a certificate path, evaluate:

- **Not Before/Not After** and the actual clock of the JVM host/container.
- Issuer/subject chain linkage; signature verification.
- Basic Constraints `CA=true` for issuer CAs, Key Usage `keyCertSign` as required.
- Leaf Extended Key Usage `serverAuth` for TLS servers or `clientAuth` for client certificates when required.
- SAN matching the accessed hostname/IP; CN fallback may be restricted/unsupported depending on the client.
- Algorithm constraints and key size/security level: SHA-1/MD5, RSA/EC key policies, `jdk.certpath.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`.
- Name constraints, certificate policies, revocation checks when configured, trust anchor properties.
- Chain ordering/duplicates/intermediate mismatch, cross-signed roots, and path alternatives.

A certificate that is **valid by date** can still FAIL due to SAN, EKU, signature algorithm, revoked status, CA policy, or trust anchor.

### 2.6. Entry Types in a Java Store

~~~text
Java truststore (example):
  alias: example-root-ca
  entryType: trustedCertEntry
  fingerprint SHA-256: <64 hex chars>

Java client keystore (mTLS, example):
  alias: billing-client-2026
  entryType: PrivateKeyEntry
  certificate chain length: 2 or 3
  leaf EKU: TLS Web Client Authentication (clientAuth)
  private key: present, never export to ticket
~~~

**A user-chosen alias name does not prove function.** An alias named `root-ca` could hold a leaf certificate, and an alias named `client` could just be a `trustedCertEntry`; you must inspect entry type, chain, EKU, issuer, and fingerprint. Never print private key contents.

## 3. How Does Java JSSE Select Trust Stores and Key Stores?

### 3.1. Default Trust Material in the JDK Runtime

With many Oracle/OpenJDK builds using default `SunJSSE` and no custom trust manager configuration, the trust source may be:

1. The value of `javax.net.ssl.trustStore` if declared.
2. Default `jssecacerts` under `$JAVA_HOME/lib/security` if present and used by the implementation.
3. Default `cacerts` under `$JAVA_HOME/lib/security`.

**Precedence/defaults and behavior when the path does not exist depend on JDK/provider/version**; do not assume the system falls back gracefully when `javax.net.ssl.trustStore` points to the wrong file. A specified truststore that cannot be opened can leave zero valid trust anchors, causing all TLS to fail. Verify via JSSE debug/effective runtime.

A container using a minimal JRE, `jlink`, or a JDK at another path may use a `cacerts` **completely different** from the JDK on a laptop. Installing a CA into the OS does not guarantee the JDK automatically picks it up unless the image/JDK build integrates a sync mechanism.

### 3.2. JSSE Properties You Must Know

| JVM Property / Config | Purpose | Common Misconception |
| --- | --- | --- |
| `javax.net.ssl.trustStore` | Trust store path for default trust management in JSSE | Does not affect a custom `SSLContext` if the app bypasses defaults |
| `javax.net.ssl.trustStoreType` | JKS/PKCS12/PKCS11... | Must match store/provider; newer Java versions can auto-detect some types |
| `javax.net.ssl.trustStorePassword` | Password/integrity check depending on type | Must never be printed in logs/command lines |
| `javax.net.ssl.trustStoreProvider` | JCA provider if configured | Not every runtime installs that provider |
| `javax.net.ssl.keyStore` | Client private key+certificate chain when needed | Does not replace the trust store |
| `javax.net.ssl.keyStoreType` | Type of the key store | Depends on JDK/provider |
| `javax.net.ssl.keyStorePassword` | Password to unlock key material via the default mechanism | Secrets in JVM args/logs are highly dangerous |
| `jdk.tls.client.protocols` | Restricts/guides client TLS protocol versions | Does not fix a missing CA/SAN |
| `https.protocols` | Affects certain HTTPS client APIs, not every library | Does not apply universally to Netty/OkHttp/etc |
| `javax.net.debug` | Enables JSSE handshake/trust logging | Can be highly sensitive and flood logs |
| `java.security.debug=certpath` | Traces PKIX path building/validation | Can expose certificate details, costs CPU/log volume |
| `java.security.properties` | Loads/overrides security properties via supported mechanism | Touching algorithm constraints is a major security change |

Do not confuse a **JVM system property** with an **OS environment variable** of a similar name; JSSE does not automatically read arbitrary environment variables unless bridged into JVM flags. `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` can inject flags at startup in many JDKs, but behavior depends on the launcher and can expose option values to stdout. You must inspect the **actual process** and deployment method.

### 3.3. Launching the JVM with Stores in a Lab (Without Passwords in Args)

Example config structure for understanding, **do not apply verbatim**:

~~~text
java \
  -Djavax.net.ssl.trustStore=/opt/app/certs/partner-trust.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -Djavax.net.ssl.keyStore=/opt/app/certs/client-identity.p12 \
  -Djavax.net.ssl.keyStoreType=PKCS12 \
  -jar application.jar
~~~

This example **omits app-specific password/key access setup** to avoid putting secrets on the command line. In real deployments, use an approved secret manager/file permissions/JVM runtime configuration. Some default SunJSSE key managers retrieve passwords differently depending on the API; do not assume two paths alone suffice for mTLS.

Do not put `-Djavax.net.ssl.trustStorePassword=secret` or `-Djavax.net.ssl.keyStorePassword=secret` literally in shell history, public deployment manifests, or reports. Even system properties can be read via JMX/jcmd if RBAC is not restricted.

### 3.4. `java.home` Differs from `JAVA_HOME`

- `JAVA_HOME` is a shell environment variable of the user running commands; it may point to a different JDK than the actual Java process.
- `java.home` is a property **inside the running JVM**, typically indicating the specific runtime path.
- Running `which java`/`where java` or `java -version` in a new shell **does not prove** the service/container uses that exact binary/path.
- `jcmd <pid> VM.system_properties` or instrumentation can inspect the live JVM, but output can contain passwords/secrets and tools may be absent from the runtime image. Prefer redacted observability or help from the runtime owner.

Incorrect example:

~~~text
Laptop JDK: /usr/lib/jvm/java-21/lib/security/cacerts (has Root CA A)
Container JVM: /opt/jre/lib/security/cacerts (lacks Root CA A)
Operator runs keytool on laptop -> sees Root CA A
Container Java calls API         -> PKIX path building failed
~~~

Correct conclusion: you must **verify the truststore at the container JVM's `java.home`**; do not claim Java is broken just because the laptop already has the CA.

### 3.5. Custom SSLContext/TrustManager Can Ignore JVM Flags

An application may:

- Call `KeyStore.load(...)` from a resource or application-specific path.
- Use `TrustManagerFactory` from an app-loaded store instead of the default.
- Construct an `SSLContext` with a custom `X509TrustManager` or default factory.
- Use Apache HttpClient, Netty/Reactor Netty, OkHttp, gRPC, Spring SSL Bundles, Quarkus/Micronaut SSL config, or another JCA provider.
- Terminate TLS at a sidecar/ingress proxy instead of inside the JVM itself.
- Use service mesh/gateway PEM/PKCS12 client configuration separately.

If a Java HTTP client uses a custom `SSLContext` from `/run/secrets/truststore.p12`, adding a CA to `$JAVA_HOME/lib/security/cacerts` **will not necessarily take effect**. You must identify the exact Java client/library, `SSLContext` builder, and runtime reload behavior.

### 3.6. Default Types PKCS12 and JKS: Extension Is Not Proof

Since Java 9, `PKCS12` is the default keystore type in standard JDKs, though JKS is still used and can be loaded via compatibility mechanisms depending on version/provider/security properties. Do not call a file named `truststore.jks` JKS solely from its extension; nor assume `.p12` is readable if the file is corrupt or has a different password/type.

Read the file with the right **provider, type, entry types, alias, and fingerprint**. Only convert a keystore through change management once mismatch is proven; conversion can alter alias/password/provider behavior, private-key protection, or chain ordering.

## 4. Keytool: Inspecting Stores and Certificates Without Exposing Private Keys

### 4.1. Inspecting the Default CA Store of the **Corresponding Runtime**

In an environment using the exact target JDK (Java 9+ typically supports):

~~~bash
keytool -list -cacerts
~~~

The command may prompt for a password or warn when integrity is not verified. **Do not hardcode default passwords into public scripts**; not every JDK store uses the same password. For managed JDKs, read the fingerprint/alias/entry type of the relevant root and compare with the observed server CA chain.

A different JDK installation or `keytool` on `PATH` distinct from the running runtime only tells you about **that tool's store**. You may need `<runtime-java-home>/bin/keytool` instead of global `keytool`. If the container image lacks `keytool`, ask the owner to export fingerprint metadata in a controlled manner; **do not install packages into a production container**.

### 4.2. Inspecting a Specific Trust Store

~~~bash
keytool -list -v \
  -keystore /opt/app/certs/partner-trust.p12 \
  -storetype PKCS12
~~~

This command reads metadata and may prompt for a password. When authorized to view only a specific alias:

~~~bash
keytool -list -v \
  -keystore /opt/app/certs/partner-trust.p12 \
  -storetype PKCS12 \
  -alias partner-root-ca
~~~

Record:

- Store type/provider, alias.
- `Entry type: trustedCertEntry` for a trust anchor (or another type per design).
- SHA-256 fingerprint, Subject, Issuer, Serial Number.
- Valid from/until; Basic Constraints, Key Usage, EKU, and SAN when present.
- Are there duplicate roots/cross-signed roots, or only intermediates?

Do not assign root cause solely because alias `partner-root-ca` does not exist: the CA could be trusted under another alias/fingerprint or via cross-signing. Compare **SHA-256 fingerprint/subject/issuer** and the actual chain path.

### 4.3. Inspecting an mTLS Client Key Store

~~~bash
keytool -list -v \
  -keystore /opt/app/certs/client-identity.p12 \
  -storetype PKCS12
~~~

Verify:

- The expected alias is a `PrivateKeyEntry` (not merely `trustedCertEntry`).
- Certificate chain length and leaf identity (Subject/SAN).
- Extended Key Usage includes `clientAuth` if required by PKI.
- Issuer CA is trusted by the server/mTLS gateway.
- Certificate is unexpired, with valid Key Usage/algorithm; the key manager can access the private key.
- Alias/key selection matches the acceptable CAs/signature schemes list sent by the server in `CertificateRequest`.

**Do not export private keys to "see if they work"**, and do not upload mTLS keystores to external systems or tickets. `keytool -list` does not prove a private key can sign when an HSM/PKCS11 provider fails; authorized handshake evidence and provider logs are needed.

### 4.4. Viewing a Server Certificate over the Network with Keytool

Some JDK builds support:

~~~bash
keytool -printcert -sslserver api.partner.example.test:443
~~~

This is primarily a way to **display the certificate** presented by the server during a TLS handshake; **it must not be treated as PKIX + hostname verification for the actual Java HTTP client**. It may send a different ClientHello than the app (ALPN/TLS versions/SNI/proxy) and use a different runtime/tool. If the target enforces mTLS early in the handshake, it might fail to retrieve the full chain.

Take fingerprint/issuer/SAN from the output and compare with `openssl s_client` using SNI and with Java debug. If the server sends different chains based on SNI, viewing a single default certificate does not represent the Java app.

## 5. SNI, Hostname Verification, and HTTP Host Are Three Distinct Concepts

### 5.1. SNI Lives in TLS ClientHello

SNI (Server Name Indication) lets a client put a **DNS hostname** in the TLS ClientHello so a single IP/port can serve multiple virtual hosts/certificates. Example:

~~~text
DNS:
  api.partner.example.test -> 203.0.113.20
  docs.partner.example.test -> 203.0.113.20

ClientHello SNI = api.partner.example.test
Server selects certificate:
  SAN = DNS:api.partner.example.test

ClientHello without SNI:
Server may send default certificate:
  SAN = DNS:default.partner.example.test
~~~

Not every server requires SNI or returns a different certificate when SNI is absent; virtual hosting config governs this. SNI normally sends the name in a plaintext ClientHello unless mechanisms like ECH are in use; in those environments observing SNI in packet captures may be limited.

### 5.2. Hostname Verification Happens on the Client After Receiving the Certificate

Suppose the server presents a certificate chain trusted by a CA, but SAN only lists `DNS:default.partner.example.test`, while the client URL is `https://api.partner.example.test`. **Chain trust PASSES** yet **hostname verification FAILS**.

Key distinctions:

- **Trust validation** asks "does the certificate have a valid chain to a trusted trust anchor?"
- **Hostname verification** asks "was this certificate issued for the **name in the URL/authority** the client intends to contact?"
- **SNI** asks "which name did the client send so the server chooses the certificate/virtual host?"
- **HTTP Host or HTTP/2 :authority** asks "which virtual host resource does the HTTP layer want?", sent **after TLS handshake succeeds**.

Changing `Host: api.partner.example.test` in the HTTP request **does not change SNI**, because the server selects the certificate **before reading HTTP Host**. Conversely, sending the right SNI does not fix a certificate whose SAN lacks the hostname.

### 5.3. Comparing Three Variables by Example

| URL Hostname | Target TCP IP | TLS SNI | Certificate Selected by Server | Hostname Verify |
| --- | --- | --- | --- | --- |
| `api.partner.example.test` | `203.0.113.20` | `api.partner.example.test` | SAN contains api | PASS if chain/algorithms valid |
| `api.partner.example.test` | `203.0.113.20` | No SNI | Default SAN only has default | FAIL or server reject |
| `api.partner.example.test` | `203.0.113.20` | `docs.partner.example.test` | SAN only has docs | FAIL against name api |
| `https://203.0.113.20` | `203.0.113.20` | Usually no DNS SNI | Default cert SAN DNS:api | No IP SAN -> FAIL |
| `api.partner.example.test` | `203.0.113.20` | right api | Right SAN api, untrusted chain | PKIX FAIL |

This is a model; exact outcomes depend on server and client configuration. A certificate with an **IP Address:203.0.113.20** SAN can validate an IP URL if chain policy allows; **SAN DNS:203.0.113.20** is not equivalent to an IP Address SAN across all verifiers.

### 5.4. SNI Is Not a Way to Bypass TLS Security

Some servers send TLS alert `unrecognized_name` or `handshake_failure` when SNI is missing/wrong, though not every handshake failure stems from SNI. Setting SNI to another name and disabling hostname verification to accept the default certificate **strips server identity protection** and is not a proper fix.

When SNI is wrong, fix the **URI hostname, DNS alias, virtual host/server certificate, or TLS client configuration** with the owner and verify it. Never advise bypassing hostname checks in production.

### 5.5. Proxies Can Change Where TLS Terminates

Example:

~~~text
Java app ─── TLS or HTTP CONNECT ─── proxy
           |
           +-- if CONNECT tunneling:
               Java TLS ClientHello SNI to partner runs inside tunnel
           |
           +-- if TLS interception:
               proxy closes TLS A, presents cert issued by enterprise CA
               proxy creates TLS B to partner using different SNI/CA
~~~

For an HTTP proxy supporting CONNECT, the client sends CONNECT first and then starts TLS to the target inside the tunnel. With TLS interception, the JVM sees a cert issued by an enterprise CA, whereas `openssl` from elsewhere sees the real public cert. The Java truststore needs the **organizationally authorized** trust anchor if interception is an approved design; verify fingerprint/issuer and proxy logs rather than blindly importing an unknown cert or disabling validation.

### 5.6. Service Mesh mTLS Differs from Java-to-Partner TLS

A Java Pod calling `https://api.partner.example.test` might pass through an Envoy sidecar: **mesh mTLS** can run between sidecars/gateways while Java still performs its own end-to-end TLS to the partner, depending on mode/proxy. Conversely, if a gateway terminates TLS, Java might speak internal HTTP to the proxy and **never see the external server cert**.

You must determine where the Java socket actually connects, where TLS terminates, who verifies the certificate, and who sends SNI. A certificate error in Envoy **does not necessarily** appear as Java `PKIX path building failed`; Java might only see a proxy-generated 502/503/connection reset.

## 6. Curl and OpenSSL: Running Proper Comparative Tests

### 6.1. What Does Standard `curl` Do?

In an environment with `curl` and an authorized endpoint:

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  'https://api.partner.example.test/health'
~~~

Inspect:

- Remote IP, proxy/CONNECT path, IPv4/IPv6 IP family.
- TLS server certificate subject/issuer/SAN when the curl build displays it, verification status.
- TLS version/cipher when shown and negotiated ALPN (h2/http1.1).
- HTTP status/error, latency; `curl` client timeouts do not prove Java's timeout policy is identical.

**Warning:** libcurl's TLS backend may be OpenSSL, Schannel, Secure Transport, GnuTLS, NSS, etc. depending on build/OS; each backend handles CA bundles/trust differently from Java JSSE. `curl` PASS only proves curl **in that environment/with those flags** accepted the certificate.

### 6.2. `curl --cacert` Replaces the Trusted CA Set

~~~bash
curl -v --cacert /opt/diag/partner-root.pem \
  --connect-timeout 3 --max-time 10 \
  'https://api.partner.example.test/health'
~~~

The CA file is **PEM**, not Java JKS/PKCS12. Curl PASSING with `--cacert` only shows the certificate chain validates against an anchor in that file under curl's backend and flags; Java may use a different trust store.

If plain curl FAILS while `curl --cacert` PASSES, this supports the hypothesis that the **default curl CA bundle lacks the anchor**, but does not prove the Java store also lacks it. Conversely, Java PASS does not prove curl OS trust is right.

### 6.3. Pinning Target IP While Preserving URL Host, SNI, and Hostname Checks

Suppose DNS for `api.partner.example.test` returns multiple addresses and you want to test specifically against `203.0.113.20` on an authorized endpoint:

~~~bash
curl -v \
  --resolve 'api.partner.example.test:443:203.0.113.20' \
  --connect-timeout 3 --max-time 10 \
  'https://api.partner.example.test/health'
~~~

`--resolve` pins the IP in curl for **that host:port**, while keeping `api.partner.example.test` as the URL hostname so SNI/HTTP Host/cert verification execute properly for curl. If the environment has a proxy, resolution/connection routing may behave differently; check actual output. Using `--resolve` **does not prove DNS works automatically**, because lookup was bypassed for this test.

Do not change the URL to `https://203.0.113.20` and add `-H 'Host: api.partner.example.test'` and call it an equivalent test: the HTTP Host header does not necessarily fix SNI/hostname verification.

### 6.4. OpenSSL s_client Must Send SNI and Enable Name Verification

~~~bash
openssl s_client \
  -connect api.partner.example.test:443 \
  -servername api.partner.example.test \
  -verify_hostname api.partner.example.test \
  -verify_return_error \
  -showcerts </dev/null
~~~

Flags in common OpenSSL builds:

- `-connect`: TCP target.
- `-servername`: SNI hostname sent to the server.
- `-verify_hostname`: checks server name on the certificate via OpenSSL's verifier.
- `-verify_return_error`: fails/aborts if certificate verification fails, instead of printing a message and continuing.
- `-showcerts`: prints the chain sent by the server (does not imply the whole chain is valid).

If a specific CA bundle is needed:

~~~bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.partner.example.test \
  -verify_hostname api.partner.example.test \
  -verify_return_error \
  -CAfile /opt/diag/partner-root.pem \
  -showcerts </dev/null
~~~

OpenSSL version/CA selection, certificate policies, and algorithm enforcement differ from JSSE; output `Verify return code: 0 (ok)` **does not mean Java PKIX will PASS**. If the server requires mTLS, an authorized test client key/cert may be needed; never put private keys into command lines/logs or test against unauthorized systems.

### 6.5. Reading OpenSSL Results Responsibly

Controlled evidence to capture:

- TCP peer IP/port, SNI value, TLS protocol/cipher.
- Server certificate chain fingerprints, subject/issuer, validity.
- Return code and verify depth/error if any.
- ClientAuth request/TLS alert if seen, indicating client certificate demand.
- Whether proxy/interception differs from Java's path.

`openssl s_client -showcerts` **does not automatically verify hostname** without `-verify_hostname`. Output merely showing "CONNECTED" or full certificates is **insufficient to report PKIX/hostname verification PASSED**.

### 6.6. Checking SAN, Validity, and Fingerprint on an Approved PEM

With an **authorized** certificate PEM file:

~~~bash
openssl x509 -in server-leaf.pem -noout \
  -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

Do not confuse the leaf's `fingerprint` with the root CA's; comparing trust anchors requires the fingerprint of the exact CA certificate. If the server sends a cross-signed intermediate with the same subject but a different fingerprint, examine the real chain and Java trust anchors.

### 6.7. Tool Comparison Matrix Rather Than a One-Line Conclusion

| Variable | Java App | curl | openssl s_client |
| --- | --- | --- | --- |
| Runtime/container/node | Actual JVM Pod/host | Where curl runs | Where openssl runs |
| Destination IP | A/AAAA actually used by JVM | `--resolve`/remote_ip | `-connect` |
| SNI | URL hostname/SSLParameters | URL host | `-servername` |
| Hostname validation | HTTPS client/SSLParameters | Enabled by default usually | Must pass `-verify_hostname` |
| Trust source | `SSLContext`/JSSE store | OS/backend CA bundle/`--cacert` | OpenSSL CA store/`-CAfile` |
| Client certificate | Java KeyManager/key alias | `--cert`/`--key` per backend | `-cert`/`-key` when authorized |
| Proxy | Framework/JVM network settings | `HTTPS_PROXY`/curl args | Usually direct unless configured otherwise |
| TLS/ALPN | JSSE/provider/client library | libcurl backend | OpenSSL options/provider |
| Outcome | Exception cause + HTTP/gRPC | HTTP/TLS exit code | Handshake + verify code |

A sound comparison may require running all three tools **within the same container/network namespace** (when permitted) while still distinguishing **Java's actual truststore** from the tools' trust sources.

## 7. mTLS: Why Does Handshake Still Fail When the Trust Store Is Correct?

### 7.1. One TLS Connection Can Involve Two Authentications

In standard **server-authentication TLS**:

~~~text
Java TLS client                            API TLS server
     | ---------- ClientHello + SNI ---------> |
     | <--------- ServerHello/cert chain ----- |
     | [Java verifies server chain + SAN]     |
     | ---------- Finished / HTTP -----------> |
~~~

In **mutual TLS (mTLS)**, the server also requires **client identity**:

~~~text
Java TLS client                                   mTLS server
  TrustManager: verify SERVER
  KeyManager: choose CLIENT key
      | -------- ClientHello SNI ----------------> |
      | <------- Server certificate --------------- |
      | <------- CertificateRequest (client auth) - |
      | [verify server chain + hostname]           |
      | -------- Client Certificate chain --------> |
      | -------- CertificateVerify (private key) -> |
      | -------- TLS Finished --------------------> |
      | <------- Completed handshake / app result -- |
~~~

**Note:** Exact message ordering in TLS 1.2/1.3, encrypted handshake messages, and debug formatting vary; this diagram illustrates roles, not a literal packet dump.

With mTLS, there are **two trust decisions**:

1. The Java client **trusts and verifies the server** per its truststore and hostname/SNI.
2. The server **trusts and verifies the client certificate/identity** per **the server's** truststore/policy.

One side PASSING does not guarantee the other PASSES. A server may accept the client's PKIX chain yet deny it on identity/SAN/policy/revocation/authorization.

### 7.2. Client Key Store Is Not Client Trust Store

| Data | Java Client Needs It To | Typically Located In |
| --- | --- | --- |
| Trusted Root CA for server | Build trust path to server cert | Client's trust store |
| Server leaf certificate | Received from server in handshake | On the wire; possibly cached/provisioned externally |
| Client leaf + intermediate chain | Present identity when server requests | Client's key store, PrivateKeyEntry alias |
| Client private key | Sign challenge/CertificateVerify | Key store/HSM/PKCS11; never export to logs |
| Server's CA trust for client | Server verifies client cert | Server's trust store/policy, **not** Java's trust store |
| Client identity policy | Map certificate identity to API permissions | Server-side gateway/service config |

Putting a **client certificate** into Java's truststore does not create a `PrivateKeyEntry`. Importing the client's root CA into Java's truststore does not make the server accept it either. If the server sends `CertificateRequest` and the key manager finds no suitable alias, Java may send an **empty client certificate list** or present no cert, leading to a server alert/handshake abort depending on TLS version/policy.

### 7.3. Alias/Key Selection Does Not Depend Only on Filename

A PKCS12 has three private-key aliases:

~~~text
alias=client-old       expires 2026-12-01 (expired)
alias=client-eu        EKU=clientAuth, issuer=CA-EU
alias=client-apac      EKU=clientAuth, issuer=CA-APAC

Server's CertificateRequest:
  acceptable CAs: CA-APAC
  requested signature algorithms: ...
~~~

The key manager may select `client-apac` if compatible. However, there is **no guarantee** it picks what the operator expects if alias/config/provider differs, key passwords fail, or key types mismatch. Read JSSE `keymanager` debug when available alongside server logs to verify the actual alias selected at runtime.

Typical scenario: `keytool -list` confirms `client-apac` is present, yet the app still sends `client-old` due to a hardcoded framework alias setting. **Having the right entry in the store** does not mean **the TLS connection uses that entry**.

### 7.4. TLS 1.3 Can Report Errors Differently from TLS 1.2

In TLS 1.3, a server enforcing client auth may return a `certificate_required` alert if the client presents no suitable certificate; in TLS 1.2 you may see `bad_certificate`, `handshake_failure`, or another alert. Some servers/gateways complete the handshake and then reject with HTTP 403 by identity policy.

Do not conclude every `Received fatal alert: bad_certificate` is always Java sending the wrong client cert; examine **which peer sent the alert**, the handshake phase, client Certificate message, key selection, and server-side verification details. A TLS proxy/mTLS mesh might enforce client auth rather than the application.

### 7.5. Server Trust Can Differ from Client Trust

If you control both ends in a lab environment:

- Client Java truststore must trust the **CA that issued the server leaf**.
- Server trust configuration must trust the **CA that issued the client leaf**.
- The CAs for the two directions may be different.
- Hostname verification checks server SANs, whereas client certificate identity may map via SAN URI/DNS/SPIFFE ID, Subject DN, or custom server mapping.
- Client EKU and server EKU differ.
- Server CRL/OCSP/chain/trust policies may be stricter than `keytool -list`.

**Do not try to solve a server-side trust failure by importing a CA into the client JVM** if the server still distrusts the client cert.

### 7.6. Caveats of an mTLS Comparison Test

With an OpenSSL command **only when authorized to access a test client cert/key** and files are properly protected:

~~~bash
openssl s_client \
  -connect api.partner.example.test:443 \
  -servername api.partner.example.test \
  -verify_hostname api.partner.example.test \
  -verify_return_error \
  -CAfile /opt/diag/partner-ca.pem \
  -cert /run/secrets/client-test.crt \
  -key /run/secrets/client-test.key </dev/null
~~~

This sends the client identity straight to the server in a test that **differs from how Java KeyManager chooses aliases**. If OpenSSL PASSES yet Java FAILS, compare the actual certificate chain/client key/alias sent, EKU, mTLS CA list, SNI, proxy, and Java provider. Never put a private key inline on a command line or download it to a laptop against policy.

`openssl s_client` finishing a handshake does not establish HTTP business authorization PASSES; if the server maps identities at L7, an authorized read-only endpoint is needed to verify.

## 8. Identifying the TLS Configuration of the **Failing** Java Process

### 8.1. Beware Three Potentially Different JVMs

~~~text
Developer laptop:
  java -version -> Java 21
  keytool -list -cacerts -> trusted CA X

Production application container:
  /opt/java/runtime/bin/java -> Java 17
  java.home=/opt/java/runtime
  custom SSLContext -> /run/secrets/partner-trust.p12

Kubernetes sidecar:
  Envoy proxy, separate trust/identity bundles
  JVM flags DO NOT directly configure Envoy mTLS
~~~

Running `java -version` in an admin terminal and listing `cacerts` on a laptop **tells you nothing** about the container process's runtime/`SSLContext`. You must pinpoint the exact client library and TLS termination point. Notably, one application with multiple HTTP clients (RestTemplate, Apache HttpClient, gRPC Netty) may use **three separate SSLContext/trust configurations**.

### 8.2. Minimal Collection Without Exposing Secrets

In an environment with authorized observability, record:

- Process/container ID, `java.version`, `java.vendor`, `java.home`.
- HTTP/TLS client library framework and version, JSSE provider.
- Truststore/keystore paths **redacted to an allowed level** and store type; whether custom SSLContext/SSL bundles exist.
- Java deployment artifact/version, recent CA/certificate rotation changes.
- Target URL/SNI, proxy selector/CONNECT settings, actual remote IP/port.
- Exception type, nested `Caused by` chain and handshake stage, request ID/timestamp.
- SHA-256 fingerprints/serial/issuer of leaf/intermediates and expected trusted CA.

Avoid logging all of `System.getProperties()`, because it can contain keystore passwords, API tokens, DB credentials, proxy authorization, or unrelated secrets. Avoid dumping the full environment because it often holds secrets.

### 8.3. Standard Java System Properties (Relatively Safe If Filtered)

In **controlled diagnostic code**, select properties can be printed:

~~~java
System.out.println("java.version=" + System.getProperty("java.version"));
System.out.println("java.vendor=" + System.getProperty("java.vendor"));
System.out.println("java.home=" + System.getProperty("java.home"));
System.out.println("trustStoreType="
    + System.getProperty("javax.net.ssl.trustStoreType", "<not set>"));
System.out.println("keyStoreType="
    + System.getProperty("javax.net.ssl.keyStoreType", "<not set>"));
System.out.println("defaultKeystoreType="
    + java.security.KeyStore.getDefaultType());
~~~

Do not print `javax.net.ssl.trustStorePassword`, `keyStorePassword`, or other sensitive values. **Even when these properties print values**, they only reveal JVM system properties; a custom `SSLContext` may ignore them. Do not modify a production app solely to add logging without owner/approval; prefer existing diagnostics.

### 8.4. Use `jcmd` Only With Authorization and Redaction

A full JDK may support:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

**These commands risk exposing secrets** in JVM args/system properties and may require attach/host PID namespace privileges. Do not paste raw output into tickets/CI logs; only authorized personnel should collect and sanitize them, or use existing app/system inventories. Compact JRE-only/container runtimes may lack `jcmd`.

For Kubernetes Pods, identify the exact Java container; many Pods have sidecars so `PID 1` or `JAVA_HOME` inside a debug container may not be the JVM app. Never spin up privileged debug containers or attach to production without an approved procedure.

### 8.5. Never Assume the Truststore Reloaded After a File Change

JSSE `SSLContext`/TrustManager/KeyManager instances are typically created and held for the lifetime of the JVM/client; replacing files on disk or rotating a Kubernetes Secret **does not guarantee** a live client automatically reloads them. Some frameworks support file-watcher/config reload depending on version/feature.

If a cert rotation happened at 10:15 and Java still uses old trust anchors at 10:30, check **runtime reload behavior** and when the `SSLContext` was initialized. An approved restart/rollout with readiness/graceful drain may be the final step; **do not blindly restart** without evidence and rollback.

### 8.6. Runtime Clock vs. CA Validity

A certificate with `Not Before 2026-12-08T10:00Z` on a container host whose clock runs behind may look "not yet valid"; with servers/clients across timezones, displayed times must be normalized to UTC. OS clock skew can break TLS, token expiration, and DNS caches, yet `PKIX path building failed` does not automatically mean "wrong clock." Check for nested `CertificateNotYetValidException`/`CertificateExpiredException` and the true current time.

Clock synchronization is a managed infrastructure change; do not disable certificate validity checks to work around time issues.

## 9. Enabling Targeted JSSE Debug and Reading It in Sequence

### 9.1. Common Flags in Test Environments

Example launching a lab Java client with debug (output can be huge):

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

You do not need both if one suffices to conclude. `javax.net.debug` is the JSSE facility, while `certpath` is JCA path-building diagnostics; supported flags/formats vary by JDK provider/version. Test first on **canary/staging or a single controlled flow**, bounding capture duration/retention; never turn on verbose TLS debug cluster-wide in production or ship logs into unmasked systems.

### 9.2. What Can TLS Handshake Logs Contain?

| Log Type | Diagnostic Value | Risk |
| --- | --- | --- |
| ClientHello / `server_name` | Proves **which SNI** Java sent | Exposes internal hostnames/endpoints |
| Supported versions/cipher suites | Identifies TLS version mismatch | Exposes security posture |
| Server Certificate message | Shows chain, leaf issuer, SAN, expiry | Exposes topology/cert metadata |
| TrustManager trust anchors | CAs/chain paths Java evaluates | Exposes certificate store/identity |
| PKIX path building details | Why validator could not build a path | Huge logs, internal algorithm details |
| CertificateRequest/client cert | Whether server asked for mTLS and which cert Java chose | Exposes client identity, CA info |
| Fatal alert | Where handshake stopped and alert code | Insufficient alone to assign root cause |
| HTTP client exception cause | Final hints seen by app | May wrap multiple nested causes |

**Never enable SSL key logging** or export TLS secrets/`SSLKEYLOGFILE`/private keys just to analyze a production handshake. Packet captures reveal certificates/handshake metadata only at visible stages; TLS 1.3 encrypts most of the handshake after ServerHello, so proxy/server logs or JSSE debug may be needed.

### 9.3. How to Read a PKIX Error

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

This is an **abbreviated sample** and can vary by JDK/provider. To distinguish causes:

1. Identify **which leaf + intermediate chain** Java received for that SNI.
2. Verify the issuer chain via fingerprints/subject/AKI/SKI, not alias names.
3. Read the trust anchors **of the actual SSLContext**; is the valid root or intermediate present?
4. Check for missing intermediates, chain ordering, cross-signed paths/algorithm policy.
5. Check validity, key usage/EKU, revocation/policy if debug indicates them.
6. Cross-check `openssl s_client -CAfile ... -verify_return_error -verify_hostname` against the same IP/SNI.
7. Do not casually import leaf certificates into a truststore to "fix" it when root/intermediate/PKI design needs attention.

`SunCertPathBuilderException` indicates Java could not find a valid trust path in that context; **it does not specify** whether the root is missing, the server chain lacks an intermediate, algorithm constraints blocked it, or a custom trust manager was used.

### 9.4. How to Read Hostname Mismatch

~~~text
java.security.cert.CertificateException:
  No subject alternative DNS name matching
  api.partner.example.test found.
~~~

When you see this error:

- Record the hostname used by the verifier.
- Read the DNS/IP SANs on the certificate Java actually received.
- Compare Java ClientHello SNI and how the server selects certificates.
- Check whether the app uses an IP literal/CNAME alias absent from the SAN, split-horizon DNS, or HTTP proxy interception.
- Check SAN wildcard semantics (e.g., `*.example.test` typically does not match multi-label deeper names).
- Adjust the **correct URL hostname or server certificate/SNI routing** with the owner.

**Do not add root CAs to fix hostname mismatch** when chain trust already PASSED and only the SAN fails to match.

### 9.5. A TLS Alert Is a Message from the Peer, Not a Complete Root Cause

~~~text
javax.net.ssl.SSLHandshakeException:
  Received fatal alert: certificate_required
~~~

Or `bad_certificate`, `unknown_ca`, `handshake_failure`, `protocol_version`. Determine **who sent the alert**, the handshake phase, server-side logs, and TLS 1.2/1.3 differences:

- `certificate_required` may indicate the client failed to send a cert in mTLS.
- `unknown_ca` may come from the server distrusting the client cert; or conversely another peer distrusting the server cert in a reversed role.
- `handshake_failure` is overly broad: cipher/version/identity/SNI/peer policy.
- `protocol_version` points to TLS versions, not root CAs.
- `bad_certificate` requires checking chain/key usage/clientAuth and policy, not just Java `keyStorePassword`.

If JSSE debug shows no client `CertificateRequest`, the server may not enforce mTLS on that endpoint/route, or the TLS handshake aborted early. Do not guess.

### 9.6. A TLS Stack Trace Does Not Prove a "Network" Fault, Nor Vice Versa

`SSLHandshakeException` happens **after some TCP connectivity succeeded**, yet that does not guarantee the entire data plane/TLS handshake is healthy. If the path drops large TLS packets due to PMTU/ICMP blackholing, logs may report `handshake timeout` with no PKIX cause. Combine TLS debug with TCP retransmissions/captures when transport symptoms exist, rather than importing CAs for timeouts.

## 10. Java HTTPS Client Example with Timeouts and Default Validation

### 10.1. Standalone Java HTTP Client: Never Disable Validation

**Java 11+** lab example, illustrative source file `HttpsProbe.java`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpsProbe {
    public static void main(String[] args) throws Exception {
        String url = "https://api.partner.example.test/health";
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.home=" + System.getProperty("java.home"));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        HttpResponse<Void> response =
                client.send(request, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP status=" + response.statusCode());
        System.out.println("HTTP version=" + response.version());
        System.out.println("TLS session present=" + response.sslSession().isPresent());
    }
}
~~~

**Compatibility:** The snippet uses Java 11 APIs and avoids `try (HttpClient ...)`, because `HttpClient` only implements `AutoCloseable` on newer JDKs. Closing/shutting down the client and managing connection pools depend on JDK version; production applications must use proper lifecycle management rather than copying a single-request example. **Do not compile/run ad-hoc probes in production outside change control.**

Key points:

- Java `HttpClient` uses proper HTTPS TLS/hostname verification by default; never install trust-all.
- `connectTimeout` differs from per-request `request.timeout`, and DNS/proxy/timeout implementations have nuances.
- Issue `GET` only against authorized read-only endpoints.
- If a custom truststore is needed, configure `SSLContext` while keeping **hostname validation**.
- If HTTP 403 arrives after TLS handshake, it is not a PKIX exception; check auth/WAF/partner policy.
- `response.sslSession().isPresent()` only indicates an HTTP client TLS session per implementation, not business-level server identity.

### 10.2. Lifecycle and Java Version Compatibility Notes

On Java 11, `HttpClient` supports HTTPS and timeout APIs as shown above; do not call `close()` on JDKs lacking that method. Newer Java releases introduce dedicated lifecycle management APIs, so client shutdown differs. Match your target JDK environment, record `java.version`, and check the actual HTTP client implementation. Creating a new `HttpClient` per test also alters connection pooling/session reuse compared with a long-running service; do not use probe success to claim the entire production HTTP client is configured identically.

### 10.3. When the App Uses Another Framework, This Snippet Is Only a Reference Control

A probe using JDK `java.net.http.HttpClient` can PASS while production gRPC Netty FAILS because:

- Netty uses its own trust manager and separate PEM trust bundle.
- The application uses proxy config or a custom `SslContextBuilder`.
- gRPC HTTP/2 ALPN, authority, or mTLS client identity differs.
- App certificate rotation/reload has not updated the connection pool.
- Resolved target IP/SNI or production connection reuse differs.

**Therefore, a standalone snippet PASSING does not prove the entire Java app TLS setup is healthy.** Always identify the production TLS client library/context first.

## 11. Java Raw SSLSocket: Illustrating Exact IP and Hostname Preservation

### 11.1. Important Note: Raw SSLSocket Does Not Behave Like an HTTPS Client Automatically

An application constructing `SSLSocket` directly does not automatically enable hostname verification merely because the TLS handshake succeeds. To enforce proper HTTPS identity semantics, you must set `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`; `SSLParameters.setServerNames(...)` controls SNI. Those two settings serve **different purposes**.

### 11.2. Testing TLS Against a Pinned IP While Preserving FQDN

The Java 11+ example below **performs only a handshake**, sends no HTTP request, and does not bypass trust/hostname checks. Use only against authorized test targets:

~~~java
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.List;

public class PinnedIpSniProbe {
    public static void main(String[] args) throws Exception {
        String hostname = "api.partner.example.test";
        String pinnedIp = "203.0.113.20";
        int port = 443;

        // Connect to the chosen IP without depending on DNS for TCP connect.
        try (Socket plain = new Socket()) {
            plain.connect(new InetSocketAddress(pinnedIp, port), 3000);
            plain.setSoTimeout(5000);

            // Layered socket uses hostname as peer host for identity check.
            SSLSocketFactory factory =
                (SSLSocketFactory) SSLSocketFactory.getDefault();

            try (SSLSocket tls = (SSLSocket)
                    factory.createSocket(plain, hostname, port, true)) {
                SSLParameters params = tls.getSSLParameters();
                params.setServerNames(List.of(new SNIHostName(hostname)));
                params.setEndpointIdentificationAlgorithm("HTTPS");
                tls.setSSLParameters(params);
                tls.setSoTimeout(5000);
                tls.startHandshake();

                SSLSession session = tls.getSession();
                System.out.println("TLS=" + session.getProtocol());
                System.out.println("Cipher=" + session.getCipherSuite());
                System.out.println("Peer host=" + session.getPeerHost());
            }
        }
    }
}
~~~

**How to read the result:**

- TCP is pinned to `203.0.113.20`, while URL/hostname identity stays `api.partner.example.test`.
- SNI is sent per `SNIHostName` if supported by provider/server.
- Chain validation still uses default trust manager/JVM flags, and hostname verification is enforced via `HTTPS` endpoint identification.
- If handshake PASSES, it proves **server-auth TLS under the probe's truststore/JDK** (and client cert if default key manager is configured); **it does not prove HTTP/ALPN/gRPC application health**.
- `SSLSocketFactory.getDefault()` reflects JSSE defaults, whereas a production app using a custom `SSLContext` differs.

Without `setEndpointIdentificationAlgorithm("HTTPS")`, `startHandshake()` PASSING may only show the certificate chain is trusted **without checking the hostname**. That is why you must never compare a bare raw socket test against an HTTPS URL client and conclude the JVM verifies hosts inconsistently.

### 11.3. Setting Hostname and SNI Does Not Control HTTP Host

`PinnedIpSniProbe` sends no HTTP request, hence no Host header. To verify HTTP after TLS, you need a protocol-compliant HTTP client with the right authority; use `curl --resolve` for comparison or build an appropriate HTTP client. Never blindly send plaintext HTTP/1.1 over a connection where ALPN selected `h2`.

## 12. Commonly Overlooked Sources of Divergence Beyond Truststore and SNI

### 12.1. Proxy Environment Variables and Java ProxySelector Differ

`curl` may honor `HTTPS_PROXY`/`NO_PROXY`; Java `java.net.http.HttpClient` or frameworks have separate proxy configs/JVM properties. The JVM process might go direct while curl goes through an enterprise proxy (or vice versa), causing the two endpoints to see completely different certificate chains.

Compare:

- Proxy endpoint, CONNECT vs. TLS interception.
- Proxy authentication, no-proxy ranges, and where DNS resolves.
- The SNI name used on the final TLS leg.
- Leaf fingerprint/issuer received at the same endpoint.
- Transparent interception by an app sidecar/service mesh.
- HTTP responses 407 (proxy auth) and 502/504 (upstream proxy), distinct from JSSE PKIX failure.

Do not attempt to bypass a mandatory proxy with `--noproxy '*'` or custom direct sockets if prohibited by policy; use a **lab test endpoint** and explicitly document path differences from production when comparing.

### 12.2. DNS, IPv4/IPv6, and Multiple TLS Endpoints

One FQDN can resolve to:

~~~text
api.partner.example.test A    203.0.113.20
api.partner.example.test A    203.0.113.21
api.partner.example.test AAAA 2001:db8:30::20
~~~

One IP may serve a properly deployed certificate chain/virtual host while another lacks the intermediate or serves an old cert. Java and curl pick **different remote IPs**, producing conflicting results. Before blaming the truststore, pin/record the exact IP on both clients while keeping SNI/hostname constant, or check LB/edge certificate deployment consistency.

In dual-stack environments, test IPv4/IPv6 separately as authorized; Java DNS caching/Happy Eyeballs/address selection varies by JDK/client compared with curl. **Do not delete AAAA records** or force IPv4 cluster-wide just because one test failed.

### 12.3. TLS Versions, Cipher Suites, and ALPN

Java/OpenSSL/curl may propose different versions/ciphers:

- Older Java runtimes lack TLS 1.3 or have restricted cipher suites.
- JDK security policies disable SSLv3/TLSv1.0/TLSv1.1/weak ciphers.
- The server only allows ciphers unsupported by the JSSE provider.
- A gRPC client needs ALPN `h2`; TLS handshake PASSES yet HTTP/2 negotiation/routing FAILS.
- HTTP/1.1 `curl` health PASS does not prove the gRPC/HTTP2 path PASSES.
- Gateway SNI/ALPN routing may pick a different backend.

Inspect JSSE ClientHello/ServerHello/ALPN logs, server TLS config, and protocol-specific errors. **Never downgrade to weak TLS versions/ciphers** as a generic fix; align JDK/server compatibility with the security owner.

### 12.4. JDK Algorithm Constraints

Java `java.security` defines `jdk.certpath.disabledAlgorithms` and `jdk.tls.disabledAlgorithms`, governing disallowed/invalid algorithms. An older CA or leaf signed with a prohibited algorithm/key size can be rejected by Java even if OpenSSL elsewhere reports "verify ok."

Focus on `certpath` debug and exact causes like `Algorithm constraints check failed`; fix by **reissuing the chain/certificate or upgrading the server/JDK appropriately**. Never strip algorithm constraints to accept an old cert just to make the handshake pass.

### 12.5. Revocation: CRL/OCSP Behavior Differs Across Clients

Java PKIX revocation checking depends on configuration/provider/security properties; OpenSSL and curl handle CRL/OCSP differently. A strict revocation-checking client can fail due to a revoked cert or unreachable CRL/OCSP endpoint (depending on hard/soft fail policy).

Inspect debug/certpath and the actual policy; **do not disable revocation checking** just to make the error disappear in production. If a revocation responder is blocked, coordinate with the PKI/network owner to restore required reachability and proper policy.

### 12.6. Certificate Rotation, Rollouts, and Connection Reuse

- The server updated the certificate on one LB endpoint while another endpoint lags behind.
- The Java app holds a custom `SSLContext` initialized from an old secret; the file updated yet the context never reloaded.
- Existing connection pools hold cached TLS sessions; only new requests/reconnects expose the error.
- Cross-signed chains/paths are transitioning; newer JDKs trust the new root while older ones do not.
- Gateway/proxy TLS interception certificates change by region.

Diagnosis requires **deployment/rotation timestamps, JVM start time, truststore last-modified time, new connection counts, TLS session reuse, and endpoint fingerprints**. Never restart all Pods or broadly import CAs before knowing which instance is missing what.

### 12.7. Sidecar mTLS Client Identity Differs from the Java App

In a service mesh, proxies may use SPIFFE/SDS certificates for mTLS **between workloads**, while the Java app opens a separate TLS connection to a partner using its own truststore. Some organizations terminate/originate partner mTLS at an **egress gateway**, not in Java's `javax.net.ssl.keyStore`.

If the partner sees a client certificate presented by the gateway, modifying `keyStore` inside the JVM will not change the gateway's certificate. Conversely, if Java speaks TLS directly to the partner over a TCP tunnel, Envoy mesh mTLS does not replace the certificate Java sends in its outer TLS connection. Always trace TLS termination boundaries; never conflate "mesh mTLS" with "app mTLS."

## 13. 12-Step Workflow for Comparing Java Against Command-Line Tools

### Step 1 — Record Symptoms and Isolate the Failure Layer

Capture exception type, redacted nested `Caused by` chain, HTTP/gRPC status, request ID, timestamp, and endpoint. Classify DNS, TCP connect, TLS handshake, hostname/PKIX, or HTTP/gRPC before choosing tools. **Do not add a CA if the socket has not even reached certificate validation.**

### Step 2 — Pinpoint Logical and Actual Endpoints

Hypothetical record example:

~~~text
URL host      = api.partner.example.test
Destination   = 203.0.113.21:443 (IP of failing attempt)
Source        = billing/worker-a, PodIP 10.244.7.23
Proxy         = none / CONNECT / sidecar (must verify)
IP family     = IPv4
TLS SNI       = must read from ClientHello
Time          = 2026-12-08T10:20:00+07:00
~~~

If the server has multiple A/AAAA records, check the actual IP Java selected rather than picking an arbitrary record. Never log credentials in URLs/logs.

### Step 3 — Locate Where TLS Terminates

Does Java speak TLS directly to the partner? Is there an HTTP CONNECT proxy, TLS interception, sidecar/mesh mTLS, or ingress/egress gateway? Is the client library JDK `HttpClient`, Apache `HttpClient`, Netty/gRPC, or custom? Which truststore/keyStore does the **component actually terminating TLS** use?

### Step 4 — Confirm JVM and Runtime Configuration

Collect in a controlled manner `java.version`, `java.home`, vendor, container image/JVM process, default vs. custom `SSLContext`, trustStore/keyStore paths/types, cert rotation state, and reload behavior. Never treat a laptop's `JAVA_HOME` or `keytool` as proof of the service runtime. Never log passwords or all of `System.getProperties()`.

### Step 5 — Hold IP and FQDN Constant

If Java fails against `203.0.113.21`, pin that exact IP in `curl --resolve` or `openssl -connect` while keeping the URL hostname/SNI unchanged. Compare good vs. failing IPs to spot edge certificate deployment drift, rather than changing CDN IPs mid-comparison.

### Step 6 — Verify SNI and Hostname Verification

What SNI does Java ClientHello send? Does OpenSSL include `-servername`, `-verify_hostname`, and `-verify_return_error`? Does curl keep the URL host while pinning IP? Does raw Java `SSLSocket` set `endpointIdentificationAlgorithm="HTTPS"`? A matching HTTP `Host` header **does not fix SNI**.

### Step 7 — Compare the Actual Chain Sent by the Server

Compare SHA-256 fingerprints, leaf SAN, issuer, intermediate chain, and validity from the exact same IP/SNI. If they differ, investigate load balancers/virtual hosts/proxy interception before touching any truststore.

### Step 8 — Compare Trust Anchors and PKIX Policy

Inspect the truststore of the actual Java `SSLContext`, not merely host `cacerts`. Match root/intermediate fingerprints, custom TrustManager logic, `certpath` debug, algorithm constraints, and revocation behavior against the curl/OpenSSL CA bundle.

### Step 9 — If mTLS Applies, Compare Client Identity

Inspect `CertificateRequest`, acceptable CAs/signature schemes, the alias Java KeyManager actually selects, `PrivateKeyEntry` and `clientAuth` EKU, and server trust/authorization. Never export private keys; a certificate appearing in `keytool` does not prove it was sent.

### Step 10 — Separate TLS from HTTP/gRPC

Handshake PASS does not satisfy HTTP authority/ALPN, proxy 407, WAF 403, or gRPC/HTTP2. If curl GET health PASSES while gRPC FAILS, compare protocol, TLS identity, HTTP/2 ALPN, service method, and proxy routing.

### Step 11 — Run Single-Variable Controlled Comparisons

For example, compare approved Java truststore A vs. B on the same staging JVM, or the same chain between Java 17 and 21; never change CA, SNI, DNS, proxy, TLS version, and mTLS identity simultaneously. Control traffic rate, endpoint, and authorization.

### Step 12 — Draw Evidence-Based Conclusions and Prepare Rollback

Document `observed` / `hypothesis` / `not_proven`, expected/actual certificate chain, trust anchors, SNI, key alias, owners, and next controlled test. Apply any CA/keystore/SNI/server certificate change only after security review, canary testing, rollback readiness, and verification on the real Java workload.

## 14. Comparative Test Matrix: Never Declare PASS Out of Context

### 14.1. Choosing Tests by Impact Level

| Test | Check | What It Proves | What It Does **Not** Prove |
| --- | --- | --- | --- |
| T0 | Read existing error/JSSE logs | Java failure phase/cause | That other tools see the same result |
| T1 | Read JVM runtime + truststore metadata | Likely trust configuration | That custom clients actually use that config |
| T2 | Inspect certificate chain fingerprints | Leaf/intermediate/SAN/issuer | That Java trust anchors are valid |
| T3 | `curl -v` in the same Pod/host | Curl TLS/HTTP under that CA/proxy | That Java JSSE shares that trust |
| T4 | `curl --resolve` to exact IP chosen by Java | Preserves URL host/SNI, isolates DNS endpoint | That Java DNS always works |
| T5 | OpenSSL with SNI+verify hostname+return error | OpenSSL policy outcome | That Java PKIX will definitely PASS |
| T6 | Staging JDK HttpClient probe | Default JSSE behavior | That production custom SSLContext behaves identically |
| T7 | Java layered SSLSocket, host verify enabled | TLS to pinned IP with SNI/hostname | That HTTP/2/gRPC works |
| T8 | Authorized test mTLS client cert/key | Server client-auth for that identity | That Java selects the same alias |
| T9 | Single-variable canary config change | Supports/refutes a narrow hypothesis | That cluster-wide rollout is risk-free |
| T10 | Read-only application request | Business path by method/auth | That every application route works |

This order is suggestive: once T0–T2 prove a broken chain, stop and coordinate with the owner rather than running every test. Never generate unauthorized traffic or enable cluster-wide verbose debug.

### 14.2. Table of Variables to Record Separately

~~~text
                         Java app | curl | OpenSSL
Network namespace/source:   ...     ...    ...
Remote IP:                  ...     ...    ...
FQDN/URL host:              ...     ...    ...
TCP port:                   ...     ...    ...
SNI in ClientHello:         ...     ...    ...
Hostname verified?:         ...     ...    ...
CA/trust source:            ...     ...    ...
Server leaf SHA-256:        ...     ...    ...
Intermediate(s):            ...     ...    ...
Client cert + alias:        ...     ...    ...
HTTP proxy/CONNECT:         ...     ...    ...
TLS version/ALPN:           ...     ...    ...
Time zone/timestamp:        ...     ...    ...
Result & nested cause:      ...     ...    ...
~~~

If OpenSSL only prints CONNECTED without hostname verification, that column must say `NOT VERIFIED`, not PASS. If curl goes through a proxy while Java goes direct, mark route/chain comparison `NOT COMPARABLE`.

### 14.3. Example: Server Missing Intermediate

~~~text
Java:
  ClientHello SNI api.partner.example.test
  Server sends leaf L (issued by Intermediate I)
  Server omits I
  Java truststore contains only Root R
  PKIX path building failed

OpenSSL in another environment:
  CA bundle/cache may already contain I
  verify ok under its trust policy
~~~

The actual fault may be **the server failing to send the intermediate**, not Java missing a root. The durable fix is usually having the server present the full PKI chain and distributing the right trust anchor to clients, not randomly importing leaves into every `cacerts`.

### 14.4. Example: Custom SSLContext Differs from Standalone

~~~text
Production Java 21 / Apache HttpClient:
  custom TrustManager from /run/secrets/partner-trust.p12 -> PKIX FAIL

Standalone Java 21 / java.net.http.HttpClient:
  default runtime cacerts -> TLS PASS
~~~

This is evidence pointing to a custom truststore/SSLContext or differing client policy, **provided** same IP/SNI, proxy, and certificate chain were verified. Standalone Java PASSING does not prove the production app uses JSSE defaults.

### 14.5. Dangerous Tests or False Conclusions

| Practice | Why It Is Wrong | Proper Control |
| --- | --- | --- |
| `curl -k` | Disables trust/hostname checks | Curl default verification or confirmed CA bundle |
| `openssl s_client -showcerts` alone | Does not necessarily verify hostname/abort on cert failure | `-servername`, `-verify_hostname`, `-verify_return_error` |
| IP literal URL + different `Host:` | SNI/hostname verifier behaves differently | `curl --resolve` or layered `SSLSocket` |
| Importing leaf cert into global `cacerts` | Masks chain/PKI issues and widens trust unexpectedly | Fix chain/CA distribution with owner |
| Trust-all manager or disabling hostname check | Eliminates identity verification, MITM risk | Verify real PKIX/SAN/SNI |
| Omitting client cert when server requires mTLS | Not equivalent to production requests | Test with authorized client identity |
| Testing from laptop instead of production Pod | DNS, JDK, CA, proxy, route differ | Match context or document differences |
| Printing full JVM args/properties | Exposes keystore passwords/tokens | Selective/redacted metadata |
| Changing DNS + CA + proxy simultaneously | Cannot attribute root cause | One variable, canary, and rollback |

**Principle:** A test is only valid for comparison if you know **what it actually tests**, not because its exit code is 0.

## 15. Decision Table: Identify the True Cause Before Touching Certificates

### 15.1. From Java Exception to Measurement Needed

| Evidence on the Right Java Runtime and TLS Hop | Priority Check | Cannot Yet Conclude |
| --- | --- | --- |
| `UnknownHostException` | Resolver, DNS cache, A/AAAA, proxy | Java truststore broken |
| `Connection refused` | Destination IP:port, listener, REJECT/RST | TLS certificate expired |
| TCP timeout, no ClientHello | Route, firewall, source IP, return path | Untrusted CA |
| `PKIX path building failed` | Actual trust anchors, intermediate chain, PKIX constraints | Root CA is definitely missing |
| `ValidatorException: validity check failed` | NotBefore/NotAfter, clock, and chain | Just import another CA |
| `Algorithm constraints check failed` | JDK security policy, signature/key size, chain | Safe to disable policy |
| `No subject alternative DNS name matching` | URL hostname, SAN, SNI-selected leaf | Missing truststore CA is sole cause |
| Java receives default leaf despite SNI wanting `api` | Actual ClientHello SNI, LB vhost mapping | HTTP Host header fixes TLS |
| IP URL FAILS, FQDN URL PASSES | IP SAN, DNS SNI, and authority | TCP IP route broken |
| `curl --cacert` PASSES, Java PKIX FAILS | Curl CA bundle vs. JVM TrustManager | Java uses curl's exact CA file |
| OpenSSL `Verify return code: 0`, Java FAILS | OpenSSL hostname verification, SNI, algorithm/provider | Java JSSE bug |
| Java mTLS `certificate_required` | Client key store/alias/CertificateRequest | Server root missing in Java |
| Java mTLS `bad_certificate` | Server logs, selected client identity/EKU/issuer | Single bug in `keyStorePassword` |
| `KeyManager` selects no alias | PrivateKeyEntry, acceptable CA, key algorithm, alias mapping | Store is completely empty |
| `protocol_version` or `no cipher suites in common` | ClientHello/ServerHello versions/ciphers, policies | Need to import a certificate |
| TLS handshake timeout with retransmissions | MTU/route/TCP/proxy, server CPU, capture | PKIX is root cause |
| Java HTTP client PASSES, gRPC client FAILS | ALPN `h2`, Netty TLS trust, mTLS/authority | All Java clients share SSLContext |
| Java PASSES after restart when Secret rotated | SSLContext reload, sessions/pool, rollover | Restart permanently fixes root design |
| Curl on Windows PASSES, Java on Windows FAILS | Schannel/OS trust vs. JSSE/`Windows-ROOT` config | OS roots auto-sync into JVM |
| Java FAILS on only one LB IP | Endpoint cert chain/SNI/clock deployment drift | All JVM CA stores are wrong |
| Java TLS PASSES, HTTP 403 | Partner auth, allowlist, client cert identity mapping | TLS handshake failed |
| Java via mesh receives HTTP 502 | Sidecar/gateway upstream TLS/trust/route | JVM definitely has PKIX error |
| `ssl,handshake` debug shows no ClientHello | Request never reached TLS hop, logging/proxy/client path | Server is sending wrong certificate |

Scenarios often have multiple plausible causes. `SSLHandshakeException` is a wrapper class, so **nested exceptions, handshake phase, and remote logs** matter far more than the outer exception name alone.

### 15.2. "Seeing the Certificate" Does Not Prove Right Identity

A leaf certificate displayed by keytool/OpenSSL may:

- Have been chosen via a **different SNI** than the Java request.
- Be CA-trusted yet **lack the URL hostname in SAN**.
- Be within dates yet fail **EKU/key usage/algorithm** rules.
- Chain to a trusted root yet omit an intermediate for Java.
- Belong to a **TLS-intercepting proxy** rather than the partner backend.
- Come from LB IP A while the JVM fails against LB IP B.
- Be a client cert in the keystore **without a private key** to sign.
- Pass server PKIX checks yet be denied by application authorization.

The order is always **right TLS hop -> right SNI/IP -> right chain -> right trust anchors -> right hostname -> right mTLS identity -> HTTP/gRPC**.

## 16. Fixing the Right Problem Without Weakening TLS

### 16.1. If Missing a Private PKI Trust Anchor

1. Verify the CA fingerprint/issuer through a trusted PKI/partner channel; never "trust" a CA solely because it appeared on a failed connection.
2. Choose an application-scoped truststore or approved CA distribution mechanism; consider the blast radius of global `cacerts`.
3. Verify store type/provider, file permissions, actual JVM path, and custom `SSLContext`.
4. Protect passwords via secret manager/approved runtime methods; never write literal `-D...Password=...` into logs/histories.
5. Check reload behavior: a new file on disk does not necessarily replace an already created `TrustManager` in the process.
6. Canary against an authorized workload/endpoint; measure certificate path, SAN, TLS, and business request.
7. Retain rollback to the previous truststore, support cross-signed/rotation overlap where needed, and never remove anchors without assessing impact.

Trust expansion is a **security change**: a new root CA can issue certificates for many hosts under accepted policies; do not push it to the entire JDK fleet if only one service needs it.

### 16.2. If the Server Chain Lacks an Intermediate

Prefer coordinating with the server/LB owner to configure full **leaf + intermediate(s)**, correct SNI/virtual hosts, consistently across all backend IPs. The root belongs in client truststores and does not need to be sent by the server. Check cross-signing/path variants; never import an unverified leaf into production `cacerts` as a "trick."

### 16.3. If Hostname or SNI Is Wrong

- Fix the URL hostname/alias to match an identity in the SAN **if** business routing is intended.
- Or have server PKI reissue a certificate with the right SAN, and configure SNI virtual hosting at the edge.
- Check both HTTP Host/:authority and post-TLS server routing, while **never mistaking Host header for SNI**.
- Keep hostname verification enabled in Java/curl/OpenSSL. Never deploy trust-all/`HostnameVerifier((h,s)->true)`.

### 16.4. If the mTLS Client Certificate Is Rejected

- Compare server `CertificateRequest`, trusted issuer CAs, signature schemes, and client identity policy.
- Verify the Java key store has a `PrivateKeyEntry`/client leaf EKU `clientAuth`/full chain/usable private key and selects the intended alias.
- If using HSM/PKCS11, check provider/session/token status with the owner; never export private keys.
- If mTLS is terminated by a mesh/egress proxy, fix the key/cert where the **proxy** holds it, not in the JVM.
- Rotate client certs/keys with overlap per PKI, canary, and rollback; never spoof another identity to test.

### 16.5. If TLS Version or Algorithm Policy Is Incompatible

Inspect JDK/client/server support, `jdk.tls.disabledAlgorithms`/`jdk.certpath.disabledAlgorithms`, certificate key sizes/signatures, cipher negotiation, and ALPN. Propose upgrading server/client PKI or JDK with the security owner; **never strip algorithm constraints, downgrade to obsolete TLS, or disable revocation** just to make an endpoint "live."

### 16.6. When Measurements Are Insufficient

If you lack the actual endpoint IP, JVM custom `SSLContext` details, server logs, or JSSE debug:

- Explicitly record `NOT VERIFIED` for the missing variable.
- Ask the right owner (Java service, PKI, networking, proxy/mesh) for RBAC-scoped evidence.
- Avoid changing multiple variables at once, and never copy production keyStores/trustStores to personal machines.
- Never claim "installing the CA will fix everything" before verifying certificate chain/SNI and failure phase.
- Every fix must roll out via canary, be re-verified on the **exact Java workload**, and have a rollback plan.

**A diagnosis meets the standard when it proves which layer owns the failure**, even if the right decision is to stop and gather more evidence rather than immediately altering TLS.

## 17. Scenario A — Curl on Linux PASSES, Java PKIX FAILS

**Hypothetical Context:** On the same Pod, `curl https://api.partner.example.test/health` returns HTTP 200. Java `java.net.http.HttpClient` throws:

~~~text
javax.net.ssl.SSLHandshakeException: PKIX path building failed
Caused by: SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

**Required Evidence:**

1. Confirm curl and Java hit the same **remote IP, SNI, proxy path**, IP family, and timestamp.
2. Check whether `curl -v` uses OpenSSL/libcurl CA bundle or OS trust.
3. Check Java `java.home`, actual `TrustManager`/`cacerts`/custom store.
4. Compare SHA-256 CA fingerprints/issuers in the chain against the Java store; is a compatible root or intermediate present?
5. Read `javax.net.debug=ssl,handshake,trustmanager` and `certpath` if necessary in a controlled test.

**Conditional Conclusion:** Divergent Java trust path vs. curl is a strong hypothesis **if** chain and endpoint match. Never import certificates blindly; verify the CA via the PKI owner, scope trust distribution narrowly, and canary test. Curl 200 does not prove the Java truststore is right.

## 18. Scenario B — Server Omits Intermediate Certificate

**Context:** The server presents leaf `api.partner.example.test` signed by `Intermediate-2026`, yet omits the intermediate during the handshake. Java only trusts `Root-CA`. Meanwhile `curl` on a laptop PASSES thanks to another OS/intermediate cache.

**Comparison:**

- `openssl s_client -showcerts` with right SNI/IP lists the leaf but misses `Intermediate-2026`.
- Leaf Issuer = Intermediate; Java PKIX debug cannot locate the issuer to build the path.
- Java truststore contains the exact root fingerprint, yet **a root alone cannot automatically replace a missing intermediate**.
- Laptop OpenSSL may build the path if it has a local intermediate cache; document that source explicitly.
- Do not rely on AIA fetching always succeeding in Java/containers.

**Conclusion:** Likely **incomplete server chain**. Coordinate with the LB/server owner to serve the intermediate chain per PKI across all IPs/virtual hosts. Avoid importing server leaves into individual JVMs as a long-term workaround.

## 19. Scenario C — Java Calls an IP Literal; SNI Missing or Mismatched

**Context:** Production configures URL `https://203.0.113.20/health`, while the server hosts multiple TLS virtual hosts on that IP and only serves the `DNS:api.partner.example.test` SAN certificate when given the right SNI.

**Analysis:**

1. Java connecting to an IP literal typically omits DNS SNI compared with calling an FQDN.
2. The server may fall back to default certificate `default.partner.example.test`.
3. Hostname verification for an IP URL requires an IP Address SAN if validating by IP.
4. Adding HTTP header `Host: api.partner.example.test` does not fix ClientHello/hostname checks.
5. Use `curl --resolve 'api.partner.example.test:443:203.0.113.20' https://api.partner.example.test/health` to test with proper SNI/URL hostname, or a Java layered socket in a lab.

**Conclusion:** Use the FQDN/virtual host certificate per the endpoint contract or issue a cert with an appropriate SAN; **do not disable hostname verification**.

## 20. Scenario D — Chain Trusted Yet SAN Lacks Java's Hostname

**Context:** Java validated the certificate chain to a trusted root, yet the URL is `https://payments.api.example.test` while the SAN only contains `DNS:api.example.test`. Exception: `No subject alternative DNS name matching payments.api.example.test`.

**Investigation:** Compare URL authority, SNI, actual leaf SAN, and proxy/redirect behavior. If the URL uses a CNAME alias missing from the certificate, valid DNS CNAME resolution **does not cause hostname verification** to accept the alias automatically. Wildcard SAN depth rules are strict and do not match arbitrary deeper subdomains.

**Conclusion:** This is an **identity/SAN** error, not a missing CA. Server owner must issue a certificate with the right SAN or the client must use the authorized canonical host; do not import more roots.

## 21. Scenario E — mTLS Key Store Contains Only `trustedCertEntry`

**Context:** The Java client configures `javax.net.ssl.keyStore=/run/secrets/client.p12`. `keytool -list -v` shows alias `client-cert`, yet entry type is only `trustedCertEntry`; the server sends `CertificateRequest` and Java has no certificate+private key to present.

**Evidence:**

- `keytool` entry type is not `PrivateKeyEntry`.
- Java JSSE key manager fails to pick a matching client identity.
- Server logs show no client certificate or TLS alert `certificate_required`/`bad_certificate`.
- Client truststore still trusts the server root so server-cert verification PASSES earlier.

**Conclusion:** Importing a public client cert is insufficient; PKI owner must provision/deploy a **private-key entry + client certificate chain** via secret manager/HSM with proper permissions. Never export private keys into tickets.

## 22. Scenario F — Multiple Private-Key Aliases; KeyManager Picks Wrong One

**Context:** A PKCS12 contains `client-2025` and `client-2026`; both are `PrivateKeyEntry`, yet the new service requires the 2026 client identity. Framework config still selects the old alias; the server rejects it.

**Measurements:**

1. Read expiry/EKU/issuer/SAN of each alias (without printing private keys).
2. Inspect effective framework client certificate alias configuration.
3. Use JSSE `keymanager` debug and server logs to confirm the **actual cert sent**.
4. Match issuer against acceptable CA list/signature schemes vs. alias/key type.
5. Check whether keystore/key password/provider/HSM can unlock the intended key.

**Conclusion:** Having the right certificate in the file is not enough; the key manager must **select and use the right alias**. Fix the alias setting with the owner and verify server identity mapping via canary.

## 23. Scenario G — Container JRE Differs from Laptop JDK

**Context:** A developer adds a CA to `/usr/lib/jvm/java-21/lib/security/cacerts` on a laptop, yet the real service image runs with `java.home=/opt/runtime`. Production Java still FAILS PKIX.

**Analysis:** `keytool -list -cacerts` in the laptop shell only reflects that local JDK/tool. The app container has a different runtime store, or a custom `SSLContext`. Check JVM process version/home, mounted cert path/permissions, image build config, and store fingerprints; never modify global `cacerts` blindly without knowing the runtime.

**Conclusion:** **Wrong runtime/store** is a strong candidate. Provision the CA where Java actually reads it via controlled image/secret rollout; never install ad-hoc packages into a running container.

## 24. Scenario H — JVM Flag Points to `cacerts`, Framework Uses Custom `SSLContext`

**Context:** An operator adds `-Djavax.net.ssl.trustStore=/opt/jre/lib/security/cacerts`, yet Spring/Apache HttpClient builds its `SSLContext` from `/run/secrets/api-trust.p12`. `PKIX path building failed` persists.

**Diagnosis:**

- Inspect framework version/config, `SSLContext`/`TrustManager` factory, and app startup logs.
- Compare certificate fingerprints in `api-trust.p12` vs. JDK `cacerts`.
- A standalone JDK HTTP client may PASS while the app's custom HTTP client FAILS.
- If the app has multiple HTTP clients, identify which client object fails.
- Never dump secrets/bulk properties or alter all JVM trust stores.

**Conclusion:** JVM flags **do not automatically override a custom `SSLContext`**. Update the right application-scoped truststore/SSL bundle and reload with the owner; canary with the exact same client implementation.

## 25. Scenario I — Proxy TLS Inspection Gives Curl and Java Different Chains

**Context:** Curl from a desktop via enterprise proxy receives leaf issuer `Corporate TLS Proxy CA` and HTTP 200; Java in Kubernetes calls the partner directly, receiving the public cert yet missing the trust anchor or hitting egress policy blocks.

**Analysis:**

1. Determine curl's proxy env/CONNECT setup vs. Java `ProxySelector`/framework proxy.
2. Compare the leaf fingerprint/issuer **actually received** by each client.
3. Compare remote IPs and source network contexts.
4. If proxy TLS inspection is legitimate by design, proxied Java may need the enterprise CA per security policy, whereas direct Java needs the specific public/private PKI.
5. Never blindly insert an enterprise CA into global JDK or bypass proxies against policy.

**Conclusion:** The two tests do not share the same path or CA. Establish TLS termination and security architecture before changing Java.

## 26. Scenario J — One CDN/LB IP Serves a Stale Chain

**Context:** `api.partner.example.test` returns two A records. Java picks `203.0.113.21` and FAILS PKIX/hostname; curl happens to pick `203.0.113.20` and PASSES.

**Tests:**

- Use `curl --resolve` to pin each IP under the **same hostname/SNI**.
- Use `openssl -connect 203.0.113.20/21:443 -servername ... -verify_hostname ...` respectively.
- Compare leaf fingerprints/issuers/SANs and intermediate chains across edges.
- Inspect Java DNS caching/connection reuse/IPv4/IPv6 preferences.
- Check L7 LB/proxy routing across differing SNI/ALPN values.

**Conclusion:** Inconsistent certificate rollout at the LB/CDN is likely the root cause when pinning IP/SNI reproduces the divergence. No cluster-wide "Java truststore fix" is needed when a server edge is misconfigured.

## 27. Scenario K — Certificate Not Yet Valid Due to JVM/Host Clock Skew

**Context:** The server leaf has NotBefore `2026-12-08T03:30:00Z`, yet a VM/container host clock lags behind that time, returning `CertificateNotYetValidException`.

**Verification:** Check current UTC time on host/JVM, certificate validity/issuer, NTP sync, and nested cause. Do not confuse timezone formatting with actual clock skew. A Java process still succeeding under a proxy might mask chain/time differences.

**Conclusion:** Fix the **host clock/time infrastructure** with the owner or review rotation timing; never disable validity checks or import leaves to bypass.

## 28. Scenario L — JDK Rejects Weak Algorithm Permitted by OpenSSL

**Context:** Java PKIX debug reports `Algorithm constraints check failed` for a certificate chain whose algorithm/key size violates `jdk.certpath.disabledAlgorithms`. An OpenSSL tool with a different policy verifies OK.

**Steps:** Compare exact leaf/intermediate fingerprints, JDK vendor/version/security properties, signature algorithms/key sizes, and TLS negotiated algorithms. Determine whether the server can reissue a stronger PKI chain and whether client runtimes can upgrade safely.

**Conclusion:** This is a **security policy mismatch**, not proof of a Java bug. Never remove `disabledAlgorithms` or weaken TLS ciphers to force an endpoint to connect.

## 29. Scenario M — Incompatible TLS Version or Cipher

**Context:** An older JVM offers only TLS versions/cipher suites no longer accepted by the server. Curl with newer OpenSSL connects cleanly; Java receives `protocol_version` or `handshake_failure`.

**Evidence:** Java ClientHello `supported_versions`/cipher suites, server TLS minimum version, curl/OpenSSL negotiated TLS/cipher, JDK version/provider, and security properties. Certificates can be completely valid while the handshake halts **before PKIX trust validation**.

**Conclusion:** This is the **TLS protocol/cipher compatibility** branch. Prefer upgrading runtime/peer configuration to modern security standards; never enable SSLv3/TLS 1.0 or weak ciphers in production to "test."

## 30. Scenario N — Curl HTTP/1.1 PASSES, Java gRPC HTTP/2 FAILS

**Context:** Curl GET `/health` over HTTPS returns 200. Java gRPC over TLS/HTTP2 gets `UNAVAILABLE`/ALPN negotiation failure or HTTP/2 GOAWAY.

**Diagnosis:**

- Confirm whether the TLS handshake actually completed, and certificate trust/SAN and mTLS identity are valid.
- Compare Java/Netty TLS provider ALPN `h2` support with the server/gateway.
- Does HTTP/1.1 `/health` share the same SNI/authority/route and backend as the gRPC method?
- Check HTTP/2 connection preface, authority mapping, TLS proxy/gateway, and gRPC method/server logs.
- If gRPC connects yet hits deadline exceeded, pivot to timeout/route/app latency instead of blaming CAs.

**Conclusion:** HTTP/1.1 HTTPS success **does not prove** the HTTP/2 gRPC path works. Do not alter truststores merely because gRPC returns a non-OK status.

## 31. Scenario O — Kubernetes Secret Rotated Yet `SSLContext` Remains Stale

**Context:** A new client certificate was mounted into the container at 10:10, yet Java built its `SSLContext` at startup at 09:00 and its key manager keeps serving the old cert until new connections fail mTLS.

**Measurements:**

- Current Secret/keystore file version and fingerprint, JVM startup/config revision.
- JSSE client Certificate message on a **new handshake**, actual alias/fingerprint sent.
- Does the framework hot-reload key/trust material or load once?
- Are existing TLS connections/session resumption masking rotation failure?
- Rollout strategy, and whether a proxy/sidecar uses a different secret.

**Conclusion:** Updated Secret files **do not guarantee** live `SSLContext` reload. Remediate per the app framework/PKI runbook and rolling canary with drain/rollback; avoid guessing with a full-cluster restart.

## 32. Scenario P — Revocation Checks and Egress to CRL/OCSP

**Context:** Java PKIX debug reports revocation errors or inability to retrieve certificate status in an environment enforcing strict checks. Curl may PASS due to a different backend CA/revocation policy.

**Measurements:** Read `certpath` nested cause, PKI revocation policy, OCSP/CRL URIs in the cert, and endpoint/network egress logs (do not publish sensitive internal IPs/URLs externally). Check fail-open/fail-closed behavior and provider caching. Never blame revocation for every PKIX failure.

**Conclusion:** If revocation checking is mandatory by design, restore **PKI responder reachability or valid certificate status**; never disable revocation checking to bypass an outage without security approval.

## 33. Scenario Q — Curl on Windows Uses OS Trust; Java Uses Separate `cacerts`

**Context:** Curl on Windows built with Schannel trusts an enterprise CA from the Windows certificate store, so HTTPS PASSES. OpenJDK Java uses default JDK `cacerts` lacking that CA, so PKIX FAILS.

**Verify:**

1. `curl -V` or build docs to confirm the TLS backend; do not assume every Windows curl build uses Schannel.
2. Java vendor/provider, `java.home`, trustStore path, and whether SunMSCAPI `Windows-ROOT` is configured.
3. Root CA fingerprints from the **Windows store** and Java store, plus server leaf/chain.
4. Whether proxy/TLS inspection paths match between both clients.
5. If the organization manages Windows root trust, integrate it into Java/managed truststores **with security approval**, rather than importing CAs from unverified sources.

**Conclusion:** OS trust and JSSE trust can be independent. Windows curl PASSING does not prove JDK `cacerts` trusts enterprise PKI.

## 34. Scenario R — TLS Handshake Timeout Due to Large Packets over VPN

**Context:** TCP SYN/SYN-ACK/ACK completes. Small ClientHello and ServerHello arrive, yet the large TLS Certificate/handshake flight retransmits over a low-MTU tunnel; Java reports handshake/read timeout.

**Diagnosis:** Scoped TCP packet captures at client/node/VPN, PSH/ACK/retransmits, PMTUD/ICMP Fragmentation Needed/Packet Too Big, MSS/ESP encapsulation, and backend CPU. Check cert chain size and JDK TLS 1.3 encrypted handshake behavior; do not expect certificates to always appear in plaintext inside PCAPs.

**Conclusion:** With size-threshold and PMTU-blackhole evidence, the fault is **network dataplane**, not a missing CA in Java. Propose MTU/MSS/ICMP policy fixes with the owner; never disable TLS verification.

## 35. Scenario S — mTLS Handshake PASSES Yet HTTP 403 Arrives

**Context:** Java presents a valid client certificate and completes the TLS handshake. The partner returns HTTP 403 because application authorization mapping has not yet allowed the new service identity.

**Evidence:** Redacted client cert fingerprint/subject/SAN, server TLS verification log PASS, application policy/ACL/mTLS principal mapping, request URI/method/token, and partner access logs.

**Conclusion:** **PKIX and mTLS peer authentication PASSING does not mean business authorization PASSES.** Fix identity-policy/role mapping with the gateway/server owner; do not change truststores or client keys if the cert is valid.

## 36. Scenario T — OpenSSL CONNECTED Misreported as Valid Certificate

**Context:** An operator runs `openssl s_client -showcerts -connect 203.0.113.20:443`, sees `CONNECTED`, and declares the server certificate/SNI completely valid. Java HTTPS still fails hostname mismatch.

**Flaws in the Test:**

- The OpenSSL command omitted `-servername api.partner.example.test`, so the server returned its default certificate.
- `-verify_hostname api.partner.example.test` was not enabled.
- It may not abort on certificate verification errors without `-verify_return_error`.
- TCP connectivity alone never means PKIX + hostname verification PASSED.

**Proper Control:** `openssl s_client -connect 203.0.113.20:443 -servername api.partner.example.test -verify_hostname api.partner.example.test -verify_return_error`, with appropriate trust CA and server logs; compare fingerprints with Java's actual chain.

**Conclusion:** A tool printing `CONNECTED` is not TLS security proof. Never blame Java just because OpenSSL did not enforce the same checks.

## 37. Scenario U — Java Raw SSLSocket Handshake PASSES, HTTPS Client FAILS

**Context:** A test program calls `SSLSocketFactory.getDefault().createSocket(...)` then `startHandshake()` and prints SUCCESS. Meanwhile `HttpsURLConnection` or JDK `HttpClient` gets hostname mismatch.

**Interpretation:** Raw `SSLSocket` does not automatically enable HTTPS endpoint identification like HTTP clients do. It may validate the certificate chain without validating the DNS hostname. Especially if the test connects to an IP literal without SNI, the chain/default cert can differ.

**Measurement:** Verify whether raw code sets `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` and proper `SNIHostName`, how layered sockets preserve peer hostname, and compare identical IP/SNI/chain and verifier. Never replace production apps with raw sockets lacking hostname validation.

**Conclusion:** A simple TLS probe PASSING does not verify HTTPS hostname identity. **Add the missing check**, never remove checks.

## 38. Scenario V — Trust Paths Diverge Under Cross-Signed CA / Root Rotation

**Context:** A partner switches chains to an intermediate linking to a new root; an older Java 17 image only trusts the previous root, while newer Java 21/curl OS store holds another trust anchor. Some requests PASS while others fail after LB rollout.

**Analysis:**

1. Collect full server-sent chain fingerprints by IP/SNI/time.
2. Inspect issuer/cross-sign paths, SKI/AKI, root fingerprints, JDK providers, and algorithm constraints.
3. Verify roots in the **actual JVM's** truststore, not merely root subject names.
4. Never trust a certificate solely because its subject matches `Example Root`; public key/fingerprint/cross-sign signature matter.
5. Confirm rotation plan, overlap trust, and consistent chain delivery with the partner/PKI owner.
6. Canary against real JDK versions and LB endpoints; avoid importing arbitrary cert bundles from unverified sources.

**Conclusion:** Failure can arise from **trust-anchor migration/cross-sign paths**, not simply "needing any root CA with the same name." PKI rotation and trust distribution must be synchronized with rollback.

## 39. Incident Report Template: Comparing Java TLS, CLI, Trust Store, Key Store, and SNI

All values below are **hypothetical** for learning, not evidence from a real system. When documenting production incidents, fill unverified fields with `UNKNOWN` or `NOT VERIFIED`; never fabricate supporting data.

~~~yaml
incident_id: NET-JAVA-TLS-20261208-007
lesson: "Comparing Trust Stores, Key Stores, and SNI Between Java and Command-Line Tools"
status: investigating
time_window:
  start: "2026-12-08T10:20:00+07:00"
  end: "2026-12-08T10:25:00+07:00"
  clock_sync: "not yet cross-checked between client, proxy, gateway, and server"
impact:
  symptom: "Java application reports SSLHandshakeException / PKIX path building failed"
  workload: "billing/worker-a (hypothetical)"
  affected_requests: "not yet measured"
  business_impact: "not yet verified"
runtime:
  cluster_context: "production-example; must verify live"
  namespace: billing
  pod: worker-a
  node: "not yet verified"
  java_version: "JDK 21 (hypothetical, verify)"
  java_vendor: "not yet verified"
  java_home: "/opt/java/runtime (example)"
  http_client_library: "java.net.http.HttpClient or custom; verify"
  ssl_provider: "JSSE default/custom; not yet verified"
  custom_ssl_context: "not yet verified"
target:
  url_redacted: "https://api.partner.example.test/health"
  hostname_expected: api.partner.example.test
  destination_port: 443
  dns_a_aaaa: "203.0.113.20 / other IPs; hypothetical"
  actual_remote_ip_of_failing_attempt: "203.0.113.20; confirm in logs"
  source_ip: "not yet verified"
  proxy_or_mesh: "none/CONNECT/inspection/egress gateway; not yet verified"
tls:
  sni_sent_by_java: "no ClientHello evidence yet"
  hostname_verifier_name: "api.partner.example.test; verify"
  tls_version: "not yet verified"
  tls_cipher: "not yet verified"
  alpn: "h2/http1.1/none; not yet verified"
  server_leaf_subject: "not yet verified"
  server_leaf_san: "not yet verified"
  server_leaf_sha256: "not yet captured"
  server_leaf_not_before_after: "not yet captured"
  server_intermediate_sha256: "not yet captured"
  server_root_trust_anchor_sha256: "not yet captured"
  server_chain_complete: "UNKNOWN"
  certificate_name_validation: "UNKNOWN"
  certpath_algorithm_constraints: "not yet compared"
  revocation_policy: "not yet compared"
java_trust:
  default_jssecacerts_or_cacerts: "not yet verified"
  javax_net_ssl_trustStore: "not yet verified"
  trustStoreType: "JKS/PKCS12/PKCS11; verify"
  custom_trust_manager: "not yet verified"
  expected_trust_anchor_present: "UNKNOWN"
  trust_manager_reloaded_after_cert_rotation: "UNKNOWN"
  store_password_in_ticket: false
java_mtls:
  server_requires_client_certificate: "not yet verified"
  keyStore_path_redacted: "not yet verified"
  keyStoreType: "not yet verified"
  client_alias_selected: "keymanager debug not yet inspected"
  client_entry_type: "PrivateKeyEntry? verify"
  client_certificate_eku: "clientAuth? verify"
  client_certificate_sha256: "not yet verified"
  private_key_exported: false
  server_trusts_client_issuer: "UNKNOWN"
cli_comparison:
  command_context: "same Pod/network namespace? not yet verified"
  curl_tls_backend: "OpenSSL/Schannel/other; not yet verified"
  curl_remote_ip: "not yet verified"
  curl_sni_hostname: "not yet verified"
  curl_ca_bundle_or_cacert: "not yet verified"
  curl_proxy: "not yet verified"
  curl_hostname_verified: "UNKNOWN"
  curl_tls_and_http_result: "reported PASS; not yet reproduced"
  openssl_connect_target: "not yet verified"
  openssl_servername: "not yet verified"
  openssl_verify_hostname: "UNKNOWN"
  openssl_verify_return_error: "UNKNOWN"
  openssl_cafile: "not yet verified"
  openssl_result: "NOT_TESTED"
java_diagnostics:
  exception: "SSLHandshakeException (hypothetical)"
  nested_cause: "SunCertPathBuilderException (hypothetical)"
  observed_handshake_phase: "no debug yet"
  server_certificate_received: "UNKNOWN"
  client_certificate_request: "UNKNOWN"
  client_certificate_selected: "UNKNOWN"
  tcp_connect_completed: "not yet measured"
  tls_client_hello_sni: "not yet measured"
  tls_alert_origin: "not yet verified"
  jsse_debug_enabled: false
observed:
  - "Reported Java PKIX FAIL; need actual source logs"
hypotheses:
  - "Java custom truststore lacks CA used by server"
  - "Server omits intermediate or one LB endpoint serves stale chain"
  - "Curl and JVM traverse different proxies/TLS identities"
not_proven:
  - "Not proven that curl/Java share same IP, SNI, and proxy"
  - "Not yet established which Java TrustManager is active"
  - "Not yet compared trust-anchor fingerprints"
next_safe_steps:
  - "Collect redacted JVM java.home, client library, and SSLContext config"
  - "Compare server-sent chain at exact IP/SNI within RBAC scope"
  - "Inspect truststore/keystore entry metadata and JSSE debug on canary"
  - "Keep TLS verification enabled; test read-only HTTPS in same context"
change_control:
  owner: "Java service + PKI + partner TLS owner + SRE"
  change_approved: false
  change_scope: "none yet"
  canary_and_rollback: "design only after evidence confirms root cause"
  changes_made: "No changes to stores, SNI, proxy, CA, or TLS policy"
security:
  private_keys_or_passwords_in_ticket: false
  credentials_in_command_history: false
  raw_jsse_logs_access: "restricted"
  raw_pcap_access: "restricted"
~~~

In real usage, retain **timezone-aware timestamps, Java process/runtime ID, selected remote IP, TLS certificate fingerprints, mTLS client identity, and truststore fingerprints** to correlate across tools. Distinguish redacted log excerpts from raw debug. Never store certificate private keys, truststore/keyStore passwords, HTTP Authorization headers, full JVM props, or sensitive packet payloads in public tickets. If lacking permissions, log the blocker to the proper owner rather than borrowing credentials or escalating privileges.

## 40. Practice Exercises with Guided Answers

### Exercise A — How Do Trust Store and Key Store Differ?

**Prompt:** A Java client must validate an HTTPS server certificate and send a client certificate because the API enforces mTLS. What roles do the two stores serve?

**Answer:** The trust store supplies trust anchors so **Java trusts the server**; the key store supplies a `PrivateKeyEntry` (client private key + chain) so **Java authenticates itself to the server**. The server must separately trust the client's issuer. One store file can hold multiple entry types, yet their roles in the handshake remain distinct.

### Exercise B — Reversed Roles When Java Is a Server

**Prompt:** Java runs an HTTPS server with a TLS cert and requires client certs. What are the key store and trust store used for?

**Answer:** The key store presents the server certificate/private key; the trust store verifies client certificates per mTLS policy. Never apply the Java client model backwards.

### Exercise C — Curl 200, Java PKIX Fails

**Prompt:** From the same Pod calling HTTPS on the same FQDN, curl gets 200 while Java throws `SunCertPathBuilderException`. Is that enough to call it a JDK bug?

**Answer:** No. Verify identical remote IP, SNI, proxy, certificate chain, Java's actual truststore/SSLContext, and curl's CA backend; PKIX failure can stem from differing CA/intermediates/constraints.

### Exercise D — Is OpenSSL CONNECTED Enough?

**Prompt:** `openssl s_client -connect 203.0.113.20:443 -showcerts` shows CONNECTED. Is the certificate valid for `api.partner.example.test`?

**Answer:** No. You need `-servername api.partner.example.test`, `-verify_hostname api.partner.example.test`, `-verify_return_error`, trusted CA source, and valid leaf SAN/chain.

### Exercise E — Default JDK Trust vs. OS Trust

**Prompt:** A CA is installed in the container's OS trust store, yet Java still FAILS PKIX. Is there a contradiction?

**Answer:** No. Default JSSE `cacerts`/custom truststores can be independent of OS stores. Check runtime `java.home`, provider, container build, and `SSLContext`.

### Exercise F — JVM `trustStore` Flag Has No Effect

**Prompt:** The JVM passes `-Djavax.net.ssl.trustStore=/opt/jre/cacerts`, yet Apache HttpClient uses a custom `SSLContext` from `/run/secrets/api.p12`. Will updating JVM `cacerts` reliably fix the error?

**Answer:** No. Identify the actual `TrustManager` used by the HTTP client; a custom `SSLContext` can ignore default properties.

### Exercise G — Is SNI the Same as HTTP Host?

**Prompt:** Java connects to an IP literal and the server returns a default certificate. An operator adds HTTP `Host: api.partner.example.test`. Will that make the server pick another certificate during the TLS handshake?

**Answer:** No. HTTP `Host` is sent after TLS; proper URL hostname/SNI and matching SAN are required rather than disabling hostname verification.

### Exercise H — Pinning IP While Still Verifying Hostname

**Prompt:** You must connect to `203.0.113.21` while keeping URL/SNI/cert identity as `api.partner.example.test`. What does curl use?

**Answer:** `curl --resolve 'api.partner.example.test:443:203.0.113.21' https://api.partner.example.test/health` with default TLS verification and documented proxy mode. Because this bypasses DNS for the test, it does not prove DNS works.

### Exercise I — IP SAN vs. DNS SAN

**Prompt:** A certificate only lists SAN `DNS:api.partner.example.test`. Will Java URL `https://203.0.113.20` pass hostname verification?

**Answer:** Not by default; an IP URL requires an `IP Address:203.0.113.20` SAN if validating by IP. Use the canonical FQDN/SNI when the endpoint is designed for DNS.

### Exercise J — Server Omits Intermediate

**Prompt:** Root CA exists in Java's truststore, yet the server sends only a leaf issued by an intermediate. PKIX still FAILS. Why?

**Answer:** Java may be unable to build a path when the intermediate is omitted; AIA/caching is not guaranteed. Coordinate with the server owner to send the proper intermediate chain, comparing root fingerprints and PKIX logs.

### Exercise K — Entry Type Property

**Prompt:** `keytool -list -v` shows alias `billing-client` is `trustedCertEntry` in an mTLS keyStore. Is that sufficient for client auth?

**Answer:** No. You need a `PrivateKeyEntry` or provider/HSM-managed private key with cert chain, selected by KeyManager and trusted by the server.

### Exercise L — Multiple Aliases

**Prompt:** A PKCS12 contains two `PrivateKeyEntry` items yet the client still sends the expired cert. What should you inspect?

**Answer:** Effective alias selection/framework configuration, KeyManager debug, `CertificateRequest` acceptable CAs/signature algorithms, entry validity/clientAuth EKU, and provider/key access.

### Exercise M — Hostname Mismatch vs. PKIX

**Prompt:** Java throws `No subject alternative DNS name matching api.partner.example.test`. Should you import another root CA?

**Answer:** No if the error is SAN mismatch after chain validation. Compare URL host, SNI, leaf SAN, and server virtual host; fix the certificate/hostname to match identity.

### Exercise N — Trust Anchor Fingerprint

**Prompt:** Both the CA in the truststore and the CA published by the partner are named `Example Root`. Does that prove they are the same CA?

**Answer:** No. Compare public keys/SHA-256 fingerprints, chain/cross-signing, and trusted PKI source; matching subject names are insufficient.

### Exercise O — mTLS Succeeds Yet HTTP 403

**Prompt:** Client/server TLS authentication completes, and the partner returns HTTP 403. Is the Java truststore wrong?

**Answer:** Not automatically. Check application authorization, certificate identity role mapping, WAF/IP allowlists, and request credentials; TLS success differs from HTTP permission.

### Exercise P — Schannel vs. Java

**Prompt:** Curl uses Windows Schannel and trusts the enterprise root; OpenJDK uses its own `cacerts` and FAILS PKIX. Should curl 200 be treated as proof Java is misbehaving?

**Answer:** No. Two separate trust sources are involved; verify whether a JDK provider/`Windows-ROOT` integration exists and verify root fingerprints per organizational policy.

### Exercise Q — Does a Raw SSL Socket Check the Hostname?

**Prompt:** Java `SSLSocket.startHandshake()` succeeds yet JDK HTTPS client hostname verification FAILS. Can that happen?

**Answer:** Yes. Raw `SSLSocket` does not enable HTTPS verification by default; `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` with proper SNI/peer hostname is needed for equivalence.

### Exercise R — Java HttpClient Versions

**Prompt:** Does `try (HttpClient client = ...)` from a newer JDK reliably compile on Java 11?

**Answer:** No. Java 11 `HttpClient` does not implement the same `AutoCloseable` lifecycle API across every release; Java 11+ examples should declare `HttpClient client = ...` and manage lifecycle per JDK version.

### Exercise S — gRPC and ALPN

**Prompt:** Curl HTTP/1.1 health PASSES while Java gRPC gets `UNAVAILABLE`. Why check ALPN?

**Answer:** gRPC over HTTP/2/TLS requires `h2` alongside authority/route; a separate HTTP/1.1 health endpoint passing does not prove HTTP/2 and mTLS/gRPC methods work.

### Exercise T — Clock Skew

**Prompt:** Certificate NotBefore is 10:00 UTC, the JVM host clock is 09:58 UTC, and Java throws `CertificateNotYetValidException`. What should be fixed?

**Answer:** Verify clock sync/timezone and certificate rollout. Restore accurate time with the owner or align rotation schedule; never disable validity checks.

### Exercise U — TLS Algorithm Constraints

**Prompt:** Java reports `Algorithm constraints check failed` while another OpenSSL build verifies OK. Should you delete `jdk.certpath.disabledAlgorithms`?

**Answer:** No. Compare JDK/server algorithms/key sizes and certificate chain; reissue compliant certs/upgrade runtimes per security policy.

### Exercise V — New Secret Yet Stale `SSLContext`

**Prompt:** A Kubernetes Secret rotated, yet Java keeps presenting the old client cert. Does that prove the secret mount failed to update?

**Answer:** No. The JVM/framework may load key material once when creating `SSLContext`. Compare file fingerprint, JVM start time, KeyManager selected alias, and reload policy; perform a canary rollout with the owner if needed.

### Exercise W — TLS Handshake Timeout over VPN

**Prompt:** TCP connect PASSES, and the large TLS Certificate flight retransmits after failing over to a backup IPsec tunnel. Is a missing root CA definitely the cause?

**Answer:** No. Suspect MTU/PMTUD/MSS or network packet loss given size-threshold/capture evidence; PKIX typically throws a validation exception once the full chain arrives. Inspect packet and certpath data separately.

### Exercise X — Changing Multiple Variables and Disabling Verification

**Prompt:** An operator wants to simultaneously import several unknown CAs, disable hostname verification, force TLS 1.0, and run `curl -k` to "prove the bug." Is that reasonable?

**Answer:** No. Those steps destroy security and invalidate any comparison. Hold other variables constant, verify certificate/CA fingerprints via PKI, fix one cause with the owner, canary, and keep rollback ready.

## End-of-Session Checklist

1. Have you identified the **exact JVM process, Java vendor/version, `java.home`, container/host, and HTTP client library**?
2. Did you distinguish DNS/TCP connect errors, TLS trust/hostname/mTLS errors, and HTTP/gRPC responses?
3. Did you record **FQDN/URL hostname, actual remote IP, TCP port, IP family, proxy/mesh, and timestamp**?
4. Did you compare **SNI in ClientHello** against **the name Java's hostname verifier checks**?
5. Do you account for **HTTP Host/:authority being sent after TLS**, unable to change already-sent SNI?
6. Did you record **server leaf/intermediate chain SHA-256 fingerprints**, SAN, issuer, and validity?
7. Did you verify whether the server sent all needed **intermediate CAs** for Java to build the chain?
8. Did you check the **trust anchors of the exact Java `SSLContext`**, not just `cacerts` on a laptop?
9. Did you inspect `jssecacerts`/`cacerts`, JVM properties, and custom TrustManager/SSL bundles?
10. Did you distinguish a **trust store trusting servers** from a **key store holding private key/client certificate**?
11. For mTLS, did you check `PrivateKeyEntry`, alias, `clientAuth` EKU, `CertificateRequest`, and server trusted issuers?
12. Did you distinguish Java PKIX errors from server-side `bad_certificate`/`certificate_required` and HTTP 403?
13. Did you run OpenSSL with **SNI + hostname verification + verify_return_error** when comparing against Java?
14. Did you use Curl with FQDN URL/`--resolve` instead of IP literal + HTTP Host to compare true TLS identity?
15. Do you account for curl TLS backend/CA bundle, Windows Schannel vs. JSSE, and corporate proxy interception?
16. Did you note per-endpoint certificate differences when DNS returns multiple A/AAAA/CDN/LB IPs?
17. Did you check TLS version, cipher suites, algorithm constraints, and ALPN `h2` for gRPC?
18. Did you check clock skew, validity, revocation policy, and certificate rotation timelines when indicated?
19. Do you know whether the app **reloads trust/key stores automatically** or keeps a stale `SSLContext` after Secret rotation?
20. If JSSE debug was used, was it scoped with authorization, bounded in volume, and redacted?
21. Did you avoid publishing private keys, keystore passwords, full JVM args/properties, auth headers, or raw PCAPs?
22. Did you avoid `curl -k`, trust-all, disabling hostname verification, downgrading TLS, and disabling mTLS as workarounds?
23. Did you keep **remote IP/SNI/proxy/CA/client cert** constant when comparing Java with curl/OpenSSL?
24. Did you separate **certificate chain validation PASS** from **hostname identity PASS** and **HTTP authorization PASS**?
25. Does the report include **observed/hypothesis/not proven**, evidence sources, owners, next test, canary, and rollback?

## Key Takeaways

**Curl or OpenSSL connecting cleanly does not mean a Java application will trust the same server.** A trust store answers "which CAs/chains does Java trust?"; a key store answers "which certificate+private key does Java present in mTLS?"; SNI influences which virtual host/certificate the server picks; hostname verification decides whether that certificate belongs to the URL hostname; HTTP Host/:authority and application authorization happen above TLS. To diagnose accurately, compare **identical source/network context, exact IP and FQDN/SNI, chain SHA-256 fingerprints, Java runtime/SSLContext, CA trust, client alias, TLS version/ALPN, and timestamp**, then inspect nested exceptions/JSSE debug and server/proxy logs. Fix certificates/CA/SNI/mTLS solely through the proper owner via canary changes with rollback; never disable verification to fabricate a false test pass.
