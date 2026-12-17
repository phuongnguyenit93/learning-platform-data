# Differences Between curl, Postman, and Applications Caused by Proxies, TLS, or Headers

A partner API returns `200 OK` when an engineer runs `curl` on a laptop and when testing in Postman. Yet a Java service deployed in a container receives `407 Proxy Authentication Required`, `SSLHandshakeException`, or `403 Forbidden`. Other times all three tools return `200` but different bodies. Jumping to the conclusion that "the API works intermittently" often leads teams to fix the wrong thing: increasing timeouts, disabling certificate verification, or retrying a permanent configuration error.

**Commands that look identical do not necessarily produce the same HTTP exchange.** Outcomes are shaped by proxies, DNS and network namespaces, TLS trust, SNI, ALPN/HTTP versions, client certificates, headers, cookies, redirects, body encodings, connection reuse, and the identity each tool presents. Accurate diagnosis requires comparing **the actual request over the same network path and authentication mechanism**, not just comparing the visible URL.

This lesson belongs to the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module scope covers designing reliable HTTP clients for service integration — URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios using JDK `HttpClient`, Spring `RestClient`/`WebClient`. This lesson establishes an investigation workflow for differences between `curl`, Postman, and applications using Java 17 and Spring Boot 3.x/Spring Framework 6.x examples with notes on version differences. No additional `SPECIAL_NOTE` requirements apply.

> **Troubleshooting rule:** Never modify production simply because another tool can call the API. First verify **execution location → route/proxy → TLS → wire bytes/headers → redirects/auth → response/error mapping**. Keep TLS protections and secrets intact; change one hypothesis at a time.

## 1. Three Tools, Three Environments, Three Execution Paths

| Component | curl in a Shell | Postman | Java/Spring Application |
| --- | --- | --- | --- |
| Execution location | Host/container where `curl` runs | Desktop application, agent, or other runtime depending on mode | JVM process, real container/pod/VM |
| Proxy | Proxy flags and curl-specific environment variables | Proxy settings, system proxy, or agent settings | `ProxySelector`, JVM properties, client connector/request factory |
| TLS trust | curl build's TLS backend, OS store/CA bundle depending on build | Trust settings and custom CAs/certs per Postman runtime | JSSE default/custom `SSLContext`, truststore, Java security providers |
| Client certificate | `--cert`/`--key` or OS key store depending on build | Client certificates per host/runtime | `KeyManager`/keystore/`SSLContext`, framework SSL bundles |
| Headers/cookies | Flags and cookie jar if enabled | Collection headers, auth helpers, cookie jar, scripts | Client defaults, interceptors/filters, security context |
| Redirect | Per `--location` and options | Postman settings/runtime | `HttpClient.Redirect`, connector/client settings |
| HTTP version | Per build and `--http1.1`/`--http2` flags | Runtime and settings dependent | JDK/Apache/Reactor Netty, ALPN, origin support |
| Timeout/retry | Flags or wrapper scripts | Runtime/collection scripts | App policy, SDK, gateway, pool, transport |
| Observability | Verbose/trace, timings, response metadata | Postman Console and response details | Metrics/traces/logs, request interceptors, network diagnostics |

Never apply a single assumption across all tool versions. One Windows curl build uses Schannel and the Windows certificate store, whereas another uses OpenSSL with a CA bundle. Postman desktop and cloud/agent runtimes can hold different network settings. A JVM inside a pod **does not automatically inherit** proxies or root CAs used by your laptop's browser or terminal.

### 1.1. Reconstruct the Network Path Diagram

```mermaid
flowchart LR
    A["curl shell<br/>laptop"] --> P1["Shell proxy config"]
    B["Postman / agent"] --> P2["App/agent proxy config"]
    C["Java JVM<br/>container"] --> P3["ProxySelector / HTTP connector"]
    P1 --> N["Corporate proxy?"]
    P2 --> N
    P3 --> N
    N --> T["TLS handshake / possible TLS inspection"]
    T --> O["Origin API"]
```

Arrows show **possible paths**, not a claim that all three always traverse the same proxy. Without a proxy, clients connect directly to the origin. A corporate proxy may merely tunnel TLS using `CONNECT` or perform TLS interception with a corporate CA. Those two modes impose distinct trust requirements.

### 1.2. Align the Vantage Point Before Comparing

Comparing "laptop curl succeeds" against "Java in Kubernetes fails" compares two variables simultaneously: **client implementation** and **network environment**. Take four measurements where authorized:

1. Run curl inside **the exact same runtime/container/network namespace** as the application or an authorized debug container with an equivalent network path.
2. Run a minimal Java client in a similar environment using the exact proxy/trust settings.
3. Run curl and Postman on a developer workstation, explicitly recording runtime/proxy/CA settings.
4. Capture an actual application request at the same time targeting the same authenticated API endpoint/tenant.

If curl cannot run inside a production pod due to missing binaries or permissions, use staging with matching egress policies and server-side network telemetry; **never install extra binaries into production** outside policy just to test.

## 2. What Does "Same Request" Actually Mean?

Compare requests across at least these layers:

| Layer | Must Match | Example Mismatch |
| --- | --- | --- |
| Logical operation | Business action, tenant, caller, time window | Postman uses an admin token; Java uses a service account |
| URI | Scheme, authority, path, query names/values, and encoding | `/a%2Fb` differs from `/a/b` |
| Method | GET/POST/PUT/PATCH/DELETE/HEAD | curl `--data` turns the request into POST |
| Headers | `Accept`, `Content-Type`, `Authorization`, `Host`/`:authority`, `Cookie`, custom headers | Postman adds cookies or scripted headers |
| Body | Exact payload semantics, charset, JSON structure, compression | Java sends form encoding; curl sends raw JSON |
| Routing | DNS answer, proxy/no-proxy, IPv4/IPv6, source IP | Partner allowlist only permits the laptop's egress IP |
| TLS | SNI, CA trust, hostname, mutual TLS, TLS version, ALPN | Java truststore lacks the corporate CA |
| Redirect | Follow/stop, origin changes, header forwarding | Postman follows 302; Java stops |
| HTTP protocol | HTTP/1.1 vs. HTTP/2, transfer encoding | Proxy does not support H2 upstream |
| Lifecycle | Connection reuse, timeouts, retries, concurrency | Java times out on pool pending; curl ran standalone |

A screenshot showing `GET https://api.partner.example/orders/42` across all three tools **does not prove** identical request bodies/headers/tokens, proxy paths, or TLS trust.

### 2.1. Defining a Safe Request Fingerprint

To compare without exposing secrets, record:

```text
operation       = get-order
method          = GET
scheme          = https
authority       = api.partner.example:443
uri_template    = /v1/orders/{id}
query_keys      = [include]
accept          = application/json
content_type    = absent
authorization   = bearer-present (do not log token)
cookie          = absent/present only
body_bytes      = 0
proxy_mode      = direct / corporate-http-proxy
http_version    = h1 / h2
tls_sni         = api.partner.example
trace_id        = internal trace context (not a metrics label)
```

Never log full URLs with signed queries, raw Bearer tokens, `Cookie` headers, or sensitive request bodies. Even hashes do not automatically make PII safe; tokens/IDs can be dictionary-correlated or create high-cardinality telemetry. Use allowlisted route templates and header-presence indicators for diagnostics.

## 3. Separate Symptoms from the Start

| Symptom | Primary Suspect Layer | Do Not Jump to Concluding |
| --- | --- | --- |
| `UnknownHostException` or resolution failure | DNS/resolver/network namespace | Wrong TLS certificate |
| `ConnectException: Connection refused` | TCP/proxy/port | HTTP 500 from API |
| Connection timeout | Route/firewall/proxy/connect budget | Server processed the request |
| `407 Proxy Authentication Required` | HTTP proxy authentication | Origin Bearer token is invalid |
| `PKIX path building failed` | Certificate chain/truststore/interception | Invalid HTTP `Authorization` |
| `No subject alternative DNS name` | TLS hostname verification | Rate limited |
| `bad_certificate`/TLS alert | Peer/client cert, protocol/cipher, trust | Invalid JSON body |
| `401 Unauthorized` | Origin/gateway authentication | Proxy 407 or TLS handshake |
| `403 Forbidden` | Permissions, WAF, allowlist, policy | Merely an expired token |
| `400`/`404` only in Java | URI encoding, Host, API version, request semantics | API is intermittent |
| `406`/`415` | `Accept`/`Content-Type`/body | Socket/network bug |
| `429` | Rate limits, identity or IP quota | Transport timeout |
| `301`/`302`/`307`/`308` | Redirect target/policy | "Tools handle it identically" |
| `200` yet different body | `Accept-Language`, cookies, identity, `Accept-Encoding`, cache | Random upstream data |
| Read timeout after TCP connect | Origin/proxy/response body stall, pool/wait policy | Connect timeout |
| Fails only under concurrency | Pool saturation, token refresh race, rate limit, retry storm | "curl always works" |

TLS errors occur **before any origin HTTP response**. Never map TLS/DNS/connect failures to `status=500` just to populate a metric; record error category/exception and unknown status per convention.

### 3.1. Layered Triage Flowchart

```mermaid
flowchart TD
    A["App result differs from curl/Postman"] --> B{"TCP / proxy connected?"}
    B -->|No| C["Check DNS, egress, proxy, port, timeout"]
    B -->|Yes| D{"TLS handshake completed?"}
    D -->|No| E["CA/truststore, hostname/SNI, mTLS, TLS version/ALPN"]
    D -->|Yes| F{"Origin HTTP response received?"}
    F -->|No| G["Proxy tunnel, read timeout, reset, stream"]
    F -->|Yes| H["Compare method/URI/query/headers/cookies/auth/body/redirect"]
    H --> I["Compare status, Content-Type, JSON, and error mapping"]
```

In practice a proxy can emit an HTTP response **prior to TLS with the origin** — for example, `407` when establishing a `CONNECT` tunnel. Therefore, status logging must identify the **source**: proxy vs. origin.

## 4. Proxies: The "Same URL" Can Take Two Completely Different Paths

A **forward proxy** receives requests on the client's behalf. For HTTP origins, the client may send an absolute-form URI to the proxy; for HTTPS origins, standard HTTP proxies receive `CONNECT host:443` to open a TCP tunnel, inside which the client conducts TLS directly with the origin.

```text
HTTP through forward proxy:
  client --HTTP GET http://api.partner.example/v1/orders/42-->
  proxy  --HTTP GET /v1/orders/42---------------------------> origin

HTTPS through HTTP proxy:
  client --CONNECT api.partner.example:443------------------> proxy
  client <--HTTP/1.1 200 Connection Established-------------- proxy
  client ==TLS handshake / encrypted HTTP stream============> origin
```

Under TLS interception, an organization may terminate TLS at the proxy, inspect traffic, and open a separate TLS session to the origin. In that case, the certificate **seen by Java** may be signed by a corporate CA rather than the origin's public chain. Trust the corporate CA via approved organizational policy instead of disabling certificate verification.

### 4.1. Common Proxy Configurations

| Type | Example | Note |
| --- | --- | --- |
| Explicit HTTP proxy | `http://proxy.corp.example:8080` | Both HTTP and HTTPS origins can traverse one forward proxy |
| HTTPS proxy | HTTPS *connection to the proxy* | Different from "using an HTTP proxy to reach an HTTPS origin" |
| SOCKS5 | `socks5://...` | Client vs. proxy DNS resolution depends on variant/implementation |
| System proxy/PAC | OS/browser auto-selects by URL | Neither JVM nor CLI is guaranteed to follow automatically |
| Transparent proxy | Network route intercepts traffic | Client may be unaware; certificates/policies still apply |
| No-proxy/bypass | Hosts/domains/IPs going direct | Syntax varies across curl, JVM, Netty, and Postman |

Every client follows different proxy selection rules. A wildcard or CIDR rule in `NO_PROXY` is not interpreted identically across all tools. When internal services or metadata endpoints require bypass, test with **concrete target hosts/addresses** rather than inferring from pattern strings.

