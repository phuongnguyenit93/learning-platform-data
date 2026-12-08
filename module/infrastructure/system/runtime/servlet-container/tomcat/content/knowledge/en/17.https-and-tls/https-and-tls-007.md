# TLS Protocols, Cipher Suites, and Compatibility Policies

## 1. What Does TLS Protect in a Tomcat Application?

In a Java web application running on Apache Tomcat, HTTPS is **HTTP carried over a TLS-protected connection**. TLS enables client and server to negotiate security parameters, verify server identity via digital certificates, establish session keys, and protect data in transit.

A sound TLS configuration must answer four questions:

1. **Which protocol versions are permitted?** For example, TLS 1.2 and TLS 1.3.
2. **Which algorithm suites are permitted?** Cipher suites must be sufficiently strong and supported by both sides.
3. **How are trust and identity verified?** Certificates, private keys, CA chains, SNI, and hostname verification.
4. **Who actually terminates TLS?** Tomcat's direct HTTPS Connector or a reverse proxy/load balancer in front.

This lesson covers TLS versions, cipher suites, and **compatibility policies**: how to secure connections while still serving clients supported by your organization. The material connects directly to Tomcat Connectors, JSSE/OpenSSL, configuration, and production troubleshooting.

Do not judge security merely by seeing an `https://` URL prefix or a browser padlock icon. An HTTPS channel can still allow outdated algorithms, serve a certificate for the wrong host, lack proxy controls, or accept deprecated TLS versions.

## 2. Distinguishing HTTP, HTTPS, TLS, and TCP

Each layer has a distinct responsibility:

~~~text
HTTP application data
        |
        v
TLS record + handshake layer  <-- only present with HTTPS/TLS
        |
        v
TCP connection
        |
        v
IP / network
~~~

In standard HTTPS over TCP:

- **TCP** provides a reliable byte stream between both endpoints.
- **TLS** negotiates security, authenticates the server, and protects transmitted bytes.
- **HTTP** represents the request line/headers/body and response.

When Tomcat handles HTTPS directly, the Connector accepts TCP and runs the TLS handshake before the HTTP parser reads requests. When TLS terminates at a reverse proxy, Tomcat may receive only backend HTTP, so Tomcat Connector settings cannot describe the TLS protocol the browser actually negotiated with the proxy.

**TLS does not replace user authentication or authorization.** The server certificate lets the client authenticate the endpoint; users still must sign in and hold appropriate permissions. Mutual TLS (mTLS) can authenticate client certificates, though that is a separate authentication mechanism.

## 3. From TCP Connect to HTTP Request

A basic HTTPS connection:

~~~text
Browser / HTTP client                           Tomcat HTTPS Connector
        |                                                 |
        |----------------- TCP connect ------------------->|
        |                                                 |
        |-- ClientHello: versions, cipher suites, SNI --->|
        |                                                 |
        |<-- ServerHello: selected version & cipher ------|
        |<-- TLS handshake messages + certificate --------|
        |                                                 |
        |-- Key agreement / Finished --------------------->|
        |<----------------------- Finished ----------------|
        |                                                 |
        |==== Encrypted HTTP request =====================>|
        |<=== Encrypted HTTP response =====================|
        |                                                 |
~~~

This diagram is conceptual; **TLS 1.2 and TLS 1.3 differ in handshake messages and ordering**. Do not assume TLS 1.3 always sends certificates in plaintext: once handshake keys are established, many TLS 1.3 handshake messages are encrypted.

`ClientHello` typically carries the client's supported versions and cipher suites, plus extensions such as:

- **SNI**: the target hostname the client intends to access, letting the server choose the certificate/config.
- **ALPN**: list of application protocols, such as `h2` and `http/1.1`.
- **supported_groups/key_share**: key-exchange parameters corresponding to the TLS version.
- **signature_algorithms**: signature algorithms the client can verify.

The server selects parameters from the intersection of server policy, client capabilities, certificates, and the TLS implementation. If no compatible intersection exists, the handshake fails **before a Servlet ever sees a request**.

## 4. TLS Versions and Recommended Policies

| Version | Technical Status | Production Guidance |
|---|---|---|
| SSL 2.0 / SSL 3.0 | Legacy SSL generations, unsuitable for modern security | Never enable |
| TLS 1.0 | Deprecated, does not meet modern web security expectations | Do not support in standard configs |
| TLS 1.1 | Deprecated | Do not support in standard configs |
| TLS 1.2 | Can remain secure with strong cipher suites and proper configuration | Retain to support required clients |
| TLS 1.3 | Designed to simplify algorithm selection, cut handshake round-trips, and drop legacy mechanisms | Prefer on supported clients and servers |

