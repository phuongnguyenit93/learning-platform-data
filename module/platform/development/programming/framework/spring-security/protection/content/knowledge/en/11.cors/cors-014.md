# Testing Allowed Origins, Blocked Origins, and Non-Browser Clients

## 1. Objective: proving three distinct behaviors

In the **CORS** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, seeing the frontend work is not enough to conclude that the CORS policy is right. A test suite must simultaneously prove:

1. **Allowed origin:** JavaScript from a trusted frontend can issue valid requests and read responses per CORS policy.
2. **Blocked origin:** an untrusted frontend is not granted browser permission to read responses; invalid preflights must be rejected.
3. **Non-browser clients:** `curl`, Postman, or a backend Java HTTP client **does not enforce the browser's Same-Origin Policy (SOP)**; the API must still protect data using authentication, authorization, CSRF where needed, and server-side policies.

A common testing mistake is running `curl -H "Origin: ..."`, seeing HTTP 200, and declaring "CORS is secure." `curl` merely observes HTTP responses; it does not decide whether JavaScript can read the body. Another mistake is testing only valid cases while skipping `Origin: null`, different ports, preflights with disallowed methods, and 401/403 responses.

This lesson walks through a testing workflow from **low-level HTTP → Spring Security Servlet/Reactive → real browser → gateway/CDN**, without conflating CORS with other module defenses such as CSRF, security headers, CSP, HSTS, HTTP firewall, and session protection.

### After this lesson, you will be able to

- Identify actual CORS requests, `OPTIONS` preflight requests, and ordinary HTTP requests carrying no `Origin`.
- Build a positive/negative origin matrix across scheme, host, port, path, method, request headers, and credentials.
- Use `curl` to inspect server response headers without misunderstanding SOP.
- Write `MockMvc` tests for Spring MVC + Spring Security Servlet and `WebTestClient` tests for WebFlux + Spring Security Reactive.
- Experiment with DevTools on **two different origins** to observe browser read rejection.
- Separate CORS errors from 401/403 authentication, CSRF, authorization, and cookie errors.
- Verify policies when APIs sit behind a reverse proxy/CDN or use multiple security chains.

The `example.com` and `example.org` hostnames in this document are illustrative domains; replace them with your real test environment.

## 2. Setting up an evaluable test scenario

Suppose there are three websites and one API:

| Role | URL | Trust level |
| --- | --- | --- |
| Official frontend | `https://app.example.com` | Permitted to call `/api/**` |
| Admin frontend | `https://admin.example.com` | Permitted to call admin routes only under a separate policy |
| Untrusted website | `https://evil.example.org` | Not in allowlist |
| Spring Security API | `https://api.example.com` | Receives and governs requests |

Test policy for `/api/**`:

