# `CsrfFilter` and Its Check Position in the Filter Chain

In a **Spring Security Servlet** application, Cross-Site Request Forgery (CSRF) protection does not take place in the controller or at the final authorization step. It is primarily performed by **`CsrfFilter`**, a security filter that runs relatively early in the HTTP processing chain. Understanding that exact position explains why a `POST /login` request can receive `403 Forbidden` even when the endpoint has `permitAll()`, why `GET` can succeed while `POST` fails, and why changing CORS configuration does not by itself resolve CSRF errors.

This lesson belongs to the **CSRF on Servlet** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module. To put `CsrfFilter` in context: Spring Security also provides HTTP and browser defense layers such as CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection. Each layer has a distinct responsibility; this lesson focuses on the request path through the **Servlet security filter chain** and the decision point that allows or rejects a request due to CSRF.

## 1. Why Must CSRF Be Checked Before Business Logic?

Suppose a user has logged into `https://bank.example` and the browser holds a login session cookie. When they open a malicious page, that page can cause the browser to submit a `POST` form to `https://bank.example/transfer`. Depending on the cookie policy, the browser may automatically attach credentials. The server then sees a request carrying a valid session, yet **cannot infer that the user intentionally initiated that request**.

CSRF exploits the browser's ability to automatically send credentials—typically a session cookie—to issue requests on the user's behalf. The CSRF token barrier adds a condition: for state-changing requests, the sender must supply a valid token value bound to the application's context. A page from another origin normally cannot read this token under browser security mechanisms.

Key distinctions:

| Mechanism | Primary Question |
| --- | --- |
| Authentication | Who does the request represent? |
| Authorization | What actions is that principal allowed to perform? |
| CSRF | Does a state-changing request include valid anti-forgery proof? |
| CORS | Which origins' JavaScript is allowed by browser policy to read or perform certain cross-origin requests? |

CSRF does not replace authentication or authorization; a valid token also **does not** mean the user is authorized to perform the action. Conversely, an authenticated and authorized request can still be blocked by `CsrfFilter`.

## 2. Where Does `CsrfFilter` Sit in the Servlet Filter Chain?

In Servlet applications, the container's filter infrastructure typically forwards the request through `DelegatingFilterProxy` to Spring Security's `FilterChainProxy`. `FilterChainProxy` selects **the first `SecurityFilterChain` that matches the request** and then invokes that chain's security filters in their configured order.

The diagram below illustrates the **typical relative order** when the application enables the corresponding features. Optional filters may be absent; the exact list and order depend on the Spring Security version and actual configuration.

```mermaid
flowchart TD
    A["HTTP request to Servlet container"] --> B["DelegatingFilterProxy"]
    B --> C["FilterChainProxy: select matching SecurityFilterChain"]
    C --> D["SecurityContextHolderFilter"]
    D --> E["HeaderWriterFilter / CorsFilter if present"]
    E --> F["CsrfFilter"]
    F --> G["LogoutFilter"]
    G --> H["Authentication filters, e.g. UsernamePasswordAuthenticationFilter"]
    H --> I["ExceptionTranslationFilter"]
    I --> J["AuthorizationFilter"]
    J --> K["Servlet / Controller"]
```

In standard configurations, `CsrfFilter` runs **after** the components that set up the security context and handle CORS (if present), but **before** `LogoutFilter`, many authentication filters, and `AuthorizationFilter`. Direct consequences:

1. `CsrfFilter` can reject a request **before** an authentication filter or controller ever receives it.
2. A `permitAll()` rule belongs to the authorization layer, which is evaluated later; it **does not exempt** a `POST` request from CSRF verification.
3. When CSRF protection is enabled, logging out typically defaults to requiring a `POST` with a valid token. Spring Security places `CsrfFilter` before `LogoutFilter` to validate the logout request before executing logout.
4. If a request does not match a security chain containing `CsrfFilter`, or if the application excludes the path from Spring Security by bypassing the entire filter chain, CSRF checking in that chain will not happen.

**Do not confuse filter order with controller interceptor order.** `CsrfFilter` is a Servlet filter in Spring Security's infrastructure, running before normal MVC controller processing.

### What About Multiple `SecurityFilterChain` Beans?

A system may have a dedicated chain for `/api/**` and a chain for web pages. `FilterChainProxy` picks the first matching chain, so each chain can enforce a different CSRF policy. For example, if the `/api/**` chain is configured without CSRF while the web page chain has CSRF enabled, a `POST /api/orders` request follows the API chain. When diagnosing issues, determine **which chain was actually selected**, rather than just checking whether the application has a `SecurityFilterChain` bean with CSRF enabled.

