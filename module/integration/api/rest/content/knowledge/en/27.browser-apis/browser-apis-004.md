# Credentialed Requests and Wildcard Restrictions

## 1. Credentialed CORS: Why Are Cookies Valid Yet JS Blocked?

An SPA `https://app.example.test` calls an API `https://api.example.test` (cross-origin):

```javascript
const res = await fetch("https://api.example.test/api/orders/o-42", {
  credentials: "include"
});
const order = await res.json();
```

If the API returns `Access-Control-Allow-Origin: *`, the browser **blocks JavaScript from reading the response** of a request with credentials mode `include`, even if `Access-Control-Allow-Credentials: true` is added. The server must permit a specific origin:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"id":"o-42","status":"PAID"}
```

**CORS is not a firewall:** the request may already have reached the server and caused side effects even when JS is blocked from reading. Authentication, authorization, CSRF, and business validation must still execute.

This lesson belongs to the **Browser APIs** chapter of the **INTEGRATION_API_REST** module (resources/URIs, HTTP methods/statuses, caching, idempotency, OpenAPI, security, and Java/Spring tests). You will learn Fetch credentials, wildcard restrictions, preflight, cookies, CSRF, Spring Security, and practical testing.

## 2. Origin Differs from Site

**Origin = scheme + hostname + port.** CORS uses origins; `SameSite` cookies rely on *site* (scheme and registrable domain in modern browsers).

| Frontend → API | Cross-Origin? |
|---|---|
| `https://app.example.test` → itself | No |
| `https://app.example.test` → `https://api.example.test` | Yes, **yet potentially same-site** |
| `https://app.example.test` → `http://app.example.test` | Yes, different scheme |
| `https://app.example.test` → `https://app.example.test:8443` | Yes, different port |
| `https://app.example.test` → `https://api.partner.test` | Yes, typically cross-site |

`Origin: https://app.example.test` **contains no path or trailing slash**. `Origin: null` is the opaque origin of certain sandbox/file contexts: do not broadly allow it because untrusted contexts can also carry `null`. Outside browsers, the `Origin` header can be spoofed; never use it to identify users.

## 3. What Does CORS Protect?

```mermaid
sequenceDiagram
  participant S as SPA script
  participant B as Browser
  participant A as REST API
  S->>B: fetch(credentials: include)
  B->>A: Request + Origin + cookie (if eligible)
  A-->>B: HTTP response + CORS headers
  B->>B: Compare ACAO/ACAC with origin and mode
  B-->>S: Allow reading response or reject fetch
```

CORS decides **whether a script in another origin may read the response** under the Same-Origin Policy. It **does not** verify JWTs/sessions, check owner/tenant, block `curl`/Java/Postman, or prevent every request from reaching the server. **CORS does not prevent CSRF**: a form or simple request carrying cookies can cause side effects even when the response cannot be read.

XSS on an allowlisted frontend can also abuse user permissions. The server must enforce authentication + resource authorization and a dedicated CSRF policy.

## 4. Fetch Credentials Mode: omit, same-origin, include

| `credentials` | Browser-Managed Cross-Origin Credentials |
|---|---|
| `"omit"` | Do not send or store credentials under credentials mode |
| `"same-origin"` (default) | Do not send cross-origin cookies |
| `"include"` | **May** send/store cookies if `Domain`/`Path`/`SameSite`/`Secure`/browser policies allow |

```javascript
fetch("https://api.example.test/api/orders", {
  credentials: "same-origin" // default, does not send cross-origin session cookies
});
fetch("https://api.example.test/api/orders", {
  credentials: "include"     // enables browser-managed credentials
});
```

`include` **does not guarantee a cookie actually exists or is sent**. It also causes ACAO `*` to be rejected **even when the request carries no cookies**.

An `Authorization: Bearer ...` header set **explicitly** by JavaScript differs from automatically attached cookies. It usually triggers a preflight because it is not CORS-safelisted, **not because `credentials:"include"` is required**. Tokens in JS face XSS risks and require separate protection. XHR uses `xhr.withCredentials = true` to allow the browser to send cross-origin credentials.

