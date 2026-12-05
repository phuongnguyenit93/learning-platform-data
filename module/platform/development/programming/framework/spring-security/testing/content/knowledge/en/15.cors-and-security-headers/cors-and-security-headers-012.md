# Distinguishing Browser Response-Reading Permission from Server-Side API Access Control

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection using spring-security-test on Servlet and Reactive applications.

## 1. Which Question Does CORS Answer?

A web page at `https://attacker.example` can attempt to send a request to a banking API at `https://api.example.vn`. The browser may send that request, yet the Same-Origin Policy normally prevents the attacker page's JavaScript from reading responses from another origin. CORS is the mechanism the server uses to declare which origins the browser may allow to read responses.

What must be distinguished:

- **Response-reading permission:** whether the browser allows JavaScript from an origin to access the response status, headers, and body.
- **API calling permission:** whether the server accepts the request, authenticates the caller, checks authorization, and performs the action.

These are two separate decisions. CORS primarily controls whether the browser shares the response with JavaScript code. Authentication and authorization protect the API on the server side. CSRF protection defends requests that can automatically carry browser credentials, especially session cookies.

For example, a malicious page submits an HTML form POST request to an endpoint that changes a shipping address. Because it is a simple request, the browser can send the actual request to the server without a preflight. The server might execute the change if a valid session cookie is present and the endpoint lacks proper CSRF/authorization checks. Afterward, the browser blocks the malicious page's JavaScript from reading the response because the origin is not permitted by CORS. **Being unable to read the response does not mean the server did not execute the action.**

In the **SPRING_SECURITY_TESTING** module, this lesson helps you test each layer independently: CORS decides whether the browser can read the response; authentication, authorization, and CSRF decide whether the server accepts the request and permits the action.

After this lesson, you will be able to:

1. Distinguish browser access control from API authentication/authorization.
2. Explain why a simple request can reach the server even when JavaScript cannot read the response.
3. Understand the role and limits of preflight.
4. Configure CORS alongside endpoint protection rules in Spring Security Servlet and Reactive.
5. Write tests proving CORS does not replace authentication, authorization, or CSRF.

## 2. Two Independent Questions in a Single Request

View a cross-origin request as two decision stages:

~~~mermaid
flowchart TD
    A["JavaScript at origin A calls API at origin B"] --> B["Browser sends request or preflight"]
    B --> C["Server receives HTTP request"]
    C --> D["CORS policy evaluates Origin / preflight"]
    D --> E["Authentication: who is the caller?"]
    E --> F["Authorization: what may the caller do?"]
    F --> G["CSRF and business rules if applicable"]
    G --> H["Server produces response"]
    H --> I["Browser checks CORS response headers"]
    I -->|Shared| J["JavaScript reads response"]
    I -->|Not shared| K["JavaScript receives CORS error"]
~~~

The diagram depicts only the conceptual decisions. In Spring, the CORS filter typically runs early to handle preflights and write headers; authentication, authorization, and CSRF execute at their respective positions in the security filter chain. The browser checks the response after the server has processed the request.

Two questions must be answered separately:

| Question | Deciding component | Example |
| --- | --- | --- |
| Does the browser let JavaScript read the response? | Same-Origin Policy and browser CORS enforcement | Does ACAO match the calling page's origin? |
| Does the server accept the request? | Authentication, authorization, CSRF, validation, and business rules | Is the user logged in and authorized to modify the order? |

A response can be produced successfully by the server while the browser forbids JavaScript from reading it. Conversely, the browser can let JavaScript read a 401 or 403 response because CORS headers are valid. CORS neither turns a 401 into a 200 nor grants permissions to the caller.

## 3. The Browser Can Send a Request Without Letting JavaScript Read the Response

### 3.1. Simple requests require no preflight

Some cross-origin requests do not trigger a preflight. Common examples include:

- GET or HEAD with CORS-safelisted request headers.
- POST using a safelisted content type such as application/x-www-form-urlencoded, multipart/form-data, or text/plain, along with headers meeting specification criteria.

Example of an HTML form submitting data:

~~~html
<form action="https://api.example.vn/account/email" method="post">
  <input name="email" value="attacker-controlled@example.test">
  <button type="submit">Submit</button>