TLS 1.0 and TLS 1.1 have been removed from security recommendations for most deployments. Re-enabling them for one very old client expands the server's attack surface rather than merely "turning on compatibility."

**The typical baseline policy is TLS 1.2 + TLS 1.3**, followed by checking the real support matrix of browsers, SDKs, Java clients, and integration partners. Organizations with stricter policies may mandate TLS 1.3-only on dedicated endpoints after verifying every required client supports it.

Security does not depend on version alone: TLS 1.2 with ECDHE and AEAD can be sound, whereas allowing TLS 1.2 to negotiate RSA key exchange or weak CBC/3DES ciphers may violate policy. TLS 1.3 eliminates several legacy combinations by design.

## 5. What Does a Cipher Suite Actually Contain?

A **cipher suite** defines the set of algorithms protecting a TLS session, though naming differs between TLS 1.2 and TLS 1.3.

TLS 1.2 example:

~~~text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
|   |     |         |        |
|   |     |         |        +-- session hash/PRF
|   |     |         +----------- AEAD encryption AES-128-GCM
|   |     +--------------------- server authentication/signature based on RSA
|   +--------------------------- ECDHE key exchange
+------------------------------- TLS cipher suite prefix
~~~

Key takeaways:

- **ECDHE**: ephemeral Elliptic Curve Diffie–Hellman key exchange.
- **RSA** in this TLS 1.2 name: server authentication using an RSA certificate/key, not directly encrypting session keys with RSA.
- **AES-128-GCM**: Authenticated Encryption with Associated Data (AEAD), protecting both confidentiality and integrity.
- **SHA256**: the hash/PRF component in the suite name; do not mistake it for the bulk data encryption cipher.

Another example:

~~~text
TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384
~~~

This suite pairs ECDHE with ECDSA authentication and AES-256-GCM AEAD. For a handshake to succeed, certificates, signature algorithms, and client/server capabilities must all align.

Do not pick ciphers solely by spotting "AES-256" while ignoring key exchange, encryption mode, and authentication. A suite with AES-256 built on outdated primitives is not automatically safer than a modern suite using AES-128-GCM.

## 6. TLS 1.3 Cipher Suites Differ from TLS 1.2

In TLS 1.3, cipher suite names specify only the authenticated encryption algorithm and associated hash, **without bundling key exchange or certificate authentication** like TLS 1.2 names do.

Common TLS 1.3 suite names:

~~~text
TLS_AES_128_GCM_SHA256
TLS_AES_256_GCM_SHA384
TLS_CHACHA20_POLY1305_SHA256
~~~

Key exchange and signatures are negotiated via separate TLS extensions/parameter groups. Consequently, **you cannot read `TLS_AES_128_GCM_SHA256` and tell whether the server uses an RSA or ECDSA certificate**.

Selection guidelines:

- Prefer AEAD ciphers such as AES-GCM or ChaCha20-Poly1305 when supported by both sides.
- Do not assume AES-256 is always faster or strictly necessary over AES-128; performance depends on CPUs, client hardware, and providers.
- When supporting devices without AES hardware acceleration, ChaCha20-Poly1305 can be a strong option across supported clients.
- FIPS constraints, compliance rules, cryptographic libraries, or organizational policies can shape the permitted suite set.

A config listing clean TLS 1.2 cipher names without configuring TLS 1.3 cipher suites properly can yield unexpected negotiation results. Always test live negotiation on the running endpoint and provider.

## 7. Forward Secrecy and Key Exchange

**Forward secrecy** helps protect previously recorded sessions against future compromise of the server's long-term private key, when protocol design and implementation meet the necessary conditions.

In TLS 1.2, suites using **ECDHE** normally provide forward secrecy. Suites using **static RSA key exchange** lack this property and should be excluded from modern policies.

TLS 1.3 uses modern key exchange, reducing reliance on legacy options. Still, do not interpret that as "impossible to decrypt under any circumstances": a running endpoint can still be compromised, session keys can leak, or application code/logging can expose plaintext.

Distinguish between:

- **Server certificate private key**: proves the server owns the certificate identity.
- **Session keys**: protect specific application traffic.
- **Ephemeral handshake keys**: participate in deriving session secrets via key exchange.

Evaluating cipher suites solely by bulk encryption names while ignoring key exchange gives an incomplete risk assessment.

## 8. Weak Cipher Suites and Options to Avoid

Modern HTTPS policies typically exclude:

| Group | Why Avoid |
|---|---|
| NULL encryption | Provides no payload confidentiality |
| Anonymous cipher suites | Do not authenticate the server in the standard model |
| Export-grade cipher suites | Intentionally weak by historical design |
| RC4 | Has known weaknesses and is no longer suitable |
| DES/3DES | Obsolete algorithm/block size with security and performance drawbacks |
| Static RSA key exchange | Lacks forward secrecy as noted above |
| Legacy CBC suites | Larger attack surface and trickier compatibility than modern AEAD |
| MD5/SHA-1 in legacy signature/config contexts | Violates most modern security policies |

