# Detecting HTTPS to write HSTS and cookies accurately

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — implementing HTTP and browser defenses in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions on both Servlet and Reactive.  
> **Topic:** When TLS terminates at a reverse proxy or load balancer, **the browser accesses HTTPS while the backend may receive HTTP**. The application must accurately detect public HTTPS to emit HSTS, build URLs/redirects, and write appropriate session cookies, while never trusting `X-Forwarded-Proto` from unauthorized sources.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish **HTTPS of the client → edge connection**, **HTTP/TLS of the edge → Spring hop**, and the request's secure state observed by the framework.
2. Explain why Spring Security may **omit `Strict-Transport-Security`** when the backend sees HTTP even though the browser uses HTTPS.
3. Configure forwarded schemes via a trusted proxy and choose handling for Servlet `ForwardedHeaderFilter`, container-native, or Reactive `ForwardedHeaderTransformer`.
4. Write explicit HSTS configurations, understanding `max-age`, `includeSubDomains`, `preload`, rollout risks, and why HSTS **only works when browsers receive it over valid HTTPS**.
5. Distinguish automatic `isSecure()` detection from explicitly setting `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` on **session cookies**.
6. Configure session cookies in Spring Boot for **Servlet** and **WebFlux/Reactive**, considering Spring Session and CSRF cookies.
7. Diagnose HTTP↔HTTPS redirects, wrong OAuth2 callbacks, browsers withholding cookies, and CSRF 403s when TLS termination/prefix rewrites change.
8. Build test suites covering **Servlet/Reactive tests**, checking `Set-Cookie`/HSTS on public endpoints, and **negative tests against forwarded-header spoofing** through the edge.
9. Evaluate boundaries across HSTS/CORS/CSRF/sessions without substituting one mechanism inappropriately for another.

**Key takeaway:** HSTS and session-cookie policies are **two distinct response outcomes**. Forwarded schemes help the app know about public HTTPS; however, the **`Secure` flag must still be verified in `Set-Cookie`**, and HSTS must be verified in the **HTTPS response the browser actually receives**.

## 2. One request, two perspectives on HTTPS

Suppose a user opens:

```text
https://account.example.test/app/settings
```

System deployment:

```mermaid
flowchart LR
    U["Browser\nHTTPS :443\naccount.example.test"] -->|"Valid TLS"| E["Edge/LB\nTLS termination"]
    E -->|"Private HTTP :8080"| W["Spring Boot\nServlet or WebFlux"]
    W -->|"Set-Cookie / HSTS / redirect"| E
    E -->|"HTTPS response"| U
```

At the browser, the connection to the edge is HTTPS. Yet the backend may observe:

```text
scheme       = http
host         = app.internal
port         = 8080
isSecure     = false   (Servlet)
URI.scheme   = http    (WebFlux)
```

This is valid in TLS-termination architectures; **do not assume** TLS must be deployed twice across every hop. However, inaccurate metadata in Java can impact:

- `Location` redirecting to `http://app.internal:8080/login`.
- Spring Security omitting HSTS where expected because it does not recognize the request as HTTPS.
- Some session cookie creators omitting `Secure` because they believe the request is HTTP.
- OAuth2/OIDC redirect URIs missing `https` or using the wrong host/port.
- `Set-Cookie: ...; Path=/` mismatched against public prefix `/app`.
- Browsers sending POSTs without session cookies/CSRF tokens after redirects → confusing 302/401/403 responses.

**Two questions must be separated:**

1. Is the browser **truly** connecting over valid HTTPS to the public domain? → Edge/TLS/hostname/certificate own this.
2. Does Spring **observe the right public scheme** to construct headers, cookies, and URLs? → Trusted forwarded metadata or canonical URL/response policy configuration.

### 2.1. The backend does not automatically know the outer hop's protocol

For example, a trusted edge may send:

```http
GET /settings HTTP/1.1
Host: app.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: account.example.test
X-Forwarded-Port: 443
X-Forwarded-Prefix: /app
```

Once Spring is configured to process forwarding **through trusted infrastructure**, the request can reflect the public scheme and host for URL construction. Yet if an Internet client sends `X-Forwarded-Proto: https` straight to the backend, **there is no public TLS guarantee**.

### 2.2. "TLS at the edge" and "Secure cookie" are not synonymous

A `Secure` session cookie is a **browser cookie-sending policy**; it does not indicate whether the backend itself speaks TLS. A system can issue:

```http
Set-Cookie: JSESSIONID=<opaque-session-id>; Path=/app; Secure; HttpOnly; SameSite=Lax
```

even when edge → Spring uses internal HTTP, provided the browser receives the response over public HTTPS.

Conversely, a cookie **lacking `Secure`** can be sent by browsers over HTTP whenever HTTP remains reachable; cached HSTS reduces risk yet **does not replace marking auth cookies `Secure`**.

## 3. Three HTTPS states to monitor independently

| State | Where verified | What it answers |
|---|---|---|
| **Verified public TLS** | Edge, TLS listener, certificate, vhost/SNI | Is the browser securely connected to the public hostname? |
| **HTTPS reflected in Spring request** | Servlet `isSecure()`/scheme, WebFlux URI scheme | Does the framework believe the request is public HTTPS? |
| **HTTPS policy on response** | HSTS, `Set-Cookie: Secure`, Location redirects | Will the browser store HSTS rules and send cookies properly? |

A request can satisfy state 1 without state 2 due to a missing forwarding strategy. A request can exhibit state 2 due to **spoofed headers** while state 1 was never verified. State 3 depends on individual header writers/cookie serializers/session repositories, so it is not guaranteed merely because state 2 looks right.

### 3.1. Classic failure table

| Browser → edge | Edge → backend | Spring sees | HSTS from Spring | Automatic session cookie |
|---|---|---|---|---|
| Valid HTTPS | HTTP | HTTP without forwarding | Likely omitted | Risk of missing `Secure` if request-dependent |
| Valid HTTPS | HTTP | HTTPS via trusted forwarding | Can be emitted per chain/policy | Can auto-mark `Secure` if serializer checks secure-state |
| Valid HTTPS | HTTP | HTTP while edge owns HSTS | Edge emits HSTS | Still requires explicit cookie config |
| Public HTTP (disallowed on login) | HTTP | HTTPS due to forged header | Secure-state conclusion **untrusted** | Cookies/redirects can be manipulated |
| Valid HTTPS | HTTPS to backend | Direct HTTPS or via matching forwarding | Can be emitted | Cookie verification still mandatory |

**Never use HSTS or the Secure flag as sole proof that public TLS is properly deployed.** Verify certificates/hostnames, network routes, and real responses together.

## 4. What is HSTS and how do browsers enforce it?

HTTP Strict Transport Security (HSTS), per RFC 6797, lets a server declare that browsers should use HTTPS when accessing that hostname for a specified duration.

Example:

```http
Strict-Transport-Security: max-age=86400
```

Browsers receiving the header **over a valid HTTPS connection** cache the policy for that hostname. Afterward, if a user enters an HTTP URL for that cached hostname, the browser upgrades the request to HTTPS **before sending any HTTP request over the network**.

