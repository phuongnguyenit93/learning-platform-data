# Cross-Origin Frontends and Coordinating Credentials with CORS

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a Single-Page Application (SPA) may run on **https://app.example.com**, while the Spring Security backend sits at **https://api.example.com**. These two addresses have different **origins**. When the API authenticates via cookies, secure integration requires coordinating four independent mechanisms: **Fetch credentials**, **CORS**, **cookie policies**, and **CSRF tokens**.

Fixing only CORS can let the frontend see responses while still hitting **401/403** because cookies are omitted or CSRF tokens mismatch. Fixing only CSRF can let the server process requests while the browser still blocks JavaScript from reading responses due to missing CORS headers. Above all, **CORS is not a substitute for CSRF**.

This lesson covers browser flows, OPTIONS preflight, SameSite, Secure, Domain/Path, session cookies, JSON token endpoints, **Servlet** and **Reactive/WebFlux** configurations, attack testing, and diagnosing conflicts with CSP, HSTS, security headers, and the HTTP firewall.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **origin** from **site**, explaining why two subdomains can be cross-origin yet same-site.
2. Choose the right **credentials: omit / same-origin / include** mode in Fetch.
3. Configure **Access-Control-Allow-Origin** with an explicit allowlist and **Access-Control-Allow-Credentials**, without opening wildcards.
4. Explain why **OPTIONS preflight does not carry session cookies** and must execute before authentication.
5. Issue CSRF tokens via **GET /api/csrf JSON** when the frontend cannot read the API's host-only cookie.
6. Combine CORS and CSRF configurations properly on **HttpSecurity** or **ServerHttpSecurity**.
7. Test preflight, POSTs with missing/invalid tokens, login/logout, session cookies, SameSite, and permissions.
8. Diagnose root causes of 401/403/CORS errors without disabling defense layers.

## 1. Origin, Site, and Cookie Scope Are Not the Same

A URL's **Origin** consists of **scheme + hostname + port**. Changing any one component creates a different origin.

**Site** in modern SameSite typically checks **scheme and registrable domain** (*schemeful same-site*). Two subdomains under the same registrable domain can be same-site despite being cross-origin.

| Frontend | API | Same Origin? | Usually Same-Site? |
| --- | --- | --- | --- |
| https://app.example.com | https://app.example.com/api | Yes | Yes |
| https://app.example.com | https://api.example.com | No | Yes |
| https://app.example.com | https://app.example.com:8443 | No | Yes |
| http://app.example.com | https://app.example.com | No | No under schemeful same-site |
| https://app.example.com | https://login.other-domain.test | No | No |

**CORS** governs whether **cross-origin** JavaScript can read responses and perform preflighted requests. **SameSite** governs cookies by site relationship. **Domain/Path** defines the scope where cookies are sent and visible to JavaScript.

### 1.1. Host-Only API Cookies Cannot Be Read from Another Subdomain SPA

The API at api.example.com may return:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=session-123; Path=/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: XSRF-TOKEN=token-abc; Path=/; Secure; SameSite=Lax
~~~

Without a **Domain** attribute, these are normally **host-only cookies** scoped to api.example.com. On a page at app.example.com:

- JavaScript **cannot read** api.example.com's host-only XSRF cookie via **document.cookie**, even though the XSRF cookie lacks HttpOnly.
- JavaScript also cannot read JSESSIONID due to HttpOnly and the different hostname.
- The browser **can still send these cookies** to api.example.com when Fetch credentials, cookie scope, and browser policies allow.
- A CORS allowlist **does not grant permission** for the SPA's document.cookie to read another host's cookies.

Setting **Domain=example.com** on XSRF-TOKEN widens the cookie scope so JavaScript across multiple subdomains can read it. This is not the default recommendation because it expands the surface for **cookie injection**, duplicate cookies, and leakage via untrusted subdomains.

### 1.2. Auth Cookies and CSRF Headers Have Separate Roles

| Component | Who Attaches It to the Request? | Meaning |
| --- | --- | --- |
| HttpOnly JSESSIONID | Browser when cookie matches | Authenticated session |
| JWT in HttpOnly cookie | Browser when cookie matches | Browser-managed credential |
| XSRF-TOKEN cookie | Browser when cookie matches | Storage for CSRF token in cookie-based approach |
| X-CSRF-TOKEN / X-XSRF-TOKEN header | Actively attached by app script | Actual CSRF token for server validation |
| Authorization: Bearer | Actively attached by client | Client-managed credential |

Stateless backends can still suffer CSRF when JWTs live in browser-auto-sent cookies. An API that genuinely accepts only client-attached Bearer headers with no cookie/Basic/SSO fallback usually has a different threat model; you must still evaluate **login, refresh, and logout** separately if those endpoints use cookies.

## 2. Fetch Credentials: Allows Sending Cookies, Not Reading Another Host's Cookies

Fetch has three credentials modes:

| Value | Same-Origin Cookies | Cross-Origin Cookies | When Appropriate |
| --- | --- | --- | --- |
| **omit** | No | No | Requests not using browser credentials |
| **same-origin** (common default) | Yes if cookie valid | No | Same-origin APIs |
| **include** | Yes if cookie valid | Possibly, if browser policy permits | Cross-origin SPA calling cookie-based API |

Example:

~~~javascript
const API = "https://api.example.com";

