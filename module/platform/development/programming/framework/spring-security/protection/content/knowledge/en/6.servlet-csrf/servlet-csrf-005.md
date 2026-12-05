# `CsrfTokenRequestHandler` and How Tokens Are Exposed on Requests

In **Spring Security Servlet**, `CsrfTokenRequestHandler` is responsible for **exposing the CSRF token to components handling an HTTP request** (such as views and controllers) and **resolving the token sent back by the client**. It is the link sitting between `CsrfTokenRepository`—which holds the expected token—and `CsrfFilter`—which decides whether a request proceeds or is rejected. Understanding this link explains why a form submitting `_csrf` can work while an SPA sending a token identical to its cookie gets `403 Forbidden`.

This lesson belongs to the **CSRF on Servlet** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module. The module places CSRF alongside CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection so learners can configure HTTP defenses across both Servlet and Reactive stacks, test web attack scenarios, and diagnose deployment conflicts. This lesson focuses on the **Servlet API** and `CsrfTokenRequestHandler`; WebFlux uses its own Reactive APIs.

## 1. The Problem: How Does the Token Reach the Form and Return to the Filter?

Suppose an application using session-cookie login has an email change form. Spring Security must generate or locate the **expected CSRF token**; the template must know the field name and token value to embed in HTML; when the user submits, the filter must read the client-submitted value for verification.

```text
Server:  Session holds raw token A
                │
                ▼
        CsrfTokenRequestHandler
                │ exposes a token representation to request/view
                ▼
Browser: <input name="_csrf" value="exposed-value">
                │ submits POST with session cookie and _csrf
                ▼
        CsrfTokenRequestHandler
                │ reads/resolves client-submitted value
                ▼
        CsrfFilter compares against raw token A
                │
                ├─ Valid → downstream filters → controller
                └─ Invalid → HTTP 403 by default
```

Because a **masked token** may appear in HTML, the value inside the hidden input does not necessarily match raw token A character-for-character. `CsrfTokenRequestHandler` ensures that the exposed representation and the read-back mechanism stay aligned.

Distinct responsibilities across components:

| Component | Primary Responsibility | Do Not Confuse With |
| --- | --- | --- |
| `CsrfTokenRepository` | Generates, saves, loads, or deletes the **expected token** (session/cookie) | The filter deciding which requests to block |
| `CsrfTokenRequestHandler` | Exposes the token on the request and resolves the client-sent token | Where the raw token is stored |
| `CsrfFilter` | Selects requests needing CSRF, requires token, compares, and rejects on failure | Controller or authorization filter |
| `AuthorizationFilter` | Evaluates endpoint access permissions | Validating the CSRF token |

Because `CsrfFilter` typically runs before `AuthorizationFilter`, `permitAll()` **does not exempt** `POST /login` or `POST /register` from CSRF.

## 2. The `CsrfTokenRequestHandler` Interface Has Two Processing Directions

The interface lives in package `org.springframework.security.web.csrf`. Key signatures in Spring Security Servlet 6.x:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;

public interface CsrfTokenRequestHandler {

    void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        Supplier<CsrfToken> csrfToken);

    String resolveCsrfTokenValue(
        HttpServletRequest request,
        CsrfToken csrfToken);
}
```

Here, `Supplier<CsrfToken>` lets the token be **loaded on demand**. Passing through the filter alone does not force a new session or token cookie to be created on every `GET`.

### Outbound Direction: `handle(request, response, csrfTokenSupplier)`

`CsrfFilter` prepares the token through the repository and then calls `handle(...)` so the request and downstream handlers can access a representation of the token. Default handlers in the request-attribute family typically expose the token under the request attribute named `_csrf`.

Example when a controller or view needs it:

```java
CsrfToken csrfToken =
    (CsrfToken) request.getAttribute("_csrf");

