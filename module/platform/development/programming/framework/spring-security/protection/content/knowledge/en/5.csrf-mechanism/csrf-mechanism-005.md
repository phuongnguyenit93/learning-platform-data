# Storing the Expected Value and Resolving the Client-Submitted Value for Comparison

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Distinguish the server-side **expected CSRF token** from the **submitted CSRF token** sent by the client in an HTTP request.
- Describe the workflow of generating, storing, loading, issuing, and verifying tokens—especially looking up **the exact session or trusted context**.
- Explain why an automatically sent authentication cookie is insufficient to prove that a request originated from a legitimate UI flow.
- Analyze storage locations for expected values: `HttpSession`, `WebSession`, cookie tokens, and custom stores; identify differences between synchronizer tokens and double-submit cookies.
- Show how submitted values are obtained via **form parameters** or **HTTP headers**, distinguishing raw tokens from masked/XOR representations in modern Spring Security configurations.
- Configure and test the CSRF verification path on **Servlet** and **Reactive/WebFlux**, covering valid requests, missing tokens, invalid tokens, and tokens from another session.
- Diagnose CSRF-related `403 Forbidden` responses without confusing them with authentication, authorization, or CORS errors.

## 1. The Problem: Two Distinct Information Sources in One Request

In applications using cookies/sessions, the browser can automatically attach authentication cookies to requests targeting the matching server. If an external page triggers a form POST and browser policies allow the cookie to travel along, the server can identify the logged-in user even though that user did not actively initiate the operation.

Example:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=attacker@example.test
~~~

The request carries a valid session A. That **does not prove** user A opened the application's email-change form and actively submitted it.

A token-based CSRF defense adds a verification step:

- **Expected value:** The value trusted by the server because the server generated and stored it, or can cryptographically verify it against the appropriate context.
- **Submitted/actual value:** The value appearing in the **form field or header** of the protected request.
- **Comparison result:** The server lets the request pass the CSRF layer only when the submitted token is **valid for the expected value and current context**.

A POST carrying a valid session cookie yet **lacking a valid submitted CSRF token** must be rejected if the endpoint falls within CSRF protection scope.

> **Principle:** Authentication answers "Which user/session is this request tied to?". A CSRF token additionally answers "Does this state-changing request carry proof matching the context issued by the application?".

Within the **SPRING_SECURITY_HTTP_PROTECTION** module, verifying the *expected/submitted* pair is the foundation of the CSRF defense layer, operating alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session management across both **Servlet** and **Reactive**.

## 2. Agreed Terminology

| Term | Meaning | Example |
|---|---|---|
| **Authentication/session credential** | Authentication proof the browser can send automatically | `JSESSIONID`, `SESSION` cookie, or an auth token inside a cookie |
| **Expected CSRF token** | Token the server creates/stores or can verify against a trusted context | Value inside `HttpSession` or `WebSession` |
| **Submitted CSRF token** | Token submitted by a form or client with a state-changing request | `_csrf` parameter or `X-CSRF-TOKEN` header |
| **Token repository** | Component that generates, stores, and loads expected tokens | `HttpSessionCsrfTokenRepository`, `WebSessionServerCsrfTokenRepository` |
| **Request handler** | Component that exposes the token to the request context and resolves what the client actually submitted | `CsrfTokenRequestHandler`, corresponding WebFlux mechanism |
| **CSRF filter/web filter** | Component deciding which requests need tokens, looking up values, and validating | `CsrfFilter`, `CsrfWebFilter` |
| **Masked token** | Token representation randomized to prevent leakage via side channels such as response compression | XOR value rendered in HTML |
| **Raw token** | Canonical token stored/verified by the repository | May differ from the masked string rendered in HTML |

**Critical distinction:** An expected value is **not synonymous** with a string the client self-declares as "trusted". If the server pulls both values from the same request without an independent verification source, an attacker can attempt to control both.

## 3. General Processing Flow

### 3.1. When a Legitimate Page Needs a CSRF Token

1. The browser sends a request to the application, such as `GET /profile/edit`.
2. The server identifies the request's context, typically an HTTP session/`WebSession`.
3. The repository checks whether that context already holds an expected token.
4. If absent and a token is needed, the repository generates an unpredictable token and persists it in the appropriate store.
5. The server provides a token representation to the legitimate page via a hidden field, meta tag, appropriate response, or channel readable only by a same-origin client.
6. The browser renders the form or application code retains the value to send on the next request.

