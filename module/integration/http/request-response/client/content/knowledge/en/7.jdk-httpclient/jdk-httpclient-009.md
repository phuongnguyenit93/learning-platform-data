# Configuring HTTP Version, Redirects, Proxy, Cookies, and Authenticator

> **Chapter:** JDK HttpClient  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.  
> **Practice Scope:** `java.net.http.HttpClient` (available since JDK 11), `HttpRequest`, `HttpResponse`, and related APIs in `java.net`.

## 1. Five Configurations That Determine HTTP Client Path and Behavior

A request can have the right method, URI, headers, and JSON body and still fail because the client:

- Prefers HTTP/2 while a proxy or endpoint only operates reliably over HTTP/1.1.
- Automatically follows a redirect to another host, breaking the API contract or leaking credentials.
- Skips the deployment environment's mandatory egress proxy.
- Fails to preserve cookies across requests in a stateful login session.
- Fails to answer an origin or forward proxy authentication challenge, or sends the wrong credentials between them.

These factors do not exist in isolation. For instance, a **redirect** can change the origin, a **proxy** can challenge with `407`, **cookies** are scoped by domain/path, and an **authenticator** only responds when a server or proxy requests a supported scheme.

The goal of this lesson is to configure these components at proper boundaries and observe actual runtime behavior, rather than merely calling `HttpClient.newHttpClient()` and assuming every environment shares identical defaults.

```mermaid
flowchart LR
    A["Application / business logic"] --> B["HttpRequest<br/>URI, method, headers, body"]
    B --> C["HttpClient<br/>version, redirects,<br/>proxy, cookies, authenticator"]
    C --> D{"Proxy configured?"}
    D -- "Yes" --> P["Forward proxy<br/>may challenge 407"]
    D -- "No" --> E["Origin / Gateway"]
    P --> E
    E --> F{"Redirect?"}
    F -- "Yes, policy allows" --> G["New URI / origin may change"]
    G --> C
    F -- "No" --> H["HttpResponse<br/>status, headers, body, version, URI"]
```

By the end of this lesson, you will be able to:

1. Distinguish **preferred HTTP version** from the **actual HTTP version used** on the connection.
2. Choose `Redirect.NEVER`, `NORMAL`, or `ALWAYS` according to each endpoint's risk.
3. Configure `ProxySelector`, understand proxy vs. origin boundaries, and handle `407`.
4. Manage `CookieManager` by session scope, tenant, and security policy.
5. Use `Authenticator` properly for Basic/challenge flows, distinct from bearer tokens.
6. Test these configurations together with timeouts, retries, and logging using controllable servers/proxies.

## 2. Two Configuration Layers: HttpClient and HttpRequest

The JDK HTTP client is built using `HttpClient.newBuilder()` and used to dispatch many `HttpRequest`s. Separate **shared client-level** settings from **request-specific** data.

| Layer | Example API | Scope |
| --- | --- | --- |
| `HttpClient.Builder` | `version(...)` | Default preferred HTTP version for requests |
| `HttpClient.Builder` | `followRedirects(...)` | Automatic redirect-following policy |
| `HttpClient.Builder` | `proxy(...)` | Proxy selection rules for destinations |
| `HttpClient.Builder` | `cookieHandler(...)` | Mechanism to receive/store/send cookies |
| `HttpClient.Builder` | `authenticator(...)` | Credential provider when receiving HTTP authentication challenges |
| `HttpClient.Builder` | `connectTimeout(...)` | Time limit to establish a new connection |
| `HttpRequest.Builder` | `uri(...)`, `GET()`, `POST(...)` | Destination, method, and body of one request |
| `HttpRequest.Builder` | `version(...)` | HTTP version preference for a specific request |
| `HttpRequest.Builder` | `timeout(...)` | Request timeout per JDK contract |
| `HttpRequest.Builder` | `header(...)` / `setHeader(...)` | Application headers, e.g., `Accept`, `Authorization`, correlation ID |
| `HttpResponse` | `statusCode()`, `version()`, `uri()`, `previousResponse()` | Inspect outcome, actual version, post-redirect URI, and prior responses |

After `build()`, `HttpClient` settings cannot be edited directly. Changing proxy, cookie policy, or authenticator usually requires creating a newly configured client or designing a dynamic underlying configuration object if the API supports it and it has been tested. **Never create a new client for every API call**: reusing a client enables connection reuse and avoids wasting resources.

Starting example:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
```

This snippet only configures HTTP/2 preference, no automatic redirects, and connect timeout. It **does not yet** configure proxy, cookies, authenticator, request timeout, HTTP status handling, retries, or observability. Omitting a setting is not necessarily a bug: for stateless clients not using cookies, deliberately omitting a cookie handler can be the right choice.

## 3. HTTP Version: Preference Is Not a Guarantee

### 3.1. Selecting HTTP/1.1 or HTTP/2

JDK `HttpClient` provides `HttpClient.Version.HTTP_1_1` and `HttpClient.Version.HTTP_2`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/products"))
        .version(HttpClient.Version.HTTP_1_1)
        .GET()
        .build();
```

In the example, the client **prefers HTTP/2** by default, while the specific request **prefers HTTP/1.1**. If `HttpRequest.Builder.version(...)` is not called, the request inherits the client's choice.

**`Version` is a protocol preference, not a unilateral mandate forcing the server to use that exact version.** HTTP/2 over HTTPS is typically negotiated during TLS via **ALPN**. If the server, proxy, or connection does not support it, the JDK client can use HTTP/1.1. Plaintext HTTP paths may involve h2c upgrade mechanisms depending on the receiver; do not assume every server allows h2c.

JDK `HttpClient` does not provide an `HTTP_3` option in the `HttpClient.Version` enum of the API covered here. If a system requires HTTP/3/QUIC, evaluate an appropriate transport that supports it rather than assuming `HTTP_2` implies HTTP/3.