### 4.1. What does HSTS protect against?

HSTS reduces an attacker's ability to tamper with **subsequent HTTP visits after the policy is cached**. It complements HTTP→HTTPS redirects, because 301/302 redirects occur only **after an initial HTTP request** if the browser lacks an HSTS policy.

HSTS does **not**:

- Encrypt the edge → backend connection if that hop uses HTTP.
- Prove `X-Forwarded-Proto` is trustworthy.
- Replace valid TLS certificates and certificate management.
- Authenticate principals, sessions, or JWTs.
- Prevent CSRF; browsers still attach cookies automatically under matching conditions.
- Automatically set `Secure`, `HttpOnly`, or `SameSite` on cookies.
- Replace CSP, CORS, HTTP firewalls, or authorization.
- Fully protect the very first HTTP visit if the browser has no cached policy and the domain is not preloaded.

### 4.2. Key directives

| Directive | Example | Meaning |
|---|---|---|
| `max-age` | `max-age=86400` | Duration (seconds) the browser caches the policy |
| `includeSubDomains` | Present or omitted | Extends policy from current hostname to all subdomains |
| `preload` | Present or omitted | Signal used during preload submission; **writing the directive alone does not add the domain to preload lists** |

Fully approved production example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Risk of `includeSubDomains`:** If `example.test` emits HSTS with this directive, browsers force HTTPS for `legacy.example.test` as well. If any subdomain still depends on HTTP, the policy breaks it. Inventory all subdomains before enabling.

### 4.3. `preload` is a domain governance decision, not a universal safe default

Preloading enrolls hosts in browser-embedded HSTS lists; requirements and removal processes can be lengthy.

- Use only when the organization controls the hostname/domain and all related subdomains satisfy program HTTPS criteria.
- Check current criteria at [hstspreload.org](https://hstspreload.org/).
- Never enable `preload=true` merely because a documentation snippet shows it.
- Removing preload status requires a separate process, not just sending `max-age=0`.

This lesson uses `preload(false)` in examples to model **intentional rollout**, without claiming all Spring Security versions share the same defaults.

### 4.4. HSTS is accepted by browsers only over valid HTTPS

An insecure HTTP response may contain the text:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
```

HSTS-compliant browsers **ignore HSTS headers received over insecure HTTP**. That is why Spring Security intentionally writes HSTS only on requests recognized as HTTPS by its mechanism.

For HTTPS responses with untrusted certificates, do not assume browsers cache HSTS. Verify with a real browser, valid hostname, and trusted TLS chain.

### 4.5. HSTS is host-scoped, not path-scoped

HSTS binds to a **hostname**, not to `/login`, `/admin`, or `/app` individually; nor does it create separate rules per TCP port. Be cautious if the hostname hosts legacy apps or services on non-default ports.

**Never use HSTS to force users onto specific paths or replace HTTPS setup at the reverse proxy.**

### 4.6. Gradual max-age rollout

A phased rollout approach:

1. Test HTTPS redirects and HSTS in staging on a test host.
2. Start production with `max-age=300` or `86400` on verified hostnames.
3. Monitor redirects/SSO, certificate renewals, subdomains, and mixed-content errors.
4. Increase duration to `max-age=604800` and then `31536000` per policy.
5. Consider `includeSubDomains` and `preload` **after** auditing the entire domain.
6. Maintain a recovery plan for certificate/HTTPS outages throughout the cached policy window.

These durations are an **illustrative roadmap**, not mandatory exact intervals.

## 5. Spring Security Servlet: when is HSTS written?

In Servlet, Spring Security includes an HSTS header writer; standard behavior adds HSTS only when the request is considered secure. When TLS terminates at a proxy, `HttpServletRequest.isSecure()` must reflect public HTTPS **via trusted metadata** before the header writer checks.

### 5.1. Configuring a `SecurityFilterChain` with explicit HSTS

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain browserSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/__test/ping", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .headers(headers -> headers
            .httpStrictTransportSecurity(hsts -> hsts
                .includeSubDomains(false)
                .preload(false)
                .maxAgeInSeconds(86400)));

    // Do not disable CSRF on the browser/session chain.
    return http.build();
}
```

The example uses a short `max-age` to illustrate an intentional policy; production requires a reviewed duration. Setting `includeSubDomains(false)` avoids applying across all subdomains in exercises.

**Understand the limit:** The header writer does not turn an HTTP request into HTTPS; it writes headers on the chain's response. If a public HTTPS request is still seen as HTTP by Spring, HSTS may be omitted at the backend.

### 5.2. Never write HSTS unconditionally inside controllers

An anti-pattern:

```java
// DO NOT treat this as a fix for a broken trust boundary:
response.setHeader(
    "Strict-Transport-Security",
    "max-age=31536000; includeSubDomains");
```

If controllers add headers ad hoc, policies diverge, headers duplicate, and HTTPS detection bugs hide. Crucially, **the header on an HTTP response is ignored by browsers for HSTS**.

Designate **one layer owning HSTS** (edge or Spring Security), enforce one unified policy, and test the actual browser-received response.

### 5.3. Multiple security chains: does HSTS run in the selected chain?

```text
GET /app/api/web/orders
   -> proxy rewrites to /api/web/orders
   -> Spring Security picks the first matching SecurityFilterChain
   -> headers writer belongs to the selected chain
```

HSTS may be absent if:

- The request bypasses Spring Security via `web.ignoring()` or an equivalent bypass.
- The selected chain disabled `headers`/HSTS.
- A filter exits abnormally before the header writer runs.
- The request's scheme is not recognized as secure.
- The header is emitted only at the edge rather than the backend.

A 403/404/302 alone does not tell whether HSTS ran; **inspect actual headers and confirm the emitting layer**.

## 6. Spring Security Reactive: HSTS with `ServerHttpSecurity`

In WebFlux, Spring Security provides an HSTS header writer; requests are observed via `ServerHttpRequest`/`ServerWebExchange`. When TLS terminates at the edge, the URI scheme must be restored via trusted forwarding if the backend emits HSTS.

### 6.1. `SecurityWebFilterChain` example

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/__test/ping", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .headers(headers -> headers
            .hsts(hsts -> hsts
                .includeSubdomains(false)
                .preload(false)
                .maxAge(Duration.ofDays(1))))
        // Keep CSRF enabled by default on browser/session chain.
        .build();
}
```

API names differ from Servlet: Reactive uses `headers.hsts(...)` and `Duration` for `maxAge`; Servlet uses `httpStrictTransportSecurity(...)` and `maxAgeInSeconds(...)`. Do not copy APIs mechanically between stacks.

### 6.2. `ForwardedHeaderTransformer` is not a security filter

Spring WebFlux provides `ForwardedHeaderTransformer` to update how `ServerHttpRequest` is interpreted from proxy metadata. It runs in WebFlux's request-processing infrastructure, **not** inside `SecurityWebFilterChain`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

// Declare only when Boot/framework has not already registered a matching transformer.
@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

If Boot already auto-configured the `framework` forwarding strategy, do not register a duplicate transformer. And the transformer **does not prove the proxy is trusted**, so Internet-supplied values must still be stripped/overwritten at the edge first.

## 7. Configuring forwarded scheme by Spring Boot version

Property names depend on version; therefore check runtime versions **before** deployment.

### 7.1. Spring Boot 2.2–4.1

```yaml
# Boot 2.2–4.1, Servlet or WebFlux per chosen web stack.
server:
  forward-headers-strategy: framework