String parameterName = csrfToken.getParameterName();
String headerName = csrfToken.getHeaderName();
String valueForClient = csrfToken.getToken();
```

This snippet assumes the request passes through a CSRF-enabled `SecurityFilterChain` and the handler exposes `_csrf`. It does not apply when the route bypasses Spring Security or a custom handler uses a different attribute name. **The `_csrf` request attribute is a `CsrfToken` object**, not a plain token string.

Some request handlers may also expose the token under an attribute name matching the fully qualified class name of `CsrfToken`. Views should generally rely on `_csrf` or framework integrations rather than internal implementation details.

### Inbound Direction: `resolveCsrfTokenValue(request, csrfToken)`

When a request requires protection, `CsrfFilter` asks the handler for the token submitted by the client. With standard request-attribute handlers, this value is read from:

- An HTTP header matching `csrfToken.getHeaderName()`, such as `X-CSRF-TOKEN` or `X-XSRF-TOKEN`.
- A form parameter matching `csrfToken.getParameterName()`, usually `_csrf`.

Under typical behavior, **the header takes precedence over the form parameter**; if the header is empty or absent, the handler checks the parameter. Once retrieved, the handler must resolve the right **token representation**: reading a raw token directly or decoding a masked token.

The return value may be `null` if the request supplies no token. The handler itself does not choose the HTTP status; `CsrfFilter` compares it with the expected token and typically delegates to `AccessDeniedHandler` when missing or invalid.

### What Does `CsrfToken` Provide for the Handler?

```java
String token = csrfToken.getToken();
String parameter = csrfToken.getParameterName();
String header = csrfToken.getHeaderName();
```

Header/parameter names depend on the repository and configuration. For instance, `HttpSessionCsrfTokenRepository` typically uses `_csrf` and `X-CSRF-TOKEN`, whereas `CookieCsrfTokenRepository` typically uses cookie `XSRF-TOKEN`, form field `_csrf`, and header `X-XSRF-TOKEN`. Do not hardcode `X-CSRF-TOKEN` if the repository is configured to expect `X-XSRF-TOKEN`.

## 3. At Which Step Does `CsrfFilter` Call the Handler?

In Servlet, `FilterChainProxy` selects the matching `SecurityFilterChain`; `CsrfFilter` performs these high-level steps:

```mermaid
flowchart TD
    A["Request enters CsrfFilter"] --> B["Repository returns DeferredCsrfToken"]
    B --> C["RequestHandler.handle with token Supplier"]
    C --> D{"Does request matcher require CSRF?"}
    D -- "No: GET/HEAD/OPTIONS/TRACE by default" --> I["filterChain.doFilter"]
    D -- "Yes: POST/PUT/PATCH/DELETE..." --> E["Fetch expected token from repository"]
    E --> F["RequestHandler.resolveCsrfTokenValue"]
    F --> G{"Resolved token matches expected token?"}
    G -- "Yes" --> I
    G -- "No" --> H["AccessDeniedHandler, typically HTTP 403"]
    I --> J["Next filter and controller if permitted"]
```

An easily missed detail: the handler is called to **set up token access on the request before evaluating whether the HTTP method requires a CSRF check**. Yet setting up this access does **not** immediately create/save the token because the handler receives a `Supplier<CsrfToken>`. Only when a view reads `_csrf.token` is the token actually retrieved.

On `POST`, the filter must fetch the expected token for comparison even if the controller never reads `_csrf`. If the token is invalid, the request stops before reaching the controller or authorization. Never mistake a CSRF `403` for a missing-role error from `AuthorizationFilter`.

## 4. Exposing Tokens on Requests for HTML Forms

In server-rendered MVC, `CsrfTokenRequestHandler` typically exposes the `_csrf` attribute. Views use metadata on `CsrfToken` to emit a hidden field and submit the token back with the form.

Thymeleaf example:

```html
<form action="/account/email" method="post">
  <label for="email">New email</label>
  <input id="email" type="email" name="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Update</button>
</form>
```

Once rendered, the HTML may look like:

```html
<input type="hidden" name="_csrf" value="value-exposed-by-handler">
```

If Spring MVC + Thymeleaf already injects the field automatically via `RequestDataValueProcessor` when using `th:action`, avoid adding a manual hidden field too. Inspect **the actual rendered HTML** to confirm whether the token is included in the form.

Some template engines support request attributes directly, while a Spring MVC controller can also receive it:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;

@Controller
class AccountFormController {

    @GetMapping("/account/email")
    String emailForm(@RequestAttribute("_csrf") CsrfToken csrfToken) {
        // Access getToken() when the value is actually needed for the response.
        String tokenForForm = csrfToken.getToken();
        return "account/email-form";
    }
}
```

In this example, `tokenForForm` merely illustrates when the token loads; a template referencing `_csrf` directly needs no such local variable. Placing the token inside a form on a same-origin page is the standard way for the browser to send it while preventing third-party sites from reading it.

