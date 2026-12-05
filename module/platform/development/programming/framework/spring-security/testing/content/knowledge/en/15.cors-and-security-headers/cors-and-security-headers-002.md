# Preflight with OPTIONS, Access-Control-Request-Method, and Request Headers

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — practicing verification of authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Objective and Real-World Scenario

A frontend deployed at `https://app.example.vn` sends a request `POST https://api.example.vn/api/orders` with a JSON body and an `Authorization: Bearer ...` header. Before sending the actual request, the browser typically asks the API via a **preflight** request: *Is this origin allowed to send POST with the intended headers?*

With Spring Security, this question has two sides:

- **CORS** determines whether JavaScript running from an origin is allowed to make the call and read the cross-origin response.
- **Security filter chain** authenticates identity and checks authorization, session/JWT, and CSRF for the actual request.

An API may handle login properly, yet preflight is blocked with `401`; in that case the browser does not proceed to send the actual request. Conversely, an allowed preflight does not guarantee that the subsequent `POST` has the required authority or a valid CSRF token.

This lesson focuses on **preflight with the OPTIONS method**, especially the three headers `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`. After this lesson, you will be able to properly identify preflight requests, build CORS policies, test with **MockMvc** and **WebTestClient**, and analyze allow or deny cases without confusing them with authentication errors.

## 2. When Does the Browser Send a Preflight?

The browser applies CORS when a web page calls a resource on a different origin; an origin is the tuple **scheme + host + port**. Not every CORS request triggers a preflight.

A request exempted from preflight by *CORS-safelisted* criteria typically uses only `GET`, `HEAD`, or `POST`, along with a restricted set of headers and values. For example, a `POST` using `Content-Type: text/plain` may qualify as not needing preflight if the other conditions are met.

The following changes usually force the browser to **preflight**:

| Request JavaScript intends to send | Preflight needed? | Reason |
| --- | --- | --- |
| `GET` with default headers meeting safelist criteria | Usually no | Method/headers are safelisted |
| `POST` with `Content-Type: application/json` | Yes | Content-Type value is not safelisted |
| `GET` with `Authorization: Bearer ...` | Yes | `Authorization` is not a safelisted header |
| `DELETE`, even without a body | Yes | Method is not safelisted |
| `PUT` with `X-Request-ID` | Yes | Both method and header are not safelisted |
| `POST` with `Content-Type: application/x-www-form-urlencoded` | Possibly no | Depends on other headers and safelist conditions |

**Do not rely solely on the HTTP method name** to predict preflight. The content type, the headers set by JavaScript, and other browser conditions also factor into the decision. For example, a `GET` with `Authorization` still typically requires a preflight.

You must distinguish:

- **HTTP OPTIONS:** a standard HTTP method. Calling `OPTIONS /api/orders` alone is not enough to form a preflight.
- **CORS preflight:** an `OPTIONS` request containing `Origin` **and** `Access-Control-Request-Method`; `Access-Control-Request-Headers` is added when declaring headers for the actual request.

## 3. Reading a Preflight Request

Suppose the frontend code is:

~~~javascript
await fetch("https://api.example.vn/api/orders", {
  method: "POST",
  headers: {
    "Authorization": "Bearer <access-token>",
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ sku: "BOOK-1", quantity: 1 })
});
~~~

Because of `Authorization` and `application/json`, the browser first sends a request similar to:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.vn
Origin: https://app.example.vn
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Meaning of each component:

| Preflight component | Content | Used to decide |
| --- | --- | --- |
| `OPTIONS` | Method of the **preflight** | The server needs to handle a CORS capability query |
| `Origin` | `https://app.example.vn` | Is this page allowed to call the API? |
| `Access-Control-Request-Method` | `POST` | Which method does the actual request intend to use? |
| `Access-Control-Request-Headers` | `authorization,content-type` | Which **header names** does the actual request intend to send? |

