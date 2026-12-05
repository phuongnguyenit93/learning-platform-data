# Avoiding Duplicate Headers and Conflicting Policies Across Layers

## 1. Goal: One Response, One Consistent Policy

In the **HTTP Header Architecture** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, an application protects HTTP traffic and browsers with multiple mechanisms: CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session management. These mechanisms can be configured across **controllers**, **Spring Security**, the **Servlet container / Reactive server**, a **reverse proxy**, an **API gateway**, and a **CDN**.

Problems arise when multiple layers emit HTTP response headers without aligned ownership. For example:

```http
HTTP/1.1 200 OK
X-Frame-Options: SAMEORIGIN
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'self'
Content-Security-Policy: frame-ancestors 'none'
Cache-Control: public, max-age=3600
Cache-Control: no-store
```

This is not automatic "double protection." Browsers can still block same-origin iframes due to CSP `frame-ancestors 'none'`; caches encounter contradictory directives; and duplicate `X-Frame-Options` values have no guaranteed "last line wins" rule across all browsers.

This lesson addresses three questions:

1. **Who owns which header?** Does the application or the public edge infrastructure decide the value?
2. **When the same header name appears multiple times, how do browsers/caches handle it?** You cannot apply one universal rule across CSP, HSTS, CORS, and cookies.
3. **How do you prevent conflicts while keeping other defense layers intact?** Use specialized writers, policy contracts, and end-to-end testing of the final response across the whole delivery path.

By the end of the lesson, learners can identify duplicate headers and conflicting policies on Servlet/Reactive, distinguish valid multi-value headers, fix the right header-emitting layer, and test affected attack or integration scenarios.

## 2. Classify the Problem Before Fixing It

| Problem type | Example | Why handle differently? |
| --- | --- | --- |
| **Same name, conflicting values** | Two `X-Frame-Options` headers with `DENY` and `SAMEORIGIN` | Must pick a single unified policy and emitter. |
| **Different names, controlling the same behavior** | XFO `SAMEORIGIN` and CSP `frame-ancestors 'none'` | Cannot merely remove duplicate headers; must align policy meaning. |
| **Same name, cumulative restrictions** | Two enforcing `Content-Security-Policy` headers | Browsers can enforce both concurrently, tightening the policy. |
| **Valid multi-field headers** | Two `Set-Cookie` headers for two distinct cookies | Mechanically stripping "duplicate fields" can break sessions. |
| **Multiple directives needing merging** | `Vary: Origin` and `Vary: Accept-Encoding` | All cache variation dimensions may need to be preserved. |
| **Different values across hops** | Backend emits CSP A, gateway emits CSP B | Only the final response reaching the browser reflects actual deployment behavior. |
| **Different values by design** | Personal HTML `no-store`, fingerprinted asset `public, max-age` | Do not force every response onto the same cache policy. |

An important rule of thumb: **same-named headers are not always a bug**, and **unique header names do not guarantee absence of conflict**.

### 2.1. "Last Line Wins" Is Not an HTTP Rule

On Servlet, `response.setHeader(name, value)` typically replaces values of that name on the response object, while `response.addHeader(...)` appends a value. In WebFlux, `HttpHeaders.set` and `HttpHeaders.add` carry corresponding semantics. However, containers and proxies can still modify the response afterward.

More importantly, **handling rules belong to each specific HTTP header**. Browsers can enforce multiple CSPs at once; separate cookies require separate `Set-Cookie` fields; CORS does not accept arbitrarily concatenated origin lists. Never write a generic filter that "picks the last line for every header name."

## 3. Header Emitters in a Real Architecture

```mermaid
flowchart LR
    A[Browser] --> B[CDN / Gateway / Ingress]
    B --> C[HTTP server / Servlet container]
    C --> D[Spring Security chain]
    D --> E[Controller / Resource handler]
    E --> F[Backend response]
    D --> F
    C --> F
    F --> G[Edge policy: add / hide / replace / cache]
    G --> H[Response received by browser]
    B --> I[Cache hit or edge error]
    I --> H
```

The diagram depicts **potential header-writing points**; actual filter invocation order and commit timing depend on the stack. Spring Security Servlet uses `HeaderWriterFilter` to coordinate `HeaderWriter`s; Spring Security WebFlux uses `HttpHeaderWriterWebFilter` to coordinate `ServerHttpHeadersWriter`s.

