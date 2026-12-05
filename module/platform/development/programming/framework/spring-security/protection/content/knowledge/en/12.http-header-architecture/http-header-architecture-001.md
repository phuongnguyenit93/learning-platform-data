# Security Headers Sent by the Server and Enforced by the Browser

## 1. The Role of HTTP Security Headers in the Defense Architecture

Within the scope of **Spring Security HTTP Protection** (`SPRING_SECURITY_HTTP_PROTECTION`), an application must coordinate multiple protection layers: CSRF, CORS, HTTP security headers, Content Security Policy (CSP), HTTP Strict Transport Security (HSTS), HTTP firewall, and login session protection. **HTTP security headers** are a crucial layer because the server **declares the policy via the HTTP response**, while the browser **interprets and enforces that policy** when loading pages, embedding resources, navigating, or using browser APIs.

For example, the server returns `Content-Security-Policy: script-src 'self'`: the browser itself will refuse to execute scripts coming from disallowed sources. The server does not need to receive an additional request to make that decision. Conversely, an HTTP client that only fetches data like `curl` can display the header, but it does not fully simulate the browser's blocking behaviors.

**After this lesson, you should be able to:**

- Distinguish who **issues** the headers, who **enforces** them, and the limits of each side.
- Understand the purpose and side effects of `nosniff`, frame embedding protection, CSP, HSTS, referrer policy, browser API permissions, and caching.
- Identify the headers Spring Security provides by default versus policies that must be configured explicitly.
- Configure and verify headers on **Servlet** (`HttpSecurity`) and **Reactive/WebFlux** (`ServerHttpSecurity`).
- Diagnose issues caused by browsers, proxies/CDNs, multiple security filter chains, or conflicting policies.

### Flow of a Response

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Proxy / CDN (if any)
    participant S as Spring Application
    B->>P: GET https://app.example.test/account
    P->>S: Forward request
    Note over S: SecurityFilterChain (Servlet)<br/>or SecurityWebFilterChain (Reactive)
    S-->>P: Response + security headers
    P-->>B: Response reaches browser
    Note over B: Read and enforce CSP, HSTS,<br/>frame policy, permissions, ...
    B--xB: Block violating resources/actions
```

In practice, a reverse proxy or CDN may add, modify, or remove headers before the browser receives them. Therefore, you need to inspect **the final response from the public domain**, not just the Java configuration. With Servlet, Spring Security applies headers via the `HeaderWriter` mechanism in the filter chain; with WebFlux, headers are applied via the corresponding web filter chain. Whether a policy takes effect also depends on the resource type, browser support, and HTTPS context.

### An Illustrative Response

```http
HTTP/2 200 OK
Content-Type: text/html; charset=UTF-8
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cache-Control: no-cache, no-store, max-age=0, must-revalidate

<!doctype html>
<html lang="en">...</html>
```

This is a **combined configuration example**, not Spring Security's complete default header set. `Strict-Transport-Security` should only be recorded by the browser over a valid HTTPS connection. Different headers affect different things: `frame-ancestors`/`X-Frame-Options` controls whether the page *can be embedded*; `script-src` controls the script sources *the page is allowed to load*; `Permissions-Policy` restricts permission to use browser features.

## 2. Map of Headers and Risk Types

| Header / directive | Primary enforcer | Purpose | Key takeaway |
| --- | --- | --- | --- |
| `X-Content-Type-Options: nosniff` | Browser | Reduces MIME-type misinterpretation when loading certain resources, especially scripts/styles | The server must still return an accurate `Content-Type`. |
| `X-Frame-Options: DENY` or `SAMEORIGIN` | Browser | Reduces clickjacking risk when a page is embedded in a frame | `DENY` blocks even same-origin frames; `SAMEORIGIN` allows only same-origin framing. |
| CSP `frame-ancestors` | Browser | Restricts which origins may embed the page | More flexible than `X-Frame-Options`; does not fall back to `default-src`. |
| `Content-Security-Policy` (CSP) | Browser | Restricts sources for scripts, styles, images, connections, forms, frames, etc. | Helps mitigate XSS impact, does not replace input/output validation and escaping. |
| `Strict-Transport-Security` (HSTS) | Browser storing HSTS state | Requires HTTPS for future connections to the host | Sending the header over HTTP has no effect; `includeSubDomains` affects all subdomains. |
| `Referrer-Policy` | Browser | Limits URL information sent in `Referer` during navigations/requests | Not a server-side access control. |
| `Permissions-Policy` | Browser | Restricts camera, microphone, geolocation, and certain web features | Does not replace the browser's user permission prompt mechanism. |
| `Cache-Control`, `Pragma`, `Expires` | Browser and HTTP-compliant caches | Limits storing sensitive content after logout | Separate caching rules can be configured for public static assets. |
| `X-XSS-Protection: 0` | Legacy browsers that still recognize the header | Disables legacy XSS Auditor mechanisms that have side effects | Not a modern XSS defense; use CSP and safe data handling instead. |

**Related concepts with different responsibilities:**

- `Access-Control-Allow-Origin` and other `Access-Control-*` headers are **response headers for CORS**: browsers use them to decide whether JavaScript from another origin may read the response. CORS does not authenticate user identity, does not prevent requests from being sent in all cases, and does not replace CSRF protection.
- `Set-Cookie: ...; Secure; HttpOnly; SameSite=...` controls cookie/session attributes; it is also a response header, but it is configured through session/cookie management and related infrastructure, which is not the same as enabling CSP or `headers(...)`.
- Headers such as `Cross-Origin-Opener-Policy` (COOP), `Cross-Origin-Embedder-Policy` (COEP), and `Cross-Origin-Resource-Policy` (CORP) support cross-origin isolation/resource control in applications that need them; misconfiguring them can break OAuth popups, CDN libraries, or embedded resources. They should be designed specifically rather than applied rigidly to every page.

## 3. Spring Security Default Headers: The Baseline Before Customization

According to the Spring Security documentation, the default set of HTTP response security headers typically includes:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Frame-Options: DENY
X-XSS-Protection: 0
```

