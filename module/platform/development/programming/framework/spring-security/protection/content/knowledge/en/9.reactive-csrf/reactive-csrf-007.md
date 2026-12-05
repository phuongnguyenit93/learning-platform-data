# Mono<CsrfToken> and When to Subscribe to Obtain the Token

> **Chapter:** Reactive CSRF  
> **Focus:** When `Mono<CsrfToken>` is actually **subscribed** in Spring Security WebFlux, why a GET might not generate a token yet, how to expose tokens to forms/SPAs, and how to verify laziness in a non-blocking pipeline.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection, configuring both Servlet and Reactive stacks, testing attack scenarios, and diagnosing security conflicts in deployment. This article focuses on a key trait of **Reactive CSRF**: `CsrfWebFilter` does not necessarily create or read a token immediately when a request arrives. The token is represented by **`Mono<CsrfToken>`**, and the work to fetch and save the token is triggered at **subscription time**.

## 1. Why Subscription Timing Matters for CSRF

When a browser is logged in via cookies/sessions, a malicious website can cause the browser to send requests to the application with authentication cookies attached. CSRF protection requires an additional **token explicitly sent by the client**, such as in a `_csrf` hidden field or an `X-CSRF-TOKEN` header. The server compares this token against the expected token before processing a state-changing request.

If every read-only `GET` had to immediately load/generate and save a token, the application could touch the session or emit cookies even when there is no form and no token is needed. WebFlux solves this by **publishing a publisher** and only requesting the value when actually needed:

- A **GET returning only public data** generally does not need a CSRF token to complete the request.
- A **GET rendering a form or returning a token for an SPA** must **consume** the publisher so the token can be sent to the browser.
- A **protected POST/PUT/PATCH/DELETE** must fetch the expected token and the client-submitted token for verification, so that work executes inside the filter pipeline.

The core distinction is between **having a `Mono` instance** and **subscribing to execute the `Mono`**. Having a `Mono<CsrfToken>` in `ServerWebExchange.getAttributes()` does not prove that a token has been generated, saved, or emitted as a cookie in the response.

## 2. Who Creates the Publisher, Who Subscribes, Who Saves the Token?

| Component | Role |
| --- | --- |
| `CsrfWebFilter` | Applies CSRF protection, prepares the token publisher, and coordinates the matcher, repository, and request handler. |
| `ServerCsrfTokenRepository` | Creates (`generateToken`), loads (`loadToken`), and saves/deletes (`saveToken`) the expected token. |
| `ServerCsrfTokenRequestHandler` | Exposes the token publisher on the exchange; resolves the actual token from request headers/forms. |
| `XorServerCsrfTokenRequestAttributeHandler` | Default handler since Spring Security 6, outputting an XOR-masked token representation to mitigate BREACH risk. |
| WebFlux controller/view | Consumes the publisher when putting the token into an HTML form, meta tag, or JSON response. |
| Reactor subscriber | Triggers the work described in the publisher; for HTTP, the framework typically performs the subscription. |

Spring Security exposes the publisher under the attribute key:

```java
CsrfToken.class.getName()
// "org.springframework.security.web.server.csrf.CsrfToken"
```

The value in `ServerWebExchange.getAttributes()` has type **`Mono<CsrfToken>`**. **It is not an already-resolved `CsrfToken`**, nor is it stored by default under the HTML form key `_csrf`.

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

Mono<CsrfToken> csrfPublisher =
    exchange.getAttribute(CsrfToken.class.getName());
