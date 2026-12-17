# Configuring Proxies, Test Certificates, and Internal Network Connectivity

## 1. Why Do DAST Scans Often Hit Connection Errors Before Finding Vulnerabilities?

A team wants to assess a Java/Spring API running in a staging network. They open OWASP ZAP, configure their browser proxy to `127.0.0.1:8080`, and visit `https://staging.example.test`. The browser reports an untrusted certificate; after resolving that, ZAP fails DNS resolution for an internal hostname. In CI, the ZAP container returns `Connection refused` hitting `localhost:3000`, even though the application is running on the host machine.

None of these situations proves whether the application has or lacks vulnerabilities. They reveal **the scanner's network path is misconfigured**. When a DAST run captures no valid requests/responses, a “0 alerts” report may simply mean the tool never reached the application.

Within the **DAST Configuration** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson covers setting up network paths for dynamic testing: **proxies, test CA certificates, TLS, DNS/VPN, containers, and gateway traversal**. The module helps learners distinguish **SAST** (source code analysis with Semgrep, CodeQL) from **DAST** (runtime testing with tools like OWASP ZAP), read/verify findings, handle false positives, and integrate checks into CI/CD.

### Learning Objectives

After completing this lesson, you will be able to:

1. Trace the path **browser or API client → ZAP proxy → network/gateway → application**, distinguishing HTTP(S) intercepting proxies from reverse proxies and upstream proxies.
2. Configure ZAP's listening address, client proxy settings, and verify requests appear in HTTP history.
3. Explain why ZAP needs a **test CA** to decrypt HTTPS and distinguish TLS trust for **client → ZAP** vs. **ZAP → server**.
4. Configure test environments without disabling TLS verification or installing test CAs broadly on real workstations or production devices.
5. Diagnose issues involving `localhost` in containers, internal DNS, VPNs, firewalls, corporate proxies, mTLS, HSTS, and certificate pinning.
6. Verify scope, session data safety, and staging reachability before running passive/active scans.
7. Build a repeatable CI/CD connectivity checklist that separates network failures from security findings.

## 2. Distinguishing Three Commonly Confused Proxy Types

In practice, the word “proxy” refers to several distinct components:

| Component | Typical position | Primary purpose | Key point for DAST |
|---|---|---|---|
| **Intercepting/forward proxy** | Between browser/API client and server; e.g., ZAP | Observes, logs, and optionally modifies HTTP requests/responses per test session. | Client must be configured to **route traffic through the proxy**; HTTPS interception requires trusting the right test CA. |
| **Upstream/corporate proxy** | Between ZAP and target network or Internet | Egress control, auth, logging, routing. | ZAP itself may need to **chain through the corporate proxy**, not just the browser. |
| **Reverse proxy/API gateway/WAF** | In front of the running application | TLS termination, routing, auth, rate limiting, request filtering. | Scanner may see only gateway responses; do not assume the backend processed the request. |

A single flow can involve **all three**:

```mermaid
flowchart LR
    C["Browser / API client"] --> Z["ZAP intercepting proxy"]
    Z --> P["Upstream proxy if network requires"]
    P --> G["Reverse proxy / API gateway / WAF"]
    G --> A["Staging application"]
    A --> D[("Test DB/queue")]
```

If the client reaches the server directly without going through ZAP, ZAP's HTTP history stays empty even as pages load. If ZAP lacks a network route to staging, the browser connects to ZAP yet fails to reach the app. If the gateway blocks a request, errors occur **downstream of ZAP** and require log correlation.

## 3. Understanding HTTPS Interception: Two Separate TLS Sessions

### 3.1. What happens when a browser proxies HTTPS?

With a **traditional HTTP proxy**, the client sends `CONNECT staging.example.test:443` to the proxy. When ZAP intercepts/decrypts HTTPS, it splits communication into two independent connections:

1. **Client ↔ ZAP:** ZAP presents a leaf certificate for the target hostname, signed by **ZAP's dedicated Root CA**. The client must trust that CA to accept the TLS handshake.
2. **ZAP ↔ server:** ZAP opens an independent TLS connection to staging and verifies the server's certificate against its own trust store/policy.

```mermaid
flowchart LR
    B["Browser"] -- "TLS #1: leaf signed by ZAP CA" --> Z["OWASP ZAP"]
    Z -- "TLS #2: staging server certificate" --> S["Gateway / staging API"]
    B -. "Trusts ZAP Root CA in test profile" .-> CA1["ZAP test CA"]
    Z -. "Trusts valid server/corporate CA" .-> CA2["ZAP-side trust store"]
```

**This is not a single end-to-end TLS session** from client to application. ZAP acts as an intentional TLS termination point in the test environment so it can inspect request paths, headers, bodies, and responses. Therefore, control who operates ZAP, what data is logged, and where sessions/reports are stored.

### 3.2. Certificate errors belong to two distinct legs