```

`framework` uses Spring Framework handling (Servlet `ForwardedHeaderFilter`; WebFlux `ForwardedHeaderTransformer`). You may choose `native` when the web server supports the proxy's contract and trust config fits.

### 7.2. Spring Boot 4.2

```yaml
# Spring Boot 4.2: new namespace.
server:
  request:
    header:
      forwarded:
        strategy: framework
```

When using the native/server-level strategy in 4.2, the value is `web-server` instead of `native`. Never keep both old `server.forward-headers-strategy` and new `server.request.header.forwarded.strategy`: Boot 4.2 release notes state this causes **startup failure**.

If the proxy strips prefix `/app` and you need the framework to process it, Boot 4.2 ignores `X-Forwarded-Prefix` by default; enable it intentionally:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

**In this lesson, HTTPS detection only needs proto, yet cookie `Path`, OAuth redirects, and public URLs may depend on prefix.** Do not overlook prefixes when designing end-to-end tests.

### 7.3. When to choose `native`/`web-server`?

Use `web-server`/`native` if the server (Tomcat, Jetty, Reactor Netty...) fully supports the metadata and trusted-proxy model you need. For instance, Tomcat has `RemoteIpValve` with proxy config, while WebFlux on Reactor Netty behaves differently.

Never assume every server treats `X-Forwarded-Prefix` or RFC `Forwarded` identically. When you need capabilities the server lacks, pick `framework` per version and test.

### 7.4. `none` does not solve everything

`none` turns off Boot's active forwarded strategy, yet does not guarantee other custom filters/server configs stop reading headers. When the public URL is fixed, the app can use a canonical base URL for links, while HSTS is managed at the TLS edge and session cookies set `Secure` explicitly.

However, do **not** treat that as a solution if the app still needs request-aware redirects/callbacks or host-based routing, unless the entire flow is tested.

## 8. Trust boundary for `X-Forwarded-Proto`

### 8.1. Never let clients declare "I used HTTPS"

An Internet client can try sending:

```http
GET /login HTTP/1.1
Host: account.example.test
Forwarded: proto=https;host=account.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: account.example.test
```

If the backend is directly reachable or the proxy passes headers verbatim, `isSecure()`/URI scheme can become HTTPS **from a forged header**. The HSTS header writer or secure-state-dependent serializers may then handle responses inconsistently with the true public connection.

**Principle:** Public HTTPS must be **verified by the TLS edge** via its listener/connection, then the edge **overwrites** the forwarding scheme; Java trusts metadata only after a trusted hop.

### 8.2. Defense diagram

```mermaid
flowchart TD
    C["Untrusted Internet client"] --> E["Edge verifies TLS / Host / SNI"]
    E --> A["Strip Forwarded and X-Forwarded-* from client"]
    A --> B["Emit canonical proto=https, host, port"]
    B --> N["Backend accepts connections only from trusted proxies"]
    N --> F["Spring forwarded strategy"]
    F --> S["Spring Security HTTPS/HSTS + session cookie policy"]
    C -. "Direct backend access must be blocked" .-> N
