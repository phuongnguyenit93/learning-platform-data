# Testing `Mono<CsrfToken>` Retrieval and Session Lifecycle

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Orientation:** Applying and testing Spring Security's HTTP and browser defense layers—from CSRF and sessions to CORS, headers, CSP, HSTS, and firewalls on Servlet and Reactive stacks; **this lesson focuses specifically on WebFlux**.  
> **Goal:** Understand how `CsrfWebFilter` exposes `Mono<CsrfToken>` via `ServerWebExchange`, when tokens are generated/saved on subscription, how `WebSession` is started, rotated, expired, or invalidated, and how to verify these behaviors with `WebTestClient`.  
> **Reference versions:** Spring Security 6.5/7.x, Spring Framework WebFlux, Spring Boot 3.5/4.x, Java 17+, JUnit 5, and `spring-security-test`. Servlet-only APIs are clearly distinguished.

## 1. Real-World Problem: Why Does GET Return a Token Yet POST Still Gets 403?

An SPA or form-based application authenticates with a session cookie. On initial load, it calls `GET /csrf` to obtain a token and then sends a POST to create an order:

```text
Browser / WebTestClient
    |
    | GET /csrf
    v
CsrfWebFilter exposes Mono<CsrfToken>
    |
    | Controller consumes Mono
    v
WebSessionServerCsrfTokenRepository
    |-- generates expected token T1 (if absent)
    |-- stores it in WebSession S1
    |
    +--> Response body: handler-exposed token M1
    +--> Set-Cookie: SESSION=<session-id-S1>
                       |
                       v
Browser sends POST /orders:
  Cookie: SESSION=<session-id-S1>
  X-CSRF-TOKEN: <token-M1>
                       |
                       v
CsrfWebFilter loads expected T1, resolves actual M1
    |-- valid: request proceeds to authorization/handler
    +-- missing/wrong/different cookie: usually 403
```

In practice, three distinct failures are routinely lumped together as "CSRF isn't working":

1. **The token publisher is never consumed:** the controller or view reads the attribute without subscribing to `Mono<CsrfToken>`; no token is generated or saved, so GET fails to emit the expected session cookie.
2. **The session is not preserved:** GET creates session S1, yet POST omits the `SESSION` cookie or the browser/proxy drops it; the repository cannot reload S1's expected token.
3. **The token changed or became invalid:** login/logout, session invalidation, timeout, or the XOR request handler causes the exposed token to differ from the raw expected token.

Merely writing `client.mutateWith(csrf()).post(...).expectStatus().isOk()` **does not verify** any of these three points: that is a mock Security test helper, not a browser token lifecycle. This lesson focuses explicitly on testing **`Mono` → `WebSession` → cookie → subsequent request**.

### 1.1. After This Lesson, You Will Be Able To

1. Retrieve `Mono<CsrfToken>` with the exact key from `ServerWebExchange`, avoiding Servlet `HttpServletRequest` mistakes.
2. Consume the publisher in controllers, `@ControllerAdvice`, or views without calling `block()` on the event loop.
3. Distinguish `getSession()`, `WebSession.start()`, `getAttributes().put(...)`, `save()`, `changeSessionId()`, and `invalidate()`.
4. Write bootstrap GET tests that actually trigger token and session-cookie issuance, then reuse both on POST.
5. Write negative tests: missing session, wrong session, bad token, post-invalidation token, expired cookie, and logout.
6. Separate `csrf()` mutator tests from real-token verification while keeping authentication/authorization from interfering.
7. Understand `XorServerCsrfTokenRequestAttributeHandler`, raw vs masked values, deferred loading, session fixation, and how cookie repositories differ from `WebSession`.
8. Build a regression matrix across mock `WebTestClient`, live HTTP servers, and browser/HTTPS staging.

## 2. Four Key Objects, Four Distinct Responsibilities

| Object | API | Responsibility | When to Test Separately |
| --- | --- | --- | --- |
| CSRF filter | `org.springframework.security.web.server.csrf.CsrfWebFilter` | Exposes token publisher on exchange; validates unsafe requests | Is CSRF active in the chain? Are tokenless POSTs blocked? |
| Repository | `ServerCsrfTokenRepository` | `generateToken`, `saveToken`, `loadToken` for expected tokens | Is the token saved in the right `WebSession` and reloaded next request? |
| Request handler | `ServerCsrfTokenRequestHandler` | Exposes token to views/controllers and resolves actual token from header/form | Raw vs XOR-masked format, accepted headers/parameters |
| Web session | `org.springframework.web.server.WebSession` | Manages ID, attributes, max idle time, started/expired/invalidate | `SESSION` cookie, session continuity, and lifetime |

### 2.1. The Request Attribute Holds a **Mono**, Not Always a Direct `CsrfToken`

The official Javadoc specifies:

```java
Mono<CsrfToken> csrfToken =
    exchange.getAttribute(CsrfToken.class.getName());
```

The attribute key is the fully qualified class name `org.springframework.security.web.server.csrf.CsrfToken`—not the string `"_csrf"` and not Servlet's `CsrfToken.class.getName()` under `org.springframework.security.web.csrf`. Views may reference a `_csrf` model attribute via framework integration, yet that is a **template-exposed name**, not the required key in `ServerWebExchange.getAttributes()`.

In Reactive code, never do:

```java
// WRONG: getAttribute returns Mono<CsrfToken>, not CsrfToken directly.
CsrfToken wrong = exchange.getAttribute(CsrfToken.class.getName());

// WRONG in a WebFlux request handler: calling block() on the event loop.
CsrfToken blocking = csrfMono.block();
```

Instead, **return the publisher** or compose with `map`/`flatMap` so WebFlux subscribes at the HTTP boundary.

### 2.2. `ServerCsrfTokenRepository` and `WebSession` Are Not the Same Thing

The default repository in WebFlux is `WebSessionServerCsrfTokenRepository`. It stores the expected token in **session attributes**; the `SESSION` cookie carries only the **session ID**, not the raw expected token. The browser request must supply both the session cookie and the actual token in a header or form field.

```text
WebSession S1: { ... , expected-CsrfToken: raw-T1 }
       ^
       | lookup via SESSION cookie
       |
Request Cookie: SESSION=opaque-S1-id
Request Header: X-CSRF-TOKEN=exposed-token-M1
```

Between two requests, if the client **fails** to send cookie S1, the `WebSession` repository has no expected token T1 to compare against. Never use a global variable or static token to fake storage and call it an integration test.

### 2.3. Session Cookies Differ from CSRF Cookies

`CookieServerCsrfTokenRepository` is an **optional** setup when an SPA wants JavaScript to read an `XSRF-TOKEN` cookie. It does not use `WebSession` to store expected CSRF tokens like the default repository.

| Criterion | WebSession Repository | Cookie Repository |
| --- | --- | --- |
| Expected CSRF token | Server-side `WebSession` attributes | Client-supplied `XSRF-TOKEN` cookie |
| Cookie to preserve | `SESSION` (common default) | `XSRF-TOKEN`; possibly also `SESSION` for authentication |
| Token returned by browser | `X-CSRF-TOKEN` header or `_csrf` form parameter | `X-XSRF-TOKEN` header or `_csrf` parameter |
| Session-binding | Token bound to the specific `WebSession` | Not inherently bound to server-side `WebSession` |
| Must SPA JS read cookies? | Not required; GET token endpoint is an option | Often must read `XSRF-TOKEN` if using raw-cookie flow |

This lesson uses the **default `WebSession` repository** to test session lifecycles, then contrasts it with the cookie repository to prevent misapplying conclusions across architectures.

## 3. Reactive Semantics: Deferred, Lazy, and Subscription

### 3.1. Calling `getAttribute` Does Not Subscribe to the Token

Distinguish "holding a publisher reference" from "actually consuming it":

```java
@GetMapping("/wrong")
public Mono<String> wrong(ServerWebExchange exchange) {
    Mono<CsrfToken> token =
        exchange.getAttribute(CsrfToken.class.getName());

    // Only grabs the reference; never composes or subscribes to token.
    return Mono.just("ok");
}

@GetMapping("/csrf")
public Mono<CsrfToken> right(ServerWebExchange exchange) {
    Mono<CsrfToken> token =
        exchange.getAttribute(CsrfToken.class.getName());

    if (token == null) {
        return Mono.error(
            new IllegalStateException("CSRF filter not active"));
    }

    // Framework subscribes to the returned publisher.
    return token;
}
```

The `right` snippet demonstrates the principle—**do not** expose the raw token object directly as an unguarded production API. In the fixture below, we return a minimal JSON envelope with `Cache-Control: no-store`. Never log tokens or put them in URL query strings, analytics, or traces.

### 3.2. `doOnNext` Runs Only When Subscribed

```java
Mono<CsrfToken> tokenMono =
    exchange.getAttribute(CsrfToken.class.getName());

if (tokenMono != null) {
    Mono<CsrfToken> withTrace = tokenMono.doOnNext(token -> {
        // Record only event counters; NEVER log token.getToken().
        incrementCsrfBootstrapMetric();
    });

    // withTrace also does not execute until subscribed.
}
```

`incrementCsrfBootstrapMetric` is illustrative metric pseudocode, not a Spring API. **Never call `subscribe()` manually** inside a handler to "force token generation": that creates out-of-band side effects outside the response lifecycle, complicating error handling and save timing. Compose the publisher and return it.

### 3.3. New Tokens Are Saved Only When the `Mono` Is Consumed

Spring Security notes in the `CsrfWebFilter` Javadoc that if a new token is generated, it is saved automatically when `Mono<CsrfToken>` is subscribed to. This avoids creating sessions on GET requests that never render a token.

```text
GET /public/ping:
  CsrfWebFilter places Mono<CsrfToken> on exchange
  Controller ignores it
  -> do not assume a session is created just for CSRF

GET /csrf:
  Controller consumes Mono<CsrfToken>
  -> repository loads or generates + saves
  -> WebSession attributes hold expected token
  -> WebSession can start and emit a session cookie
```