**Reading this default set accurately:**

1. Spring Security only adds **HSTS for HTTPS requests**. If you test with `http://localhost:8080`, not seeing HSTS does not mean the configuration is broken.
2. Spring Security **does not add CSP automatically** because it cannot guess an application's valid resource origins. In Servlet, `Referrer-Policy` and `Permissions-Policy` are also not automatically applied with an application-specific policy; you must evaluate your needs and add them. Some defaults and customization APIs between Servlet and Reactive differ across versions: always check the documentation for the exact stack/version before asserting the behavior of a specific header.
3. If the application sets `Cache-Control` on a response itself, Spring Security has a mechanism to yield so appropriate resources can be cached; do not assume every response is forced to use `no-store`.
4. The presence of a header only proves that **the server sends** the policy. You must test in a browser to prove that **the browser enforces** the policy.

You should not call `.headers(headers -> headers.disable())` or `http.headers().disable()` just to fix a single isolated issue: doing so can disable multiple protective defaults at once. Fix the specific conflicting directive after identifying the exact root cause.

## 4. Enforcement Mechanisms and Key Scenarios

### 4.1. `nosniff`: Data Types Must Match Usage

Suppose an HTML page loads `/assets/app.js`, but the endpoint returns `Content-Type: text/plain` with JavaScript-like content. When `X-Content-Type-Options: nosniff` is applied, the browser may refuse to execute that script resource because the MIME type does not match. This is a useful defensive behavior; the right fix is to return `Content-Type: text/javascript` or a valid JavaScript MIME type, not to disable `nosniff` to hide a server bug.

`nosniff` does not sanitize HTML content, does not check access permissions, and does not replace output escaping. It addresses a specific class of browser MIME-type sniffing/interpretation behaviors.

### 4.2. `X-Frame-Options` and `frame-ancestors`: Who Can Embed the Page?

An attacker can place a real payment page inside an `<iframe>` and overlay a deceptive UI so users click on unintended elements (**clickjacking**).

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
```

Both policies aim to prevent the page from being embedded. `X-Frame-Options: SAMEORIGIN` and `frame-ancestors 'self'` allow certain same-origin embedding cases; when specific partners need permission to embed, `frame-ancestors 'self' https://partner.example.test` expresses a more granular policy. **Do not use** `ALLOW-FROM`: this legacy directive is not consistently supported by modern browsers. On browsers supporting modern CSP, `frame-ancestors` takes precedence; keeping `X-Frame-Options` compatible and non-conflicting is a reasonable choice when embedding requirements are simple.

Clearly distinguish `frame-ancestors` (who may embed **your page**) from `frame-src` (where your page may load iframes **from**). `frame-ancestors` cannot be set effectively using a `<meta http-equiv="Content-Security-Policy">` tag; an actual HTTP response header is required.

### 4.3. CSP: Content Source Policy, Not an HTML Filter

Consider a policy for an application that only uses same-origin resources:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