</form>
~~~

The browser can send POST to the server without an OPTIONS preflight. CORS is still evaluated on the response to decide whether JavaScript may read data; form navigation does not even need JavaScript to read the response for the request to be sent.

If the server relies on the assumption "an unknown origin cannot send requests", the endpoint can be vulnerable to CSRF. With session cookies, the browser may attach cookies automatically if cookie attributes and browser policies permit. The server must verify the CSRF token and user permissions before mutating state.

### 3.2. JavaScript can receive a CORS error after the server already processed the request

Suppose a malicious frontend sends a simple request:

~~~javascript
try {
  const response = await fetch(
    "https://api.example.vn/account/email",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded"
      },
      body: "email=attacker-controlled%40example.test",
      credentials: "include"
    }
  );

  console.log(await response.text());
} catch (error) {
  console.error("Browser blocked reading response:", error);
}
~~~

If the server does not allow this origin to read responses, Fetch can reject with a CORS error. However, that alone does not prove the server never received the POST. If the endpoint lacks CSRF protection and the session cookie was sent, the action may already have taken place.

The right approach is protecting endpoints on the server side:

- Require appropriate authentication.
- Check authorization for the exact resource and action.
- Enforce CSRF protection when using cookies/sessions or automatically attached browser credentials.
- Validate inputs and business invariants.
- Use CORS to limit which frontends may read responses.

### 3.3. no-cors is not a way to bypass CORS

Fetch mode `no-cors` does not disable the Same-Origin Policy. The browser restricts which methods/headers may be sent and returns an opaque response whose status, headers, and body JavaScript cannot read like a normal response.

Do not use no-cors to "fix" CORS errors. It grants no response-reading permission and does not replace authorization.

## 4. Preflight Restricts Sending the Actual Request in Some Cases

### 4.1. When does the browser send a preflight?

A request requires a preflight when its method, request headers, or content type fall outside the specification's CORS-safelisted set. For example, Fetch sending JSON with an Authorization header:

~~~javascript
const response = await fetch("https://api.example.vn/transfers", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer " + accessToken
  },
  body: JSON.stringify({ destination: "account-123", amount: 25 }),
  credentials: "omit"
});
~~~

The browser typically sends OPTIONS first:

~~~http
OPTIONS /transfers HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Preflight asks the server whether the origin, method, and intended request headers are permitted. If preflight is denied, the browser does not send the actual POST in that Fetch flow.

### 4.2. Preflight does not authenticate the user

Preflights normally do not carry the actual request's session cookie or bearer token. Therefore, CORS configuration must handle OPTIONS before filters requiring a logged-in user. Valid preflights are answered by the CORS filter; the subsequent actual request must still pass authentication, authorization, and CSRF if applicable.

Do not require users to log in merely to answer a preflight's CORS question. At the same time, do not use a permitAll rule for OPTIONS as the sole way to "enable CORS": an authorization rule does not generate ACAO, Allow-Methods, or Allow-Headers.

### 4.3. A failed preflight is not an API protection mechanism

When preflight is rejected, the browser skips sending the actual request during that Fetch call. That restriction is enforced by the browser. Non-browser clients such as curl, Postman, mobile apps, or backend services can call the API directly without running the preflight algorithm.

Even a request from a malicious website can be a simple request sent before the browser checks the response. Therefore, never rely on preflight to stop callers from executing actions on the server.

## 5. Authentication, Authorization, and CSRF Protect the API

### 5.1. Authentication: establishing identity

Authentication answers who the caller is. For example:

- A valid session cookie identifies a logged-in session.
- A bearer access token is verified for signature, issuer, audience, expiry, and required claims.
- HTTP Basic verifies credentials per the configured mechanism.

CORS verifies no credentials whatsoever. An allowlisted origin can still send a request without a token and receive 401. A non-browser client can send a valid token even though it belongs to no frontend origin.

### 5.2. Authorization: checking permission per action

After authentication, the server must check whether the user has permission to read or modify a specific resource. For example, a user may read their own profile but must not transfer funds from someone else's account.