async function getCurrentUser() {
  const response = await fetch(API + "/api/me", {
    method: "GET",
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) throw new Error("API response " + response.status);
  return response.json();
}
~~~

**credentials: include is necessary, not sufficient.** Cookies must still be unexpired, match Secure/Domain/Path/SameSite, fit the browser context, and satisfy any third-party cookie restrictions.

### 2.1. credentials: include Does Not Change document.cookie

~~~javascript
// The browser can send valid cookies belonging to api.example.com:
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});

// Yet the app.example.com page only sees cookies within its own scope:
const cookieNamesVisibleHere = document.cookie
  .split("; ")
  .map(value => value.split("=")[0]);
~~~

CORS does not let JavaScript read **Set-Cookie** values directly from Fetch response headers; Set-Cookie is a special browser-handled header hidden from client scripts.

### 2.2. Authorization Headers Are a Different Decision

If the frontend explicitly attaches **Authorization: Bearer**, code supplies that header rather than the browser auto-sending a cookie. In cross-origin calls, the Authorization header can trigger preflight and must be listed in allowedHeaders. Do not default to **credentials: include** if a Bearer-only API needs no cookies.

However, if the backend also accepts JWT or session cookies as fallback credentials, never conclude "because the frontend sends Bearer, the entire API is free of CSRF."

## 3. CORS and Access-Control-Allow-Credentials

**CORS** is a cooperative policy between browser and server determining which JavaScript origins may access cross-origin responses. When the frontend sends Fetch with credentials include, responses must allow the **exact origin** and **credentials**.

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"id":"u-123","displayName":"Alice"}
~~~

For credentialed requests, **Access-Control-Allow-Origin must be an explicit origin**, never a wildcard. Never write middleware that arbitrarily reflects any Origin while returning **Access-Control-Allow-Credentials: true**, as malicious origins could read session-authenticated data if other conditions align.

### 3.1. Key CORS Headers

| Header | Role |
| --- | --- |
| Origin (request) | Origin of the initiating JavaScript |
| Access-Control-Allow-Origin | Origin permitted to read the response |
| Access-Control-Allow-Credentials | Allows credentialed response to be exposed to JS |
| Access-Control-Allow-Methods | Methods allowed during preflight |
| Access-Control-Allow-Headers | Custom request headers allowed during preflight |
| Access-Control-Max-Age | Caches preflight results within browser limits |
| Vary: Origin | Helps caches distinguish responses by Origin when needed |
| Access-Control-Expose-Headers | Exposes extra standard response headers to JS; does not expose Set-Cookie |

**CORS is browser-enforced**, not server-side authentication. Curl/Postman can issue direct requests unconstrained by browser CORS policies; the API must still enforce authentication, authorization, CSRF verification, and validation.

### 3.2. A Browser CORS Error Does Not Prove the Request Was Not Processed

For a "simple" request requiring no preflight, the browser can dispatch the request to the server first and only afterward block JavaScript from reading the response due to missing CORS headers. **Side effects may already have occurred**, even though the frontend sees a CORS error.

Therefore, never use CORS in place of CsrfFilter. CORS governs cross-origin JavaScript access, whereas CSRF tokens validate the intentionality of state-changing requests—including requests triggered by cross-site HTML forms.

## 4. OPTIONS Preflight Does Not Carry Session Cookies

A cross-origin SPA JSON POST with a custom CSRF header normally makes the browser send a **preflight**:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Preflight requests normally have **no Cookie: JSESSIONID** and no CSRF token from the actual POST. That is expected behavior. The server's CORS handler processes OPTIONS and responds:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT,PATCH,DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Max-Age: 900
Vary: Origin
~~~

If the policy permits, the browser then sends the actual POST request with cookies and the CSRF header:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: JSESSIONID=authenticated-session
X-CSRF-TOKEN: token-from-current-session
Content-Type: application/json

{"sku":"P100","quantity":2}
~~~

~~~mermaid
sequenceDiagram
    autonumber
    participant UI as SPA app.example.com
    participant B as Browser
    participant C as CORS in Spring
    participant SEC as CSRF/Auth
    participant API as Controller
    UI->>B: fetch POST JSON + CSRF header, credentials include
    B->>C: OPTIONS with Origin and Access-Control-Request-*
    C-->>B: Allow origin, credentials, method, and header
    B->>SEC: Actual POST with Cookie and CSRF header
    SEC->>SEC: Verify CSRF token, session, and permissions
    SEC->>API: Valid request
    API-->>B: Response and CORS headers
    B-->>UI: Deliver response if CORS is valid
~~~

If authentication runs before CORS, it may treat OPTIONS as an anonymous unauthenticated request and return **401/403/redirect**. The browser reports a preflight failure; tweaking the CSRF repository at that point will not fix the real issue.

**The CORS processor must handle preflight before authentication steps.** Spring Security integrates **CorsFilter** on Servlet and **CorsWebFilter** on Reactive. Never disable all security or simply permitAll OPTIONS while omitting CORS headers.

## 5. CSRF and CORS Must Be Verified Independently

