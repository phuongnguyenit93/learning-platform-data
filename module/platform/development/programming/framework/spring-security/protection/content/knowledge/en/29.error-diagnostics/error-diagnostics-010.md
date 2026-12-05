# HSTS Missing Due to HTTPS Misdetection Behind a Proxy

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Symptom: Public URL Is HTTPS, Yet Strict-Transport-Security Disappears

A Spring Boot application is deployed behind a load balancer:

~~~text
Browser --HTTPS--> Load balancer / reverse proxy --HTTP--> Spring Boot
~~~

A user visits:

~~~http
GET https://app.example.com/account
~~~

On the public response, other protective headers are present:

~~~http
HTTP/1.1 200 OK
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
~~~

Yet **this is missing**:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Meanwhile, when running the app directly over HTTPS, HSTS appears. Many people immediately blame Spring Security for disabling headers or a firewall bug, when the cause may be: **Spring Security believes the request is plain HTTP**, because it sees the proxy-to-app connection rather than the HTTPS scheme the browser used.

This is a critical diagnostic mistake because "quick fixes" such as:

- Disabling HSTS checks just so the scanner turns green;
- Removing `Secure` from cookies;
- Letting clients freely send `X-Forwarded-Proto: https`;
- Enabling HSTS preload or `includeSubDomains` system-wide without auditing;

can all introduce severe security or operational issues.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how HSTS works and why browsers only trust the header over valid HTTPS connections.
2. Distinguish the **browser → proxy** scheme from the **proxy → application** scheme.
3. Understand the conditions under which Spring Security Servlet and WebFlux write HSTS, and how secure requests are detected.
4. Diagnose `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, trusted proxies, and Spring Boot configuration.
5. Distinguish **Spring-owned** vs. **edge-owned** HSTS; prevent overwrites, duplicates, or cache stripping of the header.
6. Test using DevTools, curl, MockMvc, WebTestClient, and real HTTPS environments, including anti-spoofing negative tests.

## 2. What Is HSTS? The Browser Remembers the Host's HTTPS Policy

*HTTP Strict Transport Security* (HSTS) lets an HTTPS website instruct the browser that for a specified duration, requests to that host must use HTTPS.

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

| Component | Meaning | What to Check |
|---|---|---|
| `Strict-Transport-Security` | Header establishing the HSTS policy | Is it present in the **public HTTPS response** where appropriate? |
| `max-age=31536000` | Retention duration in seconds (e.g., one year) | Does the duration match the rollout plan? |
| `includeSubDomains` | Extends policy to subdomains | Do all subdomains fully support HTTPS? |
| `preload` | Signal of intent for preload list inclusion | Does not automatically guarantee preload status |

While HSTS is active, supporting browsers automatically upgrade HTTP URLs for that host to HTTPS before sending the request. Thus a user may type `http://app.example.com` while DevTools shows an actual HTTPS connection.

**Important:** HSTS does not provide TLS, fix certificates, replace HTTPS redirects, authenticate users, or replace CSP, CSRF, CORS, other security headers, or session protection. It reduces HTTP downgrade exposure after the browser learns/accepts the policy.

### Browsers Process HSTS Over HTTPS, Not Over HTTP

~~~http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
~~~

if transmitted over **insecure HTTP**, browsers must ignore it when establishing HSTS policy. An HTTP origin emitting an STS header does not mean the browser is protected.

Therefore, you cannot conclude "Spring HSTS is broken" solely from:

~~~bash
curl -i http://localhost:8080/
~~~

The decisive check is the **public HTTPS response**, where the browser establishes TLS with the served hostname.

## 3. HSTS Does Not Solve the "Very First HTTP Visit" Automatically

HSTS is normally a browser policy learned after receiving the header over valid HTTPS. If a user has never visited the HTTPS host and the host is not on the preload list, an initial plain HTTP connection can still occur before the browser learns the policy.

### HTTP Redirects and HSTS Serve Different Roles

~~~mermaid
sequenceDiagram
    participant B as Browser unaware of HSTS
    participant P as Reverse proxy
    participant S as Spring Boot
    B->>P: GET http://app.example.com/
    P-->>B: 301/308 to https://app.example.com/
    B->>P: GET https://app.example.com/
    P->>S: Upstream HTTP GET /
    S-->>P: 200 + application headers
    P-->>B: HTTPS 200 + Strict-Transport-Security
    Note over B: Browser stores HSTS over valid HTTPS
~~~

HTTP redirects steer clients to HTTPS, while HSTS makes the browser **remember** to prefer HTTPS automatically on future visits. Never emit HSTS headers over HTTP as a substitute for redirects, nor force an internal HTTP backend to pretend to speak TLS.

## 4. Why Does TLS Termination Cause Spring to See the Wrong Scheme?

Common architecture:

~~~mermaid
flowchart LR
    A["Browser https://app.example.com"] -->|TLS HTTPS| B[Edge / load balancer]
    B -->|Internal HTTP| C[Spring Boot :8080]
    C --> D[Spring Security HSTS writer]
~~~

The browser sees HTTPS; the proxy terminates TLS and forwards plain HTTP to the backend. If Spring looks only at the internal connection:

~~~java
request.isSecure()       // false
request.getScheme()      // "http"
request.getServerPort()  // may be upstream port, e.g. 8080
~~~

In Servlet, Spring Security's HSTS writer by default applies HSTS only when the request is recognized as **secure**. Thus a browser HTTPS request can arrive **without** HSTS even though `HeaderWriterFilter` ran.

### A Key Clue: Other Headers Still Appear

If `X-Content-Type-Options` and `X-Frame-Options` appear while HSTS disappears, that strongly suggests checking **secure-request detection**, rather than assuming the entire header writer failed to run.

Still check a few other possibilities: HSTS disabled on that chain, response served by proxy/CDN outside Spring, or header stripped at the edge. Never conclude solely from the presence of two other headers.

## 5. Three Perspectives on a Proxied Request

| Position | Scheme Usually Seen at That Layer | Who Is Responsible? |
|---|---|---|
| Browser → public host | HTTPS | Browser validates TLS certificate; processes HSTS on public response |
| Proxy ingress | HTTPS on downstream connection | Edge terminates TLS, emits trustworthy forwarding metadata |
| Proxy → Spring Boot | Possibly HTTP | Application must learn public scheme **via trusted proxy**, never arbitrary client input |

The response travels from Spring to the browser through the proxy, yet **HSTS still governs the public host**. If Spring issues HSTS, the app must know the public request used HTTPS. If the edge issues HSTS, it must appear on the final HTTPS response regardless of how the backend sees upstream traffic.

### Do Not Confuse Backend TLS with Browser TLS

Two valid architectures exist:

~~~text
A. TLS termination:
Browser --HTTPS--> Proxy --HTTP private network--> Spring

B. TLS re-encryption:
Browser --HTTPS--> Proxy --HTTPS--> Spring
~~~

Architecture B makes the backend see a secure connection, yet still requires managing certificates, scheme/Host, client trust, and proper forwarding. **Do not switch from A to B merely to get the HSTS header** when proper proxy/app configuration fits your threat model.

## 6. Default HSTS in Spring Security Servlet

In the Servlet stack:

- `FilterChainProxy` selects the matching `SecurityFilterChain`.
- `HeaderWriterFilter` runs configured header writers.
- `HstsHeaderWriter` handles `Strict-Transport-Security`.
- The HSTS writer conditionally emits the header only on requests deemed secure under default policy.

In many modern Spring Security setups, HSTS is enabled by default for HTTPS requests. If `HttpSecurity.headers(...)` or the HSTS writer was disabled, HSTS will be missing even when `request.isSecure() == true`.

### Reading the Diagnostic Sequence

~~~text
Public HTTPS GET → HTTP upstream Spring
  → Matching SecurityFilterChain?
  → HeaderWriterFilter enabled?
  → HstsHeaderWriter enabled?
  → Request considered secure by servlet API?
  → STS present at Spring origin?
  → Does proxy/CDN preserve STS to browser?
~~~

**Do not use MockMvc-only tests** to conclude all steps above work behind a production proxy; MockMvc does not simulate external TLS termination.

## 7. Forwarded and X-Forwarded-Proto: Metadata About the Original Request

Proxies commonly attach metadata telling the backend the public request's scheme:

~~~http
GET /account HTTP/1.1
Host: app-internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.com
X-Forwarded-Port: 443
~~~

Or the RFC 7239 standard header:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=app.example.com
~~~

`X-Forwarded-Proto: https` is **just a string header** until the application layer trusts and processes it. The mere presence of the header does not automatically flip `request.isSecure()` to true.

### Commonly Confused Headers