Not every name containing `SHA` is weak: for instance, `TLS_AES_128_GCM_SHA256` is a modern TLS 1.3 suite; `SHA256` here is not equivalent to using SHA-1 or MD5 in certificate signatures.

Never set `ALL` in cipher configs assuming the server will automatically choose the safest suite. Explicitly control the permitted list alongside TLS versions and Java/OpenSSL policies.

## 9. TLS on Tomcat: JSSE and OpenSSL

Tomcat supports TLS through the connector framework and cryptographic libraries available in the environment. Two common options:

- **JSSE (Java Secure Socket Extension):** TLS APIs and implementations supplied by the Java runtime/providers; protocol, cipher, algorithm-group limits, and security policies are governed by the JDK.
- **OpenSSL-backed implementation:** Tomcat can use native/OpenSSL libraries as supported by the Tomcat version and installation.

| Aspect | JSSE / JDK | OpenSSL-Backed |
|---|---|---|
| TLS implementation source | Java provider/JDK | Native library and Tomcat integration |
| Additional policies | `java.security`, disabled algorithms, provider | OpenSSL version/config and corresponding OS policies |
| Cipher naming | Typically Java/IANA standard names | Also supports OpenSSL-style names/syntax depending on config |
| TLS 1.3 | Depends on Java runtime/provider capabilities | Depends on native OpenSSL version |
| Operations | Manage JDK and JVM flags | Manage native libraries, OpenSSL, and dependencies |

Do not assume every Tomcat Connector using `Http11NioProtocol` runs the same TLS provider. NIO defines the Connector's I/O model, while the TLS implementation can be selected and controlled independently.

In production, record at least **Tomcat version, Java vendor/version, active TLS implementation, and OpenSSL version (if used)**. Two instances with identical `server.xml` files can still negotiate differently due to differing runtimes/providers.

## 10. The Java Runtime Can Restrict Protocols and Ciphers

In a JSSE environment, available protocols and ciphers depend on:

- JDK version and security updates.
- Configured JSSE providers.
- Properties in `java.security`, such as `jdk.tls.disabledAlgorithms`.
- Certificate validation rules, such as `jdk.certpath.disabledAlgorithms`.
- FIPS settings or specialized security providers.
- Constraints or settings in `Connector`/`SSLHostConfig`.

For example, listing TLS 1.3 in `server.xml` does not prove the runtime can use TLS 1.3; the JDK/provider must support and allow it. Conversely, a newer JDK may disable weak suites even if an older Tomcat config still lists them.

Never resolve handshake failures by deleting entries from `jdk.tls.disabledAlgorithms` or downgrading global Java policy. If a required client lacks support for safe algorithms, evaluate upgrading the client or isolating a controlled compatibility endpoint.

**TLS 1.3 is available in modern JDKs**, while exact support across Java 8 update releases/vendors and native OpenSSL builds varies. Verify on the actual target runtime rather than assuming from a major version alone.

## 11. Configuring an HTTPS Connector with SSLHostConfig

Illustrative example using an operator-managed PKCS#12 keystore. In `conf/server.xml`:

~~~xml
<Service name="Catalina">
    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true"
               scheme="https"
               secure="true">

        <SSLHostConfig hostName="_default_"
                       protocols="TLSv1.2,TLSv1.3"
                       honorCipherOrder="true">

            <Certificate
                certificateKeystoreFile="conf/tomcat.p12"
                certificateKeystoreType="PKCS12"
                certificateKeystorePassword="REPLACE_WITH_SECRET"
                type="RSA" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

This is an **illustrative fragment**, not a complete `server.xml` file. `Service`/`Engine` and `Host` names must match your existing instance. Never paste a duplicate `Service` or `Engine` into a live config without checking.

Explanation:

- `SSLEnabled="true"`: enables TLS on the Connector.
- `scheme="https"` and `secure="true"`: report HTTPS request properties to Servlet APIs when the Connector terminates TLS.
- `SSLHostConfig`: holds the policy for an SSL virtual host.
- `protocols`: selects permitted TLS protocols per Tomcat branch syntax/capabilities.
- `honorCipherOrder`: controls server-side cipher ordering preference where supported by the provider.
- `Certificate`: points to the keystore containing the private key and certificate chain.

`REPLACE_WITH_SECRET` is a placeholder—**never use it as a production password**. Use secret management or secure property replacement per organizational setup, lock down file permissions, and keep credentials out of Git.

