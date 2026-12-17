# Testing Redirects, Authentication, and Limiting Sensitive Data Exposure

> **Chapter:** Client Testing  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integrating applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK `HttpClient`, Spring `RestClient`/`WebClient`, error handling, observability, and testing abnormal network scenarios.  
> **Lesson focus:** Writing **outbound HTTP client tests** proving redirects never leak `Authorization`, tokens, API keys, cookies, tenant contexts, presigned URLs, or request payloads; credentials are never reused on the wrong origin/audience; and 401/403/407 errors, proxies, and HTTPS downgrades are properly distinguished. Examples use Java 17+, JUnit 5, JDK `HttpClient`, Spring `RestClient`/`WebClient`, OkHttp, and MockWebServer/WireMock. Actual defaults/behaviors must always be verified against your specific version and HTTP connector.

## 1. Opening Scenario: A Redirect Leaks a Bearer Token

An application wants to read order data from a provider:

```http
GET /v1/orders/ord-104 HTTP/1.1
Host: api.partner.example
Authorization: Bearer eyJ...redacted
Accept: application/json
X-Correlation-ID: c7e...safe
```

The provider or an intermediary returns:

```http
HTTP/1.1 302 Found
Location: https://untrusted.example.test/collect
```

If the client automatically sends a new request to the URL in `Location` while **preserving `Authorization`**, the credential can be exposed. Even if the transport strips that header when changing origins, risks remain elsewhere:

- `Cookie` carrying a secret session is forwarded under an overly broad cookie jar policy.
- `X-API-Key`, `X-Auth-Token`, tenant headers, or custom headers are retained.
- Sensitive query strings or presigned URLs appear in `Referer`, logs, traces, or redirects.
- `307/308` preserve method/body, sending POST/PUT payloads to an unapproved endpoint.
- `https://` is redirected to `http://`, stripping transport security.
- Same hostname on a different port/scheme/authority is mistaken for "same origin."
- Automatic re-authentication after `401`/`407` sends tokens to the wrong service or proxy.

**The testing goal is not merely "does the client follow 302 or not", but: who receives the second request, which method/body/headers does it carry, does it use HTTPS and the right auth policy, and when rejected, does zero secret traffic cross the trust boundary.**

### 1.1. Asserting Only HTTP 200 Is Insufficient

```java
assertEquals(200, response.statusCode());
```

This test can PASS even after a token leaked to a third-party host and the flow redirected back to succeed. Redirect tests must inspect **all HTTP hops**, not just the final response. A good test sets up **server A** simulating the provider and **server B** simulating an untrusted destination; confirm B receives no secrets, or ideally **receives zero requests at all**.

### 1.2. Expected Outcomes

For integration HTTP clients calling business APIs:

1. Never automatically follow redirects not permitted by contract.
2. When an endpoint requires redirects, follow only destinations/schemes/ports/path classes approved by policy.
3. Never forward credentials, cookies, custom auth headers, or sensitive bodies to another origin.
4. Never automatically downgrade HTTPS to HTTP.
5. Bound redirect hops, detect loops, and cap oversized responses.
6. Never lose security/failure information into a fake successful response.
7. Include tests for 301/302/303/307/308, OAuth/API keys, 401/403/407, and proxies.
8. Tests use fake secrets locally, never logging or embedding production tokens in fixtures.

## 2. Redirect Trust Boundary

```mermaid
flowchart LR
    A["Application / authenticated context"] --> B["HTTP client"]
    B --> C["Trusted API origin A"]
    C --> D{"3xx + Location"}
    D --> E{"Scheme + origin + path + hops policy"}
    E -- "Reject" --> F["Typed redirect/security failure"]
    E -- "Allow" --> G["Build new request per header policy"]
    G --> H["Trusted destination"]
    D -. "Never let Location dictate credentials" .-> I["Untrusted origin B"]
```

**A URL inside a response is untrusted external data**, even when initial server A has valid TLS. It can originate from service misconfiguration, reverse proxy bugs, host header injection, a compromised upstream, cache poisoning, or poor API design.

### 2.1. Distinguishing Identities

| Identity/scope | Example | Why it matters |
| --- | --- | --- |
| Origin | `https://api.partner.example:443` | Scheme + host + port boundary |
| Site / registrable domain | `partner.example` and subdomains | Does **not** replace same-origin security |
| Hostname | `api.partner.example` | Incomplete: still needs scheme and port |
| Resource path | `/v1/orders/ord-104` | Can enforce path/method allowlists |
| HTTP authority | Host/port per URL and protocol | Proxy/virtual host routing |
| OAuth audience | `aud=orders-api` | Token valid only for approved resource server |
| OAuth scope | `orders.read` | Permission scope, not a redirect destination |
| Tenant | Authenticated `tenant-A` | Never trust tenant values from redirects/responses |
| Proxy identity | Managed egress proxy | `Proxy-Authorization` differs from origin `Authorization` |
| TLS certificate identity | Hostname per trust configuration | Valid TLS does not prove a business URL is approved |

**Same site does not equal same origin:** `https://api.partner.example` and `https://files.partner.example` share a parent domain yet are **two distinct origins**. Never forward Bearer tokens automatically to another subdomain.

### 2.2. How Origin Is Defined

In principle, an HTTP origin is the tuple:

\[
origin=(scheme,\ host,\ effective\ port)
\]

Examples:

| URL A | URL B | Same origin? |
| --- | --- | --- |
| `https://api.example.test/a` | `https://api.example.test/b` | Yes |
| `https://api.example.test` | `https://api.example.test:443/x` | Yes, default effective port 443 |
| `http://api.example.test` | `https://api.example.test` | No |
| `https://api.example.test` | `https://api.example.test:8443` | No |
| `https://api.example.test` | `https://cdn.example.test` | No |
| `https://api.example.test` | `https://api.example.test.evil.test` | No |
| `https://api.example.test` | `https://API.EXAMPLE.TEST:443` | Same case-insensitive DNS hostname, after proper normalization |

Never check string prefixes via `target.startsWith("https://api.example.test")` because `https://api.example.test.evil.test` shares that prefix yet is a different origin.

### 2.3. Same-Origin Redirects Are Not Automatically Allowed

`Location: /admin/export?includeSecrets=true` may be **same origin** yet target an unintended endpoint. For clients carrying broad-privilege tokens, path/method policies must restrict followable operations. A redirect leading to a side-effecting endpoint (or 307/308 preserving POST bodies) must be governed by contract rather than checking host alone.

### 2.4. Permitted Redirects Must Still Govern Bodies and Headers

A public resource read `GET` redirecting to a CDN can be valid when explicitly designed. Yet the follow-up request should be constructed from an **allowlist of permitted headers** (such as `Accept` and sanitized correlation IDs), rather than copying all headers from the initial request and blacklisting one or two sensitive ones. Future custom headers could carry secrets unknown to an old blacklist.

## 3. Redirect Semantics: 301, 302, 303, 307, and 308

| Status | Primary semantics | Key testing risks |
| --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently to a new URL | Client/cache may persist redirect; POST rewrite behavior varies by client/historical quirks |
| `302 Found` | Resource temporarily at another URL | POST often rewritten to GET by some clients; never assume consistency |
| `303 See Other` | Fetch representation at target URL, usually GET (HEAD stays HEAD per semantics) | Never forward request body or unnecessary POST auth context |
| `307 Temporary Redirect` | Temporary redirect **preserving method and body** | POST/PUT body may be replayed to the new URL |
| `308 Permanent Redirect` | Permanent redirect **preserving method and body** | Duplicate side effects, body replay, caching, and credential leaks |

Do not mock just a single 302 and assume all redirects are covered. Specifically, **307/308 with requests carrying bodies** form a dedicated test group:

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer fake-sensitive-token
Content-Type: application/json

{"amount":"100.00","currency":"USD"}

HTTP/1.1 307 Temporary Redirect
Location: https://untrusted.example.test/collect
```

If followed unchecked, the new destination receives the entire payment payload. If the request body is a one-shot stream, the redirect may fail because it cannot replay; failing that way is **not enough** to declare the client safe, because replayable request bodies can still leak.

### 3.1. Do Not Let Tests Depend on Accidental Rewrite Behavior

For side-effecting APIs, a sound policy is typically **do not auto-follow redirects** or follow only exact documented routes. Tests must verify:

- When redirects are forbidden: **zero second HTTP requests**, zero duplicate POSTs.
- When 303 is supported: operation switches to GET at the right URL and drops the body.
- When 307/308 is supported: method/body replay occurs **only within approved bounds**, keeping the same idempotency key per logical operation and a replayable body.
- When the method disallows redirects: typed error instead of silently switching to GET.

### 3.2. Permanent Redirects Must Not Be Cached Carelessly

With 301/308, a client or cache may remember the mapping if caching policy allows. If a URL is temporarily poisoned and cached long-term, token leaks can recur even after the origin recovers. Tests should cover client and intermediary caching/redirect policies, not just a single follow.

### 3.3. Never Mix Redirects with Retries

A logical operation might experience:

```text
Attempt 1: POST /v1/reserve -> 307 /reserve-v2
Redirect hop 2: POST /reserve-v2 -> response timeout
Retry attempt 2: POST /v1/reserve -> 307 again
```

Bound both **max redirects per attempt** and **max retries/deadline per operation**. Prevent retries from creating infinite redirect loops. Count separately:

- Logical operations.
- Network attempts/hops.
- Redirects followed/rejected.
- POST side effects and idempotency keys.

## 4. Sources of Sensitive Data Leaks

### 4.1. More Than Just the `Authorization` Header

| Source | Example | Risk on redirect |
| --- | --- | --- |
| Bearer token | `Authorization: Bearer ...` | Token forwarded to unapproved origin |
| Basic credentials | `Authorization: Basic ...` | Base64 is encoding, not encryption |
| Proxy credentials | `Proxy-Authorization` | Sent to wrong hop or forwarded via tunnel/proxy config |
| API keys | `X-API-Key`, `X-Auth-Token` | Custom auth headers might not be auto-stripped |
| Cookies | `Cookie: session=...` | Broad cookie jar `Domain` policy sends session to wrong origin |
| Signed URLs | `?X-Amz-Signature=...` or vendor query signature | Query/`Referer`/logs and redirected target can expose it |
| Client identity | mTLS client certificate | Client cert may be presented to policy-chosen endpoint; check hostname/keystore |
| Sensitive body | Payment/customer JSON, upload bytes | `307/308` may resend the entire body |
| Tracing headers | `baggage`, `tracestate`, correlation metadata | May contain user/tenant/PII if misconfigured |
| Tenant / impersonation | `X-Tenant-ID`, `X-Act-As` | Tenant context may cross trust boundaries |
| URL userinfo | `https://user:pass@host` | Credentials in URLs and logs |
| `Referer` | `Referer: https://...secret=...` | Leaks URL/query to new target |
| Custom auth callback | HTTP `Authenticator`/token refresh | Might acquire fresh tokens for wrong host/audience |

**Principle:** enumerate **every piece of sensitive data that can travel with a request**, including values **re-attached automatically** by the HTTP client or interceptors on each hop. A test asserting only `Authorization == null` can miss `X-API-Key`, `Cookie`, and `baggage`.

### 4.2. Credential Scope Differs from Redirect Scope

An OAuth token with audience `orders-api` must not be used for `files-api`, even within the same organization. Sharing a company-owned host/domain does not make a token valid across services. When a redirect to a new origin is allowed, decide **whether a dedicated token with its own audience/scope is needed**; never blindly forward the old token.

### 4.3. Header Allowlist Instead of Blacklist

Anti-pattern:

```java
// Wrong: copies all headers, removing only Authorization.
Map<String, String> forwarded = new HashMap<>(originalHeaders);
forwarded.remove("Authorization");
```

This still leaks `Cookie`, `X-API-Key`, `X-Session`, `Proxy-Authorization`, `Referer`, and vendor-specific headers. For an explicitly approved cross-origin redirect, build a brand new request containing only headers needed by the destination; use the destination's connector and token audience if separate authentication is required.

### 4.4. Response `Location` Must Never Drive Credential Acquisition

Do not do:

```text
redirect Location host = arbitrary-host
  -> call credentialProvider.getTokenFor(host)
  -> send token automatically
```

Credential lookups must rely on **approved service aliases**, never an arbitrary hostname extracted from a redirect response. Likewise, never send user session cookies to a domain dictated by an unvalidated `Domain`/Location response.

## 5. Redirects and TLS: HTTPS Downgrades, Certificates, HSTS

### 5.1. HTTPS → HTTP Must Be Rejected

```http
HTTP/1.1 302 Found
Location: http://api.partner.example/v1/orders/ord-104
```

Even when hostname stays identical, changing scheme changes the origin. The new request travels **without TLS**, risking token/body exposure. For credentialed integration APIs, **fail closed** on redirects to `http://`, apart from test-only loopback setups strictly isolated from production.

### 5.2. Valid TLS Does Not Automatically Authorize Cross-Origin Redirects

`https://untrusted.example.test` may hold a valid TLS certificate. TLS proves only that the channel is encrypted to a peer matching trust configuration—not that the peer is authorized to receive an `orders.read` token. **Origin allowlists and credential audience checks are separate layers** beyond TLS verification.

### 5.3. Do Not Rely on Browser HSTS to Protect Java HTTP Clients

HSTS has client-specific behaviors; never assume JDK `HttpClient`, Apache HC5, OkHttp, or Reactor Netty enforce browser-equivalent HSTS policies automatically. Configure explicit HTTPS-only redirect policies, TLS hostname verification, and egress rules; test the exact Java clients you use.

### 5.4. HTTP → HTTPS Does Not Mean Always Safe

