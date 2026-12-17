# Using Bounded javax.net.debug to Inspect TLS Processing

A Java application connects to **https://api.corp.example.test:443** and throws **javax.net.ssl.SSLHandshakeException**. Operations opens TCP/443 firewall rules, tries ping, and then considers disabling certificate verification to make the app run. However, **TCP SYN, SYN-ACK, ACK** already completed; the real failure lies in a **certificate chain untrusted by the JVM truststore**. In another case, the stack trace records **java.net.SocketTimeoutException: Connect timed out** with no TLS ClientHello event: that indicates the flow never reached handshake, so enabling broad TLS debug neither explains the cause nor avoids information-disclosure risk.

**javax.net.debug** is the internal diagnostic mechanism of the **Java Secure Socket Extension (JSSE)**. When tightly scoped, it lets you observe **ClientHello, ServerHello, certificate selection/validation, TLS alerts, Finished**, and trust/key manager decisions. Yet it is **not a packet capture** and does not replace routing, DNS, TCP, proxy, or server logs. Depending on JDK/provider, some TLS connections in a Java app may bypass JSSE and therefore **never appear in this log**.

This lesson belongs to the **Java Applications** chapter of the **NETWORK_TROUBLESHOOTING** module: building discipline to diagnose from symptoms and blast radius down to DNS, IP, routing, TCP, TLS, HTTP/gRPC using probes, traces, and logs; the goal is **evidence-based isolation rather than guesswork configuration changes**. All hostnames (**api.corp.example.test**, **auth.corp.example.test**), IPs (**192.0.2.10**, **198.51.100.20**, **203.0.113.80**), and certificate paths shown are hypothetical. Never send live traffic or enable debug on workloads outside authorized scope.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain **JSSE, SSLContext, SSLEngine/SSLSocket, TrustManager, KeyManager**, and where TLS debug is emitted.
2. Enable **-Djavax.net.debug=ssl:handshake** on **one JVM, one pod/replica, and one test window** rather than turning on `all` system-wide.
3. Know supplementary options as needed; recognize the risks of **all, data, plaintext, packet, record**.
4. Read the correlation **ClientHello -> ServerHello -> certificate -> Finished/alert** in TLS 1.2/1.3, accounting for session resumption caveats.
5. Distinguish **PKIX path building failed**, hostname/SNI mismatch, mTLS client-certificate failures, protocol/cipher incompatibility, and TCP/connect timeouts.
6. Recognize limitations involving **JDK/version/provider**, Envoy sidecars, Netty native OpenSSL, HTTP proxies, and cloud TLS termination.
7. Collect **timestamps, peer IP/port, JDK/runtime, client/server logs, and TCP evidence** without leaking sensitive information.
8. Write a conclusion and safe remediation plan, including turning debug off and verifying post-change behavior.

## 2. Determine Which Layer Failed Before Turning On JSSE Debug

~~~mermaid
flowchart LR
    A["Java application"] --> B["DNS: hostname -> A/AAAA"]
    B --> C["Route / proxy / NAT / firewall"]
    C --> D["TCP connect to actual peer"]
    D --> E["TLS handshake via JSSE or other provider"]
    E --> F["HTTP/2, HTTP, gRPC, or app protocol"]
    F --> G["Response / app logic"]
~~~

These milestones represent a **logical flow**, not a guarantee every app uses a single plain socket: HTTP proxies may use **CONNECT**, service meshes may terminate/reoriginate TLS, DNS may run at a proxy, HTTP/2 uses connection pooling, and one request may cross multiple backends.

| First Signal | Layer to Start With | Why Not Enable Broad TLS Debug Immediately |
| --- | --- | --- |
| **UnknownHostException** | DNS/resolver or proxy-name resolution | No peer address yet to handshake |
| **ConnectException: Connection refused** | TCP/listener/active reject | May never have sent ClientHello |
| **SocketTimeoutException: Connect timed out** | TCP forward/return path/firewall/proxy | Connect timeout is not TLS negotiation |
| **SSLHandshakeException** | TLS negotiation/trust/identity | Good reason to enable JSSE handshake if using JSSE |
| **SSLPeerUnverifiedException** | Peer verification/hostname/session state | Must read full stack and endpoint validation |
| **SocketTimeoutException: Read timed out** | Possibly TCP/TLS handshake or app read | Identify stage via timestamps/traces |
| **HTTP 401/403/404/503** after TLS | HTTP/proxy/app/auth | TLS may already have succeeded |
| **grpc-status non-zero** | gRPC/proxy/app | HTTP/2 TCP/TLS success does not guarantee RPC success |

**A single exception type is insufficient to establish root cause.** For instance, a read timeout can occur waiting for **ServerHello** or waiting for an HTTP response after TLS. Aim to pinpoint the **last observed event** and the **missing next event**.

## 3. What Can JSSE Observe and What Can It Not?

| Component | JSSE Debug Can Provide | Needs Another Source |
| --- | --- | --- |
| JVM TLS implementation | Protocol/cipher, handshake messages, alerts | JDK runtime/provider inventory |
| Trust validation | CA chain, trust manager decision/error | Truststore provenance, CA/security policy |
| Client identity | Key manager and certificate selection in mTLS | Server authz/PKI logs |
| SNI | Name sent in ClientHello if used | Application URL, proxy route/backend |
| ALPN | Protocol offers/selection if provider logs | HTTP/2/nghttp2/gRPC client/server logs |
| DNS and IP | Hostname may appear in TLS context | `getent`/`Resolve-DnsName`, Java resolver, `netstat` |
| TCP SYN/ACK/retransmissions | **Not a function of javax.net.debug** | `tcpdump`/Wireshark, OS TCP counters, cloud flow logs |
| Firewall/NAT/routing | Does not provide end-to-end routing decisions | `ip route`/`route print`/NetworkPolicy/firewall |
| HTTP request/response | Does not show HTTP payload/route by default | Bounded HTTP client wire logs, access logs/tracing |
| TLS in Envoy/sidecar/native provider | **May not appear in JSSE** | Proxy/native TLS logs, mesh metrics |

**Absence of ClientHello in JSSE logs does not mean the client never attempted TLS.** It might be using native OpenSSL/Conscrypt, a different JVM, proxy termination, connection reuse, unenabled logging, the wrong process, or failing before reaching handshake.

## 4. TLS 1.2/1.3: Steps Seen from the JVM

~~~mermaid
sequenceDiagram
    participant C as Java TLS client
    participant S as TLS server / proxy
    C->>S: ClientHello (SNI, versions, suites, ALPN)
    S-->>C: ServerHello (selected version/suite)
    Note over C,S: TLS 1.3: subsequent handshake messages encrypted on the wire
    S-->>C: EncryptedExtensions, Certificate, CertificateVerify, Finished
    C->>C: Trust/hostname checks per API and policy
    C->>S: Finished (and client cert if mTLS requested)
    Note over C,S: Completes before normal app data exchange
    C->>S: HTTP / gRPC request
    S-->>C: HTTP / gRPC response
~~~

This diagram shows a **simplified TLS 1.3 full handshake**; TLS 1.2 uses different message types/ordering, and TLS 1.3 supports optional **CertificateRequest**, post-handshake messages, resumption/PSK, and HelloRetryRequest. JSSE can log messages processed **inside the JVM** even when wire packet captures see only encrypted bytes. Never apply this diagram as a rigid checklist across all protocol versions.

### Three Critical Boundaries

- **TCP established** only proves a transport path for one connection; it does not prove TLS server authentication succeeded.
- **TLS Finished succeeding** only proves TLS negotiation within context, not HTTP Host/path, authorization, or backend execution.
- **HTTP success status** at the client may come from a proxy/cache; confirming which backend served it requires correlating request IDs with server logs.

## 5. Which Parts Make Up JSSE?

**SSLContext** manages TLS configuration for sockets/engines. **SSLSocket** and **SSLEngine** execute handshakes and TLS records across JSSE APIs; **HttpsURLConnection**, **java.net.http.HttpClient**, many JDBC/TLS connectors, and frameworks may traverse these APIs or use another layer/provider.

| Object | Role | Failure Symptoms |
| --- | --- | --- |
| **TrustManager** | Decides whether peer certificate chain is trusted | PKIX failure, untrusted CA, constraints |
| **KeyManager** | Selects local private key/certificate to present | No suitable client cert, wrong alias |
| **Truststore** | Store of CAs/anchors for trust validation | Missing CA/chain, wrong keystore/provider |
| **Keystore** | Store of local identity/private key/cert per app | Missing alias, wrong key password, expired cert |
| **SSLParameters** | Protocols, cipher suites, SNI, endpoint identification, ALPN | Unexpected settings selected |
| **Security providers** | Implementation and algorithm policy | Behavior/log formatting varies by provider/JDK |

**Truststore != keystore.** On a typical HTTPS client connection, the client **verifies the server certificate using the truststore**. Under **mTLS**, the client must also hold an identity in the keystore/key manager to **present a certificate to the server**, and the server must trust the client CA/identity. Never attempt to satisfy a client certificate requirement by randomly importing the server cert into the client keystore.

## 6. Enable Debug at the Lowest Necessary Scope First

For JSSE-based Java apps, common startup flag:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
~~~

**-D must precede -jar** to apply as a JVM system property. Placing it after the JAR filename passes it as an application argument instead of enabling JSSE debug. Exact option syntax and logged fields depend on JDK/provider; **ssl:handshake** is a common starting point focused on the handshake.

### Collection Levels by Question

| Question | Suggested Scope | Notes |
| --- | --- | --- |
| Handshake start, completion, which alert? | **ssl:handshake** | Use first in lab/limited replica |
| Which CA chain does JVM trust, why was peer rejected? | **ssl:handshake:trustmanager** on supporting JDKs | Can raise log volume and expose trust metadata |
| Which client identity did JVM pick for mTLS? | **ssl:handshake:keymanager** if provider supports | Alias/certificate metadata may be sensitive |
| Does TLS session/resumption alter behavior? | JDK-compatible **session** options | Targets session diagnosis; keep off by default |
| Need record-level troubleshooting? | Only with specific justification | **record/data/packet/plaintext** carry major risk |
| Entire TLS engine? | **all** | **Avoid in production** without special approval |

Keyword names vary by JDK, provider, and JVM option parser. **Never assert that every flag works identically across every release**; if the JVM does not emit expected output, consult JSSE docs for the **exact runtime**. Some implementations accept comma- or colon-separated lists; before applying, verify effective JVM flags and sample output.

## 7. Why Not Default to `javax.net.debug=all`?

**all** emits many debug categories: TLS handshake, records, trust/key managers, sessions, certificate chains, internal structures, and connection metadata. Levels like **data/plaintext/packet** can put **sensitive payloads** or decrypted material into logs depending on provider/version.