| Header | Intended Metadata | Impact If Mishandled |
|---|---|---|
| `Forwarded: proto=...` | Client-facing scheme / proxy chain | Secure detection, redirect URLs |
| `X-Forwarded-Proto` | Request scheme before proxy | HSTS writer, absolute redirects, cookies |
| `X-Forwarded-Host` | Public host | URL generation, links, and origin checks |
| `X-Forwarded-Port` | Public port | Wrong redirect port, Origin/host mismatch |
| `X-Forwarded-For` | Client IP through proxies | Wrong IP-based controls/logs if trust chain breaks |
| `X-Forwarded-Prefix` | Path prefix added by proxy | Route/URL generation and path scoping per stack |

Not every deployment supports or trusts all headers above; establish an explicit proxy contract rather than blindly "enabling everything".

## 8. Trust Boundary: Never Trust Client-Supplied Forwarded Headers

A client can send directly:

~~~http
GET /account HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example.net
~~~

If the backend **accepts direct Internet traffic** and honors these headers without a trusted proxy, an attacker can mislead the app about scheme and host. Impact goes far beyond HSTS: malicious redirects, wrong-host password reset links, wrong cookie attributes, broken Origin checks, or bypassed IP checks.

### Safe Deployment Rules

1. **Accept application traffic only from trusted reverse proxies**, never leaving backend ports directly exposed to the Internet when relying on forwarded metadata.
2. The proxy must **strip/overwrite** client-supplied `Forwarded`/`X-Forwarded-*` headers and set values measured by the proxy itself.
3. Define multi-proxy chains explicitly: who forms the trust boundary, who writes/appends headers, and which component reads them.
4. Never treat `ForwardedHeaderFilter` as a **proxy authentication mechanism**: it interprets headers without verifying they came from a trusted source.
5. Add negative tests for spoofed headers and plain HTTP connections so clients cannot self-assert secure behavior.

**Never fix HSTS by exposing an endpoint where any client can send `X-Forwarded-Proto: https` and have the framework trust it.** Design the network path and trust model first.

## 9. Choosing HSTS Ownership: Spring or the HTTPS Edge?

| Approach | How It Works | When It Fits | What to Watch |
|---|---|---|---|
| Spring-owned HSTS | App uses accurate secure detection; Spring Security writer emits STS | Single app/host with centralized security config | Proper forwarded headers, chain matching, proxy does not strip |
| Edge-owned HSTS | Reverse proxy/CDN adds STS on HTTPS responses | Multiple services behind shared TLS termination; edge owns public hostname | Consistent policy across success/error/cache/redirect HTTPS responses |
| Coordinated split | Edge guarantees STS; app may emit compatible headers on certain routes | Reviewed multi-layer architectures | No conflicting values or unexpected overrides |

**Not every service must emit HSTS itself** when an HTTPS edge already owns the public hostname. What matters is that the browser reliably receives a valid HSTS policy on HTTPS responses.

If both app and edge emit HSTS, keep values consistent: differing `max-age`/`includeSubDomains`/`preload` across responses can cause browsers to unexpectedly overwrite the policy.

## 10. Spring Boot: server.forward-headers-strategy Is a Common Key

Spring Boot supports forwarded-header processing per environment and stack:

~~~properties
# Example when the app sits behind a trusted proxy.
server.forward-headers-strategy=framework
~~~

In Servlet, `framework` mode registers Spring Framework's `ForwardedHeaderFilter`-style handling; in Reactive/WebFlux, it uses the corresponding `ForwardedHeaderTransformer`. The intended effect is that request wrappers/URIs seen by Spring reflect the public scheme/host/port accurately.

### Common Options

| Value | High-Level Meaning | Caveats |
|---|---|---|
| `none` | Boot does not auto-enable forwarded-header handling | App may keep seeing upstream HTTP |
| `framework` | Uses Spring Framework forwarded-header processing | Trust boundary must be enforced at proxy/network |
| `native` | Uses servlet container or HTTP server native support if available | Exact config and support depend on container/version |

**Do not arbitrarily enable multiple forwarded-header processors at once.** For instance, Tomcat's native `RemoteIpValve` plus a manually registered `ForwardedHeaderFilter` can make scheme/host resolution unpredictable. Pick one mechanism and test the output.

### Environment Variables vs. Properties

With Spring Boot, the property can be supplied in environment-specific config:

~~~properties
server.forward-headers-strategy=framework
~~~

or via Boot's mapped environment variable:

~~~text
SERVER_FORWARD_HEADERS_STRATEGY=framework
~~~

**Never enable this setting on a backend service reachable directly by Internet clients** who control forwarded headers. Enable it only behind a trusted proxy that sanitizes headers.

### If HSTS Is Still Missing After Changing the Property

Check:

1. Which profile is actually active? Does another property override it?
2. Does the request actually carry `X-Forwarded-Proto: https` or `Forwarded: proto=https` set by the proxy?
3. Is the application receiving direct Internet traffic?
4. Does a custom `Filter`/`WebFilter` or container valve rewrite forwarded headers again?
5. Was the response produced by Spring origin or returned by a CDN?
6. Did the request match a security chain with the HSTS writer enabled?

`server.forward-headers-strategy` **does not re-enable a disabled HSTS writer**, nor stop a CDN from stripping Spring's header.

## 11. Servlet: How ForwardedHeaderFilter Affects Requests

`ForwardedHeaderFilter` belongs to Spring Framework on the Servlet stack. When ordered properly behind a trusted proxy, it wraps requests so downstream components observe public URL attributes.

Illustrative before/after at the application layer:

~~~text
Before forwarded-header handling:
  request.getScheme()      = "http"
  request.isSecure()       = false
  request.getServerName()  = "service-internal"
  request.getServerPort()  = 8080

Proxy sends:
  X-Forwarded-Proto: https
  X-Forwarded-Host: app.example.com
  X-Forwarded-Port: 443

After valid handling:
  request.getScheme()      = "https"
  request.isSecure()       = true
  request.getServerName()  = "app.example.com"
  request.getServerPort()  = 443
~~~

This illustrates **expected behavior**, not captured output from a specific deployment. Verify against your active environment and servlet container.

### Why Filter Order Matters

If a request wrapper applies forwarded headers **after Spring Security evaluates the secure condition**, the HSTS writer still sees HTTP. Spring Boot's `framework` mode normally registers it in the right position, though custom filter registrations can break ordering.

Do not register an extra filter manually when Boot already auto-configures it unless you have a specific reason and test filter order. In Servlet, registration order across container filters, `DelegatingFilterProxy`, `FilterChainProxy`, and custom filters is part of your security architecture.

### ForwardedHeaderFilter Is Not a Firewall

It **does not authenticate the sender of forwarded metadata**. Ensuring headers come only from trusted proxies belongs to network design and proxy setup. If traffic bypasses the proxy, the filter will happily read client-spoofed metadata; prevent proxy bypass before enabling it.

## 12. Servlet: Configuring SecurityFilterChain to Keep the HSTS Writer

Illustrative Spring Security Servlet configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpProtectionConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/login", "/assets/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());

        // Keep default header writers, including HSTS on secure requests
        // per your Spring Security version's default policy.
        http.headers(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This **illustrates a single chain**. With multiple security chains, verify which chain actually matches the path. If the app uses custom header configuration, do not treat `Customizer.withDefaults()` as a safe blanket override to restore every policy.

### Controlled HSTS Configuration

In Spring Security Servlet versions supporting the lambda DSL:

~~~java
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        // Short-lived for testing phase, not a final recommendation.
        .maxAgeInSeconds(86400)
        .includeSubDomains(false)
    )
);
~~~

This uses `max-age=86400` (one day) to illustrate deliberate policy tuning; production must pick a duration aligned with rollout plans and host DNS/TLS. Never add `preload(true)` or `includeSubDomains(true)` just to satisfy a scanner's "completeness" check.

**Two independent requirements:** the header writer must be enabled **and** the request must be detected as secure. Increasing `maxAgeInSeconds` will never emit HSTS while `request.isSecure()` stays false.

### Never Disable All HTTP Headers

~~~java
// Anti-pattern: drops multiple protection layers at once.
http.headers(headers -> headers.disable());
~~~

That configuration strips `X-Content-Type-Options`, framing headers, and HSTS from Spring Security—not just HSTS. When **only HSTS** is missing behind an HTTPS proxy, inspect secure detection and the HSTS writer specifically first.

## 13. Servlet: Multiple SecurityFilterChains Can Leave Path-Based Header Gaps

Example:

~~~text
@Order(1)  API chain: /api/**
@Order(2)  Web chain: /account/** and /login
             (no fallback for /assets/**)
~~~

If `/account` has HSTS while `/assets/app.js` does not, the cause is not necessarily proxy scheme: the asset may **match no chain**, be excluded by `web.ignoring()`, or be served by a CDN outside Spring.

### Safe Fallback Chain

~~~java
import org.springframework.core.annotation.Order;

@Bean
@Order(3)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/assets/**", "/favicon.ico").permitAll()
        .anyRequest().authenticated()
    );
    // Do not disable default security headers.
    return http.build();
}
~~~

**This snippet supplements a multi-chain config**; preserve bean ordering, authentication, CSRF, and per-route filters. Never make the entire fallback `permitAll()` just to make HSTS appear.

If a request is excluded by `web.ignoring().requestMatchers("/assets/**")`, even a fallback chain **cannot apply the HSTS writer** to the ignored path. Use `permitAll()` so public assets still traverse the security chain when that is the intended design.

### What Does HSTS Mean on Static Resources?

HSTS is a **host-level** policy learned by browsers from HTTPS responses, not strictly from HTML. An HTTPS static asset response can carry HSTS; evaluate missing headers on specific static files based on host HSTS coverage and your chosen HSTS issuer. Do not demand that HTML's CSP/Cache-Control match JS files merely because they share a host.

## 14. Nginx Example: Forwarding Scheme Properly for Spring-Owned HSTS

Suppose Nginx terminates public HTTPS and proxies to internal HTTP Spring. **Example for team-managed infrastructure**:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    # TLS certificate/key and TLS policy managed per real deployment.

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;

        # Proxy sets authoritative public metadata rather than trusting client input.
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;

        # Example stripping client-sent Forwarded headers upstream;
        # multi-hop proxy chains need an explicit design.
        proxy_set_header Forwarded "";
    }
}
~~~

When Nginx receives HTTPS on port 443, `$scheme` is normally `https` and `$server_port` is 443. Spring Boot with `server.forward-headers-strategy=framework` can then interpret the public scheme accurately once the trust boundary holds.

### Why Must Client-Sent Headers Be Sanitized?

A reverse proxy must never forward untrusted client `Forwarded` and `X-Forwarded-*` headers untouched. Across multiple hops (CDN → ingress → Nginx → Spring), rewrite/append rules must be consistent; the Nginx snippet above **models only a single TLS-terminating proxy**.

**Do not copy this Nginx config to production without proper TLS settings, access controls, and multi-hop proxy awareness.** If Nginx sits behind an upstream CDN/TLS terminator, Nginx's own `$scheme` may be `http` rather than public `https`; identify which hop terminates public TLS and is trusted.

## 15. Nginx Example: Letting the HTTPS Edge Emit HSTS Directly

Another approach makes Nginx the HSTS owner at the public TLS terminator:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    # Illustrative short-term policy; choose production duration separately.
    add_header Strict-Transport-Security "max-age=86400" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

In Nginx, `always` applies the header across more HTTP status codes instead of only a few default success statuses. However, `add_header` inheritance between `server` and `location` blocks can cause a `location`-level `add_header` to drop inherited headers. Always test **200/302/401/403/404/500** on public HTTPS rather than assuming from a single directive.

### Should Spring Also Keep HSTS Enabled?

They can coexist, though you should **designate one primary policy owner**. If Spring and the edge emit different STS values, browsers may adopt whichever response arrives last, complicating rollout and rollback.

Never add STS at the edge to hide missing TLS or unready HTTP subdomains. Also do not assume edge-owned HSTS lets you skip forwarded headers if the app still uses scheme/host for redirects, `Secure` cookies, or OAuth callback URLs.

## 16. With Multiple Proxies, Align Trust Across Every Hop

Architecture:

~~~mermaid
flowchart LR
    B[Browser HTTPS] --> C[CDN TLS termination]
    C --> I[Ingress / gateway]
    I --> N[Internal Nginx]
    N --> S[Spring Boot]
~~~

If the CDN accepts HTTPS while CDN → ingress uses HTTP, at ingress:

~~~text
Internal request scheme at ingress = http
Public browser scheme at CDN = https
~~~

If ingress mistakenly overwrites `X-Forwarded-Proto: http`, Spring sees an insecure request even though the browser actually used HTTPS.

### Questions That Must Be Answered

1. Which hop is the **public TLS terminator**?
2. Which header represents the trusted public scheme—`Forwarded` or `X-Forwarded-Proto`?
3. Which layer **sanitizes** client-supplied forwarded metadata?
4. Which hops preserve the public scheme, and which are allowed to set it?
5. Are conflicting `Forwarded: proto=https` and `X-Forwarded-Proto: http` headers being sent simultaneously?
6. Is Spring Boot using `framework` or `native` forwarded processing?
7. Are static files served by the CDN without reaching Spring?

A proxy chain emitting contradictory forwarding metadata cannot be fixed by injecting a random header in the backend. Establish a clear **source of truth and trust chain**.

## 17. WebFlux: Public HTTPS, Yet Reactive Request URI Remains HTTP

In WebFlux/Reactive, components differ from Servlet:

| Servlet | Reactive/WebFlux |
|---|---|
| `HttpServletRequest#isSecure()` | `ServerHttpRequest` and URI/SSL info |
| `ForwardedHeaderFilter` | `ForwardedHeaderTransformer` |
| `HeaderWriterFilter`/`HstsHeaderWriter` | `HttpHeaderWriterWebFilter`/reactive HSTS writer |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `MockMvc` | `WebTestClient` |

In WebFlux, Spring Framework provides `ForwardedHeaderTransformer` to process forwarded metadata at the right point in web handling. When the app sees only HTTP upstream, the request URI scheme stays `http` and the reactive HSTS writer may not consider the request secure.

### Spring Boot Property for WebFlux

~~~properties
# Use only when a trusted edge/proxy sets and sanitizes forwarded headers.
server.forward-headers-strategy=framework
~~~

When WebFlux Boot `framework` mode is properly configured behind a trusted proxy, the transformed scheme/host/port reflect public HTTPS. **Do not register a duplicate manual `ForwardedHeaderTransformer`** when Boot already configures one unless you have an explicit reason and verify behavior.

### Never Use Servlet Filters in WebFlux

`ForwardedHeaderFilter` and `HttpServletRequest.isSecure()` are Servlet concepts. In WebFlux, inspect `ServerWebExchange`, request URI/SSL info, `ForwardedHeaderTransformer`, `SecurityWebFilterChain`, and Reactive header writers.

## 18. WebFlux: SecurityWebFilterChain and HSTS

Example WebFlux app protecting `/api/**` while allowing public pages:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveHttpProtectionConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/", "/login", "/assets/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        http.headers(Customizer.withDefaults());
        return http.build();
    }
}
~~~

HSTS is handled by the Reactive HTTP security headers infrastructure when enabled in your version/config and the request is detected as secure. **Do not confuse filter ordering with Servlet's filter chain**, nor assume an MVC customizer translates automatically to WebFlux.

### If Only a Reactive API Chain Exists

~~~java
http.securityMatcher(
    ServerWebExchangeMatchers.pathMatchers("/api/**")
);
~~~

Without a fallback chain, `/assets/**` or `/login` will never enter the API chain's HSTS writer. Check chain coverage alongside forwarded scheme handling.

### Avoid Emitting HSTS by Skipping Secure Checks

Never force STS onto every response—including HTTP origins—and assume browsers are protected. Over public HTTP, browsers **ignore HSTS policies**. If the edge owns HTTPS HSTS, enforce it at the public host's TLS terminator.

## 19. Check Public HTTPS Before Modifying Spring Code

Start by measuring through the real hostname used by browsers:

~~~bash
curl -i 'https://app.example.com/account'
~~~

If the route requires authentication, it may return 302 login or 401. What matters here is checking STS on the **final HTTPS response**. Prefer a stable public GET like `/login` instead of hitting sensitive data endpoints.

To fetch only response headers while still sending GET:

~~~bash
curl -sS -D - -o /dev/null 'https://app.example.com/login'
~~~

Never use `curl -I` (HEAD) as your sole check: proxies, routers, or filter matchers may treat HEAD differently from GET. Never add `-k` to skip TLS verification to "fix" HSTS; HSTS requires a valid HTTPS host certificate.

### Reading the HTTP Response Accurately

~~~http
HTTP/2 200
strict-transport-security: max-age=31536000; includeSubDomains
~~~

Or:

~~~http
HTTP/2 302
location: /login
strict-transport-security: max-age=31536000; includeSubDomains
~~~

HTTP header names are case-insensitive; `Strict-Transport-Security` and `strict-transport-security` in logs/tools differ only in display casing.

### Do Not Confuse HTTP Redirects with HTTPS Responses

A request:

~~~bash
curl -i 'http://app.example.com/'
~~~

may return:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://app.example.com/
~~~

Missing STS on **HTTP 301** is not a bug, because browsers cannot learn HSTS over insecure HTTP. Follow up with the **subsequent HTTPS request** and inspect STS on that response.

When analyzing redirects, avoid blindly using `curl -L` if you need to see which layer produced each hop. When following redirects, record every hop and never send credentials/secrets to untrusted hosts.

## 20. DevTools: Inspecting HSTS on the HTTPS Response Itself

Open browser DevTools → Network before loading the page, and enable Preserve log across redirects. Select the **HTTPS response** from the public hostname and check:

| Observation Point | Value to Read | Conclusion You Can Draw |
|---|---|---|
| Request URL | `https://app.example.com/...` | Browser used HTTPS on the public hop |
| Response Headers | `Strict-Transport-Security` | Browser could receive the HSTS policy |
| Status | 200, 302, 401, 403, 404, 500 | Was the header dropped on a specific branch? |
| Certificate/Security info | Valid TLS for hostname | Browser meets conditions to accept HSTS |
| Remote/response source | Edge, service worker, cache | Which layer generated the response? |
| Redirect chain | HTTP → HTTPS or internal redirects | Was an HTTP hop mistaken for the result? |
| `Cache-Control`/cache status | CDN, browser cache | Header may come from a cached object |

**Do not treat HTTPS in the browser's address bar as proof that Spring sees a secure request.** Browser and Spring sit on opposite sides of the proxy.

### Browsers May Upgrade HTTP Requests Upfront

If the browser already learned HSTS earlier or the host is preloaded, typing `http://app.example.com` gets upgraded to HTTPS before hitting the network. That **does not prove the server is currently emitting an STS header**. Inspect the actual HTTPS response headers and current policy rather than watching the address bar switch from `http` to `https`.

### Do Not Treat One Scanner Alert as Final Proof

A scanner might send HEAD, hit HTTP instead of HTTPS, skip redirects, or test a CDN-only asset URL. Reproduce the scanner's **exact method, hostname, scheme, path, and status**, then compare against a standard public HTTPS GET.

## 21. Measuring What Scheme Spring Sees Without Leaking Sensitive Info

In dev/staging, you can add a **diagnostics-only** Servlet fixture that never exposes session IDs, cookies, or tokens:

~~~java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("diagnostics")
@RestController
class ServletSchemeDiagnostics {

    @GetMapping("/_diagnostics/request-scheme")
    Map<String, Object> scheme(HttpServletRequest request) {
        return Map.of(
            "isSecure", request.isSecure(),
            "scheme", request.getScheme(),
            "serverPort", request.getServerPort()
        );
    }
}
~~~

**Never expose this endpoint to the Internet.** Enable the `diagnostics` profile only in controlled environments, restricted by ingress and authorization; remove/disable it afterward. Never add a `permitAll` diagnostic route and forget to remove it.

When called via public HTTPS through a trusted proxy:

~~~json
{
  "isSecure": true,
  "scheme": "https",
  "serverPort": 443
}
~~~

If the output is:

~~~json
{
  "isSecure": false,
  "scheme": "http",
  "serverPort": 8080
}
~~~

that proves **the Servlet-layer request scheme does not yet reflect public HTTPS**. Still verify that HSTS wasn't disabled or stripped at the edge; a single fixture does not prove every layer.

### Why Not Return X-Forwarded-For and All Headers?

Raw forwarded headers from clients/proxies can contain IPs and untrusted data. For secure detection, you typically need only a few **normalized attributes** and a request ID. Never echo arbitrary user-supplied hosts, `Authorization`, `Cookie`, CSRF tokens, or raw sessions.

## 22. Reactive Fixture: Inspecting Exchange URI Scheme and SSL Info

In a WebFlux lab, inspect `ServerHttpRequest` scheme:

~~~java
import java.util.Map;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Profile("diagnostics")
@RestController
class ReactiveSchemeDiagnostics {

    @GetMapping("/_diagnostics/request-scheme")
    Mono<Map<String, Object>> scheme(ServerWebExchange exchange) {
        String requestScheme = exchange.getRequest().getURI().getScheme();
        boolean hasSslInfo = exchange.getRequest().getSslInfo() != null;

        return Mono.just(Map.of(
            "uriScheme", requestScheme == null ? "unknown" : requestScheme,
            "sslInfoAvailable", hasSslInfo
        ));
    }
}
~~~

**Interpret carefully:** when TLS terminates at the proxy, the upstream connection to Netty has no `SSLInfo`, even after forwarded transformation updates the URI scheme to `https`. Thus `sslInfoAvailable=false` **does not prove the browser used HTTP** and must not be used as the sole HSTS condition. Cross-check the reactive security writer/matcher and the **public HTTPS response**.

### Do Not Turn Fixtures into Trust-Boundary Bypasses

Never add controller logic saying "if `X-Forwarded-Proto: https` is present, treat as secure". Trusting forwarded headers belongs at the proxy/framework layer, never in ad-hoc controller conditions.

## 23. MockMvc: Separating HSTS Writer Bugs from Proxy Bugs

In Servlet apps, `MockMvc` can verify Spring Security's HSTS writer on a **simulated secure request**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class HstsServletTest {

    @Autowired MockMvc mockMvc;

    @Test
    void secureRequestReceivesHsts() throws Exception {
        mockMvc.perform(get("/login").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().exists("Strict-Transport-Security"));
    }

    @Test
    void insecureRequestDoesNotLearnHsts() throws Exception {
        mockMvc.perform(get("/login").secure(false))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist("Strict-Transport-Security"));
    }
}
~~~

Assumes `/login` returns HTTP 200, a matching `SecurityFilterChain` enables the default HSTS writer, and no custom filter unconditionally injects the header. Apps using redirects or custom login routes should adjust status and fixtures without changing the core assertions.

### What Does This Test Prove?

Inside the test application context:

- Requests recognized as secure receive STS from the HSTS writer.
- Insecure requests receive no STS from the default writer.

### What Does This Test **Not** Prove?

`.secure(true)` sets the secure flag on `MockHttpServletRequest` per test instructions. It **does not simulate TLS termination, proxy forwarding, or whether an attacker can spoof `X-Forwarded-Proto`**. Therefore, passing MockMvc tests do not prove production HTTPS forwards headers properly.

### Separating Header Writer from Forwarded Handling

If `secure(true)` passes yet public HTTPS lacks HSTS, focus next on forwarded headers, proxy config, trust boundaries, the actual selected chain, and the edge. If even `secure(true)` lacks HSTS, check for a disabled HSTS writer, disabled headers, ignored paths, or missing Spring Security filters in the test.

## 24. MockMvc: Testing Forwarded Header Processing in an Isolated Context

In an **application test context** configured with `server.forward-headers-strategy=framework` and Servlet's `ForwardedHeaderFilter` registered ahead of Spring Security, you can simulate an upstream HTTP request carrying forwarded headers:

~~~java
mockMvc.perform(get("/login")
        .secure(false)
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "app.example.com")
        .header("X-Forwarded-Port", "443"))
    .andExpect(status().isOk())
    .andExpect(header().exists("Strict-Transport-Security"));
~~~

**Caution:** this test is only meaningful when `MockMvc` wires the **exact filter registration** and active forwarded processing. Not every MockMvc setup mirrors container filters/valves. If the framework filter is absent, the request stays HTTP and the test fails due to test setup rather than production behavior.

**This is not an anti-spoofing security test.** MockMvc lets tests attach proxy-like headers freely; real deployments must ensure client headers are never trusted without traversing a trusted proxy. Anti-spoofing tests must target the controlled ingress/network boundary.

## 25. WebTestClient: Testing Reactive HSTS Against Real HTTPS

In WebFlux, a mock WebTestClient bound to the application context may default to an `http` URI scheme. Therefore:

~~~java
webTestClient.get()
    .uri("/login")
    .exchange()
    .expectStatus().isOk();
~~~

cannot prove whether HSTS is present on public browser HTTPS. For **end-to-end** verification, bind WebTestClient to an HTTPS staging endpoint with a valid certificate:

~~~java
// Assumes webTestClient is configured with a real HTTPS baseUrl:
// https://app.example.test (public path through proxy)
webTestClient.get()
    .uri("/login")
    .exchange()
    .expectStatus().isOk()
    .expectHeader()
        .exists("Strict-Transport-Security");
~~~

In this setup, WebTestClient verifies public headers, though it cannot by itself distinguish whether Spring or the edge emitted them. Verify HSTS ownership via config and access logs.

### Reactive Integration: Forwarded Scheme Transformer

A separate test can verify the exchange transforms to an `https` URI scheme when arriving via a trusted proxy. Never substitute a mock test where you manually inject a header and conclude the trust boundary is secure.

Combine three layers:

1. Unit/integration test of the HSTS writer on a secure exchange if your project has a suitable harness.
2. Integration test of forwarded transformation in real WebFlux config.
3. Public HTTPS test verifying the browser-received response.

### Auth Status in Tests Is Just a Fixture

If `GET /login` in WebFlux returns a redirect, has different CSRF/session behavior, or does not exist, replace it with a stable public GET lab route. Status assertions are meaningful only relative to the known response branch.

## 26. Playwright: Observing HSTS Over Public HTTPS

In a test environment with valid DNS/certificates for `app.example.test`:

~~~javascript
import { test, expect } from "@playwright/test";

test("public HTTPS response emits HSTS policy", async ({ page }) => {
  const response = await page.goto(
    "https://app.example.test/login"
  );

  expect(response).not.toBeNull();
  expect(response.status()).toBe(200);

  const headers = await response.allHeaders();
  const hsts = headers["strict-transport-security"];

  expect(hsts).toBeDefined();
  expect(hsts).toMatch(/max-age=\d+/i);
});
~~~

This is a **browser E2E test reading the response header**, not a test proving the browser enforces cached HSTS across every scenario. In real tests, verify the exact `max-age` value per your rollout contract, and test 302/401/404 responses too if the edge owner must emit STS on them.

### Never Use `ignoreHTTPSErrors: true` for HSTS Tests

HSTS only matters when the browser validates trusted HTTPS. If tests disable certificate validation, seeing the header does not prove production users can learn a valid HSTS policy.

### Browser History and Preload Can Mislead

A browser that previously cached HSTS will automatically upgrade HTTP requests even if the server **no longer sends an STS header**. Likewise, browser preload lists force HTTPS from the first visit. Therefore, always inspect response headers and rollout plans directly rather than just typing `http` and seeing `https`.

## 27. Scenario A — Nginx Serves HTTPS Properly, Spring Sees http Because Forwarded Headers Are Unprocessed

**Context:**

~~~text
Browser:
  GET https://app.example.com/login

Nginx:
  downstream TLS https
  upstream http://spring:8080
  X-Forwarded-Proto: https

Spring Servlet:
  request.isSecure() == false
  HstsHeaderWriter skips STS by default
~~~

Public response might be:

~~~http
HTTP/1.1 200 OK
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
~~~

### Steps to Prove

1. Run `curl -i https://app.example.com/login`: HSTS is missing.
2. Verify Nginx sets `X-Forwarded-Proto: https` on upstream requests.
3. In staging lab, use the restricted diagnostic endpoint to check `request.isSecure()` and scheme.
4. Check Spring Boot's effective `server.forward-headers-strategy`.
5. Run MockMvc `secure(true)`: if HSTS appears, the writer itself works.
6. Enable forwarded-header handling **only when the trusted proxy sanitizes headers**, redeploy, and re-measure public HTTPS.

### Proper Fix

~~~properties
server.forward-headers-strategy=framework
~~~

**PASS criteria:** over public HTTPS, responses carry HSTS per policy; redirect/cookie URLs use the right scheme; public HTTP redirects to HTTPS; clients cannot connect directly to the backend to spoof forwarding metadata.

### If Still Missing

Check filter ordering, custom `ForwardedHeaderFilter` beans, disabled HSTS writers, chain matching, and CDN caching. Having the right property does not guarantee the proxy sent the right headers.

## 28. Scenario B — Multiple Proxies Overwrite X-Forwarded-Proto from https to http

**Context:**

~~~text
Browser --HTTPS--> CDN --HTTP--> Ingress --HTTP--> Spring
~~~

The CDN sets:

~~~http
X-Forwarded-Proto: https
~~~

Yet a misconfigured ingress reads the scheme of the CDN → ingress connection and overwrites:

~~~http
X-Forwarded-Proto: http
~~~

Spring Boot has `server.forward-headers-strategy=framework` enabled, yet still sees HTTP.

### Common Diagnostic Mistake

A developer reads only the app config:

~~~properties
server.forward-headers-strategy=framework
~~~

and concludes Spring Security HSTS has a bug. In reality, the framework **faithfully interpreted bad metadata** supplied by the ingress.

### How to Investigate

1. Document every hop and the actual protocol of each connection.
2. Identify the hop responsible for terminating public HTTPS.
3. Inspect `X-Forwarded-Proto` write/overwrite rules at the CDN, ingress, and service mesh.
4. If both `Forwarded: proto=https` and `X-Forwarded-Proto: http` appear, standardize consistently.
5. Forward only sanitized metadata along a clearly defined trust chain.
6. Verify the scheme Spring actually receives, not just what the frontend sent.

**Proper fix:** fix configuration at **the hop that dropped the public scheme**, or adopt edge-owned HSTS; never inject STS headers manually per controller request.

## 29. Scenario C — Browser Uses HTTPS, Spring Emits HSTS, CDN Strips the Header

**Context:**

~~~text
Spring origin response:
  Strict-Transport-Security: max-age=31536000

Public CDN response:
  (no Strict-Transport-Security)
~~~

The CDN may:

- Strip certain response headers during caching or forwarding.
- Serve a stale cached object created before HSTS was deployed.
- Preserve/add STS only on HTML, dropping it on static assets.
- Run a separate edge rule overriding headers on 304/404/500 responses.
- Serve assets directly from object storage or static hosting.

### Decisive Test

Compare the exact same GET, host/path, and response source against an authorized Spring origin endpoint vs. the public CDN. Record cache hit/miss, status, config version, and STS values.

**Fix the right layer:** configure the CDN/edge to preserve or emit HSTS per host policy, fixing cached variants and error branches. Do not edit `HttpSecurity` when Spring already emits it and the CDN drops it.

### Must Every Static Response Carry HSTS?

HSTS policy is stored per host by the browser; a single JS file lacking STS temporarily does not erase an active policy. However, an **edge-owned HSTS** strategy normally aims for consistent policy across the host's HTTPS responses. Evaluate against your committed policy and browser behavior rather than a blanket scanner rule across all content types.

## 30. Scenario D — HSTS Missing Because URL Matches No SecurityFilterChain

**Context:** HSTS appears on `/account` yet is absent on `/assets/app.js`, even though both hit Spring origin.

The app defines:

~~~java
@Bean
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**");
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated()
    );
    return http.build();
}
~~~

Or:

~~~java
@Bean
WebSecurityCustomizer ignoredAssets() {
    return web -> web.ignoring().requestMatchers("/assets/**");
}
~~~

These snippets are **isolated illustrations**. If a request never enters a chain containing `HstsHeaderWriter`, it will not receive HSTS from that chain, **even when Spring detects HTTPS properly**.

### Distinguishing from a Forwarded-Scheme Error

| Measurement | Wrong Scheme | Unmatched / Ignored |
|---|---|---|
| `request.isSecure()` on failing path | Usually false | May be true |
| HSTS across all Spring responses | Often missing broadly | Missing only on specific paths |
| `HeaderWriterFilter` on failing path | May still run | May not run |
| `X-Content-Type-Options` on failing path | Often still present | Missing if Spring was the only writer |
| Priority fix | Forwarded processing / trusted proxy | Matcher / chain / fallback / `permitAll` |

**Proper fix:** ensure a matching security chain or an edge HSTS owner. Never use `web.ignoring()` to make static resources public when you need Spring security headers on them; prefer `permitAll()` in an appropriate chain.

## 31. Scenario E — HSTS Explicitly Disabled on a Single Chain

**Context:** HTTPS, `request.isSecure() == true`, `HeaderWriterFilter` runs, yet the response lacks STS.

Configuration may have disabled it:

~~~java
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts.disable())
);
~~~

or disabled all headers:

~~~java
http.headers(headers -> headers.disable());
~~~

**Key point:** here, changing `server.forward-headers-strategy` will never make HSTS appear. Inspect the selected security chain's policy and runtime config.

If the edge owns HSTS, disabling the app's writer can be intentional; in that case public HTTPS must still receive valid edge-emitted STS. Never enable two conflicting policies just to satisfy an origin-only scanner.

## 32. Scenario F — Spoofed Forwarded Headers Create a False "HSTS PASS"

**Context:** a backend is exposed directly on a public port with `server.forward-headers-strategy=framework`. A tester sends plain HTTP while adding:

~~~http
GET /login HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
~~~

If the backend trusts that header, it treats the request as secure and emits STS on an **HTTP response**. Browsers **ignore HSTS over HTTP**, and the trust boundary has a far bigger security flaw.

**Why this is not a fix:** spoofing a header does not establish TLS, does not prove the browser connected securely, and corrupts redirects/hosts, cookie attributes, and other security checks.

### Regression Test at Trusted Ingress

In an authorized lab, send a public HTTPS request with a deliberately misleading client header:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'X-Forwarded-Proto: http' \
  'https://app.example.test/login'
~~~

If the proxy is configured correctly, client-supplied forwarded schemes **must never make the app see HTTP** and drop HSTS from the public HTTPS response. Expected behavior depends on your defined proxy policy, not arbitrary header appending.

### Stronger Defense: Block Ingress Bypass

A backend meant to sit behind a proxy must never be directly reachable from the public Internet. Use private networking, firewall rules, service binding, and trusted-proxy controls. Never treat one header test as a substitute for network segmentation.

## 33. Scenario G — HSTS Present, Yet Wrong Policy or Conflicting Values

A response:

~~~http
Strict-Transport-Security: max-age=0
~~~

means **delete the host's HSTS policy** when received over valid HTTPS, not enable protection. The header is present, yet protection is turned off.

Another example:

~~~http
Strict-Transport-Security: max-age=86400
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

If edge and Spring emit two different values, do not assume browsers always pick the "strongest" one as intended. Consult specs/browser behavior for multiple headers; **the right design is one consistent policy**, verified on the final header delivered to users.

### Cautious Rollout

- Pick `max-age` aligned with rollout stages and rollback readiness.
- Never enable `includeSubDomains` while any covered subdomain lacks stable HTTPS.
- Never add `preload` casually; it entails long-term browser preload list commitments and slow removal, not just a response flag.
- Measure HSTS on **public HTTPS**, never treating presence over HTTP as success.

## 34. Scenario H — HSTS Present on Login, Missing on Edge 404/500 Errors

**Symptom:**

~~~text
GET https://app.example.com/login       -> 200 + STS
GET https://app.example.com/missing     -> 404 without STS
GET https://app.example.com/api/private -> 401 + STS
GET https://app.example.com/bad-route   -> 502 from CDN without STS
~~~

Possible reasons:

- Nginx adds the header only on selected statuses, omitting `always` or overriding inside a `location` block.
- CDN/WAF generates error pages outside Spring.
- Servlet error dispatch skips the same security filters.
- HSTS lives only in one chain/path with no fallback.

**How to diagnose:** identify **what generated each response**, compare 200 vs. 404/502, inspect public HTTPS headers and source logs. Edge-owned HSTS should be tested across all statuses the edge can emit.

**Avoid wrong fixes:** never inject `Strict-Transport-Security` onto plain HTTP error pages blindly; browsers ignore HSTS over HTTP and public HTTPS gaps remain.

## 35. Diagnostic Matrix: Which Layer Dropped HSTS?

| Signal | Likely Cause to Check | Confirming Evidence | Remediation Direction |
|---|---|---|---|
| Public HTTPS lacks HSTS; HTTP origin also lacks it | Wrong scheme detection or disabled writer | `isSecure()`/URI scheme and selected chain | Fix forwarded handling or header writer |
| MockMvc `secure(true)` has STS; public HTTPS lacks it | Proxy forwarding, edge, or path mismatch | Compare public/origin, effective properties | Fix proxy/trust/edge |
| Spring `isSecure()==false` on public HTTPS | Upstream HTTP not translated | Forwarded headers at proxy + Boot strategy | Trusted proxy + framework/native handling |
| `X-Forwarded-Proto: http` from ingress despite CDN TLS | Header overwritten at intermediate hop | Hop-by-hop tracing | Fix trust chain / source of truth |
| Spring returns STS, public CDN lacks it | Edge strips/caches or serves static hosting | Origin/public headers for identical request | Fix CDN/edge response policy |
| HTML has STS, JS path lacks it | Ignored/unmatched chain or CDN | Selected chain, response source | `permitAll`/fallback or edge owner |
| `X-Content-Type-Options` remains while HSTS vanishes | Secure condition or HSTS writer | `request.isSecure()` and header policy | Inspect HSTS-specific logic |
| All Spring headers missing | Chain bypass/headers disabled/proxy | `FilterChainProxy`, resource routing | Fix chain matching/header filter |
| HSTS missing only on local HTTP | Expected normal behavior | Public HTTPS test | Do not force HSTS on plain HTTP |
| Browser upgrades HTTP, yet response lacks STS | Cached/preloaded HSTS | HTTPS response and browser state | Fix live STS emission; do not rely on history |
| STS present with `max-age=0` | Policy is being cleared | Header value | Review rollout/rollback |
| Two differing STS values present | Multiple HSTS owners | Spring and edge config | Consolidate to one consistent policy |
| Missing only on 404/500 | Edge error handler/dispatcher mismatch | Response source/status | Test and fix error branch |
| `Secure` cookie/redirects also wrong behind proxy | Misunderstood public scheme/host | `Location`, `Set-Cookie`, request scheme | Fix forwarding holistically |
| Spring Reactive URI scheme is HTTP behind TLS proxy | `ForwardedHeaderTransformer` not applied properly | Exchange URI and Boot config | Configure Reactive forwarding |
| Client-sent forwarded header changes scheme | Broken trust boundary | Negative ingress test | Sanitize + block direct backend access |

**Never use HTTP status alone to conclude a filter ran.** A 200 response can come from Spring, a CDN, object storage, or cache. A 404/502 can likewise be generated entirely at the edge.

## 36. How HSTS Relates to Secure Cookies, Redirects, OAuth, and CORS

A wrong scheme in Spring rarely affects only HSTS. Neighboring symptoms help pinpoint the root cause:

### 36.1. Secure Cookies

An app using session cookies:

~~~http
Set-Cookie: JSESSIONID=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If cookies depend on secure-request detection or the servlet container, a wrong HTTP scheme behind a proxy can alter cookie attributes or behavior. However, an explicit `server.servlet.session.cookie.secure=true` setting may force `Secure` regardless of request-derived flags; inspect the **final header** rather than assuming `Secure` is missing.

**Never remove `Secure` to fix login loops.** The browser connects over public HTTPS; fix scheme, path, Domain, and session architecture properly.

### 36.2. Redirects and Absolute URLs

If the backend thinks the request scheme is HTTP, responses may emit:

~~~http
Location: http://app.example.com/login
~~~

instead of HTTPS. The browser may hit mixed-content/redirect loops or an unnecessary HTTP→HTTPS round trip. Seeing missing HSTS **alongside** wrong-scheme `Location` headers strongly points to forwarded-header processing.

### 36.3. OAuth2/SSO Callbacks

OAuth2 redirect URIs may derive from the request's public scheme/host or explicit app config. A proxy-scheme mismatch can produce `http://...` callback URLs when the identity provider requires `https://...`. Still, **do not assume every OAuth redirect URI is derived dynamically**; apps may configure explicit URIs.

When both HSTS and OAuth callbacks have wrong schemes, check forwarded metadata and URL construction — never alter `state`/CSRF tokens to work around a scheme bug.

### 36.4. CORS Origin and Scheme

Origins include scheme + host + port. `https://app.example.com` is a different Origin from `http://app.example.com`. Wrong public schemes on redirects or gateways can cause CORS mismatches, though **CORS does not decide whether HSTS is emitted**; both simply suffer from proxy misconfiguration.

### 36.5. CSP and Mixed Content

CSP `upgrade-insecure-requests` can make browsers upgrade certain HTTP resource URLs, or browsers may block mixed content. That does not mean Spring sees public HTTPS; you still need accurate forwarded-scheme detection. Never disable CSP to "let HTTP pass" when diagnosing missing HSTS.

## 37. HSTS Preload, includeSubDomains, and Cautious Rollout Planning

HSTS is not just a scanner checkbox; it affects **how browsers reach the entire host or subdomains** for a long period.

### 37.1. Increasing max-age in Stages

Illustrative rollout path:

| Stage | Illustrative Policy | Promotion Criteria |
|---|---|---|
| Testing | `max-age=300` | HTTPS/certs/redirects work on test host |
| Canary | `max-age=86400` | Zero login/SSO/callback/asset regressions |
| Expansion | `max-age=604800` | Public host and rollback procedure verified |
| Steady state | Reviewed long-term duration | Monitoring, renewal, domains, and subdomains managed |

These numbers illustrate a **rollout methodology**, not fixed mandates. Once browsers cache a long `max-age`, changing server config does not instantly clear cached state in every browser; plan rollback accordingly.

### 37.2. includeSubDomains Has Broad Blast Radius

If `example.com` emits:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

browsers apply HSTS across subdomains within scope. If `legacy.example.com` or `dev.example.com` lacks valid HTTPS, users may be locked out of those hosts.

**Never add `includeSubDomains` merely because the main app supports HTTPS.** Inventory all domains/subdomains, TLS certificates, redirects, health checks, and system owners first.

### 37.3. Preload Is Not Just Flipping a Flag

A response:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
~~~

does not mean the host is already on browser preload lists. Preloading involves strict eligibility criteria, submission procedures, and slow removal constraints. Check current eligibility rules before adopting it; never conclude preload is "active" solely from seeing the directive in a header.

### 37.4. max-age=0 Is a Bounded Rollback

Over valid HTTPS:

~~~http
Strict-Transport-Security: max-age=0
~~~

instructs browsers to clear the host's HSTS policy per the specification. However, the browser **must receive** that new HTTPS response, and HSTS inherited from a parent domain or preload list cannot simply be cleared by a child host alone.

Therefore, plan rollout impact thoroughly before enabling long durations, `includeSubDomains`, or `preload`.

## 38. Test Matrix: Test More Than One 200 Response

| Test Case | Path | What to Verify |
|---|---|---|
| Public HTTPS GET `/login` | Browser → TLS edge → Spring | HSTS matches policy; valid TLS |
| Public HTTPS GET `/assets/app.js` | Browser → CDN/static/Spring | HSTS per owner; no conflicting policy |
| Public HTTPS GET 404 | Edge or Spring | HSTS matches policy on error responses |
| Public HTTPS 302 login | Proxy/entry point | Canonical HTTPS `Location`; proper STS |
| Public HTTP GET | Edge HTTP | Redirects to HTTPS; do not expect HSTS from HTTP |
| Internal HTTP origin (test-only) | Bypass edge in authorized lab | Do not treat missing STS as production failure |
| MockMvc `secure(true)` | Servlet mock | HSTS writer emits when secure |
| MockMvc `secure(false)` | Servlet mock | Default writer omits STS for insecure requests |
| Public HTTPS with client `X-Forwarded-Proto: http` | Through trusted edge | Client cannot override public scheme |
| WebFlux public HTTPS | TLS edge → reactive stack | STS present on final HTTPS response |
| Public HTTPS 401/403/500 | Auth/error/edge | STS not dropped on non-200 statuses |
| CDN cache hit/miss | Public HTTPS | Header neither lost nor altered across cache states |
| Multi-node/canary | Load balancer | Consistent policy across versions |
| Parent/subdomain rollout | Managed multi-host | TLS/certificates and `includeSubDomains` break no services |

### Do Not Write Fake Tests Claiming to Prove the Trust Boundary

If a test merely sets `MockHttpServletRequest.secure=true` or injects `X-Forwarded-Proto: https` directly without hitting ingress, it proves only app-layer logic, **not that headers come from a trusted proxy**. Include real tests at the edge and network boundary.

### Do Not Expect Scanners to See Only 200

Public HTTPS 302/401/403/404/500 responses can be completely valid outcomes of authentication or business logic; HSTS testing must never force those statuses to 200. The goal is a **consistent header policy on responses designed to emit STS**, without weakening other defenses.

## 39. Eight-Step Diagnostic Runbook

~~~mermaid
flowchart TD
    A[Public HTTPS lacks Strict-Transport-Security] --> B{Did Spring or edge generate response?}
    B -- Edge/CDN --> C[Check edge HSTS owner/cache/error routing]
    B -- Spring --> D{Matching security chain?}
    D -- No --> E[Matchers/ignored/fallback chain]
    D -- Yes --> F{HSTS header writer enabled?}
    F -- No --> G[Per-chain headers configuration]
    F -- Yes --> H{Servlet isSecure or WebFlux URI scheme HTTPS?}
    H -- No --> I[Forwarded scheme/trusted proxy/filter transformer]
    H -- Yes --> J[Origin headers, proxy strip/override, response status]
    C --> K[HTTP integration + browser regressions]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

### Step 1 — Confirm the Measured URL Is Public HTTPS

Record URL, method, status, response source, timestamp, and hostname. Use a public HTTPS GET with a valid certificate rather than inferring from HEAD or HTTP upstream. Even if the browser cached HSTS, inspect the live response headers directly.

### Step 2 — Identify the HSTS Owner

Per infrastructure design, is HSTS emitted by Spring, the edge, or shared? Check for duplicate or mismatched values between app and proxy.

### Step 3 — Confirm Whether the Request Reaches Spring

Correlate CDN/ingress access logs and Spring logs via request ID. If the edge returns the file/response without reaching Spring, fix edge/static hosting. If Spring responds, check request scheme and selected chain.

### Step 4 — Inspect the Selected Security Chain

Servlet: `FilterChainProxy`, `SecurityFilterChain`, `web.ignoring()`, `HeaderWriterFilter`, `HstsHeaderWriter`. Reactive: `SecurityWebFilterChain`, `HttpHeaderWriterWebFilter`, and HSTS writer. Check for `headers().disable()` or HSTS-specific disable.

### Step 5 — Measure the Scheme Spring Actually Sees

In staging diagnostics, inspect `request.isSecure()/getScheme()` or the Reactive URI scheme. If it shows HTTP while the browser used HTTPS, inspect forwarded headers from the **trusted proxy**. Never blindly trust headers from the Internet.

### Step 6 — Trace the Proxy Chain

Record which hop terminates TLS and which hops write `Forwarded`/`X-Forwarded-Proto`. If any hop overwrites `https` with `http`, fix that hop. Check Boot's `server.forward-headers-strategy=framework/native/none` and avoid double processing.

### Step 7 — Verify Final HSTS and Exact Directives

If Spring emits it yet public lacks it, check CDN cache, static locations, error handlers, and header stripping. If STS is present, verify `max-age`, `includeSubDomains`, `preload`, and check for duplicates.

### Step 8 — Regression-Test the Whole Application

Test HTTPS/HSTS, HTTP→HTTPS, redirects, login/logout, session cookies, CSRF, CORS, CSP, framing, API authorization, error pages, and multi-node rollouts. An HSTS fix **fails** if it breaks redirects/cookies or allows clients to spoof the public scheme.

## 40. Anti-Patterns: Unsafe "Quick Fixes"

| Mistake | Consequence | Right Direction |
|---|---|---|
| Trusting `X-Forwarded-Proto` from any client | Scheme/host spoofing, redirect/cookie risks | Trusted proxy + sanitize + private backend |
| Allowing direct client access to backend with forwarded processing on | Bypasses trust boundary | Block direct access; accept traffic only from proxy |
| Emitting STS over HTTP assuming browsers learn HSTS | Browsers ignore HSTS over HTTP | Public HTTPS responses |
| Disabling HSTS because Spring sees HTTP upstream | Loses HTTPS upgrade protection | Fix public scheme detection or edge-owned STS |
| Removing `Secure` from cookies to "fix login" | Sessions can travel over plain HTTP | Fix cookies/TLS/proxy at the right layer |
| Hacking `request.isSecure() = true` in a controller | Does not establish real TLS or trust | Boot native/framework trusted forwarding |
| Enabling both native and framework processing unchecked | Unpredictable scheme/host mutation | One tested processing mode |
| Using `curl -k` and concluding HTTPS works | Skips certificate validation | Valid certificates/TLS |
| Adding HSTS `preload` on day one | Can lock down subdomains; hard to reverse | Audited inventory and review before rollout |
| Adding `includeSubDomains` while legacy services remain HTTP-only | Browsers cannot reach legacy services | Ensure TLS readiness across all subdomains |
| Setting `max-age=0` just to "have a header" | Clears HSTS policy | Choose duration per rollout plan |
| Two STS headers with conflicting policies from Spring/edge | Unpredictable policy management | Single owner, consistent values |
| Fixing only 200, ignoring 404/500/edge redirects | HSTS missing on some public paths | Test all response branches |
| Removing `web.ignoring()` then setting `permitAll()` on whole API | Exposes business routes | Safe fallback; narrow `permitAll` for assets |
| Disabling CSRF/CSP/CORS/firewall while fixing HSTS | Weakens unrelated defenses | Diagnose the right layer; keep defenses |
| Logging cookies/`Authorization`/CSRF tokens to debug scheme | Leaks secrets | Log only secure flags/scheme and request IDs |
| Testing only MockMvc `secure(true)` | Misses proxy misconfigurations | Public HTTPS and negative ingress tests |

HSTS is a **browser-side policy** for public hostnames. The right process fixes HTTPS detection, header emission, and policy scope, rather than trading security for a shortcut that makes scanners green while leaving users unprotected.

## 41. Comprehensive Practice Lab: HSTS Disappearing Behind TLS Termination

### Lab Context

Build a Spring Boot lab with two independent variants:

- **Servlet:** Spring MVC, Spring Security, a public `/login` page, an authenticated API, and a static asset.
- **Reactive/WebFlux:** `SecurityWebFilterChain`, equivalent public page, and the same HSTS test goals.

In front of the app, place an **HTTPS reverse proxy with a team-managed test hostname/certificate**. The proxy connects to Spring over HTTP upstream on a private network. Optionally add a CDN or ingress hop to reproduce header overwriting.

**All hostnames below are examples only**, not live endpoints:

~~~text
https://app.example.test         <- public TLS
http://spring-internal:8080      <- private HTTP upstream
~~~

Never expose `spring-internal:8080` to the Internet. Never use real passwords, sessions, or tokens in logs or fixture responses.

### Task 1 — Establish the Initial Failing State

1. Enable default security headers in Servlet `SecurityFilterChain`.
2. Set `server.forward-headers-strategy=none` in a **negative test** profile (or equivalent config preventing forwarded interpretation).
3. Have the proxy accept HTTPS, forward HTTP to the backend, and set `X-Forwarded-Proto: https`.
4. Request `GET https://app.example.test/login` through the proxy with curl/Playwright; record status and HSTS.
5. Use the restricted diagnostic fixture to inspect `request.isSecure()` and `request.getScheme()` in Servlet.

**Expected result:** in the negative test with Spring-owned HSTS, the backend sees scheme `http` and Spring Security omits STS even though the browser used HTTPS.

### Task 2 — Fix Forwarded Processing Without Dropping Protections

1. Confirm the proxy sanitizes client-supplied forwarded values.
2. Switch the test profile to `server.forward-headers-strategy=framework`.
3. Verify requests inside the app show `isSecure=true` and `scheme=https` when arriving via the trusted proxy.
4. Re-request public HTTPS and confirm HSTS matches policy.
5. Verify public HTTP redirects to HTTPS without relying on STS sent over HTTP.
6. Check login redirect `Location`, `Secure` cookies, and static/public routes.

**PASS when:** STS appears on public HTTPS with accurate scheme/host/redirects; private routes still demand auth; session-backed POSTs still enforce CSRF.

### Task 3 — Test the Trust Boundary

1. In the lab, send `X-Forwarded-Proto: http` to **public HTTPS ingress**.
2. Confirm the proxy prevents the client from changing the public scheme seen by the backend.
3. Verify the backend port is reachable only from the trusted network.
4. If using multiple proxies, simulate an intermediate hop overwriting public `https` with `http`; pinpoint the misbehaving hop.
5. Fix the forwarded-header contract at that hop rather than trusting `X-Forwarded-Proto` directly in controller code.

This is an **intentional negative security test on an owned lab**, not instructions to probe unauthorized systems.

### Task 4 — Move HSTS Ownership to the Edge

1. In an independent variant, configure the HTTPS proxy to emit STS with a short max-age.
2. Compare Spring origin output against public HTTPS.
3. Test 200, 302, 401, 403, 404, and 502 (simulating edge errors in the lab).
4. Confirm there are no two STS headers with differing policies.
5. Deliberately disable app-level HSTS in the lab profile; public HTTPS must still receive STS from the edge owner.

**Note:** edge-owned STS does not automatically fix Spring redirect URLs, OAuth callbacks, or cookie attributes if the app still misreads the public scheme. Test and fix those independently.

### Task 5 — Compare Servlet and Reactive

1. For Servlet, write MockMvc tests with `secure(true)` and `secure(false)` to verify the HSTS writer.
2. For WebFlux, enable `ForwardedHeaderTransformer` via Boot framework mode; inspect URI scheme in exchange diagnostics.
3. Use WebTestClient against a real HTTP endpoint or Playwright over public HTTPS to measure WebFlux STS.
4. Create a profile with only a Reactive API chain and no fallback; observe missing headers on public static assets, then add a proper fallback chain.
5. Never use Servlet `WebSecurityCustomizer`/`ForwardedHeaderFilter` to fix Reactive code.

### Task 6 — Controlled Policy Rollout

1. Test a short max-age on an HTTPS staging host.
2. Simulate an HTTP-only legacy subdomain; explain why `includeSubDomains` must not be enabled yet.
3. Test `max-age=0` in a lab counter-example to observe policy clearing, rather than calling it "enabling HSTS".
4. List prerequisites to review before enabling `preload`.
5. Draft a rollout/canary/rollback plan that never drops TLS protection.

### Sample Evidence Table

| Case | Public HTTPS? | Scheme Seen by Spring | Public HSTS | Cause/Conclusion |
|---|---|---|---|---|
| Servlet before forwarded processing | Yes | `http` | Likely missing | Spring-owned writer sees insecure request |
| Servlet after trusted framework forwarding | Yes | `https` | Per policy | Scheme correction works |
| CDN strips STS | Yes | Possibly `https` | Missing | Edge dropped the header |
| Edge-owned HSTS | Yes | Possibly `http` | Present | Header emitted by public TLS edge |
| Public HTTP | No | N/A | Not HSTS proof | Browsers ignore HSTS over HTTP |
| Multi-hop overwrites proto | Yes | `http` | Likely missing | Fix the hop breaking the trust chain |
| WebFlux no matching chain | Yes | Possibly `https` | Likely missing | Add reactive fallback chain |
| STS `max-age=0` | Yes | Any | Present, yet clears policy | Fix rollout policy |

## 42. Self-Assessment Questions

1. Why does `https://app.example.com` in the browser not guarantee Servlet `request.isSecure() == true`?
2. Is HSTS accepted by browsers over HTTP or HTTPS?
3. What does `max-age` represent? Does `max-age=0` enable HSTS?
4. Why cannot an HTTP 301 redirect to HTTPS replace long-term HSTS?
5. How can a browser with cached/preloaded HSTS mislead you when debugging live server responses?
6. What roles do `HeaderWriterFilter` and `HstsHeaderWriter` play in Servlet?
7. Why can headers like `nosniff` still appear when HSTS is missing?
8. How do `server.forward-headers-strategy=none`, `framework`, and `native` differ conceptually?
9. When should you prefer native container forwarding over Spring framework forwarding?
10. Why is `ForwardedHeaderFilter` not a proxy authentication mechanism?
11. How does HSTS missing due to `request.isSecure()==false` differ from `headers().disable()`?
12. If MockMvc `secure(true)` passes while public HTTPS lacks STS, what must you check next?
13. Why does a MockMvc test manually adding `X-Forwarded-Proto: https` not prove the trust boundary is safe?
14. In WebFlux, what metadata does `ForwardedHeaderTransformer` process?
15. Why does `ServerHttpRequest.getSslInfo() == null` not prove the browser used HTTP behind TLS termination?
16. If the CDN terminates TLS while the ingress writes `X-Forwarded-Proto: http`, which layer needs fixing?
17. If Spring origin emits STS while the public response lacks it, where should you fix it?
18. If assets match no security chain, is fixing forwarding enough for the header writer to run?
19. Why can edge-owned HSTS be preferable when multiple Spring services share one public hostname?
20. When two STS headers carry different `max-age` values, should you rely on the browser picking one? Why or why not?
21. Why must HSTS be tested on 404/500/redirect responses from the edge?
22. What risks does `includeSubDomains` pose for legacy subdomains lacking HTTPS?
23. Does adding the `preload` directive automatically place a hostname into browser preload lists?
24. If `Secure` cookies, OAuth callbacks, and HSTS all break behind a proxy, what shared root cause might they have?
25. How can a wrong scheme affect Origin/CORS policies and redirect URLs?
26. Why must you never disable `Secure` cookies or CSRF when troubleshooting HSTS?
27. What is the goal of a negative ingress test sending `X-Forwarded-Proto: http` over public HTTPS?
28. If a backend exposed directly to the Internet trusts client forwarded headers, what risks outweigh a missing HSTS header?
29. Why are `curl -I` or local HTTP insufficient to conclude production HSTS is working?
30. Which tests must pass before declaring an HSTS fix complete across Servlet, WebFlux, CDN, and proxies?

## 43. Key Takeaways

**HSTS missing behind a reverse proxy usually stems from a mismatch between public HTTPS and upstream HTTP.** In Servlet, Spring Security's `HstsHeaderWriter` normally emits STS only when requests are detected as secure. When a proxy terminates TLS and forwards HTTP to the backend without properly trusted `Forwarded`/`X-Forwarded-Proto` handling, `request.isSecure()` stays false and HSTS is skipped — even when other security headers appear.

Two valid architectures exist: **Spring-owned HSTS** with trustworthy forwarded processing, or **edge-owned HSTS** on public HTTPS responses. In both, enforce the trust boundary, sanitize client-supplied headers, block direct backend proxy bypass, and ensure browsers receive a valid HSTS policy. For Reactive/WebFlux, use `ForwardedHeaderTransformer`, `ServerHttpSecurity`, and `SecurityWebFilterChain` rather than copying Servlet filters.

**Diagnose along the chain:** public HTTPS response → response generator → matching security chain and header writer → app-perceived scheme → proxy forwarding metadata → final STS at the edge → tests across login, redirects, static assets, error pages, and multiple nodes. Never mistake `max-age=0` for an active policy, and never add `includeSubDomains`/`preload` before auditing TLS across all subdomains.

Within `SPRING_SECURITY_HTTP_PROTECTION`, a fix is only complete when HSTS works on public HTTPS **while preserving** Secure/HttpOnly cookies, authentication, authorization, CSRF, CORS, CSP, the HTTP firewall, and session protection. The goal is not merely adding a header for a scanner, but keeping browsers securely connected to the right host inside a trustworthy proxy architecture.