| Layer | Common header sources | Conflict risk |
| --- | --- | --- |
| Controller/resource handler | `Content-Type`, `Content-Disposition`, `Cache-Control`, `Location` | Writing custom CSP/cache differing from chain policy; wrong redirect scheme. |
| Spring Security Servlet | `HttpSecurity.headers(...)` and `HeaderWriterFilter` | Adding a static writer with the same name as a default writer. |
| Spring Security Reactive | `ServerHttpSecurity.headers(...)` and `HttpHeaderWriterWebFilter` | Async writer running after commit or differing chain policy. |
| Servlet container/Reactive server | Protocol metadata, compression, error responses | Error responses generated before the security chain runs. |
| Proxy/CDN | HSTS, CSP, frame policy, CORS, caching, errors/redirects | Adding a second CSP/XFO, overwriting CORS, serving stale cached policy. |

A `302` from a login handler, a `403` from CSRF, a `500` from the app, and a `502` from a gateway **do not necessarily traverse the same components**. Always diagnose using **URL + method + status + scheme + request path**.

### 3.1. Suggested Ownership Table

The table below is an **illustrative architecture**, not Spring Security's default set:

| Header/policy | Chosen owner | Rule for other layers |
| --- | --- | --- |
| CSP for HTML | Backend Spring Security | CDN/Ingress does not emit another unsynchronized enforcing CSP. |
| XFO on HTML | Backend WEB chain | Gateway does not blindly inject `DENY` onto pages allowing same-origin framing. |
| Public HSTS | TLS-terminating gateway | Backend does not emit a second conflicting HSTS value. |
| CORS for `/api/**` | Backend CORS processor | Proxy does not reflect arbitrary Origins or add wildcards. |
| Account data caching | Application + CDN aligned on `no-store` | CDN does not override to `public`. |
| Fingerprinted asset caching | Resource handler/CDN | Do not let HTML no-cache rules ruin asset performance. |
| `Set-Cookie` | Session/auth framework | Proxy preserves separate cookie fields without merging/stripping. |

You may choose the backend as HSTS owner or the edge as CSP owner if that suits your system. **What is mandatory is clear responsibility and final-response evidence**, rather than forcing every system into the exact table above.

## 4. CSP: Adding a New Policy Can Tighten Restrictions

A backend emits:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'none'
```

The gateway adds:

```http
Content-Security-Policy: default-src 'self'; connect-src https://api.example.test
```

Even though the second policy permits the API, the browser **can still block it** because multiple enforcing CSPs are applied together. The backend's `connect-src 'none'` has not been fixed.

**Proper fix:** identify the blocking policy in DevTools Console, and fix or remove that policy emitter through proper review. Never try to "relax CSP" by adding another broader CSP.

### 4.1. Distinguishing Enforcing CSP from Report-Only

| Header | Behavior |
| --- | --- |
| `Content-Security-Policy` | Browser enforces supported directives. |
| `Content-Security-Policy-Report-Only` | Used to observe/report violations, **does not enforce** under that Report-Only policy. |

Adding `Content-Security-Policy-Report-Only` does not loosen an existing `Content-Security-Policy`. When trialing a new policy, inspect both the browser and the reporting endpoint to distinguish **blocked** violations from **reported-only** violations.

### 4.2. Do Not Assemble CSP by Unchecked String Concatenation

CSP contains many directives such as `default-src`, `script-src`, `style-src`, `connect-src`, `img-src`, `frame-ancestors`, and `object-src`. Two policies coexisting do not mean their sources are **OR-merged**. In an app using script nonces, emitting a static-nonce CSP at a proxy can also defeat per-response nonces.

If the application needs nonces, the backend knows the nonce used in the HTML template; manage CSP at the layer generating that nonce rather than layering a static CSP at the edge.

## 5. X-Frame-Options and CSP frame-ancestors: Different-Name Conflicts

Example:

```http
X-Frame-Options: SAMEORIGIN
Content-Security-Policy: frame-ancestors 'none'
```

`SAMEORIGIN` allows same-origin embedding under XFO, while CSP `frame-ancestors 'none'` blocks embedding on supporting browsers. Here there are no duplicate header names, yet iframes still break.

| Embedding requirement | X-Frame-Options | CSP frame-ancestors |
| --- | --- | --- |
| Disallow all origins | `DENY` | `'none'` |
| Same-origin only | `SAMEORIGIN` | `'self'` |
| Allow selected external origins | XFO lacks a reliable modern multi-origin allowlist | E.g., `'self' https://portal.example.test`; evaluate legacy browsers and remaining XFO. |

