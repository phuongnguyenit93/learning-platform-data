# Tokens Explicitly Sent by JavaScript in the Authorization Header

## Objectives and Scope

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we need to distinguish between two ways a browser includes login credentials in an HTTP request:

1. The browser **automatically** sends session cookies, cookies containing JWTs, stored HTTP Basic credentials, or equivalent authentication information.
2. SPA JavaScript code **explicitly** retrieves an access token and places it in the **Authorization: Bearer ...** header when calling the API.

This difference determines how **Cross-Site Request Forgery (CSRF)** is evaluated. This lesson covers the threat model, how to design a Bearer-token API, Spring Security examples for **Servlet** and **Reactive**, as well as how to test and diagnose conflicts with **CORS**, **security headers**, session management, and browser defense mechanisms.

After completing this lesson, you will be able to:

- Explain why an access token sent by JavaScript in **Authorization** is typically not subject to traditional CSRF like cookie-authenticated APIs.
- Identify important exceptions: cookie fallback, refresh tokens in cookies, login/logout endpoints, HTTP Basic, and hybrid applications combining sessions with Bearer tokens.
- Configure an appropriate **SecurityFilterChain** or **SecurityWebFilterChain** for an API that only accepts Bearer tokens.
- Distinguish the roles of **CORS**, CSRF, XSS, JWT validation, and authorization.
- Test requests with and without Bearer tokens, cross-origin preflight, and unintended authentication paths.

## 1. The Core Question: Who Attaches Credentials to the Request?

Suppose a user logs into an SPA at **https://app.example.com**. The SPA receives an access token from the authentication system, holds it in memory, and uses JavaScript to call the API:

~~~javascript
const response = await fetch("https://api.example.com/api/profile", {
  method: "GET",
  headers: {
    Authorization: "Bearer " + accessToken
  },
  credentials: "omit"
});
~~~

In this **Bearer-only** design, the backend **only** treats the Bearer token value in the **Authorization** header as proof of authentication; it does not treat browser cookies as an alternative login method. The browser does not automatically know the token held by the SPA to attach it to a request initiated by another site.

Compare that with a session-cookie API:

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Cookie: JSESSIONID=some-session-id
Content-Type: application/x-www-form-urlencoded

displayName=NewName
~~~

If the browser sends a matching cookie and the server authenticates via that cookie, the request can be treated as logged in **without the SPA's JavaScript actively adding a token**. That is the critical condition that gives rise to CSRF.

In an API that only accepts Bearer tokens:

~~~http
POST /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Content-Type: application/json

{"displayName":"NewName"}
~~~

A malicious website **https://attacker.test** can try sending a POST to this URL, but it **does not have the SPA's access token** to construct a valid **Authorization** header. Provided the token is not leaked and the API does not accept automatic authentication, the forged request will not be authenticated.

> **Conditional Conclusion:** An API that genuinely authenticates only via a Bearer token **explicitly attached to the header by the client** typically does not need CSRF tokens for those endpoints. This conclusion holds only when no fallback path via cookies, automatic HTTP Basic, or other browser-managed mechanism is accepted by the backend.

### 1.1. The Authorization Header Does Not Automatically Mean an Active Bearer Token

The **Authorization** header has multiple schemes, such as **Basic** and **Bearer**. Browsers can automatically manage HTTP Basic credentials in certain situations. Therefore, you cannot conclude "there is an Authorization header, so there is no CSRF."

| Authentication Method | Who typically provides the credentials? | CSRF Assessment |
| --- | --- | --- |
| SPA obtains an access token and sends **Authorization: Bearer ...** | JavaScript explicitly sets the header | Traditional CSRF generally does not apply if the API only accepts Bearer and does not use cookies |
| JWT in an **HttpOnly** cookie read automatically by the API | Browser automatically sends the cookie | Has a CSRF surface on state-changing requests |
| **JSESSIONID** with a backend session | Browser automatically sends the cookie | Requires CSRF protection on unsafe requests |
| HTTP Basic cached by the browser | Browser may automatically supply credentials | Must evaluate CSRF based on actual behavior |
| SPA sends Bearer, yet the backend also allows session cookies | JavaScript or browser | The cookie authentication path still needs CSRF protection |
| Native app/server-to-server sends Bearer | Application explicitly sets the header | No typical browser CSRF context; still requires authentication and authorization |