| Directive | Meaning in the example | Common misconfiguration symptoms |
| --- | --- | --- |
| `default-src 'self'` | Defaults to allowing only same-origin resources for directive types with fallback | Image/style CDNs are blocked when not explicitly declared. |
| `script-src 'self'` | Allows scripts only from the same origin; inline scripts are typically blocked without an appropriate nonce/hash | SPAs, templates, or inline scripts stop running. |
| `object-src 'none'` | Disallows loading plugin content via `object`/`embed` | Legacy applications relying on plugins are affected. |
| `base-uri 'self'` | Restricts URLs allowed in the `<base>` tag | Templates setting a cross-origin `<base>` will be blocked. |
| `frame-ancestors 'none'` | Prevents any page from embedding this response | Legitimate iframe-embedded dashboard screens are also blocked. |
| `form-action 'self'` | Allows form submissions only to the same origin | Forms POSTing to a partner system are blocked unless allowed. |

For applications that need inline scripts, use a **freshly generated nonce per response** or a hash for static scripts when appropriate, and update templates accordingly. Adding `'unsafe-inline'` or allowing all hosts just to silence console errors typically weakens XSS mitigation. For SPAs, inventory `connect-src` for APIs/WebSockets, `img-src`, `font-src`, and the sources actually used. CSP works best when combined with output encoding/escaping, avoiding dangerous DOM sinks, and controlling templates and dependencies.

You can test a policy before enforcing it with:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'
```

**Report-Only** mode logs violations without blocking resources under that reporting policy. To collect centralized reports, you must configure the corresponding endpoint/Reporting API and minimize sensitive data in reports. Only after resolving legitimate violations should you switch to an enforcing `Content-Security-Policy`. Do not confuse CSP console messages with CORS errors or CSRF 403 errors.

### 4.4. HSTS: Browsers Remember HTTPS Requirements

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

When a browser receives this header over an **HTTPS connection with a trusted certificate**, it remembers that the host must be accessed over HTTPS for the `max-age` duration. On future visits, even if the user types `http://` in the URL, the browser can automatically upgrade to HTTPS before sending the request. HSTS does not fix certificate errors, does not encrypt HTTP connections that already occurred, and does not protect the very first visit to a host without stored HSTS state (unless it is preloaded).

`includeSubDomains` is only appropriate when **every subdomain** reliably serves HTTPS, including legacy domains and special environments; enabling it prematurely can make a system without HTTPS support inaccessible to users. `preload` is a separate deployment commitment with strict prerequisites and long-term impact, and should not be added just to make the header look stronger.

When SSL/TLS terminates at a load balancer, check scheme forwarding (`Forwarded`/`X-Forwarded-Proto`) and trusted proxy configuration according to your deployment architecture. If Spring only sees an internal HTTP connection, how the application detects HTTPS and where HSTS is emitted can affect the final header. Avoid trusting forwarded headers spoofed arbitrarily by clients.

### 4.5. Referrer, Browser Permissions, and Caching

```http
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cache-Control: no-store
```

- `Referrer-Policy` controls how much of the source URL the browser sends in `Referer`; `strict-origin-when-cross-origin` typically sends only the origin when navigating to a cross-origin HTTPS page and suppresses the referrer on security downgrades. Do not put secret tokens in URLs just because a policy is set.
- `Permissions-Policy` in the example instructs the browser not to grant camera, microphone, or geolocation capabilities to the document. Supported features and behavior depend on browser version; test actual feature behavior.
- `Cache-Control: no-store` is useful for sensitive responses. Conversely, fingerprinted static files like `app.abcd1234.js` should usually have appropriate long-term caching. Design caching per response type to maintain both security and performance.

## 5. Configuring Spring Security for Servlet

The following Java example uses Spring Security's **lambda DSL** to add CSP, `Referrer-Policy`, and `Permissions-Policy`, while retaining default headers such as `nosniff`, frame protection, and HSTS over HTTPS.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter.ReferrerPolicy;

@Configuration
@EnableWebSecurity
public class ServletHeaderSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; "
                    + "script-src 'self'; "
                    + "object-src 'none'; "
                    + "base-uri 'self'; "
                    + "frame-ancestors 'none'; "
                    + "form-action 'self'"
            ))
            .referrerPolicy(referrer -> referrer
                .policy(ReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN))
            .permissionsPolicy(permissions -> permissions
                .policy("camera=(), microphone=(), geolocation=()"))
        );

        // Merge this configuration into the SecurityFilterChain that manages
        // authentication, authorization, CSRF, CORS, and session for the application.
        return http.build();
    }
}
```

If the application already has a `SecurityFilterChain`, **add the `.headers(...)` block to the existing chain** instead of creating a new chain with the same request matching scope. Authentication, authorization, CSRF, session, and CORS must be configured according to application requirements; the snippet above focuses on illustrating header policies and does not represent a complete production security configuration.

To test CSP without actually blocking resources, change the CSP section to:

```java
.contentSecurityPolicy(csp -> csp
    .policyDirectives("default-src 'self'; script-src 'self'; object-src 'none'")
    .reportOnly())
