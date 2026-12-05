# Fetching the CSRF Token During Application Initialization

## Objectives and Context

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a single-page application (SPA) needs a practical answer: when the UI first opens, where does JavaScript obtain the **CSRF token** so it can safely send **POST/PUT/PATCH/DELETE** requests? If the UI is rendered entirely in the browser, you cannot assume the token is already embedded inside a server-generated HTML form.

This lesson guides you through a **CSRF token bootstrap** flow for SPAs that authenticate with cookies, covering both **Spring MVC (Servlet)** and **Spring WebFlux (Reactive)**. Topics include the token-issuing endpoint, fetching during SPA initialization, deferred tokens, BREACH/XOR masking, token lifecycle across login/logout, CORS for cross-origin SPAs, testing, and diagnosing conflicts with sessions, SameSite, security headers, CSP, HSTS, and the HTTP firewall.

After this lesson, learners will be able to:

- Explain why an SPA using login cookies needs a CSRF token for state-changing operations.
- Distinguish the roles of **CsrfTokenRepository**, **CsrfTokenRequestHandler**, and deferred token loading.
- Build a **GET /api/csrf** endpoint that returns the token and header name without shared caching.
- Design bootstrap logic so write requests wait until the token is ready, keeping the token synchronized with the session cookie.
- Refresh the token upon login, logout, or session changes without blindly retrying dangerous POSTs.
- Test Servlet/Reactive flows and distinguish CSRF, authentication, authorization, cookie, and CORS errors.

## 1. Why Must the Token Be Fetched Before Write Requests?

Suppose an SPA calls a JSON API authenticated via cookies:

~~~http
POST /api/orders HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...
Content-Type: application/json

{"sku":"P100","quantity":1}
~~~

The browser can **automatically attach cookies** according to Domain, Path, SameSite, Secure, and request credentials rules. The API sees a valid session cookie, but that does not prove the user intentionally sent the request. An untrusted site can trigger **Cross-Site Request Forgery (CSRF)** if the backend accepts cookie-authenticated requests without verifying intentionality.

Spring Security normally requires a **CSRF token** for unsafe methods such as **POST, PUT, PATCH, DELETE**. The SPA must send a token value that a malicious site cannot easily obtain, for instance in the **X-CSRF-TOKEN** header; the server validates the token against its repository.

**Important scope:** If the API only accepts **Authorization: Bearer** explicitly attached by JavaScript and has no browser-auto-sent credential path, the CSRF model differs. This lesson addresses SPAs using **session cookies**, **JWTs in cookies**, or cookie-based authentication at a gateway/BFF. Using a JSON API or stateless backend does not automatically exempt an app from CSRF.

### 1.1. Three Ways to Deliver Tokens to Clients

| Token Delivery Method | Best Suited For | Considerations |
| --- | --- | --- |
| Token embedded into server-side HTML, e.g., form or meta tag | Server-side rendered pages | A pure SPA may only serve a static HTML shell |
| **GET /api/csrf** returning token and headerName via JSON | Same-origin SPA or cross-origin SPA permitted by CORS | Keep the same cookie across GET and POST; watch caching and token lifecycle |
| **XSRF-TOKEN** cookie readable by JavaScript | SPA within cookie scope using a cookie CSRF repository | Needs a raw-token handler; consider masking, subdomains, and cookie injection |

An explicit JSON endpoint is often easier to manage because the client knows **when** it received the token, **which header** to send, and **when** to refresh it.

## 2. Bootstrap Flow for an SPA

~~~mermaid
sequenceDiagram
    autonumber
    participant B as SPA in browser
    participant S as Spring Security
    participant C as API controller
    B->>S: GET /api/csrf + cookie if present
    S->>S: Load or generate CSRF token
    S->>C: Attach CsrfToken to request
    C-->>B: 200 JSON {headerName, token}; no-store
    Note over B: Store token in memory, enable write actions
    B->>S: POST /api/orders + cookie + CSRF header
    S->>S: Compare token
    alt Valid token
        S->>C: Forward request
        C-->>B: Business response
    else Missing or invalid token
        S-->>B: Typically 403 Forbidden
    end
~~~

During the GET step, the CSRF filter does not require a token by default because GET is a safe method. The controller must actually **access the token** so a deferred token is materialized. During the POST step, the filter validates the token against the current repository before business logic executes.

A CSRF token **is not an access token**: it does not grant permissions, establish identity, or replace authentication, authorization, or input validation.

