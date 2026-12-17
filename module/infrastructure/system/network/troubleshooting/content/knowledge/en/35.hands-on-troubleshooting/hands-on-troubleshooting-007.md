# Diagnosing Wrong Certificate Hostname, Missing Intermediates, or Java Trust Store Mismatches

A Java application running in a container calls `https://payments.example.com` and throws `javax.net.ssl.SSLHandshakeException`. One engineer runs `curl -k` from a laptop, sees HTTP 200, and concludes "the network is fine." Another runs `openssl s_client` without passing SNI, gets the default certificate, and proposes replacing the entire certificate fleet. The app team imports the leaf certificate into their laptop JDK's `cacerts`, yet the production Pod still fails with `PKIX path building failed`. Those three tests used **different sources, TLS identities, certificate verification rules, and trust stores**, so none of them proved anything conclusively.

This hands-on lesson separates three distinct root causes often lumped under generic TLS error messages: **wrong certificate hostname (SAN/hostname mismatch)**, **server omitting an intermediate certificate**, and **the Java trust store lacking the proper CA or the application using a different trust store than operators assume**. After identifying the fault, learners also verify from the real source through DNS/IP, TCP, TLS, proxies, and HTTP—without making configuration guesses.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module: it builds a diagnostic workflow from symptoms and blast radius through DNS, IP, routing, TCP, TLS, and HTTP using measurement tools, packet analysis, and logs. All hostnames (`payments.example.com`, `lab-api.example.test`) and IPs (`192.0.2.20`, `198.51.100.40`, `203.0.113.80`) are examples only—never send test probes to them. Run commands strictly against authorized systems or labs, and never paste certificates with private keys, truststore passwords, or tokens into issues or logs.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Trace the path **DNS → TCP → TLS ClientHello/SNI → server certificate chain → PKIX path validation → hostname verification → HTTP/gRPC**.
2. Distinguish TCP remote IP, HTTPS hostname, TLS SNI, HTTP Host/`:authority`, and certificate SAN across virtual hosts and proxies.
3. Interpret `SSLHandshakeException`, `PKIX path building failed`, `SunCertPathBuilderException`, `No subject alternative DNS name matching`, and OpenSSL's `unable to get local issuer certificate` accurately.
4. Inspect DNS SANs, IP SANs, wildcards, CA constraints, validity dates, key usage/EKU, signatures, trust anchors, and intermediates.
5. Run `openssl s_client` properly with `-servername`, `-verify_hostname`, `-verify_return_error`, and `-showcerts`, distinguishing chain verification from hostname verification.
6. Use `openssl x509`/`openssl verify` and `keytool` to inspect chains and CA stores without blindly importing certs or disabling verification.
7. Identify a live process's actual JDK/`java.home`, truststore, `jssecacerts`/`cacerts`, JVM TLS properties, and custom `SSLContext`.
8. Collect time-bounded Java JSSE debug logs and correlate them with SNI, selected IP, reverse-proxy TLS legs, TCP captures, and request IDs.
9. Build a lab reproducing hostname mismatches, missing intermediates, and Java trust store mismatches with controlled comparisons.
10. Execute minimal remediation, positive/negative controls, canary/rollback, and end-to-end business HTTP verification from the original source.

## 2. Three TLS Identity Questions Commonly Conflated

| Question | Example | Common Failure When Wrong |
| --- | --- | --- |
| **Does the name match?** | URL `payments.example.com` matches leaf DNS SAN | `No subject alternative DNS name matching` |
| **Is the chain complete?** | Leaf → Intermediate I → Root R | Path building fails due to missing intermediate |
| **Does the client trust that CA?** | Production JVM truststore contains Root R | PKIX fails even when server sends the full chain |
| **Is the cert valid for server TLS?** | Validity dates, `serverAuth`, key usage, CA constraints | Validity, policy, or algorithm errors |
| **Did the server pick the right vhost?** | ClientHello SNI selects the right cert | Default certificate returned with wrong name or chain |

A single certificate can suffer from **both a wrong SAN and a missing intermediate** at once; finding the first error does not prove everything else passes. Verify each hypothesis independently rather than modifying both client truststores and LB certificates simultaneously without proof.

### 2.1. Real-World Connection Model

~~~mermaid
flowchart LR
  APP["Java client / runtime trust manager"] --> DNS["DNS/selected IP"]
  DNS --> TCP["TCP to endpoint or proxy"]
  TCP --> SNI["TLS ClientHello + SNI"]
  SNI --> TLS["LB / TLS terminator"]
  TLS --> CERT["Leaf + intermediate certs"]
  CERT --> VERIFY["Trust path + SAN + policy"]
  VERIFY --> HTTP["HTTP / gRPC request"]
  TLS --> BACK["Optional second TLS connection to backend"]
~~~

If Java routes via an HTTP CONNECT proxy or sidecar, the client's TCP peer may be the proxy while the origin is resolved and dialed by that proxy. When TLS terminates and re-originates toward the backend, **two separate TLS legs exist with different truststores, CAs, and SNIs**. Never treat a passing `curl` from your laptop as proof that a Java Pod receives the same certificate.

## 3. TLS Handshake, Certificates, and Where Errors Surface

### 3.1. Idealized Flow

~~~text
1. Java resolver selects A/AAAA => remote IP
2. TCP SYN -> SYN-ACK -> ACK to IP:443 (or proxy)
3. TLS ClientHello: SNI=payments.example.com; ALPN=h2,http/1.1
4. Server picks certificate chain for the virtual host
5. Client builds certificate path to a trust anchor and checks policy
6. HTTPS client checks certificate SAN against URL hostname
7. TLS handshake completes
8. HTTP/gRPC request and application response
~~~

TLS 1.2 and TLS 1.3 differ in message ordering and handshake encryption. **External PCAPs generally cannot inspect certificate payloads under TLS 1.3**; use `s_client`, Java debug logs, and TLS terminator logs instead. A completed TCP handshake proves only TCP reachability, never TLS identity or HTTP health.

### 3.2. Read the Entire `Caused by` Chain in Stacktraces

~~~text
javax.net.ssl.SSLHandshakeException
  caused by java.security.cert.CertificateException:
  No subject alternative DNS name matching payments.example.com found
~~~

versus:

~~~text
javax.net.ssl.SSLHandshakeException
  caused by sun.security.validator.ValidatorException
  caused by sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

`SSLHandshakeException` is just the top-level wrapper. `PKIX path building failed` can stem from a missing intermediate, untrusted root, wrong truststore, path constraints, disabled algorithms, or other validation rules—never translate it automatically into "the server forgot the intermediate." When seeing `Received fatal alert: certificate_unknown` under mTLS, establish **which side emitted the alert**, as the server may have rejected the **client certificate**.

### 3.3. Separating Layers With Concrete Signals

| Symptom | Primary Layer | What Not to Claim |
| --- | --- | --- |
| `UnknownHostException` | DNS | Wrong SAN |
| `ConnectException: Connection refused` | TCP listener / REJECT | Empty Java truststore |
| SYN retransmissions | Forward/return network path | Expired certificate |
| TCP OK, TLS hostname mismatch | SAN/SNI/URL/cert selection | Port 443 blocked |
| PKIX builder failure | Chain, trust anchor, or constraints | Automatically missing intermediate |
| TLS verified, HTTP 403 | Auth/WAF/application | Bad TLS |
| TLS verified, HTTP 503 | Backend/proxy/app | Bad DNS |
| `curl -k` passes, normal curl fails | Certificate verification | Safe to disable verification in prod |

A crisp report entry states: "From Pod X, TCP to `192.0.2.20:443` succeeded. SNI `payments.example.com` returned a leaf carrying SAN `api.example.com`, causing the hostname verifier to fail before any HTTP request." That records source, peer, SNI, SAN, stage, and remaining unknowns.

## 4. SANs, Wildcards, SNI, and Literal IPs

### 4.1. SAN Must Match the Target Hostname

~~~text
Subject: CN=payment-gateway
X509v3 Subject Alternative Name:
  DNS:payments.example.com
  DNS:api.payments.example.com
  IP Address:192.0.2.20
~~~

For `https://payments.example.com`, the HTTPS verifier checks DNS SAN entries. For `https://192.0.2.20`, an `iPAddress` SAN matching the literal IP is required per client rules; `DNS:192.0.2.20` is not equivalent. In modern HTTPS, do not rely on Common Name (CN) instead of SAN; CN fallback varies by runtime and is routinely removed.

### 4.2. Wildcard Matching Table

| SAN | URL Hostname | Assessment |
| --- | --- | --- |
| `DNS:*.example.com` | `api.example.com` | Normally matches one label |
| `DNS:*.example.com` | `example.com` | Does not match the apex |
| `DNS:*.example.com` | `v1.api.example.com` | Does not match two labels |
| `DNS:*.payments.example.com` | `api.payments.example.com` | Normally matches |
| `DNS:api.example.com` | `API.example.com` | DNS hostname comparison is case-insensitive |
| `IP Address:192.0.2.20` | `https://192.0.2.20` | Matches if verifier supports IP SANs properly |

Wildcard, IDNA, and Unicode hostname rules also depend on the client verifier and CA policy. Never write custom regexes to treat a mismatched SAN as valid, and never issue overly broad wildcards unnecessarily.

### 4.3. Three Distinct Names Can Diverge

- **SNI** in ClientHello: used by the server to pick a virtual host/certificate.
- **Hostname verification**: client compares the certificate's SAN against the target hostname in its URL.
- **HTTP Host / `:authority`**: post-TLS application routing; may select a different backend route.
- **TCP IP:port**: physical transport peer, not an identity attested by the certificate.

Consequently, `openssl s_client -connect 192.0.2.20:443` without `-servername payments.example.com` often pulls the **default certificate** rather than the virtual host's certificate. Likewise, switching URLs from `https://payments.example.com` to `https://192.0.2.20` changes URL identity and triggers mismatches; preserve Host/SNI when pinning an IP.

## 5. Leaf, Intermediate, Root CA, and Trust Anchors

### 5.1. Valid Certificate Chain

~~~mermaid
flowchart TD
  L["Leaf: SAN payments.example.com, CA:FALSE"]
  I["Intermediate I: CA:TRUE, keyCertSign"]
  R["Root R: trust anchor already trusted by client"]
  L -->|"signed by"| I
  I -->|"signed by"| R
~~~

Servers normally need to **send the leaf alongside any required intermediates**, typically ordered leaf-first in a fullchain config. **Self-signed roots usually do not need to be sent** by the server because trust anchors belong in the client's store. Some clients cache intermediates or fetch them via AIA, so omitting an intermediate may break only Java or specific runtimes—still an issue worth fixing cleanly in server chain configuration.

### 5.2. Three Distinct Path Failure Patterns

~~~text
Case A: leaf only, signed by Intermediate I
  Java truststore: Root R
  Client missing I => could fail PKIX path building

Case B: leaf + Intermediate I
  Java truststore: no Root R
  => untrusted issuer/root path failure

Case C: leaf + Intermediate I
  Java truststore: Root R
  => path may pass if validity, signatures, constraints, algorithms OK
  => hostname SAN still needs checking separately
~~~

Path building does not link certificates merely by matching CN strings: it checks signatures, issuer/subject DNs, AKI/SKI, Basic Constraints, `keyCertSign`, validity periods, name constraints, trust policies, and JDK disabled-algorithm rules. Cross-signed intermediates create multiple candidate chains; a laptop and a Java container can resolve different paths.

### 5.3. Fields to Inspect on Every Certificate

| Field | Verification Purpose |
| --- | --- |
| Subject / Issuer | Names issued to / issued by; not sufficient alone without signature check |
| SHA-256 fingerprint / serial | Pinpoints the exact certificate version |
| SAN | DNS/IP identities covered by the leaf |
| NotBefore / NotAfter | Validity window relative to real client clock |
| Basic Constraints `CA:TRUE/FALSE` | Distinguishes CA certs from end-entity leafs |
| Key Usage / EKU | Authority to sign chains and serve TLS server auth |
| AKI / SKI | Aids accurate issuer chain assembly |
| Signature algorithm | Whether JDK/certpath policy accepts the algorithm |
| AIA / CRL / OCSP | Issuer fetch and revocation info; client behavior depends on policy |