Do not confuse `frame-ancestors` (who may embed **the current page**) with `frame-src` (where the current page may embed iframes from). The historical `X-Frame-Options: ALLOW-FROM` directive is not a substitute for modern CSP.

If the backend is designed for `SAMEORIGIN` and the gateway adds `DENY`, remove the conflicting configuration at that layer. You never need to disable all security headers to fix a framing conflict.

## 6. HSTS: Avoiding Two Different Policies on HTTPS

```http
Strict-Transport-Security: max-age=86400
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This state must be fixed. **RFC 6797 requires servers not to send multiple STS header fields**, and user agents process only the first field when encountering multiples. Thus, "last field wins" is especially wrong for HSTS.

HSTS takes effect when browsers receive it over **valid HTTPS**. If a reverse proxy terminates HTTPS and calls an internal HTTP backend, Spring Security on the backend may omit HSTS due to the secure-request check; that is not necessarily a bug. Inspect the **public HTTPS response**.

Decisions that must be unified:

- Who owns HSTS: the application or the HTTPS edge tier?
- How long is `max-age`, and what is the rollout/rollback plan?
- Is `includeSubDomains` enabled? Are all related subdomains TLS-ready?
- Is `preload` needed, and are all prerequisites satisfied?
- How are trusted forwarded headers handled at the proxy boundary?

HSTS does not replace TLS certificates, does not protect the initial un-HSTS/un-preloaded HTTP request, and should not be added to internal plain HTTP just to "complete the header list."

## 7. CORS: Responses Must Not Contain Arbitrarily Stacked Origin Lists

Example:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Credentials: true
```

This is not how to allow two frontends. `Access-Control-Allow-Origin` does not support multi-line or comma-joined origin lists. Browsers expect a valid value matching the **request's specific Origin**. With credentials, `Access-Control-Allow-Origin: *` also cannot be used to allow reading credentialed responses.

**Resolution:** only one layer owns CORS processing; configure the allowlist, methods, request headers, credentials, and `OPTIONS` preflight handling. When responses vary by `Origin`, `Vary: Origin` may be needed so caches do not serve the wrong variant. Preflights may require `Vary` on relevant request headers affecting the policy.

CORS is not authentication and does not replace CSRF. If a POST missing a CSRF token returns `403`, adding `Access-Control-Allow-Origin` will not make the token valid. Never disable CSRF just to avoid frontend CORS messages when the real issue is preflight/credentials.

## 8. Cache-Control, Set-Cookie, and Vary: Not Every Multi-Value Is Wrong

### 8.1. Conflicting Cache-Control

```http
Cache-Control: public, max-age=3600
Cache-Control: no-store
```

Sometimes multiple `Cache-Control` fields are syntactically valid, yet **caching intents conflict**. Do not rely on line position to guess the final policy. Choose caching by response type.

| Response | Illustrative policy |
| --- | --- |
| Post-login HTML, personal data, tokens | `Cache-Control: no-store` or equivalent approved policy |
| Public assets fingerprinted by filename hash | `Cache-Control: public, max-age=31536000, immutable` if versioning guarantees immutability |
| Public resources needing revalidation | `Cache-Control` and `ETag`/`Last-Modified` per design |
| HTML varying per account | Never allow a shared CDN to cache across users |

Spring Security includes default cache headers in many versions, yet controllers/resource handlers can intentionally set custom caching. That is never a reason to disable `nosniff`, XFO, or HSTS application-wide.

### 8.2. Multiple `Set-Cookie` Fields Are Normal

```http
Set-Cookie: SESSION=opaque-example; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: language=en; Path=/; Secure; HttpOnly; SameSite=Lax
```