Example HTML after server rendering:

~~~html
<form method="post" action="/profile/email">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Update</button>
</form>
~~~

`SERVER_ISSUED_TOKEN` is only an illustrative symbol. In a real application, the value must be supplied by Spring Security according to the configured repository/handler.

### 3.2. When the Client Sends a State-Changing Request

The browser sends the authentication session via cookie while the **legitimate form** sends the token via the `_csrf` field:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=alice-new@example.test&_csrf=SESSION_A_TOKEN
~~~

The server executes equivalent logic:

~~~text
POST Request
  1. Determine whether the request requires CSRF checking.
  2. Load the expected token from the repository for the request's context.
  3. Read the submitted token from a form parameter or header.
  4. Decode/normalize the submitted token representation if required by the handler.
  5. If expected is missing, submitted is missing, or invalid: reject.
  6. If the token is valid: continue down the security and business chain.
~~~

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as CSRF filter
    participant R as Token repository
    participant A as Controller/handler

    U->>B: Open form
    B->>S: GET /profile/edit
    S->>R: Load or generate expected token when needed
    R-->>S: Token for current session
    S-->>B: Return HTML containing submittable token
    U->>B: Submit form
    B->>S: POST + session cookie + submitted token
    S->>R: Load expected token for request's session
    R-->>S: Expected token
    S->>S: Resolve/decode submitted token and compare
    alt Missing/invalid/mismatched
        S-->>B: Reject, usually 403
    else Valid token
        S->>A: Forward request to next step
        A-->>B: Result after auth, authorization, and validation
    end
~~~

In frameworks with **deferred tokens**, token creation/loading may be postponed until the token is actually needed, such as when rendering a form or validating a POST. The diagram illustrates the logical flow and does not imply every GET creates a new session.

## 4. Where Is the Expected Value Stored?

### 4.1. Synchronizer Token Stored per Session on the Server

A common strategy creates a random token and stores it in a server-managed session:

~~~text
Session store
+-------------------------------------------------------+
| Session A                                             |
|   principal = alice                                   |
|   expectedCsrfToken = random-value-A                  |
|                                                       |
| Session B                                             |
|   principal = bob                                     |
|   expectedCsrfToken = random-value-B                  |
+-------------------------------------------------------+
~~~

When a POST carries session A's cookie, the server must look up **expected token A**. If the request carries token B, it must be rejected even though token B was genuinely issued by the application to Bob.

| Request | Expected Token Looked Up by Server | Submitted Token | CSRF Outcome |
|---|---|---|---|
| Session A cookie | A | A | Passes check |
| Session A cookie | A | B | Rejected |
| Session B cookie | B | A | Rejected |
| Session A cookie | A | None | Rejected |
| Session A cookie | No token due to expired session | Old token A | Must not be accepted as a valid token for the old session |

In Spring Security:

- **Servlet:** `HttpSessionCsrfTokenRepository` stores tokens in `HttpSession`.
- **Reactive/WebFlux:** `WebSessionServerCsrfTokenRepository` stores tokens in `WebSession`.

This is the most direct interpretation of **expected value**: the server holds the verification reference; the client submits another value for comparison.

### 4.2. Cookie Token: Repository Reads Expected from a Cookie

Some SPAs require same-origin JavaScript to read a CSRF token from a cookie and send it via a header. Spring Security provides:

- **Servlet:** `CookieCsrfTokenRepository`;
- **Reactive:** `CookieServerCsrfTokenRepository`.

In the simple cookie-token model, the repository reads the **value from the request's CSRF cookie** as the expected token; the request handler reads the **value from the header/form** as the submitted token. Both copies must match.

~~~http
Cookie: JSESSIONID=SESSION_A; XSRF-TOKEN=csrf-cookie-value
X-XSRF-TOKEN: csrf-cookie-value
~~~

**Security difference:** The expected value comes from a cookie sent by the browser, so if an attacker can **inject or control the CSRF cookie** (for example via a subdomain or cookie scope), merely comparing both copies may be insufficient. The **signed double-submit** variant requires dedicated HMAC/session-binding verification; standard `CookieCsrfTokenRepository` **does not automatically turn the token into a session-bound HMAC token**.

