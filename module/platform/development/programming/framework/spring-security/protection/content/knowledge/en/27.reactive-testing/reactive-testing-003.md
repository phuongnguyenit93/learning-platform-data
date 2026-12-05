# SecurityMockServerConfigurers.csrf() and Valid Tokens

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Focus:** Using `SecurityMockServerConfigurers.csrf()` with `WebTestClient` to write CSRF tests for Spring Security **WebFlux/Reactive**, while distinguishing a *mock test request treated as CSRF-valid* from transmitting **real CSRF tokens** via `WebSession`, cookies, headers, or forms.  
> **Scope:** Spring Security 6.5/7.x, Spring WebFlux, `spring-security-test`, Spring Boot 3.5/4.x. Examples assume an HTTP application using sessions/cookies or credentials browsers can auto-send; policies for Bearer-only APIs must be decided separately based on a threat model.

## 1. Why Are Dedicated CSRF Tests Needed in WebFlux?

A browser logged in to `https://shop.example.com` can automatically attach its session cookie when sending requests to that site. If the application has a state-changing `POST /orders` endpoint, an untrusted site can try to trick the browser into submitting that POST while the user is still logged in. Authentication alone only tells the server the sender **holds a valid session**; it does not prove the request originated from an intentional action inside the application.

CSRF (*Cross-Site Request Forgery*) addresses part of this threat using a secret token bound to the client/session. For unsafe HTTP methods, the server requires the client to explicitly send the token via a channel such as a header or form field—**not a value the browser automatically attaches like a session cookie**.

```text
Legitimate Browser                      Malicious Website
       |                                        |
 Auto-sent session cookie              Can cause browser to send cookie
       |                                        |
 X-CSRF-TOKEN: legitimately fetched    Cannot know the token to send
       |                                        |
       +------------------------+---------------+
                                |
                                v
                 Spring WebFlux: CsrfWebFilter
                      Valid token?       CSRF Decision
                        /     \
                      Yes      No
                      |         |
              Continue authz   Usually 403
              & controller
```

In tests, if you only check that `GET /orders` returns 200 or that an authenticated user can POST using a test helper without a negative test, you can miss a bug where **CSRF was accidentally disabled in the chain**. This lesson builds a test suite that proves both rejected and allowed behaviors.

### Learning Outcomes

After completing this lesson, you will be able to:

1. Import `SecurityMockServerConfigurers.csrf()` from the right Reactive package and integrate it with `WebTestClient`.
2. Use `mutateWith(csrf())` for valid POST/PUT/PATCH/DELETE requests in mock tests without confusing it with Servlet MockMvc `csrf()`.
3. Distinguish authentication (`mockUser`/`mockJwt`) from CSRF verification, and interpret HTTP 401/403 correctly.
4. Set up `bindToApplicationContext(...).apply(springSecurity())` and ensure the custom `SecurityWebFilterChain` is actually loaded in the test context.
5. Write negative tests without a token, positive tests with `csrf()`, and independent tests sending real or invalid tokens via `WebSession`.
6. Understand `CsrfWebFilter`, `ServerCsrfTokenRepository`, `ServerCsrfTokenRequestHandler`, and BREACH masking in WebFlux 6/7.
7. Avoid mistaking a test helper for real browser protection, token bootstrapping, CORS, session rotation, or CSP/HSTS/firewall layers.

## 2. Which API Is `csrf()`?

The `csrf()` used in this lesson is a static method on:

```java
org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers
```

It returns a `SecurityMockServerConfigurers.CsrfMutator` that can be applied when configuring `WebTestClient`. The Spring Security Reference Guide illustrates:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

client.mutateWith(csrf())
    .post()
    .uri("/login")
    .exchange();
```

Official meaning: **satisfies the CSRF requirement for a test request**. This is useful when your primary goal is testing authorization, controllers, or form login in an application where **CSRF remains enabled**. It does not replace `csrf.disable()` on the server and does not turn off production CSRF policy.

### 2.1. Distinguish Three Similar-Looking Names

| Name | API | Scope |
| --- | --- | --- |
| `SecurityMockServerConfigurers.csrf()` | WebFlux **test** support | Used with `WebTestClient.mutateWith(...)` |
| `ServerHttpSecurity.csrf(...)` | WebFlux **runtime** security DSL | Configures CSRF in `SecurityWebFilterChain` |
| `SecurityMockMvcRequestPostProcessors.csrf()` | Servlet **test** support | Used with `MockMvc` and `.with(csrf())` |

Example **invalid in WebFlux**:

```java
// WRONG: MockMvc post processor is not a WebTestClient configurer.
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

client.mutateWith(csrf());  // Incompatible API type
```

Example **correct**:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

client.mutateWith(csrf())
    .post().uri("/orders")
    .exchange();
```

### 2.2. Version Availability

`SecurityMockServerConfigurers` has existed in the Reactive test API since Spring Security **5.0**. `csrf()` appears in the 5.8, 6.5, and 7.x Javadocs—it is not a brand-new 7.0 method. However, **how the framework handles CSRF tokens at runtime** has evolved (such as XOR/BREACH request handlers since 6.0), so real-token tests must match your version.

| Component | 5.8 | 6.5 | 7.x |
| --- | --- | --- | --- |
| WebTestClient `csrf()` test mutator | Yes | Yes | Yes |
| `CsrfWebFilter` in WebFlux | Yes | Yes | Yes |
| Default runtime token handler | `ServerCsrfTokenRequestAttributeHandler` | `XorServerCsrfTokenRequestAttributeHandler` | `XorServerCsrfTokenRequestAttributeHandler` per line |
| Default repository | `WebSessionServerCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Servlet `csrf.spa()` | No | No | Available since 7.0, **Servlet only** |

Do not infer test `csrf()` APIs from `CsrfConfigurer.spa()`: one is for **mock exchange tests**, and the other is for **Servlet application CSRF configuration**.

## 3. Required Dependencies

`WebTestClient` comes from Spring Test/WebFlux; `SecurityMockServerConfigurers` lives in `org.springframework.security:spring-security-test`. For projects using the Spring Boot BOM, avoid pinning individual module versions without a verified reason.

### 3.1. Gradle Groovy DSL

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

### 3.2. Maven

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

Spring Boot 4 splits test starters by web stack; verify dependencies and annotation packages against your exact Boot version. Never mix Spring Security 7 artifacts with an incompatible Boot/Framework combination just because the IDE reports a missing import.

To inspect resolved dependency versions (run in your own repository):

```bash
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./mvnw dependency:tree -Dincludes=org.springframework.security
```

These examples are illustrative; use **either** Gradle or Maven depending on your project. On Windows, the wrapper is `gradlew.bat` or `mvnw.cmd`. This lesson focuses on testing concepts and techniques rather than executing builds.

### 3.3. Imports for WebFlux Tests

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

Do not pull in `...web.servlet...` imports from `spring-security-test` when testing a `SecurityWebFilterChain`.

## 4. Test Model: Policy-Valid Mock Tokens vs Real Tokens Over HTTP

Separate the testing questions clearly:

| Question to Answer | Right Tool | What Not to Infer |
| --- | --- | --- |
| "Does a valid user's POST, given valid CSRF conditions, pass authorization and hit the controller?" | `mutateWith(mockUser(...)).mutateWith(csrf())` | Does not prove real cookies or token headers exist |
| "Without a CSRF condition, is POST rejected?" | Mock `WebTestClient` **without calling `csrf()`** | A 403 could stem from roles; add a positive control |
| "Does the repository generate and store tokens in the session?" | GET token endpoint + WebSession cookie, without `csrf()` | Cannot be proven by the helper |
| "Is a header with the wrong token rejected?" | Send a real bad HTTP header with the same session/token repository | Cannot be inferred from `csrf()` |
| "Are old tokens rejected after logout?" | Real login/logout preserving a cookie jar | `mockUser` does not invoke login handlers |
| "Is the CORS origin allowed and preflight valid?" | OPTIONS with Origin/ACR headers | CORS does not replace CSRF |
| "Does a JWT missing a scope get 403 while a bad signature gets 401?" | Mock JWT for authorities; real decoder/test issuer for signatures | CSRF helpers do not simulate cryptography |

### 4.1. About `CsrfMutator`: Do Not Assume It Emits a Real Cookie or Header

The Javadoc states `csrf()` returns a `CsrfMutator`. The Reference Guide summarizes that the helper "provides a valid CSRF token." However, this is a **mock test-support mechanism**, not browser behavior: some versions implement it via a test-specific `CsrfWebFilter` or matcher configured so the request passes the CSRF check. Therefore, **never build tests assuming `csrf()` always writes an `X-CSRF-TOKEN` header or emits an observable `Set-Cookie`**.

```text
WebTestClient (mock context)
    |
    +-- mutateWith(mockUser()) -> supplies test principal
    |
    +-- mutateWith(csrf()) -> marks request as satisfying test CSRF check
    |                       (via version-specific test support)
    |
    v
