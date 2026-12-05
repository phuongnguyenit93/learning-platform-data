# Credentials and Configuration Requirements When Using Cookies

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. The Problem: Calling an API Cross-Origin with Cookies

Suppose an application has a frontend at `https://app.example.vn` and an API at `https://api.example.vn`. The user logs into the API; the server creates a session and sets a session cookie. Afterward, the frontend calls `GET /api/profile` to fetch account information.

Even though both hosts belong to the same organization, they are **two different origins**. When JavaScript calls the API using `fetch`, the browser by default does not send cookies on cross-origin requests unless the appropriate credentials mode is enabled. The server must also emit CORS headers permitting credentialed responses to be shared.

For the call to work, multiple layers must be satisfied simultaneously:

- The frontend enables sending credentials, e.g., `credentials: "include"`.
- Server CORS permits an **explicit origin**, while returning `Access-Control-Allow-Credentials: true`.
- The cookie has `SameSite`, `Secure`, `Domain`, and `Path` attributes appropriate for the request.
- The browser permits cookies in that context; third-party cookie blocking policies may apply.
- The API authenticates the session and checks authorization as usual.
- For applications authenticating with cookies/sessions, state-changing operations must have proper CSRF protection.

This lesson belongs to the **SPRING_SECURITY_TESTING** module. The goal is to practically test credentialed CORS in Servlet and Reactive applications using **MockMvc** and **WebTestClient**, while distinguishing CORS, cookies, and endpoint protection.

## 2. Origin vs. Site: Two Concepts Not to Confuse

CORS uses **origin**. Cookie `SameSite` uses **site** (in modern browsers, typically schemeful site: scheme plus registrable domain).

An origin is formed by `scheme + host + port`. A site ignores port and usually groups subdomains under the same registrable domain when the scheme matches.

| Frontend | API | Different origin? | Different site? (typically) |
| --- | --- | --- | --- |
| `https://app.example.vn` | `https://api.example.vn` | Yes, different host | No, same scheme and site |
| `https://app.example.vn` | `https://api.other.vn` | Yes | Yes |
| `https://app.example.vn` | `http://api.example.vn` | Yes | Yes under schemeful same-site |
| `https://app.example.vn:8443` | `https://api.example.vn` | Yes | Typically same site |

Thus, **cross-origin does not always mean cross-site**. For example, a frontend and API on two different HTTPS subdomains are cross-origin yet usually same-site. CORS still applies, so the frontend must send credentials for cross-origin requests; the cookie may still be treated as same-site.

If the frontend and API are cross-site, cookies usually need `SameSite=None; Secure` to be sent in a cross-site context. The browser may still block third-party cookies according to user settings or browser policy. CORS configuration cannot force the browser to bypass these restrictions.

## 3. Frontend Must Enable Credentials

### 3.1. Fetch API

By default, `fetch` uses `credentials: "same-origin"`. When calling a cross-origin API and wanting to send cookies, the frontend needs:

~~~javascript
const response = await fetch("https://api.example.vn/api/profile", {
  method: "GET",
  credentials: "include"
});

if (!response.ok) {
  throw new Error("API request failed: " + response.status);
}

const profile = await response.json();
~~~

For a `POST` request:

~~~javascript
const response = await fetch("https://api.example.vn/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-XSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: "P-100", quantity: 1 })
});
~~~

The `X-XSRF-TOKEN` header is an example of an application-issued CSRF token. How the token is obtained and sent depends on the application's CSRF configuration; enabling credentials does not generate this token automatically.

### 3.2. XMLHttpRequest

If using `XMLHttpRequest`, enable `withCredentials`:

~~~javascript
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.vn/api/profile");
xhr.withCredentials = true;
xhr.onload = () => console.log(xhr.status, xhr.responseText);
xhr.send();
~~~

Forgetting to enable credentials on the frontend is a common reason cookies are not sent even when the server returns the right CORS headers. Conversely, enabling `include` still does not guarantee the cookie will be sent: the browser also checks whether the cookie matches domain/path, expiration, SameSite, Secure, and privacy policies.

## 4. Server Must Explicitly Allow Credentials

Suppose only the `https://app.example.vn` frontend is allowed to call the API with cookies. A valid actual request response must look like:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.vn
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
~~~

The two headers serve different roles:

- `Access-Control-Allow-Origin` indicates which origin may read the response.
- `Access-Control-Allow-Credentials: true` permits the browser to share the response under the matching credentials mode.

With credentialed CORS, do not return `Access-Control-Allow-Origin: *`. Wildcard is invalid for requests with credentials mode `include`. The server must echo a specific origin verified against the allowlist. Nor may it return multiple origins in a single comma-separated value.

Invalid configuration example:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Valid example with an explicit allowlist:

