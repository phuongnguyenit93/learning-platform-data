# CorsWebFilter and WebFlux Configuration

## 1. The CORS problem in Reactive applications

Suppose a frontend running at `https://app.example.com` uses Fetch to call a WebFlux API at `https://api.example.com`. The API provides endpoints to list products, inspect the logged-in account, and update the profile. Spring Security WebFlux must protect data with authentication, authorization, and CSRF where appropriate; meanwhile, the browser must be permitted to expose CORS responses to JavaScript on the trusted frontend.

Example frontend call:

~~~javascript
const response = await fetch("https://api.example.com/api/profile", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": "<csrf-token>"
  },
  body: JSON.stringify({ displayName: "Lan" })
});

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}
~~~

This is a cross-origin request. The browser usually sends an **OPTIONS preflight** first because `PUT` is not a CORS-safelisted method, `application/json` is not a safelisted `Content-Type` value, and `X-CSRF-TOKEN` is a custom header. The preflight does not send the actual request's cookie/session the way a normal logged-in request does.

If Spring Security requires login directly on the preflight, the browser can receive 401/403 and never send the actual `PUT`. That is why CORS must be processed **early enough in the WebFlux pipeline**.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, CORS works alongside CSRF, security headers, CSP, HSTS, HTTP firewall, and session protection. This lesson focuses on **`CorsWebFilter`, WebFlux CORS configuration, and Spring Security Reactive integration**; the remaining protection mechanisms must still be maintained separately.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `CorsWebFilter`, `CorsConfiguration`, and `CorsConfigurationSource` in Reactive.
2. Distinguish `CorsWebFilter` from Servlet's `CorsFilter`; know the appropriate package paths.
3. Configure CORS via `ServerHttpSecurity.cors(...)` or register a standalone `CorsWebFilter`, avoiding duplicate handling.
4. Explain how `OPTIONS` preflights and actual requests are processed differently.
5. Configure origins, methods, request headers, exposed headers, and credentials deliberately.
6. Test with `WebTestClient`, DevTools, and `curl`, and diagnose conflicts among WebFlux, Spring Security, gateways, and cookies/sessions.

The `example.com` and `example.org` hostnames below are illustrative domains.

## 2. CORS components in WebFlux

Spring WebFlux uses a **WebFilter** chain rather than Spring MVC's Servlet Filters. Spring Security Reactive integrates security into the WebFilter chain via `SecurityWebFilterChain` and `WebFilterChainProxy`.

| Component | Typical package | Responsibility |
| --- | --- | --- |
| `CorsConfiguration` | `org.springframework.web.cors` | Holds rules for origins, methods, headers, credentials, preflight cache |
| `CorsConfigurationSource` | `org.springframework.web.cors.reactive` | Looks up `CorsConfiguration` for the current `ServerWebExchange` |
| `UrlBasedCorsConfigurationSource` | `org.springframework.web.cors.reactive` | Maps request paths to CORS configurations |
| `CorsWebFilter` | `org.springframework.web.cors.reactive` | Applies CORS at the WebFilter layer, handling both preflight and actual requests |
| `DefaultCorsProcessor` | `org.springframework.web.cors.reactive` | Validates CORS requests and generates corresponding response headers |
| `ServerHttpSecurity` | `org.springframework.security.config.web.server` | Builds the Reactive security chain and configures CORS integration |
| `SecurityWebFilterChain` | `org.springframework.security.web.server` | Holds the security steps applied to requests in WebFlux |

**Crucial distinction:** Servlet has `org.springframework.web.filter.CorsFilter` and Servlet configuration sources; Reactive has `org.springframework.web.cors.reactive.CorsWebFilter` and Reactive configuration sources. Both branches share the `CorsConfiguration` data class yet operate on different request/context types.

Example of the Reactive source's core method:

~~~java
CorsConfiguration getCorsConfiguration(ServerWebExchange exchange);
~~~

It takes `ServerWebExchange` instead of `HttpServletRequest`. Do not mix up the two interfaces sharing the name `CorsConfigurationSource` when importing.

### 2.1. What permissions does CorsConfiguration describe?

~~~java
CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("https://app.example.com"));
config.setAllowedMethods(List.of("GET", "POST", "PUT"));
config.setAllowedHeaders(List.of(
    "Authorization", "Content-Type", "X-CSRF-TOKEN"
));
config.setExposedHeaders(List.of("X-Request-Id"));
config.setAllowCredentials(true);
config.setMaxAge(600L);
~~~

