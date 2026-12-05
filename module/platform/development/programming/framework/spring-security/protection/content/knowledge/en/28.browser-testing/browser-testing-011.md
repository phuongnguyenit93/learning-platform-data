# Verifying Proxies, CDNs, and the Headers the Browser Actually Receives

## 1. Why Can a Valid Spring Security Configuration Still Enforce Wrong Protections in the Browser?

In a production system, HTTP responses rarely travel directly from the Spring Security application to the browser. They may pass through an API gateway, reverse proxy, WAF, load balancer, CDN, and caching layers. Each layer can **add, strip, override, normalize, or cache headers**. Therefore, a `MockMvc` test showing a valid `Content-Security-Policy` (CSP) on the server is not enough to prove that the policy end users receive is also right.

For example, the page `https://app.example.test/account` is returned by the application with:

```http
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'self'; script-src 'self'
Strict-Transport-Security: max-age=31536000
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

At the system edge, a CDN might mistakenly cache a user-specific page, a proxy might replace `Content-Security-Policy` with another policy, or the browser might only receive a redirect response without HSTS because header injection was configured at the wrong stage. In such cases, **the final evidence lies in the actual response processed by the browser** and in the behavior that policy produces.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, this topic connects directly to CSRF, CORS, HSTS, CSP, security headers, HTTP firewall, cookies/sessions, and both Servlet and Reactive testing. The goal is not merely reading a single header line, but proving that the entire response chain still protects properly across the requests, accounts, origins, cache states, and network paths that must be supported.

### Learning Objectives

After this lesson, learners will be able to:

1. Map the path of a response from Spring Security through a proxy/CDN to the browser, identifying where headers can change.
2. Compare **application headers**, **edge headers**, and **headers used by the browser**, including redirects, caches, and Service Workers.
3. Diagnose missing or duplicated CSP, HSTS, CORS, `Set-Cookie`, `Cache-Control`, and cross-origin isolation headers.
4. Build tests using DevTools, `curl`, `MockMvc`/`WebTestClient`, and Playwright for different scenarios.
5. Verify trust boundaries for forwarded headers when a reverse proxy terminates TLS, as well as the risk of CDNs caching responses containing private information.

## 2. Stages That Affect an HTTP Response

```mermaid
flowchart LR
    A["Spring Security / application"] --> B["Reverse proxy / API gateway"]
    B --> C["Load balancer / WAF / CDN"]
    C --> D["Browser: HTTP cache / Service Worker"]
    D --> E["Web page: CSP, CORS, cookies, JS runtime"]
    A -. "Logs, MockMvc / WebTestClient" .-> O["Origin evidence"]
    C -. "Edge logs, external curl" .-> P["Edge evidence"]
    D -. "DevTools, Playwright" .-> Q["Browser evidence"]