| Scenario | CORS | Cookie/Session | CSRF | Typical Result |
| --- | --- | --- | --- | --- |
| Allowed origin SPA omits credentials include | Valid | Not sent | May mismatch session | 401/403 |
| SPA sends cookie but omits CSRF header | Valid | Present | Missing | Blocked by CSRF filter |
| SPA sends valid token but user lacks role | Valid | Present | Valid | Authorization 403 |
| Origin not in allowlist | JS cannot read response | Browser may send cookies per policy | Unknown | CORS error; backend must still protect itself |
| Preflight blocked by authentication | OPTIONS fails | Preflight lacks cookies | POST never sent | Browser stops after preflight |
| Actual POST has valid CSRF but response lacks CORS | JS-side error | Present | Possibly valid | Server may already have processed it |
| API only uses client-attached Bearer headers | Still needs CORS | May need no cookies | Depends on threat model | Authenticate Bearer and permissions |

### 5.1. HTML Forms and Custom Headers

An HTML form on an untrusted site can trigger a POST without reading the response. Whether the browser attaches cookies depends on SameSite and request type, yet **CORS is not a barrier to rely on for arbitrary form POSTs**.

Legitimate SPA JavaScript must obtain a CSRF token over a backend-protected protocol and explicitly attach it in **X-CSRF-TOKEN** or **X-XSRF-TOKEN**. Spring Security validates the token independently of CORS. Custom headers trigger preflight cross-origin, which is never a reason to drop CSRF tokens.

## 6. Spring Security Servlet: CORS with Credentials While Keeping CSRF Enabled

Examples use **Spring Boot 3, Spring Security 6.x, and Java 17+**. The SPA runs at **https://app.example.com**, the API at **https://api.example.com**, and the backend authenticates via **session cookies**. First, define an exact CORS policy.