Both `Set-Cookie` lines can be valid. **Never merge them with commas** or deduplicate by field name to keep only one line. A proxy doing so can break login, logout, or other cookie features.

If two cookies with the same name, Domain, and Path but different values are emitted by multiple layers, inspect session policies and update order specifically. `Set-Cookie` is also not exposed directly via `fetch(...).headers.get("Set-Cookie")` in browsers; inspect DevTools Network/Application.

### 8.3. `Vary` Must Preserve All Variation Dimensions

```http
Vary: Accept-Encoding, Origin
```

This can be valid because compression/content varies by `Accept-Encoding` while CORS responses vary by `Origin`. If a proxy overwrites `Vary` to keep only `Vary: Accept-Encoding`, caches can serve a response to the wrong Origin.

Do not apply a blanket "remove duplicates" rule to `Vary`. At the same time, `Vary` does not replace `private`/`no-store` for sensitive session- or identity-specific responses.

### 8.4. Other Related Headers

| Header | Risk if layers are inconsistent |
| --- | --- |
| `Referrer-Policy` | Different source URL sharing levels; verify policy and fallback behavior if any. |
| `Permissions-Policy` | Camera/microphone features blocked on documents despite legitimate page needs. |
| `Cross-Origin-Resource-Policy` | `same-origin` on public fonts/images can break cross-origin integrations. |
| `Content-Type` with `nosniff` | JS/CSS with wrong MIME blocked by browsers; fix MIME instead of disabling `nosniff`. |
| `Location` | Gateway rewrites redirect to HTTP or an unexpected host. |
| `Content-Disposition` | Proxy changing `attachment` to `inline` can alter download behavior. |

## 9. Servlet: Configuring One Frame Policy and One Intentional CSP

Spring Security Servlet provides `HttpSecurity` and `HeaderWriterFilter`. In an application where pages can be embedded **same-origin**, for example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHeaderPolicyConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.sameOrigin())
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'self'")));
        return http.build();
    }
}
```

This is an **illustrative Spring Security 6.x configuration**. The CSP may not suit apps using CDNs, inline scripts/styles, or cross-origin APIs; inventory sources and test Report-Only before enforcing. Never copy this entire chain to replace a production config with its own authentication, CSRF, CORS, and session rules.

The key is using the **dedicated `frameOptions` DSL** to change `X-Frame-Options` rather than adding a static writer with the same name.

### Anti-pattern: Adding a Writer That Duplicates XFO

```java
import org.springframework.security.web.header.writers.StaticHeadersWriter;

// Do not use to "override" XFO that already has a default writer.
http.headers(headers -> headers
    .addHeaderWriter(new StaticHeadersWriter(
        "X-Frame-Options", "SAMEORIGIN")));