A very common pitfall: **the preflight's method is always OPTIONS, but the method that must be checked against policy is the value of `Access-Control-Request-Method`**. If a test sends `OPTIONS` without this header, it is not testing whether `POST` is allowed.

The `Access-Control-Request-Headers` header contains only header **names**, not values. For example, `authorization,content-type` is correct; sending the literal bearer token in this header is wrong. HTTP header names are case-insensitive, so `Authorization` and `authorization` must be treated as the same name.

### 3.1. Approval response

If the server allows the matching origin, method, and requested headers:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.vn
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

Key response headers:

- `Access-Control-Allow-Origin`: the origin the API agrees to allow. With credentials, the value must be the matching explicit origin, not `*`.
- `Access-Control-Allow-Methods`: methods allowed for the actual request; must include `POST` in the example.
- `Access-Control-Allow-Headers`: actual request header names allowed; must satisfy both `authorization` and `content-type`.
- `Access-Control-Allow-Credentials`: applies when accessing with credentials such as cookies in `credentials: "include"` mode; does not replace authentication or CSRF.
- `Access-Control-Max-Age`: how long the browser *may* cache the preflight result (browsers may impose their own cap).
- `Vary`: helps HTTP caches differentiate responses based on headers that affect the CORS decision.

A successful preflight may return `200` or `204` depending on the server/filter. The technical criterion is not just the status code: **you must verify the proper set of allow headers**. In examples using Spring's default CORS handler, a valid preflight response typically has `200 OK`.

### 3.2. Rejection response

For example, the origin is valid, but the intended method is `DELETE` while the policy only allows `GET` and `POST`:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: DELETE
~~~

Spring's default CORS handler typically returns `403 Forbidden` when the origin, method, or requested headers are not allowed; this response does not grant a matching `Access-Control-Allow-Origin` to permit the browser.

Not every server returns the same status when rejecting CORS. When testing a system with a gateway or custom filter, verify that the **origin/method/header is not granted permission** and check the system's own error specification, rather than assuming `403` regardless of architecture.

## 4. How Preflight Traverses Security

~~~mermaid
flowchart TD
    A["JavaScript intends to send POST + Authorization + JSON"] --> B["Browser sends OPTIONS preflight"]
    B --> C["CORS checks Origin"]
    C -->|Denied| X["Preflight fails"]
    C -->|Allowed| D["Check Request-Method: POST"]
    D -->|Denied| X
    D -->|Allowed| E["Check Request-Headers"]
    E -->|Denied| X
    E -->|Allowed| F["Return Access-Control-Allow-*"]
    F --> G["Browser sends actual POST"]
    G --> H["Spring Security: authn, authz, CSRF"]
    H -->|Denied| I["401/403 or configured response"]
    H -->|Allowed| J["Controller handles request"]
~~~

**Preflight requests typically do not carry the session cookie or bearer token of the actual request.** Therefore, if an authentication filter runs before the CORS processor and requires login for `OPTIONS`, the browser may receive `401` before the policy is ever checked. Spring Security configuration should process CORS in the proper order.

Three independent facts to remember:

1. `Access-Control-Allow-Methods: POST` only states that **POST is permitted under CORS**. It does not prove the user has permission to create an order.
2. A `200` preflight does not guarantee the actual `POST` will succeed. The actual HTTP request can still return `401` (unauthenticated), `403` (missing authority/CSRF), or a business error.
3. CORS is enforced by the browser; `curl` and arbitrary HTTP clients can send a forged `Origin` header. **Do not use CORS in place of authentication or authorization**.

## 5. Sample Configuration: Servlet with Spring MVC and Spring Security

Suppose the `/api/orders` API allows the frontend `https://app.example.vn` to call `GET` and `POST`; on POST, the frontend is permitted to declare `Authorization` and `Content-Type`. Example configuration:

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
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.vn"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

