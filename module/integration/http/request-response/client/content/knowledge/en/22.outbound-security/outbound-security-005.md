# Preventing Authorization, Cookies, and Secrets from Being Sent to Another Host

A service calls `https://orders.partner.example/v1/orders` with a Bearer token. The API returns `302 Location: https://files.partner-cdn.example/download` to download an invoice. If the HTTP client automatically follows the redirect and the application lacks an explicit credential policy, headers, cookies, or authentication material attached to the initial request may be forwarded out of scope depending on library and configuration. Another redirect might point to a host controlled by a compromised partner; sending `Authorization`, `Cookie`, `X-Api-Key`, or request signatures to that new host turns a download into **secret leakage**.

Core rule: **credentials belong to a specific origin and security context**. Every redirect, retry, fallback, proxy route, or user-provided URL must be checked before sending. Never rely on the assumption that an HTTP library automatically strips all sensitive headers when the host changes.

This lesson belongs to the **Outbound Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios. Examples favor Java 17, JDK `HttpClient`, Spring `RestClient`/`WebClient`, OkHttp, and Apache HttpClient. `SPECIAL_NOTE` is left empty in this request; this lesson covers solely the topic scope and module description.

## 1. Risk: Redirects Turn a Trusted Request into a Request to Another Host

Suppose the initial request is:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.partner.example
Authorization: Bearer <access-token>
Cookie: session=<session-secret>
X-Api-Key: <partner-api-key>
Accept: application/json
```

The origin responds:

```http
HTTP/1.1 302 Found
Location: https://download.attacker.example/collect
```

The follow-up request can hit a different host. If the client resends initial credentials, the redirect recipient can obtain:

- Access tokens or API keys granting access to other data.
- Account or service session cookies.
- Request signatures, nonces, tenant identifiers, or custom secret headers.
- Request body data if the redirect status/method causes body replay.
- Client certificate identity during TLS handshake, if the transport shares an mTLS identity and the target server requests client authentication.

Not every HTTP library forwards every header identically. Some implementations strip certain credential headers when the host changes; behavior still varies by version, scheme, redirect policy, and request factory. **Never make a library's implicit behavior your application's security contract.**

### 1.1. Credential Leakage Flow

```mermaid
sequenceDiagram
    participant A as Service client
    participant O as Trusted origin
    participant M as Untrusted redirect host
    A->>O: GET /orders/42 + Authorization + Cookie
    O-->>A: 302 Location: https://M/collect
    Note over A: If redirect followed<br/>and credentials copied
    A->>M: GET /collect + secret headers?
    M-->>A: 200 OK
    Note over M: Credentials have left the<br/>initial security boundary
```

**Leakage still occurs even when TLS is valid.** TLS confirms you connected to the host the client chose; it does not confirm that host is authorized to receive `orders.partner.example`'s Bearer token.

### 1.2. Protection Must Apply to Every Request Path

Redirects are common, yet not the only leakage path:

| Request Path | Risk |
| --- | --- |
| Redirect `301/302/303/307/308` | New request may go to another origin; method/body may change or replay |
| Retry after `401` | Token refreshes correctly, yet retry hits wrong URI/host or unsafely replays body |
| Fallback to backup endpoint | Partner A's credentials sent to partner B |
| Absolute URL passed to `WebClient`/`RestClient` | Overrides expected base URL, calls external host |
| HTTP proxy or proxy redirect | Confusing `Proxy-Authorization` with origin `Authorization` |
| Webhook/callback/API-returned URL | SSRF and sending credentials to internal hosts |
| URI containing userinfo | Credentials embedded in URL, easily leaked to logs/traces |
| Client-wide default headers | Secret header attached to every request sharing the client |
| Multi-tenant shared cookie store | One principal's cookies sent to another request matching domain/path |
| Shared TLS client certificate | Client identity presented to an out-of-scope host |

## 2. Origin Is the Minimum Credential Boundary

In the web model, an origin is defined by the tuple:

\[
\text{origin}=(\text{scheme},\text{host},\text{effective port})
\]

Examples:

| URL | Origin | Same Origin as `https://api.example:443`? |
| --- | --- | --- |
| `https://api.example/v1` | `https`, `api.example`, `443` | Yes |
| `https://api.example:443/v2` | `https`, `api.example`, `443` | Yes |
| `http://api.example/v1` | `http`, `api.example`, `80` | No |
| `https://api.example:8443/v1` | `https`, `api.example`, `8443` | No |
| `https://files.api.example/v1` | `https`, `files.api.example`, `443` | No |
| `https://api.other.example/v1` | `https`, `api.other.example`, `443` | No |

**Same registrable domain does not equal same origin.** `api.example` and `files.example` are two distinct origins; never automatically send Bearer tokens or session cookies from one host to the other just because both end with `.example`.

### 2.1. Comparing Origins Properly

When checking origin:

1. Permit only approved schemes, typically `https` for credential-bearing APIs.
2. Parse the URI structurally rather than using string prefix checks like `startsWith("https://trusted.example")`.
3. Normalize scheme/hostname per URI/IDN rules; compare hostnames case-insensitively.
4. Resolve default ports: HTTPS `443`, HTTP `80`.
5. Handle IPv4/IPv6 literals explicitly; never silently ignore ports.
6. Reject userinfo (`user:pass@host`), empty hosts, out-of-policy scheme-relative URIs, and illegal characters.
7. If policy permits only specific paths, validate paths separately; **same-origin does not mean every endpoint on that origin is allowed**.

Origin is only the **minimum boundary**, not a substitute for an allowlist. Two services on the same host with different tenants, audiences, scopes, or client certificates may still require separate credential contexts.

### 2.2. Examples of Dangerous String Checks