### 3.2. Checking the Actual Version on Response

```java
import java.net.http.HttpResponse;

// HttpResponse<String> response = client.send(
//         request, HttpResponse.BodyHandlers.ofString());
//
// System.out.println("HTTP version used: " + response.version());
// System.out.println("Final response URI: " + response.uri());
```

Only `response.version()` reveals the HTTP version used for the **received response**. Never infer from `client.version()` that HTTP/2 definitely ran on the wire. With proxies or redirects, each connection or hop can use a different HTTP version; `HttpResponse.version()` is not a complete report of every intermediate hop.

### 3.3. HTTP/2 Does Not Solve Everything Automatically

HTTP/2 supports multiplexing multiple streams over one connection depending on deployment conditions, which can reduce some connection-creation overhead. However:

- Server concurrent-stream caps, flow control, timeouts, and proxy behavior still affect throughput.
- An HTTP/2 connection does not guarantee lower latency for every workload; measure p95/p99 latency, timeouts, and errors as load rises.
- Headers are no longer serialized as simple HTTP/1.1 text lines on the wire, yet the meaning of `Authorization`, `Cookie`, and application fields remains preserved.
- Certain HTTP/1.1 connection-specific headers are invalid in HTTP/2; **do not manually force `Connection`, `Upgrade`, or `Host` to select a version**.
- Do not use version settings to mask TLS, proxy authentication, redirect, or timeout errors.

### 3.4. Diagnosing Errors That Occur Only with HTTP/2

When the same endpoint works over HTTP/1.1 yet fails over HTTP/2:

1. Record the **negotiated HTTP version** on the client and, if possible, on the gateway.
2. Compare behavior when calling the origin directly vs. through a proxy/load balancer.
3. Inspect TLS/ALPN, stream limits, HTTP/2 GOAWAY/resets, and idle timeout policies.
4. Test forcing `HTTP_1_1` preference as a control experiment, without adopting it as a permanent fix before finding the root cause.
5. Check whether requests include headers forbidden or incompatible with HTTP/2.

Avoid blaming every `IOException` on "HTTP/2 unsupported": the same exception can arise from DNS, TLS, proxies, or unstable networks.

## 4. Redirects: Automatic Forwarding Can Alter Request Meaning

When an origin returns a redirect code and `Location`, the client can follow the new URI **if policy allows**. While helpful for web browsing, automatic redirection needs careful scrutiny for APIs carrying authentication or side effects.

### 4.1. Three JDK Policies

| `HttpClient.Redirect` | Policy-Level Behavior | When to Consider |
| --- | --- | --- |
| `NEVER` | Does not follow redirects automatically | APIs with credentials, POSTs with side effects, strict host and status control |
| `NORMAL` | Follows standard redirects, **never** redirecting from HTTPS to HTTP | Known redirecting content/endpoints when preventing automatic TLS downgrade to plaintext |
| `ALWAYS` | Allows automatic redirects per client rules, including HTTPS → HTTP | Only when risks are truly understood and accepted; usually avoid as default for sensitive APIs |

Example:

```java
import java.net.http.HttpClient;

HttpClient cautious = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpClient browserLike = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();
```

`Redirect.NORMAL` blocks HTTPS → HTTP downgrades, yet **does not make every redirect safe**. An HTTPS URI can redirect to a **different HTTPS host** that is not the intended audience of the original access token. Determine credential, cookie, and proxy scopes and policies before enabling automatic following.

### 4.2. Redirect Status Codes Affect Method and Body

| HTTP Status | Primary Meaning | What to Verify on Client |
| --- | --- | --- |
| `301 Moved Permanently` | Resource has a long-term new URI | Some legacy compatibility behaviors convert POST to GET; verify actual method |
| `302 Found` | Alternate URI used temporarily | For POST, clients may change to GET for historical compatibility |
| `303 See Other` | Directs client to query another resource | Typically queries new URI via GET; HEAD has special rules |
| `307 Temporary Redirect` | Temporary redirect **preserving method and body** | POST can be replayed to new target; protect body and credentials |
| `308 Permanent Redirect` | Permanent redirect **preserving method and body** | Evaluate replay risk and verify destination is authorized |

`HttpClient` redirect behavior must be tested with the exact **status + method + BodyPublisher**; never deduce behavior solely from policy names. When replaying a body (especially on 307/308), non-replayable data or one-shot streams can fail. A POST partially processed by the first target before redirecting also requires **idempotency** analysis.

### 4.3. Detecting Whether a Redirect Occurred

`HttpResponse.uri()` returns the URI associated with the final response. With automatic redirects, `HttpResponse.previousResponse()` lets you inspect prior responses in the chain:

```java
import java.net.http.HttpResponse;

// HttpResponse<String> response = ...
//
// System.out.println("Final status: " + response.statusCode());
// System.out.println("Final URI: " + response.uri());
//
// for (var previous = response.previousResponse();
//      previous.isPresent();
//      previous = previous.get().previousResponse()) {
//     System.out.println("Prior status: "
//             + previous.get().statusCode());
// }
```

Do not judge success solely by the final status. A request from `/api` redirected across multiple URIs returning `200` can violate a "must only call the initial origin" requirement even when the final HTTP status succeeded. The `Location` header in a 3xx response is metadata to validate against an **allowlist and contract**, not a trusted address by default.

### 4.4. Manual Redirect Control

When using `Redirect.NEVER`, the application can validate redirects itself:

1. Accept only redirect statuses defined in the contract.
2. Read `Location`; if absent, do not fabricate a destination.
3. Resolve relative URIs against the response URI.
4. Allow only HTTPS scheme and verified hosts/ports.
5. Resend `Authorization`, `Cookie`, custom secret headers, and request bodies only after confirming credential scope and method semantics.
6. Bound hop counts, total deadline, and prevent redirect loops.

Example **same-origin** check as a starting point (not a replacement for application DNS/IP/SSRF allowlists):

