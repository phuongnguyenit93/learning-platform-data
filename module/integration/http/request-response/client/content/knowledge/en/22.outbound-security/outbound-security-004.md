# Validating Every Redirect Instead of Only the Initial URL

An HTTP client receives a user-supplied URL to fetch an image, read a webhook document, inspect metadata, or download a file. The application verifies that the first URL is **https://files.partner.example**, then lets the library automatically follow a **302 Location**. If that endpoint redirects to **http://127.0.0.1:8080/admin**, an internal IP, or a cloud metadata service, the client can access resources never meant for external users. The very same mistake can leak **Authorization: Bearer ...**, cookies, API key headers, or POST bodies to a new origin.

In outbound HTTP security, checking a URL **only once** does not control the redirect chain. **Every new `Location` is a new connection decision**: parse it, verify scheme/host/port/path, credential policy, network destination, and hop/deadline limits before letting the transport send the request.

This lesson belongs to the **Outbound Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module aims at designing reliable Java HTTP clients: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing. The focus here is **validating every redirect instead of only the initial URL**, especially when using **JDK HttpClient**, **Spring RestClient/WebClient**, **OkHttp**, DNS, TLS, and proxies.

After this lesson, you will be able to:

1. Distinguish **301, 302, 303, 307, 308**, relative vs. absolute `Location`, and method/body changes.
2. Explain why a valid initial URL can still lead to **SSRF, token leaks, HTTPS downgrades, or internal networks**.
3. Apply a **per-hop allowlist** policy, distinguishing origin, hostname, real IP, proxy, and trusted destination.
4. Recognize **userinfo, IP literals, IPv6, IDN, trailing dots, encoded paths, scheme-relative URLs, and ports**.
5. Understand **DNS rebinding/TOCTOU**, limitations of URL validation, and the necessity of egress controls.
6. Disable automatic redirects and process each hop manually in **JDK HttpClient, RestClient, WebClient, and OkHttp**.
7. Keep **Bearer tokens/cookies/client certificates** properly scoped; never forward them cross-origin.
8. Enforce hop counts, loop detection, overall deadlines, response limits, and retry budgets.
9. Test redirects to external origins, loopback/private IPs, cross-scheme targets, and credential leakage.

> **Scope:** Java 17+, Spring Framework 6.x, and compatible HTTP connectors. Redirect defaults and APIs may change across JDK, OkHttp, Reactor Netty, and request factory versions. Hostnames `example.com`/`example.net` and documentation IP `203.0.113.20` are illustrative only. Internal/metadata addresses are mentioned to describe risk, not as test targets on unauthorized systems. **Never use trust-all TLS in production.**

## 1. Core Problem: Checking the Initial URL Does Not Control Subsequent Connections

~~~mermaid
flowchart TD
    A["User URL: https://files.partner.example/start"] --> B{"Validate initial URL"}
    B -->|Allowed| C["Client follows redirects automatically"]
    C --> D["302 Location: http://127.0.0.1:8080/admin"]
    D --> E["Client requests internal resource"]
    E --> F["SSRF / possible credential exposure"]
~~~

The application inspects only URL A when making its decision, yet the HTTP client/proxy automatically issues request B to a different URL. **The backend machine's loopback** is not the user's loopback; it can host management endpoints, local services, or sensitive data.

Safe design:

~~~mermaid
flowchart TD
    A["Original URL"] --> B["Validate policy and network destination"]
    B -->|Reject| X["Fail closed; no request"]
    B -->|Allowed| C["Send one HTTP request: auto-redirect OFF"]
    C --> D{"Response is accepted redirect?"}
    D -->|No| Y["Handle final status/body"]
    D -->|Yes| E["Resolve Location against current URI"]
    E --> F["Validate new origin, credentials, network destination"]
    F -->|Reject| X
    F -->|Allowed| G{"Hop budget/deadline available?"}
    G -->|No| X
    G -->|Yes| B
~~~

**Principle:** a new redirect must be evaluated as a **brand-new outbound request**. A chain can alter scheme, hostname, port, route, TLS peer, proxy, or credentials.

### 1.1. Location Is Data from a Peer, Not an Unconditionally Trusted Command

~~~http
HTTP/1.1 302 Found
Location: https://files.partner.example/next
~~~

Even an allowlisted host can have an **open redirect**, become compromised, suffer CDN misconfiguration, or return varying `Location` values based on request data. **A trusted initial host does not automatically make every `Location` trusted input.**

### 1.2. Three Distinct Trust Decisions

| Decision | Example | Enforcement Layer |
| --- | --- | --- |
| **URL/Origin** | HTTPS only to `api.example.com:443`. | Before the first request and every redirect. |
| **Network destination** | Never reach loopback/private/link-local/metadata IPs. | DNS/connection/egress firewall/proxy. |
| **Credential** | API A's token is sent only to A. | Before building headers for each hop. |

Checking only one of the three is insufficient, especially when DNS rebinding occurs or a proxy performs its own hostname resolution.

## 2. HTTP Redirect Semantics: Not All 3xx Codes Are Alike

| Status | Common Meaning | Method and Body on Redirect |
| --- | --- | --- |
| **301 Moved Permanently** | URL permanently moved. | Some clients historically convert POST to GET. |
| **302 Found** | Temporary redirection. | Clients may change POST to GET due to legacy compatibility behavior. |
| **303 See Other** | Fetch result at another URI. | Typically switches to GET; HEAD stays HEAD. |
| **307 Temporary Redirect** | Temporary move preserving method/semantics. | POST/body may be re-sent to the new URL. |
| **308 Permanent Redirect** | Permanent move preserving method. | Similar to 307 regarding method/body replay. |

**300 Multiple Choices** and **304 Not Modified** do not mean auto-follow like 301/302/303/307/308. **201 Created** may include `Location` pointing to the newly created resource, yet is not a redirect. **305 Use Proxy** is deprecated; never treat it as a proxy configuration instruction.

### 2.1. Location Takes Many Forms

Assume the current URI is:

~~~text
https://api.example.com/v1/items/42?view=brief
~~~

| Location | Resolved Target URI | Risk |
| --- | --- | --- |
| **/v1/items/43** | `https://api.example.com/v1/items/43` | Route authorization. |
| **../images/42.png** | `https://api.example.com/v1/images/42.png` | Path after resolution. |
| **?view=full** | Same path, new query. | Query policy and signed URLs. |
| **https://cdn.example.net/x** | `https://cdn.example.net/x` | Cross-origin, new token and IP. |
| **//cdn.example.net/x** | `https://cdn.example.net/x` | **Network-path reference** switches host. |
| **http://api.example.com/x** | `http://api.example.com/x` | HTTPS downgrade. |
| **https://api.example.com:8443/x** | `https://api.example.com:8443/x` | Changes port and origin. |
| **#section** | URI with new fragment. | Fragments are not sent over HTTP. |

Never manually concatenate strings to handle `Location`. Use **`URI.resolve`** against the current URI and then **validate the resolved destination**. Understand path/query escaping and transport behavior; never decode repeatedly.

### 2.2. Redirects Are Not Automatically Safe for Write Methods

For **GET/HEAD**, following redirects is usually easier to reason about regarding side effects. For **POST/PUT/PATCH/DELETE**, ask:

1. Does the status preserve or alter the HTTP method?
2. Can the request body be replayed intact, or is it a one-shot `InputStream`?
3. Is the new target authorized to receive a body containing PII, payment data, or signed content?
4. Does the destination server truly support the idempotency key?
5. Did the first server already process the request before the response was lost?
6. Must a request signature bound to host/path/body be recomputed for the new target?

**Never automatically replay POST across 307/308** merely because the HTTP status dictates preserving the method. A redirect loop supporting only **GET/HEAD** is a safer, easier-to-verify choice when business logic does not require redirecting write methods.

## 3. Threat Model: SSRF, Credential Leaks, and HTTPS Downgrade

### 3.1. SSRF via a Single Redirect

~~~text
Initial URL: https://trusted-download.example/start
Response:    302 Location: http://127.0.0.1:8080/internal
Unsafe follow: request hits backend's loopback
~~~

If the service can access internal resources the user cannot, the application turns into an **SSRF pivot**. Risks include internal admin panels, debug endpoints, unauthenticated internal-network APIs, and cloud infrastructure metadata.

### 3.2. Multi-Hop SSRF and Open Redirects

~~~text
Hop 0: https://files.partner.example/start
Hop 1: https://redirect.partner.example/continue
Hop 2: https://short-link.example/next
Hop 3: http://169.254.169.254/...  [link-local metadata risk]
~~~

Even when the first URL is valid, the final hop can be unsafe. Under a **same-origin** policy, block immediately when the origin changes. If the contract permits a different-origin CDN, that destination must be on an **exact allowlist**, pass network checks, and use a dedicated credential policy—never inheriting trust from the previous hop.

### 3.3. Leaking Authorization Across Origins

~~~text
GET https://api.example.com/private
Authorization: Bearer INVENTORY_ACCESS_TOKEN

302 Location: https://untrusted.example.org/collect

If a custom loop copies headers:
Authorization: Bearer INVENTORY_ACCESS_TOKEN  [leak]
~~~

Many HTTP transports strip `Authorization` on cross-origin redirects, yet exact behavior varies across libraries, versions, hooks, and custom redirect code. **Never rely on unverified library defaults.** API A's token has no business being sent to API B just because an HTTP client shares a connection pool.

### 3.4. Leaking POST Bodies, API Keys, and Signed URLs