- `allowedOrigins`: explicit frontend origins granted CORS permission.
- `allowedMethods`: HTTP methods for actual requests permitted through preflight checks.
- `allowedHeaders`: request header names that preflights may permit.
- `exposedHeaders`: additional response header names that JavaScript may read on actual responses.
- `allowCredentials(true)`: allows CORS responses to support credentials mode; does not create cookies, tokens, or sessions.
- `maxAge(600L)`: duration allowing the browser to cache preflight results, subject to browser limits.

A CORS policy **does not** grant a user permission to edit someone else's profile or view another user's account. Authentication and authorization must check actual requests independently.

## 3. How does CorsWebFilter handle preflight and actual requests?

In the Reactive processing flow, `CorsWebFilter` can perform three key tasks:

1. Ask `CorsConfigurationSource` for the configuration matching the request.
2. Use the CORS processor to validate `Origin`, method, and request headers for the context.
3. If the request is a preflight or rejected, complete the response without continuing to normal handlers; for a valid actual request, forward to downstream filters/handlers.

~~~mermaid
flowchart TD
    A["Browser sends HTTP request"] --> B["CORS layer in WebFlux"]
    B --> C["CorsConfigurationSource selects policy by path"]
    C --> D{"Policy exists and CORS check passes?"}
    D -- "No" --> E["Invalid preflight or CORS request: reject"]
    D -- "Yes" --> F{"OPTIONS preflight?"}
    F -- "Yes" --> G["Return Allow-Origin/Methods/Headers; stop preflight"]
    F -- "No" --> H["Actual request continues in security chain"]
    H --> I["Authentication, authorization, CSRF when applicable"]
    I --> J["WebFlux handler returns actual response"]
    J --> K["Browser checks CORS and exposes response if valid"]
~~~

The diagram depicts logical decisions. If a request has no `Origin` header, it is usually not a CORS request in the sense the browser needs to evaluate, so CORS handling may not apply. That **does not prove the client is safe**.

### 3.1. OPTIONS preflight

Preflight for the `PUT /api/profile` example:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token
~~~

`Access-Control-Request-Method` states the method of the **actual request**, not the preflight's method. `Access-Control-Request-Headers` lists only the header names the browser intends to send; it carries no token values.

With the policy from section 2, a valid response may be:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

The browser checks CORS permissions before sending the actual `PUT`. If preflight fails, **this flow's actual request is not sent by the browser**. `OPTIONS` normally does not need the user's cookie or authentication token.

### 3.2. Actual request

After a successful preflight, the browser sends the actual request:

~~~http
PUT /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Content-Type: application/json
X-CSRF-TOKEN: <valid-csrf-token>
Cookie: SESSION=<session-id-if-browser-allows>

{"displayName":"Lan"}
~~~

CORS handling may accept the origin and let the actual request proceed. Spring Security still authenticates the session/token, checks user authorization, and verifies the CSRF token for state-changing operations when required by the design.

Example actual response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

The browser also checks CORS on the **actual response** to decide whether JavaScript can read the result. If the API returns 401/403 due to session or CSRF yet the response has valid CORS headers, the frontend can read the status and react. If CORS headers are missing, the frontend may only see a CORS error and remain unaware of the underlying response's HTTP status.

### 3.3. Not every cross-origin request triggers a preflight

Example:

~~~javascript
await fetch("https://api.example.com/api/products");
~~~

An ordinary `GET` with no custom headers can go straight to the API without sending `OPTIONS`. Even so, the actual response must still return a valid `Access-Control-Allow-Origin` if JavaScript needs to read the body.

Conversely, a `GET` with `Authorization` set by JavaScript usually triggers a preflight because `Authorization` is not a CORS-safelisted request header.

## 4. Option A: integrating CORS directly into ServerHttpSecurity

For an application already using Spring Security Reactive, the clearest approach is declaring a reactive `CorsConfigurationSource` and supplying it to `ServerHttpSecurity.cors(...)`. That way CORS is processed at the right point in the security pipeline.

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
        CorsConfiguration apiCors = new CorsConfiguration();
        apiCors.setAllowedOrigins(List.of("https://app.example.com"));
        apiCors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        apiCors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        apiCors.setExposedHeaders(List.of("X-Request-Id"));
        apiCors.setAllowCredentials(true);
        apiCors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", apiCors);

        return http
            .cors(cors -> cors.configurationSource(source))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