```

This snippet is only valid inside a method with an `exchange` variable after the request has passed through the security chain's `CsrfWebFilter`. `csrfPublisher` can be `null` if the filter does not apply or the attribute has not been published; handle that case in real code.

**Regarding automatic saving:** The `CsrfWebFilter` Javadoc specifies that when a new token is created, it will be **automatically saved when the publisher is subscribed**. Therefore, when using the publisher exposed by the filter, a controller displaying the token does not need to manually call `repository.generateToken()` and `repository.saveToken()`. If you call those two repository methods yourself outside the filter pipeline, you must enforce saving before returning the token.

## 3. Subscription Timeline by HTTP Request Type

```mermaid
flowchart TD
    A["Request enters SecurityWebFilterChain"] --> B["CsrfWebFilter prepares Mono<CsrfToken>"]
    B --> C["RequestHandler.handle publishes publisher in exchange"]
    C --> D{"Does request require CSRF check?"}
    D -- "POST, PUT, PATCH, DELETE..." --> E["Filter subscribes to obtain expected token"]
    E --> F["Load / generate / save when needed"]
    F --> G["Resolve actual token from header/form"]
    G --> H{"Is token valid?"}
    H -- "Yes" --> I["Pass filter"]
    H -- "No" --> J["Reject, typically 403"]
    D -- "GET, HEAD, OPTIONS, TRACE" --> K["Forward to handler/controller"]
    K --> L{"Need to output token in response?"}
    L -- "Yes: form, meta, JSON, bootstrap" --> M["Controller/view consumes Mono"]
    M --> F
    L -- "No" --> N["No need to subscribe to CSRF Mono"]
```

**The default matcher** treats `GET`, `HEAD`, `OPTIONS`, and `TRACE` as methods that do not require a CSRF token check. That is only safe when they obey **non-mutating** semantics. Never implement `GET /delete?id=42` to delete records and expect the CSRF filter to block it.

| Scenario | Who Needs the Token? | Expected Subscription |
| --- | --- | --- |
| `GET /health` returning status | Nobody | No need to subscribe to the CSRF publisher just because a request arrived. |
| `GET /profile/edit` rendering a POST HTML form | View/controller | Must consume the token before the HTML response is produced. |
| `GET /csrf` returning JSON token | Controller | The publisher returned from the controller is subscribed by WebFlux. |
| `GET /csrf/bootstrap` only initializing token cookie | Controller | Can use `tokenMono.then()` to subscribe while discarding the value. |
| `POST /profile` missing token | `CsrfWebFilter` | Filter loads expected token and rejects request without a valid actual token. |
| `POST /profile` with valid token | `CsrfWebFilter` | Filter verifies token, then allows request to reach business handler. |

The fact that a request **does not require CSRF verification** does not mean it never creates a session: other features such as login, flash attributes, or business logic may use `WebSession` independently.

### "Cold" Publishers and Asynchronous Results

A Reactor `Mono` usually represents **lazy/cold** work: creating the publisher does not execute it yet. Depending on the publisher and operators, each subscription may re-trigger the work; `cache()` changes this by caching the first signal. Never assume token state simply because `map` or `doOnNext` was called.

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger executions = new AtomicInteger();
Mono<String> lazy = Mono.defer(() -> {
    executions.incrementAndGet();
    return Mono.just("token-demo");
});

// Here executions.get() is still 0.
Mono<String> transformed = lazy.map(String::toUpperCase);
// Here executions.get() is still 0.

// Only when the framework or StepVerifier subscribes to transformed
// does the counter increment and the Mono emit "TOKEN-DEMO".
```

This snippet illustrates **Reactor semantics**, not how to generate real CSRF tokens yourself. Use the `Mono<CsrfToken>` publisher exposed by `CsrfWebFilter` in your application to stay consistent with the repository and request handler.

## 4. Operators to Use and Pitfalls to Avoid

| Code Style | Effect | Subscribes Immediately? |
| --- | --- | --- |
| `Mono<CsrfToken> mono = exchange.getAttribute(...)` | Obtains publisher reference | **No** |
| `mono.map(CsrfToken::getToken)` | Describes value transformation when publisher runs | **No** |
| `mono.doOnNext(token -> ...)` | Attaches callback when value is emitted | **No** |
| `mono.flatMap(token -> save(token).thenReturn(token))` | Chains async work to await | **No**, until the pipeline is subscribed |
| `return mono.map(token -> ResponseEntity.ok(...))` | Returns HTTP pipeline for WebFlux to subscribe | **Yes**, when framework writes response |
| `return mono.then()` in handler returning `Mono<Void>` | Subscribes and discards value, still awaits completion | **Yes**, when framework executes handler |
| `mono.subscribe()` inside controller | Manual subscription detached from response lifecycle | Yes, but **should not be used** |
| `mono.block()` on the event loop | Blocks thread waiting for result | Yes, but **violates non-blocking model** |