~~~http
Access-Control-Allow-Origin: https://app.example.vn
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

`Vary: Origin` is especially important if the server chooses the response origin based on the request. It prevents HTTP caches from serving a response generated for one origin to a different origin by mistake.

### 4.1. Preflight must also return the appropriate credentials policy

If the actual request includes `Content-Type: application/json` or an `X-XSRF-TOKEN` header, the browser may send a preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-xsrf-token
~~~

An approval response may be:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.vn
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: Content-Type,X-XSRF-TOKEN
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

Preflights normally **do not carry the actual request's session cookie**. Therefore, CORS must be processed before the step requiring authentication; do not require the user to be logged in merely to ask whether an origin, method, and headers are permitted. The preflight response still needs a policy compatible with the actual request's credentials mode.

## 5. Cookies Must Have Appropriate Attributes

CORS and cookies are two separate control systems. Proper CORS headers do not make cookies appear automatically. The browser only sends a cookie if it satisfies cookie storage and transmission rules.

| Attribute | Role | What to verify |
| --- | --- | --- |
| `SameSite` | Restricts cookies in same-site/cross-site contexts | `Lax`/`Strict` may not be sent on cross-site fetch requests; `None` allows cross-site contexts but requires Secure |
| `Secure` | Sends cookie only over HTTPS (localhost exception per browser rules) | Cross-site `SameSite=None` cookies must have Secure |
| `HttpOnly` | Prevents JavaScript from reading the cookie via APIs like document.cookie | Typically enabled for session cookies |
| `Domain` | Defines hosts eligible to receive the cookie | Do not widen to all subdomains unnecessarily |
| `Path` | Limits request paths where the cookie is sent | Scope appropriately for the application |
| `Expires` / `Max-Age` | Cookie lifetime | Session cookies and persistent cookies have different lifecycles |

### 5.1. SameSite=Lax, Strict, and None

- **Strict:** strict restriction; the cookie is sent only in same-site contexts per browser rules.
- **Lax:** permits certain safe top-level cross-site navigations, but is not suitable by default for cross-site fetch/XHR.
- **None:** permits the cookie in cross-site contexts; the cookie must have `Secure`.

When the frontend and API are same-site yet cross-origin, `SameSite=Lax` may still satisfy SameSite rules. The request still requires `credentials: "include"` due to being cross-origin and still requires a credentialed CORS policy. When the frontend and API are cross-site, the cookie typically needs `SameSite=None; Secure`.

### 5.2. Secure and HTTPS

A `SameSite=None` cookie must have `Secure`. In production, run both frontend and API over HTTPS and configure session cookies to transmit only over HTTPS. If a reverse proxy terminates TLS outside the application, configure forwarded headers / trusted proxies properly so the application knows the original scheme; otherwise, Secure cookies or redirects may be misconfigured.

### 5.3. HttpOnly does not replace CSRF

`HttpOnly` prevents JavaScript from reading the cookie value directly, yet the browser still automatically attaches the cookie to qualifying requests. Therefore, it does not eliminate CSRF risk.

`HttpOnly=false` is sometimes used for a cookie holding a CSRF token so the frontend can read the token and send it back in a header. Do not apply it to the session cookie just because the frontend needs to call the API. Keep the session cookie HttpOnly and use a separate mechanism to supply the CSRF token.

### 5.4. Domain and subdomain scope

Do not set `Domain=.example.vn` out of habit if the cookie is only needed for one host. Widening Domain lets multiple subdomains receive the cookie; this expands blast radius if one subdomain has weak security. A cookie without a declared Domain is host-only and is generally safer when only one exact host needs it.

If using the `__Host-` cookie prefix, browsers require the cookie to have `Secure`, `Path=/`, and no `Domain`. This is a way to tighten cookie scope constraints in suitable applications.

## 6. Spring Security Servlet Configuration