Before applying any fragment, verify attribute names are supported by your Tomcat branch and TLS implementation. Older releases used Connector-level SSL attributes rather than modern `SSLHostConfig`.

## 12. Customizing TLS 1.2 Ciphers and TLS 1.3 Cipher Suites

When explicit policies require it, separate TLS 1.2 ciphers from TLS 1.3 suites. Illustrative structure:

~~~xml
<SSLHostConfig hostName="_default_"
               protocols="TLSv1.2,TLSv1.3"
               ciphers="TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384"
               cipherSuites="TLS_AES_128_GCM_SHA256,TLS_AES_256_GCM_SHA384">

    <Certificate
        certificateKeystoreFile="conf/tomcat.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="REPLACE_WITH_SECRET"
        type="RSA" />
</SSLHostConfig>
~~~

**Compatibility warning:** this is a **conceptual example of two cipher sets**, not a fragment guaranteed to apply identically across every Tomcat branch, JSSE provider, and OpenSSL integration. The `cipherSuites` attribute, how it applies to TLS 1.3, and cipher naming syntax can vary by version/implementation. Check docs for your running Tomcat; if an attribute is unsupported, never keep a config merely because Tomcat starts without verifying negotiated results.

In this example:

- `TLS_ECDHE_RSA...` suites apply to TLS 1.2 with a matching RSA certificate.
- `TLS_AES_128_GCM_SHA256` and `TLS_AES_256_GCM_SHA384` are TLS 1.3 suite names; they do not embed `ECDHE_RSA` like TLS 1.2 names.
- If using an ECDSA certificate in practice, the TLS 1.2 set must include matching suites and compatible clients.
- Client, TLS version, certificate, and runtime must share a non-empty intersection.

Do not copy an overly narrow TLS 1.2 allowlist and then wonder why ECDSA clients or ChaCha20-preferring clients fail to connect. Test policies with the actual client population you need to serve.

## 13. How Do RSA and ECDSA Certificates Affect Ciphers?

An HTTPS server needs a certificate containing a public key and its corresponding private key. Common key algorithms are RSA and ECDSA.

In TLS 1.2, cipher suite names indicate server authentication such as `ECDHE_RSA` or `ECDHE_ECDSA`. If you deploy only an RSA certificate while policy permits only ECDSA suites, handshakes fail even though TLS 1.2 is enabled.

In TLS 1.3, cipher suite names do not name the certificate type. Nevertheless, client and server must still match on **signature algorithms** and the certificate/key type in use.

Practical considerations:

- RSA 2048-bit or higher and ECDSA with approved standard curves are common choices depending on policy.
- ECDSA can shrink certain handshake payloads, though legacy clients may lack support.
- Serving both RSA and ECDSA certificates for the same hostname is a compatibility strategy when supported by the TLS implementation.
- Certificates must be unexpired, match the hostname (SAN), carry a trusted chain, and permit server authentication.

**A strong certificate does not compensate for weak ciphers.** Likewise, picking TLS 1.3 never makes a wrong-hostname certificate valid.

## 14. SNI: Multiple Domains on the Same IP/Port

Server Name Indication (**SNI**) is an extension letting the client announce its target hostname during the handshake. Tomcat can hold multiple `SSLHostConfig` blocks for distinct hostnames.

Conceptual example:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig hostName="shop.example.com"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/shop.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="api.example.com"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/api.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Depending on configuration, the server also needs an appropriate `defaultSSLHostConfigName` for clients omitting SNI or sending unmatched hostnames. When serving multiple hostnames, verify **HTTP `Host` and TLS SNI separately**: they arrive at different times.

The certificate for `shop.example.com` is selected via SNI before the HTTP parser ever sees `Host: shop.example.com`. Never expect the HTTP `Host` header to fix an earlier certificate selection mismatch.

Very old clients or libraries may not support SNI. If support is mandatory, design a fallback policy or dedicated endpoint; never weaken certificate/hostname verification to mask errors.

## 15. ALPN, HTTP/2, and Their Relationship to TLS

Application-Layer Protocol Negotiation (**ALPN**) is a TLS extension allowing client and server to agree on the application protocol running inside TLS, such as `h2` (HTTP/2) or `http/1.1`.

TLS protocol version and HTTP version are independent:

| Combination | Example |
|---|---|
| TLS 1.3 + HTTP/1.1 | Valid |
| TLS 1.2 + HTTP/2 | Valid if protocol and cipher requirements are met |
| TLS 1.3 + HTTP/2 | Valid |
| TLS 1.2 + HTTP/1.1 | Very common |
| HTTP/3 | Uses QUIC with TLS 1.3, not HTTP/2 over a traditional TCP Connector |