| Error | Suspected leg | Priority check |
|---|---|---|
| Browser shows “Untrusted CA” through ZAP | **Client → ZAP** | Is the Root CA of this exact ZAP instance installed/trusted in the test browser profile? |
| ZAP reports untrusted staging certificate | **ZAP → server** | Is the server's signing CA trusted in ZAP's runtime? Are chain/SAN/hostname valid? |
| Browser trusts ZAP CA yet hostname error occurs | Either **Client → ZAP** or proxy/target config | Correct hostname, dynamic leaf cert, proxy setup, and system clock? |
| Client fails after enabling certificate pinning | **Client app → ZAP** | Does the app pin the real server's key/cert and reject the test CA? |
| Server requires a client certificate (mTLS) | **ZAP → server** | Does ZAP hold an authorized client certificate and permission to use it? |

Never fix these using `--insecure`, `-k`, `verify=false`, or disabling certificate validation. Those shortcuts erase proof that TLS was verified and mask real configuration defects.

### 3.3. What does ZAP see without TLS interception?

If ZAP merely **tunnels HTTPS via CONNECT** without decrypting, it sees connection metadata yet **cannot read encrypted HTTP request/response bodies and headers** for analysis. Depending on version/config, traffic handling varies; inspect **actual HTTP history** before concluding passive scanning received data.

For APIs carrying secrets, TLS decryption requires staging authorization and matching test-data handling policies.

## 4. Step 0 — Verify Scope and Operational Preconditions

Before configuring proxies, confirm:

| Item | Illustrative example | Verification criterion |
|---|---|---|
| `target_host` | `staging.example.test` | On approved host list, not production. |
| `target_scheme` | `https` | Valid TLS per environment policy. |
| `target_port` | `443` | Network route exists from scanner to gateway. |
| `proxy_listener` | `127.0.0.1:8080` | Reachable by browser/client. |
| `test_accounts` | Test Viewer/Editor | Active sessions/roles for API tests; no real accounts. |
| `internal_network` | VPN or dedicated staging network | Connectivity approved; DNS and firewalls configured. |
| `upstream_proxy` | Corporate proxy, if mandatory | ZAP configured with separate route and auth. |
| `certificate_policy` | ZAP CA for test browser; internal CA for upstream | No disabling TLS validation; no altering production trust. |
| `scope` | `https://staging.example.test/api/` | Strictly authorized hosts, paths, and actions. |
| `stop_conditions` | Abnormal 5xx, latency, queue, auth errors | Halt tests if agreed thresholds breach. |

**Granted network reachability does not authorize active scanning every endpoint.** Even crawler GET requests can trigger side effects on poorly designed apps; active scanning needs separate approval, rate limits, and side-effect controls.

## 5. Step 1 — Configure OWASP ZAP's Listening Address

ZAP runs as a proxy that browsers or API clients connect to. On a workstation, an example listener is:

```text
Client (same machine): 127.0.0.1:8080
ZAP proxy listener:    127.0.0.1:8080
Actual target:         https://staging.example.test
```

**`127.0.0.1` always refers to the machine or network namespace running that process**, never automatically another container or VM. If browser and ZAP share a desktop OS, loopback works. Across separate containers/VMs, design network addressing and firewall rules explicitly.

### 5.1. ZAP Desktop setup sequence

1. Open ZAP in a test profile; inspect **Local Servers / Proxies** or the equivalent listener settings under **Options/Network** in your version.
2. Bind `127.0.0.1` for local-only connections when the browser runs on the same host; choose a free port such as `8080`.
3. Verify the listener started with no **address already in use** error.
4. In the test browser profile, point both **HTTP proxy and HTTPS proxy** to `127.0.0.1:8080`.
5. Check the client's bypass/no-proxy list so the staging hostname isn't accidentally bypassed.
6. Visit a **safe/authorized** test URL and inspect ZAP **Sites** and **History**.
7. Proceed to HTTPS trust and auth only after confirming expected host traffic appears.

ZAP and browser menu names vary across versions, OSes, and add-ons. **Verification means observing real traffic**, not merely seeing a checkbox enabled.

### 5.2. Browser proxies and application proxies differ

A browser tab obeys its profile proxy, whereas a cURL command, Java HTTP client, or test framework may use a **separate** proxy setting. Likewise, exporting `HTTP_PROXY` in a shell does not guarantee browsers or JVMs honor it, since env-var handling and bypass rules vary by client.

| Client type | Where configured | Common failure symptom |
|---|---|---|
| Browser via ZAP | Proxy settings of the active browser/system/profile. | Page loads, yet ZAP history stays empty. |
| cURL | `--proxy` or relevant proxy environment variables. | Request goes straight to target; ZAP sees nothing. |
| Java HTTP client | JVM properties or specific HTTP client library config. | Browser goes through ZAP while Java test client bypasses it. |
| Container/browser test | ZAP's address **from the container's namespace**, not host loopback. | `Connection refused` to `127.0.0.1` inside container. |
| CI runner | Environment/network policy + where proxy runs. | Job starts yet cannot connect or hits wrong host. |

### 5.3. Testing with cURL through the proxy

Assuming ZAP listens locally and its root CA is exported as valid PEM:

```bash
# Call only an authorized safe read endpoint on staging.
# ./zap-root-ca.pem is exported by the tester from the active ZAP instance.
curl --show-error --silent \
  --proxy http://127.0.0.1:8080 \
  --cacert ./zap-root-ca.pem \
  --header "Accept: application/json" \
  https://staging.example.test/api/health
```