## 5. Access-Control-Allow-Origin and Allow-Credentials

For a `credentials:"include"` request, the response is readable by script when:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Rules: ACAO must be **one exact origin**, never `*` or a list of origins; ACAC must be **lowercase `true`**, not `yes`/`True`. The server cannot force the browser to send cookies on its own; the frontend must also select the appropriate mode.

| ACAO | ACAC | Browser with `include` |
|---|---|---|
| `*` | `true` | Blocked |
| Exact origin | Missing | Blocked |
| Different origin | `true` | Blocked |
| Exact origin | `true` | Readable if all remaining checks pass |

`Vary: Origin` prevents HTTP caches from reusing ACAO for the wrong origin. For allowed origins, CORS headers should appear on both success responses and `4xx`/`5xx` error responses so JS can read statuses/errors per the contract.

## 6. Wildcards Are Also Restricted in Methods, Headers, and Expose-Headers

Besides ACAO, there are `Access-Control-Allow-Methods` (ACAM), `Access-Control-Allow-Headers` (ACAH), and `Access-Control-Expose-Headers` (ACEH). Under credentials mode `include`, `*` **is not treated as a wildcard** in these headers: list allowed values explicitly.

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token, Authorization
Access-Control-Expose-Headers: Location, ETag
```

`Authorization` must be **listed explicitly** when requested in preflight; do not rely on ACAH `*`. For JavaScript to read `Location`/`ETag`, appropriate ACEH is needed. `Set-Cookie` is a **forbidden response header** and cannot be read with `response.headers.get("Set-Cookie")` even if listed in ACEH.

Some Spring configurations replace wildcards with concrete values in responses; test the **actual** headers sent on the wire rather than assuming from initial config.

## 7. Preflight OPTIONS: Checking Method and Headers Before the Actual Request

A JSON `POST` with a CSRF header typically requires a preflight:

```javascript
fetch("https://api.example.test/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({sku: "SKU-1", quantity: 2})
});
```

The browser sends **without normal session cookies**:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The server allows it:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

**Preflight does not prove the user has permission to POST.** CORS must run before session/JWT authentication blocks `OPTIONS`; the actual request still requires auth/CSRF/authorization. `Max-Age` caches **browser preflight approval**, not order permissions.

## 8. The Actual Request Still Needs CORS Headers

After `OPTIONS` is approved, the browser sends the actual `POST` and may attach cookies:

```http
POST /api/orders HTTP/1.1
Origin: https://app.example.test
Content-Type: application/json
Cookie: session=opaque
X-CSRF-Token: valid-csrf-token

{"sku":"SKU-1","quantity":2}
```

The server checks the session, CSRF, permissions, tenant, and body. Response:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Location
Vary: Origin
Location: /api/orders/o-104
Cache-Control: no-store
Content-Type: application/json

{"id":"o-104","status":"CREATED"}
```

The frontend can read `Location` only when exposed. **Adding ACAO/ACAC only to `OPTIONS` is insufficient**: actual `201`, `400`, `401`, and `403` responses for trusted origins also require CORS response headers per policy. Cookies are sent only when the browser permits them, not simply because an example displays them.

## 9. Cross-Site Cookies Have Independent Policies

```http
Set-Cookie: session=opaque; Path=/; HttpOnly; Secure; SameSite=None
```

For **cross-site** requests, `SameSite=None; Secure` is typically needed for the cookie to be eligible, yet third-party cookie restrictions can still block it. For **cross-origin yet same-site** requests (two subdomains), `Lax`/`Strict` may fit depending on the flow.

- `HttpOnly` prevents JS from reading the cookie; the browser can still send it.
- `Secure` requires HTTPS in normal contexts.
- `Domain`/`Path` and expiry restrict where the cookie applies; prefer host-only cookies when possible.
- ACAO/ACAC **do not override** cookie/private-browsing/anti-tracking policies.