Even **ssl:handshake** alone can contain **internal hostnames, SNI, subjects/SANs, cert chains, key aliases, truststore paths, algorithm policy, session metadata, public certificate details**, and message/cipher internals. **Never claim handshake-level logs are guaranteed safe or free of sensitive data.** Classify output as **security-sensitive logs** until inspected and redacted.

Impact of cluster-wide activation:

1. Spikes in **log volume** and ingest/retention costs.
2. Higher **CPU/I/O**, potentially altering p99 latency and the symptom under investigation.
3. Customer data, organizational topology, cert chains, or credential-adjacent metadata exposed in widely accessible log pipelines.
4. Logs from thousands of concurrent connections interleaved, making request correlation difficult.
5. Accidental capture during **TLS certificate rotation**, exposing broader identity metadata than necessary.
6. Most **DNS/TCP/HTTP** faults gain no clarity from massive TLS dumps.

Principle: **one JVM -> one short window -> one target and one controlled request -> protected logs -> turn off debug**. Never pursue "green builds at any cost" by disabling hostname verification, trust validation, or cipher policies.

## 8. Preflight: What Must You Know Before Enabling It?

Record these baseline parameters:

| Item | Question |
| --- | --- |
| Process and runtime | Exact PID/Pod/JVM opening the TLS connection? Java 8/11/17/21+, vendor/build? |
| TLS provider | JSSE/SunJSSE, Conscrypt, Netty OpenSSL, native client, sidecar? |
| Role | Is the JVM the **client** or **server** of the failing TLS connection? |
| Peer | FQDN, actual A/AAAA IP, port, SNI/ALPN, proxy/gateway? |
| Timing | Request ID, UTC time window, duration and frequency of failures? |
| Impact | Single host/replica/version or all instances; one TLS endpoint or all? |
| TLS policy | mTLS? Truststore/keystore? JDK disabled algorithms? Allowed protocols? |
| Authorization | Approval for restart/canary? Who can read/store/delete logs? |
| Data minimization | Can you reproduce via a synthetic request without tokens/customer data? |

Before touching debug, inspect the exact exception chain and verify **whether ClientHello was ever sent** using available evidence. If evidence shows **connect refused**, prioritize sockets/firewalls; if **PKIX path building failed**, JSSE trustmanager/handshake logs add high value.

## 9. Deployment Scope on Desktop, Service, and Containers

**Local/test**:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar diagnostic-app.jar
~~~

**Service JVM**: place the JVM property in the **exact target service's** startup config with the deployment owner. Environment variable **JAVA_TOOL_OPTIONS** is read by JVM launchers in many setups and affects all Java processes in scope; **never set it node-wide/base-image-wide** when investigating one JVM. **JDK_JAVA_OPTIONS** has launcher/JDK-version-specific semantics; never assume uniform support.

**Kubernetes**: pick **one canary replica** receiving isolated test traffic; update startup flags through the approved deploy/rollout flow. Changing Deployment environment variables **mutates cluster state**, restarting Pods and affecting availability. Never enable flags fleet-wide to capture one handshake.

**Already-running process**: do not assume `System.setProperty` or runtime attach causes JSSE to start logging as intended; initialization/caches/providers read properties at different stages. The reliable path is usually **launching the target JVM with verified flags** inside an approved maintenance/canary window. JFR/`TLSHandshake` events may be consulted if supported and permitted, though JFR **is not equivalent to full JSSE handshake debug**.

## 10. JDK 8 vs. Newer JDKs: Do Not Hardcode Fixed Log Strings

JSSE output is not a stable API across versions. Java 8 logs look roughly like **ClientHello, TLSv1.2, Cipher Suites...**, while newer JDKs typically emit prefixed structured records such as:

~~~text
javax.net.ssl|DEBUG|...|...|...|Produced ClientHello handshake message
javax.net.ssl|DEBUG|...|...|...|Consuming ServerHello handshake message
javax.net.ssl|ERROR|...|...|...|Fatal (CERTIFICATE_UNKNOWN): ...
~~~

These are **structural examples**, not verbatim live captures. Fields vary across thread, timestamp, source class, log level, and handshake type. **Do not write parsers matching a single fixed English phrase** and claim no error occurred when matches return empty.

In TLS 1.3, do not expect **ServerKeyExchange** like TLS 1.2; structures such as **EncryptedExtensions** or **CertificateVerify** behave differently. Under resumption/PSK, the server certificate may be omitted; the absence of a Certificate message **does not prove server spoofing**. Always inspect negotiated protocol and resumption state.

## 11. Time-Bounding Logs and Targeting One Test Connection

Production-safe workflow:

1. Select **one JVM/replica** able to handle an **authorized synthetic test request** containing no real customer data.
2. Record **UTC timestamp**, JDK build, workload identity, destination hostname/port, and expected TLS policy.
3. Enable **ssl:handshake**, not **all/data/plaintext**.
4. Send **one or a few small requests** to the target endpoint, logging an app-level request ID each time.
5. Collect logs within an **approved short window**; cap log volume/retention and viewer access.
6. Correlate **exception + last event + peer identity + server/proxy logs**.
7. Turn off the debug flag by **restoring startup configuration**; if a restart is required, execute a controlled rollout.
8. Verify **after disabling**: functionality, error rate, CPU/I/O, and log volume back to normal.

**Never place tokens, passwords, private keys, truststore passwords, or live credentials onto command lines just to reproduce an issue.** JVM flags appear in process lists, container specs, deployment manifests, and diagnostic dumps. Use proper secrets management; never paste secrets into logs/issues.

## 12. Protecting Logs and Safe Redaction Order

Data requiring protection:

| Potential Exposure | Why Protect It |
| --- | --- |
| Hostname/SNI and private DNS names | Reveals topology, services, tenants, or environments |
| X.509 subject, SAN, serial, issuer | Ties together workload identities and PKI hierarchy |
| Certificate chains and aliases | Metadata on CA trust and key/cert rotation |
| Truststore/keystore paths | Points to sensitive config locations |
| Session IDs, fingerprints, negotiated algorithms | Telemetry enabling session correlation or security profiling |
| Record/data-level detailed logs | May carry **sensitive payloads or key-adjacent material** depending on implementation |
| Exception text/custom interceptors | Can contain URLs, headers, or business identifiers |

Separate **access-restricted raw logs** from **redacted excerpts for sharing**. Redaction should preserve event ordering, timestamps, protocol/cipher, **consistently pseudonymized hostnames**, error classes, and certificate chain positions. Never post raw SSL debug to open chat channels or broad tickets bypassing security policy.

If transferring logs across teams for review, document **handling level, storage region, retention expiry, and verification that no secrets remain**. Purge logs via system retention workflows; never record private keys intending to delete them later.

## 13. Measuring DNS and TCP Connect Before TLS: Which Hop Is Tested?

OS networking utilities inspect layers **outside** JSSE:

~~~bash
# On Linux, if tools exist and are authorized:
getent ahosts api.corp.example.test
ip route get 198.51.100.20
ss -tn
~~~

~~~powershell
# On Windows PowerShell:
Resolve-DnsName api.corp.example.test
Test-NetConnection api.corp.example.test -Port 443 -InformationLevel Detailed
~~~

**getent/Resolve-DnsName** may use a different resolver than Java depending on DNS caching, proxies, JVM name services, or container namespaces. **Route lookups to an IP** must use the **actual A/AAAA** selected by the process. **TCP pass** never guarantees JSSE handshake pass. **ICMP ping fail** does not prove HTTPS fails because ICMP is frequently filtered.

With an HTTP proxy, Java may open TCP to **proxy host:port** and issue **CONNECT api.corp.example.test:443**; client-side packet captures to the origin IP may **not exist**. Always verify proxy config and actual socket tuples before concluding.

## 14. Minimal Java Request Example Without Disabling TLS Verification

