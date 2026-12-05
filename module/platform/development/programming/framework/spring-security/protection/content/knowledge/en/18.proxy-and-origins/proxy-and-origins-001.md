# Reverse proxy, load balancer, and client-visible address

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers with Spring Security, from CSRF, CORS, security headers, CSP, HSTS to HTTP firewall and session, on both Servlet and Reactive.  
> **Focus:** When an application runs behind a reverse proxy or load balancer, the **external URL visible to the browser** can differ completely from the scheme, host, port, path, and IP address observed by the Java application. Forwarding metadata must be passed and **only trusted** from trusted infrastructure to avoid security flaws.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish **public URL**, **browser origin**, **backend socket address**, and **actual client IP** when there is one or more proxies.
2. Explain `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, `X-Forwarded-Prefix` headers and their trust boundaries.
3. Establish trust boundaries: **the edge proxy strips self-declared client values**, adds accurate metadata, and blocks direct Internet access to the backend.
4. Configure Spring Boot/Spring MVC (Servlet) with forwarded headers via framework or container, and Spring WebFlux (Reactive) via `ForwardedHeaderTransformer`.
5. Analyze impacts on HTTPS redirects, OAuth2/OIDC callbacks, `Secure` cookies, HSTS, CSRF, CORS, CSP, sessions, and path matchers.
6. Write tests distinguishing "properly restored public URL" from "blocked spoofed headers from untrusted sources".
7. Diagnose errors such as redirects to `http://localhost`, HTTP↔HTTPS redirect loops, wrong callbacks, lost cookies, or misidentified client IPs.

## 2. Two perspectives of the same request

Suppose a user opens the URL:

```text
https://portal.example.test/app/orders/42
```

The system may be deployed as:

```mermaid
flowchart LR
    C["Browser\nhttps://portal.example.test/app/orders/42"] -->|HTTPS :443| L["Edge load balancer\nTLS termination"]
    L -->|Internal HTTP| P["Reverse proxy / ingress\nrewrite /app/orders/42 -> /orders/42"]
    P -->|HTTP :8080| A["Spring Boot Servlet/WebFlux\napp-internal:8080\n/orders/42"]
```

From the browser's perspective, the address is `https://portal.example.test/app/orders/42`. However, the TCP connection to the application may come from the ingress IP and use HTTP on port 8080. The request path received by the controller may be `/orders/42` after the proxy strips the `/app` prefix.

This is **not necessarily a bug**: TLS termination and path rewriting are common architectures. The issue is that Spring Security and URL-generating components need to know the **public scheme/host/prefix** when building redirects, callbacks, or enforcing HTTPS-dependent policies, while never treating every client-sent header as truth.

### 2.1. Different "addresses"

| Attribute | Browser sees | Backend without proxy metadata handling |
|---|---|---|
| Scheme | `https` | May be `http` |
| Host | `portal.example.test` | May be `app-internal` |
| Port | `443` | May be `8080` |
| Path | `/app/orders/42` | May be `/orders/42` |
| Page origin | `https://portal.example.test` | Not `http://app-internal:8080` |
| Backend socket remote IP | Not directly visible | Closest proxy IP, not necessarily the client |
| Cookie host scope | `portal.example.test` per cookie policy | Must not be inferred from internal hostname |
| Expected redirect target | Public HTTPS URL | Easily generated wrongly if forwarded metadata is missing |

**Origin** is defined by **scheme + hostname + port**, excluding the path. `https://portal.example.test` and `https://portal.example.test:443` are the same origin due to the default port; `http://portal.example.test` is a different origin. `https://app.example.test` and `https://api.example.test` are also different origins even though they may be same-site.

### 2.2. "Client-visible address" differs from "client IP"

Two questions need separate handling:

- **Public address:** At which scheme, host, port, and path does the user/browser see the application?
- **Client source IP:** Which sender IP does the system observe, across proxy/NAT/CDN hops, and with what reliability?

Headers used to reconstruct the public URL and headers used to identify the IP can both be spoofed if the proxy boundary is unprotected. Do not use `request.getRemoteAddr()` from the backend connection as the end-user IP when a load balancer sits in front of the backend, and do not trust the first value in `X-Forwarded-For` without identifying the trusted proxy chain.

## 3. Headers passing metadata through proxies

Two common header families are the standard `Forwarded` (RFC 7239) and the `X-Forwarded-*` headers widely used in deployment infrastructure.

### 3.1. Standard `Forwarded` header

A proxy may send:

```http
Forwarded: for=198.51.100.24;proto=https;host=portal.example.test
```

Meaning:

- `for=198.51.100.24`: address described by the proxy for the upstream sender before it; **not authenticated proof of client IP by default**.
- `proto=https`: public protocol or protocol in front of the proxy per infrastructure convention.
- `host=portal.example.test`: host used by the external client as reported by the proxy.

Multiple comma-separated elements can appear when a request traverses multiple proxies; IPv6 values or values with ports require proper quoting syntax. **Do not naively split by comma** to build security logic without verifying the parser and trust model.

### 3.2. Common `X-Forwarded-*` family

```http
Host: app-internal:8080
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
X-Forwarded-Prefix: /app
```