### 4.2. curl Environment Variables Are Not JVM Configuration

Common variables:

```text
http_proxy=http://proxy.corp.example:8080
HTTPS_PROXY=http://proxy.corp.example:8080
ALL_PROXY=socks5://proxy.corp.example:1080
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local
```

With curl, lowercase `http_proxy` is honored; many curl builds deliberately ignore uppercase `HTTP_PROXY` for the `http` scheme due to historical CGI/header-injection risks. `HTTPS_PROXY`/`https_proxy` and `ALL_PROXY` work according to curl build/version rules. `NO_PROXY`/`no_proxy` specifies bypass rules; wildcard/CIDR/case-sensitivity support varies by tool and version.

**Never assume** JDK `HttpClient.newHttpClient()`, Reactor Netty, or Apache HttpClient reads these environment variables like curl does. The JVM normally uses `ProxySelector`, system properties, or connector configs; some frameworks/platforms map env vars into their own settings, which must be verified explicitly.

### 4.3. 407 Differs from 401

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-egress"
```

`407` means the proxy demands authentication; `401` with `WWW-Authenticate` usually comes from the origin/gateway. A wrong fix is adding origin `Authorization: Bearer ...` or copying the API token into `Proxy-Authorization`. Those two credentials belong to **separate trust boundaries**, and proxy credentials must only go to an authenticated proxy.

If `407` happens during `CONNECT` before TLS, the client never reaches an origin status; frameworks may surface a proxy tunnel failure instead of a 407 `RestClientResponseException`, depending on the transport. Never rely solely on exception class names while ignoring proxy logs.

### 4.4. Differences Across Deployment Environments

| Environment | What to Verify |
| --- | --- |
| Laptop shell | Which `curl` binary runs, shell proxy env vars, and CA bundle |
| Postman desktop | Postman's own proxy or system proxy; separate certificate settings |
| Docker container | Live process env vars, `resolv.conf`, CA/JVM truststore |
| Kubernetes pod | Egress network policy, service mesh sidecar, DNS search domains |
| CI runner | Proxy env, trusted CAs, network ACLs, and ephemeral credentials |
| Cloud runtime | NAT egress IP, firewall, private endpoints, split-horizon DNS |

Sometimes a laptop/Postman traverses a corporate proxy whose IP sits on the partner's allowlist, while cloud pods egress via a different NAT IP and receive `403`. That is an **egress/authorization policy** issue, not a Spring bug. Never "fix" it by spoofing `X-Forwarded-For`: upstream will ignore it or reject it as untrusted.

## 5. curl: Purposeful Diagnostics Without Exposing Tokens via Verbose Output

`curl` is invaluable for isolating variables. Before comparing, verify the exact executable and backend:

```bash
curl --version
```

The output shows curl version, TLS backend (OpenSSL, Schannel, etc.), HTTP/2 support, and built-in protocol features. Having `curl` on two machines does not mean their TLS stacks match.

### 5.1. Testing a Secret-Free Request

```bash
curl --http1.1 \
  --request GET \
  --header 'Accept: application/json' \
  --connect-timeout 3 \
  --max-time 10 \
  --output /dev/null \
  --write-out 'status=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.partner.example/v1/health'
```

This illustrative command targets an **approved safe endpoint** instead of carrying tokens or PII. `/dev/null` is a Unix sink; on Windows adjust for your shell (e.g., `NUL` in cmd) or write to a controlled temp file. `http_code=000` typically means curl received no HTTP response; it is **not** HTTP status 000 from the origin.

The timing fields are cumulative milestones per curl semantics, not a pristine per-layer isolation in all situations — especially under connection reuse, HTTP proxies, cached DNS, or redirects. `time_appconnect` typically captures TLS handshake completion (0 for plaintext HTTP). Use them as directional clues alongside transport and backend logs.

### 5.2. Comparing Proxy vs. Bypass

```bash
# Traverse an authorized HTTP proxy:
curl --proxy 'http://proxy.corp.example:8080' \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null --write-out '%{http_code}\n' \
  'https://api.partner.example/v1/health'

# Test direct connectivity only where bypass is permitted:
curl --noproxy '*' \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null --write-out '%{http_code}\n' \
  'https://api.partner.example/v1/health'
```

When direct fails at the firewall while the proxy succeeds, that reveals **egress routing**, not a license for production to bypass the proxy. If both succeed yet present different certificate chains, suspect TLS interception or different DNS/edge endpoints. Never embed `--proxy-user user:password` directly in shell history/process arguments; use approved credential mechanisms.

### 5.3. `-v` and `--trace` Can Leak Secrets

```bash
# Use strictly against approved test endpoints/data:
curl --verbose --request GET \
  'https://api.partner.example/v1/health'
```

Verbose/trace output can expose headers, cookies, URL query strings, proxy credentials, payloads, and redirect targets. Some curl versions partially redact certain sensitive headers, **yet this must never be treated as complete redaction**. Never upload raw traces to tickets or chat; share only logs scrubbed of tokens, cookies, URL secrets, and PII. `--trace-ascii`/`--trace` carry even higher risk by dumping transmitted/received bytes.

### 5.4. Using `--resolve` to Test DNS While Keeping the Hostname

```bash
curl --resolve 'api.partner.example:443:192.0.2.10' \
  --connect-timeout 3 --max-time 10 \
  'https://api.partner.example/v1/health'
```

`192.0.2.10` belongs to documentation example space, **not a real IP**; substitute only an approved IP. For **direct connections**, `--resolve` supplies an IP for the URL hostname while preserving Host/SNI and hostname verification against `api.partner.example`. This isolates DNS hypotheses **without disabling TLS verification**.

When traversing an HTTP proxy, the proxy may perform origin DNS resolution itself; client `--resolve` does not necessarily control which origin IP the proxy dials. Never assume `--resolve` behaves the same under proxy mode as direct mode. Behind CDNs/multi-region load balancers, pinning an IP bypasses routing policy and does not represent production.

### 5.5. Checking HTTP Version

```bash
curl --http1.1 --max-time 10 \
  'https://api.partner.example/v1/health'

# Only when your curl build supports HTTP/2:
curl --http2 --max-time 10 \
  'https://api.partner.example/v1/health'
```

`--http2` over HTTPS normally allows HTTP/2 negotiation via ALPN; it does not force the peer to accept H2. Verify the **actual negotiated protocol** and response rather than trusting the flag. If H2 fails while H1 succeeds, check proxy/ALPN/server support, stream resets, and HTTP/2-specific policies.

## 6. Postman: Hidden Settings Easily Produce "False Success"

Postman modifies requests in many places:

- Environment/collection variables can override URLs, tokens, queries, or headers.
- Authorization helpers can inject Bearer/Basic/OAuth headers.
- The cookie jar can send session cookies leftover from an earlier test.
- Pre-request scripts can add signatures, timestamps, bodies, or headers.
- Auto-redirect can silently walk across multiple URLs.
- Proxy settings, system proxies, and runtime/agent choices can route traffic differently from shell/JVM.
- SSL certificate verification and client certificate settings can alter TLS behavior.

### 6.1. Checklist for Inspecting a Postman Request

1. Confirm the **active environment** and the resolved base URL/path/query values.
2. Check inherited authorization at collection/folder/request levels, not just the Headers tab.
3. Inspect stored cookies for the hostname from prior login flows.
4. Review pre-request and collection-level scripts for payload/token mutations.
5. Verify auto-redirect settings and hop count; compare the final response against the **first response**.
6. Open Postman Console to inspect request method/URL and safely displayable headers.
7. Check which network/runtime agent is active and what proxy settings that runtime uses.
8. Verify SSL certificate verification is **enabled** and custom CAs/client certs match scope.
9. Record status, `Content-Type`, `Location`, `WWW-Authenticate`, and a redacted body.
10. Re-run in a clean cookie-free session and compare behavior with vs. without cookies.

**Never export and share Postman Console logs containing secrets** without auditing/redacting them. Capture request semantics as evidence, not live session credentials inside a ticket.

### 6.2. Why a Postman `200` Does Not Prove Java TLS Trust Is Correct

Suppose SSL verification was turned off in Postman during an earlier test against a self-signed server. Postman keeps showing `200` while Java rejects the certificate chain. **The fix is restoring verification and trusting the proper CA** for that environment, never copying a trust-all `SSLContext` into Java to get "the same result".

Similarly, Postman may carry an interactive user session cookie while the Java service uses a client-credentials token. A `200` backed by a cookie **proves nothing** about service token permissions; compare identities and scopes against the contract.

## 7. TLS: Certificate Chains, Truststores, SNI, mTLS, and ALPN

Over HTTPS, the TLS handshake finishes before HTTP requests/responses flow. A TLS failure prevents Java from ever transmitting `GET /v1/orders/42` to the origin, even when browsers or Postman open the same hostname effortlessly.

### 7.1. Five TLS Questions to Answer

| Question | Meaning | Evidence Needed |
| --- | --- | --- |
| Which server actually presented the cert? | Origin or TLS-inspecting proxy? | Certificate chain and egress/connection path |
| Is the certificate chain trusted? | Are root/intermediate CAs in the truststore? | PKIX trust path, issuer, trust anchor |
| Does hostname match SAN? | Is `api.partner.example` in DNS SAN? | Requested hostname, SNI, SAN |
| Is mTLS required? | Does origin demand a valid client certificate? | Client key material, TLS alerts, server logs |
| Is the protocol compatible? | TLS version, cipher, ALPN/H1/H2 | Negotiated TLS/HTTP versions, protocol errors |

### 7.2. Truststore vs. Keystore

A **truststore** holds trust anchors/certificates used to verify the peer — such as public roots or corporate/private CAs per policy. A **keystore/key material** holds the client private key and certificate chain when mutual TLS is needed. File extensions like `.p12` or `.jks` do not dictate role; inspect the contents and how they are wired into `SSLContext`.

Example:

```text
Java client:
  TrustManager -> verify server certificate chain + hostname
  KeyManager   -> offer appropriate client cert/private key for mTLS

Server:
  TrustManager -> verify client certificate (if mutual TLS)
  KeyManager   -> serve server certificate/private key
```

Never "fix" `PKIX` errors by importing a client private key into a truststore or writing an `X509TrustManager` that always returns cleanly. Verify the certificate chain, trust anchors, validity dates, SANs, and network path instead. In corporate TLS-inspection setups, add the corporate CA to an **approved trust configuration**, rather than copying random personal-laptop CAs wholesale.

### 7.3. SNI and Hostname Verification Are Not the Same Thing

- **SNI (Server Name Indication):** hostname sent by the client in the TLS ClientHello so servers/load balancers select the right certificate/virtual host.
- **Hostname verification:** client check verifying that the presented certificate covers the connection URL's hostname.
- **HTTP `Host`/`:authority`:** HTTP-layer authority used for post-TLS routing.

All three usually share the same hostname, yet they are **separate steps**. Manually setting `Host: api.partner.example` does not alter SNI or hostname verification when the client actually dials `https://192.0.2.10`. Wrong SNI can fetch a gateway's "default certificate" and trigger `No subject alternative DNS name`.

**Never disable endpoint identification/hostname verification** to connect by IP instead of hostname; use proper URL hostnames and approved DNS/route mappings in authorized test environments.

### 7.4. Classifying TLS Failures

| Symptom | Common Causes | What to Check |
| --- | --- | --- |
| `PKIX path building failed` | Missing issuer/root, incomplete chain, TLS interception | Peer chain, JVM truststore, policy CA |
| `certificate expired/not yet valid` | Cert validity window or clock drift | `notBefore`/`notAfter`, system clock/NTP |
| `No subject alternative DNS name matching` | URL hostname mismatches SAN | Host, SNI, SAN, redirect target |
| `Received fatal alert: bad_certificate` | Likely mTLS/client certificate rejected by peer | Client keystore, issuer, EKU, server auth logs |
| `handshake_failure` | TLS versions/ciphers, cert/mTLS, policy | Handshake transcript and server logs |
| `protocol_version` | Incompatible TLS versions | Supported/negotiated protocol versions |
| `ALPN negotiation failed`/H2 error | HTTP version policy, proxy/LB | ALPN offer/selection, H1 comparison |
| Cert valid on laptop, fails in pod | Different CA stores/proxies/DNS/edge | Runtime trust and egress path |