Common mistakes:

```java
// WRONG: publisher is not part of the response pipeline; nothing guarantees it runs.
Mono<CsrfToken> csrf = exchange.getAttribute(CsrfToken.class.getName());
csrf.map(CsrfToken::getToken);
return Mono.just("form");
```

And:

```java
// WRONG: calling subscribe() manually and returning response before save/processing finishes.
Mono<CsrfToken> csrf = exchange.getAttribute(CsrfToken.class.getName());
csrf.subscribe(token -> log.debug("Token issued")); // Also risks leaking tokens!
return Mono.just("form");
```

In the second example, **never log real tokens**. That is an anti-pattern shown for recognition, not an implementation pattern. Likewise, avoid `.block()` on Reactor Netty threads; blocking the event loop can cause starvation, timeouts, and non-blocking scheduler exceptions.

If composing a custom repository directly, the creation chain must preserve ordering:

```java
Mono<CsrfToken> createdAndSaved =
    repository.generateToken(exchange)
        .flatMap(token -> repository.saveToken(exchange, token)
            .thenReturn(token));
```

This applies **only when managing a repository manually**; with the `Mono<CsrfToken>` provided by `CsrfWebFilter`, the framework already handles generating and saving new tokens. `thenReturn(token)` emits the token **after** `saveToken` signals completion; if saving fails, the pipeline must emit an error instead of returning an unsaved token.

## 5. Configuring Spring Security WebFlux for Testing

`CsrfWebFilter` operates inside the `SecurityWebFilterChain` built from `ServerHttpSecurity`. Minimal example for an application using sessions/form login and a token endpoint:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf", "/csrf/bootstrap", "/login").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults()) // CSRF is already enabled by default.
            .build();
    }
}
```

In the default configuration, the repository is `WebSessionServerCsrfTokenRepository`, so the browser must preserve the session cookie between fetching the token and submitting POST. Spring Security 6+ defaults to `XorServerCsrfTokenRequestAttributeHandler` to emit masked tokens. Never replace the handler with a Servlet class; WebFlux uses classes in `org.springframework.security.web.server.csrf`.

## 6. Subscribing at the Right Time in a Token Endpoint

A common API for SPAs is `GET /csrf`, returning the header name and token. The following approach **returns the publisher prepared by the handler**, letting WebFlux control when subscription happens:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfTokenEndpoint {

    record TokenView(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<TokenView>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter has not published token on exchange"));
        }

        return tokenMono.map(csrf -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenView(
                csrf.getHeaderName(),
                csrf.getParameterName(),
                csrf.getToken())));
    }
}
```

**Why is this example correct?** The controller does not subscribe manually; instead, it **returns `Mono<ResponseEntity<TokenView>>`** to WebFlux. When preparing the response, the framework subscribes, `CsrfToken` is evaluated, and if it is a new token, `CsrfWebFilter` saves it via the repository. The HTTP response is built after the token has a value.

**Why read the exchange attribute instead of calling the repository directly?** Since Spring Security 6, the default request handler can emit a **masked token** against BREACH. The repository stores the **expected raw token**, so reading the raw token directly and sending it to the client may be incompatible with the XOR handler when the client submits it back.

Calling the API from same-origin JavaScript:

```javascript
const response = await fetch("/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!response.ok) throw new Error("Failed to fetch CSRF token");
const csrf = await response.json();

const update = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!update.ok) throw new Error("Request was rejected");
```