Some applications have other filters or controllers that create sessions (authentication, `WebSession.start()`), so asserting "public GET emits no `SESSION`" holds only when the fixture excludes other session-creating components.

### 3.4. A Created `WebSession` Differs from a **Started** `WebSession`

The `WebSession` Javadoc states that instantiating a `WebSession` does not automatically start the session or guarantee sending a session ID to the client. A session starts when:

- `session.start()` is called explicitly; or
- A session attribute is added, e.g., `session.getAttributes().put("key", value)`.

To persist the session and emit a cookie, the WebFlux session manager/store must also execute `save()` at the appropriate phase, typically upon response commit. **Never assume calling `exchange.getSession()` alone is enough**:

```java
// Accesses session object, not necessarily started:
Mono<WebSession> access = exchange.getSession();

// Explicitly start, if a session is genuinely needed:
Mono<Void> started = exchange.getSession()
    .doOnNext(WebSession::start)
    .then();
```

Here too, `access` and `started` are publishers. Unless returned/composed and subscribed to, nothing happens. Do not start sessions on every GET just to make a CSRF test pass; bootstrap only when the client actually needs a token.

### 3.5. Raw and Exposed Tokens Differ Due to XOR Masking

Spring Security 5.8 defaulted to `ServerCsrfTokenRequestAttributeHandler`; since 6.0, WebFlux defaults to `XorServerCsrfTokenRequestAttributeHandler` to mitigate BREACH attacks. The token returned from `CsrfToken.getToken()` may be masked:

```text
WebSession expected raw token = R1
   |
   +--> GET /csrf #1: exposed masked M1
   +--> GET /csrf #2: exposed masked M2

M1 can differ from M2 even when R1 has not rotated.
POST with same session S1, header containing M1 or M2:
  handler decodes -> raw R1 -> valid
```

Never assert two JSON token strings are equal to prove repository persistence. Use a **round-trip through the request handler** or test `ServerCsrfTokenRepository.loadToken` directly to inspect the raw expected token.

## 4. Setting Up a Reusable WebFlux Test Fixture

Every test must traverse the same Security WebFilters and real endpoints. The fixture below requires no database or external identity provider: it includes a controller, a side-effect counter, a Security chain, and a **test-only** user store, using the default `WebSession` repository.

### 4.1. Gradle and Maven

With Spring Boot managing versions:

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

Maven:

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

Spring Boot 4 splits test starters by web stack; pick dependencies and annotation packages matching your active BOM. Never force Spring Security 7 onto an incompatible Boot/Framework line. This lesson **does not execute builds**; you can check resolved versions in your project with:

```bash
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-security-web --configuration runtimeClasspath
./mvnw dependency:tree -Dincludes=org.springframework.security
```

On Windows, use `gradlew.bat`/`mvnw.cmd`. Avoid duplicating runtime starters already declared in your project.

### 4.2. Controller with Endpoints That **Do Not** vs **Do** Consume the Token

```java
package com.example.reactivelifecycle;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

final class OrderCounter {
    private final AtomicInteger value = new AtomicInteger();

    int get() { return value.get(); }
    void reset() { value.set(0); }
    void record() { value.incrementAndGet(); }
}

@RestController
public class SessionCsrfController {

    public record CsrfEnvelope(
        String headerName, String parameterName, String token
    ) {}

    private final OrderCounter counter;

    public SessionCsrfController(OrderCounter counter) {
        this.counter = counter;
    }

    // Does not read CSRF token; this GET keeps read-only semantics.
    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    // Intentionally grabs reference WITHOUT subscribing to the token.
    @GetMapping("/public/unused-token")
    public Mono<String> unusedToken(ServerWebExchange exchange) {
        Mono<CsrfToken> unused =
            exchange.getAttribute(CsrfToken.class.getName());
        return Mono.just("read-only");
    }

    // Token bootstrap: framework subscribes when writing JSON response.
    @GetMapping("/csrf")
    public Mono<ResponseEntity<CsrfEnvelope>> csrf(
            ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter did not expose token"
            ));
        }

        return source.map(token ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new CsrfEnvelope(
                    token.getHeaderName(),
                    token.getParameterName(),
                    token.getToken()
                ))
        );
    }

    @PostMapping("/orders")
    public Mono<String> order() {
        return Mono.fromSupplier(() -> {
            counter.record();
            return "created";
        });
    }

    // TEST-ONLY route: illustrates explicit session.start()
    @GetMapping("/test/session/start")
    public Mono<String> startSession(ServerWebExchange exchange) {
        return exchange.getSession()
            .doOnNext(WebSession::start)
            .thenReturn("started");
    }

    // TEST-ONLY route: invalidation for the request's session.
    @PostMapping("/test/session/invalidate")
    public Mono<String> invalidateSession(ServerWebExchange exchange) {
        return exchange.getSession()
            .flatMap(WebSession::invalidate)
            .thenReturn("invalidated");
    }
}
```

Even with "test" in their paths, the two `/test/session/**` routes **mutate session state**. Register them only in a test fixture or test profile—never expose them in production. In a real app, invalidation occurs via an authenticated logout handler rather than a public test-only endpoint.

`/public/unused-token` intentionally leaves `unused` unsubscribed to demonstrate **no subscription**. Java compilers may warn about an unused local variable, which is deliberate here for teaching. Because the handler returns `Mono.just(...)` without subscribing to `unused`, do not expect tokens to be saved on this endpoint.

### 4.3. Security Chain Keeping CSRF Enabled

```java
package com.example.reactivelifecycle;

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
public class TestSecurityConfig {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/csrf").permitAll()
                .anyExchange().authenticated()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService users() {
        return new MapReactiveUserDetailsService(
            User.withUsername("alice")
                .password("{noop}testing-only")
                .roles("USER")
                .build()
        );
    }
}
```

`WebSessionServerCsrfTokenRepository` is the default, so `csrfTokenRepository(...)` does not need to be set explicitly. To state it explicitly:

```java
http.csrf(csrf -> csrf.csrfTokenRepository(
    new WebSessionServerCsrfTokenRepository()
));
```

This **replaces** `.csrf(Customizer.withDefaults())` inside the chain rather than registering a second chain. `{noop}` passwords are **for test fixtures only**—never use them in production.

### 4.4. Plain Spring Test WebFlux Infrastructure

```java
package com.example.reactivelifecycle;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class TestWebConfig {

    @Bean OrderCounter counter() {
        return new OrderCounter();
    }

    @Bean SessionCsrfController sessionCsrfController(
            OrderCounter counter) {
        return new SessionCsrfController(counter);
    }
}
```

`@EnableWebFlux` supplies WebFlux infrastructure for a plain Spring Test context. In a Spring Boot app using WebFlux auto-configuration, do not add this annotation mechanically because it alters Boot's WebFlux auto-config defaults.

### 4.5. Building `WebTestClient` with Security Integrated

```java
package com.example.reactivelifecycle;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    TestWebConfig.class,
    TestSecurityConfig.class
})
class WebSessionCsrfLifecycleTest {

    @Autowired ApplicationContext context;
    @Autowired OrderCounter counter;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        counter.reset();
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    // The @Test methods and helpers in the following sections belong in this class.
}
```

We use `bindToApplicationContext`, **not `bindToController`**, so the mock WebFlux pipeline loads real Security WebFilters. `apply(springSecurity())` enables `mockUser()/csrf()` mutators in the mock context. Applying `client.mutateWith(...)` per request prevents principal leakage between tests. `OrderCounter` is shared in the context, so these tests assume sequential execution; isolate counter and session fixtures if running JUnit in parallel.

## 5. Testing "Unused Token" vs "Consumed Token"

### 5.1. A GET That Does Not Consume the Token Does Not Start a WebSession for CSRF

In a fixture with no other WebFilter/handler creating a session:

```java
@Test
void unusedCsrfPublisherDoesNotRequireSessionCookie() {
    client.get().uri("/public/unused-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().doesNotExist("Set-Cookie")
        .expectBody(String.class).isEqualTo("read-only");
}
```

**What this test proves:** in this isolated fixture, merely reading `Mono<CsrfToken>` from the exchange without consuming it does not generate/save a token or emit a session cookie. If another Security or WebFilter component creates a session, `Set-Cookie` may still appear and the test's scope must be adjusted accordingly.

### 5.2. Bootstrap GET Must Consume `Mono<CsrfToken>`

```java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

@Test
void consumingCsrfMonoCreatesExpectedSessionCookie() {
    EntityExchangeResult<SessionCsrfController.CsrfEnvelope> result =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Cache-Control", ".*no-store.*")
            .expectBody(SessionCsrfController.CsrfEnvelope.class)
            .returnResult();

    var body = result.getResponseBody();
    assertNotNull(body);
    assertNotNull(body.headerName());
    assertNotNull(body.token());

    ResponseCookie session =
        result.getResponseCookies().getFirst("SESSION");
    assertNotNull(session, "Expected WebSession cookie");
    org.junit.jupiter.api.Assertions.assertFalse(
        session.getValue().isBlank());
}
```

With the default `WebSessionServerCsrfTokenRepository`, generating and saving a new token into `WebSession` attributes starts the `WebSession`; the common default WebFlux cookie name is `SESSION`. Apps using Spring Session or a custom `WebSessionIdResolver` may need to check a different cookie name.

### 5.3. Comparing `GET /public/ping` and `GET /csrf`

| Request | Accesses `Mono<CsrfToken>`? | Subscribes to Token? | Fixture Expectation |
| --- | --- | --- | --- |
| `GET /public/ping` | `CsrfWebFilter` may expose it | Controller ignores it | No new session required solely for CSRF |
| `GET /public/unused-token` | Controller reads publisher | **No** | No new session required solely for CSRF |
| `GET /csrf` | Controller reads publisher | **Yes**, via response publisher | Token generated/loaded; `WebSession` saved if needed |
| `POST /orders` without token | Filter must resolve/validate | CSRF checked | Typically 403 before controller |