TLS alerts rarely map 1:1 to a single cause; `handshake_failure` is simply a protocol-layer signal. Combine bounded TLS debug logs with proxy/server evidence.

### 7.5. Diagnostic Commands in Authorized Environments

```bash
# Inspect TLS chain with proper SNI (requires no HTTP token):
openssl s_client \
  -connect api.partner.example:443 \
  -servername api.partner.example \
  -showcerts -verify_return_error

# Inspect metadata/trust entries inside an organization-owned truststore:
keytool -list -keystore /secure/path/client-truststore.p12 \
  -storetype PKCS12
```

`openssl s_client` connects directly over the host network where executed; it **does not automatically use curl's HTTP proxy**. Some OpenSSL versions offer a proxy flag, so verify version support to replicate proxy paths accurately. `keytool` prompts for passwords; keep passwords out of command lines and logs. Never post full truststores/keystores, private keys, or raw handshake dumps in tickets.

On Java 17, you can **temporarily** enable JSSE diagnostics:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
```

Enable only in controlled staging/canary runs with time limits and log-volume caps; TLS debug logs reveal metadata, certificate chains, hostnames, and peer details while adding CPU/disk overhead. Disable immediately after collecting evidence. Never run full TLS debug across production traffic for hours.

### 7.6. What `curl -k` Does Not Prove

`curl -k`/`--insecure` forces curl to proceed without proper server certificate validation. If connectivity works only with `-k`, that **proves TLS verification is failing**, not that the endpoint is healthy. Turning off SSL verification in Postman creates the identical blind spot. Proper action: inspect hostname, CA chain, corporate proxy, client certificate, and truststore per security guidelines.

Never suggest a trust-all `SSLContext` or disabling hostname verification in real applications. Doing so exposes tokens, cookies, and sensitive payloads to man-in-the-middle interception.

## 8. JDK HttpClient: Proxies, TLS, and Redirects Belong on the Right Client

JDK `java.net.http.HttpClient` uses its own builder rather than Spring Boot's configured `RestClient.Builder`. Never assume shell `HTTPS_PROXY` is parsed by the JDK with curl's exact syntax and bypass semantics. To configure an explicit HTTP proxy, use `ProxySelector`:

### 8.1. Java 17: Configuring a Proxy per Client Instance

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PartnerJdkClient {
    private final HttpClient http;

    public PartnerJdkClient(String proxyHost, int proxyPort) {
        if (proxyHost == null || proxyHost.isBlank()
                || proxyPort < 1 || proxyPort > 65535) {
            throw new IllegalArgumentException("Invalid proxy");
        }
        this.http = HttpClient.newBuilder()
            .proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)))
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();
    }

    public HttpResponse<String> get(URI validatedUri)
            throws Exception {
        // validatedUri must target an allowlisted HTTPS origin.
        HttpRequest request = HttpRequest.newBuilder(validatedUri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();
        return http.send(request,
            HttpResponse.BodyHandlers.ofString());
    }
}
```

`ProxySelector.of(...)` routes requests through the specified proxy without inheriting curl's `NO_PROXY` rules. If certain hosts require bypass, implement a controlled `ProxySelector` policy tested against real URIs; never bypass via naive "hostname contains trusted" checks. `HttpClient.Version.HTTP_1_1` serves to **isolate protocol variables during diagnosis**, not always as optimal production config.

`connectTimeout` bounds establishing new connections; `HttpRequest.timeout` follows JDK semantics for an HTTP request. Total logical operation duration across queueing/retries/backoff can exceed it. `Redirect.NEVER` prevents silently sending auth scopes to another origin; if redirects are required, enforce and test an explicit redirect policy.

### 8.2. When No Proxy Is Needed

Never "fix" issues by removing the proxy without checking egress policy. For authorized direct connectivity, pass a `ProxySelector` returning `Proxy.NO_PROXY` for approved hosts; avoid mutating JVM-wide proxy properties inside tests where other clients share the process.

```java
import java.io.IOException;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;

ProxySelector directOnly = new ProxySelector() {
    @Override
    public List<Proxy> select(URI uri) {
        return List.of(Proxy.NO_PROXY);
    }

    @Override
    public void connectFailed(
            URI uri, SocketAddress address, IOException error) {
        // Report redacted proxy failure if appropriate.
    }
};

HttpClient direct = HttpClient.newBuilder()
    .proxy(directOnly)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

This illustrates a **direct-only policy for tests or authorized environments**, not advice to bypass corporate proxies. Never accept user-supplied `URI`s in external clients and dial private/internal addresses directly; enforce SSRF, redirect, and DNS-rebinding defenses at the egress architecture.

### 8.3. Inspecting TLS Metadata from `HttpResponse`

```java
HttpResponse<String> response = http.send(
    request, HttpResponse.BodyHandlers.ofString());

System.out.println("HTTP version = " + response.version());
response.sslSession().ifPresent(session -> {
    System.out.println(
        "TLS protocol = " + session.getProtocol());
    System.out.println(
        "TLS cipher = " + session.getCipherSuite());
});
```

This prints **protocol metadata only** inside controlled debugging. `sslSession()` is an `Optional` and is empty for plaintext HTTP. Never print tokens, headers, or full bodies, and keep debug logs off normal production requests. When HTTPS terminates at a TLS-inspecting proxy, the TLS session observed by the client terminates at the interceptor, not necessarily end-to-end with the origin.

## 9. Spring RestClient: Keep Boot Configuration While Identifying the Real Transport

In Spring Boot 3.2+/Spring Framework 6.1+, inject the Boot-configured `RestClient.Builder`. It receives Boot customizers, message converters, and `ObservationRegistry`. However, the **underlying request factory** can vary between environments depending on classpath dependencies and auto-configuration. Two services both using `RestClient` yet backed by Apache HC5, JDK HttpClient, or another factory can differ in proxy, TLS, redirect, and pooling behavior.

### 9.1. `RestClient` with a JDK Request Factory and Explicit Proxy

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class PartnerRestClientConfig {

    @Bean("partnerOrdersRestClient")
    RestClient partnerOrdersRestClient(
            RestClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl,
            @Value("${partners.orders.proxy-host:}") String proxyHost,
            @Value("${partners.orders.proxy-port:0}") int proxyPort) {

        HttpClient.Builder jdk = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER);

        if (!proxyHost.isBlank()) {
            if (proxyPort < 1 || proxyPort > 65535) {
                throw new IllegalArgumentException(
                    "Invalid proxy port");
            }
            jdk.proxy(ProxySelector.of(
                new InetSocketAddress(proxyHost, proxyPort)));
        }

        return bootBuilder
            .baseUrl(baseUrl)
            .requestFactory(
                new JdkClientHttpRequestFactory(jdk.build()))
            .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

This makes **proxy and transport configuration explicit**, rather than recommending replacing the default factory everywhere. Manually setting `requestFactory(...)` can override pools, SSL bundles, timeouts, or Boot customizers intended for another factory. Compare dependency/Boot versions and test the real Spring bean in context.

When `proxyHost` is blank, the code omits an explicit bypass policy, so JDK HttpClient falls back to the runtime's default `ProxySelector`. If production mandates "no proxy", express an explicit **direct policy** and test per environment rather than inferring it from an empty property. Conversely, in service-mesh deployments, traffic traverses the sidecar even without explicit Java proxy settings.

### 9.2. Service Adapter Preserving URI Templates and HTTP Status Handling

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class PartnerOrdersGateway {
    private final RestClient partner;

    public PartnerOrdersGateway(
            @Qualifier("partnerOrdersRestClient") RestClient client) {
        this.partner = client;
    }

    public String fetchOrder(String orderId) {
        return partner.get()
            .uri("/v1/orders/{id}", orderId)
            .retrieve()
            .onStatus(
                status -> status.value() == 429,
                (request, response) -> {
                    throw new PartnerRateLimitedException();
                })
            .body(String.class);
    }
}

class PartnerRateLimitedException extends RuntimeException {}
```

Here `onStatus` isolates `429` into a domain exception without retrying automatically. On Spring `RestClient.retrieve()`, default 4xx/5xx status handling throws `RestClientResponseException`; adapters can map specific statuses before returning upstream outcomes. Never treat `404` or `429` as "HTTP connection failed" just because the caller received an exception.

### 9.3. Why `RestClient.create()` Sometimes Behaves Differently

Framework's `RestClient.create()` and standalone `RestClient.builder()` **do not automatically inherit** Boot-managed customizers, `ObservationRegistry`, or SSL bundles. They may use a different request factory and codecs than production. If a reproduction snippet using `RestClient.create()` passes, still verify **the exact production-injected bean**.

### 9.4. Comparing Three Ways to Configure Proxies in Java

| Configuration Path | Scope | Notes |
| --- | --- | --- |
| `ProxySelector` on `HttpClient.Builder` | One JDK `HttpClient` instance | Explicit routing per client |
| JVM system properties like `https.proxyHost` | JVM network stack and supporting clients | Not read uniformly across libraries; global process scope |
| Spring/Apache/Netty request factory/connector | Specific client/transport | Dedicated version-specific APIs for proxy, TLS, and pools |

Never toggle `System.setProperty("https.proxyHost", "...")` between parallel JUnit tests; properties are process-wide and alter routing for other tests. Prefer injectable per-client configuration.

## 10. Spring WebClient/Reactor Netty: Proxies Live on the Connector, Not the URL

`WebClient` is a reactive HTTP abstraction; in most Spring Boot applications it runs atop Reactor Netty. Configuring a proxy on a JDK `HttpClient` **does not route `WebClient` through that proxy**.

### 10.1. Boot-Managed `WebClient.Builder` with a Reactor Netty Connector

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.transport.ProxyProvider;

@Configuration(proxyBeanMethods = false)
class PartnerWebClientConfig {

    @Bean("partnerOrdersWebClient")
    WebClient partnerOrdersWebClient(
            WebClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl,
            @Value("${partners.orders.proxy-host:}") String proxyHost,
            @Value("${partners.orders.proxy-port:0}") int proxyPort) {

        HttpClient transport = HttpClient.create()
            .responseTimeout(Duration.ofSeconds(5));

        if (!proxyHost.isBlank()) {
            if (proxyPort < 1 || proxyPort > 65535) {
                throw new IllegalArgumentException(
                    "Invalid proxy port");
            }
            transport = transport.proxy(proxy ->
                proxy.type(ProxyProvider.Proxy.HTTP)
                    .host(proxyHost)
                    .port(proxyPort));
        }

        return bootBuilder
            .baseUrl(baseUrl)
            .clientConnector(
                new ReactorClientHttpConnector(transport))
            .build();
    }
}
```

`ProxyProvider.Proxy.HTTP` here indicates the **forward proxy protocol type**, not that upstream uses plaintext HTTP. For `https://api.partner.example`, Reactor Netty tunnels HTTPS through the HTTP proxy per connector semantics. Test `CONNECT`, CA trust, authentication, and redirects in a real integration test. The snippet leaves proxy credentials unconfigured; if the proxy demands 407 authentication, pull credentials from an approved secret provider rather than hardcoding them.

Just like `RestClient`, replacing `clientConnector` can override SSL bundles, connection pools, or transport metrics configured by Boot. When production uses custom connection providers, proxy bypass rules, or mTLS, attach them **to the same transport**. Never enable `InsecureTrustManagerFactory` or disable hostname verification.

