# ForwardedHeaderTransformer and corresponding configuration on WebFlux

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers with Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection on both Servlet and Reactive.  
> **Focus:** Configuring `ForwardedHeaderTransformer` properly in **Spring WebFlux**, distinguishing it from native web server handling, and proving forwarded headers come from a **trusted proxy** rather than client spoofing.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain why `ServerHttpRequest` in a WebFlux app behind a TLS-terminating proxy commonly observes an internal URL different from the browser's URL.
2. Describe the role and placement of `ForwardedHeaderTransformer` in the WebFlux pipeline, distinguishing it from `WebFilter`, `SecurityWebFilterChain`, and Servlet APIs.
3. Intentionally select `server.forward-headers-strategy=framework`, `native`, or `none` in Spring Boot WebFlux.
4. Know when to declare a manual `ForwardedHeaderTransformer` bean, when to use `setRemoveOnly(true)`, and why duplicate forwarded-metadata handling must be avoided.
5. Read `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix` accurately against public URLs, including non-443 HTTPS ports.
6. Design a **trust boundary** with CDN/load balancer/ingress: strip/overwrite client headers, host allowlisting, and protecting backend access paths.
7. Test WebFlux using `WebTestClient` and a real web server to verify URIs, paths, redirects, HTTPS/HSTS, cookies, and security chains.
8. Distinguish tests for "Spring interprets headers properly" from tests for "Internet clients cannot successfully spoof headers".
9. Diagnose conflicts involving CORS, CSRF, login/OAuth2, CSP, security headers, sessions, and path rewriting when adding a proxy.

**Core principle:** `ForwardedHeaderTransformer` only **transforms how the application views the request**; it **does not verify the origin** of the supplied headers. Trust conditions must be enforced at the proxy and network boundary **before** data reaches WebFlux.

## 2. How WebFlux sees requests differently from the browser

Suppose a user opens the URL:

```text
https://portal.example.test:8443/app/orders/42
```

System deployment:

```mermaid
flowchart LR
    U["Browser\nHTTPS portal.example.test:8443\n/app/orders/42"] -->|TLS :8443| E["Edge / Ingress\nTLS termination"]
    E -->|Internal HTTP :8080\n/orders/42| W["Reactor Netty + WebFlux"]
    W --> T["ForwardedHeaderTransformer\nif configured"]
    T --> S["WebFilter chain\nSpring Security"]
    S --> H["Router / Handler"]
```

This is a **conceptual flow diagram**. The transformer integrates into WebFlux's request processing layer ahead of web filters relying on the transformed request when properly configured; exact ordering relative to server-native handlers depends on implementation and must be tested.

The proxy may send upstream:

```http
GET /orders/42 HTTP/1.1
Host: app.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /app
X-Forwarded-For: 198.51.100.25
```

Without forwarded metadata handling, the request observed by handlers may show:

```text
request.getURI() = http://app.internal:8080/orders/42
request.getPath() = /orders/42
remote peer = closest ingress or load balancer
```

When the transformer interprets trusted metadata per contract, `getURI()` can reflect the **external scheme/authority/path** for building redirects and URIs. **Never assume** that `X-Forwarded-Prefix` always alters `pathWithinApplication()` and `securityMatcher` identically across all versions, servers, context paths, or rewrite configs; tests are the source of truth for actual behavior.

### 2.1. Distinguishing four concepts

| Concept | Example | Meaning |
|---|---|---|
| External origin | `https://portal.example.test:8443` | Scheme + host + port called by the browser |
| External base URL | `https://portal.example.test:8443/app` | Origin + public prefix |
| Backend URL | `http://app.internal:8080/orders/42` | URL reaching the Java WebFlux hop |
| Backend peer IP | Ingress IP | Source of the nearest network connection, not automatically the user IP |

**Origin contains no path.** `https://portal.example.test` and `https://portal.example.test:8443` are two distinct origins. Cookies may not be scoped by port, yet CORS, redirect URIs, OAuth2 callbacks, and absolute links are commonly port-sensitive.

### 2.2. Real client address is not a URI

`ServerHttpRequest.getRemoteAddress()` describes connection details supplied by the server layer; forwarded metadata handling can depend on the chosen web server/strategy. **Do not assume** that simply because `ForwardedHeaderTransformer` restores host/scheme, it also accurately and reliably resolves client IP from `X-Forwarded-For`.

Resolving the effective IP for rate limiting/auditing requires a separate **trusted proxy chain**: incoming TCP source, verified hops, how the edge strips/appends metadata, and handling missing/malformed syntax. IP must never replace principal or authorization.

## 3. Which headers WebFlux can use to restore URLs

### 3.1. Standard `Forwarded` header — RFC 7239

A trusted edge may emit:

```http
Forwarded: for=198.51.100.25;proto=https;host="portal.example.test:8443"
```

| Parameter | Interpretation |
|---|---|
| `for` | Source address reported by proxy hop; **not self-authenticating** |
| `by` | Proxy hop identity per RFC convention, may be omitted |
| `proto` | Scheme described by proxy on the external side |
| `host` | External authority, may include port |

Important notes:

- `host="portal.example.test:8443"` contains both **external host and port**; never append `:8443` again.
- IPv6 literal hosts use bracket notation; `:` does not always separate host and port.
- Multiple proxies can add comma-separated `Forwarded` elements.
- Never `split(",")`/`split(":")` manually and use the result for security decisions due to quoted strings, IPv6, and multi-hop chains.
- `Forwarded` is an HTTP header **clients can self-declare** if not stripped/overwritten by a proxy.

### 3.2. `X-Forwarded-*` headers

```http
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /app
X-Forwarded-For: 198.51.100.25
```