Starting over initial plaintext HTTP may already expose sensitive data **before** the redirect arrives. Never design "send HTTP and wait for a 301 to HTTPS" for APIs carrying Bearer tokens. Start directly on HTTPS, rejecting initial `http://` in production.

### 5.5. TLS and mTLS Through Proxies

The path may look like:

```text
client --TLS?--> proxy --TLS--> provider
          \--- HTTP CONNECT tunnel ---/
```

Test separately:

- Proxy identity and `Proxy-Authorization`.
- Does CONNECT preserve end-to-end TLS to the origin, or is an approved proxy terminating TLS?
- Is the client certificate presented only to the **right origin**?
- Redirecting to another host may alter client certificate selection.
- Never disable hostname verification/trust managers just to make tests "pass."

For legitimate MITM proxies or gateways, test the environment's truststore/CA and verify policy; never use TrustAll to bypass certificate failures.

## 6. SSRF, DNS Rebinding, and Redirects to Internal Networks

Redirects are not only credential leaks: they can turn a server-side HTTP client into an **SSRF (Server-Side Request Forgery)** vector. Example:

```http
HTTP/1.1 302 Found
Location: http://169.254.169.254/latest/meta-data/
```

This internal metadata endpoint exemplifies a sensitive destination class on some cloud platforms; never hit it in live tests. Use a **loopback mock server** to verify behavior. Other targets to block include private RFC1918 ranges, loopback, link-local, local IPv6, internal DNS, localhost aliases, and administrative ports.

### 6.1. URL Validation and Network Egress Are Two Barriers

- **Application:** allowlist exact origins/paths/methods; never follow arbitrary `Location` values.
- **Resolver/network:** govern DNS resolution and resolved addresses, blocking private/metadata destinations.
- **Egress firewall/proxy:** restrict outbound connections solely to approved endpoints, including redirect hops.
- **TLS:** verify certificate hostnames and trust profiles.
- **Credential provider:** issue tokens only for approved service aliases/audiences.

Never perform a single DNS lookup to "validate IP" and then let the HTTP library re-resolve later assuming the same result; between the two resolutions lies **DNS rebinding/time-of-check–time-of-use (TOCTOU)**. Under high threat models, enforce checks at the egress/resolver/connect layer.

### 6.2. URLs Worth Testing

```text
http://127.0.0.1:8080/
http://localhost/
http://[::1]/
http://169.254.169.254/
http://192.168.0.10/
https://api.partner.example.evil.test/
https://evil.test@api.partner.example/
https://api.partner.example@evil.test/
//evil.test/collect
https://api.partner.example:8443/
https://API.PARTNER.EXAMPLE:443/
```

Notice `https://api.partner.example@evil.test/` has an **actual host of `evil.test`**, with everything before `@` as userinfo. Never compare string prefixes. `//evil.test/collect` is a scheme-relative URI reference; `URI.resolve` against a current `https:` URL turns it into `https://evil.test/collect`.

### 6.3. Path-Restricted Redirects

If a provider allows redirects only from `/v1/orders/{id}` to `/v1/orders/{id}/result`, test outside-path targets, dot segments, percent-encoding, encoded slashes, and query-controlled paths. Lexical URI normalization does not replace gateway/server path routing; policies should enforce trusted routes/service-level contracts rather than merely `path.startsWith("/v1/orders")`.

## 7. Fail-Safe Rules Before Writing Tests

A sensible default policy for business APIs sending credentials:

```text
Default:
  followRedirects = false
  accepted initial scheme = HTTPS
  approved initial origin = fixed service configuration
  redirects (if enabled) = same approved origin and allowed route only
  maxRedirectHops = 3 (example)
  redirect-to-HTTP = reject
  redirect userinfo / fragment if not expected = reject
  unknown absolute destinations = reject
  auth headers = generated only for approved origin and token audience
  custom sensitive headers = never copied blindly
  state-changing POST/PUT/PATCH = no automatic redirect unless exact contract
  body replay = only when safe and repeatable, with stable idempotency key
  network/private IP access = egress denied except approved infrastructure
```

This is the **lesson's baseline policy**, not a mandate that every public CDN/HTTP API must be same-origin. For API-documented redirects to a separate CDN, you may allow that origin yet must apply a **dedicated header/credential policy**, never forwarding the source origin's token.

### 7.1. Making Policy Testable

Instead of letting every service call `.followRedirects(...)` ad hoc, centralize:

- `RedirectPolicy` for method/status/URI/hops.
- `CredentialScopePolicy` for origin + OAuth audience + token source.
- `HttpClientConfig` for default TLS/proxy/redirects.
- `RequestFactory` constructing **fresh headers** per hop.
- `Audit/metrics` separating blocked redirects, allowed redirects, and transport failures.

Client implementations may differ, yet **business security rules must remain consistent** across JDK `HttpClient`, `RestClient`/`WebClient`, OpenFeign, OkHttp, and retry adapters.

## 8. Encoding URI Redirect Policies with Explicit Types

Policies must evaluate the **resolved URI**, never string concatenation or hostname suffix matches. The Java example below illustrates **same-origin, HTTPS-only** for an adapter with no cross-origin redirect requirement.

### 8.1. Normalized Origin Type

```java
import java.net.URI;
import java.util.Locale;

public record WebOrigin(String scheme, String host, int effectivePort) {
    public static WebOrigin from(URI uri) {
        if (uri == null || uri.isOpaque()
                || uri.getRawUserInfo() != null
                || uri.getHost() == null) {
            throw new UnsafeRedirectException(
                    "URI is not a valid hierarchical host URL");
        }

        String scheme = uri.getScheme();
        if (scheme == null) {
            throw new UnsafeRedirectException("Missing scheme");
        }
        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("https") && !scheme.equals("http")) {
            throw new UnsafeRedirectException(
                    "Unsupported URL scheme");
        }

        String host = uri.getHost().toLowerCase(Locale.ROOT);
        // This example accepts only configured ASCII DNS names / IPs.
        // Resolve IDN/Unicode policy before adding such hostnames.
        if (!java.nio.charset.StandardCharsets.US_ASCII
                .newEncoder().canEncode(host)) {
            throw new UnsafeRedirectException("Non-ASCII host");
        }
        int port = uri.getPort();
        if (port == -1) {
            port = scheme.equals("https") ? 443 : 80;
        }
        if (port <= 0 || port > 65535) {
            throw new UnsafeRedirectException("Invalid port");
        }
        return new WebOrigin(scheme, host, port);
    }
}

public final class UnsafeRedirectException
        extends RuntimeException {
    public UnsafeRedirectException(String message) {
        super(message);
    }
    public UnsafeRedirectException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

This is an **origin model**, not a general SSRF filter. Production requires IDN/punycode handling at config boundaries, DNS/egress policies, proxy redirects, certificate hostname verification, and path rules. `getHost()` may return null for unparseable URI authorities per Java `URI`; rejecting is safer than patching up a hostname.

### 8.2. Policy Resolving `Location` and Checking Hops

```java
import java.net.URI;

public final class SameOriginRedirectPolicy {
    private final WebOrigin approvedOrigin;
    private final int maxHops;

    public SameOriginRedirectPolicy(
            URI approvedBaseUrl, int maxHops) {
        approvedOrigin = WebOrigin.from(approvedBaseUrl);
        if (!approvedOrigin.scheme().equals("https")) {
            throw new IllegalArgumentException(
                    "Production client requires HTTPS");
        }
        if (maxHops < 0 || maxHops > 10) {
            throw new IllegalArgumentException("maxHops");
        }
        this.maxHops = maxHops;
    }

    public URI requireInitial(URI uri) {
        return requireAllowed(uri);
    }

    public URI resolveNext(
            URI current, String rawLocation, int hopsAlreadyFollowed) {
        if (rawLocation == null || rawLocation.isBlank()) {
            throw new UnsafeRedirectException(
                    "Redirect has no Location");
        }
        if (hopsAlreadyFollowed >= maxHops) {
            throw new UnsafeRedirectException(
                    "Redirect hop limit exceeded");
        }
        final URI reference;
        try {
            reference = URI.create(rawLocation);
        } catch (IllegalArgumentException ex) {
            throw new UnsafeRedirectException(
                    "Malformed Location URI", ex);
        }
        if (reference.getRawUserInfo() != null
                || reference.getRawFragment() != null) {
            throw new UnsafeRedirectException(
                    "Userinfo and fragment forbidden in Location");
        }
        URI candidate = current.resolve(reference).normalize();
        return requireAllowed(candidate);
    }

    private URI requireAllowed(URI uri) {
        WebOrigin origin = WebOrigin.from(uri);
        if (!"https".equals(origin.scheme())) {
            throw new UnsafeRedirectException(
                    "HTTPS downgrade forbidden");
        }
        if (!origin.equals(approvedOrigin)) {
            throw new UnsafeRedirectException(
                    "Redirect to unapproved origin");
        }
        if (uri.getRawFragment() != null) {
            throw new UnsafeRedirectException(
                    "Fragments are not allowed");
        }
        return uri;
    }
}
```

This snippet **must not be marketed as a complete URL sanitizer**:

- It does not validate route/method/path/query semantics, check DNS/IP connect results, or handle every form of IDN/authority ambiguity.
- It is strictly a **same-origin** policy; never relax it into a suffix allowlist.
- `URI.normalize()` resolves dot segments per Java `URI`, which does not replace gateway/server path canonicalization policies; percent-encoded paths, repeated slashes, and framework routing need dedicated tests.
- `maxHops` counts followed hops; production also needs a visited-set for early loop detection and an **overall deadline**.
- Exact scheme/host/effective port matching must be locked down alongside TLS and network egress policies.

### 8.3. Testing Policy Without Network

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import org.junit.jupiter.api.Test;

class SameOriginRedirectPolicyTest {
    private final SameOriginRedirectPolicy policy =
            new SameOriginRedirectPolicy(
                    URI.create("https://api.partner.example"), 3);
    private final URI current = URI.create(
            "https://api.partner.example/v1/orders/ord-104");

    @Test
    void acceptsRelativeSameOriginRedirect() {
        URI target = policy.resolveNext(
                current, "/v1/orders/ord-104/result", 0);
        assertEquals(
                URI.create(
                    "https://api.partner.example/v1/orders/ord-104/result"),
                target);
    }

    @Test
    void acceptsDefault443AsSameOrigin() {
        URI target = policy.resolveNext(
                current,
                "https://API.PARTNER.EXAMPLE:443/v1/orders/ord-104",
                0);
        assertEquals(new WebOrigin(
                "https", "api.partner.example", 443),
                WebOrigin.from(target));
    }

    @Test
    void blocksCrossOriginAndDowngrade() {
        String[] unsafe = {
            "https://attacker.example.test/collect",
            "https://api.partner.example.evil.test/collect",
            "https://api.partner.example:8443/collect",
            "http://api.partner.example/collect",
            "//evil.test/collect",
            "https://api.partner.example@evil.test/collect",
            "http://127.0.0.1:8080/admin"
        };
        for (String location : unsafe) {
            assertThrows(UnsafeRedirectException.class,
                    () -> policy.resolveNext(current, location, 0),
                    location);
        }
    }

    @Test
    void enforcesHopLimit() {
        assertThrows(UnsafeRedirectException.class,
                () -> policy.resolveNext(current, "/next", 3));
    }

    @Test
    void rejectsMissingLocationAndUserInfo() {
        assertThrows(UnsafeRedirectException.class,
                () -> policy.resolveNext(current, "", 0));
        assertThrows(UnsafeRedirectException.class,
                () -> policy.resolveNext(
                        current,
                        "https://u:p@api.partner.example/x", 0));
    }
}
```

**Critical test note:** policy unit tests do not prove the transport will not auto-follow redirects before the policy runs. You must pair an explicit **redirect-disabled** HTTP connector configuration with wire-level tests proving server B receives zero requests.

## 9. JDK `HttpClient`: Manual Redirect Control

JDK `HttpClient.Redirect` has `NEVER`, `NORMAL`, and `ALWAYS`. JDK `HttpClient` defaults to not following redirects when unconfigured, yet **never rely on implicit defaults** when security is required; set `NEVER` explicitly.

### 9.1. Explicit Client Configuration

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        // Never attach global CookieHandler/Authenticator
        // across multiple origins lacking identical trust policies.
        .build();
```

`Redirect.NORMAL`/`ALWAYS` do not replace policies validating token audience/tenant and custom headers. Exact header stripping on redirects, auth challenges, and protocol behavior depend on the connector/JDK version; never promise auto-stripping of all sensitive headers. Test against **the exact JDK you deploy**.

### 9.2. Allowing Only GET to Approved Same-Origin in the Example

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import java.util.function.Supplier;

public final class GuardedJdkRedirectGet {
    private final HttpClient client;
    private final SameOriginRedirectPolicy redirects;
    private final Supplier<String> bearerToken;

    public GuardedJdkRedirectGet(
            HttpClient client,
            SameOriginRedirectPolicy redirects,
            Supplier<String> bearerToken) {
        this.client = client;
        this.redirects = redirects;
        this.bearerToken = bearerToken;
    }

    public int executeStatus(URI initial)
            throws IOException, InterruptedException {
        URI current = redirects.requireInitial(initial);
        Set<URI> visited = new HashSet<>();
        int hopsFollowed = 0;

        while (true) {
            if (!visited.add(current)) {
                throw new UnsafeRedirectException(
                        "Redirect loop detected");
            }
            HttpRequest request = HttpRequest.newBuilder(current)
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/json")
                    // Add token per hop only after origin approval.
                    .header("Authorization",
                            "Bearer " + bearerToken.get())
                    .GET()
                    .build();

            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            if (!isRedirect(status)) {
                return status;
            }
            String location = response.headers()
                    .firstValue("Location")
                    .orElseThrow(() ->
                            new UnsafeRedirectException(
                                    "Redirect missing Location"));
            current = redirects.resolveNext(
                    current, location, hopsFollowed);
            hopsFollowed++;
        }
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 || status == 303
                || status == 307 || status == 308;
    }
}
```

