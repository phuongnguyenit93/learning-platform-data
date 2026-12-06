# Execution Order of CORS, Security Filters, and Gateways

## 1. Problem Statement and Learning Objectives

In the **INTEGRATION_API_REST** module, designing an API accurately around resources, URIs, HTTP methods, and status codes is necessary yet insufficient when browser JavaScript calls the API from another origin. A request can be blocked by **CORS**, rejected by a **security filter**, or intercepted by an **API gateway** before reaching the controller. These three layers serve distinct purposes, and misordering them creates confusing failures: `curl` succeeds while `fetch` reports a CORS error, or `OPTIONS` returns `401` even with a completely valid access token.

Running context:

- SPA frontend runs at **https://app.example.test**.
- REST API runs at **https://api.example.test** behind a gateway; the backend is **Spring Boot 3 / Spring Security 6**.
- Users list orders via **GET /api/v1/orders** or create orders via **POST /api/v1/orders**.
- Requests require **Authorization: Bearer ...**; the API enforces tenant and owner permissions.

**Objectives:**

1. Distinguish **same-origin**, **cross-origin**, CORS, and authentication.
2. Trace the exact path of an **`OPTIONS` preflight** and actual request through browser, gateway, security filters, and controller.
3. Configure Spring Security/Spring MVC so CORS runs before authentication/authorization **without opening unauthorized access**.
4. Analyze the impact of cookies, credentials, CSRF, CORS response headers, caching, and gateway errors.
5. Test using HTTP tools, `MockMvc`, and real browsers; inspect Network/Console to pinpoint the failing layer.
6. Apply to REST APIs with OpenAPI, pagination, `ETag`, error handling, and multi-tenant security.

**Core principle:** **CORS is neither authentication nor authorization.** It is the mechanism **browsers** use to decide which origin's JavaScript may read a response. The server must still validate tokens and resource permissions on the **actual request**, even when responses carry valid CORS headers.

## 2. How Do Origin, Site, and CORS Differ?

**Origin = scheme + host + port**. Two URLs differing in any component are different origins:

| Frontend | Target API | Cross-Origin? |
| --- | --- | --- |
| https://app.example.test | https://app.example.test/api | No |
| https://app.example.test | https://api.example.test/api | **Yes**: different host |
| http://localhost:3000 | http://localhost:8080 | **Yes**: different port |
| http://app.example.test | https://app.example.test | **Yes**: different scheme |
| https://app.example.test | https://app.example.test:8443 | **Yes**: different port |

**Same-site** (relevant to cookies/`SameSite`) and **same-origin** are not synonymous. The two subdomains `app.example.test` and `api.example.test` are **cross-origin**, yet in typical setups they are same-site. Cookie policies, schemeful same-site, third-party cookie blocking, and CORS must be evaluated separately.

A cross-origin request from JavaScript typically includes:

~~~http
Origin: https://app.example.test
~~~

The server can permit this origin via a response header:

~~~http
Access-Control-Allow-Origin: https://app.example.test
~~~

**`Access-Control-Allow-Origin` neither establishes a login session nor grants `documents:read` permission.** If the request lacks permission, the API must still return `401`/`403`; the difference is simply that the browser lets JavaScript **see** the error status/body when CORS is configured properly.

### 2.1. CORS Applies Only to Appropriate Client Models

- **Browser `fetch`/XHR** enforce CORS checks; browsers may withhold sending the actual request if preflight fails, or send the request and hide the response from JavaScript.
- **`curl`, Postman, and Java `HttpClient`** do not enforce browser CORS policies. They still require API tokens and permissions.
- **`Origin`** is a client-sent header that non-browser clients can spoof. Hence **never treat a valid `Origin` as proof of a trusted caller**.
- CORS does not replace **CSRF** defenses, **SSRF** defenses, CSRF tokens, validation, per-ID permission checks, or rate/quota limits.

## 3. When Does the Browser Send a Preflight?

Certain cross-origin requests proceed directly under **CORS-safelisted request** rules. Other requests must send an **`OPTIONS` preflight** before the actual request goes out.

For example, a simple `GET` with no non-safelisted headers may skip preflight:

~~~http
GET /api/v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json
~~~

However, requests carrying **`Authorization`** or `POST` requests with **`Content-Type: application/json`** typically trigger a preflight:

~~~http
OPTIONS /api/v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Characteristics of a preflight request:

- The actual HTTP method of the probe is **`OPTIONS`**, not `POST`.
- **`Access-Control-Request-Method`** declares the method the browser intends to send next.
- **`Access-Control-Request-Headers`** lists non-safelisted headers the browser plans to send; names and ordering may be normalized.
- The browser **does not attach the `Authorization` access token to the preflight** merely because the actual request will carry one. Preflights also normally **omit session cookies**.
- The preflight URL usually matches the actual request's resource path; the preflight must never create orders or run `POST` business logic.