If a flow depends on third-party cookies that browsers block, evaluate a BFF or suitable auth architecture rather than switching to wildcard ACAO.

## 10. CORS Does Not Replace CSRF Protection

CORS restricts **scripts from reading responses**. CSRF exploits the browser **automatically sending session cookies** to state-changing endpoints. An HTML form or simple request can reach the server even though CORS prevents the attacker from reading the response; a backend lacking CSRF defenses can still execute the action.

When using cookie sessions, require a CSRF token or equivalent protection per your threat model; add `SameSite`, `Origin`/`Referer` validation where appropriate, avoid side effects on `GET`, and always check owner/tenant.

For APIs accepting only bearer tokens **that are not automatically attached by the browser**, the CSRF threat model differs; XSS and token theft remain critical. **Do not disable CSRF because "this is REST"**—base the decision on the actual credential mechanism.

## 11. Wildcards Are Only Suitable When Truly Public and Stateless

A catalog containing no private data and **using no browser credentials** can return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json

{"items":[...]}
```

Browsers using `credentials:"omit"` (or modes excluding cross-origin credentials) can read public responses under Fetch rules. **Do not copy this configuration to cookie/session APIs.**

Do not use `*` for private multi-tenant resources, do not echo arbitrary `Origin` values to "simulate an allowlist," and do not casually permit `Origin: null`. Even when public, APIs still need rate limiting/validation and authorization for non-public features.

## 12. Origin Allowlists Must Match Exactly

Anti-pattern:

```java
response.setHeader("Access-Control-Allow-Origin",
                   request.getHeader("Origin"));
response.setHeader("Access-Control-Allow-Credentials", "true");
```

Echoing **any** `Origin` alongside `ACAC: true` lets any website read cookie-authenticated data whenever cookies are sent—**unsafe even without a `*` character**.

Prefer an exact allowlist such as `https://app.example.test` and `https://admin.example.test`, matching scheme/hostname/port completely. Avoid `endsWith("example.test")` or sloppy regexes. Separate dev/staging/prod origins; never allow `http://localhost:*` in production. For custom tenant domains, maintain a vetted registry with revocation rather than trusting self-declared domains.

## 13. Spring MVC + Spring Security: Configuring Credentialed CORS

In Spring Boot 3.x / Spring Security 6.x, define a unified **`CorsConfigurationSource`** so Security handles CORS early, before authentication checks on actual requests.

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
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        cors.setAllowCredentials(true);
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PATCH", "DELETE", "OPTIONS"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-Token", "Authorization"
        ));
        cors.setExposedHeaders(List.of(
            "Location", "ETag", "X-Request-Id"
        ));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll());

        return http.build();
    }
}
```

**Scope of example:** this covers **CORS configuration and foundational protections**, without configuring specific login/session/JWT mechanics, CSRF token endpoints, or resource permissions. For session cookies, pair it with an authentication mechanism and secure CSRF token issuance. If opting for a bearer-only API, configure an OAuth2 Resource Server and evaluate CSRF based on the actual credential flow.

Key points:

- `setAllowedOrigins(...)` is an **exact origin allowlist**; never set `"*"`.
- `setAllowCredentials(true)` enables ACAC responses for approved origins.
- `setAllowedHeaders(...)` lists headers the browser needs during preflight; do not expose arbitrary headers.
- `http.cors(...)` integrates CORS handling into the Spring Security filter chain so `OPTIONS` does not return `401`/`302` **before** CORS.
- `.csrf(...)` must not be disabled just to "make CORS work"; state-changing requests must satisfy CSRF token checks from the frontend.

Avoid configuring duplicate CORS rules across gateway, Spring MVC, and Spring Security with conflicting allowlists: duplicate or conflicting ACAO headers can cause browsers to reject responses.

## 14. allowedOrigins vs. allowedOriginPatterns in Spring

| Configuration with `allowCredentials=true` | Behavior / Risk |
|---|---|
| `allowedOrigins(["https://app.example.test"])` | Valid, exact allowlist |
| `allowedOrigins(["*"])` | **Invalid**, Spring rejects it during validation |
| `allowedOriginPatterns(["https://*.example.test"])` | Echoes the matching origin instead of `*`, yet opens to **every matching subdomain** |
| `allowedOriginPatterns(["*"])` | Can echo **every origin**: dangerous with cookies |

**The absence of `*` in a response does not mean the policy is safe.** Customer-controlled or taken-over subdomains must not be trusted automatically. Use an approved origin registry/allowlist and test actual response headers instead of relying on wildcards for methods/headers/expose on credentialed requests.

## 15. WebFlux Follows the Same CORS Rules

In WebFlux, use `CorsWebFilter` or the corresponding WebFlux Security CORS integration; avoid **duplicate CORS configurations**:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.*;

@Bean
CorsWebFilter corsWebFilter() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.test"));
    cors.setAllowCredentials(true);
    cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "Authorization", "X-CSRF-Token"
    ));
    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return new CorsWebFilter(source);
}
```