**JWT is not an anti-CSRF mechanism.** A JWT can live in a Bearer header or in a cookie. It is **how credentials are delivered to the server** that is the deciding factor.

## 2. Illustrating Attack Paths and Protection Boundaries

### 2.1. A Forged Form Cannot Attach a Bearer Token

Suppose an attacker creates a page:

~~~html
<!-- Illustrative page in an authorized testing environment -->
<form action="https://api.example.com/api/orders" method="post">
  <input type="hidden" name="sku" value="P100">
  <input type="hidden" name="quantity" value="10">
  <button type="submit">Submit</button>
</form>
~~~

The form can trigger a POST request to the API. However, **an HTML form cannot read the access token** stored in JavaScript memory at **app.example.com** and add an **Authorization: Bearer ...** header. If the API only accepts Bearer tokens, the response will usually be **401 Unauthorized** (or an appropriate rejection status) because the request is unauthenticated.

If the same endpoint also accepts authentication cookies and form bodies, the outcome can differ: the request could still be processed under the victim's identity. Therefore, you must **inspect all authentication methods the endpoint actually accepts**, not just read the SPA source code.

### 2.2. JavaScript on Another Origin Cannot Obtain the Token

An attacker might write:

~~~javascript
fetch("https://api.example.com/api/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    Authorization: "Bearer ???"
  },
  body: JSON.stringify({ sku: "P100", quantity: 10 })
});
~~~

What is missing is a **valid access token**. JavaScript on **attacker.test** cannot read **sessionStorage**, **localStorage**, or JavaScript variables inside the **app.example.com** origin. Setting an **Authorization** header does not generate credentials on its own.

For cross-origin JavaScript, the **Authorization** header also triggers a **CORS preflight**. If the API does not allow the corresponding origin and header, the browser will not send the actual request. This is an additional browser restriction, but **CORS is not an authentication system**: CLI tools, other backends, and non-browser HTTP clients are not bound by CORS. The API must still verify tokens and permissions on every request.

### 2.3. XSS Completely Changes the Threat Model

If an attacker can execute malicious JavaScript **within the trusted origin** of the SPA via **Cross-Site Scripting (XSS)**, that code can:

- Read access tokens from **localStorage**, **sessionStorage**, or any location accessible to JavaScript.
- Send requests through the application itself with the user's privileges, even when the access token is kept only in memory.
- Read data the SPA can access and exfiltrate it if no adequate controls prevent it.

**A CSRF token cannot fix XSS**: malicious code running on the same origin as the SPA can generally perform the same actions as the legitimate SPA. Consequently, the Bearer token model shifts defensive focus to:

- Preventing XSS via context-aware encoding, safe HTML handling, and sanitizing untrusted content.
- **Content Security Policy (CSP)** restricting script sources and dangerous execution paths, deployed and tested appropriately for the application.
- Protecting access tokens with short lifetimes, least privilege, and refresh token controls.
- HTTPS, **HSTS**, security headers, dependency updates, authorization, and monitoring for leaked tokens.

Do not equate "does not need a CSRF token" with "the application is already secure."

## 3. Four Conditions Before Omitting CSRF Checks for an API

Confirm **all** of the following conditions simultaneously:

1. **The endpoint authenticates exclusively via the Bearer header.** The backend does not accept **JSESSIONID**, access token cookies, cached HTTP Basic, or browser-sent client certificates as alternatives.
2. **Tokens are never attached automatically by the browser.** Client code must explicitly obtain the token and send **Authorization: Bearer ...**; forms, redirects, and cross-origin requests do not carry it automatically.
3. **The CSRF exemption scope is tightly bounded.** Apply it only to Bearer-only chains or endpoints, avoiding disabling protection across the whole application if the same system also has web logins using session cookies.
4. **Auxiliary flows have been evaluated separately.** Login, logout, refresh, token rotation, federated login, admin endpoints, WebSocket handshakes, or hybrid auth paths may involve browser-managed credentials.