| Header | Expected meaning | Pitfall when trusted improperly |
|---|---|---|
| `X-Forwarded-For` | Chain of hop/client IPs per proxy policy | Client can prepend spoofed IPs to the chain |
| `X-Real-IP` | IP determined by proxy per configuration | Value can also be spoofed if proxy does not overwrite |
| `X-Forwarded-Proto` | Public scheme, e.g. `https` | Spoofing `http`/`https` can affect redirects, URLs, HTTPS detection |
| `X-Forwarded-Host` | External host | Host poisoning can impact absolute links and callbacks |
| `X-Forwarded-Port` | External port | Generates wrong port URLs if out of sync with host/proto |
| `X-Forwarded-Prefix` | URL prefix stripped by proxy | Doubles path or breaks routing if rewrite is misconfigured |
| `Forwarded` | Standard header containing `for`, `proto`, `host` | May conflict with `X-*` or arrive from an untrusted client |

`X-Forwarded-Prefix` is not part of RFC 7239; it is a common convention. Precedence when both `Forwarded` and `X-Forwarded-*` are present can vary by framework/container; avoid emitting conflicting values and **test against the exact deployment stack**.

### 3.3. `Origin` header is not `X-Forwarded-Host`

For example, an SPA at `https://app.example.test` calls the API `https://api.example.test`:

```http
POST /api/web/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: SESSION=<session>
X-CSRF-TOKEN: <csrf-token>
```

- `Origin` indicates the **initiating source of the request under the browser web model**. It is used for CORS and can contribute to origin checks, but it is not a user authentication mechanism; non-browser clients can set the header arbitrarily.
- `Host` or the trusted host restored via proxy describes the **target** of the request called by the browser.
- `X-Forwarded-Host` describes the external target host **declared by a trusted proxy**, not the JavaScript origin that sent the request.
- `Referer`, `Sec-Fetch-Site`, and Fetch Metadata headers can support policy-based defenses, but do not replace authorization/CSRF tokens in cookie-based applications.

Confusing **source origin** with **target host** easily leads to incorrect CORS allowlists or anti-CSRF policies.

## 4. Trust boundary: forwarded headers are not trusted data by default

HTTP headers are sender-supplied data. If the backend can receive requests directly from the Internet, a client can send:

```http
GET /admin HTTP/1.1
Host: app-internal:8080
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example.test
```

Never conclude from seeing these headers that the request came from loopback, traversed HTTPS, or belongs to an allowed admin host.

### 4.1. Secure trust model

```mermaid
flowchart TD
    U["Internet / untrusted client"] --> E["Trusted edge proxy\nstrips spoofed client metadata"]
    E --> I["Sets public host/proto/port/prefix and verified client IP"]
    I --> N["Internal network: only proxy allowed to reach backend"]
    N --> S["Spring receives forwarded metadata\nvia framework/container"]
    U -. "Direct backend access must be blocked" .-> S
```

Required conditions:

1. **Edge proxy is the trust boundary:** strip or overwrite any `Forwarded`/`X-Forwarded-*` supplied by external clients, unless policy verifies another upstream proxy chain.
2. **Backend is not directly public:** block direct connections to the backend port via firewall/security group/network policy, or enforce equivalent infrastructure mTLS/allowlist authentication.
3. **Trust only configured proxies/hops:** distinguish trusted proxy IPs from client IPs; when multiple CDN/LB/ingress layers exist, each hop must have clear header responsibilities.
4. **Public host/origin is controlled:** the proxy selects the host from a valid domain set; never blindly reflect arbitrary request-declared `Host` or `X-Forwarded-Host` into redirects or emails.
5. **Framework/container handles metadata consistently:** do not enable two different mechanisms overriding metadata in unclear order; whichever configuration turns headers into request attributes must be verified by tests.
6. **Logging and end-to-end verification:** spoofing bugs or conflicting hops must be caught via negative tests directly at the edge.

**Important:** `ForwardedHeaderFilter` or `ForwardedHeaderTransformer` helps **consume** metadata, but they do not know on their own whether headers came from an authorized proxy. Never enable trusting forwarded headers from arbitrary network sources.

### 4.2. Why "taking the first IP in X-Forwarded-For" is dangerous

Suppose a malicious client sends:

```http
X-Forwarded-For: 127.0.0.1
```

If the edge **appends** without stripping client-supplied values, the backend may see:

```http
X-Forwarded-For: 127.0.0.1, 198.51.100.24
```

If the application blindly takes the first IP, it will treat the request as coming from `127.0.0.1`. This mistake can compromise IP allowlists, rate limits, audit trails, and IP-based authorization decisions.

Determining the real client IP depends on the proxy architecture: start from the TCP connection to the **closest trusted hop** and process chain elements only according to configured proxy/trusted CIDRs policy; never assume "the first element is always the client". If a CDN sits in front, `remote_addr` at the edge may just be a CDN IP, requiring proper `real_ip`/trusted proxies configuration to obtain the verified address.

**Never use IP forwarding as primary authentication.** Even a trusted-source IP can represent NAT/VPN or multiple users; access control requires appropriate principal/session/JWT/mTLS.