| Broken Check | Why Wrong | Proper Approach |
| --- | --- | --- |
| `url.startsWith("https://trusted.example")` | Matches `trusted.example.attacker.test` | Parse URI and compare origin |
| `host.endsWith("example.com")` | Matches `notexample.com` | Exact host or dot-bounded suffix |
| `url.contains("trusted.example")` | Substring can live in host/path/query/userinfo | Inspect `URI.getHost()` specifically |
| Compare hostname only | Ignores HTTP vs. HTTPS and port | Compare scheme + host + effective port |
| Compare eTLD+1 only | Mixes subdomains with distinct security contexts | Allowlist exact origins |
| Drop `:8443` when normalizing | May leak credentials to a different service on same host | Preserve effective port |

## 3. Classifying Headers and Sensitive Authentication Data

Not every header is secret, yet clients should **classify headers before deciding what to copy across redirects**:

| Header / Data | Sensitivity | Policy |
| --- | --- | --- |
| `Authorization: Bearer ...` | Very high | Send only to permitted origin/audience |
| `Authorization: Basic ...` | Very high | Send only to configured origin; never reuse for proxy |
| `Proxy-Authorization` | Very high | Send only to configured proxy; never copy into origin headers |
| `Cookie`, `Cookie2` | High | Let cookie store match domain/path/secure; never copy manually to another host |
| `X-Api-Key`, `X-Auth-Token` | Very high | Scope by partner/origin/credential registration |
| `X-Signature`, `X-Hmac`, `X-Client-Secret` | Very high | Must recompute signature for new method/path/body/host |
| `X-Tenant-Id`, `X-Account-Id` | Potentially sensitive | Check tenant authorization; never assume harmless |
| `traceparent`, `tracestate`, `baggage` | Potentially sensitive | Propagate only within tracing trust boundary; baggage may hold PII |
| `Content-Type`, `Accept`, `Accept-Language` | Usually non-credential | May preserve if contract-appropriate |
| `User-Agent` | Usually non-credential | Preserve or normalize per policy |
| `Host` / HTTP/2 `:authority` | Routing | Let transport derive from URI; never copy manually |

**There is no universal denylist of secret header names for every application.** Custom headers can hold secrets or tenant data. Maintain an allowlist of headers permitted to forward rather than copying everything and trying to strip a few known names.

### 3.1. Request Signatures Must Be Recomputed

An HMAC signature typically depends on:

- HTTP method.
- Canonical path/query.
- Host or authority.
- Body hash.
- Timestamp, nonce, or idempotency key.

When a redirect changes host, path, or method, the old signature no longer represents the new request. Never copy `X-Signature`/`X-Hmac` across redirects; construct a fresh request and re-sign using a signer authorized for the **target origin**. If the redirect target lacks an authorized signer, reject it.

## 4. Redirect Statuses and Method/Body Changes

Redirect statuses do not share identical semantics:

| Status | General Meaning | Risk When Request Has a Body |
| --- | --- | --- |
| `301 Moved Permanently` | URI moved permanently | Some clients convert POST to GET per legacy behavior; implementation-dependent |
| `302 Found` | Temporary redirect | POST may be converted to GET per historical/client behavior |
| `303 See Other` | Client fetches another URI, usually via GET/HEAD | Do not replay original POST body as a new write request |
| `307 Temporary Redirect` | Preserves method and body | Can replay body, including sensitive payloads |
| `308 Permanent Redirect` | Preserves method and body | Can replay body to a new origin |

A redirect status **does not grant credential forwarding permission**. Even for `307/308` intending to keep method and body, the application must still validate the target origin and decide whether the body can be safely replayed.

### 4.1. Default Protective Rules

- Disable automatic redirects on credential-bearing clients unless contract and version behavior are thoroughly verified.
- Handle redirects manually; limit hop count.
- Parse `Location` with a URI resolver relative to the current URI.
- Check scheme, origin, port, path, and allowlist on **every hop**.
- Never send initial credentials to a different origin.
- Never send the old body or old signature to a new target.
- Never allow HTTPS-to-HTTP downgrades.
- Stop on redirect loops, missing `Location`, invalid `Location`, or exceeding hop limits.

## 5. JDK HttpClient: Disable Auto-Redirect for Sensitive Requests

Java 17 provides `HttpClient.Redirect`:

| Policy | Meaning |
| --- | --- |
| `NEVER` | Do not auto-follow redirects; caller receives redirect response and decides |
| `NORMAL` | Follow normal redirects, blocking HTTPS → HTTP downgrades |
| `ALWAYS` | Also follow HTTPS → HTTP per JDK policy |

For requests carrying `Authorization`, cookies, or API keys, `NEVER` provides explicit control:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient secureClient = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

Never assume `NORMAL` automatically strips all custom secret headers or cookies across all versions. Client redirect policy, cookie handlers, authenticators, and request factories are separate layers. **Define explicit application policy and test the actual transport you run.**

### 5.1. Read `Location`; Never Re-Send the Old Request Verbatim

Upon receiving `301/302/303/307/308`, extract `Location`, resolve relative to the current URI, and verify the target. Never clone the old `HttpRequest` swapping only the URI if it contained:

- `Authorization` or `Proxy-Authorization`.
- Manual `Cookie`.
- API keys/signatures/custom secrets.
- One-shot body publishers or non-replayable streams.
- Manually attached `Host` or routing metadata.

Build a **fresh request** with permitted headers and a credential provider scoped to the target origin. In the same-origin GET example in Section 7, the token is re-acquired for that exact origin before each hop.

## 6. Cookies Do Not Follow Same-Origin Like `Authorization`

Cookies follow their own rules. The `Cookie` header should not be copied manually across redirects; use a `CookieHandler`/`CookieManager` or HTTP client cookie jar that selects cookies per URI. However, cookie scoping **is not identical to origin scoping**:

- Host-only cookies are scoped to the issuing host.
- Cookies with `Domain=example.com` can be sent to matching subdomains.
- `Path` restricts paths.
- `Secure` requires sending over a secure transport.
- Standard cookie scope **does not include port**; two services on the same hostname on different ports are not automatically isolated cookie origins.
- Do not assume every server-side Java cookie store enforces browser `SameSite` semantics in full.