```java
import java.net.URI;

static int effectivePort(URI uri) {
    if (uri.getPort() >= 0) return uri.getPort();
    if ("https".equalsIgnoreCase(uri.getScheme())) return 443;
    if ("http".equalsIgnoreCase(uri.getScheme())) return 80;
    return -1;
}

static boolean sameOrigin(URI a, URI b) {
    return a.getScheme() != null
            && b.getScheme() != null
            && a.getHost() != null
            && b.getHost() != null
            && a.getScheme().equalsIgnoreCase(b.getScheme())
            && a.getHost().equalsIgnoreCase(b.getHost())
            && effectivePort(a) == effectivePort(b);
}
```

Identical hostnames do not guarantee the server/IP is always trusted; applications exposed to SSRF risks must also evaluate DNS rebinding, egress proxies, and internal IP ranges. **Never turn an untrusted redirect into a new request carrying a bearer token.**

## 5. Proxy: Routing Connections Does Not Change the API URI

Many enterprise systems disallow direct outbound Internet calls from applications. Outbound connections must pass through a **forward proxy** for egress policies, auditing, or caching. `ProxySelector` decides which proxy to use for a URI.

```mermaid
sequenceDiagram
    participant A as Application
    participant C as JDK HttpClient
    participant P as Forward proxy
    participant O as Origin API
    A->>C: HttpRequest https://api.example.test/orders
    C->>P: Select proxy + establish connection
    opt HTTPS over HTTP proxy
        C->>P: CONNECT api.example.test:443
        P-->>C: HTTP 200 (tunnel established)
        C->>O: TLS inside tunnel
    end
    C->>O: HTTP request to origin
    O-->>C: HTTP response
    C-->>A: HttpResponse
```

The diagram shows a common HTTP proxy path. In practice, a proxy can reject CONNECT, demand `407` authentication, restrict destinations, or perform TLS inspection. **Test the HTTP client against the real deployment infrastructure**, rather than extrapolating from direct laptop tests.

### 5.1. Fixed Proxy with ProxySelector.of

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient viaProxy = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .connectTimeout(Duration.ofSeconds(3))
        .build();
```

`ProxySelector.of(...)` fits when using a fixed HTTP proxy for destinations handled by this selector. It **does not automatically create proxy-bypass rules for localhost, internal services, or test environments**. If some hosts require direct connections, provide a selector with explicit rules or create separate clients per downstream group.

Do not confuse the proxy URL with the request URI: the request still targets `https://api.example.test/v1/orders`; the proxy is an intermediary chosen at the connection layer. Routing through a proxy alters DNS/TLS diagnostics, yet does not make the proxy the business server the client wants to address.

### 5.2. Conditional ProxySelector

Simple example: connect directly for loopback addresses in tests while routing other hosts through a proxy. **This is an illustrative policy only**, not a complete secure egress solution.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Proxy;
import java.net.ProxySelector;
import java.net.SocketAddress;
import java.net.URI;
import java.util.List;

ProxySelector selector = new ProxySelector() {
    private final Proxy corporate = new Proxy(
            Proxy.Type.HTTP,
            new InetSocketAddress("proxy.corp.example", 3128));

    @Override
    public List<Proxy> select(URI uri) {
        String host = uri.getHost();
        if (host != null &&
                ("localhost".equalsIgnoreCase(host)
                || "127.0.0.1".equals(host))) {
            return List.of(Proxy.NO_PROXY);
        }
        return List.of(corporate);
    }

    @Override
    public void connectFailed(URI uri, SocketAddress address,
                              IOException cause) {
        // Send to metrics/logs with sensitive data stripped.
        // Do not log full URI query or credentials.
    }
};
```

In production operations, also account for IPv6 loopback (`::1`), DNS resolution, internal hosts, and blocked IP addresses per **real egress policy**, without extending the example into unintended proxy bypasses. When flexible routing is needed, coordinate with network administrators and test real behavior.

### 5.3. System Proxy vs. Explicit Configuration

The JDK provides `ProxySelector.getDefault()` and related JVM/network settings; scope and defaults depend on the environment and how the application is launched. When using the environment's selector, pass it explicitly to the client if non-null:

```java
import java.net.ProxySelector;
import java.net.http.HttpClient;

ProxySelector systemSelector = ProxySelector.getDefault();
HttpClient.Builder builder = HttpClient.newBuilder();
if (systemSelector != null) {
    builder.proxy(systemSelector);
}
HttpClient client = builder.build();
```

Do not assume environment variables like `HTTP_PROXY`/`HTTPS_PROXY` are always read by the JDK the same way `curl` reads them. Java system properties and proxy settings are supported differently depending on API and environment; verify via actual tests and documentation for the runtime in use.

For certain deployments or complex proxy setups (PAC, SOCKS, specialized proxy mTLS), JDK `HttpClient` capabilities have limits; do not assume every `java.net.Proxy` type is equally supported by the transport. The JDK HTTP client primarily uses HTTP proxies within its API capabilities. If requirements exceed these capabilities, evaluate an appropriate transport and note dependency/maintenance costs.

### 5.4. Separating Proxy Errors from Origin Errors

| Symptom | Where It May Occur | Initial Action |
| --- | --- | --- |
| `407 Proxy Authentication Required` | Forward proxy | Check proxy credentials, `Proxy-Authenticate`, and CONNECT policy |
| `401 Unauthorized` | Usually origin/gateway protecting a resource | Check `WWW-Authenticate`, bearer token, or API auth |
| `403 Forbidden` | Proxy or origin depending on emitter | Identify the hop returning status, network policy, and auth |
| `502` / `503` / `504` | Proxy/gateway or upstream | Correlate logs/traces, timeouts, backend health |
| Connect timeout to proxy | TCP connection to proxy failed in time | Check proxy address, firewall, DNS, and routing |
| TLS handshake error after CONNECT | TLS setup to origin via tunnel or TLS inspection | Check trust store, hostname, CA, egress policy |

Never convert every `407` into `401`: those are two authentication mechanisms with **different credential recipients**.

## 6. Cookies: HTTP-Layer Session State Needs Clear Scope

Cookies allow a server to send `Set-Cookie`, and the client to send `Cookie` in later requests matching domain/path/expiry policies and cookie attributes.

```http
HTTP/1.1 200 OK
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly
```

Subsequently, over an HTTPS connection within matching scope:

```http
GET /v1/profile HTTP/1.1
Host: accounts.example.test
Cookie: session=opaque-session-id
```

Not every HTTP client persists cookies automatically. With the JDK, specify a `CookieHandler` — typically `CookieManager` — when the application needs it.

### 6.1. Configuring CookieManager

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager cookies = new CookieManager();
cookies.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .build();
```