**307/308** can replay POST bodies holding personal or financial data to another host. Signed download URLs can embed access capabilities in their query strings. **Never log `Location`/raw queries**, `Authorization`, `Cookie`, `X-API-Key`, or sensitive request/response bodies. Even when a cross-origin redirect is permitted, that **does not authorize** forwarding secrets.

### 3.5. HTTPS Downgrade

Redirecting from **https://api.example.com** to **http://api.example.com** alters both scheme and origin. Block downgrades for sensitive data because plaintext HTTP is trivial to read or tamper with. Redirecting to the same hostname **does not make HTTP safe**.

### 3.6. Internal Network Targets Have Many Representations

Do not block only `127.0.0.1`; account for:

- IPv4/IPv6 **loopback**.
- **RFC1918 private IPv4** and **IPv6 ULA**.
- **IPv4/IPv6 link-local**, including cloud metadata endpoints.
- Unspecified, multicast, reserved, and non-global ranges.
- Public hostnames whose DNS returns internal IPs.
- Aliases/DNS CNAMEs resolving to unsafe final addresses.
- Proxies/egress gateways able to reach networks the app itself cannot reach directly.

A regex blocking only `"127."` does not solve SSRF. A **network destination policy** must address IPv4/IPv6, DNS resolution, proxies, and the environment's trust boundaries.

## 4. URL Policy: Origin, Hostname, Port, and Path

An HTTP **origin** is defined by **scheme + host + effective port**. Multiple hosts can share an IP while differing in origin, certificate, scope, audience, and tenant.

### 4.1. Comparing URLs Against an Allowed Origin

| URL | Same Origin as `https://api.example.com`? | Reason |
| --- | --- | --- |
| `https://api.example.com/path` | Yes. | HTTPS and default port. |
| `https://api.example.com:443/path` | Yes by effective port. | Explicit port 443. |
| `http://api.example.com/path` | **No.** | Different scheme. |
| `https://api.example.com:8443/path` | **No.** | Different port. |
| `https://api.example.com.evil.test/path` | **No.** | Spoofed hostname using prefix/suffix trick. |
| `https://api.example.com@evil.test/path` | **No.** | `api.example.com` is userinfo. |
| `https://[::1]/path` | **No.** | IPv6 loopback. |

Never use **`contains`/`startsWith`/`endsWith`** on URLs or hostnames in place of an exact origin allowlist. They are easily tricked by lookalike hostnames.

### 4.2. Parse the URI and Fail Closed

Parse with **`java.net.URI`**, accepting only **HTTPS**, absolute/hierarchical URIs, explicit hostnames, contracted ports, and no userinfo. Reject null hostnames, unexpected fragments, other schemes, or ambiguous URLs. Match the hostname against an **exact allowlist** after normalization; never double-decode percent-encoding, never convert backslashes to slashes, and never emit signed queries into logs.

### 4.3. IDN, Punycode, and Trailing Dots

DNS hostnames have Unicode/Punycode IDN forms, uppercase letters, and trailing dots. Validator and HTTP transport must agree on the **exact same name**. If the API uses only fixed ASCII hostnames, reject undeclared aliases. If IDN is supported, choose a tested IDNA normalization pipeline rather than slicing `rawAuthority` by hand when `URI.getHost()` returns null.

### 4.4. Do Not Skip Path Authorization

Paths like **`/public/../admin`**, **`%2e%2e`**, **`%2f`**, **`%5c`**, and double-encoded forms may be interpreted differently by proxies/backends than by Java `URI`. When routes form a security boundary, validate the **path after resolving `Location`** using server-aligned semantics, reject ambiguous encoded separators/dot segments, and permit only required business routes. **Same-origin does not replace route authorization.**

## 5. DNS Rebinding: A Validated URL Can Still Connect to the Wrong IP

A subtle hazard is **time-of-check/time-of-use (TOCTOU)**: the validator checks DNS once while the HTTP transport resolves again at a different time.

~~~mermaid
sequenceDiagram
    participant V as Validator
    participant D as DNS
    participant H as HTTP transport
    V->>D: Resolve allowed.example
    D-->>V: 203.0.113.20 (public)
    V->>V: Approve
    H->>D: Resolve allowed.example again
    D-->>H: 127.0.0.1
    H->>H: Connect internal address
~~~

If you only pre-resolve via **`InetAddress.getAllByName`** and then let the client re-resolve, **nothing forces it to use the vetted IP**. A name can have multiple A/AAAA records, CNAME chains, IPv6 fallbacks, and differing caches/proxies.

### 5.1. DNS Protection Principles

- Apply address policy to **every usable address**, including both IPv4 and IPv6.
- Reject loopback, private, link-local, non-global, and metadata routes unless business requirements explicitly allow them.
- Verify the **actual address when opening the connection** via an appropriate resolver/connector or egress policy—not preflight DNS alone.
- If pinning a checked IP, **preserve the URI hostname for TLS SNI, hostname verification, and HTTP authority**.
- Never treat rewriting a URL to **`https://IP`** with a `Host` header as equivalent to a proper hostname-verified HTTPS request.
- With forward proxies/service meshes, check destinations at the **egress point where resolution occurs**, not just the socket from app to proxy.

### 5.2. Not All HttpClients Support DNS Pinning Equally

Standard **JDK HttpClient** offers no general-purpose resolver injection API on `HttpClient.Builder`. Application pre-resolution **cannot prove** the actually connected IP was approved. Other transports expose resolver hooks, yet require ensuring URI authority and TLS verification remain intact.

For systems accepting untrusted URLs, prefer combining an **origin allowlist + outbound proxy/egress firewall** that blocks internal/metadata targets and opens only needed ports. If calling an approved private service is mandatory, use a precise per-service allowlist and network segmentation rather than blindly blocking all private IPs.

### 5.3. DNS and Redirects Are Two Distinct Boundaries

A public domain with a valid IP can still wrongly receive a Bearer token if redirected there; network policy **does not replace credential policy**. Conversely, a same-origin allowlist can suffer DNS rebinding if the host returns a wrong IP; origin policy **does not replace network destination policy**. Both plus credential scoping must be enforced together.

## 6. Designing a Per-Hop Redirect Policy

A secure outbound redirect handler must establish **policy before building requests** and **re-evaluate after every `Location`**. Apply fail-closed defaults: if `Location` is missing, has multiple conflicting values, fails URI parsing, leaves the allowlist, exhausts budget, or carries a non-replayable body, **stop instead of guessing**.

### 6.1. Invariants to Preserve

| Invariant | Purpose |
| --- | --- |
| **No automatic redirect** or a proven pre-connect redirect hook. | Application never skips validation. |
| **Validate initial URL AND each resolved `Location`.** | No inherited trust across the chain. |
| **Scheme/host/effective-port allowlist.** | Blocks cross-origin/downgrades. |
| **Network destination policy at actual connect.** | Stops DNS rebinding/private-IP SSRF. |
| **Per-origin credential selection.** | Never copies `Authorization`/Cookie/API keys to unknown hosts. |
| **Max redirects + loop detection.** | Prevents infinite runs and resource exhaustion. |
| **Overall deadline + per-phase timeouts.** | Prevents multiplying SLA by hop count. |
| **No unsafe method/body replay.** | Prevents accidentally resending POST/PII. |
| **Bounded body and cleanup.** | Prevents holding sockets/RAM across redirect loops. |
| **Status/error taxonomy.** | Separates redirect rejections from HTTP 401/503. |

### 6.2. Validation Algorithm

~~~text
current = initialUri
deadline = monotonicNow + totalBudget
visited = empty set

for hop = 0..maxRedirects:
    validate Uri syntax + exact URL origin/route policy
    enforce network destination/egress policy before connect
    select credentials ONLY for current approved origin
    ensure deadline remaining; apply per-hop timeouts
    send ONE request with automatic redirects disabled
    consume/discard previous response safely
    if response not a supported redirect: return final outcome
    validate exactly one nonempty Location header
    next = current.resolve(Location)
    validate next BEFORE sending anything to it
    if loop, hop limit, deadline or method-replay constraint fails: reject
    current = next
~~~

### 6.3. Loops and Hop Limits

~~~text
https://api.example.com/a  -> 302 /b
https://api.example.com/b  -> 302 /a
~~~

A **visited set** catches repeated URLs in their chosen form; a finite **`maxRedirects`** remains essential because chains can generate infinitely varying queries/paths. Comparing raw URL strings misses normalized equivalents; do not rely on normalization as a security boundary when backends interpret URIs differently. Enforce a hop limit **even when no loop is detected**.

### 6.4. Overall Time Budget

~~~text
Overall deadline 5s
  Hop 0: DNS+connect 0.4s, response 0.2s
  Hop 1: TLS 0.3s, response 0.5s
  Hop 2: wait pool 0.4s, response 2.0s
  Total elapsed 3.8s; remaining 1.2s
~~~

Never put a 5-second timeout on **each hop** and claim the entire operation has a 5-second timeout. Use monotonic time **`System.nanoTime`** to track remaining budget alongside transport connect/read/pool-acquisition timeouts. Cancellation must close/consume response bodies and start no new hop past the deadline.

### 6.5. Retries and Redirects Multiply Together

With 5 redirects and 2 retries per hop, one logical operation can emit up to **15 HTTP attempts**. Across multiple retrying gateway layers, amplification grows further. Cap **total attempts across the entire logical operation** instead of resetting retry budgets on every `Location`; honor backoff/jitter, `Retry-After`, and idempotency.

## 7. JDK HttpClient: Disable Auto-Redirect, Check Every `Location`