A practical way to audit is to build a table:

| Route | Credentials accepted by server | State-changing request? | Needs CSRF protection? |
| --- | --- | --- | --- |
| **POST /api/orders** | Only **Authorization: Bearer** | Yes | Usually no, if all four conditions hold |
| **PATCH /api/profile** | Bearer **or** session cookie | Yes | **Yes** for the cookie path; design policy per chain accordingly |
| **POST /auth/refresh** | Refresh token in **HttpOnly** cookie | May rotate credentials and update state | Must analyze CSRF; mitigations depend on architecture, never exempt just because the response is JSON |
| **POST /logout** | Session cookie | Yes | **Yes** |
| **GET /api/products** | Bearer or public | No (if GET semantics are respected) | Typically no |
| **POST /api/internal/reindex** | Only Bearer from internal service | Yes | Not traditional browser CSRF; requires strong authentication and authorization |

**SessionCreationPolicy.STATELESS** does not prove on its own that an API is immune to CSRF. A backend using JWT **in a cookie** can be stateless with respect to session storage while still being vulnerable to CSRF because the browser sends cookies automatically. Conversely, you do not have to disable CSRF just because an API uses JSON; the deciding factor is the credential mechanism.

## 4. Building Bearer Token Calls from an SPA

### 4.1. Intentionally Attaching the Access Token

The following example assumes the SPA has obtained an access token through an appropriate authentication flow (such as OAuth 2.0 Authorization Code with PKCE for public clients):

~~~javascript
// Simple example: token is managed in application memory.
let accessToken = null;

function setAccessToken(nextToken) {
  accessToken = nextToken;
}

async function apiRequest(path, { method = "GET", body } = {}) {
  if (!accessToken) {
    throw new Error("User must sign in");
  }

  const response = await fetch("https://api.example.com" + path, {
    method,
    // Only use if the API is genuinely Bearer-only, with no auth cookies.
    credentials: "omit",
    cache: "no-store",
    headers: {
      Authorization: "Bearer " + accessToken,
      ...(body === undefined ? {} : { "Content-Type": "application/json" })
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) })
  });

  if (response.status === 401) {
    // Discard expired credentials; the token renewal flow must be designed separately.
    setAccessToken(null);
    throw new Error("Access token missing, invalid or expired");
  }
  if (response.status === 403) {
    throw new Error("Permission denied");
  }
  if (!response.ok) {
    throw new Error("API request failed: " + response.status);
  }
  return response.status === 204 ? null : response.json();
}

// Call JSON API with a Bearer token.
const order = await apiRequest("/api/orders", {
  method: "POST",
  body: { sku: "P100", quantity: 1 }
});
~~~

In this model:

- **Authorization** is added by JavaScript to each request; there is no separate CSRF header for Bearer-only routes.
- **credentials: "omit"** prevents sending browser cookies with the request and helps verify the Bearer-only property. The Bearer header is set explicitly in code.
- Tokens are only sent to trusted APIs; never concatenate arbitrary user-supplied URLs into a path that sends Authorization.
- HTTP **401** usually indicates missing or invalid authentication; **403** usually indicates an authenticated identity lacking permissions. However, error handlers and application policies can create exceptions; diagnose according to the actual filter chain.
- The example above does not implement the full OAuth mechanism: real applications must handle lifecycle, timeouts, refresh, and safe token revocation instead of retrying infinitely.

### 4.2. Where Should the Token Be Stored?

| Access token storage | Advantages | Risks and considerations |
| --- | --- | --- |
| **JavaScript memory** | Not persisted across reloads; reduces long-term token exposure | Same-origin XSS can call APIs or grab the active token; reloads need a suitable login/renewal mechanism |
| **sessionStorage** | Usually lives only for the tab/session lifecycle of the origin | Readable by same-origin JavaScript, including scripts injected via XSS |
| **localStorage** | Persists across reloads and browser restarts | Readable by XSS; tokens linger longer and need an explicit cleanup strategy |
| **HttpOnly cookie** | JavaScript cannot directly read the value | Browser automatically sends cookies when policy allows; APIs authenticating from cookies have a CSRF surface |

