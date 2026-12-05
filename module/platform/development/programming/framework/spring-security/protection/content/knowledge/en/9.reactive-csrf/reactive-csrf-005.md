# ServerCsrfTokenRequestHandler and Exchange Attributes

> **Chapter:** Reactive CSRF  
> **Learning Goal:** Understand how Spring Security WebFlux exposes `Mono<CsrfToken>` in `ServerWebExchange`, how `ServerCsrfTokenRequestHandler` reads the token from requests, and the difference between the stored token, the view token, and the submitted token.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply multiple HTTP and browser defense layers such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection, configuring both Servlet and Reactive stacks, testing attack scenarios, and diagnosing security conflicts. This article focuses on **Spring WebFlux**. Once `CsrfWebFilter` has the expected token from `ServerCsrfTokenRepository`, **`ServerCsrfTokenRequestHandler`** exposes the token to the UI layer and resolves the token sent back by the browser. Understanding this contract helps fix `403 Forbidden` errors caused by unsubscribed tokens, wrong attribute keys, or mixing raw tokens with XOR-masked tokens.

## 1. Roles of the Repository, Filter, and Handler

CSRF occurs when a malicious page causes a browser to send a request to an application where the victim is logged in. The browser can automatically attach authentication cookies, so state-changing requests require a **CSRF token explicitly sent by the client** in a form or header, not just cookies.

| Component | Responsibility | Directly Decides `403`? |
| --- | --- | --- |
| `ServerCsrfTokenRepository` | Creates, loads, and saves the **expected token**, by default in `WebSession`. | No. |
| `ServerCsrfTokenRequestHandler` | Exposes `Mono<CsrfToken>` to the application and reads/transforms the **actual token** in the request. | No. |
| `CsrfWebFilter` | Determines which requests require CSRF, coordinates the two components above, compares tokens, and blocks invalid requests. | **Yes.** |

For example, when `POST /profile` arrives with a session cookie and an `X-CSRF-TOKEN` header: the repository loads the expected token, the handler reads the token from the header (potentially decoding XOR masking), and the filter compares them. If missing or mismatched, the request is rejected before reaching the controller. For `GET /profile`, the default matcher does not require a CSRF token, though other authentication and authorization layers still apply.

**Distinguish the stacks:** WebFlux uses `ServerWebExchange`, `SecurityWebFilterChain`, `ServerHttpSecurity`, and `ServerCsrfTokenRequestHandler`. Servlet uses `HttpServletRequest`, `SecurityFilterChain`, `HttpSecurity`, and `CsrfTokenRequestHandler`; never mix classes from the two stacks.

## 2. The `ServerCsrfTokenRequestHandler` Contract

`org.springframework.security.web.server.csrf.ServerCsrfTokenRequestHandler` extends `ServerCsrfTokenRequestResolver`. Two primary functions:

```java
// Abbreviated signature for understanding, not code you need to redeclare.
public interface ServerCsrfTokenRequestHandler
        extends ServerCsrfTokenRequestResolver {

    void handle(ServerWebExchange exchange, Mono<CsrfToken> csrfToken);

    @Override
    Mono<String> resolveCsrfTokenValue(
        ServerWebExchange exchange, CsrfToken csrfToken);
}
```

In the current API, `resolveCsrfTokenValue` is a `default` method on `ServerCsrfTokenRequestHandler` inheriting the resolver contract; built-in handlers provide concrete resolution logic.

**`handle(exchange, csrfToken)`** receives the token publisher prepared by the CSRF filter. It exposes the token via exchange attributes for downstream views/controllers to consume. The handler can also transform **how the token is presented**; for example, applying XOR masking when rendering the token into HTML. This method returns `void`, so merely attaching the publisher as an attribute does not mean the token has already been loaded, generated, or saved.

**`resolveCsrfTokenValue(exchange, csrfToken)`** returns a `Mono<String>` containing the token sent by the client in the request, typically from a header or form parameter. With the XOR handler, the result is the **unmasked** string used to compare against the expected raw token. When no token is found, it may return `Mono.empty()`; that is **not** a passing validation result.