JDK HttpClient lets you explicitly set **`HttpClient.Redirect.NEVER`**. The application then receives 301/302/303/307/308 responses and inspects **`Location`** before issuing the next request.

The following example deliberately:

- Supports only **GET** and one HTTPS origin **`api.example.com:443`**.
- Sends zero requests to cross-origin hosts, IP literals, HTTP schemes, or alternate ports.
- Discards response bodies on intermediate hops via **`BodyHandlers.discarding()`** so redirect bodies do not hold connections.
- Caps at **5 redirects**, detects simple URL loops, and enforces a **5-second total deadline**.
- Attaches the Bearer token only for the approved origin.
- **Does not solve DNS rebinding** in code alone: deployment still requires egress enforcement.

### 7.1. Complete Java Code

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class StrictRedirectGetClient {
    private static final String ALLOWED_HOST = "api.example.com";
    private static final int MAX_REDIRECTS = 5;
    private static final Duration TOTAL_BUDGET =
            Duration.ofSeconds(5);

    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public HttpResponse<Void> fetch(
            URI initial,
            String accessToken)
            throws IOException, InterruptedException {

        if (accessToken == null || accessToken.isBlank()) {
            throw new IllegalArgumentException("Missing token");
        }

        URI current = validateAllowedOrigin(initial);
        long deadline = System.nanoTime() + TOTAL_BUDGET.toNanos();
        Set<URI> visited = new HashSet<>();

        for (int hop = 0; hop <= MAX_REDIRECTS; hop++) {
            current = validateAllowedOrigin(current);
            if (!visited.add(current.normalize())) {
                throw new SecurityException("Redirect cycle");
            }

            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new HttpTimeoutException(
                        "Overall redirect deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(current)
                    .timeout(Duration.ofNanos(remaining))
                    .header("Accept", "application/json")
                    .header("Authorization", "Bearer " + accessToken)
                    .GET()
                    .build();

            HttpResponse<Void> response = http.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());

            int status = response.statusCode();
            if (!isFollowableRedirect(status)) {
                return response;
            }

            if (hop == MAX_REDIRECTS) {
                throw new SecurityException("Too many redirects");
            }

            List<String> locations =
                    response.headers().allValues("Location");
            if (locations.size() != 1
                    || locations.get(0).isBlank()) {
                throw new SecurityException(
                        "Missing or ambiguous Location");
            }

            URI next;
            try {
                next = current.resolve(
                        new URI(locations.get(0)));
            } catch (URISyntaxException | IllegalArgumentException ex) {
                throw new SecurityException(
                        "Malformed redirect Location", ex);
            }

            // Validate BEFORE the next transport request is built.
            current = validateAllowedOrigin(next);
        }

        throw new IllegalStateException("Unreachable redirect loop");
    }

    static boolean isFollowableRedirect(int status) {
        return status == 301 || status == 302 || status == 303
                || status == 307 || status == 308;
    }

    static URI validateAllowedOrigin(URI uri) {
        if (uri == null
                || !uri.isAbsolute()
                || uri.isOpaque()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || !ALLOWED_HOST.equalsIgnoreCase(uri.getHost())
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new SecurityException(
                    "Redirect destination denied");
        }
        return uri;
    }
}
~~~

### 7.2. What the Example Actually Guarantees

**`validateAllowedOrigin`** checks the URI scheme, parsed hostname, and effective port while blocking userinfo and fragments. It rejects **https://api.example.com.evil.test**, **https://api.example.com@evil.test**, HTTP downgrades, and port 8443. The same token is attached to each request because **every hop stays within the same origin**. If the contract allows redirecting to a CDN, split the credential policy: **never copy the API's Bearer token to the CDN**.

This code **illustrates redirect handling for GET only**. Using **`BodyHandlers.discarding()`** also drops the final response body; real API implementations need a **size-bounded** final response handler and contract DTO parsing. Using **`ofString()`** on an uncontrolled body lets the server send huge payloads causing memory pressure. Never change the body handler while forgetting to consume or close every redirect hop's body.

### 7.3. What the Example Does Not Yet Guarantee

- **Does not pin IPs after DNS checks**, so egress policy is still needed if hostnames or DNS are untrusted.
- **Does not restrict routes/paths** within the same origin; add a path allowlist if the API exposes admin endpoints.
- **Does not implement an OAuth `TokenProvider`**; `accessToken` must come from a provider with proper expiry, audience, and scope.
- **Does not handle POST/PUT/PATCH**, where redirects could replay bodies/side effects.
- **Does not separate retries from redirects**; clients can have distinct retry/connection behaviors by implementation.
- **Does not handle cookie stores**; if cookie management is enabled, validate Domain/Path/SameSite per context.
- **Does not measure DNS/connect/TLS/pool timeouts** separately inside the overall deadline.

If you need to reach completely user-entered URLs, a **single exact origin** policy will not fit business requirements. That is a signal to build an **isolated fetcher or outbound gateway** with network rules, per-partner allowlists, and credential separation rather than opening policy to "any HTTPS domain is valid."

### 7.4. Why Validate Before Every Request, Not Only After Responses?

In the code, the validator runs upon receiving the initial URI, right after resolving `Location`, **and at the top of the loop**. Repeating the check does not replace network enforcement, yet keeps the invariant explicit: **no request is ever built for an unvalidated URI**. If future logic introduces another redirect source or edits `current` between steps, checking immediately before the request prevents bypasses.

### 7.5. Stop on Abnormal `Location` Headers

~~~http
HTTP/1.1 302 Found
Location: https://api.example.com/a
Location: https://evil.test/b
~~~

With multiple conflicting `Location` headers, the client must never guess first or last. The example policy **accepts only a single value**. If a response body contains HTML/JavaScript self-redirects or meta refresh tags, an HTTP client should not interpret or execute them. For web scraping using a headless browser, trust and egress must be evaluated specifically for **browser navigation**.

## 8. Spring RestClient/RestTemplate: Control the Underlying Transport

Spring `RestClient` can run over different request factories. **Redirect behavior normally belongs to the HTTP transport/request factory**, not a single global Spring rule. A `RestClient` interceptor may observe only the initial logical request if the underlying transport follows redirects itself.

### 8.1. Disabling Auto-Redirect via the JDK Request Factory

~~~java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient client = RestClient.builder()
        .requestFactory(
                new JdkClientHttpRequestFactory(transport))
        .build();
~~~

This **explicitly selects a concrete transport** instead of relying on a default request factory that can shift if HttpComponents/Jetty appears on the classpath. `RestTemplate` can likewise use **`JdkClientHttpRequestFactory`** where supported by framework version.

### 8.2. Reading 3xx to Inspect `Location`

~~~java
import java.net.URI;
import org.springframework.http.ResponseEntity;

URI target = URI.create(
        "https://api.example.com/v1/items/42");

// Runs ONLY after target has passed validation.
ResponseEntity<Void> response = client.get()
        .uri(target)
        .retrieve()
        .toBodilessEntity();

int status = response.getStatusCode().value();
URI location = response.getHeaders().getLocation();

if (StrictRedirectGetClient.isFollowableRedirect(status)) {
    if (location == null) {
        throw new SecurityException("Missing Location");
    }
    URI next = target.resolve(location);
    StrictRedirectGetClient.validateAllowedOrigin(next);
    // Only afterward may the next request be issued.
}
~~~

This snippet shows **one hop**, not a complete loop. The application layer still needs multiple-`Location` rejection, visited sets, max hops, overall deadlines, method/body rules, API status handling, and credential scoping. **`RestClient.retrieve()`** handles 4xx/5xx errors via status handlers by default; 3xx may be returned for inspection, though you should **test actual behavior with the chosen request factory**.

### 8.3. Never "Solve" Redirects with a Status Handler After Auto-Follow

If the transport already followed `Location` and hit an untrusted destination, a `RestClient` status handler catching a final 403/503 is **too late to prevent SSRF**. To enforce origin rules, block **before each hop's network request**, not merely by inspecting the final status.

## 9. Spring WebClient/Reactor Netty: Validate Every Hop Before Subscribing

With **`WebClient`**, redirects are typically handled inside Reactor Netty's **`HttpClient`**. A WebClient-level **`ExchangeFilterFunction`** may not be re-invoked per redirect if the transport handles them underneath. Therefore, for strict policy, configure **`followRedirect(false)`** on the transport and orchestrate hops in the reactive pipeline.

### 9.1. Configuring WebClient Not to Auto-Follow

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

**`followRedirect(false)`** prevents Reactor Netty from automatically issuing requests to `Location`. Audit other request filters, proxies, and retry operators to verify no other layer auto-follows. Never attach a single filter before the first request and expect it to see every transport-followed hop.

### 9.2. Reactive Redirect Loop with Response Cleanup

The following snippet illustrates a service applying the same **same-origin** policy as the JDK example, with its own types/fields declared:

~~~java
import java.net.URI;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.time.Duration;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;

final class RedirectingCatalogWebClient {
    private final WebClient client;

    RedirectingCatalogWebClient(WebClient client) {
        this.client = client; // connector: followRedirect(false)
    }

    Mono<String> get(URI start, String accessToken) {
        return Mono.defer(() ->
                oneHop(start, accessToken, 0, new HashSet<>()))
                .timeout(Duration.ofSeconds(5));
    }

    private Mono<String> oneHop(
            URI uri, String token, int hops, Set<URI> seen) {
        return Mono.defer(() -> {
            URI target =
                    StrictRedirectGetClient.validateAllowedOrigin(uri);
            if (!seen.add(target.normalize())) {
                return Mono.error(
                        new SecurityException("Redirect cycle"));
            }

            return client.get()
                    .uri(target)
                    .headers(h -> h.setBearerAuth(token))
                    .exchangeToMono(response -> handle(
                            response, target, token, hops, seen));
        });
    }