If Root R is trusted yet the server's intermediate expired—or the leaf lacks `serverAuth`—re-importing Root R fixes nothing. Never disable `jdk.certpath.disabledAlgorithms` to accept banned algorithms.

## 6. Java Trust Stores: Find the Store the **Process** Actually Uses

### 6.1. Keystore vs Truststore

- **Identity keystore**: holds private keys and certificate chains for client/server identity (used in mTLS or TLS servers).
- **Truststore**: holds CA certificates / trust anchors used by the `TrustManager` to verify peers; it should not contain private keys when used solely for trusting servers.
- Common formats include **JKS** and **PKCS12**; file extension alone does not reveal actual contents or active provider.
- `Connection reset` or TCP timeouts cannot be cured by importing a CA; the truststore only engages during certificate validation.

### 6.2. Typical JSSE Trust Material Lookup Order

For standard SunJSSE / default `SSLContext` in many JDKs:

1. System property `javax.net.ssl.trustStore` if set, paired with `trustStoreType`/`trustStoreProvider` and required credentials.
2. Runtime security directory `jssecacerts` if no custom path is set and the file exists in that runtime layout.
3. Runtime `cacerts` under the `java.home` security directory; exact subdirectory varies slightly by JDK/JRE vendor and version.
4. If the application builds a **custom `TrustManager` / `SSLContext`**, or an HTTP/gRPC/Netty client library supplies its own TLS config, the default JSSE lookup order may no longer apply.

**Never assume Java uses the OS CA store or your laptop's JDK truststore.** Inside containers, `java.home` belongs to the container image. Editing `$JAVA_HOME/lib/security/cacerts` on a host VM typically does nothing for an app Pod. If `javax.net.ssl.trustStore` points to a missing or unreadable path, the process ends up without expected trust anchors—never assume silent fallback succeeds.

### 6.3. Sources of Trust Mismatch

| Observation | Candidate Cause | Verification / Disproof |
| --- | --- | --- |
| Laptop cURL passes; Java Pod fails | OS CA bundle vs Java CA store differ, or different TLS target | Check exact Pod, SNI, chain, `java.home`, CA fingerprint |
| Same code, only a new image tag fails | JDK vendor/version/root bundle and config changed | Diff JDK runtime/truststore within task-authorized files |
| New Root CA added on host, app still fails | Java Pod truststore unchanged, or `SSLContext` already initialized | Runtime properties, mounted store, restart/reload policy |
| `-Djavax.net.ssl.trustStore` configured | App uses custom store instead of default `cacerts` | `VM.system_properties`, trust manager logs |
| Root R present, PKIX still fails | Missing intermediate, wrong chain, clock/constraints/algorithms | Server chain, certpath debug, policy |
| Browser passes, Java fails | Browser OS trust/updates/intermediate cache differ | Compare trust anchors, chains, hostname from same source |
| Passes on JVM 1, fails on JVM 2 | Different image, store mount, or JDK security config | Runtime identity and CA fingerprints |

### 6.4. Do Not Guess Property Behavior From Names Alone

Common properties include `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType`, `javax.net.ssl.trustStoreProvider`, `javax.net.ssl.trustStorePassword`, and `javax.net.debug`. Security properties files also define `jdk.certpath.disabledAlgorithms` and `jdk.tls.disabledAlgorithms`, which reject weak CAs or leafs even if imported. **Never weaken security policy simply to accept a weak certificate.** Framework-specific environment variables can differ completely from raw JVM system properties.

## 7. Lock Down Source, SNI, and TLS Termination Point Before Diagnosing

### 7.1. Single Source-of-Truth Worksheet

~~~text
Incident UTC:
Affected source: app Pod/VM, namespace, service account, zone
Runtime: JVM vendor/version, java.home, client library
URL: https://payments.example.com/api/orders
DNS selected A/AAAA: 192.0.2.20:443
TCP peer: 192.0.2.20:443 (or proxy?)
Proxy/mesh: none / HTTP CONNECT / terminating gateway
SNI: payments.example.com
HTTP Host/:authority: payments.example.com
ALPN: http/1.1 or h2
mTLS: client certificate enabled? source of identity?
TLS exception full chain and time:
Observed leaf subject/SAN/issuer/fingerprint:
Observed intermediate count/subjects:
Root CA expected by PKI owner:
Actual Java trust store source:
~~~

`/api/orders` is illustrative; test against read-only GET endpoints or non-transactional sandboxes. If failures happen only against one backend IP under LB or weighted DNS routing, probe every target IP clients can select rather than one healthy instance.

### 7.2. Distinguishing TLS Termination Legs

~~~text
Browser --TLS #1--> Public LB --TLS #2 / mTLS--> Backend Java
Java client --TLS #3--> Corporate proxy/mesh --TLS #4--> External API
~~~

Running `curl` directly from a laptop tests only one path. An ingress may present the exact public certificate while internal mesh mTLS lacks an intermediate or uses another internal CA. When presented with an unfamiliar certificate, ask **"Which leg served this cert?"** before importing CAs or replacing edge certs.

### 7.3. DNS A/AAAA and IPv6

One hostname can resolve to multiple A and AAAA records. Java may pick a different address than `curl`; the IPv4 LB may hold a fresh cert while the IPv6 LB still serves an old one. Checking `dig A` alone ignores `AAAA`; log the actual selected remote IP and compare certificate fingerprints across IPv4/v6 and every LB node. DNS fixes never repair a bad chain served by an endpoint.

### 7.4. System Clocks and Revocation

Certificates define `NotBefore`/`NotAfter` in UTC; a host with clock drift can fail with `not yet valid` or `expired` even when the server chain is healthy. Verify NTP/UTC sync on the **failing source** instead of bypassing validation. Revocation checking (OCSP/CRL) depends on JSSE config, security policy, and outbound reachability—failing differently from basic PKIX path errors; inspect policy rather than disabling revocation indiscriminately.

## 8. Designing Controlled Comparison Probes

Sound probes hold constant: **URL hostname, SNI, source/zone, selected IP/port, proxy path, validation policy, and client type**. When isolating one variable, alter only that variable:

| Comparison | Held Constant | Varied | What It Tests |
| --- | --- | --- | --- |
| Right vs wrong SNI | IP:port, CA, `verify_hostname` | `-servername` | Which cert the server vhost selects |
| Hostname A vs B | IP:port, CA, server chain | `-verify_hostname` | Which names the SAN covers |
| Full vs leaf-only chain | Leaf key, Root R, URL | Does server send Intermediate I? | Whether missing intermediate causes failure |
| Java default vs custom trust | Same JVM/client/SNI/server | Effective trust anchor R | Whether the right store is active |
| Java Pod A vs Pod B | Same URL/SNI/endpoint | Runtime/store/identity | Deployment or image drift |
| IPv4 vs IPv6 | Hostname/SNI/path | Selected IP family | Per-LB endpoint cert skew |
| cURL vs Java | Same TCP peer/SNI/name | Trust policy/runtime | Never assume identical CA stores |
| Fresh vs pooled HTTP/2 channel | Hostname/backend | Connection lifecycle | Old TLS sessions vs new cert/endpoint |

**Never call `curl -k` a "fix test."** At most it separates transport/HTTP from certificate validation by stripping verification, and must be logged as **diagnostic-only / security fail**; using a lab-scoped CA file with hostname verification enabled is far cleaner.

## 9. OpenSSL `s_client`: Checking Exact SNI and Hostname

### 9.1. Full Command Against an Authorized Endpoint

~~~bash
# Replace hostname with an authorized target FQDN.
openssl s_client \
  -connect payments.example.com:443 \
  -servername payments.example.com \
  -verify_hostname payments.example.com \
  -verify_return_error \
  -showcerts \
  -brief < /dev/null
~~~

- `-connect`: TCP target. If DNS returns multiple IPs, log the chosen IP or test each explicitly.
- `-servername`: sends SNI in ClientHello; omitting it can return a default certificate.
- `-verify_hostname`: enforces OpenSSL hostname verification; **never** omit this before claiming HTTPS identity passed.
- `-verify_return_error`: exits non-zero on certificate errors rather than merely printing warnings and continuing.
- `-showcerts`: dumps the chain **sent by the server**, essential for spotting missing intermediates; note `-brief` formatting differs across versions, so omit `-brief` if you need full PEM blocks.
- `< /dev/null`: closes stdin cleanly. Inspect exit status, verification code, cert details, and negotiated protocol—never stop at seeing `CONNECTED`.

**Trust caveat:** OpenSSL uses its host/OS trust config, not necessarily the Java truststore. `Verification: OK` confirms only that path and hostname checks passed under **that trust policy**, not that Java trusts it too.

### 9.2. Pinning an IP While Preserving SNI and Hostname

~~~bash
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername payments.example.com \
  -verify_hostname payments.example.com \
  -verify_return_error \
  -showcerts < /dev/null
~~~

Substitute an authorized production target IP rather than documentation ranges. This isolates a specific LB node from **DNS round-robin** while `-servername` still picks the virtual host. Where Java must traverse an HTTP proxy, direct `s_client` follows a different network path—record that difference.

### 9.3. Testing With a Specific Lab CA File

~~~bash
# root-lab.pem is the LAB public root cert, not a private key.
openssl s_client \
  -connect lab-api.example.test:8443 \
  -servername lab-api.example.test \
  -verify_hostname lab-api.example.test \
  -CAfile root-lab.pem \
  -verify_return_error < /dev/null
~~~

When `root-lab.pem` contains the intended root and the server sends intermediates, this verifies the chain independently of OS stores. Never trust an unverified root file from an untrusted channel; verify its fingerprint out-of-band with the PKI owner.

### 9.4. Interpreting `s_client` Output Carefully

| Output / Observation | Careful Interpretation |
| --- | --- |
| `Verify return code: 0 (ok)` with required flags | Chain and hostname checks passed under OpenSSL's CA store |
| `unable to get local issuer certificate` | Client could not complete issuer path: missing intermediate or untrusted root |
| `self-signed certificate in certificate chain` | Chain hits a root/self-signed cert not trusted in that context |
| `hostname mismatch` | Leaf SAN does not match verified hostname (or wrong vhost cert) |
| `certificate has expired` | Validity failure; check UTC clock and cert dates |
| `no peer certificate available` | Handshake aborted before receiving certs; not necessarily a trust issue |
| `CONNECTED` yet verify failed | TCP opened; TLS identity/trust failed |

## 10. OpenSSL `x509`: Inspecting Leaf and Intermediate Certificates

Using PKI-provided **public cert files** in the lab or PEMs extracted safely via `s_client -showcerts`:

~~~bash
openssl x509 -in leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

openssl x509 -in leaf.pem -noout -ext subjectAltName
openssl x509 -in leaf.pem -noout -ext basicConstraints
openssl x509 -in leaf.pem -noout -ext extendedKeyUsage
openssl x509 -in intermediate.pem -noout -subject -issuer -dates
openssl x509 -in intermediate.pem -noout -ext basicConstraints
openssl x509 -in intermediate.pem -noout -ext keyUsage
~~~

Formatting and `-ext` flags vary by OpenSSL version; fall back to `openssl x509 -text -noout -in leaf.pem` if `-ext` is unsupported. You never need private keys to inspect trust paths. Public certs can still reveal internal hostnames, so handle outputs per policy.

### 10.1. Compare Real Extensions, Not Just Subject Text

~~~text
Leaf:
  subject=CN=payments.example.com
  issuer=CN=Intermediate I
  SAN=DNS:api.example.com (payments.example.com MISSING)

Intermediate I:
  subject=CN=Intermediate I
  issuer=CN=Root R
  CA:TRUE, keyCertSign

Expected URL: payments.example.com
=> Hostname failure even if issuer chain is complete and trusted.
~~~

**In practice:** Having `CN=payments.example.com` cannot rescue a leaf whose SAN lacks `payments.example.com`. If SNI B returns certificate A, inspect ingress virtual host / certificate bindings rather than stuffing unrelated domains into SANs indiscriminately.

## 11. Offline Chain Verification: Missing Intermediate vs Untrusted Root