Never use origin as a role or identity. The Origin header indicates the origin context from which a browser sent a request; non-browser clients can forge or omit that header freely. Authorization decisions must rely on principals, authorities, resource ownership, and business rules.

### 5.3. CSRF: protecting automatically attached browser credentials

When an application uses session cookies, the browser may attach cookies automatically to matching requests. Another website can cause the browser to send requests via forms or certain simple requests. If the server checks only the session without checking CSRF, forged requests can modify data under the user's identity.

CSRF protection requires proof that an external website cannot validly fabricate, typically a token tied to the session/request. In Spring Security, CSRF protection is enabled by default in standard setups; keep it enabled when using cookies/sessions and test both valid and missing/invalid tokens.

SameSite cookies provide a risk-mitigation layer, yet should not be treated as a universal replacement for CSRF protection. Behavior depends on SameSite mode, site relationships, browsers, and application flows.

For APIs using only bearer tokens explicitly attached by JavaScript in the Authorization header and not relying on automatic browser credentials, the CSRF model may differ. Disable CSRF only after clearly confirming how credentials are stored and sent, which endpoints may receive cookies, and that no ambient authentication path remains active.

## 6. CORS and API Authorization in Spring Security Servlet

The example below lets a specific frontend read responses while protecting the API with authentication and authorities. CSRF remains in the configuration because the example assumes the application may use sessions/cookies.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletApiSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http,
            CorsConfigurationSource cors) throws Exception {
        return http
            .cors(config -> config.configurationSource(cors))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/profile").authenticated()
                .requestMatchers(HttpMethod.POST, "/api/transfers")
                    .hasAuthority("transfer:write")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The configuration expresses two distinct policies:

- CORS permits browser origin `https://app.example.vn` to read responses for qualifying requests.
- Authorization requires identity for GET profile and authority `transfer:write` for POST transfer.

An allowlisted origin does not automatically acquire authorities. Unauthenticated users still receive 401; authenticated users lacking authority still receive 403. CORS headers can appear on those error responses so the frontend is permitted to read them.

If the application uses only bearer tokens without cookies/sessions, design the CSRF policy around the real authentication model. Never disable CSRF merely because endpoints share an /api prefix or because requests use CORS.

## 7. Equivalent Configuration in Spring Security Reactive

With WebFlux, configure CORS via reactive CorsConfigurationSource and integrate into ServerHttpSecurity:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-XSRF-TOKEN"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http, CorsConfigurationSource cors) {
        return http
            .cors(config -> config.configurationSource(cors))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/profile").authenticated()
                .pathMatchers(HttpMethod.POST, "/api/transfers")
                    .hasAuthority("transfer:write")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

This is an illustrative configuration for WebFlux. Check the DSL API for your project's Spring Security version. CORS and authorization remain two separate policies: configuring CORS does not grant authorities, and security rules still decide whether a request may execute.

## 8. MockMvc: Verifying Two Separate Decisions

MockMvc can test both the CORS filter and the security filter chain when built from the application context with filters enabled. The examples below assume endpoints exist matching the Servlet configuration.

### 8.1. Valid origin while unauthenticated still receives 401

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsAndAuthorizationTests {

    @Autowired
    MockMvc mvc;

    private static final String ALLOWED_ORIGIN =
        "https://app.example.vn";

    @Test
    void allowedOriginDoesNotBypassAuthentication() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED_ORIGIN));
    }
}
~~~

This test shows CORS allows the origin to read the 401 response. It does not log the user in and does not grant access to the profile.

### 8.2. Authenticated user lacking authority still receives 403

~~~java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "reader", authorities = "profile:read")
void authenticatedUserWithoutTransferAuthorityIsForbidden()
        throws Exception {
    mvc.perform(post("/api/transfers")
            .with(csrf())
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .contentType("application/json")
            .content("{\"destination\":\"account-123\",\"amount\":25}"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED_ORIGIN));
}
~~~

The example assumes the endpoint requires authority `transfer:write` while the user only holds `profile:read`. A CSRF token is supplied so the test focuses on authorization. If the endpoint has other validation or business rules, test data must satisfy those prerequisites so the 403 result comes from the layer under test.