`CsrfToken` provides `getToken()`, `getHeaderName()`, and `getParameterName()`. Session repositories typically choose `X-CSRF-TOKEN` and `_csrf`; cookie repositories typically choose `X-XSRF-TOKEN` and `_csrf`. Names can be customized, so the UI should ideally read the actual names from `CsrfToken`.

## 3. Under Which Key Does `ServerWebExchange` Hold the Token?

In the WebFlux pipeline, the token is exposed under the exchange attribute key:

```java
CsrfToken.class.getName()
// "org.springframework.security.web.server.csrf.CsrfToken"
```

**The value type is `Mono<CsrfToken>`, not `CsrfToken`.** Safe reading example:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class CsrfExchangeReader {
    Mono<CsrfToken> current(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "CSRF attribute not found; check the security chain"));
        }
        return tokenMono;
    }
}
```

Commonly confused token locations:

| Where It Appears | Common Name/Key | Value |
| --- | --- | --- |
| `ServerWebExchange.getAttributes()` exposed by handler | `CsrfToken.class.getName()` | **`Mono<CsrfToken>`** |
| Model used in views | `_csrf` | **`CsrfToken`** after the publisher has been consumed, if added to the model |
| Hidden input in HTML | `name="_csrf"` | String that the client will submit in the form |
| Header in HTTP request | `X-CSRF-TOKEN` or `X-XSRF-TOKEN` | String explicitly sent by the client |
| Session or cookie | Repository-specific name | **Expected token**, used for comparison |

`_csrf` is **not** the default key for the exchange publisher. The following snippets violate the standard contract:

```java
// Wrong: attempting to cast Mono directly to CsrfToken.
CsrfToken token = exchange.getAttribute(CsrfToken.class.getName());

// Wrong: the HTML form key is not the Mono key in the exchange.
Mono<CsrfToken> tokenMono = exchange.getAttribute("_csrf");
```

Exchange attributes are scoped to the **current request** and do not automatically become session attributes, cookies, or response headers. Filters running before `CsrfWebFilter` in the security chain also cannot see the attribute before it is set. Import the right `org.springframework.security.web.server.csrf.CsrfToken` class and avoid confusing it with Servlet's `org.springframework.security.web.csrf.CsrfToken`.

### Lazy Publisher and When the Token Is Generated

`Mono<CsrfToken>` is a **Reactive work description**. The token may only be loaded/generated and saved when the publisher is **subscribed**. For instance, `GET /news` without a form may not require a token; `GET /profile/edit` needs to consume the publisher to render the form.

```mermaid
flowchart TD
    A["Request reaches CsrfWebFilter"] --> B["Prepare Mono<CsrfToken>"]
    B --> C["ServerCsrfTokenRequestHandler.handle"]
    C --> D["exchange attributes hold Mono<CsrfToken>"]
    D --> E{"Does controller/view consume Mono?"}
    E -- "No" --> F["May not need to generate/save token yet"]
    E -- "Yes" --> G["Subscribe -> load, or generate and save token"]
    G --> H["Expose token via view/form/meta/JSON"]
    H --> I["Browser sends token in next request"]
