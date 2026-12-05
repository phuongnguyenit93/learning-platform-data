# Testing CORS Preflight and Rejected Origins

## Learning Objectives

This lesson belongs to the **Servlet Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. It focuses on verifying CORS configuration at the boundary between the browser and Spring Security, especially when an `OPTIONS` preflight arrives before the actual request or when the `Origin` is not on the allowlist.

After this lesson, learners can:

1. Distinguish **same-origin, cross-origin, same-site**, preflight, simple requests, actual CORS requests, and requests that do not go through a browser at all.
2. Determine when a browser generates a preflight based on method, request headers, and `Content-Type`; identify `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Interpret the response headers `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Allow-Credentials`, `Access-Control-Max-Age`, `Access-Control-Expose-Headers`, and `Vary`.
4. Configure `CorsConfigurationSource` and `HttpSecurity.cors()` to handle preflight **before requiring authentication**, without allowing unintended origins or disabling CSRF.
5. Write `MockMvc` tests for allowed origins, rejected origins, invalid methods/headers, credentialed CORS, out-of-scope routes, preflights without cookies, and actual requests without authentication.
6. Recognize the differences between HTTP `403 Invalid CORS request`, `401`, `302 /login`, `403` CSRF, and browser "blocked by CORS policy" errors.
7. Test CORS across **two request round-trips**: a valid preflight **does not prove** the actual POST will be authenticated, authorized, or have a valid CSRF token.
8. Test reverse proxy/CDN, preflight cache, `Vary`, duplicated CORS headers, forwarded origin/host, and multiple `SecurityFilterChain` configurations.
9. Run browser E2E tests with real origins, credentials mode, and SameSite cookies; distinguish `MockMvc` results from browser behavior.
10. Explain why **CORS is not a CSRF defense layer, not authentication or API authorization**, and when independent token/session/Origin/Fetch Metadata checks must remain in place.

## 1. Real-World Problem: The Browser Asks Permission Before Sending a Request

Assume the system has:

~~~text
Frontend SPA:       https://portal.example.net
Spring API Servlet: https://api.example.com
Untrusted Origin:   https://attacker.example.org
Internal worker:    a Java service calling the backend HTTP API directly
~~~

The SPA calls the API to create an order:

~~~javascript
const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: "P-100", quantity: 2 })
});
~~~

This is a **cross-origin** request because the scheme + hostname + port of the SPA differ from the API. The browser typically sends a **preflight OPTIONS** request first to ask whether the server allows that origin/method/headers in a CORS context.

~~~mermaid
sequenceDiagram
    participant SPA as Browser at portal.example.net
    participant API as Spring Servlet API
    SPA->>API: OPTIONS /api/orders
    Note over SPA,API: Origin, Access-Control-Request-Method=POST,<br/>Access-Control-Request-Headers=content-type,x-csrf-token
    API-->>SPA: 200 OK + valid Access-Control-Allow-*
    SPA->>API: POST /api/orders + session cookie + CSRF header if policy allows
    API->>API: Authentication, CSRF, authorization, business validation
    API-->>SPA: 201/401/403/422... + CORS response headers
~~~

**Keep two different questions clearly separated:**

- **CORS preflight:** Is the browser allowed to proceed with a **cross-origin JavaScript request** using the declared method/headers?
- **Spring Security/business:** Does the actual POST have a valid user, correct CSRF token, and permission to create an order?

A successful preflight does not create a session, does not grant roles, and does not exempt POST from `CsrfFilter`.

### 1.1. Why Doesn't Preflight Usually Carry Cookies?

Preflight is performed by the browser to negotiate CORS policy, and under the Fetch model, a normal preflight request **does not include user credentials**, even when the actual fetch uses `credentials: "include"`. Therefore `OPTIONS` may reach the server without `JSESSIONID` or `Authorization`.

If the authentication layer requires cookies before CORS is processed, the server may return `401`/`302` and the browser blocks the actual request even though the origin is valid. This is why **CORS must be processed before Spring Security authentication checks** for preflight.

Some browsers/platforms have differences in client TLS certificate details; do not use implementation exceptions to design around an assumption that "preflight must have a session cookie."

### 1.2. Three-Layer Model

~~~mermaid
flowchart LR
    B[Browser JS at origin A] --> C{Browser CORS / preflight}
    C -->|Preflight allowed| S[Spring Security Filters]
    C -->|Not allowed| X[Browser blocks JS request / response]
    S --> A[Authentication]
    A --> T[CSRF and Authorization]
    T --> V[Controller and Service]
~~~

**Note:** The browser enforces the policy; the server only emits response headers for the browser to evaluate. An HTTP client such as `curl`, Java `HttpClient`, or Postman is not constrained by browser SOP/CORS. Seeing `200` in `curl` does not prove JavaScript from an attacker site can read the response; conversely, a browser reporting a CORS error does not prove the backend rejected all side effects.

## 2. Origin, Site, CORS, and CSRF: Four Different Concepts

### 2.1. An Origin Consists of Scheme, Host, and Port

~~~text
https://portal.example.net
https://portal.example.net:8443
http://portal.example.net
https://api.example.com
~~~

These are four different origins according to the browser definition. URL path and query are **not** parts of the origin. The `Origin` request header has the form scheme/host/port (without a path).

**Site** used in cookie policies such as `SameSite` is a different concept, usually based on the schemeful registrable domain. Two subdomains `https://app.example.com` and `https://api.example.com` are **cross-origin**, yet may be **same-site**.

Therefore:

- A cross-origin fetch may require CORS even when the two hosts are same-site.
- SameSite cookie policy may allow cookies in a same-site context, though the cookie must still match `Domain`/`Path`.
- A CSRF token may still be necessary when the browser automatically sends session cookies, even between same-site subdomains.
- CORS is not an authorization check per project/order/user.

### 2.2. Same-Origin Requests Do Not Need CORS

A page at `https://api.example.com` calling `fetch("/api/orders")` from that same origin does not need CORS to read the response. If the browser sends `Origin` on certain same-origin methods, that **does not automatically turn the request into cross-origin**.

A unit test sending `Origin: https://api.example.com` is still useful for checking server configuration, but it cannot substitute for testing from another real frontend origin.

### 2.3. CORS Only Controls Browser JS Access to Cross-Origin Resources

CORS answers whether JavaScript from origin A can access the response of origin B with the corresponding method. It is **not** user authentication, does not grant `ROLE_USER`, and does not prevent every kind of cross-origin request from being sent.

An HTML form can submit a cross-site POST without using JavaScript CORS fetch; with credential cookies allowed, the request can still reach the server. The fact that attacker JS cannot read the response **does not stop** the server from executing an update if the endpoint lacks CSRF protection.

### 2.4. Browser, curl, and M2M Differ

| Client | Enforces browser CORS? | What must be checked on the server? |
|---|---|---|
| Browser SPA using cross-origin `fetch` | Yes | CORS, authentication, CSRF when using cookies, authorization |
| Cross-site browser form submit | Does not go through normal CORS preflight | CSRF/token, session cookie, business authz |
| Browser top-level 302 navigation | Does not need CORS to navigate | Redirect URI, session, auth protocol |
| Java backend HTTP client | No | Credential/token validation, TLS, authorization |
| Postman/curl | No | Same server validations as backend clients |
| Server-to-server webhook | No | Signature/replay/idempotency; do not treat Origin as auth |

**Testing objective definition:** in this lesson, we want to prove the server provides CORS policy **only for approved frontends**, the browser enforces that policy, and security filters still execute on actual requests.

## 3. What Is Preflight and When Does the Browser Create One?

### 3.1. `OPTIONS` Requests Have an Identifying Trio of Headers

Preflight example:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://portal.example.net
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Meaning:

- **`Origin`:** origin of the JavaScript context issuing the request.
- **`Access-Control-Request-Method`:** method of the **actual request to be sent**, not the method of the preflight itself.
- **`Access-Control-Request-Headers`:** names of non-safelisted/request headers the browser intends to send (e.g., `content-type`, `x-csrf-token`); may be absent if not needed.
- **`OPTIONS`:** method of the preflight, **not** the method that the order-creation controller should execute.

Spring and browsers identify a CORS preflight by `OPTIONS` + `Origin` + `Access-Control-Request-Method`. An `OPTIONS` request lacking these headers is not treated as a CORS preflight by default.

### 3.2. Examples of Requests That Commonly Trigger Preflight

| Actual request from browser JS | Usually triggers preflight? | Reason |
|---|---|---|
| `GET` with safelisted headers, simple request | Usually no | Method/headers qualify as CORS-safelisted |
| `HEAD` with safelisted headers | Usually no | Safelisted method |
| `POST` with `Content-Type: application/x-www-form-urlencoded` and safelisted headers | Usually no | Safelisted method/headers, subject to request details |
| `POST` with `Content-Type: text/plain` | Usually no | Content type safelisted under Fetch constraints |
| `POST` with `Content-Type: multipart/form-data` | Usually no | Conditionally safelisted; browser generates boundary |
| `POST` with `Content-Type: application/json` | **Yes** | JSON is not a CORS-safelisted content type |
| `POST` with `X-CSRF-TOKEN` | **Yes** | Non-safelisted custom request header |
| `GET` with `Authorization: Bearer ...` | **Yes** | Authorization header is not safelisted |
| `PUT`/`PATCH`/`DELETE` | **Yes** | Non-safelisted methods |
| `GET` adding `X-Request-ID` | **Yes** | Non-safelisted custom header |
| `POST` using credential cookies with no non-safelisted method/headers | **Not preflighted because of cookies** | Credentials mode alone does not trigger preflight |

These are the typical outcomes; the Fetch standard has detailed conditions on header values, content types, request modes, and cases such as CORS-unsafe request-header names. **Do not write server logic assuming every POST has a preflight.**

### 3.3. The Server Should Not "Self-Preflight" on Behalf of the Browser

The server receives an `OPTIONS` request and checks allowed origin/method/headers. The actual request **might never be sent** if the browser rejects the response, while an attacker using a client not bound by CORS can still call the API directly.

Therefore do not count OPTIONS requests as authorized users; do not create orders, initiate payments, or invoke business services during preflight.

### 3.4. Preflight and Actual Request Diagram

~~~mermaid
sequenceDiagram
    participant JS as SPA JavaScript
    participant Browser as Browser CORS engine
    participant Filter as CorsFilter / Security CORS
    participant Auth as Spring Security & controller

    JS->>Browser: fetch POST JSON with X-CSRF-TOKEN
    Browser->>Filter: OPTIONS Origin + Request-Method + Request-Headers
    Filter->>Filter: Check origin, method, headers, credentials
    alt Policy allows
        Filter-->>Browser: 200 + Allow-Origin/Methods/Headers
        Browser->>Auth: POST JSON + Cookie/CSRF if valid
        Auth-->>Browser: HTTP 201/401/403 + CORS policy
        Browser-->>JS: Response or CORS failure
    else Policy denies
        Filter-->>Browser: 403 / no CORS allow headers
        Browser-->>JS: TypeError / CORS error; actual POST not sent
    end
~~~

For a request that **does not require preflight**, the browser may send the actual request immediately; if the origin is disallowed, the backend may still process the request before the browser decides **not to let JS read the response**. Keep this boundary in mind when designing CSRF and server authorization.

## 4. Valid CORS Preflight Responses

### 4.1. HTTP Example for an Approved Frontend

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://portal.example.net
Access-Control-Allow-Methods: GET,POST,PATCH,DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

The status may be `200` or another success status depending on the CORS processor/server. What the browser cares about is that the response satisfies the CORS protocol, **not strictly one fixed status code**. Spring's `CorsFilter` typically returns `200` for valid preflight.

`Access-Control-Allow-Credentials: true` only applies when the application allows credentialed cross-origin requests; it does not make preflight automatically carry cookies.

### 4.2. Meaning of Each Response Header

| Header | Purpose | Common mistakes |
|---|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response | Do not use `*` with credentialed CORS |
| `Access-Control-Allow-Methods` | Actual methods the browser is allowed to use | Do not allow only `OPTIONS` while omitting needed `POST` |
| `Access-Control-Allow-Headers` | Request header names allowed on the actual request | Forgetting `Content-Type`, `Authorization`, or `X-CSRF-TOKEN` |
| `Access-Control-Allow-Credentials` | Allows cross-origin credentialed responses when set to `true` | Does not authenticate user/role; credentials must still be valid |
| `Access-Control-Max-Age` | Suggests how long preflight results may be cached | Browsers apply their own caps; policy changes may not appear immediately |
| `Access-Control-Expose-Headers` | Lets JS read non-safelisted response headers of the **actual response** | Not a required header on preflight |
| `Vary` | Helps caches distinguish responses by `Origin` and requested method/headers | Proxies merging/editing/stripping Vary can serve wrong cached policies |

### 4.3. Do Not Confuse Allow-Headers with Expose-Headers

- `Access-Control-Allow-Headers: X-CSRF-TOKEN`: the browser may **send** the `X-CSRF-TOKEN` request header in the actual request after preflight.
- `Access-Control-Expose-Headers: X-Request-ID`: frontend JavaScript may **read** the `X-Request-ID` header from the actual response if CORS passes.

The two lists govern **two different data directions**. Do not put `Set-Cookie` into exposed headers expecting JavaScript to read it: `Set-Cookie` is a forbidden response header name, and the browser blocks frontend JS from accessing it that way.

### 4.4. Credentialed CORS Requires a Specific Origin

With `credentials: "include"` and session cookies, the actual response must contain `Access-Control-Allow-Origin` matching the **exact request origin**, together with `Access-Control-Allow-Credentials: true`; wildcard `*` is invalid for credentialed responses.