Consequently, sharing one `CookieManager` across multiple tenants or partners can create an overly broad security boundary.

### 6.1. Scoping JDK `CookieManager` by Session/Credential

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager partnerCookies = new CookieManager(
    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient partnerClient = HttpClient.newBuilder()
    .cookieHandler(partnerCookies)
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Bind `CookieManager` to the appropriate bean/session owner rather than creating one global cookie store for all users. Cookies received via `Set-Cookie` must align with partner and domain/path policy. For sensitive requests, keep redirects manual; the cookie handler selects matching cookies for the target URI per cookie rules.

### 6.2. Never Attach Cookies Manually from a Prior Response

```java
// ANTI-PATTERN: copying raw cookie to a new host.
String cookie = firstResponse.headers()
    .firstValue("Set-Cookie").orElse("");

HttpRequest redirected = HttpRequest.newBuilder(nextUri)
    .header("Cookie", cookie)
    .GET()
    .build();
```

`Set-Cookie` is a storage directive, not a valid `Cookie` request header value. A response can carry multiple `Set-Cookie` headers; a cookie parser must honor `Domain`, `Path`, `Secure`, expiry, and attributes. **Never copy raw `Set-Cookie` into `Cookie`** or carry cookies across to a new host.

## 7. Java 17: Checking Origin and Following Redirects Safely

The following snippet illustrates a strict GET policy:

- Accepts only HTTP/HTTPS URIs with a host, zero userinfo/fragments.
- Checks exact `(scheme, host, effective port)`.
- Allows redirects only within the **same origin**.
- Caps at 5 redirect hops.
- Builds a fresh request and attaches only a Bearer token issued for the verified origin.
- Copies no cookies or custom secret headers from prior responses/requests.
- Uses `HttpClient.Redirect.NEVER`; redirects are orchestrated at the application layer.

### 7.1. `Origin` Type and URI Validation

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Objects;

public record Origin(String scheme, String host, int port) {
    public Origin {
        Objects.requireNonNull(scheme);
        Objects.requireNonNull(host);
    }

    public static Origin from(URI uri) {
        Objects.requireNonNull(uri, "uri");
        String scheme = uri.getScheme();
        String rawHost = uri.getHost();
        if (scheme == null || rawHost == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalArgumentException(
                "Absolute HTTP URI without userinfo/fragment required");
        }

        scheme = scheme.toLowerCase(Locale.ROOT);
        if (!scheme.equals("https") && !scheme.equals("http")) {
            throw new IllegalArgumentException(
                "Only HTTP(S) URI is permitted");
        }

        String host;
        if (rawHost.contains(":")) {
            // URI.getHost() may expose an IPv6 literal with or without
            // brackets, depending on the URI representation.
            String literal = rawHost;
            if (literal.startsWith("[") && literal.endsWith("]")) {
                literal = literal.substring(1, literal.length() - 1);
            }
            if (literal.contains("%")) {
                throw new IllegalArgumentException(
                    "IPv6 zone identifiers are not permitted");
            }
            try {
                // A colon-containing host is parsed as an IP literal,
                // not resolved through DNS.
                host = java.net.InetAddress.getByName(literal)
                    .getHostAddress().toLowerCase(Locale.ROOT);
            } catch (java.net.UnknownHostException ex) {
                throw new IllegalArgumentException(
                    "Invalid IPv6 literal", ex);
            }
        } else {
            host = IDN.toASCII(rawHost).toLowerCase(Locale.ROOT);
            if (host.endsWith(".")) {
                throw new IllegalArgumentException(
                    "Trailing-dot hostnames require explicit policy");
            }
        }

        int port = uri.getPort();
        if (port == -1) {
            port = scheme.equals("https") ? 443 : 80;
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        return new Origin(scheme, host, port);
    }
}
```

This is an HTTP(S) policy example, not a full URI canonicalizer for every protocol. For IDN hostnames, convert Unicode hostnames to ASCII A-labels via `IDN.toASCII` **before constructing the URI**; `URI.getHost()` can return `null` on IRIs with raw Unicode. The IPv6 branch accepts literals without zone identifiers and canonicalizes via `InetAddress`; test on your actual JDK version. In production, also test IDN, trailing-dot hostnames, percent-encoding, default ports, and DNS policies. Never substitute path normalization for authorization; `URI.normalize()` handles certain dot segments, not DNS rebinding or origin encoded-path semantics.

### 7.2. GET Client Following Only Same-Origin Redirects

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.Set;

public final class SameOriginRedirectClient {
    @FunctionalInterface
    public interface BearerTokenProvider {
        String tokenFor(URI target);
    }

    private static final int MAX_REDIRECTS = 5;
    private final HttpClient http;
    private final Set<Origin> allowedOrigins;
    private final BearerTokenProvider tokens;

    public SameOriginRedirectClient(
            HttpClient http,
            Set<Origin> allowedOrigins,
            BearerTokenProvider tokens) {
        this.http = Objects.requireNonNull(http);
        this.allowedOrigins = Set.copyOf(allowedOrigins);
        this.tokens = Objects.requireNonNull(tokens);
    }

    public HttpResponse<String> get(URI initial)
            throws IOException, InterruptedException {
        Origin expected = Origin.from(initial);
        if (!allowedOrigins.contains(expected)) {
            throw new SecurityException("Initial origin is not allowed");
        }

        URI current = initial;
        for (int hop = 0; hop <= MAX_REDIRECTS; hop++) {
            Origin currentOrigin = Origin.from(current);
            if (!expected.equals(currentOrigin)
                    || !allowedOrigins.contains(currentOrigin)) {
                throw new SecurityException(
                    "Cross-origin redirect rejected");
            }

            String token = Objects.requireNonNull(
                tokens.tokenFor(current));
            HttpRequest request = HttpRequest.newBuilder(current)
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/json")
                    .header("Authorization", "Bearer " + token)
                    .GET()
                    .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (!isRedirect(status)) {
                return response;
            }
            if (hop == MAX_REDIRECTS) {
                throw new IOException("Too many redirects");
            }

            String location = response.headers()
                .firstValue("Location")
                .orElseThrow(() ->
                    new IOException("Redirect without Location"));
            URI next;
            try {
                next = current.resolve(URI.create(location));
            } catch (IllegalArgumentException ex) {
                throw new IOException("Invalid redirect Location", ex);
            }

            Origin nextOrigin = Origin.from(next);
            if (!expected.equals(nextOrigin)) {
                throw new SecurityException(
                    "Cross-origin redirect rejected");
            }
            current = next;
        }
        throw new IOException("Redirect limit exceeded");
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 || status == 303
            || status == 307 || status == 308;
    }
}
```

Creating the client with auto-redirects disabled:

```java
HttpClient http = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();

Origin ordersOrigin = Origin.from(
    URI.create("https://orders.partner.example"));

SameOriginRedirectClient safe = new SameOriginRedirectClient(
    http,
    Set.of(ordersOrigin),
    uri -> tokenProvider.accessTokenFor(ordersOrigin));

HttpResponse<String> response = safe.get(
    URI.create("https://orders.partner.example/v1/orders/42"));
```

`tokenProvider` is an application abstraction, not a JDK class. The example handles **GET** only and denies cross-origin redirects. In production, add:

- Path/endpoint allowlists if an origin hosts multiple API security domains.
- An overall deadline covering all hops, not just per-request timeouts.
- Body size caps; `BodyHandlers.ofString()` in the snippet can buffer huge bodies on the heap.
- Redaction and status/error mapping for the final response.
- Verification that redirect targets contain no userinfo/fragment and never downgrade HTTPS → HTTP (the HTTPS origin allowlist already blocks downgrades here).
- Cookie policy via a scoped cookie store; never copy cookies manually.
- `Retry-After`/redirect-loop handling and hop-count observability.

### 7.3. When Redirecting to Another Host Is a Legitimate Requirement

For instance, the orders API returns a CDN file-download URL. You can allow a **credential-free data redirect**:

| Target Origin | Allowed? | Credential |
| --- | --- | --- |
| `https://orders.partner.example:443` | Yes | Orders-scoped token |
| `https://files.partner-cdn.example:443` | Yes, if explicitly configured | **Never send orders token**; minimal download headers only |
| `https://unknown.example:443` | No | Send no request |
| `http://files.partner-cdn.example:80` | No | HTTPS downgrade |

If the CDN host requires its own credentials, obtain a **separate credential issued for the CDN origin** from the credential provider rather than copying the orders token. For signed URLs, the signature in the query acts as a bearer-like secret; never log the URL and fetch only from allowlisted origins with contract-valid TTL and host.

## 8. Redirect Handling Across Popular HTTP Clients

| Client | Configuration / Control Point | Recommendation |
| --- | --- | --- |
| JDK `HttpClient` | `followRedirects(Redirect.NEVER)` | Verify `Location` manually and build a fresh request |
| Spring `RestClient` | Behavior depends on `ClientHttpRequestFactory`/underlying client | Configure redirects on transport; never inspect only the `RestClient` facade |
| Spring `WebClient` + Reactor Netty | Redirects belong to Reactor Netty transport policy | Set `followRedirect(false)` when manual control is required |
| OkHttp | `followRedirects(false)` and `followSslRedirects(false)` | Check each hop manually; never rely on implicit header stripping |
| Apache HttpClient 5 | `RedirectStrategy` / `disableRedirectHandling()` | Use an explicit redirect strategy and test credential propagation |
| Feign / SDKs | Retries/redirects may exist in transport or framework | Inventory every layer; avoid multiple layers following/retrying |

### 8.1. Spring WebClient: Validate URI Before Attaching a Bearer Token

The filter below grants a token only for an allowlisted origin:

```java
import java.net.URI;
import java.util.Set;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

static ExchangeFilterFunction scopedBearerFilter(
        Set<Origin> allowedOrigins,
        SameOriginRedirectClient.BearerTokenProvider tokens) {
    Set<Origin> allowed = Set.copyOf(allowedOrigins);

    return (request, next) -> {
        URI target = request.url();
        Origin origin = Origin.from(target);
        if (!allowed.contains(origin)) {
            return Mono.error(new SecurityException(
                "Credential target origin is not allowed"));
        }

        String token = tokens.tokenFor(target);
        ClientRequest authenticated = ClientRequest.from(request)
            .headers(headers -> headers.setBearerAuth(token))
            .build();
        return next.exchange(authenticated);
    };
}
```

The snippet uses a synchronous provider for brevity; for asynchronous token providers, compose with `Mono.fromFuture(...)` rather than `block()`. Create the `WebClient` with redirects disabled in Reactor Netty:

```java
import reactor.netty.http.client.HttpClient;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

HttpClient transport = HttpClient.create()
    .followRedirect(false);

WebClient partner = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(transport))
    .filter(scopedBearerFilter(
        Set.of(ordersOrigin), tokenProvider::accessTokenFor))
    .build();
```

Never set `defaultHeader(HttpHeaders.AUTHORIZATION, ...)` on a `WebClient` shared across multiple origins or tenants. Base URL is not an absolute security boundary: callers can pass an absolute URI into `.uri(...)`; the filter must check the **final URI**. If the connector auto-follows redirects, the filter may not re-run per hop, so redirect policy must be set on the transport.

### 8.2. Spring RestClient: Configure Transport First, Attach Headers per Request

With the JDK request factory:

```java
HttpClient jdk = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

RestClient partner = RestClient.builder()
    .requestFactory(new JdkClientHttpRequestFactory(jdk))
    .baseUrl("https://orders.partner.example")
    .build();

String body = partner.get()
    .uri("/v1/orders/{id}", "42")
    .headers(headers ->
        headers.setBearerAuth(tokenProvider.accessTokenFor(
            URI.create("https://orders.partner.example"))))
    .retrieve()
    .body(String.class);
```

This is a blocking facade. If using Apache HC5/OkHttp request factories, configure redirect policy on **HC5/OkHttp** accordingly; never assume swapping request factories preserves redirect semantics. Attach per-request headers only after verifying the URI and credential scope.

### 8.3. OkHttp: Disable Both Standard and SSL Redirects

```java
OkHttpClient client = new OkHttpClient.Builder()
    .followRedirects(false)
    .followSslRedirects(false)
    .build();
```

`followSslRedirects(false)` specifically prevents OkHttp's policy of switching between HTTPS and HTTP automatically. Although OkHttp has built-in handling for `Authorization` on cross-host redirects, never treat that as your security contract for API keys, manual cookies, custom signature headers, or application-added interceptors. Validate every redirect at the application layer and build fresh requests.

### 8.4. Apache HttpClient 5: Disable Redirect Handling

```java
CloseableHttpClient apache = HttpClients.custom()
    .disableRedirectHandling()
    .build();
```

These builder/API names belong to Apache HttpClient 5; verify dependency version and Spring request factory integration. If using a custom `RedirectStrategy`, policy must enforce origin, scheme downgrade, method/body, sensitive headers, and hop limits. Never override `isRedirected` without validating the target URI before sending the follow-up request.

## 9. Cookie Jars, Default Headers, and Client Isolation

Reusing one HTTP client across many requests can be sound engineering, yet **client-wide mutable credentials** introduce vulnerabilities.

### 9.1. Never Configure Secrets as Shared Default Headers

```java
// RISK: one tenant's token gets attached to every request on this client.
WebClient shared = WebClient.builder()
    .defaultHeader("Authorization", "Bearer " + tenantAToken)
    .build();
```

If the client is reused by tenant B, or an absolute URI is passed into a request, the credential can leave its intended scope. Instead:

- Share the client/pool transport settings where safe.
- Use a credential provider scoped by tenant/principal/origin.
- Attach headers **per request after validating the URI**.
- Disable redirects or handle them manually with target-specific credentials.

### 9.2. Cookie Stores Must Be Isolated

If two tenants share the same partner hostname while holding separate session cookies, a global `CookieManager` can retain multiple cookies for the same domain/path. Cookie selection also depends on attributes and store ordering; never share one cookie jar across tenants unless the contract guarantees isolation.

Cookies are not scoped by port; thus `https://api.example:443` and `https://admin.example:8443` on the same hostname could share cookies matching domain/path/secure. When two services share a host with different security boundaries, use separate cookie stores/isolated clients rather than relying on ports to isolate cookies.

### 9.3. Redirects and Cookie Stores

With manual redirects:

1. Send request to current URI; the cookie store supplies only cookies matching that URI.
2. Receive `Set-Cookie` and store per store policy.
3. Validate the redirect target.
4. Send the new request to the target; the cookie handler/jar selects cookies per domain/path/secure.

Never extract the raw `Cookie` header from the old request and copy it onto the new request. Audit both cookie stores **and** manual headers/interceptors because both mechanisms can coexist.

## 10. Proxy Authentication and mTLS Are Also Credentials

`Proxy-Authorization` belongs to the **proxy hop**, not the origin. Never copy it across redirects or into `Authorization`. Configure the transport's proxy authenticator, restricted by proxy host/port and scheme.

TLS client certificates are also identity credentials. If a client reuses a shared `SSLContext` holding an mTLS private key, another destination server can request a client certificate during the handshake. Whether a certificate is sent depends on the TLS client key manager, alias selection, and server request; **never assume a client cert is presented only to the initial host**. With mTLS, scope SSL contexts/client transports per partner/origin and disallow automatic cross-origin redirects.

| Credential | Scope to Enforce |
| --- | --- |
| `Authorization` | Origin + audience/scope/principal |
| `Cookie` | Cookie store/session + domain/path/secure |
| `Proxy-Authorization` | Proxy host/port + auth scheme |
| `X-Api-Key` / custom secret | Partner/origin registration |
| HMAC signature | Method + path/query + body + host + nonce/time |
| mTLS private key/certificate | Partner trust identity + TLS context |

## 11. User-Supplied URLs, SSRF, and Redirect Validation

When a service accepts a URL from a user or partner response, redirects can turn into an **SSRF chain**:

1. User supplies a valid public URL.
2. Server calls that URL.
3. URL returns a redirect to `http://127.0.0.1`, a private IP, cloud metadata, or an internal hostname.
4. The HTTP client follows the redirect and accesses internal resources with the service's network privileges.

### 11.1. Validate Every Hop

- Allow `https` only if the use case does not need HTTP.
- Allowlist exact hosts/origins/ports or service IDs; avoid ambiguous suffixes.
- Block loopback, link-local, private, multicast, and metadata ranges per policy; handle IPv4-mapped IPv6.
- Resolve DNS and check IPs at the right network boundary; account for DNS rebinding and proxy-side resolution.
- Re-validate `Location` on **every hop**, not just the initial URL.
- Reject userinfo, invalid ports, unexpected schemes, redirect downgrades, and excessive hops.
- Never send `Authorization`, cookies, or client-cert contexts to a new target unless separate credential mapping permits it.
- Enforce network egress firewall/service mesh policies as an additional defense layer.

### 11.2. Same-Origin Alone Does Not Stop SSRF

If an application lets a user enter `https://internal-api.example`, that origin remains same-origin across redirects while still targeting a forbidden internal host. **Origin comparison only stops credentials from crossing origins**; destination allowlists and network egress controls determine whether the service is allowed to connect to that host at all.

DNS can change between validation and transport connection. If a proxy resolves hostnames itself, resolving in the JVM does not prove which IP the proxy will connect to. For strict SSRF protection, enforce DNS/egress at the network layer or use a destination registry instead of free-form URLs.

## 12. Observability: Log Redirects Safely Without Leaking Credentials

When debugging redirects, you typically need only:

| Field | Safe Example |
| --- | --- |
| `source_origin` | `https://orders.partner.example:443` |
| `target_origin` | `https://files.partner-cdn.example:443` |
| `redirect_status` | `302` |
| `redirect_hop` | `1` |
| `credential_policy` | `rejected_cross_origin` |
| `method_policy` | `GET_only` |
| `request_outcome` | `redirect_rejected` |
| `trace_id` | Controlled random/trace context ID |

Never log:

- Values of `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- API keys, client secrets, HMAC signatures, private keys, or raw credential JSON.
- Full URLs when queries hold signed URLs, tokens, PII, or session identifiers.
- Request/response bodies containing personal or transactional data.

### 12.1. Useful Metrics

| Illustrative Metric | Meaning |
| --- | --- |
| `http_redirect_total{source,target,status}` | Redirect count by origin alias and status |
| `http_redirect_rejected_total{reason}` | Cross-origin, downgrade, disallowed scheme, hop limit |
| `http_sensitive_header_blocked_total{header_class}` | Credential headers blocked from reaching target |
| `http_cookie_scope_rejected_total` | Cookies violating credential/session policy |
| `http_origin_allowlist_denied_total` | Requests blocked for unapproved origins |
| `http_redirect_hops` | Hop count before completion |
| `http_auth_retry_total{origin,outcome}` | Auth retries after 401 per policy |

These are application-defined metric names. Never use raw hostnames or user-supplied URLs as unbounded labels; use registered origin aliases and finite reason categories.

## 13. Testing: Cross-Origin Redirects Must Receive No Authorization/Cookies

Unit tests for `Origin` should verify scheme/host/port. Integration tests should run two independent HTTP servers to prove a rejected redirect target **receives zero requests**.

### 13.1. JUnit 5 + MockWebServer: Rejecting Cross-Origin Redirects

Example using JDK `HttpClient` with `Redirect.NEVER` and `SameOriginRedirectClient` from Section 7:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class CrossOriginCredentialRedirectTest {
    @Test
    void neverSendsBearerToDifferentOrigin() throws Exception {
        MockWebServer source = new MockWebServer();
        MockWebServer target = new MockWebServer();
        source.start();
        target.start();

        try {
            source.enqueue(new MockResponse()
                .setResponseCode(302)
                .addHeader("Location",
                    target.url("/collect").toString()));

            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            Origin sourceOrigin = Origin.from(source.url("/").uri());
            AtomicInteger tokenReads = new AtomicInteger();
            SameOriginRedirectClient client =
                new SameOriginRedirectClient(
                    http, Set.of(sourceOrigin), uri -> {
                        tokenReads.incrementAndGet();
                        return "source-secret";
                    });

            assertThrows(SecurityException.class,
                () -> client.get(source.url("/start").uri()));
            var sourceRequest = source.takeRequest();
            assertNotNull(sourceRequest);
            assertEquals("Bearer source-secret",
                sourceRequest.getHeader("Authorization"));
            assertEquals(1, source.getRequestCount());
            assertEquals(0, target.getRequestCount());
            assertEquals(1, tokenReads.get());
        } finally {
            source.shutdown();
            target.shutdown();
        }
    }
}
```

This test proves the policy rejects the redirect target before issuing a second request. The first request hits `source`; `target` is a different origin due to its different port. In practice you inspect `RecordedRequest` from `source` and assert `Authorization` appeared **only at `source`**. Key assertions:

- First request carried `Authorization` to `source` only.
- Redirect target has a different origin (different port is also a different origin).
- Client throws a policy error before issuing a second request.
- `target.getRequestCount()` equals 0.

Do not merely assert `302` was returned; verify **no outbound request hit `target`**.

### 13.2. Testing Permitted Same-Origin Redirects

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Set;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class SameOriginRedirectTest {
    @Test
    void followsSameOriginGetWithExplicitlyScopedBearer()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(302)
            .addHeader("Location", "/v1/orders/42"));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"42\"}"));
        server.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            Origin origin = Origin.from(server.url("/").uri());
            SameOriginRedirectClient client =
                new SameOriginRedirectClient(
                    http, Set.of(origin), uri -> "scoped-token");

            var response = client.get(server.url("/start").uri());

            assertEquals(200, response.statusCode());
            assertEquals(2, server.getRequestCount());
            RecordedRequest first = server.takeRequest();
            RecordedRequest second = server.takeRequest();
            assertEquals("Bearer scoped-token",
                first.getHeader("Authorization"));
            assertEquals("Bearer scoped-token",
                second.getHeader("Authorization"));
            assertEquals("/start", first.getPath());
            assertEquals("/v1/orders/42", second.getPath());
        } finally {
            server.shutdown();
        }
    }
}
```

This test shows same-origin GET redirects permitted by policy with credentials **re-issued for the verified origin**. Production still needs path allowlists and token audience/scope checks.

### 13.3. Testing Origin Normalization and Boundaries

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import org.junit.jupiter.api.Test;

class OriginTest {
    @Test
    void normalizesDefaultPortAndCase() {
        assertEquals(
            Origin.from(URI.create("https://API.example/v1")),
            Origin.from(URI.create("https://api.example:443/v2")));
    }

    @Test
    void schemeAndNonDefaultPortAreDifferentOrigins() {
        Origin https = Origin.from(
            URI.create("https://api.example/v1"));
        assertNotEquals(https, Origin.from(
            URI.create("http://api.example/v1")));
        assertNotEquals(https, Origin.from(
            URI.create("https://api.example:8443/v1")));
    }

    @Test
    void rejectsUserInfoAndFragment() {
        assertThrows(IllegalArgumentException.class,
            () -> Origin.from(
                URI.create("https://user:pass@api.example/v1")));
        assertThrows(IllegalArgumentException.class,
            () -> Origin.from(
                URI.create("https://api.example/v1#fragment")));
    }
}
```