The example below configures credentialed CORS for a known frontend and protects endpoints with HTTP Basic authentication to illustrate the security chain. In a real session-based application, replace HTTP Basic with your actual login/session mechanism.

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
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-XSRF-TOKEN", "X-Requested-With"));
        cors.setExposedHeaders(List.of("X-Request-ID"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Points to verify:

1. `setAllowedOrigins` uses an explicit origin, not a wildcard.
2. `setAllowCredentials(true)` enables credentialed CORS responses.
3. `setAllowedHeaders` includes the CSRF header the frontend intends to send. If requests do not use `X-XSRF-TOKEN`, you do not need to declare it.
4. `http.cors(...)` integrates CORS handling before the relevant authentication steps.
5. CSRF remains enabled by default. Do not disable CSRF just to make cookie-based requests work.

### 6.1. Spring Boot session cookie properties

For a Servlet application using container-managed session cookies, you can configure in `application.properties`:

~~~properties
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=none
~~~

Set `same-site=none` when the frontend and API are genuinely cross-site and need cookies in a cross-site context. If frontend and API are same-site, choose a narrower policy like Lax if compatible with the login flow. `secure=true` requires HTTPS; in local HTTP environments, configure a separate dev profile rather than loosening production.

If using Spring Session, cookies may be managed by Spring Session configuration such as `DefaultCookieSerializer`; in that case, configure them in the exact place that emits the session cookie to avoid two inconsistent configuration sources.

## 7. CSRF When Authenticating with Cookies

Cookies are credentials automatically attached by the browser according to its rules. If a user is logged in, a malicious site can try to cause the browser to send state-changing requests to the API. CORS mainly controls sharing responses with JavaScript; it **is not a CSRF defense mechanism**.

For session/cookie applications:

- Keep CSRF protection enabled for state-changing methods.
- The frontend must obtain the CSRF token via the application's mechanism and send it back in the configured header or parameter.
- If the token header is not safelisted, preflight must allow that header, e.g., `X-XSRF-TOKEN`.
- Do not treat `SameSite` as the sole defense layer; also evaluate architecture, browser support, and navigation flows.
- Do not mistake a CORS preflight for a business request; preflight does not need the actual request's session cookie or CSRF token.

In Spring Security, `CookieCsrfTokenRepository` is an option for applications that need to share CSRF tokens via cookies. If the frontend must read the CSRF cookie with JavaScript, the token cookie may need `HttpOnly=false`; this decision applies only to the **CSRF token cookie**, never the session cookie. Modern Spring Security applications have deferred token mechanisms and require handling tokens per configuration; follow the guide for your project's version when implementing.

## 8. Testing Servlet with MockMvc

### 8.1. Testing preflight with credential policy

Preflight does not need a session cookie, yet the response must advertise the matching credentials policy. Use MockMvc to verify the headers:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.containsStringIgnoringCase;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCredentialCorsTests {

    private static final String ORIGIN = "https://app.example.vn";

    @Autowired
    MockMvc mvc;

    @Test
    void preflightDuocPhepChoRequestCoCredential() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "content-type,x-xsrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS,
                containsStringIgnoringCase("x-xsrf-token")));
    }

    @Test
    void preflightOriginLaBiTuChoi() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, "https://evil.example.vn")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
~~~

These tests verify CORS policy inside the filter chain. Do not add `@WithMockUser` to preflight: normal browsers do not send the actual request's session cookie on preflight, and tests must prove CORS runs before authentication.

### 8.2. Testing authenticated actual requests

You can use `@WithMockUser` to test an endpoint's CORS response when the security context already holds a user:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCredentialedActualRequestTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "learner")
    void actualResponseChoPhepOriginVaCredential() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.ORIGIN, "https://app.example.vn"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn"))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
    }

    @Test
    void originHopLeNhungChuaDangNhapVanBiChan() throws Exception {
        mvc.perform(get("/api/profile")
                .header(HttpHeaders.ORIGIN, "https://app.example.vn"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn"));
    }
}
~~~

`@WithMockUser` populates `SecurityContext` for tests; it **does not prove the browser sent a session cookie**. To test the session cookie itself, write an integration test against the application's session/repository mechanism: establish an authenticated session, send the corresponding session cookie back in a subsequent request, and verify the endpoint recognizes the identity. MockMvc can attach a `MockHttpSession` to a request, though this simulates server-side session state and does not enforce browser rules for SameSite, Secure, or third-party cookies.

To verify the actual `Set-Cookie` attributes emitted by the container, use an integration test against an appropriate server and assert `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` against configuration. Do not infer cookie attributes from CORS headers alone.

## 9. Reactive: Configuration and WebTestClient Testing

With WebFlux, you can integrate CORS through `SecurityWebFilterChain`:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-XSRF-TOKEN", "X-Requested-With"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http,
                                    CorsConfigurationSource cors) {
        return http
            .cors(spec -> spec.configurationSource(cors))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

If the application uses a standalone `CorsWebFilter`, place it before the security web filter and avoid registering duplicate policies. Pick one clear integration approach for easier testing.

WebTestClient tests:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCredentialCorsTests {

    @Autowired
    WebTestClient client;

    @Test
    void preflightCredentialPolicy() {
        client.options().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "content-type,x-xsrf-token")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn")
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true")
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS);
    }

    @Test
    void actualRequestCoCredentialPolicy() {
        client.mutateWith(mockUser("learner"))
            .get().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn")
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true");
    }

    @Test
    void originKhongDuocPhep() {
        client.options().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://evil.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }
}
~~~

With certain custom `WebTestClient` setups, you must attach the security filter using `springSecurity()` when building the client from the application context. The example uses `@AutoConfigureWebTestClient` per standard Spring Boot project configuration; if the test client is constructed manually, apply the corresponding security test configuration.