`CookieManager` uses a `CookieStore` to record cookies from responses and enforce acceptance policies. The default cookie store fits an in-memory run; **it does not persist across application restarts by default**. If durable persistence or encryption at rest is needed, design it separately.

### 6.2. Choosing Cookie Acceptance Policy

| `CookiePolicy` | General Meaning | Considerations |
| --- | --- | --- |
| `ACCEPT_NONE` | Rejects storing received cookies | Fits APIs using bearer/tokens with no stateful session |
| `ACCEPT_ORIGINAL_SERVER` | Accepts cookies matching origin policy per `CookieManager` | Common starting point for cookie-based sessions |
| `ACCEPT_ALL` | Accepts more broadly | Expands risk surface; do not pick just to "make cookies work" |

Cookie policy governs **acceptance**, whereas cookie domain/path/expiry/Secure attributes govern **sending** cookies. When an API uses both redirects and cookies, test which host/path receives cookies after redirects.

### 6.3. Never Share Cookies Indiscriminately Across Tenants and Users

One `HttpClient` with a `CookieManager` can serve many requests. If the application handles multiple users or tenants, a shared cookie jar can leak one user's session into another user's request **when sharing the same domain/path scope**.

Consider:

- **Stateless APIs:** do not configure a cookie handler if unnecessary; prefer explicit per-request auth.
- **One dedicated technical account:** can use a dedicated cookie jar for that specific credential/downstream.
- **Multiple users/tenants:** isolate cookie jars or clients by security principal/tenant, managing lifecycle and resource bounds; never use one global shared jar.
- **Test isolation:** create a fresh CookieManager per test or clear the cookie store; avoid one test polluting the next.

### 6.4. Why JDK CookieManager Is Not a Browser

Browser cookies involve extensive rules around `SameSite`, `HttpOnly`, third-party policies, and web contexts. JDK's `CookieManager` is not a browser with full protections and navigation logic. Do not assume it enforces all browser behaviors, especially regarding CSRF, SameSite, or modern cookie policies.

`Secure` indicates the cookie should only be sent over an appropriately secure channel; `HttpOnly` primarily restricts access from browser scripts and **does not replace protecting cookies inside a Java application**. When cookies act as credentials, do not log raw values, forward them to other origins, or persist them without access controls.

## 7. Authenticator: Responding to HTTP Authentication Challenges

`java.net.Authenticator` supplies `PasswordAuthentication` when the client encounters an eligible authentication challenge, such as `401` from a server or `407` from an HTTP proxy. Do not confuse it with an **OAuth access token manager** for Bearer APIs.

### 7.1. 401 and 407 Require Two Different Credential Sources

```mermaid
sequenceDiagram
    participant C as HttpClient
    participant P as Forward proxy
    participant S as Origin
    C->>P: CONNECT or HTTP request
    P-->>C: 407 Proxy Authentication Required
    C->>C: Authenticator looks up proxy credentials
    C->>P: Retry per proxy challenge
    P->>S: Connect/forward to origin
    S-->>C: 401 Unauthorized (if origin also requires auth)
    C->>C: Authenticator looks up origin credentials, if allowed
    C->>S: Request authenticated per origin challenge
    S-->>C: HTTP response
```

The diagram is conceptual: the HTTP client may establish a TLS tunnel, receive challenges, and retry across different transport steps. Authenticator **does not automatically fetch OAuth tokens from an identity provider**, and a challenge does not guarantee authentication succeeds.

| Challenge Source | Status | Challenge Header | Outgoing Credential Header |
| --- | --- | --- | --- |
| Origin / resource server | `401` | `WWW-Authenticate` | `Authorization` |
| Forward proxy | `407` | `Proxy-Authenticate` | `Proxy-Authorization` |

This distinction matters when an HTTP client traverses a corporate forward proxy while calling an API secured by a Bearer token. **Never pass origin tokens as proxy credentials or vice versa.**

### 7.2. Example Authenticator Restricted to a Known Proxy

```java
import java.net.Authenticator;
import java.net.PasswordAuthentication;

final class CorporateProxyAuthenticator extends Authenticator {
    private final String username;
    private final char[] password;

    CorporateProxyAuthenticator(String username, char[] password) {
        this.username = username;
        this.password = password.clone();
    }

    @Override
    protected PasswordAuthentication getPasswordAuthentication() {
        if (getRequestorType() == Authenticator.RequestorType.PROXY
                && "proxy.corp.example".equalsIgnoreCase(
                        getRequestingHost())) {
            return new PasswordAuthentication(username, password);
        }
        return null;
    }
}
```

This illustrates **restricting where credentials are issued**. Production also needs port verification, scheme/challenge checks, secret rotation, and password storage policies. `PasswordAuthentication` can serve JDK-supported schemes for a challenge, though not every scheme is enabled in every environment. Specifically, some JVM setups restrict Basic authentication for HTTP proxy tunneling; **never disable security restrictions just to get past a 407** without a risk assessment.

The code keeps a copy of `char[]` to avoid depending on the caller's array; secret management and lifecycle zeroing still require proper security practices. Never print username/password or embed passwords in exceptions or logs.