| Header | Expected effect | Risk if accepted from untrusted source |
|---|---|---|
| `X-Forwarded-Proto` | Shifts public request from internal HTTP to HTTPS | Spoofed HTTPS causes broken redirects/HSTS/secure state |
| `X-Forwarded-Host` | Restores public host | Host poisoning, reset/callback links hijacked to wrong domain |
| `X-Forwarded-Port` | Restores external port | Origin change, redirects sent to wrong port |
| `X-Forwarded-Prefix` | Describes public prefix stripped by proxy | Duplicate prefix, wrong routing or URL building |
| `X-Forwarded-For` | IP chain ahead of current hop | Spoofed loopback/internal IP to bypass restrictions |
| `X-Real-IP` | IP value per some proxy conventions | Untrustworthy if edge does not enforce checks |

`X-Forwarded-Prefix` is a common convention, **not an RFC 7239 parameter**. Prefix support/adjustment can differ between framework and native web servers; test public path → handler → actual Location.

### 3.3. `Origin` and `Host` are not the same field

Suppose an SPA at `https://app.example.test` calls API `https://portal.example.test:8443`:

```http
POST /api/web/orders HTTP/1.1
Host: portal.example.test:8443
Origin: https://app.example.test
Cookie: SESSION=<session>
X-CSRF-TOKEN: <csrf-token>
```

- `Origin` indicates the **web page source** that triggered the request under the browser model, used for CORS.
- `Host` or HTTP/2 `:authority` identifies the **request target** on the public connection.
- `X-Forwarded-Host`/`Forwarded: host` describes the **external target host** as declared by the proxy.
- Never use forwarded host as a dynamic CORS allowlist, and never use `Origin` as proof of user authentication.

## 4. What does `ForwardedHeaderTransformer` actually do?

`ForwardedHeaderTransformer` belongs to Spring WebFlux, processing `ServerHttpRequest` and producing an adjusted request from forwarded metadata when configured.

In a standard Spring WebFlux application, `WebHttpHandlerBuilder`/HTTP handler infrastructure detects the transformer bean to process requests **ahead of application `WebFilter`s**. Downstream handlers or Spring Security can then build URIs/redirects using the reinterpreted request.

### 4.1. What it can assist with

- Reflecting public scheme, host, and port from `Forwarded`/`X-Forwarded-*` information.
- Handling prefix metadata per Spring Framework's mechanism in corresponding versions.
- Stripping recognized forwarded headers from downstream requests after processing.
- In remove-only mode, stripping headers **without applying their values** to the URI.

### 4.2. What it does not handle

- Does **not** verify that the TCP source came from a trusted CDN/LB/ingress.
- Does **not** automatically guarantee client IP resolution via a trusted-proxy algorithm.
- Does **not** authenticate users, JWTs, cookies, or webhook signatures.
- Does **not** enable `CsrfWebFilter`, CORS policies, HSTS, or CSP automatically.
- Does **not** fix ingress rewrite configs or guarantee all path matchers are right.
- Does **not** replace authentication/authorization in `SecurityWebFilterChain`.
- Does **not** prevent clients from calling the backend port directly if firewall/network policies permit it.

Treat the transformer as an **HTTP metadata interpretation step**, not a security gate.

### 4.3. Quick comparison with Servlet

| Aspect | WebFlux / Reactive | Spring MVC / Servlet |
|---|---|---|
| Request type | `ServerHttpRequest` / `ServerWebExchange` | `HttpServletRequest` |
| Framework handler | `ForwardedHeaderTransformer` | `ForwardedHeaderFilter` |
| Processing location | HTTP handler adapter / WebFlux infrastructure | Servlet filter chain |
| Security | `SecurityWebFilterChain`, `WebFilter`, `CsrfWebFilter` | `SecurityFilterChain`, `Filter`, `CsrfFilter` |
| Native container | Depends on Reactive server, e.g., Reactor Netty | Depends on Servlet container, e.g., Tomcat `RemoteIpValve` |
| Header stripping | `setRemoveOnly(true)` | `setRemoveOnly(true)` on filter |
| Shared hazard | Trusting spoofed client metadata if edge fails to sanitize | Same hazard |

**Do not drop `ForwardedHeaderFilter` into a pure WebFlux configuration.** It is a Servlet Filter. Conversely, `ForwardedHeaderTransformer` is not a `jakarta.servlet.Filter`.

## 5. Spring Boot WebFlux: choosing `framework`, `native`, or `none`

Spring Boot provides the property:

```yaml
server:
  forward-headers-strategy: framework
```

Choose exactly one strategy for the application matching topology:

| Value | Who interprets forwarded metadata? | When appropriate? |
|---|---|---|
| `framework` | Spring Framework/WebFlux | Want WebFlux to restore URIs/redirects and prefixes from a trusted proxy |
| `native` | Web server/engine via native capabilities | Native forwarding behavior and trust config have been verified |
| `none` | Do not actively restore via this Boot strategy | Not using forwarded headers or using a separate canonical public URL |

Versions of Spring Boot, Reactor Netty, and server adapters may differ in auto-configuration, header precedence, and trusted-proxy behavior. **Do not assume `native` shares the exact capabilities, header support, or IP trust policy of Tomcat Servlet**.

### 5.1. Recommendation for WebFlux behind a trusted reverse proxy

```yaml
# application.yml
# Edge already strips incoming spoofed Forwarded / X-Forwarded-* from clients.
# Backend accepts requests only from trusted proxy/service identity.
server:
  forward-headers-strategy: framework
```

When Spring Boot auto-configures the transformer for WebFlux, **do not declare a second manual transformer with the same role** just to "make sure" it runs. Verify bean/runtime config with an integration test under the deployment profile.

### 5.2. What does choosing `native` mean on Reactive?

```yaml
server:
  forward-headers-strategy: native
```

This asks Boot's embedded web server to handle metadata using native capabilities. With WebFlux on Reactor Netty, **verify the exact Reactor Netty/Boot version**:

- Does the native handler read `Forwarded` or `X-Forwarded-*`, and which headers?
- Does host/port behavior match the framework strategy?
- Is `X-Forwarded-Prefix` handled like the WebFlux framework?
- Which peers are treated as trusted for native metadata to apply?
- With multiple proxies and XFF, how does the server resolve the remote address?
- When the backend is accessed directly, can spoofed headers be trusted?