### 2.1. Six Conditions for the Flow to Work

1. **CSRF protection is enabled** on the POST path and other side-effecting operations.
2. **GET /api/csrf uses a token-issuing mechanism compatible** with POST validation. With multiple SecurityFilterChains, avoid generating a token in one chain and validating against an entirely different repository.
3. The server returns the actual **token** and **headerName**; the client never alters or guesses the format.
4. GET and POST share the same session cookie or repository state required for validation.
5. The SPA reloads the token upon login/logout, session changes, or authentication state transitions.
6. Token responses are never stored in shared caches or exposed to JavaScript from untrusted origins.

## 3. Spring Security Servlet: GET /api/csrf

Examples use **Spring Boot 3, Spring Security 6, Java 17+** on the Servlet stack. These classes illustrate only the CSRF protection layer and must sit alongside your application's actual authentication configuration.

### 3.1. Keep CSRF Enabled, Permit GET Token Issuance

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .build();
    }
}
~~~

**permitAll** here lets the app fetch a CSRF token **before logging in**. Some SPAs need a token to submit the login POST itself. This is an authorization rule, not a directive to disable CsrfFilter. POST requests are still checked for CSRF according to configuration.

The default Servlet CSRF configuration usually uses **HttpSessionCsrfTokenRepository** to store the token in HttpSession. The token must be materialized when the endpoint reads it; this GET may create a session and issue **JSESSIONID** if one does not yet exist. That does not turn GET into a business-data mutation; it is security-supporting state.

### 3.2. Endpoint Returning JSON and Disabling Caching

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (csrf == null) {
            throw new IllegalStateException("CSRF filter not available");
        }

        // Access getToken() so the deferred token is generated/loaded.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(csrf.getHeaderName(), csrf.getToken()));
    }
}
~~~

Typical response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: JSESSIONID=...; Path=/; HttpOnly; Secure

{"headerName":"X-CSRF-TOKEN","token":"..."}
~~~

**Set-Cookie is only an example.** Once a session already exists, the server does not necessarily reissue the cookie. With a different repository configuration, the header and cookie names may differ.

**Cache-Control: no-store** prevents browsers, proxies, and CDNs from storing a response containing a session-context token. Also configure your gateway/CDN layer never to cache **/api/csrf**. Never put tokens in query strings or URLs to avoid leaking them via browser history, logs, and Referer headers. Never print tokens to application logs or analytics.

### 3.3. Why Might a Normal GET Not Generate a Token Yet?

Modern Spring Security supports **deferred CSRF tokens**: the repository can defer loading and saving the token until code actually needs it. Simply passing through CsrfFilter or returning **204 No Content** might not cause an **XSRF-TOKEN** cookie to appear.

That is why the controller **calls getToken()**. This behavior must be tested rather than merely checking that GET returns 200. When using CookieCsrfTokenRepository, accessing the token also gives the cookie a chance to be written to the response.

### 3.4. XOR Masking and BREACH

Spring Security Servlet 6 defaults to **XorCsrfTokenRequestAttributeHandler**: the token value exposed in the request attribute can be **masked** to mitigate **BREACH**-style risks when tokens appear in responses. The JSON token received may differ from the raw string in the repository, even though both represent the same underlying token.

In the default setup, the SPA must send back **the exact token string from the GET JSON** in the **returned headerName**. Do not slice the string, Base64-decode it, compare it against a cookie, or hardcode its length. Spring Security will decode and verify it according to the configured request handler.

If switching to a cookie repository where JavaScript sends the raw token value, select the matching handler. For that reason, avoid mixing bootstrap code expecting a masked JSON token with code reading a raw value from a cookie.

## 4. JavaScript: Safe Initialization and Avoiding Race Conditions

An SPA typically has multiple components calling APIs simultaneously. If each component fetches a token independently, the client can fire redundant GETs or race when auth state changes. Centralize token issuance into a single service, store the token in memory, and coalesce concurrent fetch calls into one shared Promise.

~~~javascript
const API_BASE = "";   // API shares the same origin as the SPA.
let currentCsrf = null;
let csrfPromise = null;