The question "Where does expected come from?" must be answered before analyzing "How are tokens compared?". Seeing a cookie and a header share the same string **does not prove** comprehensive protection.

### 4.3. Custom Repositories and Signed Tokens

A system may use a shared token store or tokens signed with a server-side secret key. In that case:

- The expected token may be retrieved by session key from a trusted store.
- Or the server verifies the integrity and session binding of a signed token without storing a per-token copy in the session.

This is a specialized design requiring cryptographic verification, key lifecycles, cookie handling, and clear tests. Never swap repositories just to bypass a `403`, because the error may stem from the client not receiving the right token.

### 4.4. Manage Tokens per Session, Not Merely per Account

Two browsers can log into the same account while holding **two separate sessions**. A token from session A must not be accepted under session B simply because both share username `alice`. When a session is invalidated, old tokens must not automatically remain valid for a new session.

With per-session tokens, multiple tabs sharing **the same session** can use the same canonical token. With a per-request token rotation policy, you must handle multiple tabs, the Back button, and concurrent requests; do not confuse that variant with **masking**, which only varies the rendered string.

## 5. Receiving Client-Submitted Values over HTTP

### 5.1. Form Parameter

Traditional HTML forms can include a hidden field:

~~~html
<form method="post" action="/settings">
  <input type="hidden" name="_csrf" value="ACTUAL_TOKEN">
  <input type="text" name="displayName">
  <button type="submit">Save</button>
</form>
~~~

When submitted as `application/x-www-form-urlencoded`, the body normally carries `_csrf` alongside business fields.

In Spring Security Servlet, `CsrfToken` exposes the parameter name (`getParameterName()`), header name (`getHeaderName()`), and token representation (`getToken()`). Use these framework-provided values rather than hardcoding when the application may customize names.

**Never send CSRF tokens in query strings** like `/settings?_csrf=...`: URLs can end up in browser history, logs, error reports, or `Referer` headers of related requests.

### 5.2. HTTP Header in JavaScript Requests

An SPA can read the token from server-rendered HTML:

~~~html
<meta name="_csrf" content="ACTUAL_TOKEN">
<meta name="_csrf_header" content="X-CSRF-TOKEN">
~~~

And then send it in a request:

~~~javascript
const token = document.querySelector('meta[name="_csrf"]').content;
const headerName = document.querySelector('meta[name="_csrf_header"]').content;

const response = await fetch("/api/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [headerName]: token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Alice" })
});

if (!response.ok) {
  throw new Error("Failed to save profile: HTTP " + response.status);
}
~~~

In this example, both meta tags **must be rendered with real token and header name values** from the application, such as with Thymeleaf reading `_csrf.token` and `_csrf.headerName`. The browser may automatically send authentication cookies, while **legitimate JavaScript actively adds the CSRF header**.

If the frontend and API have different origins, inspect `credentials`, CORS, cookies, and `SameSite` separately. CORS does not replace server-side CSRF verification; certain cross-site forms can still send requests even without permission to read responses.

### 5.3. Libraries Automatically Attaching Headers from CSRF Cookies

Some HTTP clients are configured to read the `XSRF-TOKEN` cookie and set the `X-XSRF-TOKEN` header. That only works properly if:

1. The token cookie is issued within a scope readable by the client.
2. The token cookie is not `HttpOnly` if JavaScript must read it via `document.cookie`.
3. The header name matches the server's repository/request handler.
4. The client actually sends the header on protected requests.
5. The server compares the token under an appropriate security policy; with signed double-submit, it must also check the signature and session.

Never assume a header was attached solely based on a framework or client name. Inspect **actual requests** in DevTools.

### 5.4. How Do Cookies and Headers Differ in Security Terms?

| Transport Path | Who Controls It? | Consequence |
|---|---|---|
| `Cookie: JSESSIONID=...` | Browser attaches automatically when cookie policy permits | Does not prove the request was created by a legitimate page |
| `Cookie: XSRF-TOKEN=...` | Browser attaches automatically when cookie policy permits | Alone does not serve as an independent submitted token |
| Body `_csrf=...` | Form/page places value into request body | External pages ordinarily do not know valid values from the target page |
| Header `X-CSRF-TOKEN: ...` | Client code explicitly sets the header | Simple HTML forms cannot attach arbitrary custom headers |