Test CORS/Security filter ordering and `OPTIONS` preflights. Returning `Mono`/`Flux` does not cause the browser to skip ACAO/ACAC checks. For SSE:

```javascript
const events = new EventSource(
  "https://api.example.test/api/orders/o-42/events",
  { withCredentials: true }
);
```

SSE also requires exact ACAO + `ACAC: true`, object-level authorization, stream limits, and revocation policies.

## 16. Frontend Sending Credentials and Handling Statuses

```javascript
async function createOrder(data, csrfToken) {
  const response = await fetch("https://api.example.test/api/orders", {
    method: "POST",
    mode: "cors",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken
    },
    body: JSON.stringify(data)
  });

  if (!response.ok) {
    const problem = await response.json();
    throw new Error(problem.code ?? "HTTP_ERROR");
  }
  return {
    body: await response.json(),
    location: response.headers.get("Location")
  };
}
```

This is a fragment assuming JSON responses and a token from a **valid CSRF flow**; production code must handle `204`, non-JSON errors, and aborts/timeouts. Reading `Location` requires ACEH. When CORS fails, Fetch typically **rejects like a network error** without producing a `Response` with `status===403` for JS to inspect.

**`mode:"no-cors"` does not fix CORS:** the response becomes *opaque*, scripts cannot read body/status/headers, and the request is restricted. Fix the allowlist/backend policy rather than forcing `no-cors`.

## 17. Vary and Cache Privacy

When ACAO varies by `Origin`:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private
```

`Vary: Origin` helps caches distinguish CORS responses. Private data also requires `private`/`no-store`, authorization, and tenant-scoped cache keys; **`Vary` alone does not protect cookie-authenticated data**.

Preflights can include `Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers` and `Access-Control-Max-Age: 600`. `Max-Age` **caches preflight**, not user permissions or order payloads. Prevent CDNs/gateways from serving origin A's ACAO to origin B.

## 18. Debugging: OPTIONS Succeeds, Yet POST Fails

| Symptom | What to Check |
|---|---|
| `OPTIONS` `401`/`302` | Auth/login redirect is blocking preflight |
| `OPTIONS` `403` | Origin, method, or headers not allowed |
| `OPTIONS` `2xx`, `POST` reports CORS | Actual response missing/wrong ACAO/ACAC, or duplicate headers |
| `POST` `401` | Missing cookie/token, expired session |
| `POST` `403` | Invalid CSRF, missing scope/owner permission |
| Cookie not sent | Credentials mode, `Domain`/`Path`/`SameSite`/`Secure`, browser policy |
| Cannot read `Location` | Missing ACEH `Location` |
| Cannot read `Set-Cookie` | Expected browser behavior |
| Fails only with `credentials:include` | Usually wildcard ACAO or missing ACAC |

Use DevTools Network to compare **`OPTIONS` and the actual request**, `Origin`/`Access-Control-Request-Headers`, and CORS headers on each response. For trusted origins, return CORS headers on `4xx`/`5xx` errors so the frontend sees the real error; for untrusted origins, never reflect ACAO.

## 19. MockMvc: Testing CORS with the Security Filter Chain

Spring MVC tests should cover both CORS preflight and actual requests. Example fragment in a test with `MockMvc` and the real security configuration:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.springframework.http.HttpHeaders;

@Test
void preflightAllowsTrustedOriginWithoutSession() throws Exception {
    mockMvc.perform(options("/api/orders")
            .header(HttpHeaders.ORIGIN, "https://app.example.test")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-csrf-token"))
        .andExpect(status().is2xxSuccessful())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
            "https://app.example.test"))
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
}
```