Valid preflight responses can be **`200`** or **`204`** depending on the CORS processor:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET,POST,PATCH,DELETE
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

**A `2xx` status alone is not enough.** The browser checks whether origin, method, and requested headers are permitted. If any required header is missing or mismatched, the browser blocks the actual request.

### 3.1. Not Every Cross-Origin Request Preflights

Against the same API, a `GET` without `Authorization` and using only safelisted headers may send the actual request immediately. **No `OPTIONS`** in the Network panel does not prove CORS is off or broken. Preflights also have their own cache partitioned by browser/network partition and `max-age`, so `OPTIONS` may appear on the first call and disappear on subsequent calls.

A **simple request** is still subject to CORS on the **actual response**. If the server returns `200` without a valid `Access-Control-Allow-Origin`, the browser still blocks JavaScript from reading the body.

## 4. Exact Flow: Preflight Differs from Actual Request

~~~mermaid
sequenceDiagram
    participant B as Browser SPA
    participant G as Gateway
    participant C as CORS policy
    participant S as Security filters
    participant A as REST Controller

    B->>G: OPTIONS + Origin + ACR-Method/Headers
    G->>C: Route to CORS processor or handle locally
    C-->>G: 2xx + allow-origin/methods/headers
    G-->>B: Preflight response (no user auth)
    Note over B: Browser checks CORS and decides to send actual request
    B->>G: POST + Authorization + JSON + Origin
    G->>C: Check cross-origin policy
    C->>S: Validate JWT, CSRF if applicable
    S->>A: Only when request is authenticated/authorized
    A-->>S: HTTP 201/400/403...
    S-->>C: Response
    C-->>G: Response with CORS headers if Origin is valid
    G-->>B: Actual response, browser enforces CORS
~~~

**This is a conceptual flow:** a gateway may handle preflights itself **without forwarding `OPTIONS` to the backend**, or forward `OPTIONS` to the backend's CORS filter. Designate clearly **which layer owns the CORS policy** for a route so gateway and backend do not emit conflicting headers.

Two critical points:

1. **Preflight is not a business request.** It must be processed **before mandatory authentication of the actual request**. If `SecurityFilterChain` demands a JWT on every `OPTIONS` preflight, the browser gets `401`/`403` and **never sends the actual `POST`/`GET`**.
2. **Actual requests still go through authentication and authorization.** CORS allowing an origin does not mean the tenant/user may read or write a given order.

### 4.1. What Should the Gateway Handle?

Gateways typically handle **routing, TLS termination, origin allowlists or preflight forwarding, rate limiting, and error translation**. When the gateway is the primary CORS point:

- For valid preflights: return `2xx` and appropriate `Access-Control-Allow-*` headers **before checking user bearer tokens**.
- For actual requests: verify CORS origin (if gateway-managed), then pass through authentication/authorization per architecture.
- Never inject **`Authorization`** into preflights; never assume preflights carry cookies.
- Routes must allow `OPTIONS` to reach the right CORS handler, even when downstream routes declare only `GET`/`POST`.
- When the gateway rejects with `401`/`403`/`429` or generates `502`/`503`/`504`, **error responses still need appropriate CORS headers for allowed origins** if the client needs to read errors.
- If forwarding `OPTIONS` to Spring, ensure the gateway does not reject it upfront for missing tokens, API keys, or CSRF tokens.
- Never copy `Origin` into `Access-Control-Allow-Origin` blindly; check strictly against an allowlist.

**Preflights from disallowed origins** may receive `403`/`4xx` or a response omitting allow headers from the gateway. The browser will block; that is **no reason** to omit authentication on actual requests.

## 5. Why Is CORS Placed Before Security Filters?

Broken configuration example:

~~~text
Browser OPTIONS /api/v1/orders
        |
        v
Gateway demands bearer token
        |
        +--> 401 Unauthorized
        |
        v
Never reaches CORS processor -> Browser aborts POST
~~~

Or the gateway forwards the preflight, yet Spring Security rejects it because `OPTIONS` **lacks session cookies or `Authorization`**.

A valid configuration has two clear branches:

~~~mermaid
flowchart TD
    A[HTTP request arrives at gateway] --> B{Valid CORS preflight?}
    B -- Yes --> C[CORS processor checks origin / method / headers]
    C --> D[Return 2xx and CORS headers]
    B -- No --> E[Actual route or CORS error]
    E --> F[Security filter / authentication]
    F --> G{Authenticated and authorized?}
    G -- No --> H[401/403 per policy]
    G -- Yes --> I[Controller / service / data ACL]
    I --> J[2xx or business 4xx/5xx]
    H --> K[Apply CORS response headers if origin allowed]
    J --> K
~~~

In a Spring backend, **`CorsFilter`/CORS integration runs before security authentication filters**. It short-circuits valid preflights on the spot; for actual requests, it lets the request proceed and applies CORS headers to the response per policy.

**Merely adding `permitAll` for `OPTIONS` is not enough.** That may avoid `401`, yet the browser still receives no valid `Access-Control-Allow-Origin`/Methods/Headers. Conversely, opening all `OPTIONS` indiscriminately does not build a secure API. You must configure a **real CORS processor** and handle preflight per route.

### 5.1. Do Not Mistake CORS Headers for Access Rights

Imagine a `GET` request from user A to **`/api/v1/orders/B`**. The origin is allowed and A's JWT is valid, yet order B belongs to another tenant. The API must reject with **`403` or `404`** per privacy policy. Returning `Access-Control-Allow-Origin` cannot replace owner/tenant checks in the repository/service.

Likewise, checking `Origin` at the gateway cannot stop a malicious Java `HttpClient` from calling the API from another server; that is why independent authentication, authorization, rate limits, and auditing are required.

## 6. Spring Boot 3 + Spring Security 6: Reference Configuration

Example of a **pure Bearer JWT** API using no session cookies to authenticate `/api`. CORS is configured via **`CorsConfigurationSource`** for the API route, explicitly matching origin and methods. The code uses Spring Framework/Security 6 classes and assumes proper OAuth2 Resource Server/JWT setup.