```

This diagram is conceptual: the ordering among WAF, gateway, load balancer, and CDN varies by infrastructure. There may be multiple proxies or two CDN layers. What matters is identifying **where TLS terminates**, **where caching happens**, **where headers are added**, and **where requests are authenticated**.

| Stage | What can change? | Appropriate evidence source |
| --- | --- | --- |
| Spring Security Servlet/Reactive | Default and configured headers, CORS, CSRF, session/cookies, login/logout redirects | `MockMvc`, `WebTestClient`, application logs, direct response inspection |
| Reverse proxy | Modify `Host`, scheme via `Forwarded`/`X-Forwarded-*`, add/remove headers, rewrite redirect `Location`, handle errors | Proxy configuration/logs; requests to the backend port from a trusted network |
| CDN/WAF | Cache responses, vary by header/cookie, inject security headers, generate 403/429/503 or 301/302 responses | Edge response, `Age`, `Via`, cache diagnostic headers, and CDN logs |
| Browser network stack | Follow redirects, CORS, mixed content, HSTS, cookie policy, 304/cache | DevTools Network/Security/Application, Playwright request/response |
| Service Worker or page runtime | Return responses from cache or synthesize responses, intercept `fetch`, alter UI even when the server denied | DevTools Application → Service Workers, runtime logs, browser tests |

**Three concepts to distinguish:**

- **Configured headers:** the intended values in source code, properties, or CDN policies.
- **Headers transmitted over the wire:** the values after traversing intermediary tiers, potentially present across multiple responses in a redirect chain.
- **Effective policy in the browser:** what the browser enforces after merging multiple headers, caches, cookies, and per-API restrictions.

Not every header follows "last-line wins" overriding. For instance, multiple enforced CSP policies can **apply simultaneously**, making content more restricted; whereas multiple `Access-Control-Allow-Origin` headers with different values usually cause CORS to fail. Therefore, when seeing duplicate headers, do not assume they are all handled by one single rule.

## 3. Building a Test Matrix Before Measuring

Record at least the following dimensions for **an important endpoint**:

| Dimension | Variants to include | Why does it matter? |
| --- | --- | --- |
| Environment | Local, staging through edge, production through edge | Origin releases may be identical while proxy/CDN rules differ. |
| Request type | `GET` HTML, `POST` form/API, `OPTIONS` preflight, `HEAD` if used | Routing/caching and the security chain may depend on the HTTP method. |
| Identity | Anonymous, authenticated user A, authenticated user B | Detects cache leakage across sessions and different redirect flows. |
| Response type | 200, 204, 301/302, 304, 401, 403, 404, 5xx | Proxies can generate error pages that bypass the security filter chain. |
| Caller origin | Same-origin, allowed frontend origin, disallowed origin | CORS, CSRF, cookies, and policies vary by origin. |
| Cache | First request, cache hit, cache miss, revalidation, after purge | Headers on a cache hit can differ from a fresh response from the origin. |
| Browser | Chromium and the engines you genuinely need to support | Support for cookies, CSP, COEP, and how headers are displayed can differ. |
| Infrastructure | POP/region, CDN on/off if a safe test path exists | Helps distinguish edge issues from application bugs. |

For each test case, record the **full URL, method, status, timestamp, request ID, host, redirect path, response headers, and browser outcome**. Avoid recording raw tokens, session cookies, CSRF tokens, or personal data in logs, HAR files, or test reports. When sharing a HAR file, strip sensitive values first.

A useful test record should clearly answer: "Which **response** am I measuring?" For example, a `GET /account` request may return `302 /login` and then `200 /login`. If you only look at the headers of the final login page, it is very easy to miss headers on the 302 or cookies/redirects rewritten by a proxy.

## 4. Reading the Response the Browser Actually Receives

### 4.1. DevTools: reading the right request and cache state

Practical workflow in the target browser:

1. Open DevTools → **Network**; enable **Preserve log** to keep the redirect chain. Enable **Disable cache** when testing a fresh response directly, then **turn it back off** to inspect cache hits and revalidation.
2. Reload the page using the production/staging URL **through the exact domain and TLS termination** used in reality. Select the request with **Type = document** to read the HTML's CSP, HSTS, COOP, and COEP.
3. Open **Headers → Response Headers** to inspect the headers that reached the browser; cross-check **Status Code**, **Request URL**, **Request Headers**, and **Remote Address** when the browser provides them.
4. Inspect every 301/302/307/308 request, not just the final HTML page; record `Location`, `Set-Cookie`, and headers at each hop.
5. Watch for **from memory cache**, **from disk cache**, **ServiceWorker**, or **304** indicators. A response displayed on screen might not have come from the origin during the current load.
6. Check **Console** to verify whether the browser blocked scripts, styles, frames, CORS, or cookies; and check **Application → Cookies / Service Workers** to see which cookies were actually stored.
7. Repeat with a different account and cache state. Before concluding a header is missing, confirm you selected **the right response** first.

Note on `304 Not Modified`: the browser may combine metadata from the 304 with a **previously stored 200 response** according to HTTP caching rules. Do not look only at the current 304 and infer all headers of the used resource. Check the initial 200 response, cached values, and post-revalidation behavior; test in a clean profile or after clearing the cache.

When a page uses a Service Worker, its script can serve responses from cache or custom logic. Test both with the Service Worker controlling the page and with Service Worker bypassed in DevTools, if business logic allows. **Disable cache** in the Network tab does not fully replace inspecting Service Worker Cache Storage.

### 4.2. HTTP clients are supporting evidence, not a browser replacement

From a machine that can reach the endpoint, for example:

```bash
# View response headers and preserve all redirects
curl --silent --show-error --location \
  --dump-header headers.txt \
  --output /dev/null \
  https://app.example.test/account

# Inspect an OPTIONS preflight request with an explicit origin
curl --silent --show-error --include \
  --request OPTIONS https://api.example.test/api/profile \
  --header "Origin: https://app.example.test" \
  --header "Access-Control-Request-Method: GET"