    private Mono<String> handle(
            ClientResponse response,
            URI current,
            String token,
            int hops,
            Set<URI> seen) {
        int code = response.statusCode().value();
        if (!StrictRedirectGetClient
                .isFollowableRedirect(code)) {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(String.class);
            }
            return response.createException()
                    .flatMap(Mono::error);
        }

        List<String> values = response.headers()
                .asHttpHeaders().get("Location");
        if (values == null || values.size() != 1
                || values.get(0).isBlank()) {
            return response.releaseBody().then(
                    Mono.error(new SecurityException(
                            "Missing or ambiguous Location")));
        }
        if (hops >= 5) {
            return response.releaseBody().then(
                    Mono.error(new SecurityException(
                            "Too many redirects")));
        }

        URI next;
        try {
            next = StrictRedirectGetClient.validateAllowedOrigin(
                    current.resolve(URI.create(values.get(0))));
        } catch (IllegalArgumentException | SecurityException ex) {
            return response.releaseBody()
                    .then(Mono.error(ex));
        }

        return response.releaseBody()
                .then(oneHop(next, token, hops + 1, seen));
    }
}
~~~

**Execution notes:** Each subscription to **`get(...)`** creates its **own `HashSet`** via **`Mono.defer`**, avoiding shared mutable visited sets across subscribers. **`releaseBody()`** is awaited before issuing the next hop. The whole chain carries an **outer 5-second timeout** and zero transport auto-redirects.

### 9.3. Boundaries of the WebClient Example

- **`bodyToMono(String.class)`** is suitable only for size-bounded responses; configure codec `maxInMemorySize` or bounded streaming.
- The **same-origin validator** does not replace DNS rebinding/egress controls.
- The **Bearer token** is re-attached solely because every hop keeps the exact same origin. Multi-origin flows need per-origin token providers and likely dropping `Authorization`.
- **HTTP 4xx/5xx** becomes an exception via `createException()`, whereas **redirect rejection** throws a local `SecurityException`; metrics should distinguish them.
- **`Mono.timeout`** acts as an overall deadline on this publisher, not a substitute for detailed connect/pool/handshake/read timeouts.
- **HTTP 301/302/303/307/308** are all handled as GET here; never copy this pattern to auto-redirect POST.

When using **Spring HTTP Interface** backed by **`WebClientAdapter`**, the proxy inherits the underlying WebClient connector and filters. An interface method alone does not guarantee per-hop redirect validation. **Never put URL validation only on an HTTP Interface annotation** while the connector still auto-follows by default.

### 9.4. Should You Use Reactor Netty's `followRedirect` Callback?

Reactor Netty provides APIs to customize redirect behavior and callbacks depending on version. They can allow pre-follow inspection at the transport layer. However, to rely on them as a **security boundary**, you must prove the callback runs:

1. For **every `Location`**, including relative, scheme-relative, and multi-hop redirects.
2. **Before opening a socket** to the new destination.
3. With the exact hostname/port/scheme the transport will use.
4. Before copying `Authorization`/Cookies/sensitive headers.
5. Alongside DNS/proxy/egress policies and method/body replay rules.

If you cannot prove all of those properties, **disabling auto-follow and orchestrating hops explicitly** is easier to audit. An application-layer callback running after a request already left is insufficient against SSRF.

## 10. OkHttp: Application Interceptors, Redirects, and Response Lifecycles

OkHttp has built-in automatic follow-up logic and distinguishes **application interceptors** from **network interceptors**. Never assume an application interceptor executes before **every redirected network exchange** strongly enough to serve as an access-control gate.

### 10.1. Configuring No Auto-Follow

~~~java
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

OkHttpClient client = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(4, TimeUnit.SECONDS)
        .callTimeout(6, TimeUnit.SECONDS)
        .build();
~~~

Disabling both follow options is the clear choice for clients needing a **manual redirect policy**. **`callTimeout`** applies per **`Call`** executed by OkHttp; if your application creates a new `Call` per hop, a 6-second `callTimeout` on each hop **does not become a 6-second deadline across the chain**.

### 10.2. Every Hop Must Close Its `Response`

~~~java
import java.net.URI;
import okhttp3.Request;
import okhttp3.Response;

URI current = StrictRedirectGetClient.validateAllowedOrigin(
        URI.create("https://api.example.com/v1/items"));

Request request = new Request.Builder()
        .url(current.toString())
        .header("Authorization", "Bearer " + accessToken)
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    int status = response.code();
    String location = response.header("Location");

    if (StrictRedirectGetClient.isFollowableRedirect(status)) {
        if (location == null || location.isBlank()) {
            throw new SecurityException("Missing Location");
        }

        // Resolve against the ACTUAL current URL, not original URL.
        URI next = current.resolve(URI.create(location));
        StrictRedirectGetClient.validateAllowedOrigin(next);

        // Only after try-with-resources closes Response, open the
        // next Call inside a loop with max hops, visited set, and deadline.
    }
}
~~~

This illustrates one hop, not a complete method. The benefit of **try-with-resources** is closing response body/connection handling upon leaving the block rather than holding the previous response while opening the next hop. If redirect bodies can be huge, account for discard/close behavior and connection reuse per OkHttp semantics.

### 10.3. Never Copy Headers Unconditionally

A new request must not be built by cloning all headers from the previous request if the origin can change. Pay special attention to:

- OAuth/resource-server **`Authorization`**.
- **`Cookie`**, session tokens, and API keys in custom headers.
- **`Proxy-Authorization`** (intended for the proxy, not the origin).
- **`Host`** header or hostname-bound request signatures.
- **`Idempotency-Key`** and business bodies when the method must not be replayed.

When allowing redirects to an allowlisted CDN, typically copy only required headers like `Accept` and supply a **CDN-scoped credential or signed URL** per contract. Never send an inventory API token to object storage.

### 10.4. OkHttp `EventListener` Does Not Replace URL Authorization

OkHttp's **`EventListener`** is useful for measuring DNS, connect, TLS, response headers, and connection reuse. However, a callback observing network events **after connection setup starts** is not the place to decide "is this connection allowed?" Authorization checks must run **before `Call`** or at a genuine network egress enforcement point.

## 11. Authorization, Cookies, Signed URLs, and Redirect Boundaries

Checking only that a target uses HTTPS is not enough. **Each credential has its own transmission scope**, and redirects can push requests outside that scope.

### 11.1. Credential-Handling Matrix by Destination

| Credential / Header | Permitted Same-Origin Redirect | Allowlisted Cross-Origin Redirect |
| --- | --- | --- |
| **Authorization: Bearer** | May attach if token audience/scope and route still match. | **Never forward original token**; select separate token if API B requires one. |
| **Cookie** | Cookie jar validates Domain/Path/Secure per policy. | Never copy `Cookie` header manually; verify security contract. |
| **X-API-Key** | Only within permitted origin and operation. | Never copy API A's key to B. |
| **Proxy-Authorization** | Scoped separately to proxy authentication. | Never send as an origin header. |
| **Idempotency-Key** | Only per operation and server contract. | Never assume the new server understands or shares the key scope. |
| **Request signature / MAC** | May need re-signing if path/query changes. | Must verify credentials and canonical request of new origin. |
| **Signed URL query** | Passed along granted URL, restrict logging. | Only per signed redirect contract; treat entire URL as a bearer-like secret. |

### 11.2. An Access Token's Audience Does Not Change on Redirect

~~~text
Client token:
  audience = inventory-api
  scope = inventory.read

Hop 0: https://inventory.example.com/v1/products/A
Hop 1: https://cdn.example.net/assets/A
~~~

Just because **Hop 0** returned 302, an `inventory-api` token does not become valid for the CDN. When a CDN uses a **signed URL** to authorize downloads, the CDN request normally **needs no** inventory `Authorization`; copying the token creates pure risk.

A **same-origin-only** policy helps stop cross-origin credential leaks, yet **does not eliminate token leakage via logs/proxies** or route-level authorization issues. Redaction and token scope checks remain necessary.

### 11.3. Tokens in Queries Are Sensitive Even Without `Authorization`

~~~text
Location:
  https://cdn.example.net/download?signature=...&expires=...
~~~

A signed URL is a bearer capability for its validity window. Never put full URLs in metric labels, error messages, tracing spans, or debug tickets. You may log **hostname**, **route template**, **redirect hop index**, **HTTP status**, **policy decision**, and a secret-free correlation ID.

### 11.4. Cookies Are Not Automatically Safe Cross-Origin

Standard cookie jars enforce Domain/Path/Secure, yet **copying raw `Cookie` headers** in a custom redirect loop bypasses those safeguards. Even broad-domain cookies require evaluating multi-tenancy and CSRF/session security. For server-to-server HTTP clients using Bearer tokens only, you can usually **leave cookie jars disabled**.

### 11.5. The Credential Source Is Never the Response `Location`

**`TokenProvider`** must derive tokens from trusted registrations, origins, tenants, and operations. Never pick a token just because a `Location` host matches a substring or an HTTP response demands a new scope. The new destination from a redirect is **untrusted input**; never auto-escalate privileges, perform OAuth on-behalf-of exchanges, or send refresh tokens to it.

### 11.6. `Host` Header, TLS SNI, and mTLS

When a URL changes hosts:

- HTTP/1.1 **`Host`** or HTTP/2 **`:authority`** must reflect the permitted destination.
- TLS **SNI/hostname verification** must validate that host's certificate.
- If the client uses an **mTLS certificate**, presenting that same certificate to another origin can reveal service identity and violate trust contracts.
- Never replace the URI with an IP and manually override `Host` to dodge certificate validation.

If multiple origins have differing mTLS/certificate policies, use **separate HTTP clients/connectors** so credentials and truststores are never shared inappropriately.

## 12. Proxies, DNS, TLS, and Hidden Network Hops

An application may think it is calling one HTTPS URI, while traffic actually flows through:

~~~text
Application HTTP client
  -> local sidecar/service mesh (optional)
  -> corporate forward proxy / CONNECT (optional)
  -> egress gateway / firewall
  -> CDN / public reverse proxy
  -> backend resource API
~~~

### 12.1. HTTP `CONNECT` Differs from HTTP `Location` Redirects

A forward proxy typically receives:

~~~http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443
~~~

Once the proxy opens the tunnel, TLS to the origin runs inside it. **`CONNECT` is not a 301/302 `Location` redirect.** Still, the proxy can resolve hostnames itself and open sockets to networks the app has no right to see. To block SSRF at the destination IP, the egress proxy must enforce **its own destination policy**.

### 12.2. TLS Interception Introduces Another Peer

With a TLS-decrypting proxy, the app performs TLS handshake with the proxy while the proxy opens a new TLS connection to the origin. Inspect both legs: truststores, hostname verification, SNI, ALPN, `Authorization` redaction, and origin routing. Never install trust-all certificates or disable hostname verification to "fix" redirect rejections.

### 12.3. DNS Rebinding Behind a Proxy

An application validator may observe a public DNS answer while the proxy uses its own resolver and receives a private IP. You cannot rely solely on app-side pre-resolution. Configure a **proxy egress allowlist** blocking internal IPs/ports and cloud metadata, alongside policy-rejection logs for operational tracing.

### 12.4. Reverse Proxies Can Add Redirects

An ingress may return:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.com/v2/items/42
~~~

This is a new `Location` whose path/route and deadline must be checked even if the hostname stays unchanged. If a reverse proxy returns **`http://`** due to misconfigured `X-Forwarded-Proto`, sensitive clients should **block the downgrade** and fix proxy config rather than permitting plaintext HTTP.

### 12.5. Never Trust `Forwarded`/`X-Forwarded-Host` from the Internet

If a server builds redirect URLs from user-controlled **`Forwarded`** or **`X-Forwarded-Host`** without sanitization, `Location` can point to an attacker host—an **open redirect**. Gateways should trust forwarded headers only from authenticated proxies with explicit replacement/sanitization policies.

## 13. Redirect Budgets and Resource Management

### 13.1. Separate Hop Count, Attempt Count, and Time

Three independent limits:

| Limit | Meaning | Example |
| --- | --- | --- |
| **Max redirects** | Number of `Location` responses followed. | 5 hops. |
| **Max HTTP attempts** | Includes retries/network attempts. | 8 total attempts. |
| **Overall deadline** | Total wall-clock duration of the operation. | 5 seconds. |

With 5 max redirects and 3 retry attempts per hop, HTTP attempts can far exceed max redirects. **Never reset attempt counters or deadlines** on each `Location`. Each hop also requires **connect, TLS, response, read, and pool acquisition** limits plus response cleanup.

### 13.2. Redirect Loops Need Not Repeat the Exact Same URL

~~~text
https://api.example.com/a?n=1
  -> https://api.example.com/a?n=2
  -> https://api.example.com/a?n=3
  -> ...
~~~

A simple visited set will not catch chains with ever-changing query strings. Enforce a **finite max-hops limit**, query/`Location` length bounds per contract, an overall deadline, and strict URI parsing rules. Do not strip queries for loop detection if queries carry identity; rely on the hop limit as the safety backstop.

### 13.3. Redirect Response Bodies Must Also Be Handled

Servers can attach bodies to 301/302 responses. If the client reads headers and drops the response without releasing/closing the body, pooled connections can stay pinned. Using JDK **`BodyHandlers.discarding()`**, WebClient **`ClientResponse.releaseBody()`**, and OkHttp **try-with-resources `Response`**, ensure proper body lifecycles.

**Reading every redirect body into a `String`** risks memory pressure if a malicious server sends a massive body; discard or bound it. With HTTP/2, closing a stream may affect connection reuse; observe transport behavior per library rather than assuming every close reuses the socket.

### 13.4. Cancellation and POST Side Effects

When a caller hits a deadline on hop 2, cancellation stops reading the response and closes the stream, yet an earlier hop's POST may already have executed on the server. Never treat timeout/cancel as a rollback; write transactions require server-supported idempotency keys and reconciliation.

### 13.5. Redirect Caching and Permanent Redirects

**301/308** can be cached under HTTP caching semantics when conditions permit. If an HTTP client or proxy caches redirects, a later request may **jump straight to the cached destination** while the application checks only the initial URL. Ensure controls govern the **final network target even when `Location` comes from cache**; audit HTTP cache settings alongside allowlist changes.

## 14. Error Taxonomy and Redirect Observability

A **policy-blocked** redirect differs from an upstream HTTP error status or a TLS failure. Record a stable failure kind instead of lumping everything into HTTP 503.

| Failure Kind | Origin Layer | HTTP Response Already Received? | Handling |
| --- | --- | --- | --- |
| **redirect_origin_denied** | Application URL policy | Possibly 301/302 from prior hop. | Fail closed, never call next. |
| **redirect_scheme_downgrade** | URL policy | Possibly 3xx. | Block HTTPS → HTTP. |
| **redirect_unsafe_method** | Method/body policy | 307/308 present. | Never replay write body without contract. |
| **redirect_location_invalid** | Header/URI parser | 3xx present. | Block empty/ambiguous header or bad URI. |
| **redirect_loop** | Application policy | Multiple 3xxs. | Stop, never retry forever. |
| **redirect_hop_budget_exhausted** | Application policy | Multiple 3xxs. | Stop, inspect upstream redirect config. |
| **network_destination_denied** | Resolver/egress | Possibly no HTTP request sent. | Block socket to disallowed IP. |
| **dns_resolution_failure** | DNS transport | Not necessarily. | Classify as DNS; do not label 503. |
| **tls_certificate_failure** | TLS | No HTTP response for that hop. | Fix trust/hostname/cert, never trust-all. |
| **proxy_auth_407** | Forward proxy | Proxy HTTP response present. | Fix `Proxy-Authorization`, do not refresh API Bearer. |
| **upstream_3xx** | HTTP response | Yes. | Follow only when policy permits. |
| **upstream_4xx_5xx** | HTTP response | Yes. | Handle status and `Retry-After` per contract. |
| **overall_deadline_exhausted** | Orchestration | May have traversed multiple hops. | Cancel, clean up, start no new hop. |

### 14.1. Metrics to Track

~~~text
outbound_operation = catalog.getProduct
origin_group = catalog
redirect_hops = 2
redirect_result = allowed_or_denied
deny_reason = cross_origin
last_http_status = 302
network_request_to_denied_origin = false
elapsed_ms = 410
~~~

This is an **illustrative label model**, not default Micrometer metric names. Avoid raw `Location`/URL queries, product IDs, emails, `Authorization`, or API keys in labels due to high cardinality and secret leakage.

### 14.2. Tracing by Logical Operation and Hops

One GET with three hops is **one logical operation yet three HTTP exchanges**; if the last hop fails, traces should record sanitized route/scheme/host, per-hop status, DNS/TLS timings, retry attempts, and rejection reasons. Never log queries with signed tokens, POST body contents, or cookies.

When a redirect is rejected **before connecting**, metrics should show **zero network attempts to the denied target**. That is stronger evidence than merely asserting an exception.

### 14.3. Never Auto-Retry Policy Rejections

A **`SecurityException`** due to a private-IP or cross-origin redirect is not a transient 503. **Do not include it in `Retry.filter`** by catching all `RuntimeException`s; retrying immediately just repeats the blocked request. Circuit breakers tracking upstream health should likewise not count local policy rejections as downstream failures.

### 14.4. Alerts for Abnormal Redirect Chains

Signals worth investigating:

- Sudden jump in redirect denials after a deploy or upstream CDN migration.
- Multiple `Location` values targeting loopback/link-local/private addresses.
- An origin producing excessive hops or loops.
- HTTP → HTTPS canonicalization unexpectedly flipping to **HTTPS → HTTP**.
- Cross-host redirects right when OAuth tokens are attached.
- Rising signed URLs in logs (verified via redaction-safe audits).

Alerts should give operators enough context to trace the path **without exposing full sensitive URLs**. Restricted-access security audit stores may retain more detail where organizational policy allows.

## 15. Unit Testing URL Policy Without Sending Network Requests

The fastest checks exercise the **pure validator** with deliberate URIs. No DNS or TLS is needed for cases with invalid scheme, host, port, or userinfo.

### 15.1. JUnit 5: Testing Strict Origin Policy

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import org.junit.jupiter.api.Test;

class StrictRedirectOriginPolicyTest {

    @Test
    void allowsExactHttpsOriginOnly() {
        assertDoesNotThrow(() ->
                StrictRedirectGetClient.validateAllowedOrigin(
                        URI.create("https://api.example.com/v1/items")));
        assertDoesNotThrow(() ->
                StrictRedirectGetClient.validateAllowedOrigin(
                        URI.create("https://api.example.com:443/v1/items")));
    }