`http.cors(Customizer.withDefaults())` enables CORS handling in the security chain so preflight is evaluated before filters that require authentication. The `CorsConfigurationSource` part declares the policy; both must be wired together properly when configured manually.

Minimal controller sufficient to test both preflight and actual POST:

~~~java
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrdersController {

    @GetMapping
    Map<String, String> list(Authentication user) {
        return Map.of("viewer", user.getName());
    }

    @PostMapping
    ResponseEntity<Void> create(@RequestBody Map<String, Object> input) {
        return ResponseEntity.noContent().build();
    }
}
~~~

CSRF in the configuration above remains enabled by default for protected methods such as POST. This is helpful for testing: **preflight does not need a CSRF token; actual POST may need one**. If the application is a cookie-less JWT resource server, the CSRF policy must be decided based on the actual authentication architecture—never disable CSRF just to make a test pass.

## 6. Testing Preflight with MockMvc

With Spring Boot Test and the `spring-security-test` dependency at `test` scope, use `@SpringBootTest` + `@AutoConfigureMockMvc` to execute through the Servlet application's filter chain. This is filter-level integration testing, not calling controller methods directly.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.containsStringIgnoringCase;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletPreflightTests {

    private static final String ORIGIN = "https://app.example.vn";
    @Autowired MockMvc mvc;

    @Test
    void choPhepPostVoiAuthorizationVaContentType() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_METHODS,
                containsString("POST")))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS,
                allOf(containsStringIgnoringCase("authorization"),
                      containsStringIgnoringCase("content-type"))))
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
    }

    @Test
    void tuChoiDeleteDuOriginDuocPhep() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void tuChoiHeaderChuaDuocKhaiBao() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                    "authorization,x-superuser"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tuChoiOriginKhac() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, "https://evil.example.vn")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(status().isForbidden())
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    void optionsKhongCoOriginKhongPhaiPreflight() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST"))
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }

    @Test
    @WithMockUser(username = "learner")
    void postThatCanCsrfVaCoCorsHeader() throws Exception {
        mvc.perform(post("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"BOOK-1\",\"quantity\":1}")
                .with(csrf()))
            .andExpect(status().isNoContent())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN));
    }

    @Test
    @WithMockUser(username = "learner")
    void postThatKhongCsrfBiTuChoiDuPreflightHopLe() throws Exception {
        mvc.perform(post("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"BOOK-1\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void getThatKhongCoDanhTinhBiChanBoiSecurity() throws Exception {
        mvc.perform(get("/api/orders")
                .header(HttpHeaders.ORIGIN, ORIGIN))
            .andExpect(status().isUnauthorized());
    }
}
~~~

### 6.1. Explaining the Key Tests

**`choPhepPostVoiAuthorizationVaContentType`** includes `OPTIONS`, a valid origin, `Request-Method: POST`, and *two* actual request header names. The test confirms that preflight is allowed **without needing `@WithMockUser` or a bearer token**. This verifies that CORS runs before authentication.

**`tuChoiDeleteDuOriginDuocPhep`** proves that a valid origin *does not mean every method is allowed*. Changing `Access-Control-Request-Method` is independent of the OPTIONS HTTP method.

**`tuChoiHeaderChuaDuocKhaiBao`** merely adds an unknown header to the list; the policy must not allow everything just because `Authorization` is valid. When multiple names are listed, every relevant non-safelisted header must be satisfied by the policy.

**`optionsKhongCoOriginKhongPhaiPreflight`** does not assert a status code because plain OPTIONS requests can be handled differently depending on routing/security. It only checks that `Allow-Origin` is not emitted when there is no CORS request.

The two POST tests use `@WithMockUser` to establish a mock identity in `SecurityContext`, and `csrf()` for the valid POST. They prove that **passing preflight does not bypass CSRF**. If the application uses JWT/OAuth2/OIDC, you can swap the identity source to `jwt()`, `oauth2Login()`, or `oidcLogin()` from spring-security-test depending on the architecture; those tests check endpoint protection with a mocked identity and **do not by themselves verify token signatures or real login flows**.

Note: the example uses HTTP Basic for consistent `401` expectations on unauthenticated requests. With form login or a custom entry point, the response may be a redirect or a different status.

## 7. Testing Preflight in Reactive Applications with WebTestClient

For Spring WebFlux, CORS configuration must use the reactive version of `CorsConfigurationSource`. Example of placing the policy directly into Spring Security WebFlux:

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
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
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

This configuration uses the CORS mechanism managed by `SecurityWebFilterChain`. If the project chooses a standalone `CorsWebFilter`, ensure the filter runs before the security filters and avoid two mechanisms with conflicting policies.

Corresponding tests with `WebTestClient`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactivePreflightTests {

    private static final String ORIGIN = "https://app.example.vn";
    @Autowired WebTestClient client;

    @Test
    void preflightHopLe() {
        client.options().uri("/api/orders")
            .header(HttpHeaders.ORIGIN, ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN, ORIGIN)
            .expectHeader().exists(
                HttpHeaders.ACCESS_CONTROL_ALLOW_HEADERS);
    }

    @Test
    void preflightSaiMethod() {
        client.options().uri("/api/orders")
            .header(HttpHeaders.ORIGIN, ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "DELETE")
            .exchange()
            .expectStatus().isForbidden()
            .expectHeader().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
    }

    @Test
    void preflightSaiHeader() {
        client.options().uri("/api/orders")
            .header(HttpHeaders.ORIGIN, ORIGIN)
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "x-superuser")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void preflightSaiOrigin() {
        client.options().uri("/api/orders")
            .header(HttpHeaders.ORIGIN, "https://evil.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

`WebTestClient` does not enforce CORS restrictions like a browser. It sends HTTP requests and lets you assert on the responses; therefore, you still need to check **the `Access-Control-Allow-*` headers**, not just the status.

This reactive test class is designed for a Spring Boot WebFlux application actually loaded in the test context. If you want to test actual requests with an identity, use WebFlux's security test utilities—for example, `SecurityMockServerConfigurers.mockJwt()` once the security test client is bound to Spring Security. Distinguish identity mockers from end-to-end OAuth2/OIDC tests.

## 8. Test Matrix and How to Interpret Results

| Scenario | Key preflight headers | Expectation under sample policy |
| --- | --- | --- |
| JSON POST with Authorization | `Origin: https://app.example.vn`; `Request-Method: POST`; `Request-Headers: authorization,content-type` | Allowed; response permits origin, POST, and both headers |
| GET with Authorization | `Request-Method: GET`; `Request-Headers: authorization` | Allowed |
| DELETE | `Request-Method: DELETE` | Denied even though origin is valid |
| POST with undeclared header | `Request-Headers: x-superuser` | Denied |
| Multiple headers, one forbidden | `Request-Headers: authorization,x-superuser` | Denied, no partial acceptance |
| Origin outside allowlist | `Origin: https://evil.example.vn` | Denied |
| Origin with different scheme | `Origin: http://app.example.vn` | Denied |
| Missing `Origin` | Only `Request-Method` | Not a true CORS preflight |
| Missing `Access-Control-Request-Method` | `OPTIONS` + `Origin` | Not a valid preflight by CORS structure |
| Valid preflight but POST lacks CSRF | Preflight still allowed | Actual POST may return `403` |
| Valid preflight but unauthenticated GET | Preflight still allowed | Actual GET may return `401` |

**Do not assert that preflight executed the controller.** Spring typically answers preflight in the CORS filter without invoking business logic. When you need to prove an actual POST succeeds, you must write a separate POST test along with its security conditions.

### Common False Assumptions That Make Tests Pass Wrongly

- Checking only `status().isOk()` without checking `Access-Control-Allow-Origin`, `Allow-Methods`, or `Allow-Headers`.
- Sending `OPTIONS` while forgetting `Access-Control-Request-Method`, then concluding the API allows POST.
- Sending `Authorization: Bearer ...` on the preflight itself instead of declaring the header **name** `authorization` in `Access-Control-Request-Headers`.
- Attaching `@WithMockUser` to every preflight test, preventing the test from catching misordered filters where preflight actually demands login.
- Using the wildcard `allowedHeaders("*")` in tests and assuming unknown headers have been proven forbidden.
- Failing to test cases with **multiple** requested headers where only one is allowed.
- Assuming `Vary` and `Access-Control-Max-Age` always appear identically through a reverse proxy/cache instead of verifying the specific environment's requirements.

## 9. Using curl to Cross-Check in a Live Environment

Send a preflight request to the API; the example below assumes the application runs on `localhost:8080`:

~~~bash
curl -i -X OPTIONS 'http://localhost:8080/api/orders' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
~~~

Verify that `Access-Control-Allow-Origin` matches the origin, `Allow-Methods` includes POST, `Allow-Headers` satisfies both header names, and the response does not require authentication. Try changing a single header at a time to isolate causes:

~~~bash
curl -i -X OPTIONS 'http://localhost:8080/api/orders' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: DELETE'

curl -i -X OPTIONS 'http://localhost:8080/api/orders' \
  -H 'Origin: https://app.example.vn' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,x-superuser'
~~~

`curl` only lets you inspect the server's response; it does not block requests or data under CORS the way a browser does. Use the browser's Network/Console tabs to verify whether the actual request is sent after preflight and at which step an error occurs.

If you run into errors:

1. **Preflight `401`:** check whether the CORS filter runs before the authentication mechanism. Do not disable authentication across the whole API as a fix.
2. **Preflight `403`:** check origin, method, headers, and path individually, and verify whether a gateway/filter in front of the application is rejecting it.
3. **Preflight `200` but browser reports CORS error:** check for missing or mismatched `Allow-Origin`, `Allow-Methods`, `Allow-Headers`, or `Allow-Credentials`; do not look at the status code alone.
4. **Preflight `200`, actual POST `403`:** check CSRF or authorization for the actual request; preflight only governs whether the request may be sent.
5. **Intermittent behavior behind a CDN:** check cache policies and `Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers` on responses that depend on them. Browser preflight caching can also delay policy changes from taking effect immediately.

## 10. Self-Verification Practice Exercise

A team deploys a Spring Security API with the policy: only `https://app.example.vn` may use `GET` and `POST` on `/api/**`; the non-safelisted headers explicitly allowed are `Authorization` and `Content-Type`. The frontend sends a JSON POST with a Bearer token.

Complete these steps in proper logical order:

1. Write a preflight test `OPTIONS /api/orders` with `Origin`, `Access-Control-Request-Method: POST`, and `Access-Control-Request-Headers: authorization,content-type`; assert HTTP success and the CORS headers.
2. Change only `Access-Control-Request-Method` to `DELETE`; assert that the policy rejects it.
3. Restore `POST` but add `x-superuser` to the requested headers list; assert that the policy rejects it.
4. Remove all test identities from the preflight tests; prove that valid preflights are still processed while unauthenticated.
5. Send an authenticated actual `POST` without CSRF in a CSRF-enabled configuration; verify that the endpoint still protects the resource.
6. Run this test suite via **MockMvc** if using Servlet, or **WebTestClient** if using WebFlux; cross-check the results against real HTTP.

**Expected learning outcome:** read the entire preflight process clearly; know that `OPTIONS` is the method of the inquiry, `Access-Control-Request-Method` is the actual method about to be used, and `Access-Control-Request-Headers` is the list of header **names** requiring approval; independently verify **CORS** decisions and **authentication/authorization/CSRF** decisions. This forms the basis for expanding Spring Security tests with `SecurityContext`, `@WithMockUser`, mocked JWT/OAuth2/OIDC, and other HTTP security headers.