### 11.1. Testing Lab-Provided Leaf, Intermediate, and Root

~~~bash
# Explicit trusted root plus intermediate supplied as an untrusted chain helper:
openssl verify \
  -CAfile root-lab.pem \
  -untrusted intermediate.pem \
  -verify_hostname lab-api.example.test \
  leaf.pem
~~~

`-CAfile` sets the trust anchor for **this command**, whereas `-untrusted intermediate.pem` assists path construction **without promoting the intermediate into a trust anchor**. If this passes while running the same check without `-untrusted intermediate.pem` fails (using the same CA/leaf and no cached intermediate), evidence points toward a missing intermediate—still verify **what the live server sends** via `s_client -showcerts`.

### 11.2. High-Signal Control Checks

~~~bash
# A: Root trusted, no intermediate supplied:
openssl verify -CAfile root-lab.pem \
  -verify_hostname lab-api.example.test leaf.pem

# B: Root trusted, intermediate supplied:
openssl verify -CAfile root-lab.pem \
  -untrusted intermediate.pem \
  -verify_hostname lab-api.example.test leaf.pem

# C: Same chain, deliberately wrong hostname:
openssl verify -CAfile root-lab.pem \
  -untrusted intermediate.pem \
  -verify_hostname wrong-api.example.test leaf.pem
~~~

When A fails, B passes, and C fails as designed, you cleanly separate **chain dependency** from **hostname identity** in the lab. Never cite offline `openssl verify` as proof of what production sends: inspect `-showcerts` with matching SNI and target IP. Moreover, OpenSSL path building can diverge from JSSE (CA constraints, cross-signs, disabled algorithms, revocation), so Java still requires its own test.

## 12. `keytool`: Inspecting Java Trust Stores and Fingerprints

### 12.1. Confirm the Exact Java Runtime First

~~~bash
java -version
java -XshowSettings:properties -version 2>&1
# If jcmd is authorized to attach to the running JVM:
jcmd -l
jcmd PID VM.system_properties
jcmd PID VM.command_line
~~~

Replace `PID` on the target host/container/runtime. `jcmd` outputs can contain sensitive system properties (passwords, URLs, tokens)—redact before sharing. A `java` binary on your shell `PATH` may **differ** from the runtime executing the service; capture the actual process vendor, version, and `java.home`. In distroless or JRE-only images lacking `jcmd`, use approved app instrumentation or manifests rather than demanding unrestricted root shells.

### 12.2. Listing Available CA Certificates

~~~bash
# Supported in modern JDK keytool; reads only this JDK's default cacerts.
keytool -list -cacerts

# For custom PKCS12 truststores:
keytool -list -v -keystore /approved/path/client-trust.p12 -storetype PKCS12

# Inspect one alias (read-only):
keytool -list -v -alias lab-root -keystore /approved/path/client-trust.p12 \
  -storetype PKCS12
~~~

Commands may prompt interactively for passwords. **Never pass `-storepass secret` directly on the CLI into shell history or tickets**, and do not paste full `keytool -list -v` dumps if internal CA names are sensitive. Always invoke **`keytool` from the exact target Java runtime** or inspect the process's actual custom store; listing a laptop's `cacerts` proves little.

### 12.3. Verifying Root CA Identity

Seeing an alias labeled "Root R" in `keytool -list -v` is not enough: verify its **SHA-256 fingerprint, Subject, Issuer, validity dates, and actual certificate**. Aliases are arbitrary labels, and cross-signed roots often share Subject names. **Never trust a CA purely by a familiar alias name.** For private CAs, out-of-band PKI fingerprint confirmation matters far more than CN or alias text.

### 12.4. Do Not Reflexively Import Leafs Into `cacerts`

Importing a leaf cert into global JDK `cacerts` turns an end-entity cert into a de facto trust anchor, hides missing-intermediate bugs, and complicates key rotation. The default fix when a server omits an intermediate is **fixing the fullchain on the TLS terminator**; when Java genuinely lacks an intended private CA, deploy the **trusted root/corporate CA** via a scoped, managed truststore under policy rather than editing host-wide stores or disabling verification.

## 13. JSSE Debug: Evidence Inside the Exact Java Process

### 13.1. Enable Time-Bounded Debug Only on Authorized Canaries

On a JVM with authorized config access and an approved **canary**:

~~~bash
# Example JVM flags when launching a canary; exact sub-flags vary by JDK.
java -Djavax.net.debug=ssl,handshake,trustmanager \
  -jar demo-client.jar
~~~

Some JDKs also support `certpath` or `ssl,handshake,data`; `-Djava.security.debug=certpath` exposes path-building internals on canaries when authorized. Logs are verbose and expose hostnames, cert metadata, and internals—keep them time-bounded, redacted, access-restricted, and disabled immediately after capture. Never turn on `all` or dump `SSLKEYLOGFILE`/session secrets casually in production.

### 13.2. Reading a Sample JSSE Debug Snippet

Hypothetical evidence trace:

~~~text
javax.net.ssl|DEBUG|...|ClientHello|... server_name: payments.example.com
javax.net.ssl|DEBUG|...|Certificate|... Subject: CN=api.example.com
javax.net.ssl|DEBUG|...|X509TrustManagerImpl|... trusted certificate list
javax.net.ssl|ERROR|...|Fatal (CERTIFICATE_UNKNOWN):
  java.security.cert.CertificateException:
  No subject alternative DNS name matching payments.example.com found
~~~

Formatting, ordering, and class names **vary across JDK vendors and versions**. Use the snippet above illustratively rather than matching one literal string. Always verify selected remote IP, SNI, peer certificate SANs, loaded truststore, and the full exception chain.

### 13.3. Path Building Failure

~~~text
... ValidatorException: PKIX path building failed
... SunCertPathBuilderException:
    unable to find valid certification path to requested target

Server presented:
  leaf payments.example.com (Issuer Intermediate I)
  no intermediate I

Client trust:
  Root R present; intermediate I unavailable
~~~

Seeing "leaf only" paired with "Root R present" supports a **missing intermediate**. If the server *did* supply Intermediate I and Java still failed, examine root CA presence, fingerprints, algorithm constraints, dates, revocation, and **which `SSLContext` ran**—a generic PKIX error never identifies a single cause automatically.

### 13.4. Do Not Assume JSSE Logs Apply When Using Non-JSSE Providers

Netty native OpenSSL, Conscrypt, or custom HTTP stacks can run separate trust managers and native TLS engines that emit nothing to `javax.net.debug`. When JSSE debug stays silent, inspect client library configs and logs to identify the active TLS provider rather than concluding "Java never sent ClientHello."

## 14. Java `HttpClient`: Secure Default TLS Verification Probe

### 14.1. Calling a Read-Only Endpoint

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class TlsValidationProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Supply authorized HTTPS URL");
        }
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        HttpRequest request = HttpRequest.newBuilder(URI.create(args[0]))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println("status=" + response.statusCode());
        System.out.println("protocol=" + response.version());
        // Do not print response body or credentials into diagnostics by default.
    }
}
~~~

`java.net.http.HttpClient` is available since Java 11; this example uses no insecure `SSLContext`, custom trust-all manager, or disabled hostname verifier. `BodyHandlers.ofString()` buffers the full response, suitable only for small health endpoints—enforce size caps or streaming in production. Note lifecycle APIs (like `AutoCloseable`) differ between Java 11–17 and newer releases.

### 14.2. Targeting Exact Host and DNS-Selected IP

If production fails only against backend B while a debug host resolves IP A, a passing test proves nothing against B. While `curl --resolve` pins IPs cleanly on CLI, Java `HttpClient` lacks that flag directly. To test the exact IP from an authorized sandbox, use isolated lab DNS/hosts entries or an approved custom resolver/proxy while **keeping the URL hostname and TLS verifier intact**. Never swap the URL to a raw IP literal and turn off hostname verification.

### 14.3. Anti-Patterns to Reject

~~~java
// ANTI-PATTERNS — NEVER USE IN PRODUCTION OR TO "PASS" TESTS:
// X509TrustManager accepting every certificate unconditionally.
// HostnameVerifier returning true unconditionally.
// System.setProperty("jdk.internal.httpclient.disableHostnameVerification", "true");
// Disabling revocation or disabledAlgorithms to swallow invalid chains.
~~~

These disable endpoint identity verification, invite MITM attacks, and paper over broken configs. Never copy "trust all" snippets off the Internet into production, and never request disabling verification to make tests pass. Instead, fix the **trust anchors, server chain, and SAN/SNI bindings**.

## 15. mTLS: Separating Server Trust From Client Identity

### 15.1. Two Independent Validation Directions

In mutual TLS (mTLS):
- **Java client authenticates server**: server leaf SAN matches hostname, and its issuer chain anchors in Java's truststore.
- **Server authenticates Java client**: Java presents a client certificate and private key from its identity keystore; the server validates the issuing CA, `clientAuth` EKU, identity, and policy.
- Both sides can rely on completely separate CA chains and stores, and either or both sides can fail.

### 15.2. Signals to Separate

| Signal | Where to Verify |
| --- | --- |
| Java PKIX builder fails verifying server cert | Java outbound **server trust** path |
| Peer sends TLS alert `bad_certificate` after `CertificateRequest` | Peer rejected the **client certificate** |
| Java sends empty cert despite `CertificateRequest` | KeyManager/keystore, alias, SNI/backend, client chain |
| Java client cert expired or lacks `clientAuth` | Client identity certificate policy/rotation |
| Ingress↔backend mesh mTLS fails | **Backend TLS leg** and SPIFFE/service identity, not edge cert |

Identify **who sent the alert** and at which handshake step. `s_client` run without `-cert/-key` only tests non-mTLS endpoints or fails after server cert validation once `CertificateRequest` arrives—do not confuse that with a bad server chain.

### 15.3. Authorized Lab mTLS Check

~~~bash
# Use dedicated lab client cert/key pair; keep private key restricted.
openssl s_client \
  -connect mtls.lab.example.test:8443 \
  -servername mtls.lab.example.test \
  -verify_hostname mtls.lab.example.test \
  -CAfile root-server.pem \
  -cert client.pem -key client.key \
  -verify_return_error < /dev/null
~~~

Never upload or share `client.key`, and never reuse production certs in examples. Inspect any `CertificateRequest` acceptable-CAs list, server trust policy, and client identity. Note OpenSSL passing with manual `-cert/-key` still leaves Java KeyManager/alias issues undetected—always verify with the **real Java client**.

## 16. L7 Load Balancers, CDNs, Ingress, and Single-Target Chain Skew

### 16.1. SNI Default Certificate Trap

Suppose an LB hosts multiple virtual hosts:
- `payments.example.com` → cert P, chain P.
- `api.example.com` → cert A, chain A.
- Missing or unmapped SNI → **default certificate D**.

Running `s_client -connect LB_IP:443` without `-servername` retrieves cert D normally. Replacing cert D when Java fails with SNI P is **fixing the wrong binding**—test with `-servername` set to P and inspect ingress SNI mappings.

### 16.2. Target Skew During Rolling Certificate Updates

~~~text
Same hostname payments.example.com
DNS A 192.0.2.10 -> LB-1: leaf SAN correct, full chain
DNS A 192.0.2.20 -> LB-2: leaf SAN correct, missing intermediate
DNS AAAA 2001:db8::20 -> LB-3: old default cert
Result: only some clients/timeouts show TLS handshake errors
~~~

This frequently makes TLS bugs appear intermittent. Inspect **each selected IP/target** with identical SNI, capturing leaf SHA-256 fingerprints, chain counts, and OpenSSL verification results. Never run `dig` once from a laptop and test a single random IP when Java may hit `AAAA` or another LB instance.

### 16.3. Separate Termination Points Use Separate Truststores

~~~text
External Java client --TLS #1--> Public ingress
Ingress --TLS/mTLS #2--> Internal Java backend
Backend --TLS #3--> Database or partner
~~~

External `s_client` to public ingress verifies only cert #1. If an internal Java backend hits `PKIX path building failed` calling a partner through an egress proxy, replacing the public ingress cert achieves nothing. Wherever an L7 proxy terminates and re-originates TLS, each leg carries distinct hostnames/SNIs, CA stores, and source IPs.