### 6.1. Configuring CorsConfigurationSource for the API

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ApiCorsConfiguration {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of(
            "https://app.example.com"
        ));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));

        cors.setAllowCredentials(true);
        cors.setMaxAge(900L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Review each option carefully:

- **allowedOrigins** uses the **full origin** with scheme/host/port; do not write just `example.com`, as that is not a valid Origin.
- **allowCredentials(true)** lets the browser expose credentialed responses when cookies are valid; it **does not force the browser to send cookies**.
- **allowedMethods** lists actual API methods permitted during preflight. The CORS processor handles OPTIONS automatically; never make the entire API public.
- **allowedHeaders** must list the custom CSRF headers used by your frontend. If the API uses Authorization: Bearer, include Authorization only when actually needed.
- **maxAge** caches preflight results, **not** CSRF tokens or user responses.
- **/api/** is an illustrative scope. If the frontend calls POST login, POST logout, or refresh cookies on other paths, the CORS policy must cover those paths under an appropriate contract.
- **Never use wildcard allowedOrigins with allowCredentials=true**, and never reflect arbitrary Origins. With dynamic subdomain lists, constrain allowedOriginPatterns carefully and test untrusted origins.

If an application has multiple **SecurityFilterChains** or multiple **CorsConfigurationSource** beans, bind the right source explicitly per chain; Spring Security cannot always infer which source to pick. Avoid overlapping CORS setups across Spring MVC, custom filters, and Spring Security.

### 6.2. SecurityFilterChain Handling CORS Before Authentication

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
~~~

**Why not csrf.disable()?** CORS allows cross-origin browsers to exchange data; session cookies are still auto-sent on matching requests, so POST/PATCH/DELETE require CSRF tokens per policy. Enabling **cors(...)** does not remove CsrfFilter.

**formLogin here merely illustrates a session-cookie web app.** Default formLogin uses POST /login and redirects, not a custom JSON login returning 200. For a cross-origin SPA logging in/out via Fetch, implement and test the auth success/failure contract, session cookies, CSRF on POST login/logout, and CORS on those exact paths. Do not extrapolate an entire login system from these two beans alone.

**permitAll GET /api/csrf** serves token bootstrapping before login or after logout, without granting business permissions. In real apps, tighten authorization under /api/** by role, scope, and domain rules.

### 6.3. JSON GET /api/csrf Endpoint for a Cross-Hostname Frontend

When the API issues **host-only** cookies on api.example.com, scripts on app.example.com cannot read that XSRF cookie. A clean approach is keeping the default **HttpSessionCsrfTokenRepository** and returning the token to the exact SPA origin in a **JSON response**. The GET is guarded by the CORS allowlist, while POSTs remain verified by CsrfFilter.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionCsrfController {

    record CsrfResponse(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfResponse> csrf(HttpServletRequest request) {
        CsrfToken csrfToken = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (csrfToken == null) {
            throw new IllegalStateException("CSRF filter is not configured");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfResponse(
                csrfToken.getHeaderName(),
                csrfToken.getToken()
            ));
    }
}
~~~

**Conditions for the endpoint to work safely:**

1. The token GET uses **credentials: include** from the SPA so the browser sends/stores matching session cookies.
2. **getToken()** materializes the deferred token; if storing it in an anonymous session, the backend may issue a pre-login JSESSIONID.
3. The JSON GET response sets **Cache-Control: no-store**, never logs tokens, and is readable only by allowlisted origins.
4. POST uses the **same session cookie** as the token GET and places the token in the header named **headerName** from the response.
5. Spring Security 6 Servlet normally defaults to **XorCsrfTokenRequestAttributeHandler**. The CSRF token value pulled from the request attribute may be an **XOR-masked token**. The client sends **the exact JSON value**; the request handler must decode it accordingly.
6. Never pair a JSON endpoint returning masked tokens with a custom handler that always treats header tokens as raw, unless you design and test a custom protocol.
7. **Never use GET /api/csrf to grant authentication.** Anonymous tokens grant zero access to protected APIs.

Illustrative response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Content-Type: application/json
Set-Cookie: JSESSIONID=anonymous-session; Path=/; HttpOnly; Secure; SameSite=Lax

{"headerName":"X-CSRF-TOKEN","token":"token-presentation"}
~~~

The session cookie is stored by the browser, yet frontend JS cannot read JSESSIONID directly from Set-Cookie. In other runs, if a cookie already exists, the GET response may omit Set-Cookie.

### 6.4. Session Cookie Configuration for HTTPS Production

~~~properties
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
~~~

This illustrates a **cross-origin yet same-site SPA/API over HTTPS**. SameSite=Lax usually still permits cookies on **same-site** cross-origin fetches if other attributes align. If SPA and API reside on **two different sites**, Lax can block cookies on cross-site fetches even when CORS is valid.

Only choose **SameSite=None; Secure** after assessing third-party cookie restrictions, CSRF, SSO, and deployment paths. A BFF/same-site topology may be necessary if browsers block third-party cookies.

### 6.5. If You Want to Use CookieCsrfTokenRepository

You can use **CookieCsrfTokenRepository** with a compatible handler, yet a cross-hostname frontend still **cannot read the API's raw host-only cookie**. There are three paths:

- Put SPA and API on the same origin via a **reverse proxy/BFF**, then read the XSRF-TOKEN cookie in JavaScript and send raw **X-XSRF-TOKEN**.
- Expose an API endpoint returning the token in **JSON**, with repository and request handler aligned on **raw/masked tokens**; the CSRF cookie does not have to be JS-readable.
- Consider a subdomain-shared Domain cookie only when the entire scope is trusted and cookie injection plus browser policies have been evaluated.

Never set **HttpOnly=false** on the session cookie so the frontend can read it. Session cookies authenticate identity and should stay HttpOnly, whereas CSRF tokens can be served via JSON.

## 7. Frontend JavaScript: Same Credentials on Bootstrap and POST

### 7.1. Fetching the Current Session's CSRF Token

~~~javascript
const API = "https://api.example.com";

async function fetchCsrf() {
  const response = await fetch(API + "/api/csrf", {
    method: "GET",
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("CSRF bootstrap failed: " + response.status);
  }

  const body = await response.json();

  if (typeof body.headerName !== "string" ||
      typeof body.token !== "string" ||
      body.token.length === 0) {
    throw new Error("Unexpected CSRF response");
  }

  return {
    headerName: body.headerName,
    token: body.token
  };
}
~~~

The token GET binds to **the browser cookie/session used to call the API**. If GET uses include while POST omits include, the server may see a different session. If GET omits include and spins up a separate anonymous session from an existing authenticated one, tokens will also mismatch.

### 7.2. Sending Write Requests with the CSRF Header

~~~javascript
async function updateProfile(profile) {
  const csrf = await fetchCsrf();

  const response = await fetch(API + "/api/profile", {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(profile)
  });

  if (response.status === 401) {
    throw new Error("Login required or session expired");
  }
  if (response.status === 403) {
    throw new Error("Forbidden: check CSRF and authorization");
  }
  if (!response.ok) {
    throw new Error("Update failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

Fetching a token every call demonstrates the contract clearly, though it adds overhead. Real SPAs can cache the token in memory and **clear the cache on login/logout or session change**. Never persist CSRF tokens in localStorage solely for convenience.

### 7.3. Preventing Race Conditions After Login/Logout

When an SPA mounts multiple components, a pre-login token GET might finish **after** a newer token GET. To prevent saving a stale session's token, track state generations:

~~~javascript
const csrfState = {
  generation: 0,
  current: null,
  loading: null
};

function invalidateCsrfAfterAuthChange() {
  csrfState.generation += 1;
  csrfState.current = null;
  csrfState.loading = null;
}

async function ensureCsrf() {
  if (csrfState.current) return csrfState.current;
  if (csrfState.loading) return csrfState.loading;

  const expected = csrfState.generation;
  const task = (async () => {
    const token = await fetchCsrf();

    if (expected !== csrfState.generation) {
      throw new Error("Obsolete CSRF response");
    }
    csrfState.current = token;
    return token;
  })();

  csrfState.loading = task;
  try {
    return await task;
  } finally {
    if (csrfState.loading === task) csrfState.loading = null;
  }
}

async function refreshAfterAuthChange() {
  invalidateCsrfAfterAuthChange();
  return ensureCsrf();
}
~~~

After **backend-confirmed login success**, call `refreshAfterAuthChange()` with the new cookie. After **confirmed logout**, refresh as well if the SPA still needs to call public POSTs or login next.

**Never clear the old token before sending POST logout** if logout is CSRF-protected. And never assume login succeeded merely because Fetch returns a final HTTP 200 after redirecting to the login page; verify explicit auth success/failure contracts.

### 7.4. Headers Must Only Be Sent to Trusted APIs

Never attach CSRF tokens to arbitrary user-entered URLs, analytics domains, or CDNs. Even though a CSRF token is not a login credential, it remains a secret protecting action flows. Your HTTP service should attach the header only to permitted API URLs and methods; never place tokens in query strings, analytics, or logs.

## 8. Configuring Spring Security Reactive/WebFlux

WebFlux uses **ServerHttpSecurity**, **SecurityWebFilterChain**, and **CorsConfigurationSource** from **org.springframework.web.cors.reactive**. These are different classes from Servlet despite similar names.

### 8.1. Reactive CorsConfigurationSource

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsConfiguration {

    @Bean
    UrlBasedCorsConfigurationSource reactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of(
            "https://app.example.com"
        ));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(900L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**The reactive package in the import is critical.** Never pass Spring MVC Servlet's UrlBasedCorsConfigurationSource into ServerHttpSecurity's CorsSpec.

### 8.2. SecurityWebFilterChain with Properly Ordered CORS

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Bean
SecurityWebFilterChain reactiveApiSecurity(
        ServerHttpSecurity http,
        CorsConfigurationSource reactiveCorsSource) {

    return http
        .cors(cors -> cors.configurationSource(reactiveCorsSource))
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().permitAll()
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

Configuring **cors(...).configurationSource(...)** integrates CORS in the proper order inside Spring Security WebFlux. An alternative is registering **CorsWebFilter** with a matching source, avoiding duplicate CORS filters when already using the built-in DSL.

**formLogin** merely illustrates WebSession-based authentication. If a cross-origin frontend uses JSON login, build the Reactive login flow, CORS for those paths, and proper CSRF tokens; this example does not auto-create a JSON login endpoint.

### 8.3. JSON CSRF GET with Mono

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter is not configured"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken()
            )));
    }
}
~~~

**Never call block() in a Reactive controller.** The Mono must be subscribed within the response pipeline to materialize the token. In WebFlux, tokens may live in **WebSessionServerCsrfTokenRepository** or CookieServerCsrfTokenRepository per config, and the default XOR request handler may cause the presented token to differ from the raw repository token.

The SPA must send **the exact JSON value issued by the endpoint** in the header expected by your chosen handler. Never swap in a raw cookie instead of masked JSON unless the handler is configured for raw tokens.

## 9. Cookie SameSite, Secure, Domain/Path, and Third-Party Policies

CORS cannot override browser cookie policies. APIs accepting session cookies must verify each attribute:

| Attribute | Effect | When Misconfigured |
| --- | --- | --- |
| **Secure** | Sends cookies only over eligible secure channels | Plain-HTTP dev omits cookies or production lacks transport security |
| **HttpOnly** | Prevents JS from directly reading cookie values | JS not seeing JSESSIONID is desired |
| **SameSite** | Limits when cookies are sent by site context | Cross-site API receives no cookies |
| **Domain** | Host-only cookie vs. multi-subdomain scope | SPA cannot see API XSRF; overly wide scope invites injection |
| **Path** | URL path scope for sending/reading cookies | Session works on /api yet missing on /auth |
| **Max-Age/Expires** | Cookie lifetime | Session expires, old CSRF tokens become invalid |

### 9.1. Cross-Origin Yet Same-Site

For **https://app.example.com** and **https://api.example.com**:

- **credentials: include remains mandatory** for cookie-based cross-origin fetches.
- **SameSite=Lax** cookies can usually still be sent in same-site requests if other attributes match.
- api.example.com's host-only cookies can still be sent to the API, even though app.example.com cannot read them via document.cookie.
- A CORS allowlist is still needed so frontend JavaScript can read responses.
- CSRF tokens are still needed for cookie-authenticated mutations; same-site does not guarantee all subdomains are trustworthy.

### 9.2. Cross-Origin and Cross-Site

For frontend **https://app.example.com** and API **https://api.partner.test**, a cross-site fetch will be restricted by SameSite=Lax or Strict in many cases.

When intentionally using cross-site cookies, **SameSite=None; Secure** may be required. Yet some browsers or user settings can **block third-party cookies even when these attributes are valid**. You cannot solve that restriction by modifying Access-Control-Allow-Origin or disabling CsrfFilter.

Whenever possible, consider a **Backend for Frontend (BFF)** or reverse proxy so the browser-facing API shares the same origin/site as the frontend. This drastically reduces cookie, CORS, login redirect, and CSRF bootstrap complexity.

### 9.3. Common Pitfalls

**Schemeful same-site:** HTTP and HTTPS can be treated as different sites even with identical hostnames. Prefer consistent HTTPS.

**Localhost development:** Secure cookies on localhost may have browser-specific exceptions. Test on local HTTPS with production-like hostnames rather than dropping Secure in production.

**Origin: null:** Can originate from sandboxed iframes or file URLs. Never allow Origin null to read cookie-authenticated APIs by default; establish an explicit threat model if truly needed.

**Duplicate cookie names:** Host-only and Domain cookies sharing a name create ambiguity. Never open a Domain cookie just so JS can read XSRF on another subdomain, especially when untrusted subdomains exist.

## 10. CSRF Tokens After Login/Logout When the SPA Is Cross-Origin

### 10.1. Safe Authentication Cycle

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as SPA app.example.com
    participant B as Browser cookie jar
    participant SEC as Spring Security API
    SPA->>SEC: GET /api/csrf with credentials include
    SEC-->>B: JSON token A and session cookie if needed
    SPA->>SEC: POST login with A, anonymous session cookie
    SEC->>SEC: Login succeeds; may rotate session and clear A
    SEC-->>B: Login response and new session cookie
    SPA->>SEC: GET /api/csrf with credentials include
    SEC-->>SPA: Token B of authenticated session
    SPA->>SEC: POST /api/orders with B and cookie
    SEC-->>SPA: Result if CSRF, auth, and permissions are valid
    SPA->>SEC: POST logout with B and active cookie
    SEC->>SEC: Logout; token B may be cleared
    SEC-->>SPA: Logout response
    SPA->>SEC: GET /api/csrf in anonymous state
    SEC-->>SPA: Token C if needed
~~~

Labels A/B/C denote context, not a guarantee that every token string differs. In Spring Security Servlet, **CsrfAuthenticationStrategy** and **CsrfLogoutHandler** may clear old tokens. Deferred loading means new tokens may only appear once the token GET endpoint is hit.

### 10.2. JSON Login Differs from Default formLogin

With default formLogin, browsers may receive redirects on login success or failure. Fetch following redirects can receive HTTP 200 from the final login page. Thus:

- **Never rely solely on response.ok** to conclude login succeeded.
- If the SPA needs JSON login, define explicit success/failure contracts and protect POST login itself with CSRF when using cookies.
- Allow CORS on **real login/logout/refresh paths**, not just /api/** if those endpoints sit outside it.
- Only after backend login confirmation and browser cookie processing should the SPA GET a CSRF token for the new session.
- **POST logout needs the active token** before clearing client state; only after logout succeeds should you bootstrap an anonymous token if needed.
- Never auto-retry side-effecting POST/PATCH calls merely on 403; the error may be missing permissions.

### 10.3. Session Fixation Protection, Races, and Multiple Tabs

Spring Security may rotate the session ID at login to mitigate session fixation. If the pre-login token GET belonged to the anonymous session, post-login POSTs must use a token valid for the new session.

A stale token GET response may arrive late and overwrite the new token in SPA memory. Use **generation/epoch** from section 7 to discard responses from prior auth states.

Cookies can be shared across tabs while JavaScript variables do not synchronize automatically. You can broadcast an **auth changed** signal via BroadcastChannel and re-fetch tokens on tab focus. Never transmit raw secret tokens over a notification-only channel. The backend always verifies session, CSRF, and authorization on every request.

After logout, the server may issue a new CSRF token tied to an anonymous session; the presence of a new JSESSIONID **does not mean the user is still logged in**.

## 11. Testing Servlet with MockMvc

### 11.1. Preflight Requires No Login Cookie

Assuming Spring Boot 3, the SecurityFilterChain and CORS source from section 6, and MockMvc wired with Spring Security filters:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiCorsPreflightTests {

    @Autowired MockMvc mvc;

    @Test
    void trustedOriginPreflightWorksWithoutSessionCookie()
            throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials",
                "true"));
    }

    @Test
    void untrustedOriginIsRejected() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://evil.example.test")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isForbidden());
    }
}
~~~

**Omitting JSESSIONID on OPTIONS** is intentional in this test. The illustrative CORS configuration normally returns 200 when allowed and 403 when disallowed. With custom filters/entry points, assert the exact response headers browsers require rather than status alone.

### 11.2. Token GET and POST in the Same Session

The next example assumes GET /api/csrf from section 6, a real **POST /api/orders** API returning 2xx when logged in and authorized, and HttpSessionCsrfTokenRepository.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class CrossOriginCsrfTests {

    @Autowired MockMvc mvc;

    @Test
    void csrfHeaderWorksForCurrentSession() throws Exception {
        MvcResult boot = mvc.perform(get("/api/csrf")
                .header("Origin", "https://app.example.com"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://app.example.com"))
            .andReturn();

        String json = boot.getResponse().getContentAsString();
        String headerName = JsonPath.read(json, "$.headerName");
        String token = JsonPath.read(json, "$.token");
        MockHttpSession session =
            (MockHttpSession) boot.getRequest().getSession(false);

        if (session == null) {
            throw new AssertionError("Session-backed CSRF expected");
        }

        mvc.perform(post("/api/orders")
                .session(session)
                .with(user("alice"))
                .header("Origin", "https://app.example.com")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/orders")
                .session(session)
                .with(user("alice"))
                .header("Origin", "https://app.example.com")
                .header(headerName, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Limitations:** MockMvc does not fully emulate SameSite, Fetch credentials, or third-party cookie policies. The **user("alice")** helper mocks a principal rather than testing real login. The POST controller and permissions must exist. Add assertions that **data remains unchanged** on CSRF 403; status alone does not catch side effects.

Each test path serves a purpose: OPTIONS proves CORS runs before auth; GET/POST sharing a session proves JSON tokens and request handlers match. Browser end-to-end tests remain necessary to verify real cookies and redirects.

## 12. Testing Reactive/WebFlux with WebTestClient

### 12.1. CORS Preflight on Reactive

With WebTestClient wired to section 8's SecurityWebFilterChain, test OPTIONS before real requests:

~~~java
import org.springframework.http.HttpHeaders;

// Test body snippet; webTestClient must be configured from the app.
webTestClient.options().uri("/api/orders")
    .header(HttpHeaders.ORIGIN, "https://app.example.com")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
        "content-type,x-csrf-token")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.com")
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS,
        "true");
~~~

If OPTIONS returns 401 or a redirect, check the Reactive package of CorsConfigurationSource, the **/api/** matcher, and **cors(...).configurationSource(...)** before touching CSRF. Preflight needs no session cookie.

### 12.2. CsrfWebFilter Must Still Block Tokenless Requests

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; requires java.util.Map and real endpoints.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

**mockUser()** and **csrf()** only test security filters in test mode. They **do not prove the browser sent cross-origin cookies** or that the JSON token endpoint and request handler align.

Add integration tests using a client retaining the **WebSession cookie**: GET /api/csrf → POST without token → POST with JSON token → real login/logout → fresh token GET. Verify data side effects as well, not just HTTP statuses.

## 13. Browser Testing and Acceptance Matrix

| Scenario | Signals to Inspect | Expectation |
| --- | --- | --- |
| OPTIONS from app.example.com without Cookie | Network preflight | CORS handles it without requiring login |
| OPTIONS from origin outside allowlist | CORS response | Browser refuses to proceed with preflighted request |
| Token GET omits credentials include | Network Cookie header | Browser does not send cross-origin API cookies |
| Token GET has include and valid cookie | Network/Storage | API uses the active session |
| POST carries cookie only, missing CSRF header | Status and data | Rejected by CSRF, zero side effects |
| POST with valid JSON token yet missing role | Authorization | Still rejected |
| POST cookie/session differs from token GET | Cookie jar | 403 or authentication failure |
| Response Allow-Origin wildcard with credentials | Console | Browser rejects response |
| Response omits Allow-Credentials | Console | JS cannot read credentialed response |
| SPA reading another subdomain API's host-only XSRF cookie | document.cookie | API cookie is invisible |
| SameSite=Lax with cross-site fetch | Cookie header | Cookie may be omitted even when CORS is valid |
| SameSite=None; Secure yet third-party cookies blocked | Browser blocked reason | CORS cannot fix this |
| Login rotates session and invalidates old CSRF token | Network requests | SPA fetches new token before write operations |
| Login redirects to HTML | Redirect chain | Do not infer auth success from final HTTP 200 |
| CORS error on response yet database mutated | Database / audit | Must fix CSRF, not just CORS |
| One tab logs out while another holds stale token | Cookies and JS cache | Other tab refreshes auth state |
| Origin null or spoofed origin | Allowlist | Never expose session data arbitrarily |
| XSS on SPA origin | Security review | CORS/CSRF do not replace XSS prevention |
| Raw CSRF header while handler expects XOR | Backend error | Choose request handler matching contract |

### 13.1. Evaluating Errors in the Browser Instead of Only Using curl

A CLI HTTP client does not enforce CORS or SameSite like a browser. Curl returning 200 does not prove JavaScript can read the response, cookies were saved, or preflight succeeded. When testing for real:

1. Check **Network → OPTIONS** first, especially Origin, Access-Control-Request-Method, and Access-Control-Request-Headers.
2. Check that the preflight response carries exact Allow-Origin, required Allow-Methods/Headers, and Allow-Credentials when using cookies.
3. Check **Network → GET /api/csrf** uses credentials include, sends/stores the session cookie, returns JSON body, and sets Cache-Control no-store.
4. Check **Network → POST** includes the API Cookie and the frontend-attached CSRF header.
5. Check status, security exception, and **business state after the request**.
6. When cookies are not sent, inspect DevTools' blocked reason (SameSite, Secure, Path, Domain, or third-party policy).
7. Never print CSRF tokens, session IDs, or JWTs into logs while investigating; use correlation IDs and exception types.

## 14. CORS and CSRF Troubleshooting Flowchart

~~~mermaid
flowchart TD
    A["SPA calls API and fails"] --> B{"OPTIONS preflight present?"}
    B -->|Yes| C{"Did OPTIONS return right allow headers?"}
    C -->|No| D["Check CORS allowlist, paths, and filter order"]
    C -->|Yes| E["Inspect actual request"]
    B -->|No| E
    E --> F{"Did browser send API session cookie?"}
    F -->|No| G["credentials include, SameSite, Secure, Domain, Path, policy"]
    F -->|Yes| H{"Does request have valid-format CSRF header?"}
    H -->|No| I["JSON token GET, raw/XOR handler, stale token"]
    H -->|Yes| J{"Valid auth and permissions?"}
    J -->|No| K["Check login, session, roles, and security chain"]
    J -->|Yes| L{"Does response have right CORS headers?"}
    L -->|No| M["Fix CORS response / gateway / error path"]
    L -->|Yes| N["Check validation and business logic"]
~~~

### “Preflight request does not pass access control check”, HTTP 401

OPTIONS preflight has no JSESSIONID, yet authentication or a gateway inspects it before the CORS processor runs. Check CorsFilter/CorsWebFilter and CORS integration in the right Spring Security chain. Never fix this with csrf.disable().

### “Access-Control-Allow-Origin cannot be wildcard with credentials”

The response returns wildcard Origin while the frontend uses credentials include. Switch to an exact origin allowlist, Access-Control-Allow-Credentials true, and Vary: Origin when needed. Never reflect arbitrary Origins.

### “CORS is valid, yet GET /api/me still returns 401”

Check whether Fetch credentials is set to include on that exact request; whether the session cookie was actually sent; and Domain, Path, Secure, SameSite, cookie expiry, and third-party restrictions. CORS does not log users in on its own.

### “GET /api/csrf returns JSON, yet POST fails with 403”

Check whether GET and POST share the same session cookie; whether the backend uses the same repository across chains; whether headerName and the JSON token are used verbatim; whether the request handler expects raw or XOR-masked tokens; and whether login/logout invalidated the old token. Then distinguish CSRF errors from authorization.

### “API sends Set-Cookie XSRF, yet SPA JavaScript cannot read it”

If it is a host-only cookie from api.example.com and the SPA runs at app.example.com, that is document.cookie's hostname boundary. CORS does not grant read access. Use an allowlisted JSON GET or a same-origin BFF.

### “POST shows a CORS error, yet the database changed”

The actual request was likely processed by the server before the browser blocked reading the response. Check **CsrfFilter, authentication, authorization**, and simple/form requests that skip preflight. Never use CORS to replace CSRF validation.

### “Login returns 200, yet the next API call returns 401”

Fetch may have followed a redirect back to the login page. Check actual authentication success/failure, browser-saved session cookies, and CORS across login/redirect paths. Only bootstrap the new session's CSRF token after login succeeds.

### “WebFlux CorsConfigurationSource type mismatch error”

You likely imported the Servlet type instead of **org.springframework.web.cors.reactive.CorsConfigurationSource** or Reactive UrlBasedCorsConfigurationSource. Check imports and never mix Servlet filter chains with WebFlux.

### “SameSite=None is set, yet cookies are still missing”

The browser may be blocking third-party cookies, or the request is not HTTPS/Secure. CORS cannot force browsers to send cookies. Inspect the blocked reason and consider same-site/BFF instead of loosening origin wildcards.

## 15. Practice Exercises

**Exercise A — Inspecting origin and site:** Compare app.example.com vs. api.example.com, same host different port, and two independent domains. Document when CORS is required and when SameSite may block cookies.

**Exercise B — Reproduce preflight 401:** Misorder CORS handling, send cookieless OPTIONS from a test SPA. Restore CorsFilter/CorsWebFilter in Spring Security and prove preflight needs no session.

**Exercise C — CORS allowlist:** Create a trusted origin and a disallowed origin. With credentialed fetch, confirm Allow-Origin is an exact origin (not wildcard) and the disallowed origin cannot read responses.

**Exercise D — JSON tokens:** Use HttpSessionCsrfTokenRepository, JSON-returning GET /api/csrf, and a mutating POST. Test GET/POST with shared cookies, POST omitting credentials, missing header, wrong token, and valid token.

**Exercise E — Host-only cookies:** Have the API issue a host-only XSRF cookie while the frontend sits on another subdomain. Confirm document.cookie cannot read the API cookie; switch to JSON bootstrap over a CORS allowlist.

**Exercise F — SameSite:** Test same-site vs. cross-site SPA/API, comparing Lax/Strict/None; inspect browser blocked reasons and assess third-party cookie restrictions.

**Exercise G — Auth lifecycle:** Log in so session/cookies rotate, then fetch a new token. Log out using the pre-logout token, then verify anonymous tokens grant no access to protected APIs.

**Exercise H — Reactive:** Use ServerHttpSecurity.cors with Reactive CorsConfigurationSource, fetch tokens via Mono, and test preflight plus POST with WebTestClient.

**Exercise I — Simple form request:** In an authorized test environment, try a cross-site form POST without a CSRF token; verify data stays unchanged even if the browser attaches cookies. Compare against console CORS errors to understand the difference.

## 16. Principles to Remember

1. **Cross-origin does not mean cross-site.** CORS operates on origins, SameSite operates on site context, and cookie scope follows Domain/Path.
2. **credentials: include is required for cookie-authenticated cross-origin Fetches**, yet never bypasses cookie policies or lets document.cookie read another host's cookies.
3. **OPTIONS preflight carries no session cookie** and must be processed before authentication via stack-appropriate CORS integration.
4. **Credentialed CORS requires exact origins and Allow-Credentials**, never wildcards or uncontrolled Origin reflection.
5. **CORS does not replace CSRF.** Simple/form requests can trigger side effects even when JS cannot read the response.
6. **GET /api/csrf JSON** is a clear token-delivery pattern for cross-hostname SPAs; JSON tokens must match the raw/XOR request handler.
7. **Session cookies should be HttpOnly, Secure, and appropriately SameSite**; JavaScript does not need to read JSESSIONID for the browser to send it.
8. **Servlet uses Servlet CorsConfigurationSource + HttpSecurity**, while WebFlux uses Reactive CorsConfigurationSource + ServerHttpSecurity.
9. **Login/logout, session timeout, and multiple tabs** require resyncing CSRF tokens with the active session cookie.
10. **Test in real browsers and verify data side effects** alongside MockMvc/WebTestClient to avoid false conclusions from statuses or console messages.

**Conclusion:** When SPA and API are cross-origin, keep four independent questions separate: **does the browser send the right credentials, does CORS let the frontend read responses, is the CSRF token valid for the session and handler, and is the user authorized**. Configuring all four layers accurately yields far more consistent HTTP protection than loosening CORS just to silence browser errors.

## Official References

- [Spring Security 6.5 — CORS in Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — CORS in WebFlux](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Security 6.5 — CSRF in Servlet and SPAs](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — CSRF in Reactive/WebFlux](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Framework 6.2 — CORS in WebFlux](https://docs.spring.io/spring-framework/reference/6.2/web/webflux-cors.html)
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Set-Cookie and SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)