**Do not use Tomcat `server.tomcat.remoteip.*` config as a solution for Reactor Netty.** That configuration belongs to Tomcat Servlet. On Netty, the trust boundary and server-specific forwarding must be tested against the actual runtime.

### 5.3. Choosing `none` without a suitable trust boundary

```yaml
server:
  forward-headers-strategy: none
```

If the application does not need request-derived URL restoration or the backend could receive headers from uncontrolled sources, do not trust forwarding metadata automatically. When absolute links are required, use an operations-configured canonical public base URL:

```yaml
app:
  public-base-url: "https://portal.example.test:8443/app"
```

Choosing `none` does not guarantee **all custom WebFilters or server-native components** stopped reading those headers. Specifically audit code calling `getHeaders().getFirst("X-Forwarded-Host")` or vendor-specific headers.

## 6. Registering a `ForwardedHeaderTransformer` bean manually

In a WebFlux application **not using Boot auto-registration for the same transformer**, you can declare:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

### 6.1. What must be done right

1. The bean must be named/discoverable by WebFlux infrastructure per framework conventions. Method name `forwardedHeaderTransformer` is standard and expected in WebFlux setup.
2. Register only within the **Reactive WebFlux context** you actually use.
3. If Boot already sets `server.forward-headers-strategy=framework` and registers an equivalent transformer, do not declare another bean with the same role without checking active configuration.
4. Do not create another custom `WebFilter` continuing to interpret `Forwarded`/`X-*` after the transformer.
5. Do not let the native web server process metadata and then have the framework re-process the same metadata without unified tests.
6. Do not place the transformer into a security chain like a `SecurityWebFilterChain`: it is a **different component type**.
7. Never treat the bean's existence as proof the edge strips/overwrites forged headers.

### 6.2. Ordering relative to Spring Security

Different layers carry distinct responsibilities:

```mermaid
flowchart TD
    A["HTTP request to Reactive server"] --> B["Server adapter/native request processing"]
    B --> C["ForwardedHeaderTransformer\nif framework is configured"]
    C --> D["WebFlux WebFilters"]
    D --> E["Spring Security WebFilterChainProxy"]
    E --> F["Select SecurityWebFilterChain by matcher"]
    F --> G["CSRF / authentication / authorization / headers"]
    G --> H["Handler/router"]
```

The diagram highlights that **metadata transformation** occurs ahead of WebFilter decisions in standard framework config. Exact placement of native handlers or custom gateway filters depends on deployment. If the app adds a WebFilter reading raw forwarded headers before/after the transformer, audit the pipeline rather than guessing from `@Order` on an unrelated bean type.

### 6.3. Why not use a custom WebFilter reading headers directly?

A mental anti-pattern:

```java
// DO NOT use as a trust boundary.
String reportedHost = exchange.getRequest()
    .getHeaders().getFirst("X-Forwarded-Host");

// Wrong if unverified reportedHost is used to build callbacks,
// decide tenant, or grant privileges.
```

A WebFilter cannot tell whether a raw header came from a trusted CDN/ingress or an Internet client unless infrastructure verifies the source. If host-based tenant routing is needed, host mappings must be allowlisted at the edge and validated inside the app against registered tenant/domain contracts.

## 7. `setRemoveOnly(true)`: strip instead of trusting

`ForwardedHeaderTransformer` supports **remove-only** mode:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    ForwardedHeaderTransformer transformer =
        new ForwardedHeaderTransformer();
    transformer.setRemoveOnly(true);
    return transformer;
}
```

**Use this bean instead of the default bean**, never registering both. Remove-only mode strips forwarding headers recognized by the transformer and **does not alter the URI based on them**.

### 7.1. When should it be used?

- You do not want the app to trust forwarding metadata from incoming requests.
- A canonical base URL exists in config or frontend URLs are determined another way.
- You want to reduce the risk of downstream handlers/WebFilters mistakenly reading raw `Forwarded`/`X-*`.
- Implementing an architecture where TLS/host decisions stay solely at the edge and the app needs no request-derived public details.

### 7.2. What remove-only cannot do

- Does **not** reconstruct external host/scheme/port/prefix.
- Does **not** block direct-origin access to the server.
- Does **not** undo a transformation already performed earlier by a native server.
- Does **not** disable other custom headers code might read.
- Does **not** automatically configure CSRF, CORS, HSTS, or authentication.
- Does **not** fix a proxy that already used forged XFF for rate limiting or access control.

With remove-only enabled, expect `getURI()` to reflect the server's URI after any other server processing it ran, not a public URL derived from stripped headers.

### 7.3. Never confuse "headers removed" with "secure"

Suppose a Reactor Netty native server already trusted `X-Forwarded-Proto=https` and adjusted the request **before** the remove-only transformer ran. The transformer stripping headers from downstream requests does not prove the scheme was verified. Test the pipeline on your actual server/Boot version and trust boundary.

## 8. Trust boundary: the proxy must normalize headers before WebFlux

An Internet client can try sending:

```http
GET /reset-password HTTP/1.1
Host: portal.example.test
Forwarded: proto=https;host=attacker.example
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: https
X-Forwarded-For: 127.0.0.1
```

Never assume `request.getURI().getHost() == "attacker.example"` at the backend means that host was verified. It may show the app **trusted attack input**.

### 8.1. Separating responsibilities

```mermaid
flowchart TD
    U["Untrusted Internet client"] --> E["Edge: validate TLS/Host/SNI/listener"]
    E --> S["Strip incoming Forwarded / X-Forwarded-*"]
    S --> O["Overwrite with public proto/host/port/prefix"]
    O --> N["Network ACL/mTLS: only proxy can reach backend"]
    N --> W["WebFlux ForwardedHeaderTransformer"]
    W --> Q["SecurityWebFilterChain + application"]
    U -. "Direct backend bypass blocked" .-> N