Custom headers can add friction against cross-origin JavaScript requests via preflight/CORS, yet **this does not allow the server to skip verifying the submitted token**.

## 6. Comparing the Right Values: "Equality" Is Not the Whole Story

In a per-session token flow, the basic verification rule is:

~~~text
if request requires CSRF verification:
    expected = repository.loadToken(trustedRequestContext)
    submitted = handler.resolveSubmittedToken(request, expected)

    if expected is absent:
        reject
    if submitted is absent:
        reject
    if submitted is invalid against expected:
        reject
    otherwise:
        pass CSRF step
~~~

When writing custom logic, secret comparisons should avoid unnecessary timing leaks; with Spring Security, rely on verification performed by the framework's filters and handlers. Do not treat the mere presence of a `_csrf` parameter as sufficient.

### 6.1. Submitted Tokens Must Match the Session

Suppose:

~~~text
session A --> expected A
session B --> expected B
~~~

An attacker can open the application themselves and obtain token B from **their own session**. If the server accepts token B alongside authentication cookie A, the system has lost session binding. Testing this matters more than merely sending a random bogus string.

### 6.2. Raw Tokens vs. XOR/Masked Tokens on Render

In many modern Spring Security Servlet configurations, `XorCsrfTokenRequestAttributeHandler` mitigates response-compression side-channel leaks (BREACH) by **masking the token before rendering into HTML**.

You can picture it as:

~~~text
expected raw token in repository = R
form render 1 = mask(R, random1) = M1
form render 2 = mask(R, random2) = M2

M1 can differ from M2 even though R stays constant.
On POST: submitted M1 -> handler unmasks -> R -> compared against expected R.
~~~

Therefore, **do not take the masked string from HTML and compare it verbatim against the raw token in the session**. Let the request handler decode the submitted token back to the representation verified by the repository.

A common SPA pitfall: the frontend reads the **raw token from a cookie**, while the server uses a default handler **expecting a masked representation** from another source. The result is `403` even though visually the values look "right". On Servlet, you can design a handler that distinguishes masked form tokens from raw headers for SPAs; configure this intentionally rather than disabling CSRF to avoid errors.

### 6.3. Do Not Confuse Signed Tokens with Masked Tokens

| Property | Masking/XOR Token | Signed/HMAC Token |
|---|---|---|
| Primary goal | Obfuscate token representation when writing responses | Prove the token was signed by a server holding a secret key |
| Can make the displayed token string vary? | Yes, even while the canonical token stays unchanged | Yes, when issuing a new nonce/token |
| Automatically binds token to session? | **No**; still needs repository/verification context | Only if the HMAC **includes a trusted session binding** |
| Replaces storing expected token? | No | Possibly, if full stateless verification is designed |

Masking is a **representation layer**; signed double-submit is a **token integrity and origin verification design**. Both address different problems.

## 7. Spring Security Servlet: Storing and Comparing Tokens

### 7.1. Components Along the Request Path

In Spring Security Servlet, the relevant chain of components includes:

- `CsrfFilter` determines which requests require CSRF and orchestrates validation.
- `CsrfTokenRepository` provides token generation, persistence, and loading.
- `HttpSessionCsrfTokenRepository` stores expected tokens in `HttpSession`.
- `CsrfTokenRequestHandler` creates/exposes the token as a request attribute and resolves the submitted token from the HTTP request.
- `CsrfToken` carries the header name, parameter name, and token value per Spring Security's contract.

An illustrative configuration for session-based web apps:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                // Store the expected token in the current HttpSession.
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()));

        return http.build();
    }
}
~~~

In standard web configurations, CSRF is enabled by default; the snippet above simply **makes the session-backed repository explicit**. If an application has no session and relies solely on client-attached bearer headers, assess each endpoint's threat model before deciding protection scope.

### 7.2. Rendering the Token in an MVC/Thymeleaf Form

When Spring Security exposes `_csrf` on the request, templates can read exact parameter/token names:

~~~html
<!-- template: profile/edit.html -->
<form method="post" action="/profile/email">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Update</button>
</form>
~~~

In Spring MVC + Thymeleaf environments, form integrations such as `th:action` can **automatically insert a CSRF hidden field**. Inspect the resulting HTML to avoid adding duplicate unnecessary tokens; the example uses a static `action` to explicitly illustrate the submitted token field.