```

This is a **replacement snippet inside the `.headers(...)` configuration**, not a standalone call outside `HttpSecurity`. After the observation period, switch back to an enforcing policy. If a legitimate page must be embedded by the same origin, update **both** `X-Frame-Options` and CSP `frame-ancestors` consistently; do not change only one header and leave the browser receiving two conflicting directives.

## 6. Configuring Spring Security for Reactive/WebFlux

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`, not `HttpSecurity`/Servlet filters. The following example enables CSP on Reactive responses:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveHeaderSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; "
                    + "script-src 'self'; "
                    + "object-src 'none'; "
                    + "base-uri 'self'; "
                    + "frame-ancestors 'none'"
            ))
        );

        // Keep/merge authorizeExchange, CSRF, CORS, session rules, etc.
        // of the existing SecurityWebFilterChain.
        return http.build();
    }
}
```

**Similarities:** both Servlet and Reactive emit **HTTP response headers** for the browser to enforce; CSP does not appear automatically unless declared. **Differences:** the DSL, filter chain type, and certain defaults can differ; do not copy `HttpSecurity` APIs directly onto `ServerHttpSecurity`. If multiple chains are running or a gateway is present, identify which chain actually handles the URL under test.

## 7. Verification: Header Presence and Policy Enforcement

### 7.1. Inspecting Responses Externally

```bash
# Inspect headers on the HTTPS domain (replace with your actual host)
curl -I https://app.example.test/account

# Compare with the local HTTP environment
curl -I http://localhost:8080/account
```

Verify that `X-Content-Type-Options`, `X-Frame-Options`, CSP, and `Referrer-Policy` match your intent. For HSTS, use HTTPS with a valid certificate to evaluate browser behavior; `curl -k` can **observe the header** in a self-signed environment, but it does not prove that a browser will trust and store the HSTS policy. `curl -I` sends a `HEAD` request; if the application handles `HEAD` differently from `GET`, use `curl -i` with `GET` or the Network panel to compare.

### 7.2. Automated Testing on Servlet with MockMvc

The following example assumes `/login` is served by the security chain under test; replace the path with an endpoint guaranteed to belong to that chain in your application. `spring-security-test` is needed if you use advanced security test utilities; the example below uses basic MockMvc matchers.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

@SpringBootTest
@AutoConfigureMockMvc
class HttpSecurityHeadersTest {

    @Autowired
    MockMvc mvc;

    @Test
    void httpsResponseCarriesSecurityHeaders() throws Exception {
        mvc.perform(get("/login").secure(true))
            .andExpect(header().string("X-Content-Type-Options", "nosniff"))
            .andExpect(header().string("X-Frame-Options", "DENY"))
            .andExpect(header().string("Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().string("Strict-Transport-Security",
                containsString("max-age=")));
    }

    @Test
    void plainHttpDoesNotAdvertiseHsts() throws Exception {
        mvc.perform(get("/login").secure(false))
            .andExpect(header().doesNotExist("Strict-Transport-Security"));
    }
}
```

`secure(true)` simulates an HTTPS request at the MockMvc layer, helping test the chain's HSTS emission condition. It does **not** verify real TLS or how a proxy implements forwarding headers. With WebFlux, use `WebTestClient` to assert header values on an endpoint routed through `SecurityWebFilterChain`; browser testing is still necessary for CSP/frame/HSTS.

### 7.3. Verifying Behavior in the Browser

1. Open **DevTools → Network**, reload the page, select the document request, and read **Response Headers**. Compare the actual response against the expected policy, including redirect responses and error pages.
2. Open **Console**: when a script, stylesheet, or connection is blocked by CSP, the browser typically reports the directive, URI, and reason. Test a page with an out-of-allowlist script to observe blocking, then fix the policy or legitimate resource source.
3. Create a test page on a different origin embedding the application page with `<iframe src="https://app.example.test/account">`. With `frame-ancestors 'none'`/`DENY`, the frame must be rejected. Test same-origin if `SAMEORIGIN` is required.
4. For HSTS, visit a valid HTTPS URL first, then try entering HTTP for that host and observe the upgrade. Do not use this test to evaluate production subdomains before controlling the rollout.
5. Test unauthenticated access and `403`/`404`/`500` errors (in a test environment): headers must reach responses within the protected scope to avoid exposing error pages missing policies because they went through a different chain.