Tokens can also be consumed by templates, additional filters, or `@ControllerAdvice`, so "controller does not consume" suffices only when no downstream subscriber exists in the pipeline. Always test against the full application context rather than generalizing from a lone handler.

## 6. Writing a Bootstrap Helper and Preserving Session Cookies Properly

To test session lifecycles, we must extract the token from one HTTP exchange and pass **that exchange's exact cookie** into subsequent requests. Do not rely on a shared `WebTestClient` with `mutateWith(csrf())` everywhere.

### 6.1. A Record Representing a Session/Token Pair

Add to `WebSessionCsrfLifecycleTest`:

```java
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

record SessionToken(
    String cookieName,
    String sessionId,
    String headerName,
    String parameterName,
    String exposedToken
) {}

SessionToken bootstrap() {
    EntityExchangeResult<SessionCsrfController.CsrfEnvelope> result =
        client.get().uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(SessionCsrfController.CsrfEnvelope.class)
            .returnResult();

    SessionCsrfController.CsrfEnvelope body =
        result.getResponseBody();
    assertNotNull(body);
    assertNotNull(body.token());
    assertNotNull(body.headerName());

    ResponseCookie sessionCookie =
        result.getResponseCookies().getFirst("SESSION");
    assertNotNull(sessionCookie);

    return new SessionToken(
        sessionCookie.getName(),
        sessionCookie.getValue(),
        body.headerName(),
        body.parameterName(),
        body.token()
    );
}
```

Both session ID and CSRF token are **secret-bearing values**: never print them to CI logs, reports, or failure messages. Never call `System.out.println(token.exposedToken())`. In real HTTP responses, `Set-Cookie` must carry appropriate flags (`Secure`/`HttpOnly`/`SameSite`), verified in browser staging.

### 6.2. An Unmanaged Cookie Jar Can Skew Results

The mock `WebTestClient` in these examples **has no automatic cookie jar**. Therefore:

- A fresh `bootstrap()` receives no cookies from prior calls and starts a new session.
- `.cookie(token.cookieName(), token.sessionId())` explicitly sends S1 as required by the test.
- If your project configures an HTTP client with a cookie store or `defaultCookie`, isolate state between tests so two bootstrap calls genuinely remain independent.

Behind a reverse proxy, cookie `Path`/`Domain` attributes decide whether a browser sends cookies on another route; mock `.cookie(...)` bypasses browser matching rules. That is why HTTPS E2E testing remains necessary.

## 7. Missing, Invalid, and Valid Token Triad on the **Same Session**

The following tests use `bootstrap()` and `OrderCounter`. **Never call `mutateWith(csrf())` on POST**, because the goal is testing actual HTTP tokens alongside `WebSession`.

### 7.1. Session Present Without an Actual CSRF Token

```java
@Test
void authenticatedPostWithoutTokenIsForbidden() {
    SessionToken token = bootstrap();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.get());
}
```

Being authenticated does not supply CSRF. Browsers auto-send session cookies, not the secret header or form field. This is the exact condition CSRF attackers try to exploit.

### 7.2. Right Session and Header Name, Wrong Token Value

```java
@Test
void postWithIncorrectTokenIsForbidden() {
    SessionToken token = bootstrap();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .header(token.headerName(), "intentionally-wrong-token")
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.get());
}
```

A string with the wrong value or invalid XOR format must be rejected. Custom error handlers may return a different status, though 403 is default; tests should assert your application's contract.

### 7.3. Right Session and Handler-Exposed Token

```java
@Test
void postWithCorrectSessionAndCsrfTokenReachesHandler() {
    SessionToken token = bootstrap();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");

    assertEquals(1, counter.get());
}
```

This is a critical positive control: if both invalid and valid requests return 403, **you cannot conclude** `WebSession` caught the bad token—authorization or another filter may be rejecting everything.

### 7.4. Valid Token Without Its Original Session Cookie

```java
@Test
void tokenFromPreviousSessionWithoutCookieIsRejected() {
    SessionToken token = bootstrap();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        // Intentionally OMIT the SESSION cookie.
        .header(token.headerName(), token.exposedToken())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.get());
}
```

The expected CSRF token lives in `WebSession` S1, not in a standalone header the server trusts without S1. If the request still reaches the controller, check whether CSRF is enabled on the chain, whether matchers exempt the URL, or whether a shared client retained the `csrf()` mutator.

### 7.5. Tokens from Another Session Cannot Be Reused Across Sessions

```java
import static org.junit.jupiter.api.Assertions.assertNotEquals;

@Test
void tokenFromDifferentSessionIsRejected() {
    SessionToken first = bootstrap();
    SessionToken second = bootstrap();

    assertNotEquals(first.sessionId(), second.sessionId());

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(second.cookieName(), second.sessionId())
        .header(second.headerName(), first.exposedToken())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.get());
}
```

If a custom cookie jar causes both bootstrap requests to share the same session cookie, modify the helper to use **two isolated clients**. Under the default `WebSession` repository, expected tokens are bound per session—never a single app-wide singleton.

### 7.6. The Second Session's Own Valid Token Must Succeed

```java
@Test
void secondSessionUsesItsOwnToken() {
    SessionToken first = bootstrap();
    SessionToken second = bootstrap();

    assertNotEquals(first.sessionId(), second.sessionId());

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(second.cookieName(), second.sessionId())
        .header(second.headerName(), second.exposedToken())
        .exchange()
        .expectStatus().isOk();
}
```

This positive control pairs with the negative S2/T1 test: if S2/T2 is also rejected, the session cookie may not have been preserved or the handler may expect a different format, rather than S1's token failing due to cross-session isolation.

### 7.7. Submitting the Actual Token via the Right Form Field

For URL-encoded forms, use `CsrfToken.getParameterName()` (typically `_csrf`) rather than guessing a name:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

@Test
void formSubmissionCanUseCsrfParameter() {
    SessionToken token = bootstrap();

    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(token.cookieName(), token.sessionId())
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(
            token.parameterName(), token.exposedToken()
        ))
        .exchange()
        .expectStatus().isOk();
}
```

The `POST /orders` fixture does not require a JSON body. For production controllers accepting only `application/json`, send the CSRF HTTP header alongside a JSON body instead of changing content types just to pass tests.

### 7.8. Comparison with the `csrf()` Helper — Simulated Valid Case

```java
@Test
void csrfMockMutatorIsNotARepositoryRoundTripTest() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk();
}
```

`SecurityMockServerConfigurers.csrf()` is **for mock `WebTestClient`** to treat a request as CSRF-valid when testing handlers or authorization. It does not verify the repository actually stored T1 inside S1; tests 7.1–7.7 verify real storage and actual tokens.

## 8. `WebSession` Lifecycle: Creation, Start, ID Rotation, Expiry, Invalidation

### 8.1. Key `WebSession` Methods

| API | Effect | Automatically Creates a New CSRF Token? |
| --- | --- | --- |
| `exchange.getSession()` | Returns `Mono<WebSession>` for the request | Not by itself |
| `session.start()` | Starts the session (when saved, issues ID cookie) | Not by itself |
| `session.getAttributes().put(k,v)` | Adds an attribute, implicitly starting the session | No, unless the repo writes the token |
| `session.changeSessionId()` | Generates a new session ID while keeping attributes per contract | Does not automatically rotate raw CSRF tokens |
| `session.setMaxIdleTime(Duration)` | Sets idle timeout limit | No |
| `session.isExpired()` | Checks expiration status based on idle time | No |
| `session.invalidate()` | Invalidates and clears session storage | Old token is no longer expected in the session |
| `session.save()` | Persists session to store | Should not be called arbitrarily in every handler |

`WebSession.changeSessionId()` is a **session fixation defense** invoked by authentication strategies on login. It does not automatically rotate raw CSRF tokens. If your app configures a logout strategy that clears tokens, token lifecycles can change independently of session ID rotation.

### 8.2. Why `start()` Does Not Mean `generateToken()`

```text
GET /test/session/start:
  exchange.getSession() -> WebSession.start()
  Response may emit SESSION cookie
  No CsrfToken required inside session

GET /csrf:
  CsrfWebFilter exposes Mono<CsrfToken>
  Controller consumes -> repo generates/saves expected token
  WebSession attributes hold CSRF token
  Response may emit SESSION cookie
```

Thus, **seeing a `SESSION` cookie does not prove a CSRF token was generated**. Conversely, the default repository storing a token in the session typically causes the session to start. To prove the token exists, test `GET /csrf` bootstrap followed by a same-session actual-token POST.

### 8.3. Minimal Unit Test for `WebSession.start()` and Attributes

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.server.MockWebSession;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void creatingSessionObjectDoesNotStartIt() {
    MockWebSession session = new MockWebSession();
    assertFalse(session.isStarted());

    session.start();
    assertTrue(session.isStarted());
}

@Test
void addingAnAttributeStartsSession() {
    MockWebSession session = new MockWebSession();
    assertFalse(session.isStarted());

    session.getAttributes().put("test-state", "value");
    assertTrue(session.isStarted());
}
```

`MockWebSession` is a Spring Framework test double. Do not assume this verifies browser cookie delivery—cookies belong to the `WebSessionManager` and HTTP response, not the `WebSession` object itself.

### 8.4. Testing `start()` via HTTP Response in the Fixture

Route `/test/session/start` from Section 4.2 is protected by authentication. With a mock user:

```java
@Test
void startingSessionExplicitlyIssuesSessionCookie() {
    var result = client.mutateWith(mockUser("alice"))
        .get().uri("/test/session/start")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("started")
        .returnResult();

    assertNotNull(
        result.getResponseCookies().getFirst("SESSION")
    );
}
```

This test only proves **the session started** and a cookie was issued in the default fixture. It does not test CSRF tokens, since the endpoint never consumes `Mono<CsrfToken>`.

## 9. Session Invalidation: Can an Old Token Still Be Used?

With session-based CSRF, a previously stored token **ceases to be valid** once `WebSession` is invalidated. Invalidation clears session storage, so the repository can no longer load an expected token for the destroyed session.

### 9.1. Testing GET → POST Invalidate → POST Old Token