```

Avoid calling `.block()` on the WebFlux event loop or `.subscribe()` manually in a controller and returning immediately: they can block threads, lose errors, and race with `Set-Cookie`. Always **return the publisher** in the HTTP processing chain using `map`/`flatMap`/`then`.

## 4. The Default Handler and XOR Masking Against BREACH

Spring Security provides two core handlers:

| Handler | Exposing Token to UI | Receiving Client Token |
| --- | --- | --- |
| `ServerCsrfTokenRequestAttributeHandler` | Exposes the token without XOR masking. | Reads the **raw** token from header or form. |
| `XorServerCsrfTokenRequestAttributeHandler` | Applies random masking when exposing the token to mitigate BREACH risk. | Decodes the **masked token** from header/form before the filter compares. |

In Spring Security **5.8**, the default handler was `ServerCsrfTokenRequestAttributeHandler`. Since **6.0**, the default is `XorServerCsrfTokenRequestAttributeHandler`. This is important to note when upgrading Spring Security or migrating an SPA that previously read raw tokens from cookies into a new setup.

**Raw tokens and masked tokens differ:** Suppose the token stored in the repository is `RAW_123`. The first view may emit `MASK_ABC` and the next view `MASK_XYZ`. Both strings can decode to the same `RAW_123`. **Do not conclude the session changed just because `getToken()` in the view differs across two GET requests.**

The masking layer reduces the risk of guessing tokens via compressed response size variations (BREACH). It does **not** prevent XSS and does not replace CSP, HTTPS, CORS, or cookie policies.

```mermaid
sequenceDiagram
    participant Browser
    participant Filter as CsrfWebFilter
    participant Repo as ServerCsrfTokenRepository
    participant Handler as ServerCsrfTokenRequestHandler
    participant View as Controller/View

    Browser->>Filter: GET /profile/edit
    Filter->>Repo: Prepare to load / generate expected token
    Filter->>Handler: handle(exchange, Mono<CsrfToken>)
    Handler->>View: Exchange attribute Mono<CsrfToken>
    View->>View: Subscribe, render token (possibly masked)
    View-->>Browser: HTML containing token
    Browser->>Filter: POST /profile + cookie + token
    Filter->>Repo: loadToken(exchange) -> expected raw
    Filter->>Handler: resolveCsrfTokenValue(exchange, expected)
    Handler-->>Filter: actual raw (decoded if masked)
    alt Actual matches expected
        Filter->>View: Allow request to continue
    else Missing or invalid
        Filter-->>Browser: 403 Forbidden
    end
```

## 5. Configuring the Handler in WebFlux

Typical configuration using default CSRF and the default XOR handler:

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
                .pathMatchers("/csrf", "/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` simply makes learning intent explicit: CSRF is enabled by default. `permitAll()` allows fetching the token but does not disable CSRF on `POST` requests. The application still needs appropriate authentication and authorization.

If you genuinely need to accept **raw tokens**, you can configure:

```java
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

// Replace .csrf(Customizer.withDefaults()) in the builder above with:
.csrf(csrf -> csrf
    .csrfTokenRequestHandler(new ServerCsrfTokenRequestAttributeHandler())
)
```

This is a **replacement configuration snippet**, not a standalone top-level method. When removing masking, evaluate the impact on forms/views that reflect tokens into compressed responses. For standard server-rendered UIs, prefer keeping the default XOR handler.

## 6. Controller Reading the Token via Exchange Attribute

### 6.1. Endpoint Returning the Token to the Frontend

An endpoint using the token **already processed by the request handler**, without calling the repository directly:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfEndpoint {
    record TokenView(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<TokenView>> token(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter has not published token in exchange"));
        }

        return publisher.map(csrf -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenView(
                csrf.getHeaderName(),
                csrf.getParameterName(),
                csrf.getToken())));
    }
}
```

The controller returns the publisher so the framework can subscribe to the token following the HTTP lifecycle; the token needs to be saved before the client makes the next POST. `Cache-Control: no-store` reduces the risk of caching responses containing tokens. Keep the endpoint within a **trusted access scope** (typically same-origin), do not allow untrusted origins to read the token via CORS, and never log tokens.

Same-origin frontend:

```javascript
const response = await fetch("/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!response.ok) throw new Error("Failed to fetch CSRF token");
const csrf = await response.json();

const saved = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [csrf.headerName]: csrf.token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!saved.ok) throw new Error("Update failed");
```

With the default XOR handler, **send the exact `csrf.token` value** returned by the endpoint. If using the session repository, preserve the session cookie between GET and POST. If using the cookie repository, the cookie holding the expected token must also be sent on the POST request.

### 6.2. Putting the Token into the Model to Render HTML Forms

When the view engine does not consume `Mono<CsrfToken>` automatically, the controller can prepare the token object:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ProfileFormController {
    @GetMapping("/profile/edit")
    Mono<String> edit(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());
        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CSRF token publisher is missing"));
        }

        return publisher.map(csrf -> {
            model.addAttribute("_csrf", csrf);
            return "profile-edit"; // View name, e.g. Thymeleaf.
        });
    }
}
```