**How to read the snippet:**

- `UrlBasedCorsConfigurationSource` is the **reactive version**, not the Servlet class of the exact same name.
- `registerCorsConfiguration("/api/**", apiCors)` selects the policy for URL paths like `/api/profile` and `/api/products`. This is **not** an origin list.
- `setAllowedOrigins` defines **frontend origins**, not the API host.
- `http.cors(cors -> cors.configurationSource(source))` enables CORS integration on this chain ahead of authentication checks that would fail preflights.
- `authorizeExchange` enforces server-side access control. An allowed origin does not mean a request is authenticated.
- This example **does not yet implement login, session cookie issuance, or CSRF token handling** for a real application. Add those according to your design.

When an API uses bearer tokens only and does not rely on cookies, `setAllowCredentials(true)` may not be needed, depending on Fetch credentials mode and client design. Never enable it merely to let the `Authorization` header pass preflight; allowing `Authorization` is the responsibility of `allowedHeaders` and the auth server.

### 4.1. Restrict origins explicitly

For Fetch:

~~~javascript
fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

The API must return a **specific** origin matching the frontend origin:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

Never use:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

with requests in credentials mode `include`: the browser will not let JavaScript read the response. Spring also rejects combining `allowedOrigins("*")` with `allowCredentials(true)` in standard configuration.

Spring provides `allowedOriginPatterns` for hostname patterns and emits the specific matched origin. However, an overly broad pattern combined with credentials can grant session data read rights to untrusted pages on hijacked or user-controlled subdomains. For APIs carrying personal data, prefer a finite allowlist.

### 4.2. Multiple URL groups in one source

An API serving both admin and regular frontend routes can register two policies:

~~~java
CorsConfiguration app = new CorsConfiguration();
app.setAllowedOrigins(List.of("https://app.example.com"));
app.setAllowedMethods(List.of("GET", "POST"));

CorsConfiguration admin = new CorsConfiguration();
admin.setAllowedOrigins(List.of("https://admin.example.com"));
admin.setAllowedMethods(List.of("GET"));

UrlBasedCorsConfigurationSource source =
    new UrlBasedCorsConfigurationSource();
source.registerCorsConfiguration("/api/**", app);
source.registerCorsConfiguration("/admin/**", admin);
~~~

Verify which security chain handles `/admin/**` and applies this source. When using multiple `SecurityWebFilterChain` beans, configuring `cors(...)` only on chain A does not guarantee chain B handles preflights properly either.

## 5. Option B: registering a standalone CorsWebFilter

If you want to process CORS at the `WebFilter` layer ahead of security filters, you can declare a `CorsWebFilter` with a reactive configuration source. This is often helpful when CORS handling is a shared WebFlux concern rather than defined inline inside each security chain.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsWebFilter;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class EarlyCorsWebFilterConfiguration {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    CorsWebFilter corsWebFilter() {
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
        return new CorsWebFilter(source);
    }
}
~~~

**This is an alternative to `ServerHttpSecurity.cors(...)`**, not an additional step required on top of section 4.

When choosing a standalone filter:

1. Ensure the filter actually runs before the security filter chain at runtime. `@Order(Ordered.HIGHEST_PRECEDENCE)` expresses priority intent; verify actual filter ordering in the running system.
2. Keep CORS sources consistent across filter, handlers, and gateway; avoid two components both emitting conflicting `Access-Control-Allow-Origin` headers.
3. For preflights, the filter replies before authentication layers; actual requests still flow through Spring Security if CORS conditions pass.
4. If the security chain also configures CORS separately, inspect and remove unintended duplicate processing paths.
5. Never treat a shared filter as a replacement for authentication, authorization, or CSRF in the security chain.

### 5.1. CorsWebFilter is not CorsFilter

