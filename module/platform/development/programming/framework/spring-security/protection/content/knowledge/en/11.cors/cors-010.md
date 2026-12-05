# Preflight Processing Order Before Authentication Requirements

## Learning Objectives and Real-World Scenario

In the **CORS** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, HTTP processing order is a decisive factor. Even a correct origin configuration can fail if the browser-generated `OPTIONS` request is rejected by authentication or an intermediary component **before CORS checks the preflight**.

Example system:

- Frontend at `https://app.example.com`.
- Spring Security REST API at `https://api.example.com`.
- Frontend authenticates via session cookie or uses a bearer token.
- User updates profile via `PUT /api/profile` with `Content-Type: application/json`.

From the frontend:

~~~javascript
const response = await fetch("https://api.example.com/api/profile", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ displayName: "Lan" })
});
~~~

The browser normally sends an **OPTIONS preflight** before this PUT request. The preflight merely asks whether the intended origin, method, and request headers are allowed; it is not a profile-update request and **does not carry the actual request's session cookie or authentication token under standard CORS flow**.

If Security or a gateway forces `OPTIONS` to log in, it may return 401, redirect to a login page, or return 403. The browser then **does not send the actual PUT**. Developers may mistakenly blame a missing CSRF token, broken cookies, or wrong origin config, when the real cause is **filter ordering**.

After this lesson, you will be able to:

1. Identify preflight requests, distinguishing them from actual requests and ordinary `OPTIONS` calls.
2. Explain why CORS must handle preflights **before** authentication, authorization, and CSRF checks on the actual request.
3. Configure `HttpSecurity.cors(...)` for Servlet and `ServerHttpSecurity.cors(...)` for Reactive/WebFlux.
4. Diagnose cases where CORS is blocked at a gateway, proxy, custom filter, or another security chain.
5. Test ordering with `curl`, DevTools, `MockMvc`, and `WebTestClient`, including valid preflights carrying no credentials.
6. Preserve authentication, authorization, CSRF, and session protection without "opening up all OPTIONS."

Addresses under `example.com` and `example.org` are for illustration only.

## 1. When does the browser send a preflight before the actual request?

### 1.1. Preflight is a CORS permission check

Suppose JavaScript wants to send a JSON PUT. The browser may automatically generate:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Three noteworthy fields:

| Header on preflight | Example value | Meaning |
| --- | --- | --- |
| `Origin` | `https://app.example.com` | Origin of the page running JavaScript |
| `Access-Control-Request-Method` | `PUT` | HTTP method of the request **to be sent later**, not the current OPTIONS method |
| `Access-Control-Request-Headers` | `content-type,x-csrf-token` | Non-safelisted **header names** asking for permission |

The browser does not use the preflight to send JSON or the real CSRF token. `Access-Control-Request-Headers` contains **header names**, not the values of those headers.

An accepted preflight may receive:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Only once the browser confirms all applicable conditions does it send the actual PUT:

~~~http
PUT /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: <valid-csrf-token>
Cookie: SESSION=<session-id-if-browser-allows>

{"displayName":"Lan"}
~~~

On the real PUT request, authentication, authorization, and CSRF take over to decide **whether the profile update is allowed**.

### 1.2. Common factors triggering preflight

| Actual request frontend wants to send | Usually needs preflight? | Why? |
| --- | --- | --- |
| Standard `GET`, no custom request headers added | No | Usually satisfies CORS-safelisted conditions |
| `POST` with `Content-Type: application/json` | Yes | `application/json` is not a safelisted Content-Type value |
| `PUT` or `DELETE` | Yes | Method outside the safelisted `GET`, `HEAD`, `POST` set |
| `GET` with `Authorization` | Yes | `Authorization` is not safelisted |
| `POST` with `X-CSRF-TOKEN` | Yes | Custom request header |
| `GET` with `credentials: "include"`, no other triggers | Not because of credentials alone | Credentials mode by itself does not require preflight |

Preflights can be **cached** per browser rules, so `OPTIONS` will not appear on the Network tab for every call. Not seeing `OPTIONS` is insufficient to conclude the system does not use CORS.

### 1.3. Ordinary OPTIONS requests are not always CORS preflights

A request:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
~~~

without `Origin` and `Access-Control-Request-Method` is not necessarily a browser-generated preflight. Never build security logic on the assumption that **every OPTIONS request is a preflight**.