```

These are illustrative commands for a POSIX shell; adjust path syntax and line continuations if using PowerShell. Never put production cookies/sessions/tokens into a command saved in shell history; use test accounts and appropriate secret storage.

When using `curl`, keep in mind:

- `curl -I` sends **HEAD**, which may follow a different route or CDN rule than `GET`; compare against GET when debugging HTML pages.
- `curl --location` follows redirects and prints responses per hop, but it does not fully simulate a browser's cookie jar, Service Worker, CORS, or CSP.
- CORS is a policy enforced by **the browser**; an HTTP client can read a response even when frontend JavaScript is blocked by CORS.
- Results can vary by `User-Agent`, `Accept-Encoding`, `Origin`, `Cookie`, `Sec-Fetch-*`, geo/POP, and cache status.
- A direct-to-origin test path, if permitted in an internal environment, can help isolate faults; it is **not** evidence for the headers received on the production domain through a CDN.

### 4.3. Comparing three layers with a consistent template

Example diagnostic table for `GET /account`:

| Header | Origin (integration test) | Edge (HTTP client via CDN) | Browser (document request) | Assessment |
| --- | --- | --- | --- | --- |
| `Content-Security-Policy` | Has `script-src 'self'` | Has two policies | Both policies enforced | Scripts may be blocked further; check CDN header injection. |
| `Strict-Transport-Security` | Present on HTTPS | Missing on initial 302 | Browser receives on final 200 | Check all HTTPS responses and redirect policies. |
| `Cache-Control` | `private, no-store` | Replaced with `public, max-age=600` | 200 from edge cache | Risk of caching user-specific data; must fix immediately. |
| `Set-Cookie` | Correct `Secure; HttpOnly` | Present, but `Path` changed | Browser rejects/stores wrong scope | Check cookie rewriting and the Application tab. |
| `Access-Control-Allow-Origin` | Returns allowed origin | Cache retains another origin's value | Browser blocks CORS | Check cache key, `Vary: Origin`, and edge logic. |

This table is an **illustrative scenario**, not reflective of any real system. Reading it from left to right helps pinpoint the first stage where divergence occurs.

## 5. HSTS and HTTPS: Diagnosing TLS Termination Issues

### 5.1. Browsers only accept HSTS over trusted HTTPS

Example header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

HSTS instructs the browser to connect only over HTTPS to the host that issued the policy for the specified duration. The `includeSubDomains` directive affects subdomains; enable it only after verifying that all relevant subdomains support HTTPS properly. `preload` is a broad, long-term commitment that requires a separate review process before submitting to browser preload lists.

A page that sends HSTS only over HTTP does not establish HSTS protection. Once the browser remembers an HSTS policy, HTTP requests can be upgraded internally to HTTPS, which DevTools sometimes shows as an internal redirect; that is not necessarily a server-generated `301`. Test with a fresh profile if you need to separate cached policy from the response header just received.

### 5.2. Reverse proxy terminates TLS, Spring sees HTTP

A common topology:

```text
Browser --HTTPS--> CDN/load balancer --internal HTTP--> Spring Boot
```

If the application sees the request as `http` and is not configured to process forwarded headers from a trusted proxy, it may:

- Omit HSTS when Spring Security only writes the header for a **secure request**.
- Generate `Location: http://...` redirects instead of HTTPS, causing redirect loops or mixed content.
- Put the wrong scheme in absolute URLs affecting OAuth/OIDC callbacks, cookies, or post-login redirects.
- Report `request.isSecure() == false` even though the browser used HTTPS.

Spring Boot can be configured to process forwarded headers, depending on infrastructure and servlet/reactive stack:

```properties
# Example when the application sits behind a trusted reverse proxy that normalizes headers:
server.forward-headers-strategy=framework
```

In Servlet stacks, Spring provides `ForwardedHeaderFilter`; in WebFlux, `ForwardedHeaderTransformer`. Depending on the container, `server.forward-headers-strategy=native` is also an option when supported by the platform. **Never blindly trust** `Forwarded` or `X-Forwarded-Proto` values coming from the Internet. The edge proxy must strip client-supplied values and set the actual external scheme/host/port; the origin should accept inbound traffic only from trusted proxies.

If there is a multi-hop chain such as CDN → proxy → Spring, `X-Forwarded-Proto` must reflect the scheme **of the external request** within a controlled trust chain. Having the final proxy overwrite `X-Forwarded-Proto: http` simply because the connection from the CDN to that proxy used HTTP can produce the wrong result.

**Test:** request the page via the HTTPS domain, inspect `Strict-Transport-Security` on the browser response; check redirect `Location` headers; in test environments, verify the backend's secure-request awareness and forwarded headers after the proxy. Do not work around this by attaching `Strict-Transport-Security` to every plain HTTP response.

## 6. CSP, X-Frame-Options, and Defensive Headers: Who Writes the Final Value?

### 6.1. Default headers vs. headers you must configure yourself

Spring Security typically provides sensible default headers for Servlet and Reactive apps, such as `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control`, and HSTS on HTTPS. **CSP is not a default policy that can be auto-inferred for every application**: the engineering team must define and test valid sources for scripts, styles, and frames.

Example HTML document headers:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
```

These headers are examples only. If a page uses inline scripts, a separate CDN, OAuth popups, iframes, or cross-origin fonts, CSP must be designed around actual resources; do not broadly open `unsafe-inline` or `*` just to silence Console errors.

### 6.2. Adding CSP twice does not mean the second replaces the first

Suppose the application sends:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' https://cdn.example.test
```

And the CDN also injects:

```http
Content-Security-Policy: default-src 'none'; script-src 'self'
```

The browser can enforce **both policies**. Scripts from `cdn.example.test` permitted by the application are still rejected by the CDN's policy. Investigation must inspect the full list of headers and their actual values, not just a single row in one display view.