async function ensureCsrfToken({ force = false } = {}) {
  if (currentCsrf && !force) return currentCsrf;
  if (csrfPromise) return csrfPromise;

  csrfPromise = (async () => {
    const response = await fetch(API_BASE + "/api/csrf", {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error("CSRF bootstrap failed: " + response.status);
    }

    const body = await response.json();
    if (typeof body.headerName !== "string" ||
        typeof body.token !== "string" ||
        body.token.length === 0) {
      throw new Error("Invalid CSRF bootstrap response");
    }

    currentCsrf = {
      headerName: body.headerName,
      token: body.token
    };
    return currentCsrf;
  })().finally(() => {
    csrfPromise = null;
  });

  return csrfPromise;
}

function clearCsrfToken() {
  currentCsrf = null;
}

async function updateProfile(profile) {
  const csrf = await ensureCsrfToken();

  const response = await fetch(API_BASE + "/api/profile", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(profile)
  });

  if (response.status === 403) {
    clearCsrfToken();
    throw new Error("Request denied; check CSRF or permissions");
  }
  if (!response.ok) {
    throw new Error("Update failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}

// These UI functions are defined by the application itself.
async function bootstrapApp() {
  try {
    await ensureCsrfToken();
    enableWriteActions();
  } catch (error) {
    renderCsrfBootstrapError(error);
  }
}

bootstrapApp();
~~~

**enableWriteActions** and **renderCsrfBootstrapError** are UI helper functions provided by your application, not built-in JavaScript or Spring Security APIs.

### 4.1. Recommended UI States

~~~mermaid
stateDiagram-v2
    [*] --> Loading: Initialize SPA
    Loading --> Ready: GET token succeeded
    Loading --> Failed: Network/CORS/5xx/invalid JSON
    Failed --> Loading: User retries
    Ready --> Loading: Login/logout or session changed
    Ready --> Failed: Error requiring resync
    Ready --> Ready: Read GETs and valid POSTs
~~~

It is not mandatory to lock the entire page if public data can still be read; only token-dependent write features need to wait. A centralized service allows React, Angular, or Vue to share the same logic instead of each component holding a separate token.

### 4.2. Why Not Automatically Retry a POST on 403?

A **403** response may indicate an **invalid CSRF token**, or it may indicate **insufficient permissions**. Furthermore, automatically replaying a create-order or money-transfer request can cause unintended side effects if backend layers behave inconsistently.

Clear the stale token, diagnose the structured error response, and fetch a fresh token in a controlled manner. Only re-submit the write operation when you are certain it is safe or upon explicit user action.

## 5. When to Load the Token: Startup, Before Write, or After Login?

| Timing | Benefits | Costs / Pitfalls |
| --- | --- | --- |
| **At SPA startup** | Write buttons are ready early; bootstrap errors surface clearly | Adds an extra GET; with a session repository, may create sessions even for read-only visitors |
| **Before the first write operation** | Reduces unnecessary requests and server state | Client must await the Promise and avoid sending POST before the token is ready |
| **After login/session rotation** | Avoids stale tokens no longer matching the session | Must distinguish pre-login vs. post-login tokens |
| **After logout if SPA keeps running** | Prepares fresh anonymous state | Do not keep reusing the logged-out user's token |
| **After detecting session/token expiry** | Recovers the UI flow | Never blindly retry unsafe POST requests |

### 5.1. Login Can Invalidate the Previous CSRF Token

In Spring Security, **CsrfAuthenticationStrategy** may clear the old token after successful authentication. If the SPA fetched token A while anonymous and used A to submit the login POST, token A may no longer be valid after login.

~~~text
Open SPA → GET /api/csrf → token A
POST /login + cookie + token A
Login succeeds → auth/session changes, token A may be cleared
GET /api/csrf with current session cookie → token B
POST /api/orders + token B → CSRF check and authorization
~~~

On the client side:

~~~javascript
async function onLoginSuccess() {
  clearCsrfToken();
  await ensureCsrfToken({ force: true });
  // Only then enable authenticated write actions.
}
~~~

Note that real login flows may use Spring Security formLogin, a JSON login handler, OAuth/OIDC redirects, or a BFF. After redirecting back to the SPA, re-fetch the token within the **current cookie context** rather than assuming the pre-redirect token remains valid.

### 5.2. Logout

**CsrfLogoutHandler** can remove the token upon logout. A POST logout itself must still include a valid token; after logout, the client discards the old token. If the SPA continues showing an anonymous UI with write actions, call GET token again.

~~~text
POST /logout with current token and cookie
→ succeeds; cookie/session and token may be invalidated
→ clear token from memory
→ GET /api/csrf if continuing to use the SPA anonymously
~~~

### 5.3. Session Timeout and Multiple Tabs

If the repository uses **HttpSession**, the token is tied to the backend session. After a timeout, session ID change, or login/logout in another tab, the SPA's cached token can become stale. Separate tabs are not guaranteed to synchronize in-memory tokens.

Handle 401/403 through a clear authentication flow, allowing controlled token re-initialization and login prompts when needed; never assume every 403 is CSRF. You can test this by opening two tabs, changing the session in tab A, and attempting a POST in tab B.

## 6. Option: XSRF-TOKEN Cookie for the SPA

Some SPAs prefer JavaScript to read the **XSRF-TOKEN** cookie directly and place it into the **X-XSRF-TOKEN** header. Spring Security Servlet supports **CookieCsrfTokenRepository**:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

// Replace the CSRF configuration in the Servlet SecurityFilterChain:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
)
~~~

In this variant:

- **withHttpOnlyFalse()** applies only to the **CSRF token** cookie that JavaScript needs to read, never to the **JSESSIONID/authentication JWT** cookie.
- **CsrfTokenRequestAttributeHandler** accepts the raw token sent by the client in the header, though replacing the XOR handler affects masking/BREACH protection if the application also renders tokens into HTML. For apps combining HTML and SPA, consider an SPA handler that combines XOR and raw header handling per your Spring Security version.
- Simply enabling CookieCsrfTokenRepository may still not emit the cookie until the deferred token is accessed. Use a GET bootstrap endpoint that explicitly calls **getToken()**.
- Guard against cookie injection from untrusted subdomains; a cookie repository alone does not prove the token is a **signed double-submit** cryptographically bound to the session.

Illustrative JavaScript on the same hostname:

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const match = document.cookie
    .split("; ")
    .find(item => item.startsWith(prefix));
  return match ? decodeURIComponent(match.slice(prefix.length)) : null;
}

async function saveSettings(settings) {
  const csrfValue = readCookie("XSRF-TOKEN");
  if (!csrfValue) throw new Error("XSRF-TOKEN cookie is missing");

  return fetch("/api/settings", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": csrfValue
    },
    body: JSON.stringify(settings)
  });
}
~~~