Our test-only `POST /test/session/invalidate` route has CSRF enabled in the fixture. Therefore, the **session invalidation request itself** must carry a valid token:

```java
@Test
void sessionInvalidationRejectsOldCsrfToken() {
    SessionToken before = bootstrap();

    // 1. Invalidate the session with a valid state-changing request.
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/test/session/invalidate")
        .cookie(before.cookieName(), before.sessionId())
        .header(before.headerName(), before.exposedToken())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("invalidated");

    // 2. Retry with the old session ID and token, WITHOUT calling csrf().
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .cookie(before.cookieName(), before.sessionId())
        .header(before.headerName(), before.exposedToken())
        .exchange()
        .expectStatus().isForbidden();

    assertEquals(0, counter.get(),
        "Session/token invalidated must not create an order");
}
```

`mockUser()` still supplies the principal on the second request to **isolate CSRF**; in production after logout, the user also loses authentication, so the HTTP status may be 401 or a redirect instead of 403. To test full logout, use **real authentication and a cookie jar**, not just a mock principal.

### 9.2. Bootstrapping a Fresh Token After Invalidation

```java
@Test
void newSessionCanBootstrapFreshCsrfToken() {
    SessionToken old = bootstrap();

    client.mutateWith(mockUser("alice"))
        .post().uri("/test/session/invalidate")
        .cookie(old.cookieName(), old.sessionId())
        .header(old.headerName(), old.exposedToken())
        .exchange()
        .expectStatus().isOk();

    // A fresh GET without carrying cookies from the invalidated session.
    SessionToken fresh = bootstrap();
    org.junit.jupiter.api.Assertions.assertNotEquals(
        old.sessionId(), fresh.sessionId());

    client.mutateWith(mockUser("alice"))
        .post().uri("/orders")
        .cookie(fresh.cookieName(), fresh.sessionId())
        .header(fresh.headerName(), fresh.exposedToken())
        .exchange()
        .expectStatus().isOk();
}
```

Do not assert `old.exposedToken()` differs from `fresh.exposedToken()` as your **sole proof**: XOR masking uses randomness even when a raw expected token does not rotate. Checking session IDs, repository state, and acceptance of the fresh token is much more meaningful.

### 9.3. Unit Testing Invalidation Is Not an HTTP Test

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.server.MockWebSession;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void invalidationClearsSessionState() {
    MockWebSession session = new MockWebSession();
    session.getAttributes().put("demo-csrf-state", "present");
    assertTrue(session.isStarted());

    StepVerifier.create(session.invalidate())
        .verifyComplete();

    assertFalse(session.getAttributes()
        .containsKey("demo-csrf-state"));
}
```

This unit test confirms only that `WebSession.invalidate()` clears a session test double; it does **not** prove `CsrfWebFilter` reloads or rejects tokens properly after invalidation. The HTTP test in Section 9.1 tests that integration behavior.

### 9.4. Never Leave Test-Only Invalidation Endpoints in Production

`POST /test/session/invalidate` demonstrates low-level lifecycle behavior, not how to build application logout. In production, properly configure Spring Security's `LogoutWebFilter`, logout handlers, session invalidation, and cookie clearing. Letting anonymous callers hit an arbitrary session-destruction endpoint can create logout-CSRF or denial-of-service risks.

## 10. Rotating Session IDs Does Not Automatically Rotate CSRF Tokens

`WebSession.changeSessionId()` helps prevent session fixation after authentication. It instructs the session store/manager to change the ID while preserving session attributes per contract. That is **distinct** from `ServerCsrfTokenRepository.saveToken(exchange, null)` used to clear tokens.

### 10.1. Unit Test for `changeSessionId()`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.server.MockWebSession;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

@Test
void changingSessionIdPreservesAttributes() {
    MockWebSession session = new MockWebSession();
    session.getAttributes().put("test-role", "viewer");
    String oldId = session.getId();

    StepVerifier.create(session.changeSessionId())
        .verifyComplete();

    assertNotEquals(oldId, session.getId());
    assertEquals("viewer",
        session.getAttribute("test-role"));
}
```

This test illustrates **ID rotation preserving session state**. It does not guarantee CSRF tokens remain unchanged in every login flow, because authentication success strategies may clear or rotate CSRF tokens independently.

### 10.2. Three Distinct State Transitions to Separate

| Change | Session ID | CSRF Expected Token | SecurityContext |
| --- | --- | --- | --- |
| `changeSessionId()` | New | May remain if attribute not cleared | May remain |
| `saveToken(exchange, null)` | Not necessarily changed | Token deleted | Not necessarily changed |
| `invalidate()` | Old session invalidated | Old token no longer in session | Auth session cleared per store/handler |

Do not write a test asserting "new session ID → raw token must change" unless your policy explicitly requires it. Instead, document whether your app **rotates IDs, clears CSRF tokens, invalidates sessions, or combines them** at each transition.

### 10.3. Inspecting Session IDs in HTTP Tests Without Leaking Secrets

In mock tests you may `assertNotEquals(oldId, newId)`, but never print those IDs to CI logs or failure messages. Against live HTTP servers, assert expected `Set-Cookie`/cookie-jar updates without placing IDs in query strings. Remember that `CookieWebSessionIdResolver` and Spring Session can alter cookie names and behaviors by configuration.

## 11. Session Timeout: Test **Real Expiration**, Not Just Dropping Cookies

### 11.1. `WebSession` Has an Idle Timeout

`WebSession.getMaxIdleTime()` and `setMaxIdleTime(Duration)` define the allowed inactivity interval measured from `getLastAccessTime()`. `isExpired()` reports expiration per the implementation/store. For expired sessions, the session manager/store typically issues a fresh session when a request presents an expired session ID.

```java
import java.time.Duration;

// Inside a fixture or appropriate configuration test:
session.setMaxIdleTime(Duration.ofMinutes(15));
```

This fragment illustrates calling the method on a `WebSession session` instance; you do not configure app-wide timeouts by calling this on an uninjected bean. Session managers and stores expose their own settings for global default timeouts.

### 11.2. Three Test Approaches with Different Levels of Confidence

| Scenario | How Executed | Conclusion |
| --- | --- | --- |
| Omit session cookie | POST T1 without S1 | Old token invalid **when the original session is absent** |
| Call `session.invalidate()` | POST invalidate, replay S1/T1 | Old token invalid after **explicit invalidation** |
| Wait/simulate idle expiry | Fake clock / test session store or short timeout in staging | Real **expiration semantics** of the active store |

Never use a cookieless POST as proof that you tested idle timeout. To test timeouts accurately, use a controllable clock or fake session store, or a staging environment with a configured and verified short timeout—never put long `Thread.sleep` calls inside unit tests.

### 11.3. E2E Scenario After Timeout

```text
t0:    GET /csrf -> S1, M1; log in or hold auth session
t0+:   POST /orders with S1/M1 -> succeeds
tIdle: No HTTP requests refresh lastAccessTime
tExp:  Session store marks S1 expired
tExp+: POST /orders with S1/M1 -> must be rejected
       (CSRF 403 or auth 401/redirect per chain/order)
tNew:  GET /csrf -> S2, M2
tNew+: POST /orders with S2/M2 and valid auth -> succeeds
```

**Note:** In real systems, JS polling, asset requests, or keepalives can update `lastAccessTime`. When testing timeout, verify which requests actually touch the session store; a test assuming "no activity" while the frontend polls in the background may never observe expiration.

### 11.4. UX Error Handling When a Session Expires

For an SPA, a POST after timeout may return 403 because the expected CSRF token vanished; if the auth session also expired, it may return 401 or a login redirect. Clients should detect expired sessions and **guide the user back through login/session initialization** rather than endlessly retrying side-effecting POSTs. Never disable CSRF or auto-resubmit payments just because an old token was rejected.

### 11.5. Dedicated Unit Test for `WebSession` Timeout Configuration

```java
import java.time.Duration;
import org.springframework.mock.web.server.MockWebSession;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void sessionCanBeConfiguredWithIdleTimeout() {
    MockWebSession session = new MockWebSession();
    session.setMaxIdleTime(Duration.ofMinutes(15));

    assertEquals(Duration.ofMinutes(15),
        session.getMaxIdleTime());
}
```

This tests **property configuration**—it does not advance a clock 15 minutes or test store eviction. To prove S1 expires, use scenario 11.3 or a time-controllable test store.

## 12. Raw Repository Tokens: Test Separately to Avoid XOR Confusion

`ServerCsrfTokenRepository` exposes `generateToken`, `saveToken`, and `loadToken`. In the `WebSession` repository, these three operations verify the **raw expected token** stored in the session, distinct from the XOR-masked exposed token returned by `GET /csrf`.

### 12.1. Testing Token Generation, Save, and Load

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@Test
void repositorySavesExpectedTokenInWebSession() {
    var repository = new WebSessionServerCsrfTokenRepository();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/csrf"));

    var generated = repository.generateToken(exchange).block();
    assertNotNull(generated);

    StepVerifier.create(
        repository.saveToken(exchange, generated)
            .then(repository.loadToken(exchange))
    )
        .assertNext(loaded ->
            org.junit.jupiter.api.Assertions.assertEquals(
                generated.getToken(), loaded.getToken()))
        .verifyComplete();
}
```

Here `block()` runs **only inside JUnit test setup**, never in a handler or event loop. This is a unit-style test on one `MockServerWebExchange`: it does not prove cookies travel across two HTTP requests, that the XOR handler works, or that logout clears sessions.

### 12.2. Testing `saveToken(exchange, null)`

Per the repository contract, passing `null` to `saveToken` removes the expected token:

```java
@Test
void clearingStoredTokenMakesLoadEmpty() {
    var repo = new WebSessionServerCsrfTokenRepository();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/csrf"));

    var initial = repo.generateToken(exchange).block();
    assertNotNull(initial);

    StepVerifier.create(
        repo.saveToken(exchange, initial)
            .then(repo.saveToken(exchange, null))
            .then(repo.loadToken(exchange))
    )
        .verifyComplete();
}
```

`verifyComplete()` on the `Mono<CsrfToken>` after clearing proves **no token is emitted**; chaining with `then` guarantees sequential subscription. Contrast this with calling `repo.saveToken(exchange, initial);` without subscribing, where the save may never execute.

### 12.3. Avoiding Unintended Double Subscriptions

A Reactor `Mono` can be cold, hot, cached, or deferred depending on how it is built. Never assume "subscribing twice always creates two tokens" or "subscribing twice always yields the same instance" without checking your version's implementation.

In application code, **compose only the token publisher needed for the response**; if multiple components read the token, ensure the request handler/framework preserves the contract, and write regression tests asserting **same-session POSTs succeed** rather than asserting internal subscription counts of a particular version.

## 13. `Mono<CsrfToken>` in Thymeleaf, Forms, and `@ControllerAdvice`

Reactive apps returning HTML may omit a JSON `GET /csrf` endpoint and instead render the CSRF token into a hidden form input. The view layer must then **subscribe to `Mono<CsrfToken>`** and expose `CsrfToken` under the name recognized by Spring Security's view integration.

### 13.1. `@ControllerAdvice` to Expose Tokens to Views

Example from the Spring Security Reactive CSRF Reference:

```java
package com.example.reactivelifecycle;