For CORS, the framework detects preflight requests from the combination of method and headers. Distinguish them from `OPTIONS` requests explicitly issued by HTTP tools or other clients.

## 2. Why should preflights not be blocked by authentication?

### 2.1. Separating two security questions

Preflight and actual requests answer **two distinct questions**:

- **CORS/preflight:** Does the browser allow JavaScript at this origin to send the actual request with the intended method/headers and read the response if CORS passes?
- **Authentication/authorization:** Who is the client/user on the actual request, and may they act on this resource?
- **CSRF:** For request types and login models susceptible to CSRF, does the state-changing operation carry valid proof/token?

A preflight lacks enough information to prove the user is logged in via the actual request's cookie or bearer token. Requiring it to pass `authenticated()` does not make the system safer; it simply prevents the browser from **asking for CORS permissions**.

The browser issues preflights per its own protocol; the application cannot alter JavaScript Fetch code to force the browser to attach an arbitrary session cookie or bearer token to `OPTIONS` the way it does on the actual request.

### 2.2. Wrong vs. right flow diagrams

~~~mermaid
flowchart TD
    subgraph Wrong["Wrong: Authentication comes before CORS handling"]
        A["OPTIONS preflight"] --> B["Security filter demands session/token"]
        B --> C["No credentials from actual request"]
        C --> D["401 / redirect to login / 403"]
        D --> E["Browser does not send actual request"]
    end
    subgraph Right["Right: CORS checks preflight first"]
        F["OPTIONS preflight"] --> G["CORS checks origin, method, request headers"]
        G --> H{"Is preflight valid?"}
        H -- "No" --> I["Reject preflight"]
        H -- "Yes" --> J["Return valid CORS headers"]
        J --> K["Browser sends actual request"]
        K --> L["Authentication + authorization + CSRF"]
        L --> M["API processes or rejects by real permissions"]
    end
~~~

Placing CORS before authentication **does not mean** skipping permission checks on the API. Preflight is handled under CORS and terminates there; the actual request is where authentication credentials and business operations are evaluated.

### 2.3. CORS is also a permission check, not a blanket pass for all OPTIONS

CORS must not return success for every arbitrary preflight. The processor still evaluates:

- Is `Origin` in the set of trusted frontends?
- Is `Access-Control-Request-Method` allowed?
- Are all `Access-Control-Request-Headers` allowed?
- Does the API path have a matching CORS policy?
- For browsers in the relevant credentials mode, are a specific origin and proper response headers returned?

If any required condition fails, the preflight is rejected even without requiring a logged-in user. **CORS before authentication does not mean CORS checks nothing.**

## 3. What happens when the processing order is wrong?

Suppose the application configured allowlist `https://app.example.com`, yet an authentication filter rejects `OPTIONS` before CORS runs.

The browser sends:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

One of these problematic responses comes back:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="API"
~~~

Or:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Or:

~~~http
HTTP/1.1 403 Forbidden
~~~

The browser usually reports a preflight-related error, does not send the actual PUT, and JavaScript sees an error such as `TypeError: Failed to fetch` / "CORS preflight failed" depending on the browser.

**Do not try to fix this by adding `credentials: "include"` hoping cookies will appear in OPTIONS.** That mode lets the actual request use credentials per browser rules; preflights are still dispatched by their own mechanism.

### 3.1. Distinguishing CORS 403 from CSRF 403

| Clue | CORS/preflight error | CSRF/authorization error |
| --- | --- | --- |
| Failing request | `OPTIONS` | Usually actual `POST`, `PUT`, `PATCH`, `DELETE` |
| Was the actual request sent? | No if preflight was rejected | Yes, once preflight passed or none was needed |
| Components to check | CORS policy, Security ordering, gateway, filters | CSRF token, session, user permissions |
| Typical situation | OPTIONS 401/403, missing `Allow-Origin`/`Allow-Methods` | Actual PUT 403 despite OPTIONS 200 |
| How to fix | Place CORS at the right point in pipeline; check policy | Verify token/session and security rules; never loosen CORS blindly |

Spring's `DefaultCorsProcessor` commonly responds `403 Invalid CORS request` for invalid preflights. Therefore, **status 403 alone is not enough to identify the failing layer**: check method, headers, and response source.

### 3.2. A 401 or 403 on the actual request is not itself a CORS error

A **correct** flow can still look like:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
~~~