## 3. Inside `CsrfFilter`: When Does the Check Occur?

`CsrfFilter` is built on `OncePerRequestFilter` and coordinates three main components:

- **`CsrfTokenRepository`**: stores, loads, or generates the CSRF token; by default this is typically `HttpSessionCsrfTokenRepository`.
- **`CsrfTokenRequestHandler`**: exposes the token for the UI to use and resolves the token value sent by the client for comparison.
- **CSRF-requiring `RequestMatcher`**: determines whether a request must pass token verification.

High-level processing flow:

```mermaid
flowchart TD
    A["Request arrives at CsrfFilter"] --> B["Repository creates DeferredCsrfToken (lazy load)"]
    B --> C["RequestHandler exposes token access on the request"]
    C --> D{"Does RequestMatcher require CSRF check?"}
    D -- "No" --> E["Continue filter chain"]
    D -- "Yes" --> F["Resolve expected token and client-submitted token"]
    F --> G{"Are both tokens valid and matching?"}
    G -- "Yes" --> E
    G -- "No" --> H["AccessDeniedHandler handles it; default HTTP 403"]
    E --> I["Subsequent filters, then controller if permitted"]
```

Step-by-step breakdown:

1. **Prepare the token:** the filter asks the repository for a `DeferredCsrfToken`. This defers actually fetching or generating the token until needed; not every `GET` has to create a session merely by passing through `CsrfFilter`.
2. **Expose the token:** `CsrfTokenRequestHandler` receives a `Supplier<CsrfToken>` and configures how views or other components access the token. In server-rendered form applications, the token is commonly accessed via the `_csrf` request attribute.
3. **Evaluate the request matcher:** if the request does not fall into the group requiring CSRF protection, the filter continues the chain. If it does, the filter retrieves the expected token from the repository and resolves the value submitted by the client (form parameter or HTTP header, depending on configuration).
4. **Compare tokens:** the filter securely compares the expected token with the submitted value. If valid, the request proceeds to the next filter.
5. **Handle failure:** `CsrfFilter` invokes its `AccessDeniedHandler`; by default the result is typically `403 Forbidden`. `MissingCsrfTokenException` or `InvalidCsrfTokenException` describes the situation; the specific exception type depends on the state of the expected token in the repository, not merely whether a header is present.

**Key takeaway:** the CSRF check happens **right inside `CsrfFilter` before `filterChain.doFilter(...)` for protected requests**. A request blocked here will never reach `AuthorizationFilter` or the controller.

### Why Does `DeferredCsrfToken` Exist?

Modern versions of Spring Security support **on-demand token loading**. A `GET /health` or `GET /assets/app.css` can pass through the chain with no reason to use a CSRF token; deferring avoids unnecessary session reads or writes. Conversely, when rendering a form or handling a `POST` that requires verification, the token is retrieved. If an SPA expects a token cookie to appear immediately after every `GET` request, this lazy-loading mechanism is one reason why you must explicitly design how the token is delivered to the client.

## 4. Which HTTP Methods Does `CsrfFilter` Check?

Under Spring Security's default matcher, HTTP methods generally considered **safe** do not require a token; the remaining methods do require a token.

| HTTP Method | Requires CSRF Token by Default? | Meaning |
| --- | --- | --- |
| `GET` | No | Read resources, display pages or forms |
| `HEAD` | No | Retrieve metadata/headers |
| `OPTIONS` | No | Includes CORS preflight |
| `TRACE` | No | Excluded by the default matcher; in practice TRACE should be disabled if not needed |
| `POST` | Yes | Submit forms, create or modify data |
| `PUT` | Yes | Update/replace resources |
| `PATCH` | Yes | Partial update |
| `DELETE` | Yes | Delete resources |

This is a **method-based rule**, not an analysis of whether a controller actually writes to a database. Therefore:

- Do not design `GET /delete-account` to perform deletion, because the default matcher skips CSRF for `GET`.
- `POST /login` or `POST /register` still needs a token in a CSRF-enabled chain, even with `permitAll()`.
- For webhook routes that cannot send the application's CSRF token, you can configure a **very specific** exemption and replace it with an appropriate verification mechanism such as a webhook signature. Do not open broad exemptions for endpoints that use login cookies.

You can replace the matcher through advanced configuration, but doing so changes the protection policy; start from the default behavior and adjust only according to a clear threat model.

## 5. Token Lifecycle: Request, Form, Header, and Session