~~~java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(
            List.of("https://app.example.test"));
        cors.setAllowedMethods(
            List.of("GET", "POST", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type",
            "If-Match", "Idempotency-Key"));
        cors.setExposedHeaders(List.of(
            "ETag", "Location", "Retry-After"));
        cors.setAllowCredentials(false);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(Customizer.withDefaults())
            .csrf(csrf -> csrf.disable()) // Valid only for bearer-only APIs
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/v1/public/**").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

Common imports needed: **`CorsConfiguration`**, **`UrlBasedCorsConfigurationSource`**, **`CorsConfigurationSource`**, **`HttpSecurity`**, **`SecurityFilterChain`**, **`Customizer`**, **`SessionCreationPolicy`**, **`HttpMethod`**, and Spring annotations; this snippet is not a standalone project. **JWT decoder/issuer/audience and role/tenant policies** must still be configured properly in the app.

**Rationale for each setting:**

- **`.cors(withDefaults())`** makes Spring Security run CORS processing before security filters that require a principal, using the provided `CorsConfigurationSource`.
- **`AllowedOrigins`** is an exact origin list; do not automatically permit every subdomain.
- **`AllowedMethods`/`AllowedHeaders`** must cover the methods and headers actual requests use. For **`Authorization` + `application/json`**, preflight asks for **`authorization,content-type`**.
- **`setAllowCredentials(false)`** fits the bearer-header model where fetch credentials exclude cookies. **Manually attached `Authorization` headers still work with `credentials: "omit"`**; credentials mode primarily governs ambient credentials like cookies.
- **`ExposedHeaders`** allows JavaScript to read non-CORS-safelisted response headers such as **`ETag`, `Location`, `Retry-After`**.
- **`MaxAge`** is how long browsers may cache **preflight results** within browser limits; it is not the TTL for `GET` data.
- **Disabling CSRF is valid only for chains that are truly stateless and do not rely on auto-sent cookies for auth.** If any API endpoint authenticates via session/cookie, design proper CSRF protection rather than copying `disable()`.

If the app defines **multiple `SecurityFilterChain` beans** (web login + JWT API), check **`@Order`**, `securityMatcher`, and each chain's CORS config. A fallback chain catching `OPTIONS` or a proxy filter ahead of Spring Security can break preflights.

### 6.1. Spring MVC and @CrossOrigin

Spring MVC supports **`@CrossOrigin`** or **`WebMvcConfigurer#addCorsMappings`**, yet when Spring Security is present, CORS must be **integrated with the security filter chain** so preflight runs before authentication. Never assume controller annotations will ever execute if a security filter blocks `OPTIONS` beforehand.

When combining **`@CrossOrigin`**, **global MVC**, **`CorsFilter`**, and a **gateway**, clarify which policy takes precedence/combines. Never emit two differing `Access-Control-Allow-Origin` headers or conflicting `allowCredentials` across layers; browsers reject responses with invalid duplicate ACAO values.

## 7. Distinguishing Actual Requests from Authn/Authz Errors

After preflight succeeds, the browser sends the actual request:

~~~http
POST /api/v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"items":[{"sku":"SKU-001","quantity":1}]}
~~~

If the token is valid and the caller has permission:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/33333333-3333-4333-8333-333333333333
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"id":"33333333-3333-4333-8333-333333333333","state":"CREATED"}
~~~

If the token is expired:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"type":"about:blank","title":"Unauthorized",
 "status":401,"code":"TOKEN_INVALID"}
~~~

**Bottom line:** an API can return **`401` properly** and **CORS properly** at the same time. If `401` omits `allow-origin`, `fetch` may surface only a CORS/`TypeError` and the frontend cannot read the status/code to redirect to login. Never drop JWT checks or change `401` to `200` just to fix CORS.

If the user is authenticated yet lacks access to the resource, the service returns **`403`** or **`404`** per privacy policy. CORS only enables the frontend to read the error code; it never turns `403` into `200`.

### 7.1. Commonly Confused Statuses

| Case | Handling Layer | Expected Result |
| --- | --- | --- |
| Disallowed origin | Browser/gateway CORS | Browser blocks, cannot read body |
| Unrouted preflight | Gateway/CORS | `404`/`405` or missing CORS headers; actual request never sent |
| Token demanded on preflight | Gateway/security | `401`/`403` before CORS; actual request never sent |
| Actual request missing JWT | Security filter | **`401`**, with CORS headers for allowed origins |
| Valid JWT, missing object permission | Service/authorization | **`403`/`404`**, with CORS headers |
| Invalid request body | MVC validation | **`400`/`422`** per contract, with CORS headers |
| Upstream times out | Gateway | **`504`**, should carry CORS headers if origin allowed |
| Backend returns malformed response | Gateway/app | **`502`/`5xx`**, safe error and consistent CORS |

**Gateways and Spring Security can respond before any controller runs**, so `@RestControllerAdvice` alone does not guarantee all errors carry identical CORS/Problem Details.

## 8. Credentials, Cookies, SameSite, and CSRF

Two common web authentication models exist; CORS/security ordering is similar in principle yet differs in credential requirements and CSRF defenses.

| Model | What Client Sends | CORS | CSRF |
| --- | --- | --- | --- |
| **Bearer token in `Authorization` header** | JS explicitly sets token on each request | `AllowedHeaders` must permit `Authorization`; can use `credentials: omit` | Without auto-sent credentials, bearer-only APIs may omit CSRF tokens; check all other auth paths |
| **Session/cookie authentication** | Browser auto-attaches `Cookie` when cookie policy and `fetch` permit | `credentials: include`; ACAO must be exact origin and `ACAC: true` | **Requires CSRF protection** on unsafe methods when relying on cookies/sessions |
| **Mixed cookie + bearer** | Has both manually attached tokens and auto-sent cookies | Apply credential rules for cookies | Never disable CSRF globally simply because part of the app uses JWTs |

Example cross-origin request sending cookies:

~~~javascript
const response = await fetch(
  "https://api.example.test/api/v1/profile",
  {
    method: "GET",
    mode: "cors",
    credentials: "include"
  }
);
~~~

For JavaScript to read the response when **`credentials` mode = `include`**, the browser requires:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Never use `Access-Control-Allow-Origin: *`** with credentialed requests. **`Access-Control-Allow-Credentials`** must be **`true`**; setting `false` does not act as a grant. On credentialed responses, `Access-Control-Allow-Origin` must be **one specific allowed origin**, never a comma-separated list or blindly reflected `Origin`.

Cross-site cookies may require **`SameSite=None; Secure`** and HTTPS; still, browser cookie policies, third-party blocking/partitioning, and same-site vs. cross-site differences determine whether cookies are sent. **CORS allowing credentials does not force the browser to send cookies.**

### 8.1. CORS Does Not Stop CSRF Attacks

If a user is logged in via a session cookie, a malicious site can trigger browser-permitted requests such as form `POST`s. Even though that site **cannot read the response due to CORS**, the server can still execute side effects if CSRF controls are absent.

Controls for cookie-based APIs: server-verified CSRF tokens, sensible `SameSite` cookies, `Origin`/`Referer` checks as an extra layer where appropriate, and per-operation authorization. If using a custom **`X-CSRF-Token`** header, preflight may need **`Access-Control-Allow-Headers: X-CSRF-Token`**; letting the header through CORS **does not replace validating the token**.

**Never copy `.csrf(disable())` from a bearer-only chain to a cookie-session website.** Separate `SecurityFilterChain`s or align CSRF matchers with the actual auth mechanism. For cross-origin apps, design safe frontend CSRF token retrieval and consistent cookie attributes.

### 8.2. Null Origin, Wildcards, and Allowlists

**`Origin: null`** can come from sandboxed documents, `file://`, or opaque origins; avoid allowing it by default on APIs holding sensitive data. Nor should you validate origins with **`endsWith("example.test")`**, which easily admits lookalike domains. Use an exact list or reviewed, constrained patterns.

**`Access-Control-Allow-Origin: *`** fits only APIs that are genuinely public by policy and use no browser credentials. For REST APIs with JWTs/tenant data, a tight origin allowlist limits browser-side exposure, yet **does not replace JWT/permission validation** because non-browser clients can spoof `Origin`.

## 9. Gateways, Backends, and CORS Headers: Avoiding Conflicting Layers

Two common architectures exist:

**Approach A – Gateway owns public CORS:** the gateway checks origins, handles preflights, and attaches allow headers to every response for valid origins, including gateway errors. The backend does not emit duplicate ACAO for that same public route, while still enforcing authentication, roles, tenant, and resource checks.

**Approach B – Backend owns CORS:** the gateway forwards `Origin`, `Access-Control-Request-*`, and `OPTIONS` to the backend without demanding a bearer token on preflight; Spring's `CorsFilter` processes it, and responses passing through the gateway do not have CORS headers stripped or duplicated. The gateway still needs a policy for errors it emits itself before reaching the backend.

No single physical ordering is forced on every gateway/framework, yet an invariant must hold: **preflights can be answered without user tokens, actual requests remain protected, and errors carry valid CORS headers when the origin is permitted**.

### 9.1. Failures Caused by Multiple Layers Adding Headers

Broken outputs:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Origin: *
~~~

Or:

~~~http
Access-Control-Allow-Origin: https://app.example.test, https://other.example.test
~~~

Browsers reject multiple origins in ACAO. If both gateway and backend add ACAO, **designate a single owner** or strip/override cleanly to guarantee **one value**. Gateway and backend CORS policies must also stay aligned on **allowed methods, headers, credentials, and routes**.

### 9.2. Gateway Redirects, Authentication, and OPTIONS Routing

Common failure modes:

- Gateway redirects **`OPTIONS /api/v1/orders`** to a login page with **`302`/`307`** due to missing session: browsers fail preflight/redirect handling.
- API gateway enforces **API key/JWT authentication before CORS**; tokenless `OPTIONS` → **`401`**.
- Ingress routes only `GET`/`POST` and omits `OPTIONS` → **`404` or `405`**.
- Gateway attaches ACAO to `200` responses yet forgets **`429`/`502`/`504`** → frontend sees only CORS errors during outages.
- Proxy rewrites path from **`/api/v1`** to **`/v1`**, while backend CORS config matches only **`/api/**`** → preflight matches no policy.
- WAF/rate-limiter treats all `OPTIONS` traffic as suspicious and blocks it → load-dependent CORS failures.

Inspect the **actual path received by the gateway**, downstream paths, CORS/auth filter ordering, and error-emitting components; never "fix" by dropping JWT checks across methods.

### 9.3. CORS Errors Can Mask Underlying Failures

When a gateway returns **`502`** without ACAO, JavaScript usually sees only a CORS/`TypeError` rather than the `502`. DevTools **Network** shows the response and headers; server/gateway logs correlated by request ID reveal the root cause. Never conclude from a console "CORS policy blocked" message that the backend has an authorization bug.

## 10. Vary, CDN Caching, and Exposing Response Headers

CORS typically requires **`Vary: Origin`** when the server emits ACAO dynamically by `Origin`. For preflight, caches must also distinguish **`Access-Control-Request-Method`** and **`Access-Control-Request-Headers`**, as requests to the same URL can ask about different methods/headers.

~~~http
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

Proxies/caches must **preserve `Vary` entries** when adding/merging headers. If origin A's preflight cache entry is wrongly served to origin B or an unapproved method, browsers receive inaccurate CORS metadata. Browsers also keep a **private preflight cache**, distinct from HTTP CDN caches.

**`Access-Control-Max-Age`** specifies how long preflight decisions are cached, **not** permission to cache order data. Personal order responses should use **`Cache-Control: private, no-store`** where appropriate. CDNs must never cache user-specific JSON by URL alone while ignoring `Authorization`, tenant, and permissions.

### 10.1. Headers Readable by JavaScript

Browsers expose certain **CORS-safelisted response headers** automatically, whereas headers such as **`ETag`, `Location`, `Retry-After`, `X-Request-Id`** typically must be declared:

~~~http
Access-Control-Expose-Headers: ETag, Location, Retry-After, X-Request-Id
~~~

Example frontend creating an order and reading `Location`:

~~~javascript
const response = await fetch(
  "https://api.example.test/api/v1/orders",
  {
    method: "POST",
    mode: "cors",
    credentials: "omit",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      items: [{ sku: "SKU-001", quantity: 1 }]
    })
  }
);

if (!response.ok) {
  const problem = await response.json();
  throw new Error(problem.code || "ORDER_REQUEST_FAILED");
}
const location = response.headers.get("Location");
~~~

This request usually triggers a preflight because of `Authorization` and JSON `Content-Type`. **`credentials: "omit"` does not strip the `Authorization` header explicitly set by the app**; it stops the browser from sending ambient credentials like cookies. If the response includes `Location` without **`Access-Control-Expose-Headers: Location`**, the frontend gets **`null`** when reading the header even though the request succeeded. `Location` must still be constructed safely server-side without trusting unvalidated client `Host`/`Forwarded` headers.

**`ExposedHeaders` does not grant permission to fetch the resource at `Location`.** The follow-up `GET` to `Location` must still pass JWT and resource authorization.

## 11. Testing with curl: Separating Preflight and Actual Requests

`curl` does not enforce CORS, yet it can simulate preflights to verify exact headers returned by the gateway and Spring.

~~~bash
curl -i -X OPTIONS \
  'https://api.example.test/api/v1/orders' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
~~~

**Expected:** `2xx`; exact **`Access-Control-Allow-Origin`**, permitting **`POST`** and requested headers; **no Bearer token required**. `204` is not mandatory: Spring's CORS processor may return `200`.

Test an unknown origin:

~~~bash
curl -i -X OPTIONS \
  'https://api.example.test/api/v1/orders' \
  -H 'Origin: https://attacker.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
~~~

**Expected:** no ACAO for the unknown origin; the server may return `403` per policy. Never reflect an origin merely because the client sent the header.

Test an actual request without a token:

~~~bash
curl -i 'https://api.example.test/api/v1/orders' \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json'
~~~

**Expected:** **`401`** from the security filter (when the endpoint requires auth), **plus** valid ACAO so JS sees the `401`. When providing a valid token for a tenant lacking permission, expect **`403`/`404`**, never `200` merely because the origin is allowed.

**Test through both the public gateway endpoint and the backend test endpoint** when diagnosing: if the backend `OPTIONS` succeeds while gateway `OPTIONS` returns `401`, the bug is in the gateway. However, access the backend directly only inside permitted test environments—never expose internal ports to the Internet for debugging.

## 12. MockMvc Testing CORS and Spring Security Ordering

In a project with **`spring-security-test`**, write integration tests with `SecurityFilterChain` active:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CorsSecurityIntegrationTest {
    @Autowired MockMvc mvc;

    private static final String APP =
        "https://app.example.test";

    @Test
    void preflightDoesNotRequireBearerToken() throws Exception {
        mvc.perform(options("/api/v1/orders")
                .header(HttpHeaders.ORIGIN, APP)
                .header(
                    HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(
                    HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,content-type"))
            .andExpect(status().is2xxSuccessful())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, APP))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")));
    }

    @Test
    void actualRequestNeedsAuthEvenWithAllowedOrigin()
            throws Exception {
        mvc.perform(get("/api/v1/orders")
                .header(HttpHeaders.ORIGIN, APP))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, APP));
    }

    @Test
    void untrustedOriginIsNotAllowed() throws Exception {
        mvc.perform(options("/api/v1/orders")
                .header(HttpHeaders.ORIGIN,
                    "https://attacker.example.test")
                .header(
                    HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
~~~

Requires JUnit, `MockMvc`, `HttpHeaders`, and Hamcrest **`containsString`** imports. Assumes the JWT resource server and **`/api/v1/orders`** are matched by section 6's chain; filters must genuinely run in the test. Never test controllers with security filters disabled, as that misses preflight/security ordering.

Add tests for **actual requests with a valid JWT lacking object permissions** (`403`/`404`) and **actual requests with a sufficiently privileged JWT** (`2xx`). Verify CORS response headers on `401`/`403` and gateway `5xx` errors using tests outside `MockMvc`.

## 13. Real Browser Testing and Failure Matrix

`MockMvc` proves Spring emits headers; it cannot replace the browser deciding **whether to send the actual request and let JS read the response**. Use Playwright or browser integration tests across two real origins and a production-like gateway/ingress, inspecting DevTools Network.

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| C01 | Simple cross-origin `GET` | Response carries ACAO; may skip preflight |
| C02 | JSON `POST` + `Authorization` | `OPTIONS` precedes `POST` when uncached |
| C03 | Tokenless `OPTIONS` | `2xx` and allow headers |
| C04 | `OPTIONS` from unknown origin | Disallowed; browser does not send `POST` |
| C05 | `OPTIONS` asking `PATCH`/`If-Match` | Only allowlisted methods/headers permitted |
| C06 | Actual request missing JWT | `401`, JS reads status |
| C07 | Valid JWT, wrong tenant/order ID | `403`/`404`, zero data leak |
| C08 | `POST` with valid token | `201` + `Location`, JS reads `Location` when exposed |
| C09 | Cookie `credentials: "include"` | Exact ACAO, `ACAC: true`, CSRF protects unsafe requests |
| C10 | Wildcard ACAO + `include` | Browser blocks; test rejects this config |
| C11 | Gateway blocks `OPTIONS` | CI catches `401`/`403`/`404`/`405` at gateway |
| C12 | Gateway returns `429`/`502`/`504` | Errors carry CORS headers for valid origins |
| C13 | Gateway and backend both add ACAO | No duplicate/multiple ACAO values |
| C14 | CDN caches preflight across origins/methods | Complete `Vary`, no cross-reuse |
| C15 | `Origin: null` / file sandbox request | Not granted access outside policy |
| C16 | Preflight cache expires | Browser re-sends `OPTIONS` and picks up new policy |
| C17 | Cross-origin `GET` `ETag`/`304` | Client reads `ETag` and proper `304` path |
| C18 | Valid CORS response lacking object ACL | CORS is never treated as authorization |
| C19 | Proxy path rewrite on `/api` | CORS policy matches the URL reaching the service |
| C20 | Browser omits cookie due to `SameSite` | Cookie policy is not confused with CORS |

**Note on `304` testing:** browsers/`fetch` handle cache revalidation per Fetch/HTTP caching; do not assume scripts always observe status `304` across all cache modes. Verify `ETag`/expose and revalidation behavior at wire, gateway, and cache layers.

## 14. Quick Diagnostics by Symptom

| Symptom | Common Cause | First Place to Check |
| --- | --- | --- |
| `curl` `200`, browser reports CORS | Response lacks proper ACAO/ACAC | `Origin` and response headers |
| `OPTIONS` `401`, `POST` never appears | Gateway/security filter ran before CORS | Preflight auth bypass on matching route |
| `OPTIONS` `200`, `POST` still not sent | Missing allowed method/header/origin | Compare `ACR-Method`/Headers with allowlist |
| `POST` sent, JS gets `TypeError` | Actual response/error lacks CORS | Network response and gateway errors |
| Fails only when token expires | `401` lacks CORS headers | Security entry point / response filter |
| Fails only when DB is down | Gateway/app `5xx` lacks CORS | Gateway error path |
| Cookie request fails | ACAC, credentials, `SameSite`/`Secure`/third-party block | Browser cookie policy and CSRF |
| `ETag`/`Location` reads as `null` | Missing `Access-Control-Expose-Headers` | `ExposeHeaders` |
| Two ACAO headers present | Gateway and Spring both set it | Single policy owner and strip/override |
| Origin A works, origin B fails | Policy, wildcard/pattern, or cache `Vary` | Allowlist and `Vary` |
| Unexpected preflight re-transmission | `Max-Age`/cache partitioning/browser caps | Do not confuse CDN vs. browser preflight cache |
| Bypassed with `curl` though browser fails | CORS is not API permission enforcement | JWT, tenant/object ACL |

**Debugging workflow:** check whether the browser sends `OPTIONS` → status/headers of `OPTIONS` at gateway → whether actual request fires → actual status from security/controller → CORS headers on actual/error responses → cookies/CSRF/cache if applicable. Never disable security to "fix CORS."

## 15. Hands-On Exercise: SPA Calling Order API via Gateway

**Context:** an SPA at **https://app.example.test** calls the Order API at **https://api.example.test**. A gateway forwards **/api/v1/orders** to Spring Boot 3. The API uses Bearer JWTs with tenant-isolated data; the frontend needs to create orders, read **`Location`**, and catch expired tokens.