If the SPA is at **app.example.com** and the API is at **api.example.com**, JS on the SPA cannot read the API's **host-only** cookie. A more controllable approach is a JSON GET over a CORS allowlist rather than arbitrarily widening **Domain=.example.com**.

## 7. When the SPA and API Are Cross-Origin

Suppose the frontend is at **https://app.example.com** and the API is at **https://api.example.com**. Even when usually same-site, these are **two distinct origins**. Fetch defaults to **credentials: same-origin**, so it will not send cookies to a cross-origin API. If the backend uses cookies, both the token fetch and the POST request require:

~~~javascript
const API_URL = "https://api.example.com";

const csrfResponse = await fetch(API_URL + "/api/csrf", {
  credentials: "include",
  cache: "no-store"
});
if (!csrfResponse.ok) throw new Error("Cannot bootstrap CSRF");
const csrf = await csrfResponse.json();

const response = await fetch(API_URL + "/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ sku: "P100", quantity: 1 })
});
~~~

Servlet CORS for a specific origin:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

Add **.cors(Customizer.withDefaults())** in **HttpSecurity** so Spring Security handles preflight properly before authentication. If using a request handler/repository with the **X-XSRF-TOKEN** header, update allowed headers accordingly.

**CORS and cookies are two independent control layers**: CORS allows a specific origin to read responses; whether the browser sends/stores cookies also depends on **SameSite, Secure, Domain, Path, credentials mode, and third-party cookie policies**. Avoid arbitrary Origin reflection with credentials, and never use a wildcard origin for cookie auth.

For genuinely **cross-site** SPA/API deployments, cookies may need **SameSite=None; Secure**, yet can still be blocked by browser third-party cookie restrictions; consider a **BFF/same-site** architecture before loosening CORS. An HttpOnly cookie prevents direct JavaScript reads, but does not eliminate CSRF on its own.

### 7.1. Quick Browser Troubleshooting Table

| Symptom | What to Check |
| --- | --- |
| GET token 200 but POST 403 | Do GET and POST share the same session cookie, is the token stale after login, is headerName correct |
| GET token returns JSON but browser does not store cookie | credentials include, Set-Cookie, SameSite, Secure, Domain/Path, third-party policy |
| Console reports CORS error | Origin allowlist, Allow-Credentials, preflight, response headers |
| POST blocked at OPTIONS | Allowed methods and **X-CSRF-TOKEN/Content-Type**; handle CORS before authentication |
| XSRF-TOKEN cookie cannot be read | Cookie not yet created, HttpOnly, host-only on another subdomain, or Path |
| Valid CSRF token yet still 401/403 | Authentication or authorization, session timeout, security chain, and access denied handler |