Like MockMvc, `mockUser` only mocks the principal in the security context. It does not simulate the browser storing, sending, and rejecting cookies under SameSite or third-party cookie policies.

## 10. Common Failure Matrix

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| API returns `200` yet JavaScript cannot read it | Missing `Access-Control-Allow-Origin` or mismatched origin | Inspect response headers on the actual request |
| Response has `Allow-Origin` yet cookies are not sent | Frontend did not enable `credentials: include`; wrong SameSite/Domain/Path/Secure on cookie; browser blocked third-party cookie | Inspect Request Headers, cookie storage, and Console |
| Preflight `401` | Security requires login before CORS runs | Check ordering of CORS filter and security chain |
| Preflight `403` | Origin/method/header not allowed or gateway rejected it | Compare each request header against policy |
| `Allow-Origin: *` with `Allow-Credentials: true` | Invalid credentialed CORS config for browsers | Use an explicit origin in the allowlist |
| Cookie not sent over HTTP | Cookie has `Secure` while environment is non-HTTPS | Test over HTTPS or use an appropriate dev profile |
| Cross-site cookie not sent | Incompatible `SameSite` or `SameSite=None` missing Secure | Check Set-Cookie and browser policies |
| Cookie is sent yet POST returns `403` | Missing/invalid CSRF token or authorization denied | Check CSRF separately, do not loosen CORS |
| MockMvc test passes yet browser fails | MockMvc does not enforce browser cookie policies | Test additionally in a real browser |
| Cookie sent to unexpected subdomains | Cookie Domain too broad | Narrow Domain or use a host-only cookie |

### 10.1. Successful CORS Does Not Mean a Cookie Exists

When a response contains:

~~~http
Access-Control-Allow-Origin: https://app.example.vn
Access-Control-Allow-Credentials: true
~~~

that only proves the server advertises an appropriate CORS policy for this origin. It does not prove:

- The cookie was stored successfully.
- The cookie has not expired.
- The cookie matches host, path, and scheme.
- The browser accepts the cookie in a third-party context.
- The actual request carried the cookie.
- The session still exists or the user has permission.

Inspect both the `Set-Cookie` header on the login response and the `Cookie` header on the subsequent request (where shown by DevTools). Browsers may hide or block cookies for policy reasons; check the Issues/Storage/Application tabs depending on the browser.

## 11. Practice Verification with HTTP and Browser

Use `curl` to simulate a preflight:

~~~bash
curl -i -X OPTIONS 'https://api.example.vn/api/profile' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: content-type'
~~~

Verify that `Access-Control-Allow-Origin` matches the origin and `Access-Control-Allow-Credentials` is `true`. Preflight does not carry the actual request's session cookie.

Next, test the actual request using a dev-environment session cookie:

~~~bash
curl -i 'https://api.example.vn/api/profile' \
  -H 'Origin: https://app.example.vn' \
  -H 'Cookie: SESSION=<session-cookie-dev>'
~~~

The command above only illustrates how to send a cookie; `curl` does not simulate browser rules for SameSite, Secure, or third-party cookies. Never put production cookies in terminals, shell history, or logs.

In the browser, verify in sequence:

1. Log in and inspect the `Set-Cookie` response: does the cookie have the right Domain/Path, Secure, HttpOnly, and SameSite?
2. Call the API with `credentials: "include"`. Does the request send the cookie?
3. If there is a preflight, does `OPTIONS` return the explicit origin, credentials true, allowed methods, and requested headers?
4. Does the actual request reach the API; does the server recognize the session and return the expected authenticated result?
5. For POST/PUT/DELETE, is the CSRF token sent and verified?
6. If cookies are not sent despite valid CORS headers, inspect browser policies, cookie partitioning/third-party restrictions, and same-site vs. cross-site differences.

## 12. Practice Completion Criteria

A reliable credentialed CORS test suite must prove that:

- Valid origins receive an explicit `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true`.
- Disallowed origins receive no permission-granting header.
- Preflight does not require a session cookie, yet the response still carries the matching credentials policy and allows the needed methods/headers.
- The frontend uses `credentials: "include"` or `withCredentials = true` in the right places.
- Cookies carry `SameSite`/`Secure`/`HttpOnly`/`Domain`/`Path` attributes matching the architecture and environment.
- Actual requests remain subject to authentication, authorization, and CSRF.
- MockMvc/WebTestClient verify response headers and security context; browser/integration testing provides additional evidence of cookie transport.

**Core takeaway:** to use cookies over CORS, you must coordinate frontend settings, CORS response headers, cookie attributes, and browser policies. Spring Security is only one piece of the flow; tests must confirm both HTTP responses and endpoint protection decisions, and never treat CORS as a substitute for CSRF protection.