On Tomcat, HTTP/2 requires configuring protocol support on the Connector; enabling TLS 1.3 alone does not turn on HTTP/2.

Conceptual example:

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate certificateKeystoreFile="conf/tomcat.p12"
                     certificateKeystoreType="PKCS12"
                     certificateKeystorePassword="REPLACE_WITH_SECRET"
                     type="RSA" />
    </SSLHostConfig>
    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Verify ALPN/TLS implementation prerequisites and HTTP/2 cipher policies for your Tomcat/Java versions. Older or HTTP/2-disallowed suites can cause rejections even after TLS setup succeeds.

If a reverse proxy terminates TLS, speaks HTTP/2 to browsers, and forwards HTTP/1.1 to Tomcat, that is a normal architecture. Browser-side ALPN belongs to the proxy, not Tomcat.

## 16. Reverse Proxy Terminating TLS: Policies at Two Hops

Common production architecture:

~~~text
Browser
  |
  | HTTPS: client <-> reverse proxy
  | TLS versions/ciphers configured on proxy
  v
Nginx / HAProxy / Apache / load balancer
  |
  | HTTP or HTTPS: proxy <-> Tomcat
  | May carry a second TLS policy
  v
Tomcat Connector
  |
  v
Servlet
~~~

When TLS terminates at a reverse proxy, public TLS policies must be configured and tested at the **proxy**, not solely on Tomcat. The backend can:

- Use HTTP over an internal network protected according to the organization's threat model.
- Use separate HTTPS/TLS to protect the proxy–Tomcat segment when transport security or untrusted networks require it.
- Use mTLS between proxy and backend when mutual authentication is required by policy.

Do not assume `request.isSecure()` automatically evaluates accurately when a proxy terminates TLS. Tomcat must be configured consistently for scheme/secure/host via mechanisms like `RemoteIpValve` or proxy-aware Connector settings, trusting forwarded headers only from trusted proxies.

If clients can connect directly to the backend bypassing the proxy, proxy cipher policies and edge protections can be bypassed. Restrict backend networks, firewalls, and internal Connector access.

## 17. Client Compatibility: Identify Who Needs to Be Served

The goal is not supporting every client on the Internet. Before changing policies, list the clients actually supported:

- Modern desktop and mobile browsers.
- Java HTTP clients across various JDKs/vendors.
- SDKs or B2B integration partners.
- IoT/embedded devices or older mobile apps.
- Monitoring agents, health checkers, and webhook clients.
- Reverse proxies/load balancers acting as TLS clients to the backend.

Example test matrix:

| Client Group | TLS 1.2 | TLS 1.3 | SNI/ALPN | How to Verify |
|---|---|---|---|---|
| Modern browsers | Usually yes | Usually yes | Usually yes | Browser network/security info |
| Java client on TLS 1.3-capable JDK | Provider-dependent | Provider-dependent | Client/API-dependent | Java TLS debug/handshake |
| Legacy Java client | May be limited | Often absent | Uncertain | Test exact JDK and truststore |
| Partner SDK | Per library version | Per version | Per implementation | Contract test before rollout |
| Legacy devices | May lack support | Usually absent | May be absent | Decide whether support continues |

Never treat a User-Agent string as cryptographic proof of TLS capabilities. Test live connections from the client's actual runtime or an equivalent environment.

A client failing a TLS handshake can result from **no shared cipher, unsupported TLS version, untrusted certificate, wrong hostname, wrong SNI, or proxy TLS policy**—not merely missing TLS 1.3.

## 18. Baseline, Compatibility, and Legacy Exception Policies

A system can define three risk-based policy tiers:

| Tier | Protocol | Cipher / Key Exchange | Usage |
|---|---|---|---|
| Baseline | TLS 1.2 and TLS 1.3 | Strong AEAD, ECDHE for TLS 1.2 | Standard production websites and APIs |
| Strict | TLS 1.3 or a very narrow approved subset | Approved suites only, matching provider | Internal/partner APIs with fully controlled clients |
| Legacy exception | Time-boxed exception when specially justified | Tightest acceptable compatibility floor | Isolated endpoint with monitoring and deprecation plan |

Legacy exceptions must be justified by concrete need—never enable TLS 1.0 across an entire `Host` just to "fix" one old device. If an exception fails organizational minimums or compliance rules, upgrade the client or retire the integration.

Mitigations for legacy clients:

1. Upgrade runtime/SDKs to versions supporting TLS 1.2/1.3 and trusted certificates.
2. If a separate compatibility endpoint is unavoidable, isolate it by hostname/port/proxy and network access.
3. Apply allowlists, rate limiting, additional authentication, and controlled logging.
4. Set an expiration date and decommissioning plan for the exception.
5. Verify policy enforcement via live connections, not just config reviews.