No storage choice solves all risks on its own. Script trustworthiness, CSP, permissions, token lifetime, refresh mechanisms, and leak detection all matter.

**Refresh tokens in HttpOnly cookies** are often used to prevent JavaScript from directly reading the refresh token. However, if the refresh endpoint relies on that cookie, it becomes part of a browser-managed credentials model and must be evaluated for CSRF separately. Depending on endpoint behavior, it may require a CSRF token, Origin/Fetch Metadata checks, SameSite policy, and strict CORS controls. Never relax CORS to allow all origins just so the SPA can hit the refresh endpoint.

### 4.3. Tokens Can Be JWT or Opaque Tokens

A Resource Server API can accept:

- **JWT**: verify signature, valid algorithm, issuer, expiration, and required claims; check **audience** per application configuration and map scopes/roles to authorities.
- **Opaque token**: call introspection or an equivalent verification mechanism against the authorization server, then check validity and permissions.

**Bearer** describes how the token is presented in HTTP, not a mandatory JWT format. Do not accept a token merely because a string has three dot-separated segments; always verify the token using a trusted mechanism.

## 5. Configuring Spring Security Servlet for a Bearer-Only API

This example places **/api/** requests into a dedicated **SecurityFilterChain** that only accepts JWT Bearer tokens. Web requests outside that scope continue using standard session and CSRF protection.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .cors(Customizer.withDefaults())
            // Only when /api/** genuinely does not use cookies/browser-managed auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserUi(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

Points to understand before using this:

1. **securityMatcher("/api/**")** limits the chain's scope. Spring Security picks the first matching chain; ordering via **@Order** is critical.
2. **oauth2ResourceServer(...jwt(...))** configures the resource server to validate JWT Bearer tokens. You must configure the key/issuer source and Resource Server dependency appropriately for your app; this example only illustrates SecurityFilterChain.
3. **SessionCreationPolicy.STATELESS** avoids using **HttpSession** to store and retrieve **SecurityContext** for the API chain. It does not replace verifying that the API does not accept cookies in another authentication mechanism.
4. **csrf(AbstractHttpConfigurer::disable)** is applied **only** to the Bearer API chain. The web chain keeps **CSRF** for forms/session cookies.
5. **401** when a request is unauthenticated; **403** when the token is valid but lacks permissions. If the API still accepts session cookies elsewhere on the same path, fix the chain design and the corresponding AuthenticationProvider/Filter.

In an application with **only** a Bearer-only Resource Server API, you may not need the **browserUi** chain. Conversely, when the application also has cookie-based authentication paths, do not copy the API's CSRF-disabling configuration into the web chain.

### 5.1. CORS When the SPA and API Are Cross-Origin

For example, the SPA runs at **https://app.example.com** and the API at **https://api.example.com**. A cross-origin Fetch with a Bearer header typically triggers a preflight; the API must declare the exact allowed origin and headers:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource apiCorsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    config.setAllowedHeaders(List.of("Authorization", "Content-Type"));
    // No need to send cookies with a Bearer-only API.
    config.setAllowCredentials(false);

    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

With **.cors(Customizer.withDefaults())** in the Servlet chain and a **CorsConfigurationSource** bean, preflight requests can be handled before authentication. **Authorization** is not a simple-request header, so the CORS allowlist must explicitly include it.

**CORS does not validate Bearer tokens.** Even when the Origin is not in the allowlist and the browser blocks JavaScript from reading the response, the API must still authenticate every request server-side. Many APIs also serve server-to-server or mobile clients that are not bound by browser restrictions.

Note that **Access-Control-Allow-Credentials** does not need to be enabled just because a request contains an Authorization header explicitly set by the application. If the API is designed not to use cookies, setting **credentials: "omit"** on the client alongside **setAllowCredentials(false)** on the server establishes a clear contract.

### 5.2. What Should a JWT Resource Server Verify?

Beyond signature and expiration, check the token trust configuration:

- **issuer** must match the expected issuer; never choose a verification key dynamically from untrusted token parameters.
- **audience** must match the API being called; do not accept tokens issued for another system as access tokens for your API.
- **scope/authority** must match the operation, such as requiring an order-write permission to call **POST /api/orders**.
- Expired, revoked, or invalid tokens must be rejected; if using opaque tokens, verify introspection and appropriate caching policies.
- Never place access tokens in query strings, shared URLs, logs, analytics, or error messages.

The **HTTP firewall**, security headers, HTTPS/HSTS, and session controls remain essential defense layers even when a Bearer-only chain does not require CSRF tokens under its assumptions.

## 6. Configuring Spring Security WebFlux/Reactive

The idea is similar to Servlet, except the API uses **SecurityWebFilterChain** and **ServerHttpSecurity**. Example separating a Bearer JWT API from a cookie/session-based UI:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
            // Omit CSRF tokens only for JWT Bearer-only APIs.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserUi(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

In WebFlux, you must configure **Reactive CORS** separately when the SPA is cross-origin, using a configuration compatible with **CorsWebFilter** or Spring Security WebFlux's CORS integration. Ensure preflight requests are handled before the authentication filter demands a Bearer token. Do not confuse Servlet's **org.springframework.web.cors.UrlBasedCorsConfigurationSource** with Reactive's **org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource**.

If the WebFlux API authenticates using a **WebSession** cookie or a JWT inside a cookie, do not copy the CSRF-disabling configuration above verbatim. Keep CSRF protection enabled and use **ServerCsrfTokenRepository**, appropriate request handlers, and an SPA token-delivery mechanism.

## 7. Why Shouldn't CSRF Be Disabled Application-Wide?

A system often has multiple authentication styles:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Path and security chain"}
    B -->|"/api/**"| C["Bearer-only API"]
    B -->|"/login, /ui/**, /auth/refresh"| D["Browser/session flows"]
    C --> E["Authorization: Bearer"]
    E --> F{"Valid token and sufficient permissions?"}
    F -->|No| G["401 or 403"]
    F -->|Yes| H["Process API"]
    D --> I{"Cookie/browser credentials?"}
    I -->|Yes| J["Check CSRF on state change"]
    J --> K["Authenticate + authorize + process"]
~~~

The diagram illustrates a design principle, not a rule that every **/auth/refresh** endpoint must use the exact same CSRF algorithm. You must evaluate what action the refresh endpoint performs, when the cookie is sent, and under what conditions an external website could trigger it.