import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.reactive.result.view.CsrfRequestDataValueProcessor;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@ControllerAdvice
public class ReactiveCsrfModelAdvice {

    @ModelAttribute
    public Mono<CsrfToken> csrfToken(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter is not active for this request"));
        }

        return source.doOnNext(token ->
            exchange.getAttributes().put(
                CsrfRequestDataValueProcessor.DEFAULT_CSRF_ATTR_NAME,
                token
            )
        );
    }
}
```

`CsrfRequestDataValueProcessor.DEFAULT_CSRF_ATTR_NAME` corresponds to `_csrf`. This `@ControllerAdvice` supports view integration: only when **view rendering infrastructure subscribes to the returned publisher** is the token loaded and stored in the request attribute. Do not blindly apply this advice to pure JSON APIs that need no CSRF model attribute.

**Syntax note:** use `exchange.getAttributes().put(...)` to set the attribute; `CsrfToken` has no `getAttributes()` method. With older blog posts or tutorials, double-check variable names and Spring Security versions.

### 13.2. Forms Must Submit the Right Hidden Field Name and Value

Example **rendered** HTML (never hard-code `MASKED_TOKEN_FROM_SERVER` in production):

```html
<form method="post" action="/orders">
  <input type="hidden"
         name="_csrf"
         value="MASKED_TOKEN_FROM_SERVER"/>
  <button type="submit">Create Order</button>
</form>
```

With Thymeleaf and an exposed `_csrf` model attribute, templates can write:

```html
<form th:action="@{/orders}" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}" />
  <button type="submit">Create Order</button>
</form>
```

`${_csrf...}` is a **Thymeleaf** expression inside an HTML template, not a Java string. Thymeleaf WebFlux integration can inject hidden tokens automatically; avoid duplicating hidden inputs when both framework and template render one.

### 13.3. Testing Real HTML Alongside JSON Bootstrap Tests

```text
GET /orders/new
  -> view subscribes to Mono<CsrfToken>
  -> renders <input name="_csrf" value="...">
  -> WebSession repository saves expected token
  -> Set-Cookie: SESSION=S1

POST /orders
  -> Cookie: SESSION=S1
  -> body: _csrf=<token-from-rendered-form>
  -> CSRF passes -> authorization -> handler
```

To verify Thymeleaf inserts the CSRF field, test the **actual rendered HTML** with an HTML parser or browser E2E. The earlier JSON `GET /csrf` fixture verifies publisher/token round-trips, not Thymeleaf integration.

### 13.4. Never Call `block()` in `@ModelAttribute`

```java
// WRONG in Reactive request processing:
@ModelAttribute("_csrf")
public CsrfToken blocking(ServerWebExchange exchange) {
    Mono<CsrfToken> source =
        exchange.getAttribute(CsrfToken.class.getName());
    return source.block();
}
```

Blocking on the WebFlux event loop can deadlock or throw errors; return `Mono<CsrfToken>` or compose it so the framework subscribes.

## 14. Contrasting WebSession Repository and Cookie Repository for SPAs

If an Angular-style frontend must read an `XSRF-TOKEN` cookie and send `X-XSRF-TOKEN`, you can configure:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()
));
```

This **replaces** the fixture's `WebSession` repository—never register both arbitrarily on the same chain. `withHttpOnlyFalse()` makes sense only when JavaScript must read the **CSRF cookie**; never turn off `HttpOnly` on the authentication session cookie.

### 14.1. Raw Cookies Are Not Always Compatible with the XOR Handler

In WebFlux Security 6/7, the default `XorServerCsrfTokenRequestAttributeHandler` can expect a **masked token** in headers or forms, whereas the cookie repository writes the **raw expected token** into `XSRF-TOKEN`:

```text
CookieServerCsrfTokenRepository -> XSRF-TOKEN=R (raw)
    |
    +-- SPA JS reads cookie -> header X-XSRF-TOKEN=R
    |                        -> default XOR handler may return 403
    |
    +-- GET /csrf -> exposed masked token M
         header X-XSRF-TOKEN=M + cookie XSRF-TOKEN=R
         -> handler decodes M into R -> passes
```

A passing `mutateWith(csrf())` mock test does not prove an SPA sends the right format. Test real cookies, headers, and your chosen request handler. If a raw-header SPA flow is required, build a compatible handler and **review BREACH implications** rather than disabling CSRF.

### 14.2. Cookie Repositories Do Not Inherently Bind Tokens to `WebSession`

`CookieServerCsrfTokenRepository` normally reads the expected token from the client's cookie. Do not apply the `WebSession` repository's "T1/S1 must differ from T1/S2" rule and conclude the cookie repository is broken. If your threat model requires cryptographically session-bound tokens, build a custom signed/session-bound scheme.

### 14.3. CORS, Cookie Scope, and Security Headers Are Separate Layers

When SPA and API sit on different origins, OPTIONS preflight requests usually carry no session cookies. The default CSRF matcher does not require tokens on OPTIONS, yet CORS must still handle `Origin`, methods, and headers before authentication.

Verify exact allowed origins, CSRF headers in `Access-Control-Allow-Headers`, cookie `Secure`/`SameSite`/`Domain`/`Path`, and ensure CDNs never cache `GET /csrf`. With an SPA at `https://app.example.com` and an API at `https://api.example.com`, SPA JavaScript cannot read the API's host-only cookies via `document.cookie`, even when CORS lets JS read HTTP responses. Consider JSON `GET /csrf` with a CORS allowlist or a same-origin BFF.

`Content-Security-Policy` on frontend HTML, HSTS on HTTPS hostnames, and the HTTP firewall must be tested **separately**; a CSRF token round-trip does not prove those layers work.

## 15. Authentication and Logout: Sessions and Tokens Change Independently

### 15.1. `mockUser()` Does Not Perform Real Login

`mockUser("alice")` injects a principal into the mock exchange. It does not submit username/password through a real authentication flow, persist `SecurityContext` into `WebSession`, or run login-success/logout strategies. Thus, passing `mockUser()` + `csrf()` tests never proves post-authentication token/session lifecycles.

### 15.2. Login/Logout Flows Require Real HTTP Round-Trips

```text
GET /csrf -> S0, M0

POST /login:
  cookie S0 + username/password + _csrf=M0
  -> auth success may rotate session ID, clear token, write SecurityContext

GET /csrf after login:
  use latest session cookie, fetch valid M1

POST /orders:
  authenticated session + M1 -> succeeds when authorized

POST /logout:
  session cookie + valid CSRF token
  -> logout handler invalidates/clears per config

POST /orders with old session/token:
  -> must not execute side effects
```

WebFlux requires CSRF by default on state-changing login/logout requests; `LogoutWebFilter` normally handles POST. Never switch login or logout to GET to avoid CSRF. The `HTTP Basic` fixture in Section 4 does not provide a `/login` form endpoint automatically.

### 15.3. Form Login Fixture **Replacing** HTTP Basic-Only

```java
@Bean
SecurityWebFilterChain formLogin(ServerHttpSecurity http) {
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

This **replaces** `TestSecurityConfig.web`—do not add two fallback chains lacking `@Order` and `securityMatcher`. To test login/logout lifecycles, submit real form credentials with a CSRF token, track cookies across each response, and assert protected GETs succeed after login and fail after logout.

### 15.4. Do Not Conflate Session Fixation with CSRF Token Rotation

Session ID rotation and CSRF token clearing do not necessarily happen simultaneously or in a fixed sequence across all versions and configs. Explicitly test your chosen policy: old sessions must not stay authenticated, new sessions must carry proper authority, and old tokens must behave according to your CSRF repository/strategy.

## 16. Multiple Security Chains and Paths After Proxy Rewrites

Applications often pair a Bearer-only API chain with a browser fallback:

```java
@Bean
@Order(1)
SecurityWebFilterChain api(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        // Exempt CSRF ONLY when threat model proves Bearer-only:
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
            .pathMatchers("/csrf", "/public/**").permitAll()
            .anyExchange().authenticated())
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

These **two chains replace** the single-chain fixture above. Include `@Bean`/`@Order`, `ServerWebExchangeMatchers`, `SecurityWebFilterChain`, `ServerHttpSecurity`, `Customizer`, plus Resource Server dependencies and a real `ReactiveJwtDecoder`. Never load multiple unordered fallback chains in one test.

### 16.1. Testing Chains Alongside Repository and Token Scope

| Request | Chain | What to Verify |
| --- | --- | --- |
| GET `/csrf` | Browser | `Mono<CsrfToken>` exposed; `WebSession` saves token |
| POST `/orders` with cookie | Browser | Missing token gets 403; valid token/auth succeeds |
| GET `/api/orders` Bearer | API | Missing JWT gets 401; wrong scope gets 403 if scope rule declared |
| POST `/api/orders` | API | Authentication and CSRF match threat model |
| GET `/unknown` | Browser fallback | Never slips past all Security chains |