```

Verify all of the following:

1. Edge serves valid HTTPS for the public hostname.
2. Edge rejects/redirects HTTP at the public boundary per policy; never transmit credentials over insecure channels.
3. Edge strips or overwrites **both** RFC `Forwarded` and the `X-Forwarded-*` family.
4. Backend blocks direct Internet access; only trusted proxies/service identities are permitted.
5. With multi-hop CDN/LB/ingress, each hop clarifies the authoritative source of proto/host/port.
6. Spring never reads raw headers in another consumer (custom filter) ahead of the trust boundary.
7. No conflicts like `Forwarded: proto=http` alongside `X-Forwarded-Proto=https` interpreted differently across layers.

### 8.3. Client IP differs from HTTPS detection

`X-Forwarded-For` is a **client IP** concern, not TLS proof. Never read `X-Forwarded-For: 127.0.0.1` to treat a request as trusted or skip CSRF.

Where IP allowlists/rate limits are needed, resolve IPs via a trusted-hop policy from verified peers. IP never replaces authentication, user identity, or authorization.

## 9. Should the edge own HSTS or should Spring Security own HSTS?

Both options can be valid. What matters is **one clear policy and testing the public response**.

| Criterion | HSTS at TLS edge | HSTS in Spring Security |
|---|---|---|
| HTTPS detection | Edge knows public TLS directly | Relies on reliably restored request scheme |
| Covers edge-generated responses | Can include edge redirects/errors per config | Only responses traversing Spring Security chains |
| Multi-microservice coordination | Centralized at the virtual host | May vary across apps/chains |
| Risks | Wrong vhost/inheritance, overly broad `includeSubDomains` | Missing trusted forwarding, chain skipped, HSTS absent |
| Testing | Browser-facing headers on all key routes | Filter chain + browser-facing headers |
| Best fit | Organization edge owns TLS/domain policy | App owns its public host/policy with trusted HTTPS awareness |

### 9.1. Example: Nginx owning HSTS

This is an **illustrative** snippet for an HTTPS vhost already configured with valid TLS:

```nginx
server {
    listen 443 ssl;
    server_name account.example.test;

    # Certificates and TLS policy configured outside this snippet.

    # Short staging policy to verify before long-term rollout.
    add_header Strict-Transport-Security "max-age=86400" always;

    location /app/ {
        proxy_pass http://account.internal:8080/;
        proxy_set_header Host account.example.test;

        # Drop client-sent RFC Forwarded.
        proxy_set_header Forwarded "";

        # Overwrite X-* from trusted public connection/vhost.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host account.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Prefix /app;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

**Must add for production:** Default vhost rejecting unknown hosts, certificate management, security groups/NetworkPolicies, HTTP→HTTPS redirects, logging, and multi-hop handling.

Items to review:

- `always` applies to certain error/redirect responses in Nginx; verify actual config and header inheritance when inner `location` blocks also use `add_header`.
- Never emit conflicting HSTS at both edge **and** backend. If the backend also emits HSTS, pick one owner and remove/normalize duplicates rather than relying on the browser picking one.
- Nginx faces the Internet directly only in this example; behind a CDN, `$remote_addr` becomes the CDN IP, requiring trusted real-IP config.
- Do not add `includeSubDomains`/`preload` in examples without auditing domains first.

### 9.2. If Spring owns HSTS

- Edge must emit verified proto/host/port metadata.
- Spring Boot config must match version/stack.
- The HSTS header writer must execute in the selected chain.
- External HTTPS responses must contain the header **once per policy**.
- Proxies must not strip or override the header unintentionally.
- Test login redirects, public pages, 403/404 errors, and routes served outside the main security chain.

### 9.3. HSTS on HTTP redirects?

On public HTTP listeners, prioritize redirecting safely to HTTPS and never rely on an HSTS header on the HTTP response itself. Browsers ignore HSTS received over untrusted HTTP responses.

When the HTTP→HTTPS redirect returns `Location: https://account.example.test/app`, only the HSTS header on the subsequent HTTPS response takes effect after the browser follows the redirect.

## 10. `Secure` cookies: a response decision separate from HSTS

### 10.1. Cookie attributes serve distinct roles

| Attribute | Effect | Does not guarantee |
|---|---|---|
| `Secure` | Browser sends cookie only over HTTPS (per browser rules) | Does not block CSRF/XSS; does not prove backend uses TLS |
| `HttpOnly` | JS cannot read cookie directly via `document.cookie` | Does not stop browser auto-sending cookies; does not stop CSRF |
| `SameSite=Lax` | Restricts many cross-site requests; permits select safe navigations | Does not replace CSRF tokens |
| `SameSite=Strict` | Stronger cross-site restriction | May break login/email/deep-link workflows |
| `SameSite=None` | Allows sending cookies in eligible cross-site contexts | Requires `Secure`; third-party cookie policies still apply |
| `Domain` | Can widen cookie scope to subdomains | Not an authorization boundary |
| `Path` | Limits URL paths where browsers send the cookie | Not an authorization/isolation security boundary |
| `Max-Age`/`Expires` | Cookie lifetime | Does not replace server-side session expiry |
| `Partitioned` | Supports partitioned cookie jars in compatible browsers | Does not validate CORS, CSRF, or tracking policies |

Cookies are not scoped by **port** like origins. Yet redirecting from HTTPS 8443 to 443 changes origin/API calls and can break CORS, OAuth callbacks, or session flows.

### 10.2. Typical session cookie

Example external `Set-Cookie`:

```http
Set-Cookie: JSESSIONID=<opaque-value>; Path=/app; Secure; HttpOnly; SameSite=Lax
```

This is an **auth/session cookie**, so `HttpOnly` is usually right. `Path=/app` fits only when browsers access the session app under public `/app`; if the backend or public login/callback URLs sit outside that prefix, cookies may be withheld where needed.

A WebFlux session cookie may be named `SESSION` instead of `JSESSIONID`. Actual names depend on web stack/session integration/config; **verify the cookie emitted by your app**, rather than hardcoding one name across all Spring services.

### 10.3. CSRF cookies and session cookies are not the same

Some SPAs use a **CSRF token cookie** readable by JavaScript to send back in a header like `X-CSRF-TOKEN`. That cookie may require `HttpOnly=false` **by design**; it is **not a session-secret cookie**.

Do not apply a blanket "all cookies must be HttpOnly" rule mechanically:

- Session/auth cookies → `HttpOnly=true` normally, `Secure=true` on public HTTPS.
- SPA CSRF cookies → per repository and frontend contract, JS-readable if needed; still enforce `Secure` and proper `SameSite`/Path.
- Analytics/custom cookies → separate policy; never assume every cookie shares the same domain/path.

A CSRF cookie can be exposed to JS if the app suffers XSS; thus CSP, input sanitization, and XSS defenses remain vital. `SameSite` is supplemental and does not replace tokens for unsafe browser-cookie requests.

## 11. Spring Boot Servlet: explicit session cookie config

For an MVC/Servlet app whose public traffic is HTTPS-only, configure explicitly:

```yaml
# Boot Servlet example using session cookies with HTTPS public URL.
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /app
```

Documented Spring Boot properties commonly include:

- `server.servlet.session.cookie.secure`
- `server.servlet.session.cookie.http-only`
- `server.servlet.session.cookie.same-site`
- `server.servlet.session.cookie.path`
- `server.servlet.session.cookie.domain` (set only when genuinely needed)

**Note:** This sets policy for **session cookies** managed by the session integration/container. It does not automatically configure every cookie issued by custom handlers or libraries.

### 11.1. Why declare `secure: true` explicitly?

If public entry mandates HTTPS while the backend speaks HTTP behind a trusted edge, some serializers derive session cookie flags from `request.isSecure()`. If requests are not properly restored, cookies may omit `Secure`.

Explicitly setting `secure: true` adds a safeguard; it **does not replace** a forwarding strategy because URLs/redirects/HSTS still need public HTTPS awareness.

**Never set `secure: false` in production** just to make browsers send cookies over local/staging HTTP. Use separate dev profiles while ensuring production policies are tested independently.

### 11.2. If the app uses Spring Session

With `Spring Session`, a `DefaultCookieSerializer` or session repository config may exist. Spring Session docs note that when `useSecureCookie` is unset explicitly, serializer behavior may depend on `HttpServletRequest.isSecure()`.

Example when **explicitly managing the serializer**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.CookieSerializer;

@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer =
        new DefaultCookieSerializer();
    serializer.setUseSecureCookie(true);
    serializer.setUseHttpOnlyCookie(true);
    serializer.setSameSite("Lax");
    serializer.setCookiePath("/app");
    return serializer;
}
```

This example targets **Servlet Spring Session**; when declaring a custom serializer bean, inspect interactions with Spring Boot session cookie properties to avoid conflicting configurations. If the app does not use Spring Session, do not add dependencies/beans merely to set `Secure`.

### 11.3. `Domain`: defaulting to host-only is usually safer

Omitting `Domain` tells browsers to scope the cookie strictly to the issuing hostname under host-only cookie semantics. This is safer than emitting `Domain=.example.test` across an entire domain ecosystem when subdomain sharing is unnecessary.

A cookie spanning multiple subdomains can be affected by weaker apps/subdomains. Never widen `Domain` to "fix" a reverse-proxy host bug without finding the root cause.

### 11.4. `__Host-` and `__Secure-` cookie prefixes

Modern browsers enforce special rules for these prefixes:

- `__Secure-`: requires the cookie to be set from a secure origin and carry `Secure`.
- `__Host-`: requires `Secure`, **no `Domain`**, **`Path=/`**, and a secure origin.

Consequently, if a public app runs under `/app` and you set `Path=/app`, you **cannot validly use `__Host-...` at the same time**. To use that prefix, evaluate using `Path=/` alongside additional route/session isolation policies.

Never rename cookies with prefixes just for appearances without verifying browser acceptance.

## 12. Spring Boot Reactive: configuring WebSession cookies

For WebFlux, Spring Boot provides a separate property group:

```yaml
# Boot WebFlux/Reactive example; public URL is HTTPS.
server:
  reactive:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /app
```

Property names differ from Servlet:

| Servlet | Reactive |
|---|---|
| `server.servlet.session.cookie.secure` | `server.reactive.session.cookie.secure` |
| `server.servlet.session.cookie.http-only` | `server.reactive.session.cookie.http-only` |
| `server.servlet.session.cookie.same-site` | `server.reactive.session.cookie.same-site` |
| `server.servlet.session.cookie.path` | `server.reactive.session.cookie.path` |
| `server.servlet.session.cookie.domain` | `server.reactive.session.cookie.domain` |

**Never paste Servlet properties into WebFlux assuming they take effect.** Inspect `Set-Cookie` emitted by the running app.

### 12.1. Spring Session WebFlux: `CookieWebSessionIdResolver`

When using Spring Session or customizing WebFlux cookies further, configure the corresponding `WebSessionIdResolver`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Bean
WebSessionIdResolver webSessionIdResolver() {
    CookieWebSessionIdResolver resolver =
        new CookieWebSessionIdResolver();
    resolver.setCookieName("SESSION");
    resolver.addCookieInitializer(builder -> builder
        .secure(true)
        .httpOnly(true)
        .sameSite("Lax")
        .path("/app"));
    return resolver;
}
```

**Applicability condition:** Add this bean only when the app **wants direct ownership of cookie policy** and understands how the stack/version's auto-configuration/session integration handles resolvers. Never leave two conflicting configurations hoping random bean order picks the right one.

### 12.2. Reactive session cookies differ from CSRF cookies

If an SPA uses `CookieServerCsrfTokenRepository`, the CSRF cookie may follow its own policy. Never assume `server.reactive.session.cookie.secure=true` sets `Secure`/`Path` on cookies issued by CSRF repositories or controllers.

Test separately:

- Authentication WebSession cookie.
- CSRF cookie if used.
- `X-CSRF-TOKEN` or custom header sent by frontend.
- Token repository request handler/lifecycle matching the active Spring Security version.

## 13. Public prefixes, redirects, and cookie Path

Example:

```text
Browser: https://account.example.test/app/profile
Proxy:   /app/profile -> backend /profile
```

Browsers send a cookie with `Path=/app` only on matching paths. Thus:

- `Set-Cookie: ...; Path=/app` is sent by the browser when calling `/app/profile`.
- `Set-Cookie: ...; Path=/internal` is **not** sent for `/app/profile`.
- `Path=/` has broader scope; if used, evaluate sibling apps sharing the hostname.
- Cookie `Path` is **not a security isolation mechanism** strong enough to isolate untrusted apps on the same domain.
- Logout must clear cookies using **matching name/path/domain**, otherwise browsers retain stale sessions.

### 13.1. `X-Forwarded-Prefix` does not configure all cookies automatically

Forwarded prefixes help URI/redirect builders observe the public path. Whether `Set-Cookie` carries the right `Path` still depends on the session manager/container, Spring Session serializer, configuration, and flow.

**In Boot 4.2:** `X-Forwarded-Prefix` is ignored by default unless `server.request.header.forwarded.use-prefix=true` is enabled with a supported strategy. Even when enabled, verify actual `Set-Cookie: Path=...`; never assume the prefix automatically updates cookie paths to `/app`.

### 13.2. OAuth2/OIDC callbacks and session cookies

In OAuth2 login, redirect URIs can be computed from `{baseUrl}`. If the backend sees internal HTTP, it can generate the wrong URI:

```text
http://app.internal:8080/login/oauth2/code/oidc
```

While the IdP requires:

```text
https://account.example.test/app/login/oauth2/code/oidc
```

Meanwhile, session/correlation cookies holding state between login initiation and callback must be returned by the browser under valid `Domain`, `Path`, `Secure`, and `SameSite`. Across cross-site IdP redirects, `SameSite=Strict` can break flows; `Lax` typically supports safe top-level navigations, yet always **test your project's exact login flow**.

Never loosen IdP redirect URI allowlists or drop state/nonce to work around proxy bugs. Fix public URLs and cookie policies at the root.

## 14. Coordinating HTTPS, CORS, and CSRF

### 14.1. HTTPS does not protect against CSRF

HSTS and `Secure` protect transport per their goals. Yet when browsers use session cookies, they can **automatically attach cookies** to requests initiated by other pages under matching conditions.

Therefore:

- `POST /api/web/orders` using session cookies → requires CSRF tokens per policy.
- `PATCH /api/web/profile` using JWT **in a cookie** → still requires CSRF evaluation.
- `POST /api/m2m/orders` accepting only Bearer headers, no cookie fallback → can live in a CSRF-off chain.
- Webhooks with HMAC signatures → narrow CSRF exemption with dedicated verifier/anti-replay.
- `permitAll` on a route does **not** exempt CSRF checks automatically.

**Never disable CSRF when browser POSTs return 403 after a proxy change.** Inspect session cookies, token repositories, request paths, headers, and chains first.

### 14.2. `SameSite=None; Secure` and CORS credentials

An SPA at `https://app.example.test` calling API `https://api.example.test` is **cross-origin** due to different hostnames, even if same-site. When implementing cross-origin cookies:

- CORS must allow the **specific frontend origin** and matching methods/headers.
- With credentials, responses must enable allow-credentials per policy and avoid uncontrolled wildcard origins.
- Frontend must send credentials via browser APIs explicitly.
- If cookies must be sent in **cross-site contexts**, `SameSite=None; Secure` is normally required by browsers; third-party cookie policies may still restrict it.
- **Same-site** and **same-origin** are distinct; never set `SameSite=None` unnecessarily just because two subdomains differ in origin.
- CORS does **not** replace CSRF because cross-site requests can still execute even when scripts cannot read responses.

### 14.3. `Origin` is not `X-Forwarded-Host`

`Origin: https://app.example.test` describes the browser request's source; `X-Forwarded-Host: api.example.test` describes the target host per proxy. Never allow CORS dynamically from the forwarding target host.

If a broken redirect turns `https://api.example.test:8443` into `https://api.example.test`, that is also a **port-based origin change** causing CORS failures. Fix HTTPS/port/URL generation rather than opening wildcard CORS.

### 14.4. HTTP firewall, CSP, and HTTPS

`StrictHttpFirewall` in Servlet blocks unusual paths/methods/encodings yet **does not verify** forwarded schemes. CSP restricts `connect-src`, `form-action`, and script loading by origin, yet **does not fix wrong HSTS, session cookies, or trust boundaries**.

Keep each layer in its role: TLS/HSTS, cookie policy, CSRF tokens, CORS allowlists, CSP/XSS defenses, request firewalls, and authentication/authorization.

## 15. Servlet testing: from `isSecure()` to `Set-Cookie` and HSTS

Separate three test groups:

1. **Spring interpretation:** After trusted forwarded processing, are `getScheme()`/`isSecure()` accurate?
2. **Spring Security/session response:** Are HSTS, `Secure` cookies, and security chains emitted as expected?
3. **Edge/network:** Can Internet clients spoof headers or bypass the proxy?

A MockMvc test injecting `X-Forwarded-Proto` answers only 1 and part of 2; it does **not** prove 3.

### 15.1. Test-only probe controller

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class HttpsProbeController {
    @GetMapping("/__test/ping")
    Map<String, Object> ping(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort());
    }
}
```

Keep probes strictly in test profiles or properly guarded; never expose sensitive infra diagnostics publicly in production.

### 15.2. Integrating Spring Boot + Spring Security with MockMvc

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties = {
    "server.forward-headers-strategy=framework"
})
@AutoConfigureMockMvc
class ServletHttpsHeaderIT {

    @Autowired MockMvc mvc;

    @Test
    void trustedForwardedHttpsGetsHsts() throws Exception {
        mvc.perform(get("/__test/ping")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "account.example.test"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.scheme").value("https"))
            .andExpect(jsonPath("$.secure").value(true))
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=")));
    }

    @Test
    void plainHttpFixtureDoesNotEstablishHsts() throws Exception {
        mvc.perform(get("/__test/ping"))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(
                "Strict-Transport-Security"));
    }
}
```