## 5. TLS termination and impact on Spring Security

In the diagram from section 2, the browser uses HTTPS while the backend uses internal HTTP. Without proxy metadata handling, the backend may observe:

```text
request.getScheme()      = "http"
request.isSecure()       = false
request.getServerName()  = "app-internal"
request.getServerPort()  = 8080
```

Yet the true user-facing URL is `https://portal.example.test/app/...`.

### 5.1. Redirects generating wrong scheme and host

For example, the application returns:

```http
HTTP/1.1 302 Found
Location: http://app-internal:8080/login
```

The browser cannot reach the internal address, or the request enters a redirect loop, or a wrong-scheme URL leaks to the client. With properly handled trusted metadata and appropriate redirect logic, the application can generate the public address:

```http
HTTP/1.1 302 Found
Location: https://portal.example.test/app/login
```

**Never use an unverified Host header as the basis for sensitive absolute URLs**. For password reset links, activation links, or SSO callbacks, consider using an explicitly configured canonical public base URL and host allowlist rather than relying arbitrarily on the request.

### 5.2. OAuth2/OIDC callback and redirect URI

Spring Security OAuth2 Login can use a redirect URI template based on `{baseUrl}`, such as:

```text
{baseUrl}/login/oauth2/code/{registrationId}
```

If `{baseUrl}` is derived from `http://app-internal:8080` while the IdP only permits:

```text
https://portal.example.test/app/login/oauth2/code/oidc
```

the system may receive a redirect URI mismatch error or fail to complete login. Accurate forwarded metadata configuration and strict control of the canonical host/prefix are essential. At the same time, preserve `state`/`nonce` validation per OAuth2/OIDC—do not fix a mismatch by arbitrarily relaxing allowed redirect URIs at the IdP.

### 5.3. `Secure`, `SameSite`, and session cookies

Authentication cookies issued by the backend must carry attributes suited to HTTPS and the browser model:

- `Secure` ensures the cookie is sent only over secure connections per browser rules; verify the cookie actually carries this flag in external responses.
- `HttpOnly` reduces the ability of JavaScript to read cookies directly; **it does not prevent the browser from automatically sending cookies**.
- `SameSite` mitigates some cross-site cookie-sending contexts but does not replace CSRF tokens, especially with same-site subdomains or flows requiring cross-site cookies.
- `Domain`/`Path` determine cookie scope; they are not an authorization boundary. A `Path` mismatch with the public prefix can cause login to succeed and then lose the session on the next request.
- Session fixation protection, logout, timeout, and CSRF token lifecycle must still function across the proxy chain.

With a servlet container, the backend thinking a request is HTTP can affect cookie generation or URL construction. You can explicitly enforce Secure cookie policy when all public traffic uses HTTPS, alongside configuring trusted forwarded headers for scheme-dependent features.

### 5.4. HSTS and security headers

Spring Security provides HSTS support when a request is considered HTTPS and the HSTS policy is enabled. If the backend only sees HTTP without proper public scheme forwarding, the `Strict-Transport-Security` header may not be emitted as expected. HSTS can be configured at the **TLS edge** or at the backend with trusted HTTPS metadata; avoid emitting conflicting policies.

CSP, `X-Content-Type-Options`, `X-Frame-Options`, and other protective headers each have distinct roles. CSP is not automatically created merely by enabling Spring Security; it must be configured and tested for the application's HTML/scripts. Do not assume HSTS/CSP/CORS eliminate CSRF or host-header poisoning.

## 6. Public path prefix, proxy rewrite, and security matchers

Suppose the public URL is:

```text
https://portal.example.test/app/api/web/orders
```

The proxy uses a rewrite:

```text
/public /app/api/web/orders  ->  backend /api/web/orders
```

Spring Security has matchers:

```java
http.securityMatcher("/api/m2m/**");

http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/web/**").authenticated()
    .anyRequest().denyAll());
```

Crucially, matchers are evaluated against the **request path within the application**, after container/framework/proxy transformations. Do not simply assume Spring sees `/app/api/web/orders` from the public path; nor assume it always sees `/api/web/orders` if container context path, servlet mapping, or forwarded prefix transformer is configured differently.

### 6.1. Security impact of a misconfigured path rewrite

| Public request | Actual backend path | What must be verified |
|---|---|---|
| `/app/api/web/orders` | `/api/web/orders` | Enters browser chain with CSRF if using cookies |
| `/app/api/m2m/orders` | `/api/m2m/orders` | Enters bearer-only chain with no cookie fallback |
| `/app/integrations/payment-events` | `/integrations/payment-events` | Narrow CSRF exception only for exact POST/path, signature verifier |
| `/app/admin/users` | `/admin/users` | Does not bypass authorization due to stripped prefix |
| `/app/assets/site.js` | `/assets/site.js` | Public assets still receive appropriate header policy |
| `/app/api/web/orders/extra` | `/api/web/orders/extra` | Does not accidentally match a narrow exception |

If `X-Forwarded-Prefix: /app` is present, some frameworks use it to construct URIs or adjust request path/base path. **Do not prepend the prefix manually at multiple layers** (proxy + framework + controller), as this can produce `/app/app/...`. Test from the public URL to the controller and the final Location header.