Once HTML is rendered, the server verifies the token on form POST; business controllers do not need to manually read `_csrf` to compare it against the session.

### 7.3. Why Use Headers When Sending JSON?

JSON endpoints typically do not read a `_csrf` hidden field from a JSON body like a form parameter. Clients should place the token in the **header** accepted by Spring Security:

~~~http
POST /api/preferences HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json
X-CSRF-TOKEN: PROPERLY_FORMATTED_TOKEN

{"theme":"dark"}
~~~

Default header names across repositories may be `X-CSRF-TOKEN` or `X-XSRF-TOKEN`; obtain this from `CsrfToken.getHeaderName()` or your active repository configuration. `PROPERLY_FORMATTED_TOKEN` must match the request handler, either raw or masked depending on the setup.

**Do not embed a `"_csrf"` field inside JSON and assume `CsrfFilter` will find it.** With default handlers, sending the token in the right header is usually the cleanest approach for JSON APIs.

### 7.4. Which Requests Are Compared?

Under typical default CSRF configuration, methods considered safe (`GET`, `HEAD`, `OPTIONS`, `TRACE`) do not require a CSRF token; methods such as `POST`, `PUT`, `PATCH`, and `DELETE` normally require one.

Consequence: a `GET /account/delete` endpoint that actually deletes data is **flawed design**. Move state-changing actions to an appropriate method and protect them rather than expecting CSRF filters to block GETs.

Applications can scope CSRF protection using matchers; verify that paths actually run through the intended `SecurityFilterChain`, especially when multiple chains exist.

## 8. Spring Security Reactive/WebFlux: Expected and Submitted in Reactive Flows

In WebFlux, the concepts remain the same while the APIs are reactive:

- `CsrfWebFilter` guards requests requiring protection.
- `ServerCsrfTokenRepository` handles storing/loading/generating tokens per `ServerWebExchange`.
- `WebSessionServerCsrfTokenRepository` binds tokens to the reactive session.
- Tokens can be exposed as `Mono<CsrfToken>` and loaded/generated only when the reactive stream consumes them.

Example configuration with `WebSession`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveWebSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

A handler returning an HTML view can **resolve the token Mono** and add the token object to the model:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveProfileController {

    @GetMapping("/profile/edit")
    Mono<Rendering> showEdit(ServerWebExchange exchange) {
        Mono<CsrfToken> token = exchange.getAttribute(
                CsrfToken.class.getName());

        return token.map(csrf ->
                Rendering.view("profile/edit")
                    .modelAttribute("_csrf", csrf)
                    .build());
    }
}
~~~

This example assumes the request has traversed `CsrfWebFilter` and the attribute contains `Mono<CsrfToken>` per WebFlux integration. In real systems, verify view-engine integration and request handlers for your Spring Security version. When choosing a cookie repository for SPAs, expected values may be read from the token cookie instead of `WebSession`; cookie-injection and token-representation considerations still apply.

**Differences between the two stacks lie in APIs and async mechanics; protection requirements remain invariant:** retrieve expected values from a trusted server context, resolve submitted values from the request, and validate before executing impactful operations.

## 9. Lifecycle of the Expected Value

### 9.1. Token Does Not Exist Yet

When the repository finds no token for the current session, it may generate a new one if the flow requires token issuance; this behavior depends on request state and **deferred loading**.

For a POST missing a token, the server must never let it pass merely because it generated a new token. A submitted token must still match a valid expected token per policy—never accept a "skip if missing" fallback.

### 9.2. After Login, Logout, or Session Rotation

Some Spring Security setups invalidate old tokens upon authentication/logout so tokens from prior security boundaries do not remain valid. In Servlet, components such as `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` manage this lifecycle.

Common consequences:

- An SPA holds a pre-login token while the expected token was cleared; post-login POSTs return `403`.
- A tab with a form opened before logout/re-login retains an old token; submission must be rejected or prompt the user to reload the form.
- Expired sessions strip old tokens of context; never attach them to a new session and treat them as valid.

The fix is to **issue and use a fresh token** along authentication flows while providing clear UX; never disable CSRF just to silence failing requests.

### 9.3. Multiple Tabs and Multiple Instances