```

If the chain still has a writer for `X-Frame-Options: DENY`, the result may depend on ordering/implementation, causing duplicates or overwrites. Change the policy via `.frameOptions(frame -> frame.sameOrigin())`. If CSP also contains `frame-ancestors 'none'`, update CSP per legitimate requirements instead of changing only XFO.

### Multiple Chains and Ignored Paths

An app may have `/api/**` and `/**` chains. Only the chain selected by order/matcher applies its header writers; Spring Security **does not merge writers across multiple chains**. A `permitAll` route still traverses the chain, whereas an excluded route via the appropriate mechanism may receive no Spring Security headers.

Thus, if only one route shows duplicate or missing headers, check matchers, `@Order`, path rewrites, and which chain is selected **before editing the CDN**.

## 10. Reactive/WebFlux: Same Policy, Different API

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`; headers are coordinated through `HttpHeaderWriterWebFilter`. Equivalent example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
class ReactiveHeaderPolicyConfig {

    @Bean
    SecurityWebFilterChain webChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/health").permitAll()
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.mode(
                    XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN))
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'self'")))
            .build();
    }
}
```

This example follows the Reactive DSL in many Spring Security 6.x releases; verify the `ServerHttpSecurity.HeaderSpec.FrameOptionsSpec` signature in your project's version. Never use Servlet's `StaticHeadersWriter` in WebFlux or manually `.subscribe()` a reactive writer expecting headers to be written before commit.

For streaming/SSE apps, modifying headers in `doFinally(...)` may be too late. Use proper header writers/before-commit hooks instead of detached callbacks.

## 11. Proxy/CDN: Choosing One HSTS Owner and Checking Error Responses

If the team decides the **HTTPS reverse proxy owns HSTS**, the NGINX snippet below shows how to suppress upstream HSTS while emitting a single edge policy:

```nginx
# Fragment inside a properly configured HTTPS server/location block.
location / {
    proxy_pass http://app_backend;
    proxy_hide_header Strict-Transport-Security;
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

Verify TLS certificates, hostnames, reverse proxy config, and all routes; **never** add HSTS on unencrypted public HTTP. `always` applies `add_header` across status codes, including NGINX-generated error responses. `add_header` inheritance across `http`/`server`/`location` scopes depends on version and configuration, so adding an `add_header` in a child scope can drop parent-inherited headers.

`proxy_hide_header` operates on **upstream response headers**. `proxy_set_header` operates on **request headers sent upstream** and must not be confused with writing response headers.

If the backend owns HSTS, the right choice may be **not adding HSTS at the proxy**. If the backend owns CSP, avoid `add_header Content-Security-Policy` at the edge without realizing browsers can enforce the added CSP concurrently.

Gateways can also return `502`/`503`, HTTP→HTTPS redirects, or cache-hit responses without reaching Spring Security. Header policies on those paths must be verified at the **edge**.

## 12. Testing Servlet: Detecting Duplicate Values When One Owner Is Chosen

Suppose a Servlet app has `GET /health` returning `200` and uses `ServletHeaderPolicyConfig` from section 9. A test can verify **under this app's contract** that XFO/CSP each have one value while `nosniff` remains present:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletHeaderCollisionTest {

    @Autowired MockMvc mvc;

    @Test
    void headerPolicyIsConsistentOnSecureRequest() throws Exception {
        var result = mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andReturn();

        var response = result.getResponse();
        var frames = response.getHeaders("X-Frame-Options");
        var policies = response.getHeaders("Content-Security-Policy");

        assertEquals(1, frames.size());
        assertEquals("SAMEORIGIN", frames.iterator().next());
        assertEquals(1, policies.size());
        assertTrue(policies.iterator().next()
            .contains("frame-ancestors 'self'"));
        assertEquals("nosniff",
            response.getHeader("X-Content-Type-Options"));
    }
}
```

**Scope of assertions:** in this system the team decided to emit only one enforcing CSP. Some applications intentionally emit multiple CSPs; in that case, assert **all policies** instead of forcing `size() == 1`. For `Set-Cookie`, asserting a single field is **wrong**.

`secure(true)` simulates HTTPS in MockMvc without verifying certificates, TLS, or real proxy responses. Test packages can differ across Spring Boot versions; verify runtime and test dependencies.

## 13. Testing WebFlux: Checking Chosen Headers and Remaining Defaults

With `ReactiveHeaderPolicyConfig` and a `/health` endpoint returning `200`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveHeaderCollisionTest {

    @Autowired WebTestClient client;

    @Test
    void frameAndCspDoNotConflict() {
        var result = client.get().uri("/health").exchange()
            .expectStatus().isOk()
            .expectBody().returnResult();

        var headers = result.getResponseHeaders();
        var frame = headers.get("X-Frame-Options");
        var csp = headers.get("Content-Security-Policy");

        assertEquals(1, frame == null ? 0 : frame.size());
        assertEquals("SAMEORIGIN", frame.get(0));
        assertEquals(1, csp == null ? 0 : csp.size());
        assertTrue(csp.get(0).contains("frame-ancestors 'self'"));
        assertEquals("nosniff",
            headers.getFirst("X-Content-Type-Options"));
    }
}
```

`WebTestClient` checks responses from the WebFlux test context; it does not prove a CDN or reverse proxy omits extra XFO/CSP headers. HSTS must be tested separately over public HTTPS since mock HTTP does not simulate full TLS and forwarding.

## 14. Comparing Backend Responses and Final Responses

```bash
# Access public URL via CDN/gateway.
curl -sS -D - -o /dev/null https://app.example.test/health

# Only when direct backend access is permitted.
curl -sS -D - -o /dev/null http://127.0.0.1:8080/health
```

On Windows PowerShell, use `curl.exe` and `-o NUL`. Replace illustrative domains/URLs with your real environment. Never put real cookies/tokens into shared commands or screenshots.

When comparing, keep **URL/path, method, status, host, authentication, deployment timestamp, and cache hit/miss** consistent. If one hop uses HTTP and the other uses HTTPS, HSTS differences can stem from secure-request conditions—not automatically from a proxy stripping headers.

Read **all fields of the same name**, not just `getFirst(...)`. HTTP header names are case-insensitive; in HTTP/2 names are usually lowercase. On redirects, inspect **each response** rather than only the destination URL.

### 14.1. DevTools Network and Console

- **Network / Response Headers**: which headers the browser receives, including multiple policies and cache status.
- **Console**: browser reports of CSP/iframe violations, blocked origins, CORS errors, or Permissions-Policy violations.
- **Application / Cookies**: whether session cookies are stored with proper `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`.

Network proves headers were sent; it does not replace browser behavioral testing. A CSP can look fine in `curl` yet still break the page because directives omitted a CDN or iframe source.

### 14.2. Minimum Test Matrix

| Case | What to check |
| --- | --- |
| `200` HTTPS HTML | CSP, XFO, HSTS, `nosniff` carry consistent policies. |
| Unauthenticated `302`/`401` | Headers on redirect and target response; whether another chain runs. |
| `403` from CSRF/authorization | Appropriate headers; never mistake CSRF failure for CSP. |
| Application `404`/`500` | Whether error handling runs through the security chain. |
| Edge `502`/`503` | Whether gateway applies policies to its own error responses. |
| HTTP vs. HTTPS | HSTS on valid HTTPS; understand HTTP backend differences. |
| Public assets | Cache policy matches resource type without losing `nosniff`. |
| Account content | Not publicly cached by a shared CDN. |
| Origins in vs. outside CORS allowlist | Preflight and actual requests behave accurately. |
| Same-origin vs. cross-origin iframes | Browser enforces both XFO and CSP. |
| Multi-cookie responses | Individual `Set-Cookie` fields remain intact. |
| Streaming/SSE | Security headers written before response commit. |

## 15. Quick Diagnostic Table

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Same-origin iframe still blocked | `X-Frame-Options: DENY` from proxy or CSP `frame-ancestors 'none'` | Read both policies, align ownership, test a real iframe. |
| Gateway added CSP yet script remains blocked | Backend enforcing CSP is still stricter | Fix the restrictive policy itself; never add a second CSP to "relax" it. |
| HSTS differs between backend and public HTTPS | TLS termination or two HSTS sources | Pick one owner; check public HTTPS, certificates, and subdomains. |
| CORS error despite valid `nosniff`/CSP | Invalid preflight, allowlist, or credentials | Configure the CORS processor; never edit CSP to fix CORS. |
| Cookies disappear after gateway deploy | `Set-Cookie` merged/dropped/rewritten | Inspect individual fields, cookie attributes, and browser storage. |
| `Cache-Control: public` on session data | CDN or controller overrode `no-store` | Fix caching by data type and verify cache hits. |
| `Vary: Origin` lost | Proxy replaced `Vary` when adding `Accept-Encoding` | Preserve all valid cache variation dimensions. |
| Headers missing only on static assets | Assets served by CDN/another server | Apply policy at the layer actually serving the assets. |
| Headers missing only on `503` | Edge generated the error; header rule skipped that status | Configure edge error responses and check `always`/scope in NGINX. |
| CSP present only at backend, missing publicly | Proxy hiding/overwriting, stale CDN cache | Compare responses hop by hop and purge/invalidate cache safely. |
| POST `403` with full security headers | Invalid CSRF token or permissions | Check CSRF/auth/session; do not disable security headers. |
| Headers vanish during streaming | Header written after commit | Use stack-appropriate security writers or pre-commit hooks. |
| Two chains return different policies | Different chain matchers/order or intentional configuration | Verify selected chain and per-route policy contract. |

### Seven-Step Resolution Process

1. Record URL, method, status, scheme, auth context, and timestamp of the failing response.
2. Collect **all raw response headers** plus differently named policies affecting the same behavior.
3. Compare outputs across app tests, direct backend, proxy/CDN, and browser.
4. Pinpoint the exact `SecurityFilterChain`/`SecurityWebFilterChain`, controller, and edge rules emitting headers.
5. Check header-specific semantics: CSP, HSTS, CORS, Cache-Control, Set-Cookie, and Vary **do not share the same duplication semantics**.
6. Choose a source of truth and remove overlapping configuration while preserving unrelated security headers and CSRF/CORS/session controls.
7. Re-test success responses, redirects, errors, assets, HTTPS, streaming, and allowed vs. blocked browser scenarios.

## 16. Scenario Exercises

**Exercise A — Conflicting XFO and CSP.** Backend emits `X-Frame-Options: SAMEORIGIN` and CSP `frame-ancestors 'self'`; ingress adds `X-Frame-Options: DENY`. Identify where to fix and how to verify same-origin iframes load while cross-origin iframes are blocked.

**Exercise B — "Relaxing" CSP at the proxy.** Backend has `connect-src 'none'`, and the proxy adds CSP `connect-src https://api.example.test`. Why is the frontend still blocked? Multiple enforcing policies apply concurrently; fix the blocking policy itself.

**Exercise C — Lost session cookie.** Backend emits two valid `Set-Cookie` headers; proxy deduplicates by field name and keeps only one. Explain why a "one name, one line" rule cannot be applied to cookies.

**Exercise D — Multi-frontend CORS.** Gateway adds `Access-Control-Allow-Origin: *` while backend responds with a specific origin and credentials. Why can browsers reject this? Design a single CORS processor and test preflight.

**Exercise E — HSTS at HTTPS edge.** Public HTTPS has one HSTS from the gateway, while the HTTP backend has none. Is this necessarily a bug? No; inspect public HTTPS, certificates, and the chosen owner.

**Exercise F — CDN caches personal data.** Backend emits `no-store`, yet the CDN caches `/user/**` due to a `public` rule. Describe the risk and how to verify using different test accounts.

**Exercise G — Altered Vary.** Backend has `Vary: Origin`, while the gateway keeps only `Vary: Accept-Encoding`. Shared caches may return the wrong CORS variant; design proper dimension merging.

**Exercise H — CSP Report-Only.** Backend emits enforcing CSP, and the edge adds a broader Report-Only header. The browser still blocks. Why? Report-Only only reports and does not loosen enforcing CSP.

**Exercise I — Wrong MIME and nosniff.** A JS file returns `Content-Type: text/plain` and `X-Content-Type-Options: nosniff`. Fix the MIME type on the resource server instead of disabling `nosniff`.

**Exercise J — Gateway error.** Backend always includes security headers on `200`; CDN-generated `503` lacks them. Identify which layer builds the response and where to fix error policies.

## 17. Production Deployment Checklist

1. **Maintain an ownership matrix** for CSP, XFO, HSTS, CORS, caching, and cookies across each URL/response group.
2. **Never emit two conflicting policies** across controllers, Spring Security, and the edge; keep differently named policies like XFO/CSP aligned as well.
3. **Never strip valid multi-field headers**: keep separate `Set-Cookie` headers, preserve `Vary` dimensions, and inspect all CSPs.
4. **Use the right DSL/writers**: Servlet `HttpSecurity`/`HeaderWriterFilter`, Reactive `ServerHttpSecurity`/`HttpHeaderWriterWebFilter`.
5. **Avoid static writers duplicating default headers**; edit via dedicated builders whenever available.
6. **Respect commit timing** on Servlet and WebFlux, especially for redirects and streaming.
7. **Evaluate HSTS only over valid HTTPS**, pick one owner, and verify `max-age`/subdomains.
8. **CORS, CSRF, sessions, the HTTP firewall, and authorization are separate layers**, irreplaceable by any response header.
9. **Verify hop by hop**, including cache hits and edge-generated error responses.
10. **Test actual values and runtime behavior in browsers**, not merely the presence of a header name.

### References

- [Spring Security Reference — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy)
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options)
- [RFC 6797 — HTTP Strict Transport Security, Section 8](https://www.rfc-editor.org/rfc/rfc6797#section-8)
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary)
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