**Assumptions:** The test uses a Spring Boot version still supporting the old property, loads the probe controller, marks the endpoint `permitAll`, enables the HSTS header writer, and runs MockMvc with the app's filter chain/auto-config. For **Boot 4.2**, switch to `server.request.header.forwarded.strategy=framework`.

**Limitation:** The test injects trusted-looking headers into the request. It verifies *how Spring behaves*, **not** whether the edge strips forged input. Cookie tests require a route that actually creates a session cookie, as a stateless GET may emit no `Set-Cookie`.

### 15.3. Testing a response that actually creates a session

In a test with a real login flow/session, assert:

```java
// Illustrative check when a response actually issues a session cookie:
mvc.perform(get("/__test/session-start")
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "account.example.test"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Set-Cookie", containsString("Secure")))
    .andExpect(header().string(
        "Set-Cookie", containsString("HttpOnly")));
```

A `/__test/session-start` endpoint **actually creating a session** must exist in the fixture; this is not a standalone runnable snippet. When responses emit **multiple `Set-Cookie` headers**, never match a single string assuming every cookie is Secure: inspect each header by **cookie name** against its own policy. An SPA CSRF cookie differs from a session cookie.

### 15.4. Checking header writers across all chains

Add tests for:

- Public/`permitAll` routes.
- Authenticated routes.
- `302` to login.
- `403` CSRF rejections.
- `404` non-existent handlers, when responses pass through the chain.
- Separately handled static resource paths.