Spring's CORS processor may return **`200`** by default instead of **`204`** shown in HTTP examples; the key requirement is **`2xx` + proper headers**. Real tests must use `@SpringBootTest`/`@AutoConfigureMockMvc` or a slice with CORS and security filters loaded, not standalone controller instantiation.

Testing an actual `POST` with mocked authentication/CSRF:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;

mockMvc.perform(post("/api/orders")
        .with(user("alice"))
        .with(csrf())
        .header(HttpHeaders.ORIGIN, "https://app.example.test")
        .contentType("application/json")
        .content("{\"sku\":\"SKU-1\",\"quantity\":2}"))
    .andExpect(header().string(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.test"))
    .andExpect(header().string(
        HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
```

`user("alice")` and `csrf()` **mock the security context/token**; they do not prove the browser sent cookies or that real session auth/CSRF token issuance works. For production policies, add integration tests with real tokens/cookies and tenant-scoped objects. Do not skip asserting business HTTP statuses, `Location`, and returned payloads.

## 20. Test Matrix for Credentialed Requests

| Test Case | Expected |
|---|---|
| Trusted Origin + `include` + eligible cookie | Exact ACAO + `ACAC: true`; JS can read |
| ACAO `*` + `include`, even with no cookie | Browser blocks |
| Right ACAO, missing ACAC | Browser blocks |
| Disallowed Origin | No ACAO granted |
| Preflight JSON `POST` and `X-CSRF-Token` | `2xx`, valid ACAM/ACAH; **no cookie needed** |
| Unapproved header | Preflight rejected |
| Cookie `POST` missing CSRF token | Server rejects |
| User from another tenant | `403`/`404` per policy |
| Trusted Origin receives `401`/`500` error | Browser reads status/error per CORS policy |
| `credentials:same-origin` cross-origin | Browser cookies not sent automatically |
| Cookie blocked as third-party | ACAO/ACAC cannot override policy |
| ACEH includes `Set-Cookie` | JS still cannot read `Set-Cookie` |
| Public stateless API + ACAO `*` | Readable when not using credentials |

```bash
curl -i -X OPTIONS "https://api.example.test/api/orders" \
  -H "Origin: https://app.example.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
```

`curl` **does not enforce CORS**; it only prints headers. Also verify in a real browser/DevTools or Playwright using **two real origins** and test cookies/sessions/CSRF.

## 21. Anti-Patterns to Avoid

| Anti-Pattern | Fix With |
|---|---|
| ACAO `*` alongside `ACAC: true` | Exact origin allowlist |
| Echoing every `Origin` with credentials | Server-side allowlist verification |
| ACAO containing multiple origins | Return only the single matching origin |
| `allowedOriginPatterns("*")` on session APIs | Deny or use a trusted origin registry |
| ACAM/ACAH/ACEH `*` in `include` mode | Explicit values |
| Adding CORS only to `OPTIONS` | Add to actual success/error responses too |
| Requiring cookies on `OPTIONS` | Let CORS processor handle preflight before auth |
| Disabling CSRF to avoid `403` | Design proper CSRF flow for cookie auth |
| Confusing same-site with same-origin | Treat them as two independent policies |
| `mode:no-cors` as a fix | Fix server-side CORS |
| Missing `Vary: Origin` when caching | `Vary` and `private`/`no-store` |
| Testing only with Postman | Browser tests / `MockMvc` |
| Broadly allowing `Origin: null` | Deny unless vetted case-by-case |

## 22. Exercise: Orders SPA with Cookie Sessions

Frontend `https://app.example.test` calls Spring MVC API `https://api.example.test`: `GET` list, `POST` create, `DELETE` by ID. Session cookies, CSRF, and order-owner permissions are required. The backend currently has a **broken** configuration:

```java
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true);
```

Someone proposes disabling CSRF and echoing every `Origin` to "fix CORS."

**Tasks:**

1. Prove ACAO `*` fails with `credentials:include`, even when no cookie is present.
2. Write a `CorsConfigurationSource` trusting only `https://app.example.test`; declare methods and request headers.
3. Compare an `OPTIONS` preflight **without cookies** to an actual `POST` using a session.
4. Write a `fetch` `POST` with JSON, `credentials: "include"`, and `X-CSRF-Token`.
5. Choose `SameSite`/`Secure`/`HttpOnly` cookie attributes considering **cross-origin vs. same-site** and browser policies.
6. Explain why CSRF, object authorization, and CORS are three distinct checks.
7. Write `MockMvc` tests for trusted/untrusted `Origin`, `OPTIONS`, `401`, `403`, `POST` missing CSRF, and `Location`.
8. Verify in a browser that the real cookie works, `Location` is readable, `Set-Cookie` is not readable, and accessing someone else's order returns `404`.
9. Design a public catalog with ACAO `*` requiring **no credentials**, and test that CORS configurations do not bleed into each other.
10. Describe the risk if a trusted subdomain is taken over and how to revoke that origin's access.

**Acceptance criteria:** trusted `Origin` receives CORS headers on both preflight and actual success/error responses; actual `POST` enforces session/CSRF/owner policies; other origins cannot read private responses.

## 23. Pre-Release Checklist

- [ ] Distinguished origin from site; allowlist matches exact scheme/host/port.
- [ ] With `credentials:include`, ACAO is an exact origin and ACAC is `true`; **never `*`**.
- [ ] ACAM/ACAH/ACEH for credentialed flows are listed explicitly, including `Authorization` when needed.
- [ ] `OPTIONS` handles CORS before authentication and requires no browser cookies.
- [ ] Actual `2xx`/`4xx`/`5xx` responses for trusted origins carry CORS headers.
- [ ] Neither arbitrary `Origin` echoing nor broad `allowedOriginPatterns` is used.
- [ ] Cookie `SameSite`/`Secure`/`HttpOnly`/`Domain` and third-party policies are verified.
- [ ] CSRF and object-level authorization remain actively enforced.
- [ ] `Vary: Origin` and `private`/`no-store` cache policies are properly set.
- [ ] `Set-Cookie` is not JS-readable; `Location` is exposed when needed.
- [ ] No conflicting CORS configs across gateway/Spring MVC/Security.
- [ ] `MockMvc` and browser tests cover cookies, wildcards, preflights, errors, and security.
- [ ] Public wildcard routes are separated from private cookie-auth APIs.

## 24. Conclusion

**Credentialed cross-origin requests** allow scripts to read responses only when the browser sees an ACAO matching the **specific origin** and `Access-Control-Allow-Credentials: true`. **`Access-Control-Allow-Origin: *` cannot be used with Fetch `credentials:"include"`**; method, header, and exposed-header wildcards carry corresponding restrictions.

To deploy safely, distinguish **origin from site**, preflight from actual requests, and browser credentials from bearer headers; configure allowlists, cookies/CSRF, cache policies, and Spring Security in the right order. Ultimately, **CORS is not authentication or authorization**: whether or not a browser can read a response, the server must verify user, tenant, and object permissions on every request. Only testing with both **`MockMvc` and real browsers** uncovers all wildcard, cookie, and security bugs.