Never let a "temporary" exception become a permanent default.

## 19. Testing with OpenSSL s_client

`openssl s_client` tests TLS handshakes at a low level. Example against an authorized test endpoint:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -tls1_2 \
  -brief
~~~

Testing TLS 1.3:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -tls1_3 \
  -brief
~~~

Observe:

- Whether negotiated protocol is TLS 1.2 or TLS 1.3.
- Which cipher was selected.
- Whether the certificate matches the hostname, is unexpired, and has a trusted CA chain.
- Whether any verification errors or handshake alerts occur.
- Whether SNI was set to the intended hostname.

With ALPN:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -alpn h2,http/1.1 \
  -brief
~~~

Depending on OpenSSL version, `-brief` and output formatting can vary. A successful `s_client` handshake **does not always mean hostname verification ran like a browser**. When explicit hostname checks are needed, pass the hostname verification flags supported by your OpenSSL version and inspect verification results.

Never mistake output from `openssl ciphers` for the list enabled on the server. That command prints ciphers supported or matched by your local OpenSSL library; server-side policy must be verified through handshake testing or authoritative server configs/monitoring.

## 20. Checking with curl

To view TLS and HTTP responses:

~~~bash
curl -vI https://shop.example.com/health
~~~

To force testing TLS 1.2:

~~~bash
curl -vI --tlsv1.2 --tls-max 1.2 \
  https://shop.example.com/health
~~~

To force testing TLS 1.3, with a supporting `curl` and TLS backend:

~~~bash
curl -vI --tlsv1.3 --tls-max 1.3 \
  https://shop.example.com/health
~~~

`curl --tlsv1.2` in some versions specifies only the minimum TLS version, so pair it with `--tls-max 1.2` when targeting TLS 1.2 specifically. `curl` builds can use different TLS backends; check `curl -V` during troubleshooting.

Never use `-k`/`--insecure` in production checklists to turn certificate errors into green checks. It disables certificate validation and can mask MITM attacks or domain misconfigurations. Use it only intentionally in labs to isolate causes, never in official monitoring scripts.

A successful HTTP response only proves the protocol/cipher combination **used by that client** connected. It does not prove the server disabled all weak suites. To verify policy, test both permitted cases and cases that must be rejected.

## 21. Negative Tests: Verifying Rejection Policy

A policy must not only admit valid clients; it must also reject disallowed versions and ciphers.

Example testing TLS 1.1 **only against an authorized endpoint** to confirm rejection:

~~~bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -tls1_1
~~~

This command may fail immediately on the **OpenSSL client** because newer OpenSSL builds disallow TLS 1.1 via local policy. In that case, failure does not prove the server rejects TLS 1.1. Use authorized test tools capable of emitting the target `ClientHello`, or verify server/provider configs and trusted scan results.

A thorough test suite covers:

- Positive: TLS 1.2 with strong suites; TLS 1.3 with supported suites.
- Negative: banned versions or excluded legacy suites.
- Certificate: matching/mismatched hostname, missing chain, expired certificate.
- SNI: primary and secondary hostnames.
- ALPN: `http/1.1` and `h2` if HTTP/2 is enabled.
- Proxy: test both client–edge and edge–Tomcat if TLS spans two hops.
- Regression: re-run after Tomcat, JDK, OpenSSL, or certificate updates.

Never run aggressive scans or malformed payloads against servers you do not administer. In production, prefer load-controlled tools during approved test windows.

## 22. Common Handshake Errors

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `protocol_version` alert | Client/server lack a common TLS version | `protocols`, JDK/OpenSSL, proxy policy |
| `handshake_failure` | No overlapping cipher/signature/group or misconfig | TLS versions, cipher suites, certificate type |
| `no shared cipher` | No cipher supported by both sides | Allowlist, RSA/ECDSA cert, provider |
| `unknown_ca` | Invalid chain or untrusted CA | Keystore, truststore, intermediate CA |
| Hostname mismatch | Certificate SAN lacks requested hostname | SNI, SAN, target endpoint |
| Certificate expired | Expired cert or clock skew | Validity dates, NTP, renewal schedule |
| Client omits SNI | Server returns a different default certificate | Default SSL host and client support |
| HTTP/2 not selected | Incompatible ALPN or HTTP/2 `UpgradeProtocol` | TLS/provider, connector, ALPN, HTTP/2 policy |
| Tomcat runs but SSL won't handshake | Bad keystore path/password/key type/permissions | Catalina startup logs, Cert config |
| Proxy HTTPS works, backend HTTPS fails | Bad TLS policy or trust between proxy–Tomcat | Backend cert, proxy SNI, ciphers, and trust |
| After JDK upgrade only some clients fail | JDK disabled old protocols/ciphers/algorithms | Java security policy and client capabilities |
| HTTPS redirect loop or drops to HTTP | Proxy forwarded scheme/host not processed properly | Proxy trust, `RemoteIpValve`, `request.isSecure()` |