### 7.3. Configuring Proxy and Authenticator Together on HttpClient

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .authenticator(new CorporateProxyAuthenticator(
                proxyUsername, proxyPassword))
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`proxyUsername` and `proxyPassword` in the example represent variables supplied by the application's secret store; they are intentionally undeclared to stress **never hardcoding credentials**. If placing this snippet into a standalone Java file, declare/load these two variables from controlled secret configuration.

### 7.4. Bearer Tokens Are Not Equivalent to Authenticator

OAuth/Bearer APIs usually expect:

```http
Authorization: Bearer <access-token>
```

In the JDK:

```java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/orders"))
        .header("Authorization", "Bearer " + accessToken)
        .GET()
        .build();
```

`accessToken` is supplied by a validated credential/token provider. `Authenticator` does not automatically execute OAuth token issuance, refresh, or exchange flows. For Bearer tokens, applications typically attach the header to **the specific request** and handle `401` per the token provider's contract.

Never set tenant A's access token as a default header on a client shared with tenant B. On redirects, only send tokens to URIs verified for the right **scheme/authority/audience**. For Basic authentication, strictly avoid plaintext HTTP on untrusted networks: Base64 in `Authorization: Basic ...` is merely an encoding, not confidentiality protection.

### 7.5. Authenticator Does Not Replace a Retry Policy

When a server challenges for authentication, transport may execute challenge/response steps. That **does not** mean "freely replay any request with side effects." For non-replayable body streams, retries can fail. For transaction-creating POSTs, idempotency per contract is still needed, especially if the caller loses the response due to network errors.

If authentication fails repeatedly, avoid sending credentials infinitely. Log sanitized status, error code, and correlation ID, never raw challenges or secrets containing sensitive details.

## 8. Controlled Combined Configuration Example

The Java 11+ sample below illustrates combining **HTTP version, redirects, cookies, proxy, and authenticator** inside a single client dedicated to one downstream.

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import java.time.Duration;

public final class PartnerHttpClient {
    private final HttpClient http;

    public PartnerHttpClient(String proxyUser, char[] proxyPassword) {
        CookieManager cookieManager = new CookieManager();
        cookieManager.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        this.http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                // Choose NEVER so the application validates Location manually.
                .followRedirects(HttpClient.Redirect.NEVER)
                .proxy(ProxySelector.of(new InetSocketAddress(
                        "proxy.corp.example", 3128)))
                .cookieHandler(cookieManager)
                .authenticator(new CorporateProxyAuthenticator(
                        proxyUser, proxyPassword))
                .connectTimeout(Duration.ofSeconds(3))
                .build();
    }