CsrfWebFilter / SecurityWebFilterChain in test context
    |
    v
Authorization -> Handler

NOT equivalent to:
    GET /csrf -> Set-Cookie -> browser stores cookie ->
    browser sends X-CSRF-TOKEN with the same WebSession.
```

**Usage rule:** use `csrf()` to test *request flows once CSRF is satisfied*, and write **separate HTTP round-trip tests** when your goal is verifying real token generation, storage, extraction, and matching. Do not rely on internal implementation details that can vary across versions; treat Javadoc and helper contracts as the supported API, and source code only as a debugging reference.

## 5. Complete WebFlux Fixture for Testing

To make results meaningful, we need a state-changing controller, a `SecurityWebFilterChain` with CSRF enabled, and a `WebTestClient` wired with Security. The classes below form a **standalone WebFlux test application**, completely separate from Servlet `HttpSecurity`/`MockMvc`.

### 5.1. Minimal Controller

```java
package com.example.reactivecsrf;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class OrdersController {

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
        return Mono.just("order-created");
    }
}
```

This is a dummy handler that does not actually write orders to a database. Real tests should verify **no side effects occur** when a request is blocked by CSRF—for instance, verifying a repository is not invoked—without using a mock filter that bypasses the security pipeline.

### 5.2. WebFlux Security Chain

```java
package com.example.reactivecsrf;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveCsrfSecurityConfig {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/csrf").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            // Default WebFlux CSRF kept explicit for clarity:
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Here, `POST /orders` enforces two **independent** conditions: the principal must be authenticated and the CSRF token must be valid. `hasRole("ADMIN")` applies only to `/admin/**`. `GET /csrf`, used later, permits anonymous access to bootstrap a token, but is **not** an endpoint that "exempts all methods from CSRF."

### 5.3. Initializing WebFlux Infrastructure and Test User Store

```java
package com.example.reactivecsrf;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class ReactiveTestAppConfig {

    @Bean OrdersController ordersController() {
        return new OrdersController();
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        UserDetails user = User.withUsername("alice")
            .password("{noop}testing-only")
            .roles("USER")
            .build();
        UserDetails admin = User.withUsername("admin")
            .password("{noop}testing-admin-only")
            .roles("ADMIN")
            .build();
        return new MapReactiveUserDetailsService(user, admin);
    }
}
```

`@EnableWebFlux` suits a plain Spring test context; when using Boot auto-configuration, do not blindly add `@EnableWebFlux` just to "make tests run" without considering how it disables WebFlux auto-configuration. `{noop}` dummy passwords are **for fixtures only**—never use them in production.

## 6. Standard Test Pattern: `springSecurity()` + `mutateWith(csrf())`

### 6.1. Binding the Proper Application Context

This example uses JUnit 5 and Spring Test directly without opening a TCP server port:

```java
package com.example.reactivecsrf;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    ReactiveTestAppConfig.class,
    ReactiveCsrfSecurityConfig.class
})
class ReactiveCsrfWebTestClientTest {

    @Autowired ApplicationContext applicationContext;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void publicGetWithoutTokenIsAccepted() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void userPostWithoutCsrfIsForbidden() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void userPostWithValidCsrfTestSupportIsAccepted() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/orders")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("order-created");
    }
}
```

This is the core pattern of the lesson: both POST requests keep the **same principal, URL, and method**; the sole intentional difference is whether `csrf()` is applied. When the tokenless request returns 403 while the request with `csrf()` returns the expected body, you have clear evidence that CSRF enforcement blocked the first request in this fixture. See [Spring Security — Reactive Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html).

### 6.2. Why `.apply(springSecurity())` Is Necessary

`bindToApplicationContext` constructs a mock WebFlux handler pipeline from the Spring context; `springSecurity()` wires the **test support** needed for mutators like `mockUser()` and `csrf()` to integrate properly. The context itself must still contain the application's `SecurityWebFilterChain`/`WebFilterChainProxy`; the helper does not invent authorization rules for you.

```text
ApplicationContext:
  ReactiveTestAppConfig + ReactiveCsrfSecurityConfig
            |
            v
WebTestClient.bindToApplicationContext(...)
            |
       apply(springSecurity())
            |
            v
mutateWith(mockUser("alice").roles("USER"))
mutateWith(csrf())
            |
            v
POST /orders -> CSRF test condition -> authorization -> controller
```

If you instead write:

```java
WebTestClient noSecurity = WebTestClient
    .bindToController(new OrdersController())
    .build();

// This is NOT a Spring Security regression test:
noSecurity.post().uri("/orders")
    .exchange()
    .expectStatus().isOk();
```

then the request may return 200 because **no Security WebFilters were included in the mock pipeline**. Never use that result to conclude CSRF is disabled or working properly in the application.

### 6.3. Assertions Must Clearly Distinguish Causes

| Test | Authentication | `csrf()` | Expected in Valid Fixture |
| --- | --- | --- | --- |
| GET `/public/ping` | Anonymous | No | 200 |
| GET `/admin/report` | USER | No | 403 — insufficient role |
| GET `/admin/report` | ADMIN | No | 200 — valid role |
| POST `/orders` | USER | **No** | 403 — CSRF check failed |
| POST `/orders` | USER | **Yes** | 200 — passed CSRF and authz |

An anonymous POST without a token can be **rejected by CSRF before** authentication logic decides on a 401 or redirect. Therefore, **never use an anonymous POST to "test CSRF"** and then be surprised by 403 instead of 401. Use `mockUser` to hold authentication constant while isolating CSRF.

## 7. `csrf()` and `mockUser()` Are Independent Operations

### 7.1. One Supplies the User; the Other Satisfies CSRF

```java
// Has user, missing CSRF:
client.mutateWith(mockUser("alice").roles("USER"))
    .post().uri("/orders")
    .exchange()
    .expectStatus().isForbidden();

// Has CSRF, no mock user on private endpoint:
client.mutateWith(csrf())
    .post().uri("/orders")
    .exchange();
// Status depends on the authentication entry point, not automatically 200.

// Has both user and valid CSRF condition:
client.mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post().uri("/orders")
    .exchange()
    .expectStatus().isOk();
```

Do not use `csrf()` to "log in," do not expect `mockUser()` to supply a CSRF token automatically, and do not place `@WithMockUser` on a live-port HTTP test expecting credentials to travel over the network.

### 7.2. Roles vs Authorities Are Also an Independent Layer

```java
client.mutateWith(mockUser("alice").roles("USER"))
    .get().uri("/admin/report")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser("admin").roles("ADMIN"))
    .get().uri("/admin/report")
    .exchange()
    .expectStatus().isOk();
```

`hasRole("ADMIN")` checks for authority `ROLE_ADMIN`. If an endpoint requires `hasAuthority("SCOPE_orders:write")`, a valid CSRF token **does not grant that scope**. Test authorization independently, especially for JWT APIs.

### 7.3. Is `csrf()` Needed for GET, HEAD, OPTIONS, and TRACE?

Under Spring Security's default CSRF matcher, **safe methods** are typically GET, HEAD, OPTIONS, and TRACE; CSRF protection is enforced on remaining methods such as POST, PUT, PATCH, and DELETE. Safe methods remain safe only if **your application never mutates state on them**.

| HTTP Method | CSRF Under Default Matcher | Notes |
| --- | --- | --- |
| GET | No | Never perform transfers or deletions on GET |
| HEAD | No | Metadata read only |
| OPTIONS | No | CORS preflight also depends on CORS config |
| TRACE | No per default CSRF matcher | HTTP firewall may **block TRACE** earlier |
| POST | Yes | Login/logout and state-changing operations |
| PUT | Yes | Resource replacement |
| PATCH | Yes | Partial update |
| DELETE | Yes | Resource deletion |

Never write a `csrf()` test on GET and claim the CSRF filter works. You need at least one negative and one positive unsafe request. If an API requires idempotency or supports only a subset of methods, test the exact methods defined by its contract.

## 8. Diagnosing 401, 403, and 404 When Writing CSRF Tests

A status code alone does not reveal which filter made the decision. In WebFlux Security, check the security chain, CSRF matcher, authentication, and authorization.

| Outcome | Possible Layer | How to Confirm |
| --- | --- | --- |
| 200 | CSRF passed, authz passed, handler ran; **or** Security bypassed | Is there a negative test without a token? Is the chain loaded? |
| 302/303 | Form login entry point / redirect | Does the request have an authenticated principal? |
| 400 | HTTP parser, firewall, input validation | Does the URL contain semicolons or encoded slashes? |
| 401 | Authentication entry point (e.g., HTTP Basic/JWT) | Are test users/tokens real or properly mocked? |
| 403 | CSRF, authorization, or CORS | Hold principal constant; compare POST with/without `csrf()`, test GET roles |
| 404 | No matching handler or custom proxy/handler rejection | Do path and matcher align? |
| 405 | Handler does not support the HTTP method | Does a matching POST/PUT controller method exist? |

**A POST returning 403 even with `csrf()`** can indicate insufficient user roles, the endpoint hitting a different chain, a custom CSRF handler/repository, or CORS rejection. Never fix it with `csrf.disable()`. **A POST without a token returning 200** warrants immediate investigation: the chain was bypassed, CSRF was disabled, or a matcher exempted the endpoint.

## 9. Why Real Tokens Require a Repository and Request Handler

In WebFlux, `CsrfWebFilter` coordinates with two components:

| Component | Role | Default in Spring Security 6/7 |
| --- | --- | --- |
| `ServerCsrfTokenRepository` | Generates, stores, and loads the expected token | `WebSessionServerCsrfTokenRepository` |
| `ServerCsrfTokenRequestHandler` | Exposes tokens to views/controllers and resolves tokens from requests | `XorServerCsrfTokenRequestAttributeHandler` |
| `CsrfWebFilter` | Decides if an HTTP method needs CSRF and compares tokens | Active in CSRF-enabled chains |

On GET requests, `CsrfWebFilter` exposes a `Mono<CsrfToken>` exchange attribute keyed by `CsrfToken.class.getName()`. To **fetch a real token** for an SPA or integration test, the application must subscribe to and consume this token; issuing an arbitrary GET and expecting `Set-Cookie: XSRF-TOKEN` is wrong under the default `WebSession` repository.

```text
CsrfWebFilter
   |
   v
ServerCsrfTokenRepository        ServerCsrfTokenRequestHandler
  (expected token)                 (exposed / resolved token)
   |                                   |
   +-- WebSession (default)            +-- ServerWebExchange attribute
   |                                   +-- masked value for view (XOR)
   |
   +-----------------------------------+
                 |
         Request header / form field
                 |
          Does the token match?
```

### 9.1. BREACH Masking Since Spring Security 6

Since Spring Security 6, WebFlux defaults to `XorServerCsrfTokenRequestAttributeHandler` to mask tokens rendered to views and mitigate BREACH attacks. The token value exposed to views can vary across requests even while the underlying expected token stays constant in the same session. Do not compare masked token strings from two GETs and mistakenly conclude the repository rotated the token.

**Raw tokens and masked tokens do not always look identical.** When fetching a token from a GET endpoint exposed by the default handler, the frontend should send **the exact value exposed by the handler** in the designated header or parameter—do not manually decode or re-encode it without an explicit design.

### 9.2. A Cookie Repository Does Not Mean `csrf()` Will Emit Cookies

`CookieServerCsrfTokenRepository` can be used when an SPA expects an `XSRF-TOKEN` cookie and `X-XSRF-TOKEN` header. When changing repositories:

```java
// WebFlux ServerHttpSecurity, NOT Servlet HttpSecurity:
http.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()
));
```

This configures only the **repository**; you must still account for the default XOR handler when an SPA submits the raw cookie token. Do not assume switching to a cookie repository automatically makes raw headers compatible with every request handler. The `csrf()` test mutator does not test those boundaries.

## 10. Issuing Real Tokens via `GET /csrf` in WebFlux

When you want to verify that **tokens are generated by the server, stored in WebSession, and submitted back in the expected format**, expose a safe GET endpoint so the test application receives the real token produced by the request handler.

### 10.1. Bootstrap Controller

```java
package com.example.reactivecsrf;

import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    public Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        // CsrfWebFilter exposes Mono<CsrfToken> under its class name.
        Mono<CsrfToken> csrfMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (csrfMono == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter did not expose token"));
        }

        return csrfMono.map(token ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                    "headerName", token.getHeaderName(),
                    "parameterName", token.getParameterName(),
                    "token", token.getToken()
                ))
        );
    }
}
```

Here, the controller retrieves the **`Mono`** from the exchange and returns a reactive pipeline—**never calling `block()` on the WebFlux event loop**. Calling `token.getToken()` ensures the token is actually subscribed to and consumed; a GET that never touches the token may not eagerly generate or persist it. Returning the token as JSON is an architectural decision; in production it requires a proper CORS allowlist, cache-control policy, and XSS defenses so CDNs never cache token responses.

### 10.2. Adding the Controller to the Test Fixture

For the plain Spring context in Section 5.3, declare one additional bean:

```java
// Add to ReactiveTestAppConfig:
@Bean CsrfBootstrapController csrfBootstrapController() {
    return new CsrfBootstrapController();
}
```

`GET /csrf` is permitted via `permitAll` in `ReactiveCsrfSecurityConfig` (Section 5.2), while `POST /orders` still enforces CSRF. In a real app using Spring Boot component scanning, `@RestController` registers automatically; **do not** register duplicate mappings via both `@Bean` and component scan.

### 10.3. WebSession by Default, No `XSRF-TOKEN` Cookie by Default

In WebFlux, the default repository is `WebSessionServerCsrfTokenRepository`, so the expected token lives inside `WebSession`. A session cookie may be issued under the name `SESSION` by `DefaultWebSessionManager` (depending on session manager/cookie configuration). **Do not** expect `GET /csrf` to emit an `XSRF-TOKEN` cookie unless you explicitly configured `CookieServerCsrfTokenRepository`.

```text
GET /csrf
   |
   v
CsrfWebFilter exposes Mono<CsrfToken>
   |
   v
CsrfBootstrapController consumes token Mono
   |
   +-- WebSessionServerCsrfTokenRepository stores expected token
   |            |
   |            v
   |         WebSession
   |         SESSION cookie (typically)
   |
   +-- JSON body:
        {
          "headerName": "X-CSRF-TOKEN",
          "parameterName": "_csrf",
          "token": "<handler-exposed value>"
        }
```

The token in the response is sensitive data. Never log actual token values, store them in public test reports, or put them in URL query strings. Examples represent tokens with placeholders, not real JWTs or authentication credentials.

## 11. HTTP Round-Trip Testing **Without** `csrf()`

The goal here is exercising the actual repository and request handler. Unlike `mutateWith(csrf())`, this test fetches a token from `GET /csrf`, preserves the session cookie, and sends the token value in the POST header.

### 11.1. Reading the CSRF Envelope and Cookie in WebTestClient

The snippet below uses `client` bound to an application context **containing `CsrfBootstrapController`**. Besides Section 6 imports, add:

```java
import java.util.Map;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import static org.junit.jupiter.api.Assertions.assertNotNull;
```

Example test:

```java
@Test
void realWebSessionTokenMustMatchSubmittedHeader() {
    // 1. Server issues token using the real WebFlux mechanism.
    EntityExchangeResult<Map> bootstrap = client.get()
        .uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectBody(Map.class)
        .returnResult();

    Map<?, ?> body = bootstrap.getResponseBody();
    assertNotNull(body, "GET /csrf must return token envelope");
    String headerName = (String) body.get("headerName");
    String tokenValue = (String) body.get("token");
    assertNotNull(headerName);
    assertNotNull(tokenValue);

    // 2. Preserve the session where the repository stored the expected token.
    ResponseCookie webSession =
        bootstrap.getResponseCookies().getFirst("SESSION");
    assertNotNull(webSession, "Expected WebSession cookie");

    // 3. Same WebSession, missing token -> rejected.
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", webSession.getValue())
        .exchange()
        .expectStatus().isForbidden();

    // 4. Same WebSession, WRONG token -> rejected.
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", webSession.getValue())
        .header(headerName, "deliberately-invalid")
        .exchange()
        .expectStatus().isForbidden();

    // 5. Same WebSession, server-exposed token -> accepted.
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie("SESSION", webSession.getValue())
        .header(headerName, tokenValue)
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("order-created");
}
```

**Crucial distinction:** this test **never calls `mutateWith(csrf())` on any POST request**. When it passes, you have tested a real CSRF token round-trip through the repository and handler rather than just mocking the CSRF condition.

### 11.2. Prerequisites for a Meaningful Round-Trip Test

| Prerequisite | What Happens If Missing |
| --- | --- |
| App context has `CsrfWebFilter` on the right chain | `GET /csrf` has no token exchange attribute |
| Controller consumes `Mono<CsrfToken>` | Deferred token might never be generated or saved |
| Same repository/handler at GET and POST | Format mismatch; server fails to resolve token |
| WebSession cookie preserved from GET to POST | Server treats POST as a brand-new session |
| Mock user used solely for authorization | Test still validates real tokens because `csrf()` is **not** called |
| Header name/value read from endpoint | Avoids hard-coding the wrong header for custom repositories |
| POST controller handler exists | Prevents mistaking 404/405 for CSRF failures |

The cookie name `SESSION` is the default in many WebFlux setups; if your project renames the cookie or uses Spring Session or a proxy, **update the test to match your app's cookie contract**. Never treat a missing `SESSION` cookie as proof CSRF is off: the session may not have started, a different repository may be in use, or the test client may not be preserving state.

### 11.3. What Happens with XOR/Masked Tokens?

In WebFlux 6/7, `XorServerCsrfTokenRequestAttributeHandler` can expose a **masked token** to the GET endpoint. Because the test obtains the token directly from the request handler and submits it unchanged in the request header, the handler decodes and resolves it using its runtime logic. Do not hard-code comparisons between masked tokens and raw tokens stored in a database or cookie repository.

When customizing the request handler, round-trip tests **must go through the custom handler**, whereas `csrf()` can leave a false impression that everything works even when the real frontend sends the wrong format.

## 12. Writing Invalid and Stale Token Tests Correctly

### 12.1. WebFlux `csrf()` Is Not Servlet `csrf().useInvalidToken()`

The `SecurityMockServerConfigurers.CsrfMutator` Javadoc exposes `WebTestClientConfigurer`/`MockServerConfigurer` hooks and does not provide a `useInvalidToken()` builder method like Servlet `SecurityMockMvcRequestPostProcessors.csrf()`. Therefore, **do not copy**:

```java
// WRONG when using WebFlux SecurityMockServerConfigurers.csrf():
client.mutateWith(csrf().useInvalidToken())
    .post().uri("/orders")
    .exchange();
```

Instead, send a real HTTP request with an invalid token in the same `WebSession`, as shown in Section 11. Use controlled invalid inputs rather than inventing an "empty token" and expecting a specific mismatch error when the repository has never created an expected token.

### 12.2. When Is 403 Missing vs Invalid?

At the CSRF layer, both a missing token and a mismatched token typically yield access-denied / 403. Depending on the repository and handler:

- A request omitting the header or parameter is treated as **missing**.
- A request submitting a token that does not match the expected token is treated as **invalid**.
- A request arriving in a brand-new `WebSession` causes a new expected token to be generated, invalidating the old one.
- A custom `ServerAccessDeniedHandler` may change the HTTP status or message; status alone is not the entire truth.

When debugging, you can temporarily raise Spring Security log levels in test environments to identify the filter or exception, but **never print tokens, session cookies, Authorization headers, or sensitive raw request bodies** to CI logs.

### 12.3. Session Expiration and CSRF Token Rotation

Tokens are tied to the authentication and session lifecycle. In a real browser app:

```text
Before login:
  GET /csrf -> token T1, WebSession S1

Login:
  POST /login (T1 + session S1 + credentials)
  Authentication/session strategy may clear or rotate token/session

After login:
  GET /csrf -> token T2 bound to the new state
  POST /orders (T2 + new session cookie) -> accepted

Logout:
  POST /logout with valid token
  Session and authentication cleared

Next POST:
  Must fetch a valid token for the new session; never blindly reuse T2
```

This flow must be tested with **real form login or OAuth login** to verify rotation. `mockUser()` injects a mock principal **without running the authentication success handler**, so it does not verify token clearing after login or logout. If a fixture only configures HTTP Basic without form login, do not call `POST /login` expecting to test the authentication lifecycle.

## 13. Testing Form Login and Logout with `csrf()`

The Spring Security Reactive CSRF documentation uses `POST /login` as an example for the test helper because form login is a state-changing operation. This is **an illustration of test support**, not a guarantee that every app configures `POST /login` identically.

### 13.1. A WebFlux Configuration with Form Login

In a **separate** fixture from the HTTP Basic-only chain in Section 5, you can enable:

```java
@Bean
SecurityWebFilterChain formLoginChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/csrf", "/public/**").permitAll()
            .anyExchange().authenticated()
        )
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build();
}
```

With Spring Security's form login, POST expects username and password per the configured contract while keeping CSRF active. Do not add this chain to an application that already has another fallback chain without defining explicit `@Order` and `securityMatcher` rules.

### 13.2. Testing Form POST with the Helper When Isolating CSRF

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@Test
void loginFormWithCsrfTestConditionIsProcessed() {
    client.mutateWith(csrf())
        .post().uri("/login")
        .bodyValue("username=alice&password=testing-only")
        .header("Content-Type", "application/x-www-form-urlencoded")
        .exchange()
        .expectStatus().is3xxRedirection();
}
```

This example only works when the test context enables `formLogin` and provides a matching test user store. Success and failure redirects depend on `AuthenticationSuccessHandler` / `AuthenticationFailureHandler` and your project's target URLs; a thorough login test should **also confirm an authenticated session and access to a protected route on a follow-up request**, not just a redirect status.

### 13.3. Testing Login Without CSRF

```java
@Test
void loginFormWithoutCsrfIsRejected() {
    client.post().uri("/login")
        .header("Content-Type", "application/x-www-form-urlencoded")
        .bodyValue("username=alice&password=testing-only")
        .exchange()
        .expectStatus().isForbidden();
}
```

Comparing both tests inside the same `formLogin` fixture cleanly separates CSRF failures from bad passwords. Still, the helper does not exercise real token lifecycles; to test rotation and logout, preserve the `WebSession` cookie and perform real login/logout with the same client state.

### 13.4. Why You Should Never Move Login/Logout to GET

GET and HEAD are treated as safe methods by the default CSRF matcher, so performing state changes over GET creates a vulnerability. Never implement `GET /logout` or `GET /confirm-payment` just to sidestep CSRF. Keep state-changing HTTP verbs, supply valid tokens, and write negative tests.

## 14. CORS Preflight Differs from CSRF: OPTIONS Does Not Need `csrf()`

Suppose an SPA at `https://app.example.com` calls a WebFlux API at `https://api.example.com`. The browser may send an OPTIONS preflight before a JSON POST carrying an `X-CSRF-TOKEN` header.

```http
OPTIONS /orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Per the Spring Security CORS guide, preflight requests typically **do not carry authentication cookies**. CORS must be processed before authentication; adding `csrf()` to OPTIONS does not grant CORS permission and can mask a real configuration defect.

### 14.1. CORS Config with the Right Reactive Package

```java
package com.example.reactivecsrf;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsConfig {

    @Bean
    CorsConfigurationSource csrfCorsSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        config.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
```

And inside `SecurityWebFilterChain`:

```java
// Inject the Reactive CorsConfigurationSource bean:
http.cors(cors -> cors.configurationSource(csrfCorsSource));
```

`org.springframework.web.cors.reactive.CorsConfigurationSource` is a **different type** from the Servlet interface of the same name. In plain Spring tests, add `ReactiveCorsConfig.class` to `@SpringJUnitConfig(classes=...)` when testing CORS behavior. When credentials are allowed in CORS, never use the `*` wildcard for allowed origins.

### 14.2. Positive and Negative CORS Tests Without the CSRF Mutator

```java
@Test
void allowedPreflightSucceedsWithoutAuthenticationOrCsrf() {
    client.options().uri("/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers", "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin", "https://app.example.com")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true");
}

@Test
void unknownOriginIsNotGrantedCorsPermission() {
    client.options().uri("/orders")
        .header("Origin", "https://untrusted.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

These tests assume the CORS source from Section 14.1 is attached to the chain. A rejected origin may return 403 or another status, but it must **never receive `Access-Control-Allow-Origin` for an untrusted origin**. `csrf()` cannot fix allowlists, preflight headers, or browser credential modes.

### 14.3. After Preflight, the Actual POST Still Requires a Token

```text
OPTIONS /orders
  -> CORS: origin, method, and headers permitted
  -> Not the order-creation action
  -> No CSRF validation like POST

POST /orders
  -> Cookie/session may accompany request per browser policy
  -> Authentication, CSRF, and authorization all apply
  -> Valid CSRF token still mandatory when cookies are used
```

An OPTIONS 200 or 204 response does not prove a POST will pass CSRF. CORS restricts whether cross-origin scripts can read responses; it is **not** a substitute for CSRF protection. Test CORS and CSRF independently.

## 15. SPAs, Cookies, Headers, and Same-Origin vs Cross-Origin Differences

### 15.1. SPA and API on the Same Origin

Suppose a browser loads HTML from `https://app.example.com` and calls `/csrf` and `/orders` on the same host via a reverse proxy. If the app uses `WebSession` and a token endpoint:

```javascript
async function fetchCsrf() {
  const response = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("Cannot bootstrap CSRF");
  return response.json();
}

async function submitOrder(order) {
  const csrf = await fetchCsrf();
  const response = await fetch("/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(order)
  });
  if (!response.ok) throw new Error("Order rejected");
  return response;
}
```

This is the **JSON token via GET** pattern; it does not require JavaScript to read an `XSRF-TOKEN` cookie and can keep the default `WebSession` repository. When using the default XOR handler, the client sends back the exact value returned in `csrf.token`. You must still protect HTML endpoints against XSS; any script executing in a trusted origin can typically fetch tokens from same-origin APIs.

### 15.2. SPA and API on Different Origins

```text
SPA: https://app.example.com
API: https://api.example.com

Same site in many contexts, yet DIFFERENT origins.
Host-only cookie on api.example.com:
  Browser may send it to the API if policy permits,
  but app.example.com JavaScript CANNOT read it via document.cookie.
```

CORS `Access-Control-Allow-Origin: https://app.example.com` lets the frontend **read the `GET /csrf` JSON response** once the server allows that origin. It does not let `document.cookie` read an API host-only cookie. If cross-origin cookies are needed, browser `fetch` must specify `credentials: "include"`, the API must return valid allow-credentials headers, and `SameSite`/`Secure`/`Domain`/`Path` cookie attributes must align.

Prefer a same-origin reverse proxy/BFF or a token endpoint protected by an audited CORS allowlist. Never broaden cookie `Domain` across all subdomains just to fix a 403, and never disable `HttpOnly` on the **session authentication cookie**.

### 15.3. `CookieServerCsrfTokenRepository` and Raw Headers

`CookieServerCsrfTokenRepository.withHttpOnlyFalse()` lets JavaScript read the CSRF cookie. This cookie is **separate from the authentication session cookie**. However, when the request handler uses XOR masking, the raw token stored in the cookie may differ from the token format expected by a masked handler; choose a compatible request handler rather than configuring only the repository.

```text
XSRF-TOKEN cookie: raw T
    |
    +-- JavaScript reads T, sends X-XSRF-TOKEN: T
    |
    +-- Yet default handler may expect an XOR-masked token
    |
    +-- A custom handler / SPA strategy must support raw headers
```

Do not treat a passing `mutateWith(csrf())` test as proof that a real SPA handles raw vs masked tokens properly. That is why HTTP round-trip tests and browser E2E tests are necessary.

## 16. Multiple SecurityWebFilterChains: `csrf()` Assists the Request, Not Chain Selection

A WebFlux application may split chains like this:

```text
@Order(1) /api/** -> Bearer-only Resource Server
@Order(2) fallback -> Browser session/form login
```

`securityMatcher` selects the chain; `authorizeExchange().pathMatchers` selects rules **within the chain**. Calling `mutateWith(csrf())` does not move a request from the API chain to the browser chain, nor does it re-enable CSRF on a chain where CSRF is disabled.

### 16.1. Skeleton Configuration Example

```java
@Bean
@Order(1)
SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .pathMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
            .anyExchange().authenticated()
        )
        // Consider ONLY if the API is strictly Bearer-only and never accepts
        // session cookies or credentials auto-sent by browsers.
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2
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

This example illustrates **chain isolation** only; running the API requires a `ReactiveJwtDecoder`/issuer and the corresponding dependencies. Do not register these two chains alongside the `ReactiveCsrfSecurityConfig.web` fixture from Section 5 without resolving ordering and matchers. A backend accepting Basic or cookie authentication must never be treated as Bearer-only to disable CSRF.

### 16.2. Regression Matrix Across Chains

| Request | Expected Chain | Key Protection |
| --- | --- | --- |
| POST `/orders` with browser cookie | Browser fallback | CSRF enabled; test with/without `csrf()` |
| POST `/api/orders` with real Bearer | API | JWT auth/authority; CSRF per threat model |
| POST `/api/orders` unauthenticated | API | 401 or configured entry point |
| GET `/api/admin/report` insufficient scope | API | 403 authorization |
| GET `/admin/report` | Fallback | Role and session/authentication |
| GET `/unknown` | Fallback | Must not slip outside Security |

**Critical test:** POST `/orders` with a user but **without `csrf()`** must be rejected. If it succeeds after adding an API chain, an overly broad `/**` matcher on the API chain may have captured browser routes, or the fallback chain stopped applying.

## 17. `@WebFluxTest`, `@SpringBootTest`, and Real HTTP Servers

### 17.1. Slice Tests Do Not Automatically Load Full Security Configuration

Spring Boot's `@WebFluxTest` focuses on part of the web layer and does not guarantee all custom `SecurityWebFilterChain`, `ServerCsrfTokenRepository`, request handler, or authentication beans are loaded. For meaningful CSRF tests, import your application's security configuration along with its required dependencies.

Spring Boot 3.5 package example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@WebFluxTest(OrdersController.class)
@Import(ReactiveCsrfSecurityConfig.class)
class OrdersSecuritySliceTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void sliceStillRequiresCsrf() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/orders")
            .exchange()
            .expectStatus().isOk();
    }
}
```

If the security config requires a `ReactiveUserDetailsService` or `ReactiveAuthenticationManager` missing from the slice, supply a valid test bean (for instance via `@Import` of a test user store config)—never disable Security to work around it. This is a policy-focused slice test; to exercise all real Security WebFilters, `@SpringBootTest` full context is more thorough.

### 17.2. Spring Boot 4 Changes Test Annotation Packages

```java
// Boot 4.x:
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;

// Boot 3.5:
// org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest
// org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient
```

Consult the migration guide for your resolved Boot version. Do not mix packages or test starters from different generations in the same module.

### 17.3. Full Context vs Real HTTP Server

```java
@SpringBootTest
class FullContextReactiveCsrfTest {
    @Autowired ApplicationContext context;

    @Test
    void csrfPolicyIsActive() {
        WebTestClient client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();

        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

By default, `@SpringBootTest` uses a mock web environment without opening a TCP port. Tests exercise full Security bean wiring without network I/O.

By contrast, `@SpringBootTest(webEnvironment = RANDOM_PORT)` or `WebTestClient.bindToServer()` sends real HTTP requests to a live server. There, the `csrf()` test mutator **cannot be used as on a mock builder**, because its implementation requires a mock `WebHttpHandlerBuilder`; real HTTP clients must obtain and submit token cookies/headers per protocol. Spring Security source explicitly raises an error when applying the mutator to an incompatible builder: `Cannot apply Csrf because WebHttpHandlerBuilder is null. You must use mock clients.`

```java
// Real HTTP server: populate token/cookie from /csrf bootstrap.
http.post().uri("/orders")
    .cookie("SESSION", sessionCookie)
    .header(headerName, tokenValue)
    .headers(h -> h.setBasicAuth("alice", "testing-only"))
    .exchange();
```

This is a request fragment, not a standalone method: `http` is a server-bound `WebTestClient`, and `sessionCookie`, `headerName`, and `tokenValue` must be fetched from `GET /csrf`. `@WithMockUser` on the test thread will not carry a principal across the HTTP network.

## 18. Other HTTP Protections Still Require Separate Tests

`csrf()` helps verify CSRF behavior, but it does not cover the other protection layers in `SPRING_SECURITY_HTTP_PROTECTION`.

| Layer | Negative Test | Positive Test |
| --- | --- | --- |
| Authentication | Private GET without credentials | Valid HTTP Basic/JWT or `mockUser` |
| Authorization | USER accessing `/admin/**` gets 403 | ADMIN accesses expected route |
| CSRF | POST with cookie user but no token gets 403 | POST with `csrf()` or real token |
| CORS | OPTIONS untrusted origin gets no allow-origin | OPTIONS allowed origin gets CORS headers |
| CSP | Missing/broken HTML directives caught in E2E | Valid CSP on **HTML document** |
| HSTS | Public HTTPS missing HSTS policy | HSTS present on target TLS hostname |
| HTTP firewall | Semicolons/encoded slashes/unusual methods blocked | Canonical URLs processed |
| Session | Old tokens/cookies invalid after logout | Login/refresh issues valid session/token |
| Multi-chain | Browser URL does not hit API chain | Fallback protects URLs outside narrow matchers |

### 18.1. Security Headers

`Content-Security-Policy` must be configured explicitly; `X-Content-Type-Options: nosniff` is usually enabled by default in the security header writer. `Strict-Transport-Security` takes effect only when browsers receive it over public HTTPS. A passing `csrf()` test does not prove CSP, HSTS, cookie flags, or TLS proxy settings are right.

If frontend HTML is served by a CDN while Spring returns only JSON, CSP on API responses **does not replace** CSP on the HTML page. Always confirm the response owner before asserting headers.

### 18.2. Reactive HTTP Firewall

Starting in Spring Security 6.4, `StrictServerWebExchangeFirewall` rejects dangerous URIs, methods, and headers before requests reach controllers. A request like `/admin;mode=1/report` returning HTTP 400 (or rejected by a proxy) **tells you nothing** about whether CSRF tokens are valid. Test the firewall separately with `MockServerWebExchange`/`StepVerifier` plus staging HTTP tests to verify proxy normalization.

### 18.3. Session Lifecycle

`mockUser()` neither persists a real login in `WebSession` nor runs full authentication success or logout strategies. To test stale tokens after logout, exercise the real authentication/session lifecycle with a cookie-preserving client across requests. If you use clustered Redis `WebSession`, test failover and multi-replica behavior against your real session configuration.

## 19. Diagnosing Failures When Using `SecurityMockServerConfigurers.csrf()`

### A. `csrf()` Does Not Compile or Import Has Incompatible Type

**Common causes:** importing from `org.springframework.security.test.web.servlet...` (for MockMvc), missing `spring-security-test`, or mismatched dependency versions. Verify the exact import:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

Never take Servlet `SecurityMockMvcRequestPostProcessors.csrf()` and pass it to `WebTestClient.mutateWith`.

### B. POST Without a Token Still Returns 200

**Must be investigated before go-live.** Possible causes:

- The test used `bindToController`/`bindToRouterFunction` without security filters.
- The matching `SecurityWebFilterChain` called `csrf.disable()`.
- A CSRF matcher or `ignoringExchangeMatchers` exempted the URL.
- The shared test client had `mutateWith(csrf())` applied globally, so the negative test accidentally received a token.
- The request hit a different chain where CSRF is disabled.

Build a fresh request **without `csrf()`**, attach an authenticated principal, and inspect the matched chain and CSRF config. A suite that only verifies 200 with `csrf()` will never catch a disabled CSRF filter.

### C. `mutateWith(csrf())` Still Returns 403

This is not necessarily a bug in the helper. The authenticated user may lack roles, CORS may be rejecting the origin, method security may deny access, a custom CSRF handler/repository may be failing, or the test context omitted the chain. Run an ADMIN GET test, hold principal and URL fixed, and compare requests with and without the mutator. If a custom `ServerAccessDeniedHandler` produced the 403, inspect safe exception logs without logging tokens.

### D. Anonymous POST Returns 403 When 401 Was Expected

CSRF may reject unsafe requests before the authentication entry point runs. To test HTTP Basic or JWT 401 responses, use a private GET without credentials, or a POST with `csrf()` in a mock context. Never use an anonymous tokenless POST to verify authentication entry-point behavior.

### E. `csrf().useInvalidToken()` Does Not Exist

That method belongs to Servlet MockMvc, not WebFlux `CsrfMutator`. To test an invalid token, preserve the `WebSession` cookie from `GET /csrf` and send an invalid header value explicitly **without calling `csrf()`**.

### F. `csrf()` Tests Pass, Yet Production SPA Still Gets 403

Possible causes: token never exposed/consumed, mismatched CSRF repository, missing `WebSession` cookie, wrong header name, format mismatch between default XOR handler and raw cookie, stale token after login/logout, or cross-origin CORS/SameSite issues. Write the Section 11 `WebSession` round-trip test and browser E2E checks over public HTTPS; never disable CSRF to work around it.

### G. Two GET Requests Return Different Tokens Without Logging Out

When the default XOR/BREACH handler is active, the **masked/exposed** token includes randomness and changes on every GET even though the underlying expected token in `WebSession` has not rotated. Tests should submit the token from the corresponding GET rather than comparing strings and assuming rotation occurred.

### H. `GET /csrf` Does Not Issue an `XSRF-TOKEN` Cookie

With the default `WebSessionServerCsrfTokenRepository`, the expected token lives inside `WebSession` rather than an `XSRF-TOKEN` cookie. If JavaScript must read a CSRF cookie, configure the repository and handler per your SPA architecture, or use the JSON token endpoint shown here. Do not treat the absence of a default XSRF cookie as a bug.

### I. No `SESSION` Cookie After Bootstrap

The token `Mono` may not have been subscribed to, `WebSession` may not have started, the repository may not use `WebSession`, the cookie manager may use a custom name, or a custom session store may be configured. Inspect exchange attributes, resolved repositories, response `Set-Cookie` headers, and the session manager. Never assume `SESSION` is the universal cookie name across all WebFlux deployments.

### J. Real HTTP Server Rejects Applying `CsrfMutator`

`CsrfMutator` requires a mock `WebHttpHandlerBuilder`. With `bindToServer` or `RANDOM_PORT` TCP requests, transmit headers, cookies, and tokens per HTTP protocol; never try to apply mock exchange configurers over live HTTP.

### K. OPTIONS Preflight Returns 401

Never add `csrf()` to OPTIONS. Check your Reactive `CorsConfigurationSource`, `Origin`, `Access-Control-Request-Method`, allowed headers, chain matchers, and ingress rules. OPTIONS requests usually lack cookies, so CORS handling must execute before login checks.

### L. 403 Disappears After Adding a JWT API Chain

Inspect `@Order` and `securityMatcher`. An overly broad matcher on the API chain can capture cookie-authenticated browser requests where CSRF is disabled. Test browser POSTs without tokens, admin GETs, and URLs outside narrow matchers to confirm the fallback chain still protects them.

### M. `@WebFluxTest` Passes While `@SpringBootTest` Fails

The slice test may not have loaded your custom `SecurityWebFilterChain`, repository/handler, CORS source, or custom filters. Import the proper configuration or run full-context policy tests. Never "align results" by disabling CSRF in the full context.

### N. POST with `csrf()` Returns 404 or 405

CSRF may have let the request through, while no controller handler matches the URL or method. Check controller/router mappings, base paths, URL rewrites, and context beans. A 404 or 405 is not proof of a CSRF problem.

### O. Login/Logout Tests Using `mockUser()` Show No Rotation

`mockUser()` never invokes the login success handler. Testing token rotation requires real HTTP authentication and logout while preserving a cookie jar and inspecting session CSRF tokens via a bootstrap GET. If the app does not configure form login, `POST /login` will not exist just because HTTP Basic is enabled.

## 20. Minimal and Extended CSRF Regression Matrix

| Test | User / Session | CSRF | Expected Result |
| --- | --- | --- | --- |
| GET `/public/ping` | Anonymous | No | 200, no token needed |
| GET `/admin/report` | USER | No | 403 missing ADMIN, **not CSRF** |
| GET `/admin/report` | ADMIN | No | 200 |
| POST `/orders` | Mock USER | No `csrf()` | 403 if CSRF enabled |
| POST `/orders` | Mock USER | With `csrf()` | 200 passes CSRF/authz |
| POST `/orders` | Mock Anonymous | With `csrf()` | Not 200 by default: authentication still applies |
| GET `/csrf` | Anonymous WebSession | No | Token envelope if endpoint configured |
| POST `/orders` | USER + WebSession | Missing header | 403 |
| POST `/orders` | USER + WebSession | Wrong header | 403 |
| POST `/orders` | USER + WebSession | Server-issued header | 200 (assuming handler exists) |
| POST `/orders` | Logged-out session | Old token | Rejected per policy |
| OPTIONS `/orders` | No session | No | CORS preflight handled by Origin |
| GET URL with semicolon | Depends | No | Handled by HTTP firewall/parser, **not a CSRF test** |
| Public HTTPS GET | Depends | No | CSP/HSTS/cookie policies tested separately |

**Key takeaway:** `csrf()` tests are one piece of the matrix, not complete proof of CSRF defense. Proving correctness end-to-end still requires verifying sessions, headers, and token lifecycles.

## 21. Practice Exercises

### Exercise 1 — Writing the Standard Negative/Positive Pair

Create a WebFlux controller with `POST /orders`, a chain with `csrf(Customizer.withDefaults())`, and `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`. Write two tests using the same `mockUser("alice").roles("USER")`: POST without `csrf()` gets 403, while POST with `csrf()` succeeds. Explain why a positive test alone is insufficient.

### Exercise 2 — Distinguishing CSRF from Authorization

Require `hasRole("ADMIN")` on `GET /admin/report`. Verify USER gets 403 and ADMIN gets 200 without `csrf()`. Then add a POST admin route requiring both `ROLE_ADMIN` and a CSRF token; test omitting each condition separately and explain the cause of each response.

### Exercise 3 — Token Endpoint in WebFlux

Implement `GET /csrf` reading `Mono<CsrfToken>` from `ServerWebExchange` and returning `headerName`/`token` without logging the token. Write a test passing the `WebSession` cookie from GET to POST **without calling `csrf()`** on the POST.

### Exercise 4 — Invalid Tokens and BREACH

Within the same `WebSession`, send a POST with `X-CSRF-TOKEN: invalid` and another POST with the token from the bootstrap endpoint. Verify 403 vs 200. Observe the tokens returned by two consecutive GETs and explain why XOR-masked values can differ even when the expected session token has not rotated.

### Exercise 5 — Form Login and Logout

Build a fixture enabling `formLogin`, `logout`, and a test-only user store. Test `POST /login` without CSRF and with `csrf()`. Then perform real login and logout **without the helper** using real tokens and `WebSession` cookies, verifying the old token is not unconditionally retained.

### Exercise 6 — CORS Preflight

A frontend at `https://app.example.com` sends JSON POST requests with `X-CSRF-TOKEN`. Configure a Reactive `CorsConfigurationSource` and test OPTIONS from allowed and untrusted origins without `csrf()`. Why does a passing preflight not prove a session-cookie POST will pass CSRF?

### Exercise 7 — Multiple Security Chains

Design a Bearer-only API chain `/api/**` and a browser fallback chain. Disable CSRF only on the API chain **after a threat-model review**; verify browser `POST /orders` without a token still gets 403, while `/api/orders` requires Bearer authentication and scopes. What happens if the API matcher becomes `/**`?

### Exercise 8 — Slice Tests vs Real Server

On Spring Boot 3.5 or 4.x, write a `@WebFluxTest` importing the right security config. Compare it with `@SpringBootTest(RANDOM_PORT)`: mock tests can use `csrf()`, whereas real HTTP clients must submit the `WebSession` cookie and header token from the bootstrap GET. Observe the error raised if you try applying the mock mutator to a `bindToServer` client.

### Exercise 9 — Non-Interchangeable Protection Layers

Keep the `csrf()` positive test green while deliberately dropping CSP on HTML, over-broadening CORS origins, or removing the fallback chain. Write separate tests to catch each regression and explain why the CSRF test could not detect them.

## 22. Pre-Merge Checklist for `csrf()`-Related Tests

- [ ] Target stack is confirmed as WebFlux Reactive; Servlet `SecurityMockMvcRequestPostProcessors` is never used.
- [ ] `spring-security-test` matches the runtime Security, Framework, and Boot versions.
- [ ] Mock `WebTestClient` binds to `ApplicationContext` with `.apply(springSecurity())`.
- [ ] Test application context contains the target `SecurityWebFilterChain`, `CsrfWebFilter`, and CSRF repository/handler.
- [ ] At least **one POST without `csrf()` returns 403** and **one POST with the same principal and `csrf()` is processed**.
- [ ] Separate authorization tests exist so not every 403 is assumed to be CSRF.
- [ ] `csrf().useInvalidToken()` (Servlet-only) is not called; invalid tokens are tested via `WebSession`/headers.
- [ ] `GET /csrf` returns the handler-exposed token with `Cache-Control: no-store` if a token endpoint is used.
- [ ] Token round-trip tests preserve the session cookie and **do not call `csrf()` on the POST**.
- [ ] Masked tokens are not hard-coded as raw tokens; tests match the version's actual handler and repository.
- [ ] Stale tokens after login/logout are tested through real authentication flows, not inferred from `mockUser()`.
- [ ] OPTIONS preflight tests verify CORS origin, method, and headers independently without using `csrf()` to "fix" CORS.
- [ ] Bearer-only API and browser session chains are tested independently; browser CSRF is never disabled just because the API uses JWT.
- [ ] Slice tests import custom security configs rather than disabling Security filters for missing beans.
- [ ] `csrf()` is neither expected to emit real headers/cookies nor applied to `bindToServer()`.
- [ ] Cookie `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` and CORS behaviors are tested in a browser or over public HTTPS when needed.
- [ ] CSP, HSTS, HTTP firewall, and sessions have dedicated regression tests.
- [ ] CSRF tokens, session IDs, JWTs, passwords, and sensitive bodies are never logged in CI logs or artifacts.

## 23. Official References

1. [Spring Security — Reactive Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) — `mutateWith(csrf())` syntax and its purpose of supplying valid CSRF test conditions.
2. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `bindToApplicationContext` and `apply(springSecurity())`.
3. [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html) — `csrf()`, `mockUser()`, and `springSecurity()` methods.
4. [Spring Security API — CsrfMutator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.CsrfMutator.html) — `WebTestClientConfigurer`/`MockServerConfigurer` interface and mock handler scope.
5. [Spring Security source — SecurityMockServerConfigurers](https://github.com/spring-projects/spring-security/blob/main/test/src/main/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.java) — branch/version-specific implementation reference; do not treat internal details as permanent contracts.
6. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — `CsrfWebFilter`, WebSession/cookie repositories, `ServerCsrfTokenRequestHandler`, BREACH protection, and form/header tokens.
7. [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html) — filter behavior, default request matcher, token repository, and request handler.
8. [Spring Security — Reactive Authentication Tests](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html) and [OAuth2 Tests](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html) — roles of `mockUser()` and `mockJwt()`.
9. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`, `SecurityWebFilterChain`, matchers, and multi-chain setup.
10. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html), [Reactive Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html), and [Reactive Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — HTTP defense layers independent of CSRF.
11. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — mock controller, router, context, and live server setups.
12. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`/`@SpringBootTest` and version-specific test configuration.
13. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site-Request-Forgery-Prevention_Cheat_Sheet.html) — threat model, synchronizer tokens, SameSite, and defense in depth.

**Self-assessment:** Which package does `SecurityMockServerConfigurers.csrf()` belong to, and which type of test client uses it? Why does a passing POST test with `csrf()` not prove the server actually saved and verified a real HTTP token? Within the same `WebSession`, how do you test missing, invalid, and valid tokens **without** using the helper? Why can masked tokens from two GET requests differ? When does OPTIONS not require CSRF while CORS still rejects it? And why must you still test authentication, authorization, headers, the firewall, sessions, and chain matchers separately even when CSRF tests are green?