| Aspect | Servlet | WebFlux |
| --- | --- | --- |
| Filter class | `org.springframework.web.filter.CorsFilter` | `org.springframework.web.cors.reactive.CorsWebFilter` |
| Source type | Servlet `CorsConfigurationSource` | Reactive `CorsConfigurationSource` |
| Context type | `HttpServletRequest` | `ServerWebExchange` |
| Security | `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| Pipeline | Servlet filter chain | Reactive WebFilter chain |
| Test utility | `MockMvc` | `WebTestClient` |

Never import Servlet classes into a WebFlux application just because their names look similar. `CorsConfiguration` is the shared data class; sources and filters belong to distinct packages and execution models.

### 5.2. Is the filter completely "non-blocking"?

`CorsWebFilter` follows the `WebFilter` contract and returns `Mono<Void>` through the Reactive pipeline. Checking its policy does not require running business handlers for preflights. That does not mean every custom `CorsConfigurationSource` is safe: if you implement a custom source that queries a database or makes HTTP calls on the request path, preserve WebFlux's non-blocking model and avoid blocking calls on the event loop.

A static URL-based configuration source as shown above is simple and suitable to start with.

## 6. Configuring CORS in WebFlux handlers and @CrossOrigin

WebFlux also provides CORS mechanisms at the handler/controller level, analogous to Spring MVC but using WebFlux components.

### 6.1. WebFluxConfigurer

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.CorsRegistry;
import org.springframework.web.reactive.config.WebFluxConfigurer;

@Configuration
class WebFluxCorsConfiguration implements WebFluxConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST", "PUT")
            .allowedHeaders("Authorization", "Content-Type", "X-CSRF-TOKEN")
            .exposedHeaders("X-Request-Id")
            .allowCredentials(true)
            .maxAge(600);
    }
}
~~~

This configuration belongs to **WebFlux handler mappings**. It describes policies once requests reach matching handlers; never assume all preflights reach handlers if an upstream security `WebFilter` blocks them first.

If you already use a standalone `CorsWebFilter` or `ServerHttpSecurity.cors(...)` with a dedicated source, verify which policy applies at which layer. Never declare conflicting allowlists expecting the framework to pick the "strictest policy" automatically.

### 6.2. @CrossOrigin on Reactive controllers

~~~java
import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/public")
@CrossOrigin(origins = "https://app.example.com")
class PublicCatalogController {

    @GetMapping("/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }
}
~~~

`@CrossOrigin` defines handler-local CORS. When combined with global CORS configuration, certain list-based attributes may be merged, thereby **expanding** the allowed origin set. Test which origins actually gain permission rather than assuming a method annotation always narrows global settings.

**Pick one primary owner:** in Spring Security Reactive applications, the cleanest approach is usually configuring CORS early in `ServerHttpSecurity` or `CorsWebFilter`; handler-specific policies should only be used when their interaction and execution order are clearly understood.

## 7. Cookies, credentials, sessions, and CSRF in WebFlux

CORS does not itself decide whether cookies are sent. There are three separate checks:

1. **Fetch credentials mode:** `fetch()` defaults to `"same-origin"`; cross-origin calls generally need `credentials: "include"` if you want the browser to consider sending session cookies.
2. **Cookie policy:** the cookie must match host/domain, path, `Secure`, `SameSite`, and not be blocked by browser policies.
3. **CORS response:** when a request uses credentials mode `include`, the browser requires a specific origin and `Access-Control-Allow-Credentials: true` for JavaScript to read the response.

For example, `https://app.example.com` and `https://api.example.com` are cross-origin yet usually same-site. A `SameSite=Lax` cookie can still be sent in a same-site context if `credentials: "include"` and other conditions pass. Do not automatically switch to `SameSite=None` solely because two subdomains are cross-origin.

Conversely, an API on another site (such as `https://api.partner.example.org`) may need a `SameSite=None; Secure` cookie for cross-site calls and remains subject to third-party cookie restrictions. **CORS succeeding never forces the browser to send a rejected cookie.**

### 7.1. CSRF protection is still required

A `PUT` example using session cookies must carry a CSRF token matching the mechanism configured in your WebFlux application. Never disable CSRF just because you encounter a 403 preflight error.

Two distinct failures:

- `OPTIONS` blocked by Security for lacking a cookie → **CORS placement** issue.
- `OPTIONS` succeeds yet actual `PUT` rejected for missing/invalid CSRF token → **CSRF on actual request** issue.

`CorsWebFilter` does not generate CSRF tokens. In WebFlux, Spring Security provides Reactive CSRF mechanisms, and an SPA may need a flow to obtain the token and send it back in the appropriate header. The header name in the CORS allowlist must match the application's actual header, such as `X-CSRF-TOKEN`; obtaining and storing the token belongs to the dedicated CSRF protection topic.

### 7.2. Authorization does not depend on Origin