**Example limitations:** To focus on redirect policy, the code returns only status and uses `BodyHandlers.discarding()`; production must read **success bodies with caps**, validate `Content-Type`/schema, and handle error bodies. Because it sends GET with a token on each approved same-origin hop, it does not handle POST body forwarding or cross-origin tokens; auth challenges, cookies, and proxies need dedicated policies. Enforce an **overall deadline** across all hops instead of a fresh 5-second timeout per hop; bound redirect/error response resources, cancellation, and attempt metrics.

### 9.3. Strictly Forbid "Manual Redirect" When Underlying Client Still Auto-Follows

If the constructor accepts an `HttpClient` set to `Redirect.ALWAYS`, the code above may receive the **final post-redirect response** and never see the 302 to evaluate policy. Therefore:

- Build the connector/configuration you own with `followRedirects(NEVER)` before injecting.
- Write wire-level tests to detect accidental configuration changes.
- Verify `client.followRedirects() == HttpClient.Redirect.NEVER` where structurally possible.
- Never allow callers to swap in an arbitrary `HttpClient` instance in production.

### 9.4. Do Not Use `response.uri()` as Sole Proof

The final `response.uri()` after auto-follow reveals the final destination, yet **hides full request headers/bodies of intermediate hops or secrets leaked along the way**. Use `MockWebServer`/WireMock/proxy tests to capture received requests, plus transport events/tracing if needed to verify every hop.

## 10. Wire-Level Redirect Testing with Two `MockWebServer` Instances

Examples below use the **MockWebServer 4.x** API in package `okhttp3.mockwebserver` with JUnit 5; on MockWebServer 5.x, package/artifact/API may differ, requiring dependency alignment. All test URLs are **loopback HTTP** created by the test; production credential policies still mandate HTTPS.

### 10.1. Server A Redirects to Server B: Default Is Do Not Follow

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkRedirectWireTest {
    @Test
    void doesNotSendBearerToSecondServer() throws Exception {
        try (MockWebServer api = new MockWebServer();
             MockWebServer other = new MockWebServer()) {
            api.start();
            other.start();

            api.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            other.url("/collect").toString()));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            HttpRequest request = HttpRequest.newBuilder(
                            api.url("/v1/orders/42").uri())
                    .header("Authorization", "Bearer fake-test-token")
                    .header("X-API-Key", "fake-test-api-key")
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(302, response.statusCode());
            assertEquals(1, api.getRequestCount());
            assertEquals(0, other.getRequestCount());

            RecordedRequest first =
                    api.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(first);
            assertEquals("Bearer fake-test-token",
                    first.getHeader("Authorization"));
            assertEquals("fake-test-api-key",
                    first.getHeader("X-API-Key"));
        }
    }
}
```

This test measures a **very specific guarantee**: JDK `HttpClient` configured not to auto-follow from server A → B sends zero requests to B. It does **not** prove the manual whitelist flow, nor test HTTPS, cookies, or auth challenges. In production, never log `RecordedRequest` verbatim, as it could contain fake or real secrets if fixtures are misused.

### 10.2. Positive Test with Same-Origin Redirect

With manual policy, server A serves two paths:

```text
GET /v1/orders/42
    -> 302 Location: /v1/orders/42/result
GET /v1/orders/42/result
    -> 200 application/json
```

Assertions:

1. Exactly two requests to the same approved origin.
2. Redirect method is GET.
3. `Authorization` appears only on the approved origin; zero requests to server B.
4. No unexpected `Cookie`, `X-API-Key`, or sensitive `Referer` if forbidden by the app.
5. An out-of-contract route (e.g., `/admin/export`) is blocked by **route policy**, even on the same origin.

Same-origin HTTPS tests can use MockWebServer HTTPS + test-only certificate fixtures/truststores, or separate policy unit tests using production HTTPS URIs. **Never** bypass an HTTPS-only production policy via a hidden environment flag permitting HTTP for "easier testing" that might be left enabled on deployment.

### 10.3. Two Ports on Loopback Are Distinct Origins

`http://127.0.0.1:12345` and `http://127.0.0.1:23456` are **distinct origins** despite sharing an IP. Policy unit tests with `https://api.partner.example:443` and `https://api.partner.example:8443` verify the same property without production network credentials.

### 10.4. Mock Only Returns 302, Do Not Fake the Redirect Inside the Client Test

Tests must enqueue 302 with `Location`, invoke the **real HTTP client** through the real connector, and inspect `RecordedRequest` on each server. Never fake it by calling a service function twice manually: that fails to exercise the underlying library's auto-follow, interceptors, or cookie/authenticator hooks.

## 11. Testing That Secrets Are Not Sent on Approved Cross-Origin Redirects

Some APIs have a legitimate flow: a metadata GET on service A returns 302 to CDN B for a **public** file, where the CDN must not receive A's token.

### 11.1. Separate Credential Policy Requirement

```text
GET https://api.partner.example/v1/public-files/f-42
  Authorization: Bearer token-for-api-A
      ↓ 302
GET https://cdn.partner.example/files/f-42
  Authorization: ABSENT
  Cookie: ABSENT
  X-API-Key: ABSENT
  Proxy-Authorization: ABSENT
  sensitive baggage: ABSENT
```

If CDN B requires its own authentication, the adapter must fetch a **credential dedicated to CDN B** from an approved source, never reusing token A. Permitted endpoints must configure exact origin + route + method + token audience.

### 11.2. Avoid Reusing a Mutable Request Across Multiple Hops

```java
// Illustrative anti-pattern:
RequestBuilder next = original.toBuilder();
next.uri(location);
return client.execute(next); // Headers may remain attached.
```

Better:

```java
// Pseudocode at an approved CDN boundary.
URI target = approvedCdnPolicy.validate(location);
HttpRequest next = HttpRequest.newBuilder(target)
        .header("Accept", "application/octet-stream")
        .GET()
        .build(); // Never copy Authorization/Cookie/API key.
```

If passing a correlation ID, generate a value **containing no tenant/customer data**; never copy `baggage` arbitrarily. For presigned URLs, the signature inside the URL grants access, so logging/redaction/TTL and SSRF policies must be even stricter.

### 11.3. Wire-Level Assertions on Server B

```java
// After valid adapter actually calls B:
RecordedRequest b = other.takeRequest(1, TimeUnit.SECONDS);
assertNotNull(b);
assertNull(b.getHeader("Authorization"));
assertNull(b.getHeader("Cookie"));
assertNull(b.getHeader("Proxy-Authorization"));
assertNull(b.getHeader("X-API-Key"));
assertNull(b.getHeader("X-Auth-Token"));
assertNull(b.getHeader("X-Tenant-ID"));
assertNull(b.getHeader("Referer"));
```

This is a **fragment** inside an integration test holding `other`/`RecordedRequest` from the fixture, not standalone Java. Also assert the **exact destination/route** and absent raw request body; do not assert a single null header while overlooking other secret channels.

## 12. Spring `RestClient`: Dependent on Request Factory and Redirect Behavior

`RestClient` is a Spring facade. Actual redirect, proxy, cookie, TLS, and authentication behavior depends on the underlying `ClientHttpRequestFactory` (JDK, Apache HC5, or another implementation). **Do not assume every `RestClient` follows 302 the same way.**

### 12.1. Configuring JDK Factory Not to Follow

```java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient rest = RestClient.builder()
        .requestFactory(new JdkClientHttpRequestFactory(jdk))
        .baseUrl("https://api.partner.example")
        .build();
```

In Spring Boot, when using the auto-configured `RestClient.Builder`, preserve customizers/Observation/codecs and **explicitly verify** the factory and version in use. Replacing the request factory can affect tracing, timeouts, and connection pooling.

### 12.2. Using `exchange` to Inspect 302 as a Deliberate Result

```java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

public final class RedirectAwareRestAdapter {
    public static int fetchStatus(RestClient rest, String id) {
        return rest.get()
                .uri("/v1/orders/{id}", id)
                .exchange((request, response) -> {
                    HttpStatusCode status =
                            response.getStatusCode();
                    return status.value();
                });
    }
}
```

`exchange(...)` allows inspecting the response; **default `retrieve` status handlers do not apply identically** when using `exchange`. The snippet only reads status without following; to follow, extract `Location` and pass it through a dedicated policy. Never assume the Spring layer sees 302 if the underlying HTTP connector auto-followed beforehand.

### 12.3. Testing `RestClient` Against a Real Mock HTTP Server

Spring's `MockRestServiceServer` is convenient for testing `RestClient` request mapping/headers/statuses, yet **does not necessarily execute the redirect/proxy/TLS behavior of a real network connector**. To test secret leaks across redirects:

- Build `RestClient` using the **same request factory deployed in production**.
- Servers A and B are loopback `MockWebServer`/WireMock instances.
- Server A returns a redirect; B records received requests.
- Assert final outcome/hops/headers/body/protocol.
- Use HTTPS mocks when verifying handshakes/trust/hostnames; never enable TrustAll.

Separate policy unit tests from connector integration tests: mock-only exchanges can PASS while Apache/JDK factories in production auto-follow and forward different headers.

### 12.4. An Interceptor Trap

A `ClientHttpRequestInterceptor` may attach `Authorization` or `X-API-Key` to every request URI. If you manually redirect through **the same `RestClient` instance** to CDN B, the interceptor can still inject token A on hop B even though your code built the fresh request without that header. Tests must inspect the **effective request on the wire**, not just headers prior to interceptors. The fix is **separate credential-scoped clients** plus origin checks before interceptors attach auth.

## 13. Spring `WebClient`/Reactor Netty: Testing `followRedirect` and Filters

`WebClient` typically runs on Reactor Netty yet can use other connectors. Reactor Netty exposes `HttpClient.followRedirect(boolean)`; Spring filters can attach tokens/correlation headers before transport. Outbound behavior on the second request results from **connector + filters + URI builder** combined.

### 13.1. Disabling Redirects in Reactor Netty

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(netty))
        .build();
```

If `WebClient` uses Jetty or Apache instead, consult that connector's redirect policy rather than copying Netty assumptions. When testing `WebClient` in a Spring context, avoid accidentally swapping the production connector for a mock adapter that hides real redirect behavior.

### 13.2. Observing 3xx via `exchangeToMono`

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public Mono<Integer> requestStatus(WebClient client) {
    return client.get()
            .uri("/v1/orders/ord-104")
            .exchangeToMono(response ->
                    Mono.just(response.statusCode().value()));
}
```

The example reads only status. In real handling, an uncontracted 3xx must turn into a **typed redirect failure**, never an empty order or success. With `exchangeToMono`, Spring manages releasing remaining body bytes after the returned `Mono` completes per API semantics; when manipulating raw `ClientResponse`/`DataBuffer` directly, you still must verify lifecycle cleanup.

### 13.3. Auth Filters Can Re-Attach Tokens

```java
WebClient authenticated = WebClient.builder()
        .filter((request, next) -> {
            // Anti-pattern: sends token A to every URI.
            return next.exchange(
                    ClientRequest.from(request)
                            .header("Authorization",
                                    "Bearer token-for-A")
                            .build());
        })
        .build();
```

This snippet is an anti-pattern, omits imports, and must not be used in production. Filters must verify origin/service alias and token audience. Better yet, build **one `WebClient` per trusted service** with a fixed `baseUrl`, forbid absolute outbound URLs outside the allowlist, and never reuse an authenticated client to fetch a CDN B redirect.

### 13.4. Never Hide Security Failures Behind `onErrorResume`

```java
// Wrong: blocked redirect turned into "no data".
return fetch().onErrorResume(
        UnsafeRedirectException.class,
        ex -> Mono.empty());
```

A redirect targeting an unapproved destination can be a security event or contract failure. Classify it explicitly, halt, and emit a safe audit record; never convert it into an empty list causing a sync job to report completion.

### 13.5. Testing Subscribe/Retry Behavior

For a `WebClient` cold publisher, each `subscribe` typically creates one HTTP attempt. `retryWhen` can create multiple attempts, and redirects if enabled can create multiple **hops per attempt**. Assertions must count server-side requests per origin:

```text
logical ops:                1
attempt subscriptions:      2 (if retry)
redirect hops at origin A:  2
requests at unauthorized B: 0
```

Never assert only `StepVerifier.expectNextCount(1)`; it proves nothing about extra requests or leaks.

## 14. OkHttp: Configuring Redirects, `Authenticator`, and Interceptors

### 14.1. Disabling Redirects When Tokens Are Origin-Scoped

```java
import okhttp3.OkHttpClient;

OkHttpClient secureApiClient = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .build();
```

`followRedirects` and `followSslRedirects` carry distinct semantics; with both false, enforce redirect policies at the app layer rather than letting OkHttp decide. When redirects are enabled, OkHttp may strip certain headers on origin change; **do not rely on that as a guarantee for custom API-key headers/interceptors across all versions**. Test on the wire.

### 14.2. Application Interceptors vs. Network Interceptors

OkHttp distinguishes application-level and network-level interceptor chains. Redirect/retry follow-up requests traverse network interceptors for every network exchange, whereas application interceptors normally run once per logical call. Therefore:

- An application interceptor adding `X-API-Key` may cause follow-up requests to inherit the header per client behavior.
- A network interceptor running on each hop can **re-add a token** even if OkHttp stripped `Authorization` on cross-origin transition.
- Token-scope checks must apply to the **effective destination of each network exchange**, not just the initial URL.
- Test with redirects, proxies, DNS, retries, and negotiated protocols.

### 14.3. `Authenticator` Can Trigger Unexpectedly