### 16.4. Health Checks and Certificate Rotation

Passing TCP/443 health checks proves neither HTTPS hostname verification nor chain completeness; even HTTPS probes are often configured to ignore verification. During rotations, verify backend paths, client trust rollout windows, and **overlapping old/new CA chains** on canaries. Rotating to a new root/intermediate before Java Pods update truststores causes targeted Pod/version outages.

## 17. Diagnosing Trust Mismatches Across cURL, Browsers, and Java

### 17.1. Why the Same URL Behaves Differently

- cURL uses OpenSSL, Schannel, or Secure Transport paired with OS CA bundles rather than JSSE.
- Browsers maintain proprietary stores, enterprise policies, intermediate caches, TLS inspection proxies, and DoH.
- Java apps may override trust via `-Djavax.net.ssl.trustStore`, JDK security policies, or framework `SSLContext` builders.
- Different clients may resolve different IPs, prefer IPv4 vs IPv6, send different SNI, or route via different VPNs/proxies.
- Some stacks fetch missing intermediates via AIA or cache them; Java should not be assumed to auto-fetch them across versions.
- Revocation, disabled-algorithm constraints, and path-selection heuristics differ across implementations.
- Truststore **hot reloading is not automatic**; already-initialized `SSLContext` instances keep stale anchors until recreated/restarted.

### 17.2. Controlled Cross-Client Matrix

| Source + Policy | Target / SNI | Result | Valid Inference |
| --- | --- | --- | --- |
| Laptop cURL default CA | A / right SNI | Pass | Laptop trust/path valid for A |
| Laptop `s_client` with `root.pem` | B / right SNI | Missing issuer | B omits chain or CA path differs |
| Java Pod #1 default JSSE | B / right SNI | PKIX fail | Check Pod #1 truststore and B's chain |
| Java Pod #2 same app image | B / right SNI | Pass | Compare mounts, JDK, CA, sidecar, and SNI |
| Browser behind corporate proxy | Proxy cert | Pass | Browser trusts corp proxy; origin chain still unverified |

Align at least **endpoint IP + hostname + source network path** before blaming truststores. If a laptop and Pod B traverse different proxies or inspection appliances, CA trust may not be the differing variable.

### 17.3. Custom `SSLContext` Detours

Spring Boot, `RestTemplate`, `WebClient`, Apache HttpClient, OkHttp, and gRPC Java frequently accept custom `SSLContext` or trust manager beans. If JVM properties point to truststore R while an HTTP client bean builds `SSLContext` from keystore S, updating R has zero effect. Audit client bean configs, library versions, TLS providers, hot-reload behavior, and peer cert fingerprints—never assume `javax.net.ssl.trustStore` governs every library.

## 18. Phased Triage Workflow Before Touching CAs

1. **Confirm symptom:** exact exception, nested `Caused by`, URL, request ID, and UTC timestamp.
2. **Confirm real source:** Java process, JDK/`java.home`, container/Pod/zone, DNS resolver, selected remote IP, and proxy.
3. **Verify TCP to the exact peer:** SYN/SYN-ACK; fix routing or firewalls first if TCP fails.
4. **Record SNI and HTTP Host:** identify virtual hosts, CDNs, or ingress routing.
5. **Inspect leaf and server chain:** `s_client -showcerts` using exact SNI and target IP.
6. **Check SAN and validity:** DNS/IP entries, wildcards, timestamps, and `serverAuth` EKU.
7. **Check issuer path:** leaf→intermediate(s)→root, Basic Constraints, signatures, and cross-signs.
8. **Run `openssl verify`:** use PKI owner's CAfile with hostname verification, toggling `-untrusted` intermediate.
9. **Check JVM trust identity:** `java.home`, vendor/version, truststore path/type/anchors, custom `SSLContext`, and proxy TLS.
10. **Inspect JSSE or native TLS debug:** separate chain, hostname, clock, revocation, and mTLS failures.
11. **Apply minimal fix:** fix SAN/SNI binding, server fullchain, or scoped Java trust anchor per evidence.
12. **Post-fix verification:** from the exact failing Java source, confirm verified TLS and business HTTP/gRPC success plus unchanged negative controls.

### 18.1. Framing Bounded Conclusions

"`s_client` without SNI returned the default cert" is a **bounded observation**—not proof that app traffic gets the wrong name. "Importing the root into Java made it pass" supports a trust mismatch, yet does not verify the server sends a complete chain (the anchor might differ, or the test client might skip hostname checks). Capture exact flags, identities, and timestamps before declaring root cause.

## 19. Java Runtime and Client Library Configuration Matrix

| Client / Framework | Where TLS Config Lives | Common Pitfalls |
| --- | --- | --- |
| JDK `HttpClient` / JSSE | Default `SSLContext`, JVM properties, `java.home` | Right JVM truststore, SNI/URL, JDK version |
| `HttpsURLConnection` | Default/custom `SSLSocketFactory`, `HostnameVerifier` | Overridden insecure `HostnameVerifier` |
| Apache HttpClient 4/5 | TLS strategy / socket factory, truststore / `SSLContext` | API differences across versions; per-route proxies |
| OkHttp | `sslSocketFactory`/`TrustManager`, `CertificatePinner`/`HostnameVerifier` | Pinning mismatch ≠ CA chain fault; never bypass verifier |
| Spring `RestTemplate` | Underlying request factory (JDK/Apache/OkHttp) | Spring config doesn't cover unrelated HTTP clients |
| Spring `WebClient` | Reactor Netty / Spring connector / TLS provider | Netty native OpenSSL vs JSSE trust |
| gRPC Java | Channel credentials, TLS provider, authority override | HTTP/2 channels, mTLS, authority/SNI differing from URL |
| TLS JDBC driver | JDBC URL SSL params / driver truststore | DB hostname/CA/SSL modes differ from HTTP |
| Service mesh sidecar | Envoy TLS origination / mTLS routing | JVM may never directly observe upstream cert |

`PKIX path building failed` on a TLS JDBC connection looks identical to HTTP in stacktraces, yet a passing `curl` GET proves nothing about PostgreSQL or MySQL TLS. Verify protocol-specific handshake, identity, and workload queries rather than stopping at TCP/443.

## 20. When "PKIX Failed" Is Not Just a Missing CA

### 20.1. Validity Windows and Expired Chains

- Leaf `NotBefore` lies in the future relative to the client clock → certificate not yet valid.
- Leaf or intermediate passed `NotAfter` → client rejects the chain even if the root remains valid.
- Root or cross-signed paths differ in expiry/policy across runtimes → Java and OpenSSL diverge.
- Clock drift / broken NTP on one Pod/VM → only specific client instances fail.
- Rotated leaf kept the right SAN while switching to a newer intermediate → trust path changed.

Always check `-dates` on **every cert in the chain** plus client UTC time before modifying truststores. Renewing a leaf without replacing an expired intermediate fails to restore the chain.

### 20.2. Signature Algorithms and Key Usage

Newer JDK releases block SHA-1 signatures, short RSA keys, or forbidden CA curves. Intermediates with `CA:FALSE` or lacking `keyCertSign` fail validation as issuers. Leafs missing `serverAuth` EKU fail TLS server authentication. **Never relax `jdk.certpath.disabledAlgorithms` or downgrade TLS versions to pass a lab**; coordinate with the PKI owner to reissue compliant chains.

### 20.3. Revocation, OCSP, and CRL

OCSP/CRL checks depend on JDK settings, security policies, and outbound network paths (soft-fail vs hard-fail, OCSP stapling). Subnets blocking outbound OCSP/CRL responders can trigger failures distinct from basic PKIX path faults—do not blindly disable revocation globally. Inspect certpath logs and policy, fixing reachability or stapling properly.

### 20.4. Certificate Pinning

OkHttp and custom clients may pin public keys or SPKI hashes on top of CA trust. During certificate rotations, PKIX trust passes while pin verification rejects the new key—a completely different failure from missing CA trust. Check `CertificatePinner`/pinsets and update pins via the owner safely rather than stripping pinning without risk sign-off.

### 20.5. Session Resumption and Long-Lived Sockets

Existing TLS sessions and pooled HTTP/2/gRPC channels survive certificate rotations; only **fresh connections** execute full certificate handshakes against the updated chain. Session resumption can also abbreviate handshake flights. A single fresh `s_client` test passing does not prove pooled Java channels drained cleanly—verify fresh handshakes from the **failing source** alongside business traffic and idle reconnects.

## 21. Integrated Hands-On Lab: Goals and Safe Isolation

### 21.1. Never Use Production Keys or Production CAs

This lab generates a self-signed root CA **confined strictly to an isolated lab folder**, one intermediate CA, and a leaf cert covering SAN `lab-api.example.test`. Never import lab roots into shared/production truststores, never mint public wildcards, and never commit private keys to repos. Use short lifetimes and an authorized test host with OpenSSL and JDK installed.

~~~text
LAB CA:
  Root R (private key root.key, public root.pem)
  Intermediate I (private key intermediate.key, public intermediate.pem)
  Leaf L (private key leaf.key, public leaf.pem)
  Leaf SAN=DNS:lab-api.example.test
  Root R -> signs Intermediate I -> signs Leaf L

LAB SERVER:
  TLS on 127.0.0.1:8443
  Variant 1: leaf only (missing intermediate)
  Variant 2: leaf + intermediate (proper chain)

LAB CLIENTS:
  OpenSSL s_client trusted root.pem
  Java HTTPS client with default JDK trust (no R) or scoped lab truststore (has R)
~~~

Treat generated private keys as **sensitive secrets** even in a lab. Work on an authorized host with tight file permissions, exclude private keys from submissions unless required, and purge lab artifacts afterward. Commands below target **Bash on Linux/macOS** rather than Windows PowerShell 5.1; on Windows, run inside WSL or a compatible Bash shell.

### 21.2. Target Result Matrix Before Execution

| Test | Server Chain | Client Trust | Hostname Verify | Expected |
| --- | --- | --- | --- | --- |
| LAB-A | leaf + intermediate | Root R | `lab-api.example.test` | Pass |
| LAB-B | leaf + intermediate | Root R | `wrong-api.example.test` | Name mismatch |
| LAB-C | leaf only | Root R | `lab-api.example.test` | May fail path (no intermediate) |
| LAB-D | leaf + intermediate | Java default without R | `lab-api.example.test` | PKIX/trust fail |
| LAB-E | leaf + intermediate | Java scoped store with R | `lab-api.example.test` | Pass |
| LAB-F | leaf + intermediate | Java scoped store with R | wrong name | Name mismatch |

Outcomes depend on runtime version and CA state: if someone previously polluted the default JDK truststore with the lab root, LAB-D will not prove CA absence. In LAB-C, if a client caches Intermediate I or fetches AIA, it may still pass—document exact environment behavior and confirm via `s_client -showcerts`. **Never weaken security controls to force tests to pass or fail**; swap trust inputs cleanly in the lab.

## 22. Lab Part 1: Creating Short-Lived Root and Intermediate CAs

### 22.1. Generate a Short-Lived Root CA

~~~bash
# Run inside an isolated authorized lab folder; OpenSSL 1.1.1+/3.x.
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -days 7 \
  -subj "/CN=Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:1" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -keyout root.key -out root.pem

# Inspect public root only; never print private keys.
openssl x509 -in root.pem -noout -subject -issuer -dates -fingerprint -sha256
openssl x509 -in root.pem -noout -ext basicConstraints
~~~

`-nodes` writes unencrypted private keys **strictly for isolated lab use** with `umask 077`; production PKI requires HSM/key protection and formal approval. Adjust flags only per your OpenSSL version's warnings—never modify production JDKs to accommodate lab tooling.

### 22.2. Generate and Sign the Intermediate CA

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout intermediate.key -out intermediate.csr \
  -subj "/CN=Lab Intermediate CA"

# Intermediate CA extension config, lab only:
cat > intermediate.ext <<'EOF'
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF

openssl x509 -req -in intermediate.csr \
  -CA root.pem -CAkey root.key -CAcreateserial \
  -days 5 -sha256 \
  -extfile intermediate.ext -out intermediate.pem