Common implementation mistakes include:

- Adding **.csrf(disable)** to the single default application-wide chain and adding form login/sessions later.
- Having the SPA send a Bearer header while the backend still keeps a filter authenticating from **JSESSIONID** or a JWT cookie for "backward compatibility."
- Sharing **/api/** paths between Bearer and session authentication without an explicit CSRF design for each case.
- Switching an API to stateless while still relying on a refresh cookie without evaluating login, logout, rotation, and auxiliary endpoints.
- Allowing **CORS for all origins** and cookies/credentials under the assumption that "the API already has Bearer tokens."

When two authentication mechanisms exist for the same endpoint, only omit CSRF if you have proven that cookie-bearing requests sent by a browser **cannot** bypass protection and execute the action. In many applications, a cleaner design is to separate chains/endpoints cleanly by authentication method.

## 8. Testing Spring Security Servlet with MockMvc

Assume the API exposes **POST /api/orders** with the Bearer-only chain above. Using **spring-security-test**, you can simulate a user carrying a valid JWT:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BearerOnlyApiTests {
    @Autowired MockMvc mockMvc;

    @Test
    void rejectsMissingBearer() throws Exception {
        mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void acceptsJwtWithoutCsrfHeader() throws Exception {
        mockMvc.perform(post("/api/orders")
                .with(jwt())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            // When the actual controller and permissions allow creating an order:
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

**Note on testing:** **jwt()** is a test helper that populates a mock authentication in the security context; it **does not** verify signatures, public keys, issuer, audience, expiry, or actual Bearer header parsing. Add integration tests with real valid/invalid **Authorization: Bearer <token>** requests and the corresponding decoder or authorization server. The **2xx** expectation only holds if the sample endpoint exists and business rules accept the payload.

This test verifies the property "authenticated Bearer-only requests are not required to supply a CSRF token." Do not generalize it into allowing any POST request in the system to omit CSRF.

## 9. Reactive Testing with WebTestClient

In Spring WebFlux, **spring-security-test** provides **mockJwt()**:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

// webTestClient configured with Spring Security, and /api/orders exists.
webTestClient.post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isUnauthorized();

webTestClient.mutateWith(mockJwt())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

These snippets are illustrative test bodies; when placing them in a test class, declare **WebTestClient**, import **java.util.Map**, and initialize the corresponding handler/controller. Like MockMvc's **jwt()**, **mockJwt()** mocks authentication state; thorough testing still requires a real decoder/JWT.

### 9.1. Defense Testing Matrix

| Test | Expected Behavior in a Bearer-Only API |
| --- | --- |
| JSON POST with no cookie, no Bearer, no CSRF token | **401**, no data changes |
| POST with an old session cookie but no Bearer | **401**, no data changes; confirms no cookie fallback |
| POST with a forged, expired, or bad-signature Bearer token | **401**, no data changes |
| POST with a valid Bearer, no CSRF header | Passes authentication and is not blocked by CSRF; still subject to authorization and validation |
| POST with a valid Bearer but missing scope/permission | **403** or appropriate denial status, no data changes |
| POST from a JavaScript origin not allowed by CORS | Browser does not send the actual request when preflight fails; API must still enforce server-side auth |
| POST from a non-browser client with a valid Bearer | Not governed by CORS; server-side authentication/authorization is mandatory |
| POST to a session-cookie endpoint of the app, missing CSRF token | Blocked according to the **browserUi** chain configuration |
| Cookie-based refresh/login/logout | Test CSRF and session/credential lifecycle per endpoint model |

When testing with DevTools, inspect the **Network** tab to distinguish **OPTIONS preflight**, actual requests, the **Authorization** header, cookies, **401/403** statuses, CORS responses, and whether data was modified.

### 9.2. Test Confirming No Cookie Fallback Exists

A particularly useful test is:

1. Log in through the UI to obtain a valid **JSESSIONID** cookie.
2. Call **POST /api/orders** with that cookie but **without** sending **Authorization: Bearer**.
3. Verify the API returns **401** and does not create an order.
4. Call again with a valid Bearer token; verify the request is processed according to its permissions, regardless of whether the cookie is present.

If step 3 succeeds, the assumption that "the API only uses Bearer tokens" is false; adjust the configuration before accepting any CSRF exemption.

## 10. Diagnosing Common Errors

### “I disabled CSRF, why does POST still return 403?”

A **403** can originate from **authorization**, missing scopes/authorities, business policies, or another security filter. Check which chain actually matched the request, the authenticated principal, scope mappings, and Spring Security logs. When a Bearer token is missing, a standard Resource Server returns **401**, not a CSRF error.

### “POST includes a Bearer header, yet the browser reports a CORS error”

If the SPA and API are on different origins, the Authorization header normally triggers an **OPTIONS preflight**. Verify the server allows the **Origin**, includes **Authorization** in **Access-Control-Allow-Headers**, and permits the HTTP method. Ensure preflight is handled before the authentication layer; do not require a Bearer token for browser preflight requests.

### “Why does fetch with a valid token still get 401?”

Check whether a proxy/API gateway strips the header, whether the token expired, whether issuer/audience match, whether the Resource Server validates JWT or opaque tokens, clock skew, and endpoint permissions. A CORS failure can also prevent JS from reading the response, though that is a different symptom from an actual **401** response.

### “The SPA sends Bearer, yet the server still creates JSESSIONID”

The cookie may be created by another component (controller, Spring MVC, form login, session/request cache). Having a **JSESSIONID** alone does not prove the API uses cookies for authentication, though it warrants inspection. Run cookie-only and Bearer-only tests to confirm which mechanism actually authorizes operations.

### “If I store the access token in localStorage, is it safe from CSRF?”

If the server only accepts a Bearer header explicitly added by JS, storing it in localStorage does not make the browser auto-attach a Bearer header to forged requests. However, a token in localStorage **can be read by malicious same-origin JavaScript**. That is an **XSS and token management** problem—serious, though distinct from traditional CSRF.

### “Refresh token in a cookie, access token in Authorization: can we disable CSRF everywhere?”

No. APIs that only accept access tokens via headers can follow a Bearer-only policy, whereas **/auth/refresh**, login, logout, and cookie-reading routes must be evaluated individually. Pay special attention to refresh token rotation, SameSite cookie controls, CSRF tokens or Origin/Fetch Metadata checks, and CORS.