Similarly, CSP `frame-ancestors` on the **embedded page** and `X-Frame-Options` can govern whether iframe rendering is allowed; meanwhile `frame-src` on the **embedding page** governs which iframe origins may be loaded. If the edge injects `X-Frame-Options: DENY` on an endpoint meant to be embedded, it can break integration even if the application already configured an appropriate `frame-ancestors` directive.

The `Content-Security-Policy-Report-Only` header lets you observe violations without enforcing them, which is useful when rolling out a new policy through a CDN. Do not treat the presence of a report-only header alone as proof that the application blocks dangerous sources.

### 6.3. COOP, COEP, and CORP can also break at the edge

A document requiring cross-origin isolation typically needs a compatible combination such as:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In the browser, check:

```javascript
({
  secureContext: window.isSecureContext,
  crossOriginIsolated: window.crossOriginIsolated
})
```

If the CDN injects only COOP without COEP, the page generally will not achieve `crossOriginIsolated === true`. If `COEP: require-corp` is injected unexpectedly, third-party images, fonts, scripts, or iframes may be blocked due to missing CORS/CORP headers. If `COOP: same-origin` is applied to a popup-based login route, the `window.opener` reference may be severed. Policies should be scoped by **response type and route**, and verified in a real browser.

## 7. CORS and CDN Caching: A Header Valid for Origin A Can Break Origin B

### 7.1. The allowed origin must match the request

Suppose a SPA at `https://app.example.test` calls an API at `https://api.example.test`. The two are different origins, even though they may be same-site. The API response might return:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

For credentialed cross-origin `fetch` requests, the browser requires `Access-Control-Allow-Origin` to be a **specific origin**, not `*`; `Access-Control-Allow-Credentials: true` and credential/cookie settings must also align. Preflight requests additionally require checking allowed methods, allowed headers, and `OPTIONS` caching behavior.

CORS does not authenticate users and does not replace CSRF protection. If the browser automatically sends a session cookie, the application still needs CSRF verification for state-changing operations under its chosen protection model.

### 7.2. CDN accidentally caching the wrong CORS variant

A common incident:

1. A request from `https://app.example.test` to `/api/catalog` receives `Access-Control-Allow-Origin: https://app.example.test` from the server.
2. The CDN caches the response keyed only by URL without distinguishing `Origin`.
3. A request from another origin receives the same cached header; the second origin's browser sees a mismatch and blocks JavaScript from reading the response.

If the server varies ACAO by `Origin`, the response needs `Vary: Origin` for proper HTTP semantics, and the CDN configuration must **actually include that variance in the cache key or bypass caching**. Never assume every CDN honors `Vary: Origin` automatically. Also watch preflight variation by `Access-Control-Request-Method` and `Access-Control-Request-Headers` when systems or caches must distinguish them.

Never "fix" this by reflecting arbitrary unvalidated `Origin` headers alongside `Access-Control-Allow-Credentials: true`. Maintain an explicit allowlist of trusted origins and enforce authorization on the server.

### 7.3. Spring Security Servlet: integrating CORS before authorization