The goal is verifying **which responses** receive Spring Security headers, which come from the edge, and avoiding accidental header omission via `web.ignoring()`.

## 16. Reactive testing: `WebTestClient` and WebSession cookies

Reactive uses `ServerHttpRequest`/`ServerWebExchange`; testing with `WebTestClient` requires the real transformer and security chain.

### 16.1. Probe controller in WebFlux

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveHttpsProbe {
    @GetMapping("/__test/ping")
    Map<String, Object> ping(ServerWebExchange exchange) {
        var uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort());
    }
}
```

### 16.2. `WebTestClient` with trusted-looking forwarded scheme

```java
webTestClient.get()
    .uri("/__test/ping")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "account.example.test")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scheme").isEqualTo("https");
```

To test HSTS on the same request, use a separate response assertion:

```java
webTestClient.get()
    .uri("/__test/ping")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "account.example.test")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().exists("Strict-Transport-Security");
```

**Conditions:** The test app runs WebFlux `framework` forwarding/`ForwardedHeaderTransformer`, `SecurityWebFilterChain` includes HSTS, and `/__test/ping` is permitted. `WebTestClient.bindToController` does not assemble the full server pipeline; use a full-stack integration test to verify Boot auto-configuration.

### 16.3. Testing WebSession cookies

When a reactive handler/login session issues `Set-Cookie: SESSION=...`, verify:

- Auth cookie carries accurate `Secure` and `HttpOnly`.
- `SameSite` matches browser flow.
- `Path` aligns with the public URL.
- Browser sends the cookie back after redirects.
- CSRF cookie (if present) is evaluated separately.
- WebSession is invalidated on logout and the cookie cleared with matching name/path/domain.

Do not judge from internal response URL `http://reactive.internal:8080` when browsers actually hit `https://account.example.test`. Run a test **through the public proxy** to verify browser cookie acceptance and return.

## 17. Testing the public edge: final proof

The following actions apply strictly to staging/infrastructure owned and authorized for testing by your project.

### 17.1. Positive — valid HTTPS connection

```bash
curl -i 'https://account.example.test/app/login'
```

Verify:

- Valid TLS/hostname/certificate (do not default to `-k`).
- HSTS appears on HTTPS responses from the designated owning layer if policy is enabled.
- Session `Set-Cookie` is written when the endpoint/login flow creates a session and carries `Secure`/`HttpOnly`.
- Redirects use public HTTPS host, port, and path; no `app.internal:8080` leaked.
- HSTS policy does not apply `includeSubDomains`/`preload` erroneously.
- Any gateway caches do not strip or mis-cache sensitive headers.

A `GET /login` request might not create a session cookie; test a **real login flow** or session-creating test fixture in that case.

### 17.2. Negative — client spoofs `X-Forwarded-Proto`

```bash
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 8080' \
  'https://account.example.test/app/login'
```

Expectations per policy:

- Edge **rejects** requests with suspicious headers **or overwrites** with authoritative metadata.
- No redirects to `attacker.example` or `http://app.internal`.
- HSTS on public HTTPS does not vanish because the client sent a fake proto (when edge/Spring owns this policy).
- Session cookies still honor public HTTPS policy without dropping `Secure`.
- Forged XFF/Host never grants privileges.

### 17.3. Negative — spoofing HTTPS when public entry is HTTP

If an HTTP listener exists to redirect to HTTPS, a client can send:

```http
X-Forwarded-Proto: https
```

The HTTP listener **must not** let this header bypass HTTPS redirect/enforcement before the edge verifies TLS. Tests should prove the edge acts on the **actual connection**, not client-declared headers.

Never emit credentials or sensitive session cookies over HTTP merely because a header claims `https`.

### 17.4. Blocking direct-origin bypass

If an external client can hit `http://app.internal:8080` directly with `X-Forwarded-Proto=https`, the trust boundary fails even if the public Nginx config looks spotless.

Use network policies/security groups/service identities/mTLS to restrict backend connections, and test from an unauthorized source in a controlled environment.

### 17.5. HSTS cannot be fully verified with curl alone

`curl -I` only prints headers of a HEAD request; it does not prove the browser **cached HSTS** or auto-upgrades later requests. To verify browser policy:

1. Visit the HTTPS domain with a valid certificate.
2. Inspect response headers and the browser's HSTS policy store.
3. In a clean test profile, try visiting the hostname over HTTP after receiving the policy; observe the browser upgrading as expected.
4. Avoid resetting HSTS/preload state on real production domains solely for testing.
5. For preload, verify domain eligibility and separate governance processes.

Also verify edge responses on redirects/errors when protecting all browser-facing flows.

## 18. Regression test matrix