CORS lets the browser read responses on trusted frontends but never replaces API authorization. A user lacking permission to edit another user's profile must still receive `403`, even when `Origin` is valid.

Outside browsers, clients like `curl` can set `Origin` arbitrarily. Never use the `Origin` header as an authentication or user/tenant authorization mechanism.

## 8. Defining safe policies per environment

A CORS source should only grant permissions to origins genuinely trusted to run JavaScript reading the API. Examples:

| Environment | Expected origin | How to handle |
| --- | --- | --- |
| Production frontend | `https://app.example.com` | Include in production allowlist |
| Production admin | `https://admin.example.com` | Include in admin policy if needed |
| Staging | `https://staging-app.example.com` | Configure on staging API only |
| Local Vite | `http://localhost:5173` | Configure in dev only, exact port |
| Unfamiliar origin | `https://evil.example.org` | Do not grant CORS |
| Opaque origin | `null` | Do not grant by default |

Never reflect every received `Origin` value:

~~~java
// UNSAFE for an API returning user data:
String origin = exchange.getRequest()
    .getHeaders().getOrigin();
// Never automatically allow every such origin in CORS configuration.
~~~

If the API uses session cookies, opening `allowedOriginPatterns("*")` with `allowCredentials(true)` dangerously widens the trust boundary even though Spring can produce syntactically valid response headers. For personal data, use a specific origin list and review it whenever new frontends are added.

A broad subdomain pattern does not verify which hostnames are user-managed, vulnerable to XSS, or exposed to subdomain takeover.

## 9. Testing WebFlux CORS with WebTestClient

`WebTestClient` is the right tool for sending HTTP requests to a WebFlux application and asserting statuses/headers in the Reactive pipeline. For CORS, test **allowed preflights**, **disallowed origins**, **rejected methods/headers**, and **actual responses**.

### 9.1. Test matrix

With the policy from section 4, registered for `/api/**`:

| Request | Condition | Expected outcome |
| --- | --- | --- |
| `OPTIONS /api/profile` | `Origin: https://app.example.com`, method `PUT`, headers `content-type,x-csrf-token` | Returns valid CORS preflight response |
| `OPTIONS /api/profile` | `Origin: https://evil.example.org` | Rejected |
| `OPTIONS /api/profile` | Valid origin but method `DELETE` | Rejected |
| `OPTIONS /api/profile` | Valid origin/method but header `x-admin-override` | Rejected |
| `OPTIONS /admin/reports` | Source registers only `/api/**` | No matching CORS policy |
| `GET /api/public/ping` | Valid origin, public endpoint exists | Actual response carries matching CORS headers |
| `GET /api/me` | Valid origin, unauthenticated | Endpoint may return 401; valid CORS lets frontend read status |

A request having a rejected origin does not mean the API is protected against all non-browser clients; authentication and authorization must be tested independently.

### 9.2. Integration test template

The example below assumes a Spring Boot WebFlux app configured with Spring Security and the CORS source from section 4, with matching test dependencies:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.http.HttpHeaders.*;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsIntegrationTest {

    @Autowired
    WebTestClient client;

    @Test
    void preflightAllowsTrustedOriginWithoutCookie() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .header(ACCESS_CONTROL_REQUEST_HEADERS, "content-type,x-csrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com")
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_CREDENTIALS, "true");
    }

    @Test
    void preflightRejectsUnknownOrigin() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://evil.example.org")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void preflightRejectsUnlistedMethod() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "DELETE")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This is **illustrative code not yet executed on a concrete project**. With the default `CorsWebFilter`/processor, invalid origins or methods typically produce 403. If a gateway/custom filter alters the response, adjust assertions accordingly, and never treat a rejected request as a passing CORS check.

This test only verifies preflight; it **does not prove** cookies are actually sent by browsers or that CSRF protects the actual request. Add authenticated/unauthenticated tests and verify directly in a browser for sessions/cookies.

### 9.3. Testing actual responses and exposed headers

If the API exposes `GET /api/public/ping` as in section 6, a test can verify CORS on the actual response:

~~~java
@Test
void actualGetContainsCorsOrigin() {
    client.get()
        .uri("/api/public/ping")
        .header(ORIGIN, "https://app.example.com")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com");
}
~~~

To test `Access-Control-Expose-Headers: X-Request-Id`, the actual response must carry both the **exposed header directive** and the **actual `X-Request-Id` header**. Declaring `exposedHeaders` in CORS policy does not generate a request ID by itself.