The client must send the relevant session cookie on both **GET and POST**. When using the cookie repository, the `XSRF-TOKEN` cookie must also accompany the POST; automatically sent cookies **do not automatically create the CSRF header**. Never store tokens in long-lived `localStorage` or log token values on the client.

## 7. GET Bootstrap: Needs Subscription Without Returning the Token in the Body

For frontends reading the CSRF token directly from a cookie, you sometimes only need to **trigger the publisher** so the repository issues the `XSRF-TOKEN` cookie, without sending the token in a JSON body. An illustrative endpoint:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfBootstrapEndpoint {

    @GetMapping("/csrf/bootstrap")
    Mono<Void> bootstrap(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "No CSRF publisher in request"));
        }

        // Consumes the Mono when WebFlux subscribes, discarding the CsrfToken value.
        return tokenMono.then();
    }
}
```

`then()` **does not skip the source publisher**: it subscribes, waits for the token to be processed, drops `onNext`, and emits only completion or error. With `CookieServerCsrfTokenRepository`, a new token can produce a `Set-Cookie` on the GET response. The browser sends that cookie back only on **the next request**. If the repository already loaded a valid token from the current request's cookie, no new token needs to be issued merely because bootstrap was called.

To let JavaScript **read** the `XSRF-TOKEN` cookie directly, you can use `CookieServerCsrfTokenRepository.withHttpOnlyFalse()`; you must align the request handler with the **raw token** read from the cookie. For example, `ServerCsrfTokenRequestAttributeHandler` accepts raw tokens, though it **disables XOR masking against BREACH**. Keeping XOR and fetching masked tokens from `GET /csrf` is often preferable if direct cookie reading is unnecessary.

**Do not mistakenly think `return Mono.empty()` is equivalent to `return tokenMono.then()`.** `Mono.empty()` merely creates an empty publisher and never subscribes to the CSRF source; if nothing else consumes the publisher, no new token or cookie may be issued.

### A Special Case: Response Already Committed

Cookies are emitted via HTTP response headers. If you manually subscribe to the token inside a callback **after the response has been committed**, the repository may no longer be able to add `Set-Cookie` for a new token, or you lose the ordering guarantee between token issuance and writing the response. Always compose the token into **the publisher returned from the controller** via `tokenMono.map(...)` or `tokenMono.then()` so token issuance participates in the response lifecycle.

## 8. HTML Pages and Token Rendering Time

In applications rendering HTML with Thymeleaf or another view engine, a `POST` form needs the token **when rendering the GET response**. If the view engine does not subscribe to `Mono<CsrfToken>` automatically, the controller can place the token into the model after the publisher emits a value:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ProfilePageController {

    @GetMapping("/profile/edit")
    Mono<String> edit(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());
        if (tokenMono == null) {
            return Mono.error(new IllegalStateException("Missing CSRF token publisher"));
        }

        return tokenMono.map(token -> {
            model.addAttribute("_csrf", token);
            return "profile-edit";
        });
    }
}
```

The `profile-edit.html` view can declare the hidden field directly:

```html
<form action="/profile" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}"/>
  <input type="text" name="displayName"/>
  <button type="submit">Save profile</button>
</form>
```

This is an HTML template; **never hardcode the token value**. When using `th:action` with Spring Security/Thymeleaf integration, the view engine can automatically add the hidden CSRF field via `CsrfRequestDataValueProcessor`; avoid rendering duplicate fields if auto-integration is active.

### Using `@ControllerAdvice` for Multiple Views

If multiple pages need tokens and the view engine does not consume the publisher itself, Spring Security documentation shows a `@ControllerAdvice` pattern with `@ModelAttribute`. The example below uses the `_csrf` key per `CsrfRequestDataValueProcessor.DEFAULT_CSRF_ATTR_NAME`:

```java
import org.springframework.security.web.reactive.result.view.CsrfRequestDataValueProcessor;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@ControllerAdvice
class CsrfViewAdvice {

    @ModelAttribute
    Mono<CsrfToken> csrfToken(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());
        if (tokenMono == null) {
            return Mono.empty();
        }
        return tokenMono.doOnNext(token ->
            exchange.getAttributes().put(
                CsrfRequestDataValueProcessor.DEFAULT_CSRF_ATTR_NAME,
                token));
    }
}
```