The browser then sends the actual PUT, but the CSRF token is invalid:

~~~http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"error":"access_denied"}
~~~

Here the browser **can read the 403 response** if CORS is valid, and the frontend displays the error. CORS does not need to force the PUT to succeed at the business layer. Conversely, if error responses lack CORS headers, the browser can hide the status from JavaScript, misleading developers during diagnosis.

## 4. Processing order in Spring Security Servlet

### 4.1. Role of HttpSecurity.cors

With Spring MVC / Servlet, Spring Security executes inside a filter chain. Configuring `HttpSecurity.cors(...)` integrates CORS handling so preflights run before authentication filters that could reject them for lacking cookies/tokens.

An explicit configuration:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        CorsConfigurationSource corsConfigurationSource
    ) throws Exception {
        return http
            .cors(cors -> cors.configurationSource(corsConfigurationSource))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }
}
~~~

How to read this:

1. `CorsConfigurationSource` selects the matching CORS policy when requests hit `/api/**`.
2. `http.cors(...)` lets Spring Security handle CORS at the right position before authentication.
3. For a valid preflight, CORS responds directly; `anyRequest().authenticated()` does not force the browser to log in at the OPTIONS step.
4. For the actual request, `anyRequest().authenticated()` still applies. When the real app uses session cookies, configure appropriate CSRF protection.
5. This example does not provide a complete login mechanism or resource server; real projects must configure authentication/authorization accordingly.

**Do not confuse `allowedMethods` with endpoint permissions.** Allowing `PUT` via preflight does not grant users permission to update profiles.

### 4.2. When CORS is already configured in Spring MVC

When Spring MVC is present and CORS is configured via `WebMvcConfigurer#addCorsMappings` or `@CrossOrigin`, Spring Security can leverage the MVC configuration if integration conditions apply and no separate `CorsConfigurationSource` is supplied.

Example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class MvcCorsConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT")
            .allowedHeaders(
                "Authorization", "Content-Type", "X-CSRF-TOKEN"
            )
            .allowCredentials(true);
    }
}
~~~

Then Security CORS integration can be enabled:

~~~java
import org.springframework.security.config.Customizer;

// Inside SecurityFilterChain:
http.cors(Customizer.withDefaults());
~~~

**Merely declaring `@CrossOrigin` or `WebMvcConfigurer` while letting an independent authentication filter block OPTIONS before MVC is insufficient.** Enable CORS integration in Security or use a properly ordered CORS filter.

If the project already has a dedicated `CorsConfigurationSource` or multiple security chains, explicit `configurationSource(...)` wiring is usually easier to verify. Never let MVC, Security, and proxies define three conflicting CORS policies.

### 4.3. Standalone CorsFilter is an alternative

Spring provides `org.springframework.web.filter.CorsFilter` to handle CORS at the Servlet layer. An application can register this filter early enough outside the security chain if genuinely needed.

However, once `http.cors(...)` is used with the proper policy, **an extra standalone servlet-container `CorsFilter` is usually unnecessary**. Registering a duplicate with a different policy can cause duplicate or inconsistent CORS headers in responses.

Distinguish ordering across:

- Servlet container filters registered by the application or libraries.
- Spring Security's `FilterChainProxy` and the filters inside it.
- `DispatcherServlet` and Spring MVC handler mappings.

`http.cors(...)` handles ordering **inside the Security filter chain**, yet does not automatically override a custom filter placed **ahead of Spring Security itself** or an external gateway blocking OPTIONS.

## 5. Processing order in Spring Security Reactive / WebFlux

WebFlux does not use Servlet `CorsFilter` or `HttpServletRequest`. Instead, the system uses `WebFilter`, `ServerWebExchange`, and `SecurityWebFilterChain`.

### 5.1. Integrating via ServerHttpSecurity.cors

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
~~~

The key detail is importing `UrlBasedCorsConfigurationSource` from `org.springframework.web.cors.reactive`. The CORS handler runs in the Reactive security pipeline before authentication steps that affect preflights. Actual requests continue through authentication, authorization, and CSRF per design.

### 5.2. Standalone CorsWebFilter works too, if ordered correctly

You can choose `org.springframework.web.cors.reactive.CorsWebFilter` with a reactive CORS source. If the filter operates outside Spring Security, verify its order relative to security WebFilters; a CORS filter running **after** a filter that already rejected `OPTIONS` will not solve the problem.