```

| Attribute | Authoritative source | Untrusted source |
|---|---|---|
| Public scheme | Verified TLS edge | Client-declared `X-Forwarded-Proto` |
| Public host | Valid host allowlist/vhost/tenant mapping | Arbitrary `Host` or `X-Forwarded-Host` |
| Public port | Edge public listener | Uncontrolled `X-Forwarded-Port` |
| Public prefix | Proxy routing/rewrite rule | Client-sent `X-Forwarded-Prefix` |
| Effective client IP | Trusted proxy chain from verified TCP peer | Unverified first element of XFF |
| User/tenant access rights | Spring Security principal and authorization | Unverified host/IP metadata |

### 8.2. Strip, overwrite, and append differ

- **Strip:** remove `Forwarded`/`X-*` values from Internet sources; never pass the raw string into WebFlux.
- **Overwrite:** write fresh metadata based on verified vhost, TLS, listener, prefix rule, and actual remote peer.
- **Append:** add a hop to prior info; safe only when upstream already sits inside a **trusted chain** or the first edge canonicalized the data.

An Nginx Internet edge using `$proxy_add_x_forwarded_for` without first stripping incoming XFF can preserve a client-prepended `127.0.0.1`. If the app takes the first IP, an IP allowlist bypass occurs.

### 8.3. Multi-hop: CDN → LB → ingress → WebFlux

```text
Browser -> CDN (public TLS) -> LB -> ingress -> WebFlux
```

- The CDN must verify external HTTP Host/TLS/peer IP and clean client headers.
- The LB may trust CDN values only after **verifying the CDN source**; non-CDN sources must not share the same trust.
- Ingress preserves public scheme/host/port **when upstream is trusted**; never overwrite public HTTPS to HTTP merely because an internal hop speaks HTTP.
- WebFlux accepts unified metadata only from ingress permitted to connect.
- If CDN/LB/ingress emit both `Forwarded` and `X-*`, guarantee consistency; precedence varies by server/framework version.

**Changing CDN, ingress, TLS termination, or backend access paths is a security change**, even without touching Java code. Re-run all boundary tests.

### 8.4. Client IP: a boundary distinct from URL

If the backend receives ingress peer IP `10.0.2.9` and XFF `127.0.0.1, 198.51.100.25`, **never** treat `127.0.0.1` as the user IP merely because it comes first. A trusted proxy chain can resolve a different address based on verified hops.

Never use raw XFF, `Forwarded: for`, or `X-Real-IP` for authentication/authorization. IP supports rate limiting and supplemental network policy, but does not identify an authenticated user.

## 9. Illustrative Nginx config for WebFlux behind an HTTPS edge

Assumptions:

- Nginx is the **direct Internet edge**, not behind a CDN/LB.
- Public `https://portal.example.test:8443/app/**`.
- Upstream WebFlux uses HTTP at `webflux.internal:8080`, not public.
- Nginx strips `/app` before forwarding to the app.
- Infrastructure configures TLS certificates, default vhost rejecting unknown Hosts, network controls, and logs separately.

```nginx
server {
    listen 8443 ssl;
    server_name portal.example.test;

    # Certificates, TLS ciphers, and default deny vhost
    # are managed in the full edge configuration.

    location /app/ {
        # /app/orders -> /orders (trailing slash is significant).
        proxy_pass http://webflux.internal:8080/;

        # Public value based on verified vhost.
        proxy_set_header Host portal.example.test:8443;

        # Do not pass client-declared RFC Forwarded verbatim.
        proxy_set_header Forwarded "";

        # Overwrite with authoritative public URL metadata.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 8443;
        proxy_set_header X-Forwarded-Prefix /app;

        # For a direct edge, $remote_addr is the TCP peer.
        # Do not keep forged XFF prefixes sent from the Internet.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

This is an **illustrative sample**, not a complete production config. `server_name` **alone** does not guarantee unknown hosts are blocked; a default server/vhost policy is needed. If Nginx sits behind a CDN, `$remote_addr` becomes the CDN IP, requiring proper trusted upstream and real-IP config rather than copying verbatim.

### 9.1. Nginx snippets to avoid at a public edge

```nginx
# ANTI-PATTERN: never echo client-sent headers.
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;

# ANTI-PATTERN: never append unsanitized XFF at an Internet edge.
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Appending can be valid at a **trusted internal hop**; the hazard is keeping untrusted data and letting another component read it as the real IP.

### 9.2. Handling `X-Forwarded-Prefix` within proper scope

If the edge strips `/app`, `X-Forwarded-Prefix: /app` can help the framework construct public URIs/redirects. Verify whether:

- Handler routes are defined at `/orders` or `/app/orders`.
- Reactor Netty or WebFlux infrastructure applies prefixes to any URIs.
- `getPath().pathWithinApplication()` read by matchers remains `/orders`.
- `Location` returned to the browser includes `/app` **once**, never duplicated as `/app/app`.
- Cookie `Path` and static assets use the public prefix properly.
- Browser and bearer-only API security chains still match the right routes.

Never manually add the prefix in the proxy, Spring config, and controllers all at once, which can duplicate parts of the URL.

## 10. HTTPS, redirects, and OAuth2/OIDC on WebFlux

A browser may be redirected to login or an IdP when unauthenticated. If WebFlux sees backend `http://webflux.internal:8080`, redirects may carry the wrong origin.

### 10.1. Wrong and right

```http
HTTP/1.1 302 Found
Location: http://webflux.internal:8080/login
```

Expected in the assumed architecture:

```http
HTTP/1.1 302 Found
Location: https://portal.example.test:8443/app/login
```

Test from the public URL, because code may emit **relative redirects** in some flows. A relative Location is not inherently wrong; tests should check what the browser receives and the final destination rather than forcing all redirects to be absolute.

### 10.2. OAuth2/OIDC redirect URI

Spring Security OAuth2 Login can compute redirect URIs from the base URL using a template like:

```text
{baseUrl}/login/oauth2/code/{registrationId}
```

If `:8443` or `/app` is missing, the IdP may report a redirect URI mismatch. Inspect:

1. The public origin and prefix actually called by the browser.
2. Trusted forwarded scheme/host/port/prefix reaching WebFlux.
3. The URI/redirect observed by the framework.
4. The redirect URI registered at the identity provider.
5. `state`/`nonce` checks and session/correlation cookies in the login flow.