Illustrative bean configuration for an API called by an allowed frontend:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ApiCorsSecurityConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.test"));
        config.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        config.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated());
        return http.build();
    }
}
```

This is a sample for Servlet applications; business endpoints, form login, CSRF repositories, and authentication mechanisms must be configured according to the project. `http.cors(...)` coordinates preflight handling so valid `OPTIONS` requests are not rejected by authentication filters before CORS is processed. Do not disable CSRF just to make cross-origin `POST` requests work.

With Spring Security WebFlux, use the corresponding CORS configuration in `ServerHttpSecurity.cors(...)` and `CorsConfigurationSource`/WebFlux layers; edge policies still require verification just like Servlet apps. If the architecture already has gateway-level CORS handling, standardize on a single responsible tier rather than letting both gateway and application emit conflicting ACAO headers.

## 8. Cookies, Sessions, and CSRF When Responses Traverse a Proxy

### 8.1. Set-Cookie is a special header

A login response can emit multiple separate `Set-Cookie` headers:

```http
Set-Cookie: JSESSIONID=abc; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: APP_THEME=dark; Path=/; Secure; HttpOnly; SameSite=Lax
```

Do not fold multiple `Set-Cookie` headers into a single comma-separated line. Cookies can contain expiration date attributes with commas, and HTTP treats `Set-Cookie` as a special case. Inspect each header individually in Network and check the resulting cookie jar in Application.

Proxies may rewrite `Domain` or `Path`, strip `Secure`, inject load-balancer cookies, or alter redirects. These settings affect whether the browser sends cookies after login/logout and whether cookies reach the intended origin. When TLS terminates at the edge, a backend misunderstanding the scheme can also affect generated URLs and cookie attributes.

The browser may **reject `Set-Cookie`** even when Network shows the server sent it: a cookie with `SameSite=None` missing `Secure`, an invalid domain, blocked third-party context, or other browser security policies. Nor can frontend JavaScript freely read `Set-Cookie` via `fetch`: it is a forbidden response-header name.

### 8.2. What to verify after login and logout

| Flow | Responses to observe | Browser behavior to verify |
| --- | --- | --- |
| `GET /login` | CSP, cache, HSTS, CSRF cookie if used | Form receives a valid token; HTML is not cached improperly. |
| `POST /login` | 302/303, `Location`, `Set-Cookie`, HSTS over HTTPS | Post-login session ID is valid; cookies carry appropriate attributes. |
| `GET /account` | `Cache-Control`, `Vary`, CSP, security headers | User A does not see User B's HTML via cache or back navigation. |
| `POST /logout` | Redirect/status, expired cookies, `Clear-Site-Data` if configured | Old session can no longer authenticate; cookies and client data are cleared per policy. |
| `POST /api/update` from allowed frontend | Preflight (if applicable), CORS, CSRF, status | Valid request succeeds; missing CSRF is rejected when CSRF protection requires it. |

In particular, after logout a user might still see an old page via browser history/DOM or HTTP cache even though the server session was invalidated. **Do not evaluate logout solely by seeing cookies disappear or the UI navigate**: replay the old credentials against a protected endpoint in a test environment and confirm it is rejected.

### 8.3. Caching authenticated content: a high-priority risk

An HTML or API response containing user-specific data usually needs to prevent shared caches from storing and replaying it, for example:

```http
Cache-Control: private, no-store
```

`no-store` instructs caches not to store the response; `private` restricts caching to private caches and forbids shared caches from storing it. However, if a CDN has a "cache everything" rule that ignores origin headers or uses an improper cache key, other users may receive private content. That is a severe bug even if all CSP/HSTS headers are present.

Real-world testing should:

1. Sign in as User A, load the private page, and identify a non-sensitive synthetic marker specific to A.
2. Sign in as User B in a separate browser context and load the same URL through the same edge.
3. Compare body/status/headers; zero leakage of A's data to B or anonymous callers is acceptable.
4. Repeat across cache hit, cache miss, and 304 if the endpoint uses conditional caching.
5. Cross-check cache-key configuration and bypass rules based on `Cookie`/`Authorization`, along with the headers actually received. Do not rely on `Vary: Cookie` alone as the sole safeguard for private data.

For versioned static assets containing no personal data, `public, max-age=...` or `immutable` may be appropriate. Do not mechanically apply `no-store` to every image, font, and JS file, as that sacrifices CDN efficiency without improving protection for private data.

## 9. Responses That Bypass the Application Still Need Headers

Some responses are generated by the edge before a request ever reaches Spring Security:

- HTTP → HTTPS redirects (301/308), canonical host redirects.
- 403 from WAF or rate limiting; 404/5xx from proxy when the origin is down.
- CDN cache hits, stale content served during origin outages.
- Redirects to an Identity Provider, or error pages authored by a gateway.
- Edge 304/revalidation responses, assets served from static cache.

For each response, determine which headers **must** appear based on its role. For instance, HSTS only takes effect when received over HTTPS; edge-generated HTML error documents may need CSP to protect error pages; CORS must be accurate when API preflights or responses are served by the edge; cache headers must prevent storing sensitive details. There is no single identical header list for every resource type and every status code.

Cases where the CDN alters `Content-Type` or adds `X-Content-Type-Options: nosniff` can cause browsers to block scripts or styles if the MIME type is wrong. When a resource fails to load, inspect the MIME type on **the response received by the browser**, not just origin object metadata.

With per-request nonce-based `Content-Security-Policy`, never cache or mix **HTML containing a nonce** with a CSP header from another request. The nonce inside the HTML and the CSP header must match on the same response. If HTML is cached across multiple loads, design caching and nonce handling appropriately; a long-lived reused nonce undermines injection defense.

## 10. Workflow to Compare Origin → Proxy/CDN → Browser

### Step 1: Pick one simple probe and one authenticated probe

Include:

- A public HTML page with deterministic headers to measure CSP/HSTS/XFO.
- A small public API to measure CORS by `Origin` and preflight behavior.
- A session-protected page/API to measure `Set-Cookie`, `Cache-Control`, CSRF, and shared-cache exposure.

Avoid putting real tokens or personal data on diagnostic pages. In test environments, a non-sensitive request ID can be added for log correlation.

### Step 2: Establish a baseline at the application

Run Servlet `MockMvc` or Reactive `WebTestClient` tests confirming the headers emitted by Spring Security under your specific configuration. Servlet example with a public endpoint:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;

// In a test class integrating MockMvc with Spring Security,
// endpoint /public/header-check returns 200:
@Test
void servletResponseHasSecurityHeaders() throws Exception {
    mvc.perform(get("/public/header-check").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().exists("X-Frame-Options"))
        .andExpect(header().exists("Strict-Transport-Security"));
}
```