A CSRF token must exist on **both sides**:

1. **The server side** holds the expected value, managed by `CsrfTokenRepository`.
2. **The client side** receives a valid token representation from the application and sends it back when performing a protected action.

With `HttpSessionCsrfTokenRepository`, the token is stored per `HttpSession`. The client must preserve **the same session cookie** between fetching the token and submitting the form. Sending the right token while omitting the matching session cookie can still prevent the server from finding the expected token.

By default, server-rendered form web applications commonly use the `_csrf` request attribute, the `_csrf` form parameter, or the `X-CSRF-TOKEN` header (depending on the corresponding repository/handler). Example of a Thymeleaf template **manually inserting the hidden field into a form**:

```html
<form action="/profile/email" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Update</button>
</form>
```

In some Thymeleaf/Spring MVC integrations, the form processing mechanism (such as `RequestDataValueProcessor`) automatically injects the hidden CSRF field when using `th:action`. In that case, there is no need to add another hidden field manually. The core rule is to ensure the form submits **a token value provided by the application** that matches the active request handler.

### `XorCsrfTokenRequestAttributeHandler` and Masked Tokens

Modern Spring Security uses a request handler mechanism that supports **randomly masking the token per render** to mitigate BREACH risk when the token appears in compressed response bodies. The token visible in HTML can change across responses even when the underlying raw session token has not changed. That does not mean the token is regenerated on every request.

For JavaScript SPA applications, distinguish between two token presentation styles:

| Submission Style | Point to Watch |
| --- | --- |
| Server-rendered form | Use the token value presented to the view by the request handler; the corresponding handler can decode the masked representation upon form submission |
| SPA reading token from an API or JS-readable cookie | If the client sends the **raw token** in a header, you need a handler that resolves the raw token instead of expecting a masked representation by default |
| `CookieCsrfTokenRepository` | Defaults to cookie `XSRF-TOKEN` and header `X-XSRF-TOKEN`; `withHttpOnlyFalse()` lets JavaScript read the cookie, though XSS risk must be considered |

Do not assume switching to `CookieCsrfTokenRepository` alone suffices for every SPA. You must coordinate `CsrfTokenRepository`, `CsrfTokenRequestHandler`, how the client obtains/sends the token, and **refreshing the token after login/logout**. How the SPA handler is configured can vary across Spring Security versions.

`HttpOnly`, `Secure`, and `SameSite` on cookies are important protective attributes, but they serve different goals. In particular, `HttpOnly` prevents JavaScript from reading a cookie; it **does not** stop the browser from automatically sending the cookie and therefore does not eliminate CSRF on its own. `SameSite` helps reduce some cross-site cookie transmissions; you should still apply a CSRF strategy suited to your authentication flow.

## 6. Configuring `CsrfFilter` with `HttpSecurity`

For a Spring MVC application using form login and sessions, the configuration below keeps CSRF protection active. The example uses the lambda-style configuration API common in Spring Security 6.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/css/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());

        return http.build();
    }
}
```

In this configuration, `GET /login` is publicly accessible; `POST /login` must still pass through `CsrfFilter`. Only after passing CSRF does `UsernamePasswordAuthenticationFilter` process the login credentials.

If you need to exclude a webhook from CSRF because the sender does not hold a system CSRF session/token:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/provider-a"));
```

This is an **illustrative configuration snippet** placed while building `SecurityFilterChain`, not an excuse to skip webhook verification. That endpoint still needs request signature verification, timestamp/replay protection (if the provider supports it), authentication, or appropriate controls. For a web app using session cookies, avoid disabling CSRF globally just to make a `curl` command or a misconfigured form work.

### When Can You Consider Disabling CSRF for a Chain?

A REST API that uses **exclusively** a bearer token actively placed by JavaScript or a client program in the `Authorization` header, without relying on browser-auto-sent credentials, typically has a different CSRF threat model from a web app using session cookies. However, `SessionCreationPolicy.STATELESS` **does not automatically guarantee** an API is immune to CSRF: if authentication relies on an auto-sent cookie—including a cookie containing a JWT—the risk still exists. Evaluate based on **how credentials enter the request**, not merely the "stateless" architecture label.

## 7. Why Does `403` Appear Before `401` or a Login Redirect?

Consider an unauthenticated user sending `POST /profile/email` without a token:

```text
POST /profile/email
Cookie: (may not have a login session yet)
Content-Type: application/x-www-form-urlencoded

email=user@example.com
```