~~~text
Allowed origin     = https://app.example.com
Allowed methods    = GET, POST, PUT
Allowed headers    = Content-Type, Authorization, X-CSRF-TOKEN
Exposed headers    = X-Request-Id
Allow credentials  = true
Preflight max age  = 600 seconds
API path           = /api/**
~~~

Points to keep in mind:

- **Origin** is the triple `scheme + host + port`, excluding path. `https://app.example.com:8443` differs from `https://app.example.com`.
- `Access-Control-Allow-Origin` does not authenticate users. The API only allows a frontend to read responses if the browser applies the corresponding rule.
- `/api/**` is an **API path** pattern, not a frontend origin pattern.
- When Fetch uses credentials mode `include`, ACAO must be a specific origin, never `*`; the server also needs `Access-Control-Allow-Credentials: true`.
- Never assume `https://admin.example.com` is permitted to call `/api/**`. CORS permissions must depend on the called endpoint's policy, not on "admin sounds trustworthy."

### 2.1. Minimum test case matrix

| ID | Request/Origin | Expected CORS behavior | What must be verified separately |
| --- | --- | --- | --- |
| P1 | `Origin: https://app.example.com`, `PUT` preflight with allowed headers | **Allow** | `OPTIONS` needs no actual-request session/token |
| P2 | App origin, actual `GET /api/me` | **Matching ACAO present** | API still authenticates user |
| N1 | `Origin: https://evil.example.org`, `PUT` preflight | **Reject** | Never issue ACAO to unfamiliar origin |
| N2 | `Origin: http://app.example.com` | **Reject** | Different scheme |
| N3 | `Origin: https://app.example.com:8443` | **Reject** | Different port |
| N4 | `Origin: https://app.example.com.evil.example.org` | **Reject** | Look-alike hostname does not match |
| N5 | `Origin: null` | **Reject** | Opaque origin not in allowlist |
| N6 | App origin, `DELETE` preflight | **Reject** | Method not in policy |
| N7 | App origin, `PUT` with `x-admin-override` | **Reject** | Header not allowed |
| N8 | App origin yet path has no CORS policy | No permission granted by `/api/**` policy | Never confuse path with origin |
| B1 | Browser on evil site sends non-preflighted request | JS denied reading response if CORS not granted | Request **may still reach server** |
| C1 | `curl` without `Origin` | Not a browser SOP/CORS test | API must still require authentication/authorization |
| C2 | `curl` sending spoofed `Origin` | Server may allow/reject under CORS | `Origin` header does not prove identity |
| S1 | App origin, actual `PUT` missing CSRF token | CORS may be valid | Server must reject action if CSRF is required |
| S2 | App origin, Alice accesses Bob's resource | CORS may be valid | Object/tenant authorization must reject |

A solid test suite records **input conditions**, **actual status/headers**, **whether the browser sent the actual request**, and **whether any business side effect occurred**.

## 3. Identifying preflight and actual requests

A page at `https://app.example.com` calls:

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

Because `PUT` and the related headers/values are outside the corresponding safelist conditions, the browser usually sends a preflight:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

If policy accepts, Spring can return:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Only afterward does the browser send the actual `PUT`, provided CORS and browser policies allow it. The actual request can carry cookies:

~~~http
PUT /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: SESSION=<session-cookie-if-allowed>
Content-Type: application/json
X-CSRF-TOKEN: <valid-csrf-token>

{"displayName":"Lan"}
~~~

In Spring Security, the actual `PUT` must still pass authentication, authorization, and CSRF per application design.

### 3.1. When is there no preflight?

A `GET` with no custom request headers can usually be sent directly:

~~~javascript
const res = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

**Not seeing `OPTIONS` does not mean CORS was skipped.** The browser still checks CORS on the actual response. In addition, an earlier preflight result may already be cached by the browser per `Access-Control-Max-Age`.

Never write tests that merely count `OPTIONS` calls without checking method, headers, cache, and the actual request.

### 3.2. How do responses from blocked origins behave?

There are two different possibilities:

1. **Preflight rejected**: the browser does not send the intended actual request after `OPTIONS` fails.
2. **Non-preflighted request**: the actual request can reach the API and be processed/rejected by the server; the browser still forbids JavaScript from reading the response without valid ACAO.

Spring's CORS processor can also reject invalid actual CORS requests directly on the server with HTTP 403; therefore, never assert that actual requests **always** reach the handler. What is guaranteed from the browser side is that JavaScript cannot read responses violating policy.

### 3.3. Do not confuse ordinary OPTIONS with CORS preflights

A request:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
~~~

without `Origin` and `Access-Control-Request-Method` is not a standard browser preflight. When testing Security filter ordering, send **all** headers simulating a preflight rather than just running `curl -X OPTIONS` and jumping to conclusions.

## 4. Sample configuration for Spring Security Servlet

Example using `CorsConfigurationSource` with an explicit allowlist:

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
class ServletCorsTestConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-CSRF-TOKEN"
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
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
~~~

In the configuration above:

- `http.cors(...)` ensures `OPTIONS` preflights are handled ahead of auth filters that could reject them for missing cookies/tokens.
- `CorsConfigurationSource` binds the policy to the `/api/**` URL path.
- `authenticated()` **is not replaced by CORS**; actual requests still need a valid identity.
- CSRF remains protected by Spring Security's default configuration and needs an appropriate token solution when using cookies/sessions for state-changing operations.
- No login/user store or complete business endpoints exist yet. This is a minimal configuration illustrating **CORS policy**.

To test an actual `GET` with a handler and principal, for example:

~~~java
import java.security.Principal;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountTestController {

    @GetMapping("/api/me")
    Map<String, String> me(Principal principal) {
        return Map.of("user", principal.getName());
    }
}
~~~

In tests with `spring-security-test`, you can mock principal `alice`. Real applications need complete authentication and data permission checks rather than relying on a demo controller for security.

## 5. Testing preflight with curl: allowed case

`curl` is useful for inspecting **HTTP responses returned by the backend/gateway**, though it has no browser SOP. The following command simulates a complete preflight:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

No need to add `Cookie` or `Authorization`: normal browser preflights do not carry actual-request credentials.

What to inspect on a permitted response:

| Check | Expectation |
| --- | --- |
| HTTP status | Typically 2xx with default CORS processor when valid |
| `Access-Control-Allow-Origin` | Exactly `https://app.example.com` |
| `Access-Control-Allow-Credentials` | `true` because the example enables credentials |
| `Access-Control-Allow-Methods` | Includes `PUT` |
| `Access-Control-Allow-Headers` | Permits `Content-Type`, `X-CSRF-TOKEN` |
| `Access-Control-Max-Age` | May be `600` per policy |
| `Vary` | Reflects request headers influencing the CORS response |
| Redirected to login? | **No**, if valid preflight was processed in the right order |

**Never check HTTP 200 alone.** A server can return `OPTIONS` 200 while omitting `Access-Control-Allow-Origin`; the browser still will not treat that as a successful preflight.

### 5.1. Testing ordinary GET

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com"
~~~

Without authentication credentials, the response may be 401/403 or a login redirect depending on the entry point. That **does not mean CORS is broken**. For allowed frontends, error responses may need appropriate ACAO so JavaScript can read the status.

To test a real API, supply a test account's credential per your deployment's auth mechanism (session cookie or valid bearer token). Never paste real tokens/session IDs into documentation, public logs, or commands saved in shell history.

### 5.2. CORS headers must appear on the actual response

Example authenticated user calling `GET`:

~~~http
GET /api/me HTTP/1.1
Origin: https://app.example.com
Cookie: SESSION=<valid-session>
~~~

Response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"user":"alice"}
~~~

This is the actual response. The browser can expose the body to JavaScript when Fetch/CORS/cookie conditions are all satisfied. A passing preflight test **does not replace** verifying headers on actual `GET`/`PUT` responses.

## 6. Testing rejected origins

### 6.1. Origin completely outside allowlist

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://evil.example.org" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type"
~~~

Spring's default CORS processor commonly returns:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: text/plain

Invalid CORS request
~~~

Status/body formatting may differ if a gateway or custom filter handles the request first. The **invariant requirement** is that preflights must never return CORS response headers granting permissions to untrusted origins.

### 6.2. Origin differs only by scheme

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: http://app.example.com" \
  -H "Access-Control-Request-Method: PUT"
~~~

`http://app.example.com` differs from `https://app.example.com`. Never add HTTP to a production allowlist merely because local testing does not use TLS.

### 6.3. Origin differs only by port

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com:8443" \
  -H "Access-Control-Request-Method: PUT"
~~~

Port is part of the origin. If the dev frontend runs at `http://localhost:5173`, put it in a dedicated **dev** policy rather than opening all ports/protocols in production.

### 6.4. Look-alike spoofed hostname

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com.evil.example.org" \
  -H "Access-Control-Request-Method: PUT"
~~~

This host is **not** `app.example.com`. Checks written as `origin.startsWith("https://app.example.com")` can fail here. Use Spring CORS matching with an explicit origin allowlist.

### 6.5. `null` Origin

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: null" \
  -H "Access-Control-Request-Method: PUT"
~~~

Certain sandboxed iframes, file URLs, or opaque origins emit `Origin: null`. Never permit `null` by default on private APIs just to fix a test setup. Run frontends on a controlled HTTP(S) origin.

### 6.6. Path outside policy

~~~bash
curl -i -X OPTIONS "https://api.example.com/admin/users" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST"
~~~

The example registers only `/api/**`. Consequently, preflight `/admin/users` has no matching CORS policy in this source. Another security chain or gateway may decide the response; inspect the **final response**, not just the API chain's configuration.

## 7. Testing rejected methods and request headers

A valid origin does not mean every CORS operation is permitted.

### 7.1. Rejected method

Policy allows only `GET`, `POST`, `PUT`. Test `DELETE`:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: DELETE"
~~~

Expected: no preflight permission granted for `DELETE`. If a browser actually attempts a preflighted `DELETE`, it will not send the actual `DELETE` after preflight fails.

### 7.2. Rejected request header

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-admin-override"
~~~

`X-Admin-Override` is not in `allowedHeaders`. The CORS processor must not permit this request merely because `Origin` is the trusted app.

### 7.3. Distinguishing allowedHeaders and exposedHeaders

~~~java
cors.setAllowedHeaders(List.of(
    "Content-Type", "Authorization", "X-CSRF-TOKEN"
));
cors.setExposedHeaders(List.of("X-Request-Id"));
~~~

- `allowedHeaders` affects **request headers** the browser wants to send in preflight.
- `exposedHeaders` affects **response headers** JavaScript may read after the actual request.

Testing `Access-Control-Expose-Headers: X-Request-Id` does not mean the actual response automatically contains `X-Request-Id`. A handler/middleware must actually emit that header.

### 7.4. Testing credentials against wildcards

With request:

~~~javascript
fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

the following response is **invalid for the browser to expose**:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

A test checking only that the server returns HTTP 200 will miss this bug. Assert ACAO equals the specific origin when Fetch credentials mode is `include`, and verify behavior in a browser.

## 8. Non-browser clients: what is tested and what is not?

`curl`, Postman, or a Java `WebClient` / `RestClient` service does not enforce browser SOP. They still send HTTP requests to the API without needing to "ask cross-origin read permission" under browser rules.

### 8.1. Calling without Origin

~~~bash
curl -i "https://api.example.com/api/me"
~~~

Without `Origin`, this request is normally not treated as a browser CORS request. The API still checks authentication/authorization. Without credentials, `/api/me` must be denied per security policy; the exact response may be 401, 403, or a login redirect depending on configured mechanisms.

### 8.2. Setting Origin manually does not make a client a trusted frontend

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.example.com"
~~~

`curl` can send this header itself. Never use `Origin` as proof that the user is an admin, logged in, or authorized on an account.

**Technical note:** a Spring `CorsFilter`/CORS processor can still **reject on the server** requests sending disallowed `Origin` headers, even from curl. Therefore, do not misinterpret "CORS is browser-enforced" to mean "Spring never returns 403 when curl sends Origin." What is unique to browsers is **enforcing response read permissions**. Non-browser HTTP clients omit that step.

### 8.3. Testing with real credentials

If the API is configured with bearer tokens, for example:

~~~bash
curl -i "https://api.example.com/api/me" \
  -H "Authorization: Bearer <test-access-token>"
~~~

Or with a test account's session cookie, pass cookies appropriately in your isolated environment. The token above is a **placeholder** only and will not work on the Security sample unless a resource server is configured.

Expected: an authorized client sees only the data permitted by authorization. Lacking `Origin` must never allow unauthenticated access to confidential data.

### 8.4. Why is this a critical security test?

CORS **is not an API firewall**. If a backend relies solely on "is Origin in the allowlist" to let callers read profiles, it breaks for HTTP clients that freely set or omit that header.

A private API requires:

- Reliable authentication.
- Authorization by endpoint, role/scope, ownership, and tenant.
- CSRF protection when accepting CSRF-susceptible browser-managed credentials.
- Rate limiting, auditing, and appropriate business controls.
- A dedicated CORS allowlist controlling **browser JavaScript response-read permissions**.

## 9. MockMvc: testing Servlet with both positive and negative cases

`MockMvc` executes requests through Spring MVC and the Spring Security filter chain when the test context is fully configured. Using `@SpringBootTest` and `@AutoConfigureMockMvc` is one integration-test option; `@WebMvcTest` suits slice tests yet requires importing exact Security/CORS configurations.

The following suite assumes section 4's `ServletCorsTestConfiguration`, the `GET /api/me` controller, and the `spring-security-test` dependency.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCorsOriginIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void preflightAllowsTrustedOriginWithoutCredentials() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://app.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void preflightRejectsUntrustedOrigin() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://evil.example.org")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void preflightRejectsWrongScheme() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "http://app.example.com")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void preflightRejectsWrongPort() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com:8443")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void preflightRejectsUnsupportedMethod() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "DELETE"))
            .andExpect(status().isForbidden());
    }

    @Test
    void preflightRejectsUnsupportedHeader() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-admin-override"))
            .andExpect(status().isForbidden());
    }

    @Test
    void actualGetIsReadableForTrustedOriginWhenAuthenticated()
            throws Exception {
        mvc.perform(get("/api/me")
                .with(user("alice"))
                .header("Origin", "https://app.example.com"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://app.example.com"))
            .andExpect(jsonPath("$.user").value("alice"));
    }

    @Test
    void nonBrowserStyleGetStillNeedsAuthentication() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().is4xxClientError());
    }

    @Test
    void noOriginWithAuthenticatedUserDoesNotNeedCorsHeaders()
            throws Exception {
        mvc.perform(get("/api/me")
                .with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(
                "Access-Control-Allow-Origin"));
    }
}
~~~

These assertions illustrate the behavior of Spring's **default CORS processor** and a hypothetical controller/security context; they have not been run against a live project. With custom gateways/filters, statuses may differ, yet the invariant remains: disallowed origins **receive no CORS permission**.

### 9.1. What is proven?

`preflightAllowsTrustedOriginWithoutCredentials` proves a valid `OPTIONS` needs no token/session for CORS to reply. `actualGetIsReadableForTrustedOriginWhenAuthenticated` verifies the actual response carries the exact ACAO and an authenticated user can read the endpoint.

The `Origin`-less test shows ordinary HTTP requests **still require authentication**. It is not a browser enforcing SOP; testing via MockMvc without `Origin` does not prove non-browser clients cannot send arbitrary HTTP requests.

### 9.2. Adding assertions for null Origin and look-alike hostnames

~~~java
@Test
void preflightRejectsOpaqueOrigin() throws Exception {
    mvc.perform(options("/api/profile")
            .header("Origin", "null")
            .header("Access-Control-Request-Method", "PUT"))
        .andExpect(status().isForbidden());
}

@Test
void preflightRejectsLookalikeHostname() throws Exception {
    mvc.perform(options("/api/profile")
            .header("Origin",
                "https://app.example.com.evil.example.org")
            .header("Access-Control-Request-Method", "PUT"))
        .andExpect(status().isForbidden());
}
~~~

These two tests belong in the same class or an equivalent integration class, preserving the static imports and `MockMvc` setup above.

## 10. Separating CORS tests from CSRF and authorization tests

A passing preflight does not mean the actual `PUT` is permitted. To prove server-side request protection, you need a write endpoint enforcing CSRF and business permissions.

### 10.1. Testing CSRF on the actual request

Once `PUT /api/profile` exists and the app uses Spring Security's CSRF protection:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.put;

// In another MockMvc integration test:

@Test
void authenticatedPutWithoutCsrfIsRejected() throws Exception {
    mvc.perform(put("/api/profile")
            .with(user("alice"))
            .header("Origin", "https://app.example.com")
            .contentType("application/json")
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isForbidden());
}
~~~

To test the valid flow, use `.with(csrf())` along with appropriate data and principal. Even then, still verify **authorization** and the handler, never treating a valid CSRF token as permission to modify arbitrary resources.

**Note:** `/api/profile` is a `PUT` endpoint that must be implemented in the project to also test successful business side effects; the missing-CSRF test can be rejected by Security before reaching any handler. This snippet illustrates the test only and does not assume the `PUT` endpoint exists in the `GET` controller shown earlier.

### 10.2. BOLA/IDOR: valid Origin must still be rejected

Suppose Alice owns account `1001`, while account `2002` belongs to Bob. An integration or service test must prove:

~~~text
Given: Alice authenticated; CSRF token valid.
When : Alice PUT /api/accounts/2002
       Origin: https://app.example.com
       X-CSRF-TOKEN: <valid-token>
Then : Server rejects request (e.g. 403).
And  : Bob's account 2002 remains unchanged.
~~~

The decisive check is **server-side ownership/tenant authorization**. A request from a CORS-trusted frontend can still carry an ID tampered with by a user or malicious script. Never treat `Origin` as proof of authorization.

### 10.3. Testing error responses with proper CORS

An actual `GET` missing login typically receives 401, 403, or a login redirect depending on the security entry point. If the `app.example.com` frontend is allowed to read the status, error responses need appropriate CORS headers when flowing through the CORS pipeline:

~~~http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"error":"unauthorized"}
~~~

Never assume every app returns 401 with JSON: when Spring Security configures form login, the response may be a redirect. Tests must match your real application's authentication entry point and assert **status + CORS headers** together.

## 11. WebFlux: Reactive source configuration and WebTestClient

`org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` uses `ServerWebExchange`, not `HttpServletRequest`. In Reactive, Security is configured via `ServerHttpSecurity` and `SecurityWebFilterChain`.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveCorsTestConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public/**").permitAll()
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

Minimal handler example for testing real responses on WebFlux:

~~~java
import java.security.Principal;
import java.util.Map;

import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReactiveAccountTestController {

    @GetMapping("/api/me")
    Mono<Map<String, String>> me(Mono<Principal> principal) {
        return principal.map(p -> Map.of("user", p.getName()));
    }
}
~~~

### 11.1. WebTestClient: positive and negative preflight

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.http.HttpHeaders.*;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsOriginIntegrationTest {

    @Autowired
    WebTestClient client;

    @Test
    void preflightAllowsTrustedOriginWithoutSession() {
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
    void preflightRejectsForeignOrigin() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://evil.example.org")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "PUT")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void preflightRejectsDelete() {
        client.options()
            .uri("/api/profile")
            .header(ORIGIN, "https://app.example.com")
            .header(ACCESS_CONTROL_REQUEST_METHOD, "DELETE")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void actualGetFromTrustedOriginContainsCorsHeaders() {
        client.mutateWith(mockUser("alice"))
            .get()
            .uri("/api/me")
            .header(ORIGIN, "https://app.example.com")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                ACCESS_CONTROL_ALLOW_ORIGIN, "https://app.example.com")
            .expectBody()
            .jsonPath("$.user").isEqualTo("alice");
    }

    @Test
    void noOriginDoesNotBypassAuthentication() {
        client.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().is4xxClientError();
    }
}
~~~

The test above illustrates Reactive Security configuration with the corresponding CORS source and handler; it requires `spring-security-test`, a complete context, and a compatible Spring Boot version. Assertions expecting 403 rely on the default CORS processor and have not been run on a live project.

### 11.2. Testing Reactive CSRF separately

When using session cookies and CSRF protection, add a test for an actual `PUT` with a mocked principal yet no CSRF token, expecting rejection:

~~~java
@Test
void authenticatedActualPutWithoutCsrfIsRejected() {
    client.mutateWith(mockUser("alice"))
        .put()
        .uri("/api/profile")
        .header(ORIGIN, "https://app.example.com")
        .bodyValue("{\"displayName\":\"Alice\"}")
        .exchange()
        .expectStatus().isForbidden();
}
~~~

When testing requests with valid CSRF, Spring Security Test offers corresponding Reactive CSRF mock helpers. Even with valid CSRF, the backend must still verify user and ownership before updating.

## 12. Testing in a real browser from two different origins

`MockMvc`, `WebTestClient`, and `curl` do not enforce SOP/CORS like a browser. Therefore, **real browser testing from two different origins is an indispensable step** if your goal is confirming whether JavaScript can read responses.

### 12.1. Preparing two test pages

Use two cross-origin HTTPS websites controlled by your QA/testing team:

- `https://app.example.com/test-cors.html` — permitted origin.
- `https://evil.example.org/test-cors.html` — disallowed origin, for testing purposes.

Both contain the same JavaScript snippet, executed from each page's own origin:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>CORS Test</title>
</head>
<body>
  <button id="run">Test GET /api/me</button>
  <pre id="result"></pre>

  <script>
    document.querySelector("#run").addEventListener("click", async () => {
      const output = document.querySelector("#result");
      output.textContent = "Sending request...";

      try {
        const response = await fetch(
          "https://api.example.com/api/me",
          { credentials: "include" }
        );

        const text = await response.text();
        output.textContent =
          "HTTP " + response.status + "\n" + text;
      } catch (error) {
        output.textContent = "Fetch blocked/network error: " + error;
      }
    });
  </script>
</body>
</html>
~~~

This is a demo HTML file for your team to host on **real origins**, not a file to create in this lesson's workspace. If the server requires login, the user must log in inside the test environment via the app's auth mechanism. Appropriate cookie settings may be needed for the browser to send sessions to the API; never mistake a cookie issue for a CORS error.

### 12.2. Expectations on the allowed page

At `https://app.example.com`:

- With a valid session, the `/api/me` response and body are readable by JavaScript.
- Without a session, the browser can still read status 401/403 **when the actual response carries valid CORS headers**; exact behavior depends on Spring Security's entry point configuration.
- In DevTools → Network, locate the `GET` request and check `Origin`, Cookie (if permitted by browser), ACAO, and ACAC.
- A simple `GET` need not send `OPTIONS`, so do not treat the absence of `OPTIONS` as a bug.

### 12.3. Expectations on the blocked page

At `https://evil.example.org`:

- JavaScript cannot read `/api/me` if the API has not granted CORS permission to this origin.
- `fetch` normally rejects and Console reports a CORS error (or a related browser network error).
- Network may still show the actual `GET`/response or server-side CORS rejection. Do not expect identical error wording across all browsers.
- If a preflight was required for another request, a rejected preflight can prevent the actual request from **ever being sent**.

**Caution:** never use real production data, real user sessions, or domains outside your control to run these tests. Use dedicated test accounts and test data.

### 12.4. CSP can block before CORS is evaluated

If the frontend defines a Content Security Policy:

~~~http
Content-Security-Policy: connect-src 'self' https://api.example.com
~~~

JavaScript is permitted by CSP to connect to the API. However, if `connect-src` disallows the API, the browser may **never dispatch the request** and instead report a CSP violation. That is not evidence about CORS policy.

When debugging, distinguish Console errors such as **CSP connect-src violation**, **CORS preflight failure**, **ACAO mismatch**, DNS/TLS errors, and other network failures. HSTS and TLS can also affect whether the browser can connect to the origin at all.

## 13. Testing with cookies and credentials: valid CORS can still lack cookies

`credentials: "include"` tells the browser to **consider** sending cookies on cross-origin requests. However:

- Mismatched cookie `Domain`/`Path` prevents sending.
- `Secure` cookies are only sent over eligible secure contexts per browser rules.
- `SameSite=Lax`/`Strict` can restrict cross-site requests; cross-origin is not always cross-site.
- Browsers may restrict third-party cookies even when the server returns valid ACAO/ACAC.
- `HttpOnly` blocks JavaScript from reading cookies via `document.cookie` yet does not stop browsers from sending them when eligible.
- `Set-Cookie` never becomes readable by JavaScript merely by adding it to `Access-Control-Expose-Headers`.

For example, `https://app.example.com` and `https://api.example.com` are cross-origin yet typically same-site (HTTPS sharing a registrable domain). A `SameSite=Lax` cookie can be sent on eligible same-site requests if Fetch uses `credentials: "include"`.

Therefore, to test clearly, distinguish:

1. **CORS valid yet cookie absent:** preflight/actual response has proper ACAO/ACAC, yet the request lacks `Cookie` due to Fetch/cookie policy.
2. **Cookie sent yet CORS wrong:** server may have processed the session; the browser still blocks JavaScript from reading the response due to ACAO mismatch.
3. **CORS and cookie both valid yet unauthorized:** actual request rejected by authentication/authorization/CSRF.
4. **Untrusted yet same-site frontend:** SameSite is not equivalent to a CORS allowlist; evaluate user-controlled subdomains and XSS risks.

In particular, never open `allowedOriginPatterns("*")` with `allowCredentials(true)` on private APIs just to "fix" cookie issues.

## 14. Reverse proxies, CDNs, caching, and multiple security chains

JVM tests can pass while real deployments still fail due to gateways/CDNs or chain matchers.

### 14.1. Vary and responses cached by Origin

If the API selects ACAO by `Origin`:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

The CDN must honor or reproduce proper variant separation. If it caches app's response and serves it to another origin, browsers may see an ACAO mismatch. `Vary: Origin` helps HTTP caches, yet **does not protect personalized data from being mixed across users by a shared cache**: private responses typically need `Cache-Control: no-store` or an explicit shared-cache bypass policy.

Meanwhile, browser preflight results have their own cache controlled by `Access-Control-Max-Age`. That is **not** the CDN's HTTP cache TTL. Test with a fresh browser profile or fresh request parameters when verifying updated preflight policies.

### 14.2. Testing direct backend vs. via gateway

Run the same request:

~~~bash
# Public path through gateway/CDN:
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Then execute against an **authorized direct backend test address**, with appropriate routing/host headers. Never guess internal URLs or bypass network security policies. Compare status, ACAO, ACAC, `Vary`, path rewrites, and headers injected by the gateway.

Never let both the gateway and Spring emit multiple `Access-Control-Allow-Origin` headers in the final response. Duplicate headers or concatenated values usually cause browsers to reject.

### 14.3. Multiple security chains can route OPTIONS to a different chain

When using `SecurityFilterChain` beans scoped to `/api/**` and `/admin/**`, test preflights for each group. A chain matching only HTTP `POST`/`PUT` may **miss `OPTIONS`** even though `Access-Control-Request-Method` says `POST`/`PUT`; preflight can then fall into a fallback chain lacking CORS.

In WebFlux, the same applies to `SecurityWebFilterChain` beans. Verify chain selection using the **actual `OPTIONS` request**, not only the actual method.

### 14.4. Firewalls, authentication filters, and HTTP errors

A gateway or custom filter can return `401`, `403`, `404`, or `405` before Spring CORS. If a request is blocked outside the security chain, editing `http.cors(...)` or `ServerHttpSecurity.cors(...)` alone will not fix it.

Meanwhile, Spring Security's HTTP firewall may legitimately reject malformed requests. Never relax the HTTP firewall when a test request is syntactically malformed; fix the request or clarify the policy.

## 15. Test-result diagnostic table

| Observation | Possible cause | Next check |
| --- | --- | --- |
| `curl` OPTIONS 200, browser still blocks | Missing/wrong ACAO/ACAM/ACAH; wildcard with credentials | Read CORS response headers, not status alone |
| App origin allowed in MockMvc yet blocked in browser | Gateway/CDN alters headers, unexpected frontend Origin, CSP/TLS | Compare Network, real URL, final response |
| Evil origin gets 200 preflight with evil's ACAO | Overly broad allowlist/pattern or Origin reflection | Tighten policy; check credentials |
| Evil origin gets HTTP 403 on GET | Spring CORS processor may reject actual requests | Check server logs/filters and ACAO; never assume browser stopped all requests |
| Evil origin cannot read GET yet server records side effect | Actual request reached server | Fix unsafe GET; enforce CSRF/authorization |
| OPTIONS 401 even without cookies | Authentication/gateway runs before CORS | Check filter ordering and routing |
| OPTIONS 403 `Invalid CORS request` | Origin/method/header/path fails policy | Compare request against `CorsConfiguration` |
| App GET returns 401/403 despite valid ACAO | Missing auth, permissions, or CSRF error for that operation | Inspect actual-request security |
| App PUT preflight passes, actual PUT gets 403 | CSRF token or real permissions | Test CSRF and authorization independently |
| `curl` without Origin still receives confidential data | Backend lacks authentication/authorization | Fix server security; never use Origin for auth |
| Look-alike host with extra suffix is allowed | Origin matched with buggy prefix/regex check | Use exact allowlists and negative tests |
| Different port/scheme unexpectedly allowed | Wildcard or broad origin pattern | Inspect `allowedOrigins`/`allowedOriginPatterns` |
| Cookies absent despite valid ACAO/ACAC | SameSite, Secure, Domain/Path, credentials mode, third-party policies | Inspect DevTools Cookies and actual request |
| No OPTIONS visible on second call | Browser preflight cache | Check `Access-Control-Max-Age` and request attributes |
| Browser reports `connect-src` | CSP blocked connection before CORS | Review frontend CSP |
| One backend instance works, another fails | Inconsistent policy rollout | Compare configs and responses per instance |
| Gateway 401 response lacks ACAO | Gateway returned error before Spring | Unify CORS handling including error responses |
| ACAO header appears twice | Both gateway and backend emit it | Choose one policy and authoritative emitter |
| `curl` with spoofed `Origin` gets 403 | Server CORS processor rejected Origin | Test without Origin and verify auth separately; do not assume curl enforces SOP |

## 16. CI and release checklist

Turn key positive/negative outcomes into **CI regression tests** rather than only testing manually when the frontend breaks.

- [ ] Preflights from allowed origins with valid methods/headers, **without cookies/tokens**, succeed with matching ACAO.
- [ ] Out-of-allowlist origins are rejected: unfamiliar domains, wrong schemes, wrong ports, look-alike hostnames, and `Origin: null`.
- [ ] Valid origins with disallowed methods/headers are rejected.
- [ ] Paths outside `/api/**` do not accidentally inherit API policy.
- [ ] Permitted actual `GET` has proper ACAO and never uses `*` with credentials mode `include`.
- [ ] 401/403 responses for allowed origins carry appropriate CORS headers when the frontend needs to read errors.
- [ ] Requests lacking `Origin` still require authentication/authorization on private endpoints.
- [ ] Non-browser clients can set `Origin` arbitrarily, yet cannot bypass authentication and object-level authorization.
- [ ] Session-backed actual `POST`/`PUT`/`PATCH`/`DELETE` requests still pass CSRF protection where applicable.
- [ ] Tested in a real browser on at least one allowed origin and one blocked origin using test data.
- [ ] Cookie/`SameSite`/`Secure`/third-party restrictions are verified separately from CORS.
- [ ] Servlet/Reactive tests execute through the full Security filter chain, not just direct controller invocations.
- [ ] Security chain selection for `OPTIONS` preflights is verified, even with multiple chains.
- [ ] CDN/gateway forwards `OPTIONS` and returns consistent CORS headers without duplicate ACAO.
- [ ] `Vary: Origin` and HTTP caching policies do not mix responses across origins/users.
- [ ] CSP `connect-src`, TLS/HSTS, and HTTP firewall errors are not confused with CORS errors.
- [ ] Real credentials are never stored in test artifacts, CI logs, or shared shell commands.

## 17. Scenario questions with answers

**Scenario 1 — Testing only allowed origin.** The team has an `OPTIONS` test from `https://app.example.com` returning 200. Can we conclude CORS is secure?

**Answer:** Not yet. Test untrusted origins, wrong schemes/ports, spoofed hosts, `Origin: null`, disallowed methods/headers, actual responses, and credentials. HTTP 200 is insufficient if CORS response headers are missing or wrong.

**Scenario 2 — Curl sees JSON.** `curl` sends no `Origin` yet receives JSON from `GET /api/me`. Is this a CORS vulnerability?

**Answer:** You cannot conclude that from this alone. Curl does not enforce SOP; what matters is whether the API enforces proper authentication/authorization. If private JSON is returned to unauthenticated clients, that is a critical server security flaw, not something fixed by CORS.

**Scenario 3 — Origin rejected yet side effect happened.** A non-preflighted cross-origin request mutates server data, though JavaScript cannot read the response. Did CORS "block" the operation?

**Answer:** No. Browsers can block response reading after the actual request has already reached the server. The API needs CSRF protection, authorization, and must never mutate state via `GET`.

**Scenario 4 — Preflight lacks cookie.** A valid `OPTIONS` returns 401 from an auth filter. Should JavaScript attach the session cookie to preflights?

**Answer:** No. Browsers generate preflights themselves and omit actual-request credentials in the standard flow. Handle CORS early before authentication; actual requests undergo auth/CSRF.

**Scenario 5 — CSRF, not CORS.** Preflight for `PUT` passes with 200; logged-in user's actual `PUT` returns 403. Should `allowedMethods` be widened?

**Answer:** No if `PUT` is already in the allowlist. Investigate the actual `PUT`'s CSRF token, authentication, and authorization.

**Scenario 6 — App changed port.** `https://app.example.com:8443` is rejected while `https://app.example.com` works. Is this an intermittent bug?

**Answer:** No. Port is part of the origin. Add the new port only if the frontend at that port is genuinely trusted; keep dev/prod environments separate.

**Scenario 7 — Postman with spoofed Origin.** Non-browser clients can send `Origin: https://admin.example.com`. Can the server treat the request as coming from an admin?

**Answer:** No. `Origin` is not identity. The server must validate tokens/sessions and check roles/scopes/ownership independently.

**Scenario 8 — Wildcard credentials.** Response returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. Can `fetch` with `credentials: "include"` read the body?

**Answer:** No. Browsers require ACAO to be a matching explicit origin. Do not fix by reflecting arbitrary Origins; use a trusted allowlist.

**Scenario 9 — WebTestClient passes, browser fails.** Reactive test with app Origin returns exact ACAO, yet the browser reports CSP `connect-src`. Does `CorsWebFilter` need fixing?

**Answer:** First inspect the frontend CSP. CSP can block connections before CORS is evaluated; it is an independent mechanism.

**Scenario 10 — Valid Origin, wrong resource owner.** Alice calls Bob's `PUT /api/accounts/2002` with an allowed Origin and valid CSRF token. The server updates the data. Where is the bug?

**Answer:** Object-level authorization/BOLA. Both CORS and CSRF may have done their own jobs properly, yet the server lacked an ownership check matching principal to target account.

**Scenario 11 — CDN serves Origin A's ACAO to Origin B.** Browser B errors while direct backend works. Next step?

**Answer:** Compare HTTP responses before and after the CDN, checking Origin forwarding, `Vary: Origin`, cache keys, edge policies, and duplicate ACAO headers. Never switch to wildcards for convenience.

**Scenario 12 — No OPTIONS seen.** Browser sends a `GET` with no custom headers and Network shows no `OPTIONS`. Does that mean CORS provides no protection?

**Answer:** No. Safelisted `GET` calls may skip preflight; the browser still checks CORS on the actual response. Prior preflights may also have been cached.

---

**Remember:** To test CORS properly, include **allowed cases**, **blocked cases**, and **non-browser HTTP client cases**, observing both **preflight** and **actual responses**. `curl`, `MockMvc`, and `WebTestClient` test HTTP/CORS processors; **real browsers** confirm SOP/CORS and cookie behavior. Whether an origin is allowed or blocked, a Spring Security API must still authenticate, authorize per resource, enforce CSRF where needed, and maintain HTTP defense layers on both Servlet and Reactive.