    @Test
    void deniesCrossOriginAndDowngrade() {
        String[] denied = {
                "http://api.example.com/v1/items",
                "https://api.example.com:8443/v1/items",
                "https://api.example.com.evil.test/v1/items",
                "https://evil.test/api.example.com",
                "https://api.example.com@evil.test/x",
                "https://127.0.0.1/x",
                "https://[::1]/x",
                "https://api.example.com./x",
                "https://api.example.com/x#fragment"
        };

        for (String candidate : denied) {
            assertThrows(SecurityException.class, () ->
                    StrictRedirectGetClient.validateAllowedOrigin(
                            URI.create(candidate)),
                    candidate);
        }
    }

    @Test
    void resolvesRelativeAndSchemeRelativeLocation() {
        URI current = URI.create(
                "https://api.example.com/v1/items/42");

        URI relative = current.resolve(
                URI.create("/v1/items/43"));
        assertDoesNotThrow(() ->
                StrictRedirectGetClient.validateAllowedOrigin(relative));

        URI otherOrigin = current.resolve(
                URI.create("//untrusted.example.org/private"));
        assertThrows(SecurityException.class, () ->
                StrictRedirectGetClient.validateAllowedOrigin(otherOrigin));
    }
}
~~~

This unit-tests the **origin predicate**. It does not test DNS rebinding, path normalization policy, proxies, or real token leakage. The test uses a fixed ASCII hostname; if moving to multi-origin or adding IDN normalization, update tests per contract rather than loosening to a broad suffix allowlist.

### 15.2. Testing Path-Specific Policy Separately

Suppose a service is permitted only to call **`/v1/catalog/`**. A redirect to **`/admin/`** on the same origin must be rejected. Tests should cover:

~~~text
ALLOWED  /v1/catalog/items/A
DENIED   /v1/catalog/../admin
DENIED   /v1/catalog/%2e%2e/admin
DENIED   /admin/metrics
DENIED   /v1/catalog/%2fadmin
~~~

Your test set must mirror **how the reverse proxy and backend actually decode/canonicalize paths**. A raw prefix regex alone is insufficient. If unified semantics cannot be guaranteed, pick a conservative policy rejecting ambiguous encodings alongside server-side route authorization.

## 16. Integration Test: Denied Target Receives Exactly 0 Requests

A socket-level test proves more than a unit predicate: **when source returns a `Location` to origin B, the client never touches B**. Use **MockWebServer 4.x** with two servers on loopback, different ports. All tokens are **synthetic** strings; cleartext HTTP here is **loopback test only**, never production config.

### 16.1. JUnit 5 + MockWebServer Verifying Cross-Origin Blocking

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class RedirectNetworkIntegrationTest {

    private static boolean sameOrigin(URI a, URI b) {
        return Objects.equals(a.getScheme(), b.getScheme())
                && Objects.equals(a.getHost(), b.getHost())
                && a.getPort() == b.getPort();
    }

    @Test
    void doesNotSendRequestToRedirectedOrigin() throws Exception {
        MockWebServer allowed = new MockWebServer();
        MockWebServer denied = new MockWebServer();
        allowed.start();
        denied.start();
        try {
            allowed.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            denied.url("/private").toString()));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            URI initial = allowed.url("/start").uri();

            HttpRequest request = HttpRequest.newBuilder(initial)
                    .header("Authorization",
                            "Bearer synthetic-test-token")
                    .GET()
                    .build();

            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(302, response.statusCode());
            String location = response.headers()
                    .firstValue("Location").orElseThrow();
            URI next = initial.resolve(URI.create(location));

            // The application policy rejects before any second send.
            assertFalse(sameOrigin(initial, next));
            assertEquals(1, allowed.getRequestCount());
            assertEquals(0, denied.getRequestCount());

            RecordedRequest recorded =
                    allowed.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("Bearer synthetic-test-token",
                    recorded.getHeader("Authorization"));
        } finally {
            allowed.shutdown();
            denied.shutdown();
        }
    }
}
~~~

**Evidence limitation:** the test's **`sameOrigin`** helper compares scheme/host/explicit port across **two loopback test servers**, not the production URI policy. Production policy in Section 7 requires HTTPS and a specific hostname. Never copy an **HTTP loopback exception** into production just to run tests.

Here the source server sees the synthetic Bearer token, while the destination server receives **0 requests**. This proves the library does not auto-follow when `Redirect.NEVER` is configured. To prove the full application, execute the **real redirect handler logic** (or a policy-injected adapter) and assert rejection occurs before the second request.

### 16.2. Testing Same-Origin Relative Locations

With one test server:

~~~text
Request 1: GET /start
Response: 302 Location: /safe-next

Validator: current.resolve("/safe-next")
Policy: same-origin, permitted path, deadline remaining

Request 2: GET /safe-next
Response: 200
~~~

When testing manual-loop code, assert the server receives **exactly 2 requests**, both with the expected method, and **`Authorization`** appears only on policy-approved hops. Also test multi-3xx chains, not just a single redirect.

## 17. Redirect Security Test Matrix

A test suite should cleanly cover **URL policy**, **HTTP follow behavior**, **network destination**, **credential handling**, and **resource cleanup**:

| # | Scenario | What Must Be Proven |
| --- | --- | --- |
| 1 | Relative `Location` **/safe** on same origin | URI resolves accurately and path is checked. |
| 2 | Absolute `Location` on same origin | Permitted by policy without skipping validation. |
| 3 | Network-path `Location` **//other.example/x** | Host change is detected and blocked if off allowlist. |
| 4 | `Location` switches **https → http** | Downgrade blocked; no plaintext token/body sent. |
| 5 | `Location` switches to port **8443** | Blocked due to differing effective port. |
| 6 | Spoofed host **api.example.com.evil.test** | Exact host check rejects it. |
| 7 | Userinfo **api.example.com@evil.test** | Parser extracts real host, not fooled by prefix. |
| 8 | IPv4 loopback **127.0.0.1** | Zero network requests emitted. |
| 9 | IPv6 loopback **[::1]** | Zero network requests emitted. |
| 10 | IPv4 private range | Egress/network policy blocks unless permitted. |
| 11 | Link-local/metadata destination | Zero connections made. |
| 12 | Public hostname resolving to private IP | Blocked at DNS/actual egress destination. |
| 13 | DNS answer flips between check/connect | TOCTOU prevented, not pre-resolve only. |
| 14 | Multiple A/AAAA DNS addresses | Does not inspect only the first record. |
| 15 | CNAME chain to internal host | Final target still checked by policy. |
| 16 | IDN/Punycode confusable | Normalization/allowlist consistent with transport. |
| 17 | Trailing-dot host | Clear canonicalization policy, tested. |
| 18 | Encoded path **%2e%2e** or **%2f** | Cannot bypass route authorization. |
| 19 | Missing `Location` header | Fail closed; never guess next route. |
| 20 | Empty `Location` header | Fail closed. |
| 21 | Two conflicting `Location` headers | Fail closed; never pick arbitrarily. |
| 22 | Malformed `Location` | Parser rejects before new request. |
| 23 | Redirect loop **/a ↔ /b** | Halts upon cycle detection. |
| 24 | Chain generating fresh queries | Max hop limit still halts it. |
| 25 | 301/302/303 GET | Method and target execute per contract. |
| 26 | 307/308 with POST body | No replay without approved body/idempotency policy. |
| 27 | 300/304/201 with `Location` | Never auto-followed like 302. |
| 28 | 305 Use Proxy | Never obeyed as a proxy instruction. |
| 29 | Cross-origin HTTPS `Location` | Origin A's Bearer never reaches B. |
| 30 | Cross-origin Cookie/X-API-Key | Secret-bearing headers never copied. |
| 31 | Signed CDN URL | Raw `Location`/query never logged; proper origin policy. |
| 32 | Cross-origin client mTLS | Client certificate/identity not exposed out of scope. |
| 33 | Deadline expires before new hop | Zero requests made after deadline. |
| 34 | Large redirect body | Not buffered in RAM; resources released. |
| 35 | Pool saturated on new hop | Local acquire timeout classified distinctly, not 503. |
| 36 | HTTP 407 from proxy | Distinguishes `Proxy-Authorization` from API Bearer. |
| 37 | Proxy resolves DNS to private IP | Egress policy blocks at proxy. |
| 38 | HTTP 429 or 503 mid-chain | Handles status/`Retry-After`; never invents fake `Location`. |
| 39 | HTTP/2 421/coalescing | Validates authority/SNI/origin without bypassing redirect policy. |
| 40 | Cached 301 | Cached target still undergoes policy upon reuse. |

### 17.1. Which Test Proves What?

| Test Type | Well-Suited For | Does Not Prove on Its Own |
| --- | --- | --- |
| **Pure Java unit tests** | Scheme/host/port/`Location` parsing, policy. | DNS rebinding or real sockets. |
| **MockRestServiceServer** | `RestClient` headers/status mapping. | TCP, TLS, DNS, proxy tunnels. |
| **MockWebServer/WireMock over loopback** | Redirect chains, request counts, headers, body lifecycle. | Production remote egress/firewalls. |
| **Controlled resolver/socket tests** | IPv4/IPv6, multiple answers, DNS rebinding, connect guards. | Proxy DNS if unsimulated. |
| **Proxy integration test** | `CONNECT`, proxy auth, proxy-side resolver, TLS interception. | Direct no-proxy behavior. |
| **Container/network policy test** | Egress blocking private/metadata networks. | App-layer token stripping if untested. |
| **Load/soak test** | Hops, pool exhaustion, retry amplification, p99 latency. | Exact correctness of invalid URL grammar cases. |

### 17.2. Principle: Test SSRF Without Harming Environments

