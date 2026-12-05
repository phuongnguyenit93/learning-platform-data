# Testing Requests with Missing or Invalid Tokens

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Focus:** Testing **requests with missing CSRF tokens**, invalid tokens, tokens from another session, expired/revoked tokens, or tokens placed in the wrong location in **Spring Security WebFlux**. This lesson also distinguishes these failures from **missing/invalid Bearer tokens**, CORS, authorization, the HTTP firewall, and sessions.  
> **Example baseline:** Spring Security 6.5/7.x, Spring WebFlux, JUnit 5, `spring-security-test`, and `WebTestClient`. Verify actual APIs against your resolved version; examples use Java 17+ and Lambda DSL.

## 1. Ask the Right Question Before Writing a Negative Test

Suppose a user is logged in to a storefront via a session cookie. The browser sends an order creation request:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Cookie: SESSION=some-session-id
Content-Type: application/json

{"sku":"BOOK-01","quantity":1}
```

The request carries the authentication cookie but **no** CSRF token. If the application uses cookies/browser sessions with CSRF enabled, this request must be rejected **before creating the order**. When another request sends `X-CSRF-TOKEN: wrong-token`, it must also be rejected: the mere presence of the header does not mean the token matches what the server expects for that session.

In `SPRING_SECURITY_HTTP_PROTECTION`, testing both cases is part of browser defense. CSRF helps prevent browsers from being tricked into issuing commands using auto-attached credentials; it **does not** replace authentication, access control, CORS, CSP, HSTS, the HTTP firewall, or session management.

### 1.1. Distinguish Three Types of "Tokens" in an Application

| Token or Credential | Purpose | Where Normally Sent | What Missing/Invalid Causes |
| --- | --- | --- | --- |
| **CSRF token** | Proves the client intentionally sent the secret matching the expected token | `X-CSRF-TOKEN` / `X-XSRF-TOKEN` header or `_csrf` form parameter | Usually **403** at `CsrfWebFilter` on unsafe methods |
| **Bearer JWT/opaque access token** | Authenticates API clients and provides scopes/authorities | `Authorization: Bearer ...` | Usually **401** if missing/invalid; 403 if authenticated but lacking authority |
| **WebSession cookie** | Links the browser to `WebSession` and `SecurityContext` | `Cookie: SESSION=...` or custom cookie name | Without a session, auth may fall back to anonymous; CSRF repository may generate a new expected token |

A POST test missing a CSRF token **cannot substitute** for an invalid JWT test. Conversely, a request missing `Authorization: Bearer` returning 401 does not prove CSRF is enabled on the browser chain.

### 1.2. Learning Objectives

After completing this lesson, you will be able to:

1. Build a WebFlux `SecurityWebFilterChain` with real CSRF and authorization in a mock application context.
2. Write **negative/positive test pairs** holding principal, URL, and HTTP method constant.
3. Understand why `SecurityMockServerConfigurers.csrf()` supports only the **valid mock-test case** and is unsuitable for testing invalid tokens.
4. Fetch a real token from `CsrfWebFilter` via `GET /csrf`, preserve the `WebSession` cookie, and send POST requests with missing/invalid/valid tokens **without `csrf()`**.
5. Test tokens from another session, stale tokens after logout or session expiry, tokens in the wrong header, and incompatible raw/masked token formats.
6. Distinguish 400/401/403/404/405 and identify which defense layer rejected the request.
7. Organize regression tests across mock `WebTestClient`, live HTTP servers, and browser/HTTPS ingress tiers.

## 2. Processing Model When WebFlux Checks CSRF

`CsrfWebFilter` in Spring Security WebFlux uses the *synchronizer token* pattern: an **expected token** stored by `ServerCsrfTokenRepository` and an **actual token** submitted by the client. For protected requests, the filter resolves the actual token and compares it with the expected token.

```text
Browser / WebTestClient
   |
   +-- HTTP method + URI
   +-- Cookie: SESSION=S1
   +-- X-CSRF-TOKEN: T?  (may be missing or invalid)
   |
   v
WebFilterChainProxy / SecurityWebFilterChain
   |
   +--> HTTP firewall (from Security 6.4+)
   |
   +--> CsrfWebFilter
           |
           +-- CSRF matcher: does this method require protection?
           |       |
           |       +-- No (GET/HEAD/OPTIONS/TRACE by default)
           |       |      -> continue chain
           |       |
           |       +-- Yes (typically POST/PUT/PATCH/DELETE)
           |              |
           |              +-- ServerCsrfTokenRepository
           |              |      expected token for session S1
           |              |
           |              +-- ServerCsrfTokenRequestHandler
           |                     resolve actual token from header/form
           |              |
           |              +-- missing/mismatch -> reject (usually 403)
           |              +-- match -> continue to authentication/authorization/handler
           |
           v
      Controller/RouterFunction (reached only if all layers allow)
```

### 2.1. A "Missing" Actual Token Does Not Mean No Expected Token Exists

Separate these conditions:

- **Missing actual token:** the client did not send a value recognized by the handler, even if the repository already holds an expected token.
- **Invalid actual token:** the client sent a value, but it does not match the expected token (or cannot be decoded due to wrong format).
- **Missing/changed expected token:** new or expired `WebSession`, repository failed to load old state, or login/logout cleared the token.

Most cases surface as HTTP **403**, yet the exact root cause is determined only by inspecting the request, session/repository state, and handler configuration. In WebFlux, the common exception class is `org.springframework.security.web.server.csrf.CsrfException`; **do not mistakenly import** Servlet's `org.springframework.security.web.csrf.MissingCsrfTokenException` expecting WebFlux to throw it.

### 2.2. Default Methods and HTTP Semantics

| Method | Default CSRF | Meaningful Test |
| --- | --- | --- |
| GET, HEAD | Not required | Data reads; must never perform state changes |
| OPTIONS | Not required | CORS preflight governed by its own policy |
| TRACE | Not required by CSRF matcher | Firewall/server typically blocks TRACE |
| POST | Required | Missing/invalid tokens on browser forms/APIs |
| PUT, PATCH, DELETE | Required | Negative tests for updates and deletes |

A GET without a token returning 200 **does not** prove CSRF is disabled. A POST with a bad token returning 403 **does not** by itself prove user permissions are enforced: authorization must still be tested independently.

### 2.3. Token Repository and Handler by Version

| Role | WebFlux API | Key Behavior |
| --- | --- | --- |
| Store expected token | `ServerCsrfTokenRepository` | Defaults to `WebSessionServerCsrfTokenRepository` |
| Store token in cookie (optional) | `CookieServerCsrfTokenRepository` | `XSRF-TOKEN` cookie, `X-XSRF-TOKEN` header by convention |
| Expose/resolve token | `ServerCsrfTokenRequestHandler` | 6.x/7.x defaults to XOR to mitigate BREACH |
| Block unsafe requests | `CsrfWebFilter` | Coordinates matcher, repository, and request handler |
| Valid test condition | `SecurityMockServerConfigurers.csrf()` | Used in **mock `WebTestClient`**, not real token round-trips |

Starting in Spring Security 6, `XorServerCsrfTokenRequestAttributeHandler` masks tokens exposed to views, so **masked tokens** returned by GETs can differ across calls. Do not take a raw cookie value and assume the default handler accepts it as a masked form token.

## 3. Dependencies and API Scope

`WebTestClient` comes from Spring Test/WebFlux; `SecurityMockServerConfigurers` comes from `spring-security-test`. Let the Spring Boot BOM manage a compatible dependency combination.

### 3.1. Gradle Groovy DSL

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

### 3.2. Maven Test Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

In Boot 4, test starters are split by web stack; check your project's documentation and BOM when choosing artifacts and `@WebFluxTest`/`@AutoConfigureWebTestClient` packages. Do not mix Security 6/7 modules manually to "fix imports."

### 3.3. Checking Real Versions

```bash
# Run in your own repository; not required while reading this lesson.
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath

# Or with Maven:
./mvnw dependency:tree -Dincludes=org.springframework.security
```

On Windows, use `gradlew.bat`/`mvnw.cmd`. All examples in this lesson are instructional patterns and do not imply they were executed against a specific repository.

### 3.4. Correct Imports for Reactive Tests

```java
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

**Never** use `SecurityMockMvcRequestPostProcessors.csrf().useInvalidToken()` in `WebTestClient`. That is a Servlet `MockMvc` API, not WebFlux.

## 4. What Actually Happens When Using `mutateWith(csrf())`?

The Spring Security Reference Guide describes `csrf()` as a way to "provide a valid CSRF token" for a mock `WebTestClient`:

```java
client.mutateWith(csrf())
    .post().uri("/orders")
    .exchange();
```

That is the **contract-level testing meaning**: the request satisfies CSRF so you can test downstream steps. In Spring Security's source, `CsrfMutator` installs a test-only `CsrfWebFilter` with a matcher that does not require CSRF on the mock `WebHttpHandlerBuilder`. **Never assume the helper always emits `Set-Cookie`/`X-CSRF-TOKEN` and matches an expected token from `WebSession`**.

### 4.1. Two Different Kinds of Tests

| Question | Right Tool | Valid Conclusion |
| --- | --- | --- |
| "What does POST do when **CSRF is considered satisfied**?" | `mutateWith(csrf())` | Handlers and authorization work past CSRF |
| "Does the CSRF filter block POST **without a token**?" | POST **without** `csrf()` | 403 when user/authz are held constant |
| "Is an invalid token value rejected?" | Bootstrap real token; send wrong header with right session | Real repository + handler reject it |
| "Is a token from another session rejected?" | Two separate sessions/cookies, token T1 with session S2 | Token invalid outside its original session |
| "Does a JWT with a bad signature return 401?" | HTTP Bearer token with real decoder | Authentication rejects it; **not** CSRF helper |

### 4.2. Three Testing Mistakes to Avoid

1. **Adding `csrf()` to a negative test** and expecting 403 for a missing token: the helper removes the exact condition you meant to test.
2. **Checking only a POST with `csrf()` returning 200** and concluding CSRF is active: if the chain accidentally called `csrf.disable()`, that test still returns 200.
3. **Copying `csrf().useInvalidToken()` from MockMvc**: Reactive `SecurityMockServerConfigurers.CsrfMutator` does not expose that method.

Pair a negative POST without a token with a positive POST using `csrf()`, then add real-token tests when verifying token formats and values.

## 5. Creating a WebFlux Fixture with Real Active CSRF

For negative tests to be meaningful, the application must **have Spring Security filters**, a real POST controller, and an authenticated user. We use a storefront fixture with `GET /public/ping`, `GET /csrf`, `GET /admin/report`, and `POST /orders`.

### 5.1. Controller, Token Endpoint, and Test Operation

The example uses a bean counting how many times `POST /orders` runs. This is a **test-only** counter, not a database or double-submit guard.

```java
package com.example.protection.reactivetest;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class WebTestFixtureConfig {

    @Bean
    OrderRecorder orderRecorder() {
        return new OrderRecorder();
    }

    @Bean
    OrdersController ordersController(OrderRecorder recorder) {
        return new OrdersController(recorder);
    }

    @Bean
    CsrfBootstrapController csrfBootstrapController() {
        return new CsrfBootstrapController();
    }
}

final class OrderRecorder {
    private final AtomicInteger accepted = new AtomicInteger();

    int count() {
        return this.accepted.get();
    }

    void record() {
        this.accepted.incrementAndGet();
    }

    void reset() {
        this.accepted.set(0);
    }
}
```

Controller:

```java
package com.example.protection.reactivetest;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class OrdersController {

    private final OrderRecorder recorder;

    public OrdersController(OrderRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/admin/report")
    public Mono<String> report() {
        return Mono.just("admin-report");
    }

    @PostMapping("/orders")
    public Mono<String> createOrder() {
        return Mono.fromSupplier(() -> {
            this.recorder.record();
            return "created";
        });
    }
}
```

Note: `Mono.fromSupplier` defers the side effect until subscription, fitting the goal of verifying whether the request actually reached the handler. Larger app tests should mock services or use an isolated test database to assert **no order was created** after a blocked request.

### 5.2. Configuring `SecurityWebFilterChain`

```java
package com.example.protection.reactivetest;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class SecurityTestFixtureConfig {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(authorize -> authorize
                .pathMatchers("/public/**", "/csrf").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}test-only")
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password("{noop}test-only-admin")
                .roles("ADMIN")
                .build()
        );
    }
}
```

Passwords with `{noop}` are for test fixtures only—never use them in production. Spring Security WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`; **never** substitute Servlet `HttpSecurity`/`SecurityFilterChain`.

**Security note:** `/csrf` allows anonymous GETs to illustrate token bootstrapping, yet should still enforce `Cache-Control: no-store`, explicit origin policies, and zero token logging. If production forbids unauthenticated clients from fetching tokens, apply and test that policy instead.

### 5.3. Endpoint Issuing Real Tokens Rather Than Fabricating Them

`CsrfWebFilter` exposes a `Mono<CsrfToken>` via a `ServerWebExchange` attribute. To obtain the expected token stored in `WebSession`, the controller must **consume the publisher** provided by the filter:

```java
package com.example.protection.reactivetest;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class CsrfBootstrapController {

    public record TokenEnvelope(
        String token,
        String headerName,
        String parameterName
    ) {}

    @GetMapping("/csrf")
    public Mono<ResponseEntity<TokenEnvelope>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenPublisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenPublisher == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter is not active for this exchange"
            ));
        }

        return tokenPublisher.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenEnvelope(
                token.getToken(),
                token.getHeaderName(),
                token.getParameterName()
            ))
        );
    }
}
```

This returns **the value exposed by the request handler**, which may be an XOR-masked token rather than the raw token in storage. What matters is that the client echoes back the exact value returned by the server for that session; do not hard-code `X-CSRF-TOKEN` if your repository/handler changes it.

### 5.4. Complete Test Client and Context Setup

```java
package com.example.protection.reactivetest;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    WebTestFixtureConfig.class,
    SecurityTestFixtureConfig.class
})
class ReactiveNegativeCsrfTest {