Never loosen callback URIs with wildcards to mask a host/proxy bug; for password reset/activation links, prefer an intentional canonical public base URL/host allowlist to prevent host poisoning.

### 10.3. Redirect loop between HTTP and HTTPS

TLS terminates at the edge while internal upstream is HTTP. If Spring Security requires HTTPS yet WebFlux always sees HTTP, requests can enter a redirect loop even though the browser used HTTPS.

Fix the **public scheme source** and forwarded processing first; never disable HTTPS enforcement/HSTS merely to silence integration failures.

## 11. HSTS, security headers, and CSP

Spring Security Reactive provides HTTP header writers. HSTS (`Strict-Transport-Security`) by policy is typically emitted only on requests considered HTTPS. If WebFlux sees internal HTTP instead of public HTTPS, behavior may diverge from expectations.

Two valid models:

- **Edge owns HSTS:** TLS edge adds HSTS to browser-facing responses; the Spring backend is not the sole emitter.
- **Spring Security owns HSTS:** WebFlux receives accurate public HTTPS metadata from a trusted proxy and the header writer is enabled on the appropriate chain.

Avoid two layers emitting conflicting policies. Test the **public response** behind the proxy, not merely responses when calling port 8080 directly.

CSP also requires active application configuration; it is **not complete automatically** simply because Spring Security is enabled. If public host/port changes or redirects switch origins, `connect-src`, `form-action`, and related directives can block frontend behavior.

Headers such as `X-Content-Type-Options`, frame protection, or `Referrer-Policy` serve distinct purposes. **Never treat HSTS/CSP/security headers as substitutes for CSRF or proxy trust validation**.

## 12. Cookies, WebSession, and CSRF behind a proxy

### 12.1. Browser cookies must match the public URL

WebFlux can manage sessions via `WebSession`. When a browser logs in and receives cookies, verify:

- `Secure` matches public HTTPS; internal backend HTTP must not permit public cookies to omit `Secure`.
- `HttpOnly` restricts direct JavaScript cookie access.
- `SameSite` fits same-site/cross-site flows yet **does not replace CSRF tokens**.
- `Domain` and `Path` fit the public hostname and `/app` prefix.
- Session/login/logout lifecycles and the CSRF token repository function after redirects.

A cookie issued with the wrong Path can cause the next request to lack a session, triggering a 302 to login or a 403 CSRF. Never blame the CSRF filter before checking `Set-Cookie` and what cookies the browser actually sends back.

### 12.2. WebFlux CSRF remains independent

The forwarding transformer **does not** validate CSRF tokens. For browsers using session/JWT cookies, unsafe methods generally require a valid token per `CsrfWebFilter`.

| Request | CSRF under standard model |
|---|---|
| `POST /api/web/orders`, valid session cookie | **Token required** |
| `PATCH /api/web/profile`, JWT in cookie | **Token required** |
| `POST /auth/logout`, browser session | **Evaluate and protect per CSRF flow** |
| `POST /api/m2m/orders`, bearer-only no cookie fallback | Can exempt CSRF in dedicated chain |
| `POST /integrations/payment-events`, HMAC webhook | Exempt strictly per contract/path/method; independent verifier |

For an SPA reading CSRF tokens from cookies, match `ServerCsrfTokenRepository` and the request handler to the actual Spring Security version. Using a token to prove request intent does not mean auth cookies become immune to XSS.

### 12.3. Bearer-only and cookie fallback

If a chain under `/api/**` disabled CSRF when only mobile bearer clients existed, and later the team adds a WebFlux SPA using session cookies at `/api/web/**`, requests may hit the wrong chain. **Separate security chains or enforce CSRF per actual credentials**, never using `X-Forwarded-Host` or `Origin` to exempt tokens.

Test a **valid** browser session hitting the bearer-only API without a bearer token: it must be rejected even through a trusted proxy. A JWT inside a cookie does not become bearer-only merely because the token uses JWT format.

## 13. CORS and Origin when frontend is on another host

Suppose frontend `https://app.example.test` sends AJAX to `https://portal.example.test:8443`. The browser may send a preflight:

```http
OPTIONS /api/web/orders HTTP/1.1
Host: portal.example.test:8443
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The CORS policy must evaluate **caller origin `https://app.example.test`**, not `portal.example.test` from `X-Forwarded-Host` or backend `webflux.internal`.

- CORS may require origin allowlists, methods, allowed headers, and credential policies.
- For cross-origin cookies, frontend code must opt into sending credentials via browser APIs and the server must configure matching policy.
- OPTIONS preflights normally carry no credentials; security filters blocking ahead of CORS handling will break preflights.
- CORS **does not prevent all cross-site form submissions** and does not replace CSRF for cookie-session routes.
- Origin and effective port matter: HTTPS 443 differs from HTTPS 8443.

Never relax `Access-Control-Allow-Origin: *` for credentialed flows to paper over a broken redirect or port. Fix forwarding/redirects to the right origin first.

## 14. `SecurityWebFilterChain` must still match the right path