`--cacert` specifies the CA for **cURL to trust the leaf certificate presented by ZAP on the client leg**. It does not import internal server CAs into **ZAP's trust store** for ZAP → server connections. CLI flags and trust-store formats vary by cURL TLS backend; confirm your CLI accepts the file format.

After running, check ZAP History for `GET /api/health` with the expected hostname and status. If history is empty, fix proxy/bypass settings before drawing any API security conclusions.

## 6. Step 2 — Generate, Export, and Trust ZAP's Test Root CA

### 6.1. Why does the browser need ZAP's managed root CA?

Browsers trust only CAs in their OS/browser trust stores by default. When intercepting HTTPS, ZAP typically generates a **dynamic per-hostname leaf certificate** signed by its session CA. Without trusting that root CA, browsers reject the connection.

For sound testing:

1. Use a **ZAP instance controlled by your team**.
2. Export the **public root CA certificate** from ZAP's dynamic SSL/HTTPS certificate settings; exact menu labels vary by version.
3. Verify the certificate fingerprint/origin and import it into a **dedicated test browser profile or isolated trust store**.
4. Permit usage only for the approved test window, then remove afterward.
5. **Never export or share the CA private key**, and never commit certs/keys to repositories unless explicitly allowed by policy.

A trusted root CA allows signing certificates accepted for any hostname by that client. Therefore, **never install a test CA into the system-wide trust store** of a workstation used for email, banking, or production tasks; use an isolated browser profile, VM, or container.

### 6.2. Verifying trust in the browser

Execute in a **browser test profile**:

1. Before importing the CA, confirm the expected certificate warning appears when visiting staging via ZAP; this confirms interception is active.
2. Import the **exact root CA of the running ZAP instance** into that browser profile's CA store.
3. Restart the browser if required by the trust mechanism.
4. Reopen the staging hostname via ZAP and verify the presented certificate matches the **hostname** and chains to your trusted ZAP CA.
5. Confirm ZAP logs full HTTPS requests/responses rather than opaque CONNECT tunnels.
6. Afterward, remove the test CA from the profile and never reuse the profile for sensitive tasks.

Never click **“accept risk / ignore certificate warning”** as a permanent workflow. Fix trust and hostnames cleanly instead of accepting unverified certificates.

### 6.3. Root CA vs. leaf certificates

| Component | Contents | Should it be shared? |
|---|---|---|
| ZAP public Root CA certificate | Public key, subject/issuer, and CA signature. | Only to test environments/clients after verifying origin; still control distribution. |
| ZAP Root CA private key | Key capable of signing new certificates. | **Never share, never commit, never place in artifacts.** |
| Dynamic leaf certificate | Certificate generated by ZAP for `staging.example.test`. | Not a root CA; usually should not be pinned/installed per leaf. |
| Real staging/gateway certificate | Presented by the server to ZAP. | Must be verified by ZAP per environment PKI/TLS policy. |

Switching ZAP instances or regenerating the root CA requires updating clients with the **matching CA**. Avoid distributing a shared long-lived CA key/cert across unrelated machines and environments.

### 6.4. For cURL and Java, trust differs from browsers

cURL reads PEM files per TLS backend, while the JVM uses separate trust stores and HTTP libraries may customize TLS verification. If a Java test must send HTTPS **through ZAP**, create a **dedicated test trust store** containing the ZAP CA:

```bash
# Illustrative example for an authorized test environment.
# zap-root-ca.pem is the public CA cert; truststore password is managed
# via runner secrets, never hardcoded into the command.
keytool -importcert -noprompt \
  -alias zap-test-root \
  -file zap-root-ca.pem \
  -keystore ./zap-test-truststore.p12 \
  -storetype PKCS12
```

Depending on environment, this command may prompt interactively for a password; it illustrates **creating an isolated trust store** and does not automatically configure Java HTTP clients to use it. In test JVMs, pass properties such as `javax.net.ssl.trustStore` and `javax.net.ssl.trustStoreType` if supported by your HTTP library; never edit the system-wide `cacerts` file and never enable **trust-all** modes.

`zap-test-truststore.p12` and `zap-root-ca.pem` are **example paths only**; this lesson creates neither file. Once testing finishes, delete temporary test CAs/truststores and sanitize backups/artifacts per policy.

## 7. Step 3 — Verify TLS Connectivity from ZAP to Staging

A very common pitfall: the browser trusts ZAP's CA and opens HTTP pages, yet HTTPS to staging still fails because **ZAP does not trust the internal CA signing the staging server certificate**.

### 7.1. Private enterprise CA chains

Suppose staging uses a certificate signed by an **Internal Staging CA**:

```text
Browser (trusts ZAP Test Root)
  --TLS #1--> ZAP
  --TLS #2--> API Gateway (cert signed by Internal Staging CA)
```

Configure the **ZAP process/runtime** to trust the Internal Staging CA within authorized bounds while keeping hostname and expiration checks active. Importing the internal CA into the browser **does not fix** ZAP's trust; importing ZAP's CA into the browser **does not fix** staging server trust.