If the canonical token is stored per session, two tabs in the same session can ordinarily submit the same expected token, whereas if an app rotates canonical tokens continuously, one tab can go stale.

In multi-instance deployments, expected tokens in `HttpSession`/`WebSession` must be consistently visible to whichever node handles the POST. Use a shared session store or appropriate routing configuration. Never accept arbitrary submitted tokens when another node cannot see the expected token.

### 9.4. Places Not to Store or Expose Tokens

Never place CSRF tokens in URLs, analytics, full request logs, public telemetry events, or shared response caches. A CSRF token is not a password, yet it is proof used to pass request validation. Protect it from external websites and prevent leakage via XSS.

Authentication cookies should enforce appropriate `Secure`, `HttpOnly`, and `SameSite` flags. For **CSRF** cookies that SPAs must read via `document.cookie`, `HttpOnly` may need to be off; that differs from authentication session cookies and must be evaluated separately.

## 10. Practicing Expected/Submitted Testing

To verify the mechanism actually works, execute requests **through the security filter chain**, rather than invoking controllers directly.

### 10.1. Basic Test Matrix

| Case | Server-Side Expected | Client-Side Submitted | Expected Result |
|---|---|---|---|
| Valid token | Token A for session A | A | Passes CSRF step |
| Missing submitted | Token A | None | Rejected |
| Wrong submitted | Token A | X | Rejected |
| Swapped session | Token A for session A | Token B for session B | Rejected |
| Expired session | No valid expected A left | Old token A | Must not execute operation under session A |
| Read-only GET | Present or absent | None | Does not require token by default |
| Valid token without business permission | Matches | Matches | May pass CSRF, yet still blocked by auth/authorization |
| Masked render token | Raw token R | Masked M valid for R | Passes check after handler unmasks M |

In tests using mock users, requests do not necessarily use browser cookies as in production. Test helpers verify basic filter behavior; to verify **session binding**, add flow tests creating two real sessions and swapping tokens.

### 10.2. Testing Servlet with MockMvc