The `profile-edit.html` template illustrates manually placing a hidden field:

```html
<form action="/profile" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}"/>
  <input name="displayName" type="text"/>
  <button type="submit">Save</button>
</form>
```

This form **places the hidden input directly**. When using Thymeleaf integrated with `RequestDataValueProcessor` and `th:action`, Spring Security can automatically inject the CSRF field for POST forms; choose one consistent rendering approach to avoid duplicate fields. Distinguish the **model** key `_csrf` from the **exchange** key `CsrfToken.class.getName()`. If you put the raw `Mono` directly into the model, behavior depends on your view engine's Reactive integration and may not render the expected token value.

## 7. SPAs Reading Raw Cookies and the Hybrid Handler

With `CookieServerCsrfTokenRepository.withHttpOnlyFalse()`, JavaScript can read the `XSRF-TOKEN` cookie and explicitly send the raw token in the `X-XSRF-TOKEN` header. However, the default XOR handler expects a **masked token**; sending a raw token to an XOR handler can return `403`.

Two main strategies:

| Client Token Source | Submission Method | Suitable Handler |
| --- | --- | --- |
| View/endpoint returns masked token | Send token as-is in header/form | `XorServerCsrfTokenRequestAttributeHandler` (default) |
| JavaScript reads raw token from `XSRF-TOKEN` cookie | Send raw token in `X-XSRF-TOKEN` header | Plain handler or hybrid handler explicitly handling raw headers |

The hybrid handler below **keeps masked tokens for views** while resolving **raw tokens when an HTTP header is present**:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestHandler;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class SpaCsrfHandler implements ServerCsrfTokenRequestHandler {
    private final ServerCsrfTokenRequestHandler plain =
        new ServerCsrfTokenRequestAttributeHandler();
    private final ServerCsrfTokenRequestHandler xor =
        new XorServerCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(ServerWebExchange exchange, Mono<CsrfToken> csrfToken) {
        xor.handle(exchange, csrfToken); // Token exposed to views remains masked.
    }

    @Override
    public Mono<String> resolveCsrfTokenValue(
            ServerWebExchange exchange, CsrfToken csrfToken) {
        boolean hasHeader = exchange.getRequest().getHeaders()
            .containsKey(csrfToken.getHeaderName());

        return hasHeader
            ? plain.resolveCsrfTokenValue(exchange, csrfToken)
            : xor.resolveCsrfTokenValue(exchange, csrfToken);
    }
}
```

Combining with the cookie repository:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Replace .csrf(...) in SecurityWebFilterChain:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfHandler())
)
```

**Exact contract of this configuration:** Any CSRF header present is read as a **raw token**; form parameters without a header are decoded via XOR. Therefore, **do not send a masked token fetched from `GET /csrf` in a header** when using the hybrid handler above, because the header branch treats it as raw. The frontend must follow a consistent token acquisition and submission strategy. If you want to support both raw and masked headers, design a different convention and test each path thoroughly; do not accept arbitrary token formats indiscriminately.

When using a pure plain handler, views no longer have XOR masking. Before dropping BREACH protection, evaluate whether the application reflects tokens into compressed responses.

## 8. Tokens in Forms, JSON, and Multipart

The built-in request attribute handlers look for the token under the header name or form parameter name provided by `CsrfToken`. **They do not extract tokens from a field inside a JSON body by default.**