If ZAP runs inside a container or separate JVM, its CA/Java trust store can differ from the host machine. Host browser trust does not prove the container trusts the internal CA.

### 7.2. Diagnostics for TLS handshake failures

| Symptom | Check |
|---|---|
| `certificate verify failed` / `PKIX path building failed` | Are the root/intermediate CAs in the trust store of the **failing process**? |
| `hostname mismatch` | Does the URL host match the server certificate's SAN? |
| `certificate expired` / `not yet valid` | Certificate validity dates and system clock skew. |
| `unknown_ca` | Which TLS leg failed to trust the issuing CA? |
| `handshake_failure` | Protocol/cipher policies, mTLS, proxy TLS interception, intermediary connectivity. |
| Fails only via corporate proxy | Is there an extra corporate TLS inspection layer and enterprise CA? |
| Fails switching between DNS name and IP | Certs are typically issued to **hostnames**; raw IPs often break SAN/SNI. |

When investigating, explicitly note **which peer threw the error**: browser, ZAP, upstream proxy, or server. A generic “SSL error” string does not tell you which CA belongs where.

### 7.3. Mutual TLS (mTLS)

With **mutual TLS**, the server demands a client identity certificate. When ZAP sits in the middle, in many architectures:

- The browser authenticates to ZAP on **Client → ZAP**.
- ZAP acts as the TLS client toward staging on **ZAP → server**, so **ZAP may need to present an authorized client certificate** to the server.
- Client certs/private keys must stay secret and be configured according to what your ZAP version actually supports.
- Proxying certificates does not equal **transparently forwarding the browser's TLS identity** in every setup.

If mTLS interception cannot satisfy policy, use an **authorized test client holding a test certificate**, application-layer security tests, or suitable monitoring. Never disable mTLS in production just so a scanner can connect.

### 7.4. HSTS and certificate pinning

- **HSTS** forces browsers to use HTTPS for a host and is not the sole cause of interception errors. Browsers can still accept TLS connections verified by a CA trusted in the test profile, subject to policy.
- **Certificate/public-key pinning** in client apps rejects ZAP's dynamic leaf certificates even when ZAP's root CA is trusted. This is intentional security behavior.
- To test pinned apps, obtain an **owner-approved test build** configured for the test environment. **Never recommend removing pinning from production** or forcing untrusted CAs to bypass it.

## 8. Step 4 — Internal Network Access: DNS, VPN, and Firewalls

DAST may run on a desktop, VM, container, or CI runner. Reachability to staging depends on **where ZAP actually executes**, not where the operator sits.

### 8.1. Having DNS is not having a network route

A hostname like `orders.staging.internal` may resolve only on a corporate VPN. Even when DNS returns an IP, firewalls/network policies may still block TCP traffic to the service port.

Verify layers in order:

1. **Name resolution:** can ZAP's runtime resolve the staging IP via authorized DNS?
2. **Routing:** does a network path exist via VPN, subnet, VPC, or Docker network?
3. **Network ACL/firewall:** is the scanner's source IP permitted to reach the target port?
4. **TLS:** do server certificate, SNI, CA, and mTLS align?
5. **HTTP routing:** do the `Host` header, base path, and reverse proxy route to the right service?
6. **Auth/application:** are session, role, rate limits, and fixtures valid?

Never launch active scanning while basic **DNS/TCP/TLS** errors remain; use smoke tests and connectivity logs first.

### 8.2. VPN and split-horizon DNS

Under split-horizon DNS, the same hostname can resolve differently inside vs. outside VPN. A CI container detached from the host's VPN may resolve differently even on the same laptop.

| Observation | Likely cause | Permitted fix |
|---|---|---|
| Host laptop reaches staging; ZAP container fails | Container lacks host VPN/DNS routing. | Configure container networking/runner properly; inspect container resolver and routes. |
| DNS resolves to public IP instead of internal staging IP | Split DNS not applied to runtime. | Use IT-provided resolver; never override DNS locally to hit unauthorized targets. |
| TCP timeout | Firewall, routing, or mandatory proxy. | Verify source allowlists and network rules with administrators. |
| TLS error after VPN connects | Internal CA or different SNI/hostname. | Update trust store for the right leg; never disable TLS validation. |
| HTTP 403 after TCP/TLS succeeds | WAF/gateway/auth/access policy. | Correlate logs and test accounts before concluding. |

**Never use scanners to bypass network controls** or probe unlisted internal hosts/ports. Being connected to a VPN does not place the entire internal network in scope.

### 8.3. Chaining through an upstream corporate proxy

If network policy mandates an outbound proxy, configure ZAP's **upstream proxy** appropriately:

```mermaid
flowchart LR
    B["Browser: local ZAP proxy"] --> Z["ZAP"]
    Z --> U["Corporate upstream proxy"]
    U --> G["Staging gateway"]
    G --> A["Staging app"]
```

Distinguish **browser proxy settings** from **ZAP's upstream proxy settings**. The browser only talks to ZAP; if ZAP doesn't know to route via the corporate proxy, connections fail after CONNECT/TLS.

Additionally:

- Upstream proxies may require `Proxy-Authorization`, separate from API `Authorization` headers.
- Upstreams may enforce PAC/no-proxy policies bypassing internal hosts; follow authorized network paths.
- Corporate TLS inspection may present an enterprise CA on the upstream leg; **ZAP must trust that CA** if it is the true TLS peer.
- On `407 Proxy Authentication Required`, check upstream proxy credentials—do not confuse with API `401`.

Never hardcode proxy credentials in shell commands, URLs, or CI artifacts.

## 9. Step 5 — Containers, Hosts, and `localhost`

A frequent CI and Docker mistake:

```text
Host laptop:
  127.0.0.1:3000  -> app running on host

ZAP container:
  127.0.0.1:3000  -> the ZAP container ITSELF

Host browser:
  127.0.0.1:8080  -> ZAP listener, if port published/bound properly
```

Loopback addresses **do not cross container boundaries**. Inside a container, `localhost` never points to apps on the host or sibling containers.

### 9.1. Common Docker networking topologies

| Target | Architectural connection pattern | What to verify |
|---|---|---|
| App on host, ZAP in container | Use a host address/hostname **supported by your Docker platform**. | Correct hostname resolution and app bound to an interface reachable from container. |
| App and ZAP in two containers on same user-defined network | Connect via **service/container DNS name** on that network. | Network membership, internal container port, routing, and TLS hostname. |
| App behind staging gateway | Container needs DNS/route to gateway. | Target the approved public staging URL rather than probing internal service IPs. |
| Browser on host, ZAP in container | Publish ZAP listener **bound to host loopback if appropriate**, point browser there. | Host bind, container listener, firewall, and ZAP API protection. |
| ZAP on CI runner in VPC | Runner needs approved network policy and resolvers. | Do not assume runners share your laptop's VPN/sessions. |

On some Docker Desktop platforms, `host.docker.internal` allows containers to reach the host; on native Linux setups, explicit network configuration may be needed. **Never treat `host.docker.internal` as guaranteed across all platforms or a cure-all for VPN setups.**

### 9.2. Path-reasoning examples (not automated scan configs)

```text
Case A: ZAP Desktop + browser on same machine
  Browser proxy = 127.0.0.1:8080
  ZAP target    = https://staging.example.test

Case B: ZAP container + app container on same network
  ZAP target    = http://orders-app:8080
  Note: this URL is an internal service, may differ from the public gateway,
  and must be within authorized testing scope.

Case C: ZAP on CI runner + staging via VPN/VPC
  ZAP target    = https://staging.example.test
  Runner must have matching DNS/route/firewall/trust.
```

Case B works for **internal technical smoke scans**, yet does not replace DAST at the **public entry point** where real users traverse gateways, WAFs, and TLS termination. Evaluate both paths per approved test plan and never bypass production gateways.

### 9.3. Limiting proxy listener exposure

On workstations, bind listeners to **loopback** when only local clients connect. In Docker/CI, if exposing ports is unavoidable, restrict bindings/firewalls/namespaces and secure the **ZAP API**; never expose scanner control APIs or proxies publicly.

An open proxy lets anyone bounce traffic or drive scans. Never disable API authentication or bind `0.0.0.0` broadly just as a “quick fix” for connection errors.

## 10. Step 6 — Protocols and Defensive Layers That Alter Results

### 10.1. WebSocket

Apps may begin with an HTTP Upgrade and switch to WebSockets for real-time messages. Confirm whether **your installed ZAP version/add-on captures and inspects those frames**. Seeing only the HTTP handshake in history does not prove WebSocket content was observed or tested.

### 10.2. HTTP/2, HTTP/3, and gRPC

Do not assume every test proxy supports every protocol or displays all frames identically to browsers:

- HTTP/2 uses binary framing and multiplexing distinct from HTTP/1.1.
- HTTP/3 runs over QUIC/UDP and may bypass traditional HTTP proxy paths.
- gRPC typically uses HTTP/2 with Protobuf payloads; generic HTTP scanners may not parse method/message semantics.

When a tool cannot observe a protocol, use **protocol-aware test clients/gateways/harnesses** and document scope/coverage instead of assuming endpoints do not exist. Any protocol downgrade in a test profile must be logged so results stay comparable.

### 10.3. Certificate pinning and non-browser clients

Mobile apps, SDKs, and service clients may pin certificates, use private trust stores, or ignore OS proxies. If the client skips ZAP, HTTP history remains empty while API calls succeed; never weaken production protections to intercept traffic. Coordinate with owners for a **test build** or test APIs using a staging-configured client.

### 10.4. HTTP caches, WAFs, and forwarding headers

When proxies sit inline, intermediaries may:

- Add or rewrite `Via`, `Forwarded`, `X-Forwarded-For`, or tracing headers.
- Return cached responses, redirects, challenges, or 403/429s instead of hitting the backend.
- Rewrite paths or perform Host/SNI routing.
- Rate-limit by the ZAP/runner IP rather than individual user IPs.

**Never trust client-supplied `X-Forwarded-For` values as identity proof** without an established trust boundary. When reviewing logs, check which gateway is authorized to set or strip these headers.

## 11. Layered Connectivity Troubleshooting Workflow

Diagnose systematically from client toward server. Fix failures in an earlier layer before interpreting downstream responses.