If the request matches a CSRF-enabled chain and the default matcher requires checking `POST`, `CsrfFilter` can block it immediately with `403`. The request never reaches `AuthorizationFilter`, so you will not see a `401` response or a redirect to the login page as when a request reaches authorization. A `403` here **does not necessarily** mean the user is logged in but lacks a role.

Distinguishing common symptoms:

| Symptom | Layer to Check First |
| --- | --- |
| `GET /login` succeeds, `POST /login` returns `403` | Hidden CSRF field/header, session cookie, request handler |
| `POST` has `permitAll()` yet still returns `403` | `CsrfFilter` runs before `AuthorizationFilter` |
| `GET` returns `200`, `POST` to the same URL returns `403` | Matcher by HTTP method and token |
| `POST` includes a token yet still returns `403` | Token does not match session, stale token, masked/raw type, active chain |
| `OPTIONS` request fails | CORS/preflight config, route, or another filter; default CSRF matcher ignores `OPTIONS` |
| `POST` with token passes CSRF yet gets `403` afterward | Likely authorization (`AuthorizationFilter`); check logs and underlying exception |

`CsrfFilter` has its own `AccessDeniedHandler` for token verification failures. Therefore, when diagnosing, identify **which filter raised the error**, rather than attributing every `403` to `exceptionHandling()` configuration or missing controller permissions.

## 8. How Do CSRF, CORS, and Other HTTP Protections Work Together?

**CORS is not a CSRF defense.** CORS governs JavaScript's cross-origin access under browser policy and handles preflight requests. A cross-origin HTML form can still trigger certain requests without needing to read the response. Thus, adding `Access-Control-Allow-Origin` or `http.cors(...)` cannot replace CSRF tokens.

When CORS is enabled in Spring Security Servlet, preflight handling needs to happen early enough, usually before filters that require a session or login. An `OPTIONS` request does not require a CSRF token by default, though it can still be rejected by CORS if the origin, method, or headers are not permitted.

The defense layers in the module collaborate according to their roles:

- **Security headers / CSP:** reduce browser attack surfaces, especially helping limit XSS that could expose the CSRF token.
- **HSTS:** instructs the browser to use HTTPS for hosts that have received the policy, protecting the transport channel when deployed properly.
- **HTTP firewall:** normalizes or rejects malformed requests before deeper processing; does not replace CSRF token logic.
- **Session protection:** manages cookies, lifecycle, and rotating session IDs upon authentication; session-backed tokens must stay synchronized with this lifecycle.

If an application suffers from XSS, malicious script running in the same origin can read or submit tokens with the page's privileges. Hence CSRF and XSS must be defended against together.

## 9. Tracing a Real Request Example

Suppose a user visits an email edit page containing a form with a token:

```text
1) GET /profile/edit
   -> CsrfFilter: GET does not require token verification.
   -> Controller renders form; view accesses _csrf to obtain the token.
   -> Browser receives HTML and session cookie if needed.

2) POST /profile/email
   Cookie: JSESSIONID=<same session>
   Body: email=...&_csrf=<token from form>
   -> CsrfFilter: POST requires a token.
   -> Repository loads the expected token for the session.
   -> RequestHandler reads the token sent by the client.
   -> Token matches: request proceeds to authentication/authorization/controller.

3) POST /profile/email missing _csrf or from a different session
   -> CsrfFilter cannot verify the token.
   -> AccessDeniedHandler returns 403; controller does not run.
```

The "token matches" condition only states that **the CSRF gate was passed**; the step-2 request can still be rejected due to not being logged in, lacking permissions, invalid data, or business rules.

### SPA Failure Example

An SPA receives the `XSRF-TOKEN` cookie, reads it, and sends the `X-XSRF-TOKEN` header. If the server uses a request handler that only resolves **masked tokens** while the SPA sends the raw token, the request can return `403` even though the header appears to match the cookie. The solution is to configure the SPA flow properly for your Spring Security version, clarifying how the server generates/issues the token and how the handler resolves the header value. After login/logout, ensure the client receives the current token rather than reusing a value that was cleared or rotated.

## 10. Testing `CsrfFilter` with MockMvc

The `spring-security-test` library provides `SecurityMockMvcRequestPostProcessors.csrf()` to build a request with a valid token, and `.useInvalidToken()` to simulate an invalid token. This tests the actual filter flow instead of hardcoding an arbitrary token string.