~~~http
# Invalid for JS credentialed fetch:
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

CORS only lets frontend code from that origin **read the response via JS**. The session cookie must still satisfy `Domain`, `Path`, `Secure`, `SameSite`, and browser third-party cookie policies. The `Access-Control-Allow-Credentials` response header **does not force the browser to send cookies** regardless of SameSite.

### 4.5. Vary Must Be Considered When Caching Responses by Origin

If the API allows two frontends `portal.example.net` and `admin.example.net`, the server may return different `Access-Control-Allow-Origin` values based on `Origin`. A shared cache that does not key on Origin could serve response headers or content to the wrong client.

CORS processors usually add `Vary: Origin` and possibly `Access-Control-Request-Method` / `Access-Control-Request-Headers`. Test at the **public edge** behind any proxy/CDN, not just in MockMvc. For private user data, also verify `Cache-Control` and authentication/tenant-aware cache keys; **Vary does not replace authorization checks**.

## 5. Rejected Preflight: Origin, Method, and Headers Are Three Distinct Causes

### 5.1. Origin Not on the Allowlist

For example, an attacker serves JavaScript from `https://attacker.example.org`:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://attacker.example.org
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

With the default Spring CORS processor and an origin allowlist that does not contain this origin, the result is typically:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: text/plain

Invalid CORS request
~~~

The exact message, status, and other headers can vary by Spring version, proxy, or custom `CorsProcessor`. The stable test goal is **not granting `Access-Control-Allow-Origin: https://attacker.example.org`** and ensuring the browser **is not allowed to send the actual request based on that preflight**.

**Do not assert status 403 alone while ignoring headers:** A proxy might return 200 with missing CORS allow headers; the browser still blocks. Another server might reject differently. For tests using Spring's `DefaultCorsProcessor` and a known configuration, `403` is a useful assertion.

### 5.2. Valid Origin but Disallowed Method

The server only allows `GET` and `POST` on this route. The browser asks:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://portal.example.net
Access-Control-Request-Method: DELETE
~~~

Even though `Origin` is valid, the **DELETE** method is not in the policy for that route; the preflight must be rejected. Do not automatically enable all HTTP methods just because the frontend "uses REST."

Test the **method the browser intends to send** in `Access-Control-Request-Method`. Handling OPTIONS validly does not mean allowed-methods must contain OPTIONS; the browser is asking about the actual method.

### 5.3. Valid Origin and Method, Invalid Request Headers

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://portal.example.net
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-admin-override
~~~

If the allowlist only includes `Content-Type`, `X-CSRF-TOKEN`, and `X-Request-ID`, the `X-Admin-Override` header must be blocked at preflight.

**Note:** A CORS header allowlist does not replace business authorization checks. Even if a non-browser attacker sends `X-Admin-Override` directly, the server must **never trust that header as admin privilege**.

### 5.4. "null" Origin and Malformed Origins

Browsers may send:

~~~http
Origin: null
~~~

in opaque origin contexts, sandboxed iframes, `file:`, and special environments. `null` is not a hostname that is "safe because it has no domain"; if null origin is allowed, many unrelated contexts share the same value. By default **do not include `"null"` in allowed origins** unless there is a genuine requirement, threat model, authorization model, and targeted tests.

Unusual origins such as `https://portal.example.net.evil.invalid`, origins with a different port, or `http` scheme instead of `https` must also be rejected if policy allows only exact `https://portal.example.net`.

### 5.5. Cases Prone to False Positives

| Test | Correct conclusion | Mistake to avoid |
|---|---|---|
| OPTIONS without `Origin` | Not a standard CORS preflight | Calling every OPTIONS request a preflight |
| OPTIONS with `Origin` but without `Access-Control-Request-Method` | May be an actual-style CORS OPTIONS request depending on config, not a preflight | Asserting it must definitely return Allow-Methods |
| `Origin: https://portal.example.net` + method DELETE | Origin passes, method fails | Checking only allow-origin |
| `Origin: https://attacker.example.org` + method POST | Origin fails | Checking only status while response still includes attacker ACAO |
| `Origin: null` | Untrusted by default | Allowing it because there is no host |
| `Origin: https://portal.example.net:8443` | Different from default port 443 | Using `startsWith` to allow |
| `Origin: http://portal.example.net` | Different scheme | Allowing both HTTP and HTTPS carelessly |
| `Origin: https://sub.portal.example.net` | Different host | Enabling wildcard subdomains unnecessarily |

## 6. Spring Security Servlet: Where CORS Runs Relative to the Security Filter Chain

### 6.1. Preflight Needs to Be Processed Before Authentication

Common Spring Boot Servlet flow:

~~~mermaid
flowchart TD
    A[Servlet container] --> P{Does reverse proxy/WAF handle OPTIONS?}
    P -->|Forward| S[Spring Security FilterChainProxy]
    S --> C[Spring CORS integration]
    C -->|Valid preflight| R[Return CORS response, do not call controller]
    C -->|Invalid preflight| X[Reject via CorsProcessor]
    C -->|Actual browser request| F[Authn + CsrfFilter + authorization]
    F --> D[DispatcherServlet -> Controller/Service]
    P -->|Proxy responds early| E[Proxy response; Spring does not run]
~~~

Spring Security documentation recommends **CORS must be processed before Spring Security**, because preflight does not carry session cookies. Configure `http.cors(Customizer.withDefaults())` with an appropriate `CorsConfigurationSource` to integrate CORS processing into the security chain.

**There is no need** to add application-wide `requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()` for CORS to work once the CORS filter is properly positioned. PermitAll for OPTIONS **does not automatically generate** `Access-Control-Allow-Origin` or validate requested methods/headers.

### 6.2. Logical Order

~~~text
Browser OPTIONS preflight
  -> CORS policy checks Origin + requested method/headers
  -> if valid: CORS processor handles and terminates OPTIONS
  -> does not require JSESSIONID/Bearer/CSRF
  -> browser can decide whether to send actual request

Browser POST actual request
  -> CORS policy permits origin (for the browser)
  -> Spring Security filters check CSRF and authentication
     (actual filter ordering may let CsrfFilter block before auth)
  -> AuthorizationFilter/service checks permissions if request proceeds
  -> Controller processes and responds.
~~~

Detailed filter ordering can vary by Spring version and chain configuration; however, **the contract to test** is that valid preflight is processed before authentication is demanded. A valid CORS HTTP response on preflight **does not prove** the actual request is authorized.

### 6.3. Why `OPTIONS permitAll` Can Mask Bugs

Example configuration without a CORS processor:

~~~java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
    .anyRequest().authenticated()
)
~~~

This can let `OPTIONS` pass authorization, yet the browser still needs the **proper `Access-Control-Allow-*` headers**. The result may be 200/404/405 from the framework or controller without ACAO, so the browser blocks it.

Conversely, if the CORS filter rejects an origin, adding permitAll for OPTIONS **should not** turn an attacker origin into an allowed one. Fix the allowlist/configuration and filter order properly instead of widening access.

### 6.4. Do Not Attach Uncoordinated Duplicate CorsFilters

CORS can be configured in:

- `CorsConfigurationSource` combined with `HttpSecurity.cors()`;
- MVC `WebMvcConfigurer.addCorsMappings` / per-controller `@CrossOrigin`;
- A standalone `CorsFilter` bean or filter registration;
- API gateway / reverse proxy / CDN.

If multiple layers write headers, the response may contain **two `Access-Control-Allow-Origin` headers** or conflicting policies. Browsers can reject duplicate ACAO headers even when developers think "the allowlist is right."

Choose a **clear policy owner**. If Spring Security uses MVC configuration, test the exact route + filter chain; if a gateway handles preflight first, run gateway integration tests and verify Spring still protects actual requests.

## 7. Complete Servlet Configuration Using an Origin Allowlist

### 7.1. Example with Cookie Session and Spring CSRF

Assume a browser web application uses session cookies; frontend `https://portal.example.net` calls `/api/**` on backend `https://api.example.com`, requiring credentials and a dedicated CSRF token for unsafe requests.

~~~java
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
class ServletCorsSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        // Approved frontend only; scheme/host/port must match.
        cors.setAllowedOrigins(List.of(
            "https://portal.example.net"
        ));

        // Only business methods actually used.
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PATCH"
        ));

        // Headers the frontend actually sends.
        cors.setAllowedHeaders(List.of(
            "Content-Type",
            "X-CSRF-TOKEN",
            "X-Request-ID"
        ));

        // Response headers JavaScript is permitted to read.
        cors.setExposedHeaders(List.of("X-Request-ID"));

        // Allow browser credentialed fetch from the specific origin.
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            // Cookie-session browser app: keep CSRF enabled.
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Assumptions explained:**

- `CorsConfigurationSource` is the bean Spring Security uses when `http.cors(withDefaults())` is called.
- The policy is registered only for `/api/**`; there is no need to open CORS for HTML/login/management routes.
- Valid origin is **exact `https://portal.example.net`**; `https://attacker.example.org` is disallowed.
- Methods are only GET/POST/PATCH, so DELETE tests are rejected.
- Allowed headers are `Content-Type`, `X-CSRF-TOKEN`, and `X-Request-ID`, so `X-Admin-Override` tests are rejected.
- `setAllowCredentials(true)` does not create a session and does not authenticate. The application must still configure `Secure; HttpOnly; SameSite` cookies appropriate for cross-site browser requests, CSRF token bootstrapping, and authorization.
- Actual `/api/orders`, `/api/orders/{id}` endpoints and controller fixtures **are not automatically created** by the security config.
- `formLogin` creates standard web-app login entry points, so unauthenticated XHR actual requests might receive redirects depending on entry point; if an API expects `401 JSON`, configure a route-specific authentication entry point.
- This configuration is **not simultaneously a configuration for M2M Bearer-only APIs**; if the system serves both, separate the filter chains and credential contracts clearly.

### 7.2. Why Not Use Wildcard Origin with Credentials?

Wrong:

~~~java
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true);
~~~

Spring's `CorsConfiguration` validates configuration and can reject `allowedOrigins("*")` combined with `allowCredentials(true)`; browsers also reject `ACAO: *` on credentialed requests.

When multiple origins are approved, list them explicitly:

~~~java
cors.setAllowedOrigins(List.of(
    "https://portal.example.net",
    "https://admin.example.net"
));
~~~

If using `setAllowedOriginPatterns` in multi-subdomain environments, patterns must be strictly governed and covered by negative tests. `*.example.net` can accidentally trust a subdomain controlled by a partner or attacker; do not use patterns merely to avoid maintaining an explicit allowlist.

### 7.3. Case-Sensitive and Exact Origin Matching

An origin consists of scheme + host + port. `https://portal.example.net` differs from:

~~~text
http://portal.example.net          # different scheme
https://portal.example.net:8443    # different port
https://portal.example.net.evil.invalid
https://sub.portal.example.net     # different host
null                                # opaque origin
~~~

Do not hand-write:

~~~java
if (origin.startsWith("https://portal.example.net")) {
    // Wrong: attacker origin with the same prefix!
}
~~~

Let Spring's CORS processor enforce the exact `allowedOrigins` allowlist. If an organization needs dynamic tenant origins, load them only from controlled, audited data; never blindly reflect any incoming `Origin` header.

### 7.4. CORS Config Across Multiple Security Chains

An app with `/api/browser/**` using session cookies and `/api/m2m/**` using Bearer-only auth:

- The browser route can grant CORS for the portal and keep CSRF enabled.
- The M2M route does not need CORS if only backend workers call it; if an SPA JS Bearer client also calls it, evaluate a separate policy.
- `HttpSecurity.cors()` must be applied on the chain **that matches the route**, not just another chain.
- `securityMatcher` and `@Order` determine which chain is chosen; the first matching chain processes the request.
- An `OPTIONS /api/browser/orders` request can land on the wrong chain if matchers only consider POST; test actual matcher selection for OPTIONS.
- Do not configure `permitAll()` on `/**` or disable CSRF app-wide just because preflight got a 401.

### 7.5. Guidance for Multiple CORS Origins Without Broadening Access

For SPAs across environments, create environment-specific approved configs (local dev/production) and do not allow `Origin: http://localhost:3000` in production without justification. If ever permitted temporarily, document the risk, restrict routes/user data, and verify protections from local origins.

**Do not** rely on a CORS hostname as a "partner" signal to map roles or tenants: a compromised site or XSS on an allowed origin can still send requests using browser credentials within the user's scope, so the backend must still enforce authentication, CSRF, and resource ACLs.

## 8. Cookies, Credentials, and CSRF on the Actual Request

### 8.1. AllowCredentials Does Not Force the Browser to Send Cookies

For a cross-site credentialed fetch to actually send a session cookie:

- The JavaScript request uses `credentials: "include"` when cross-origin.
- The cookie has matching `Domain`/`Path`/`Secure` attributes and is not expired.
- For cross-site subresource/fetch requests, `SameSite=Lax/Strict` cookies are usually **not sent**; `SameSite=None; Secure` is necessary in many models, though still insufficient if the browser blocks third-party cookies.
- An `HttpOnly` cookie cannot be read by JavaScript; that does not prevent the browser from sending the cookie.
- The server must return proper allowed origin/credentials headers if browser JS is allowed to read the credentialed response.

### 8.2. Different Statuses After Preflight Passes

Once preflight succeeds, the actual POST can produce:

| Actual POST | Server result | Meaning |
|---|---|---|
| No session, valid CSRF token or CSRF exempt | `401` or `302 /login` per entry point | CORS passed, authentication missing |
| No session and missing CSRF on unsafe POST | May return `403` from CsrfFilter before auth entry point | Distinguish CSRF failure from authentication failure |
| Has session, missing CSRF token | Typically `403` | Blocked by CSRF |
| Valid CSRF, user lacks permission to create order | `403`/`404` per policy | Blocked by authorization |
| Authorized user, invalid payload | `400`/`422` | Blocked by business validation |
| Authorized user, valid CSRF, valid payload | `201` | Controller/service processes request |
| Browser fetch blocked from reading response due to missing ACAO on error handler | JS reports CORS error even though backend returned a status | Response policy on error paths is inconsistent |

**Preflight success != API success.** Tests must observe both requests and appropriate responses; never turn `/api/orders` into `permitAll()` just to "make CORS stop failing."

### 8.3. CSRF Header Token Can Trigger Preflight

A session-based SPA reads the CSRF token from a bootstrap endpoint or properly designed cookie repository, then sends:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: "P-100" })
});
~~~

`X-CSRF-TOKEN` is a **non-safelisted request header**, so preflight may ask permission to send it. However, Spring CORS allowing that header name **does not validate the CSRF token value**. `CsrfFilter` compares the submitted token against the expected repository after preflight on the actual POST.

### 8.4. CSRF Tokens Must Not Be Conflated with OAuth State

An SPA/Servlet RP may use OAuth/OIDC login with `state`/nonce/PKCE on callback, then establish a browser session. Those login protocol tokens **do not replace** CSRF tokens on business POST endpoints. When OIDC callback fails state validation, fix the repository/cookie/redirect; when POST lacks CSRF, fix token bootstrapping/handler/session. Do not call `csrf.disable()` to fix CORS preflight.

### 8.5. Cookie APIs and Double-Submit Must Be Designed Properly

If `CookieCsrfTokenRepository` is used so an SPA can read the CSRF cookie, Spring Security can use distinct request handlers for raw cookie tokens vs. masked form tokens (for BREACH protection). Modern Spring Security samples document SPA-specific configuration; test the actual HTTP token and callback flow for your Spring Security version. **Never** set `HttpOnly=false` on the session cookie; if JS needs to read a CSRF cookie, that applies only to the **cookie holding the CSRF token**, never the session ID.

## 9. Designing a Servlet CORS Test Suite with MockMvc

### 9.1. Split Tests by Layer

Do not collapse everything into one assertion that "OPTIONS returns 200." Organize tests into groups:

1. **CORS preflight contract:** origin/method/headers/credentials/Max-Age/Vary, requiring no authenticated user.
2. **Actual CORS response contract:** allowed origins receive ACAO/ACAC on corresponding GET/POST, including 401/403 when security/proxy enforces them.
3. **Authentication and CSRF:** passing preflight does not allow a POST lacking session/CSRF.
4. **Business authorization:** a user with valid CSRF but wrong role/tenant still cannot mutate data.
5. **Browser integration:** does the browser actually send preflight, handle credentials, enforce CORS, SameSite cookies, and cache?
6. **Public edge:** do ingress/CDN/WAF forward OPTIONS and preserve `Vary`/ACAO properly?

`MockMvc` fits groups 1–4 well for Spring MVC/Security, **but it is not a browser** and does not decide on its own whether to issue OPTIONS before POST.

### 9.2. Test Dependencies

A typical Spring Boot Servlet test profile includes:

~~~text
spring-boot-starter-test
spring-security-test
~~~

Use `@SpringBootTest` + `@AutoConfigureMockMvc` to load the real `SecurityFilterChain` and `CorsConfigurationSource`, without mocking `CorsFilter`/CSRF filter. If using `@WebMvcTest`, import the exact security/CORS configuration under test; omitting it can produce an MVC slice test **that lacks production policy**.

### 9.3. Building a Preflight with Request Headers

Core snippet:

~~~java
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD;
import static org.springframework.http.HttpHeaders.ORIGIN;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;

mvc.perform(options("/api/orders")
        .header(ORIGIN, "https://portal.example.net")
        .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
        .header(
            ACCESS_CONTROL_REQUEST_HEADERS,
            "content-type,x-csrf-token"));
~~~

**Do not** attach `.with(user("alice"))`, `.with(csrf())`, or `JSESSIONID` to preflight when simulating a standard browser. A valid preflight must succeed **even with no session cookie**.