    @Autowired ApplicationContext applicationContext;
    @Autowired OrderRecorder recorder;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        recorder.reset();
        this.client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // The @Test methods below are added progressively throughout this lesson.
}
```

This is a mock application context, **opening no TCP port**. `springSecurity()` wires security testing support, while `@SpringJUnitConfig` loads the real Security beans. The test counter resets between methods; do not run tests sharing this counter in parallel without isolating the bean or context.

## 6. Testing Missing Tokens: Always Include a Positive Control

### 6.1. Negative Test: Authenticated User Without CSRF

```java
@Test
void postWithoutCsrfTokenIsForbidden() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count(),
        "Orders handler must not execute for a CSRF-rejected request");
}
```

We use an authenticated user with role `USER`. That prevents 401 unauthenticated noise; the request missing CSRF must be rejected and the handler must not execute.

### 6.2. Positive Control: Same User, Same URL, Valid CSRF Condition

```java
@Test
void postWithCsrfTestMutatorReachesHandler() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");

    assertEquals(1, recorder.count());
}
```

When the negative POST returns 403 and the positive POST returns 200, we can conclude that in this fixture the request was blocked for lacking CSRF. However, the positive test **does not** verify expected-token storage, because `csrf()` is a mock-test mutator.

### 6.3. Do Not Use GET to Test CSRF

```java
@Test
void safeGetDoesNotNeedCsrfToken() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("pong");
}
```

GET, HEAD, OPTIONS, and TRACE do not require CSRF under the default matcher; omitting a token on GET is expected behavior. If business code mutates data on GET, **fix the HTTP semantics** rather than treating missing CSRF on GET as safe.

### 6.4. Covering PUT, PATCH, and DELETE Too

If your application exposes endpoints modifying resources via `PUT /orders/42`, `PATCH /orders/42`, or `DELETE /orders/42`, add negative tests for the **exact real methods and URLs**:

```java
@Test
void unsafeMethodsRequireCsrfWhenHandlersExist() {
    // Assumes the app has a PUT /orders/42 endpoint
    // and the user is authorized when CSRF is valid.
    client.mutateWith(mockUser("alice").roles("USER"))
        .put().uri("/orders/42")
        .exchange()
        .expectStatus().isForbidden();
}
```

The current demo fixture **does not yet have a PUT handler**; this is an extension pattern, not a test to run verbatim against the demo `OrdersController`. On a CSRF failure, the security filter can block the request before routing checks the method and still return 403; positive tests require adding the matching PUT handler.

## 7. Obtaining a Real CSRF Token from WebSession

To genuinely test invalid values, we must distinguish the token the server **expects** from the value the client **submits**. With the default `WebSessionServerCsrfTokenRepository`, the expected token is tied to `WebSession`; if each request creates a different session, even a valid token from the old session will be rejected.

### 7.1. Mechanics of a Real-Token Test

```text
GET /csrf
  |
  +--> CsrfWebFilter exposes Mono<CsrfToken>
  +--> Controller consumes Mono
  +--> WebSession repository stores expected token
  +--> JSON response contains exposed token T
  +--> Response Set-Cookie contains Session S

POST /orders
  Cookie: SESSION=S
  X-CSRF-TOKEN: <actual token>
  |
  +--> Repo loads expected token from S
  +--> Handler resolves actual token from request
  +--> Missing/invalid: 403; match: continues
```

Do not expect the default `WebSession` repository to emit an `XSRF-TOKEN` cookie. Cookie-based token repositories are a separate option; default WebFlux sessions typically use a `SESSION` cookie (which can be renamed).

### 7.2. Helper to Fetch a Token and Preserve Its Session

Place the record and method below inside `ReactiveNegativeCsrfTest` from Section 5.4, adding these imports:

```java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import static org.junit.jupiter.api.Assertions.assertNotNull;

record CsrfSession(
    String sessionCookie,
    String headerName,
    String token,
    String parameterName
) {}

CsrfSession bootstrapCsrf() {
    EntityExchangeResult<CsrfBootstrapController.TokenEnvelope> response =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(CsrfBootstrapController.TokenEnvelope.class)
            .returnResult();

    var body = response.getResponseBody();
    assertNotNull(body, "/csrf must return a token");
    assertNotNull(body.headerName());
    assertNotNull(body.token());

    ResponseCookie cookie = response
        .getResponseCookies()
        .getFirst("SESSION");
    assertNotNull(cookie,
        "WebSession token repository should start a session");

    return new CsrfSession(
        cookie.getValue(),
        body.headerName(),
        body.token(),
        body.parameterName()
    );
}
```

Here, `ResponseCookie cookie` holds the session ID from bootstrap, and `TokenEnvelope.token()` holds the token **exposed by the request handler**. Do not compare this token string against Redis/database storage to verify XOR masking, as the two forms can differ.

**Version and session policy note:** if your app renames the cookie from `SESSION`, configures a custom `WebSessionManager`, or uses `CookieServerCsrfTokenRepository`, adapt the helper to your actual cookie/repository setup. If the cookie is missing, first verify the token `Mono` was consumed and the session was saved.

### 7.3. Why You Should Not Hard-Code a Token Constant

A common mistake:

```java
// WRONG: test uses an invented token unrelated to any repository.
String token = "csrf-valid-token";

client.post().uri("/orders")
    .header("X-CSRF-TOKEN", token)
    .exchange()
    .expectStatus().isOk();