### 10.2. Reactive Lifecycle and Connection Errors

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Mono<String> result = partnerWebClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(String.class);
```

This only builds a `Mono`; HTTP I/O normally begins upon subscription. Calling the method while debugging without subscribing produces zero requests in proxy logs. For reactive errors, distinguish:

- `WebClientRequestException`: transport/connection/protocol problem, usually lacking an origin HTTP response.
- `WebClientResponseException`: HTTP error status per `retrieve()` default handling.
- Decode errors when the body fails JSON/codec parsing despite HTTP `200`.

`.timeout(Duration)` on a Reactor publisher differs from network `responseTimeout` and **completely differs** from proxy connect timeout. If requests wait in the connection pool queue before sending bytes, enforce an outer operation deadline.

### 10.3. Do Not Blame TLS for Every `WebClient` Error

A frequent failure mode: a servlet service invokes `webClient.get()...block()` for hundreds of concurrent requests, backing up the pool queue. Standalone `curl` remains fast while the app times out. Here the cause is **concurrency/pool saturation**, not TLS. Check pool active/pending counts, request rates, operation latency, retries, and upstream `429`/`503`.

## 11. Headers: Subtle Defaults That Alter Responses

### 11.1. Most Useful Comparison Matrix

| Header/Attribute | curl | Postman | Java/Spring | Possible Behavioral Difference |
| --- | --- | --- | --- | --- |
| `User-Agent` | `curl/<version>` per build | `PostmanRuntime/<version>` per runtime | Java/Apache/Netty may differ or omit | WAF, bot rules, routing |
| `Accept` | Often defaults to `*/*` | Per request config | App codecs/interceptors | `406`, different representation |
| `Content-Type` | `--data` defaults form; `--json` sets JSON | Raw JSON typically selects JSON content type | Must explicitly set `contentType`/media type for bodies | `415`, different parsing |
| `Authorization` | `-H`/auth flags | Inherited auth, scripts, OAuth helper | Token provider, interceptors/filters | `401`/`403`, wrong scope |
| `Cookie` | Only when cookie flags/headers supplied | Automatic cookie jar | Cookie store/filter if configured | Different user session |
| `Accept-Encoding` | Sent when `--compressed` enabled | Runtime compression negotiation | Client/transport configuration dependent | Gzip/br response, decode mismatch |
| `Host`/`:authority` | Derived from URL or overridden | Derived from URL/hidden headers | Transport derives from URI | Virtual-host routing, SNI mismatch |
| `Content-Length` / `Transfer-Encoding` | Per body mode/transport | Per runtime | Publisher/streaming | Upstream rejects chunked uploads |
| `Expect: 100-continue` | Added in certain cases | Runtime dependent | JDK has `expectContinue` | Proxy/server `417` or stall |
| `Accept-Language` | Per flags | Possibly collection-inherited | Services usually omit | Different locale/representation |
| `X-Correlation-ID` | If manually added | Scripts/environment | Interceptor/filter | Routing/log correlation |
| `Idempotency-Key` | If manually added | Script/random value | Per-logical-operation policy | Duplicate mutation on retry |

Defaults change across tool versions, HTTP versions, and API calls. **Never write assertions based on guesswork.** Inspect `RecordedRequest` on a local stub or authorized server-side request metadata.

### 11.2. `Host`, URI, and SNI

In HTTP/1.1, the `Host` header expresses target authority; in HTTP/2, the `:authority` pseudo-header fills that role. Never arbitrarily inject `Host`/`:authority` into a Spring client to "imitate curl" if the URL/TLS host differs: server routing may shift while hostname verification still validates the TLS host/URL.

**Dangerous example:**

```text
URL actual:   https://192.0.2.10/v1/orders
Host header:  api.partner.example
TLS cert SAN: api.partner.example
```

An IP URL still fails hostname verification even with a matching `Host` header. The safe fix is using the canonical URL hostname and resolving DNS/proxy/routing at the proper layer.

### 11.3. Header Names Are Case-Insensitive

`Authorization` and `authorization` name the identical header under HTTP semantics. Proxies/gateways normalize casing, and HTTP/2 requires lowercase wire names. Never troubleshoot solely around casing differences in logs. **Header values** and repeated-header semantics matter far more.

In particular, `Set-Cookie` can appear multiple times; never fold it into a single comma-joined header. `Vary`, `Cache-Control`, and `ETag` affect caching; if Postman sends a cookie/session cache absent in Java, differing response bodies may legitimately reflect negotiation/security context.

## 12. Body, Query, and Content-Type: HTTP Mismatches Disguised as Data Bugs

Two clients both issue `POST /v1/orders`, yet:

```bash
# curl --data-raw defaults to x-www-form-urlencoded
# even when the payload looks like JSON:
curl --data-raw '{"amount":125.50}' \
  'https://api.partner.example/v1/orders'

# Only newer curl versions support --json (curl 7.82.0+):
curl --json '{"amount":125.50}' \
  'https://api.partner.example/v1/orders'
```

In the first command, omitting `Content-Type` lets curl `--data`/`--data-raw` default to `application/x-www-form-urlencoded`; a JSON endpoint returns `415 Unsupported Media Type` or misparses it. With `--json`, curl sets both `Content-Type: application/json` and `Accept: application/json` per option semantics. Verify `curl --version` before copying flags.

### 12.1. Spring `RestClient` Sending Typed JSON

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(
    java.math.BigDecimal amount, String currency) {}

RestClient client = bootRestClientBuilder
    .baseUrl("https://api.partner.example")
    .build();

String response = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .body(new CreateOrderRequest(
        new java.math.BigDecimal("125.50"), "VND"))
    .retrieve()
    .body(String.class);
```

This **snippet** assumes an injected `bootRestClientBuilder` in a Spring Boot context with credentials attached via a dedicated provider. Never hardcode Bearer tokens. Jackson serializes fields/`BigDecimal` according to converter config rather than matching a raw `String`. In tests, assert **JSON structure** instead of raw key ordering.

### 12.2. Form-Encoded, Raw JSON, and Multipart Are Three Separate Contracts

| Body Mode | Typical Media Type | Wire Content |
| --- | --- | --- |
| Form URL-encoded | `application/x-www-form-urlencoded` | Form-encoded `a=1&b=2` |
| Raw JSON | `application/json` | JSON object/array/string |
| Multipart | `multipart/form-data; boundary=...` | Multiple parts with headers/boundaries |
| Binary | `application/octet-stream` or specific type | Raw bytes |
| Streaming JSON/NDJSON | `application/x-ndjson` or contract type | Streamed records |

If Postman selects `form-data` while Java sends JSON, `415`/`400` indicates a contract mismatch, not a missing proxy. Likewise, `+` carries different encoding rules in query strings vs. form bodies, and `%2F` represents a percent-encoded slash inside one path segment rather than a segment separator.

### 12.3. UTF-8, `Content-Length`, Streaming, and Chunked Encoding

Some legacy gateways do not accept chunked/streaming request bodies like modern servers do. `curl` may send fixed-length bodies with `Content-Length`, whereas a streaming Java publisher sends `Transfer-Encoding: chunked` under HTTP/1.1. HTTP/2 has no HTTP/1.1 chunked transfer coding. When Java fails exclusively on large bodies, inspect:

- Known length vs. unknown length.
- Whether the body publisher is replayable across retries/redirects.
- Charset and Unicode normalization.
- Compression, buffering caps, backpressure, and proxy limits.
- `Expect: 100-continue`/`417 Expectation Failed`.
- Remote `413 Payload Too Large` and `415 Unsupported Media Type`.

Never spoof a wrong `Content-Length` or disable TLS/proxies. Choose a body publisher/connector matching the contract and verify wire bytes against a local HTTP stub.

## 13. Redirects and Auth: The Final Response Can Mask a Wrong Turn

Suppose `https://api.partner.example/v1/orders/42` responds:

```http
HTTP/1.1 302 Found
Location: https://login.partner.example/session
```

Postman may auto-follow the redirect to the login page and show `200` HTML. Java with `HttpClient.Redirect.NEVER` returns the raw `302`. `curl` does not follow redirects without `--location` or equivalent options. Three different tool outputs reflect **the exact same origin decision**.

### 13.1. Key Redirect Status Codes

| Status | Brief Meaning | Caution with Bodies |
| --- | --- | --- |
| `301 Moved Permanently` | URI moved permanently | Some clients rewrite POST to GET historically |
| `302 Found` | Temporary redirect | Some clients rewrite POST to GET |
| `303 See Other` | Normally follow `Location` with GET | Do not resend the original POST body |
| `307 Temporary Redirect` | Preserve method and body semantics | Body must be replayable; check credential scope |
| `308 Permanent Redirect` | Preserve method and body semantics | Body must be replayable; check credential scope |

Redirect behavior also depends on library, version, same-origin vs. cross-origin rules, HTTP→HTTPS downgrades, and security policies. Never equate `302` on `POST` with `307`. A one-shot stream body **cannot replay** if a client attempts to follow `307`/`308`.

### 13.2. Two Trust Boundaries to Verify

- **Proxy authentication:** send `Proxy-Authorization` strictly to the authenticated forward proxy.
- **Origin authentication:** send `Authorization`/`Cookie` strictly to permitted origins/scopes.

Never attach a Bearer token as a default header on a client following arbitrary `Location` headers unchecked. If redirects must be followed, verify scheme, hostname, port, allowlist, path, credential forwarding rules, and method/body replayability **before every hop**.

### 13.3. Testing Redirects with Two Local Servers

```text
Server A (approved origin):
  GET /v1/orders/42 -> 302 Location: http://127.0.0.1:<port-B>/capture

Server B (unapproved origin):
  Record request count and headers.

Expected for a credential-bearing client with Redirect.NEVER:
  A receives exactly one request.
  B receives zero requests.
  Caller sees 302 or a controlled redirect policy error.
```

Throwing an exception **after** sending the token to server B is not a security pass. Tests must assert that B received zero requests/tokens. Never use real external hosts to probe token leaks; use two local server ports and synthetic credentials.

### 13.4. Different Tokens, Cookies, Identities, and Scopes

A `401`/`403` discrepancy can stem from:

- Postman carrying a privileged user OAuth token while Java uses a narrower client-credentials token.
- Differing `audience` or `issuer`, expiration, or clock skew.
- Postman cookies representing a logged-in browser session.
- Different partner tenant/role mappings per credential.
- WAF rules keyed on source IP, TLS client certificate, header, or `User-Agent`.
- Auth headers dropped on redirect, overwritten by an interceptor, or stale without refresh.

Never copy personal Postman credentials into production services to make bodies match. Use organization-provisioned test principals, inspect scopes/claims **without leaking secrets to logs**, and distinguish `401` from `403` per API contract.

## 14. HTTP Version, Compression, Connection Reuse, and Proxy Intermediaries

One URL can speak either HTTP/1.1 or HTTP/2:

| Topic | Possible Difference |
| --- | --- |
| HTTP/1.1 | Text headers, `Host`, optional `Transfer-Encoding: chunked` |
| HTTP/2 | Binary framing, `:authority`/`:method` pseudo-headers, multiplexed streams |
| ALPN | Protocol negotiation inside TLS handshake |
| Proxy tunnel | May terminate/translate protocols or block H2 |
| Compression | gzip/br/deflate per `Accept-Encoding` and client support |
| Connection reuse | Skips per-request DNS/handshake; pools can hold stale sockets |
| Idle eviction | Proxy/LB closes idle connections out-of-band |
| HTTP/2 stream reset | One stream failing need not drop the connection |

If `curl --http1.1` passes while Java HTTP/2 hits `GOAWAY` or stream resets, test Java `HttpClient.Version.HTTP_1_1` **to isolate the variable**, then examine upstream/proxy H2 behavior. Never assume HTTP/2 is universally broken or permanently disable H2 from one trial.

### 14.1. Compression vs. Garbled JSON

Sending `Accept-Encoding: gzip` lets the server return `Content-Encoding: gzip`. Transports vary in auto-decompression support and size limits. When a binary compressed body reaches an app using `BodyHandlers.ofString()`, output looks like corrupted text. Verify:

1. Which `Accept-Encoding` header was actually sent?
2. Which `Content-Encoding` and `Content-Type` came back?
3. Which transport/codec layer is responsible for decompression?
4. Is double-decompression or a `Content-Length` mismatch occurring?
5. Are body-size and decompression-bomb limits enforced?

Never dump full compressed bodies to telemetry; cap payload sizes and test with synthetic fixtures.

### 14.2. A Single `curl` Does Not Represent Service Pool Concurrency

Single `curl` runs carry negligible concurrency, while a production JVM runs hundreds of in-flight calls with pooling and retries. Load-only failures include:

- Exhausted pool acquisition queues.
- Proxy connection limits exceeded.
- Upstream `429` due to shared egress identity.
- Stale keep-alive connections reset by peers.
- Token provider races, cache locks, or refresh storms.
- Blocked Reactor event loops or exhausted servlet worker threads.

Monitor p95/p99 latency, pending pool acquisitions, active connections, per-origin rate limits, error taxonomy, and overall operation deadlines. "curl works" only proves **one path at one instant**.

## 15. Tiny Request Discrepancies That Break Calls

### 15.1. Percent-Encoding and Path Segments

`/orders/A%2FB` passes an encoded slash inside one ID segment, whereas `/orders/A/B` introduces a second path segment. Some gateways decode before routing, others reject encoded slashes or double-decode. Concatenating `"/orders/" + id` with `id="A/B"` in Java routes differently from Postman sending an encoded path.

Use library URI templates/builders and inspect the **actual wire request-target** at the server:

```java
String orderId = "A/B";
String result = restClient.get()
    .uri("/v1/orders/{id}", orderId)
    .retrieve()
    .body(String.class);
```

Never assume all URI builders encode template variables identically — especially `/`, `+`, `%`, and Unicode. In Spring, URI encoding mode and pre-encoded `URI` arguments change behavior; verify actual path bytes against the upstream contract.

### 15.2. Missing, Empty, and Repeated Query Parameters

`?filter=` differs from omitting `filter`; `?tag=a&tag=b` differs from `?tag=a,b` unless the contract equates them. One client strips null query values while another serializes `"null"`. If a partner verifies HMAC signatures over canonical query strings, **ordering and encoding** matter even when standard routers treat query multimaps as sets.

When checking signatures:

- Match canonical path/query/headers strictly to the contract algorithm.
- Compare byte sequences/hashes using **synthetic** payloads in tests; never paste production API keys into tickets.
- Separate timestamp skew and nonce replay from TLS/proxy errors.
- Do not sort query/headers manually unless the HMAC specification requires it.

### 15.3. Duplicate Headers or Gateway Modifications

An interceptor might inject `Authorization` on top of an application header; a proxy/gateway may normalize or reject duplicate headers. `Content-Type` can carry a different charset, and a wrong `X-Tenant-ID` triggers `403` rather than a JSON error.

Log **non-sensitive** counts/values of relevant headers. For `Authorization`/`Cookie`, record only type and presence/absence; validate scopes via test fixtures and authorized server-side metadata.

## 16. Attribution: Proxy, Origin, or Application Error?

An HTTP `503` can come from:

- A reverse proxy/load balancer unable to reach upstream.
- A forward proxy failing an egress route.
- An API gateway or service mesh sidecar.
- An overloaded origin service itself.
- Your application catching `RejectedExecutionException` and mapping it to inbound `503`.

Never label every `503` as "partner down" solely by status code. Inspect response headers/trace metadata, upstream logs, and authorized request correlation; headers like `Via`, `Server`, and `X-...` help yet **can be missing, altered, or spoofed**, never serving as sole proof.

### 16.1. Layer-to-Error Reference Table

| Layer | Example | Origin HTTP Status? | Remediation Direction |
| --- | --- | --- | --- |
| DNS | NXDOMAIN/SERVFAIL | No | Resolver, namespace, split DNS |
| Network/TCP | Connect refused/timeout | No | Route, firewall, port, proxy |
| Forward proxy | `407` | Not guaranteed | Proxy credentials/settings |
| TLS | PKIX/hostname/handshake | No | CA/trust/SNI/mTLS/version |
| Origin/gateway HTTP | `401`/`403`/`404`/`415`/`429`/`503` | Response from an HTTP tier | Auth/URI/body/quota/upstream policy |
| Content decoding | HTTP `200` + invalid JSON | Possibly `200` | Codec, `Content-Type`, charset |
| Domain mapping | Valid DTO yet unexpected state | Possibly `200` | Contract/validation |
| Local overload | Bulkhead rejects pre-send | No | Concurrency/queue/deadline |
| Client retry/redirect | Multiple attempts/hops | Hop-dependent | Policy/idempotency/security |

### 16.2. When Retrying Makes Things Worse

Never auto-retry:

- Certificate/hostname verification failures.
- Proxy authentication `407` with unfixed credentials.
- Origin `401`/`403` caused by policy or wrong scope.
- `400`/`415` caused by malformed bodies/media types.
- Redirect loops or non-allowlisted URLs.

`429`/`503` may be conditionally retried for safe/idempotent calls honoring `Retry-After`, remaining deadline, backoff+jitter, and retry budget. Never blindly retry a POST with an uncertain outcome; use stable idempotency keys/reconciliation per contract. **Classify** errors first rather than mapping all `IOException`s to "retry 3 times".

## 17. A/B Comparison Workflow: Vary One Variable Along the Same Network Path

The goal is not forcing every tool to say `200` at any cost, but isolating **which variable alters the outcome**. A clean test sequence:

| Round | Hold Constant | Vary Only | Evidence |
| --- | --- | --- | --- |
| A | URI/method/headers, same host | Laptop curl → curl inside app runtime | Network namespace/egress |
| B | Same runtime and URL | Direct → explicit proxy | Proxy routing, `407`, DNS |
| C | Same proxy/host | Version-appropriate TLS trust settings | Certificate chain/CA |
| D | Same TLS and route | HTTP/1.1 → HTTP/2 | ALPN/protocol mismatch |
| E | Same URL/protocol | Synthetic auth identity A → B | Auth/scopes/cookies |
| F | Same identity | `Accept`/`Content-Type`/body | Negotiation/serialization |
| G | Same request | Redirects off → policy-approved redirects | Hops/credential forwarding |
| H | Same client config | Concurrency 1 → realistic workload | Pool/quota/retry races |

Record timestamp, environment, and error category for each round. Never simultaneously change proxy, truststore, token, hostname, and HTTP version and then claim "TLS is fixed".

### 17.1. Comparison Worksheet for Incident Tickets

```text
Incident: outbound-orders-api-incident
Start/observation time: [UTC timestamp]
Application: [service + version + runtime]
Target route: GET /v1/orders/{id}
Data: synthetic or approved redacted order fixture

Client A: curl  / location: [same pod? laptop?]
Client B: Postman / runtime: [desktop agent?]
Client C: Java   / client library + request factory: [name/version]

Scheme/host/port: [normalized]
DNS answers / egress IP: [approved metadata]
Proxy mode: [direct / HTTP CONNECT / TLS-inspecting]
Proxy auth status: [not required / 407 / successful]
TLS: [issuer fingerprint, SAN matching, TLS version, ALPN]
Mutual TLS: [client certificate configured? yes/no]
Redirect hops: [count + sanitized destinations]
Request: [method, route template, query keys, header presence]
Response: [status source, content type, length, error category]
Client timing: [connect, TLS, total; with definition]
Next single-variable test: [specific hypothesis]
```

Never paste raw Bearer tokens, cookies, keystore passwords, signed URLs, private keys, or PII into tickets. A certificate fingerprint is only meaningful alongside **who presented the cert** and which chain was verified; never treat a fingerprint alone as proof of validity.

### 17.2. Normalize Requests Before Comparing

For every client:

1. Specify HTTP method explicitly (do not let `--data` silently trigger POST).
2. Match scheme/hostname/path, query encoding, and API version.
3. Explicitly set `Accept`/`Content-Type` per contract.
4. Use **equivalent-privilege test credentials** rather than pasting personal tokens into services.
5. Match redirect policies (usually disabled during initial triage).
6. Start with HTTP/1.1 to isolate transport variables, then run controlled H2 tests if relevant.
7. Keep TLS verification enabled with the same approved CA policy.
8. Record exact proxy mode and runtime location.
9. Use fresh sessions/isolated cookie jars when relevant.
10. Measure both final outcome and actual HTTP hops/attempts.

When APIs require timestamp/nonce signatures, compute fresh valid signatures per request per canonicalization contract. Never copy an expired Postman signature into Java and conclude the Java signing library is broken.

### 17.3. Never Force Identical Outputs Across Different Identities

An API may legitimately return `200` to an admin token and `403` to a read-only service principal. Ask **what contract applies to each identity**, rather than trying to grant the service admin privileges. For auth discrepancies, work with owners to grant proper scopes/roles or update contracts instead of loosening production permissions arbitrarily.

## 18. JUnit + MockWebServer: Verifying Wire Requests with Synthetic Data

Spring Test's `MockRestServiceServer` intercepts exchanges at the request factory without opening sockets; it excels at testing Spring URI/header/status mapping. To test **real HTTP** and capture exact wire request-targets/headers, use `MockWebServer` or WireMock listening on loopback. Using `@SpringBootTest` does not prove socket I/O occurred if the request factory was mocked.

### 18.1. Example Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

The `MockWebServer` API below aligns with OkHttp 4.x; other versions may vary packages/APIs. Keep dependency management consistent with your build. Never add mock servers to production runtime dependencies just to debug.

### 18.2. JDK HttpClient Sending Exact Request-Target and Headers

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkClientWireContractTest {
    @Test
    void sendsExpectedPathQueryMethodAndAcceptHeader()
            throws Exception {
        MockWebServer origin = new MockWebServer();
        origin.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-test-42\"}"));
        origin.start(); // OS assigns ephemeral port.

        try {
            HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    origin.url(
                        "/v1/orders/ord-test-42?include=items").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header(
                    "Authorization", "Bearer synthetic-test-token")
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertTrue(response.body().contains("ord-test-42"));

            RecordedRequest sent = origin.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals(
                "/v1/orders/ord-test-42?include=items",
                sent.getPath());
            assertEquals("application/json",
                sent.getHeader("Accept"));
            assertEquals("Bearer synthetic-test-token",
                sent.getHeader("Authorization"));
            assertEquals(1, origin.getRequestCount());
        } finally {
            origin.shutdown();
        }
    }
}
```

This proves Java builds an HTTP/1.x request matching expected body/headers against a stub. It **does not** test corporate proxies, production truststores, real partner auth, or mTLS. When verifying production Spring wiring, inject the Spring-configured `RestClient`/`WebClient` bean and override its base URL to point to the mock server via a dynamic test property.

### 18.3. Checking `Content-Type` on Real JSON POSTs

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record SyntheticOrder(BigDecimal amount, String currency) {}

class SpringJsonWireContractTest {
    @Test
    void sendsJsonMediaTypeAndExpectedBody() throws Exception {
        MockWebServer origin = new MockWebServer();
        origin.enqueue(new MockResponse().setResponseCode(201));
        origin.start();
        try {
            RestClient http = RestClient.builder()
                .baseUrl(origin.url("/").toString())
                .build();
            var result = http.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new SyntheticOrder(
                    new BigDecimal("125.50"), "VND"))
                .retrieve()
                .toBodilessEntity();
            assertEquals(201, result.getStatusCode().value());

            var sent = origin.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("POST", sent.getMethod());
            assertTrue(sent.getHeader("Content-Type")
                .startsWith("application/json"));

            var tree = new ObjectMapper().readTree(
                sent.getBody().readUtf8());
            assertEquals("VND", tree.get("currency").asText());
            assertEquals(
                0, tree.get("amount").decimalValue()
                    .compareTo(new BigDecimal("125.50")));
        } finally {
            origin.shutdown();
        }
    }
}
```

In integration tests, reuse Boot's configured codec/`ObjectMapper` if the bug involves naming or date/time modules. JSON field order is insignificant; assert parsed tree/body semantics rather than raw strings.

## 19. JUnit: Prove Java Routes Through the Proxy Before Blaming the Proxy

HTTP forward proxies for **HTTP origins** receive requests with absolute-form targets. A single `MockWebServer` can act as a **fake proxy** without dialing any real origin:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class JdkForwardProxyTest {
    @Test
    void httpRequestGoesToSelectedProxyNotRealOrigin()
            throws Exception {
        MockWebServer fakeProxy = new MockWebServer();
        fakeProxy.enqueue(new MockResponse()
            .setResponseCode(407)
            .addHeader(
                "Proxy-Authenticate", "Basic realm=\"synthetic\""));
        fakeProxy.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(new InetSocketAddress(
                    "127.0.0.1", fakeProxy.getPort())))
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(
                        "http://api.partner.example/v1/health"))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(407, response.statusCode());
            var recorded = fakeProxy.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("GET", recorded.getMethod());
            assertTrue(recorded.getRequestLine().contains(
                "http://api.partner.example/v1/health"));
            assertEquals(1, fakeProxy.getRequestCount());
        } finally {
            fakeProxy.shutdown();
        }
    }
}
```

`MockWebServer` **does not forward to `api.partner.example`**; it acts purely as a mock proxy receiving the request. This verifies that Java routed the request to the selected proxy and classified `407` as a proxy response. `api.partner.example` is strictly an **example** hostname; it is never resolved or dialed directly once routed to the proxy.

### 19.1. HTTPS Through a Proxy Requires Testing `CONNECT` Separately

```text
For HTTPS origin:
  Client -> proxy: CONNECT api.partner.example:443 HTTP/1.1
  Proxy -> client: 407 Proxy Authentication Required
  TLS to origin: NOT STARTED
  Origin HTTP GET: NOT SENT
```

To verify against a local stub, run a proxy responder capable of recording `CONNECT` and returning `407`, then assert `CONNECT host:443` reached the proxy. **Do not assume JDK HttpClient returns `HttpResponse` status 407** on tunnel failures; implementations commonly throw a transport/tunnel exception instead. Assert that the **proxy recorded `CONNECT`** and verify the final error category rather than forcing every TLS/proxy error into `RestClientResponseException`. With a full tunneling HTTP proxy, add approved test-CA/TLS checks to test end-to-end handshakes.

### 19.2. Proxy Auth Tests Must Never Use Real Credentials

When configuring JDK `Authenticator`:

- Bind a scoped instance per client; never call `Authenticator.setDefault` in parallel tests.
- Supply proxy credentials strictly when `RequestorType.PROXY` matches allowlisted proxy host/port.
- Use synthetic usernames/passwords in tests; production uses approved secret providers.
- Test how your proxy `Proxy-Authenticate` scheme behaves, as newer JDK security policies disable Basic tunneling over HTTPS proxies by default.
- Never relax JVM-wide security policies just to pass a test if organizational policy forbids weak schemes.

HTTP proxy credentials differ from origin Bearer tokens. Never copy `Authorization` to `Proxy-Authorization` "just to see if it works".

## 20. Proper JUnit HTTPS Testing: Test-Only CA, Never Trust-All

To safely reproduce CA/truststore discrepancies, run an HTTPS stub using a **test-only certificate** paired with a truststore trusting solely that certificate. This proves the JVM client performs real handshakes and trust-chain checks in a controlled sandbox.

### 20.1. TLS Test Dependencies

Beyond `mockwebserver`, OkHttp 4.x provides `okhttp-tls` for test fixtures:

```xml
<dependency>
  <groupId>com.squareup.okhttp3</groupId>
  <artifactId>okhttp-tls</artifactId>
  <version>4.12.0</version>
  <scope>test</scope>
</dependency>
```

### 20.2. HTTPS Stub with `localhost` SAN

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

class JdkTlsTrustTest {
    @Test
    void succeedsWithExplicitTestTrustAnchorAndCorrectHost()
            throws Exception {
        HeldCertificate serverIdentity =
            new HeldCertificate.Builder()
                .commonName("localhost")
                .addSubjectAlternativeName("localhost")
                .build();
        HandshakeCertificates serverTls =
            new HandshakeCertificates.Builder()
                .heldCertificate(serverIdentity)
                .build();

        MockWebServer origin = new MockWebServer();
        origin.useHttps(serverTls.sslSocketFactory(), false);
        origin.enqueue(new MockResponse().setBody("secure"));
        origin.start();

        try {
            KeyStore trust = KeyStore.getInstance("PKCS12");
            trust.load(null, null);
            trust.setCertificateEntry(
                "local-stub", serverIdentity.certificate());

            TrustManagerFactory managers =
                TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            managers.init(trust);

            SSLContext ssl = SSLContext.getInstance("TLS");
            ssl.init(
                null, managers.getTrustManagers(),
                new SecureRandom());

            HttpClient client = HttpClient.newBuilder()
                .sslContext(ssl)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    origin.url("/health").uri())
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("secure", response.body());
            assertTrue(response.sslSession().isPresent());
        } finally {
            origin.shutdown();
        }
    }
}
```

This example uses a **test-scoped CA/trust anchor**, preserving hostname verification and avoiding `InsecureTrustManagerFactory`. To test hostname mismatch, generate a certificate with a SAN other than `localhost` and assert handshake failure rather than disabling checks. `okhttp-tls` API details may vary across major versions; pin versions in your test build.

### 20.3. Never Use This Test CA in Production

Never export test self-signed keys/certificates into global production truststores. For production deployments, rely on approved corporate CAs, truststores scoped per app/partner, certificate rotation, and proper secret management. The test above verifies **correct JVM trust mechanics**, not that a real partner certificate is trusted.

### 20.4. mTLS Must Be Tested on Both Sides

A passing server-only TLS test **does not prove mTLS**:

1. Server mandates client authentication.
2. Server trusts the matching test client CA.
3. Java client configures a `KeyManager` with synthetic client cert/private key and a truststore trusting the server CA.
4. Requests succeed when the right client cert is presented.
5. Requests fail when the cert is missing or wrong.
6. Private keys, keystore passwords, and credential blobs stay out of CI logs.

If Postman succeeds because a per-host client certificate is configured while Java lacks a keystore/client key, the failure is missing mTLS — not a missing Bearer token. Both client certificates and application-level auth may be required simultaneously.

## 21. Incident Runbook: curl 200, Postman 200, Java Fails

This workflow minimizes production changes while keeping evidence safe. **Start from the exact failure**, not a pre-chosen fix.

### Step 1. Collect Symptoms Without Exposing Secrets

Record:

- UTC timestamp and service version/deployment.
- URI template, method, scheme/host/port, HTTP version if known.
- Execution location per client (laptop, Postman runtime, container/pod).
- Error classification: exception class + redacted root cause, origin/proxy response status if present.
- Attempt/hop counts, timeouts, redirects, connection pool saturation.
- Trace ID (kept in tracing/logs, **never** added to metric labels).
- Egress IP/proxy mode/DNS results safe for sharing.

Never paste entire `application.yml` files holding secrets or raw request headers; secrets rarely help triage.

### Step 2. Pinpoint Which Layer Was Reached

```text
DNS query/answer?
    -> TCP connect to proxy/direct target?
        -> (if HTTPS via HTTP proxy) CONNECT accepted?
            -> TLS handshake, certificate verified?
                -> HTTP request sent?
                    -> HTTP response received?
                        -> body decoding/domain mapping complete?
```

If the root cause is `SSLHandshakeException` before HTTP exchange, stop tweaking `Accept` or DTO mappers. If Java receives `415` from the origin, do not touch the truststore since TLS already succeeded enough for the server to reply.

### Step 3. Determine the Actual Proxy

1. Inspect the application runtime's network policies/egress path, not just shell env vars.
2. Identify the active request factory/connector implementation.
3. Check explicit proxies, default `ProxySelector`, system proxies, and no-proxy rules.
4. Inspect `407`, `CONNECT`, proxy auth schemes, and proxy logs.
5. Check whether the proxy intercepts TLS; compare presented certificate chains.
6. Where authorized, test direct/bypass strictly as an **A/B control**, then restore policy.

Never leave a diagnostic proxy bypass deployed permanently to production.

### Step 4. Inspect TLS Without Disabling Protections

- Does SNI match the URL hostname?
- Do SANs/certificate chains match and lie within validity dates?
- Does the JVM truststore include approved trust anchors?
- Are curl/Postman actually validating certificates?
- Is mTLS active and is the client cert identity/scope right?
- Does the proxy terminate TLS or simply tunnel?
- Are TLS versions/ciphers/ALPN compatible with the peer?

If a CA must be added, use scoped truststores and certificate management workflows rather than adopting `curl -k` habits in production.

### Step 5. Normalize HTTP Request Semantics

Against a local stub or approved echo endpoint, compare:

| Group | Fields to Compare |
| --- | --- |
| Method/URI | GET/POST, path template, encoded path, repeated query params |
| Negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` |
| Body | `Content-Type`, byte length, JSON structure, charset, transfer encoding |
| Auth | `Authorization` presence/scheme, token audience/scope **via secure inspection** |
| Cookies | Any cookies sent from a session jar |
| Redirect | Initial status, `Location`, hops, method rewrite, target origin |
| Protocol | HTTP/1.1 vs. H2, `Host`/`:authority`, `Expect` |
| Timing | DNS/connect/TLS/TTFB/total and pool acquire times |

If credentials are needed, use synthetic test accounts against approved echo endpoints. Never send production tokens to public "request bin" sites just to inspect headers; they log and retain submitted secrets.

### Step 6. Reproduce at the Closest Layer and Add a Regression Test

- Proxy routing/`407` → local forward proxy stub asserting proxy routing and 407 classification.
- Missing CA/SAN → local HTTPS stub with test CA plus negative trust/hostname cases.
- Missing `Authorization` → `MockWebServer` `RecordedRequest` assertion with a synthetic token.
- `415` → test POST `Content-Type` and real JSON body.
- Unexpected redirect → two local servers proving credentials do not leak across origins.
- Wrong URI encoding → `RecordedRequest` path/query check.
- HTTP/2/proxy bug → controlled H1/H2 A/B test against stub/proxy.
- Load-only failures → concurrency test exercising pools, auth refresh, and retry budgets.

Consider the root cause closed only once a regression test passes at the right layer. A mapper unit test never proves proxy `CONNECT` works; a local HTTP stub never proves a corporate CA landed inside the pod.

### Step 7. Remediate with Minimal Blast Radius

Priority steps:

1. Fix proxy/CA/request factory settings on the **exact client**.
2. Fix token audience/scope or origin policy rather than borrowing personal credentials.
3. Fix `Content-Type`/URI encoding/redirects per contract.
4. Keep timeouts/retries bounded; stop retrying TLS/auth config errors.
5. Verify in canary or staging along the matching egress path.
6. Monitor response success, handshake errors, `407`, `401`/`403`, p95 latency, and retries.
7. Roll back immediately if metrics degrade or credentials leak.

Never mutate global JVM proxy/security properties for all partners just because one partner failed, unless standardized intentionally and impact-tested everywhere.

### Step 8. Close the Incident with Evidence

A strong root-cause report follows this structure:

```text
Symptom:
  Java pod failed with SSLHandshakeException; curl on laptop 200.
Scope:
  Only partner orders from namespace integration-prod; synthetic replay.
Root cause:
  Pod Java truststore lacked approved TLS-inspection CA on egress proxy.
Evidence:
  Proxy CONNECT succeeded; proxy-presented chain issuer differs;
  direct path not permitted; new scoped truststore validates chain.
Change:
  Deploy approved CA via secret/config lifecycle; no trust-all.
Validation:
  JDK client on same egress path 200, mTLS/auth unchanged,
  error-rate and retry counts return to baseline.
Prevention:
  Startup truststore inventory, test-CA TLS integration test,
  release gate for proxy/CA changes, certificate rotation runbook.
```

All examples above are synthetic. If a certificate belongs to network infrastructure outside service ownership, partner with network/security teams while preserving proper log retention and least privilege.

## 22. Real-World Scenarios and How to Distinguish Them

### Scenario A — Laptop Succeeds, Kubernetes Pod Reports PKIX

**Observation:** Laptop `curl` returns 200. Java in a pod throws `SunCertPathBuilderException: unable to find valid certification path to requested target`.

**Competing hypotheses:**

- Laptop traverses corporate TLS inspection and trusts the corporate CA; pod has a different truststore.
- Pod egress proxy uses a different route presenting another peer chain.
- Pod uses a different JDK base image lacking root/intermediate CAs.
- Host/SNI resolves differently.

**Verification:** Capture peer chain/issuer and TLS protocol along the same egress path, compare the JVM truststore against approved CAs, and test a scoped truststore. **Never** ship `--insecure`/trust-all. Afterward, verify hostname verification remains enabled and responses match the intended identity.

### Scenario B — curl Through Proxy Returns 200, Java Returns 407

**Observation:** `curl` uses shell/credential-manager proxy auth; Java carries only an origin Bearer token.

**Plausible cause:** HTTP proxy demands `Proxy-Authorization` before opening the `CONNECT` tunnel; Java lacks a proxy `Authenticator` or uses a scheme blocked by security policy.

**Verification:** Inspect proxy logs + `CONNECT` `407` and `Proxy-Authenticate` scheme; test a local proxy stub with synthetic credentials. Never copy the origin Bearer token as a proxy password. Route fixes through approved proxy credentials/policies.

### Scenario C — Postman Returns 200 via Session Cookie, Java Gets 403

**Observation:** Postman logged in via an interactive browser flow holding an admin session cookie. Java sends a client-credentials token with a read-only scope.

**Root cause:** Both calls use **different identities and authorization scopes**. Postman `200` does not mean Java's token is buggy if the contract limits endpoints to admins.

**Verification:** Retry Postman in a clean/cookie-free session and test a properly scoped service identity, reviewing `WWW-Authenticate`/safe authorization logs. Never embed admin cookies in production JVMs.

### Scenario D — curl Gets 201, Java Gets 415 Unsupported Media Type

**Observation:** `curl` passes `--json`; Spring Java sends a raw `String` body without `Content-Type` or sends form encoding.

**Verification:** Inspect `RecordedRequest` `Content-Type` and body. Switch to `.contentType(MediaType.APPLICATION_JSON)` with proper DTO/codecs. Do not alter proxy configs since Java already received an HTTP response from origin.

### Scenario E — Postman Gets 200 While Java Sees 302

**Observation:** Postman auto-follows redirects to `login.partner.example`; Java sets `Redirect.NEVER`.

**Verification:** Disable auto-follow in Postman, capture the **first response** (status + `Location`), and compare auth identities. Java does not necessarily want auto-redirects; `302` often signals missing auth/session. Crucially, never forward Bearer tokens across origins.

### Scenario F — curl HTTP/1.1 Passes, WebClient HTTP/2 Resets Streams

**Observation:** Fails only through a corporate proxy/LB under high concurrency; H1 over the exact same path runs fine.

**Hypotheses:** ALPN/H2 incompatibility, concurrent stream caps, proxy idle timeouts, or pool behavior.

**Verification:** Compare negotiated protocols, H2 stream reset reasons, and pool metrics. Run an H1/H2 A/B comparison along the same runtime/egress path holding all else equal. Never blame a "Java bug" if upstream proxy H2 behavior differs.

### Scenario G — Java Fails Only Under High Concurrency

**Observation:** Single `curl` calls succeed; at 500 in-flight requests the app sees timeouts or `429`.

**Hypotheses:** Pool acquire queueing, thread/event-loop starvation, remote quotas, retry amplification, or token refresh races. **Do not** suspect DNS/TLS when single calls pass.

**Verification:** Measure pending acquisitions, total logical deadlines, attempts/operation, remote rate-limit headers, p95/p99 latency, and token refresh concurrency.

### Scenario H — curl Connects Direct, Container Cannot Reach Hostname

**Observation:** Laptop curl bypasses the proxy via `NO_PROXY`; pod uses split DNS and network policies returning a unroutable private IP.

**Verification:** Compare DNS answers, resolvers, network namespaces, proxy bypass rules, and egress policies. `curl --resolve` on a laptop only probes DNS for direct runs; it never proves pod routing matches laptop routing. Never hand-edit production `/etc/hosts` or pin CDN IPs arbitrarily.

## 23. Observability: What Evidence Suffices to Compare All Three Tools?

Incidents require correlating evidence across **client**, **proxy/gateway**, and **origin**. Not every tool ships Micrometer, yet each tier emits status, timing, and protocol metadata under policy.

### 23.1. What to Collect vs. Omit

| Source | Useful and Safe Data | Never Record |
| --- | --- | --- |
| curl | Exit code, redacted URL, HTTP status, remote IP, connect/TLS/TTFB/total timings | Raw `--trace` containing credentials and PII |
| Postman | Runtime/agent type, status, redirect hops, resolved request metadata | Cookie jars, access/refresh tokens, client keys |
| JVM application | Exception root cause, HTTP status/source, route template, method, protocol, attempt count | `Authorization`, raw full URI with signed query, sensitive payloads |
| HTTP proxy | `CONNECT` target, proxy status, auth outcome category, upstream route | Passwords, `Proxy-Authorization`, decrypted bodies |
| Service mesh/LB | Inbound/outbound status, upstream connect failure, retry count | Unbounded per-user tags |
| Origin | Received method/route, request ID, auth decision category, body content type | Secrets, full token claims when unnecessary |
| TLS diagnostics | TLS version, cipher, certificate issuer/SAN, chain verification category | Private/session keys |
| Connection pool | Active, idle, pending acquire, timeouts, rejections | Per-request secret/ID labels |

Never use `trace_id`, `orderId`, or user-supplied hostnames as low-cardinality metric labels. With Spring Boot/Micrometer, HTTP client observations typically appear under `http.client.requests`, though meter/tag names vary across versions and exporters. Route templates like `/v1/orders/{id}` protect metric cardinality.

### 23.2. Distinguishing Spans from Logical Operations

One logical operation may retry three times, producing **three HTTP client exchanges** under **one business operation**. If Java hits a proxy `CONNECT` failure prior to HTTP, expected origin spans/statuses may never appear. Triage needs:

- Logical operation result/error/deadline.
- HTTP attempt count/status/error.
- Proxy `CONNECT`/`407` logs.
- TLS handshake failure category.
- Pool pending/acquisition duration.
- Any redirect hops and target trust boundaries.

Never conclude "no client span means no network attempt". Sampling, exporters, or handler hooks can drop spans; check proxy/server logs and connection telemetry.

### 23.3. Attaching Safe Correlation IDs

For synthetic tests or authorized integrations, send a bounded `X-Correlation-ID` header and inspect matching gateway/origin logs. Keep IDs out of metric dimensions and PII out of ID values. When propagating W3C Trace Context `traceparent`, enforce trust-boundary/baggage policies; never carry sensitive data in baggage.

### 23.4. Bounding SSL Debug and HTTP Wire Logging Windows

Diagnostics can include:

```text
JVM/TLS debug -> controlled staging/canary -> short retention
curl -v       -> synthetic request only      -> redact before sharing
Postman log   -> inspect metadata            -> never export cookie secrets
HTTP proxy    -> approved access logs        -> correlate CONNECT/status
Packet capture-> explicitly authorized       -> encrypted traffic by default
```

Packet captures expose IPs, SNI/DNS metadata, plaintext HTTP, or mTLS handshakes; never capture or distribute them casually. Encrypted TLS payloads remain unreadable without key material, and session keys must **never** be dumped just for "quick debugging" without explicit security authorization.

## 24. Common Mistakes That Drag Out Incidents

| Mistake | Consequence | Replacement |
| --- | --- | --- |
| "curl worked, API is fine" | Ignores egress/identity/TLS gaps | Compare identical runtime/network paths |
| "Postman got 200, Java should too" | Misses cookies/sessions/auto-redirects | Compare wire requests and hops |
| Setting shell `HTTP_PROXY` and assuming JVM reads it | Java routes direct or via another proxy | Explicit `ProxySelector`/connector config |
| Ignoring `NO_PROXY` matching differences | Internal hosts hit proxy or vice versa | Test tool-specific bypass policies |
| Overly broad wildcard bypasses | Traffic slips past egress security proxy | Allowlist policies verified by tests |
| Confusing `407` with origin Bearer errors | Fixes the wrong credentials | Separate `Proxy-Authorization` from `Authorization` |
| Copying API tokens into proxy auth | Leaks secrets across trust boundaries | Scoped proxy credential providers |
| Using `curl -k` as a CA fix | Drops TLS peer verification | Fix truststore/chain properly |
| Disabling Postman SSL verify and trusting `200` | Hides cert mismatches | Re-enable verify and install proper CA |
| Trust-all `X509TrustManager` | Exposes tokens/bodies to MITM | Controlled CA trust |
| Disabling hostname verification for IPs | Hides SNI/SAN/URL mismatches | Canonical URL hostnames |
| Changing only `Host` header for cert errors | Ignores TLS SNI/hostname verify | Separate TLS and HTTP authorities |
| Putting client private keys into truststores | Confuses trust vs. identity | `KeyManager` vs. `TrustManager` |
| Logging TLS debug on all prod requests | Log storms and metadata exposure | Time-boxed canary/staging |
| Constructing standalone `RestClient` unlike prod bean | Bypasses customizers/request factory | Inject Boot-managed client beans |
| Assuming `HTTPS_PROXY` configures Reactor Netty | Different proxy selection rules | Configure Reactor Netty connector |
| Switching transports without keeping SSL bundles | Alters mTLS/trust behavior | Test the real client/factory |
| Treating `curl --resolve` via proxy as pinning origin IP | Proxy resolves origin independently | Distinguish direct vs. proxy paths |
| Assuming `--http2` guarantees H2 negotiation | ALPN may pick H1 | Measure actual negotiated protocol |
| Checking only Postman's final status | Misses initial redirect and `Location` | Disable follow during triage |
| Forwarding Bearer tokens on cross-origin redirects | Credential leakage | Per-hop allowlists and auth scopes |
| Sending JSON via `--data` assuming JSON media type | `415`/misparse | Set `Content-Type` explicitly |
| Manually overriding wrong `Content-Length` | Framing/proxy failures | Let transport compute from publisher |
| Confusing `GET /a%2Fb` with `GET /a/b` | Changes routing/authorization | Test actual encoded paths |
| Putting raw URL queries into metric labels | Cardinality blowups and secret leaks | Route templates and allowlists |
| Treating `ConnectException` as origin HTTP 500 | Corrupts error taxonomy and retries | Transport error classification |
| Retrying every `IOException` including TLS certs | Storms hiding configuration errors | Error classification and retry budgets |
| Blaming partner downtime for proxy `503` | Misroutes owner/root cause | Log response source and proxy health |
| Ignoring connection pools on load-only failures | Blames network for local saturation | Track pool active/pending/acquire |
| Copying personal credentials out of Postman | Breaks least privilege | Proper service identities/scopes |
| Sending prod tokens to public request-bin tools | Secrets harvested externally | Local/approved echo servers + synthetic tokens |
| Comparing raw headers by casing/order | False diffs between H1 and H2 | Semantic comparison |
| Only unit-testing mappers after 407/PKIX errors | Never touches actual bug | Proxy/TLS integration tests |
| Mutating JVM proxy properties in parallel JUnit | Pollutes unrelated tests | Per-client configuration |
| Changing five things without prior evidence | Obscures true root cause | Vary one variable per A/B step |

## 25. Scenario Exercises and Solutions

**Scenario 1.** Terminal `curl` on a laptop returns 200; a Java pod throws `UnknownHostException`. Did the API server return an HTTP error?

**Answer:** No. Java could not resolve the hostname to obtain an origin response. Inspect resolvers, namespaces, DNS search domains, proxy policies, and source networks; re-test from the matching runtime.

**Scenario 2.** `curl` succeeds via `HTTPS_PROXY`; an unconfigured JDK `HttpClient` hits connect timeout. First thing to check?

**Answer:** Which `ProxySelector`/system properties the JVM uses and whether direct egress exists. Never assume JDK reads `HTTPS_PROXY` like curl. If a proxy is required, configure and test a scoped instance.

**Scenario 3.** JVM receives `407` calling `https://api.partner.example`; Postman returns 200. Should you rotate the origin Bearer token?

**Answer:** Hold off. `407` signals proxy authentication; check `CONNECT`, `Proxy-Authenticate`, and proxy credential policy. Origin Bearer tokens do not solve proxy 407s.

**Scenario 4.** Java fails with `PKIX path building failed`, while `curl -k` passes. Conclusion?

**Answer:** Bypassing certificate verification lets traffic pass; this points to a trust/chain/hostname defect, **not** a safe endpoint. Fix the CA/truststore/SNI properly instead of trusting everything.

**Scenario 5.** Postman has SSL verification off while Java keeps TLS verification enabled. Postman gets 200; Java handshake fails. Proper fix?

**Answer:** Re-enable Postman verification, inspect the chain/hostname, and trust the approved CA inside the JVM. Never replicate insecure settings.

**Scenario 6.** API mandates mTLS. Postman holds a host client certificate; Java holds only a CA truststore. What is missing?

**Answer:** Java lacks a client certificate/private key via `KeyManager`/client keystore (and possibly distinct credential authorization). Server truststores cannot substitute for client identity.

**Scenario 7.** `curl --data-raw '{"x":1}'` triggers 415 while `--json` passes. Likely cause?

**Answer:** Media-type mismatch: `--data-raw` defaults to `application/x-www-form-urlencoded`, whereas `--json` sends `application/json`. Inspect `Content-Type` and body on a stub.

**Scenario 8.** Java concatenates `"/orders/" + id` with `id="A/B"`, while Postman uses `A%2FB` in the path. Equivalent?

**Answer:** Not guaranteed. A literal slash splits segments; an encoded slash stays within one ID or may be rejected by gateways. Verify wire request-targets and URI encoding contracts.

**Scenario 9.** Postman shows `200` HTML while Java sees `302`. Is one client definitely misconfigured?

**Answer:** Not yet. Postman may auto-follow a 302 to a login page. Disable redirects and compare initial status/`Location`, auth scopes, and cookies.

**Scenario 10.** Java dials `https://192.0.2.10` with `Host: api.partner.example` and hits hostname mismatch. Why?

**Answer:** TLS hostname verification/SNI checks the TLS peer/URI hostname, unaffected by setting an HTTP `Host` header. Use the canonical URL hostname and policy-compliant route mapping.

**Scenario 11.** Both `curl --http2` and `curl --http1.1` succeed, yet Java H2 fails under concurrency. Rule out TLS?

**Answer:** Not completely. Check negotiated ALPN, H2 stream limits, proxy/LB H2 implementations, pools, and reset reasons. Run H1/H2 A/B tests in the same runtime/egress path keeping all else fixed.

**Scenario 12.** Java receives `200` with unreadable characters and `Content-Encoding: gzip`. What happened?

**Answer:** Compression/decoder mismatch or misread body bytes. Check `Accept-Encoding`, `Content-Encoding`, transport decompression, and charset rather than retrying or disabling TLS.

**Scenario 13.** Java `GET` via a proxy hits 407 prior to TLS. Must tests assert `RestClientResponseException` status 407?

**Answer:** No. For HTTPS `CONNECT`, the JDK/transport may throw a proxy tunnel exception without constructing an HTTP response. Assert that the proxy saw `CONNECT` and verify the error source/category.

**Scenario 14.** Postman carries an admin session cookie while Java uses a read-scope client-credentials token and receives 403. Should we grant admin permissions to the service?

**Answer:** Never automatically. Check the API contract and grant least-privilege scopes for the service principal; Postman's admin cookie is not proof of a bug.

**Scenario 15.** Swapping Boot's injected `RestClient.Builder` for `RestClient.create()` makes a test timeout vanish. Does that prove production is fine?

**Answer:** No. Bypassing Boot's builder can drop the real request factory, proxy, TLS bundle, timeouts, and `ObservationRegistry`. Always test the actual production bean against a local test URL.

**Scenario 16.** `curl --resolve` from a pod pointing at the origin IP still times out because traffic enters a corporate proxy. Why?

**Answer:** The proxy resolves origin hostnames/routes itself; client `--resolve` need not control upstream proxy dialing. Verify proxy DNS/routing directly.

**Scenario 17.** Java reports connect timeouts only at 500 concurrent requests; standalone `curl` is instant. Where to look?

**Answer:** Pool pending/acquire waits, thread/event-loop saturation, proxy concurrency caps, upstream `429`/`503`, retry amplification, and deadlines. Do not default to DNS/TLS blame.

**Scenario 18.** Response `503` includes a `Via` header looking proxy-generated. Guaranteed proxy fault?

**Answer:** No. Headers can be added/edited and multiple hops emit `503`. Correlate request IDs, proxy access logs, and origin telemetry to confirm origin vs. proxy authorship.

**Scenario 19.** A team suggests logging full `Authorization`/`Cookie` headers in production to diff against Postman. Recommended response?

**Answer:** Never log secrets. Use synthetic test principals, header-presence/type fields, and redacted metadata against an approved echo server. Follow secure diagnostics if scopes must be checked.

**Scenario 20.** A service sees `SSLHandshakeException` and retries three times per request. Does that help?

**Answer:** Almost never when certificates, trust, SNI, or config are broken. Retrying failed handshakes wastes CPU/sockets and hides root cause; fix TLS configuration and classify non-retryable errors properly.

## 26. Operations Checklist: Prove Equivalence or Isolate Differences

### Context and Network Path

- [ ] Documented exact **execution locations** for curl, Postman runtime/agent, and JVM service.
- [ ] Recorded versions: curl/TLS backend, Postman/runtime, JDK, Spring Boot/Framework, Apache/Netty transport.
- [ ] Matched API hostname/scheme/port, environment, and UTC comparison window.
- [ ] Verified DNS answers, resolvers, IPv4/IPv6, and relevant network namespaces.
- [ ] Verified source/egress IPs and partner allowlist policies.
- [ ] Identified direct, explicit proxy, service mesh, or TLS-inspecting proxy path.
- [ ] Checked `http_proxy`/`HTTPS_PROXY`/`NO_PROXY` inside the target runtime without assuming uniform syntax.
- [ ] Documented actual JVM `ProxySelector`, system properties, and active request factory/connector.
- [ ] Verified no-proxy rules for authorized hosts without unauthorized bypasses.
- [ ] Separated `407`, `CONNECT`, and proxy auth from origin HTTP auth.
- [ ] Kept `Proxy-Authorization` and origin Bearer tokens strictly within separate trust boundaries.

### TLS, Certificates, and Identity

- [ ] Identified TLS peer: origin vs. TLS-intercepting proxy.
- [ ] Verified certificate chain/issuer/trust anchor along the **exact egress path**.
- [ ] Verified JVM truststore/`SSLContext` follows policy with zero trust-all shortcuts.
- [ ] Enabled hostname verification; matched SAN/SNI to the URL hostname.
- [ ] Checked validity dates and system clocks/NTP for skew.
- [ ] Verified mTLS client key material/`KeyManager`, protecting private keys and passwords.
- [ ] Observed negotiated TLS versions, ciphers, ALPN, and HTTP protocol.
- [ ] Kept Postman SSL verification enabled so false successes cannot mask issues.
- [ ] Rejected `curl -k` as a remediation.
- [ ] Scoped temporary TLS diagnostics tightly with log redaction.

### HTTP Semantics and Data

- [ ] Matched logical operation, service identity, and contract scopes.
- [ ] Compared method, URI template, encoded paths, and query keys/repeated parameters.
- [ ] Verified `Accept`, `Content-Type`, charset, and JSON/form/multipart body format.
- [ ] Obtained authorization via approved providers without copying secrets into scripts/tickets.
- [ ] Checked Postman cookie jar/session state; never reused admin cookies in services.
- [ ] Avoided overriding `Host`/`:authority` to paper over TLS hostname errors.
- [ ] Inspected first redirect status, `Location`, and hops; prevented cross-origin token leaks.
- [ ] Verified `Accept-Encoding`/`Content-Encoding` compression and body decoding.
- [ ] Compared HTTP/1.1 vs. HTTP/2 by actual negotiated protocol, not just CLI flags.
- [ ] Tested `Content-Length`/chunked/replayable bodies and `Expect: 100-continue` where applicable.
- [ ] Separated body/error decoding and domain mapping failures from network errors.

### Application, Observability, and Regressions

- [ ] Tested the **production client bean/request factory/connector**, not a separate ad-hoc builder snippet.
- [ ] Scoped proxy/TLS configurations cleanly on JDK HttpClient, RestClient, WebClient, and SDKs.
- [ ] Separated connect timeout, response timeout, pool acquire time, and operation deadline.
- [ ] Audited concurrency/pools/rate limits when failures appear strictly under load.
- [ ] Classified failures cleanly across DNS, TCP, proxy `407`, TLS, HTTP response, decoder, domain, and local overload.
- [ ] Stopped mapping transport failures lacking origin responses to HTTP 500.
- [ ] Disabled retries on broken TLS/proxy/auth configs; bounded safe retries with budget/jitter.
- [ ] Added local MockWebServer/WireMock tests for suspected URI/header/body/status mismatches.
- [ ] Added local proxy tests verifying forward proxy/`CONNECT` behavior where needed.
- [ ] Added HTTPS stub tests with test CAs/hostname checks for TLS issues.
- [ ] Added cross-origin redirect credential-isolation tests for authorized clients.
- [ ] Correlated traces/metrics/logs via approved IDs without adding raw IDs to metric tags.
- [ ] Never disguised weakened auth/SSL checks behind improved TTR/p95/error-rate numbers.

### Incident Closure and Prevention

- [ ] Backed root-cause claims with **quantitative evidence or recorded wire requests**, not guesses.
- [ ] Varied one hypothesis per A/B round under consistent identity/route/network rules.
- [ ] Confirmed fix on the actual target environment and egress path.
- [ ] Checked regressions on sibling clients/partners after any shared config change.
- [ ] Prepared rollback/canary guards watching `407`, TLS failures, `401`/`403`, `415`, `429`, and `503`.
- [ ] Kept secrets, cookies, client keys, and raw PII out of tickets and CI artifacts.
- [ ] Documented proxy/CA/token/connector ownership and certificate rotation schedules.
- [ ] Added regression tests at the exact failing layer to prevent recurrence.

**Remember:** `curl`, Postman, and Java/Spring can run with **different runtimes, proxies, CA trusts, SNI, client certificates, redirects, cookies, and headers** even when displaying the identical URL. Start at the **real network path** and walk DNS/TCP → proxy/`CONNECT` → TLS → HTTP request/response → decode/domain; gather evidence via synthetic requests, local proxy/HTTPS stubs, and redacted logs. `407` is not `401`, TLS handshake failure is not HTTP 500, and `200` behind redirects/cookies does not guarantee service identity authorization. Fix issues through **proper proxy, truststore, authentication scope, and request construction** — never by turning off TLS verification, leaking tokens to foreign origins, or adding retries on top of misconfiguration.