```mermaid
flowchart TD
    A["Start: approved staging URL"] --> B{"Client reaches ZAP listener?"}
    B -- "No" --> C["Fix host/port/proxy/bypass"]
    B -- "Yes" --> D{"Request in ZAP History?"}
    D -- "No" --> E["Check client proxy, CONNECT, TLS, and traffic type"]
    D -- "Yes" --> F{"ZAP resolves DNS/routes to target?"}
    F -- "No" --> G["Check VPN, container DNS, firewall, upstream proxy"]
    F -- "Yes" --> H{"TLS on ZAP → server leg valid?"}
    H -- "No" --> I["Server CA, hostname, mTLS, cert policy"]
    H -- "Yes" --> J{"Response from intended service/role?"}
    J -- "No" --> K["Check gateway/WAF/auth, proxy 401/403/407/429"]
    J -- "Yes" --> L["Smoke test passes; verify scope and run controlled DAST"]
```

### 11.1. Common failure table

| Symptom | Common cause | Verification before fixing |
|---|---|---|
| Page opens, ZAP History empty | Browser/API client skips proxy or bypasses hostname. | Compare client proxy config using one safe test request. |
| ZAP shows `CONNECT` but no HTTP body | HTTPS not intercepted / CA untrusted or tunneled traffic. | Inspect browser cert and HTTP decoding support. |
| Browser warns about CA | ZAP Root CA not trusted in test profile. | Check issuer/fingerprint on leaf and exported CA. |
| ZAP logs `PKIX path building failed` | Staging/corporate CA missing from ZAP trust store. | Identify failing leg and target cert chain. |
| `Connection refused` to `127.0.0.1` from container | Using container loopback instead of host. | Check where app runs and address from ZAP's namespace. |
| `Name or service not known` | DNS fails inside ZAP environment. | Check runner/container resolver, VPN, and split DNS. |
| TCP timeout | Firewall, routing, VPN, or corporate proxy. | Verify authorized network path and target port. |
| `407 Proxy Authentication Required` | Upstream proxy requires auth. | Check ZAP proxy settings and dedicated credential policy. |
| `401` from API | Missing/expired/wrong-audience token, auth config. | Verify test session, headers, and auth/gateway logs. |
| `403` from gateway/WAF | Policy or rule blocking scan traffic. | Check logs for response origin and request ID. |
| `429` during spider/active scan | Rate limit, bot protection, or high load. | Stop/throttle down per guardrails; flag missing coverage. |
| `502/503/504` | Unhealthy upstream, timeout, or gateway routing. | Check app health, upstream logs, and system status. |
| Only one API path fails | Host/SNI/base path, session, route rewrite, method. | Compare working gateway request with ZAP's request. |

Never assume `403` means the app “defeated injection”: if a WAF blocks before the backend, backend code **was never observed** for that request.

### 11.2. Recording evidence instead of guessing

A connectivity diagnostic record should capture:

```text
Environment: staging
Public target: https://staging.example.test/api/health
Browser/client proxy: 127.0.0.1:8080
ZAP runtime: desktop / container / CI runner
Target DNS from ZAP: RESOLVED / FAILED
Route from ZAP: REACHABLE / BLOCKED
TLS client->ZAP: TRUSTED / FAILED
TLS ZAP->target: TRUSTED / FAILED
Auth context: guest / test-customer / test-admin
Result: HTTP status, Content-Type, request ID (if any)
Response origin: gateway / WAF / app / unknown
Data handling: redacted, test-only
Coverage: REACHED / NOT_REACHED / NEEDS_REVIEW
```

These statuses are an **illustrative test-record schema**, not standard ZAP output. A test can establish network connectivity while still failing scope or auth; record them separately.

## 12. Complete Walkthrough: ZAP Desktop and HTTPS Staging API

### 12.1. Context

Suppose:

- Test browser and ZAP Desktop run on the same workstation.
- Staging API uses `staging.example.test` with synthetic data only.
- ZAP listens on `127.0.0.1:8080`.
- Staging uses a valid server certificate under an internal PKI; the ZAP machine has authorized VPN access.
- The team is initially permitted only to observe read endpoint `GET /api/health` and one authenticated endpoint.

### 12.2. Execution steps

1. **Confirm authorization/scope:** host, port, URLs, scan window, owners, and synthetic data.
2. **Test direct connectivity over approved network path:** confirm DNS/VPN/gateway work with proper hostnames without swapping to internal upstreams.
3. **Start local ZAP listener** and configure the test browser profile to proxy HTTP and HTTPS there.
4. **Export public ZAP Root CA**, verify its fingerprint, and import it into the test profile only; never copy the private key elsewhere.
5. **Verify TLS from ZAP to staging:** if staging uses an internal CA, add trust in ZAP's runtime per environment procedure without disabling verification.
6. **Invoke `GET /api/health`** via the proxied browser or cURL.
7. **Inspect History and response:** confirm host, path, status, Content-Type, and expected service; correlate request IDs/logs if available.
8. **Configure Context and scope:** allow only approved URLs; keep login/external IdPs outside active scan scope.
9. **Test one synthetic user** via valid login; confirm API calls run under that session without storing cookies/tokens in reports.
10. **Run passive analysis** on observed traffic, evaluating alerts and coverage before requesting active scanning.
11. **Clean up:** remove the test CA from the browser profile, revoke test credentials when done, and purge temporary artifacts per policy.