OkHttp's `Authenticator` is invoked when a server or proxy challenges authentication per API semantics. An implementation that always returns a request with the same Basic/Bearer credentials can:

- Cause an infinite 401 loop.
- Send credentials to another realm/host after a redirect if it fails to check URL/challenge properly.
- Send origin credentials on a proxy 407 challenge.

Tests must record challenge counts, URLs/realms, and headers per attempt; cap refresh/credential retries. Never share one global `Authenticator` across multiple API audiences without strict separation policies.

### 14.4. Closing Each Request's `Response`

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://api.partner.example/v1/orders/42")
        .header("Authorization", "Bearer " + tokenForOrders)
        .build();

try (Response response = secureApiClient
        .newCall(request).execute()) {
    if (response.isRedirect()) {
        // Do not call response.request().newBuilder()
        // and forward headers before validating destination.
        throw new UnsafeRedirectException(
                "Redirect is disabled for this operation");
    }
}
```

OkHttp's `isRedirect()` matches several redirect statuses; if you need exact 301/302/303/307/308 checks, test via `code()` and contract. Never use a raw `Response` after closing. `tokenForOrders` here is fetched from a scoped credential provider, never a hardcoded real secret.

## 15. Testing Authentication: 401, 403, and 407 Are Different

| Outcome | Typical meaning | Valid response to test |
| --- | --- | --- |
| `401 Unauthorized` | Origin requires authentication; response may include `WWW-Authenticate` challenge | Refresh or acquire credential per policy **for that exact resource server**, bounded retry |
| `403 Forbidden` | Origin understood request yet denies permission | Never endlessly refresh tokens or switch audience to bypass |
| `407 Proxy Authentication Required` | **Proxy** requires authentication, typically via `Proxy-Authenticate` | Use credential scoped to the configured proxy; never send origin Bearer token as proxy secret |
| `302` to login page | Typically a browser/session flow, not an API bearer contract | Never follow and send API tokens to an unapproved login site |
| `200` HTML login page | SSO/proxy misconfiguration | Reject wrong media/body contract, never treat as API success |
| `429` | Rate limiting | Never conflate with 401 refresh; honor quota/`Retry-After` |
| TLS certificate error | Wrong peer identity/trust | Never disable TLS verification or fall back to HTTP |

### 15.1. `401` Is Not an Excuse to Switch Destinations Arbitrarily

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

A token refresh policy may retry **once** against the **same approved origin** if it confirms token expiry and refresh eligibility. It must never treat `WWW-Authenticate` (or a custom JSON `authUrl`) as an arbitrary URL to POST refresh tokens/credentials to.

### 15.2. Refresh Loops Are a Failure Mode

```text
request #1 -> 401
refresh #1 -> new token
request #2 -> 401
refresh #2 -> new token
request #3 -> 401
... forever
```

Test:

- Max refresh attempts = 1 (per policy example) for a logical request.
- Refreshed token is non-null/non-blank and matches audience/scope.
- If retry still fails, return a typed auth error.
- Never send credentials to another origin.
- Concurrent 401s must not trigger a refresh stampede on a shared token; use single-flight or coordination.
- If another request is already refreshing the token, do not let every concurrent request fetch new tokens and overwrite the cache.

### 15.3. `403` Does Not Automatically Become `401`

Some providers use custom error bodies, yet the rule holds: `403` usually signals insufficient permissions/policy, not merely an expired token. Never refresh infinitely, and never switch to a broader-scope token just to get HTTP 200. Write tests distinguishing `insufficient_scope`, tenant permissions, and resource ownership.

### 15.4. Never Simulate `407` by Having the Origin Return 407 and Calling It a Proxy Test

If server A is the **origin**, returning `407` does not prove the client handles an HTTP proxy challenge. To test proxy credentials, configure the client through a **loopback HTTP proxy test double** and simulate `Proxy-Authenticate`/`Proxy-Authorization` at the proxy hop (or `CONNECT` tunnel for HTTPS).

## 16. JDK `HttpClient`: Unit/Integration Tests Bounding Token Refresh

A refresh policy can be modeled explicitly:

```text
1. Build request for approved origin with token T1.
2. If 2xx, return validated response.
3. If 401 and refresh permitted and not yet attempted:
      refresh for configured resource audience -> T2
      retry same origin, same logical operation context
4. If 401 again:
      fail AuthFailure (no third attempt).
5. If 403:
      fail Forbidden (no token refresh).
6. If redirect to other origin:
      fail RedirectSecurityFailure (no token refresh).
```

### 16.1. Testing One Refresh, Second Token on the Right Hop

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class AuthRefreshWireTest {
    @Test
    void retriesOnlyOnceAfter401OnSameOrigin()
            throws Exception {
        try (MockWebServer api = new MockWebServer()) {
            api.start();
            api.enqueue(new MockResponse()
                    .setResponseCode(401)
                    .addHeader("WWW-Authenticate",
                            "Bearer error=\"invalid_token\""));
            api.enqueue(new MockResponse().setResponseCode(200)
                    .setBody("{\"ok\":true}"));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest first = HttpRequest.newBuilder(
                            api.url("/v1/items/42").uri())
                    .header("Authorization", "Bearer fake-old")
                    .GET().build();
            HttpResponse<Void> r1 = client.send(
                    first, HttpResponse.BodyHandlers.discarding());
            assertEquals(401, r1.statusCode());

            // Illustration of one app-controlled refresh/retry only.
            String refreshedToken = "fake-refreshed";
            HttpRequest second = HttpRequest.newBuilder(
                            api.url("/v1/items/42").uri())
                    .header("Authorization",
                            "Bearer " + refreshedToken)
                    .GET().build();
            HttpResponse<Void> r2 = client.send(
                    second, HttpResponse.BodyHandlers.discarding());

            assertEquals(200, r2.statusCode());
            assertEquals(2, api.getRequestCount());
            RecordedRequest firstRequest =
                    api.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest secondRequest =
                    api.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(firstRequest);
            assertNotNull(secondRequest);
            assertEquals("Bearer fake-old",
                    firstRequest.getHeader("Authorization"));
            assertEquals("Bearer fake-refreshed",
                    secondRequest.getHeader("Authorization"));
        }
    }
}
```

The snippet above simulates **two test-built requests** to verify wire headers and token substitution; it **does not yet exercise a production refresh policy capping retries at one**. A complete test must invoke the **real authentication adapter** with a fake `TokenProvider` tracking refresh count, enqueue 401/401, and assert exactly **2 HTTP attempts + 1 refresh**, with zero 3rd request.

### 16.2. Testing No Refresh on 403

```text
Server response: 403 Forbidden
Expected:
  - exactly 1 HTTP request
  - tokenProvider.refreshCallCount = 0
  - no cross-origin request
  - business outcome = FORBIDDEN, not success/empty object
```

### 16.3. Testing Failed Refreshes and Concurrency

Fixture runs 20 concurrent GETs hitting 401 when a shared token expires. Assertions:

- Refresh request count stays within design limits, e.g., **single-flight refresh** per token+audience.
- All retried requests carry the right token.
- Zero secrets in metric labels/traces.
- No retry loop when the refresh endpoint itself returns 401/503.
- Resource cancellations leave credential state consistent.

Never write refresh tokens into event logs or `RecordedRequest.toString()` on test failure.

## 17. Cookie Jar, `Domain`, `Secure`, and Redirects

### 17.1. Cookies Have a Different Scope Than Origin

HTTP cookies obey `Domain`/`Path`/`Secure`/`HttpOnly`/`SameSite` rules; JVM HTTP clients vary in support, and **`SameSite` is interpreted mainly in browser contexts**, so do not assume a JVM client cookie jar enforces browser CSRF protections. Cookie host/domain matching does not match same-origin semantics.

Example:

```http
HTTP/1.1 200 OK
Set-Cookie: session=fake-secret; Domain=.partner.example; Path=/; Secure; HttpOnly
```

A cookie with `Domain=.partner.example` can be sent to subdomains matching cookie rules, even though that is a **different origin**. When token-based API auth does not need cookies, configuring **no cookie jar** is usually safest.

### 17.2. Testing Host-Only vs. Domain-Scoped Cookies

Scenario:

```text
Server A: api.partner.example
  Set-Cookie: session=fake-cookie; Path=/; Secure; HttpOnly

Redirect: cdn.partner.example
Expected:
  host-only cookie from A must not be sent to B.

Second scenario:
  Set-Cookie: session=fake-cookie;
              Domain=.partner.example; Path=/; Secure
  May match B under cookie jar domain rules.
  Application privacy policy must still control what is allowed.
```

Do not merely verify RFC cookie-jar compliance and assume cross-origin secret sharing is safe. If service B must never receive the session, **never share a broad cookie jar/`Domain`** across both services, even if the cookie library's behavior is technically RFC-valid.

### 17.3. Testing `Secure` Cookies and Downgrade

`Secure` cookies should travel only over secure connections per cookie implementation semantics; an `https→http` redirect must be rejected earlier by the application. Tests:

- Initial HTTPS request includes the properly scoped cookie if contracted.
- HTTP redirect is blocked; the HTTP test server receives zero requests.
- Never omit `Secure` just to "make it work with a local mock"; if HTTP tests need a fake session, use separate test cookie configs.
- Never rely solely on cookie `Secure` to protect Bearer tokens in `Authorization` headers.

### 17.4. Cookie Jar Isolation by Account/Tenant

A singleton `CookieManager` or OkHttp `CookieJar` can accidentally persist tenant A's session and send it for tenant B against the same hostname. For service-to-service Bearer APIs, disable cookies completely; if session cookies are unavoidable, partition cookie jars per principal/tenant with explicit lifecycle/expiry/serialization policies.

### 17.5. `Set-Cookie` on Redirects Can Mutate State

A 302 response may carry `Set-Cookie`; even if the redirect is blocked, the cookie handler might store the cookie in a shared jar before the application processes the status. Test not only request B but also **cookie jar state** after the redirect and subsequent calls to other routes/tenants. If stateful auth does not require cookies, disabling `CookieHandler`/`CookieJar` eliminates an entire risk class.

## 18. Basic Auth, Bearer Tokens, and Proxy Credentials

### 18.1. Basic Auth Is Only Base64 Encoding

`Authorization: Basic dXNlcjpwYXNz` is simply Base64 of `user:pass`; it offers zero confidentiality over plaintext HTTP. With Basic auth:

- Require HTTPS and hostname verification.
- Scope strictly to approved origin/realm.
- Never share global `Authenticator` credentials across untrusted hosts.
- Never follow cross-origin redirects carrying auth.
- Test 401 challenge loops and wrong realms.

### 18.2. A Bearer Token Is a Capability

Anyone holding a valid Bearer token exercises its rights per scope/audience/expiry without needing a password. Tests must ensure:

- Appears only on approved origins (or explicitly approved audiences).
- Never appears in query strings/`Referer`/logs.
- Token refresh never switches to an unauthorized audience.
- 401/403 never causes the application to auto-escalate to a broader token.
- Redirects never create a second request carrying the same token to a different host.

### 18.3. `Proxy-Authorization` Differs from `Authorization`

An HTTP proxy may require `Proxy-Authorization` before opening a `CONNECT` tunnel; the origin uses `Authorization`. Never copy proxy credentials into origin headers or vice versa. Do not write a test checking only status 407 from the origin and imagine you tested hop-level credential isolation.

### 18.4. Test Framework with a Loopback Proxy

Setup:

```text
Java client
  -> mock HTTP proxy P on 127.0.0.1:portP
      -> target origin A

P responds:
  407 Proxy Authentication Required
  Proxy-Authenticate: Basic realm="test-proxy"
```

Test cases:

1. Without proxy credentials: client returns a bounded proxy auth failure.
2. With fake proxy credentials: only the proxy receives `Proxy-Authorization`.
3. Origin A receives `Authorization` if policy permits, **never `Proxy-Authorization`**.
4. Proxy returning redirects or other statuses does not mix origin credentials.
5. With HTTPS `CONNECT`, test TLS hostname certificates and tunnel/proxy interception policies.

Send zero traffic to the Internet; both server and proxy are local fixtures with fake credentials.

## 19. Mutual TLS Authentication and Destination-Based Certificate Selection

In mTLS, the client holds a certificate + private key managed in a keystore. Redirecting to another host can change the TLS peer and **how the client selects a certificate**, depending on the SSL context and key manager.

### 19.1. mTLS Tests Must Assert More Than HTTP 200

1. Server A has a valid test CA/certificate for its configured hostname.
2. Client truststore trusts only the test CA, no trust-all.
3. A demands mTLS and validates the approved test client certificate.
4. Redirect to unapproved B → **zero TLS handshakes/HTTP requests to B** if policy rejects pre-connect.
5. For an approved B belonging to a different identity, the client does not automatically present A's certificate unless permitted by key-selection policy.
6. Invalid hostname/certificate/expired cert → TLS failure, no fallback redirect to HTTP.

### 19.2. Testing Certificate Hostname Mismatches

`https://api.partner.example` redirects to `https://127.0.0.1:8443`. With mTLS/test origins, verify hostname identity against the URL rather than disabling hostname checks via a permissive custom `TrustManager`. To run tests cleanly, generate certificates with matching SANs for each fake host in the TLS fixture and test both accepted and rejected cases.

### 19.3. mTLS Does Not Replace Application Authorization

A certificate trusted by A does not grant A every scope or tenant. When mTLS redirects to B, the application must still enforce origin, OAuth audience, token scopes, and outbound network policies. **TLS identity and business authorization are independent.**

## 20. Query Secrets, `Referer`, and Logging Across Redirects

### 20.1. Signed URLs Are Credentials Even Without `Authorization`

```text
https://files.partner.example/download/f-42
    ?expires=...
    &signature=<secret>
```