## 8. Spring Security WebFlux (Reactive): Bootstrapping Mono<CsrfToken>

Reactive uses **SecurityWebFilterChain**, **ServerHttpSecurity**, and **CsrfWebFilter**. The default repository is typically tied to **WebSession**; the token can be obtained via a **Mono<CsrfToken>** stored as a request attribute on **ServerWebExchange**.

### 8.1. Reactive Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().permitAll()
        )
        .build();
}
~~~

### 8.2. Controller Returning JSON and Materializing the Token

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
class ReactiveCsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(
                new IllegalStateException("CSRF filter not configured"));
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

When the pipeline **subscribes** to the Mono and builds the JSON body, the token is accessed, avoiding a deferred Mono that never executes. **Never call block()** in a reactive controller. When using **CookieServerCsrfTokenRepository**, pick the matching WebFlux handler; do not directly use Servlet request handler classes.

CORS for WebFlux uses **Reactive** components such as **CorsWebFilter** and **org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource**. Ensure preflight is handled before authentication steps. JavaScript must still pass **credentials: include** if the API is cross-origin and cookie-authenticated.

## 9. Testing the Bootstrap Flow

### 9.1. MockMvc: Obtaining a Real Token and Sharing the Session

The **.with(csrf())** test helper verifies the filter, yet the bootstrap flow also needs tests that fetch the token from the endpoint, preserve the same session, and send the corresponding header.

The example below assumes **POST /api/profile** accepts JSON and business logic returns 2xx for valid payloads.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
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
class CsrfBootstrapTests {

    @Autowired MockMvc mvc;