**Prompt (100 points):**

1. **CORS and ordering – 30 pts.** Diagram `OPTIONS` preflight, actual `POST`, gateway, and Spring Security. Explain why `OPTIONS` has no token while `POST` must, and the difference between a CORS allowlist and JWT/tenant authorization. Configure access solely for the `app` origin, `GET`/`POST`/`PATCH` methods, and `Authorization`/`Content-Type`/`If-Match` headers.
2. **Spring/gateway – 25 pts.** Write `CorsConfigurationSource` and `SecurityFilterChain` with CORS integration; ensure JWT + order-ID permissions on actual requests. Choose either gateway or backend as CORS owner, handling preflights and every error path without emitting duplicate ACAO.
3. **Browser and HTTP contract – 20 pts.** Write a JSON `fetch` `POST` with Bearer token, exposing `Location`/`ETag`/`Retry-After`. Explain the browser error on disallowed `Origin` and why `curl` can still call the API with a token. Contrast with switching to session cookies, `credentials: "include"`, and CSRF.
4. **Testing – 25 pts.** At least eight cases covering tokenless `OPTIONS`, unknown origin, actual `401`, tenant `403`, `POST` `201`/`Location`, gateway `502`/`504`, duplicate ACAO, cookies/CSRF, and `Vary` preflight caching.