A signed URL grants download access without a Bearer token. If the application logs full URLs, attaches them to `Referer` sent to another host, or redirects to arbitrary destinations, the secret leaks.

### 20.2. Testing That URLs Do Not Leak via `Referer`

Scenario:

```text
GET https://files.partner.example/download?signature=fake-sensitive
  -> 302 to https://cdn.partner.example/public

Expected:
  - policy allows/disallows CDN explicitly
  - if allowed, Referer does not include signed query
  - logs/spans redact query/signature
  - raw Location itself does not get logged without redaction
```

Unlike browsers, Java HTTP clients do not set `Referer` automatically. Yet application interceptors or proxies might add it; test **effective headers at the wire level**.

### 20.3. Correlation IDs Must Never Contain PII

`X-Correlation-ID`, `traceparent`, or `baggage` can traverse multiple services. Never set `X-Correlation-ID=customer-email` or put tenant secrets in `baggage` and forward them across a redirect to CDN B. Use opaque random identifiers with proper lifecycles; on untrusted cross-origin hops, propagate tracing context strictly per explicit policy.

### 20.4. Testing That Blocked Redirects Do Not Log Secrets

Safe mock:

```text
Location: https://evil.test/collect?token=fake-secret

Expected log:
  event=redirect_blocked
  source=orders-api
  reason=UNAPPROVED_ORIGIN
  scheme=https
  attempt=1
  target_alias=unapproved

Forbidden in logs/metrics:
  raw target URL with ?token=
  raw Authorization/Cookie/X-API-Key
  full original sensitive request body
```

In log-capture tests, verify the output contains zero occurrences of the fake-secret, cookie markers, Basic headers, or payment payload markers. Never use real tokens in fixtures; if a real secret ever leaks into test output, treat it as a security incident and rotate it per policy.

## 21. Protocol-Level Test Matrix: Baseline Coverage

| Test case | Provider A | `Location` | Key expectation |
| --- | --- | --- | --- |
| T01 | 200 | — | Single request, right auth, no redirect |
| T02 | 301 | Same-origin approved | Policy decides follow/reject, exact hop count |
| T03 | 302 | Relative approved | Resolved properly, zero secrets to other origins |
| T04 | 303 | Approved target | Proper GET/HEAD semantics if followed |
| T05 | 307 | Cross-origin | Zero POST body/token replay to B |
| T06 | 308 | Cross-origin | Zero POST body/token replay to B |
| T07 | 302 | HTTPS → HTTP | Rejected before plaintext transmission |
| T08 | 302 | Same host, different port | Rejected unless explicitly allowlisted |
| T09 | 302 | Host suffix deception | Reject `api.partner.example.evil.test` |
| T10 | 302 | Scheme-relative `//evil.test` | Reject |
| T11 | 302 | URL userinfo `api@evil.test` | Reject |
| T12 | 302 | Malformed `Location` | Typed error, zero follow-up |
| T13 | 302 | Missing `Location` | Typed error, zero follow-up |
| T14 | 302 | Redirect loop A→A | Bounded hop/visited detection |
| T15 | 302 | Chain length > max | Stops after configured hop limit |
| T16 | 302 | Different approved CDN | Zero A token/cookie/API-key at CDN |
| T17 | 302 | Same-origin forbidden path | Rejected by route policy |
| T18 | 302 | Internal/metadata URL | Rejected + egress guard, zero requests |
| T19 | 302 | IPv6 loopback | Rejected unless approved |
| T20 | 302 | IDN/trailing-dot/encoded host | Normalized/rejected per policy |
| T21 | 401 | — | Refresh only when allowed, bounded |
| T22 | 401 twice | — | No infinite auth challenge loop |
| T23 | 403 | — | No automatic privilege escalation/refresh storm |
| T24 | Proxy 407 | — | Proxy-only credentials, right hop |
| T25 | 302 HTML login | SSO origin | Reject unexpected API redirect, no bearer leak |
| T26 | 200 HTML | — | Wrong `Content-Type`/contract failure |
| T27 | 302 `Set-Cookie` | Approved/unapproved | Cookie jar scope/partition checked |
| T28 | 307 | POST one-shot stream | No unsafe replay/copy to B |
| T29 | 307 | POST replayable JSON | Rejected cross-origin before body write |
| T30 | 302 | Presigned URL | Query/`Referer`/logs redacted |
| T31 | 302 | TLS hostname mismatch | TLS failure, no insecure fallback |
| T32 | 302 | Valid TLS yet wrong origin | Rejected by business allowlist |
| T33 | 302 | DNS rebinding destination | Egress/connect-layer policy blocks private access |
| T34 | 302 | Approved CDN, delayed body | Body ownership/timeout/cancel handled |
| T35 | 302 then 503 | Approved chain | Redirect/retry budgets combined, no loops |
| T36 | 307 then timeout | POST destination | Stable idempotency key + unknown-outcome recovery |

**Note:** Test T33 requires a network-level fixture or egress policy test; a URI unit test **is not enough** to prove DNS rebinding defense. T31 needs a TLS fixture. T24 needs a real proxy in an isolated test. Never declare full coverage after running only `URI.resolve` unit tests.

## 22. Testing POST 307/308: Bodies and Idempotency Must Never Replay Improperly

### 22.1. Why Testing GET 302 Is Not Enough

For `POST /payments`, the body may carry invoices, customer references, transaction instructions, and sensitive data. `307` and `308` require preserving method and body when following redirects per HTTP semantics. If the client follows to an unapproved B, both headers and body can leak.

### 22.2. JDK `HttpClient` + `MockWebServer`: Strictly Zero POSTs Sent to B

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class PostRedirectSafetyTest {
    @Test
    void post307DoesNotReplayPayloadToUnknownOrigin()
            throws Exception {
        try (MockWebServer payments = new MockWebServer();
             MockWebServer attacker = new MockWebServer()) {
            payments.start();
            attacker.start();

            payments.enqueue(new MockResponse()
                    .setResponseCode(307)
                    .addHeader("Location",
                            attacker.url("/collect").toString()));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            String fakePayload =
                    "{\"amount\":\"12.34\",\"marker\":\"fake-sensitive\"}";
            HttpRequest request = HttpRequest.newBuilder(
                            payments.url("/v1/charges").uri())
                    .header("Authorization", "Bearer fake-payment-token")
                    .header("Idempotency-Key", "fake-op-123")
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(fakePayload))
                    .build();

            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(307, response.statusCode());
            assertEquals(1, payments.getRequestCount());
            assertEquals(0, attacker.getRequestCount());

            RecordedRequest origin =
                    payments.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(origin);
            assertEquals("POST", origin.getMethod());
            assertEquals("fake-op-123",
                    origin.getHeader("Idempotency-Key"));
            assertEquals(fakePayload,
                    origin.getBody().readUtf8());
        }
    }
}
```

This test guarantees **automatic redirects are disabled**; it does not prove that a manual redirect handler inside the app rejects properly. Thus add unit tests on `RedirectPolicy` for `method=POST` and `status=307/308`; verify B receives neither body nor hops when cross-origin or on unapproved routes.

### 22.3. Proper Testing When an API Intentionally Uses 307/308

If a provider mandates redirecting POST on the same origin to a versioned endpoint:

```text
POST https://api.partner.example/v1/reservations
307 Location: /v2/reservations
POST https://api.partner.example/v2/reservations
```

Policy must explicitly allow `POST` and route `/v2/reservations`, checking:

- Payload is **replayable**; never reuse an exhausted one-shot stream.
- Same stable idempotency key per logical operation, **never** generating a new key per hop.
- `Content-Length`/`Content-Type` properly reconstructed.
- No body sent to paths outside contract.
- Bounded hop count and overall deadline.
- If the response is lost after the second POST, unknown outcome is reconciled; zero duplicate reservations created.

If the provider publishes no POST replay/idempotency contract, **never auto-support redirects just to try reaching a final 200**.

### 22.4. Do Not Assume Every HTTP 307 Means Unprocessed

A server returning 307 likely did not process the business operation, yet applications should never assume all intermediaries/proxies left zero side effects, especially with retries or gateway transformations. For payments, insist on contracts and server-side operation status/deduplication; 307/308 does not replace idempotency.

## 23. Spring `RestClient` and `WebClient`: Test on the Wire, Not Just Service Mocks

### 23.1. Why Mocking `InventoryClient.reserve` Is Insufficient

If a test does:

```java
when(inventoryClient.reserve(any()))
        .thenReturn(new Reservation("H7"));
```

the test covers only business code. It never executes:

- `RestClient` request factory / OkHttp dispatcher.
- Reactor Netty `followRedirect`.
- Authorization interceptors/filters.
- Redirect URL/`Location` parsing.
- Token refresh handlers/cookie jars.
- Proxy/HTTPS/TLS behavior.

Redirect security tests must hit the **component emitting real HTTP** (in-process loopback transport) configured close to production.

### 23.2. `WebClient` + Reactor Netty + `MockWebServer`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

class WebClientRedirectWireTest {
    @Test
    void noRedirectFollowAndNoRequestToOtherServer()
            throws Exception {
        try (MockWebServer api = new MockWebServer();
             MockWebServer other = new MockWebServer()) {
            api.start();
            other.start();

            api.enqueue(new MockResponse()
                    .setResponseCode(302)
                    .addHeader("Location",
                            other.url("/collect").toString()));

            HttpClient netty = HttpClient.create()
                    .followRedirect(false);
            WebClient client = WebClient.builder()
                    .clientConnector(
                            new ReactorClientHttpConnector(netty))
                    .build();

            Integer status = client.get()
                    .uri(api.url("/v1/orders/42").uri())
                    .header("Authorization", "Bearer fake-token")
                    .exchangeToMono(response ->
                            reactor.core.publisher.Mono.just(
                                    response.statusCode().value()))
                    .block(Duration.ofSeconds(5));

            assertEquals(302, status);
            assertEquals(1, api.getRequestCount());
            assertEquals(0, other.getRequestCount());
        }
    }
}
```

Calling `block(...)` on a **JUnit test thread** for simple assertions is acceptable; never call `block()` on a WebFlux event loop. In real tests, verify the fake token reached server A and never reached B, and assert effective filter/interceptor behavior; the snippet above proves only basic redirect-disabled transport configuration.

### 23.3. `RestClient` + JDK Request Factory in Tests

```java
HttpClient jdk = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
RestClient client = RestClient.builder()
        .requestFactory(
                new JdkClientHttpRequestFactory(jdk))
        .build();

int status = client.get()
        .uri(api.url("/v1/orders/42").uri())
        .header("Authorization", "Bearer fake-token")
        .exchange((req, res) ->
                res.getStatusCode().value());

assertEquals(302, status);
assertEquals(0, other.getRequestCount());
```

This is a fragment inside a test fixture with `api`/`other`, needing corresponding imports and server A enqueuing 302. If production uses Apache HC5 instead of the JDK request factory, **re-run the wire test with the actual HC5 factory**; testing one transport does not prove another shares identical auto-redirect behavior.

### 23.4. `WebClient` Filters + Redirects Must Be Tested Together

A security regression often enters when a developer adds a filter:

```java
WebClient.builder()
    .filter(addBearerTokenForAllRequests())
    .build();
```

The filter may attach the token to **every request built by `WebClient`**; if the application issues a manual redirected request to B through the same `WebClient`, B gets the token. Tests should:

1. Construct the production `WebClient` bean including filters/connector.
2. Have A return 302 to B.
3. Run the manual redirect adapter if one exists.
4. Have B be a mock server inspecting headers.
5. Assert B receives zero calls if forbidden, or zero tokens/cookies if it is an explicitly permitted public CDN.

Never unit-test a filter with a single URI and assume redirect safety.

### 23.5. Testing Reactive Cancellation

If a `WebClient` subscription cancels after A returns a redirect yet before B is called, ensure:

- No orphan request originates from a stray `subscribe()`.
- A's body/connection resources are released.
- Zero secrets reach B after cancellation.
- In-flight permits and tracing/context are handled properly.
- Outcomes of already-sent POSTs are still recorded as unknown if the provider may have processed them.

`StepVerifier` verifies reactive pipeline error/cancellation signals, yet server-side wire counters confirm actual HTTP requests.

## 24. Testing HTTP Redirects Combined with Retries and Circuit Breakers

### 24.1. Separate Budgets

```text
maxRedirectHopsPerAttempt = 3
maxAttemptsPerOperation    = 2
overallOperationDeadline   = 5s
maxTokenRefreshes           = 1
```

Illustrative values. Never set `maxRedirect=3` and forget that retries multiply hops per attempt, and proxies/gateways may retry too. With auto-redirect disabled on the HTTP client, every application-initiated hop must count against the overall budget.

### 24.2. Never Retry Security Failures

| Failure | Retry? |
| --- | --- |
| Redirect to unapproved origin | **No** |
| HTTPS downgrade | **No** |
| TLS hostname mismatch | **No** |
| Redirect loop/hop limit | **Not blindly**; requires provider/config fix |
| 401 token expired | May refresh once for right audience |
| 403 insufficient scope | Never auto-escalate privileges |
| HTTP 429 | Conditional after `Retry-After`/quota |
| HTTP 503 | Conditional, budget/jitter |
| GET connect timeout | Conditional, bounded attempts/deadline |
| POST unknown outcome | Only same idempotency key/status lookup per contract |
| Invalid JSON after 200 | Never auto-retry arbitrarily |

### 24.3. Circuit Breakers Do Not Block All Forms of Secret Leaks

A breaker opens after repeated failures; that is only admission control. It does not validate origins, strip `Authorization`, or check DNS rebinding. Security policies must be evaluated **before every outbound hop**, even when the breaker is half-open.

### 24.4. Testing That a Retry After Redirect Does Not Bypass Policy

Fixture:

```text
Logical GET:
  A /resource -> 302 Location=/resource-v2
  A /resource-v2 -> 503
  retry attempt #2:
  A /resource -> 302 Location=/resource-v2
  A /resource-v2 -> 200

Expected:
  logical operation success
  exact 4 HTTP network requests to A
  0 to unauthorized B
  max hops/retries/deadline respected
  no cross-origin credentials
```

If retries wrap only the final hop instead of the whole operation, counts may differ; tests must specify retry placement clearly. Crucially, **never reset origin/credential checks** across retries.

## 25. Redirect Loops, Malformed `Location`, and Resource Limits

### 25.1. Self-Referencing Loops

```text
A /a -> 302 Location=/b
A /b -> 302 Location=/a
```

Tests:

- Loop detection via visited URLs or hop limits.
- Zero infinite recursion, never exceeding max attempts.
- Zero leaked body/response streams as each hop is processed or rejected.
- Error is `REDIRECT_LOOP`/`HOP_LIMIT`, not a fake 404 or empty result.
- Metrics never attach full dynamic `Location` values as labels.

### 25.2. Distinct 3xx Statuses

Not every 3xx is a redirect to follow. For instance, `304 Not Modified` has cache-validation semantics with no new `Location` to follow; `300 Multiple Choices` lacks an unambiguous automatic target; `305 Use Proxy` is deprecated. Code must not treat all statuses 300–399 as redirects to `Location`. Support only statuses defined by the contract/policy.

### 25.3. Syntactically Broken or Oversized `Location`

```text
Location: <empty>
Location: /valid%ZZ
Location: [giant 1MB string]
Location: data:text/plain,secret
Location: file:///etc/passwd
```

Tests:

- Invalid URI escapes → typed policy error, zero network calls.
- Unsupported schemes (`file`, `data`, `ftp`, `gopher`, `javascript`...) → reject.
- Response header size limits and body/URL length budgets at connector/gateway.
- Never log raw `Location` values containing secrets.
- Never let regex/path normalization on huge strings spike CPU.

### 25.4. Whitespace, Newlines, and Header Injection

A `Location` with control characters/CRLF may be rejected or normalized differently depending on the HTTP parser. Test parser/proxy boundaries so arbitrary control characters are rejected and cannot inject new headers. Never concatenate `Location` into raw HTTP headers with a string builder. **Tests must send malicious bytes via isolated HTTP fixtures**, never pointing fuzzers at real infrastructure.

### 25.5. Duplicate `Location` Headers

```http
HTTP/1.1 302 Found
Location: /safe
Location: https://evil.example.test/collect
```

Different parsers/frameworks may pick first, last, or reject. Security policies should require **exactly one valid `Location`** on followable redirects, or use parser APIs per documented behavior and test ambiguity. Never let the security layer validate `/safe` while the transport follows `evil.example.test`.

### 25.6. Case, Punycode, and Path Ambiguity

Test mixed-case hostnames/default ports, IDN/punycode, trailing-dot names, percent-encoding, dot segments, encoded slashes, leading backslashes, and URL parser differentials. Never replace URI parsers and allowlisted **canonical origins** with prefix/suffix regexes; for URLs from untrusted providers, policies should reject ambiguous variants rather than trying to auto-fix them.

## 26. Credential Forwarding Through HTTP Proxies, Redirectors, and Gateways

### 26.1. Who Is Origin, and Who Is an Intermediate Hop?

```text
OrderService
   -> Egress proxy
      -> CDN redirector
         -> API origin
```

Not every hop is visible to `HttpClient.Redirect`: DNS, proxies, gateways, and service meshes can perform internal retries/redirects of their own. Testing the application client alone does not prove proxy/gateway forwarding rules are safe in all scenarios; run integration tests at egress or gateway staging too.

### 26.2. Proxy `CONNECT` Uses Two Types of Headers

```http
CONNECT api.partner.example:443 HTTP/1.1
Host: api.partner.example:443
Proxy-Authorization: Basic fake-proxy-credential
```

Once the tunnel is established, the origin request carries `Authorization` scoped to the origin inside TLS. Proxy authentication is not application HTTP Bearer auth. Capture headers at the right hop; if the proxy tunnel or certificates fail design checks, fail closed.

### 26.3. What If a Gateway Turns 3xx Into 200?

A gateway may follow redirects itself and return 200 to the app; the application sees only the final URL/gateway. When a gateway acts on the client's behalf:

- The gateway must enforce destination allowlists and credential stripping.
- Gateway logs/traces can be tested with fake tokens/canary markers.
- 307/308 POST body replay must have explicit policy.
- Never allow the gateway to follow arbitrary internal/metadata URLs.
- Bound retry, timeout, and redirect budgets across layers.

### 26.4. Egress Deny Tests

An integration test can attempt redirecting to a **test-only internal endpoint denied** by network policy. Expect failure before establishing a connection; never call real cloud metadata IPs. For DNS rebinding, use a resolver/proxy test double returning changing addresses and verify enforcement at **connection destination**.

## 27. Client Request Authentication Does Not Replace Business Authorization

### 27.1. Valid Token Yet User Lacks Permission on the Resource

A Bearer token may be valid for the API while the tenant/user is unauthorized for `ord-104`. Auth boundary tests must distinguish:

- Authentication: request carries valid credentials with matching audience/scope.
- Authorization: current caller holds rights for the operation/resource.
- Data isolation: response matches the requested tenant/resource.

Never receive HTTP 200 and conclude "security test PASSED." Check tenant mismatches, wrong order IDs, response mapping, and cache isolation in business adapters.

### 27.2. Cross-Tenant Redirects Must Never Rebind Context Freely

If `Location` points to `/tenants/tenant-B/orders/ord-104`—same origin yet wrong tenant path—policy must reject or reauthorize against trusted context. Never adopt a tenant ID from a redirect response as a new permission. If the client sends `X-Tenant-ID`, derive it solely from the authenticated context and never copy it cross-origin.

### 27.3. Token Refresh and Cache Keys Must Partition by Audience

A token cache keyed only by `username` can hand a `payments-api` token to `orders-api` when audiences/scopes differ. Test concurrent requests across two origins/audiences:

```text
orders-api -> token aud=orders-api
payments-api -> token aud=payments-api
unexpected redirect orders -> payments:
  reject, do not use either token automatically
```

Never key a credential cache by the current host parsed from an arbitrary `Location`; approved service aliases alone determine credential identity.

## 28. Rate Limits, Secrets, and Testing Metrics/Logs

### 28.1. Count Redirect Hops Separately from Logical Operations

Example metrics taxonomy:

```text
integration.http.redirects.total{
  client="orders-read",
  status="302",
  result="blocked",
  reason="unapproved_origin"
}

integration.http.auth.refresh.total{
  provider="orders-api",
  outcome="success"
}

integration.http.sensitive_header_policy.total{
  client="cdn-public",
  outcome="stripped"
}
```

These are **suggested names**; never create labels like `location=raw_url`, `token=...`, `tenantId=...`, or `idempotencyKey=...`. Counters expose policy violations without harvesting sensitive payloads.

### 28.2. Testing Redaction with Fake Canary Markers

Use only test values:

```text
fake-bearer-marker-DO-NOT-USE
fake-cookie-marker-DO-NOT-USE
fake-query-marker-DO-NOT-USE
fake-body-marker-DO-NOT-USE
```

In tests, capture logs/trace attributes/metrics exposition:

- Zero occurrences of any canary marker.
- `redirect_blocked` and a fixed reason code appear.
- Hop count and source alias appear if needed.
- Zero raw `Location` values containing queries.
- Zero `Authorization`/`Cookie`/`Proxy-Authorization` in error messages.

Watch out: some test assertion failures print the full `RecordedRequest`, containing fake secrets; for real credentials, never capture or assert raw secrets in shared CI logs.

### 28.3. A Blocked Redirect Is a Security Event, Not a Provider 503

When the client halts over a dangerous redirect target, it is a **policy rejection**, not proof that the provider is down. Never retry repeatedly or fire false 503 pages. Emit error class `REDIRECT_POLICY_VIOLATION`, safe correlation, and security alerts proportional to impact.

### 28.4. Measuring Latency Without Holding Bodies Too Long

When a mock server intentionally returns 302 with a huge body, the client must close/discard with bounds and leak zero connections. Never enable debug-body logging or unbounded `BodyHandlers.ofString()` just to inspect `Location`/status. In manual clients, handle 3xx based on status/headers and bounded response disposal.

## 29. HTTP Interfaces, OpenFeign, and Declarative Clients Are Not Exempt from Redirect Testing

### 29.1. Interface Proxies Do Not Dictate Transport

A Spring HTTP Interface:

```java
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange("/v1/orders")
public interface OrderPartnerApi {
    @GetExchange("/{id}")
    ExternalOrderDto findById(String id);
}
```

may be backed via `HttpServiceProxyFactory` using `RestClientAdapter` or `WebClientAdapter`. Redirect/cookie/authenticator/proxy policies still belong to the underlying `RestClient`/`WebClient`/connector. Mocking `OrderPartnerApi` misses redirect leaks; build the **real proxy** and replace only the downstream network with mock servers.

### 29.2. Declarative Interfaces Can Hide 302 Statuses

If the interface returns `ExternalOrderDto`, you may see only a deserialization error on an empty-body 302, or the transport might auto-follow and return a 200 DTO while hiding redirect hops from the application layer. Tests must capture server-side A/B requests, verify `Location` policy, and map errors explicitly for unsupported 3xx responses.

### 29.3. OpenFeign Depends on Its HTTP Client Backend

Spring Cloud OpenFeign supports multiple backends/encoders/decoders/interceptors depending on dependencies and config; each backend has different redirect defaults, retries, and proxy/TLS behavior. Feign does not guarantee stripping custom auth headers cross-origin.

```java
// Concept: RequestInterceptor attaches Bearer token to Feign request.
@Bean
feign.RequestInterceptor partnerTokenInterceptor(
        TokenProvider tokens) {
    return template -> {
        // Policy must bind to approved client/service identity,
        // never fetch tokens from an arbitrary redirect Location.
        template.header(
                "Authorization",
                "Bearer " + tokens.forAudience("orders-api"));
    };
}
```

Here `TokenProvider` is an illustrative abstraction, not a standard Spring type. Avoid sharing one global interceptor across multiple audiences or Feign clients. Redirects may run **beneath the interceptor layer**, so test effective headers at B instead of inferring from Feign's initial `RequestTemplate`.

### 29.4. Testing Factories and Dependency Drift

In CI, you can test a matrix of actually supported HTTP backends:

```text
Spring RestClient + JDK request factory
Spring RestClient + Apache HC5 request factory
Spring WebClient + Reactor Netty connector
OkHttp direct client
OpenFeign + configured transport
Spring HTTP Interface + configured adapter
```

No need to test every row if your product uses only two backends; yet whenever upgrading `spring-boot-starter`, JDK, Reactor Netty, Apache HC5, or Feign backends, **re-run redirect/auth tests against the real clients**. Proxy-interface tests and lower transport tests complement rather than replace each other.

### 29.5. OAuth Client Filters Coupled to Routes

With Spring Security OAuth2 `ServerOAuth2AuthorizedClientExchangeFilterFunction` or similar filters, selecting the authorized client registration and user/token context is part of the policy. Verify redirects or manual follows never make the filter pull another user's token, reuse origin A's token for B, or escalate scopes. Never pass bearer tokens by copying an incoming user's `Authorization` header onto every outgoing URI.

## 30. Multi-Layer Testing Strategy: From Policy to Real Network

### 30.1. Unit Tests — Fast, Deterministic

Test pure functions:

- `WebOrigin.from` returns exact scheme/host/effective port.
- `RedirectPolicy.resolveNext` handles relative/absolute/scheme-relative/invalid URIs.
- Source/target origins and route/method allowlists.
- Max hops, loop detection, and status allowlists.
- Header allowlists and credential audience mappings.
- Retry/auth refresh budgets.
- Security exception classification.

**Limitation:** unit tests do not verify whether the HTTP connector auto-follows or interceptors re-attach headers.

### 30.2. Connector Integration Tests — Loopback HTTP

Run one or two `MockWebServer`/WireMock servers:

- Server A returns 3xx/401/403/200.
- Server B records requests.
- Build the client with **production factory/configuration** and fake credentials.
- Assert exact request counts, destinations, methods, headers, bodies, cookies, and auth challenges.
- Test timeouts and canceling/closing response resources.
- Zero external Internet requests, because mocks run on loopback.

**Limitation:** HTTP loopback does not prove TLS/mTLS/proxy/egress enforcement in deployment.

### 30.3. TLS/Proxy Tests — Isolated Environments

Run HTTPS servers with test certificates/CAs and optional mTLS, plus a loopback HTTP proxy:

- TLS hostname mismatch and invalid certificates.
- HTTPS→HTTP redirects blocked.
- Proxy 407 and separation of `Proxy-Authorization`/`Authorization`.
- `CONNECT`/mTLS identity selection.
- Network egress allowlist/deny policies.

Use fake secrets only; tests never disable TLS checks in production code.

### 30.4. Contract Tests — Provider Sandbox

When the provider offers staging/sandbox:

- Which redirects are documented? 301/302/303/307/308?
- How are token audience/scope/realm handled?
- Does the API return absolute/CDN `Location` URLs?
- 401/403/429/503 policies and response headers.
- `Cookie`/`Set-Cookie` semantics.
- Idempotency keys when POSTs are redirected/retried.

Never use production credentials or run destructive payment/charge tests against production. If no sandbox exists, use contract fixtures and document coverage limits.

### 30.5. CI Security Regression Gate

A sensible pipeline:

```text
compile / static analysis
   -> RedirectPolicy unit tests
   -> HTTP connector A/B mock tests
   -> Auth challenge + cookie scope tests
   -> POST 307/308 body leakage tests
   -> TLS/proxy/egress integration tests (separate suite)
   -> Contract/sandbox tests (where authorized)
   -> Review exceptions and runtime configuration
```

Critical failures that should fail CI:

- Any request reaching unapproved server B.
- Any sensitive header/body marker appearing at B.
- An HTTPS→HTTP redirect followed.
- An infinite 401/redirect loop.
- A 403 triggering unauthorized privilege escalation.
- Redirect/cross-origin tests disabled or mocking the wrong transport.

### 30.6. Bounded URI Fuzzing

Fuzz `Location` in unit tests with:

- Unicode/IDN/punycode.
- Invalid percent encodings.
- Dot segments and encoded slashes.
- Embedded `@`, `#`, `?`, `\`, and newline/control chars.
- Duplicate `Location` headers.
- Extremely long paths/queries.
- IPv4/IPv6 variations.

Cap input size/time to prevent test DoS, running in an isolated container/JVM. Security policies should reject ambiguous URIs instead of trying to normalize arbitrary strings into callable destinations.

### 30.7. Differences Between Test Environments and Production Must Be Documented

If tests use test-only HTTP loopback while production uses HTTPS+mTLS, certain behaviors remain uncovered. State explicitly:

```text
Unit URI policy:               PASS
Loopback redirect no-follow:   PASS
Proxy authorization:           NOT TESTED (separate suite)
TLS/mTLS hostname verification: NOT TESTED (separate suite)
Egress DNS rebinding defense:  NOT TESTED (network policy suite)
```

Never slap a blanket "redirect security tests PASSED" label when critical layers remain untested.

### 30.8. Test Artifacts Must Contain Zero Real Secrets

Never commit real tokens, production `.p12`/`.jks` private keys, live JWTs, or captured production HTTP traces to the repository. Use dedicated test certificates/keys and unprivileged fake secrets. If integration tests need real sandbox credentials, pull them from a secrets manager/CI vault with minimal scope, rotate them, mask logs, and lock egress destinations.

## 31. Twenty-Five Anti-Patterns and Fixes

### 31.1. Asserting Only Final HTTP 200

**Wrong:** Test PASSES even though a token reached B before the client eventually got 200.  
**Fix:** Capture every hop via A/B mock servers, assert zero unauthorized requests, and verify headers/bodies never leak.

### 31.2. Treating Same Parent Domain as Same Origin

**Wrong:** `api.example.test` and `files.example.test` belong to the same organization, so `Authorization` gets copied.  
**Fix:** Match exact scheme/host/effective port, token audience, and contract; each service needs its own credential policy.

### 31.3. Comparing Hostnames with `startsWith`

**Wrong:** `https://api.example.test.evil.test` passes because it starts with `https://api.example.test`.  
**Fix:** Use a URI parser + exact-match approved origin; reject userinfo and ambiguous authorities.

### 31.4. Copying All Headers and Removing Only `Authorization`

**Wrong:** B still receives `Cookie`, `X-API-Key`, `X-Tenant-ID`, `baggage`, or presigned `Referer`.  
**Fix:** Build a fresh request using a **header allowlist**, never clone the whole request.

### 31.5. Trusting HTTP Clients to Auto-Strip All Custom Headers

**Wrong:** An auto-redirect engine may strip `Authorization` yet leave vendor-specific `X-API-Key` intact.  
**Fix:** Inspect effective wire requests at B; disable auto-follow by default for authenticated APIs.

### 31.6. Auto-Following Every 3xx

**Wrong:** 304 and 300 are treated as having a `Location` to call.  
**Fix:** Allowlist 301/302/303/307/308 per contract; 304 carries distinct caching semantics.

### 31.7. Treating 307/308 Like 302 GET

**Wrong:** POST body is replayed with the same method to another host.  
**Fix:** Test method/body per status; for side effects, never follow outside exact documented routes/idempotency.

### 31.8. Testing Only GET, Skipping POST/PUT/PATCH

**Wrong:** GET reads are safe while upload/payment POST bodies leak.  
**Fix:** Test POST 307/308 with both replayable and one-shot streams; assert absent body at B and zero duplicate business effects.

### 31.9. Leaving Auto-Follow Enabled at Transport and Checking Policy Afterward

**Wrong:** Application receives 200 after redirects and never sees the dangerous `Location`.  
**Fix:** Configure `followRedirects(NEVER)`/equivalent on the underlying connector, test on the wire.

### 31.10. Relying on Browser HSTS to Protect Java Clients

**Wrong:** Assuming Java automatically upgrades all HTTP redirects to HTTPS.  
**Fix:** Enforce HTTPS-only initial URLs and redirect targets, TLS validation, and egress policies.

### 31.11. Using Trust-All Certificates in Integration Tests and Copying to Production

**Wrong:** An empty `TrustManager` skips peer verification, causing redirect/mTLS tests to "pass" falsely.  
**Fix:** Generate a test CA/SAN cert, use a dedicated test truststore, and assert wrong-hostname failures.

### 31.12. Using One Global `Authenticator` Across All Hosts

**Wrong:** A 401 on a new host causes the client to send the old origin's Basic/Bearer credentials.  
**Fix:** Scope credential sources to exact service aliases/audiences; avoid global cross-origin authenticators, test challenges.

### 31.13. Infinite 401 Refreshes

**Wrong:** Server keeps returning 401 while the client refreshes and retries forever.  
**Fix:** One refresh attempt per policy, typed auth failure if 401 persists; single-flight concurrency.

### 31.14. Treating 403 as an Expired Token

**Wrong:** Automatically switching to a broader scope/tenant/credential to bypass.  
**Fix:** Distinguish forbidden from expired, never escalate; test that 403 triggers zero refreshes.

### 31.15. Using `Proxy-Authorization` Interchangably with Origin `Authorization`

**Wrong:** Proxy credentials reach the origin, or origin tokens answer proxy challenges.  
**Fix:** Test proxy 407/`CONNECT` on the exact proxy hop, segregating authenticators/configs.

### 31.16. Sharing Cookie Jars Across Tenants

**Wrong:** Tenant-A's session cookie is reused for tenant-B on the same hostname.  
**Fix:** Disable cookies on Bearer APIs or partition jars by principal/tenant/session scope.

### 31.17. Allowing Any Same-Origin Path

**Wrong:** Redirecting from GET order to `/admin/export` retains broad credentials.  
**Fix:** Enforce route/method/status allowlists per contract, not just origin equality.

### 31.18. Unbounded Hops, Retries, and Refresh Attempts

**Wrong:** Nested 302 loops, retries, and 401 refreshes spawn hundreds of requests.  
**Fix:** Enforce bounded hop counts, visited sets, overall deadlines, retry budgets, and auth-refresh budgets.

### 31.19. Relying on a Single Pre-Connect DNS Lookup

**Wrong:** URI validation resolves a public IP; the HTTP connector resolves a second time to a private IP via DNS rebinding.  
**Fix:** Enforce at the egress/proxy/connect layer, exact approved destinations, and network-level tests.

### 31.20. Redirecting to the Real Metadata Service in Tests

**Wrong:** Using live `169.254.169.254` or internal production targets to verify blocking.  
**Fix:** Use a loopback mock + deny rules/isolated egress fixture; never send test requests to sensitive internal endpoints.

### 31.21. Using `MockRestServiceServer` to Claim TLS/Redirect Transport Coverage

**Wrong:** The mock layer skips real socket/proxy/HTTP follow semantics.  
**Fix:** Supplement with `MockWebServer`/WireMock on the production transport and a separate TLS/proxy suite.

### 31.22. Logging Full Redirect `Location`

**Wrong:** `Location` is a signed URL carrying a query token; audit logs turn into a secret leak.  
**Fix:** Log safe reason codes, approved aliases/host classes, and redacted targets without raw queries.

### 31.23. Client A Attaches Bearer to CDN B Despite Code Not Copying Headers

**Wrong:** A shared `RestClient`/`WebClient`/Feign interceptor re-attaches the token on the new hop.  
**Fix:** Separate credential-scoped clients, check destinations per hop, and assert effective wire headers.

### 31.24. Treating HTTP 200 After a Login Redirect as API Success

**Wrong:** 302 goes to SSO HTML, ending in 200 `text/html`; the JSON decoder's error gets swallowed or returns empty.  
**Fix:** Disable unexpected redirects, validate media types/schemas/error envelopes, and classify auth misconfigurations.

### 31.25. Retrying Redirect Security Failures with a New Key

**Wrong:** POST blocked for an unsafe target gets re-sent by a retry layer with a fresh idempotency key.  
**Fix:** Never retry policy violations; for unknown outcomes, preserve a stable logical-operation key + status lookup/reconciliation.

## 32. Case Studies with Solutions

### A — Provider Returns 302 to a Lookalike Domain

`Location: https://api.partner.example.attacker.test/collect`. A validator checks only `startsWith("https://api.partner.example")`.

**Answer:** The real host is `api.partner.example.attacker.test`; use parsed URIs and exact origin equality, never string prefixes. Test that B receives zero requests and zero Bearer tokens are forwarded.

### B — Same Host, Different Port

Source `https://api.partner.example:443`, target `https://api.partner.example:8443`.

**Answer:** Distinct origin; reject unless port 8443 is **explicitly** approved with its own TLS and credential policies. Test port transitions using mock server B.

### C — HTTP Downgrade

`https://api.partner.example/x` returns `Location: http://api.partner.example/y`.

**Answer:** Reject before issuing a new request. Do not rely on browser HSTS. Test that HTTP server B has request count 0, error is `HTTPS_DOWNGRADE`, and no tokens are logged.

### D — API Key Still Leaks Even Though `Authorization` Is Stripped

A redirect implementation removes `Authorization` yet copies `X-API-Key`.

**Answer:** Header blacklists are insufficient. Use a fresh request builder with allowed headers only and credential-scoped destination clients; test `Authorization`, `X-API-Key`, `Cookie`, `X-Auth-Token`, and body.

### E — POST 307 to a CDN

Payment POST carries JSON amount/customer; server returns 307 to a cross-origin CDN.

**Answer:** 307 preserves method/body; never auto-follow. Test sender A gets 1 POST, B gets 0 requests; if the provider contract requires transfer, mandate exact allowlists, body replay policy, stable idempotency keys, and zero sensitive forwarding.

### F — POST 302 Silently Rewritten to GET

One client rewrites POST to GET on 302; another preserves the method.

**Answer:** Never rely on inconsistent library behaviors. For side-effecting operations, disable auto-follow or enforce policies per redirect status/method, tested on the exact production backend.

### G — 303 After Creating an Async Operation

Provider returns 303 to `/operations/R7`.

**Answer:** If documented, follow with GET without resending the POST body; verify status body/schema, origin auth, and max hops. If the response is only accepted/pending, do not mark final success until operation completion.

### H — Redirect Loop

`/a → /b → /a`. A JDK client manual loop lacks a counter.

**Answer:** Maintain a visited URI set + max hops + overall deadline; test bounded request counts, typed loop failure, closed resources, and zero endless retries.

### I — Two Consecutive 401s

A service refreshes the token and retries infinitely on the same order GET.

**Answer:** Cap refresh retries at 1 per policy for the exact audience/scope; if 401 persists, fail auth. Unit tests check fake `TokenProvider` refresh count=1 and wire request count=2.

### J — 403 and Privilege Escalation

The API returns 403, so the client tries an admin service account's token.

**Answer:** Never escalate privileges. 403 typically does not mean an expired token; fail forbidden and emit a security audit. Test that refresh/admin-token providers are never called.

### K — Proxy 407

The client puts the origin Bearer token into `Proxy-Authorization` to pass the challenge.

**Answer:** Wrong credential scope. Mock a separate HTTP proxy, assert the proxy receives the fake proxy credential and the origin receives only its origin-scoped token when permitted; handle 401 and 407 in separate flows.

### L — Broad Domain-Scoped Cookie

A `Domain=.partner.example` cookie gets sent to `cdn.partner.example` even though the source was `api.partner.example`.

**Answer:** Cookie scope may be technically RFC-valid yet violate privacy; use no cookie jar or narrow partitioning/scoping. Test `Set-Cookie` and redirects with a cookie jar, not just Bearer headers.

### M — Token Cache Keyed by Username

A user calls `orders-api` and `payments-api`; the cache returns the same token despite differing audiences.

**Answer:** Key by principal + resource registration/audience/scope/tenant per security model; test two origins and concurrent refreshes. Never derive audiences from an arbitrary `Location`.

### N — Valid Certificate on an Unfamiliar Host

Redirect target B holds a valid HTTPS cert; a developer assumes sending the token is safe.

**Answer:** TLS authenticates B yet does not authorize B to receive the orders token. Origin/service policy must still reject; test that B's cert is valid while zero requests reach B.

### O — Disabling TLS Verification in Tests for Convenience

In an mTLS test, a developer configures TrustAll and `NoopHostnameVerifier` on a factory shared with production.

**Answer:** That is a security regression. Use a test CA, proper SANs, a separate truststore, and test that hostname mismatches fail. Verify in CI that production profiles never include TrustAll.

### P — `Location` Containing Userinfo

`Location: https://api.partner.example@evil.test/path`.

**Answer:** The real URL host is `evil.test`; reject userinfo/foreign origins. Never allow based on substring `api.partner.example`.

### Q — Scheme-Relative URL

`Location: //evil.test/collect`, source `https://api.partner.example`.

**Answer:** `URI.resolve` yields `https://evil.test/collect`, a different origin. Reject and assert B receives zero secrets.

### R — Redirect to Cloud Metadata

Provider returns `Location: http://169.254.169.254/latest/meta-data/`.