    @Test
    void tokenFromBootstrapCanBeUsedInSameSession() throws Exception {
        MvcResult bootstrap = mvc.perform(get("/api/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        String body = bootstrap.getResponse().getContentAsString();
        String headerName = JsonPath.read(body, "$.headerName");
        String token = JsonPath.read(body, "$.token");

        MockHttpSession session =
            (MockHttpSession) bootstrap.getRequest().getSession(false);

        if (session == null || token == null || token.isEmpty()) {
            throw new AssertionError("Bootstrap did not create CSRF token");
        }

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .header(headerName, "invalid-token")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/profile")
                .session(session)
                .with(user("alice"))
                .header(headerName, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Alice\"}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

Key points to distinguish:

- **user("alice")** simulates an authenticated principal to focus on CSRF validation; it does not test the real login flow and cookies.
- The example relies on the default **HttpSessionCsrfTokenRepository**. If using **CookieCsrfTokenRepository**, preserve the CSRF cookie; do not assume a session holds the token.
- Also assert **unchanged data** on the two rejected requests; checking only for 403 status is insufficient.
- The JSON token value may be a masked token; send it back verbatim per the default request handler. Do not modify the token in tests.
- In a real project, ensure Spring Security filters are wired into MockMvc and that the 2xx response matches an existing controller.

### 9.2. WebFlux/WebTestClient

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

// webTestClient wired with Spring Security; /api/profile controller exists.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/profile")
    .bodyValue(Map.of("displayName", "Alice"))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/profile")
    .bodyValue(Map.of("displayName", "Alice"))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

These are test body snippets; provide **java.util.Map**, a **WebTestClient** instance, and a real endpoint. The **csrf()** helper verifies the filter, while the full bootstrap flow requires an integration test calling **GET /api/csrf**, retaining the same client's WebSession/cookie, and then POSTing with the received JSON token.

### 9.3. Required Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| GET /api/csrf while anonymous, permitAll endpoint | 200 JSON with headerName and token; response not stored in shared cache |
| POST with only login cookie, no CSRF header | Rejected, typically 403; data unchanged |
| POST with wrong token or token from another session | Rejected; data unchanged |
| POST with same-session cookie and valid token | Passes CSRF check; still subject to authentication/authorization and business logic |
| Valid token but insufficient user permissions | Still rejected by authorization |
| Login succeeds then old token is reused | Token may be cleared; SPA must re-initialize |
| Logout then POST with old token | Never assume the old token remains valid |
| Session timeout between GET and POST | Detect error and recover session/token in a controlled manner |
| Cross-origin GET without sending cookies | Subsequent POST may lack or mismatch session/token |
| Preflight with X-CSRF-TOKEN from disallowed origin | Browser does not send actual request; backend must still enforce CSRF |
| Multiple components awaiting token concurrently | Client does not fire POST before token arrives; error state allows clear retry |
| Cache/proxy returns another user's CSRF token | Treat as misconfiguration and prevent shared caching of the endpoint |

## 10. Diagnosing Common Errors

### “GET /api/csrf returns 200, yet no XSRF-TOKEN cookie appears”

The server may be using **HttpSessionCsrfTokenRepository** and storing the token in the session rather than issuing an XSRF cookie. Check the active repository, whether GET calls **getToken()**, whether JSESSIONID exists, and whether Set-Cookie is blocked by the browser.

### “The first POST returns 403, but refreshing the page fixes it”

The SPA may have fired the POST before bootstrap/token loading finished, or held a stale token after login. Ensure write actions await the shared Promise; re-fetch the token whenever authentication state changes.

### “The CSRF token is present, yet POST still throws InvalidCsrfTokenException”

Check **the session cookies of both requests**, the CSRF repository, whether the token changed after login/logout, the header name, and the distinction between raw and XOR-masked tokens. With the default configuration, send the exact JSON token without decoding it yourself.

### “Cross-origin SPA: GET works, yet POST does not send cookies”

Ensure **credentials: include** on both requests, proper CORS allowlist, **Access-Control-Allow-Credentials**, and browser cookie acceptance. A SameSite=Lax cookie may apply between two same-site subdomains, yet **cross-origin** Fetch still requires include.

### “OPTIONS preflight returns 401 before POST”

CORS must be processed before the authentication layer for JSON APIs using CSRF headers. Check allowed methods, allowed headers, origins, and stack-appropriate Spring Security Servlet/Reactive configuration.

### “If we already have CSP/HSTS/HTTP firewall, why do we still need CSRF?”

**CSP** helps limit XSS; **HSTS** promotes HTTPS; **HTTP firewall** drops structurally dangerous HTTP requests; **CORS** governs cross-origin JavaScript. None of these proves a cookie-authenticated request was intentionally triggered by the user. Meanwhile, if same-origin XSS exists, malicious script can call GET token itself; XSS must be prevented independently.

## 11. Practice Exercises

**Exercise 1 — Same-origin bootstrap:** Implement GET /api/csrf and POST /api/profile. Use DevTools to confirm GET returns a token, POST with a missing/wrong token is rejected, and POST with a valid token and matching session succeeds.

**Exercise 2 — Deferred token:** Compare a GET returning 204 with a GET returning JSON that calls getToken(). Observe when the session/cookie is created and explain deferred loading.

**Exercise 3 — Login/logout:** Bootstrap a token before login; after login, test both the old token and the new token. Log out and verify re-initialization for anonymous state. Verify the lifecycle via actual requests rather than guessing from token length.

**Exercise 4 — Cross-origin:** Use app.example.com to call api.example.com. Compare GET/POST with and without credentials include, test a disallowed origin, and inspect the preflight.

**Exercise 5 — Multiple tabs and timeout:** Open two tabs, log in again or let the session time out, and attempt a POST in the tab holding the stale token. Design a safe notification and token-refresh action without unintentionally repeating unsafe POSTs.

## 12. Principles to Remember

1. **Fetch the CSRF token before write requests** when an SPA uses cookie authentication; a JSON endpoint helps coordinate token readiness.
2. **Deferred loading** means tokens are not necessarily created on every GET; Servlet must access **getToken()**, Reactive must subscribe to **Mono<CsrfToken>**.
3. **Never guess the token format**; with the default request handler, send back the exact JSON token supplied by the server along with headerName.
4. **Cookies must stay consistent between GET and POST**; cross-origin requires credentials include plus accurate CORS, SameSite, and Secure configuration.
5. **After login/logout and session rotation**, discard the stale token on the client and load a fresh one as needed.
6. **Never automatically retry unsafe POSTs solely on 403**; the error may stem from CSRF or authorization.
7. **Test actual behavior**: missing/invalid/valid tokens, mismatched sessions, multiple tabs, cookies, CORS, and unchanged data when requests are rejected.

A properly bootstrapped SPA **knows when its CSRF token is ready**, **sends the token with its matching login session**, and **refreshes appropriately when the session changes**. That is the foundation for reliable Spring Security CSRF protection in modern JSON applications.