High-priority filter registration idea:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class EarlyReactiveCorsConfiguration {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    CorsWebFilter corsWebFilter(
        UrlBasedCorsConfigurationSource corsSource
    ) {
        return new CorsWebFilter(corsSource);
    }
}
~~~

This snippet assumes a reactive `UrlBasedCorsConfigurationSource` bean is already defined, and serves as an **alternative** to configuring CORS directly in `ServerHttpSecurity`. Never add both side by side out of habit. `@Order` states ordering intent, yet you must verify actual WebFilter ordering and auto-configuration in the application.

Across both Servlet and Reactive, the right principle remains: **preflights are checked by CORS before authentication; actual requests remain fully protected**.

## 6. Why does permitAll on OPTIONS not replace CORS?

A common fix attempt is adding a rule:

~~~java
// Idea of opening only authorization for OPTIONS:
.requestMatchers(org.springframework.http.HttpMethod.OPTIONS, "/**")
.permitAll()
~~~

In WebFlux, you may see the equivalent:

~~~java
// Reactive idea:
.pathMatchers(org.springframework.http.HttpMethod.OPTIONS, "/**")
.permitAll()
~~~

These rules only affect **authorization** at that point; they do **not**:

- Identify preflights based on `Origin` and `Access-Control-Request-Method`.
- Validate origin, method, and request headers against a policy.
- Add `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.
- Fix a custom authentication filter that blocked the request prior to authorization.
- Stop an external proxy from returning 401 for `OPTIONS`.

If a preflight receives HTTP 200 **without valid CORS headers**, the browser still rejects the actual request. Therefore, the real fix is integrating CORS early enough.

At the same time, **never disable CSRF globally** to fix an OPTIONS error. CSRF protection has a separate role for state-changing actual requests; an ordinary OPTIONS preflight is a policy check, not an operation needing a CSRF token.

## 7. Credentials, cookies, and CSRF: do not confuse with preflight ordering

### 7.1. Preflights do not use the actual request's session cookie

With frontend `https://app.example.com` calling API `https://api.example.com`:

~~~javascript
const res = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

`credentials: "include"` allows the browser to consider sending session cookies on **cross-origin actual requests**, if cookie rules permit. It does not by itself make a request require a preflight and does not force the browser to attach cookies to OPTIONS preflights.

For cross-origin requests using credentials mode `include`, a valid CORS response for JavaScript to read generally requires:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

Never use:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Because the `*` wildcard does not allow browsers to expose responses in credentials mode `include`. Cookies may still be withheld due to `SameSite`, `Secure`, Domain/Path, or browser policies; CORS cannot force a browser to send a restricted cookie.

### 7.2. Authenticated actual requests and preflights need different expectations

| Check | OPTIONS Preflight | Actual PUT / POST |
| --- | --- | --- |
| `Origin`, method, and request headers | CORS must check | Actual response still needs CORS for JS to read |
| Session cookie / bearer token | Normally **does not carry actual request's credentials** | May carry them when browser/client permits |
| Authentication | Must not be a prerequisite to answer a valid preflight | Must be enforced per API policy |
| Authorization | Does not decide user action rights at preflight | Mandatory check per endpoint/user |
| CSRF token | Must not demand the actual request's CSRF token | Required when request type and auth model demand it |
| Business body | No business body | May carry actual JSON/form body |
| Successful outcome | Browser may send actual request | API processes data or rejects by permissions |

An actual PUT can return 403 due to a wrong CSRF token even when the preflight was answered properly. That is **not** evidence that CORS is misconfigured.

### 7.3. CORS is not a CSRF defense

A cross-site form using a method and content type that require no preflight can still reach the server. If the browser sends a session cookie and the API lacks CSRF protection, state changes can occur even when the browser stops JavaScript on an unfamiliar site from reading the response.

Therefore, with Spring Security using session cookies, keep CSRF protection enabled and implement appropriate token issuance/submission. Ordering CORS properly does not reduce or remove CSRF protection responsibilities.

## 8. Layers standing in front of CORS can block requests

Spring Security is not the absolute first layer in every architecture. An OPTIONS request may pass through:

~~~mermaid
flowchart LR
    B["Browser"] --> G["CDN / reverse proxy / API gateway"]
    G --> F["Custom Servlet filters or WebFlux WebFilters"]
    F --> S["Spring Security CORS + authentication chain"]
    S --> H["MVC/WebFlux handler"]