~~~

This OpenSSL signing flow is **lab-only**, not an enterprise PKI workflow. `-CAcreateserial` creates a local serial tracker file in the lab directory; never use ad-hoc serial files for production issuance. Safeguard `root.key` and `intermediate.key` and keep them out of version control.

### 22.3. Inspect the Intermediate and Path

~~~bash
openssl x509 -in intermediate.pem -noout \
  -subject -issuer -dates -fingerprint -sha256
openssl x509 -in intermediate.pem -noout -ext basicConstraints
openssl x509 -in intermediate.pem -noout -ext keyUsage

openssl verify -CAfile root.pem intermediate.pem
~~~

Expected lab result: subject `Lab Intermediate CA`, issuer `Lab Root CA`, `CA:TRUE`, `keyCertSign`, and `verify` returning `OK`. If any check fails, **stop** and fix extensions before issuing a leaf under broken CA constraints.

## 23. Lab Part 2: Issuing a SAN-Compliant Leaf and Running the TLS Server

### 23.1. Issue the Leaf Certificate

~~~bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout leaf.key -out leaf.csr \
  -subj "/CN=lab-api.example.test"

cat > leaf.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:lab-api.example.test,DNS:alt.lab-api.example.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF

openssl x509 -req -in leaf.csr \
  -CA intermediate.pem -CAkey intermediate.key -CAcreateserial \
  -days 2 -sha256 \
  -extfile leaf.ext -out leaf.pem

openssl x509 -in leaf.pem -noout -subject -issuer -dates
openssl x509 -in leaf.pem -noout -ext subjectAltName
~~~

If `leaf.pem` lacks the expected SAN, **never fall back on CN**; inspect `leaf.ext`, CSR/CA signing, and OpenSSL options and reissue cleanly. Protect `leaf.key` as a secret; production key rotation and CA issuance belong to designated owners.

### 23.2. Verify the Chain Offline Before Starting the Server

~~~bash
openssl verify -CAfile root.pem \
  -untrusted intermediate.pem \
  -verify_hostname lab-api.example.test leaf.pem

openssl verify -CAfile root.pem \
  -untrusted intermediate.pem \
  -verify_hostname wrong-api.example.test leaf.pem
~~~

Expect the first to pass and the second to fail hostname verification. Omitting `-verify_hostname` checks only issuer chaining while **skipping HTTPS identity verification**—a classic test flaw.

### 23.3. Start the Server With the Full Intermediate Chain

~~~bash
# Separate lab terminal. -cert_chain works on OpenSSL 3.x / compatible versions.
openssl s_server \
  -accept 127.0.0.1:8443 \
  -cert leaf.pem -key leaf.key \
  -cert_chain intermediate.pem \
  -www
~~~

If your lab OpenSSL build lacks `-cert_chain`, inspect `openssl s_server -help` or use a test TLS server accepting a concatenated fullchain PEM (leaf + intermediate) rather than assuming identical CLI flags. Bind strictly to **loopback**, never `0.0.0.0` needlessly, and never expose self-signed TLS lab servers on production hosts or the public Internet.

### 23.4. Test Full Chain, SNI, and Hostname

From a second terminal on the same lab host:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername lab-api.example.test \
  -verify_hostname lab-api.example.test \
  -CAfile root.pem \
  -verify_return_error -showcerts < /dev/null

# Test wrong hostname against the exact same server/CA:
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername lab-api.example.test \
  -verify_hostname wrong-api.example.test \
  -CAfile root.pem \
  -verify_return_error < /dev/null
~~~

The first command verifies both chain and name; the second forces a deliberate mismatch. Keep SNI set to `lab-api.example.test` during the mismatch test so **only one variable changes**—changing SNI simultaneously could swap the server's certificate and invalidate the comparison.

### 23.5. Create the Missing-Intermediate Variant

Stop the lab server (`Ctrl+C` in its terminal) and relaunch **without** `-cert_chain`:

~~~bash
openssl s_server -accept 127.0.0.1:8443 \
  -cert leaf.pem -key leaf.key -www
~~~

Re-run Section 23.4 with `-CAfile root.pem` and **no Intermediate I in the client trust context**. In a clean lab environment, verification typically fails with `unable to get local issuer certificate`. If it still succeeds, check cached intermediates, local stores, or OpenSSL chain settings and **record actual results** without altering output to match predictions. Verify via `-showcerts` that the server returned only the leaf without Intermediate I.

As a control check, restart the fullchain server and re-run; passing under the exact same URL/CA while the leaf-only variant fails provides strong evidence that **omitting the intermediate** caused the break.

## 24. Lab Part 3: Java Trust Store and Process-Matched Testing

### 24.1. Build a **Lab-Only** Truststore Containing the Public Root Cert

~~~bash
# Execute strictly inside your approved LAB directory.
keytool -importcert -alias lab-root -file root.pem \
  -keystore lab-trust.p12 -storetype PKCS12

# keytool prompts interactively; never hardcode passwords in commands or history.
keytool -list -v -alias lab-root \
  -keystore lab-trust.p12 -storetype PKCS12
~~~

When importing, confirm the SHA-256 fingerprint of your generated root CA at the prompt. Never paste passwords into chat, logs, or source control, and never import `root.key` or `leaf.key` (those are private keys). In real CI/containers, inject secrets via approved secret managers rather than plaintext JVM flags visible in `ps`.

### 24.2. Controlled Java HTTPS Client Without Verification Bypasses

The Java 11+ snippet below can be saved as `LabClient.java` **in your lab workspace**. It reads the truststore password interactively instead of hardcoding it, builds a `TrustManagerFactory` and `SSLContext` trusting Root R, and queries an authorized URL:

~~~java
import java.io.Console;
import java.io.FileInputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class LabClient {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: LabClient truststore.p12 https://lab-api.example.test:8443/");
        }
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                "Run interactively in lab or use an approved secret manager");
        }
        char[] password = console.readPassword("Truststore password: ");
        try {
            KeyStore store = KeyStore.getInstance("PKCS12");
            try (FileInputStream in = new FileInputStream(args[0])) {
                store.load(in, password);
            }
            TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(store);

            SSLContext context = SSLContext.getInstance("TLS");
            context.init(null, tmf.getTrustManagers(), new SecureRandom());

            HttpClient client = HttpClient.newBuilder()
                    .sslContext(context)
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();
            HttpRequest req = HttpRequest.newBuilder(URI.create(args[1]))
                    .timeout(Duration.ofSeconds(10))
                    .GET().build();
            HttpResponse<String> response =
                    client.send(req, HttpResponse.BodyHandlers.ofString());
            System.out.println("HTTP status=" + response.statusCode());
        } finally {
            java.util.Arrays.fill(password, '\0');
        }
    }
}
~~~

**Important:** Keep the Java URL at `https://lab-api.example.test:8443/` so HTTPS hostname verification validates the SAN properly. Since the lab server listens only on `127.0.0.1`, use an authorized, reversible **lab name-resolution mapping** (such as an isolated sandbox hosts entry or lab DNS). Changing the URL to `https://127.0.0.1:8443/` **should rightly fail** because the leaf has no `127.0.0.1` IP SAN. Never disable hostname verification; if no safe lab name mapping is permitted, use OpenSSL `-connect 127.0.0.1 -verify_hostname lab-api.example.test` for the hostname demo and note that the Java hostname step was skipped.

### 24.3. Java Test Scenarios

1. **Full chain** server, `lab-trust.p12` containing Root R, URL `lab-api.example.test` → expect TLS pass and HTTP response (given proper local DNS/port mapping).
2. **Leaf-only** server with same truststore/URL → PKIX failure due to missing intermediate.
3. Full chain server with Java using **default JDK trust** (without Root R) → expect PKIX failure.
4. Full chain server + `lab-trust.p12` using URL **wrong-api.example.test** mapped to the same IP → hostname verification failure.
5. Repeat with bounded JSSE debug `ssl,handshake,trustmanager`, logging chain, SAN, trust anchor, and exact exception class.

Execute all tests on the **same Java runtime, source, and hostname-to-IP mapping**, altering one variable per run. If your production app uses Netty native TLS or a custom hostname verifier, this `HttpClient` probe does **not** mimic that stack—test with the target provider too.

### 24.4. Lab Completion Criteria

- Produce a table of all 5+ test results recording exact exit codes and exception classes rather than bare "pass/fail."
- Separate `wrong hostname` failing despite complete chain and trusted root.
- Separate `missing intermediate` failing despite trusted root.
- Separate `untrusted root` failing despite complete server chain.
- Include `s_client -showcerts` for leaf-only vs fullchain plus Root R's SHA-256 fingerprint.
- Zero leaf imports into global truststores and zero hostname verification bypasses.
- All truststore edits confined strictly to the **lab**, leaving global/production `cacerts` untouched.
- Note whether AIA/cached intermediates allowed LAB-C to pass and explain how `-showcerts` still proves the server omitted the intermediate.

## 25. Case A — DNS Cutover to New LB Serves Default Certificate Due to Missing SNI

**Hypothetical context:** 10% of Java clients throw `No subject alternative DNS name matching payments.example.com found`, while office browsers pass. The service moved onto a shared LB serving two virtual hosts; some health probes or legacy custom Java clients omit SNI.

~~~text
LB virtual hosts:
  SNI payments.example.com -> cert P, SAN=payments.example.com
  SNI api.example.com      -> cert A, SAN=api.example.com
  no/mismatched SNI        -> default cert D, SAN=default.example.com

Observed:
  Client Java #1 SNI payments.example.com -> cert P, verified HTTPS 200
  Client Java #2 no SNI -> cert D, hostname verifier rejects
  openssl s_client without -servername -> cert D
  openssl s_client with -servername payments.example.com -> cert P
~~~

**Hypothesis to check:** That client or intermediary omits ClientHello SNI, triggering the LB default certificate. Do not declare cert P broken solely because a no-SNI test saw cert D.

**What to measure:** Source Java process and library version, actual selected LB IP, ClientHello SNI in authorized endpoint logs/JSSE debug, LB vhost bindings, and leaf SAN/fingerprint with vs without `-servername`. Confirm the URL hostname checked by Java's verifier; an HTTP `Host` header **does not substitute** for ClientHello SNI.

**Minimal fix:** Configure TLS/SNI on the client/proxy leg or bind the appropriate vhost/cert; if a legacy client genuinely cannot emit SNI, perform an architectural and security review instead of disabling hostname verification or minting an overly broad wildcard cert.

**Post-change check:** Affected Java Pod/client sends expected SNI, receives cert P with matching SAN, passes OpenSSL verification and business GETs, while unrelated vhosts and unknown hostnames stay isolated/rejected.

## 26. Case B — New CNAME Alias Fails Because Leaf SAN Lacks the Alias

**Hypothetical context:** The team points `payments.example.com` as a CNAME to `api-gw.example.net`. TCP/TLS against `api-gw.example.net` works fine, yet Java apps calling `https://payments.example.com` fail with hostname mismatch.

~~~text
DNS:
  payments.example.com CNAME api-gw.example.net
  api-gw.example.net A 192.0.2.20

Java URL:
  https://payments.example.com/api/read

Server leaf:
  Subject CN=api-gw.example.net
  SAN DNS:api-gw.example.net
  SAN DNS:payments.example.com MISSING

Tests:
  -verify_hostname api-gw.example.net -> chain/name pass
  -verify_hostname payments.example.com -> mismatch
~~~

**Analysis:** A DNS CNAME handles resolution/routing, **never certificate identity delegation**. The target certificate's SAN must list `payments.example.com`, and Host/SNI must align across proxy policy. Importing Root CAs cannot cure a missing SAN.

**Verification:** Inspect leaf SAN with the app's real SNI, test pinned IP via `s_client -connect IP:443 -servername payments.example.com -verify_hostname payments.example.com`, and check LB vhost bindings (the gateway might hold the alias cert yet still return the default cert if SNI mapping is missing).

**Fix:** Have the PKI owner issue a cert including the required DNS SANs and configure ingress SNI bindings—never turn off hostname verification or hardcode raw IPs in app URLs. If the intended architecture mandates migrating clients to the canonical target URL, update URLs/service discovery under review and verify redirects, Host headers, and auth.