| Scenario | Layer to inspect | Expected outcome |
|---|---|---|
| Browser HTTPS → HTTP proxy → Servlet | Edge + Spring | `isSecure() == true` after trusted forwarding if needed by framework |
| Browser HTTPS → HTTP proxy → WebFlux | Edge + WebFlux | URI scheme is public HTTPS |
| Spring Security emits HSTS on HTTPS | Security chain/edge | `Strict-Transport-Security` per policy |
| Spring receives plain HTTP without forwarding | Framework test | Does not blindly emit HSTS from fake scheme |
| Edge owns HSTS | Proxy test | Consistent header across covered HTTPS responses |
| Public HTTP redirects to HTTPS | Edge | Not defeated by client-spoofed `X-Forwarded-Proto` |
| Auth cookie created on public HTTPS | Session/login | `Secure`/`HttpOnly` per policy |
| WebFlux WebSession cookie | Reactive session | Accurate cookie flags; no accidental Servlet props |
| Spring Session custom serializer | Servlet session | No conflicting cookie configs in two places |
| SPA CSRF cookie | CSRF repository | Distinguish HttpOnly of token cookie vs. auth cookie |
| `SameSite=None` | Browser | Carries `Secure` and matches allowed browser flow |
| Public prefix `/app` | Proxy + app | Cookie Path/redirects neither drop nor duplicate prefix |
| OAuth2 callback via proxy | IdP + browser | Accurate URI, state/session cookies |
| Session logout | Browser | Cookie cleared with matching name/path/domain |
| CORS preflight | Edge + CORS | Accurate origin/method/header/credentials |
| Browser POST missing CSRF | Security integration | Rejected, no side effects |
| Browser POST valid CSRF | Security integration | Passes CSRF, proceeds to authz/business logic |
| Bearer-only API with cookie-only | Security integration | No cookie fallback |
| Client spoofs proto/host | Edge negative test | Stripped/overwritten/rejected |
| Direct backend from Internet | Network negative test | Blocked |
| HSTS includeSubDomains | Browser/domain inventory | Does not break subdomains lacking HTTPS |
| HSTS preload | Domain governance | Not enabled before formal approval |
| HTTPS port 8443 | Redirects/browser | Port preserved when generating Location |
| Boot 4.1 → 4.2 upgrade | Config + e2e | Accurate properties/prefix behavior and HSTS/cookies |

**Never use status 200, 302, or 403 as sole proof.** Inspect `Location`, `Strict-Transport-Security`, `Set-Cookie`, selected chain, request secure-state, and side effects.

## 19. Symptom-based diagnosis

### 19.1. Public HTTPS yet response lacks HSTS

**Likely causes:**

- Backend sees HTTP, forwarding strategy isn't running, or `X-Forwarded-Proto` was overwritten to HTTP by the last hop.
- HSTS writer disabled or selected chain omits security headers.
- Route bypassed Spring Security.
- Edge owns HSTS yet lacks config for this vhost/response.
- Header stripped or overridden by a proxy/gateway.

**How to verify:** Compare public HTTPS response, servlet `isSecure()` or WebFlux URI scheme, `framework/native` config, and HSTS owner. Never "fix" by emitting headers everywhere without policy.

### 19.2. HSTS present yet cookie lacks `Secure`

HSTS and cookies are handled by **two separate mechanisms**. Session serializers/containers may rely on secure-state or explicit configs. Check:

- `server.servlet.session.cookie.secure` vs. `server.reactive.session.cookie.secure` per stack.
- Spring Session `DefaultCookieSerializer`/`WebSessionIdResolver` if used.
- Any custom controller/federation library issuing cookies?
- Is the cookie truly an auth cookie, or a CSRF/analytics cookie?

Never conclude "HSTS is on so session cookies must be Secure".

### 19.3. `Secure` cookie exists yet browser does not send it back

Check `Path`, `Domain`, `SameSite`, public host/port/redirects, cross-site credentials, browser third-party cookie rules, or another cookie overwriting the same name. Inspect **Storage/Cookies** in browser developer tools and subsequent requests.

If frontend dev runs on `http://localhost`, `Secure` has browser- and host-specific exceptions; never treat local behavior as production proof.

### 19.4. Login redirects to HTTP or loops HTTPS↔HTTP

Edge terminates TLS while Spring sees internal HTTP, or app and edge redirect under conflicting conditions. Check authoritative `X-Forwarded-Proto`, request secure-state, Spring Security HTTPS config, and edge redirect rules.

Never disable HTTPS enforcement just to break a loop, and never populate XFP from raw client headers.

### 19.5. HSTS breaks a legacy subdomain

`includeSubDomains` may have been enabled on the parent hostname/domain too early. Check which host emitted the policy, its `max-age`, and HTTPS readiness on the subdomain. Plan TLS restoration for that subdomain and manage HSTS/preload carefully; removing the header does not immediately clear browser caches.

### 19.6. OAuth callback mismatches or session lost between login and callback

Check external scheme/host/port/prefix, IdP-registered callback, cookie `Path`/`SameSite`/`Secure`, `state`/`nonce`, and login redirects. Never widen IdP redirect allowlists or drop state to mask proxy bugs.

### 19.7. 403 CSRF after enabling Secure cookies or changing prefix

Browsers may withhold cookies if the actual public URL isn't HTTPS, Path mismatches, or cross-site rules block it. CSRF tokens may mismatch the session or header name. Inspect requests/cookies/tokens and the selected chain; never disable CSRF.

### 19.8. HSTS header appears twice with different values

Both edge and Spring Security may emit HSTS, or multiple proxy layers write headers. Pick **one owner**, eliminate conflicts, and test the final response. Never expect browsers to resolve conflicting policies safely.

### 19.9. Boot 4.2 loses public prefix after upgrade

From Boot 4.2, `X-Forwarded-Prefix` is ignored by default unless `server.request.header.forwarded.use-prefix=true` is enabled. Verify the new strategy/naming config and server prefix support, plus real URIs/redirects/paths/cookies. Never patch around it by concatenating `/app` ad hoc in controllers.

## 20. Practical case study

A training platform uses:

```text
Browser → https://academy.example.test:9443/portal/
        → CDN HTTPS
        → Nginx ingress HTTP
        → Spring Boot WebFlux :8080
```

CDN terminates TLS, ingress sends:

```http
X-Forwarded-Proto: http
X-Forwarded-Host: academy.example.test
X-Forwarded-Port: 9443
X-Forwarded-Prefix: /portal
```

Ingress writes `proto=http` because the **ingress → backend hop** uses HTTP. Spring Security WebFlux owns HSTS, and session cookies follow default policy depending on request scheme. After upgrading Boot 4.1 → 4.2, the team kept the old property and omitted `use-prefix`.

Symptoms:

- Browsers visit HTTPS yet receive no HSTS.
- Issued session cookies omit `Secure`; some browser/session flows fail intermittently.
- OAuth2 redirect URIs lack port/prefix.
- SPA POSTs receive 403, and a developer wants to disable CSRF.
- A request sending `X-Forwarded-Proto: https` via a backend bypass makes controllers see HTTPS.

### 20.1. Questions