**Never put the token in a URL** like `/account/email?_csrf=...`: URLs easily appear in browser history, logs, analytics, or `Referer` headers. Form parameters, HTTP headers, and scoped HTML embedding are the appropriate mechanisms.

## 5. `CsrfTokenRequestAttributeHandler`: Reading and Exposing Raw Tokens

`CsrfTokenRequestAttributeHandler` offers straightforward handling: it exposes `CsrfToken` as a request attribute and resolves the client-submitted value **without an XOR decoding step**. When views access the token under this handler, the value rendered is usually the raw token managed by the repository.

Configuration example:

```java
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

http.csrf(csrf -> csrf
    .csrfTokenRequestHandler(
        new CsrfTokenRequestAttributeHandler()));
```

This goes inside the `HttpSecurity http` configuration of `SecurityFilterChain`. It is useful for understanding plain/raw token behavior or integrations with specific requirements, but **you should not switch the default to the plain handler just to silence a form/SPA error** without considering the risk of reflecting raw tokens in compressed HTML responses.

In modern applications, an XOR-based handler is usually preferred for server-rendered HTML forms to mitigate BREACH-class attacks. If you need to read raw tokens from SPA headers, you can use the plain handler solely for **resolving headers** while keeping XOR when exposing tokens to HTML.

## 6. `XorCsrfTokenRequestAttributeHandler`: Masked Tokens Against BREACH

In standard Spring Security 6 configurations, **`XorCsrfTokenRequestAttributeHandler`** is the default for exposing tokens on requests. The handler derives a **masked representation** from the raw token and random data. When receiving that representation via a form or header, the handler decodes it back into the raw token for `CsrfFilter` to compare.

The rationale is the **BREACH** attack: when secrets are reflected in compressed responses and an attacker controls part of the content, response sizes can leak information about the secret. If HTML always embeds the identical raw token, that token risks exposure via compression side channels. Random masking ensures the exposed representation varies across responses.

```mermaid
flowchart LR
    A["Raw token in repository: T"] --> B["XOR handler + random data R1"]
    B --> C["Render 1 form: masked(T, R1)"]
    A --> D["XOR handler + random data R2"]
    D --> E["Render 2 form: masked(T, R2)"]
    C --> F["Submit form"]
    F --> G["XOR handler decodes"]
    G --> H["Raw token T for CsrfFilter comparison"]
```

`masked(T, R1)` and `masked(T, R2)` can differ even though the repository still holds **the exact same raw token T**. Therefore:

- Do not compare token strings across two HTML responses to conclude the session or raw token changed.
- Do not send a masked token to a resolver expecting raw tokens, or send a raw token to a resolver that only decodes masked tokens.
- Do not read the token straight from the session to embed in forms when the active setup uses an XOR handler.
- Do not treat XOR as standalone cryptographic encryption, request authentication, or a substitute for HTTPS. It is a technique protecting token representation against a class of side-channel attacks.

### Directly Testing `XorCsrfTokenRequestAttributeHandler`

The following JUnit 5 + `spring-test` and `spring-security-web` example shows that the exposed token differs from the raw token yet resolves back to the original value:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

import static org.junit.jupiter.api.Assertions.*;

class XorCsrfTokenRequestAttributeHandlerTest {

    @Test
    void exposesMaskedValueAndResolvesItBackToOriginal() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "secret-value-from-repository");

        var handler = new XorCsrfTokenRequestAttributeHandler();
        var getRequest = new MockHttpServletRequest("GET", "/form");
        var getResponse = new MockHttpServletResponse();

        handler.handle(getRequest, getResponse, () -> stored);

        CsrfToken exposed =
            (CsrfToken) getRequest.getAttribute("_csrf");
        assertNotNull(exposed);

        String maskedValue = exposed.getToken();
        assertNotEquals(stored.getToken(), maskedValue);

        var postRequest = new MockHttpServletRequest("POST", "/form");
        postRequest.addParameter("_csrf", maskedValue);

        String resolved = handler.resolveCsrfTokenValue(
            postRequest, stored);

        assertEquals(stored.getToken(), resolved);
    }
}
```

Unit tests invoking the handler directly should focus on **exposing and resolving the token representation**; they do not test whether `CsrfFilter` blocks requests. Comparison and blocking still require filter or MockMvc integration tests.

## 7. `Supplier<CsrfToken>` and Deferred Tokens

A key principle in modern Spring Security is **avoiding creating tokens or sessions before anything uses them**. `CsrfFilter` normally calls `repository.loadDeferredToken(request, response)` and passes token access via a `Supplier` to the request handler.

```text
GET /health
  └─ CsrfFilter prepares DeferredCsrfToken
     └─ RequestHandler.handle(...) attaches token access
        └─ Endpoint never accesses _csrf
           └─ May skip reading/saving token and avoid creating a session solely for CSRF