This test assumes security headers follow your active policy and `mvc` is initialized. `secure(true)` simulates a request treated as HTTPS; **real** HTTPS at the edge must still be verified in another check. If the application intentionally disables a header because an alternative policy is in place, assert the expected value rather than forcing an inapplicable default.

With WebFlux, an equivalent check looks like:

```java
// In a test class with WebTestClient client wired with Spring Security:
client.get()
    .uri("/public/header-check")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Content-Type-Options", "nosniff");
```

The WebFlux test verifies the Reactive application's response; it does not replace testing through the proxy/CDN.

### Step 3: Call through the edge and find the first difference

Use an HTTP client from a test network through the **domain users actually access**, preserving redirects and logging headers. If a direct-to-origin path is permitted, compare only after supplying matching Host/TLS semantics. Note that hitting an origin directly may lack the same forwarded-header processing and some redirects will differ; that is an expected difference to explain, not automatically a bug.

At the CDN, inspect these sources of variation:

| Issue | What to check |
| --- | --- |
| Missing header | Header-removal/override rules, stale cached object, CDN-generated response |
| Duplicate headers | Both application and edge adding CSP/CORS/HSTS; how the browser interprets each |
| Header varies with cache | Cache key, TTL, `Vary`, auth/cookie bypass, purge/invalidation |
| Redirect points to wrong origin | Host rewrite, `X-Forwarded-Proto`, canonical domain, OAuth callback |
| 200 and 304 differ in metadata | ETag/Last-Modified, initial cached 200, header updates on revalidation |
| POPs return different results | Unsynchronized rule rollout, phased deployment, regional configuration |
| Failure affects only User B | Session, cookie scope, CDN vary, WAF rule, authorization |

### Step 4: Verify in the browser with real behavior

For example: if CSP includes `frame-ancestors 'none'`, try framing the page from another origin and expect the browser to block it. If CORS only permits `https://app.example.test`, run `fetch` from that origin and from another origin rather than just reading `Access-Control-Allow-Origin`. If HSTS is enabled, test in a fresh profile and inspect actual HTTPS responses. If `Clear-Site-Data` is sent on logout, verify browser state afterward rather than merely asserting the header.

This is the line between **headers sent** and **policies enforced**.

## 11. Automated Testing with Playwright

Playwright runs inside a real browser, making it suitable for verifying edge responses and SOP/CORS/CSP/cookie behavior. The snippets below are TypeScript examples using `@playwright/test`, assuming a working HTTPS environment, endpoints, and test accounts. Paths, CSP directives, and cookie names must be adapted to your project policy; do not treat these snippets as already-executed tests.

### 11.1. Inspecting headers on the final document

```typescript
import { test, expect } from "@playwright/test";

const APP = "https://app.example.test";

test("public document receives expected security headers at the edge", async ({ page }) => {
  const response = await page.goto(APP + "/public/header-check", {
    waitUntil: "domcontentloaded",
  });
  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);

  const headers = response!.headers();
  expect(headers["x-content-type-options"]).toBe("nosniff");
  expect(headers["strict-transport-security"]).toMatch(/max-age=\d+/);
  expect(headers["content-security-policy"]).toContain("default-src");
  expect(headers["cache-control"]).toBeDefined();

  // On the live page, ensure CSP does not accidentally block legitimate content.
  await expect(page.locator("main")).toBeVisible();
});
```

`response.headers()` captures the headers of the selected page response, whereas `page.goto()` usually returns the final navigation response after redirects. To check HSTS or cookies on the **initial redirect**, capture the entire request/response chain rather than only the final response.

### 11.2. Capturing every response in a redirect chain

```typescript
import { test, expect } from "@playwright/test";

test("record redirects and headers at each hop", async ({ page }) => {
  const observed: Array<{
    url: string;
    status: number;
    location?: string;
    hsts?: string;
    cacheControl?: string;
  }> = [];

  page.on("response", async (response) => {
    if (!response.url().startsWith("https://app.example.test/")) return;
    const h = response.headers();
    observed.push({
      url: response.url(),
      status: response.status(),
      location: h["location"],
      hsts: h["strict-transport-security"],
      cacheControl: h["cache-control"],
    });
  });

  await page.goto("https://app.example.test/account");
  expect(observed.length).toBeGreaterThan(0);
  // Attach observed to the test report if the test fails.
});
```

This pattern only captures responses from the application host, excluding responses from an IdP or other subdomains. If you need the full chain, broaden the URL filter carefully and scrub sensitive data from reports.

To inspect the exact redirect chain of one specific navigation, walk backwards from `response.request().redirectedFrom()` on the completed request. In critical tests, identify **which response must carry which header** and assert each hop rather than merely checking the response count.