~~~

This is a typical architecture diagram, not a rigid order for all applications. CORS in Spring Security can only process a request **that actually reaches the security chain**; if a gateway blocks it earlier, changing `HttpSecurity.cors(...)` will not fix the gateway.

### 8.1. API gateway or proxy answering OPTIONS before the application

Some gateways may:

- Reject all `OPTIONS` with 401, 403, or 405.
- Allow only `GET`/`POST` on a route and accidentally fail to forward preflights.
- Handle CORS themselves using a different allowlist from the application.
- Strip `Origin` or `Access-Control-Request-Method`, or change paths during rewrites.
- Append a second `Access-Control-Allow-Origin` on the response.

Make one consistent decision:

- **Gateway owns CORS:** the gateway must accept preflights per policy, return right headers, and ensure actual responses carry matching CORS headers, including error responses; backend still runs auth/CSRF.
- **Spring application owns CORS:** the gateway must forward `OPTIONS` appropriately and avoid injecting conflicting headers; Spring Security handles preflights early.

Do not conclude "Spring CORS is broken" when the request never reached Spring.

### 8.2. Custom authentication filter placed too early

A custom filter might inspect every request:

~~~java
// Anti-pattern example in a custom filter:
// Immediately rejects all requests missing a token, including CORS preflights.
if (authorizationHeader == null) {
    // returns 401 before the CORS component runs
}
~~~

If this filter runs **before CORS**, the browser cannot complete the preflight protocol.

How to fix:

1. Prefer integrating the auth filter into Spring Security at the proper position so CORS runs first.
2. If a filter sits outside the security chain, control registration order and ensure CORS executes before applicable authentication steps.
3. Only if separate handling is necessary, detect **genuine preflights** using framework utilities rather than skipping authentication for all `OPTIONS` or easily spoofed requests.
4. Keep all authentication/authorization checks on **actual requests**, including `OPTIONS` if the application has custom business `OPTIONS` endpoints requiring authentication.

Changing order must be accompanied by both preflight and actual request tests, not just header checks on HTTP 200 responses.

### 8.3. HTTP firewall and malformed request errors

Spring Security's HTTP firewall or a proxy may reject an invalid request before CORS processes it. This can be intentional protection rather than an ordering bug. Never relax the HTTP firewall just to make a malformed preflight "succeed"; inspect the exact method, URL, headers, and real request formatting.

## 9. Multiple SecurityFilterChain beans and multiple CORS sources

In a Servlet application, separate `SecurityFilterChain` beans can exist for `/api/**` and `/admin/**`, each with its own authentication rules. In Reactive, multiple `SecurityWebFilterChain` beans may also exist.

**Preflights are routed to a chain by the actual `OPTIONS` request**, not by the "requested" method inside `Access-Control-Request-Method` if a chain matches by HTTP method. This is an especially easy bug to overlook.

Example of a chain matching only HTTP POST requests:

~~~java
// Example of a matcher with too narrow a scope for CORS:
// This chain does not match OPTIONS preflights for POST.
http.securityMatcher(request ->
    "POST".equals(request.getMethod())
        && request.getServletPath().startsWith("/api/")
);
~~~

If the preflight is `OPTIONS /api/orders` with `Access-Control-Request-Method: POST`, the matcher inspects **HTTP method `OPTIONS`**, so it does not match a POST-only chain. Another chain or fallback layer may catch `OPTIONS` and reject it.

The solution is usually organizing chains by **clear paths** broad enough so both `OPTIONS` and related actual requests pass through a chain with CORS enabled, then enforcing method-specific authorization in subsequent rules. If method-based matching is unavoidable, ensure a safe preflight-handling path precedes those matchers.

Questions to ask:

- Which security chain actually receives the `OPTIONS` preflight?
- Does that chain enable `cors(...)` with the right `CorsConfigurationSource`?
- Does any chain enforce authentication for `OPTIONS` before CORS?
- Has the MVC/WebFlux source registered the request path after proxy rewrites?
- With multiple CORS sources, which source does each chain use? Does it conflict with a gateway?

Never rely on a `CorsConfigurationSource` bean existing to conclude every chain handles CORS properly. Bind CORS sources **explicitly** to their chains when needed.

## 10. Manual testing: proving preflights do not need a login session

### 10.1. Testing preflight with curl