Never fetch a token from the browser chain and use it to evaluate an API chain with a different repository or CSRF policy. When ingress rewrites `/gateway/**` to `/api/**`, verify security matchers against the canonical path Spring receives; a 403 from hitting the wrong chain is not automatically a session-token failure.

## 17. `@WebFluxTest` and `@SpringBootTest`: Which Test Context Includes `CsrfWebFilter`?

### 17.1. `@WebFluxTest` Is Only a Slice

In Spring Boot, `@WebFluxTest` focuses on web components; custom `SecurityWebFilterChain` beans and CSRF repositories/handlers **are not guaranteed to load**. Binding only a controller proves neither that Spring Security exposes tokens nor that `WebSession` starts. Import the required configurations and include negative POST tests.

**Spring Boot 3.5 package** example:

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

@WebFluxTest(SessionCsrfController.class)
@Import({TestSecurityConfig.class, SliceTestDependencies.class})
class SessionCsrfSliceTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void sessionBasedCsrfIsNotDisabledInSlice() {
        client.mutateWith(mockUser("alice"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

`SliceTestDependencies` is a **user-supplied test configuration** (not a built-in Spring class) providing `OrderCounter` and controller dependencies. For a standalone fixture without Boot, use `@SpringJUnitConfig` from Section 4.5 instead of the slice snippet.

Spring Boot 4 uses updated packages:

```java
// Boot 4.x:
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

Do not mix Boot 3.5 and Boot 4 imports in the same test class. Verify test starter and Security versions. If a slice omits a custom `ServerCsrfTokenRequestHandler`, JSON bootstrap tests may still pass with the default handler while the real frontend fails—supplement with full-context tests.

### 17.2. Full Context Can Still Be Mocked HTTP

```java
@SpringBootTest
class FullContextSessionCsrfTest {
    @Autowired ApplicationContext context;

    @Test
    void policyRejectsUnsafeRequestWithoutToken() {
        WebTestClient client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();

        client.mutateWith(mockUser("alice"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

`@SpringBootTest` with the default `webEnvironment` **does not open a TCP server**. `WebTestClient` binds to the application context over mock exchanges. It wires more real beans than a slice, yet still does not simulate browser cookie restrictions or TLS proxies.

### 17.3. Do Not Use a Client Filter to Simulate Server Security

`WebTestClient.configureClient().filter(ExchangeFilterFunction)` is a **client-side** filter (e.g., adding Basic auth headers or logging). It is not a server-side Spring Security `WebFilter` and will never place `Mono<CsrfToken>` onto server exchanges. To test server Security, bind the application context or real web server.

## 18. Live HTTP: Verifying Sessions and Tokens Over a Real Port

### 18.1. `RANDOM_PORT` Verifies Real Basic Authentication

For a Spring Boot WebFlux app/test profile with controllers, CSRF repository, and a test user store:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class LiveHttpCsrfLifecycleTest {

    @Autowired WebTestClient http;

    @Test
    void realSessionCookieAndCsrfHeaderAreRequired() {
        EntityExchangeResult<SessionCsrfController.CsrfEnvelope> bootstrap =
            http.get().uri("/csrf")
                .exchange()
                .expectStatus().isOk()
                .expectBody(SessionCsrfController.CsrfEnvelope.class)
                .returnResult();

        var csrf = bootstrap.getResponseBody();
        ResponseCookie cookie =
            bootstrap.getResponseCookies().getFirst("SESSION");
        assertNotNull(csrf);
        assertNotNull(cookie);

        // Real Basic auth; valid session and token.
        http.post().uri("/orders")
            .headers(h -> h.setBasicAuth(
                "alice", "testing-only"))
            .cookie("SESSION", cookie.getValue())
            .header(csrf.headerName(), csrf.token())
            .exchange()
            .expectStatus().isOk();

        // Same Basic/session, missing actual token -> 403.
        http.post().uri("/orders")
            .headers(h -> h.setBasicAuth(
                "alice", "testing-only"))
            .cookie("SESSION", cookie.getValue())
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

The `@AutoConfigureWebTestClient` import above is for **Boot 3.5**; Boot 4 uses `org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient`. The password is a test-only fixture credential; never use it in production. If your application does not use HTTP Basic, send real credentials/tokens for your actual authentication mechanism.

### 18.2. Why `csrf()` and `mockUser()` Do Not Work That Way Over TCP

In a mock context:

```text
client.mutateWith(mockUser(...)).mutateWith(csrf())
  -> mock ServerWebExchange + Security test context/configurer
  -> no Basic password or real signed token needed
```

In a real HTTP server:

```text
WebTestClient.bindToServer or @SpringBootTest(RANDOM_PORT)
  -> HTTP request travels over TCP
  -> server runs real authentication provider/decoder
  -> CsrfWebFilter loads expected token from real WebSession
  -> client must send real cookie + header/form token
```

`@WithMockUser` on the test thread also does not transmit principals across the network to the server. `SecurityMockServerConfigurers.csrf()` requires a mock `WebHttpHandlerBuilder` and cannot replace HTTP token round-trips on live clients.

### 18.3. When Using `bindToServer()`

```java
WebTestClient live = WebTestClient
    .bindToServer()
    .baseUrl("http://localhost:8080")
    .build();

live.get().uri("/public/ping")
    .exchange()
    .expectStatus().isOk();
```

Only use port 8080 when a standalone server is listening there. With `RANDOM_PORT`, prefer the Boot auto-configured `WebTestClient` rather than hard-coding ports. Basic/cookie tests like Section 18.1 still require real HTTP requests.

### 18.4. HTTPS Staging Remains Essential

`RANDOM_PORT` tests the real parser, server, auth, and CSRF, yet usually **bypasses**:

- TLS termination and trusted `Forwarded`/`X-Forwarded-Proto` headers.
- Gateway CORS policies and duplicate headers.
- CDNs caching `GET /csrf` or HTML containing hidden CSRF fields.
- Browser-enforced `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` cookie flags.
- Redis/Spring Session stores across multiple replicas.
- Frontend HTML HSTS/CSP when owned separately from the JSON API.
- URL path normalization, HTTP firewall, and reverse proxy prefix rewrites.

Therefore, a smoke test suite via **public staging HTTPS** and a real browser engine is mandatory whenever changing token or session designs.

## 19. Multi-Replica Session Store Deployments

### 19.1. What Happens When Requests Switch Pods

`WebSessionServerCsrfTokenRepository` stores the expected token in `WebSession`. If pods A and B use independent in-memory session stores:

```text
GET /csrf on pod A:
  WebSession S1 on A holds raw token R1
  Browser receives cookie SESSION=S1 and exposed token M1

POST /orders lands on pod B:
  B does not have S1 in its local store
  -> B cannot load expected R1
  -> POST with M1 fails with 403
```

Solutions include **Redis-backed Spring Session** or carefully designed sticky sessions, though sticky sessions alone do not handle failover or rolling deploys. Staging tests should deliberately route GET and POST to different replicas.

### 19.2. Serializer and SecurityContext Notes

During rolling upgrades between Spring Boot or Security versions, verify serialization compatibility of **all `WebSession` attributes and `SecurityContext`**, not only expected CSRF tokens. If a session store fails to deserialize an attribute, failures can manifest as 401, 403, a fresh empty session, or HTTP 500 depending on the failure path.

Never put real session IDs or tokens into metrics or logs; use non-sensitive correlation IDs and separate counters such as `"session-load-failed"`, `"csrf-rejected"`, and `"auth-failed"`.

### 19.3. A Cookie Repository Does Not Solve Every Session Issue

`CookieServerCsrfTokenRepository` lets the expected token travel in a client cookie, yet if the app still uses **session authentication**, `SecurityContext` and logout state still require a consistent session store. Never switch the CSRF repository to cookies just to hide a broken shared session store without reviewing the entire authentication architecture.

## 20. Diagnosing `Mono<CsrfToken>` and `WebSession` Lifecycle Failures

### Issue A — `GET /csrf` Reports "CsrfWebFilter did not expose token"

**Common causes:** `SecurityWebFilterChain` was not loaded in the test, the request bypassed the CSRF-enabled chain, the chain called `csrf.disable()`, or the test used `bindToController` instead of `bindToApplicationContext`.

**Fix:** Verify the `SecurityWebFilterChain` and `WebFilterChainProxy` beans, check `securityMatcher` URLs, `@Import` the config in the test context, and apply `springSecurity()` on the client. Never return a hard-coded token to mask a missing filter.

### Issue B — `GET /csrf` Has `Mono<CsrfToken>` Yet Emits No Cookie

**Likely causes:** The controller obtained the `Mono` reference and returned a different publisher without subscribing; `WebSession` never started; the repository was switched to cookies or a custom handler; the cookie name is not `SESSION`; or a proxy stripped `Set-Cookie`.

**Fix:** Return `csrfMono.map(...)` in the response so the HTTP pipeline subscribes; check repository and session manager configs. Never call `csrfMono.subscribe()` manually as an out-of-band side effect.

### Issue C — `exchange.getSession()` Returns an Object Yet Response Lacks `SESSION`

**Explanation:** `getSession()` does not start a `WebSession` automatically. A session starts only when an attribute is added or `start()` is invoked and persisted in time. Test `/test/session/start` to observe the difference.

### Issue D — `@ControllerAdvice` Returns `Mono<CsrfToken>` Yet Form Lacks Hidden CSRF Field

**Check:** Does the view/template actually resolve and subscribe to the model attribute? Is `CsrfRequestDataValueProcessor` integrated with your Thymeleaf/WebFlux renderer? Is `_csrf` exposed under the expected name?

**Fix:** Test rendered HTML directly rather than just HTTP 200; call `exchange.getAttributes().put("_csrf", token)` when the publisher is consumed and ensure templates use `_csrf.parameterName` and `_csrf.token`.

### Issue E — Two Consecutive GETs Return Different Token Strings; Looks Like Rotation

**Explanation:** `XorServerCsrfTokenRequestAttributeHandler` in 6.x/7.x produces a newly randomized masked value each time it exposes the raw expected token. Test **sending both M1 and M2 in same-session POSTs** or unit-test the repository for the raw token. Never assert equality on masked strings.

### Issue F — POST Using the Token from GET Still Gets 403

**Check in order:** Was the `SESSION` cookie from GET sent back? Are header/parameter names exact? Does the CSRF handler expect raw or masked? Did POST hit the right chain? Does the user have sufficient authority? Did CORS or a proxy drop the cookie or header?

**Fix:** Hold principal, method, and URL constant, then compare missing, invalid, and valid tokens. Always submit the server-returned token for the **same session** without fabricating tokens.

### Issue G — POST Without a Cookie Yet With a Token Still Returns 200

**Warning:** Under the default `WebSession` repository, a token from S1 must never succeed when the client omits S1. Check whether `csrf()` was attached to a shared mock client, whether CSRF is disabled, whether `CookieServerCsrfTokenRepository` is actually active instead of `WebSession`, or whether hidden default cookies exist.

### Issue H — POST From Another Session Succeeds

If using the `WebSession` repo, first confirm S1 and S2 **truly have distinct IDs** and no cookie jar is sharing state. If using the cookie repo, do not mistakenly attribute server-side session binding semantics to it. If your app requires signed/session-bound tokens, build a custom repository.

### Issue I — Invalidation Test Returns 401 or Redirect Instead of 403

When a post-logout request has no authentication, the authentication entry point may return 401 or a redirect. In mock CSRF-isolation tests, keep `mockUser()` to hold the principal constant and isolate CSRF; in live logout tests, assert **the request is rejected** per policy rather than insisting on 403.

### Issue J — POST Session Invalidation Endpoint Fails to Run

`POST /test/session/invalidate` is also an unsafe method requiring a **valid actual CSRF token** as well as an authenticated user. Without a valid token, it is rejected before the controller calls `WebSession.invalidate()`. Send the matching cookie/token, assert success, and then replay the old token.

### Issue K — Session ID Changes, Expected Token Does Not

`WebSession.changeSessionId()` rotates the ID while preserving state; its contract does not clear the raw `CsrfToken`. If your app needs tokens cleared on authentication success, configure the CSRF/authentication strategy rather than equating ID rotation with token rotation.

### Issue L — Old Token Still Accepted After Timeout

Verify the session **truly** expired. Polling or keepalives may refresh `lastAccessTime`; store timeout config may differ from app config; sticky sessions or session clusters may have different TTLs. Inspect expired-session test setup and session state rather than relying on a short `Thread.sleep`.

### Issue M — `csrf()` Helper Passes While Real Token Flows Fail

`SecurityMockServerConfigurers.csrf()` is a mock test mutator for valid CSRF conditions—it never replaces GET token bootstrapping or `WebSession` cookies. Keep the helper for testing downstream business logic, while adding negative tests and real cookie/header round-trips.

### Issue N — Live HTTP Tests Reject `mockUser()` or `csrf()`

`mockUser()` is a mock exchange mutator that cannot transmit credentials over TCP; `csrf()` requires a mock handler builder. With `RANDOM_PORT` or `bindToServer`, use real HTTP authentication (Basic/Bearer/form) and bootstrap tokens via GET before sending cookies/headers like a browser.

### Issue O — SPA Reads Raw Cookie Yet Default XOR Handler Rejects It

`CookieServerCsrfTokenRepository` sets a raw token in `XSRF-TOKEN`, whereas the default XOR handler expects a masked actual token. Build a request handler supporting raw headers for your Spring Security WebFlux version or use `GET /csrf` exposed masked tokens. Never disable BREACH masking just because a new frontend hits 403.

### Issue P — CORS OPTIONS Returns 401/403

OPTIONS preflights typically omit cookies; the default CSRF matcher exempts OPTIONS. Check your **Reactive** `CorsConfigurationSource`, allowed origins/methods/headers, and chain matchers. `permitAll()` on OPTIONS does not generate `Access-Control-Allow-*` headers; `csrf()` does not fix CORS either.

### Issue Q — HSTS/CSP Not Visible in Mock HTTP

HSTS depends on HTTPS and trusted forwarding, while CSP must be explicitly configured and placed on the **HTML document** protecting the frontend. A CSRF session test checks neither; add staging HTTPS/browser E2E and response-owner checks.

### Issue R — Unusual GET URL Returns 400, Looking Like Token Rejection

`StrictServerWebExchangeFirewall` (Security 6.4+) or a proxy/parser may reject semicolons, encoded slashes, or unusual methods before `CsrfWebFilter`. Use canonical URLs for CSRF tests and isolate firewall tests.

### Issue S — Random 403s After Rolling Deployment

GET may hit pod A and POST may hit pod B without a shared session store. Check Spring Session/Redis, serialization, session affinity, rolling version compatibility, proxy cookie scope, and token handlers. Retrying POSTs blindly risks duplicate side effects; fix the shared session store instead of disabling CSRF.

### Issue T — Parallel Tests Leak Counters or Session Cookies

A shared `ApplicationContext` shares `OrderCounter`; `@BeforeEach` resets it, yet parallel tests race. Isolate fixtures/test instances or run this suite sequentially—never use static mutable counters or share session cookies across independent tests.

## 21. Regression Matrix for Session Lifecycle and CSRF Tokens

| ID | Scenario | Cookie / Session | Token | Fixture Expectation |
| --- | --- | --- | --- | --- |
| M01 | GET `/public/ping` | None | Unused | 200; no session needed just for CSRF |
| M02 | GET `/public/unused-token` | None | Reference only, unsubscribed | 200; no `Set-Cookie` required by CSRF |
| M03 | GET `/csrf` | None | `Mono` consumed | 200, token envelope + `SESSION` |
| M04 | GET `/test/session/start` | Mock user | Not consumed | 200, session started |
| M05 | POST `/orders`, authenticated user | S1 | Missing token | 403; counter 0 |
| M06 | POST `/orders`, authenticated user | S1 | Wrong token | 403; counter 0 |
| M07 | POST `/orders`, authenticated user | S1 | Token M1 from S1 | 200; counter 1 |
| M08 | POST `/orders`, mock user | S1 omitted | M1 from S1 | 403 |
| M09 | POST `/orders` | S2 | M1 from S1 | 403 |
| M10 | POST `/orders` | S2 | M2 from S2 | 200 |
| M11 | Form POST `/orders` | S1 | Valid `_csrf` parameter | 200 |
| M12 | Form POST `/orders` | S1 | Wrong parameter | 403 |
| M13 | POST `/test/session/invalidate` | S1 | Valid M1 | Invalidation succeeds |
| M14 | POST `/orders` after invalidation | Old S1 | Old M1 | Rejected |
| M15 | GET `/csrf` after invalidation | New session | Fresh token bootstrapped | 200, new session/token valid |
| M16 | `WebSession.changeSessionId()` | Mock session | Does not force CSRF rotation | ID changes, attributes kept |
| M17 | `WebSession.setMaxIdleTime` | Mock session | N/A | Configured duration stored |
| M18 | After real idle timeout | Old session cookie | Old token | Rejected |
| M19 | After real login | Latest session cookie | Fresh valid token | Authenticated + CSRF passes |
| M20 | After real logout | Old cookie | Old token | Rejected |
| M21 | Bearer-only API GET without token | No session | Unrelated to CSRF | 401 |
| M22 | OPTIONS preflight allowlisted origin | No cookie | No CSRF required | Valid CORS headers |
| M23 | Cookie repo SPA raw header | XSRF cookie | Raw header | Outcome per custom handler |
| M24 | Public HTTPS HTML | Valid cookie flags | Form/meta token | Separate CSP/HSTS & browser checks |
| M25 | GET on pod A, POST on pod B | Shared S1 | M1 | Passes with consistent session store |

### 21.1. Confidence Levels of Each Test Tier

| Test Tier | What It Proves | What It Does Not Prove Alone |
| --- | --- | --- |
| `MockWebSession` unit test | Session started/attributes/ID/invalidate APIs | HTTP cookies or CSRF filter |
| `ServerCsrfTokenRepository` unit test | Raw token generate/save/load/delete | XOR request handler or session cookies |
| Mock `WebTestClient` `csrf()` | Handlers/authz once CSRF condition is mocked valid | Real tokens or session persistence |
| Mock `WebTestClient` GET/POST | `Mono<CsrfToken>` subscription, session cookie, actual token validation | HTTP parsers, TLS, or browser cookie rules |
| `RANDOM_PORT` | Real server, auth credentials, cookies, CSRF filter | CDN, gateway, or browser `SameSite` |
| Browser E2E HTTPS staging | Full cookie/CORS/CSP/HSTS/client flow | Environments/replicas outside staging |

### 21.2. Release Gate Criteria

Any browser POST carrying a session cookie that **omits or mismatches a CSRF token** yet still creates an order is a security regression that must block release. A token from session S1 accepted on session S2 **with the `WebSession` repository** also demands investigation; first verify tests did not apply `csrf()` bypasses and that sessions are genuinely distinct.

## 22. Practice Exercises

### Exercise 1 — Proving `Mono<CsrfToken>` Is Subscribed

Using the Section 4 fixture, write three GET tests: `/public/ping`, `/public/unused-token`, and `/csrf`. Compare the presence of session cookies. Explain why merely fetching `exchange.getAttribute(CsrfToken.class.getName())` does not mean the repository generated a token.

### Exercise 2 — Saving and Loading Tokens in the Right `WebSession`

Call `GET /csrf` to obtain S1/M1, then POST `/orders` with `Cookie: SESSION=S1` and `X-CSRF-TOKEN=M1`. Write same-session negative tests with a missing header and an invalid header. Use `OrderCounter` to prove rejected requests run no business logic.

### Exercise 3 — Changing Sessions Invalidates the Old Token

Bootstrap S1/M1 and S2/M2 independently. Test POST S2/M1 (must be rejected) and S2/M2 (must proceed). Explain why you **must not send S1's cookie** during the S2 bootstrap request if testing two separate sessions.

### Exercise 4 — Testing Explicit Session Start

Create a test-only route calling `exchange.getSession().doOnNext(WebSession::start)` and another route calling only `exchange.getSession()`. Compare response cookies when no other component creates sessions. Why does instantiating a `WebSession` not guarantee persistence?

### Exercise 5 — Testing Session Invalidation

From S1/M1, call `POST /test/session/invalidate` with the valid cookie and token. Then send POST `/orders` with the old S1/M1, asserting no order is created. Bootstrap a fresh session and confirm the new token works. Contrast "session invalidated" with "session expired after idle timeout."

### Exercise 6 — `changeSessionId()` vs CSRF Rotation

In a `MockWebSession` unit test, add an attribute, call `changeSessionId()`, and assert the ID changed while the attribute remained. Explain why this test **cannot assert** that CSRF tokens automatically rotate on authentication success. Design an additional real-auth test if session fixation defense is required.

### Exercise 7 — Controlled Session Timeout

Configure a test-friendly session store/time source. Create S1/M1, confirm POST works, let the session truly expire per TTL, and retry POST S1/M1. Ensure no frontend polling or keepalive resets the idle timer. Avoid long `Thread.sleep` calls in unit tests.

### Exercise 8 — Thymeleaf Hidden Input

Add a `GET /orders/new` form page using Thymeleaf WebFlux. Expose the token via `@ControllerAdvice` or built-in integration, verifying the HTML includes `_csrf` and emits a session cookie. Submit the form with valid and invalid `_csrf` fields under S1 and compare results. Why is a passing JSON `GET /csrf` test **insufficient** to prove Thymeleaf renders the field?

### Exercise 9 — Cookie Repository and the XOR Handler

Replace the `WebSession` repository with `CookieServerCsrfTokenRepository.withHttpOnlyFalse()`. Compare the raw `XSRF-TOKEN` cookie against the token exposed by `GET /csrf`. Test a raw-header POST against the default handler vs a custom raw-compatible handler. Evaluate BREACH and token-binding trade-offs; do not assume a cookie repo binds to `WebSession`.

### Exercise 10 — CORS and Cross-Origin SPAs

Frontend `https://app.example.com` calls API `https://api.example.com`. Write OPTIONS preflight tests for valid and invalid origins without adding `csrf()` to OPTIONS. Check whether SPA JS can read the API's host-only cookie via `document.cookie`, and design an appropriate JSON token bootstrap or same-origin BFF.

### Exercise 11 — Real HTTP Basic on a Random Port

With `@SpringBootTest(RANDOM_PORT)` and a test-only user store, call `GET /csrf` over the network, preserve the session cookie, and POST `/orders` using real Basic credentials and the actual header token. Test missing cookies, wrong tokens, and wrong passwords to distinguish 401 vs 403. Never use `mockUser()` or `csrf()` to substitute for HTTP credentials or tokens.

### Exercise 12 — Multi-Node Session Store

Run two replicas sharing a Redis/Spring Session test setup. Fetch a token from pod A, POST to pod B and vice versa, then test invalidation/logout and a rolling deploy. Track session load errors, authentication failures, and CSRF rejections in separate metrics without ever logging session IDs or CSRF tokens.

### Exercise 13 — Debugging 403 After Proxy Rewrites

Ingress rewrites `/portal/api/orders` to `/orders`. Design tests checking canonical URLs in Spring Security matchers, session cookie `Path`, CORS origins, and CSRF headers after rewrite. Explain how a 403 can stem from selecting the wrong security chain rather than a lost token.

## 23. Pre-Release Review Checklist for CSRF Session Flows

- [ ] Confirmed the app is **Reactive WebFlux**, using `ServerHttpSecurity` and `SecurityWebFilterChain` rather than Servlet `HttpSecurity`.
- [ ] `spring-security-test`, Spring Framework, and Boot artifacts belong to compatible versions.
- [ ] `WebTestClient.bindToApplicationContext(context).apply(springSecurity())` is configured properly in mock tests.
- [ ] Test contexts load the configured `CsrfWebFilter`, `WebSessionServerCsrfTokenRepository`, and request handler.
- [ ] `Mono<CsrfToken>` is retrieved via `exchange.getAttribute(CsrfToken.class.getName())` from the Reactive package.
- [ ] Endpoints/views genuinely **consume the publisher** rather than grabbing a `Mono` reference and returning something else.
- [ ] Neither `block()` nor manual `subscribe()` is called on the WebFlux event loop to force token creation.
- [ ] `GET /csrf` sets `Cache-Control: no-store` and never writes tokens to logs, query strings, or analytics.
- [ ] Tests verify that GETs not consuming the `Mono` do not start sessions **solely due to CSRF** in an isolated fixture.
- [ ] Bootstrap GET tests verify token issuance and the matching `SESSION` cookie per session manager/cookie name.
- [ ] `POST /orders` **without** a token is tested to return 403 with zero side effects.
- [ ] POST with matching session and valid token succeeds; every negative test has a positive control.
- [ ] Cross-session tests confirm S1's token is rejected on S2 when using the **`WebSession` repository**.
- [ ] Actual-token tests **never** call `mutateWith(csrf())` so the validation path is not bypassed.
- [ ] Masked token strings across two GETs are never asserted equal when XOR/BREACH masking is active.
- [ ] Unit tests cover raw `generateToken`/`saveToken`/`loadToken` and `saveToken(null)` where needed.
- [ ] `WebSession.start()` is distinguished from `getSession()`, store save timing, and cookie emission.
- [ ] `WebSession.changeSessionId()` / session fixation is tested per threat model without conflating it with token rotation.
- [ ] `WebSession.invalidate()` and old-token replay rejection are tested, and no test-only invalidation route ships to production.
- [ ] Session timeout tests verify **real TTL expiry**, not just omitted cookies or arbitrary sleeps.
- [ ] Real login/logout flows are tested with actual authentication and a cookie jar rather than inferred from `mockUser()`.
- [ ] SPAs handle expired-session errors cleanly without infinitely retrying side-effecting POSTs.
- [ ] Authentication cookies enforce `HttpOnly`/`Secure`/`SameSite`/`Path`/`Domain` per the public HTTPS origin.
- [ ] If using a cookie CSRF repository, raw-vs-XOR handlers are tested and BREACH/cookie-injection risks reviewed.
- [ ] CORS OPTIONS preflight is tested separately, never bypassed with `csrf()`, and never grants credentialed CORS to untrusted origins.
- [ ] Frontend HTML CSP, HTTPS HSTS, HTTP firewall, and session cookies have dedicated regression tests.
- [ ] Multi-chain setups (Bearer-only API + browser session) define explicit matchers and a fallback chain.
- [ ] `@WebFluxTest` slices import custom Security configs; `@SpringBootTest` full contexts verify runtime wiring.
- [ ] Live HTTP tests send real Basic/Bearer/form credentials and actual CSRF cookies/headers rather than mock mutators over TCP.
- [ ] Multi-pod session stores and serialization compatibility are verified across rolling deployments.
- [ ] Metrics and logs are sanitized: never print session IDs, CSRF tokens, JWTs, passwords, or raw cookies.

## 24. Official Documentation References

1. [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html) — `CsrfWebFilter`, `Mono<CsrfToken>` exchange attribute, request handlers, BREACH, `WebSession` repository, forms, and session timeout.
2. [Spring Security 7.0 — Reactive CSRF (pinned)](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/csrf.html) — concrete `@ControllerAdvice`/`@ModelAttribute`, session timeout, and logout examples.
3. [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html) — CSRF synchronizer token filter, `CsrfToken.class.getName()` attribute, and subscription/save behavior.
4. [Spring Security API — ServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html) — `generateToken`, `saveToken`, `loadToken`, and deletion semantics.
5. [Spring Security API — WebSessionServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html) — `WebSession` attribute storage and header/parameter/session customization.
6. [Spring Security API — ServerCsrfTokenRequestHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html) — exposing tokens and resolving actual tokens.
7. [Spring Security API — XorServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html) — BREACH masking since 6.x.
8. [Spring Security API — CookieServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html) — `XSRF-TOKEN` cookie and `X-XSRF-TOKEN` header.
9. [Spring Framework API — WebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html) — `start`, `getAttributes`, `changeSessionId`, `invalidate`, `save`, `isExpired`, and idle timeout.
10. [Spring Framework API — MockWebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/server/MockWebSession.html) — unit testing `WebSession` lifecycles.
11. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — mock application context/client vs live HTTP.
12. [Spring Security — Reactive Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html) and [WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `csrf()` test mutator and `apply(springSecurity())`.
13. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `SecurityWebFilterChain`/`ServerHttpSecurity` and multi-chain matchers.
14. [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html), [Reactive Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html), and [Reactive Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — HTTP defense layers distinct from CSRF.
15. [Spring Session — Common Configurations](https://docs.spring.io/spring-session/reference/configuration/common.html) — WebFlux session ID resolver/cookie customization.
16. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`/`@SpringBootTest`/`RANDOM_PORT` and version-specific test setup.
17. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site-Request-Forgery_Prevention_Cheat_Sheet.html) — synchronizer tokens, session/cookie properties, signed double-submit, and defense in depth.

**Self-assessment questions:** Why does `CsrfWebFilter` expose `Mono<CsrfToken>` rather than an already-materialized token? What happens if a controller reads the `Mono` and ignores it? Does `exchange.getSession()` guarantee a `SESSION` cookie is sent? When does a `WebSession` start and persist attributes? How do you verify the same token succeeds with session S1 yet fails with S2? Why does `changeSessionId()` not prove the CSRF token rotated? Is a post-logout POST with an old token returning 401 instead of 403 necessarily a bug? What do differing masked values across two GETs tell you about the raw expected token? If GET hits pod A and POST fails on pod B, which components do you inspect? And what checks beyond mock `WebTestClient` are needed to verify cookies, CORS, CSP/HSTS, and TLS/proxies?