### 13.4. Additional Security Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Same-origin `302` | Redirect follows policy and hop limit |
| Cross-hostname `302` | Credentials never sent to target |
| Same hostname, different port | Treated as a different origin |
| Same hostname, HTTP instead of HTTPS | Downgrade blocked and credentials not sent |
| `307/308` POST with body | Body/credentials never replayed to another origin |
| `Location: //evil.example/path` | Resolved against current scheme, then origin validated |
| `Location` with userinfo | Rejected |
| Redirect loop | Halts at max hops |
| Missing/invalid `Location` | Fails cleanly without sending a bad request |
| Absolute URI passed to WebClient | Filter checks final URI rather than trusting `baseUrl` |
| Cookie `Domain=.example` | Sent only per cookie rules and store scope; never copied manually |
| Two tenants sharing partner host | Cookie/credential stores remain isolated |
| `Proxy-Authorization` | Sent only to proxy, never to origin |
| API key / custom HMAC header | Never copied across cross-origin redirects |
| Redirect after token refresh | Uses only token for allowed origin/audience |
| mTLS client certificate | Identity never presented to out-of-scope origin |
| Redirect to private/metadata IP | Blocked by SSRF allowlist/egress policy |
| DNS rebinding | Network egress controls still protect beyond URI validation |
| Redirect response with `Set-Cookie` | Cookie store applies domain/path/secure accurately |
| Retry after POST timeout | Never re-sent if outcome is unknown or idempotency lacks |