### 6.2. Chain selection rules do not change by browser origin

A `SecurityFilterChain` is selected by its declared matcher. An `Origin` or `X-Forwarded-Host` header **does not automatically turn** a bearer-only API into a browser-session API. If an endpoint accepts cookies for authentication, evaluate CSRF based on credentials and route/chain; never use origin or self-declared headers as a condition to skip CSRF before verifying the entire authentication path.

## 7. Servlet: configuring forwarded headers in Spring Boot

Spring Boot provides configuration to handle forwarding metadata suited to the environment. In Spring Boot 3.x, common options include:

```yaml
# Use only if requests can reach the app solely through a trusted proxy,
# and the proxy has stripped/overwritten external client Forwarded / X-Forwarded-*.
server:
  forward-headers-strategy: framework
```

Values to distinguish:

| Value | General meaning | Notes |
|---|---|---|
| `none` | Do not process forwarded headers automatically via this strategy | Use when there is no proxy forwarding or headers are untrusted |
| `framework` | Let the Spring framework process forwarded metadata | Servlet usually via `ForwardedHeaderFilter`; protect trust boundary at proxy |
| `native` | Delegate handling to container/server native capabilities | Must configure container trusted proxy/IP ranges if applicable |

Depending on the Boot/container version, auto-configuration and default behavior may differ. **Do not enable multiple scheme/host rewrite mechanisms simultaneously without testing their interaction.** Choose one strategy intentionally and verify in the real environment.

### 7.1. Servlet `ForwardedHeaderFilter`

In a manually configured Spring MVC/Servlet application without matching Boot auto-configuration, you can register:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Bean
ForwardedHeaderFilter forwardedHeaderFilter() {
    return new ForwardedHeaderFilter();
}
```

The filter supports `Forwarded` and `X-Forwarded-*` information to adjust how the application observes the public URL and handles certain redirects. **It does not verify a trusted proxy based solely on header names.** Only configure this filter when the network boundary guarantees clients cannot inject metadata themselves.

If Spring Boot already auto-registers `ForwardedHeaderFilter` via `server.forward-headers-strategy=framework`, **do not add a second bean/filter "just to be safe"**. Verify filter ordering relative to scheme/host-dependent components and request matchers.

### 7.2. Remove-only mode when headers should not be trusted

You can choose only to strip forwarded metadata without using it to adjust scheme/host:

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

This is a useful option in architectures that **do not trust forwarding headers**, provided the filter is registered in the appropriate request pipeline and no native handler already interprets the same headers earlier. `removeOnly` cannot restore the public URL if you choose not to trust metadata; when a canonical URL is needed, explicit base URL configuration can be used.

### 7.3. Native container forwarding

For example, Tomcat provides `RemoteIpValve` to handle IP/scheme information from proxies. If choosing `server.forward-headers-strategy=native`, inspect exactly which proxy IPs and headers the container accepts. Never treat all TCP sources as trusted proxies by default and never treat `X-Forwarded-For` as a signed IP list.

A configuration trusting all Internet IPs allows HTTP clients to spoof `X-Forwarded-For`/`X-Forwarded-Proto` that the application accepts as truth. In particular, check trusted/internal proxy settings when multi-tier LBs/CDNs are present.

### 7.4. Spring Security must still be configured independently

Forwarded headers **do not replace** the security chain, CORS, CSRF, or authorization:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain browserSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());
    // CSRF remains enabled by default for browser session/cookies.
    return http.build();
}
```

When TLS terminates at the edge, the backend needs to understand public HTTPS for URLs/headers, yet still require CSRF tokens for state-changing browser POSTs. `permitAll` does not automatically exempt CSRF, and disabling CSRF to work around broken redirects/CORS is out of scope.

## 8. WebFlux Reactive: `ForwardedHeaderTransformer`

Spring WebFlux provides `ForwardedHeaderTransformer` in the `ServerHttpRequest` processing pipeline. With Boot's framework strategy, forwarded metadata is processed via Spring's mechanism corresponding to the Reactive stack.

```yaml
# Same concept as Servlet, used for Spring Boot WebFlux behind a trusted proxy.
server:
  forward-headers-strategy: framework
```

In a WebFlux application without Boot auto-configuration, you can declare an appropriate transformer:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

Similarly to Servlet:

- Only trust forwarded headers behind a trusted proxy that sanitizes headers and restricts backend access.
- Do not register two mechanisms mutating request metadata uncontrollably.
- The transformer handles HTTP/request metadata; it does **not** authorize requests or configure `CsrfWebFilter`.
- When you only want to remove headers without applying them, `ForwardedHeaderTransformer` also supports `setRemoveOnly(true)` in corresponding Spring Framework versions.
- WebFlux uses `ServerWebExchange` and `pathWithinApplication()`; do not copy `HttpServletRequest.getServletPath()` directly into Reactive code.

### 8.1. Reading public URL information in WebFlux

A test-only handler snippet can observe the metadata:

```java
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.web.server.ServerWebExchange;

static String describeRequest(ServerWebExchange exchange) {
    ServerHttpRequest request = exchange.getRequest();
    return request.getURI().getScheme()
        + "://" + request.getURI().getAuthority()
        + request.getPath().pathWithinApplication().value();
}
```

If the proxy sends trusted `X-Forwarded-Proto`/`Host`/`Prefix` and the transformer actually runs, the observed URI reflects the external address as handled by the framework. **Do not use this string for authorization or host allowlisting without a metadata source verification policy.**

### 8.2. WebFlux security chain remains independent

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        // Do not disable CsrfWebFilter on the browser chain.
        .build();
}
```

An SPA using a `WebSession` cookie still needs a CSRF token for POST/PATCH/DELETE. A bearer-only API can use a separate chain if it has **no** cookie fallback. WebFlux's Reactive event loop does not eliminate CSRF risks from browser cookies.

## 9. Nginx edge example: overwriting untrusted metadata

This is an **illustrative example** for a simple architecture: Nginx is the TLS edge receiving client connections directly, with a fixed public domain, and the backend `app-internal:8080` is open only on a private network. Certificates, timeouts, logging, and cache/HTTP2 settings are managed elsewhere in infrastructure.

```nginx
server {
    listen 443 ssl;
    server_name portal.example.test;

    # SSL certificates and TLS policy are configured separately.

    location /app/ {
        # /app/orders -> /orders on backend (trailing slash is significant).
        proxy_pass http://app-internal:8080/;

        # External host is controlled; do not blindly reflect client Host.
        proxy_set_header Host portal.example.test;

        # Overwrite forwarding metadata that the client might self-declare.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Prefix /app;

        # Direct 1-edge pattern: TCP source is the client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

**Do not copy this pattern verbatim for multi-hop CDN/LB setups.** When Nginx sits behind an LB/CDN, `$remote_addr` may be the previous hop's IP rather than the user. You must configure a trusted proxy set and proper real client IP mechanism, ensuring Internet-supplied values are stripped or verified at the trusted edge.

Items to verify:

1. The proxy must be configured to handle invalid hosts with an explicit reject/routing policy, preventing arbitrary Host headers from affecting security URLs.
2. Backend ports do not allow direct Internet connections.
3. The proxy writes scheme/host/port/prefix values **consistently** with the public URL.
4. How `proxy_pass` handles trailing slashes determines path rewriting. Test with real paths, not just by reading config.
5. Both standard `Forwarded` and `X-Forwarded-*` must be handled clearly to avoid conflicts or spoofed values slipping into parsers.
6. CORS, CSRF, authentication, and authorization must still be enforced by Spring Security; proxy forwarding does not replace these layers.

### 9.1. Multiple proxies: per-hop responsibilities

```text
Browser -> CDN -> Cloud LB -> Ingress -> Spring Boot
```

In a multi-hop chain:

- The CDN/LB may already have added `X-Forwarded-For` and TLS metadata.
- Ingress must know whether the previous hop is trusted; never "trust all".
- Appending versus overwriting `X-Forwarded-For` is decided by infrastructure policy. Never let client-supplied chain prefixes be treated as the real IP.
- If the edge and ingress write conflicting `X-Forwarded-Proto` values, the application may infer the wrong scheme. Define a clear authoritative source.
- Information used for security decisions such as IP allowlists, tenant-by-host, or callback URLs should not be taken directly from unverified headers.

Maintain a trust boundary diagram per environment (local/staging/production), including TCP sources, trusted CIDRs, stripped headers, and headers added at each hop.

## 10. Impact on CORS, CSRF, and origin checks

### 10.1. CORS evaluates the **caller** origin, not the internal host

Suppose `https://app.example.test` calls the public API `https://api.example.test` through an ingress. The CORS allowlist usually needs to contain the **valid frontend origin**:

```text
https://app.example.test
```

Not:

```text
http://app-internal:8080
```

and never allow arbitrary origins by reading `X-Forwarded-Host`. The CORS policy must be configured with an intentional list of origins matching the credential policy.

### 10.2. Servlet: CORS configuration with an explicit allowlist

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.test"));
    cors.setAllowedMethods(
        List.of("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
    cors.setAllowedHeaders(
        List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/web/**", cors);
    return source;
}
```

This sample configuration needs to be integrated into `HttpSecurity.cors(...)` or the corresponding CORS pipeline, and tailored to the actual API. If the client uses the `Authorization` header, add that header where needed rather than expanding arbitrarily.

**CORS preflight** is an `OPTIONS` request and usually carries no session cookie/bearer auth. CORS must be processed before filters requiring authentication if they would block preflight. `permitAll` for OPTIONS alone does not generate full CORS responses and **does not replace CSRF**.

### 10.3. CSRF and Origin: two distinct forms of evidence

For browsers using session cookies:

- `POST /api/web/orders` must carry a valid CSRF token per policy, even when the application runs behind an HTTPS proxy.
- `Origin`/`Referer` or Fetch Metadata headers can supplement defenses when properly configured and evaluated against the threat model.
- Never rely solely on CORS or the frontend being on a different host to disable CSRF.
- `SameSite` is an additional layer; same-site does not mean same-origin.
- If the browser changes public hostname, CSRF tokens, cookie scope, and redirects may need updating.

For server-to-server webhooks with HMAC or bearer-only APIs, CSRF may not be needed per their contract, yet forwarded metadata **is not an authentication credential** and cannot replace signatures/JWTs.

### 10.4. Host spoofing is not just a redirect bug

If an application builds password reset emails, activation links, OAuth2 callbacks, or file download URLs from a client-spoofable host, an attacker can leak sensitive links to a domain they control.

Defenses:

1. Accept only approved public hosts at the edge.
2. When generating absolute links outside a request, use an explicitly configured canonical base URL or strict host whitelist check.
3. Never trust `X-Forwarded-Host`/`Forwarded: host=...` directly from clients.
4. Write negative tests for unknown hosts, spoofed forwarded hosts, and requests bypassing the edge.
5. Never assume an HTTPS response proves the host has been controlled.

## 11. Testing: don't just read proxy configs

There are two distinct test groups:

- **Functionality:** When requests pass through the trusted edge, the application sees the correct public scheme/host/port/prefix, and redirects/cookies/security headers work.
- **Trust boundary:** When a client attempts to inject `Forwarded`, `X-Forwarded-*`, or out-of-policy `Host`, the proxy must strip/overwrite/reject them; the backend must never accept spoofed values as truth.

A `MockMvc` test with simulated forwarding headers usually **only proves the framework interprets headers**, not that the edge sanitizes them.

### 11.1. Public URL and trust boundary test matrix

| Case | Expected behavior |
|---|---|
| Public GET via HTTPS edge | Application processes request, generates public HTTPS URLs/redirects |
| Login redirect | `Location` contains no `app-internal`, `localhost`, or unintended `http://` |
| OAuth2 Login callback | Redirect URI matches IdP allowlist and public prefix |
| External request with path `/app/...` | Handler/authorization/CSRF matchers work properly after rewrite |
| Proxy sends trusted `X-Forwarded-Proto=https` | Scheme/isSecure interpreted accurately in configured stack |
| Proxy sends valid public host and port | Absolute URLs do not leak internal hostname/port |
| Proxy sends stripped prefix | `/app` is neither lost nor duplicated on redirect |
| Browser HTTPS login | Auth cookie carries `Secure`/`HttpOnly`/`SameSite` per policy |
| Spring Security HSTS on HTTPS | Header appears where HSTS emission is configured |
| Browser POST without CSRF token | Rejected by CSRF if using cookie/session, with no side effects |
| Browser POST with valid CSRF token | Passes CSRF, proceeds to authorization/business logic |
| CORS preflight from allowed origin | CORS headers/methods/headers returned per allowlist |
| CORS preflight from non-allowlisted origin | No CORS permission granted outside policy |
| Client spoofs `X-Forwarded-Host=evil.example` | Stripped/overwritten/rejected by edge, no links generated to spoofed host |
| Client spoofs `X-Forwarded-Proto=https` on non-policy connection | Cannot deceive TLS/security decisions |
| Client spoofs `X-Forwarded-For=127.0.0.1` | Does not pass internal IP allowlist/rate limit |
| Direct backend connection from external network | Blocked at network layer or infrastructure auth |
| Encoded/unusual request paths | HTTP firewall and routing reject/normalize per policy |
| Multi-tier CDN/LB/Ingress | IP/scheme/host selected accurately per specific trust chain |

Never declare "secure" solely because the status is 200/302/403. Inspect **the path, Location/Cookie/CORS header values, auth/CSRF side effects, and spoofing prevention**.

### 11.2. Servlet: MockMvc example observing scheme/host

A **test-only** controller, never exposed publicly in production:

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TestAddressController {
    @GetMapping("/__test/address")
    Map<String, Object> address(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort(),
            "path", request.getRequestURI());
    }
}
```

You can use `MockMvc` with `ForwardedHeaderFilter` to verify the **metadata transformation mechanism**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ForwardedHeaderFilterTest {
    private final MockMvc mockMvc = MockMvcBuilders
        .standaloneSetup(new TestAddressController())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void trustedForwardedMetadataChangesObservedPublicAddress()
            throws Exception {
        mockMvc.perform(get("/__test/address")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "portal.example.test")
                .header("X-Forwarded-Port", "443"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.scheme").value("https"))
            .andExpect(jsonPath("$.secure").value(true))
            .andExpect(jsonPath("$.host").value("portal.example.test"))
            .andExpect(jsonPath("$.port").value(443));
    }
}
```

**Test limitation:** Because the test supplies forwarding headers directly, it proves the filter **can trust and transform those values**. Therefore, it does **not** prove the security boundary before Spring blocks spoofing. You must add tests through the **real edge proxy** (or equivalent environment) sending client-forged forwarded headers to prove the proxy overwrites/strips them.

Beyond this test, login tests, missing/invalid/valid CSRF token tests, Location headers, `Set-Cookie`, and HSTS must traverse the real Spring Security chain or an appropriate front door. `standaloneSetup` only includes the controller + added filters and does not run the application's full security setup.

### 11.3. WebFlux: testing transformer and security chain

With `WebTestClient` integrated into an application with `ForwardedHeaderTransformer`, create a test endpoint returning:

- `exchange.getRequest().getURI().getScheme()`;
- `getURI().getHost()`, `getURI().getPort()`;
- `getPath().pathWithinApplication()` or the corresponding application path;
- indicators that the security filter/CSRF ran.

Example test request:

```java
webTestClient.get()
    .uri("/__test/address")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "portal.example.test")
    .header("X-Forwarded-Port", "443")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scheme").isEqualTo("https")
    .jsonPath("$.host").isEqualTo("portal.example.test");
```

This example assumes the test controller returns JSON matching the contract. It only verifies how the transformer works when headers are present; it does **not** prove the proxy prevents spoofing. In WebFlux, separate security tests must run through `SecurityWebFilterChain` and `CsrfWebFilter`, avoiding direct handler invocation as a CSRF regression test.

### 11.4. Inspecting raw and transformed values

In an observable test environment, record **without secrets**:

```text
public_url:       https://portal.example.test/app/orders/42
edge_target:      http://app-internal:8080/orders/42
trusted_peer:     <private-ip-of-ingress>
raw_remote_addr:  <private-ip-of-ingress>
observed_scheme:  https
observed_host:    portal.example.test
observed_prefix:  /app
response_location: https://portal.example.test/app/login
```

Never log cookies, access tokens, authorization headers, or raw signed webhook payloads. For user IPs, comply with data privacy policies and retention limits. Distinguish `raw_remote_addr` (TCP hop IP) from `effective_client_ip` derived through the trusted chain; do not combine both into an ambiguous "client_ip" field.

## 12. Diagnosing common conflicts

### 12.1. Redirect to `http://localhost:8080` or internal hostname

**Hypothesis:** The backend is using the internal scheme/host/port when building absolute URLs. Check whether the proxy sends correct metadata, whether Spring Boot uses the right framework/native strategy, and whether the security chain/controller building redirects uses the right request/public URL.

**Do not fix by:** expanding `allowedOrigins("*")` or disabling CSRF. This is not a CORS/CSRF issue by default.

### 12.2. HTTPS ↔ HTTP redirect loop

The LB may terminate TLS and forward internal HTTP, while the application keeps requiring HTTPS because it does not know the public request used HTTPS. Check trusted `X-Forwarded-Proto`, `request.isSecure`, and redirect rules at both the proxy and Spring Security.

Do not disable HTTPS enforcement/hardening just to "break the loop" without finding where scheme information was lost.

### 12.3. OAuth2 redirect URI mismatch

`{baseUrl}` may be using the wrong scheme, host, port, or prefix. Inspect the public URL, forwarded metadata, context path, reverse proxy rewrite, and the redirect URI registered at the IdP. Do not widen a global redirect whitelist as a workaround.

### 12.4. Login succeeds but browser does not keep the session

The cookie may lack `Secure`, have the wrong `Domain`, `Path`, `SameSite`, or be blocked by the browser in cross-site contexts. Inspect `Set-Cookie` in the **public response** and the cookie actually sent in the subsequent request, along with session lifecycle and CSRF token. Do not disable CSRF without understanding why the session was lost.

### 12.5. HSTS does not appear

The backend receives HTTP and does not know about public HTTPS, or the Spring Security header writer does not run in the selected chain. Alternatively, HSTS might only be configured at the edge. Verify header ownership and the HTTPS boundary; do not emit HSTS arbitrarily in environments that do not satisfy HTTPS policy.

### 12.6. CORS 403 even though frontend is on a company domain

`https://app.example.test` and `https://api.example.test` are still two separate origins. Check caller `Origin` and allowlist, preflight OPTIONS, and allowed headers/credentials; `X-Forwarded-Host` describes the target host, not the caller `Origin`. A same-site domain is not permitted by CORS by default.

### 12.7. POST through proxy returns 403 CSRF, direct backend behaves differently

Path rewrite or security chain selection may route the request into a different chain. The CSRF token header/cookie might be stripped by the proxy, or the cookie scope might be wrong. Check public URL → backend path, selected chain, token repository, and request handler. **Do not** switch all of `/api/**` to CSRF-off.

### 12.8. Logs report every request coming from one load balancer IP

`getRemoteAddr()` typically sees only the nearest TCP hop. Configure the trusted proxy IP chain/real-ip mechanism at the edge/container and test for spoofing. Never use an unverified `X-Forwarded-For` value as the primary client IP.

### 12.9. Client spoofs `X-Forwarded-Host` and alters password reset links

The edge fails to sanitize or the backend trusts metadata from untrusted sources. Block direct backend access, strip/overwrite forwarding headers, allowlist canonical public hosts, write negative spoofing tests, and assess any issued links if an incident occurred.

### 12.10. HTTP firewall blocks URLs with unusual encoding/semicolons

`StrictHttpFirewall` may reject requests before CSRF matchers evaluate; the URL/path after proxy rewrite may differ from expectations. Never loosen the firewall/matcher just to let non-standard requests through; identify the URL source, encoding, route, and trust boundary.

## 13. Case study

A Spring Security application runs at backend `http://10.0.4.20:8080`. Users access:

```text
https://academy.example.test/portal/
```

The load balancer terminates TLS, the ingress rewrites `/portal/` to `/`, and sends:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: academy.example.test
X-Forwarded-Prefix: /portal
X-Forwarded-For: 198.51.100.24
```

The development team observes:

- Login redirects to `http://10.0.4.20:8080/login`.
- OAuth2 provider reports `redirect_uri mismatch`.
- HSTS is absent from backend responses.
- The SPA at `https://app.example.test` receives CORS errors calling the API.
- Security logs only show the ingress IP.
- A request sending `X-Forwarded-For: 127.0.0.1` causes the allowlist system to accept it as an internal user.
- Some browser POSTs hit the `/api/m2m/**` chain requiring no CSRF after path rewrite.

**Question:** What are the root causes and corresponding remediation steps?

**Reference analysis:**

1. Wrong redirect/IdP callback: the application has not restored the correct public scheme/host/prefix, or canonical URL logic is wrong. Configure an appropriate framework/native forwarding strategy **after** the trusted edge sanitizes headers; test public Location/callback.
2. Missing HSTS: the backend does not see HTTPS or the header is configured at the edge/another chain. Clearly assign HSTS ownership and verify the public response.
3. CORS errors: `Origin: https://app.example.test` must be evaluated against the API's CORS allowlist; `X-Forwarded-Host` does not replace caller origin. Configure preflight and appropriate credentials/headers.
4. Logs showing ingress IP: remote socket IP differs from client IP. Use a trusted proxy chain, protect against spoofing, and separate raw peer vs. effective client IP in logs.
5. Allowlist accepting `127.0.0.1` from client: vulnerability from trusting client-spoofed `X-Forwarded-For`. The edge must strip/overwrite it and the backend must not be directly public; remove untrusted first-IP logic.
6. Browser POST slipping into CSRF-off chain: inspect path rewrite and `securityMatcher`, especially mixing cookie sessions with bearer-only routes. Separate routes/chains, keep CSRF for browser credentials, and test cookie fallback.
7. Retest against the public URL rather than only sending requests directly to port 8080, because direct requests do not represent the production topology.

In particular, **do not mix three types of conclusions**: fixing forwarded metadata resolves URLs; fixing CORS resolves cross-origin script access; fixing CSRF/security chains resolves auto-sent browser credential requests and access control.

## 14. Pre-deployment checklist

- [ ] Have a diagram for browser → CDN/LB → ingress/reverse proxy → backend, clearly marking TLS termination and path rewrite.
- [ ] Public scheme/host/port/prefix are identified and not confused with the backend socket.
- [ ] Caller `Origin` is distinguished from request target `Host`/`X-Forwarded-Host`.
- [ ] Edge strips/overwrites `Forwarded` and `X-Forwarded-*` headers from untrusted sources per policy.
- [ ] Backend is not directly reachable from the Internet or is protected by equivalent network controls.
- [ ] A list of trusted proxies/CIDRs is defined; do not trust all IPs or blindly pick the first element in `X-Forwarded-For`.
- [ ] One appropriate framework/native/none forwarding strategy is chosen without duplicate metadata transformations.
- [ ] Servlet `ForwardedHeaderFilter` or container forwarding is verified for version and ordering.
- [ ] WebFlux `ForwardedHeaderTransformer` is used when needed and tested with real requests.
- [ ] `X-Forwarded-Prefix` and rewrites do not cause paths or redirects to duplicate/lose prefixes.
- [ ] Login redirects, OAuth2/OIDC callbacks, and absolute links always use allowed public hosts.
- [ ] Negative tests cover Host/Forwarded/X-Forwarded-Host spoofing, generating no links/reset tokens to fake hosts.
- [ ] Session cookies carry `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path` as required and are sent back by the browser.
- [ ] HSTS and CSP/security headers are explicitly configured at the edge or Spring Security and tested on public responses.
- [ ] Cookie-using browser APIs retain CSRF tokens for unsafe methods; bearer-only chains have no cookie fallback.
- [ ] CORS allowlist targets frontend origins, avoiding internal hosts or inappropriate wildcard credentials.
- [ ] OPTIONS preflight is handled properly without confusing CORS errors with CSRF/authentication.
- [ ] HTTP firewall and security matchers are tested with URLs after proxy rewrite and relevant path encoding.
- [ ] Servlet/Reactive tests cover trusted forwarding, alongside integration tests through the **real edge** proving anti-spoofing.
- [ ] No cookies, raw JWTs, or sensitive data are logged when diagnosing request headers.
- [ ] 302/401/403/400 responses are verified with traces from proxy, chain/filter, and handler, not inferred from status codes alone.

**Remember:** Reverse proxies and load balancers create **two valid yet distinct views** of the same request: the public address seen by the browser and the internal connection address received by the backend. Spring can reconstruct the public URL from forwarding metadata, but **metadata must only be trusted after a trusted proxy controls and strips spoofed values**. Verify host, scheme, prefix, and IP against the trust boundary, then retest redirects, cookies, CORS, CSRF, headers, and security chains on both Servlet and Reactive.