GET /account/edit
  └─ CsrfFilter prepares DeferredCsrfToken
     └─ RequestHandler.handle(...)
        └─ View reads _csrf.token
           └─ Repository loads token; if absent, generates and saves it

POST /account/email
  └─ CsrfFilter needs expected token to verify
     └─ DeferredCsrfToken is resolved during the check
```

The difference lies in **when** the supplier is invoked, not in removing the repository from the flow. If you write a custom handler and call `csrfToken.get()` immediately inside `handle(...)`, you **force the token to load** on every request passing through that handler. That can be a deliberate choice for an SPA expecting a CSRF cookie after a GET, though it may increase store lookups or create unnecessary sessions on read-only routes.

| Request Handler Design | When Might You Need It? | Consequence |
| --- | --- | --- |
| Lazy token placement on request | Web MVC rendering forms when needed, endpoints unrelated to tokens | Reduces unnecessary session/cookie operations |
| Eagerly calling `csrfToken.get()` | SPA expecting `XSRF-TOKEN` issued on bootstrap responses | May cause repository to generate/emit tokens earlier |
| Reading token only via `GET /csrf` endpoint | Frontend performs an explicit token fetch before POST | Easier control over when tokens are fetched/refreshed |

Never assume calling `GET /` guarantees the browser receives an `XSRF-TOKEN` cookie: if neither the request handler nor the controller accesses the token, lazy loading may not have created it yet.

## 8. Why Do Cookie-Reading SPAs Usually Send Raw Tokens?

A JavaScript application might use `CookieCsrfTokenRepository`:

```text
Server response: Set-Cookie: XSRF-TOKEN=T
JavaScript reads cookie: XSRF-TOKEN=T
JavaScript sends POST: X-XSRF-TOKEN: T
```

The `T` value in the cookie is normally the **raw token**. If `CsrfTokenRequestHandler` is an XOR handler treating every received token as a masked value, it cannot decode `T` in the expected format; the request may return `403` even when cookie and header show the exact same string.

This is a **request token resolution issue**, not necessarily the repository generating an invalid token.

| Source of Submitted Token | Typical Representation | Suitable Handler |
| --- | --- | --- |
| Hidden `_csrf` form field exposed by `XorCsrfTokenRequestAttributeHandler` | Masked token | XOR resolver |
| `X-XSRF-TOKEN` header read directly from `XSRF-TOKEN` cookie | Raw token | Plain resolver |
| Header carrying token from an API returning masked `_csrf` object | Masked token | XOR resolver or handler matching that API |

To support both forms and SPAs, you can **keep XOR when exposing the token on the request**, while choosing the resolver based on how the client sent it back. That is the rationale behind `SpaCsrfTokenRequestHandler` below.

## 9. Complete Example: Request Handler for Both Forms and SPAs

This example uses Spring Security Servlet 6.1+ APIs (typically with Java 17 / Spring Boot 3.x). `CookieCsrfTokenRepository` emits the token in the `XSRF-TOKEN` cookie; MVC forms use masked tokens, while JavaScript sends the raw token via `X-XSRF-TOKEN`.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();
    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {

        // Still expose masked token for forms using the request attribute.
        xor.handle(request, response, csrfToken);

        // Deliberate: force token load so the CSRF cookie is issued for the SPA.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {

        String headerValue =
            request.getHeader(csrfToken.getHeaderName());

        CsrfTokenRequestHandler resolver = StringUtils.hasText(headerValue)
            ? plain
            : xor;

        return resolver.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Wiring the handler into `SecurityFilterChain`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        repository.setCookieCustomizer(cookie -> cookie
            .path("/")
            .sameSite("Lax")
            .secure(true));

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/csrf", "/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(
                    new SpaCsrfTokenRequestHandler()));

        return http.build();
    }
}
```