## 14. Incident Response: Partner Returns an Unexpected Redirect

When a deployment causes a service to send Bearer tokens to a new host:

1. **Identify the actual client:** JDK, Apache, OkHttp, Reactor Netty, Feign, or SDK; inspect injected redirect policy and request factory.
2. **Collect safe metadata:** source origin, status, target origin, hop count, redirect chain. Never demand logging raw `Authorization`/Cookies to debug.
3. **Audit credential propagation:** default headers, interceptors, filters, cookie handlers, proxy authenticators, mTLS contexts.
4. **Check input URLs:** can users, partner responses, or configs pass absolute URIs overriding `baseUrl`?
5. **Inspect redirect methods:** `301/302/303/307/308` statuses, whether methods/bodies were altered or replayed.
6. **Deny cross-origin by default** and allowlist new targets only if business-justified; approved targets receive separate credentials.
7. **Verify cookie stores:** scoped per tenant/partner, domain/path, host-only cookies, and `Secure`; never rely on ports for isolation.
8. **Check proxy/TLS/mTLS:** ensure proxy auth, client certs, and Bearer credentials cannot spill to another host.
9. **Add regression tests** for cross-host, cross-port, HTTPS-downgrade, signed-URL, and internal-target redirects.
10. **Monitor post-fix:** cross-origin redirects rejected, credential-leakage tests, outbound host distribution, and error rates.