### “Do HTTP firewall, CSP, and HSTS replace CSRF?”

No. **HTTP firewall** normalizes/rejects requests with dangerous characteristics; **CSP** helps reduce XSS risk; **HSTS** forces browsers to use HTTPS when eligible; **CORS** governs cross-origin access. These are defense layers with distinct goals and do not verify that a user intentionally initiated a cookie-authenticated request.

## 11. Case Studies

**Scenario A:** An SPA stores a JWT in memory and calls **POST /api/payment** with an **Authorization: Bearer** header; the API uses a JWT Resource Server and accepts neither cookies nor Basic auth. A malicious site submits a form POST without Bearer.  
**Assessment:** This is not a viable CSRF path when the server only accepts Bearer tokens. The request must be rejected as unauthenticated. Prioritize token validation, payment authorization, XSS prevention, and CORS checks.

**Scenario B:** The SPA still sends a Bearer header, but the backend has a filter that reads a JWT from an **AUTH_TOKEN** cookie if Authorization is absent.  
**Assessment:** The Bearer-only condition no longer holds. The browser can automatically send the matching cookie on malicious requests. You must either evaluate and apply CSRF protection for the cookie path or remove cookie authentication from the API.

**Scenario C:** The access token lives in memory and the refresh token in an HttpOnly cookie. The **POST /auth/refresh** route rotates the refresh token and returns a new access token as JSON.  
**Assessment:** Bearer-only routes may not need CSRF tokens, but **/auth/refresh** must be analyzed independently because it uses a cookie and can alter authentication state. Control origin, cookies, token rotation, and third-party request impact.