**Identify the failing layer first.** If the TLS handshake fails, the Servlet never saw an HTTP request; changing Controller code will not help. If the handshake succeeds yet HTTP returns 404 or 500, investigate mappings, the app, and the backend instead of ciphers.

## 23. Observing TLS in Production

Monitor signals from the component actually terminating TLS:

- Successful vs. failed handshake counts and trends over time.
- Negotiated TLS versions and ciphers in properly aggregated form.
- Client failure rates broken down by SDK, platform, or partner.
- Handshake latency p50/p95/p99 and cryptographic CPU usage.
- Certificate expiry, chain verification, and SNI hostname mismatches.
- Client certificate events if using mTLS.
- Changes in HTTP/1.1 vs. HTTP/2 distribution via ALPN.
- TLS errors on the proxy–backend hop in dual-TLS architectures.

Tomcat/JSSE, OpenSSL, and reverse proxies do not emit the exact same metrics by default. You may need gateway telemetry, Connector TLS logs, JMX, or external monitoring. Never keep JVM-level TLS debugging enabled full-time if it generates huge logs or risks exposing sensitive data.

With JSSE, controlled handshake logging can be enabled in test environments:

~~~text
-Djavax.net.debug=ssl:handshake
~~~

Exact debug flags and log formats vary by JVM. Never collect or share full debug logs from environments holding private keys, tokens, or user data without redacting sensitive material and enforcing access controls.

## 24. Zero-Downtime Rollout of TLS Policy Changes

Disabling legacy TLS or altering cipher suites should be treated as a breaking interface change for clients.

Recommended process:

1. **Inventory:** record endpoints, owners, required clients, TLS termination points, and Java/OpenSSL versions.
2. **Baseline:** capture live negotiated protocols/ciphers, handshake errors, latency, and exception lists.
3. **Design policy:** decide TLS 1.2/1.3, AEAD suites, certificate types, SNI, and HTTP/2.
4. **Staging:** deploy on an environment matching production Tomcat/JDK/proxy versions.
5. **Client matrix:** test browsers, Java SDKs, partners, and health checkers using real runtimes.
6. **Negative tests:** verify banned protocols/ciphers are genuinely rejected.
7. **Canary or rolling rollout:** apply per endpoint/node, watching error rates before expanding.
8. **Observe:** confirm handshake failure rates do not exceed acceptable thresholds.
9. **Rollback:** if needed, revert to the approved config and analyze incompatible clients.
10. **Retire exceptions:** set deadlines to remove legacy configs and update client support docs.

Avoid combining three major changes simultaneously (certificate renewal, TLS 1.3-only switch, proxy migration) without tests isolating each cause. Separating changes keeps rollbacks clean.

For partner clients that connect infrequently, notify proactively and allow a testing window before deprecating TLS versions. Seven days of metrics will not catch a monthly batch job.

## 25. Limits of Cipher Policy When mTLS Is Active

Mutual TLS requires the client to send a certificate and the server to validate it against a trust policy. This is **an extra authentication layer**, not just a cipher suite.

Define separately:

- Whether client certificates are required or optional.
- Which truststore holds CAs authorized to issue client certs.
- How client certificate identities map to principals/roles.
- Revocation, expiry, and rotation workflows.
- Compatibility of client cert algorithms and TLS versions.

Supporting `TLS_AES_128_GCM_SHA256` does not imply client certificates will be accepted. If mTLS terminates at a reverse proxy, Tomcat cannot see the real client certificate unless a protected, trusted identity-forwarding mechanism is in place. Never trust an arbitrary browser-sent `X-Client-Cert` header.

Likewise, setting `Secure` on cookies or HTTP-to-HTTPS redirects does not substitute for mTLS. Each mechanism solves a distinct problem.

## 26. HSTS and HTTPS Redirects Are Not the TLS Handshake

HTTP Strict Transport Security (**HSTS**) is an HTTP response header telling browsers to enforce HTTPS for a hostname according to browser rules:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

HSTS does not negotiate TLS versions or ciphers. It takes effect only after the browser receives and accepts the policy over a valid HTTPS connection; it cannot fix failed TLS handshakes or untrusted certificates.

Do not immediately enable `includeSubDomains` or `preload` on a broad domain without verifying every subdomain supports valid HTTPS and meets requirements. Those flags can cause prolonged outages on legacy subdomains.

HTTP-to-HTTPS redirects are also HTTP responses, not encryption for the initial connection. When TLS terminates at a proxy, configure redirects/HSTS at the right layer and verify `X-Forwarded-Proto`/`Forwarded` from trusted proxies to prevent redirect loops.