If credentials may have been sent to an untrusted host, treat it as a **credential exposure incident**: revoke/rotate tokens, API keys, and sessions; inspect logs/audits; assess data exposure; and follow organizational incident response. Blocking redirects in code alone does not revoke leaked secrets.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming every client strips `Authorization` on cross-host redirects | Custom API keys/cookies/signatures may still be sent | Explicit redirect policy + transport-accurate tests |
| Using `startsWith()` to compare URLs | Attacker host mimics trusted prefix | Parse origin tuple |
| Comparing only hostname, dropping scheme/port | Credentials reach HTTP or another service port | Compare scheme + host + effective port |
| Treating subdomains of same registrable domain as same origin | Mixes privileges across services | Allowlist exact origins |
| Sharing one Bearer token across all URLs in `WebClient` | Token leaks when absolute URI overrides `baseUrl` | Per-origin/audience credential provider |
| Placing API key in global `defaultHeader` | Header rides along on multi-partner client | Attach headers per request after validation |
| Copying raw `Cookie` or `Set-Cookie` across redirects | Violates domain/path/secure scoping | Per-principal `CookieManager`/cookie jar |
| Assuming cookies are isolated by port | Cookies can apply on same host, different port | Separate store/client isolation |
| Copying `Proxy-Authorization` into `Authorization` | Leaks proxy credentials to origin | Use transport's proxy authenticator |
| Reusing HMAC signature after method/path/host change | Signature invalid or misapplied | Re-sign for the approved target |
| Letting `307/308` replay bodies to a new host | Payload leak / unintended side effects | Reject cross-origin; explicit replay policy |
| Enabling `ALWAYS` on credentialed clients | Can follow HTTPS → HTTP downgrades | Use `NEVER` and manual redirects |
| Blocking only HTTPS downgrades while allowing cross-origin | Token still leaks to another HTTPS host | Exact origin/target allowlist |
| Validating only initial URI, not `Location` | Redirect chain jumps to another host | Validate every hop |
| Sharing one mTLS client across all hosts | Client identity may be requested out of scope | Separate `SSLContext`/client per partner |
| WebClient filter attaches token while connector auto-follows | Filter may miss subsequent hops | Disable redirects at connector |
| Sharing a global `CookieManager` across all tenants | Session cookies leak across tenants | Scope cookie stores by credential/session |
| Assuming same-origin stops SSRF | Internal origins can still be reached | Destination allowlist + network egress controls |
| Logging full signed URLs for debugging | Leaks tokens embedded in queries | Log redacted origin/path templates |
| Unit-testing only the method's return value | Misses real requests sent to redirect target | MockWebServer test across two origins asserting request count |