Do not treat `WebTestClient` like a full browser: it verifies HTTP statuses/headers but does not enforce the browser's SOP, cookie policy, or third-party tracking prevention.

## 10. Checking with DevTools and curl

### 10.1. Testing HTTP preflight

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Test an origin outside the allowlist:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://evil.example.org" \
  -H "Access-Control-Request-Method: PUT"
~~~

Test an actual GET:

~~~bash
curl -i "https://api.example.com/api/public/ping" \
  -H "Origin: https://app.example.com"
~~~

`curl` can receive bodies/headers from the server even when browsers forbid JavaScript from reading them due to CORS; it is a tool for **inspecting HTTP responses**, not complete proof of SOP/CORS. The `example.com`/`example.org` domains are examples only.

### 10.2. Observing in the browser

On the frontend running at its real origin:

1. Open DevTools → **Network**, locate `OPTIONS` and the matching actual request.
2. On OPTIONS, inspect `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Inspect the preflight response: `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, and `Allow-Credentials` when using credentials.
4. Check **whether** the actual request appears. If not, fix the preflight first.
5. If the actual request was sent, inspect HTTP 401/403/500 and that response's own CORS headers.
6. If cookies are absent, check `credentials` mode, `SameSite`, `Secure`, Domain/Path, and blocked-cookie indicators.
7. If failures happen only through a gateway, inspect path rewrites, filter order, and stripped/duplicated CORS headers.

Never use `mode: "no-cors"` to fix JSON read errors; that mode makes responses opaque and prevents JavaScript from accessing data as intended.

## 11. Common integration issues

| Symptom | Cause to consider | How to address |
| --- | --- | --- |
| OPTIONS gets 401 before reaching handler | CORS runs after security or chain lacks CORS integration | Place CORS early enough in `ServerHttpSecurity` or properly ordered `CorsWebFilter` |
| OPTIONS returns 403 | Origin/method/request headers disallowed, or source misses path | Compare preflight request with `CorsConfiguration` and URL mappings |
| `CorsWebFilter` declared yet browser still errors | Wrong filter ordering or final response has another policy | Check `WebFilter` ordering and responses through gateway |
| Response has two `Access-Control-Allow-Origin` headers | Standalone filter, security integration, or handler/gateway all attach headers | Pick one consistent CORS handling approach |
| Only WebFlux fails, Servlet works | Wrongly imported Servlet `CorsFilter`/`CorsConfigurationSource` | Use classes from `org.springframework.web.cors.reactive` |
| Preflight succeeds yet actual PUT returns 403 | Wrong CSRF token, missing permissions, or session error | Check actual request, CSRF repository, and authorization |
| Frontend sees only CORS error despite API logging 401 | Error response lacks matching CORS headers | Verify actual responses pass through the CORS layer |
| `GET` works, JSON `POST` fails | Preflight lacks Allow-Headers/Allow-Methods | Inspect OPTIONS and `Content-Type` header |
| Credentialed CORS hits wildcard error | `Allow-Origin: *` with `credentials: "include"` | Use specific origin and `Allow-Credentials: true` when needed |
| Cookies are not sent | Fetch defaults to `same-origin` or cookie policy blocks sending | Check Fetch mode, Domain/Path, SameSite, Secure |
| Admin route fails | Source registers `/api/**` without `/admin/**`, or admin chain differs | Inspect both source paths and selected security chain |
| Fails only on gateway/CDN deployment | Gateway blocks OPTIONS, rewrites path, or alters headers | Compare direct and gateway responses |
| Intermittent failures | Cache `Vary: Origin`, preflight cache, differing backend policies | Inspect caches and configuration across all instances |
| Some requests lack OPTIONS | Request is safelisted or preflight is cached | Do not conclude a filter didn't run from a single request |

### 11.1. Layer-by-layer troubleshooting checklist

To avoid confusing browser errors with server errors:

- **Browser:** Is there a preflight? What is the real `Origin`? Are cookies sent?
- **WebFlux CORS:** For which paths does `CorsConfigurationSource` return a policy? Are origin/method/headers valid?
- **WebFilter ordering:** Does CORS run before authentication in preflighted flows? Is there duplicate handling?
- **Spring Security:** Does the actual request pass authentication, authorization, and CSRF?
- **Handler:** Is the request routed to the right WebFlux handler? Do responses/exceptions carry needed headers?
- **Gateway/proxy:** Does it rewrite paths, strip headers, answer OPTIONS itself, emit duplicate headers, or mis-cache variants?