`secure(true)` in this example assumes deployment over **HTTPS**. In plain HTTP development environments, configure cookies appropriately so real browsers will send them back. `withHttpOnlyFalse()` is chosen because the SPA needs JavaScript to read **the CSRF cookie**; it is never a reason to disable `HttpOnly` on login cookies.

Why choose the resolver by header presence? The SPA sends the raw token from the cookie in a header; standard forms send a masked token in `_csrf`. When the request carries the configured header name, the code resolves a raw token; otherwise it uses XOR for forms. This is an **interaction convention** between frontend and server, not a universal rule followed by every client in the world.

Do not use this pattern if the client sends a masked token in the header while the handler treats headers as raw, or if your application already follows a different handler strategy. Determine how tokens are issued and in what format they are returned before choosing.

### Cookie Name Does Not Imply Header Name

With `CookieCsrfTokenRepository`, the usual names are:

```http
Set-Cookie: XSRF-TOKEN=<raw-token>; Path=/; ...

POST /api/profile HTTP/1.1
Cookie: XSRF-TOKEN=<raw-token>; ...
X-XSRF-TOKEN: <raw-token>
```

`CookieCsrfTokenRepository` reads the **cookie**; the handler reads the **header**. Even though both values match in the SPA pattern, the browser sending the cookie automatically does not mean the browser creates the header automatically. JavaScript or a frontend library must explicitly attach the appropriate header.

## 10. Token Bootstrap Endpoint and JavaScript Submission