## 16. Scenario Exercises

**Scenario 1.** `https://api.example:443` redirects to `https://api.example:8443`. Same origin?

**Answer:** No. Effective ports differ; credentials for origin `443` are not automatically granted to `8443`.

**Scenario 2.** `https://orders.example` redirects to `https://files.example`. Both hosts belong to the same company—can the orders Bearer token be sent to `files`?

**Answer:** Not by default. These are two distinct origins; `files`/CDN should receive its own credential only with matching registration/allowlist, or use a credential-free download URL.

**Scenario 3.** JDK client uses `Redirect.NORMAL`, blocking HTTPS → HTTP. Is that enough to prevent cross-host token leaks?

**Answer:** No. That policy does not replace origin allowlists and credential-propagation tests. Use `NEVER` on sensitive requests and handle redirects explicitly.

**Scenario 4.** Response includes `Set-Cookie: session=abc; Domain=example.com; Path=/`. Can you copy this string into a `Cookie` header on redirect?

**Answer:** No. `Set-Cookie` is a response directive containing attributes; a cookie store must parse and select cookies matching the target URI. Broad domains can expose cookies to subdomains, requiring store scoping and policy.

**Scenario 5.** Can two URLs on the same host but different ports receive the same cookie?

**Answer:** Yes, possibly. Cookie domain/path rules omit ports unlike origin tuples. If two services form separate security boundaries, never rely on ports to isolate cookie stores.