### 8.3. Only with valid authority and CSRF can the request succeed

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
@WithMockUser(username = "operator", authorities = "transfer:write")
void authorizedUserWithCsrfCanCallTransferEndpoint() throws Exception {
    mvc.perform(post("/api/transfers")
            .with(csrf())
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .contentType("application/json")
            .content("{\"destination\":\"account-123\",\"amount\":25}"))
        .andExpect(status().is2xxSuccessful())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED_ORIGIN));
}
~~~

This test requires an endpoint able to return success with the sample payload. `@WithMockUser` creates a SecurityContext for the test; it does not prove real session cookies or bearer tokens are sent by a browser.

### 8.4. Valid preflight does not require login

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;

@Test
void preflightIsHandledWithoutAuthenticatedUser() throws Exception {
    mvc.perform(options("/api/transfers")
            .header(HttpHeaders.ORIGIN, ALLOWED_ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-xsrf-token"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ALLOWED_ORIGIN))
        .andExpect(header().string(
            HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
            org.hamcrest.Matchers.containsString("POST")));
}
~~~

Preflight is handled by CORS before authentication. It does not prove an actual POST has permission to succeed; the actual request must still pass CSRF, authentication, authorization, and business validation.

### 8.5. Non-allowlisted origin receives no permission to read responses

~~~java
@Test
void disallowedOriginDoesNotReceiveCorsPermission() throws Exception {
    mvc.perform(get("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://attacker.example"))
        .andExpect(header().doesNotExist(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
}
~~~

With Spring's default CorsFilter configuration, CORS requests with an invalid origin are typically rejected before reaching the controller; the response contains no ACAO for that origin. This assertion tests Spring's CORS behavior. It is **not** an authorization test and does not prove a direct client cannot invoke the endpoint.

## 9. WebTestClient: Verifying CORS Grants No Authorities in Reactive

WebTestClient must be bound to the application context and SecurityWebFilterChain. Example testing a valid origin while the user is unauthenticated:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsAuthorizationTests {

    @Autowired
    WebTestClient client;

    @Test
    void allowedOriginStillNeedsAuthentication() {
        client.get().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn");
    }

    @Test
    void validPreflightDoesNotNeedUserAuthentication() {
        client.options().uri("/api/transfers")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-xsrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn");
    }

    @Test
    void disallowedOriginDoesNotReceiveAllowOrigin() {
        client.get().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://attacker.example")
            .exchange()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }
}
~~~

The 401 expectation assumes the application's entry point returns 401. If the application uses form login, you may receive a redirect; in that case assert the corresponding status/Location while still confirming ACAO on the response when the origin is valid.

Reactive authorization tests should use a mocked security context with explicit authorities and matching endpoints. Independently test requests lacking authority, requests lacking a CSRF token (if CSRF applies), and valid requests. Do not use a preflight test to conclude an endpoint is authorized to perform an action.

## 10. Which Clients Are Subject to CORS?

| Client | Browser enforces CORS? | Can call API directly? | Who protects the API? |
| --- | --- | --- | --- |
| Browser JavaScript Fetch/XHR | Yes | Yes, within browser limits | Server authentication, authorization, CSRF, and CORS response policy |
| HTML form/navigation | Does not use CORS to expose responses to JavaScript like Fetch | Can send cross-origin forms/navigations | Server authentication, authorization, CSRF |
| curl | No | Yes | Server authentication, authorization, network policy |
| Postman/Insomnia | Not per browser enforcement | Yes | Server authentication, authorization |
| Backend service | No | Yes | Credentials/service identity, authorization, network policy |
| Native mobile application | Typically does not apply browser CORS | Yes | Tokens/certificates, authentication, authorization |

An Origin header can appear in some non-browser requests, yet direct clients can set or omit that header at will. Never use Origin as a credential or proof of identity. If you need to restrict callers at the network layer, use firewalls, gateways, private networking, or mTLS per architecture; CORS does not replace those controls.

## 11. Common Misconceptions

**"CORS blocks other websites from calling the API."** CORS mainly controls whether browsers share responses with JavaScript. A simple request can still reach the server; non-browser clients do not enforce CORS.

**"Fetch reported a CORS error, so the server did nothing."** False. With a simple request, the server may have already processed it and caused side effects before the browser blocked JavaScript from reading the response.

**"Adding an origin to the allowlist grants access permission."** False. The allowlist only lets that origin's browser context read responses when CORS conditions match. Authentication and authorization must still be enforced.

**"OPTIONS preflight succeeded, so POST is authorized."** False. Preflight only tells the browser whether the request meets CORS policy. The actual POST still requires credentials, authorities, a CSRF token, and validation.

**"If the origin is not allowlisted, curl is blocked too."** False. curl does not enforce CORS. The server may process a direct request if authentication/authorization allow it and no other server layer rejects it.

**"Disable CSRF because CORS is configured."** False. CORS does not prevent every cross-site request from being sent. With session cookies, proper CSRF protection is still required.

**"Setting OPTIONS permitAll is enough."** False. You must configure CORS to return preflight headers. Authorization rules do not automatically generate CORS responses.

## 12. Suggested Test Matrix

| ID | Scenario | Server-side expectation | Browser-side expectation |
| --- | --- | --- | --- |
| AUTH-CORS-01 | Valid origin, unauthenticated | 401/redirect and valid ACAO | JavaScript can read the error response |
| AUTH-CORS-02 | Valid origin, user lacks authority | 403 and valid ACAO | JavaScript can read the 403 |
| AUTH-CORS-03 | Valid origin, user has sufficient authority | Request processed per business logic | JavaScript can read the response |
| AUTH-CORS-04 | Valid preflight, no user | OPTIONS handled by CORS | Browser sends actual request if preflight passes |
| AUTH-CORS-05 | Invalid preflight origin/method/headers | CORS denies, no matching ACAO granted | Browser does not send preflighted actual request |
| AUTH-CORS-06 | Cross-origin simple request | Server must enforce authz/CSRF itself; may receive request | JavaScript may be unable to read response |
| AUTH-CORS-07 | Session cookie and missing CSRF | POST rejected by CSRF | Browser may still send cookie per policy |
| AUTH-CORS-08 | curl client without Origin | Server decides via authn/authz | No browser CORS enforcement |
| AUTH-CORS-09 | Direct client setting Origin itself | Origin does not prove identity | No browser CORS enforcement |
| AUTH-CORS-10 | Authorized user with invalid payload | Rejected by validation/business rules | Browser reads error if CORS permits |

When testing, record three outcomes separately: whether the request reached the server, whether the server accepted the action, and whether the browser allowed JavaScript to read the response. These are three distinct observations.

## 13. Practice Exercise and Completion Criteria

An application has a frontend at `https://app.example.vn` and a transfer API at `/api/transfers`. The API only lets users with authority `transfer:write` perform POST. The application uses session cookies and CSRF protection.

Perform the following:

1. Configure CORS for the frontend origin, POST method, and required request headers.
2. Configure authorization requiring authentication and the transfer:write authority.
3. Keep CSRF protection enabled and define how the frontend obtains and sends the CSRF token.
4. Write MockMvc tests for a valid origin while unauthenticated (401), a user lacking authority (403), an authorized user missing CSRF (403), and an authorized user with valid CSRF.
5. Write a preflight test without user authentication; verify valid OPTIONS requests are handled.
6. Write a test for a non-allowlisted origin and verify no ACAO is emitted.
7. Use browser E2E to observe one cross-origin simple request and one request requiring preflight; record which requests are actually sent.
8. Use curl or another HTTP client to demonstrate the server must still enforce authentication/authorization even when the client does not enforce CORS.
9. Verify 401/403 responses include ACAO when the origin is permitted so the frontend can handle errors.

**Completion criteria:** you can explain that CORS controls browser permission to read responses, whereas server authentication/authorization decide whether a request is executed; you distinguish simple requests from preflights, and you have dedicated tests for read permission, identity, action authority, and CSRF.

**Key takeaway:** a response hidden from JavaScript by the browser does not mean the request never reached the server or the action did not happen. Protect APIs on the server side with authentication, authorization, CSRF, and business rules; use CORS to limit which origins browsers allow to share responses.