Success is not “ZAP ran with zero alerts,” but **verified requests/responses traversing the proxy, valid TLS trust on both legs, and confirmed scope**.

### 12.3. What NOT to do during setup

- Accept untrusted certificate warnings in your primary browser.
- Import ZAP's CA private key into runners or real user machines.
- Disable TLS validation to bypass self-signed certificate errors.
- Send requests to production or third-party IdPs via automatic redirects.
- Launch active scanning on create/delete APIs immediately after fixing connectivity.
- Log `Authorization` headers, session cookies, or sensitive responses in logs and reports.

## 13. Second Walkthrough: ZAP in a CI Container

### 13.1. Specific checks required

A CI job running ZAP in a container must verify:

| Area | Desktop + browser on same host | CI container |
|---|---|---|
| Proxy listener | Host `127.0.0.1`. | Container `127.0.0.1`; publish/bind only if external clients connect. |
| DNS | Desktop/VPN resolver. | Runner/container resolver, which may differ. |
| CA trust | Browser profile or app trust store. | Container image/JVM/tool trust store. |
| Internal network | User VPN. | Provisioned CI VPC/runner/VPN tunnel, not present by default. |
| Auth | Manual/test browser login. | Test credentials, automated token/session flows, and secret store. |
| Logs | Local ZAP history. | Console, artifacts, centralized logs; must redact secrets. |
| Scope | Reviewed Context. | Configuration-as-code, allowlists, and active scan approval. |

Never copy a laptop config file assuming it works unchanged in a CI runner. Build a **preflight smoke job** testing reachability and TLS before running DAST, reporting status explicitly.

### 13.2. Example ZAP Baseline for an authorized environment

A Baseline command illustrating how CI collects passive alerts from staging:

```bash
# Run only after runner/container has proper DNS, routing, and CA trust.
# Baseline can crawl/send requests; it is NOT zero-impact.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -r baseline-report.html \
  -J baseline-report.json
```

This is a **workflow example only**, omitting security context, authentication, CAs, secret management, throttling, and monitoring. Production pipelines must **pin tested image digests/version tags**, restrict hosts/URLs and scan policies, store artifacts safely without secrets, and test against safe staging.

**ZAP Baseline** discovers URLs by sending requests then runs passive checks; it **does not mean “zero requests sent.”** Never interpret “0 alerts” as backend safety if the runner failed to connect or received only `401/403`.

### 13.3. Gates should separate network failures from security outcomes

Example statuses:

```text
NETWORK_DNS_ERROR      Runner/ZAP cannot resolve staging
NETWORK_ROUTE_ERROR    No TCP route to authorized target
PROXY_CONFIG_ERROR     Browser/client did not traverse ZAP as expected
TLS_CLIENT_TRUST_ERROR Client does not trust ZAP Test CA
TLS_UPSTREAM_ERROR     ZAP cannot verify TLS with server
AUTH_NOT_READY         Test session/token/role invalid
SCAN_ABORTED_SAFETY    Halted due to 429, load, or guardrail breach
SCAN_NOT_COVERED       Key route/method/role went untested
FINDING_NEEDS_TRIAGE   Unverified alerts require review
VERIFIED_ISSUE         Confirmed defect per policy
TESTED_NO_FINDING      Specified test ran and observed no corresponding flaw
```

These labels are a **team governance example**, not a standard ZAP enum. On DNS/TLS/route errors, pipelines must never emit a “security PASS” merely because zero findings were logged.

## 14. Reading ZAP Results Alongside SAST

Proxies, TLS, and networking enable **DAST runtime observation**; they do not fix code vulnerabilities.

| Issue | SAST: Semgrep/CodeQL | DAST: ZAP |
|---|---|---|
| Dynamic SQL query with HTTP input | Can trace source → sink in code. | Needs endpoint, auth, and input reaching the service to observe responses. |
| Cookies missing `Secure`/`HttpOnly` | Can inspect framework configs. | Observes actual `Set-Cookie` at public gateway/browser. |
| API returns stack traces | Finds handlers returning `ex.getMessage()`. | Observes error responses under permitted conditions. |
| WAF blocks payloads | Cannot determine full runtime WAF behavior from app source. | Sees the block; needs gateway logs to know if backend saw the request. |
| Staging certificate chain error | Can inspect TLS configs, which may differ from deploy. | Detects handshake/trust problems as **setup/infra errors**, not automatically app defects. |
| Role/tenant authorization | Inspects model-level permission checks in code. | Needs A/B accounts and resource fixtures to verify runtime enforcement. |

For instance, CodeQL flags a SQL injection path in code. DAST via ZAP receives `403` because a WAF blocks the request upstream of the backend. The accurate conclusion is: **SAST found a code risk; DAST could not verify backend behavior on this request.** Never close the finding as false positive simply because a WAF blocked it.

## 15. Troubleshooting Scenario: Browser Connects, ZAP Container Returns 502

### 15.1. Simulated scenario