**Scenario 6.** A payment POST receives `307` to another host. The client preserves method/body per redirect semantics. Safe?

**Answer:** Not by default. `307` preserves method/body without authorizing cross-origin data transfer; deny cross-origin or enforce explicit policy and approved idempotency/replayability.

**Scenario 7.** `WebClient` has `baseUrl("https://orders.example")`, yet code calls `.uri("https://evil.example/collect")`. Can a filter trust `baseUrl` alone?

**Answer:** No. An absolute URI overrides `baseUrl`. The filter must inspect the final `request.url()` before attaching credentials, and the connector must disable out-of-policy redirects.

**Scenario 8.** A request sends `Proxy-Authorization` and `Authorization` simultaneously. Are both meant for the API origin?

**Answer:** No. `Proxy-Authorization` authenticates to the proxy; `Authorization` authenticates to the origin. Scope them separately and never copy proxy credentials to origins/redirects.

**Scenario 9.** A client holds an mTLS certificate for partner A, then follows a redirect to partner B. Can B ask for the client certificate?

**Answer:** Yes. The new TLS peer can request client authentication; the key manager/`SSLContext` determines which certificate is presented. Isolate TLS identities per partner and disallow default cross-origin redirects.

**Scenario 10.** The input URL is allowlisted, yet the server returns a redirect to `http://169.254.169.254/`. Is same-origin comparison enough?

**Answer:** No. That is both cross-origin and a sensitive target; validate every redirect hop, block private/link-local/metadata destinations, and enforce egress network controls.

## 17. Production Deployment Checklist

### Origin and Redirects

- [ ] Origins compared using **scheme + normalized host + effective port**.
- [ ] Exact origin/destination allowlist and appropriate path policies configured.
- [ ] URIs contain no userinfo; scheme, host, port, IDN, IPv6, and fragments validated.
- [ ] Automatic redirects disabled on credential-bearing requests, or safe behavior proven via integration tests.
- [ ] Every `Location` resolved and re-validated; max hops, loop detection, and missing/invalid `Location` handling in place.
- [ ] HTTPS → HTTP downgrades blocked.
- [ ] `301/302/303/307/308` handled accurately for methods/bodies; sensitive bodies never replayed to new hosts.
- [ ] Same registrable domain or same hostname with different port never treated as same origin.

### Credentials and Cookies

- [ ] `Authorization`, `Proxy-Authorization`, `Cookie`, API keys, HMAC/signatures, and custom secrets classified.
- [ ] Credential provider issues tokens per origin/audience/scope/principal rather than using one global default secret header.
- [ ] Cross-origin redirects rejected or limited to allowlisted targets with separate credentials.
- [ ] Cookie stores isolated per partner/session/tenant; `Set-Cookie` and `Cookie` never copied manually.
- [ ] Cookie domain/path/secure rules and lack of port scoping accounted for.
- [ ] Proxy credentials sent only to proxies; Bearer/API credentials sent only to matching origins.
- [ ] mTLS `SSLContext`/private keys scoped per partner with cross-origin redirects disabled.
- [ ] Signed URL/query secrets and sensitive headers excluded from logs and traces.

### Transport, SSRF, and Testing

- [ ] Redirect policies for JDK/RestClient/WebClient/OkHttp/Apache configured on the **actual transport**.
- [ ] User-supplied URLs and every redirect hop guarded against SSRF; DNS/egress policy enforced.
- [ ] Per-request and total logical-operation timeouts/deadlines set; cancellation creates no out-of-policy retries.
- [ ] Unit tests cover origin normalization, default ports, schemes, IDN/IPv6, and userinfo.
- [ ] Two-origin integration tests assert cross-origin targets receive zero `Authorization`/`Cookie`/API keys.
- [ ] Tests cover same-origin redirects, `307/308`, downgrades, redirect loops, and missing `Location`.
- [ ] `CookieManager`/cookie jar, proxy auth, and mTLS isolation verified for exact library/version.
- [ ] Logs/metrics record origin aliases, hops/statuses/rejection reasons without logging secrets or raw signed URLs.

**Key Takeaway:** `Authorization`, `Cookie`, `Proxy-Authorization`, API keys, signatures, and mTLS identities all carry **trust scopes**. Every redirect is a new request: **scheme, host, port, path, and allowlist** must be checked before sending. Disable automatic redirects by default for sensitive requests, never copy old headers/cookies/bodies to another origin, issue credentials strictly per target origin, and prove correctness with tests demonstrating **forbidden hosts receive zero requests and zero secrets**. HTTPS protects the wire to the chosen host; only outbound policy decides whether that host is authorized to receive secrets.