1. What is wrong with public HTTPS detection?
2. Should the edge or Spring own HSTS in this system?
3. Can `Secure` on cookies be set independently of request scheme?
4. How must Boot 4.2 configure forwarded properties and prefixes?
5. Should `SameSite=None` be applied to all cookies or CSRF disabled to fix the 403?
6. Which test suite proves the fixes are complete?

### 20.2. Reference analysis

1. Ingress **overwrote CDN public HTTPS with internal HTTP**. It should preserve the CDN external scheme **only when the CDN/LB connection is trusted**; sources outside the trusted chain must be rejected or re-canonicalized at the edge.
2. Either can be valid: edge for centralized HSTS control, or Spring once trusted forwarded HTTPS is established. **Never emit two conflicting policies.** Verify on public responses.
3. Yes. In WebFlux, `server.reactive.session.cookie.secure=true` explicitly marks WebSession cookies `Secure`, while HSTS and redirects still require accurate HTTPS detection. For Spring Session/custom resolvers, inspect wherever cookies are actually written.
4. Use new property `server.request.header.forwarded.strategy=framework` and, with a valid prefix, `server.request.header.forwarded.use-prefix=true`; delete the old property, verify server support, and test URIs/Paths/callbacks.
5. No. `SameSite=None` is only when cookies need cross-site contexts and requires `Secure` plus matching CORS/credentials policy. CSRF stays mandatory for browser-session unsafe methods. Investigate cookies/CSRF tokens/selected chain rather than lowering defenses.
6. Test TLS certificates and HTTP→HTTPS edge redirects; public HSTS, session `Set-Cookie` Secure/HttpOnly/Path/SameSite; OAuth callbacks; non-conflicting HSTS; WebFlux transformer; missing/valid CSRF; CORS preflight; direct-origin bypass and forwarded-proto spoofing.

**Case takeaway:** A single wrong `proto` metadata value can cause **many different symptoms**, yet a safe fix must address the proxy trust boundary, pick the right forwarding strategy, and configure cookies/HSTS properly—never disabling browser protections.

## 21. Pre-deployment checklist

- [ ] **Public HTTPS URL** and **backend HTTP/TLS URL** are documented separately, showing TLS termination.
- [ ] Valid TLS hostname/certificate/chain exists at the public edge.
- [ ] Only trusted edge/CDN/LB may assert public scheme/host/port.
- [ ] Edge strips/overwrites Internet client-sent `Forwarded` and `X-Forwarded-*`.
- [ ] Backend is not directly public or is protected by equivalent service identity/mTLS/network policies.
- [ ] Never trust `X-Forwarded-Proto=https` merely because a client sent the header.
- [ ] Multi-hop setups do not overwrite public HTTPS to HTTP at the last hop.
- [ ] Spring Boot forwarding strategy matches version; Servlet and WebFlux use stack-appropriate components.
- [ ] On Boot 4.2, old/new properties are never duplicated and `use-prefix` is enabled when required.
- [ ] Servlet `isSecure()`/WebFlux URI scheme matches public HTTPS **after trusted forwarding**.
- [ ] HSTS has **one clear owner**, either edge or Spring Security; public responses never conflict.
- [ ] HSTS is considered effective only when browsers receive it over valid HTTPS.
- [ ] `max-age` is rolled out gradually without enabling long durations before testing.
- [ ] `includeSubDomains` is enabled only after auditing all related subdomains.
- [ ] `preload` is enabled only after domain governance and browser preload criteria are satisfied.
- [ ] HSTS is tested across login redirects, public pages, error responses, and alternate chains if applicable.
- [ ] Servlet session cookies use `server.servlet.session.cookie.*` per policy.
- [ ] WebFlux session cookies use `server.reactive.session.cookie.*` or an appropriate resolver.
- [ ] When using Spring Session, serializer configs do not conflict with Boot settings.
- [ ] Session/auth cookies carry `Secure` and `HttpOnly` over public HTTPS.
- [ ] `SameSite` fits login/federation/cross-site flows; `None` carries `Secure` and is browser-tested.
- [ ] `Domain` is not widened to subdomains needlessly; `Path` aligns with public prefixes and logout.
- [ ] `__Host-` cookie prefix, if used, satisfies `Path=/`, no `Domain`, and `Secure`.
- [ ] SPA CSRF cookies are evaluated separately without confusing them with session-secret cookies.
- [ ] Login/redirect/OAuth2 callbacks carry accurate public scheme/host/port/prefix.
- [ ] Session cookies are confirmed sent back by browsers after redirects and login.
- [ ] Cookie-using browser POSTs retain CSRF tokens; CSRF is never disabled due to cookie/proxy bugs.
- [ ] Bearer-only chains have no cookie fallback and have regression tests.
- [ ] CORS allowlists rely on caller `Origin`, never forwarded hosts.
- [ ] CSP, HTTP firewall, HSTS, cookies, and CSRF are tested in their distinct roles.
- [ ] MockMvc/WebTestClient tested request semantics alongside HSTS header writers on the real stack.
- [ ] Integration tests **create real sessions** and inspect each `Set-Cookie`, not just status 200.
- [ ] Edge negative tests cover proto/host spoofing and network direct-origin bypass.
- [ ] Never assume browsers cached HSTS from `curl -I` alone.
- [ ] Staging tests cover non-default public ports and prefixes if used by the system.
- [ ] Logs omit raw session IDs, tokens, cookies, CSRF tokens, and OAuth secrets.
- [ ] Regression matrix re-runs whenever CDN/ingress, Boot/server versions, host/port/prefix, or TLS topology change.

## 22. Official references

Cross-check documentation against the **running Spring Boot/Spring Security version**, especially when upgrading Servlet/Reactive stacks:

1. [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): explains HSTS and HTTPS conditions.
2. [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring `httpStrictTransportSecurity`.
3. [Spring Security — WebFlux Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring `ServerHttpSecurity.headers().hsts(...)`.
4. [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/how-to/webserver.html): configuring trusted forwarded headers and proxies.
5. [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `server.servlet.session.cookie.*`, `server.reactive.session.cookie.*`.
6. [Spring Session — Common Configurations](https://docs.spring.io/spring-session/reference/configuration/common.html): Servlet `DefaultCookieSerializer` and Reactive `CookieWebSessionIdResolver`.
7. [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html): principles for resetting forwarded headers at trust boundaries.
8. [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS browser semantics.
9. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and cookie prefixes.
10. [HSTS Preload](https://hstspreload.org/): current preload criteria and submission process.

**Remember:** Behind a TLS-terminating proxy, **HTTP on the internal hop does not mean the browser used HTTP**. For Spring Security to emit HSTS properly, it must **detect public HTTPS from a trusted proxy**, or let the TLS edge own the header. To keep session cookies secure, **verify `Secure`/`HttpOnly`/`SameSite`/`Path` in the `Set-Cookie` received by browsers**—and consider setting `Secure` explicitly for Servlet or WebFlux session cookies. Never trust client-declared `X-Forwarded-Proto`, never drop CSRF for broken cookies/redirects, and always test **proxy + Spring Security + browser** as one end-to-end chain.