A WebFlux application may combine bearer-only machine-to-machine APIs and browser routes:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain machineApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .oauth2ResourceServer(resource -> resource
            .jwt(Customizer.withDefaults()))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.POST, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyExchange().denyAll())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browserFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/assets/**").permitAll()
            .pathMatchers(HttpMethod.POST, "/api/web/orders")
                .hasAuthority("ROLE_USER")
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        // Default CSRF remains enabled for unsafe browser requests.
        .build();
}
```

**Checks required behind a proxy:**

1. Does public `/app/api/m2m/orders` rewrite to a backend path matching the machine chain cleanly?
2. Does browser `/app/api/web/orders` hit the CSRF-on fallback chain?
3. Which path do WebFlux matchers see after `X-Forwarded-Prefix` and rewrite processing?
4. Does the bearer chain accept session cookies or custom auth fallback? If so, `csrf.disable()` no longer rests on a bearer-only contract.
5. Can any route miss all chains? The browser fallback in the example ensures a chain covers remaining routes.
6. How are CSRF tokens issued/sent by the frontend after changing public host, port, or prefix?

**Example limits:** A production app still needs JWT decoder, form auth provider, session/cookie policy, controllers, and resource permissions configured. `NoOpServerSecurityContextRepository` alone does not prove every custom WebFilter ignores cookies; a cookie-only test is required evidence.

## 15. WebFlux testing: observing the URI after the transformer

A good test separates two questions:

1. Once metadata **reaches** WebFlux, does the transformer interpret scheme/host/port/prefix properly?
2. Are Internet clients **unable** to inject forged metadata anywhere the transformer trusts?

Question 1 uses application integration tests; question 2 uses **edge/network integration tests**. Never claim question 2 is satisfied just because WebTestClient tests pass.

### 15.1. Test-environment-only probe controller

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class PublicAddressProbe {

    @GetMapping("/__test/request-address")
    Map<String, Object> requestAddress(ServerWebExchange exchange) {
        URI uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort(),
            "contextPath",
                exchange.getRequest().getPath().contextPath().value(),
            "pathWithinApplication",
                exchange.getRequest().getPath()
                    .pathWithinApplication().value());
    }
}
```

This probe is **strictly for testing**. Never expose internal infrastructure details or reflect raw headers publicly in production. For URLs omitting an explicit port, `URI.getPort()` can return `-1`; understand default-port semantics instead of treating `-1` as a TCP port.

### 15.2. `WebTestClient` integration test with a real web server

In a WebFlux test app containing the probe controller above with `/__test/request-address` **permitted** in the test profile:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "server.forward-headers-strategy=framework")
@AutoConfigureWebTestClient
class WebFluxForwardedHeaderIT {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void restoresHttpsExternalHostAndPort() {
        webTestClient.get()
            .uri("/__test/request-address")
            .header("X-Forwarded-Proto", "https")
            .header("X-Forwarded-Host", "portal.example.test")
            .header("X-Forwarded-Port", "8443")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.scheme").isEqualTo("https")
            .jsonPath("$.host").isEqualTo("portal.example.test")
            .jsonPath("$.port").isEqualTo(8443);
    }
}
```

**Fixture assumptions:** The app starts with a WebFlux/Reactive server, the probe controller is registered, Spring Security allows the probe endpoint **only in tests**, and the Boot/Framework version supports the property. Even though the test starts a web server, it still **injects forwarded headers itself**, so it **only proves the transformer reads metadata**, not that the edge blocks spoofing.

### 15.3. Testing prefix/public path

If the edge sends:

```http
X-Forwarded-Prefix: /app
```

verify simultaneously:

- `exchange.getRequest().getURI()` builds the host/port/scheme/prefix expected in the running version.
- `getPath().contextPath()` and `pathWithinApplication()` are observed, not guessed.
- Real route/controller `/api/web/orders` is still invoked per designed mapping.
- Browser-facing `Location` includes `/app` **once**, neither missing nor duplicated.
- Cookie `Path` and CSRF token flow operate on public URL `/app/...`.
- The security chain selects the right route before/after prefixing on the real request handler.

Do not force `/app` into the backend URI **while also** sending `X-Forwarded-Prefix: /app` if production proxies actually strip the prefix; that models the topology inaccurately.

### 15.4. Testing `removeOnly`

When configuring a remove-only transformer, send `X-Forwarded-Proto=https` on an internal HTTP request and confirm downstream **does not switch scheme to HTTPS due to the header**. Run tests through the real pipeline, because server-native forwarding ahead of the transformer may already have applied metadata before removal.

Checking that the header is absent inside the handler is insufficient if an earlier component already trusted it.

## 16. Testing Spring Security on Reactive

WebTestClient supports `spring-security-test` for isolating auth/CSRF. Example assuming controller `POST /api/web/orders` returns 201 on a valid body when user `alice` has `ROLE_USER`:

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void browserPostWithoutCsrfIsRejected() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void browserPostWithValidCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

Condition: `webTestClient` must pass through the real `SecurityWebFilterChain`/`CsrfWebFilter` or equivalent test setup, not call handlers directly. `mockUser` tests authorization + CSRF, **not** cookie/session fallback or JWT decoders.

### 16.1. Bearer-only regression test

For `/api/m2m/**`:

- Valid JWT with sufficient scope, no CSRF token: allowed per bearer-only contract.
- Invalid/missing/insufficient-scope JWT: rejected.
- **Valid WebSession/browser cookie**, no bearer: must be rejected.
- Invalid bearer plus valid cookie: must not fall back to cookie.
- Browser cookie POST on `/api/web/**` without token: must be blocked by CSRF.

Never rely solely on `mockUser()` or `mockJwt()` to prove the backend rejects cookies. Test real session paths via WebTestClient holding/sending cookies/sessions from a login flow or full integration fixture.

### 16.2. HSTS/headers through a proxy

Positive/negative tests can verify HSTS emits from its owning layer on public HTTPS and is not governed by **client-declared** `X-Forwarded-Proto` headers. Testing through Spring alone checks the header writer; testing through a proxy proves metadata was sanitized.

**CORS preflight** from allowed/disallowed origins needs separate tests: OPTIONS and `Access-Control-Request-*` do not mean POST bypasses CSRF. Avoid assuming every 403 is a token failure.

## 17. Security testing through a real edge

An application can pass every WebTestClient test yet remain vulnerable to host poisoning if the edge forwards forged headers. Test directly against **project-owned staging**, never unauthorized systems.

### 17.1. Positive test

```bash
# Inspect public response; inspect Location and Set-Cookie if present.
curl -i 'https://portal.example.test:8443/app/login'
```

Expectations:

- No `webflux.internal:8080` leaked in redirects.
- Scheme/host/port/prefix are accurate.
- Cookie flags and HSTS follow policy on browser-facing responses.
- CORS and CSRF remain active for relevant routes.

### 17.2. Negative tests against spoofed headers

```bash
curl -i \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:8443/app/login'
```

The proxy may **reject the request** per policy or **overwrite metadata** with canonical values. What must never happen:

- `Location`/reset links containing `attacker.example`.
- Redirects dropping to HTTP or port 8080 from forged headers.
- URLs built with the client-chosen `/admin` prefix.
- IP `127.0.0.1` granting internal privileges.
- Requests hitting the backend directly bypassing the trusted edge.

**Additional tests:** send conflicting `Forwarded` and `X-*`, duplicate/mixed-case headers, or multi-element XFF. The edge must normalize/reject per policy; never let layer A read a different host than layer B.

### 17.3. Checking direct-origin access

Connections from **unauthorized sources** to the Reactor Netty port must be blocked by security groups/NetworkPolicies/mTLS. A passing test via CDN does not prove the backend is private. Multi-entry infrastructure (admin/health/internal ingress) needs separate policies per source trust level.

### 17.4. Acceptance matrix

| Case | Conclusion to prove |
|---|---|
| Trusted HTTPS edge, port 8443 | WebFlux restores public scheme/host/port |
| Reverse proxy strips `/app` | Redirects, routes, cookie path, and matchers align |
| Client spoofs `X-Forwarded-Host` | Does not alter hosts/links/resets/redirects |
| Client spoofs `Forwarded: proto` | Does not control HTTPS/HSTS |
| Client spoofs `X-Forwarded-Port` | Does not swap public port |
| Client spoofs `X-Forwarded-Prefix` | Does not alter routing/public paths off policy |
| Client spoofs loopback XFF | Does not pass internal IP allowlists/rate limits |
| Direct untrusted source | Backend refuses connections |
| Multi-hop proxy | Trusted chain verified per source |
| Browser POST CSRF | Missing/wrong token blocked, valid token proceeds |
| Bearer-only API | Rejects WebSession cookie fallback |
| CORS preflight | Origin/method/header/credentials match allowlist |
| OAuth callback | Redirect URI matches external origin + prefix |
| HSTS/CSP/headers | Protective headers present at designed layer |
| Unusual headers | Parser/edge policy creates no ambiguity |

Never treat a lone 200/302/403 status as sole proof; verify **Location, headers, selected chain, and side effects**.

## 18. Diagnosing common failures

### 18.1. `ForwardedHeaderTransformer` is not applied

**Symptom:** Request URI in WebFlux stays `http://webflux.internal:8080`.

Check:

1. Is the app truly running WebFlux/Reactive or Servlet/MVC?
2. Is `server.forward-headers-strategy` loaded under the active profile?
3. Is the bean named `forwardedHeaderTransformer` recognized by WebFlux infrastructure?
4. Are auto-config and a manual bean colliding?
5. Is the edge sending accurate `Forwarded`/`X-Forwarded-Proto/Host/Port`?
6. Did requests traverse a trusted proxy, or are tests hitting the backend directly?

Never fix by disabling Spring Security or writing an ad-hoc custom WebFilter.

### 18.2. URI has right scheme but misses port 8443

The proxy may omit `X-Forwarded-Port`, the framework may prioritize `Forwarded: host` differently, or a URI builder may drop non-default ports. Inspect both `URI.getPort()` and browser-received absolute `Location`; `https://portal.example.test` is a different origin from `https://portal.example.test:8443`.

### 18.3. `/app/app` appears in redirects

The proxy may not be stripping the prefix while transformer/app code also applies `X-Forwarded-Prefix`, or multiple layers concatenate the prefix. Inspect upstream vs. public request URIs, `getPath().contextPath()`, `pathWithinApplication()`, and actual Location. Only one layer should create the prefix per policy.

### 18.4. OAuth2/OIDC reports redirect URI mismatch

Wrong scheme/host/port/prefix when building `{baseUrl}`, or wrong canonical host. Trace the login flow through the public URL and compare with the callback registered at the IdP; never open wildcard redirect URIs to hide the error.

### 18.5. Browser login succeeds then loses session

Cookie `Secure`/`Domain`/`Path`/`SameSite` may mismatch after host/prefix/redirect changes, or the browser may withhold cookies on the next request. Check public `Set-Cookie`, `WebSession` lifecycle, and CSRF tokens. Never disable CSRF to push requests through while sessions are broken.

### 18.6. HSTS is not emitted

Spring Security may not see HTTPS because the transformer did not run or infrastructure sent wrong proto. Or HSTS belongs to the TLS edge. Check the public response and header-emitting layer, not only Spring's internal response.

### 18.7. CORS errors in browser while curl succeeds

CORS is a browser rule. Redirects to the wrong port or missing frontend origins in allowlists can trigger errors. Check OPTIONS preflight, allowed headers `X-CSRF-TOKEN`/`Authorization` when required, credentials, and policy. Never confuse CORS with CSRF.

### 18.8. 403 CSRF after changing prefix

Requests may enter a different security chain, miss cookies/sessions, or fail token repository matching. Inspect the post-rewrite path and how the framework transformer handles prefixes, selected chains, browser cookies, and CSRF headers. Never disable CSRF API-wide.

### 18.9. Native Netty and framework produce different results

This can stem from `Forwarded` vs. `X-*` support/precedence, remote IP resolution, prefixes, or server versions. Never enable both to "compensate"; choose one strategy, align the edge, and write integration tests for required behavior.

### 18.10. Spoofed headers get past staging

The edge may reflect `$http_x_forwarded_host`, fail to strip RFC `Forwarded`, or expose the backend publicly. Prioritize **fixing network + proxy**, then re-run edge negative tests. `removeOnly` in WebFlux is not a substitute for shielding a directly reachable origin.

## 19. Case study: migrating from Servlet to WebFlux behind ingress

A team migrates a service from Spring MVC/Tomcat to Spring WebFlux/Reactor Netty, keeping the Nginx ingress:

```text
Browser -> https://portal.example.test:9443/app/
        -> Nginx -> http://webflux.internal:8080/
```

Previously, the MVC service used Tomcat `RemoteIpValve`. After migration, the team kept:

```yaml
server:
  forward-headers-strategy: native
  tomcat:
    remoteip:
      remote-ip-header: x-forwarded-for
      protocol-header: x-forwarded-proto
```

While Nginx sends:

```nginx
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Symptoms:

- Redirects point to `http://webflux.internal:8080/login`.
- OAuth2 callbacks drop `:9443`/`/app`.
- Header `X-Forwarded-Host: attacker.example` alters several absolute links.
- Browsers using session cookies receive 403 on POST due to wrong path/token.
- A rate-limiter component reads IP `127.0.0.1` from XFF.

### 19.1. Questions

1. Why shouldn't Tomcat `server.tomcat.remoteip.*` be kept as primary config for Reactor Netty?
2. When should WebFlux `framework`/`ForwardedHeaderTransformer` be chosen over `native`?
3. What must the proxy change before WebFlux trusts metadata?
4. Which tests prove the migration is safe?
5. Should `csrf.disable()` be used to eliminate post-migration 403s?

### 19.2. Reference analysis

1. `server.tomcat.remoteip.*` targets Tomcat; WebFlux on Reactor Netty has its own server adapter and native behavior. You cannot assume Tomcat properties remain equivalent.
2. Choose `framework` when Spring WebFlux should process URLs/prefixes via Spring mechanisms and the edge sanitizes properly. Choose `native` only once Reactive server capabilities/trust models are verified. Never run both arbitrarily.
3. The edge must control public Host/TLS/port, strip client `Forwarded`/`X-*`, and emit canonical metadata; protect the backend from direct-origin access and manage trusted proxy ranges.
4. Test scheme/host/9443/prefix, Location/OAuth callbacks, Set-Cookie/WebSession/HSTS, CORS preflight, CSRF POST missing/invalid/valid, cookie-only against bearer chains, header spoofing, and backend bypass.
5. **No.** 403s can stem from changed CSRF token/session/paths after proxy rewrites. Fix the actual root cause, keeping CSRF for browser cookie routes; never disable CSRF globally.

**Case conclusion:** Migrating Servlet → Reactive changes both the **metadata-processing pipeline** and **native server mechanics**. Verify proxy trust chains and the WebFlux transformer via tests rather than copying Tomcat properties assuming equivalence.

## 20. Pre-merge and pre-deployment checklist

- [ ] External origin, base URL, public prefix, and backend URI are documented, including non-443 ports if any.
- [ ] Caller `Origin`, target `Host`, `Forwarded` and `X-Forwarded-*`, peer IP, and principal are distinguished.
- [ ] Edge validates TLS/Host/vhost and strips/overwrites untrusted client forwarded headers.
- [ ] Backend accepts no direct-origin traffic outside trusted proxies/service identities.
- [ ] Trusted-hop policy is accurate across multi-tier CDN/LB/ingress setups.
- [ ] Raw `X-Forwarded-For` or the first IP is never used to grant permissions.
- [ ] `server.forward-headers-strategy` is set to `framework`, `native`, or `none` per actual goals.
- [ ] When choosing `framework`, WebFlux has the appropriate `ForwardedHeaderTransformer` with no duplicate registration.
- [ ] Servlet `ForwardedHeaderFilter` or Tomcat `RemoteIpValve` are never used as WebFlux APIs.
- [ ] `native` on Reactor Netty is never assumed identical to Tomcat for headers/IPs/prefixes.
- [ ] If declaring the transformer bean manually, name/registration is recognized by WebFlux infrastructure.
- [ ] If using `setRemoveOnly(true)`, it is understood URIs are not restored from headers and prior native processing may already have applied metadata.
- [ ] No custom WebFilter reads raw forwarding headers to decide unverified permissions/tenants/hosts.
- [ ] `Forwarded`/`X-*` from the edge are consistent without host/proto/port conflicts.
- [ ] IPv6 literals, multi-value headers, ports, and prefixes are tested if used in infrastructure.
- [ ] URI scheme/host/port/prefix in WebFlux match the public URL used by browsers.
- [ ] `/app` is never duplicated when proxy rewrites and transformer both handle prefixes.
- [ ] `SecurityWebFilterChain` matchers are tested against actual post-forwarding paths.
- [ ] OAuth2/OIDC redirect URIs, login Locations, and absolute links use controlled public hostnames/ports.
- [ ] `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` cookies and WebSession lifecycles match public URLs.
- [ ] HSTS/CSP/headers are tested at their owning layer rather than assumed active.
- [ ] CORS allowlist evaluates frontend `Origin`, never deriving allowlists from forwarded hosts.
- [ ] CSRF remains mandatory on unsafe browser-cookie requests; CSRF is disabled only in bearer-only chains proven free of fallback.
- [ ] WebTestClient traverses the WebFlux transformer and security chain when testing those properties.
- [ ] Real web server integration tests verify Boot configuration and native behavior when required.
- [ ] Negative tests verify resistance against `Forwarded`/XFF/host/proto/port/prefix spoofing **through a real edge**.
- [ ] Tests verify blocking direct-origin bypasses and non-trusted-CDN sources.
- [ ] Security is never inferred from 200/302/403 alone; Location, Set-Cookie, filter/chain, and side effects are checked.
- [ ] Logs/tracing omit raw cookies, access JWTs, CSRF tokens, signatures, and secrets.
- [ ] Changing CDN/LB/ingress, TLS termination, Boot/Netty/Spring Security versions, or browser clients triggers re-review.

**Remember:** In WebFlux, `ForwardedHeaderTransformer` helps `ServerHttpRequest` reflect the **public scheme, host, port, and prefix** used by browsers. **It does not prove those values are trustworthy.** Use `server.forward-headers-strategy=framework` or a verified native strategy, avoid duplicate transformer registrations, and ensure the edge strips spoofed headers alongside a non-bypassable network boundary. Test all three layers—**WebFlux request semantics, Spring Security behavior, and anti-spoofing proxies**—to keep redirects, OAuth2, cookies, HSTS, CORS, CSRF, and authorization accurate in Reactive deployments.