`doOnNext` only registers a **side effect when the token is emitted**; it does not subscribe by itself. `@ModelAttribute` returns `Mono<CsrfToken>` so the framework resolves it before rendering the view. While convenient, this can cause **many view requests** to eagerly request tokens, even views without forms. Scope the advice appropriately so you do not inadvertently increase session loads just to issue tokens.

## 9. Cookies, Sessions, XOR, and Cases Where the Token Looks "Changed"

| Token Source | On Subscription During Token-Producing GET | What Must Be Preserved for POST |
| --- | --- | --- |
| `WebSessionServerCsrfTokenRepository` (default) | If absent, creates and saves token in `WebSession`. Saving an attribute may start the session. | Cookie identifying the **same WebSession**, plus actual token in header/form. |
| `CookieServerCsrfTokenRepository` | If request lacks a token cookie, may emit `Set-Cookie: XSRF-TOKEN=...`. | Browser sends token cookie back and client explicitly sends token in header/form. |
| `XorServerCsrfTokenRequestAttributeHandler` | The **exposed** token may contain fresh random masking on every fetch. | Send the **exact masked token** provided by the handler; handler decodes it when matching. |

A token displayed on two GET responses **can differ due to XOR masking**, even when the raw token in the repository has not changed. Do not compare two displayed token strings as a test for "was the session reset?". To find the root cause, trace session state and when the token is actually generated/saved at the repository layer, without logging raw tokens.

### Session Expiration or Login/Logout

After session expiration or token revocation, an SPA holding an old token from an earlier response may receive `403` on an unsafe request. It must fetch a new token via GET/view and synchronize cookies. Login and logout can change tokens/sessions; review post-auth client flows and do not cache old tokens indefinitely. Never auto-retry state-changing requests indefinitely.

### Multiple Subscriptions in the Same Request

A cold publisher can re-execute when subscribed multiple times. With XOR-masked tokens, two emissions may not produce identical displayed strings; with a repository saving tokens, you must also consider load/create/save ordering. Usually, **one framework-managed token emission flow** is enough. Never share a token publisher via a global cache across multiple sessions. If writing a custom pipeline that shares results across multiple subscribers **within the same request**, consider request-scoped `cache()` only after understanding replay, lifecycle, and invalidation implications.

## 10. Testing Laziness and HTTP Lifecycle

### 10.1. `StepVerifier` Demonstrating Subscription Without a Server