```

A hard-coded string does not magically become the expected token. If this test returns 200 without a custom repository accepting it, check whether Security/CSRF was bypassed or whether another default `csrf()` helper was applied.

## 8. Comprehensive Negative Tests: Missing, Invalid, and Valid Tokens

Place the following methods in the same `ReactiveNegativeCsrfTest` class using `bootstrapCsrf()` from Section 7.2. **Never call `mutateWith(csrf())` in tests submitting actual HTTP tokens**—doing so alters the very check you are trying to test.

### 8.1. Missing Header and Parameter

```java
@Test
void missingActualCsrfTokenIsRejected() {
    CsrfSession csrfSession = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", csrfSession.sessionCookie())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

This directly tests a **missing actual token**: the repository already generated a token in `WebSession`; POST sends the session cookie without any token header or form parameter. If a tokenless POST still returns 200, inspect `CsrfWebFilter` and chain matchers.

### 8.2. Header Present with Wrong Value

```java
@Test
void incorrectCsrfTokenValueIsRejected() {
    CsrfSession csrfSession = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", csrfSession.sessionCookie())
        .header(csrfSession.headerName(), "invalid-test-token")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

This proves merely **sending a header with the right name** is not enough: its value must match the expected token and the format accepted by the handler. With the default XOR request handler, `"invalid-test-token"` fails decoding/matching and must be rejected.

### 8.3. Valid Token from the Server Must Be Accepted

```java
@Test
void correctCsrfTokenAndSessionAreAccepted() {
    CsrfSession csrfSession = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", csrfSession.sessionCookie())
        .header(csrfSession.headerName(), csrfSession.token())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");

    assertEquals(1, recorder.count());
}
```

Both the expected token and the actual token share the **same `WebSession`**. In the default setup, this proves the repository and request handler can exchange tokens end-to-end across a mock HTTP exchange. Compared to `mutateWith(csrf())`, it also exercises **bootstrapping, session persistence, cookies, and header resolution**.

### 8.4. Wrong Header Name: Valid Token Placed Where the Server Does Not Read

```java
@Test
void tokenInUnrecognizedHeaderIsRejected() {
    CsrfSession csrfSession = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", csrfSession.sessionCookie())
        // Not the header specified by CsrfToken.getHeaderName().
        .header("X-Unrecognized-CSRF", csrfSession.token())
        .exchange()
        .expectStatus().isForbidden();
}
```

Because the token is placed where the handler does not look, this behaves like a **missing actual token** in this fixture. Never send the token in an `Authorization` header or query string to "work around" a wrong header name; tokens must use the channel expected by the CSRF handler.

### 8.5. Empty Headers, Whitespace, and Truncated Tokens

A test matrix can cover:

| Actual Token in Request | Expected Outcome |
| --- | --- |
| No header or parameter | 403 |
| `""` (empty string) | 403 |
| `" "` or whitespace | 403 if parser preserves header |
| Truncated partial token | 403 |
| Random string of similar length | 403 |
| Valid token from the matching session | Passes CSRF |
| Valid token in an unrecognized header | 403 |

Some HTTP servers or proxies strip empty headers or reject unusual characters **before** `CsrfWebFilter` runs. To isolate token comparison, prefer valid HTTP strings and verify WebFlux actually receives the token. Malformed raw HTTP edge cases need dedicated network-layer integration tests.

### 8.6. Verifying No Side Effects Occurred

Asserting 403 alone is sometimes insufficient. In our fixture, `OrderRecorder.count()` equal to 0 proves the controller never ran side effects; in real projects, you can:

- Verify the service or repository was never invoked.
- Count test database records before and after the request.
- Assert no domain events or messages were published.
- Use transaction rollbacks and isolated test data fixtures.

Do not rely solely on the absence of `"created"` in the response body if a controller could mutate state before throwing an error. Ideally, the security filter blocks the request **before** reaching domain handlers.

## 9. Valid Token Belonging to a **Different WebSession**

A synchronizer token must be bound to the session or identity context where the server stores the expected token. Token T1 from session S1 must never work with session S2.

### 9.1. Creating Two Independent Sessions

```java
@Test
void csrfTokenFromAnotherSessionIsRejected() {
    // Two GET /csrf calls without carrying cookies from the first:
    CsrfSession first = bootstrapCsrf();
    CsrfSession second = bootstrapCsrf();

    // Do NOT use mutateWith(csrf()) on this POST.
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", second.sessionCookie())
        .header(second.headerName(), first.token())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

Both bootstrap calls must create **two distinct `WebSession` instances**. The `WebTestClient` here has no automatic cookie jar reusing `SESSION` across requests; if your test framework or custom client retains cookies automatically, ensure each bootstrap genuinely creates an independent session. You may assert the two session IDs differ in fixture tests, but **never log session IDs** in CI.

### 9.2. What Do the Results Mean?

- If T1/S2 returns 403: the token is invalid against S2's expected token.
- If T1/S2 returns 200: investigate whether the repository actually scopes tokens to sessions, check CORS/CSRF matchers, `skipExchange` test helpers, or test session isolation.
- If no POST handler exists and the server returns 404: you cannot claim the token was validated; add a positive T2/S2 control with a real handler.

Cross-session isolation distinguishes a genuine per-session policy from a **globally shared mock token** with no binding.

## 10. `_csrf` Form Parameter and JSON Header: Two Different Channels

CSRF tokens must travel in a request field browsers **do not attach automatically**. HTML forms submit a hidden input in the body; JSON fetch calls normally send an HTTP header. Tests should use whichever channel the app actually consumes.

### 10.1. Sending the Token in a URL-Encoded Form

With `ServerCsrfTokenRequestAttributeHandler` and `XorServerCsrfTokenRequestAttributeHandler` supporting form parameters, you can submit the token under `_csrf` per the server's `parameterName`:

```java
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.http.MediaType;

@Test
void formPostWithCorrectParameterIsAccepted() {
    CsrfSession csrfSession = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", csrfSession.sessionCookie())
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(
            csrfSession.parameterName(), csrfSession.token()
        ))
        .exchange()
        .expectStatus().isOk();

    assertEquals(1, recorder.count());
}
```

The `OrdersController` fixture does not require a JSON body, so form data works here; if a production controller only accepts `application/json`, test with an **HTTP header** and JSON body rather than changing content types just to test CSRF.

### 10.2. Wrong Form Parameter Name

```java
@Test
void tokenUnderWrongFormParameterIsRejected() {
    CsrfSession csrfSession = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", csrfSession.sessionCookie())
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(
            "not_the_csrf_parameter", csrfSession.token()
        ))
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

Because the parameter name is unrecognized by the request handler, the actual token is treated as missing; a valid value in the wrong field is **not** valid.

### 10.3. Do Not Put Tokens in URL Query Strings

```http
POST /orders?_csrf=secret-value HTTP/1.1
```

Sending tokens in URL query strings is discouraged: URLs leak into browser history, server/access logs, analytics, `Referer` headers, and tracing. Use headers or hidden form fields in the body and test those channels. Never put a CSRF token in `Authorization: Bearer <csrf-token>`—it is **not** an access token.

### 10.4. Header Name and Token Value Must Form a Matching Pair

| Repository / Handler | Typical Header | Testing Concern |
| --- | --- | --- |
| Default WebSession repo | `X-CSRF-TOKEN` (per token object) | Header must carry the properly formatted exposed token |
| `CookieServerCsrfTokenRepository` | `X-XSRF-TOKEN` by convention | Raw cookie token vs XOR handler may require custom resolution |
| Custom token handler | Per `CsrfToken.getHeaderName()` or configured contract | Avoid hard-coding if the app customizes the header |

In integration tests, reading `headerName` from the server bootstrap endpoint is good practice. Still, add a **frontend contract test**: does the frontend actually send the public header name documented in the API contract?

## 11. Tokens That "Look Valid" Visually Yet Fail Due to XOR/BREACH

Spring Security 6+ WebFlux defaults to `XorServerCsrfTokenRequestAttributeHandler` to mask tokens exposed via request attributes. This mitigates BREACH attacks when tokens appear in compressed responses alongside attacker-controlled content.

### 11.1. Distinguishing Raw Expected Tokens from Exposed Tokens

```text
WebSession expected token (raw): R
        |
        v
XorServerCsrfTokenRequestAttributeHandler
        |
        +-- GET /csrf #1 -> masked token M1
        |
        +-- GET /csrf #2 -> masked token M2
        |                     M1 may differ from M2
        |
        v
POST header/form: token the handler can resolve
        |
        +-- M1 or M2 from same session -> valid
        +-- raw R passed directly to masked handler -> may get 403
```

**Never conclude** the token rotated solely because the JSON token differed between two GET calls; with the default XOR handler, changing exposed masked values is normal. Tests should verify round-trip acceptance rather than equating masked string equality with token lifetime.

### 11.2. Why `CookieServerCsrfTokenRepository.withHttpOnlyFalse()` Alone Is Not Enough

In an SPA, you might configure:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()
));
```

JavaScript reads the `XSRF-TOKEN` cookie and sends the raw token in `X-XSRF-TOKEN`. However, the repository only specifies **where the expected token is stored and loaded**; the request handler decides **how the actual token is resolved/decoded**. If the handler expects a masked token, a raw header request can fail with 403 even though the cookie and header strings are identical.

| Scenario | `XSRF-TOKEN` Cookie | `X-XSRF-TOKEN` Header | Analysis |
| --- | --- | --- | --- |
| SPA omits header | Present | Missing | CSRF protection must reject |
| Frontend sends wrong header | Present | Different raw token | Must reject |
| Raw header matches cookie, handler expects masked | Present | Identical raw token | May be rejected due to **handler incompatibility** |
| Handler designed for raw cookie header | Present | Identical raw token | Succeeds if other policies allow |

**How to handle:** read the Reference Guide for your exact WebFlux version and choose a `ServerCsrfTokenRequestHandler` suited to your SPA. Switching to `ServerCsrfTokenRequestAttributeHandler` is one option, though it **removes BREACH masking**—evaluate that risk rather than disabling it just to make a test pass. Stricter setups can use a custom handler supporting raw SPA headers while still masking tokens exposed in HTML, backed by regression tests.

### 11.3. Writing Tests for the Exact SPA Contract

A test suite should verify **at minimum**:

1. Bootstrap GET initializes a token for the target origin/session.
2. The exposed token follows the contract (JSON/header/cookie) and is not publicly cached.
3. JavaScript sends the **expected header name and token format**.
4. POST without the header gets 403.
5. POST with an invalid raw header gets 403.
6. POST with a valid header is accepted.
7. Login/logout rotates or updates tokens/sessions per the expected lifecycle.

`mutateWith(csrf())` can pass at the very same time a real frontend fails with 403 due to token format mismatch. That is why **HTTP round-trip and browser E2E tests** are essential.

## 12. Expired Tokens or Tokens Cleared After Login/Logout

Tokens follow the repository and session lifecycle. A once-valid token is **not guaranteed** to stay valid after logout, session timeout, session ID rotation, or an authentication strategy change.

### 12.1. Reusing an Old Token Without a Session Cookie

In a mock context, we can test **an old token sent without its session cookie**; note this tests *session mismatch*, not real elapsed timeout:

```java
@Test
void tokenWithoutOriginalSessionIsRejected() {
    CsrfSession old = bootstrapCsrf();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        // Intentionally OMIT Cookie: SESSION=old.sessionCookie()
        .header(old.headerName(), old.token())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, recorder.count());
}
```

To verify **time-based session expiration**, use a controllable test session manager/clock or a live session store with controlled TTL rather than treating cookie omission as proof of timeout.

### 12.2. After Logout

```text
GET /csrf -> (S1, T1)
POST /login  (credentials, S1, T1)
GET /csrf -> (S2, T2)  [if strategy rotates token/session]
POST /orders with S2,T2 -> allowed
POST /logout with S2,T2 -> clears authentication/session/token
POST /orders with old session/token -> must not be processed
GET /csrf -> bootstrap new token before next unsafe request
```

This sequence must be **tested with real form login/logout or real auth mechanisms**, not `mockUser()`: a mock principal does not execute `CsrfAuthenticationStrategy`, `CsrfServerLogoutHandler`, or session rotation. To test a CSRF-protected logout endpoint, submit the valid token before the session is destroyed.

### 12.3. Technical Requirements for a Logout/Session Test

| Step | State Preserved | What to Verify |
| --- | --- | --- |
| Initial bootstrap | Session cookie + token | Token is persisted and accepted |
| Login | Username/password + CSRF token | Session authenticated and rotated/preserved per strategy |
| Post-login request | Latest cookie + fresh token | User authorized; old token not blindly reused |
| Logout | Cookie + valid CSRF token | Logout succeeds and context/session cleared |
| Post-logout request | Old cookie/token | Must not trigger side effects |

If logout returns 200/302 yet the user can still call a protected API with the old cookie, that is an authentication/session lifecycle bug; never mark the test PASS just because logout returned no error.

### 12.4. Session Fixation and Token Reuse

Even if the raw token bytes remain unchanged, the server may rotate the session ID or change token repository scope after authentication. To avoid false tests:

- Do not pin the pre-login cookie across all subsequent requests.
- Capture any updated `Set-Cookie` headers after login/logout.
- Do not assume tokens always rotate at the exact same moment across every version/config.
- Test the **desired security property**: a token from a prior state cannot execute unauthorized state changes.
- For multi-replica rollouts, verify Spring Session/Redis serialization and shared session store behavior.

## 13. Missing/Invalid Bearer JWT: How Does It Differ from CSRF?

For a **Bearer-only API** (never accepting browser auto-attached credentials), a threat model may justify exempting that API chain from CSRF. However, a missing or invalid `Authorization: Bearer ...` header is an **authentication** issue, not `CsrfWebFilter`.

### 13.1. Matrix to Avoid Confusing 401 and 403

| Bearer Token State | Chain CSRF Setting | Typical Expectation |
| --- | --- | --- |
| No Bearer token, protected GET API | Irrelevant for GET | 401 |
| Bad signature / expired Bearer, GET API | Irrelevant for GET | 401 |
| Valid Bearer missing `SCOPE_orders:write`, GET/POST API | Depends on chain | 403 authorization once authenticated |
| Valid Bearer, browser chain POST missing CSRF | Enabled | 403 CSRF |
| Valid Bearer, API chain *exempted per threat model* | Explicitly exempted | Proceeds to authorization/handler |

Without checking chain matchers and CSRF rules first, never assume a POST without a Bearer token always returns 401: `CsrfWebFilter` might reject it earlier with 403. Use a **protected GET API** to verify 401 authentication without CSRF interference.

### 13.2. Two-Security-Chain Pattern

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
@Order(1)
SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .pathMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyExchange().authenticated()
        )
        // ONLY when clients/API never accept cookies or credentials
        // auto-sent by browsers; policy must be reviewed and approved.
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(resource -> resource
            .jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browser(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**", "/csrf").permitAll()
            .anyExchange().authenticated()
        )
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

This is an **alternative configuration** replacing the single-chain fixture in Section 5—do not load both uncontrolled. Running the Resource Server requires configuring a decoder/issuer, CORS, and security headers. `csrf.disable()` applies strictly to the reviewed Bearer-only API chain, **never** to the browser chain.

### 13.3. Mock JWT Tests Permissions, Not Signatures

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void jwtWithoutRequiredScopeIsForbidden() {
    // Meaningful ONLY with the API chain and an /api/orders/42 handler.
    client.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
        .get().uri("/api/orders/42")
        .exchange()
        .expectStatus().isForbidden();
}
```

`mockJwt()` injects authentication into the mock exchange—it **never verifies signatures, issuers, or expiry**. To test invalid Bearer tokens, send real HTTP requests through a test decoder/issuer to the Resource Server, verifying bad/expired signatures return 401; keep those separate from negative CSRF tests.

## 14. CORS Preflight: OPTIONS Without a Token Is Not a CSRF Failure

An SPA at `https://app.example.com` calling an API at `https://api.example.com` with JSON and a custom `X-CSRF-TOKEN` header can trigger an OPTIONS preflight from the browser:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflights normally **do not send session cookies**, and the default CSRF matcher does not require a token for OPTIONS. Therefore, if OPTIONS returns 401 or 403, check your **CORS source, authentication filter ordering, or proxy**—do not add `csrf()` to fake an unnecessary token.

### 14.1. Creating a Reactive CORS Configuration

In a variant of the test fixture, add this configuration:

```java
package com.example.protection.reactivetest;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveTestCorsConfig {

    @Bean
    CorsConfigurationSource allowedOrigins() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cors.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cors);
        return source;
    }
}
```

Update the **test variant's chain bean**, replacing the method in Section 5.2:

```java
// Update method signature to inject Reactive CorsConfigurationSource.
SecurityWebFilterChain web(
        ServerHttpSecurity http,
        CorsConfigurationSource allowedOrigins) {

    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/public/**", "/csrf").permitAll()
            .pathMatchers("/admin/**").hasRole("ADMIN")
            .anyExchange().authenticated())
        .cors(cors -> cors.configurationSource(allowedOrigins))
        .csrf(Customizer.withDefaults())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This snippet is a **replacement method**, not a second bean alongside the first. Load `ReactiveTestCorsConfig.class` into your test context. Note that `org.springframework.web.cors.reactive.CorsConfigurationSource` is **distinct** from Servlet `org.springframework.web.cors.CorsConfigurationSource`.

### 14.2. Testing Valid and Invalid Preflight Origins

```java
@Test
void allowedOriginPreflightDoesNotNeedCsrf() {
    client.options().uri("/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin",
            "https://app.example.com");
}

@Test
void untrustedOriginDoesNotGetCorsPermission() {
    client.options().uri("/orders")
        .header("Origin", "https://untrusted.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

These tests target the fixture with the CORS source from Section 14.1. Never use `mutateWith(csrf())` on OPTIONS. Untrusted origins may receive 403 or another status depending on handlers/gateways, but must never receive an allow-origin header for credentialed cross-origin requests.

### 14.3. POST After Preflight Still Requires CSRF

```text
OPTIONS /orders -> CORS source checks Origin/Method/Headers
                -> may return 200/204

POST /orders    -> Browser sends cookie/session per policy
                -> CSRF matcher sees unsafe method
                -> actual token must be present and match
                -> authorization/handler proceeds
```

If preflight passes yet POST returns 403, debug **token source, `WebSession`, request handler, and authorization**. `Access-Control-Allow-Origin` does not synchronize CSRF tokens with sessions.

## 15. HTTP Firewall, URL Routing, and Input Errors Can Mask Token Failures

Starting in Spring Security 6.4, Reactive `WebFilterChainProxy` supports `StrictServerWebExchangeFirewall`. A URL like `/admin;mode=1/report` or an unusual method can be rejected **before** `CsrfWebFilter`. An HTTP 400 response is not evidence of an invalid token.

| Request | First Layer to Investigate | Typical Status |
| --- | --- | --- |
| POST `/orders` no token, valid user | CSRF | 403 |
| POST `/orders` bad token, right session | CSRF | 403 |
| POST `/orders` valid token, USER unauthorized | Authorization | 403 |
| GET `/admin/report` unauthenticated | Authentication | 401 or redirect |
| GET `/admin;v=1/report` | Firewall / HTTP parser | 400 or edge status |
| POST `/unknown` with valid token | Router / authorization | 404/401/403 per chain |
| PUT `/orders` unsupported by handler | Router, after security checks | 405 once filters pass |

### 15.1. Dedicated Firewall Unit Test

To verify firewall behavior without altering the CSRF fixture, use `MockServerWebExchange` and `StepVerifier`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void strictFirewallRejectsSemicolonPath() {
    var firewall = new StrictServerWebExchangeFirewall();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/admin;role=1/report")
    );

    StepVerifier.create(
        Mono.defer(() -> firewall.getFirewalledExchange(exchange))
    )
        .expectError(ServerExchangeRejectedException.class)
        .verify();
}
```

This is a **standalone firewall** test requiring Spring Security 6.4+. It does not prove the WebFlux runtime uses that exact firewall instance. Add `WebTestClient` and public staging HTTP tests to verify bean wiring and proxy normalization.

### 15.2. Proxies Can Rewrite Requests Before Spring Sees Them

```text
Client: GET /portal/admin%2Freports
        |
        v
Ingress/proxy: strip prefix, decode/normalize? reject?
        |
        v
Reactor Netty: parse request URI
        |
        v
StrictServerWebExchangeFirewall
        |
        v
SecurityWebFilterChain matcher + CsrfWebFilter + handler
```

When writing negative CSRF tests, always use a **canonical URL** such as `/orders`; combining a malformed path with a bad token may stop at the HTTP firewall instead of isolating CSRF. Keep raw URL tests in a separate suite covering ingress behavior.

## 16. Slice Tests, Full Contexts, and Real HTTP Servers

### 16.1. `@WebFluxTest` May Omit Custom Security Chains

Spring Boot's `@WebFluxTest` focuses on the WebFlux slice; it **does not guarantee** automatic loading of custom `SecurityWebFilterChain`, token repository, or request handler beans. If config is omitted, tests can run under a default chain that differs from production.

Spring Boot 3.5 example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@WebFluxTest(OrdersController.class)
@Import({SecurityTestFixtureConfig.class, SliceBeans.class})
class OrdersCsrfSliceTest {
    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
```

`SliceBeans` represents a **project-supplied test configuration** providing `OrderRecorder`, user stores, or required dependencies—not a built-in Spring class; this snippet is a slice skeleton. For a self-contained runnable fixture without Boot, use `@SpringJUnitConfig` from Section 5.4.

Spring Boot 4 updates test annotation packages:

```java
// Boot 4:
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

Do not mix Boot 3.5 and Boot 4 imports in the same file. To test the **entire application context**, use `@SpringBootTest` with real WebFlux Security beans.

### 16.2. Default `@SpringBootTest` Does Not Start a TCP Server

```java
@SpringBootTest
class FullContextCsrfPolicyTest {
    @Autowired ApplicationContext context;

    @Test
    void unsafeRequestWithoutTokenIsRejected() {
        WebTestClient c = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();

        c.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

With `@SpringBootTest`'s default mock `webEnvironment`, the client remains a **mock `WebTestClient`** and does not pass through a live HTTP server or ingress. Full contexts wire Security beans closer to production than slices, though they require test profiles or services for dependencies.

### 16.3. Real HTTP Servers: Do Not Use the `csrf()` Mock Mutator

`@SpringBootTest(webEnvironment = RANDOM_PORT)` or `WebTestClient.bindToServer()` sends HTTP requests over the network. `SecurityMockServerConfigurers.CsrfMutator` targets a **mock `WebHttpHandlerBuilder`**, not real HTTP connectors.

With a `WebTestClient` bound to a live port, send the cookie and header token obtained from `GET /csrf`:

```java
// Fragment inside a live HTTP test, assuming variables come from bootstrap:
http.post().uri("/orders")
    .cookie("SESSION", sessionCookieValue)
    .header(headerName, csrfToken)
    .headers(headers -> headers.setBasicAuth(
        "alice", "test-only"))
    .exchange()
    .expectStatus().isOk();
```

`http` must be a `WebTestClient` configured for the live server, and `sessionCookieValue`, `headerName`, and `csrfToken` must come from a valid bootstrap call. `mockUser()` or `@WithMockUser` on the test thread **will not** authenticate TCP requests. Negative live-HTTP tests also need real Basic/Bearer credentials to isolate CSRF from authentication.

### 16.4. Cookies and Browser Rules Are Not Fully Simulated

A mock `WebTestClient` is not Chrome: it does not enforce `SameSite`, third-party cookie restrictions, Fetch credentials modes, or CSP. `WebTestClient.bindToServer` hits a real server, yet is still not a browser engine. Accordingly:

- Mock context: fast, deterministic CSRF and authorization policy tests.
- Live HTTP: real token repository/handler, HTTP parser, and authentication.
- Browser E2E over HTTPS ingress: `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` cookies, CORS preflight, CSP/HSTS, redirects, and proxy rewrites.

If a browser omits the `WebSession` cookie cross-origin, mock token tests can pass while the live app returns 403 or 401. That is why public-path verification is indispensable.

## 17. Diagnosing Missing or Invalid Token Failures

### Issue A — POST **Without a CSRF Token** Still Returns 200

This is a critical signal to investigate:

- Did a shared test client retain `mutateWith(csrf())` without you noticing?
- Did `WebTestClient` use `bindToController`, bypassing Security WebFilters?
- Does the matching `SecurityWebFilterChain` call `csrf.disable()`?
- Did `csrf.ignoringExchangeMatchers(...)` exempt the URL?
- Did an `@Order(1)` API chain with a broad matcher capture browser POSTs?
- Did a global test WebFilter or custom handler call `CsrfWebFilter.skipExchange`?

**Fix:** build a completely fresh request with a valid principal and URL, without `csrf()`, inspect the matched chain, and verify the negative assertion. Never change the expected status to 200 just to silence a failing suite.

### Issue B — Tokenless POST Returns 401, Looking Like CSRF Did Not Run

401 can come from the authentication entry point. Test `mockUser("alice")` on a tokenless POST to test CSRF independently; if it still returns 401, verify mock security support and chain matching. A Bearer-only API exempted from CSRF per threat model may legitimately respond 401 when missing an access token—that is not a browser-chain CSRF flaw.

### Issue C — POST with Invalid Token Returns 403, Yet Unclear Which Filter Rejected It

403 can also originate from authorization or CORS. Use three controls:

1. Private GET with an unauthorized user to verify authorization.
2. POST with an authorized user and the **valid bootstrapped token** as a positive control.
3. POST with the same user/session and an **invalid token** to isolate CSRF.

If the positive POST still gets 403, you cannot attribute the failure to the invalid token. Inspect `CsrfWebFilter`, request handler, repository, chain matchers, and sanitized logs/metrics.

### Issue D — `csrf().useInvalidToken()` Fails to Compile

This confuses WebFlux with Servlet's `SecurityMockMvcRequestPostProcessors.csrf()`. WebFlux's `SecurityMockServerConfigurers.CsrfMutator` **does not provide** that method. Send an invalid actual HTTP header from Section 8 with a bootstrapped `WebSession`, **without `mutateWith(csrf())`**.

### Issue E — `csrf()` Passes, Yet Real JSON/Header Token Returns 403

The helper tests a mock-valid condition; it does not verify raw/XOR format, repositories, or session cookies. Check:

- Does `GET /csrf` consume `Mono<CsrfToken>`?
- Is the real repository `WebSessionServerCsrfTokenRepository`, cookie-based, or custom?
- Does the request handler expect an XOR-masked token?
- Does the header name match `CsrfToken.getHeaderName()`?
- Was the `SESSION` cookie from GET sent back on POST?
- Does the user have sufficient authority once past CSRF?

### Issue F — `GET /csrf` Returns No Token or Fails with 500

`CsrfWebFilter` may not be active on that chain, the endpoint may be excluded by a security matcher, or the controller may read the exchange attribute before the filter exposes it. Inspect `@Order`/`securityMatcher` and the request handler. Never replace a null token with a hard-coded string; that only hides missing Security wiring.

### Issue G — No `Set-Cookie: SESSION` Header

The default token repository requires `WebSession` to be created and saved. Check whether GET consumed the token publisher, whether the response committed, and inspect the session manager, cookie name, Spring Session config, and cookie attributes. If the app uses `CookieServerCsrfTokenRepository`, the contract differs—do not force assertions for `SESSION`.

### Issue H — Same-Session Token Works in Tests Yet Fails from the SPA

The frontend may be sending the raw `XSRF-TOKEN` cookie while the handler expects an XOR-masked token, or sending `X-CSRF-TOKEN` when the backend expects `X-XSRF-TOKEN`. Test raw HTTP exchanges matching the API's public contract, then run browser E2E over the real origin. Never disable CSRF to work around it.

### Issue I — Old Token Unexpectedly Rejected After Login/Logout

This may be the **intended secure behavior** if the authentication or logout strategy cleared the token. The SPA must bootstrap a new token and use the latest session cookie. Never grab a pre-login token and reuse it blindly across all subsequent POSTs.

### Issue J — Token from Session S1 Accepted with Session S2

Investigate immediately: did the client truly create two independent sessions? Is the repository returning a fixed singleton token? Did a test helper skip the filter? Is CSRF enabled on the chain? An S1/S2 test also needs a **positive T2/S2** control to confirm the endpoint and permissions still work.

### Issue K — OPTIONS Preflight Returns 401/403

OPTIONS does not require CSRF under the default matcher. Check the **Reactive** `CorsConfigurationSource`, allowed origins/methods/headers, filter ordering, and proxy rules. `permitAll()` on OPTIONS does not emit CORS headers; `csrf()` does not fix CORS either.

### Issue L — POST with Invalid Token Returns 404 or 405 Instead of 403

If the request falls outside Spring Security chains or a CSRF matcher exempts the URL, the router handles it and may return 404/405. Alternatively, a custom rejection handler may alter the status. Verify the endpoint exists, the HTTP method matches, the fallback chain is active, and the filter ran. Never assume "the token was accepted" merely because 403 did not appear.

### Issue M — Invalid JWT Test Always Returns 403 Instead of 401

If a POST hits a browser chain with CSRF enabled and no token, CSRF may reject it before JWT authentication runs. To test the **JWT decoder** and 401 responses, send a protected GET with an invalid Bearer token against the real Resource Server chain; if testing POST, ensure the chain's CSRF policy is explicitly accounted for.

### Issue N — Token/Session Tests Flake Intermittently Under Parallel Execution

Tests sharing an `ApplicationContext`, an `OrderRecorder`, or a cookie jar can leak state. This lesson's fixture resets its counter in `@BeforeEach` assuming sequential execution. If your project enables parallel test execution, isolate state per request/test instance or use separate fixtures/sessions rather than sharing cookies or tokens across tests.

### Issue O — Real HTTP Test Rejects `csrf()` Mutator

`CsrfMutator` requires a mock `WebHttpHandlerBuilder`; it does not transmit tokens over TCP like a real HTTP client. With `RANDOM_PORT` or `bindToServer`, bootstrap the token, preserve cookies, and send headers or form fields like a real browser. `@WithMockUser` on the test thread cannot authenticate network requests either.

## 18. Recommended Regression Matrix

| ID | Request | Session / Auth | Actual CSRF Token | Expectation |
| --- | --- | --- | --- | --- |
| R01 | GET `/public/ping` | Anonymous | None | 200 |
| R02 | GET `/admin/report` | USER | None | 403 authorization |
| R03 | GET `/admin/report` | ADMIN | None | 200 |
| R04 | POST `/orders` | Mock USER | No `csrf()` | **403**, handler not invoked |
| R05 | POST `/orders` | Mock USER | `mutateWith(csrf())` | 200, handler invoked |
| R06 | GET `/csrf` | Anonymous | N/A | Token response, session saved |
| R07 | POST `/orders` | USER + S1 | Missing header | **403**, handler not invoked |
| R08 | POST `/orders` | USER + S1 | `"invalid-test-token"` | **403** |
| R09 | POST `/orders` | USER + S1 | Token T1 from S1 | **200** |
| R10 | POST `/orders` | USER + S1 | T1 in unrecognized header | **403** |
| R11 | POST `/orders` | USER + S2 | Token T1 from S1 | **403** |
| R12 | POST `/orders` | USER, no S1 | Token T1 | **403** |
| R13 | Form POST `/orders` | USER + S1 | Valid `_csrf` | 200 |
| R14 | Form POST `/orders` | USER + S1 | Wrong parameter name | **403** |
| R15 | POST `/orders` after logout | Old session | Old token | Rejected |
| R16 | OPTIONS `/orders` | No cookie | None | CORS decides; no CSRF required |
| R17 | GET `/api/private` | No Bearer | N/A | 401 on Bearer-only API |
| R18 | GET `/api/private` | Bad-signature JWT | N/A | 401 with real decoder |
| R19 | GET `/api/admin` | JWT missing scope | N/A | 403 authorization |
| R20 | GET URL with semicolon | Any | N/A | Firewall/parser rejects per policy |

Keep **negative and positive controls in the same fixture with real Security**. If a suite contains only 403 tests with no matching 200s, tests may pass simply because the app rejects every request, routes are unmapped, or authentication always fails.

### 18.1. Confidence Tiers

| Test Tier | Confidence for CSRF | Limitations |
| --- | --- | --- |
| `mutateWith(csrf())` mock test | Proves flow once CSRF condition is met | Does not verify actual token matching |
| Mock `WebTestClient` with `GET /csrf` + cookie/header | Repository/handler + session in mock context | Does not test TLS/proxy/browser rules |
| Live TCP `WebTestClient` | Real HTTP parser, Basic/JWT providers, cookies, filters | May bypass production CDN/ingress |
| Browser E2E via HTTPS staging | Browser cookies, CORS, CSP, HSTS, redirects, token bootstrap | Requires production-like environment |

### 18.2. Critical Release Gate

**Block release** if a cookie-backed browser POST without a token still executes business logic, or if a token from another session can mutate state contrary to policy. Never relax the CSRF matcher because a frontend fails to send tokens properly; fix token bootstrapping, handlers, or cookies, then re-run negative tests.

## 19. Maintainable Workflow for Missing/Invalid CSRF Token Tests

1. **Confirm stack and versions:** Spring WebFlux, `ServerHttpSecurity`, `spring-security-test`, and Spring Boot BOM.
2. **Classify the request:** unsafe method, browser auto-sent credentials vs Bearer-only API?
3. **Select the right chain:** `@Order`, `securityMatcher`, fallback, and `authorizeExchange`.
4. **Keep CSRF enabled:** never disable it to silence a 403 before diagnosing the root cause.
5. **Wire test security:** `bindToApplicationContext(...).apply(springSecurity())` with custom security beans.
6. **Write missing-token negative test:** authenticated USER, canonical POST path, no `csrf()`, assert 403 and zero side effects.
7. **Write positive mock control:** same USER/POST with `mutateWith(csrf())`, assert handler execution.
8. **Add token bootstrap:** consume `Mono<CsrfToken>` and return a token envelope from a safe GET endpoint.
9. **Test repository round-trip:** within the same `WebSession`, test missing, invalid, valid, wrong-location headers, and S1's token inside S2.
10. **Test token lifecycle:** login/logout/session timeout and cookie rotation via real authentication.
11. **Test alongside CORS/SPA:** origin allowlist, properly formatted CSRF header, `SameSite`/`Secure`, and XSS/CSP.
12. **Verify public HTTP:** staging behind an HTTPS reverse proxy, without assuming edge statuses alone prove which filter ran.
13. **Run in CI:** keep test state isolated; log sanitized failure reasons without leaking tokens or sessions.

## 20. Practice Exercises

### Exercise 1 — Building the Standard Negative/Positive Pair

Use the WebFlux fixture from Section 5. Write `POST /orders` as an authenticated USER without `csrf()`, asserting 403 and counter 0. Write a second request with the same principal and `csrf()`, asserting 200 and counter 1. Explain why the second test alone is insufficient.

### Exercise 2 — Invalid Token with Valid Session

Create `GET /csrf` returning `TokenEnvelope` and a session cookie. Without calling `csrf()`, send a POST with `"invalid-test-token"` and another POST with the real token. Assert 403 and 200, and verify the handler is not invoked on the invalid-token request.

### Exercise 3 — Valid Token in the Wrong Location

Send the real token in `X-Unrecognized-CSRF`, then switch to the `headerName` returned by the endpoint. Why does the exact same token string yield 403 in one request and succeed in the other?

### Exercise 4 — Two WebSessions

Bootstrap two independent sessions S1/T1 and S2/T2. Send a POST with S2/T1 expecting 403, followed by S2/T2 expecting success, without any CSRF bypass helper. Explain why testing cross-session isolation matters.

### Exercise 5 — Form Parameters

Use `BodyInserters.fromFormData` to submit the hidden `_csrf` parameter per the server's `parameterName`. Test missing, wrong parameter name, and valid values. Explain why production controllers accepting only JSON should be tested with headers instead of form bodies.

### Exercise 6 — Raw vs XOR-Masked Tokens

Call the same token endpoint with the default `WebSessionServerCsrfTokenRepository` and `XorServerCsrfTokenRequestAttributeHandler`. Fetch the token twice in the same session and examine the difference. Then evaluate `CookieServerCsrfTokenRepository` raw cookies and design a compatible handler rather than disabling BREACH masking for a failing test.

### Exercise 7 — Login/Logout and Stale Tokens

Create a form-login fixture with a test user store. Bootstrap S1/T1, perform a real login, capture any rotated token/session, test a POST, then log out. Send a negative request after logout using the old cookie and token. Explain why `mockUser()` cannot test login-success token rotation.

### Exercise 8 — JWT and CSRF Are Different Tokens

Build a Bearer-only Resource Server API chain and a browser fallback chain. Verify protected API GET without JWT → 401, JWT with wrong scope → 403, and browser POST without CSRF → 403. Never use `csrf()` to stand in for a valid JWT or `mockJwt()` to prove signature decoding.

### Exercise 9 — CORS Preflight

A cross-origin frontend sends JSON POST requests with `X-CSRF-TOKEN`. Write OPTIONS tests for allowed and untrusted origins **without adding the csrf mutator**. Then issue a tokenless POST to confirm a separate 403. Why does a 200 CORS response not cause POST to pass CSRF automatically?

### Exercise 10 — Browser and Ingress

Write a browser E2E test against HTTPS staging: fetch the CSRF envelope, store the session cookie, send the right header, and test missing/invalid tokens. Verify `Secure`/`SameSite` cookies, CSP, and HSTS on public HTML. Evaluate request paths after proxy rewrites without logging token or session values in test reports.

## 21. Pre-Merge Checklist for Negative Token Tests

- [ ] Verified whether the target is a **CSRF token** or a **Bearer access token**; the two have distinct threat models and error semantics.
- [ ] WebFlux tests use Reactive `SecurityMockServerConfigurers`, never Servlet `MockMvc` post processors.
- [ ] `spring-security-test` matches the resolved Security, Framework, and Boot versions.
- [ ] Mock test clients use `bindToApplicationContext(...).apply(springSecurity())` with a context containing the real chain.
- [ ] Tests target valid URLs, HTTP methods, and existing handlers; 404/405 are not confused with 403 CSRF rejections.
- [ ] Negative POST **without** `mutateWith(csrf())` and with an authorized user expects 403.
- [ ] Positive POST with the same principal and `mutateWith(csrf())` reaches the handler.
- [ ] When testing real tokens, `GET /csrf` consumes `Mono<CsrfToken>` and returns the handler-compatible token.
- [ ] `WebSession`/cookie tests preserve state from bootstrap to POST and never call `csrf()` on round-trip POSTs.
- [ ] Missing, invalid, wrong-header, wrong-parameter, and cross-session tokens are all rejected.
- [ ] A **same-session valid-token** positive control accompanies cross-session S1/S2 tests.
- [ ] Tests never assume `csrf().useInvalidToken()` exists in WebFlux.
- [ ] Raw `XSRF-TOKEN` cookies are distinguished from XOR-masked values exposed by the request handler.
- [ ] Stale tokens after login, logout, or session expiry are tested through real auth/session flows when part of the contract.
- [ ] OPTIONS preflights are not treated as CSRF failures; CORS sources use the Reactive stack.
- [ ] Browser session chains keep CSRF enabled even when a Bearer-only API chain exempts CSRF.
- [ ] CSP/HSTS, HTTP firewall, session cookie flags, and authorization have separate regression tests.
- [ ] `@WebFluxTest` includes custom chains, repositories, handlers, and test dependencies.
- [ ] Live HTTP server tests do not use the `csrf()` mock mutator; requests carry real Basic/JWT credentials and CSRF cookies/headers.
- [ ] Browser/HTTPS staging tests verify cookie `SameSite`/`Secure`/`Domain`/`Path` and cross-origin CORS.
- [ ] Handlers, repositories, and negative tests never log, hard-code, or expose real tokens, session IDs, JWTs, or passwords.
- [ ] Suite includes side-effect assertions confirming rejected requests **do not** create data or trigger events.

## 22. Official References

1. [Spring Security — Testing with CSRF (Reactive WebTestClient)](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `mutateWith(csrf())` syntax and test-support scope.
2. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `bindToApplicationContext` and `apply(springSecurity())`.
3. [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — default `WebSession` repository, cookie repository, token request handlers, BREACH/XOR, and form/header handling.
4. [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html) — default matcher, `WebFilter` contract, request handler, and `skipExchange`.
5. [Spring Security API — WebFlux CSRF package](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/package-summary.html) — `CsrfException`, `CsrfToken`, `ServerCsrfTokenRepository`, and request handlers.
6. [Spring Security API — XorServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html) — masking and raw-token resolution.
7. [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html) — `csrf`, `mockUser`, and `springSecurity` test mutators.
8. [Spring Security source — SecurityMockServerConfigurers](https://github.com/spring-projects/spring-security/blob/main/test/src/main/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.java) — inspect `CsrfMutator` implementation, especially mock `WebHttpHandlerBuilder`; when debugging, select the tag/branch **matching your dependency version** rather than treating `main` as a permanent contract.
9. [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html) — `authorizeExchange`, roles/authorities, and chain semantics.
10. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html) — handling preflight before authentication and origin/method/header allowlists.
11. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`, `SecurityWebFilterChain`, and multi-chain setups.
12. [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) and [Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — HTTP protection layers independent of CSRF.
13. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — mock context vs live TCP server binding.
14. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`, `@SpringBootTest`, and version-specific web test setup.
15. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site-Request-Forgery-Prevention_Cheat_Sheet.html) — threat model, synchronizer tokens, defense in depth, and cookie controls.

**Self-assessment:** Why should a POST missing a CSRF token be tested with an authenticated user? If both the negative and positive tests return 403, what can you conclude? Why should you not use `csrf()` to test invalid tokens in WebFlux? When fetching a real token from `GET /csrf`, what data must be carried into the POST? Why must token T1 from S1 be rejected with S2, and why can XOR-masked tokens differ across two GETs? Why do a tokenless GET or a cookieless OPTIONS preflight not mean CSRF is disabled? How do you distinguish a CSRF 403, an authorization 403, and a JWT 401? Finally, when do mock tests pass while real HTTP server or HTTPS browser tests are still required?