**Post-change check:** Java calls to the alias URL verify TLS and complete business HTTP traffic, existing SAN names continue working, unauthorized hostnames still fail, and no global verification bypasses exist.

## 27. Case C — Only the Second Load Balancer Forgot to Send the Intermediate

**Hypothetical context:** DNS for `payments.example.com` returns two A records pointing to LB-A and LB-B. Both hold the exact same SAN leaf issued by Intermediate I, yet LB-B loads `leaf.pem` instead of `fullchain.pem`. Java encounters `PKIX path building failed` on ~15% of new TLS connections, while browsers often succeed via cached intermediates or AIA.

~~~text
LB-A 192.0.2.10:
  s_client -showcerts -> leaf + Intermediate I
  -CAfile root-R.pem -verify_hostname payments.example.com -> OK

LB-B 192.0.2.20:
  s_client -showcerts -> leaf only
  -CAfile root-R.pem -verify_hostname payments.example.com -> issuer/path error

Java trust store:
  Root R fingerprint present
  No Intermediate I cached or available in path builder
  selected remote IP on failing attempts = 192.0.2.20
~~~

**Analysis:** Missing intermediate on **one specific TLS terminator**, not a missing root across Java. `PKIX path building failed` alone cannot prove a missing intermediate, whereas comparing `-showcerts` across LB-A vs LB-B with matching Root R trust and selected remote IP gives decisive evidence.

**Verification:** Hold source, port, Host, and SNI constant while pinning LB-A and LB-B with OpenSSL or `curl --resolve`, checking leaf/issuer/chain depth, Root R fingerprint in the target JVM, weighted DNS traffic distribution, and request IDs. Never use `curl -k` to call LB-B healthy.

**Fix:** Update LB-B's TLS terminator config to serve leaf + Intermediate I in proper order and reload gracefully. Never import the intermediate into global Java `cacerts` as a permanent workaround when the terminator owner can fix the served chain.

**Post-change check:** Both LB-A and LB-B pass `openssl verify`, Java PKIX errors drop to zero across previously failing Pods, business HTTP succeeds, and every IPv4/IPv6 LB node matches chain and fingerprint checks.

## 28. Case D — Java Container Uses Old JDK `cacerts` Even After Host/cURL Updates

**Hypothetical context:** An internal API rotates to private Root R2. The host Linux OS CA bundle updates cleanly and host `curl` passes, yet an older Java 17 container image still trusts only Root R1. Pod logs show `unable to find valid certification path` even though the server presents full leaf + Intermediate R2-I.

~~~text
Host:
  curl with OS CA store -> HTTPS 200, verify OK

Java Pod:
  java.home=/opt/java/openjdk (inside container)
  custom/default trust store fingerprint set -> Root R2 absent
  server chain leaf + R2-I supplied, SAN correct
  SSLHandshakeException -> PKIX path building failed

Another Pod built with new image:
  Root R2 trusted -> HTTPS 200
~~~

**Analysis:** Trust anchor mismatch between the **OS CA bundle** and the **container's JDK runtime**, not hostname mismatch or missing intermediate. Confirm the exact Pod JDK, effective truststore, container image digest, volume mounts, custom `SSLContext`, and Root R2 fingerprint rather than trusting host files.

**Minimal fix:** Verify Root R2's fingerprint out-of-band with PKI/security, roll out the anchor to a **scoped Java client truststore or base image** maintaining R1/R2 overlap during CA migration—never mutate host-wide CAs or import leaf certs into global JDKs for unrelated apps. If `SSLContext` initializes once at boot, restart/roll canaries gracefully.

**Post-change check:** New-image Java Pods verify R2, pass SAN/TLS/HTTP business probes, retire R1 on schedule without breaking unrelated origins, and still fail untrusted test certs.

## 29. Case E — JVM Truststore Property Set Properly, Yet App Uses a Custom `SSLContext`

**Hypothetical context:** SRE mounts `client-trust.p12` containing corporate Root R and passes `-Djavax.net.ssl.trustStore` in JVM flags. In that same JVM, a JDK `HttpClient` check passes, yet Spring `WebClient` using Reactor Netty native TLS fails outbound verification.

~~~text
JVM system properties:
  javax.net.ssl.trustStore=/etc/certs/client-trust.p12
  javax.net.ssl.trustStoreType=PKCS12

Client A:
  JDK HttpClient, default JSSE SSLContext
  HTTPS verification -> PASS

Client B:
  Reactor Netty WebClient bean
  Application configured separate SslContextBuilder with old CA bundle
  Selected peer/SNI same origin
  Certificate validation -> FAIL
~~~

**Analysis:** JVM system properties do not automatically govern custom `SSLContext` instances. Netty native OpenSSL and custom trust managers often ignore `javax.net.ssl.trustStore` and bypass JSSE debug logs completely. Still verify both clients hit the exact same IP/proxy/SNI before blaming the client bean.

**Evidence:** Inspect WebClient connector and client-factory config, TLS provider/version, selected IP/SNI, peer chain fingerprint, JDK flags, and bean trust material; test both clients inside the same Pod/namespace against the same URI. Never assume a `PKIX` stacktrace from one client library explains another library's TLS config.

**Fix:** Wire the **specific client bean's** TLS builder to the approved scoped CA bundle per service policy without changing global truststores for other workloads. Sync CA rotations with `SslContext` reload lifecycles and secure secret mounts. Never swap in `InsecureTrustManagerFactory` or custom trust-all managers.

**Post-change check:** Production `WebClient` passes verified HTTPS and business responses, `HttpClient` keeps passing, untrusted/wrong-name certs fail negative tests, and no regressions follow the TLS config change.

## 30. Case F — mTLS Server Rejects Client Cert, Misdiagnosed as Java Distrusting Server

**Hypothetical context:** A Java service calls `https://mtls.partner.example.com`. The server leaf has the right SAN and chains cleanly to a root Java trusts. Handshakes still fail, with client logs printing `Received fatal alert: bad_certificate`. Someone proposes adding the server's root CA again even though it is already present.

~~~text
Client verifies server chain:
  leaf + intermediate, trusted Root R
  SAN mtls.partner.example.com correct

Server sends CertificateRequest:
  Request client TLS certificate

Java:
  configured identity keystore missing expected alias/private key
  or client cert expired / no clientAuth EKU
  server rejects client identity
  fatal alert: bad_certificate / certificate_required (version dependent)
~~~

**Analysis:** Failure sits on the **client→server authentication leg**, not server cert verification by Java. Identify who emitted the alert, inspect `CertificateRequest`/`Certificate`/`CertificateVerify`, and check client identity. (If Java had thrown local PKIX *before* `CertificateRequest`, investigate server trust instead—never diagnose from `"bad_certificate"` alone.)

**Verification:** Test mTLS from the right client identity keystore/alias in lab, check client cert validity, `clientAuth` EKU, and issuer, review server acceptable CAs/policy, and enable bounded JSSE keymanager debug. Never copy production client private keys onto unauthorized laptops.

**Fix:** Provision or rotate the authorized client identity chain and private key via the approved secret manager per PKI owner; fix KeyManager alias selection or update server client-CA trust if policy permits. Never disable server verification or relax mTLS requirements to hide failures.

**Post-change check:** Authorized Java client passes mTLS and business HTTP checks; missing or invalid client certs still get rejected; keys and logs stay protected.

## 31. Case G — IPv4 LB Holds Current Certificate While IPv6 LB Holds Old Certificate

**Hypothetical context:** DNS `payments.example.com` publishes both A and AAAA records. Dual-stack Java clients pick IPv6 per policy, where the IPv6 LB still serves a stale certificate after rotation; `curl` from an IPv4-only laptop passes.

~~~text
DNS:
  A    192.0.2.20 -> LB v4: SAN payments.example.com, full chain R2
  AAAA 2001:db8::20 -> LB v6: SAN old-payments.example.com, chain R1

Client A (IPv4):
  selected IP=192.0.2.20, TLS verified, HTTP 200

Client B (dual-stack):
  selected IP=2001:db8::20, TLS hostname mismatch
  occasionally falls back to IPv4 depending on client behavior
~~~

**Analysis:** "Intermittent" TLS failures caused by **endpoint family selection**, not DNS cache corruption or missing Java CAs. If the stale IPv6 LB cert carried a matching SAN chained to a retired Root R1, the error shifts from SAN mismatch to PKIX failure. Inspect cert fingerprints, SNI, and actual remote IPs across both address families.

**Verification:** Check `dig A`/`dig AAAA` from the client network, test `curl -4` vs `curl -6` with verification, run `openssl s_client -connect [IPv6]:443 -servername payments.example.com -verify_hostname payments.example.com` per OpenSSL syntax, and audit LB target configs/health. If IPv6 TCP fails first, repair routing/ACLs before touching certs.