Setup:

- Staging Orders app runs on the host on port `3000`.
- Host browser calls `http://127.0.0.1:3000/api/health` and gets `200`.
- ZAP runs inside a separate container; scan target was mistakenly set to `http://127.0.0.1:3000`.
- An internal upstream proxy may also be configured in the runner runtime.

Observations:

```text
Host browser  -> http://127.0.0.1:3000/api/health -> 200
ZAP container -> http://127.0.0.1:3000/api/health -> Connection refused
CI report     -> no alerts / scan error
```

This is a **hypothetical scenario**, not an executed run on the current machine.

### 15.2. Step-by-step diagnosis

1. `127.0.0.1` inside the ZAP container points to **that container**, not the host.
2. Check whether the app listens on an interface the container is permitted to reach.
3. Use a supported Docker networking mechanism (service name on a user-defined network or platform host gateway) and test DNS/routing.
4. If using a new hostname over HTTPS, verify **SAN/SNI and trust stores** instead of falling back to IPs without validation.
5. If an upstream proxy exists, verify internal requests follow policy-compliant routing without leaking localhost externally.
6. Only after connectivity and `GET /api/health` succeed should bounded discovery/passive scanning start.
7. Mark the initial run `NETWORK_ROUTE_ERROR`; **never record “0 vulnerabilities.”**

### 15.3. Exercises

1. Why did the host browser get 200 while the container got `Connection refused`?
2. If app and ZAP run in two containers on the same network, what address should replace `localhost`?
3. When ZAP proxies HTTPS and the browser reports a certificate error, which TLS leg failed?
4. If the browser trusts ZAP's CA yet ZAP rejects staging's internal CA, where must trust be adjusted?
5. With ZAP mediating an mTLS connection, why doesn't the browser's client certificate automatically suffice for ZAP → server?
6. Why should you avoid adding `--insecure` everywhere to bypass cert errors?
7. Why is an empty ZAP report after a DNS failure insufficient to approve a release?
8. If the gateway returns 403, what logs/request IDs prove whether the backend ever received the request?

### 15.4. Short Answer Guidelines

- `localhost` is scoped to its **network namespace**; containers do not share host loopback by default.
- Between two containers on the same network, use **service name and internal port**; to reach the host, use the Docker mechanism supported and approved for your platform.
- Trusting ZAP's CA covers **client → ZAP**; trusting the internal server CA covers **ZAP → staging**.
- mTLS requires the TLS client on the upstream leg to present an identity accepted by the server.
- Disabling TLS validation masks trust/hostname bugs and weakens test integrity.
- Unconnected scans must be marked **NOT_COVERED/SCAN_ERROR**, never PASS.

## 16. Pre- and Post-Proxy DAST Checklist

| Pre-test | During test | Post-test |
|---|---|---|
| Confirm authorized target, host, scope, and scan type. | Verify ZAP History records requests to the right target. | Record tool version, target, build ID, scan ID. |
| Choose where ZAP runs: host, VM, container, runner. | Monitor DNS, TLS, and route errors from ZAP runtime. | Separate network/auth/coverage errors from security findings. |
| Bind proxy listener on minimum needed interface/port. | Verify CONNECT and HTTPS payloads are properly observed. | Remove ZAP CA from test browser/profile when done. |
| Prepare ZAP root CA and staging CA in proper trust stores. | Never disable TLS verification or bypass mTLS/pinning. | Delete/restrict temporary CA/truststore/test-token files. |
| Verify VPN, DNS, upstream proxy, and firewall permissions. | Correlate WAF, gateway, 401/403/407/429, rate limits. | Redact requests/responses/tokens from HTML/JSON reports. |
| Prepare test accounts, fixtures, and safe endpoints only. | Stop on side effects, rising 5xx, or abnormal load. | Triage each finding and store evidence at the right layer. |
| Set timeouts, request budgets, and emergency stops. | Do not expand into out-of-scope hosts/IdPs. | Confirm no lingering jobs/requests or residual side effects. |

## 17. Summary

Successful proxied DAST requires **three simultaneous conditions**: the client actually routes traffic through ZAP; ZAP has valid network connectivity to staging across DNS/VPN/firewalls/upstream proxies; and **both TLS legs** are verified per policy. ZAP's test Root CA secures **client → proxy**, while staging or corporate proxy CAs govern **proxy → server**. Never resolve errors by disabling certificate checks or installing test CAs system-wide.

In containers and CI, always remember **`localhost` belongs to the active namespace**. Verify DNS, host-gateway/service names, public base URLs, gateway routing, and network permissions. Only once valid traffic appears in ZAP History can passive/active scanning, authentication, and security findings be meaningfully evaluated. If a scanner sees only `401`, `403`, `407`, TLS failures, or timeouts, report **connectivity error / missing coverage** rather than declaring the system safe.

Combining **OWASP ZAP** at runtime with **Semgrep/CodeQL** on source lets **DEVSECOPS_SAST_DAST** teams cross-verify issues across code, network, and deployment. Proper proxy and certificate configuration does more than make the scanner run—it ensures every vulnerability conclusion rests on **verifiable request/response paths, authorization, TLS integrity, and observed scope**.