**Scenario D:** An API only accepts Bearer tokens, but an untrusted script is loaded from a CDN and runs on the SPA's origin.  
**Assessment:** That script can perform actions with the SPA's privileges or steal tokens accessible to JavaScript. This is an **XSS/supply-chain script** problem, which is not solved by enabling CSRF tokens on a Bearer-only API; enforce CSP, script governance, and minimal token privileges.

## 12. Key Principles to Remember

1. **A Bearer header explicitly sent by JavaScript** is fundamentally different from **a cookie automatically sent by the browser**. This distinction is the foundation for evaluating CSRF.
2. **A Bearer-only API** can generally omit CSRF token requirements if the server does not accept browser-managed credentials as an alternative auth path.
3. **A JWT** can reside in a header or a cookie; being a JWT does not by itself determine whether CSRF applies.
4. **Separate security chains** for Bearer-only APIs and browser/session flows when an application has both; keep CSRF enabled on cookie-authenticated routes.
5. **CORS/preflight** helps govern cross-origin calls in browsers, but does not replace token validation and authorization.
6. **XSS prevention, token storage controls, CSP, HTTPS/HSTS, and scoping** remain critical even when an API does not need CSRF tokens.
7. **Test actual behavior**: cookie-only must fail on a Bearer-only API; valid Bearer requires no CSRF header; missing/invalid tokens and insufficient permissions must be blocked.

The decision to enable or disable CSRF in Spring Security must stem from **how requests are authenticated and whether the browser can attach credentials automatically**, not from whether the API uses REST/JSON or the name of the Authorization field.