## 12. Boundaries with other HTTP protection layers

CORS is one of several mechanisms in `SPRING_SECURITY_HTTP_PROTECTION`:

| Mechanism | Decision |
| --- | --- |
| `CorsWebFilter` / CORS integration | May the browser send the actual request after preflight and read cross-origin responses? |
| Authentication | Who is the user/client? Is the session/token valid? |
| Authorization | What may this user/client do with this resource and tenant? |
| CSRF | Is a state-changing request in a CSRF-prone authentication context valid? |
| Cookie/session security | Where are cookies sent, how long do sessions last, and is session hijacking prevented? |
| CSP `connect-src` | Which destinations may the frontend connect to? |
| HSTS and TLS | Protects HTTPS access and reduces downgrade risk |
| HTTP firewall / validation | Mitigates abnormal HTTP requests per active rules |

An API using session cookies must never disable CSRF just to get `POST` working through CORS. A form-style `POST` can reach the server without a preflight, and the browser blocking response reads **does not undo the action that occurred**. CORS is neither authentication nor access control for all HTTP clients.

## 13. Applied exercises

**Scenario 1.** A WebFlux application registers `org.springframework.web.filter.CorsFilter` as a Servlet Filter. Is this the right stack?

**Answer:** No. WebFlux requires `org.springframework.web.cors.reactive.CorsWebFilter` or equivalent reactive integration via `ServerHttpSecurity.cors(...)`.

**Scenario 2.** An `OPTIONS` preflight for `PUT` has no cookie, and Spring Security returns 401. Should JavaScript manually put `Cookie` in OPTIONS?

**Answer:** No. The browser creates preflights automatically and omits the actual request's credentials in the standard flow. Handle CORS before authentication, then authenticate the actual `PUT`.

**Scenario 3.** A `CorsWebFilter` is placed before the security chain, yet the API returns 403 on the actual `PUT` because of a wrong CSRF token. Is `CorsWebFilter` broken?

**Answer:** No. Preflight/CORS can succeed while Spring Security still rejects the actual request under CSRF or authorization. Inspect the actual response and logs.

**Scenario 4.** Can another `CorsWebFilter` bean be added when `ServerHttpSecurity.cors(...)` is already fully configured, "just to be sure"?

**Answer:** Better not. Having two places handle CORS can produce duplicate headers, ordering bugs, and conflicting policies. Pick one clear integration style and test the final response.

**Scenario 5.** Frontend uses `credentials: "include"` yet the backend returns `Access-Control-Allow-Origin: *`. Can the browser read the response?

**Answer:** No. Responses need a matching specific origin and `Access-Control-Allow-Credentials: true` when requests use credentials mode `include`.

**Scenario 6.** The source only registers `/api/**`, yet a preflight goes to `/admin/users`. Why might it be rejected despite a valid origin?

**Answer:** Because the configuration source has no policy matching `/admin/users`. Add a policy for admin routes if the frontend is genuinely trusted to access them, while ensuring the proper security chain is in place.

**Scenario 7.** `WebFluxConfigurer` declares origin A while `CorsWebFilter` declares origin B. The browser gets inconsistent errors. Where should you fix this?

**Answer:** Identify which WebFilter/handler/gateway is applying policies, unify the allowlist, and remove duplicate handling. Inspect preflight and actual responses rather than adding headers at multiple layers.

**Scenario 8.** Curl sends `Origin: https://app.example.com` and receives JSON. Does that prove JavaScript on any page can read the JSON?

**Answer:** No. Curl does not enforce SOP/CORS and can set `Origin` arbitrarily. Test in a browser, and keep authentication/authorization protecting the API independently.

---

**Remember:** In WebFlux, `CorsWebFilter` is the Reactive `WebFilter` handling CORS from a `CorsConfigurationSource`; Spring Security Reactive can also integrate CORS directly via `ServerHttpSecurity.cors(...)`. **Choose one clear processing path, let preflights pass before authentication checks, and continue protecting actual requests with authentication, authorization, CSRF, and cookies/sessions.** Compare requests/responses and filter ordering when debugging; never use CORS as a substitute for a firewall or API authorization.