    public HttpResponse<String> fetch(long id, String bearerToken)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://partner.example.test/api/orders/" + id))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + bearerToken)
                .GET()
                .build();

        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
```

**Explanation:**

- HTTP/2 is a **preference**; inspect `response.version()` for the real outcome.
- `NEVER` lets the caller inspect `3xx` and `Location` before deciding whether to send onward.
- Proxy is set explicitly; the current configuration routes **every endpoint called by this client through the proxy**, unless replaced with a conditional selector.
- The cookie jar belongs solely to this `PartnerHttpClient` instance. Never share one instance across multiple tenants/users outside the same session scope.
- The Authenticator in the example supplies **only** proxy credentials. The origin's Bearer token is placed on each request.
- `connectTimeout` applies to establishing new connections; `HttpRequest.timeout` bounds the request per the JDK API. A workflow deadline covering manual redirects, retries, and multiple calls **must be managed at a higher layer**.
- `HttpResponse<String>` is a raw result; the adapter layer must map 2xx/3xx/4xx/5xx and transport exceptions to the business contract.

**This is a configuration illustration, not a runnable copy-paste guide:** `*.example.test` hosts are hypothetical. Provide real proxies/credentials via secret management, enforce trust/TLS policies, cap body sizes, map statuses, add monitoring, and test abnormal networks before production use.

### 8.1. When Should You Create Multiple HttpClients?

There is no rigid rule of "only one HttpClient for the whole application." Instead:

- Reuse **one HttpClient** for a group of calls sharing the same proxy, cookie jar, authenticator, TLS, and redirect policy.
- Create separate clients when **security principal, tenant, proxy route, cookie store, or trust policy** differs and cannot be safely isolated at the request level.
- Avoid creating a new client per request just to pass a Bearer token — that belongs on `HttpRequest`.
- Align client/transport lifecycle with component lifecycle, managing connection reuse, idle connections, and shutdown/resource cleanup per the JDK in use.

On newer JDKs, `HttpClient` provides additional lifecycle/shutdown APIs compared to JDK 11; do not copy newer-version APIs into older projects without checking runtime compatibility. This lesson uses foundational APIs present since JDK 11.

## 9. Interactions Among Redirects, Cookies, Proxy, and Authenticator

### 9.1. One Request Can Traverse Multiple Decisions

Suppose the application calls `https://api.partner.test/login` through a corporate proxy:

1. `ProxySelector` chooses the forward proxy.
2. Proxy demands `407`; `Authenticator` is invoked for the **proxy** if it presents a challenge the client handles.
3. Proxy permits the tunnel; client performs TLS with the endpoint per trust policy.
4. Origin returns `200` and `Set-Cookie`; `CookieManager` considers storing the cookie.
5. Next request to a matching URI can attach `Cookie` from the cookie jar.
6. Origin returns `302 Location: /home`; if redirect policy allows, client can call the new URI.
7. If the new URI changes host, cookie and Authorization scopes must be re-evaluated; **both using HTTPS does not guarantee credentials apply**.

### 9.2. Matrix of Easily Confused Decisions

| Observation | What Not to Conclude | What to Verify |
| --- | --- | --- |
| `version(HTTP_2)` yet response is `HTTP_1_1` | "HttpClient is misconfigured" | Server, ALPN, proxy/h2c, and negotiated response version |
| `NORMAL` follows 302 to another HTTPS host | "NORMAL protected all credentials" | Redirect host allowlist, token audience, cookie scope |
| `407` before TLS to origin | "Target API rejected bearer token" | **Proxy** auth, CONNECT, realm, network policy |
| `401` after passing proxy | "Proxy needs a different password" | Origin auth scheme and Bearer token/scope |
| Cookie not sent on subsequent request | "CookieManager is broken" | Domain, Path, Secure, expiry, policy, jar, and target URI |
| Cookie sent for wrong user/tenant | "HTTP client mixed up sessions" | CookieManager shared across principals |
| POST hits 307/308 | "Redirect is just a URL change" | Body replay, side effects, retry/idempotency |
| Received 200 after redirect | "Request reached original origin" | `response.uri()` and `previousResponse()` |
| Timeout while following redirect | "Origin did not process earlier hop" | Distinguish attempts/hops and unknown outcomes |
| Logs contain `Cookie`/`Authorization` | "Just ordinary headers" | Redaction across client, gateway, APM, and proxy |

### 9.3. Preventing Credential Leaks Across Host Changes

Suppose origin A returns:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
```

If the initial request carried `Authorization: Bearer ...`, the application must determine whether calling `other.example.test` is allowed and **never forward credentials automatically** without explicit trust rules. Headers such as `Cookie`, `X-API-Key`, `X-Tenant-ID`, or custom signatures can also contain sensitive data.

**Pragmatic recommendation:** for APIs with credentials and side effects, start with `Redirect.NEVER` as the default; enable `NORMAL` or manual following only after confirming the provider's redirect policy and testing cross-origin cases.

## 10. Handling Errors Related to These Configurations

Separate HTTP status errors from transport errors:

| Scenario | Client Signal | Handling Direction |
| --- | --- | --- |
| Origin requires authentication | `401` + `WWW-Authenticate` when present | Check scheme, token, audience, permissions; do not retry infinitely |
| Origin denies permission | `403` | Check policy, scope, tenant; do not swap auth blindly |
| Proxy requires authentication | `407` + `Proxy-Authenticate` | Check `ProxySelector`, proxy credentials, and restrictions |
| Redirect blocked by `NEVER` | `301`/`302`/`307`/`308` response returned to caller | Inspect `Location`, method/body, and allowlist |
| Redirect loop | Client stops following or fails per mechanism | Enforce hop limit and log redirect history |
| DNS/connect timeout | `IOException`/related exception, no valid HTTP response | Inspect proxy routing, DNS, firewall, deadline |
| TLS handshake/certificate | TLS/SSL exception | Check CA, hostname, mTLS, TLS inspection; do not disable verification |
| Cookie expired or rejected by server | May see `401`, `302` to login, or API-specific error | Check cookie jar/scope/session protocol |
| HTTP/2 stream/reset error | Transport exception or single-stream failure | Compare versions, load, proxy, server logs |
| Timeout after POST/redirect | Caller lacks certain outcome | Handle unknown outcome, idempotency/reconciliation |

For `send()`, the JDK normally **returns `HttpResponse` for 4xx/5xx codes** rather than throwing solely for HTTP status. Conversely, failing to get a response due to timeout/reset/TLS must not be turned into "server returned 500."

## 11. Testing Configurations with Controlled HttpServer and Proxy

A unit test checking only that `HttpClient.newBuilder().version(...)` was called does not prove which version was negotiated. Use integration tests to observe **real responses**, redirect chains, cookies on subsequent requests, and auth challenges.

### 11.1. Recommended Test Matrix

| Test | Setup | Expectation |
| --- | --- | --- |
| HTTP/2 preference with HTTP/1.1 server | JDK `HttpServer` serving only HTTP/1.1 | Client falls back and `response.version()` reflects HTTP/1.1 |
| Server HTTP/2 over TLS | Test server supporting ALPN/h2 | `response.version()` reflects negotiated protocol, not just builder preference |
| Redirect.NEVER | Server returns `302 Location` | Caller sees 302 and `Location`, does not follow |
| Redirect.NORMAL | Server returns `302` to valid HTTPS endpoint | Follows only if policy allows; records final URI |
| Redirect HTTPS → HTTP | Server returns `Location` down to HTTP | `NORMAL` does not auto-follow downgrade |
| Redirect 307/308 with POST | Server returns Location to another endpoint | Verify method/body, side effects, replay, and auth scope |
| Redirect to untrusted host | Server returns external Location | Does not forward bearer token/custom secrets outside policy |
| Mandatory proxy | Path only open via test proxy | Request hits proxy; no unintended bypass |
| Localhost bypass | Selector allows direct loopback | Local tests skip corporate proxy |
| Proxy returns 407 | Mock proxy with `Proxy-Authenticate` | `Authenticator` supplies right proxy credentials or fails cleanly |
| Origin returns 401 | Server with `WWW-Authenticate` | Does not accidentally send proxy credentials to origin |
| Cookie set then sent back | `Set-Cookie` and follow-up request in same scope | `CookieManager` saves and sends matching cookie |
| Cookie with differing path/domain/expiry | Multiple endpoints and cookies with varied attributes | Does not send cookie out of scope |
| Two users sharing host | Two isolated cookie jars | Session cookies never mix |
| Redirect and cookie | Set-Cookie before redirect | Cookie follows matching domain/path/Secure and policy |
| TLS/proxy/DNS failure | Fault injection | Transport failures classified separately from 401/407 |
| Large body/error | Server sends long or slow data | Body limits and deadlines respected |
| Logging | Test fake secrets in Authorization/Cookie | Raw credentials absent from logs/traces |

### 11.2. Java 11+ Integration Test for Redirects and Cookies

The test below uses `com.sun.net.httpserver.HttpServer` (`jdk.httpserver` module) with JUnit Jupiter. It requires no Internet or real proxy; HTTP is used on **loopback solely inside the test**, not as a production security configuration.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class JdkClientConfigurationTest {
    @Test
    void followsRedirectAndKeepsCookieWithinScope() throws Exception {
        AtomicReference<String> seenCookie = new AtomicReference<>();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/session", exchange -> {
            byte[] body = "ready".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add(
                    "Set-Cookie", "sid=test-only; Path=/; HttpOnly");
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.createContext("/begin", exchange -> {
            exchange.getResponseHeaders().set("Location", "/target");
            exchange.sendResponseHeaders(302, -1);
            exchange.close();
        });

        server.createContext("/target", exchange -> {
            seenCookie.set(exchange.getRequestHeaders().getFirst("Cookie"));
            byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.start();
        try {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort());

            CookieManager cookies = new CookieManager();
            cookies.setCookiePolicy(CookiePolicy.ACCEPT_ORIGINAL_SERVER);
            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_2)
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .cookieHandler(cookies)
                    .build();

            client.send(
                    HttpRequest.newBuilder(base.resolve("/session"))
                            .GET().build(),
                    HttpResponse.BodyHandlers.discarding());

            HttpResponse<String> result = client.send(
                    HttpRequest.newBuilder(base.resolve("/begin"))
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, result.statusCode());
            assertEquals("/target", result.uri().getPath());
            assertTrue(result.previousResponse().isPresent());
            assertEquals(302,
                    result.previousResponse().orElseThrow().statusCode());
            assertEquals("ok", result.body());
            assertTrue(seenCookie.get() != null
                    && seenCookie.get().contains("sid=test-only"));
            // HttpServer here only supports HTTP/1.1:
            assertEquals(HttpClient.Version.HTTP_1_1, result.version());
        } finally {
            server.stop(0);
        }
    }
}
```

Lessons learned:

- `version(HTTP_2)` sets a **preference**, not forcing `HttpServer` into HTTP/2.
- `Redirect.NORMAL` follows same-origin 302 in the test; `previousResponse()` reveals the prior 302 status.
- The cookie jar sends `sid` in the follow-up request within scope; the test verifies the actual header at the server.
- No proxy is enabled in this test; testing a proxy requires running a separate **mock HTTP proxy** and verifying requests/CONNECT and 407 status.

### 11.3. Testing Basic Authenticator with a Controlled Challenge

An additional test should configure a local origin:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="test"
```

Then attach an `Authenticator` returning `PasswordAuthentication` only when `getRequestorType() == SERVER` and `getRequestingHost()` is loopback. When the client receives the challenge, verify the retry carries the right credentials **for the test origin**, does not forward proxy credentials, and stops if authentication fails.

Never use HTTP Basic over real unprotected networks merely because a loopback test passed. To test `407`, you need a **test HTTP proxy** issuing `Proxy-Authenticate` challenges; an origin returning 401 **does not replace** proxy authentication testing.

### 11.4. Fault Testing: Proxy Reset, Redirect Loop, and Cookie Leak

Simulate:

1. Proxy returns 407 three times due to wrong password — client must not retry infinitely.
2. Proxy accepts CONNECT then drops the tunnel during handshake — return transport failure, never fabricate `HTTP 500`.
3. Server A returns 302 to host B on a request carrying an initial bearer token — verify client/app policy does not leak the token.
4. Two URIs redirect back and forth — stop per hop limit and deadline.
5. Session A and session B share a domain for different tenants — cookies never mix.
6. 307 after POST using a non-replayable body stream — ensure failure is handled cleanly or auto-redirect is disabled.
7. Server supports only HTTP/1.1 — requests preferring HTTP/2 handle fallback validly.

Note that tests depending on real networks can be flaky. Use local addresses, deterministic test servers/proxies, and well-separated wait durations rather than random Internet failures.

## 12. Observability and Security When Configuring JDK HttpClient

A configuration passing on a developer laptop yet failing in production usually involves the **actual network path**, not just Java APIs. When investigating, record:

| Attribute | Why Useful? | Safe Recording Approach |
| --- | --- | --- |
| Response HTTP version | Verifies fallback/negotiation | Record `HTTP_1_1` or `HTTP_2`, never infer from config |
| Normalized final URI origin | Checks whether request redirected | Record scheme + host + route template only; redact sensitive queries |
| Redirect count/status | Diagnoses loops and method changes | Count `previousResponse()` or trace per hop |
| Proxy route | Separates direct from proxy | Record route name/proxy alias, never proxy credentials |
| Proxy auth challenge | Distinguishes `407` from `401` | Record status code and sanitized realm if permitted |
| Cookie jar identity | Detects cross-tenant sharing bugs | Record safe logical label, **never log Cookie/Set-Cookie** |
| Connect/request timeout | Categorizes slow phases | Record config and elapsed time, never log secrets |
| Retry/attempt count | Detects retry amplification | Use bounded attempt numbers |
| Correlation/trace ID | Joins logs across hops | Validate length and charset; avoid using as metric label |
| HTTP status and exception | Separates HTTP errors from transport | Never turn `IOException` into a fabricated status |

### 12.1. Never Disable TLS Verification to "Fix a Proxy"

If HTTPS through a proxy fails due to certificate chain or hostname verification, **do not** swap in an `SSLContext` that trusts all certificates in production. Inspect the CA, trust store, proxy TLS inspection certificates, SNI, and egress policies. Workarounds for localhost tests must never leak into real environments.

### 12.2. Never Log Authorization, Cookie, or Proxy-Authorization

All three credential types can appear in HTTP requests yet belong to distinct scopes:

- `Authorization` targets the origin resource.
- `Proxy-Authorization` targets the HTTP proxy.
- `Cookie` can hold origin-issued session tokens.

They must be redacted across logs, traces, HTTP debug dumps, exceptions, and telemetry. When implementing request/response logging in interceptors or wrappers, use an explicit allowlist of safe headers instead of logging everything and hoping a filter catches secrets later.

### 12.3. Place Timeouts at the Right Layer

`HttpClient.Builder.connectTimeout(...)` only bounds creating **new connections** per API semantics. `HttpRequest.Builder.timeout(...)` bounds one request per JDK. Yet a workflow may span DNS, proxy connection, CONNECT, TLS, redirects, retries, polling, and JSON processing. The **total business deadline** must be managed separately so cumulative attempts cannot exceed the budget.

If each attempt has a 5-second timeout and the client retries three times, total time can exceed 15 seconds once backoff and processing are added; never report "business timeout is 5 seconds" just because each request uses `timeout(Duration.ofSeconds(5))`.

## 13. Practical Scenarios

### Scenario A — API Returns 301 with Bearer Token

An application calls `https://orders.example.test/v1/orders` with a bearer token and automatically follows a redirect to `https://legacy.example.test/v1/orders`.

**Questions:**

1. Does `Redirect.NORMAL` block this redirect solely because the hostname changed?
2. What should happen before resending the token?
3. How do you verify which URI the request actually hit?

**Hints:** `NORMAL` primarily blocks HTTPS-to-HTTP downgrades and does not validate token audience. You need an allowlist and token policy; you can use `NEVER` to inspect `Location` manually. Check `HttpResponse.uri()` and the `previousResponse()` chain; log version/redirects without leaking sensitive data.

### Scenario B — 407 in Production, 200 on Laptop

Laptop direct calls succeed. Staging uses a forward proxy and hits `407 Proxy Authentication Required`.

**Questions:**

1. Should you change the API Bearer token to fix 407?
2. How should `ProxySelector` be checked?
3. Which API should `Authenticator` use to separate proxy from origin?

**Hints:** Do not change the bearer token to fix 407. Verify requests route through the proxy, inspect `Proxy-Authenticate` challenges and proxy credentials; use `getRequestorType()` to distinguish `PROXY` from `SERVER` and restrict host/port. Check Basic/CONNECT and TLS policies without disabling security as a quick fix.

### Scenario C — Two Tenants' Session Cookies Mix

A singleton `HttpClient` has a shared `CookieManager` across 2,000 tenants. Two tenants call the same `accounts.partner.test` host, and then the server receives the wrong session cookie.

**Question:** Should you change the cookie policy or redesign the client/jar lifecycle?

**Hint:** The root cause is **sharing a cookie store across distinct security principals**. Separate jars/clients by controlled scope or switch to stateless auth if upstream supports it. Changing `ACCEPT_ALL` to `ACCEPT_ORIGINAL_SERVER` will not resolve collisions on the same origin/path.

### Scenario D — HTTP/2 Resets Through a Gateway

With HTTP/2 preference, stream reset rates spike. Switching preference to HTTP/1.1 makes errors vanish in testing.

**Question:** Can you conclude the Java code is buggy?

**Hint:** Not yet. Observe `response.version()` on successful calls, inspect ALPN, HTTP/2 per hop, stream limits, idle timeouts, and gateway logs. The HTTP/1.1 comparison is useful evidence, not yet the root cause.

### Scenario E — 307 Redirect After POST

Client sends an order-creation POST; origin returns `307 Temporary Redirect`. Client automatically replays the POST to the new URI, but the body is a single-read stream. The caller gets an error and retries the entire request.

**Question:** What is the risk?

**Hint:** `307` preserves method/body on redirect, whereas the body publisher may not be replayable. Blind retries risk creating duplicate transactions if the first attempt had partial effects. Control redirects, use replayable bodies when contracts permit, and enforce idempotency/reconciliation for operations with side effects.

## 14. Implementation Checklist

- [ ] Identified actual runtime JDK version and recognize `HttpClient.Version` is a preference, not a negotiation guarantee.
- [ ] Inspected `response.version()` against real servers/gateways and compared HTTP/1.1 vs. HTTP/2 where needed.
- [ ] Selected `Redirect.NEVER`/`NORMAL`/`ALWAYS` based on security and API requirements, not guesswork.
- [ ] Evaluated the impact of 301/302/303/307/308 redirects on method, body, and idempotency.
- [ ] Constrained redirect host/scheme/port, validated `Location`, and blocked forwarding credentials outside allowlists.
- [ ] Configured `ProxySelector`, bypass rules, egress proxy, and verified from the real deployment environment.
- [ ] Distinguished origin `401` from proxy `407`, and `Authorization` from `Proxy-Authorization`.
- [ ] `Authenticator` supplies credentials only for matching host/port/role and allowed challenges; bearer tokens managed separately.
- [ ] Decided whether cookies are needed; if so, `CookieManager` and `CookiePolicy` match the contract.
- [ ] Cookie jar is never wrongly shared across users/tenants; tested Domain, Path, Secure, expiry, and redirects.
- [ ] Configured connect timeout, request timeout, and overall deadline with bounded retries/backoff.
- [ ] Separated HTTP 3xx/4xx/5xx from transport errors, timeouts, TLS failures, resets, and unknown outcomes.
- [ ] Tested proxy `407`, redirect loops, cross-host redirects, HTTP version fallback, cookie persistence, and isolation.
- [ ] No bearer tokens, cookies, proxy credentials, or sensitive queries logged; metrics avoid high-cardinality IDs.
- [ ] Never disabled TLS/hostname verification or broadened proxy bypasses uncontrolled as a temporary fix.

**Key Takeaway:** `HttpClient.version(...)` selects the **preferred protocol**, `followRedirects(...)` controls **automatic URI redirection**, `proxy(...)` controls the **connection path**, `cookieHandler(...)` manages **session state**, and `authenticator(...)` supplies credentials for **HTTP authentication challenges**. A reliable HTTP client must verify **actual results on the wire**, enforce trust boundaries on routes and credentials, and test combined interactions rather than treating these five settings as independent.