In a same-origin SPA, a GET endpoint can explicitly request the token so the cookie is issued when needed:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfController {

    @GetMapping("/csrf")
    ResponseEntity<Void> bootstrap(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        csrfToken.getToken();
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

With the repository/handler configured in section 9, when no token cookie exists yet, accessing the token triggers generating and issuing the appropriate cookie. Do not expect **every `GET /csrf` response to contain a fresh `Set-Cookie`** once the browser already holds a valid token.

Same-origin JavaScript:

```javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const cookie = document.cookie
    .split("; ")
    .find((part) => part.startsWith(prefix));

  return cookie
    ? decodeURIComponent(cookie.slice(prefix.length))
    : null;
}

async function updateProfile(displayName) {
  const csrfResponse = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!csrfResponse.ok) {
    throw new Error("Could not fetch CSRF token");
  }

  const rawToken = readCookie("XSRF-TOKEN");
  if (!rawToken) {
    throw new Error("Missing XSRF-TOKEN cookie");
  }

  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": rawToken
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error(`Update failed: HTTP ${response.status}`);
  }
  return response;
}
```

This example assumes an `/api/profile` endpoint accepting JSON and an authorized caller. The frontend must preserve cookies under browser policies; `HttpOnly`, `Path`, `Domain`, `Secure`, and `SameSite` can all affect cookie reading or sending. If the frontend runs on a **different origin** from the API, frontend `document.cookie` generally **cannot read the API's host-only cookies**, requiring a different token delivery channel plus proper CORS/credentials configuration.

### What If Using `HttpSessionCsrfTokenRepository` and Issuing Tokens via JSON?

An SPA can use a session-backed repository without having JavaScript read a CSRF cookie. A controller exposes the value from the request handler:

```java
@GetMapping("/csrf-token")
CsrfInfo getCsrf(@RequestAttribute("_csrf") CsrfToken csrfToken) {
    return new CsrfInfo(
        csrfToken.getHeaderName(),
        csrfToken.getToken());
}

record CsrfInfo(String headerName, String token) {}
```

This is a **code snippet placed inside a `@RestController`** with the corresponding `CsrfToken`, `GetMapping`, and `RequestAttribute` imports. If the handler exposes a masked token, the JSON contains a **masked token**, and the client must send that exact representation in the header/parameter the handler knows how to resolve. Protect the token-issuing endpoint and prevent accidental caching of responses containing user-bound data. `Cache-Control: no-store` and strict CORS policies are measures worth applying.

## 11. Bidirectional Unit Tests for the Request Handler

To tell whether an issue lies in the handler or the repository, test separately that **the handler exposes the right value** and **reads back the right representation**. The tests below use `DefaultCsrfToken` to mock a token already supplied by a repository, needing no Servlet container or security chain.

### Testing Plain Handler Reading Header and Form Parameter

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class PlainCsrfHandlerTest {

    @Test
    void handlePublishesTokenAndResolveReadsSubmittedValue() {
        CsrfToken original = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "a-raw-test-token");
        var handler = new CsrfTokenRequestAttributeHandler();
        var get = new MockHttpServletRequest("GET", "/form");

        handler.handle(
            get, new MockHttpServletResponse(), () -> original);

        CsrfToken exposed =
            (CsrfToken) get.getAttribute("_csrf");
        assertNotNull(exposed);
        assertEquals(original.getToken(), exposed.getToken());

        var submittedForm =
            new MockHttpServletRequest("POST", "/form");
        submittedForm.addParameter("_csrf", original.getToken());
        assertEquals(
            original.getToken(),
            handler.resolveCsrfTokenValue(submittedForm, original));

        var submittedHeader =
            new MockHttpServletRequest("POST", "/api/save");
        submittedHeader.addHeader(
            original.getHeaderName(), original.getToken());
        assertEquals(
            original.getToken(),
            handler.resolveCsrfTokenValue(submittedHeader, original));
    }
}
```

If you want to verify **header vs. parameter precedence** in the handler, add a case where a request includes both with different values and observe which value is resolved. Always check the behavior of the handler in use, as a custom handler may follow its own rules.

### Testing the SPA Handler with Raw Header and Masked Form

This test assumes you have already created `SpaCsrfTokenRequestHandler` from section 9:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class SpaCsrfHandlerTest {

    @Test
    void resolvesRawHeaderAndMaskedForm() {
        CsrfToken original = new DefaultCsrfToken(
            "X-XSRF-TOKEN", "_csrf", "the-stored-raw-token");

        var handler = new SpaCsrfTokenRequestHandler();
        var get = new MockHttpServletRequest("GET", "/form");
        handler.handle(
            get, new MockHttpServletResponse(), () -> original);

        CsrfToken exposed =
            (CsrfToken) get.getAttribute("_csrf");
        String maskedValue = exposed.getToken();
        assertNotEquals(original.getToken(), maskedValue);

        var headerRequest =
            new MockHttpServletRequest("POST", "/api/profile");
        headerRequest.addHeader("X-XSRF-TOKEN", original.getToken());
        assertEquals(original.getToken(),
            handler.resolveCsrfTokenValue(headerRequest, original));

        var formRequest =
            new MockHttpServletRequest("POST", "/account/email");
        formRequest.addParameter("_csrf", maskedValue);
        assertEquals(original.getToken(),
            handler.resolveCsrfTokenValue(formRequest, original));
    }
}
```

When a test accepts raw tokens but rejects masked forms (or vice versa), inspect the corresponding **resolver branch**. These tests only verify how **request values are interpreted**; they do not yet prove `CsrfFilter` applies the matcher or returns the expected status.

## 12. Integration Testing `CsrfFilter` Cookie–Header Flow with MockMvc

In an application using the handler from section 9, you can verify the full `GET /csrf` → `POST /api/profile` flow with Spring Boot and `spring-security-test`.

Sample controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @PostMapping("/api/profile")
    ResponseEntity<Void> updateProfile() {
        return ResponseEntity.noContent().build();
    }
}
```

Illustrative test:

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CsrfRequestHandlerIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void acceptsRawHeaderButRejectsMissingOrWrongToken()
            throws Exception {

        MvcResult bootstrap = mvc.perform(get("/csrf"))
            .andExpect(status().isNoContent())
            .andReturn();

        String setCookie = bootstrap.getResponse()
            .getHeader("Set-Cookie");
        assertNotNull(setCookie);
        assertTrue(setCookie.startsWith("XSRF-TOKEN="));

        String raw = setCookie.split(";", 2)[0]
            .substring("XSRF-TOKEN=".length());
        Cookie csrfCookie = new Cookie("XSRF-TOKEN", raw);

        // Has CSRF cookie but lacks token in header/form.
        mvc.perform(post("/api/profile").cookie(csrfCookie))
            .andExpect(status().isForbidden());

        // Has header but with the wrong value.
        mvc.perform(post("/api/profile")
                .cookie(csrfCookie)
                .header("X-XSRF-TOKEN", "wrong-token"))
            .andExpect(status().isForbidden());

        // Raw header matches cookie and handler reads raw header.
        mvc.perform(post("/api/profile")
                .cookie(csrfCookie)
                .header("X-XSRF-TOKEN", raw))
            .andExpect(status().isNoContent());
    }
}
```