**Fix:** Deploy the matching certificate chain consistently across both IPv4 and IPv6 TLS terminators (or perform a controlled AAAA rollback if dual-stack isn't supported yet). Never disable IPv6 fleet-wide or turn off Java verification to hide inconsistent rotation.

**Post-change check:** Dual-stack Java clients in the affected zone pass verified HTTPS across both A and AAAA per policy, remote IPs/families are logged, business responses pass, and negative controls stay intact.

## 32. Case H — Trust Anchor Exists Yet Expired Intermediate or Policy Blocks Validation

**Hypothetical context:** A Java container trusts Root R, and the server delivers leaf→Intermediate I→R with a valid SAN. After a JDK security patch, specific Pods throw path validation failures. Checking `keytool -list` shows Root R, prompting claims of a "JDK bug."

~~~text
Server leaf:
  SAN payments.example.com
  valid until next month
  EKU serverAuth

Intermediate I:
  validity expired yesterday
  or signature algorithm disabled by newer JDK policy
  or keyUsage/basicConstraints inappropriate

Java runtimes:
  Image v1 JDK older policy may accept a different path
  Image v2 JDK newer policy rejects invalid chain
  Truststore root R present in both images
~~~

**Analysis:** **Having Root R present** is only one requirement. PKIX validation also checks intermediate signatures, expiry dates, constraints, signature algorithms, and policy—sometimes older JDKs traversed an alternate cross-signed path. Never import the leaf or relax `jdk.certpath.disabledAlgorithms`/clock validation.

**Verification:** Inspect `-dates`, fingerprint, issuer, `BasicConstraints`, `keyUsage`, and `signatureAlgorithm` on every cert; run `openssl verify -CAfile root -untrusted intermediate -verify_hostname`; collect Java certpath debug checking JDK policy/constraints. Check UTC/NTP on the client for clock drift, and isolate OCSP/CRL network errors rather than assuming expiry.

**Fix:** Have the PKI owner deploy a valid, compliant chain using a non-expired intermediate and approved algorithms, coordinating root/chain rollover and approved JVM truststore updates if required. Never disable verification or roll back clocks.

**Post-change check:** Both older and newer JDK Pods validate the fresh chain and hostname, business HTTPS works, supported clients keep working during rollout, and expired/wrong-name/untrusted certs remain rejected.

## 33. Thirty Self-Check Exercises With Answers

### Exercise 1 — TLS Fails After TCP Connect

Java opens TCP to `192.0.2.20:443`, sends ClientHello, and throws `SSLHandshakeException`. Can you claim the firewall blocked TCP SYN?

**Answer:** No. The TCP handshake succeeded for that 5-tuple. Check SNI, server certificate, chain/trust manager, TLS protocol/mTLS, and the nested exception cause before blaming routing without packet evidence.

### Exercise 2 — Are SNI and SAN the Same Thing?

The client sends SNI `payments.example.com`, yet receives a leaf whose SAN contains only `api.example.com`. Since SNI matched, must hostname verification pass?

**Answer:** No. SNI helps the server pick a cert, whereas the client still enforces that the leaf's SAN covers `payments.example.com`. Either the LB binding is wrong or the leaf omits the name.

### Exercise 3 — OpenSSL Without SNI

`openssl s_client -connect IP:443` displays default cert `default.example.com`. Have you proven `https://payments.example.com` gets the wrong certificate?

**Answer:** Not yet. Re-run with `-servername payments.example.com -verify_hostname payments.example.com -verify_return_error` and check the SAN/fingerprint returned from that exact IP.

### Exercise 4 — CN Matches, SAN Does Not

A leaf sets `CN=payments.example.com` while its SAN lists only `DNS:api.example.com`. Should we rely on CN so Java accepts it?

**Answer:** No. Modern HTTPS requires matching SANs; reissue the certificate with the URL hostname in the DNS SAN and fix vhost bindings instead of relying on CN fallbacks.

### Exercise 5 — Single-Label Wildcards

Does `DNS:*.example.com` match `a.b.example.com` or `example.com`?

**Answer:** Typically no; single-label wildcards match `api.example.com` rather than the bare apex or multi-level subdomains. Follow real verifier/CA rules and issue exact SANs.

### Exercise 6 — Literal IP URL

A leaf holds `DNS:payments.example.com` with no IP SAN. `curl https://192.0.2.20/` fails hostname verification. Should we add `-k`?

**Answer:** No. Test HTTPS with the hostname URL using `--resolve payments.example.com:443:192.0.2.20` to keep SNI and hostname verification active. Only add IP SANs if the real design uses literal IP URLs and PKI permits it.

### Exercise 7 — CNAME to Another Hostname

`payments.example.com` is a CNAME to `edge.example.net`, whose certificate lists only `DNS:edge.example.net`. Will Java calling `https://payments.example.com` accept it?

**Answer:** No. A CNAME does not confer SAN identity onto the alias. Include `payments.example.com` in the cert SAN or transition URLs via an approved architecture change—never disable verification.

### Exercise 8 — What Is a Full Chain?

A leaf is signed by Intermediate I, which is signed by Root R. What should the server normally send during TLS?

**Answer:** Leaf plus required Intermediate I; the root trust anchor sits on the client and typically need not be transmitted. The client must still trust Root R, and dates/constraints must pass.

### Exercise 9 — Missing Intermediate With Trusted Root

Java trusts Root R, the server sends only a leaf issued by I, and the client lacks I locally. What can trigger `PKIX path building failed`?

**Answer:** A missing intermediate preventing path construction. Inspect `s_client -showcerts` with proper SNI/IP and test offline with `openssl verify -CAfile R -untrusted I -verify_hostname`; fix the fullchain on the server first.

### Exercise 10 — Full Chain Yet Java Still Fails

The server sends leaf + I, OpenSSL passes with Root R, yet the Java app still throws PKIX failure. Is a JDK bug guaranteed?

**Answer:** No. Verify the live process's JDK/truststore, custom `SSLContext` or proxies, Root R fingerprint, JDK algorithm constraints, dates/revocation, and what chain Java actually received.

### Exercise 11 — OpenSSL Missing `-verify_hostname`

`openssl s_client -connect host:443 -CAfile root.pem -verify_return_error` returns verification OK. Does that prove the cert SAN matches the application URL?

**Answer:** Not necessarily. You must supply `-verify_hostname expected-host` and matching `-servername`, or use an HTTPS client enforcing hostname verification.

### Exercise 12 — What Does `CONNECTED` Mean?

`s_client` prints `CONNECTED(00000003)` followed by `unable to get local issuer certificate`. Was TLS fully verified?

**Answer:** No. `CONNECTED` means TCP opened; issuer path validation failed. Check exit status, verify return code, chain, and trust anchors.

### Exercise 13 — `-CAfile` vs `-untrusted`

In `openssl verify -CAfile root.pem -untrusted intermediate.pem leaf.pem`, does the intermediate become a trust anchor?

**Answer:** Not by default. `-untrusted` supplies intermediate path candidates, whereas `-CAfile` sets trusted anchors. Still add `-verify_hostname` for name checking.

### Exercise 14 — Browser Passes, Java Fails

A laptop browser loads the URL cleanly while a Java Pod fails PKIX. Name three variables to compare before editing CAs.

**Answer:** (1) Whether source path, selected IP, SNI, and proxy differ; (2) the Pod's actual `java.home` and effective truststore anchors; (3) intermediate availability, AIA fetching, and path policies. Browser success proves nothing about Pod truststores.

### Exercise 15 — Keytool on a Laptop

`keytool -list -cacerts` on your laptop includes Root R, yet the Java Pod fails. Does that prove Root R sits in the Pod?

**Answer:** No. Inspect the exact JDK vendor, `java.home`, truststore inside the **Pod/process**, any custom `SSLContext`, and CA SHA-256 fingerprints. A laptop JDK never represents production containers.

### Exercise 16 — Matching Alias Name, Different Fingerprint

The truststore has an alias named `corp-root`, yet PKI says the new Root R has a different fingerprint. Do you already have the right Root R?

**Answer:** No. Aliases are arbitrary labels; inspect Subject, SHA-256 fingerprint, issuer, and cert details confirmed out-of-band by PKI instead of trusting alias names.

### Exercise 17 — Importing Leaf to Silence PKIX

An engineer wants to import a production leaf into global `cacerts`. Why should this not be the default fix?

**Answer:** It promotes an endpoint cert into a JVM-wide trust anchor, breaks cleanly during leaf rotation, and masks server missing-intermediate or untrusted-root bugs. Fix the server fullchain or deploy a scoped root CA per PKI policy.

### Exercise 18 — Custom Java `SSLContext`

JVM flags point to `client-trust.p12`, yet Netty `WebClient` constructs its `TrustManager` from another file. Will updating the file referenced by JVM properties fix `WebClient`?

**Answer:** No. Identify `WebClient`'s actual TLS provider and `SSLContext`, update its scoped trust configuration (never trust-all), and verify identical IP/SNI to rule out other variables.

### Exercise 19 — mTLS `bad_certificate`

The server leaf SAN is valid and Java trusts the server chain, yet the server sends `bad_certificate` after `CertificateRequest`. Where should you look?

**Answer:** The server is likely rejecting the **client certificate**: check identity keystore/alias, private key, client cert expiry, `clientAuth` EKU, and server CA trust policy. Confirm who sent the alert and review the full handshake before touching server CAs.

### Exercise 20 — Certificate Outside Validity Dates

A certificate's `NotBefore` starts tomorrow while the client clock sits on accurate UTC today. Root R is trusted. Should TLS pass?

**Answer:** No; the leaf is not valid yet. Coordinate with PKI to deploy a valid certificate or fix rotation scheduling—never turn back client clocks to bypass validity.

### Exercise 21 — Intermediate With `CA:FALSE`

A certificate signing a leaf carries Basic Constraints `CA:FALSE`. Can validation succeed as long as Root R is trusted?

**Answer:** No. Non-CA certificates cannot act as valid intermediate CAs in a PKIX path; reissue with `CA:TRUE` and `keyCertSign` rather than importing the leaf to work around it.

### Exercise 22 — Key Usage / EKU

A leaf configured exclusively with `extendedKeyUsage=clientAuth` is deployed as a TLS server cert. Is trusting the root enough?

**Answer:** No. Clients reject purpose mismatches; the server leaf requires `serverAuth` and proper key usage per TLS policy. Never relax policy checks to accept it.

### Exercise 23 — JDK Upgrade Triggers Certpath Failure

After upgrading the JDK, a chain signed with a weak signature algorithm gets rejected. What is the proper fix?

**Answer:** Check `jdk.certpath.disabledAlgorithms` and the active chain, then have PKI reissue using supported algorithms rather than removing algorithm restrictions permanently.

### Exercise 24 — Revocation

TLS fails only inside a subnet blocked from reaching an OCSP/CRL responder. Should we disable revocation checks fleet-wide?

**Answer:** No. Inspect revocation policy, responder URL, DNS/TCP/proxy reachability, and soft-fail/hard-fail behavior, fixing connectivity or PKI stapling with the owner. Never assume every JSSE client enforces identical revocation defaults.

### Exercise 25 — IPv4/v6 Certificate Skew

`curl -4` succeeds with verified 200, while dual-stack Java connects over AAAA and throws hostname mismatch. What should you inspect?

**Answer:** Actual selected IPv6 address, SNI, leaf SAN/fingerprint/chain on the IPv6 terminator, and routing—never take IPv4 TLS success as proof for IPv6. Fix deployment/binding on the stale target.

### Exercise 26 — One LB Omits Intermediate

LB-A serves leaf + I while LB-B serves leaf only; Java errors happen only against LB-B's IP. What should be fixed?

**Answer:** Reconfigure TLS terminator LB-B to serve the full leaf + intermediate I chain, then test both LB-A and LB-B with matching SNI, CA root, and hostname—never import intermediates into every Java client.

### Exercise 27 — Same Java Version, Different Trust

Two Pods both run Java 17; one mounts `client-trust.p12` while the second falls back to default `cacerts` and fails. What do you conclude?

**Answer:** Effective trust anchors differ across the Pods; inspect truststore paths, types, load/reload status, and CA fingerprints. "Both are Java 17" never proves identical truststores.

### Exercise 28 — Terminating Proxy TLS

Public cURL to the external LB passes, yet internal service-mesh ingress→backend mTLS fails. Will replacing the public edge cert fix it?

**Answer:** Unfounded. Inspect the internal TLS leg, mesh/SPIFFE identity, internal CAs, and mTLS policies; external TLS #1 can be completely healthy while internal leg #2 fails.

### Exercise 29 — Fresh Connection vs Existing Socket

After rotating a certificate, a long-lived gRPC channel still sends RPCs over its open TLS socket. Does that validate the new certificate and Java truststore?

**Answer:** No. Already-established channels skip repeated full handshake verification. Trigger fresh TLS handshakes from the exact source/SNI, verify the peer cert fingerprint, run gRPC calls, and verify channel draining.

### Exercise 30 — Incident Closure Criteria

After importing Root R into a scoped Java truststore, `GET /health` passes, yet SANs on the IPv6 target, business APIs, and negative security tests remain unchecked. May you close the incident as fully fixed?

**Answer:** No. Verify from the real client, check every IP/termination leg, confirm fullchain + hostname checks, test business HTTP/gRPC, verify negative controls (wrong names and untrusted certs fail), monitor SLOs, and document rollback/canary readiness. Until then, report `PARTIALLY VERIFIED` with clear risk ownership.

## 34. TLS Investigation Report Template: Wrong Hostname, Missing Chain, and Java Truststore

Fill out one record per **Java source × URL hostname × selected TLS endpoint**. Where CDNs, LBs, proxies, or meshes split TLS, replicate fields per TLS leg. Never stop at recording `SSLHandshakeException`—state **which stage failed, what chain the server presented, which CAs Java trusted, and what hostname was verified**.

~~~text
INCIDENT & IMPACT:
Ticket ID / severity / owner / security reviewer:
UTC first failure and affected time window:
Application service, request/trace ID, failed business path:
Error rate, affected regions/zones/Pods/replicas, retry rate:
Exact top-level exception + all nested causes (sanitized):
Change history: cert rotation, DNS/LB, JDK image, truststore mount, proxy:
Canary/rollback plan and stop criteria:

REAL CLIENT CONTEXT:
Actual Java process / PID / image/version / java.home / vendor/JDK:
Operating system / container / network namespace / region/AZ:
Source IP/interface/Pod, source-to-target TCP port and protocol:
FQDN/URL hostname and HTTP Host/:authority:
DNS A/AAAA/CNAME answer and actual selected remote IP:
Forward proxy, CONNECT, sidecar, CDN, TLS LB/ingress/mesh:
Is the certificate checked on leg #1 or #2/#3?
TLS version, ALPN, ClientHello SNI:
mTLS? client keystore, identity issuer/alias (do not copy private keys):
Client TLS provider/library, whether custom SSLContext is active:

SERVER CERTIFICATE EVIDENCE:
Target IP:port at exact UTC and SNI:
s_client options (including verify_hostname and verify_return_error):
Leaf Subject/Issuer/serial/fingerprint SHA-256:
SAN DNS/IP entries, expected hostname, wildcard check:
NotBefore/NotAfter and source clock UTC:
Leaf KeyUsage/EKU/serverAuth and signature algorithm:
Server-presented intermediates (count, Subject/Issuer, fingerprints):
Intermediate CA:TRUE/keyCertSign, validity, AKI/SKI:
Expected issuing CA/Root R fingerprint from PKI owner:
Fullchain configured at actual TLS terminator/version:
Other A/AAAA/LB nodes with same hostname and SNI:
OpenSSL verify outcome with known CAfile and hostname:
Any differences from output with SNI absent/altered?

JAVA TRUST EVIDENCE:
Effective javax.net.ssl.trustStore path/type/provider:
Runtime jssecacerts/cacerts if default trust manager is used:
Root R/expected anchors present? SHA-256 fingerprints:
Custom SSLContext/TrustManager/Netty native SSL provider?
Trust store mount loaded at app startup or dynamically reloaded?
JDK certpath/disabledAlgorithms/revocation policy:
JSSE or client-provider handshake logs (time bounded):
Does Java recognize intermediate chain and root?
Is the error PKIX path building vs hostname mismatch vs mTLS alert?
What other cert/path checks fail after first error is fixed?

CONTROLLED COMPARISONS:
Same IP:port and SNI, verify hostname A vs B:
Same URL/SNI, leaf-only vs fullchain in lab (if applicable):
Root R trusted vs absent in scoped lab truststore:
Correct SNI vs no SNI; note default cert behavior:
Same Java runtime source vs laptop OpenSSL/OS trust:
IPv4 vs IPv6 target and different LB backend nodes:
New TLS connection vs pooled/reused HTTP2 channel:
Same source and same proxy/mesh route?
Each test exit code, verify output, log ID, UTC timestamp:
What observation would falsify the leading hypothesis?

CHANGE & APPROVAL:
Confirmed cause or most likely cause with remaining gaps:
Smallest remedy: SAN/cert binding, complete server chain,
or approved scoped Java trust anchor/custom SSLContext:
Any independent issues (expiry/EKU/algorithm/mTLS) handled?
Security/PKI approval, cert issuance, rollout/rollback:
Private keys protected; no global trust-all/hostname bypass:
Canary target/source, zero-downtime chain overlap if needed:
Stop conditions and other services dependent on same CA:
How existing TLS sessions/channels will drain safely:

POST-CHANGE VERIFICATION:
From exact affected Java source, same hostname/SNI/remote IP:
TCP connected, TLS handshake OK, hostname verified, chain trusted:
All relevant IPv4/IPv6 and LB/ingress endpoints verified:
Application HTTP/gRPC business result and SLO:
Java certificate/path errors gone without -k or bypass:
Negative controls: wrong name and untrusted CA still rejected:
mTLS negative: unauthorized client cert rejected:
Other vhosts, clients/JDK images, root/chain rollover stable:
No new TLS handshake storm, excessive retries or connectivity regression:
Monitoring window covers relevant deployment, TTL and reconnect:
Final status PASS/PARTIAL/FAIL/ROLLED BACK, owner and residual risks:
~~~

### 34.1. Insufficient-Evidence Report Example

"`openssl s_client` connects on port 443 so TLS is working. Since Java still hits PKIX, import the cert into `cacerts` to silence it, or temporarily use trust-all."

**Flaws:** No `-servername` or `-verify_hostname`, unknown truststore used in verification, unknown Java process/truststore, and no inspection of the full chain or mTLS. Trust-all breaks security guarantees instead of fixing the bug. TCP connected proves zero certificate properties.

### 34.2. Evidence-Backed Conclusion Example: LB Missing Intermediate

"From 09:00–09:20 UTC, Java Pod `payments-worker-3` (JDK image v2, runtime truststore holding PKI-verified Root R SHA-256 fingerprint) failed calling `payments.example.com` whenever DNS picked LB-B `192.0.2.20`. Inside the same Pod, `openssl s_client -connect 192.0.2.20:443 -servername payments.example.com -verify_hostname payments.example.com -CAfile R.pem -verify_return_error -showcerts` returned an issuer/path error after presenting only a leaf signed by Intermediate I. Against LB-A `192.0.2.10`, the same leaf plus Intermediate I were served and verified cleanly. PKI confirmed I is valid with `CA:TRUE`/`keyCertSign` chaining to R. Change C-102 fixed LB-B's TLS terminator to serve the fullchain. Canary traffic from the exact Java source verified TLS and read-only business GETs across both IPs; wrong-hostname negative probes continued failing. Zero trust-all or global `cacerts` overrides were used. Continuing monitoring of TLS error rates, target distribution, and rolled cert versions across the approved window."

This is a **hypothetical example**—only write assertions backed directly by observed logs, chains, fingerprints, and tests. If `R.pem` existed only on a laptop rather than in the Pod, document that gap instead of claiming the JVM trusted R.

### 34.3. Bounded-Scope Conclusion Example: Unverified Custom Java Truststore

"cURL from the jumpbox got verified HTTPS 200 through the public LB, whereas Java `WebClient` inside Pod `api-7` hits a TLS certificate error against the same FQDN. We have not yet verified whether `WebClient` uses JSSE or native Netty with a custom `SslContext`, nor recorded the Pod's selected remote IP. Current evidence does not support blaming a missing root CA. Status: **PARTIAL — inspect client connector/truststore, SNI, and selected backend** before recommending CA imports or certificate changes."

Admitting missing evidence beats making an ungrounded conclusion that triggers wide, harmful changes.

### 34.4. Secure Evidence Handling

Store log IDs, timestamps, CA/cert fingerprints, and config revisions inside access-controlled systems. Even public certs can disclose internal hostnames, while truststores and JSSE debug reveal infrastructure topology. **Never** export client private keys, keystore passwords, TLS session secrets, `Authorization` headers, or full network PCAPs into public tickets. Share public Root CAs only through approved PKI channels with independent SHA-256 fingerprint verification.

## 35. Verification Checklist

- [ ] Correct topic: **"Diagnosing Wrong Certificate Hostname, Missing Intermediates, or Java Trust Store Mismatches"** in chapter **Hands-On Troubleshooting**.
- [ ] Recorded URL hostname, exact error/`Caused by`, request ID, UTC, and real Java source/PID/Pod/JDK image.
- [ ] Identified TCP peer/remote IP, port, IPv4/IPv6, DNS-selected target, and proxy/LB/TLS termination leg.
- [ ] Separated DNS/TCP faults from TLS handshakes and HTTP/gRPC; never called a SYN timeout PKIX.
- [ ] Confirmed what SNI the Java client sends; never used an `s_client` run **lacking SNI** to blame a vhost.
- [ ] Separated SNI (cert selection), hostname verification (SAN), HTTP Host/`:authority`, and TCP remote IP.
- [ ] Did not substitute Common Name for SAN where modern HTTPS demands SAN.
- [ ] Confirmed SAN type (DNS vs IP) fits the URL, including IP literals, IDNA, and wildcard label limits.
- [ ] Verified wildcards cover only intended labels without issuing overly broad SANs.
- [ ] Captured the server leaf certificate using matching SNI/IP alongside SHA-256 fingerprint/serial.
- [ ] Captured the **entire server-sent chain** via `-showcerts` rather than reading `Subject` alone.
- [ ] Distinguished leaf, intermediate CA, and root trust anchor; did not assume roots must be sent over the wire.
- [ ] Verified leaf issuer links to the intermediate cleanly across signature and AKI/SKI.
- [ ] Verified intermediate carries `CA:TRUE` and `keyCertSign`, within validity dates and path constraints.
- [ ] Verified certificate `NotBefore`/`NotAfter` and client UTC clock; never altered clocks to bypass validity.
- [ ] Verified leaf key usage/EKU supports server TLS and algorithms comply with JDK policy.
- [ ] On PKIX path errors, separated missing intermediate from untrusted root using matching `CAfile`/`-untrusted` checks.
- [ ] Passed `-servername`, `-verify_hostname`, and `-verify_return_error` in `openssl s_client` before declaring verified.
- [ ] Used `-CAfile` for trust anchors and `-untrusted` for intermediates in `openssl verify` without mixing them.
- [ ] Never treated `CONNECTED` or `curl -k` HTTP 200 as certificate verification success.
- [ ] Obtained Java `java.home`/vendor/version from the live process, not a laptop JDK.
- [ ] Checked effective `javax.net.ssl.trustStore`, `trustStoreType`, `jssecacerts`/`cacerts`, mounts, and file load status.
- [ ] Matched Root CA SHA-256 fingerprints against an authorized PKI source rather than trusting friendly aliases.
- [ ] Checked custom `SSLContext` and client libraries (`HttpClient`/`WebClient`/Netty/OkHttp/gRPC/JDBC) when used.
- [ ] Never assumed browser/cURL OS CA stores match the Java truststore.
- [ ] Checked native TLS providers or custom engines when JSSE debug stays silent rather than claiming no handshake ran.
- [ ] Collected time-bounded, redacted JSSE/certpath debug only on authorized canaries, never unbounded `all`.
- [ ] For `certificate_unknown`/`bad_certificate` in mTLS, verified direction and which peer sent the alert.
- [ ] In mTLS, managed identity keystores/keys/`clientAuth` separately from server truststores without sharing private keys.
- [ ] Across L7 proxies/ingress/mesh, analyzed client→proxy and proxy→backend TLS legs and CAs separately.
- [ ] For multi-A/AAAA DNS or LB targets, verified cert SAN/chain across **every reachable endpoint**, not one IP.
- [ ] Accounted for cert rotation, cross-signing/root rollover, intermediate expiry, and JDK algorithm policies.
- [ ] For OCSP/CRL revocation failures, inspected policy and responder connectivity rather than disabling revocation blindly.
- [ ] Where certificate pinning applies, audited pinsets/rotations separately from PKIX trust.
- [ ] Kept lab root/intermediate/leaf files and private keys inside an isolated workspace, never production `cacerts`.
- [ ] Reproduced **hostname mismatch** in lab with full chain + trusted root and constant SNI.
- [ ] Reproduced **missing intermediate** with leaf-only server vs fullchain control when client lacks Intermediate I.
- [ ] Reproduced **wrong Java truststore / untrusted root** with full server chain vs scoped store holding Root R.
- [ ] Documented AIA/cached intermediate behavior if LAB-C passed instead of fabricating expected failure outputs.
- [ ] Fixed wrong hostnames via proper SAN/cert bindings—never global `HostnameVerifier=true` or `disableHostnameVerification`.
- [ ] Fixed missing intermediates **at the TLS terminator** via fullchain rather than importing leafs into client truststores.
- [ ] Fixed Java truststores using PKI-verified CAs via scoped rollouts—never trust-all or weakened `disabledAlgorithms`.
- [ ] Ensured changes carry an owner, PKI/security approval, config revision, canary, stop criteria, and rollback.
- [ ] Verified post-change from the **exact affected Java process, source, SNI, IP, and port** across business routes, not laptop `s_client`.
- [ ] Confirmed positive controls pass verified TLS + HTTP/gRPC while **negative controls (wrong name / untrusted CA) still fail**.
- [ ] Verified mTLS negative controls reject unauthorized client certs without breaking unrelated services.
- [ ] Planned draining/rollover for pooled HTTP/2/gRPC channels and cached TLS sessions during rotation.
- [ ] Monitored handshake error counts, error rates, source cohorts, backend target spread, and p95 latency.
- [ ] Separated **observed facts, proven root causes, unverified items, and PASS/PARTIAL/FAIL status** in the report.
- [ ] Never closed an incident solely on passing TLS handshakes if HTTP business calls or security invariants still fail.

**Core principle:** **Fix wrong hostnames at SAN/SNI bindings; fix missing intermediates at the TLS terminator chain; fix missing Java trust anchors in the actual truststore used by the app.** Start from the real source and selected IP, match SAN against URL hostname, inspect leaf→intermediate→root, confirm CA fingerprints and JSSE/client TLS providers, then validate both TLS *and* business HTTP/gRPC. Never rely on `curl -k`, trust-all managers, disabled hostname verification, or ad-hoc `cacerts` leaf imports to call an unverified connection "fixed." Whenever checks cover only one client, lab, or hostname, state that scope—declare full remediation only when **the originally failing client succeeds with full certificate verification active and negative controls still reject forged identities**.