### 11.3. Testing CORS in a real browser, not just an HTTP client

```typescript
import { test, expect } from "@playwright/test";

test("allowed frontend origin can read cross-origin API", async ({ page }) => {
  await page.goto("https://app.example.test/public/cors-test");

  const result = await page.evaluate(async () => {
    const response = await fetch("https://api.example.test/api/public/ping");
    return {
      status: response.status,
      text: await response.text(),
    };
  });

  expect(result.status).toBe(200);
  expect(result.text).toContain("pong");
});

test("disallowed origin cannot read API", async ({ page }) => {
  await page.goto("https://untrusted.example.net/cors-test");

  const blocked = await page.evaluate(async () => {
    try {
      await fetch("https://api.example.test/api/public/ping");
      return false;
    } catch {
      return true;
    }
  });
  expect(blocked).toBe(true);
});
```

The test fixture must guarantee that the simulated untrusted origin is not allowlisted, that the endpoint has deterministic output, and that no unrelated network failure occurs. This negative test confirms JavaScript **cannot read** the response; to confirm the reason is CORS, inspect Console/Network and try the same URL from an HTTP client to rule out connectivity issues.

For APIs using session cookies, add tests with `credentials: "include"` and verify CSRF, `SameSite`, `Secure`, ACAO/ACAC, and per-account authorization. Never use a public API as proof of credentialed CORS behavior.

### 11.4. Verifying private caching across two browser contexts

```typescript
import { test, expect } from "@playwright/test";

test("two sessions never receive each other's cached data", async ({ browser }) => {
  // storageState files are generated separately for User A and B by a real login fixture.
  const contextA = await browser.newContext({
    storageState: "auth-user-a.json",
  });
  const contextB = await browser.newContext({
    storageState: "auth-user-b.json",
  });
  try {
    const pageA = await contextA.newPage();
    const pageB = await contextB.newPage();
    const responseA = await pageA.goto(
      "https://app.example.test/account/cache-check"
    );
    const responseB = await pageB.goto(
      "https://app.example.test/account/cache-check"
    );

    expect(responseA?.status()).toBe(200);
    expect(responseB?.status()).toBe(200);
    expect(responseA?.headers()["cache-control"]).toMatch(/no-store/);
    expect(responseB?.headers()["cache-control"]).toMatch(/no-store/);

    await expect(pageA.getByTestId("account-marker")).toHaveText("user-a");
    await expect(pageB.getByTestId("account-marker")).toHaveText("user-b");
  } finally {
    await contextA.close();
    await contextB.close();
  }
});
```

Before use, `auth-user-a.json` and `auth-user-b.json` must be created by your secure test setup; storage state files can hold cookies and tokens, so **do not commit them to source control**. The fixture endpoint should return distinct synthetic markers containing no personal data. Also test anonymous access and cache hit/miss states to prove the CDN does not serve content across identities.

### 11.5. Capturing policy errors and inspecting stored cookies

```typescript
import { test, expect } from "@playwright/test";

test("login through edge stores cookies with Secure/HttpOnly", async ({
  page,
  context,
}) => {
  const consoleErrors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") {
      consoleErrors.push(message.text());
    }
  });

  await page.goto("https://app.example.test/login");
  // Perform test-account login here using the appropriate fixture.

  const cookies = await context.cookies("https://app.example.test");
  const session = cookies.find((cookie) => cookie.name === "JSESSIONID");
  // Assert after the fixture has completed authentication successfully:
  expect(session).toBeDefined();
  expect(session!.secure).toBe(true);
  expect(session!.httpOnly).toBe(true);

  // Attach consoleErrors to the report on functional failure;
  // do not rely on the exact wording of a single browser engine.
});
```

The snippet above is **only complete once the login steps are added** at the comment. It targets a Servlet session model using `JSESSIONID`; if the project uses another cookie name or stateless tokens, adjust expectations accordingly. `context.cookies()` reports cookies currently held by the browser, which differs from only reading `Set-Cookie` emitted by the server.

Do not assert the exact wording of full Console messages because phrasing differs by engine and version; use behavioral outcomes as the primary assertion, then use Console/Network to diagnose failures.

## 12. Practical Diagnostic Scenarios

### Scenario A: CSP works locally but breaks in production

**Observation:** `MockMvc` sees `script-src 'self' https://cdn.example.test`, yet the production browser blocks JavaScript from the CDN.

**Investigation:** inspect the document response in Network and check every `Content-Security-Policy` field. The CDN may be injecting an additional `script-src 'self'` policy, causing the browser to enforce both. Compare cache hits/misses, HTML pages across redirects, and CSP headers at each hop; if using nonces, check whether the HTML nonce and CSP header came from the same response.

**Resolution:** assign clear ownership of CSP to either the application or the edge, align policies per route, and test with report-only before enforcing. Do not reflexively add `unsafe-inline`.