## 27. Lab: Building a Policy Supporting TLS 1.2 and 1.3

Suppose application `/shop` is deployed directly on Tomcat HTTPS port 8443.

### Preparation

1. Create or obtain a valid certificate for the test hostname.
2. Store the private key/chain in a PKCS#12 keystore with restricted permissions.
3. Record Java and Tomcat versions and identify the TLS implementation.
4. Enable the HTTPS Connector with `SSLHostConfig` permitting only TLS 1.2 and TLS 1.3 as supported by your version.
5. Never use sample keystore passwords from this lesson in production.
6. Start Tomcat and verify Connector logs and the protected endpoint.

### Test Connectivity

~~~bash
openssl s_client -connect localhost:8443 \
  -servername shop.example.com -tls1_2 -brief

openssl s_client -connect localhost:8443 \
  -servername shop.example.com -tls1_3 -brief

curl -vI --tlsv1.2 --tls-max 1.2 \
  https://shop.example.com:8443/shop/health

curl -vI --tlsv1.3 --tls-max 1.3 \
  https://shop.example.com:8443/shop/health
~~~

If `shop.example.com` does not resolve to localhost in the lab, configure DNS or controlled resolution (`--resolve` / hosts) to hit the right endpoint. For self-signed certificates, supply the right trust anchor to test tools rather than disabling certificate verification in formal checks.

### Record Results

| Test | Expected Result |
|---|---|
| TLS 1.2 + compatible strong cipher | Handshake succeeds |
| TLS 1.3 + valid cipher | Handshake succeeds if supported by runtime |
| TLS 1.0/1.1 | Rejected by server per policy; verify not just blocked by client |
| Correct SNI | Server selects matching certificate |
| Wrong or missing SNI | Server uses configured fallback; hostname check fails as expected |
| HTTP/1.1 | App returns proper response over TLS |
| HTTP/2 if enabled | ALPN negotiates appropriately |
| Certificate with wrong hostname | Client hostname verification rejects it |
| Reverse proxy backend | Test each TLS hop and forwarded scheme/host separately |

### Test Rollback

Save versioned copies of old and new configurations. In the lab, simulate a legacy Java client lacking TLS 1.3; confirm the TLS 1.2 policy still admits it if required. Then simulate a client lacking any intersecting safe TLS 1.2 suite: decide between upgrading the client or handling a controlled exception—**never enable legacy ciphers globally for the entire service**.

## 28. Checklist for Checking TLS Configuration on Tomcat

**Protocols and Cryptography**

- Confirmed exact TLS termination point: Tomcat or proxy.
- Only TLS 1.2/1.3 enabled on standard endpoints unless an approved exception exists.
- Modern AEAD suites used; prefer ECDHE and forward secrecy for TLS 1.2.
- Excluded NULL, anonymous, export, RC4, DES/3DES, static RSA, and weak primitives.
- Verified TLS 1.3 cipher suite behavior specifically against the active provider.
- Cross-checked Tomcat `SSLHostConfig` policy against live JDK/OpenSSL behavior.

**Certificates and Identity**

- Certificate is unexpired, SAN matches hostname, CA chain is complete.
- Keystore and private keys have least-privilege read access; secrets absent from Git.
- SNI/default SSL host configured accurately for all served hostnames.
- If mTLS is enabled, client certificate trust and revocation policies are clear.
- Certificate expiry is monitored and rotation procedures are tested.

**Compatibility and Operations**

- Tested required browsers, Java clients, partner SDKs, and monitoring agents.
- Used `openssl s_client` and `curl` to verify protocols/ciphers on live endpoints.
- Tested connections that must be rejected, not just allowed connections.
- Ensured proxy–Tomcat TLS is not overlooked in the threat model.
- Monitored handshake failures, cipher distribution, ALPN, and latency.
- Canary/rolling rollout and approved rollback configs stored safely.
- Avoided weakening global Java/OpenSSL settings to fix a single client.

## 29. Conclusion

TLS and cipher suite configuration is a **two-way** policy: the server can only negotiate options mutually supported by the client, certificate, and TLS implementation. TLS 1.2 with ECDHE and AEAD remains important for compatibility, while TLS 1.3 streamlines cryptographic selection and is the preferred target for modern clients.

On Apache Tomcat, administrators must know which Connector terminates TLS, how `SSLHostConfig` is applied, which protocols and ciphers the JSSE/OpenSSL provider permits, and whether a reverse proxy enforces its own policies. A strong policy pairs robust algorithms with real-client testing, certificate/SNI/ALPN verification, handshake monitoring, and a controlled plan for phasing out legacy support.