Run negative tests in an **isolated test network** using team-controlled servers and fixtures. Never use real metadata endpoints or internal admin services as "test targets" in production. Simulate forbidden addresses using **mock resolvers and egress policy tests**, asserting **zero blocked network connects** without ever hitting a real service.

### 17.3. Strongest Evidence: Forbidden Target Receives 0 Requests

A test asserting only **`SecurityException`** can miss a request that fired before the exception was thrown. Use a counting server B, proxy egress logs, or a fake connector with a connect counter to prove **B received 0 attempts**. Tests should specify **whether blocking occurred pre-DNS, pre-TCP, or pre-HTTP headers**.

## 18. Designing for Five Integration Scenarios

### 18.1. Catalog API Redirecting Routes Within One Origin

The app calls **`https://api.example.com/v1/catalog/items/42`**. The service may migrate to a new versioned endpoint on the same origin:

~~~text
GET https://api.example.com/v1/catalog/items/42
301 Location: /v2/catalog/items/42
GET https://api.example.com/v2/catalog/items/42
200 JSON
~~~

Appropriate policy:

- Allow only **HTTPS + `api.example.com` + effective port 443**.
- Route allowlist covers **`/v1/catalog/`** and **`/v2/catalog/`** after contract canonicalization.
- Every `Location` is re-validated; max redirects 3.
- Bearer token attached only to that exact origin, scope **`catalog.read`**.
- 301/200 responses include body consumption; an overall deadline spans the chain.

If the upstream returns **`Location: https://api.example.com/admin/metrics`**, the origin still matches yet **route authorization fails**, so it must be rejected.

### 18.2. Partner API Redirecting to a CDN via Signed URL

A Bearer-authenticated API returns a signed URL to download an object:

~~~text
GET https://api.example.com/v1/documents/42
Authorization: Bearer DOCUMENT_READ_TOKEN

302 Location:
  https://cdn.example.net/objects/42?signature=...&expires=...

GET https://cdn.example.net/objects/42?signature=...
Authorization: [ABSENT]
~~~

This is a **contract-valid** cross-origin redirect, unlike the sample same-origin policy. Requirements:

1. Allow the **exact CDN origin** published by the provider; never allow all HTTPS hosts.
2. Check scheme/port/TLS/certificate, IP destination, and proxy.
3. **Strip the API's Bearer token** when transitioning to the CDN; the signed URL carries its own credential.
4. Never log signed queries or `Location` verbatim.
5. Cap download size/time and stream bodies to an appropriate store.
6. If the CDN returns 302 to a third host, **re-apply per-hop validation**; never relax checks just because the CDN was allowlisted.

When a signed URL is returned inside a JSON property instead of an HTTP `Location`, it remains a **peer-supplied new URL** and must pass the same policy before fetching.

### 18.3. User-Submitted URL Preview Service

A "URL preview service" may need to fetch pages from arbitrary public websites, so a static same-origin allowlist will not suffice. Never solve this with "all HTTPS URLs pass."

Stronger design:

- **Isolate the URL fetcher** into a sandboxed workload/namespace/network with no access to sensitive internal networks.
- Egress gateway blocks private/loopback/link-local/metadata IPs and allows only required ports.
- Unified URL validator/parser checks every redirect and destination IP right at connect.
- Never attach internal **`Authorization`/`Cookie`** headers to fetcher requests.
- Cap redirects, bytes, content types, decompression size, and connect/read/overall deadlines.
- Enforce abuse controls, quotas, rate limits, concurrency bulkheads, and redacted logging.
- Avoid rendering/executing downloaded JavaScript in an environment with broad network reachability; if using a headless browser, intercept navigation/requests for **all subresources**.

An HTML page can reference CSS, images, iframes, or JavaScript loading additional URLs. **Validating only the primary navigation URL does not protect secondary network requests** in a browser or HTML renderer.

### 18.4. Corporate Forward Proxy and Service Mesh

An app calls HTTPS, yet all egress must route through a proxy. The app validates **URL policy**, while the proxy validates **destination IPs after proxy DNS resolution**:

~~~text
Application:
  approve exact HTTPS origin and headers

Egress proxy:
  permit CONNECT only to approved hostname/port
  resolve name and deny internal/metadata IP
  enforce no unauthorized HTTP downgrade

Resource server:
  verify TLS identity and Bearer token audience/scope
~~~

If the proxy performs TLS interception, evaluate enterprise CAs, certificate validation, credential redaction, and whether the data is permitted to be decrypted. Never use a resource API's access token as **`Proxy-Authorization`**.

### 18.5. 307 Redirect on a Payment POST

~~~text
POST https://billing.example.com/v1/charges
Authorization: Bearer BILLING_TOKEN
Idempotency-Key: key-123
Body: payment request

307 Location: https://payments-backup.example.net/v1/charges
~~~

Never blindly copy method/body/token on a 307. Allowing failover requires an explicit **payment-provider policy** confirming the backup origin, mTLS/credential selection, idempotency key scope, and transaction state. If a prior response was lost or the server already wrote data, the client cannot know the outcome; enter **`UNKNOWN`/pending reconciliation** state instead of endlessly resending.

### 18.6. Policy Decisions by Operation Type

| Operation | Starting Redirect Policy | Credentials / Body |
| --- | --- | --- |
| **Catalog GET** | Same-origin, route allowlist, low max hops. | Bearer scoped to catalog API. |
| **Document download via CDN** | Explicit source/CDN origins, per-hop validation. | Strip source Bearer at CDN; signed URL used only for exact target. |
| **User URL preview** | Isolated public-only fetcher + egress, strict redirects. | No internal secrets attached. |
| **Webhook delivery** | Usually no cross-origin follow, contract-dependent. | Signature bound to URL/method/body; SSRF protection. |
| **Payment POST** | Redirects off by default or strict provider-specific rules. | Idempotency and reconciliation; never blindly replay. |

## 19. Anti-Patterns That Easily Defeat Redirect Policy

| Mistake | Consequence | Countermeasure |
| --- | --- | --- |
| Validating only the **initial URL**. | `Location` takes client to another host/IP. | Validate every `Location` before connecting. |
| Enabling **auto-follow** and checking final response. | SSRF already occurred before check. | Disable auto-follow or use proven pre-connect hook. |
| Using **`url.startsWith(allowedBase)`**. | Accepts lookalike hostname prefixes. | Parse URI; compare exact scheme/host/effective port. |
| Using **`url.contains(allowedHost)`**. | Userinfo/path fools substring check. | Use `URI.getHost()` and reject userinfo. |
| Blocking only **`127.0.0.1`**. | Misses IPv6, private/link-local/metadata. | Comprehensive network destination policy. |
| Checking one DNS answer before client re-resolves. | DNS rebinding/TOCTOU. | Enforce at actual connect or egress. |
| Checking DNS only in JVM when using a forward proxy. | Proxy resolves a different IP. | Policy at proxy/egress. |
| Allowing all **`https://`** because "TLS is secure." | Attacker HTTPS host still receives credentials. | Origin allowlist and token audience. |
| Allowing HTTPS → HTTP redirects. | Credentials/body leaked in plaintext. | Block downgrades. |
| Setting one Bearer token on a **global WebClient**. | Token leaks to unrelated origins. | Per-upstream/registration client/provider. |
| Copying all headers on manual follow. | Leaks `Cookie`/API key/`Authorization`. | Rebuild headers for the new target. |
| Copying POST body onto 307/308 unchecked. | Data leak or duplicate side effects. | Idempotency, replayability, and provider contract. |
| Allowing cross-origin just for **same DNS IP**. | Different domains have distinct trust boundaries. | Check exact origin/TLS identity. |
| Using raw path prefixes for authorization. | Encoded traversal slips past parser/proxy. | Route allowlist with consistent canonicalization. |
| Allowing **`//host/path`** because scheme is absent. | `URI.resolve` inherits scheme and switches host. | Validate the resolved URI. |
| Skipping **port** checks. | Connects to admin port on same host. | Explicitly allow effective ports. |
| Disabling **hostname verification** when using an IP. | TLS peer spoofing. | Keep URI hostname + enforce DNS/egress. |
| Confusing **`Host` header** with TLS SNI. | Certificate mismatch and misrouting. | Validate URI authority, SNI, and cert. |
| Accepting any URL past an allowlisted CDN. | CDN open redirect to third host. | Re-run policy on **every** hop. |
| Ignoring signed URL queries in threat model. | Query is a credential and gets logged. | Redact, validate origin/expiry per contract. |
| Unbounded hops. | Redirect loops exhaust threads/pools/time. | Max redirects and visited set. |
| Resetting deadlines per hop. | 5 hops × 5 seconds blows SLA. | Monotonic overall deadline. |
| Retrying all redirect rejections. | Pointless request loops, noisy alerts. | Never retry local security rejections. |
| Failing to release redirect bodies. | Pool starvation, connection leaks. | Consume/discard/close before next hop. |
| Testing only exceptions without counting network calls. | Requests to forbidden host may still fire. | Assert **zero attempts** to blocked targets. |
| Assuming **interceptors/filters** run on transport redirects. | Bypasses application validation. | Test transport behavior; manually follow if needed. |
| Enabling wiretap debug with `Authorization` and raw `Location`. | Secrets leak into logs/traces/CI artifacts. | Redact before writing; log route templates only. |
| Treating **URL shorteners** as trust signals. | Final redirect chain unknown. | Check every `Location`; explicit destinations. |
| Treating HTTP 3xx as transient network errors. | Retry loop instead of redirect policy. | Separate redirect statuses from transport errors. |
| Trusting cached 301/308 without revalidation. | Cached target may no longer be permitted. | Revalidate destination at use time. |