### 9.4. Preflight Test Suite for Allowed Origins

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_MAX_AGE;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD;
import static org.springframework.http.HttpHeaders.ORIGIN;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsPreflightAllowedTests {

    @Autowired MockMvc mvc;

    @Test
    void allowedOriginPostAndHeadersPassWithoutCookie()
            throws Exception {

        mvc.perform(options("/api/orders")
                .header(ORIGIN, "https://portal.example.net")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(
                    ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://portal.example.net"))
            .andExpect(header().string(
                ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")))
            .andExpect(header().string(
                ACCESS_CONTROL_ALLOW_HEADERS,
                containsString("x-csrf-token")))
            .andExpect(header().string(
                ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"))
            .andExpect(header().string(
                ACCESS_CONTROL_MAX_AGE, "600"));
    }

    @Test
    void allowlistedGetPreflightAlsoSucceeds()
            throws Exception {

        // GET only needs preflight if the JS request includes
        // non-safelisted headers or corresponding conditions.
        mvc.perform(options("/api/orders")
                .header(ORIGIN, "https://portal.example.net")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "GET")
                .header(ACCESS_CONTROL_REQUEST_HEADERS,
                    "x-request-id"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://portal.example.net"));
    }
}
~~~

These assertions match **the configuration in section 7** and the default Spring `CorsProcessor`. If an application modifies `CorsConfigurationSource`, update origins/headers/methods/status to match the new contract; **never make tests pass by opening wildcards**.

### 9.5. Checking `Vary` Without Relying on Single-Line Formatting

`Vary` may be returned as multiple header lines or one comma-separated line depending on the proxy/servlet API. Avoid matching the entire header against one rigid string. For example:

~~~java
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.http.HttpHeaders.VARY;

// After mvc.perform(...).andReturn():
MvcResult result = mvc.perform(options("/api/orders")
        .header(ORIGIN, "https://portal.example.net")
        .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
        .header(ACCESS_CONTROL_REQUEST_HEADERS, "content-type"))
    .andExpect(status().isOk())
    .andReturn();

String vary = String.join(",",
    result.getResponse().getHeaders(VARY));

assertTrue(vary.contains("Origin"));
assertTrue(vary.contains("Access-Control-Request-Method"));
assertTrue(vary.contains("Access-Control-Request-Headers"));
~~~

This is a **snippet meant to go inside a test method**, not a standalone Java class. In proxy/CDN environments, check `Vary` on the public HTTP response as well.

### 9.6. Should Both HEAD and PATCH Be Tested?

If allowed methods include `GET`, `POST`, and `PATCH`, test that **PATCH** is allowed and **DELETE** is rejected. `HEAD` is not automatically allowed merely because `GET` is permitted in a security matcher; `CorsConfiguration` and controller semantics must be explicit. If clients use HEAD, configure and test it per the actual contract.

### 9.7. Distinguish "No Cookie" from "No Headers"

Preflight has **Origin + Access-Control-Request-Method**, but does not need cookies. A preflight may omit `Access-Control-Request-Headers` if the actual request uses no headers requiring permission. Do not write an internal filter requiring `X-CSRF-TOKEN` on **OPTIONS**; the CSRF token is sent on the **actual POST** once the browser is permitted to send the custom header.

## 10. MockMvc: Rejected Origins

### 10.1. Testing Exact Origins Not on the Allowlist

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN;
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD;
import static org.springframework.http.HttpHeaders.ORIGIN;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsPreflightDeniedOriginTests {

    @Autowired MockMvc mvc;

    @Test
    void rejectsUnknownOrigin() throws Exception {
        mvc.perform(options("/api/orders")
                .header(ORIGIN, "https://attacker.example.org")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void rejectsLookalikeHost() throws Exception {
        mvc.perform(options("/api/orders")
                .header(ORIGIN,
                    "https://portal.example.net.evil.invalid")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void rejectsDifferentScheme() throws Exception {
        mvc.perform(options("/api/orders")
                .header(ORIGIN, "http://portal.example.net")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void rejectsUnexpectedPort() throws Exception {
        mvc.perform(options("/api/orders")
                .header(ORIGIN,
                    "https://portal.example.net:8443")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void rejectsOpaqueNullOrigin() throws Exception {
        mvc.perform(options("/api/orders")
                .header(ORIGIN, "null")
                .header(ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
~~~

These tests describe the behavior of the default Spring CORS processor on `/api/**`. If the backend has no CORS config for a path, Spring/security/proxy may respond differently; assertions should align with the **deployment contract**, while the core invariant remains that the attacker origin **is not allowed**.

### 10.2. Test Methods and Headers Too, Not Just Origins

~~~java
import static org.springframework.http.HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS;

@Test
void deniesDisallowedDeleteMethod() throws Exception {
    mvc.perform(options("/api/orders")
            .header(ORIGIN, "https://portal.example.net")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "DELETE"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            ACCESS_CONTROL_ALLOW_ORIGIN));
}

@Test
void deniesUnexpectedCustomHeader() throws Exception {
    mvc.perform(options("/api/orders")
            .header(ORIGIN, "https://portal.example.net")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-admin-override"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            ACCESS_CONTROL_ALLOW_ORIGIN));
}
~~~

Place these two methods inside a test class that already has `@Autowired MockMvc mvc` and the corresponding static imports.

**Important:** Being rejected by CORS due to `x-admin-override` does not mean the server enforces authorization for "admin override"; controllers/services must still ignore or block self-asserted headers from untrusted clients.

### 10.3. Do Not Hand-Roll Suffix Allowlists

If you write custom policy code like:

~~~java
boolean allow = origin.endsWith("example.net");
~~~

it can mistakenly match `https://evil-example.net` or similar hostnames depending on conditions. Use exact origins or a tightly audited pattern; test lookalike hosts, different schemes/ports, arbitrary subdomains, and `null` origin.

### 10.4. Spoofed `Origin` Header Tests Do Not Prove Authentication

A non-browser HTTP client can freely send:

~~~http
Origin: https://portal.example.net
~~~

so `Origin` must never be used as a credential or to check user roles. It is a browser/CORS signal that can serve as an additional defense-in-depth CSRF check when properly designed, **not a replacement for signed token/session authorization**.

## 11. MockMvc: Non-Preflight OPTIONS and Out-of-Policy Routes

### 11.1. OPTIONS Missing the Preflight Headers

~~~java
mvc.perform(options("/api/orders"))
    // Depending on auth/filter/controller, may be 302/401/403/200/405.
    // Do not hardcode status when the goal is request classification.
    .andReturn();
~~~

The goal is to verify that this request **is not automatically granted a CORS policy for any origin**. If the system has a custom OPTIONS handler or special API gateway behavior, test against that explicit contract. Do not configure app-wide OPTIONS permitAll just to make an "OPTIONS without Origin" test return 200.

### 11.2. OPTIONS With Origin but Missing Requested Method

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://portal.example.net
~~~

This is **not a standard preflight** because `Access-Control-Request-Method` is missing. The CORS processor may handle it differently from a preflight and may add actual-style CORS headers or pass it down the chain depending on configuration/stack. Therefore do not assert that it "must return 403" like a denied preflight.

### 11.3. Routes Outside `/api/**`

The example configuration registers CORS policy only for `/api/**`. When a request arrives for:

~~~http
OPTIONS /admin/users HTTP/1.1
Origin: https://portal.example.net
Access-Control-Request-Method: DELETE
~~~

Spring may have no `CorsConfiguration` for this route, or another security chain/proxy handles it. What must be verified is **not unintentionally granting CORS for `/admin/**`**. If the system requires the invariant "all preflights outside `/api/**` return 403," configure an explicit rejection/route policy and test it directly instead of assuming `registerCorsConfiguration("/api/**", cors)` guarantees 403 on all other paths.

### 11.4. OPTIONS Is Not a Business Request

A `@PostMapping("/api/orders")` controller must not be invoked merely because a browser sends preflight for POST. If a test fixture has a counter or mock service, assert:

~~~text
OPTIONS /api/orders with allowed Origin
  -> CORS response
  -> orderService.create(...) calls = 0

OPTIONS /api/orders with attacker Origin
  -> CORS denied
  -> orderService.create(...) calls = 0
~~~

This test suite helps catch custom filters/controllers that trigger side effects on OPTIONS or violate method semantics.

## 12. Actual CORS Requests: Authentication, CSRF, and Authorization Remain Separate

### 12.1. Not Every Actual Request Goes Through Preflight

A safelisted JavaScript `GET` can go **straight** to the server without OPTIONS. A cross-origin HTML form submission can also be sent without browser CORS preflight. Thus **CORS does not guarantee an attacker can never send a request**; every write endpoint still needs server-side authentication/CSRF/authz.

### 12.2. Testing Actual GET with Allowed Origin and Principal

Example assuming `GET /api/orders` returns 200 for user Alice:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

mvc.perform(get("/api/orders")
        .header(ORIGIN, "https://portal.example.net")
        .with(user("alice")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://portal.example.net"))
    .andExpect(header().string(
        ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
~~~

`with(user("alice"))` only creates a mock security principal for the test; it **does not prove the browser has a session cookie** and does not test the login flow. Use real HTTP/session/browser E2E tests to verify cookie persistence/SameSite.

### 12.3. POST With Principal but Without CSRF Is Still Rejected

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mvc.perform(post("/api/orders")
        .header(ORIGIN, "https://portal.example.net")
        .contentType("application/json")
        .content("{\"productId\":\"P-100\",\"quantity\":2}")
        .with(user("alice")))
    .andExpect(status().isForbidden());
~~~

With the sample configuration in section 7 using default CSRF and `/api/orders` not exempted, `CsrfFilter` returns 403 before the controller runs. CORS preflight may have **passed**, yet an actual POST lacking CSRF is still rejected.

### 12.4. POST With a Valid CSRF Token Still Needs Business Permissions

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mvc.perform(post("/api/orders")
        .header(ORIGIN, "https://portal.example.net")
        .contentType("application/json")
        .content("{\"productId\":\"P-100\",\"quantity\":2}")
        .with(user("alice"))
        .with(csrf()))
    // Assumes fixture controller returns 201 when creating an order.
    .andExpect(status().isCreated());
~~~

This is a **test snippet** to place inside a class with `MockMvc mvc` and a controller/service fixture returning 201. `csrf()` only supplies a matching token in the test; it does not prove the API checks object-level authorization. When a user has the wrong tenant/role, the service must still reject and not create an order.

### 12.5. Unauthorized Actual Requests Can Still Carry CORS Headers

From an approved origin, an actual request missing a session may return `302 /login` or `401` depending on the authentication entry point. The CORS processor should still emit the appropriate `Access-Control-Allow-Origin` on the response so browser JS can inspect the status when policy allows.

If an error handler or proxy returns `401` **without ACAO** on the actual response, the browser may only show "blocked by CORS" instead of letting JS observe the status. Test two things independently:

- What actual status/auth error does the backend return?
- Is the browser allowed by CORS policy to read that response?

**Do not fix this by returning 200 to unauthenticated requests.** Fix CORS header ownership on error paths.

### 12.6. Actual Requests from a Denied Origin Must Also Be Protected Server-Side

With a simple cross-origin request that needs no preflight, the browser may send the request before blocking JS from reading the response. Spring's `CorsProcessor` can reject actual CORS requests based on Origin, yet **never build a system that relies on CORS as the sole barrier preventing business mutations**.

Attackers can use non-browser clients with spoofed Origins, or hit another endpoint/gateway bypassing CORS. Authentication, CSRF (for browser ambient credentials), authorization, and idempotency remain the primary defenses.

## 13. Multiple SecurityFilterChains, MVC CORS Mappings, and Filter Ordering

### 13.1. Which Chain Does a Request Enter?

A Spring Servlet application might separate:

~~~text
/api/browser/**  -> session cookie + CSRF + CORS for portal
/api/m2m/**      -> Bearer-only Resource Server
/admin/**        -> browser admin chain, no CORS opened to external SPAs
/actuator/**     -> dedicated management security
~~~

If `OPTIONS /api/browser/orders` is accidentally matched by the M2M chain, the response might be `401` or lack CORS headers. **Early CORS handling only works within the chain or filter that applies to that URL.**

### 13.2. Example Splitting Routes While Keeping Principles Intact

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain m2m(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/m2m/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .formLogin(AbstractHttpConfigurer::disable)
        .httpBasic(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(oauth -> oauth
            .jwt(Customizer.withDefaults()))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browserApi(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/api/browser/**")
        .cors(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .csrf(Customizer.withDefaults())
        .build();
}
~~~

This is an **alternative** to the single-chain config in section 7; if used, the CORS source must also map `/api/browser/**` rather than only `/api/**` from the earlier assumption. Additional chains for login pages/other web routes must be added according to your architecture. Do not copy both snippets into one application without adjusting security matchers and order.

### 13.3. Do Not Apply OPTIONS permitAll to Every Route Because of One SPA

Wrong direction:

~~~java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
    .anyRequest().authenticated())
~~~

This can expose OPTIONS outside the preflight scope while still **missing** CORS allow headers. Define a route-specific CORS source and place preflight handling before authentication. If an explicit OPTIONS matcher is ever required for another design, narrow the path/method scope and test for zero credential side effects.

### 13.4. Servlet CORS in Spring MVC and Spring Security

When Spring MVC is on the classpath, Spring Security can fall back to MVC's CORS configuration if no specific source exists. However, having multiple `CorsConfigurationSource`/filter beans in one app quickly becomes ambiguous.

A controller with:

~~~java
@CrossOrigin(origins = "https://portal.example.net")
@GetMapping("/api/orders")
public java.util.List<String> getOrders() {
    // Fixture data only; production must check user permissions.
    return java.util.List.of("test-order");
}
~~~

can work via MVC CORS mapping, yet do not mix conflicting allowlists across `@CrossOrigin`, `WebMvcConfigurer`, `CorsFilter`, and Spring Security assuming the browser will pick "the strictest config."

**Learning recommendation:** For CORS policies at the Security boundary, use one centralized `CorsConfigurationSource` for API paths, verify headers after Security, and test error paths as well.

### 13.5. When an External Filter Runs Before Spring

If a `CorsFilter` is registered via the Servlet container, it can process preflight **before** `FilterChainProxy`; this can also be valid when intentional. Just do not let both a container `CorsFilter` and `http.cors` emit duplicate headers or enforce two different policies.

Inspect the **actual filter registration order** and **wire response**. Quick fixes like "add another CorsFilter" can turn a 401 failure into duplicate ACAO errors in the browser.

### 13.6. Authentication Entry Point When JS Calls an API

With a browser SPA, an unauthenticated API returning `302 Location: /login` can cause fetch to follow a redirect to HTML, leading the browser to report a CORS or JSON parsing error. Depending on contract, the API may return `401 JSON` instead of 302 while browser navigation login keeps using form/OAuth redirects.

That is a **separate entry point design**, not a reason to drop authentication. CORS must also be emitted appropriately on `401`/`403` responses so browser JS can read and display the message when the origin is approved.

## 14. Cases Where the Browser Reports "CORS Error" for Reasons Other Than the Origin Allowlist

### 14.1. Redirect Before Preflight Succeeds

A preflight might receive:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

because Spring Security/MVC/gateway ran authentication before CORS. Browsers may reject or fail to complete a redirected preflight depending on context/browser, and the console logs a CORS failure.

**Fix:** ensure CORS preflight is handled **before authentication**. Do not create fake login sessions for OPTIONS and do not attach cookies to preflight.

### 14.2. Missing CORS Headers on Error Responses

A request from a valid allowed origin arrives, but the API returns `401`/`403`/`500` via an error handler or proxy without `Access-Control-Allow-Origin`. The browser may mask the original status behind "blocked by CORS policy" when JS tries to read the response.

How to diagnose:

1. Check Network to see if OPTIONS succeeded.
2. Check the **actual response status** in Network/HTTP logs.
3. Inspect ACAO/ACAC on the actual response, not only preflight.
4. Identify whether the error response came from Spring, container, gateway, or CDN.
5. Ensure the allowlist policy is applied consistently, while **never returning 200** to hide auth errors.

### 14.3. Duplicate ACAO from Spring and Nginx

~~~http
Access-Control-Allow-Origin: https://portal.example.net
Access-Control-Allow-Origin: *
~~~

Browsers reject responses with multiple ACAO headers or mismatched origins. If a proxy adds a wildcard while Spring already emits a specific origin, fix **ownership**: one layer owns the policy, or layers coordinate without overwriting/duplicating headers.

Do not expect the browser to pick the "less permissive" header; this is an invalid response under the CORS protocol.

### 14.4. Wildcard with Credentials

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Even if method/headers are permitted, the browser will not expose a credentialed response to the frontend. Return the exact ACAO and ACAC `true` when policy genuinely intends that origin to access with credentials.

### 14.5. Authorization Header Missing from Allowed-Headers

Frontend uses:

~~~javascript
fetch("https://api.example.com/api/profile", {
  headers: {
    "Authorization": `Bearer ${accessToken}`
  }
});
~~~

The browser normally sends a preflight because `Authorization` is not a safelisted request header. If allowed headers only list `Content-Type` and `X-CSRF-TOKEN`, preflight is rejected **even if the token is valid**.

Add `Authorization` to the header allowlist **only for APIs designed to accept Bearer tokens from browsers**. Do not add `Authorization` indiscriminately to cookie-only routes or assume allowing the header validates Bearer tokens; the Resource Server must still validate the token.

### 14.6. Browser Does Not Send Cookies Due to SameSite / Third-Party Cookie Policy

Preflight returns 200 with complete CORS headers, yet the actual POST carries no session cookie because `SameSite=Lax` is omitted on cross-site fetch or the browser blocks third-party cookies.

The backend may return `401`/`302` due to missing authentication, or `403` from `CsrfFilter` if the unsafe POST also lacks a CSRF token. The root cause can still be the **cookie policy/credential contract**, not preflight. `Access-Control-Allow-Credentials: true` does not override SameSite. Check:

- Frontend `credentials: "include"`;
- Cookie `Secure; HttpOnly; SameSite=None` if a cross-site context truly needs it, subject to browser privacy policies;
- API cookie Domain/Path;
- Proper CSRF token bootstrapping and CORS policy;
- A BFF / same-site reverse proxy architecture if third-party cookies are unreliable.

### 14.7. CSP `connect-src` Blocks Fetch Before CORS Runs

CSP on the **frontend document** can block `fetch` to the API:

~~~http
Content-Security-Policy: connect-src 'self'
~~~

When an SPA at `portal.example.net` calls `api.example.com`, `connect-src 'self'` can block the call before the browser even sends the request. Permit the API origin in the **frontend CSP `connect-src`** as required, alongside valid backend CORS headers.

**CSP and CORS are two different boundaries:** CSP governs which endpoints a frontend document may contact; CORS governs whether frontend JavaScript may read an API response.

### 14.8. Private Network Access and Newer Browser Policies

Browsers/platforms may perform extra checks or preflights on requests from public pages to private/local networks, using headers such as:

~~~http
Access-Control-Request-Private-Network: true
~~~

and corresponding response headers such as `Access-Control-Allow-Private-Network` in supporting implementations. Specifications and behavior evolve across browsers and versions. **Do not enable this for all origins just because a PNA preflight fails**; evaluate private network exposure, trusted origins, proxies, and current browser support status.

Standard tests for CORS `Origin`, methods, and headers do not automatically validate a PNA policy.

### 14.9. Redirect to a Different Origin Mid-Request

If `https://api.example.com/api/orders` redirects to `https://legacy.example.net/orders`, the browser evaluates the new origin and redirect/CORS constraints. Do not build login or API flows around arbitrary cross-origin redirects; test exact `Location`, credential forwarding, final CORS response, and ensure `Authorization` headers do not leak across unmanaged redirects.

### 14.10. TLS, DNS, Ad Blockers, and Browser Extensions

A request can fail before CORS due to DNS/TLS/certificate errors, blocked mixed content, network timeouts, CSP, extensions/ad blockers, or proxy/WAF blocks. Browser consoles sometimes surface these generically as "TypeError: Failed to fetch"; inspect the Network tab and server logs rather than concluding an origin was rejected solely from JS exception text.

## 15. Rejected Origins and the Limits of CORS Policy

### 15.1. A Browser Is Not an Authenticated User

An attacker can run an HTTP client:

~~~bash
curl -i \
  -H "Origin: https://portal.example.net" \
  https://api.example.com/api/orders
~~~

`curl` can **forge any Origin**. The backend must never trust the Origin header to grant admin privileges or bypass authentication. This test is useful for inspecting CORS response headers, not for proving the caller actually came from the portal.

### 15.2. Cross-Origin Simple Requests Can Still Be Sent

If an attacker builds:

~~~html
<form method="post"
      action="https://api.example.com/api/orders"
      enctype="application/x-www-form-urlencoded">
  <input name="productId" value="P-100">
  <button>Submit</button>
</form>
~~~

the browser can submit the form without running a fetch CORS preflight. If cookies are sent per cookie policy, the backend needs CSRF tokens and authorization to stop unwanted mutations.

**Never use "we block all preflights from attackers" as evidence that the system is immune to CSRF.**

### 15.3. CORS Does Not Grant Resource Access Between Users on the Same Origin

Allowing CORS origin `https://portal.example.net` does not mean Alice on the portal is allowed to read Bob's orders. The browser header reflects code origin, **not** individual user/tenant identity. The API needs session/JWT authentication, per-object authorization, tenant boundaries, and safe response caching.

### 15.4. Allowed Origins Can Suffer XSS or Script Compromise

If `portal.example.net` suffers XSS or a supply-chain script compromise, attacker code executes **inside the allowlisted origin**, so CORS cannot prevent those actions. CSP, script isolation/SRI, CSRF, authentication, authorization, and monitoring are still necessary.

### 15.5. Origin `null` Is Not "Same-Origin"

`Origin: null` can come from sandboxed or opaque origins. Opening `null` in a CORS allowlist can trust numerous unrelated contexts sharing the same serialized origin. When file-based clients or sandboxes are genuinely required, review the architecture before allowing `null`; serving the frontend from a clearly identified HTTPS origin is usually far safer.

### 15.6. Same-Site Cross-Origin Still Carries Risks

Allowing all `*.example.com` subdomains via `allowedOriginPatterns` can grant CORS access to a taken-over subdomain or customer-hosted subdomain. And for CSRF, SameSite cookies can be sent between **same-site** subdomains—another reason not to rely on SameSite in place of CSRF where trust boundaries exist between subdomains.

## 16. Preflight Caching and Vary Policy

### 16.1. Preflight Cache Differs from HTTP Response Cache

Browsers can cache preflight results according to Fetch rules and `Access-Control-Max-Age`, subject to browser-specific caps and partitioning. `Access-Control-Max-Age: 600` suggests at most 600 seconds; it does not guarantee every browser will cache for exactly 600 seconds.

Preflight cache **does not create an authentication session** and does not cache actual response data. It only caches the decision on whether another OPTIONS must be sent for the same request context.

### 16.2. Tests for Policy Changes Must Account for Caching

In E2E tests:

1. Call from an allowed origin, triggering preflight and verifying headers.
2. Change the CORS allowlist on the server.
3. The browser may keep using its old preflight cache until browser expiry.
4. To test the new policy, use a fresh browser context/profile, distinct URL/path, or harness-appropriate cache controls rather than merely reloading the page.
5. Verify actual-response CORS headers and business authorization even when preflight is cached.

Do not conclude "the server still allows the attacker origin" just because an already-open browser skipped OPTIONS after a config update.

### 16.3. Shared HTTP Caches Must Vary by Origin

If the server emits ACAO dynamically based on Origin, `Vary: Origin` prevents serving origin A's cached policy to origin B. For preflights differing in methods/headers, `Vary: Access-Control-Request-Method` and `Vary: Access-Control-Request-Headers` are also important.

**However:** For private data, set appropriate `Cache-Control: private`/`no-store`, auth-aware cache keys, and never share response bodies across users. `Vary: Origin` separates frontend origins, not users.

### 16.4. CDN/WAF Handling OPTIONS Before Spring

A CDN can:

- Return `200` to all OPTIONS with wildcard ACAO;
- Block OPTIONS and return `405`;
- Cache origin A's ACAO and serve it to B;
- Incorrectly add `Access-Control-Allow-Credentials: true`;
- Strip `Vary` or merge duplicate headers;
- Return `401` because the WAF rejects OPTIONS.

In those cases, internal `MockMvc` passes while production browsers fail. Run **HTTP integration tests through the public origin**, check status/headers for both allowed and denied origins, and document which layer owns CORS.

### 16.5. Vary Does Not Make Untrusted Origins Trusted

If a backend simply reflects any `Origin` and always appends `Vary: Origin`, its **CORS policy is still dangerously wide**. `Vary` fixes cache correctness, not allowlist validation.

## 17. Public Edge HTTP Integration: Testing Spring, Proxy, and CDN Together

### 17.1. Why Real HTTP Tests Beyond MockMvc Are Needed

`MockMvc` runs inside Servlet/Spring test context, verifying mainly the **filter chain and controllers**. Production browsers receive responses across:

~~~text
Browser
  -> DNS/TLS
  -> CDN/WAF/Ingress
  -> Reverse proxy
  -> Servlet container
  -> Spring Security CORS integration
  -> Controller
  -> Reverse proxy / CDN response
  -> Browser
~~~

If ingress blocks OPTIONS or injects wildcard ACAO, passing Spring unit tests is not enough. Therefore maintain an HTTP-client or terminal integration test suite **against the actual public hostname** in a safe test environment.

### 17.2. Sample curl for Allowed Preflight

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/orders' \
  -H 'Origin: https://portal.example.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

**Expected with section 7 policy:** HTTP succeeds, ACAO equals `https://portal.example.net`, ACAM contains POST, ACAH allows `content-type`/`x-csrf-token`, ACAC is `true`, and `Vary` is appropriate.

Do not attach a session cookie or client secret to preflight to "help" it pass authentication. The goal is to prove unauthenticated OPTIONS is handled properly.

### 17.3. Sample curl for Rejected Origin

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/orders' \
  -H 'Origin: https://attacker.example.org' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
~~~

**Expected:** no ACAO granted to attacker; when handled by Spring's `DefaultCorsProcessor`, typically returns `403 Invalid CORS request`. Check response status, headers, and response source via request ID/observability rather than body text alone.

### 17.4. Testing Disallowed Methods and Headers Independently

~~~bash
# Valid origin, method not on allowlist:
curl -i -X OPTIONS 'https://api.example.com/api/orders' \
  -H 'Origin: https://portal.example.net' \
  -H 'Access-Control-Request-Method: DELETE'

# Valid origin + POST, disallowed header:
curl -i -X OPTIONS 'https://api.example.com/api/orders' \
  -H 'Origin: https://portal.example.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: x-admin-override'
~~~

Both must withhold CORS permission under the example policy. If the CDN permits all OPTIONS and Spring never receives the request, this test catches the policy mismatch.

### 17.5. curl Can Spoof Origin, So It Cannot Replace Browser Tests

With `curl` you can set any `Origin`, making it great for **inspecting server CORS responses**, but it does not verify that a real browser generates preflight, applies cookies, blocks JS from reading responses, or executes credentialed CORS.

When testing browser behavior, use a real browser profile with a real frontend origin and inspect Network/Console rather than running curl once.

### 17.6. Comparing Internal vs. Public Endpoint Responses

| Comparison | What is verified? |
|---|---|
| Internal MockMvc vs. public HTTP | Do Spring and edge headers match policy? |
| Public HTTPS vs. upstream HTTP | Are `X-Forwarded-Proto`/redirects/Secure cookies misconfigured? |
| Allowed origin vs. attacker origin | Does the proxy arbitrarily reflect origins? |
| Path `/api/**` vs. `/admin/**` | Has CORS scope leaked beyond intended routes? |
| Preflight vs. actual response | Do error handlers preserve ACAO for allowed origins? |
| Multiple allowed origins | Do `Vary: Origin` and caches serve the right policy? |
| New deployment vs. cached preflight | Are browser/CDN still holding stale policy during TTL? |

## 18. Browser E2E: Proving the Browser Enforces CORS as Expected

### 18.1. Two Frontend Origins and One HTTPS API

Test environment:

~~~text
Allowed frontend: https://portal.example.test
Denied frontend:  https://attacker.other.test
Servlet API:      https://api.example.test
~~~

The hostnames need working DNS/hosts entries and usable TLS certificates in test. Do not place both frontends on the same origin and expect cross-origin evaluation. The test-profile CORS allowlist must use `https://portal.example.test` accordingly instead of the production URL in section 7.

Create a **test-only endpoint** `GET /api/cors-probe` returning `200` with harmless JSON and response header `X-Request-ID`. Permit anonymous access **only on that test route**, never opening business `/api/orders` or production session handling. Do not expose a public probe endpoint in production unless needed.

### 18.2. Browser GET Request With Custom Header Triggers Preflight

Test page on the allowed frontend:

~~~javascript
async function probeCors() {
  const response = await fetch(
    "https://api.example.test/api/cors-probe",
    {
      method: "GET",
      headers: {
        "X-Request-ID": "cors-probe-1"
      }
    }
  );

  return {
    status: response.status,
    requestId: response.headers.get("X-Request-ID"),
    data: await response.json()
  };
}
~~~

`X-Request-ID` typically triggers a preflight. Because this is a **public test route** not using cookies, `credentials: "include"` is unnecessary. Verify the API allows `X-Request-ID` and sets `Access-Control-Expose-Headers: X-Request-ID` so JavaScript can read the response header.

### 18.3. Playwright Verifying Allowed Origin

~~~javascript
import { test, expect } from "@playwright/test";

test("allowed frontend can read CORS probe response", async ({ page }) => {
  await page.goto("https://portal.example.test/cors-test.html");

  const result = await page.evaluate(async () => {
    try {
      const response = await fetch(
        "https://api.example.test/api/cors-probe",
        { headers: { "X-Request-ID": "probe-1" } }
      );

      return {
        kind: "resolved",
        status: response.status,
        requestId: response.headers.get("X-Request-ID")
      };
    } catch (error) {
      return { kind: "blocked", errorName: error.name };
    }
  });

  expect(result.kind).toBe("resolved");
  expect(result.status).toBe(200);
  expect(result.requestId).toBeTruthy();
});
~~~

**Conditions:** The test environment has the probe fixture, API CORS config allows the frontend origin, GET, and `X-Request-ID`, and the test page's CSP `connect-src` permits the API origin. If the browser receives missing ACAO or disallowed method/headers, `fetch` rejects and the test fails.

### 18.4. Playwright Verifying Denied Origin

~~~javascript
test("denied frontend cannot read CORS probe", async ({ page }) => {
  await page.goto("https://attacker.other.test/cors-test.html");

  const result = await page.evaluate(async () => {
    try {
      const response = await fetch(
        "https://api.example.test/api/cors-probe",
        { headers: { "X-Request-ID": "attacker-probe" } }
      );
      return { kind: "resolved", status: response.status };
    } catch (error) {
      return { kind: "blocked", errorName: error.name };
    }
  });

  expect(result.kind).toBe("blocked");
});
~~~

**Ensure** the attacker test page's CSP permits `connect-src https://api.example.test`; if CSP blocks before CORS, the test still gets `kind=blocked` yet **proves nothing about CORS**. Combine Network/Console inspection and server/proxy logs to confirm preflight reached the API, was rejected by CORS policy, and the actual GET was not sent afterward.

### 18.5. Do Not Observe Only JavaScript Exceptions

Browsers may throw `TypeError: Failed to fetch` due to CORS, CSP, TLS, DNS, network errors, extensions, or request cancellation. To identify the true cause:

1. Open the Network tab and enable preserve log.
2. Locate the browser-issued `OPTIONS /api/cors-probe`.
3. Inspect `Origin`, `Access-Control-Request-Method`, and requested headers.
4. Inspect response ACAO/ACAM/ACAH/ACAC and status.
5. If the browser sent an actual GET, inspect its response ACAO and status.
6. Check Console violation logs to distinguish CORS/CSP/network.
7. Correlate the request ID with **credential-redacted** Spring/proxy logs.

Do not assume every Promise rejection means the origin was disallowed.

### 18.6. Browser Credentialed Fetch Needs Dedicated Testing

For browser session APIs, test:

~~~javascript
const response = await fetch(
  "https://api.example.test/api/orders",
  {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrfToken
    },
    body: JSON.stringify({ productId: "P-100", quantity: 1 })
  }
);
~~~

For the request to **succeed end-to-end**, the test must establish:

- The user is logged in via a supported session mechanism;
- Cookies can be sent on cross-site fetch per SameSite/3PC policy;
- The CSRF token comes from a valid source tied to the current session;
- CORS origin/method/headers/credentials match;
- The user is authorized to create the order and payload is valid;
- Error paths and session rotation are also verified.

If preflight passes yet the actual POST returns 403 due to CSRF, **that is a passing security test for the negative CSRF case**, not evidence that CORS is broken.

### 18.7. Browser Is Not MockMvc

| Behavior | MockMvc | Browser E2E |
|---|---|---|
| Manually supply `Origin`/preflight headers | Yes | Browser generates per Fetch spec |
| Run Spring Security filters | Yes | Yes when hitting real backend |
| Apply SameSite to decide cookie sending | No | Yes |
| Enforce preflight cache and browser caps | No | Yes |
| Block JavaScript from reading response on CORS failure | No | Yes |
| Enforce CSP `connect-src` | No | Yes |
| Real redirect/network/TLS behavior | Simulated in Servlet test | Yes |
| Run extensions/privacy controls | No | Depends on browser profile |
| Detect proxy/WAF in front of Spring | No | Yes via public endpoint |
| Verify DB side effects | Yes with DB integration fixture | Yes via backend state checks |

**Conclusion:** MockMvc tests **server-side policy**, while the browser tests **policy enforcement in a real user context**. Both are required.

## 19. CORS Preflight Is Not Proof of Authentication or Write Permission

### 19.1. Does a Bearer-Only M2M API Need CSRF Tokens?

If an endpoint strictly accepts only client-attached `Authorization: Bearer` and **never** falls back to cookies/session/Basic auth, browser-induced ambient credential CSRF has a different threat model. You may consider exempting **strictly Bearer-only paths** from CSRF, provided:

- Browser SPAs sending `Authorization` headers generally trigger preflight;
- CORS policy is still needed if cross-origin browser JS reads responses;
- The Resource Server validates issuer/audience/signature/expiry/scopes and per-object authorization;
- If a custom gateway has a cookie fallback, the API is no longer bearer-only and CSRF must be re-evaluated.

Do not call `csrf.disable()` across all of `/api/**` just for a few JWT endpoints.

### 19.2. Disallowed Origins Do Not Substitute for Invalid Credentials

An allowed origin can still send a request with an invalid Bearer token, and the server returns 401. A denied origin could also hold a valid leaked Bearer token. CORS does not verify token ownership; token validation and browser policy are two independent layers.

### 19.3. Same-Origin Reverse Proxy Eliminates Browser Need for CORS

A BFF/reverse-proxy can serve both the SPA and API under the same public origin:

~~~text
https://app.example.com/            SPA
https://app.example.com/api/orders   API via reverse proxy/BFF
~~~

The browser needs no CORS for same-origin fetch. However, **CSRF may still be needed** when ambient session cookies are sent automatically on unsafe POSTs. Choosing same-origin deployment reduces CORS complexity; it does not eliminate Spring authorization or CSRF.

### 19.4. Preflight Is Not a Credential Rate-Limit Unit

Preflights generally carry no user identity, so rate-limiting OPTIONS by user ID or session malfunctions. Apply network-level abuse controls at the gateway if appropriate, without forcing login for OPTIONS. Rate-limit actual POST requests by user/tenant/API key and enforce idempotency where appropriate.

### 19.5. DDoS and OPTIONS Floods

Non-browser attackers can flood OPTIONS requests with spoofed Origins. CORS checks should stay lightweight, avoiding DB/IdP calls or heavy business services on preflights. Use bounded allowed-origin configs/caches, IP-based WAF/rate limiting where appropriate, and keep secrets out of responses. CORS alone is not a DDoS defense.

## 20. Matrix of 60 Test Cases for CORS Preflight and Rejected Origins

This is a sample regression suite for the Servlet policy in section 7, grouped by **HTTP reality**, **security filters**, **browser behavior**, and **infrastructure**. When a product chooses a different policy, adjust expected outcomes intentionally rather than blindly making every case pass.

### 20.1. Group A — Valid and Invalid Preflight Origins

| ID | Request / Condition | Expected |
|---|---|---|
| **CORS-01** | OPTIONS + allowed Origin + requested POST + allowed headers | Preflight succeeds, exact ACAO |
| **CORS-02** | OPTIONS + allowed Origin + requested GET + custom allowed header | Preflight succeeds |
| **CORS-03** | OPTIONS + allowed Origin + requested PATCH | Preflight succeeds because policy allows PATCH |
| **CORS-04** | OPTIONS + attacker Origin | Rejected, no attacker ACAO |
| **CORS-05** | Origin `https://portal.example.net.evil.invalid` | Lookalike host rejected |
| **CORS-06** | Origin `http://portal.example.net` | Scheme mismatch rejected |
| **CORS-07** | Origin `https://portal.example.net:8443` | Port mismatch rejected |
| **CORS-08** | Origin `https://sub.portal.example.net` | Unregistered subdomain rejected |
| **CORS-09** | Origin `null` | Not allowed by default |
| **CORS-10** | Different Origins across multiple requests | ACAO matches only each respective allowlisted Origin |
| **CORS-11** | Preflight without Cookie/JSESSIONID | Still passes if CORS policy is valid |
| **CORS-12** | Preflight without Authorization | Still passes if CORS policy is valid |

### 20.2. Group B — Methods, Headers, and Routes

| ID | Request / Condition | Expected |
|---|---|---|
| **CORS-13** | Allowed Origin + requested DELETE | Rejected because DELETE is disallowed |
| **CORS-14** | Allowed Origin + requested CONNECT/TRACE | Rejected by policy / HTTP firewall |
| **CORS-15** | Allowed Origin + requested POST + `content-type` | Passes if header is allowed |
| **CORS-16** | Allowed Origin + `x-csrf-token` | Header name allowed; token not yet validated |
| **CORS-17** | Allowed Origin + `x-request-id` | Passes if header is allowed |
| **CORS-18** | Allowed Origin + `x-admin-override` | Preflight denied |
| **CORS-19** | Allowed Origin + `authorization` on cookie-only policy disallowing it | Preflight denied per sample config |
| **CORS-20** | OPTIONS missing `Origin` | Not treated as CORS preflight |
| **CORS-21** | OPTIONS with Origin, missing `Access-Control-Request-Method` | Not treated as standard preflight |
| **CORS-22** | OPTIONS with Origin and abnormal `Access-Control-Request-Method` | No arbitrary permission granted; error policy applied |
| **CORS-23** | Preflight to `/api/orders` | Applies `/api/**` CORS source |
| **CORS-24** | Preflight to `/admin/users` | No ACAO granted from `/api/**` policy |
| **CORS-25** | Preflight to unknown `/api/not-existing` | Designed behavior; do not use CORS instead of route authz |
| **CORS-26** | Valid OPTIONS via gateway to Spring | Not redirected to login/401 before CORS |
| **CORS-27** | OPTIONS handled | Create/update/delete controller not invoked |
| **CORS-28** | Preflight `Access-Control-Allow-Methods` response | Includes requested actual method, not just OPTIONS |

### 20.3. Group C — Credentials, Actual Responses, and CSRF

| ID | Request / Condition | Expected |
|---|---|---|
| **CORS-29** | Credentialed CORS with ACAO `*` | Rejected by browser, never used in policy |
| **CORS-30** | Credentialed request from allowed Origin | Exact ACAO + ACAC `true` when designed |
| **CORS-31** | Preflight passes, actual POST unauthenticated | 401/302 if CSRF valid; 403 if CSRF also missing; no order created |
| **CORS-32** | Preflight passes, actual POST authenticated without CSRF | 403, no business write |
| **CORS-33** | Preflight passes, actual POST with wrong CSRF | 403, no business write |
| **CORS-34** | Preflight passes, actual POST with valid CSRF but wrong tenant | 403/404 per contract, no write |
| **CORS-35** | Preflight passes, actual POST with valid auth/CSRF/authz | Controller processes valid payload |
| **CORS-36** | Actual GET from allowed Origin with user | Valid ACAO + ACL-checked response |
| **CORS-37** | Actual GET from denied Origin | Attacker JS prevented from reading response |
| **CORS-38** | Actual request is simple cross-origin POST without preflight | Server still enforces CSRF/authz |
| **CORS-39** | POST uses session cookie but browser SameSite blocks cookie | Auth fails safely, never disables auth |
| **CORS-40** | `401` response for allowed Origin | Error still carries CORS headers for JS if architecture requires |
| **CORS-41** | `403` CSRF response for allowed Origin | Not masked as 200; no side effects |
| **CORS-42** | Exposed header `X-Request-ID` | JS can read it on actual response when policy permits |
| **CORS-43** | JS attempts to read `Set-Cookie` | Not exposed as regular response header |
| **CORS-44** | Bearer M2M API receiving only browser session cookie | Not elevated into an M2M identity |
| **CORS-45** | Client-spoofed Origin header | Does not bypass authentication/authorization |

### 20.4. Group D — Cache, Proxy, and Browser

| ID | Request / Condition | Expected |
|---|---|---|
| **CORS-46** | `Vary: Origin` and requested method/headers | Present on corresponding preflight/cached policy |
| **CORS-47** | Preflight cache still active after config change | Test uses fresh context to avoid false conclusions |
| **CORS-48** | CDN serves cached ACAO of origin A to origin B | Vary/cache defect caught and fixed |
| **CORS-49** | Spring and proxy both write ACAO | No duplicate/conflicting headers |
| **CORS-50** | Proxy returns 302 login for OPTIONS | Ordering/routing bug caught |
| **CORS-51** | Proxy returns 405 for OPTIONS | Upstream/edge failure before Spring caught |
| **CORS-52** | Proxy returns wildcard ACAO for every origin | Not accepted as compliant policy |
| **CORS-53** | Browser allowed frontend sends real preflight | Network shows OPTIONS with exact Origin/method/headers |
| **CORS-54** | Browser attacker frontend sends preflight | Actual request blocked after CORS rejection |
| **CORS-55** | Frontend CSP `connect-src` blocks API | Distinguish CSP failure from CORS failure |
| **CORS-56** | Browser blocks third-party cookies | Distinguish auth/cookie failure from preflight |
| **CORS-57** | PNA-related preflight on supporting browser | No unintended private-network exposure |
| **CORS-58** | Browser E2E on supported Chrome/Firefox/Safari | CORS/cookie behavior verified per profile |
| **CORS-59** | Same-site cross-origin subdomains | CORS still needed when JS differs in origin; CSRF not removed |
| **CORS-60** | Policy headers behind public HTTPS edge | Matches contract, not just internal MockMvc |

### 20.5. Pass Criteria Beyond HTTP Status Codes

A denied-Origin test is strong when it proves:

- No `Access-Control-Allow-Origin` for the attacker (and no credentialed allow policy for the attacker).
- The browser prevents the actual request after **preflight failure**.
- The backend performs no business side effects on OPTIONS.
- Even if a simple actual request can reach the server via a non-preflighted channel, authentication/CSRF/authorization still stop unauthorized side effects.
- No permissive proxy/CDN CORS policy overrides Spring's configuration.

An allowed-Origin test is strong when it proves:

- Preflight passes without needing a user cookie.
- Actual requests execute only after authentication, CSRF (where applicable), and authorization.
- Error responses remain honest in HTTP status while carrying CORS headers when the frontend is allowed to read them.
- Private data never leaks across users/tenants or through shared caches.

## 21. Diagnostics: OPTIONS 401/403/404/405 and Browser CORS Errors

### 21.1. Failure-Layer Identification Table

| Symptom | Likely source | Investigation step |
|---|---|---|
| OPTIONS returns 401 | Authentication runs before CORS | `http.cors`, filter order, SecurityFilterChain matcher |
| OPTIONS returns 302 to login | Form/OIDC login entry point handles preflight | Place CORS before auth; do not force login on OPTIONS |
| OPTIONS returns 403 `Invalid CORS request` | Invalid Origin, requested method, or header | Compare allowlist + path + requested values |
| OPTIONS returns 403 but not from CorsProcessor | CSRF/custom filter/WAF/deny matcher | Check source of 403 rather than assuming origin rejection |
| OPTIONS returns 404 | Proxy/backend does not route OPTIONS, or CORS source not applied | Trace which layers process the request |
| OPTIONS returns 405 | Handler/proxy rejects method | Verify CorsFilter before controller, check gateway routing |
| OPTIONS returns 200 without ACAO | PermitAll OPTIONS with no CORS policy | Configure `CorsConfigurationSource` on the route |
| OPTIONS returns 200 ACAO `*` and ACAC `true` | Policy invalid for credentialed browser fetch | Use exact allowlisted Origin, no wildcard |
| OPTIONS returns 200 but ACAM lacks POST | Actual method disallowed | Adjust allowed methods to match business usage |
| OPTIONS returns 200 but ACAH lacks `x-csrf-token` | Requested header disallowed | Allow header name if the API requires it |
| Preflight passes, POST returns 401 | Missing session/authentication on actual request | Check cookie SameSite/credentials/auth entry point |
| Preflight passes, POST returns 403 | CSRF or authorization | Check `CsrfFilter`/authorities; do not widen CORS |
| POST returns 201 yet frontend reports CORS | Actual response missing/conflicting ACAO/ACAC | Check error/success headers and proxy |
| GET succeeds yet JS cannot read `X-Request-ID` | Missing `Access-Control-Expose-Headers` | Configure exposed headers |
| Fails only with `Authorization` header | Preflight header disallowed or invalid auth token | Separate OPTIONS from actual 401 |
| Fails only after CDN rollout | CDN injects headers/caches/denies method | Compare internal vs. public response |
| Fails only in browser privacy mode | Cookie/partition/3PC restrictions | Check actual Cookie sending, not just ACAO |
| Fails only for long-lived sessions | Session/CSRF rotation | Inspect token/session lifecycle |
| Fails only on port 8443 | Origin allowlist omits port | Register origin with exact scheme/host/port |
| Fails only on HTTP frontend | Scheme mismatch, mixed content/TLS | Do not open insecure origins in prod |
| `Origin: null` error | Sandboxed/file/opaque context | Do not allow `"null"` blindly |
| Console reports CSP `connect-src` violation | Frontend CSP blocks fetch | Update frontend CSP, not Spring CORS |
| Console reports PNA/private network | Browser network trust policy | Evaluate private-network access separately |
| OPTIONS never appears | Safelisted request/cache/CSP blocked | Inspect Fetch semantics and preflight cache |
| OPTIONS fires repeatedly | Browser cache cap / varying headers/method/origin | Check max-age, cache partitioning, headers |
| Spring logs show no OPTIONS | Proxy/WAF/CDN responded earlier | Test public edge and ingress routing |
| Spring emits single ACAO yet browser sees 2 | Proxy adds duplicate header | Assign one policy owner, fix edge |
| CORS passes yet Bob reads Alice's order | BOLA/IDOR | Enforce object-level authorization; unrelated to origin |

### 21.2. Investigation Decision Tree

~~~mermaid
flowchart TD
    A[Browser fetch failed] --> B{Does Network show OPTIONS?}
    B -->|No| C[Safelisted request? Preflight cache? Blocked by CSP/TLS?]
    B -->|Yes| D{Did OPTIONS reach Spring or did proxy handle it?}
    D -->|Proxy| E[Check WAF/CDN status, headers, routing]
    D -->|Spring| F{Are Origin, method, and headers allowed?}
    F -->|No| G[Intended policy denial? Negative test]
    F -->|Yes| H{Does preflight response have valid ACAO/ACAM/ACAH/ACAC?}
    H -->|No| I[CorsConfigurationSource, chain, duplicate headers]
    H -->|Yes| J{Did browser send actual request?}
    J -->|No| K[Browser policy/cache/credentials/PNA]
    J -->|Yes| L{What is the actual status?}
    L -->|401 or 302| M[Authentication/session cookie/entry point]
    L -->|403| N[CSRF or authorization; verify no side effects]
    L -->|2xx| O[Verify actual response ACAO/ACAC and JS visibility]
~~~

### 21.3. What Should a Safe Incident Log Contain?

~~~text
requestId: req-2026-11-26-42
pathCategory: api-orders
method: OPTIONS
corsOriginClass: ALLOWED / DENIED / NULL / ABSENT
corsRequestedMethod: POST
corsRequestedHeaderNames: content-type,x-csrf-token
corsOutcome: ALLOWED / ORIGIN_DENIED / METHOD_DENIED / HEADER_DENIED
filterOwner: spring / gateway
httpStatus: 200 / 403
durationMs: ...
~~~

Do not log raw `Cookie`, `Authorization` tokens, CSRF token values, client secrets, PII, full request bodies, or arbitrary unvalidated header values. Header names may be logged after sanitization/bounding; attackers can still send oversized or malformed strings to pollute logs.

### 21.4. Do Not Recklessly Relax Policy During Diagnostics

**Common wrong fixes:**

~~~java
// Wrong: opens all origins and unnecessary methods/headers.
cors.addAllowedOriginPattern("*");
cors.addAllowedMethod("*");
cors.addAllowedHeader("*");
cors.setAllowCredentials(true);

// Wrong: disables web session CSRF so POST stops returning 403.
http.csrf(csrf -> csrf.disable());
~~~

Loosening policy may turn preflight green while exposing data to external JavaScript or stripping mutation protection. Fix **only the approved origin/method/header/route** and run full-system regression tests.

### 21.5. When the Error Is Not CORS

If a frontend browser request goes through and Spring returns `403` because the user lacks the role, that is an **authorization failure**. Do not alter CORS to turn the response into a success. If preflight never reaches Spring because of a certificate/TLS error, that is a **network failure**. If the browser says "blocked by CSP," that is a **frontend CSP failure**.

A good triage report records **request stage, method, origin, response source, status, headers, and security decision**, rather than vaguely saying "CORS is broken."

## 22. Practical Workflow: Building and Running Tests Step by Step

### Step 1 — Declare a Measurable CORS Contract

Example product specification:

~~~text
Backend base URL: https://api.example.com
CORS paths:      /api/**
Allowed origin:  https://portal.example.net
Allowed methods: GET, POST, PATCH
Allowed headers: Content-Type, X-CSRF-TOKEN, X-Request-ID
Exposed headers: X-Request-ID
Credentials:     true
Max-Age:         600 seconds
Other origins:   denied
/admin/**:       no CORS allowlist for portal
~~~

Do not just write "allow frontend to call API"; specify exact scheme/host/port, credentials mode, methods, request headers, and the auth/CSRF model.

### Step 2 — Configure CORS Source Before Authentication

Create the `CorsConfigurationSource` as in section 7 and `http.cors(Customizer.withDefaults())` on the chain handling `/api/**`. Keep Spring CSRF enabled if the API accepts browser session cookies on unsafe methods. Do not enable wildcards or `permitAll()` across `/api/**`.

### Step 3 — Test Positive Preflight Without Session

Send `OPTIONS` in `MockMvc` with the allowed Origin, requested POST, and both request headers. Verify:

- Response succeeds without redirecting to login.
- ACAO matches the exact Origin.
- ACAM includes POST; ACAH includes content-type/x-csrf-token.
- ACAC is true and max-age matches.
- No order is created and no business side effects occur.
- `Vary` reflects the appropriate request dimensions.

### Step 4 — Test Negative Origins and Lookalikes

Send these origins:

~~~text
https://attacker.example.org
http://portal.example.net
https://portal.example.net:8443
https://portal.example.net.evil.invalid
https://sub.portal.example.net
null
~~~

Under the allowlist above, none may receive ACAO. If any is allowed, that is a **policy failure** even if the endpoint requires authentication.

### Step 5 — Test Disallowed Methods and Headers

Valid origin with requested DELETE or `x-admin-override` must fail. Ensure `Access-Control-Request-Method` is not confused with the `OPTIONS` method itself, and all headers are not opened merely because the frontend needs one custom header.

### Step 6 — Test Actual Requests After Preflight

Send POST with a valid Origin under each condition:

- Unauthenticated: receives authentication failure.
- With principal but missing CSRF: 403, no order written.
- With principal and wrong CSRF: 403, no order written.
- With valid principal/CSRF but wrong authority/tenant: denied, no write.
- With valid principal/CSRF/authz: business validation + response per contract.

Passing step 3 **never skips step 6**.

### Step 7 — HTTP Test Through Public Ingress

Run curl OPTIONS against the public HTTPS URL, not just MockMvc. Compare Spring headers with the public response; verify WAF/ingress does not return 401/302/405, inject wildcard ACAO, or strip `Vary`.

### Step 8 — Browser E2E from Two Real Origins

The approved frontend origin calls the API; verify browser preflight and JS reading the response. The attacker frontend calls the same endpoint with a custom header; the browser must block via CORS. Also test simple POST/CSRF to prove the server does not rely on browser CORS as its only barrier.

### Step 9 — Verify Session/SameSite and Frontend CSP Separately

If the frontend uses cross-site session cookies, verify `credentials`, cookie `SameSite/Secure/Domain/Path`, and third-party cookie behavior. If the browser sends no OPTIONS, check whether it is preflight cache, a safelisted request, or frontend CSP `connect-src` blocking beforehand.

### Step 10 — Record Regression Evidence and Release Gate

Store results for the 60 cases by version/config, browser matrix, public hostname, timestamp, policy revision, and redacted request IDs. Whenever allowed origins/headers, filter chain order, proxy, or session model changes, re-run both positive **and** negative tests before release.

### 22.1. Expected Output of a Lab Run

~~~text
[PASS] Allowed Origin OPTIONS POST without cookie -> exact ACAO
[PASS] Denied Origin -> no attacker ACAO
[PASS] Method DELETE -> denied
[PASS] Header x-admin-override -> denied
[PASS] OPTIONS creates no order
[PASS] Actual POST missing CSRF -> 403, DB unchanged
[PASS] Actual POST wrong tenant -> denied, DB unchanged
[PASS] Public edge headers have no duplicates
[PASS] Browser allowed origin can read probe response
[PASS] Browser denied origin cannot read probe response
[PASS] /admin/** not opened via /api/** allowlist
[PASS] No auth needed for preflight, actual request still requires auth.
~~~

**Never report "CORS is secure" based only on GET 200 or OPTIONS 200.** You need negative origin/method/header tests, auth/CSRF verification, and both browser and server evidence.

## 23. Implementation and Pull Request Review Checklist

| Item | Verification criterion |
|---|---|
| **Allowed origins list** | Approved exact HTTPS origins; never reflect arbitrary `Origin` |
| **Scheme/port** | Explicitly defined per dev/test/prod; avoid opening dev HTTP in prod |
| **Null origin** | Rejected by default |
| **Subdomain patterns** | No unnecessary wildcards; checked for takeover/lookalikes |
| **Allowed methods** | Only methods actually used by API; DELETE/PATCH explicitly tested |
| **Allowed request headers** | Only required header names, including CSRF/Authorization where applicable |
| **Exposed response headers** | Only headers JS actually needs; never expect `Set-Cookie` to be readable |
| **AllowCredentials** | Enabled only when browser credentials are required; never paired with wildcard ACAO |
| **Browser session CSRF** | POST/PUT/PATCH/DELETE enforce CSRF tokens when ambient cookies are used |
| **Authentication** | Preflight requires no cookie; actual request must authenticate |
| **Authorization** | Per-user/tenant/object ACL; CORS is not a role |
| **Security chain selection** | `/api/**` OPTIONS enters the intended chain/processor |
| **CORS filter order** | Preflight handled before authentication entry points |
| **OPTIONS permitAll** | Not used as a substitute for CORS processor; any matcher stays narrowly scoped |
| **Session cookie** | Secure, HttpOnly, SameSite, Domain/Path, and browser privacy behavior verified |
| **OAuth/OIDC** | Login redirect/token state is a separate flow, not a substitute for CSRF/CORS |
| **Spring MVC CORS** | `@CrossOrigin`/`WebMvcConfigurer` do not conflict with central source |
| **Filter duplication** | No two owners emitting conflicting ACAO headers |
| **Error responses** | 401/403/5xx preserve accurate statuses and consistent ACAO for allowed origins |
| **Response Vary** | Caches vary by origin/requested method/headers |
| **Preflight Max-Age** | Approved TTL; policy-change tests use fresh browser contexts |
| **Route scope** | Admin/actuator routes not exposed to CORS just because `/api` needs browser access |
| **Proxy/CDN** | Public edge preserves OPTIONS, origin validation, Vary/ACAO |
| **CSP connect-src** | Frontend permits the proper API origin; not confused with backend CORS |
| **PNA/private network** | Evaluated separately; never widen private access casually |
| **No side effects** | OPTIONS performs no business writes; denied POST writes nothing to DB |
| **Unit tests** | MockMvc tests for allowed/denied origins/methods/headers |
| **Integration** | Public HTTP endpoint tested with allowed/denied origins |
| **Browser E2E** | Approved frontend and attacker frontend tested on real origins |
| **Logs** | No credentials/cookies/CSRF values or arbitrary header payloads logged |
| **Incident response** | Decision tree covers preflight/actual/proxy/CSRF failures |
| **Change management** | Changes to CORS allowlist and security chains undergo review/regression |

### 23.1. Preflight Debugging Worksheet

~~~text
Case ID: CORS-XX
Environment: local/test/staging/production
Public API URL: https://api.example.com/api/orders
Request method observed: OPTIONS
Origin classification: ALLOWED / DENIED / NULL / ABSENT
Requested actual method: POST
Requested header names: content-type,x-csrf-token
CORS source mapping: /api/**
Selected security chain: browser-api / m2m / other
Filter owner: Spring / gateway / other
Status: 200 / 401 / 403 / 404 / 405 / ...
ACAO present and exact: yes/no
ACAM contains method: yes/no
ACAH covers requested headers: yes/no
ACAC matches credential contract: yes/no
Vary correct: yes/no
Actual request sent by browser: yes/no
Actual auth and CSRF outcomes:
Business side effects observed: yes/no
Browser/network error classification:
Remediation owner and regression test:
~~~

Do not include `Cookie`, `Authorization`, `X-CSRF-TOKEN` values, access tokens, session IDs, or personal data in tickets. Logged `Origin` values also need length/syntax validation and redaction when unusually long untrusted strings appear.

### 23.2. When Changing a Security Chain or CORS Policy

A small change such as "add `PATCH`" can cause browsers to send actual requests previously blocked by preflight. Therefore:

1. Review corresponding API methods and authorization rules.
2. Review CSRF matchers for PATCH/DELETE.
3. Review method-level security and service ACLs.
4. Review allowed origins and header lists.
5. Test the new method from the approved frontend.
6. Test that attacker Origins remain denied.
7. Test that other disallowed methods remain denied.
8. Test 401/403 statuses across the public edge.
9. Check preflight cache and existing browser sessions.
10. Update inventory and release notes per workflow.

**Do not** use a CORS change to "authorize" an API method that lacks proper controller/authz controls.

## 24. Practice Exercises and Guided Answers

### Exercise 1 — OPTIONS 401 Despite Valid Origin

**Scenario:** The frontend sends `POST JSON` and the browser fires preflight from `https://portal.example.net`. The server returns `401` on OPTIONS; sending POST with a token in Postman returns 201.

**Question:** Does this mean the token is definitely invalid? How should it be fixed?

**Hint:** Standard browser preflights do not send cookies or authentication. Verify CORS is processed before Spring authentication via `http.cors()` with a matching CORS source path/chain; do not require login for OPTIONS, and do not remove auth from the actual POST.

### Exercise 2 — CORS "200 OK" Yet Browser Still Blocks

**Scenario:** OPTIONS returns:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
~~~

The frontend uses `credentials: "include"`.

**Hint:** Wildcard ACAO is invalid for credentialed CORS; return the exact allowed origin alongside ACAC `true` when cross-origin credentials are intentionally enabled. Fixing the header does not itself grant session, authorization, or CSRF bypass.

### Exercise 3 — `X-CSRF-TOKEN` Header Blocked

**Scenario:** OPTIONS from an allowed origin requests `content-type,x-csrf-token`, and the server returns 403.

**Hint:** Check whether `CorsConfiguration.allowedHeaders` includes `X-CSRF-TOKEN` and `Content-Type`; do not confuse allowing the header name with skipping token value validation. The actual POST still requires `CsrfFilter`.

### Exercise 4 — Lookalike Host Allowed

**Scenario:** An app has a custom Origin check `origin.startsWith("https://portal.example.net")`. A browser at `https://portal.example.net.attacker.invalid` gets reflected ACAO.

**Hint:** This is an origin allowlist bypass. Use exact origin validation via Spring's CORS processor or audited pattern configs; test lookalike hosts, schemes, and ports.

### Exercise 5 — Preflight Passes Yet Order Created Without CSRF

**Scenario:** The security team only tests allowed/denied OPTIONS. Later an attacker submits an HTML form POST that mutates data because `csrf.disable()` was set.

**Hint:** CORS does not block every request, especially simple form/navigation requests and non-browser clients; enable CSRF on cookie-session write endpoints, and add authorization and no-side-effects tests.

### Exercise 6 — Login Succeeds Yet Browser Omits Session Cookie

**Scenario:** An SPA at `portal.example.net` calls `api.example.com` with `credentials: "include"`, preflight 200, actual POST 401. The cookie has `SameSite=Lax`.

**Hint:** Lax cookies generally do not ride on cross-site fetches; check cookie scope/Secure/SameSite, browser 3PC policy, and auth architecture. ACAC `true` does not force cookies onto requests. Consider a BFF/same-origin API or a reviewed cookie policy rather than disabling authentication.

### Exercise 7 — CDN Adds Wildcard ACAO

**Scenario:** `MockMvc` shows an exact ACAO, yet Chrome sees two ACAO headers.

**Hint:** A proxy/CDN may be appending a wildcard header. Assign one owner for CORS policy, strip duplicate headers, and test the public edge with two origins and `Vary`. Do not assume the browser picks the valid value.

### Exercise 8 — Why Might GET Have No OPTIONS?

**Scenario:** Frontend sends `GET` with safelisted headers and sees no OPTIONS; a developer assumes the CORS filter is not running.

**Hint:** CORS-safelisted requests need no preflight; the browser still checks ACAO on the **actual response**. Preflight caching can also skip OPTIONS on subsequent calls. Add a suitable custom header on GET when specifically testing preflight.

### Exercise 9 — Broken CORS or Blocked by CSP First?

**Scenario:** Browser console prints `Refused to connect ... because it violates Content Security Policy directive connect-src 'self'`, and Spring logs no request.

**Hint:** Frontend CSP blocked the fetch beforehand; allow the approved API origin in the frontend's `connect-src`. Backend CORS remains a separate policy to verify. Never open `Access-Control-Allow-Origin: *` to fix CSP.

### Exercise 10 — Null Origin Inside a Sandboxed Iframe

**Scenario:** A sandboxed page sends `Origin: null`, and a developer suggests allowlisting it because "it has no attacker domain."

**Hint:** `null` represents many opaque contexts, not a trustworthy origin. Avoid allowing it by default; serve from a controlled HTTPS origin or use an appropriate messaging/capability design instead.

### Exercise 11 — Max-Age Makes Test Policy Look "Unchanged"

**Scenario:** The team removes a partner origin from the allowlist, yet an already-open browser sends no OPTIONS on the next call.

**Hint:** The browser is likely using its cached preflight decision for that request context; test with a fresh browser context, wait for expiry, or change test partition/path appropriately. Verify actual-response CORS and server authz rather than assuming the deployment failed.

### Exercise 12 — Two SecurityFilterChains With Overlapping Matchers

**Scenario:** An `@Order(1)` stateless bearer chain matches `/api/**`; the browser chain with CORS is at order 2. An SPA OPTIONS request to `/api/browser/orders` returns 401.

**Hint:** The first chain matched first, so the browser CORS chain never ran. Fix route matchers and ordering, and attach the CORS source to the right chain instead of adding `permitAll` on `/**` or removing Bearer auth.

### Exercise 13 — Approved Origin Yet Bob Views Alice's Order

**Scenario:** Preflight and CORS headers are completely valid, yet backend `GET /api/orders/42` checks only `authenticated()` and not resource ownership.

**Hint:** That is BOLA/IDOR, not a CORS bug. Enforce object/tenant ACLs in the service layer and prevent private responses from being cached across users.

### Exercise 14 — CorsProcessor 403 vs. CsrfFilter 403

**Scenario:** Two requests both return 403: an `OPTIONS` request from an attacker and a `POST` from the portal with a session but no CSRF token.

**Hint:** OPTIONS was rejected by the CORS processor because of Origin, while actual POST was rejected by `CsrfFilter`. Check HTTP method, `Origin`, `Access-Control-Request-Method`, active filters, redacted security logs, and side effects. Do not "fix" either with wildcard CORS or `csrf.disable()`.

### Exercise 15 — Authorization Header on Cookie APIs

**Scenario:** A browser SPA Bearer client sends `Authorization: Bearer ...` to `/api/bearer/**`, and preflight fails because allowedHeaders only contains Content-Type.

**Hint:** If the endpoint is designed for SPA Bearer auth from a trusted origin, add `Authorization` to CORS allowed headers **for that route only**; the Resource Server must still validate JWT/opaque tokens. Do not enable CORS casually on M2M endpoints with no browser clients.

### Exercise 16 — Assessing a Security Incident

A team reports "CORS blocked" and shares only a JavaScript snippet `TypeError: Failed to fetch`.

**Task:** List at least eight pieces of diagnostic information to gather.

**Hint:** Frontend origin; API URL; method; request headers; credentials mode; whether preflight occurred; preflight status/ACAO/ACAM/ACAH/ACAC; actual status and headers; Cookie/SameSite classification; selected filter chain; proxy owner; browser Console CSP/TLS/network errors; confirmation of no side effects; request ID. Never collect raw secrets.

## 25. Self-Assessment Questions and Answers

**Question 1.** By HTTP structure, what characterizes a standard CORS preflight request?

**Answer:** Typically `OPTIONS` with `Origin` and `Access-Control-Request-Method`; it may also carry `Access-Control-Request-Headers` when the actual request uses headers requiring permission.

**Question 2.** Does `Access-Control-Request-Method: POST` mean the server is currently receiving a POST?

**Answer:** No. The current request is OPTIONS; that header only describes the method of the actual request the browser plans to send after preflight.

**Question 3.** Must browser preflight necessarily carry `JSESSIONID` or a Bearer token?

**Answer:** No. Browser preflights typically omit user credentials, so CORS must be evaluated before authentication. The actual request carries credentials per Fetch and cookie policies.

**Question 4.** Why does `OPTIONS /api/orders` returning 200 not prove the origin is allowed?

**Answer:** The browser also requires `Access-Control-Allow-Origin` and, where applicable, matching `Allow-Methods`/`Allow-Headers`/`Allow-Credentials`; a permitAll OPTIONS lacking CORS headers will still be rejected by the browser.

**Question 5.** For `Origin: https://attacker.example.org` not on the allowlist, what assertion matters?

**Answer:** Never emit ACAO for the attacker; with Spring's `DefaultCorsProcessor` on a configured route, 403 is typical. Check origin/method/headers as well, not status alone.

**Question 6.** Is `https://portal.example.net:8443` the same origin as `https://portal.example.net`?

**Answer:** No. An origin comprises scheme, host, and port; different ports mean different origins. Do not use prefix matching to permit both.

**Question 7.** Does `Origin: null` represent a trusted application origin?

**Answer:** No. It can represent sandboxed/opaque/file contexts; do not allow it by default.

**Question 8.** Why does cross-origin browser `POST application/json` normally preflight?

**Answer:** `application/json` is not a CORS-safelisted Content-Type, so the browser asks beforehand with OPTIONS. Custom headers such as `X-CSRF-TOKEN` also trigger preflight.

**Question 9.** Does cross-origin GET always trigger a preflight?

**Answer:** No. GET with safelisted request headers normally needs no preflight. Adding `Authorization` or custom headers generally triggers one.

**Question 10.** When permitting the frontend to send `X-CSRF-TOKEN`, which response header is used?

**Answer:** `Access-Control-Allow-Headers` on preflight. However, the CSRF token value itself is still validated separately by `CsrfFilter` on the actual POST.

**Question 11.** When permitting JS to read `X-Request-ID` from a response, which header is used?

**Answer:** `Access-Control-Expose-Headers: X-Request-ID` on the actual CORS response, since it is not a CORS-safelisted response header.

**Question 12.** Can `Set-Cookie` be exposed so JavaScript can read the raw session cookie?

**Answer:** No. `Set-Cookie` is a forbidden response header name; browsers block JS from reading it that way. Session cookies should be `HttpOnly` and managed by the browser.

**Question 13.** Why is ACAO `*` incompatible with credentialed fetch?

**Answer:** Browsers refuse to expose credentialed cross-origin responses when ACAO is wildcard. Use the exact allowed Origin and ACAC `true` when the server explicitly grants access.

**Question 14.** Does `Access-Control-Allow-Credentials: true` force the browser to always send a `SameSite=Lax` cookie on cross-site fetch?

**Answer:** No. Whether cookies are sent depends on credentials mode, Domain/Path/Secure/SameSite, and third-party cookie policy. ACAC primarily governs whether the credentialed response may be exposed via CORS.

**Question 15.** If preflight passes yet POST returns 403, should you change CORS first?

**Answer:** No. Determine first whether the actual 403 is from CSRF, authorization, or a custom policy. If it is missing CSRF/token, fix token/session handling rather than loosening ACAO.

**Question 16.** Why does CORS not replace CSRF protection?

**Answer:** CORS does not prevent every cross-origin request from being sent (forms/simple requests can reach the server) and does not apply to non-browser clients. Browser session-cookie unsafe mutations still require CSRF and authorization.

**Question 17.** Does a controller annotated with `@CrossOrigin("*")` automatically authenticate users?

**Answer:** No. CORS only controls whether browser JS can read responses per policy; authentication/session/JWT and object-level authorization are separate layers.

**Question 18.** What problem does `HttpSecurity.cors(Customizer.withDefaults())` solve?

**Answer:** It integrates CORS policy into Spring Security so preflights are processed before authentication when an appropriate source exists. It neither creates a secure allowlist automatically nor exempts actual requests from CSRF.

**Question 19.** Why not use `requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()` as the sole solution?

**Answer:** PermitAll on OPTIONS does not emit ACAO/ACAM/ACAH headers and can open an overly broad scope. Use a CORS processor/source with proper path and filter ordering.

**Question 20.** If `MockMvc` passes yet the browser receives duplicate ACAO headers, where can the bug be?

**Answer:** A reverse proxy/CDN/gateway may be adding headers outside Spring. Test the public HTTP edge and designate one policy owner.

**Question 21.** Why verify `Vary: Origin` when the server emits different ACAO values per Origin?

**Answer:** Shared HTTP caches must key responses by Origin to avoid serving frontend A's policy/headers to frontend B. For preflights, requested method/headers also matter.

**Question 22.** Does `Access-Control-Max-Age: 600` guarantee the browser caches preflight for exactly 600 seconds?

**Answer:** No. Browsers enforce their own caps and cache partitioning. Policy-change tests may need fresh browser contexts and must still verify actual responses.

**Question 23.** Can an attacker setting `Origin: https://portal.example.net` via curl gain user roles?

**Answer:** No. The Origin header is easily forged in non-browser clients and is neither a credential nor an authority. The backend must verify tokens/sessions and permissions.

**Question 24.** If an API returns 401 JSON yet the frontend reports a CORS error, what could be the cause?

**Answer:** The error response lacks ACAO/ACAC or a proxy rewrote headers; inspect actual status and response CORS policy in Network rather than changing 401 to 200.

**Question 25.** Do `Sec-Fetch-Site` and `Origin` completely replace CSRF tokens?

**Answer:** Not by default. They can provide defense-in-depth under endpoint-specific policies, but request contexts, browser support, and non-browser spoofing must be considered; session-cookie unsafe endpoints should keep appropriate CSRF protection.

**Question 26.** If an API is Bearer-only M2M, must CORS be enabled for backend workers to call it?

**Answer:** No. M2M HTTP clients are unaffected by browser SOP/CORS. CORS is needed only when cross-origin browser JS clients exist; the API still needs token validation and authz.

**Question 27.** Why do `SameSite` and CORS have different scopes?

**Answer:** SameSite is site-based and governs cookie transmission in certain contexts; CORS is origin-based and governs cross-origin JS resource access. Two subdomains can be same-site yet cross-origin.

**Question 28.** Can an SPA's CSP `connect-src 'self'` produce a false positive when testing CORS?

**Answer:** Yes. CSP can block fetch before the API receives preflight; allow the API origin in the test page's CSP or inspect Network to verify whether CORS was actually exercised.

**Question 29.** Does a blocked preflight prove the business service cannot be called by an attacker?

**Answer:** No. Attackers can use non-browser clients or requests requiring no preflight; the server must still enforce authentication/CSRF/authorization and prevent unauthorized side effects.

**Question 30.** When browser JavaScript catches a TypeError instead of seeing 403, what should be inspected first?

**Answer:** Whether Network shows OPTIONS, its response status/headers, whether the actual request ran, Console CSP/CORS/TLS errors, proxy ownership, cookie credential behavior, and the request ID.

## Conclusion

**Testing CORS preflight and rejected origins** is a core exercise for understanding the boundary between **browser policy**, **Servlet filters**, and **Spring Security**. An `OPTIONS` preflight carries `Origin`, `Access-Control-Request-Method`, and sometimes `Access-Control-Request-Headers`; it can arrive **without a session cookie**, so it must be handled by the CORS processor **before authentication** when the frontend origin/method/headers are valid.

A sound configuration not only emits `Access-Control-Allow-Origin` for approved frontends, but also **accurately rejects** attacker origins, lookalike hostnames, mismatched schemes/ports, `null` origin, disallowed methods, and disallowed request headers. For credentialed CORS, responses must use the **exact origin**, never wildcard `*`; `Access-Control-Allow-Credentials` does not replace authentication, does not force SameSite cookies to be sent, and grants no business privileges.

**A successful preflight does not justify dropping Spring CSRF tokens**. Actual POST requests still pass through authentication, `CsrfFilter` when browsers use session cookies, role/tenant/object authorization, and business validation. Cross-site HTML forms or non-browser clients can issue requests outside CORS preflight constraints, so CORS **can never serve as the sole CSRF or authentication layer**.

In Spring Security Servlet applications, pair `CorsConfigurationSource` with `HttpSecurity.cors()` on the appropriate `SecurityFilterChain` and URL scope, avoiding duplicated policies across Spring MVC, Servlet `CorsFilter`, and CDN/gateway layers. **MockMvc** verifies header/filter behavior, **HTTP integration** verifies the public edge, and **browser E2E** proves browsers enforce preflight, CORS, SameSite cookies, and CSP. Both positive and negative tests must verify **no side effects** occur when requests are rejected.

The consistent practice for the **SPRING_SECURITY_HTTP_PROTECTION** module is: *open CORS minimally only for frontend origins that genuinely need it; verify preflight requires no credentials, without weakening CSRF, authentication, authorization, or security headers on actual requests.*

## References

- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS must be processed before Spring Security, `http.cors`, and `CorsConfigurationSource`.
- [Spring Framework — CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): MVC global/handler CORS mappings, `@CrossOrigin`, and `CorsConfiguration`.
- [Spring Framework — CorsConfiguration API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/CorsConfiguration.html): allowed origins, patterns, methods, headers, credentials, and max age.
- [Spring Framework — UrlBasedCorsConfigurationSource API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/UrlBasedCorsConfigurationSource.html): register URL path-specific CORS policies.
- [Spring Framework — CorsUtils API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/cors/CorsUtils.html): identifying CORS/preflight requests.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CsrfFilter, CSRF token lifecycle, SPA integration.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): matcher order and authorization.
- [Spring Security — Testing Servlet Applications](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc, spring-security-test, and protecting requests.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, CORS request/response headers, and credentialed requests.
- [MDN — CORS preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request): concepts, OPTIONS, and preflight cache.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): exact origin and wildcard.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials): credentialed browser requests.
- [MDN — Access-Control-Request-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Request-Headers): requested non-safelisted headers.
- [MDN — Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers): allowlist request headers.
- [MDN — Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age): preflight cache.
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary): HTTP cache variation.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): `omit`, `same-origin`, and `include`.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): SameSite, Secure, and cookie scope.
- [MDN — Content-Security-Policy: connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src): frontend CSP fetch destinations.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): CORS request model, preflight, credential modes, and preflight cache.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF token, Origin checks, and SameSite defense-in-depth.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, authorization, and API hardening.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): OPTIONS, safe methods, and HTTP semantics.