With a Spring Boot MVC application containing a valid POST endpoint and `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfServletTokenTests {

    @Autowired MockMvc mvc;

    @Test
    void missingSubmittedTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .param("email", "alice@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void wrongSubmittedTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("email", "alice@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenPassesCsrfCheck() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "alice@example.test"))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

The last test assumes the endpoint redirects on success like a classic MVC form. If the endpoint returns JSON/`204` or enforces custom validation/permissions, adjust assertions accordingly. `with(csrf())` is a Spring Security Test helper and **is not a full simulation** of a browser obtaining tokens from HTML.

### 10.3. Testing WebFlux with WebTestClient

With a Reactive app and `spring-security-test`, attach `springSecurity()` to `WebTestClient`, then use `mockUser` and `csrf`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringBootTest
class CsrfReactiveTokenTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void missingTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .bodyValue("email=alice@example.test")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void submittedTokenPassesCsrfLayer() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/profile/email")
            .bodyValue("email=alice@example.test")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
~~~

Here too, the last test assumes the actual WebFlux endpoint redirects when valid. For WebFlux setups with different form parsers/handlers, adjust `Content-Type`, body, and assertions. Test helpers verify CSRF layer wiring, not distributed session stores or custom token signatures.

### 10.4. Testing in a Real Browser

An integrated test sequence distinguishes client issues from server issues:

1. Open the form page; verify whether the GET triggers token issuance and whether the HTML renders a real token.
2. Submit a valid form; confirm in Network tools that the submitted token carries the exact **parameter/header name**.
3. Remove the field/header and resubmit; confirm the operation is not executed.
4. Alter part of the token and resubmit; confirm rejection.
5. Use two independent sessions A/B; try submitting A's token with session B's cookie.
6. Log out/re-login and submit an old form; verify the stale token fails validation.
7. Test cross-site scenarios if assessing attacks: verify whether the cookie is **actually** sent by the browser under `SameSite` and cookie policies.

An HTTP client can attach arbitrary `Cookie` headers; that helps verify server logic yet **does not prove** a victim's browser will send the same cookie in a request from an external website.

## 11. Diagnosing Mismatch Cases

| Symptom | Check First | Resolution |
|---|---|---|
| HTML has form, yet POST returns `403` | Is the hidden `_csrf` field actually present in final HTML? | Embed the real framework token into the form; avoid duplicate/wrongly named fields |
| SPA sends JSON, yet POST `403` | Is the CSRF header present? Does the header name match the repository? | Send the token via the configured header; do not expect the server to read arbitrary JSON fields |
| CSRF cookie exists, yet header is missing | Can the client read the cookie and attach the header? | Check `HttpOnly`, cookie scope, token initialization, and HTTP client/interceptors |
| Header has raw token, yet Spring reports invalid | Does the handler expect a masked token? | Configure a handler supporting raw headers alongside masked forms |
| First POST after login fails | Was the old token cleared or rotated during authentication? | Fetch a fresh token post-login before sending POSTs |
| Intermittent failures after scale-out | Can the POST-handling node read the right session/token? | Synchronize session stores or routing strategy |
| POST has valid token, yet `403` | May be blocked by authorization, another matcher, or another defense | Separate failure layers; inspect filter chain and controlled logs |
| Disabling CSRF makes POST succeed | Wrong token transmission path or misconfiguration? | Fix token issuance/reading/comparison rather than disabling globally |
| Cookie and header match, yet still insecure | Is the token verified per session/HMAC? Could the cookie be injected? | Assess repository, cookie scope, and verification mechanism |

Never log **full raw tokens** during troubleshooting. Log indicators such as token presence/absence, source name, configuration version, handling filter, and comparison outcome. On Servlet, you may encounter exceptions like `MissingCsrfTokenException` or `InvalidCsrfTokenException`; on Reactive, inspect `CsrfWebFilter` flow and related configuration. HTTP `403` alone does not pinpoint a CSRF failure.

## 12. Scenario Exercises

**Scenario A — right field name, wrong session.**

The server holds expected token `T_A` in session A. The client sends `T_B` (issued by the server for session B) in the `_csrf` parameter while the authentication cookie still points to session A.

**Analysis:** The request must be rejected. The server must load expected values by **the request's session A**, not by account or submitted token.

**Scenario B — masked token changes on refresh.**

A user opens the same form twice and sees two different token strings in HTML. Both corresponding POST requests still succeed.

**Analysis:** Both strings can be distinct XOR representations of the same per-session raw token. Do not conclude the repository regenerated the canonical token on every GET.

**Scenario C — frontend sends only a JSON field.**

An SPA sends `{"displayName":"Alice","_csrf":"T_A"}` with `Content-Type: application/json`, yet `CsrfFilter` does not read submitted tokens from arbitrary JSON bodies.

**Analysis:** The client should transmit the token in the **CSRF header** configured in Spring Security. Avoid unnecessarily extending JSON parsers solely to introduce a new token path.

**Scenario D — expected read from cookie.**

The server reads `Cookie: XSRF-TOKEN=T` and receives header `X-XSRF-TOKEN=T`, then assumes every request is safe because both strings match.

**Analysis:** That is only the equality check of a double-submit pattern. You must verify **whether an attacker can control the CSRF cookie**, how `Domain`/`Path` are managed, duplicate cookie risks, and signature/session binding if using signed double-submit.

**Scenario E — expired session.**

A form holding an old submitted token stays open past session expiration. The user submits it and receives `403` or a login redirect.

**Analysis:** The token no longer corresponds to a valid session's expected token. Prompt the user to reload the form or obtain a fresh token after authentication rather than accepting stale tokens.

## Conclusion

Token-based CSRF protection revolves around two values: the **expected token** from a trusted server repository/context and the **submitted token** actively sent by the form or client in the HTTP request. Spring Security selects protected requests, loads the expected value, resolves the client's submitted representation, and **compares them before allowing state-changing actions to proceed**.

In **Servlet**, representative components are `CsrfFilter`, `CsrfTokenRepository`, `HttpSessionCsrfTokenRepository`, and `CsrfTokenRequestHandler`. In **Reactive**, corresponding roles belong to `CsrfWebFilter`, `ServerCsrfTokenRepository`, and `WebSessionServerCsrfTokenRepository`. Correct implementation requires clearly choosing where expected values live, preserving session binding, sending submitted values via valid fields/headers, handling masking and token lifecycles, and testing missing/wrong/cross-session cases through the real security chain. This forms a key defense layer in Spring Security HTTP protection alongside session protection, cookies, CORS, CSP, security headers, HSTS, and HTTP firewall.