**Implementation hints:**

- Choose **one authoritative origin-allowlist policy**; the gateway can answer `OPTIONS` or forward to Spring `CorsFilter`, never demanding user JWTs on preflights.
- In Spring Security, wire **`.cors(Customizer.withDefaults())`** ahead of auth via the standard integration, scoping REST rules strictly to needed origins/methods/headers.
- `POST` requests must pass Bearer validation, tenant-aware repositories, validation, and business rules. Return **`201 Created`** with `Location` on creation, and **`401`/`403`/`404`** when unauthorized.
- Frontend uses `fetch` **`mode: "cors"`**, sends `Authorization` on actual requests, reads `Location` via **`Access-Control-Expose-Headers`**, and handles Problem Details errors safely.
- Automate tests across both **`MockMvc`** and **gateway/browser**. Never treat `OPTIONS` `2xx` as sufficient: assert both preflight headers and that JavaScript actually reads `401` or `201`.

**Completion criteria:** the site operates without disabling security or needing ad-hoc proxies; preflights succeed for allowed origins while cross-tenant actual requests remain rejected; both success and error responses carry proper CORS headers; unknown origins cannot read responses in browsers.

## 16. Production Checklist and Authoritative Sources

- [ ] **Origin** explicitly defined by scheme/host/port; same-site is not confused with same-origin.
- [ ] Simple cross-origin requests, `OPTIONS` preflights, and actual requests are distinguished.
- [ ] Preflights are processed by CORS **before actual-request JWT/session checks**.
- [ ] Gateway routes or responds to `OPTIONS` intentionally, never redirecting to login.
- [ ] Spring Security integrates a CORS processor on the matching chain, not merely `permitAll(OPTIONS)`.
- [ ] Actual requests are always authenticated/authorized by gateway/service per policy, even for valid origins.
- [ ] Origin allowlists are explicit, without dangerous wildcards or blind `Origin` reflection.
- [ ] Credentialed requests use exact ACAO, `ACAC: true`, sound cookie policies, and CSRF protection.
- [ ] ACAO has **one consistent value** across gateway and backend.
- [ ] CORS headers appear on actual `2xx` responses and `401`/`403`/`429`/`5xx` errors from relevant layers.
- [ ] `Vary: Origin` and `Access-Control-Request-Method`/`Headers` are preserved when caching; zero cross-tenant cache leaks.
- [ ] `ETag`/`Location`/`Retry-After` are exposed when JS must read them, without leaking data via exposed headers.
- [ ] Tested via `curl`, `MockMvc`, gateway, real browsers, and scenarios for expired tokens, cookies, and blocked `OPTIONS`.
- [ ] Request IDs/tracing distinguish CORS, auth, gateway, and controller errors.

**Remember:** **CORS determines which origin's JavaScript may read a response; authentication identifies the caller; authorization determines what they may do; gateways govern which layers requests traverse.** For preflights, CORS must answer before demanding user credentials. For actual requests, no layer may skip JWTs, tenant permissions, or validation just to silence a browser error.

### Study Resources

- **Fetch Standard / CORS protocol** (WHATWG): preflight, request credentials mode, response header exposure, and CORS checks.
- **MDN Web Docs**: Cross-Origin Resource Sharing, HTTP access control, Fetch API, and cookie credentials.
- **Spring Security Reference**: CORS integration, `SecurityFilterChain`, CSRF protection, and OAuth2 Resource Server.
- **Spring Framework Reference**: Web MVC CORS, `CorsConfigurationSource`, `CorsFilter`, and `WebMvcConfigurer`.
- **RFC 9110 – HTTP Semantics**, **RFC 9457 – Problem Details**, and **OpenAPI Specification 3.1**.