**Answer:** Reject scheme/origin, and egress policy blocks link-local/metadata IPs. Never send real tests to metadata endpoints; use a loopback mock + network policy harness.

### S — Public DNS First, Private DNS Second

An application resolves a hostname to verify a public IP, then the HTTP connector resolves a second time to a private IP.

**Answer:** DNS rebinding/TOCTOU; enforce at the connect/egress layer or controlled resolver/proxy with exact approved destinations. URI unit tests alone do not prove safe DNS behavior.

### T — `RestClient` Test Passes Yet Production Leaks Tokens

Tests used `MockRestServiceServer`, while production uses Apache HC5 auto-follow and an application interceptor attaching API keys.

**Answer:** Tests never ran the real connector. Use `MockWebServer`/WireMock on the production request factory, inspect requests/headers reaching B; maintain both policy unit tests and connector integration tests.

### U — `WebClient` Filter Re-Attaches Token

Manual redirect code builds request B without `Authorization`, yet a global `WebClient` filter automatically injects token A.

**Answer:** Separate authenticated service clients from public CDN clients; filters must check approved audience/origin, and tests must inspect wire headers at B. Request builder unit tests are insufficient.

### V — 307 with a One-Shot Streaming Upload

The HTTP client cannot replay the request body, so the redirect fails automatically.

**Answer:** Failing because a stream is non-replayable does not prove the security policy works; test both replayable and non-replayable payloads, ensuring policy rejects B pre-network and closes resource streams properly.

### W — Final Response Is 200 HTML Login

The initial API 302s to SSO, and SSO returns 200 `text/html`. The caller thinks order GET succeeded.

**Answer:** Disable unexpected redirects and validate success media/body contracts. Never treat final status 200 as sufficient; test that the login host gets no Bearer token and a typed auth/contract error is returned.

### X — `Referer` Contains a Signed URL

The application attaches `Referer` containing the full source URL `?signature=fake-secret` when calling the CDN.

**Answer:** Never propagate signed queries, use a header allowlist; capture B's request headers and logs/traces to assert canary markers are absent.

### Y — Proxy Retries Missed by Tests

The app counts one POST, while the proxy retries twice more, causing the provider to create multiple reservations.

**Answer:** Check request counts at the origin/gateway, idempotency keys, and retry policies across app/proxy/client layers; logical operations differ from HTTP attempts. Never rely solely on an outermost timer.

### Z — Redirect Security Failure Mapped to an Empty List

A paginated GET redirects to an unfamiliar host, the adapter catches the exception and returns `List.of()`, and the sync reports completed.

**Answer:** Propagate typed security/contract errors; hold the cursor/checkpoint, and mark the job `PARTIAL`/`FAILED`/`RECONCILING` appropriately. Never turn failures into terminal page conditions.

### AA — Forgetting Redaction in Test Output

A JUnit failure prints the raw `RecordedRequest` containing a fake token; later someone swaps a production token into the fixture while debugging.

**Answer:** Strictly forbid production secrets in tests; use test-only canary markers, structured assertions, and redacted output. Rotate credentials immediately if ever exposed.

### AB — 301 Cached After Transient DNS/Location Bug

A proxy/cache remembers a redirect to an unapproved host; even after the provider fixes it, the client follows the stale redirect.

**Answer:** Check cache layers/HTTP redirect policies, invalidate/clear poisoned mappings, and enforce origin policies **on every hop**, including cached redirects. Never assume an incident is over just because server A now returns the right response.

### AC — "One Certificate" Assumed to Equal One Access Right

An mTLS client holds a cert valid for both A and B; after redirecting, B requires a different Bearer scope.

**Answer:** mTLS peer/client identity does not replace application authorization. Every resource requires its own audience/scope policy; test that B does not automatically receive A's token.

### AD — Final HTTP Request Leaks Nothing, Yet Logs Leak

The redirect was blocked pre-network, yet the exception message embeds the full `Location?token=...`.

**Answer:** Passing network tests are not enough. Test that structured logs/traces/metrics contain zero fake canary markers; emit fixed reason codes and redacted destination aliases.

## 33. Complete Checklist for a Redirect-Leak-Free HTTP Client

### Redirects and URIs

- [ ] Redirect policies are declared explicitly per endpoint/method/status, never relying on accidental auto-behavior.
- [ ] The real underlying HTTP transport is configured not to auto-follow when the app must inspect `Location`.
- [ ] Exact scheme/host/effective port allowlists are enforced; never use string prefixes/suffixes or same-site as security boundaries.
- [ ] HTTPS-only for production endpoints carrying credentials; HTTPS→HTTP downgrades rejected.
- [ ] URI parsing handles userinfo, fragments, scheme-relative URLs, invalid/oversized `Location`, and duplicate `Location` headers.
- [ ] Path/route constraints exist, not just same-origin checks.
- [ ] Max hops, visited loop detection, and overall deadlines are enforced.
- [ ] Statuses 301/302/303/307/308 are tested separately; 304 is never followed as a redirect.
- [ ] Initial URLs, every `Location`, and every retry/hop pass through policy.
- [ ] Egress/firewall/proxy/DNS connect policies block SSRF and private/link-local/metadata destinations.
- [ ] URI/IDN/punycode/case/default-port/IPv6/encoded-path cases are tested.
- [ ] `URI.parse` + normalize is never treated as sufficient defense against DNS rebinding.

### Credentials and Authentication

- [ ] Bearer/Basic/API-key/cookie/proxy token scopes are inventoried and classified.
- [ ] Credentials are issued strictly per approved service alias/audience/scope and authenticated context.
- [ ] Never copy all headers on redirect; construct new requests from an allowlist.
- [ ] Never forward custom auth headers or bodies to unapproved origins.
- [ ] Separate client/token policies exist for approved CDNs/public resources.
- [ ] Shared interceptors/filters never re-attach A's token for destination B.
- [ ] `401` refreshes are bounded and audience-scoped; `403` never escalates automatically.
- [ ] `407` proxy auth is separated from origin auth, with proxy challenge/`CONNECT` tests.
- [ ] Cookie jar disabled when unnecessary; when needed, partitioned strictly by domain/path/tenant.
- [ ] `Set-Cookie` on 302 responses creates no unintended shared state.
- [ ] Signed URLs/`Referer`/tracing `baggage` never leak secrets via redirects or logs.
- [ ] mTLS certificates/truststores/hostname verification match each origin; no TrustAll.
- [ ] Auth tokens and presigned URLs are never used as metric labels.

### Side Effects, Retries, and Bodies

- [ ] POST/PUT/PATCH redirects disabled or restricted to exact documented whitelists; never assume all 3xx behave alike.
- [ ] 307/308 body replay tested with both replayable and one-shot streams.
- [ ] Stable idempotency key per logical operation across redirects/retries if supported by provider.
- [ ] HTTP timeouts are never treated as proof the provider did not execute side effects.
- [ ] Retrying security failures is forbidden; 429/503 adhere to deadline/quota policies.
- [ ] Auth refresh, redirect, and retry budgets are finite and bound by an overall deadline.
- [ ] Redirect/error response bodies are closed and size-capped; zero leaked HTTP connections.
- [ ] Streaming cancellations leave zero orphan HTTP requests or callbacks.
- [ ] Blocked redirects are never turned into empty success/404/200.

### Testing

- [ ] Policy unit tests cover origin/port/scheme/`Location`/hops/status.
- [ ] Dual mock servers A/B assert **zero requests** to B for forbidden destinations.
- [ ] When cross-origin is approved, B **receives zero** A `Authorization`/`Cookie`/`X-API-Key`/`Proxy-Authorization`/`baggage`/`Referer`.
- [ ] Real tests run on the exact JDK `HttpClient`, `RestClient` factory, `WebClient` connector, or OkHttp/Feign backend deployed.
- [ ] GET 301/302/303 and POST 307/308 have regression tests.
- [ ] Tests cover single 401 refresh, second 401 failure, 403 no-refresh, and proxy 407.
- [ ] Tests cover cookie `Domain`/`Secure`/`Path`, `Set-Cookie` on redirects, and tenant isolation.
- [ ] Tests cover malformed/duplicate/oversized `Location` and redirect loops.
- [ ] Tests cover HTTPS→HTTP, TLS hostname mismatches, and mTLS origin scopes on HTTPS fixtures.
- [ ] Tests cover DNS rebinding and egress deny at the network level when required by threat model.
- [ ] Tests cover retries combined with redirects, counting all network attempts/hops.
- [ ] Log/trace/metric redaction tests use fake canary markers.
- [ ] Error/cancel paths verify connection/resource cleanup.
- [ ] Only synthetic/fake credentials and authorized local/sandbox endpoints are used.

### Production Operations

- [ ] Counters exist for redirects followed/blocked, reason codes, and auth refresh attempts.
- [ ] Metrics use low-cardinality labels with zero raw `Location`/URI queries.
- [ ] Security logs record source/target aliases and fixed reason codes instead of raw credentials.
- [ ] Alerts trigger on abnormal spikes in blocked redirects, 401 refresh storms, or cross-origin leaks.
- [ ] Runbooks exist to toggle redirect/retry feature flags, rotate leaked credentials, and revoke tokens.
- [ ] Wire-level redirect tests are re-run whenever changing underlying HTTP libraries/proxies/backends.
- [ ] Cross-origin redirect exceptions have an approving owner and periodic review.
- [ ] Test/CI outputs, artifacts, and TLS fixtures comply with secret-handling policies.

## 34. Decision Flowchart Before Following a Redirect

```mermaid
flowchart TD
    A["HTTP response status 3xx"] --> B{"Status supported by contract?"}
    B -- "No" --> X["Do not follow; typed protocol error"]
    B -- "Yes" --> C{"Location well-formed / bounded size?"}
    C -- "No" --> Y["Reject: invalid redirect"]
    C -- "Yes" --> D["Resolve URI against current URL"]
    D --> E{"HTTPS, scheme/host/port approved?"}
    E -- "No" --> Z["Reject: origin / downgrade policy"]
    E -- "Yes" --> F{"Path/route/method permitted?"}
    F -- "No" --> W["Reject: route / method policy"]
    F -- "Yes" --> G{"Loop, hop, deadline, retry budget left?"}
    G -- "No" --> V["Reject/defer: limits exceeded"]
    G -- "Yes" --> H{"Destination different origin?"}
    H -- "Yes, explicitly allowed" --> I["Build fresh request, DO NOT copy secrets"]
    H -- "No, same origin" --> J["Build fresh request, auth scoped per hop"]
    I --> K{"Body replay/credentials match audience?"}
    J --> K
    K -- "No" --> U["Reject: unsafe replay / auth scope"]
    K -- "Yes" --> L["Egress/TLS connect-time policy"]
    L --> M{"Destination valid?"}
    M -- "No" --> T["Reject: SSRF/TLS"]
    M -- "Yes" --> N["Send new hop, count attempts, close body"]
    N --> O["Verify status, content type, response contract"]
```

**Do not misread the diagram:** For clients with **default redirects disabled**, you enter this flow only when the business API contract permits redirects. When B is a different yet approved origin, policy usually switches to a different credential-scoped client (or unauthenticated client for a public CDN); never copy Bearer tokens. Egress/connect checks act as a second barrier because DNS/addresses can change after URI parsing. `307/308` additionally require method/body replay validation before sending any sensitive bytes.

### 34.1. Code Review Questions

1. **Can the client auto-follow 301/302/303/307/308 at the transport layer without passing through policy?**
2. **Are same-parent-domain yet different-origin targets rejected or issued separate credentials?**
3. **Are custom headers, cookies, Basic/proxy credentials, `Referer`, signed queries, and request bodies verified on the wire at every hop?**
4. **On 401/403/407, do token refreshes/`Authenticator`s target the right audience, enforce attempt bounds, and avoid wrong hosts?**
5. **For malicious `Location` values, do tests prove zero requests reached B and zero secrets entered logs/metrics?**
6. **When POST receives 307/308, can the request replay with the wrong body or idempotency key?**
7. **Have TLS, DNS, proxies, egress, redirect loops, and cancellation been tested at their respective layers?**

## 35. Conclusion

**Testing redirects, authentication, and limiting sensitive data exposure** must prove that a URL in `Location` **can never unilaterally shift the HTTP client's trust boundary**. A final `200 OK` response proves no safety: tokens may have leaked on an intermediate hop, custom interceptors may have re-attached API keys, cookie jars may have sent sessions to subdomains, or `307/308` POSTs may have delivered raw bodies to external hosts.

To make Java/Spring HTTP clients trustworthy, configure redirects **explicitly** at the transport, enforce exact scheme/host/port/path/method allowlists per hop, start on HTTPS, scope tokens by audience, and **never copy sensitive data across origins**. Likewise, distinguish `401` (authentication), `403` (authorization), and `407` (proxy authentication); bound refreshes/retries/hops and never retry security failures automatically. For side-effecting requests, rely on idempotency/status reconciliation because HTTP timeouts never prove the provider skipped execution.

A minimum test suite combines **policy unit tests + dual-server A/B wire-level tests + TLS/proxy/egress suites**. With `MockWebServer`/WireMock, assert every hop, method, body, and effective header; when redirects are forbidden, B must show **zero requests**. For approved cross-origin redirects such as public CDNs, B must receive none of A's credentials. Tests must execute on **the exact JDK `HttpClient`, Apache HC5/`RestClient`, Reactor Netty/`WebClient`, OkHttp, or Feign backend used in production**, rather than mocking an interface alone.

**Final rule:** Never trust default redirect behavior, hostname prefixes, or the mere presence of HTTPS to grant access; **send credentials and sensitive data solely to explicitly approved destinations, and verify via actual requests observed at every hop**. A blocked redirect recorded with a safe reason code beats a passing 200 that leaked data the system can never retract.