Replace hypothetical hostnames with your real API address when running.

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

**Important:** do not send `Cookie` or `Authorization` in this command. The goal is verifying that a valid preflight **needs no login session**.

Logical expectations:

- HTTP 2xx or successful preflight response from the CORS processor.
- `Access-Control-Allow-Origin` returns the specific trusted origin.
- `Access-Control-Allow-Methods` includes `PUT`.
- `Access-Control-Allow-Headers` allows `Content-Type` and `X-CSRF-TOKEN`.
- `Access-Control-Allow-Credentials: true` if API config needs the browser to send/read in credentials mode `include`.
- Not redirected to `/login` or rejected with 401 for lacking a session.

Test an untrusted origin:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://evil.example.org" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type"
~~~

This preflight must **not be granted CORS permissions**. With the default processor, Spring commonly returns 403 for invalid CORS requests.

Test a disallowed method:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: DELETE"
~~~

If policy only allows GET/POST/PUT, a DELETE preflight fails even when the origin matches.

### 10.2. Testing the actual request separately

After `OPTIONS` succeeds, send an actual request without login credentials:

~~~bash
curl -i -X PUT "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Content-Type: application/json" \
  --data '{"displayName":"Lan"}'
~~~

This actual request **must not automatically update data**. For an endpoint requiring login/CSRF, the server may return 401 or 403 depending on authentication and CSRF configuration. Some applications redirect to login; verify the actual mechanism. The goal is proving: **an allowed preflight does not open business permissions**.

Do not use `curl` as proof JavaScript will read responses in a browser: curl does not enforce browser SOP/CORS. On older PowerShell, `curl` may alias `Invoke-WebRequest`; use `curl.exe` if standard command-line syntax is needed.

### 10.3. Issue-distinction matrix

| Test | Preflight | Actual request | What it proves |
| --- | --- | --- | --- |
| Trusted origin, valid PUT & headers, no cookie | Succeeds | Not sent in this test | CORS does not require a session on OPTIONS |
| Unfamiliar origin, valid PUT | Rejected | Browser does not send | CORS still checks allowlist |
| Valid origin, disallowed method DELETE | Rejected | Browser does not send | CORS checks method |
| Valid origin, unfamiliar header `x-admin-override` | Rejected | Browser does not send | CORS checks request headers |
| OPTIONS succeeds then unauthenticated actual PUT | Succeeds | Rejected by auth/CSRF | CORS permissions differ from resource permissions |
| OPTIONS succeeds then actual PUT missing CSRF | Succeeds | May get 403 | CSRF applies separately to actual requests |
| Simple GET, no preflight | Does not appear | May get 401/403 | Actual response still needs proper CORS headers |
| OPTIONS gets 401 at gateway | Blocked before Spring | Browser does not send | Must be fixed at upstream gateway/filter layer |

## 11. Servlet testing with MockMvc

Suppose a Spring Boot, Spring MVC, and Spring Security application has loaded the Servlet policy from section 4. An integration test can simulate a preflight **without cookies/tokens**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsPreflightOrderingTest {

    @Autowired
    MockMvc mvc;

    @Test
    void allowsPreflightWithoutAuthentication() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void rejectsUntrustedOriginBeforeActualRequest() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://evil.example.org")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void rejectsUnsupportedPreflightMethod() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "DELETE"))
            .andExpect(status().isForbidden());
    }
}
~~~

These tests illustrate verifying Spring's CORS processor once the Security chain is integrated properly. Real projects require appropriate test dependencies, Spring context, and CORS source; this is **not an executed test suite** from a live project.

**Important addition:** write a separate test for an actual `PUT` without a session or missing a CSRF token. It must verify the request is rejected by auth/CSRF, **not** expect HTTP 200 just because preflight passed. When asserting exact statuses, know the application's real authentication entry point and CSRF ordering.

When a reverse proxy or custom Servlet filter sits outside Spring Security, `MockMvc` may **not fully reproduce** the gateway/container layer. Combine with HTTP testing in the deployed environment.

## 12. Reactive testing with WebTestClient

With WebFlux, use `WebTestClient` to test the `SecurityWebFilterChain` pipeline loaded with section 5's configuration:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.http.HttpHeaders.*;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsPreflightOrderingTest {

    @Autowired
    WebTestClient client;

    @Test
    void preflightPassesWithoutSessionCookie() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .header(ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com")
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_CREDENTIALS, "true");
    }

    @Test
    void preflightRejectsUntrustedOrigin() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://evil.example.org")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