Suppose a Spring Boot project has the following controller, with `GET` for reading and `POST` for changing settings:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SettingsController {
    @GetMapping("/settings")
    String show() {
        return "current settings";
    }

    @PostMapping("/settings")
    String update() {
        return "updated";
    }
}
```

With CSRF enabled as in section 6, the tests below isolate token verification results from authentication using `@WithMockUser`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class CsrfFlowTest {
    @Autowired
    MockMvc mvc;

    @Test
    void getDoesNotNeedCsrfToken() throws Exception {
        mvc.perform(get("/settings"))
            .andExpect(status().isOk());
    }

    @Test
    void postWithoutCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/settings"))
            .andExpect(status().isForbidden());
    }

    @Test
    void postWithValidCsrfTokenIsAccepted() throws Exception {
        mvc.perform(post("/settings").with(csrf()))
            .andExpect(status().isOk());
    }

    @Test
    void postWithInvalidCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/settings").with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }
}
```

The `200` expectations here are based on the illustrative controller, an authenticated test user, and no additional business rules. If a real project has a different controller, security chain, or HTTP outcomes, adjust the test expectations to match that flow. What matters is comparing the three cases—**missing**, **valid**, and **invalid** token—on the same `POST` endpoint.

Beyond MockMvc, when testing manually with a browser, `curl`, or Postman, capture **both the session cookie and the token value**. Merely copying `_csrf` from one session into another does not prove CSRF is misbehaving.

## 11. Diagnostic Workflow When `CsrfFilter` Is Suspected of Blocking a Request

When encountering a `403`, follow this order:

1. **Identify the actual HTTP method and URL.** Check `POST`, `PUT`, `PATCH`, `DELETE` in particular; do not infer from the URL that a request is exempt from CSRF.
2. **Identify the `SecurityFilterChain` matching the request.** With multiple chains, `@Order` and `securityMatcher(...)` determine which chain is used.
3. **Check whether `CsrfFilter` is in the chain.** You can enable development-only logging, such as `org.springframework.security.web.FilterChainProxy=DEBUG` and `org.springframework.security.web.csrf=TRACE`, and inspect the relevant filter and exception. Avoid logging sensitive token values.
4. **Verify the client sends the token via the right channel.** Form parameter or header? Does the field/header name match the repository and request handler?
5. **Check session continuity and token lifecycle.** Is the cookie being sent back? Has the session expired? Did a recent login/logout invalidate the old token?
6. **Check masked token vs. raw token handling.** Especially important for SPAs and `CookieCsrfTokenRepository`.
7. **If the token is valid yet `403` persists, check the next layer.** Inspect authorization, CORS, firewall, and business errors. Not every `403` comes from CSRF.

Example temporary logging configuration in a development environment:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Do not leave this verbose logging enabled carelessly in production. When debugging, the goal is to find **which filter blocked the request and why**, not to collect or leak real tokens.

## 12. Misconceptions That Easily Lead to Vulnerabilities

| Misconception | Accurate Understanding |
| --- | --- |
| "`permitAll()` allows POST without CSRF" | `permitAll()` is an authorization rule; it does not disable `CsrfFilter` |
| "CORS is already configured so CSRF isn't needed" | CORS and CSRF serve two independent goals |
| "A stateless API definitely doesn't need CSRF" | You must check whether credentials are automatically sent by the browser |
| "GET with a token is fine, state-changing GET is safe too" | The default matcher skips GET; GET should not mutate state |
| "Every `403` means missing role" | `CsrfFilter` can return `403` before authorization runs |
| "The displayed token changed so the session changed" | With masked tokens, the representation can vary per response while the raw token stays the same |
| "Disabling CSRF cleanly fixes form errors" | Disabling CSRF can remove a necessary defense layer for cookies/sessions |

## 13. Self-Check Questions

1. In the `DelegatingFilterProxy` → `FilterChainProxy` → `SecurityFilterChain` flow, which component selects the matching chain and which component verifies the CSRF token?
2. Why can `POST /login` return `403` even when `/login` has `permitAll()`?
3. Why can a `GET` request pass through `CsrfFilter` without yet loading the token from the session?
4. What issue can `CookieCsrfTokenRepository` and `XorCsrfTokenRequestAttributeHandler` cause if an SPA sends the raw token in a header?
5. When a `POST` request with a valid token still receives `403`, which subsequent filters or policy layers will you inspect?

**Remember:** `CsrfFilter` is the CSRF checkpoint of the **Servlet security filter chain**. It prepares the token via the repository and request handler, applies the request matcher, and **blocks with `403` before forwarding the request** if the token is invalid. Understanding this position is the foundation for configuring form login, SPAs, webhooks, and testing web attack scenarios accurately.