| Request Type | Where to Place Token |
| --- | --- |
| Form `application/x-www-form-urlencoded` | Hidden input named `_csrf` or the configured name |
| AJAX/JSON `application/json` | Header `X-CSRF-TOKEN` / `X-XSRF-TOKEN` |
| Upload `multipart/form-data` | Prefer **header** so it can be verified before reading a large body |
| `GET`/`HEAD`/`OPTIONS`/`TRACE` | Default CSRF matcher does not require a token; endpoints must still obey safe HTTP semantics |

`ServerCsrfTokenRequestAttributeHandler` and its XOR subclass have an option:

```java
var handler = new ServerCsrfTokenRequestAttributeHandler();
handler.setTokenFromMultipartDataEnabled(true);
```

Per the API, reading tokens from **multipart bodies is disabled by default**. Enable it only if genuinely needed; the server may have to read and parse upload payloads before verifying CSRF, increasing cost and exposure to large-request abuse. For uploads driven by JavaScript, sending the token in a header is usually cleaner.

CORS is a separate mechanism: an `OPTIONS` preflight can be rejected if origin/header settings do not match before the actual `POST` is ever sent. For custom CSRF headers, configure CORS to allow the exact header and trusted origins. Never disable CSRF to fix a preflight error.

## 9. Testing Handlers with Reactor `StepVerifier`

Separating handler tests from filter tests clarifies whether an issue stems from **exchange attributes** or HTTP-level protection. The examples below use `spring-test`, `spring-security-web`, `reactor-test`, and JUnit 5.

### 9.1. Plain Handler: Attribute Is a Mono and Reads Raw Header

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class PlainCsrfHandlerTest {
    @Test
    void exposesMonoAndReadsRawHeader() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile")
                .header("X-CSRF-TOKEN", "example-token"));

        CsrfToken expected =
            new DefaultCsrfToken("X-CSRF-TOKEN", "_csrf", "example-token");
        var handler = new ServerCsrfTokenRequestAttributeHandler();
        handler.handle(exchange, Mono.just(expected));

        Mono<CsrfToken> exposed =
            exchange.getAttribute(CsrfToken.class.getName());
        assertNotNull(exposed);

        StepVerifier.create(exposed)
            .assertNext(token -> assertEquals("example-token", token.getToken()))
            .verifyComplete();

        StepVerifier.create(handler.resolveCsrfTokenValue(exchange, expected))
            .expectNext("example-token")
            .verifyComplete();
    }
}
```

`handle` attaches the publisher to the exchange; `resolveCsrfTokenValue` resolves the value from the request. This test **does not check whether the filter returns `403`**, because the handler does not make that decision.

### 9.2. XOR Handler: Masked Token Decodes Back to Raw Token

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class XorCsrfHandlerTest {
    @Test
    void maskedRequestTokenResolvesToRawToken() {
        CsrfToken expected =
            new DefaultCsrfToken("X-CSRF-TOKEN", "_csrf", "server-raw-token");
        var get = MockServerWebExchange.from(
            MockServerHttpRequest.get("/profile/edit"));

        var handler = new XorServerCsrfTokenRequestAttributeHandler();
        handler.handle(get, Mono.just(expected));
        Mono<CsrfToken> exposed =
            get.getAttribute(CsrfToken.class.getName());
        assertNotNull(exposed);

        Mono<String> roundTrip = exposed.flatMap(masked -> {
            assertNotEquals(expected.getToken(), masked.getToken());
            var post = MockServerWebExchange.from(
                MockServerHttpRequest.post("/profile")
                    .header("X-CSRF-TOKEN", masked.getToken()));
            return handler.resolveCsrfTokenValue(post, expected);
        });

        StepVerifier.create(roundTrip)
            .expectNext("server-raw-token")
            .verifyComplete();
    }
}
```

The test does not assert a fixed masked string because masking includes randomness. It verifies the core invariant: the exposed token **differs from raw**, yet the handler resolves the client-submitted token back to the matching value for filter comparison.

### 9.3. Testing Rejection and Acceptance at the WebTestClient Layer