### Scenario B: HSTS disappears behind a load balancer

**Observation:** over local HTTPS, HSTS is present; over production HTTPS, it is missing from the document.

**Investigation:** Spring Security may be receiving plain internal HTTP requests without recognizing HTTPS via trusted forwarded headers. Check the proxy chain, signs of redirects to HTTP, final headers, and edge policies; check HSTS on HTTPS responses rather than HTTP requests.

**Resolution:** fix trust boundaries for scheme/host at TLS termination, configure `server.forward-headers-strategy` appropriately, and retest against the real domain. Never trust client-supplied `X-Forwarded-Proto`.

### Scenario C: CORS fails only when changing environments or POPs

**Observation:** `fetch` succeeds from frontend origin A and fails from frontend B; or the same origin gets a different ACAO from one POP.

**Investigation:** the server varies ACAO by `Origin`, but the CDN caches by URL alone. Check `Vary: Origin`, cache keys, responses on cache hits, and `OPTIONS` preflights. If a response has two ACAO headers because both gateway and application added one, the browser may reject it as well.

**Resolution:** standardize which tier emits CORS, preserve the origin allowlist, partition cache keys properly or bypass cache. Retest in the browser across target POPs.

### Scenario D: Logout succeeds, yet another user's stale page appears

**Observation:** User B receives HTML containing User A's marker right after A visited, even though A's session logged out.

**Investigation:** prioritize checking shared CDN caching for private HTML/APIs and cache keys, not just `JSESSIONID`. Check `Cache-Control: private, no-store` at both origin and browser; check whether the edge has a "cache everything" rule, stale-response serving, or ignores `Cookie`.

**Resolution:** disable shared caching for personal data, fix cache rules and invalidation, and retest across two sessions plus anonymous requests. This is a high-priority data-leak bug.

### Scenario E: 200 OK returned, yet the browser still refuses to execute the resource

**Observation:** Network shows 200 for a script, image, or font, but Console reports it was blocked.

**Investigation:** 200 only proves the HTTP server returned the resource. The browser can reject it due to CSP, CORS, CORP/COEP, MIME `nosniff`, mixed content, or cookies. Read the response of the **resource** and the CSP/COEP of the **document**, not just API headers.

**Resolution:** fix the exact policy or resource configuration. Do not turn off CORS, CSP, or COEP site-wide when only one origin needs proper setup.

## 13. Pre-Production Checklist for CDN-Fronted Policies

| Category | Verification question | Evidence |
| --- | --- | --- |
| HTTPS/HSTS | Does the browser use HTTPS, redirect with the right scheme, and include HSTS on required HTTPS responses? | DevTools Security/Network, including all redirects |
| CSP/clickjacking | Does the final document have the right CSP and XFO/`frame-ancestors` with no conflicting duplicates? | Response headers; test blocked inline/script/frame cases |
| CORS | Are preflight, ACAO, ACAC, `Vary`, and cache keys accurate per origin? | API tests from at least two origins + browser fetch |
| Cookies/sessions | Are cookies stored with right `Secure`, `HttpOnly`, `SameSite`, Path/Domain; is the old session rejected after logout? | DevTools Application, safe request replay in tests |
| Caching | Are private HTML/APIs excluded from shared caches while static assets still cache appropriately? | Two users/browser contexts, cache hit/miss, edge logs |
| COOP/COEP/CORP | Do pages needing isolation reach `crossOriginIsolated`; do required popups/iframes still work? | Browser runtime and behavioral tests |
| Edge errors | Do WAF/CDN-generated 403/404/5xx pages have role-appropriate headers and leak no sensitive details? | Inspect edge-generated responses |
| Coverage across paths | Have cache hit/miss, POP/region, staging/production, and target browser engines been measured? | Result matrix with request IDs and timestamps |
| Operations | Who owns each header, are changes made at app or edge, and how are rollbacks and violation monitoring handled? | Deployment policy and post-release checks |

When testing uncovers a flaw, prioritize inspecting **the response the browser uses in the failing flow**, then trace backwards through the edge/proxy to Spring Security. Never infer from static configuration alone that a policy is in effect. For HTTP protections, the source of truth is **access control and browser behavior**, confirmed with tests across comparable layers.

### References

- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): default headers, HSTS, CSP, and Servlet policies.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding policies for WebFlux.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): configuring CORS before Spring Security and integrating `CorsConfigurationSource`.
- [Spring Boot — How-to Configure a Proxy Server](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server): forwarded headers and detecting scheme/host behind a proxy.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): `Cache-Control`, revalidation, shared/private caches.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): scope and browser handling of HSTS.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): multiple policies, report-only mode, and resource restrictions.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentialed requests, ACAO/ACAC.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): how browsers store/reject cookies, scope and security attributes.
- [Playwright — Network](https://playwright.dev/docs/network): observing requests/responses, network events, and browser testing.