The following test confirms that declaring `Mono.defer` and applying operators does not run anything on its own; only subscribing via `StepVerifier` triggers the source:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MonoSubscriptionTest {

    @Test
    void workBeginsOnlyAfterSubscription() {
        AtomicInteger executions = new AtomicInteger();
        Mono<String> publisher = Mono.defer(() -> {
            executions.incrementAndGet();
            return Mono.just("csrf-demo");
        });

        Mono<String> mapped = publisher.map(String::toUpperCase);
        assertEquals(0, executions.get());

        StepVerifier.create(mapped)
            .expectNext("CSRF-DEMO")
            .verifyComplete();
        assertEquals(1, executions.get());

        StepVerifier.create(mapped)
            .expectNext("CSRF-DEMO")
            .verifyComplete();
        assertEquals(2, executions.get());
    }
}
```

This test proves Reactor principles, **not** that Spring Security creates tokens twice. In a real application, the publisher and token storage/caching behavior are governed by `CsrfWebFilter`, the handler, and the repository.

### 10.2. Testing the Filter with an Operation-Counting Repository

To verify that a GET without a consumer does not touch the repository, you can attach a counting mock repository to `CsrfWebFilter`. Example running independently of a session store:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRepository;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CsrfSubscriptionTest {
    static final class CountingRepository implements ServerCsrfTokenRepository {
        final AtomicInteger loads = new AtomicInteger();
        final AtomicInteger generates = new AtomicInteger();
        final AtomicInteger saves = new AtomicInteger();

        @Override
        public Mono<CsrfToken> generateToken(ServerWebExchange exchange) {
            return Mono.fromSupplier(() -> {
                generates.incrementAndGet();
                return new DefaultCsrfToken(
                    "X-CSRF-TOKEN", "_csrf", "demo-token");
            });
        }

        @Override
        public Mono<CsrfToken> loadToken(ServerWebExchange exchange) {
            return Mono.defer(() -> {
                loads.incrementAndGet();
                return Mono.empty();
            });
        }

        @Override
        public Mono<Void> saveToken(
                ServerWebExchange exchange, CsrfToken token) {
            return Mono.fromRunnable(saves::incrementAndGet).then();
        }
    }

    @Test
    void safeGetWithoutConsumerDoesNotLoadToken() {
        var repository = new CountingRepository();
        var filter = new CsrfWebFilter();
        filter.setCsrfTokenRepository(repository);
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public"));
        WebFilterChain chain = current -> Mono.empty();

        StepVerifier.create(filter.filter(exchange, chain))
            .verifyComplete();

        assertEquals(0, repository.loads.get());
        assertEquals(0, repository.generates.get());
        assertEquals(0, repository.saves.get());
    }

    @Test
    void safeGetWithConsumerLoadsAndSavesNewToken() {
        var repository = new CountingRepository();
        var filter = new CsrfWebFilter();
        filter.setCsrfTokenRepository(repository);
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/csrf"));

        WebFilterChain chain = current -> {
            Mono<CsrfToken> published =
                current.getAttribute(CsrfToken.class.getName());
            return published == null ? Mono.error(
                new IllegalStateException("Missing publisher")) : published.then();
        };

        StepVerifier.create(filter.filter(exchange, chain))
            .verifyComplete();

        assertEquals(1, repository.loads.get());
        assertEquals(1, repository.generates.get());
        assertEquals(1, repository.saves.get());
    }
}
```

The mock repository always returns `Mono.empty()` on load and does not persist real state; the purpose of the test is **to observe when the filter subscribes and invokes methods**, not to verify production CSRF. Integration tests must use a real repository to verify tokens persist across multiple requests.

### 10.3. Integration Testing at the `WebTestClient` Layer

With `spring-security-test`, a client bound to the application context with `.apply(springSecurity())` can verify:

```java
// Test bodies; require static imports mockUser() and csrf()
// from SecurityMockServerConfigurers, plus a POST /profile returning 2xx.
client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`csrf()` is a **testing** utility. It does not reproduce the entire browser lifecycle, so supplement it with a real HTTP flow: GET `/csrf` → save response cookies → POST with cookie and token header → retry after session timeout or logout. With the cookie repository, check `Set-Cookie` on GET and `Cookie` on POST, since the token cookie lives on **the previous request's response** and does not automatically appear in the current request.

### Recommended Scenario Matrix

| Step | Expectation |
| --- | --- |
| Public GET that does not read token | Does not have to generate a token merely because `CsrfWebFilter` is present; other filters may still use session. |
| GET `/csrf`, publisher consumed | Token appears in response, and repository can save a new expected token if none existed. |
| GET `/csrf/bootstrap`, `tokenMono.then()` | Token is triggered even though response body contains no token. |
| GET endpoint returns `Mono.empty()`, does not consume token | No guarantee a new token is created or saved. |
| POST without CSRF token | Typically `403` at the CSRF layer. |
| POST with valid token and matching session/cookie | Passes CSRF layer, still subject to authentication/authorization. |
| POST with old token after session expires or token is deleted | Expected token no longer matches; must fetch a new token. |
| SPA sends raw cookie when handler expects masked token | May return `403` even when cookie and header have identical raw values. |

## 11. Diagnosing Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `exchange.getAttribute(CsrfToken.class.getName())` is `null` | CSRF filter did not apply, controller ran outside security chain, or wrong Servlet `CsrfToken` class imported | Check `SecurityWebFilterChain` and import `org.springframework.security.web.server.csrf.CsrfToken`. |
| `Mono<CsrfToken>` exists, yet response has no token | Publisher was not consumed; only `map` or `doOnNext` was called and result discarded | Return the publisher from the handler/view and let WebFlux subscribe. |
| `GET /csrf/bootstrap` does not set cookie | Handler returned `Mono.empty()` or token was never subscribed; browser rejected cookie | Use `tokenMono.then()`, check `Set-Cookie`, `SameSite`, `Secure`, `Path`. |
| First form POST returns `403` | Form GET did not consume publisher, or GET's token/cookie did not accompany POST | Consume token before rendering, keep same session cookie, and send appropriate header/form field. |
| Manual `subscribe()` causes intermittent failures | Token issuance runs outside HTTP response pipeline, racing with commit | Compose with `flatMap`/`map`/`then` and return `Mono` from controller. |
| `block()` in request increases latency | Blocking the Reactor Netty event loop | Use non-blocking operators and Reactive I/O drivers. |
| View token changes between two GETs | Random XOR masking, not necessarily repository creating new tokens | Check repository/session lifecycle if needed; do not compare masked strings directly. |
| SPA reads `XSRF-TOKEN` yet POST returns `403` | Raw token incompatible with XOR handler, or frontend omits header | Align request handler with token format; inspect `X-XSRF-TOKEN` header. |
| `403` happens only after login/logout | Token or session was rotated/revoked; SPA still caches old value | Fetch a fresh token for the current session before the next write request. |
| CORS preflight `OPTIONS` fails | CORS origin/headers not allowed yet; POST was never sent | Diagnose CORS separately; never disable CSRF to fix preflight failures. |

**Effective log investigation order:** HTTP method → security chain → does exchange attribute hold publisher? → was publisher consumed? → does repository have expected token? → is cookie/session still valid? → does request handler accept raw vs. masked? → actual header/form? → CSRF error vs. authorization error. Record only **header names, action type, HTTP status, and failure point**; never log raw tokens or session IDs.

## 12. Hands-on Practice and Takeaways

1. Create a WebFlux app with `GET /public`, `GET /csrf`, `GET /csrf/bootstrap`, and `POST /profile`. Attach an operation-counting repository in a test environment to observe the difference between GET without token usage, GET returning a token, and GET bootstrap.
2. Replace `return tokenMono.then()` with `return Mono.empty()` in bootstrap to observe why new token issuance is no longer guaranteed; then restore the right code.
3. Test POST with missing token, wrong header, valid header, and another session's token when using `WebSessionServerCsrfTokenRepository`.
4. Create a Thymeleaf form and confirm the hidden input is rendered **after the token publisher is consumed**. On Spring Security 6+, perform two GETs to see that the rendered token can change due to XOR masking.
5. Try the cookie repository and compare cookies in the **bootstrap response** against cookies in the **POST request**. Also test login/logout, timeout, CORS preflight, and browser cookie policies.

**Key points to remember:** `CsrfWebFilter` exposes **`Mono<CsrfToken>`** on the exchange, and new tokens are saved **when the publisher is subscribed**. Safe GETs may not need a token, whereas form-rendering GETs, token-issuing GETs, and CSRF-checked POSTs must ensure the token participates in the pipeline. The right approach is **composing the publisher and returning it to the framework**, never calling `subscribe()` or `block()` manually. Never confuse the raw token in the repository with the masked token emitted by the request handler.

## Official Documentation

- [Spring Security 7.x — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — CsrfWebFilter API, new token saved on subscribe](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security — ServerCsrfTokenRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html)
- [Spring Security — ServerCsrfTokenRequestHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html)
- [Spring Security — CsrfRequestDataValueProcessor API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/reactive/result/view/CsrfRequestDataValueProcessor.html)
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Spring Security — Reactive test with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