Java 11+ standard-library example issuing a small GET with connect timeout and per-request timeout. This is **teaching code**; run only against authorized lab endpoints and never to mutate systems:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class TlsProbe {
    public static void main(String[] args) throws Exception {
        URI endpoint = URI.create(
            "https://api.corp.example.test/health");

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

Do not customize **TrustManager** to **accept all**, do not disable hostname verification, and do not add **-Dcom.sun.net.ssl.checkRevocation=false** as a patch. A **200** on `/health` does not prove business endpoints or other backends work. In Java 11+, `HttpClient` uses connection pooling and HTTP/2; repeated calls can reuse an open connection if sharing one client; creating a fresh client aids observation, though resumption/session caches can still influence behavior.

### Illustrative Run Commands

~~~bash
javac TlsProbe.java
java -Djavax.net.debug=ssl:handshake TlsProbe
~~~

**Never compile/run probes outside authorized environments**, nor swap a production flow for a synthetic client with differing truststores/proxies/TLS policies and compare mechanically. A probe helps only when you track every differing variable.

## 15. Reading ClientHello: Checking What the Client Actually Offered

In JSSE handshake logs, find **Produced ClientHello handshake message** (or JDK equivalent) and record:

| Field | What to Observe | Failure It Can Explain |
| --- | --- | --- |
| **supported_versions** | TLS 1.2/TLS 1.3 or tighter bounds | Server does not support client-offered versions |
| **cipher_suites** | Algorithms proposed by client | No common cipher / policy disabled |
| **server_name (SNI)** | Intended virtual-host FQDN | Wrong backend cert / default virtual host |
| **application_layer_protocol_negotiation** | `h2`/`http/1.1` if used | HTTP/2/gRPC negotiation mismatch |
| **signature_algorithms** | Supported signing schemes | Server/certificate algorithm incompatibility |
| **supported_groups/key_share** | Elliptic curves/key exchange groups | Negotiation failure / HelloRetryRequest |

**ClientHello appearing in logs does not prove the packet reached the server.** To verify the network path, correlate timestamps with TCP connections and captures/flow logs on both sides. The log may print **Produced** before the socket write finishes, or the socket may fail immediately afterward.

If SNI is absent, do not assume a bug automatically: the client may be using an IP literal, disabling SNI via config, provider behavior, or hitting an endpoint not needing SNI; however, in **multi-tenant HTTPS**, missing/wrong SNI is a prime hypothesis to check.

## 16. Reading ServerHello: What Did the Server Select?

If JSSE logs **Consuming ServerHello**, compare server-chosen protocol/cipher/key_share against expectations:

~~~text
ClientHello: offer TLS 1.2, TLS 1.3; ALPN h2, http/1.1
ServerHello: TLS 1.3; cipher TLS_AES_128_GCM_SHA256
Next: certificate and Finished messages (varies by handshake)
~~~

This is an **illustrative scenario**, not live server output. If ServerHello is missing:

- TCP may have closed before the server responded.
- The server or a middlebox may have sent a TLS alert upon reading ClientHello.
- Traffic may have hit a **plaintext HTTP port**, an **incomplete proxy CONNECT**, or the wrong backend.
- Packet loss, MTU problems, or read timeout may have intervened.
- You may be reading **the wrong JVM/process/time window**, or logs may be truncated.

**Absence of ServerHello** alone cannot prove "the server rejected the TLS version." You need alerts/responses/captures/server logs to separate the hypotheses.

## 17. Reading Certificates and Certificate Chains Properly

When the server sends certificates in a full handshake, check:

1. **Leaf certificate**: Subject/SAN (DNS/IP), `notBefore`/`notAfter`, KeyUsage/ExtendedKeyUsage if relevant.
2. **Intermediate CA certificates**: issuer/subject linkage and signature path.
3. **Trusted root/anchor**: accepted by the JVM truststore/provider or not.
4. **Algorithm constraints**: key size, signature algorithm, protocol, and security property restrictions.
5. **Hostname endpoint identification**: did the client API enable verification and check the expected hostname?
6. **Certificate revocation**: are CRL/OCSP checks enabled; fetch failures create distinct symptoms.

**A server certificate appearing in logs does not mean Java accepted it.** Always read the trust validation outcome/exception. Conversely, TLS 1.3 resumption may skip sending Certificate again; verify session state before declaring the chain missing.

**A certificate chain succeeding on laptop OpenSSL** does not guarantee matching JVM truststore/proxy/SNI paths or the real target endpoint of the Java app. Compare exact peers and exact Java runtimes.

## 18. PKIX Path Building Failed: Identifying and Isolating

Common stack trace pattern:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

**Direct mechanism:** the JVM failed to construct a trusted certificate path under the active context's trust anchors and constraints. Possibilities to verify:

- The server sent a chain **missing an intermediate certificate**.
- The server uses a **private/internal CA** absent from the JVM truststore.
- The app loaded a **custom truststore different** from JVM defaults.
- The server or proxy **returned a different certificate due to SNI/hostname/backend**.
- The chain failed validity or algorithm constraints (often producing more specific exceptions).
- Truststore path/type/provider or file permissions caused unexpected config behavior.

**Never randomly import leaf certificates into JVM `cacerts`** to bypass PKI design: it masks chain defects and introduces uncontrolled trust exceptions. Identify CA ownership, trust anchor policy, and distribution channels; proper fixes are usually **having the server serve complete intermediates** or **distributing the valid internal CA under change control**.

## 19. JVM Truststore Does Not Always Match OS Certificate Store

Distinguish these paths:

| Case | Consequence |
| --- | --- |
| Default JSSE trust settings | JDK/provider picks trust anchors per runtime config |
| **javax.net.ssl.trustStore** set | Uses custom truststore instead of default source |
| **javax.net.ssl.trustStoreType** set | JKS/PKCS12/PKCS11 or provider-specific type |
| Java custom SSLContext | Uses TrustManager/truststore independent of system properties |
| HTTP client custom SSL parameters | Hostname/protocol/cert policies may differ |
| Container image bundling | JDK `cacerts` differs from host OS/desktop |
| Native OpenSSL provider | Usually uses separate trust configuration/logging from JSSE |

Depending on runtime, JSSE searches **jssecacerts/cacerts** or the explicitly configured store; exact paths and order depend on JDK/vendor. **Never conclude Java trusts the OS root CA store just because a desktop browser opens the HTTPS URL.**

When using **keytool** to read an authorized truststore:

~~~bash
keytool -list -keystore /path/to/approved-truststore.p12 -storetype PKCS12
~~~

Replace the placeholder path with an owner-approved file; **never put passwords on the command line via `-storepass`**, as they expose via process history/logs. If keytool prompts for a password, use an approved secure channel and gather only needed metadata. **Never export private keys**, and never attach whole keystores/secrets to tickets.

## 20. Hostname Mismatch: Trusted Chains Can Still Fail

A server holds a valid certificate from a trusted CA whose SAN lists only **api.prod.example.test**, while the app calls **auth.corp.example.test**.

~~~text
Requested HTTPS hostname: auth.corp.example.test
TLS SNI (if sent):       auth.corp.example.test
Peer certificate SAN:    DNS:api.prod.example.test
Trust chain:             valid under CA
Hostname verification:   FAILED
~~~

Failures appear as **No subject alternative DNS name matching**, **No name matching ... found**, **SSLHandshakeException**, or similar per API/provider. **Valid trust chain != valid server hostname.**

Keep clear distinctions:

- **SNI** goes in ClientHello to help the server choose virtual host/cert.
- **Hostname verification** is the client's decision on whether the cert matches the **hostname it intended to reach**.
- **DNS** resolves hostname -> IP; valid DNS records do not prove SAN matching.
- **HTTP Host/:authority** governs **post-TLS** virtual-host routing; it never alters SNI.

If a test switches to **https://10.40.12.20** instead of the hostname URL, the certificate may **lack an IP SAN**, properly failing verification; never disable hostname verification to "test by IP." Use a tool preserving URL hostname/SNI while overriding target IP if testing backends, while verifying proxy paths.

## 21. SNI: Right IP Yet Server Returns the Wrong Certificate

Many sites/backends share **one IP:443** and select virtual hosts via **Server Name Indication (SNI)**:

~~~text
Client request: https://billing.corp.example.test
DNS answer: 198.51.100.20
TLS ClientHello SNI: billing.corp.example.test
Ingress/LB: selects TLS certificate + route for billing
~~~

If the client **omits SNI** or sends **auth.corp.example.test**, ingress may return a **default certificate** or route to another backend. JSSE handshake debug reveals the **server_name extension** if logged, yet you must correlate with **load balancer/TLS termination logs** to know what the server received/chose.

SNI can differ from **HTTP Host** due to custom app/framework/proxy overrides. With HTTP/2, inspect **:authority** as well. **Right SNI with wrong certificate** can come from ingress config, certificate binding, SNI defaults, stale upstreams, another LB target, or cert rotation rather than broken DNS.

**Do not publish real internal hostnames in unauthorized reports**; ClientHello/PCAP captures may expose SNI depending on TLS version/features/connection design.

## 22. Valid Certificate Chain Yet Expired Certificate

Distinct from missing CAs, a certificate can have a trusted issuer yet have **notAfter in the past**, or **notBefore** in the future relative to the client's clock.

| Check | Evidence |
| --- | --- |
| Leaf and intermediate NotBefore/NotAfter | JSSE certificate metadata or keytool/openssl on authorized endpoint |
| System/JVM host clock | OS time/NTP status, UTC and timezone |
| Certificate per backend/LB | SNI/target selection, actual IP, certificate serial |
| Recent rotations | Deployment/secret manager/ingress reload timeline |
| Truststore and CA | Anchor/path validity, do not confuse with hostname |

**CertificateExpiredException** or **CertificateNotYetValidException** may appear in the exception chain depending on provider wrapping. **Never adjust host clocks to "fit the cert"** or enable `ignoreValidity`. Fix NTP sync or certificate lifecycle per root cause and PKI policy.

## 23. TLS Protocol Version: Client and Server Must Intersect

Suppose the client allows only **TLS 1.3** while the server or middlebox supports only **TLS 1.2**:

~~~text
Client offered: TLSv1.3
Server supports: TLSv1.2 only
Handshake: cannot negotiate common protocol
~~~

Yet **protocol_version** or **handshake_failure** in logs does not prove version mismatch by itself: cipher/signature/group constraints, SNI routing, and mTLS policies also exist. Compare ClientHello **supported_versions** with server TLS config and matching server logs.

Modern JDK releases **disable legacy protocols/algorithms by default** under security policy. **Never re-enable TLSv1.0/TLSv1.1 or weak ciphers** reflexively for production incidents. Upgrade servers/proxies/JDKs and maintain compliant security config; temporary exceptions require Security owner sign-off.

## 24. Cipher Suite Mismatch: Read Beyond Just the TLS Version Name

In TLS 1.2, cipher suite names specify **key exchange, authentication, encryption, and hash**; selection also depends on signature algorithms, certificate key types, enabled algorithms, and JDK restrictions. In TLS 1.3, cipher names like **TLS_AES_128_GCM_SHA256** **do not encode authentication/key exchange** the way TLS 1.2 naming does; extensions like **supported_groups, key_share, and signature_algorithms** become decisive.

Hypothetical example:

~~~text
Client TLS 1.2 suites: only ECDHE_RSA_AES_128_GCM_SHA256
Server certificate: ECDSA with no RSA-compatible auth path
Result: no compatible selection found under policy/stack
~~~

**Never add weak suites or weaken `java.security` `disabledAlgorithms`** just to get a handshake through. Check effective protocols/cipher suites on both client and server, signature/group compatibility, certificate key types, and JDK/provider restrictions.

**"No shared cipher"** is a hypothesis needing confirmation from both sides; a generic **handshake_failure** alert does not pinpoint which exact algorithm failed.

## 25. mTLS: Did the Server Request a Client Certificate?

In **mutual TLS**, the server can emit **CertificateRequest** (timing/mechanism varies by TLS version). JSSE uses **KeyManager** to select an eligible client certificate and prove possession of its private key.

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant S as mTLS server
    C->>S: ClientHello
    S-->>C: ServerHello, Certificate, CertificateRequest
    C->>C: Trust server, select client cert/key
    C->>S: Client Certificate + proof, Finished
    S->>S: Verify client cert/identity/authorization
    S-->>C: Finished or fatal alert per result
~~~

General model, not a universal ordering for all TLS 1.2/1.3 flows; `CertificateRequest` is absent when the server does not ask for client auth, and session resumption changes logged messages relative to full handshakes.

If **the server alerts `unknown_ca`** against the client certificate, that does not mean **the Java client distrusts the server's CA**. It often means **the server distrusts the client CA**, the client cert chain is incomplete, or policy rejected it. Check **which side emitted the alert** and inspect the trust/key stores on the corresponding side.

## 26. KeyManager Picks the Wrong Alias or Lacks a Client Certificate

An app's keystore holds two aliases:

~~~text
Alias backend-a: client cert issued for payments-service
Alias backend-b: client cert issued for reporting-service
Server: CertificateRequest with CA authorities / signature constraints
Java KeyManager: chooses which alias? finds no matching alias?
~~~

If the JVM cannot pick a valid certificate, the client may send an **empty Certificate** or fail to present suitable credentials per protocol/provider; the server then alerts or drops the connection.

Check:

1. Actual **javax.net.ssl.keyStore / keyStoreType** or custom `SSLContext`/key manager in use.
2. Does the alias contain the **private key**, or only a public certificate?
3. Does the certificate hold **Client Authentication EKU**, valid key usage, and valid dates?
4. Do issuer CA and signature algorithms satisfy `CertificateRequest` requirements?
5. Does the server enforce specific **mTLS identity/subject/SAN/SPIFFE** policies?
6. Did keystore rotation, default aliases, or container-mounted Secrets change shortly before the incident?

Never export keystores/private keys for "quick debugging." With authorization, **keytool -list** reads metadata; for alias selection issues, use tightly scoped JSSE **keymanager** logs and coordinate with the PKI owner.

## 27. TrustManager Failures vs. KeyManager Failures Appear on Different Sides

| Scenario | Which JVM to Inspect | Primary Signal |
| --- | --- | --- |
| Java client distrusts server cert | **Client JVM** | PKIX/trustmanager rejects server chain |
| Java client fails server hostname check | **Client JVM/API layer** | SAN/endpoint identification mismatch |
| Server requests client cert yet Java client has none | Client JVM + **server logs** | `CertificateRequest`, alias selection, no cert |
| Java server distrusts client cert | **Server JVM** if using JSSE | PKIX/`unknown_ca` verifying client |
| Server mTLS authz denies valid cert | Server/gateway authorization logs | TLS completes yet request gets 403 |

Note: **the TLS client and HTTP client are not always the same process**. In a service mesh, Java may speak plaintext or app-TLS to a local sidecar, which then initiates mTLS upstream. If Envoy handles mTLS, enabling JSSE debug on the Java backend **will not capture Envoy->Envoy handshakes**.

## 28. TLS Alerts: Who Sent Them and When?

Strings you might encounter:

~~~text
Produced fatal alert: certificate_unknown
Received fatal alert: handshake_failure
Fatal (CERTIFICATE_UNKNOWN): PKIX path building failed
~~~

These are **conceptual samples**; exact syntax varies by JDK. Always separate:

- **Produced**: the JVM generated/sent the alert from its own state.
- **Received**: the JVM received the alert from a peer/proxy; **the peer's specific reason** may not appear in client logs.
- **Local fatal exception**: the JVM throws/closes the handshake; whether an alert goes onto the wire depends on connection state.
- **Alert name** is solely a protocol code, **not necessarily a full root-cause explanation**.

For example, **Received fatal alert: bad_certificate** can indicate the server rejected the client cert due to trust/expiry/identity/policy; the client cannot know the server's exact trust manager failure without server logs.

**Never conclude "the client's CA is broken" solely from `unknown_ca`** before confirming who emitted the alert and which chain was evaluated.

## 29. TLS 1.3 Session Resumption: Missing Certificate Messages Are Normal

An HTTP client with keep-alive/TLS session caching can:

- **Reuse an open TCP/TLS connection**: subsequent requests produce no new ClientHello.
- Open a new TCP connection using **TLS session resumption/PSK**: shorter handshake, potentially omitting full server certificates.
- Receive **NewSessionTicket** post-handshake; this is not a new HTTPS request.
- Multiplex multiple HTTP/2 streams over a single TLS connection.

Hence **a new HTTP request producing no new handshake in JSSE debug** does not prove debug is broken. Check connection pooling, session cache, request timestamps, and socket IDs. To verify certificate rotation, test with **new connections/sessions in an authorized lab** instead of purging session caches or killing connections across production.

Never assume every JDK exposes identical session debug events. Distinguish **TLS connection**, **TLS session**, and **application request**.

## 30. ALPN: TLS Succeeding Does Not Guarantee HTTP/2 or gRPC Works

**Application-Layer Protocol Negotiation (ALPN)** lets client/server agree on an application protocol like **h2** or **http/1.1** during the TLS handshake when supported by the stack.

~~~text
Client offers ALPN: h2, http/1.1
Server selects: http/1.1
Application expects: gRPC over HTTP/2
~~~

TCP/TLS can succeed yet **gRPC fails**. Compare:

- Offered and negotiated ALPN in handshake logs if visible.
- Java HTTP/gRPC client runtime/provider and HTTP/2 settings.
- TLS termination at ingress/LB/service mesh and upstream protocol.
- gRPC method/path, deadlines, and **grpc-status trailers**.

**HTTP status 200 does not guarantee gRPC success** if trailers carry non-zero **grpc-status**. If the server returns HTTP 421/404 or resets over Host/`:authority`, the issue lies in L7 routing rather than TLS trust chains.

## 31. HTTP Proxy CONNECT: Two Distinct TLS Endpoints

A Java HTTPS request can traverse a forward proxy:

~~~text
Java HttpClient -> proxy.corp.example.test:3128  (TCP)
                -> CONNECT api.corp.example.test:443
Proxy           -> api.corp.example.test:443      (TCP)
Java           <-> API: TLS inside CONNECT tunnel (if pure tunnel)
~~~

If a corporate proxy performs **TLS inspection**, it terminates the client's TLS and opens a second TLS connection to the origin; Java then sees a certificate issued by an **enterprise interception CA**, not the origin's direct public cert.

Failure modes:

- Proxy TCP connect timeout **before CONNECT**: do not expect origin ServerHello in JSSE.
- Proxy returns **HTTP 407 Proxy Authentication Required**: not a server truststore error.
- Proxy returns **HTTP 502/503** when upstream is unreachable: inner TLS handshake may never begin.
- Java receives a proxy-issued cert whose enterprise CA **is absent from the JVM truststore**: Java hits PKIX failure while host browsers work.
- Proxy routes to a different backend by policy: JSSE SNI/certificate differs from direct access.

**Never bypass corporate proxy/inspection to "fix PKIX"** if required by policy. Confirm proxy path, CA ownership, and approved trust distribution with Security/PKI.

## 32. TLS Termination at Load Balancers and Sidecars

~~~mermaid
flowchart LR
    J["Java client"] -->|TLS A| LB["Ingress / Load Balancer"]
    LB -->|TLS B or HTTP| SC["Sidecar / gateway"]
    SC -->|HTTP/TLS C| APP["Backend Java app"]
~~~

**TLS A, B, and C are distinct handshakes**, potentially with different certificates, CAs, and SNIs:

| TLS Leg | Where to Enable Debug If JSSE | Complementary Measurements |
| --- | --- | --- |
| Java client -> LB | **Java client** | LB TLS logs, SNI/cert binding |
| LB -> sidecar | Java only if **LB uses JSSE** | LB/Envoy/NGINX logs, native TLS metrics |
| Sidecar -> Java backend | **Java backend** if backend terminates TLS via JSSE | Sidecar upstream logs, mTLS identities |

If the backend app receives **plaintext HTTP from a sidecar**, turning on `javax.net.debug` on the backend **never shows TLS A or B**. Conversely, client TLS logs may succeed while the request returns 503 from **LB upstream**: investigate leg B/C and HTTP/backend health.

**Never confuse the server cert seen by the Java client with internal service-mesh mTLS certs.** They can use completely independent identities and CAs.

## 33. Netty, gRPC, and Native OpenSSL: When JSSE Debug Stays Empty

Some frameworks support either a **JDK SSL provider** or an **OpenSSL/native provider**. For instance, Netty gRPC can use **JdkSslContext** or **OpenSslContext** depending on dependencies/config/platform.

| Case | Visible Under `javax.net.debug`? | Alternative Direction |
| --- | --- | --- |
| Standard Java `HttpsURLConnection` | Normally **yes** when using default JSSE | JSSE + app exception |
| Java 11+ `HttpClient` via JDK SSL stack | Normally **yes** with right config | JSSE + HTTP client logs |
| Netty TLS with **JDK provider** | Can observe JSSE handshake | Netty channel logs/exceptions |
| Netty `tcnative`/OpenSSL | **Not necessarily** | Netty/native SSL telemetry |
| Envoy sidecar mTLS | **No** if TLS stays in Envoy | Authorized Envoy TLS/admin/metrics logs |
| Out-of-JVM browser | **No** | Browser/network/OS/proxy logs |
| Custom JVM `SSLContext`/provider | Depends on provider | Provider-specific logging |

Even when seeing **SSLHandshakeException** in app logs, inspect the **full stack trace/package/class**, since frameworks wrap native/transport errors. Never treat the string "SSL" as proof that **SunJSSE** processed the connection.

**Never force switching production providers to JDK SSL solely to obtain logs** without evaluating HTTP/2 performance, cipher support, ALPN, and latency. Identifying the real provider comes first.

## 34. JDK Security Properties and Overridden Configurations

An old server allowing only TLS 1.0 might have worked on an older JDK yet failed after an upgrade. Before altering flags, check:

- Running JVM's **java.version, java.vendor, java.home**.
- **jdk.tls.disabledAlgorithms** and **jdk.certpath.disabledAlgorithms** in runtime security config.
- **jdk.tls.client.protocols**, **https.protocols**, or framework-specific settings if used.
- `SSLParameters` explicit enabled protocols/cipher suites.
- Container base JDK image and injected config files.
- API-specific SNI/ALPN/hostname verification behavior.

No single flag controls every library uniformly; for instance, **https.protocols** targets certain HTTPS APIs and **jdk.tls.client.protocols** affects default client protocols in many JSSE contexts, yet **custom `SSLContext`/`SSLParameters`** can override them. Verify effective ClientHello and app config instead of trusting one env var.

**Never edit global `java.security` to re-enable weak algorithms** as an opening test; that change can weaken every TLS connection across the JVM.

## 35. Cipher/Protocol Debug Does Not Replace Verifying the Right Runtime

A cluster may run mixed runtimes:

~~~text
replica-a: Java 11.0.x, JDK bundled truststore A
replica-b: Java 17.0.x, custom truststore B
replica-c: Java 21.0.x, native SSL provider C
~~~

When one replica fails TLS, examine **that replica's runtime/version/provider/truststore/certificate chain**, rather than running `java -version` on an operator's laptop to guess container state.

In live Java processes, tools like **`jcmd PID VM.command_line`** or **`VM.system_properties`** help confirm settings, yet **carry risks of exposing secrets/system properties** and require proper authorization. Use only per policy, filtering/redacting before saving. In containers, check **image/JVM startup flags** and logging pipelines with the owner; never dump whole env vars or process command lines to public tickets.

**A different certificate on one replica** can stem from a mounted Secret, rolling update, or SNI backend selection; never blame cluster-wide DNS from a single sample.

## 36. Collecting Logs Safely Under Concurrent Connections

In a multithreaded JVM, **JSSE logs from many sockets interleave**. You should:

1. Use **small synthetic traffic** with unique app-level request IDs.
2. Log **thread/connection metadata** if the library provides it, avoiding sensitive payloads.
3. Record timestamps in UTC or explicit offset, synced across client/server/proxy.
4. Where possible, isolate test traffic to **one isolated replica** rather than all production.
5. Match **Java exception timestamps** with `Produced`/`Consuming` lines, peer address/port, and negotiated handshake details.
6. Never diagnose from **another connection's ClientHello** solely because it shares the process.
7. With HTTP/2, track **stream/request ID**: multiple requests share one TLS session.
8. With connection pooling, record whether connections are reused rather than expecting a fresh ClientHello per request.

**Not every JSSE log provides easy-to-correlate connection IDs**; when lacking, pair with app client metrics/traces/OS socket logs and lower concurrency in a lab. Never crank up cluster-wide logging endlessly to avoid analyzing correlation.

## 37. Correlating Client JVM and Server JVM

Suppose both client and server use JSSE:

~~~text
Client Java:
  09:02:11.100  Produced ClientHello
  09:02:11.142  Consuming ServerHello
  09:02:11.147  PKIX path building failed

Server Java:
  09:02:11.102  Consuming ClientHello
  09:02:11.140  Produced ServerHello and Certificate
  09:02:11.153  Received certificate_unknown
~~~

This is a **hypothetical timeline**, not real log output. If clocks are synchronized, it supports **client trust validation failed**. The server receiving an alert from the client corroborates it, yet **the same alert could have other causes**, making the client PKIX stack trace decisive.

If only the server logs **handshake_failure**, it may lack visibility into client trust/chain choices; inspect TLS negotiation/keymanager/client logs too. With clock skew, correlate via **source IP:port, backend IP:port, and connection lifetime**, noting NAT/LBs rewrite tuples.

**Never dump unredacted PCAPs + JSSE logs to uncontrolled locations**; capture only the needed leg and redact by sensitivity.

## 38. Deeper Certpath Traces: Do Not Turn Everything On at Once

Some JDKs provide security debug categories such as:

~~~bash
java -Djavax.net.debug=ssl:handshake:trustmanager -jar app.jar
~~~

When **PKIX path building** remains unclear and approval is granted, another tool is **`java.security.debug`** with category **certpath** (if supported by the JDK):

~~~bash
java -Djava.security.debug=certpath -jar app.jar
~~~

**This is not the same property as `javax.net.debug`**, and its output volume/detail can be huge while exposing sensitive certificate/path-building metadata. Never enable both systems or `all` indiscriminately; pick one question, one tight scope, and a short window. Some providers do not use `SunCertPathBuilder` logging; consult docs for your exact runtime.

Do not substitute `certpath` traces for **certificate expiry/hostname/SNI evidence** already in hand. **A PKIX failure can end on algorithm constraints or trust anchors**, so read the exact cause rather than importing more CAs when constraints caused the rejection.

## 39. TLS Handshake and TCP Retransmissions: Same Time Window, Two Datasets

Pattern:

~~~text
09:12:00.100 Java: Produced ClientHello
09:12:00.105 TCP: client sent TLS bytes
09:12:00.405 TCP: retransmission
09:12:01.000 Java: Read timed out
~~~

**"Produced ClientHello" never proves the server received it.** If client TCP captures show retransmissions while server captures see zero bytes, suspect **forward network path**, firewall, MTU, or capture gaps. If the server captures ClientHello and emits a TLS alert, suspect **server/protocol/policy**; if the client receives ServerHello and throws PKIX, suspect **trust validation**.

Note that under **TLS 1.3**, handshake bytes past the initial exchange **are encrypted on the wire**, so Wireshark cannot read certificates from PCAPs without approved decryption keys/techniques. **JSSE logs and PCAPs complement one another**; do not expect byte-for-byte overlap between the two sources.

## 40. HTTP 403/503 After TLS: Stop Drilling into Handshakes Once Irrelevant

A request flow may show:

~~~text
TCP connection established
TLS 1.3 handshake Finished / peer verified
HTTP request sent
Ingress returns HTTP 403 (WAF/auth) or 503 (no healthy backend)
~~~

At this point, the fault is **authorization, HTTP Host/path, upstream backend, load balancer, service mesh, or application logic**. JSSE debug confirms handshake completion, yet **cannot reveal WAF rules, gRPC statuses, or 503 reasons on a proxy**.

Next evidence: app/client request ID, redacted HTTP response headers, gateway access logs, backend logs, service discovery/`EndpointSlice`, TLS termination topology, and latency. Never add CAs, enable weak ciphers, or turn off hostname checks for HTTP 403/503.

## 41. Scenario A — PKIX Path Building Failed After Changing JDK Image

**Context:** Only newly rolled-out Java 17 Pods report `SSLHandshakeException` **PKIX path building failed** calling an internal API; older Java 11 Pods still succeed. TCP/443 connects, and JSSE logs **ServerHello** and the certificate chain.

**Hypotheses:** The new JDK image ships a **different truststore** missing the enterprise CA, or app truststore path/permissions changed. Alternatively, the server returns a different intermediate depending on backend/SNI, so do not conclude solely from JDK version.

**Controls:** identical hostname, actual backend IP, SNI, server certificate chain, `java.home`, `trustStore` config, CA trust anchors, and rollout timestamps. Compare the served chain against official corporate CAs; **never import leaf certs or disable `TrustManager`** as a long-term workaround.

**Direct mechanism once proven:** the trust chain is unaccepted by the new JVM. **Root cause** may be truststore packaging or server chain delivery; apply the fix on the proper side and verify on canary.

## 42. Scenario B — Trusted Certificate Yet Hostname Mismatch

**Context:** Java `HttpClient` calls **https://auth.corp.example.test**, and the TLS server returns a cert with SAN **api.corp.example.test**. A trusted CA issued the chain, yet Java throws **No subject alternative DNS name matching**.

**Mechanism:** hostname verification failed, not DNS resolution or a firewall dropping TCP.

**Checks:** URL hostname, effective SNI, cert SAN on the exact endpoint, LB certificate binding, and virtual-host configuration. The client may be using a DNS alias omitted from the cert SAN.

**Do not:** disable hostname verification, install trust-all managers, or switch to an IP URL lacking IP SANs. **Proper fix:** align certificate/hostname/LB config with service contract and PKI owner.

## 43. Scenario C — Wrong SNI Causes Default Certificate Selection

**Context:** Two Java services connect to the same IP:443. Service X sends SNI **billing.corp.example.test** and succeeds; Service Y uses an IP literal or sends another SNI, receiving an unmatched default certificate.

**Signals:** Y's JSSE ClientHello lacks or sends the wrong **server_name**; ingress TLS logs show default virtual-host selection; the received cert's SAN omits the intended hostname.

**Do not conclude** DNS is wrong simply because both resolve to the same IP; sharing one IP across multiple FQDNs is normal. Check API client URLs, `SSLParameters`/SNI, proxy paths, and ingress certificate selectors.

**Remediation:** configure correct hostname/SNI/cert binding; never disable SNI JVM-wide to "avoid wrong certs."

## 44. Scenario D — Expired Certificate While Open Connections Still Succeed

**Context:** After a failed certificate rotation, new Java requests throw certificate validation errors, yet ongoing requests over an existing HTTP/2 connection still return HTTP 200.

**Explanation:** **connection reuse/resumption** avoids triggering a full new certificate handshake on already-established connections; still verify which backend/certificate the client reaches.

**Evidence:** JSSE errors on **new TLS connections**, leaf `notAfter` on specific endpoints, LB/Secret rotation history, client connection pools, and UTC time. Never cite success over reused connections as proof the new certificate is valid.

**Remediation:** rotate certificates with proper chain, SAN, validity/CA; validate with authorized fresh connections across backends. Never turn back host clocks or disable checks.

## 45. Scenario E — Server Enforces mTLS Yet Client Has No Identity

**Context:** The Java client trusts the server via its truststore, yet lacks a keystore/key manager supplying a client certificate. The server requests mTLS, JSSE logs **CertificateRequest**, and the client picks no valid alias.

**Candidate mechanism:** client presents no matching client certificate; server aborts handshake or sends an alert per TLS version/policy.

**Measure:** active `keyStore`/`SSLContext`, `KeyManager` selection, certificate `ClientAuth` EKU, alias/private key availability, acceptable CAs in the request, and server auth logs.

**Do not:** import public certificates into the truststore expecting a private key to appear; nor downgrade server mTLS to optional/none without approval.

## 46. Scenario F — Java Client Receives `unknown_ca` Because Server Rejects Client Cert

**Context:** Java presents a certificate issued by enterprise CA-A; the mTLS server trusts only CA-B. Java receives **Received fatal alert: unknown_ca**, and server logs show failure to build a client cert path.

**Mechanism:** the server **distrusts the client certificate chain**, opposite to the client distrusting the server cert. The client truststore may be completely healthy.

**Controls:** client cert issuer/chain, server trust anchors, SPIFFE/identity policies if used, certificate EKU, and server logs. If the server returns **403 after TLS**, distinguish successful identity authentication from authorization denial.

**Remediation:** align CA/trust distribution or client identity with the PKI owner; never import random CAs or disable server verification.

## 47. Scenario G — No TLS Protocol Version Intersection

**Context:** A modern JDK client is configured to offer only TLS 1.3; a legacy appliance supports only TLS 1.2. JSSE logs ClientHello `supported_versions`, and the server returns an alert or closes the socket.

**Hypothesis:** protocol mismatch, though **handshake_failure** can also stem from ciphers, groups, or policy. Cross-check server supported versions/listener and policy.

**Controls:** client `enabledProtocols`, server TLS config, actual ServerHello/alert, app/library `SSLParameters`. If both support TLS 1.2 yet the client omits it, locate the client override.

**Do not:** re-enable TLS 1.0/1.1 and weak suites JVM-wide. Upgrade the appliance and apply Security-approved TLS policies.

## 48. Scenario H — Incompatible Cipher or Signature Algorithm

**Context:** TCP/443 to the server is healthy. The TLS 1.2 client proposes a subset of ciphers/sigalgs incompatible with the server's certificate/handshake policy; the server replies with `handshake_failure`.

**Candidate mechanisms:** no shared cipher, signature constraints, `unsupported_groups`, or key exchange mismatch. **Cannot pick the cause from the alert alone.**

**Evidence:** full ClientHello offers, server cipher/key/certificate config, JSSE algorithm constraints, provider/JDK build, and server TLS logs.

**Remediation:** agree on supported modern algorithms; never enable **SSL_RSA/3DES/RC4** or lower security levels by guesswork. Verify negotiated version/cipher from both sides afterward.

## 49. Scenario I — Connect Timeout Where Quiet TLS Debug Makes Sense

**Context:** Java throws **java.net.SocketTimeoutException: Connect timed out** calling `api.corp.example.test:443`. Enabling `ssl:handshake` logs no ClientHello for that request.

**Candidate mechanisms:** TCP never connected to peer or HTTP proxy; route/firewall/NAT/SG/chosen DNS IP/return path may block it. **No ClientHello** here **is not itself a JSSE fault**.

**Controls:** actual A/AAAA and selected IP, proxy target, TCP SYN/retrans/response, OS route lookups, LB listeners, cloud flow logs. If the TLS server sits behind a sidecar/ingress, pinpoint which hop stalled.

**Action:** switch to TCP network diagnostics and turn off TLS debug; do not import certificates or tweak TLS versions before reaching handshake.

## 50. Scenario J — Server Closes Socket Right After ClientHello

**Context:** Java logs **Produced ClientHello** and then gets EOF/connection reset with no clear ServerHello. Client `tcpdump` confirms the packet left; server or LB shows RST/FIN.

**Causes to distinguish:** server TLS policy rejection, wrong port/protocol, unsupported SNI host, middlebox firewall reset, timeout, rate limiting, or packet never arriving at the real server.

**Controls:** server/gateway logs matching source tuple and timestamp, two-sided packet captures, TLS termination listener config, actual SNI, and proxy CONNECT state. If the server received it and actively sent RST, **do not call it packet loss** just because Java logged no Certificate.

**Do not assert** cipher mismatch when logs only show EOF; targeted server handshake diagnostics may help within tight bounds.

## 51. Scenario K — Client Sends TLS to a Plaintext HTTP Port

**Context:** A Java service changes from **https://backend:8443** to **https://backend:8080**, where port 8080 serves plaintext HTTP. TCP connects, JSSE sends ClientHello and hits **Unsupported or unrecognized SSL message**, **Not an SSL/TLS record**, or peer disconnect.

**Mechanism:** **scheme/port/termination mismatch**, not a missing CA. Exact error text depends on client/provider and server response.

**Controls:** Service/Ingress/`EndpointSlice` port mappings, app listeners, server logs, first bytes at destination, and TLS termination topology. Clarify which port is **TLS** vs. **HTTP backend**.

**Do not:** turn on SSLv3 or all ciphers; fix URL scheme, listener/targetPort, or architectural proxy TLS origination.

## 52. Scenario L — Corporate TLS Inspection CA Absent from JVM

**Context:** Chrome on a laptop reaches `partner.example.test`; a Java container going through the corporate HTTPS proxy hits `PKIX path building failed`. Java JSSE sees leaf issuer **Corp Inspection CA**, whereas a direct public endpoint uses another issuer.

**Candidate mechanism:** enterprise proxy performs TLS inspection; OS/browser trusts the enterprise CA, yet the **Java runtime/container truststore lacks that CA** per policy.

**Evidence:** explicit/transparent proxy, CONNECT/tunnel logs, SNI, leaf issuer, active JVM truststore, and enterprise PKI policy.

**Remediation:** if inspection is an approved design, distribute the **right enterprise trust anchor** to the Java runtime via PKI workflows; never disable hostname verification, bypass proxies, or import unverified leaf certs.

## 53. Scenario M — JSSE Logs Quiet Because gRPC Uses Netty Native SSL

**Context:** A Java gRPC client logs an SSL handshake error, yet **-Djavax.net.debug=ssl:handshake** emits nothing for it; the Netty pipeline uses **OpenSslContext/tcnative**.

**Mechanism:** TLS negotiation runs inside the **native OpenSSL provider**, outside JSSE's logging path. It does not prove no handshake happened.

**Measure:** effective Netty `SslProvider`, SSL context builder/transport config, native SSL error logs, gateway/client connection metrics, and peer cert/ALPN if exposed by provider. A synthetic JDK JSSE probe can **compare**, though its provider/ciphers/truststore differ and do not replace the app.

**Never switch production to `JdkSslContext`** just for logs without validating performance and compatibility; prefer provider-native observability.

## 54. Scenario N — JVM Upgrade Tightens Algorithm Policy

**Context:** After migrating Java 8 to Java 17, only connections to an old appliance fail. JSSE logs show the client omitting protocols/cipher suites needed by the server, or certs rejected by algorithm constraints.

**Explanation:** JDK security properties/default enabled protocols and cipher suites evolved; deprecated algorithms were disabled. Still, **truststore/certificate chain/SNI** might also have changed with the container image.

**Controls:** JDK build, `java.security` overrides, ClientHello before/after, certificate algorithms/key sizes, app `SSLParameters`, and appliance logs. Avoid blanket claims like **"Java 17 broke TLS."**

**Remediation:** upgrade server TLS stack/certificates to modern compliance; temporary exceptions only after formal risk review.

## 55. Scenario O — Certificate Rotation + Connection Pooling Causes Intermittent Failures

**Context:** An ingress deployment has three replicas; one lacks the new certificate. Java `HttpClient` pool reuse keeps existing streams passing for a while, yet new TLS connections hitting the stale replica receive the expired cert.

**Hypothesis:** backend-specific cert drift plus pooling/resumption; DNS/IP/routing can remain completely healthy.

**Evidence:** certificate serial/issuer/SAN/`notAfter` per **backend IP/SNI**, LB target selection, old vs. new requests, connection reuse, deployment/config history, and TLS logs at failure time.

**Never treat** a single `openssl s_client` against a VIP as representative of every backend. Test targeted endpoints **within authorized limits**, keeping SNI/hostname, avoiding broad scans.

## 56. Scenario P — TLS and ALPN Succeed Yet gRPC Fails

**Context:** A Java gRPC client finishes TCP/TLS cleanly, server selects **http/1.1** instead of **h2**, or HTTP/2 is chosen yet the backend returns trailers **grpc-status=14**.

**Classification:** ALPN mismatch is a **TLS–L7 boundary protocol negotiation/config** issue; `grpc-status=14` over active HTTP/2 is an **RPC/upstream application failure**, giving no basis to blame certs/trust.

**Evidence:** handshake ALPN, gRPC client/server logs, `:authority`, `:path`, backend routes, deadlines, proxy retries, and trailers. With Netty native providers, native logs are needed instead of JSSE.

**Never edit truststores or disable TLS** for `grpc-status` errors once peer verification succeeded.

## 57. Scenario Q — TLS Succeeds Yet Ingress Returns 503

**Context:** Client JVM logs TLS Finished and successful hostname verification; app receives HTTP 503. Ingress access logs with the matching request ID record response code details **no healthy upstream** during a rolling update, with backend endpoints `ready=false`.

**Mechanism:** **ingress/backend readiness/Service routing** failure, not JSSE TLS handshake. This holds true even though **"SSL connection"** appears in the client HTTPS stack trace.

**Controls:** request ID, ingress frontend TLS connection, backend `EndpointSlice`/Pod readiness, proxy upstream host, deployment timeline. Never escalate to record-level TLS debug once investigation shifts to HTTP upstream.

**Action:** fix readiness/routing/availability with the owning team; do not alter CAs/certs or widen TLS debug scope.

## 58. Scenario R — IPv6 Target Fails While IPv4 TLS Works

**Context:** An FQDN returns both A and AAAA. JVM/client picks AAAA and hits connect timeout; a lab probe forcing IPv4 succeeds. JSSE logs zero handshake events for the IPv6 timeout.

**Candidate mechanisms:** IPv6 routing/firewall/Service listener/PMTU or DNS address selection, **not TLS validation**. In a different case where IPv6 TCP succeeds yet serves a different certificate per backend/SNI, pivot back to TLS.

**Controls:** A/AAAA at request time, actual remote IP/family, IPv6 routes, TCP SYN/SYN-ACK, dual-stack LB config, and IPv6 security policies.

**Never disable IPv6 or strip AAAA records** as a workaround when dual-stack is required; fix the route/policy/backend and validate both address families.

## 59. Decision Tree: When to Enable JSSE Debug and When to Stop

~~~mermaid
flowchart TD
    A["Java reports HTTPS/TLS error"] --> B["Record hostname, source JVM, exception, time"]
    B --> C{"DNS and TCP to actual peer proven?"}
    C -->|No| D["Resolver, proxy, IPv4/IPv6, route, SYN/ACK, firewall"]
    C -->|Yes| E{"Is JSSE the provider for the failing TLS leg?"}
    E -->|No| F["Native OpenSSL/Envoy/provider logs"]
    E -->|Yes| G["Enable ssl:handshake on one JVM, short window"]
    G --> H{"ClientHello observed for test connection?"}
    H -->|No| I["Right process? Pool reuse? Proxy CONNECT? Logging scope?"]
    H -->|Yes| J{"ServerHello / peer TLS response seen?"}
    J -->|No| K["TCP read/remote alert, proxy/server listener, packet path"]
    J -->|Yes| L{"Cert/identity error?"}
    L -->|Yes| M["TrustManager, PKIX, SAN/SNI, KeyManager/mTLS"]
    L -->|No| N{"Version/cipher/ALPN or alert?"}
    N -->|Yes| O["ClientHello/ServerHello and server TLS policy"]
    N -->|No| P["TLS Finished? HTTP/gRPC/backend status"]
    D --> Q["Correlate client/server/proxy evidence"]
    F --> Q
    I --> Q
    K --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Conclude, approved mitigation, disable debug, verify"]
~~~

**Do not walk the entire tree once a direct mechanism is established.** For example, **Connect timed out before TCP established** drops TLS flags from priority. If Java throws **PKIX path building failed**, do not open firewalls wider; if TLS Finished precedes HTTP 503, move to ingress/backend.

## 60. 20-Step Runbook When Scoped `javax.net.debug` Is Needed

1. **Define symptom:** exception class, deepest nested cause, HTTP/gRPC status, timestamp, and request ID.
2. **Pinpoint exact connection:** FQDN, actual remote A/AAAA IP, port, SNI, TLS role client/server, method/path.
3. **Confirm JVM:** app/pod/replica/PID, JDK vendor/version/build, exact Java process creating the socket.
4. **Confirm provider:** JSSE, custom `SSLEngine`, Netty native, sidecar/proxy, or load-balancer TLS leg.
5. **Separate layers:** DNS resolution, proxy/PAC, route, TCP handshake, TLS, HTTP/gRPC; eliminate layers proven healthy.
6. **Verify authorization:** approval to enable debug, window, synthetic test data, log scope, and rollback.
7. **Select canary/test replica:** restrict to one JVM and one target; avoid global `JAVA_TOOL_OPTIONS` or cluster-wide injection.
8. **Capture baseline:** runtime flags/truststore/`SSLContext` ownership, error rate, p95/p99, and log volume prior to change.
9. **Enable minimal flag:** `-Djavax.net.debug=ssl:handshake` on approved startup config.
10. **Verify log destination:** JVMs emit diagnostics typically to `stderr` or mapped streams; confirm container runtime/systemd/collector capture.
11. **Send small synthetic request:** single request ID, authorized method/path, bounded timeout, approved endpoint.
12. **Read `Produced ClientHello`:** `supported_versions`, `cipher_suites`, SNI, ALPN, and actual connection context.
13. **Read `ServerHello`/alerts:** selected protocol/cipher, peer reply, failure/close before or after `ServerHello`.
14. **Read certificate/validation:** SAN, issuer/chain, trust anchors, expiry, algorithm constraints; add `trustmanager` only if needed.
15. **If mTLS:** `CertificateRequest`, client alias/key selection, server trust decision, and identity policy.
16. **If network failure:** use client/server `tcpdump` or OS counters on exact 5-tuple; do not label pre-handshake faults as TLS.
17. **If TLS succeeds:** pivot to HTTP Host/routing, ALPN/HTTP2/gRPC trailers, ingress/sidecar/backend logs.
18. **Correlate data:** UTC timestamps, proxy path, NAT/LB, two-sided JDK logs, certificate rotation/config history.
19. **Conclude and remediate at the right layer:** choose least-privilege PKI/TLS/network fix, obtain approval and rollback; never disable validation.
20. **Disable debug and verify:** restore startup config, retest from previously failing source, verify log retention and output security.

**Never expand logging scope automatically after step 9** without clear need. **`trustmanager`/`keymanager`** only add value for chain/mTLS questions; **`packet`/`data`/`plaintext`/`all`** elevate risk heavily and are never routine steps.

## 61. Misconceptions That Commonly Skew Conclusions

| Misconception | Accurate Reading |
| --- | --- |
| "It's a Java app so all TLS appears in `javax.net.debug`." | Native OpenSSL, Conscrypt, Envoy, proxies may handle TLS elsewhere |
| "Turning on SSL debug is a packet capture." | JSSE debug shows engine state, not full routes or SYN/ACK |
| "No ClientHello means no request happened." | Connection pool reuse, wrong JVM, native TLS, proxy, uncollected logs |
| "`Produced ClientHello` proves the server received it." | Requires TCP/network evidence at the peer |
| "No ServerHello definitely means wrong `protocol_version`." | Could be firewall, reset, wrong port, HTTP proxy before CONNECT |
| "Turning on `all` cluster-wide speeds diagnosis." | Floods logs, leaks metadata, degrades performance |
| "`ssl:handshake` holds no sensitive metadata." | SNI/cert/alias/CA/topology can all be sensitive |
| "`PKIX path building failed` means import the leaf cert." | Must inspect chain, CA/truststore/algorithm policy |
| "Browsers trust the server so the JVM must too." | OS/browser stores differ from JDK/container/custom `SSLContext` |
| "Truststore and keystore are the same thing." | Truststore trusts peers; keystore holds local key/cert identity per role |
| "`CertificateRequest` proves the server trusts the client." | It only requests credentials; server still validates them |
| "Client getting `unknown_ca` means client distrusts server." | Alert may mean server distrusts the client cert |
| "Valid chain means hostname matches." | SAN/endpoint identification is a separate check |
| "SNI and HTTP Host always match." | Proxies/APIs may diverge, choosing different routes/certs |
| "A DNS SAN matches when calling by IP." | IP literals require proper IP SAN/semantics |
| "TLS 1.3 has every message TLS 1.2 had." | Handshake messages differ; resumption can omit certs |
| "`handshake_failure` proves no shared cipher." | Versions/groups/identity/policy also cause it |
| "If JDK upgrade breaks TLS, turn on TLS 1.0/weak ciphers." | Compare policies/certs/runtimes and upgrade peers first |
| "TLS Finished means HTTP/gRPC definitely works." | L7 routing, authz, backend health, and `grpc-status` still apply |
| "HTTP 200 means gRPC succeeded." | Always inspect `grpc-status` in trailers |
| "HTTP 503 means invalid TLS certificate." | Often ingress finding no healthy backend |
| "Client logs alone explain why the server alerted." | Server logs are normally required to distinguish alert causes |
| "Trust-all is a harmless test." | Removes MITM protection and often violates policy |
| "Switching an HTTPS URL to an IP makes an equivalent test." | Changes SNI/Host/hostname verification/proxy path |
| "TLS passing on one replica proves all replicas work." | Certs/CAs/Secrets/JDKs can drift per backend or rollout |
| "`jcmd VM.system_properties` is always safe to paste." | Can expose secrets/property values |
| "Keep debug enabled after fixing to monitor." | Disable immediately; use lower-sensitivity metrics/tracing |
| "Empty logs prove the server sent no packets." | Check collector, stderr, process selection, pool reuse, sampling |

## 62. Java TLS Diagnostic Report Template

~~~text
Incident ID / UTC timestamp / Responsible Owner:
Business symptom, affected user cohort, error rate/SLO:
Java app, pod/VM/PID, namespace, JVM version/vendor/build:
TLS role (client/server), Java API/library, and TLS provider:
JVM startup flags, SSLContext ownership, proxy/sidecar path:
Destination FQDN, actual A/AAAA, remote IP:port, HTTP Host:
DNS resolver, route, source IP/interface, TCP connect result:
If proxied: proxy host:port, CONNECT state, TLS termination hops:
Exact exception class and root cause chain (redacted):
Reproducer: synthetic request ID, method/path, timeouts:
javax.net.debug enabled mode, scope, approval, and window:
ClientHello versions, cipher_suites, SNI, ALPN, extensions:
ServerHello negotiated version/cipher / remote alert:
Peer certificate SAN/issuer/chain/validity/serial (redacted):
Effective TrustManager/truststore path/type, CA owner:
Client mTLS certificate request, alias, cert/key policy:
Server-side trust/authentication and authorization findings:
TLS Finished vs. failed stage, session resumption/cache reuse:
TCP captures: client/server/proxy location, 5-tuple, SYN/ACK:
TLS/HTTP proxy, LB, Envoy logs and response origin:
JDK, cert/Secret, route, config, and ingress change history:
Alternative hypotheses rejected by which observations:
Direct mechanism established and root cause if proven:
Remediation scope, PKI/security owner, approval, rollback:
Debug disabled? Log redaction/retention/security checks:
Post-change new connection and actual app request results:
IPv4/IPv6, HTTP/2/gRPC behavior, error rate/latency/SLO:
~~~

### Example Conclusion When Evidence Is Incomplete

> "Java app threw `SSLHandshakeException` connecting to `api.corp.example.test:443`. JVM logs show `Produced ClientHello`, yet lack server-side logs, actual peer IP, or PCAP. Insufficient evidence to conclude cipher mismatch or firewall drop. Need to verify proxy path, ServerHello/alerts, and TCP evidence at the target endpoint before adjusting TLS policy."

### Example Conclusion for a Trust-Chain Failure

> "On a Java 17 canary, TCP/443 and TLS ServerHello succeeded, server certificate arrived, and `TrustManager` reported `PKIX path building failed`. The app uses a custom truststore missing the PKI-confirmed internal CA, whereas working replicas carry that trust anchor. Mechanism is missing trust anchor on the canary; fix CA packaging per PKI workflow rather than disabling validation."

### Example Conclusion for an L7 Fault

> "Java `HttpClient` completed TLS 1.3 and peer hostname verification. Client received HTTP 503; ingress access logs with the matching request ID show upstream unavailable during rollout. Direct mechanism is zero ready backends at ingress, not TLS negotiation. Turn off JSSE debug and pivot investigation to backend readiness/EndpointSlice/proxy."

## 63. Fixing the Right Layer and Proving Security Was Not Weakened

| Proven Mechanism | Appropriate Action | Never Do |
| --- | --- | --- |
| Missing intermediate on server | Fix server chain with CA/PKI owner | Randomly import leaves into every JVM |
| Java truststore lacks approved internal CA | Distribute trust anchor to right runtime/canary | Trust-all managers, uncontrolled `cacerts` edits |
| Hostname/SAN mismatch | Align FQDN/cert SAN/SNI binding per contract | Disable hostname verification |
| Certificate expired | Proper rotation of leaf/chain and clock sync | Turn back clocks, disable expiry checks |
| mTLS client cert missing/wrong alias | Fix keystore/key manager/`ClientAuth` cert | Weaken mTLS requirements or share private keys |
| Server distrusts client CA | Fix server trust policy with PKI owner | Trust arbitrary unverified CAs |
| Protocol/cipher mismatch | Upgrade JDK/server; agree on modern TLS | Enable SSLv3/TLSv1.0 or weak suites broadly |
| Wrong port/scheme | Fix URL/Service/LB listener and TLS termination | Change unrelated CAs |
| Proxy TLS inspection PKIX | Distribute inspection CA per corporate policy | Bypass proxy, disable cert validation |
| Native TLS provider | Inspect native provider logs/metrics | Swap production providers purely for debug logs |
| TCP route/firewall failure before TLS | Fix network policy/route/return path with proof | Enable `all` TLS debug to inspect SYN |
| HTTP/gRPC failure after TLS | Fix L7 routing/backend/auth/retry | Loosen TLS policy by guesswork |

### Post-Fix Verification Plan

1. Test on the **exact JVM/provider** and startup config where failure originated.
2. Open a **fresh TLS connection** to the real hostname, keeping SNI and hostname verification enabled; do not rely solely on reused sessions.
3. Record negotiated **protocol/cipher/ALPN** and policy-compliant certificate chain.
4. For mTLS, confirm **client identity is accepted by the server**, not just server trusted by client.
5. Verify **HTTP/gRPC business responses** and trace to the intended backend, not merely TCP/TLS Finished.
6. Test across multiple replicas and IPv4/IPv6 when backend/family factors existed.
7. Compare **error rate and p95/p99** against same-cohort baseline rather than accepting a single sample.
8. Confirm **TLS debugging is disabled**, log volume returned to normal, and captured diagnostics are protected/redacted per retention rules.
9. Confirm **unauthorized clients/hostnames** are still rejected by TLS validation/authz.
10. Document owner, rollback, and post-rollout monitoring to detect cert/CA/config drift.

## 64. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Why Not Turn On `all` First?

A Java service handles 300 TLS handshakes/sec with a 0.2% `SSLHandshakeException` rate. An operator proposes `-Djavax.net.debug=all` across the whole Deployment for 24 hours. What do you recommend?

**Hint:** restrict to **one canary, short window, synthetic request**, starting with **`ssl:handshake`** alongside existing stack traces/proxy/server logs. **`all`** raises log volume/performance risks and exposure of metadata or sensitive data. Require approval, retention, rollback, and overhead checks.

### Exercise 2 — Where Does `-D` Go?

Two commands:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
java -jar app.jar -Djavax.net.debug=ssl:handshake
~~~

Which one sets a JVM system property?

**Hint:** the **first**; in the second, the flag follows **`-jar app.jar`** and gets passed as an application argument.

### Exercise 3 — No ClientHello Observed

A Java app reports **Connect timed out**, JSSE handshake debug has no ClientHello, and OS packet capture shows SYN retries without SYN-ACK. Which layer should you inspect?

**Hint:** **DNS/actual IP, routing, proxy, TCP firewall/return path**. Do not inspect truststores or cipher suites when TCP is not established.

### Exercise 4 — Produced Is Not Received

The JSSE client logs **Produced ClientHello**, while server logs show nothing for that request. Can you claim the server read the ClientHello?

**Hint:** no. `Produced` only indicates the JVM built the handshake message; network write/capture and server-side proof are needed while verifying exact connection/5-tuple.

### Exercise 5 — ServerHello Appears, Then PKIX Failure

Client TCP established, JSSE received ServerHello/Certificate, then threw **PKIX path building failed**. Why does widening inbound TCP/443 security groups not solve it directly?

**Hint:** L3/L4 already reached the server and the fault is in the **certificate trust path**. Check chain/intermediates, JVM `TrustManager`, truststore/CA/algorithm constraints.

### Exercise 6 — Browser Works, Java Fails PKIX

A laptop browser trusts an internal endpoint, yet a Java container fails. List three differences to check.

**Hint:** **JVM truststore vs. OS/browser**, container runtime/CA bundle mismatch, proxy TLS inspection or hostname/SNI/backend differences. Do not import certs before comparing the actual peer.

### Exercise 7 — Truststore and Keystore

A Java client must verify the server and present a client certificate for mTLS. How do truststore and keystore roles differ?

**Hint:** **truststore/`TrustManager`** validates the server cert chain; **keystore/`KeyManager`** supplies the private key and client cert if mTLS requires one.

### Exercise 8 — Hostname Mismatch

The server presents a trusted certificate chain with SAN `api.corp.example.test` while Java calls `auth.corp.example.test`. Should you swap truststores?

**Hint:** no if the CA is already trusted; **SAN/hostname mismatch** requires aligning hostname/certificate/SNI/virtual host. Never disable endpoint identification.

### Exercise 9 — SNI and Host

Java sends SNI **billing.corp.example.test** yet HTTP Host **payments.corp.example.test**. Does that guarantee the TLS cert and HTTP route target the same backend?

**Hint:** no. SNI selects TLS virtual host/cert; `Host`/`:authority` governs HTTP routing; diverging values can hit different targets.

### Exercise 10 — Calling HTTPS by IP

A probe changes **https://api.corp.example.test** to **https://198.51.100.20** and gets a hostname verification failure. Does that prove the API is down?

**Hint:** no. The cert may only hold a DNS SAN; an IP literal requires a matching IP SAN. Preserve hostname/SNI and pin destination IP via tool flags when needed, never using trust-all.

### Exercise 11 — Expired Certificate

A TLS certificate expired, yet an already-open HTTP/2 connection keeps serving some requests. Does that prove the current certificate is valid?

**Hint:** no. **Connection reuse/resumption** avoids re-handshaking immediately. Verify with new connections to the exact backend/SNI and inspect `notAfter`, chain, and rotation.

### Exercise 12 — TLS 1.3 Resumption

A new HTTP request logs no new **Certificate** or **ClientHello** in JSSE debug. Is that always a sign of broken logging?

**Hint:** no. HTTP keep-alive/HTTP2 reuse skips handshakes; TLS resumption can skip full certificate chains. Inspect session/connection lifetimes.

### Exercise 13 — Protocol Version Mismatch

Client offers only TLS 1.3 while server supports only TLS 1.2. What should you inspect before changing settings?

**Hint:** client **`supported_versions`/effective `SSLParameters`**, server TLS policy, server alerts/logs, and JDK restrictions. Never carelessly turn on TLS 1.0/weak suites.

### Exercise 14 — Does `handshake_failure` Pinpoint Ciphers?

Java receives **Received fatal alert: handshake_failure**. Can you conclude there is no shared cipher suite?

**Hint:** no. Check protocol versions, signature algorithms, key shares, SNI/mTLS, server logs, and TLS policy. It is a **generic alert** with multiple mechanisms.

### Exercise 15 — Server Requests Client Certificate

JSSE logs show **CertificateRequest**, the client finds no matching private-key alias, and the server aborts the handshake. What should be checked, and what should not be done?

**Hint:** inspect **`KeyManager`, keystore, `clientAuth` EKU, issuers/algorithms, and client identity**; do not try fixing it by importing the server CA into the keystore or loosening mTLS policy arbitrarily.

### Exercise 16 — Which Side Sent `unknown_ca`?

The Java client gets **Received fatal alert: unknown_ca**; server logs show distrust of the client cert issuer. Which JVM's trust anchors need inspection?

**Hint:** the **server TLS endpoint** must trust the client cert's CA; distinguish this from the client truststore trusting the server cert. Never infer trust failures strictly from the receiver of the alert name.

### Exercise 17 — TLS Succeeds Yet gRPC Fails

Client JSSE completes TLS 1.3 with ALPN `h2`; the RPC receives HTTP 200 yet **grpc-status=14**. Why shouldn't you touch certificates?

**Hint:** TLS and HTTP/2 already succeeded; `grpc-status=14` means **UNAVAILABLE** at the RPC layer. Check deadlines, routes, upstream resets, and gRPC server logs/trailers.

### Exercise 18 — ALPN Selects `http/1.1`

The app expects gRPC/HTTP2, yet the server picks **http/1.1** in the handshake. What should you verify?

**Hint:** ClientHello ALPN offers, server/gateway ALPN policy, TLS termination, and HTTP2 backend support. A successful TLS handshake does not guarantee gRPC protocol compatibility.

### Exercise 19 — HTTP Proxy Returns 407

Java connects to `proxy:3128`, yet the proxy returns HTTP 407 before CONNECT. Should you turn on `certpath` debug?

**Hint:** no. That is **HTTP proxy authentication** prior to origin TLS; verify proxy credentials/config (without logging secrets), CONNECT handling, and proxy owner.

### Exercise 20 — TLS Inspection CA

The certificate received by Java shows issuer `Corp-Inspection-CA`, while a direct laptop without proxy sees a public CA. What needs verification?

**Hint:** corporate proxy/TLS termination and **enterprise CA distribution to JVM truststores** per policy. Never bypass inspection or enable insecure mode.

### Exercise 21 — Netty Native SSL

Java gRPC uses Netty **OpenSslContext**; `javax.net.debug` is enabled yet stays empty. Can you declare the client never started a TLS handshake?

**Hint:** no. Non-JSSE providers may not emit JSSE logs. Check native OpenSSL/Netty provider logs, network traces, peer/ALPN state, and gRPC errors.

### Exercise 22 — TLS at the Sidecar

A Java app sends plaintext HTTP to an Envoy sidecar, which uses mTLS upstream. To debug the mTLS hop, should you only enable `javax.net.debug` on the Java app JVM?

**Hint:** no. That TLS leg belongs to **Envoy**, requiring sidecar/ztunnel/gateway logs and effective TLS policy. App JSSE debug reveals nothing about sidecar mTLS.

### Exercise 23 — TLS Sent to Plaintext HTTP Port

Java calls `https://server:8080`, where port 8080 serves plaintext HTTP. JSSE logs **Unsupported or unrecognized SSL message**. What is the proper fix?

**Hint:** fix URL **scheme/port** and TLS termination mapping; do not import CAs or loosen ciphers when the port does not speak TLS.

### Exercise 24 — Two Replicas Serve Different Certificates

A VIP fronts two backends; Replica A serves a valid new certificate while Replica B serves an expired one. Clients fail intermittently after rollout. How do you design the test?

**Hint:** keep **hostname/SNI** fixed, identify the actual backend endpoint per fresh connection, compare serial/`notAfter`, LB rotation state, request timestamps, and connection pools. Never rely on a single probe to the VIP.

### Exercise 25 — IPv6 Fails Before TLS

The client selects an AAAA IPv6 address and hits TCP connect timeout; the same hostname over IPv4 passes TCP and TLS. Will enabling `ssl:handshake` explain it?

**Hint:** no. Separate **IPv6 routing, firewalls, LB listeners, SYN/SYN-ACK, and IP family selection** before touching truststores.

### Exercise 26 — Sharing Logs Safely

An engineer plans to attach a JVM's full `stderr` from **`ssl:handshake:trustmanager`** to a public ticket. What is the problem?

**Hint:** the log can expose **SNI, SAN, issuer, chain, topology, truststore paths, and identity metadata**. Collect within a bounded window, redact, restrict access, keep raw logs in secure storage, and enforce retention.

### Exercise 27 — TLS Finished Then HTTP 503

Java logs TLS Finished and peer verification; ingress logs with matching request ID show 503 due to no ready upstream. Should you escalate logging to `javax.net.debug=all`?

**Hint:** no. Move to **Ingress/Service/EndpointSlice/Pod readiness** and backend/route logs. Disable JSSE debug once handshake is ruled out.

### Exercise 28 — Writing a Conclusion with Insufficient Evidence

You observe: Java `SSLHandshakeException`, JSSE has `Produced ClientHello` and **Received fatal alert: handshake_failure**, without detailed ServerHello, server logs, actual SNI/backend IP, or negotiated protocol/cipher. Write a short conclusion.

**Hint:** "The Java app generated ClientHello and received fatal alert `handshake_failure`. Insufficient evidence to conclude root cause is cipher, TLS version, SNI, client certificate, or server policy. Need to correlate client offers, actual server endpoint, server-side alert reason, and proxy/TCP path within the time window before loosening ciphers or trust validation."

## 65. Key Takeaways

**`javax.net.debug` is a JSSE TLS observability tool, not a fix-it switch or packet sniffer.** When needed, start with **`-Djavax.net.debug=ssl:handshake` on one JVM/canary for a short window**, protect logs, and turn the flag off once evidence is gathered. Avoid **`all`, `data`, `plaintext`, `packet`/`record`** unless specifically justified and approved. Even handshake logs carry sensitive metadata about certificates, hostnames, and internal topology.

A rigorous diagnosis answers sequentially: **Which IP did DNS return? Did TCP establish to the real peer/proxy? Which TLS provider runs? Were ClientHello/SNI/ALPN sent? Did ServerHello and certificates arrive? What did TrustManager/KeyManager/hostname checks decide? Which side emitted the TLS alert? Did TLS Finish? What did HTTP/gRPC/ingress backends return?** Interpret **PKIX, SAN mismatch, mTLS, protocol/cipher mismatch, native TLS providers, and proxies** strictly in context rather than guessing from one alert line or missing log.

**Never disable `TrustManager`, hostname verification, mTLS, or CA constraints, or downgrade to weak protocols/ciphers to make tests green.** Remediate only after verifying the mechanism, with the proper security/PKI/application owner, rollback plan, and verification using **fresh TLS connections with matching hostname/SNI/identity**, followed by **HTTP/gRPC business responses, IPv4/IPv6 checks, error rate, latency, and log security hygiene**. Further deep technical review and content refinement continue in STEP 6 per module workflow.