With a client bound to the application context with `.apply(springSecurity())` and a `POST /profile` endpoint returning 2xx, the two test bodies can be:

```java
// Requires static imports from SecurityMockServerConfigurers: mockUser, csrf.
client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`mockUser()` prevents the test from failing due to missing authentication. `csrf()` is a **testing** utility, not how tokens are produced for real browsers. To test session/cookie behavior end-to-end, perform two consecutive requests with a cookie jar and a token fetched via `GET /csrf`/view, then test missing token, wrong token, and a token belonging to another session.

## 10. Diagnosing Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `exchange.getAttribute(CsrfToken.class.getName()) == null` | Request bypassed `CsrfWebFilter`, hit a different security chain, wrong class import, or filter ran too early | Check the chain and the `web.server.csrf` package; read the attribute in controllers/filters after CSRF. |
| Exception casting the attribute | Treating `Mono<CsrfToken>` as `CsrfToken` | Consume the publisher and extract `CsrfToken` via `map`/`flatMap`. |
| Form page lacks `_csrf` | Publisher was not consumed or model lacks the token | Put the actual token into the model, or use Thymeleaf's CSRF integration. |
| Form has token, yet POST returns `403` | Wrong session token or raw/masked mismatch with handler | Check cookies, repository, how the token was rendered, and form/header names. |
| SPA has `XSRF-TOKEN` and `X-XSRF-TOKEN` yet still returns `403` | Sending raw header while default handler decodes masked tokens | Pick a compatible handler or use the masked token from an endpoint. |
| `GET /csrf` does not set expected cookie/session | Publisher was not subscribed, cookie rejected, or wrong security chain | Return the publisher from the endpoint and inspect `Set-Cookie`, `SameSite`, `Secure`, `Path`. |
| JSON body has `"_csrf"` field, yet POST returns `403` | Handler does not automatically parse tokens from JSON bodies | Place the token in an HTTP header. |
| Multipart upload has hidden token, yet returns `403` | Token resolution from multipart bodies is disabled | Send a header, or carefully consider enabling the multipart option. |
| Only cross-origin requests fail | Misconfigured CORS preflight/credentials or blocked cookies | Check `OPTIONS` first, allowed origins, header names, and cookie policy. |
| Visible token changes between GETs | XOR masking changes per emission | This can be normal behavior; do not treat the masked string as proof the session changed. |

When diagnosing `403`: verify `SecurityWebFilterChain` → `CsrfWebFilter` → exchange attribute key → subscribed publisher → repository/session → request handler (raw/XOR) → actual header or form. Log only **header names, HTTP method, status, and failure point**; avoid logging token values or session IDs.

## 11. Exercises and Key Takeaways

1. Create `GET /csrf` and `POST /profile`. Test POST with missing token, fake token, and valid token; verify the first two return `403` and the last passes CSRF.
2. With the default XOR handler, call `GET /csrf` twice. Compare the **exposed** token values and explain why they can differ even though the session stays the same.
3. Switch to `ServerCsrfTokenRequestAttributeHandler` and compare raw token behavior against the XOR handler; note the BREACH trade-off.
4. If using `CookieServerCsrfTokenRepository` for an SPA, pair it with a compatible handler; verify headers, forms, and cookies via the Network tab. Also test JSON and multipart requests.

**Remember:** The handler exposes **`Mono<CsrfToken>`** under key **`CsrfToken.class.getName()`** in `ServerWebExchange`; to render it, you must consume the publisher. The handler receives/decodes the browser's token, while **`CsrfWebFilter`** decides whether the request is valid. Raw tokens, masked tokens, attribute keys, and HTTP headers must each be used in their proper roles. CSRF complements the other defense layers in `SPRING_SECURITY_HTTP_PROTECTION` and does not replace authentication, authorization, CORS, or session protection.

## Official Documentation

- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security API — ServerCsrfTokenRequestHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html)
- [Spring Security API — ServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html)
- [Spring Security API — XorServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html)
- [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security — Reactive test with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