## 8. Diagnosing Deployment Conflicts

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Console reports *Refused to execute inline script* | `script-src` disallows inline scripts; templates or libraries generate inline scripts | Use nonces/hashes and update templates; avoid granting `'unsafe-inline'`. |
| Legitimate page fails to render in an iframe | `X-Frame-Options: DENY` or `frame-ancestors 'none'` | Identify origins needing embedding; configure both policies consistently. |
| HSTS does not appear on `localhost` | Request is using HTTP; Spring only emits HSTS for HTTPS | Check HTTPS requests, reverse proxy, and scheme forwarding. |
| HSTS makes legacy subdomains inaccessible | `includeSubDomains` enabled while some subdomains lack valid TLS | Inventory subdomains before rollout; prepare HTTPS across the whole domain before expanding. |
| Scripts/fonts/CDNs blocked after enabling CSP | Allowlist lacks actually used origins; wrong `script-src`, `style-src`, `font-src`, `connect-src` | Read directives in console, inventory sources, test with Report-Only, then tighten policy. |
| Endpoint A has headers, endpoint B does not | Multiple `SecurityFilterChain`s, ignored paths, or gateway/proxy altering headers | Inspect which chain matches the request and the final response at the proxy/CDN. |
| CSP header appears multiple times | Both application and CDN set a policy | Inspect all policies; browsers enforce the intersection (most restrictive combination), not the most permissive policy. |
| Browser shows CORS error despite CSP being enabled | CORS lacks valid origin/method/headers or preflight misses the right chain | Check `OPTIONS`, CORS config, credentials, and `Access-Control-*`; CSP does not replace CORS. |
| POST returns `403 Forbidden` despite valid security headers | Missing/invalid CSRF token or insufficient authorization | Check CSRF, cookies, session, and authorization separately; CSP headers do not authorize POSTs. |
| Back button displays sensitive info or assets load slowly | Cache policy does not match response type, or proxy cache differs from browser cache | Use `no-store` for sensitive content, long-term caching with fingerprints for public assets. |

**Useful investigation order:** start with the request URL, scheme (HTTP/HTTPS), and status → inspect response headers on the public path → identify which filter chain/gateway writes the headers → check browser console/reports → then adjust the specific directive. Always re-test on target browsers because header support can vary.

## 9. Self-Check Practice Scenarios

**Scenario A — CDN script.** Page `https://app.example.test` has CSP `script-src 'self'` and loads `https://cdn.example.test/app.js`. Prediction: the script is blocked because the CDN is a different origin. If the CDN is truly trusted and needed, add the exact origin or serve it from the same origin; verify script integrity and supply chain security.

**Scenario B — Internal iframe.** A same-origin dashboard embeds `/report`, but the server sets `X-Frame-Options: DENY` and `frame-ancestors 'none'`. Prediction: the iframe is still blocked. If embedding is legitimate, consider `SAMEORIGIN` and `frame-ancestors 'self'`, then test in the browser.

**Scenario C — Transitioning from HTTP to HTTPS.** A first-time visitor types `http://app.example.test`. The server only redirects to HTTPS and emits HSTS over HTTPS. Prediction: the first HTTP contact is not protected by HSTS if the host is not preloaded; after receiving a valid HTTPS header, subsequent visits are upgraded for `max-age`.

**Scenario D — API returning 403.** The frontend sends a POST with a session cookie but no CSRF token. The server has full CSP, HSTS, and `nosniff`. Prediction: the request can still be rejected by CSRF protection; response headers do not remove the token validation requirement.

**Scenario E — CSP rollout.** Enabling enforcing CSP immediately breaks cross-origin API calls from an SPA. Practice: enable `Content-Security-Policy-Report-Only` first; inventory origins and `connect-src`, fix discrepancies, gradually roll out the enforcing policy, and monitor errors.

## 10. Principles to Carry into Production

1. Identify clearly **which pages and resources** need each policy; security headers must reflect the real application architecture.
2. Keep Spring Security's safe defaults; customize individual headers as needed and verify the impact of every change.
3. Use CSP to reduce the risk of executing untrusted content, combined with output escaping, session controls, authorization, CSRF, and proper CORS configuration.
4. Roll out HSTS in a controlled manner from HTTPS according to the TLS plan for all hosts/subdomains; review proxies/CDNs along the header delivery path.
5. Evaluate **two separate layers**: inspect HTTP to verify headers are sent, and test in a browser to verify behaviors are actually restricted.

### References

- [Spring Security — HTTP Response Headers: Overview and Defaults](https://docs.spring.io/spring-security/reference/features/exploits/headers.html)
- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — CSP `frame-ancestors`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors)
- [MDN — `X-Frame-Options`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options)