Like MockMvc, `WebTestClient` verifies HTTP behavior inside the application, yet does not replace browser DevTools for validating cookie policies, SOP, preflight cache, redirects, or third-party cookie behavior. The test suite above is also an **unexecuted example**.

If using a standalone `CorsWebFilter`, add tests confirming the filter is ordered ahead of security WebFilters and verifying two CORS sources do not produce duplicate response headers.

## 13. Layer-by-layer diagnosis before changing configuration

### 13.1. Workflow in DevTools

1. Open the real frontend at its exact origin; open **Network** and reproduce the failing request.
2. Check whether `OPTIONS` appears. If present, inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` on `OPTIONS`.
3. Inspect the **OPTIONS response**: is there a 401, 302, 403, or missing CORS headers? Identify which layer produced the error from response headers, server logs, or tracing.
4. If OPTIONS is blocked, inspect Security CORS ordering, chain selection, custom filters, and gateways. Do not modify actual-request CSRF without evidence.
5. If OPTIONS passes, locate the actual request. Check auth/authorization/CSRF and CORS headers on the **actual response**, including error responses.
6. If cookies are absent, check Fetch `credentials`, cookie `SameSite`, `Secure`, Domain/Path, and browser policies.
7. If failures happen only behind a gateway, compare direct requests/responses to the app against requests via the gateway. Specifically check path rewrites and `OPTIONS` routing.

### 13.2. Cause and action table

| Symptom | Possible origin | How to resolve |
| --- | --- | --- |
| `OPTIONS` 401, `PUT` never appears | Auth filter checks before CORS | Place CORS in the right position; verify filter ordering |
| `OPTIONS` 302 to `/login` | Authentication entry point handles preflight | Let CORS process OPTIONS before login/redirects |
| `OPTIONS` 403 `Invalid CORS request` | Origin/method/header/path disallowed | Fix policy based on real request; do not drop auth |
| `OPTIONS` 405 from gateway | Gateway route disallows OPTIONS | Configure gateway to forward or handle CORS properly |
| `OPTIONS` 200 yet browser still rejects | Missing `Allow-Origin`/`Allow-Methods`/`Allow-Headers` or credentials | Inspect preflight response headers, not just status |
| OPTIONS valid, actual PUT 401 | Missing or invalid session/token | Inspect auth on actual request |
| OPTIONS valid, actual PUT 403 | Insufficient permissions or CSRF token | Inspect authorization rules and CSRF |
| Actual response 401/403 yet JS reports CORS | Error response lacks appropriate CORS headers | Ensure CORS runs early and consistently |
| `cors()` set on chain A yet OPTIONS hits chain B | Security matcher does not cover OPTIONS | Review chain selection; configure CORS on the right chain |
| CORS works directly yet fails via CDN | Gateway blocks OPTIONS, alters headers, or mis-caches | Compare headers per layer; use one consistent CORS source |
| `Allow-Origin` header appears twice | Multiple filters/gateway both inject it | Consolidate where CORS policy is emitted |
| Cookies not sent despite valid CORS | Fetch mode or cookie rules | Investigate cookies separately; do not blindly change preflight order |
| Sometimes no OPTIONS appears | Preflight cache or safelisted request | Check Fetch conditions and cache; do not assume it is a bug |
| OPTIONS without CORS headers hits auth | That may be an ordinary non-CORS OPTIONS | Distinguish by `Origin` and `Access-Control-Request-Method` |

### 13.3. Do not use no-cors or wildcards as a fix

Two changes that seem to "clear errors" without solving the problem:

~~~javascript
// WRONG if the frontend needs to read JSON:
fetch("https://api.example.com/api/profile", {
  mode: "no-cors"
});
~~~

`no-cors` generally produces a restricted (*opaque*) response, preventing JavaScript from processing data as needed. It fixes neither filter ordering nor auth permissions.

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

This is not a valid configuration for browsers to expose responses of requests using credentials mode `include`. Opening wildcards or reflecting arbitrary `Origin` headers also creates data exposure risks if untrusted origins receive read permissions.

## 14. Pre-deployment ordering checklist

- [ ] Genuine `OPTIONS` preflights are distinguished from ordinary HTTP `OPTIONS`.
- [ ] CORS checks origin, method, and request headers before authentication steps that block preflights.
- [ ] `HttpSecurity.cors(...)` or `ServerHttpSecurity.cors(...)` is configured on the **exact chain** handling the request.
- [ ] If using standalone `CorsFilter`/`CorsWebFilter`, actual ordering ahead of Security is verified without duplicate handling.
- [ ] Gateways/proxies do not block `OPTIONS` or return conflicting CORS policies.
- [ ] Valid preflights **without cookies/tokens** are still processed successfully.
- [ ] Preflights from unfamiliar origins, wrong methods, and wrong request headers remain rejected.
- [ ] Unauthenticated or unauthorized actual requests are still rejected even when preflight succeeds.
- [ ] CSRF protection on actual requests using session cookies remains active.
- [ ] Successful actual responses and 401/403 responses carry proper CORS headers when the frontend needs to read statuses.
- [ ] Trusted origin scope is not widened unintentionally, especially with `allowCredentials(true)`.
- [ ] Tested in a real browser across the full deployment path, not only in handler unit tests.

## 15. Applied questions with answers

**Scenario A.** Browser sends `OPTIONS /api/profile` with `Origin` and `Access-Control-Request-Method: PUT`, yet a JWT filter returns 401 for missing bearer token. Should the browser be told to send JWT in OPTIONS, or should ordering be changed?

**Answer:** Change the integration/ordering so CORS handles preflights before authentication. Browsers dispatch preflights under their own protocol and normally omit the actual request's token. JWT verification remains mandatory on the actual `PUT` if the endpoint requires it.

**Scenario B.** The team configures `permitAll` for all HTTP `OPTIONS`, receives HTTP 200, yet Console still reports a preflight CORS error. Why?

**Answer:** `permitAll` affects only authorization; the response still requires valid `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers` matching the request. Configure CORS, not just authorization rules.

**Scenario C.** Valid preflight returns 200; actual `PUT` returns 403 for missing CSRF token. Should CSRF be disabled so "CORS works"?

**Answer:** No. CORS already worked properly. The actual request requires a valid CSRF token per design if the app relies on session cookies and is susceptible to CSRF.

**Scenario D.** Only the `SecurityFilterChain` for `POST` enables CORS; `POST`'s `OPTIONS` preflight is rejected by another chain. Why?

**Answer:** Security matchers normally evaluate the **actual HTTP method of the incoming request**, which is `OPTIONS`, rather than reading `Access-Control-Request-Method: POST` to match the POST chain. Ensure preflights are handled by CORS in a chain or filter early enough.

**Scenario E.** Spring Security has CORS enabled, yet the API gateway returns 401 for every `OPTIONS` before forwarding. Is changing `http.cors(...)` enough?

**Answer:** No. Requests never reach Spring. The gateway must handle CORS validly or forward preflights to the application under a consistent policy.

**Scenario F.** An `OPTIONS` without cookies is accepted. Does that mean an actual `PUT` lacking cookies can also update the profile?

**Answer:** No. Preflight only confirms CORS permissions. Actual `PUT` still requires authentication, authorization, and CSRF per design; the API must reject unauthorized calls.

**Scenario G.** A simple `GET` shows no `OPTIONS` yet JavaScript still reports a CORS error. Does that mean preflight ordering is wrong?

**Answer:** Not necessarily. `GET` may not require a preflight. Inspect whether the **actual response** carries a valid `Access-Control-Allow-Origin` and, if using credentials mode `include`, `Access-Control-Allow-Credentials: true`.

**Scenario H.** A preflight receives 403. How can you tell whether it is CORS or CSRF?

**Answer:** Check the actual HTTP method of the failing request along with body/headers/logs. `OPTIONS` preflights should not require the actual request's CSRF token; a 403 with `Invalid CORS request` typically indicates a failed CORS policy, whereas a 403 on the actual `PUT` can stem from CSRF or authorization. Never guess solely from status code 403.

---

**Remember:** Browsers send **preflights to query CORS policy**, not to prove a login session. CORS must process **preflights before authentication/authorization can block `OPTIONS`**, while still rejecting disallowed origins, methods, or headers. Afterward, the **actual request** continues through authentication, authorization, CSRF, and session protection. Configure `http.cors(...)` for Servlet or `ServerHttpSecurity.cors(...)` for Reactive, while checking gateways, filter ordering, and which security chain actually receives the request.