### 19.1. Why Status Handlers Are Not the First Place to Fix

An HTTP status handler usually runs **after the transport receives a response**. If the transport auto-follows 302 to a forbidden origin, the application status handler sees only the final response (200/403/500), with zero chance to stop the connection. Inspect **request factory/connector redirect configuration** first, then design 3xx handling in the application.

### 19.2. Why Request Counts Matter

A test can throw `SecurityException` **after** the client already sent a token to origin B. A test asserting only the exception passes while security is broken. Server B, proxy egress logs, or a fake network connector with a counter must confirm **zero requests/connections hit the blocked target**. When credentials could leak, assert headers on every allowed request and **request count at forbidden targets = 0**.

### 19.3. Application Authorization Does Not Replace Egress Network Segmentation

If a resource API or private service skips auth because "it is only exposed inside the VPC," SSRF can abuse the backend's network privileges to reach it. Always enforce **authentication/authorization** on critical internal services and segment admin networks alongside URL/redirect egress policy. This is **defense in depth**, never an excuse to omit application validation.

## 20. Production Deployment Checklist

1. **Classify URL sources**: code-constructed from fixed base, partner-returned, user-entered, or signed URLs.
2. **Define allowed origin(s)** by scheme/hostname/effective port; never use naive substring/suffix allowlists.
3. **Define allowed routes/paths** when an origin also serves admin or other tenants.
4. **Disable automatic redirects** in HTTP clients/request factories/connectors or verify a proven pre-connect hook.
5. **Parse `Location` properly and resolve relatively** against the current hop's URI.
6. **Re-validate scheme, origin, port, route, and query constraints** before **every** HTTP attempt.
7. **Fail closed** on missing/ambiguous `Location`, unsupported URIs, userinfo, or malformed authorities.
8. **Block HTTPS → HTTP downgrades** and unapproved protocol schemes.
9. **Never send credentials cross-origin by default**; tokens/cookies/API keys must be selected per target.
10. **Never auto-replay POST/PUT/PATCH/DELETE** across redirects without method/body/idempotency policy.
11. **Isolate HTTP clients for sensitive upstreams** when credentials, mTLS, proxies, or trust policies differ.
12. **Protect IPv4/IPv6**: loopback, private, link-local, metadata, multicast/reserved per network policy.
13. **Control DNS rebinding and TOCTOU** at resolver/actual connection/egress, not pre-resolve alone.
14. **When using proxies**, identify which proxy resolves/connects and enforce network deny policies there.
15. **Keep URI hostname for TLS SNI and certificate verification**, never switching to an IP literal with disabled verification.
16. **Limit redirect hops and detect loops**; handle query-mutating chains via max hops.
17. **Enforce an overall deadline** spanning DNS, pool acquisition, TCP/TLS, body, redirects, and retries/backoff.
18. **Cap total HTTP attempts**, never resetting retry budgets after each `Location`.
19. **Bound response/`Location` sizes** and consume/close redirect bodies before the next hop.
20. **Protect signed URL queries** and never log `Authorization`/Cookies/secrets or raw `Location`.
21. **Classify errors**: `redirect_denied`, `network_denied`, timeout, TLS, proxy 407, and real HTTP statuses.
22. **Never retry local security rejections** or count them as upstream HTTP 503.
23. **Test cross-origin with two HTTP servers**; denied target must receive **0 requests**.
24. **Test DNS rebinding** with resolvers/fake connectors and egress firewalls in isolated environments.
25. **Test method rewrites/replays** for 301/302/303/307/308 per contract.
26. **Test 301/308 caching** if the system caches redirects.
27. **Track hop counts, deny reasons, p95/p99, pending pool acquires, and retries** in secret-free observability.
28. **Define policy owners and release process**: who approves new origins when upstreams switch CDNs/proxies.
29. **Audit trust boundaries in CI/CD**, preventing HTTP loopback test configs from reaching production.
30. **Retest when upgrading HTTP libraries**, as redirect defaults, header stripping, and retry behavior can change.

### 20.1. A Decision Tree for Reviewing Outbound Calls

~~~mermaid
flowchart TD
    A["Outbound operation"] --> B{"URL controlled by whom?"}
    B -->|"Application fixed base"| C["Exact origin and route policy"]
    B -->|"Partner or user"| D["Strict allowlist or isolated fetcher"]
    C --> E{"Redirect needed?"}
    D --> E
    E -->|No| F["Auto redirect OFF; execute once"]
    E -->|Yes| G["Receive 3xx and parse Location"]
    G --> H{"Next URL and actual destination allowed?"}
    H -->|No| X["Reject before network; audit reason"]
    H -->|Yes| I{"Method/body/credentials allowed?"}
    I -->|No| X
    I -->|Yes| J{"Hop/attempt/time budgets remain?"}
    J -->|No| X
    J -->|Yes| K["Send one validated hop; repeat check"]
~~~

### 20.2. When Redirect Blocks Are Observed in Production

A concise runbook:

1. Identify **operation, origin group, last allowed hop**, and sanitized deny reason.
2. Check whether the upstream legitimately migrated routes/CDNs/hostnames per official announcement.
3. Verify **scheme/port/TLS/SNI/certificate**, `Location` parser, and path semantics.
4. Compare DNS answers against egress proxy/network policy; never whitelist an IP solely because one lookup returned public.
5. If blocked due to cross-origin, determine **which credentials could have leaked** and design token separation.
6. If 307/308 on POST is involved, verify idempotency, replayability, and reconciliation before allowing.
7. Update **policy/config and tests** through change management rather than disabling validators to restore traffic temporarily.
8. Monitor denied request counts alongside upstream changes; never turn `SecurityException` into a retry storm.

### Self-Check Questions

1. Why is validating that the initial URL is HTTPS on an exact allowlisted host insufficient against SSRF?
2. When a server returns **`Location: //another.example/path`**, what are the scheme and host of the next hop?
3. Why does **`https://api.example.com@evil.test/path`** not belong to the `api.example.com` origin?
4. How do a 301 and a 307 differ in risk when redirecting a POST?
5. Why does a `201 Created` with `Location` not mean a second request should automatically be sent?
6. If automatic redirects are enabled on a client, are application interceptors guaranteed to see every hop?
7. How does `HttpClient.Redirect.NEVER` in JDK HttpClient help control when URLs are validated?
8. Why is **`URI.getHost()`** more reliable than `startsWith` on raw URL strings for an exact-host policy?
9. Is blocking IPv4 loopback without blocking IPv6/private/link-local enough to prevent SSRF?
10. Why does a single pre-resolution DNS check not defeat DNS rebinding/TOCTOU?
11. If an application uses a corporate forward proxy, where must the actually connected IP be enforced?
12. Why should you never fix an HTTPS certificate mismatch by swapping the URL to an IP and disabling hostname verification?
13. If API A redirects to CDN B, should A's Bearer token be sent to B?
14. Without an `Authorization` header, where can a signed URL still carry credentials?
15. If `Location` stays on the same origin yet changes path from **`/public/`** to **`/admin/`**, what must be checked?
16. Why is a visited set insufficient when query strings mutate on every hop?
17. How does an overall deadline differ from a per-hop timeout?
18. How many HTTP attempts can a 3-hop redirect chain with 2 retries per hop generate, and what budget is needed?
19. In WebClient, why must **`ClientResponse.releaseBody()`** complete before starting the next hop?
20. In OkHttp, why must closing `Response` and disabling `followRedirects` be checked together?
21. How does HTTP 407 from a forward proxy differ from 401 from a resource server in credentials and policy?
22. Why should a redirect-policy **`SecurityException`** not be retried like an upstream HTTP 503?
23. How can tests prove a blocked URL **never received a request** rather than merely observing an exception?
24. When a backend legitimately switches CDNs, what process adds the new origin without breaking security boundaries?
25. Why must a headless URL preview control **subresource requests**, not just the main page?

**Conclusion:** **Every HTTP redirect is an opportunity to alter the destination and trust boundary**. A valid initial URL never guarantees subsequent `Location` targets are valid. A secure HTTP client must **disable or control auto-follow**, resolve `Location`, re-check **scheme, exact origin, port, route, credentials, and real network destination**, bound hops/attempts/deadlines, and ensure response cleanup. URL validation does not replace DNS/egress enforcement; TLS does not authorize cross-origin calls; and post-request status handlers cannot stop an SSRF that already happened. Only when checks are applied **before every connection**—backed by tests proving **zero requests to denied destinations**—do you achieve trustworthy outbound HTTP security.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 3xx, `Location`, 301/302/303/307/308, method semantics, idempotency, request routing.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI components, authority, relative references, and URI resolution.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 message framing, header parsing, and protocol handling.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — HTTP/2 streams and authority handling.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — `Authorization: Bearer` and token disclosure risks.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239) — trusted forwarding headers.
- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlists, network destinations, DNS rebinding, and defense in depth.
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html) — redirect trust boundaries and URL handling.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — `followRedirects`, proxy, connection, and TLS configuration.
- [Java SE 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request URI, headers, and per-request timeouts.
- [Java SE 21 — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — `getHost`, `getPort`, userinfo, `resolve`, and `normalize`.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` and request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — `exchangeToMono`, response lifecycle, and filters.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — redirect behavior, TLS, proxies, DNS, and connection pooling.
- [OkHttp — Interceptors](https://square.github.io/okhttp/features/interceptors/) — network/application interceptor semantics.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — testing HTTP redirects over sockets with recorded requests.