This example assumes the security chain uses `CookieCsrfTokenRepository` and `SpaCsrfTokenRequestHandler`, `/csrf` returns `204`, `/api/profile` exists and returns `204`, and the mock user has access permissions. In real systems, adjust expected statuses to fit your controller and authorization rules. If custom cookie encoding is used, parse `Set-Cookie` in the test accordingly.

`MockMvc` simulates Servlet requests and responses; it **does not fully simulate** browser rules for `SameSite`, `Secure`, cross-origin cookies, or preflight. You must verify those aspects using real browsers or HTTP clients when deploying.

### How Does Testing with `spring-security-test`'s `csrf()` Differ?

`SecurityMockMvcRequestPostProcessors.csrf()` is a convenient helper:

```java
mockMvc.perform(post("/api/profile").with(csrf()));
mockMvc.perform(post("/api/profile")
    .with(csrf().useInvalidToken()));
```

It helps test requests with a valid or invalid token at the security filter layer. However, a passing `.with(csrf())` test **does not by itself prove** that a response issued the `XSRF-TOKEN` cookie or that JavaScript copied it accurately into `X-XSRF-TOKEN`. When troubleshooting request handler issues, test token representations and real round trips separately.

## 13. Why Do You Still Get `403` When a Token Was Sent?

A CSRF failure can originate at very different steps:

| Symptom | Suspect Area | How to Check |
| --- | --- | --- |
| View accessing `_csrf` sees `null` | Request bypassed CSRF chain or custom handler doesn't expose `_csrf` | Active chain, handler, and request attribute name |
| `GET /form` has token yet `POST` lacks `_csrf` | Form omitted input or JavaScript didn't send header | Rendered HTML and request body/headers |
| `GET /csrf` has no `Set-Cookie` | Token still deferred, cookie already present, or wrong cookie attributes | Does endpoint call `getToken()`? Check Network panel |
| `X-XSRF-TOKEN` matches cookie yet `POST` returns `403` | XOR handler attempting to decode a raw token | Inspect `resolveCsrfTokenValue` and SPA config |
| Form submits masked token yet still gets `403` | Plain handler reading masked value as raw | Inspect how handler exposes and decodes tokens |
| `POST` carries token from an older session | Token cleared or session expired after login/logout | Token lifecycle, current session/cookie |
| Header fails to arrive cross-origin | CORS preflight rejects custom header or credentials disallowed | `OPTIONS` response, allowed headers/origins policy |
| `POST /login` has `permitAll()` yet gets `403` | `CsrfFilter` checks before authorization | Token in login form, chain containing `CsrfFilter` |
| Valid CSRF token, yet `POST` still gets `403` | Authentication/authorization or another filter | Stack trace and filter raising the exception |

An effective diagnostic workflow:

1. **Identify the URL, method, and selected security chain.** Multiple `SecurityFilterChain` beans can have different repositories or request handlers.
2. **Identify where the token is stored**: `HttpSessionCsrfTokenRepository`, `CookieCsrfTokenRepository`, or a custom repository.
3. **Identify how the token is exposed**: `_csrf` request attribute, hidden input, JSON, response header, or cookie.
4. **Identify how the client sends it back**: `_csrf` form parameter, `X-CSRF-TOKEN`, or `X-XSRF-TOKEN`. Names must match token metadata.
5. **Distinguish masked vs. raw tokens** and which resolver `resolveCsrfTokenValue` invokes.
6. **Check sessions/cookies and login/logout** if older tokens stop matching.
7. **Pinpoint the blocking filter**: `CsrfFilter` may throw `MissingCsrfTokenException` or `InvalidCsrfTokenException`; other layers can also return `403`.

Temporary logging can be enabled in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

The goal of logging is to identify **which filter rejected the request and the general reason**, never to print secret tokens or real session IDs into logs. Avoid overly broad trace logging in production.

## 14. Security Boundaries with CORS, CSP, XSS, and Sessions

The request handler does not replace other HTTP defense mechanisms. Alongside understanding how tokens are exposed and returned, consider:

| Mechanism | Relationship with Request Handler |
| --- | --- |
| **CORS** | Defines which JavaScript origins may interact cross-origin. Custom CSRF headers can trigger preflight; CORS does not replace CSRF tokens. |
| **CSP and XSS defenses** | Malicious scripts running in the same origin can read or use tokens with page privileges. CSRF tokens do not prevent XSS. |
| **Security headers** | Help reduce browser-side risks; do not replace CSRF verification. |
| **HTTPS, HSTS** | Help protect the transport channel and limit token/cookie leakage when properly deployed. |
| **Cookie `HttpOnly`, `Secure`, `SameSite`** | Govern whether JS can read cookies or whether browsers send them; distinguish CSRF cookies from login cookies. |
| **HTTP firewall** | Can reject malformed requests before deeper processing; does not decode or verify CSRF tokens for the handler. |
| **Session management** | Session-backed tokens must account for timeouts, login/logout, invalidation, and multi-node deployments. |

Specifically for `CookieCsrfTokenRepository`, having the frontend read the cookie via `document.cookie` requires the CSRF cookie to be readable by JavaScript. This **does not require** stripping `HttpOnly` from authentication session cookies. Be cautious when widening `Domain` on the CSRF cookie to untrusted subdomains, because double-submit cookie patterns are also exposed to cookie injection risks.

For WebFlux/Reactive, `ServerCsrfTokenRequestHandler` and `CsrfWebFilter` use Reactive types and pipelines different from Servlet. Do not copy `HttpServletRequest`/`HttpServletResponse` code directly into `ServerHttpSecurity`; apply only the conceptual ideas of bidirectional token handling, masked/raw representations, and deferred tokens when designing for WebFlux.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "The repository automatically inserts the token into HTML forms" | The request handler exposes the token; the view/framework handles form rendering |
| "`_csrf` is always a token string" | It is normally a `CsrfToken` request attribute holding token, parameter name, and header name |
| "`handle()` always creates a token and session" | The handler receives `Supplier<CsrfToken>`; tokens can be loaded lazily |
| "`resolveCsrfTokenValue()` returns 403 itself" | The handler resolves the client value; `CsrfFilter` verifies and blocks |
| "A masked token differing from the session token means a bug" | Masking is intentional; the handler decodes it when appropriate |
| "`XSRF-TOKEN` cookie matching the header guarantees validity" | The handler may expect a masked token; cookie settings and security policies also matter |
| "Switching to the plain handler is always a good fix" | May expose raw tokens in compressed HTML; weigh BREACH risks |
| "`permitAll()` bypasses CSRF" | Authorization rules do not waive CSRF requirements |
| "CORS allows the origin so CSRF isn't needed" | CORS and CSRF address different threats |

## 16. Self-Check Exercises

1. In `CsrfTokenRequestHandler`, which two directions of information flow do `handle(...)` and `resolveCsrfTokenValue(...)` handle?
2. Why does `Supplier<CsrfToken>` help an application avoid creating unnecessary sessions on certain `GET` requests?
3. Distinguish the responsibilities of the repository, the handler, and `CsrfFilter` when a `POST` request contains an invalid `_csrf`.
4. If a form uses `XorCsrfTokenRequestAttributeHandler`, why can `_csrf.token` in HTML change on every page load while the raw token stays the same?
5. Why can an SPA using `CookieCsrfTokenRepository` get `403` even when `X-XSRF-TOKEN` equals the `XSRF-TOKEN` cookie value?
6. In `SpaCsrfTokenRequestHandler`, why is the plain resolver chosen when the header is present while the XOR resolver is used for form parameters?
7. When should you eagerly call `csrfToken.get()`, and when should you keep lazy loading?
8. Why is a `.with(csrf())` test insufficient to prove an SPA's cookie–header mechanism works?
9. If a controller receiving `@RequestAttribute("_csrf")` gets `null`, which chain and handler should you inspect first?
10. If the token is valid yet `POST` still returns `403`, how do you locate the exact filter responsible?

**Remember:** `CsrfTokenRequestHandler` is **the bidirectional bridge for CSRF tokens in Servlet**: `handle(...)` exposes the token to the request/view, while `resolveCsrfTokenValue(...)` resolves the client-sent token so `CsrfFilter` can compare it against the expected token. Understanding the difference between **the raw token in the repository**, **the masked token when exposed**, and **how the client returns the token** is the key to implementing forms/SPAs correctly, testing accurately, and diagnosing HTTP 403 errors.
