# The Synchronizer Token Pattern and Binding Tokens to User Sessions

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Explain how the **Synchronizer Token Pattern** protects a state-changing HTTP request.
- Distinguish the **session ID**, the **server-stored CSRF token**, and the **token embedded in forms/headers**, and describe their relationships.
- Describe the workflow: **generate token → store per session → deliver to legitimate client → submit back → verify → process or reject**.
- Analyze the choice between per-session and per-request tokens, as well as token lifecycles across login, logout, session expiration, and multi-instance deployments.
- Apply default mechanisms and explicit configuration on **Spring Security Servlet** and **Spring Security Reactive/WebFlux**, along with testing valid requests, missing tokens, invalid tokens, or session mismatches.
- Identify implementation flaws such as storing tokens in cookies without verification, sharing a global token across accounts, placing tokens in URLs, or disabling CSRF to bypass `403` errors.

## 1. Why Do We Need the Synchronizer Token Pattern?

Suppose an application exposes an email-change endpoint:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=new@example.test
~~~

The server inspects the cookie and determines that this is user A's logged-in session. However, **knowing the request carries session A is not enough to know that user A intentionally initiated the operation**. The browser can automatically attach the cookie when submitting a form from another page, if cookie policies and request context permit.

The **Synchronizer Token Pattern** adds a piece of proof that a legitimate page can obtain while a website on another origin ordinarily cannot read: **a CSRF token issued by the server and bound to the user's session**. When sending a state-changing request, the legitimate client submits this token back in a form field or header. The server allows the request through only if the token matches the value stored for **that request's own session**.

This is a mechanism for **verifying request legitimacy**. It does not replace authentication, authorization, or input validation.

> **Core Relationship:** The cookie/session ID helps the server locate *which session* is sending the request; the CSRF token helps the server verify whether this state-changing request carries proof issued by the application for *that exact session*.

This pattern is especially suited to web applications using HTTP sessions. Within the **SPRING_SECURITY_HTTP_PROTECTION** module, it is an HTTP/browser defense layer alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The mechanism applies to both **Servlet** and **Reactive** applications, even though their implementation APIs differ.

## 2. Three Commonly Confused Components

| Component | Where Does It Live? | Purpose | Who Sends It in the Request? |
|---|---|---|---|
| **Session ID** (e.g., `JSESSIONID`) | Cookie in the browser; server looks up corresponding session data | Identifies the session to look up login state and associated data | **Browser sends it automatically** if cookie rules match |
| **Canonical CSRF token (expected token)** | Server-side store, bound to a specific session | Reference value used during verification | **Does not need to be sent as an automatic cookie** in the synchronizer pattern |
| **CSRF token given to the client** | Inside an HTML form or placed into a header by a legitimate client | Lets the client actively prove the request originated from the application flow | **Form/legitimate client actively sends it** |

In a simple implementation, the canonical token and the token rendered in the form are the exact same string. In modern Spring Security, the **rendered** token may be **masked with a random value (XOR masking)** to mitigate BREACH-style response-compression attacks. In that case, the value submitted in the form can vary across renders even though the canonical token in the session remains unchanged. Spring Security's handler decodes that representation before verification.

What matters is the **logical binding**, not embedding the session ID inside the token. Typically, the server manages records structured as follows:

~~~text
Server-side session store
┌────────────────────────────────────────────────────┐
│ Session A (lookup key from cookie SESSION_A)       │
│   principal: alice                                  │
│   csrfToken: random-secret-for-A                    │
│                                                    │
│ Session B (lookup key from cookie SESSION_B)       │
│   principal: bob                                    │
│   csrfToken: random-secret-for-B                    │
└────────────────────────────────────────────────────┘
~~~

A request carrying session A's cookie while submitting session B's token **must be rejected**. If all sessions accepted the same global token, an attacker could grab a token from their own session and use it to forge requests for a victim's session, forfeiting a critical security property.

## 3. End-to-End Workflow

### 3.1. Issuing the Token When Rendering a Legitimate Page

1. The user opens a page containing a state-changing form, such as `GET /profile/edit`, accompanied by a session cookie if present.
2. The server identifies the active session; if no CSRF token exists for the session yet, the repository **generates an unpredictable token** and stores it per session. Generation may be **deferred until a page actually needs the token**.
3. The server places a token representation into the HTML form, usually a hidden `_csrf` field. This page is served from the target application.
4. The browser renders the form and retains the session cookie under normal cookie rules.

Example HTML response:

~~~html
<form method="post" action="/profile/email">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Save changes</button>
</form>
~~~

`SERVER_ISSUED_TOKEN` is an illustrative symbol. The application must insert the **real value** as expected by Spring Security's token handler mechanism; never hardcode a static string in a form.

### 3.2. Verification on State-Changing Requests

When the user submits the form:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=new@example.test&_csrf=SESSION_A_TOKEN
~~~

The server proceeds step by step:

1. Identifies session A from the request; **if no valid session exists**, no victim authority may be assumed.
2. Retrieves the expected token stored **for session A**.
3. Reads the token sent by the client via the **configured form field or header**.
4. Decodes the token representation if the handler uses masking; compares the submitted token against the expected token using the framework's mechanism.
5. **Missing, invalid, or mismatched with session:** rejects the request before performing business modifications, typically with HTTP `403 Forbidden` under Spring Security defaults.
6. **Valid token:** the request passes the CSRF check, yet must still satisfy **authentication, authorization, validation, and business rules**.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant S as Spring Security Application
    participant R as Session/Token Repository

    U->>B: Open /profile/edit
    B->>S: GET + session cookie
    S->>R: Read token bound to session
    opt Session has no CSRF token yet
        S->>R: Generate and store token for session
    end
    R-->>S: CSRF token
    S-->>B: HTML form containing token
    U->>B: Click Save changes
    B->>S: POST + session cookie + form/header token
    S->>R: Read expected token of current session
    R-->>S: Expected token
    alt Token valid and matches session
        S->>S: Check permissions, data, and update
        S-->>B: Business response
    else Missing/invalid token
        S-->>B: 403 Forbidden
    end
~~~

**Why does an attacker typically lack the token?** An attack page can make the browser submit a cross-site form, yet ordinarily cannot read the HTML returned by `app.example.com` due to the Same-Origin Policy. Cookies can travel automatically with the request; a token embedded in a form or actively placed in a header by a legitimate client **does not automatically accompany requests from external websites**.

This is why the synchronizer token pattern works effectively even though the attacker **does not need to know the victim's session cookie**.

## 4. What Exactly Does "Binding the Token to the Session" Mean?

### 4.1. Binding via Server-Side State

With a synchronizer token, the expected token is stored **within the session context** or in a server-side store keyed by the session. You can visualize the operation in pseudocode:

~~~text
GET /profile/edit
    session = findSession(request.cookie)
    expected = session.get("csrf-token")

    if expected is absent:
        expected = secureRandomToken()
        session.put("csrf-token", expected)

    renderForm(csrfToken = encodeForClient(expected))

POST /profile/email
    session = findSession(request.cookie)
    supplied = readCsrfTokenFromFieldOrHeader(request)
    expected = session.get("csrf-token")

    if supplied is absent or expected is absent:
        rejectRequest(403)

    resolved = decodeSubmittedTokenIfNeeded(supplied)

    if not verify(resolved, expected):
        rejectRequest(403)

    requireAuthenticatedUserAndAuthorization()
    validateInputAndApplyChange()
~~~

This is a **conceptual model**, not a direct Spring Security implementation. When using the framework, let its filters/repositories/handlers manage generating, storing, reading, and comparing tokens; avoid writing duplicate custom security logic.

The token **does not need to contain** a username, session ID, timestamp, or JWT claims. A sufficiently unpredictable random string bound to the session and compared server-side is the fundamental design. Adding identity metadata into the token does not replace per-session token verification.

### 4.2. One User Can Have Multiple Sessions

For example, the same account `alice` logged in on two devices:

| Context | Session | Expected CSRF Token |
|---|---|---|
| Laptop | A | `T_A` |
| Phone | B | `T_B` |

Both sessions are authenticated as `alice`, yet **token A must not be accepted in session B**. Binding a token to an account (username) without binding it to the session can allow cross-session token reuse.

At the same time, **two tabs sharing the same browser session** typically share the same canonical token when using a per-session token policy. That provides a smooth user experience without issuing a brand-new canonical token every time a tab opens.

### 4.3. Is the Session ID a CSRF Token?

**No.** The session ID is a credential used to identify/retrieve a session and is typically **automatically sent** by the browser. Using the session ID as a form token exposes a highly sensitive authentication secret inside the HTML/DOM, risking leakage through unintended channels.

An anti-CSRF token should be **independently generated**, dedicated to verifying request legitimacy, and protected against disclosure. An attacker does not need to guess the session ID if they can exploit the browser's automatic cookie transmission.

## 5. Security Properties of a Good Token

| Property | Why It Is Needed |
|---|---|
| **Unpredictable** | Attackers cannot craft a valid token from known values. Use a sufficiently strong cryptographic random number generator (CSPRNG). |
| **Properly bound to the session** | A token obtained from an attacker's session cannot be used in a victim's session. |
| **Verified on the server** | The server compares against the expected token; merely checking that a `_csrf` field exists is insufficient. |
| **Transmitted over a protected channel** | Use HTTPS; avoid passing tokens in URLs/query strings because they can leak via history, logs, or `Referer`. |
| **Clear lifecycle** | When a session expires or a token is invalidated, requests carrying the old token must be rejected. |
| **Not arbitrarily shared with third parties** | Do not place tokens in embedded third-party scripts, telemetry, URLs, or publicly cached resources. |
| **Supported by additional defense layers** | Combine with XSS prevention, session controls, `Secure`/`HttpOnly`/`SameSite` cookies, and appropriate origin controls. |

For custom token-comparison logic, constant-time-like comparison strategies that minimize data-dependent timing may be considered. With Spring Security, use the **framework's verification mechanism**. Protecting the token from leakage matters more than modifying matching algorithms without a clear reason.

### 5.1. Per-Session Tokens vs. Per-Request Tokens

**Per-session tokens:** One canonical token is stored in the session and can be reused across multiple forms/requests until it expires or is rotated. This approach is typically simpler and works well across multiple tabs and older open forms.

**Per-request tokens:** The canonical token value changes or is consumed after a single request by design. This limits reuse windows if a token leaks, but requires handling contention across tabs, the browser Back button, form resubmissions, concurrent requests, and retries.

Do not confuse **a new canonical token per request** with **a token representation re-masked via XOR on each render**: in Spring Security, a single per-session canonical token can be rendered as different strings while still validating against the same expected value.

Choose the token lifecycle based on your threat model and user experience; rotating the canonical token on every single request is not always necessary.

### 5.2. Is a Token Absolute "Proof the User Clicked the Button"?

**No.** A synchronizer token proves that the request possesses a value issued to a legitimate page, which is very effective against external websites unable to read target application data. It does not replace:

- **Authentication and authorization:** the user still needs permission to perform the operation.
- **XSS prevention:** malicious scripts running in the application's own origin can read or use the token.
- **Sensitive action confirmation:** high-risk operations may still require password re-entry, MFA, or explicit confirmation.
- **Validation/idempotency:** a CSRF token does not prevent duplicate submissions or altered payloads sent by a legitimate client.

## 6. Synchronizer Token Pattern in Spring Security Servlet

### 6.1. Key Components

In Servlet-based Spring Security:

- `CsrfFilter` enforces CSRF validation on protected requests.
- `CsrfTokenRepository` manages token creation, persistence, and loading.
- `HttpSessionCsrfTokenRepository` stores the token inside `HttpSession`, tying it to the **active session**.
- `CsrfTokenRequestHandler` coordinates how the token is exposed to the request and extracted from client submissions. The default configuration in modern Spring Security 6 versions can **mask tokens when rendering** via a handler like `XorCsrfTokenRequestAttributeHandler` to protect against BREACH.

Spring Security enables CSRF by default for standard web configurations; in principle, methods considered safe (`GET`, `HEAD`, `TRACE`, `OPTIONS`) normally do not require a CSRF token. Hence, **`GET` endpoints must not cause state changes**.

An explicit configuration for a session/form-login application:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository())
            );

        return http.build();
    }
}
~~~

This example **explicitly configures a session-backed repository**; applications using the default setup may not need to declare this repository manually. Controllers do not need to generate CSRF tokens themselves when Spring Security manages them.

### 6.2. Embedding the Token in an HTML Form

Spring MVC + Thymeleaf can render the token provided by Spring Security via the `_csrf` request attribute:

~~~html
<!-- templates/profile/edit.html -->
<form th:action="@{/profile/email}" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save</button>
</form>
~~~

`_csrf.parameterName` typically evaluates to `_csrf`, and `_csrf.token` is the value to submit in the form under the active handler.

With proper Spring MVC/Thymeleaf integration, the framework can **automatically insert a hidden CSRF field** when processing `th:action`. Therefore, when using the snippet above, inspect the final rendered HTML in the browser to avoid unnecessary duplicate fields. What matters is that **the form actually submits the exact token provided by Spring Security**.

Example business controller:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
class ProfileController {

    @GetMapping("/profile/edit")
    String editForm() {
        return "profile/edit";
    }

    @PostMapping("/profile/email")
    String updateEmail(@RequestParam String email) {
        // Example: authenticate current user, check authorization,
        // validate email, and update data in the service.
        return "redirect:/profile/edit?updated";
    }
}
~~~

The controller does not need to manually check the `_csrf` field; verification occurs in the filter chain **before the request reaches the controller**, provided CSRF is enabled and the request falls within its protection scope.

### 6.3. Sending the Token via Header When Using JavaScript

When an application uses JavaScript to send a `POST`, a legitimate client can pass the CSRF token via the header expected by `CsrfTokenRepository`/the request handler, such as `X-CSRF-TOKEN` in standard setups:

~~~javascript
// Values retrieved from HTML served by the application itself.
const token = document.querySelector('meta[name="_csrf"]').content;
const headerName = document.querySelector('meta[name="_csrf_header"]').content;

await fetch("/profile/email", {
  method: "POST",
  headers: {
    [headerName]: token,
    "Content-Type": "application/json"
  },
  credentials: "same-origin",
  body: JSON.stringify({ email: "new@example.test" })
});
~~~

For this example to work, the template must **actually render** both meta tags from Spring Security's CSRF attributes, and the endpoint must accept JSON. For example:

~~~html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">
~~~

The header name must come from framework configuration; avoid assuming every application uses the same name. If an application has a frontend on a different origin, CORS, cookies, `credentials`, and the token issuance model must be handled accordingly; **allowing CORS does not replace CSRF verification**.

## 7. Synchronizer Token Pattern in Spring Security Reactive/WebFlux

WebFlux shares the same security model while using reactive APIs:

- `CsrfWebFilter` performs CSRF validation for requests within scope.
- `ServerCsrfTokenRepository` manages tokens within the `ServerWebExchange` context.
- `WebSessionServerCsrfTokenRepository` stores the token in **`WebSession`**, corresponding to a reactive session-bound synchronizer token.
- For templates to render the token, a `Mono<CsrfToken>` can be retrieved from `ServerWebExchange` attributes and resolved reactively.

Illustrative configuration:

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
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/assets/**").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository())
            )
            .build();
    }
}
~~~

`WebSessionServerCsrfTokenRepository` is the session-based repository for WebFlux. This example only illustrates selecting the repository and does not assume every WebFlux application authenticates via sessions; APIs relying solely on explicitly sent bearer headers must be assessed according to their actual authentication model.

For a WebFlux handler that needs to explicitly pass the token into the view model:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.stereotype.Controller;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveProfilePage {

    @GetMapping("/profile/edit")
    Mono<Rendering> edit(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf = exchange.getAttribute(CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("profile/edit")
                .modelAttribute("_csrf", token)
                .build()
        );
    }
}
~~~

This example assumes the request has passed through Spring Security's `CsrfWebFilter`, which populates `Mono<CsrfToken>` as an exchange attribute. **Subscribing to/resolving the Mono** makes the token ready for the view when the repository loads or generates tokens on demand. Many template integrations provide built-in mechanisms for attaching tokens; use the mechanism suited to your stack rather than generating random tokens manually in handlers.

In both Servlet and Reactive, the invariant checkpoint is: **the server looks up the canonical token for the current session and compares it against the token submitted with the request**.

## 8. Token Lifecycle and Common Deployment Scenarios

### 8.1. First Visit and Deferred Tokens

Modern Spring Security setups **defer token creation/loading** until the token is actually needed. When a GET simply returns public data and renders no form, a session does not yet need to be created solely to store a CSRF token. When rendering a form requiring a token or receiving a state-changing request, the framework handles the token according to configuration.

Consequence: **do not assume every GET immediately stores a token**. When building an SPA, design token acquisition according to the active token handler/repository mechanism.

### 8.2. Login and Logout

At authentication boundaries, invalidating old tokens prevents reusing a token issued in a prior session context. In Servlet-based Spring Security, components such as `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` participate in clearing tokens at authentication/logout boundaries; a fresh token is generated when needed next.

Consequently, this sequence can occur:

1. A client loads a page or obtains a token before logging in.
2. Successful login invalidates the old token.
3. The client sends a new POST with the pre-login token.
4. The server rejects it because the token no longer matches.

The proper resolution is to **fetch/refresh a new token according to application design**, not to disable CSRF just to avoid `403`. Similarly, tabs keeping old forms open for a long time may need to reload after session state changes.

**Login and logout requests themselves also require CSRF consideration.** For instance, login CSRF can cause a victim to log into an attacker-controlled account. Do not skip checks by default simply because the user is not yet authenticated.

### 8.3. Session Expiration or Session ID Rotation

When a session expires, the repository no longer holds the old expected token; a token from an already-open HTML form cannot make a new request valid. If the session is rotated or the token is cleared upon login state transitions, a form in another tab may hold a stale token.

Prompting the user to reload the form or refresh the token is the appropriate solution. Never accept a token from an expired session merely because old cookies/tokens remain in the browser.

### 8.4. Multiple Tabs and Concurrent Requests

A per-session canonical token allows multiple tabs to use forms without invalidating each other's tokens on every submission. However, when the application **actively rotates the canonical token** (after login, logout, or via custom policy), you must account for:

- Forms opened before token rotation;
- Multiple asynchronous requests sent concurrently;
- The browser Back button and form resubmission;
- Reloading content after a new session is created.

This is a **token lifecycle** issue. Do not rotate the canonical token after every POST in a way that breaks open forms without a client-side synchronization strategy.

### 8.5. Multi-Instance Deployments and Session Stores

If tokens reside in `HttpSession` or `WebSession`, every instance capable of handling the same session must observe consistent token state. Systems can use **session affinity** or a **shared session store** matching their architecture.

For example: a GET for a form hits node A, which creates a token and writes it to node A's session; a POST routed to node B does not see that token and gets rejected. Check session store/replication settings, load balancer rules, and session management strategy. Never "fix" this by bypassing token verification.

### 8.6. BREACH Masking and Token Values in HTML

In modern Servlet-based Spring Security, the request handler can emit an XOR/masked token value upon rendering. When viewing HTML source across two page loads, learners may notice the token **looks different** even within the same session.

This does not necessarily mean the repository generated a new canonical token. The masking mechanism separates **the token representation in the response** from **the canonical token stored in the session**, and the request handler decodes the submitted value during validation. If a frontend reads the token and sends it in a custom header, you must understand the configured handler to avoid invalid-token errors.

Do not extract the raw canonical token directly from the session and send it in a format different from what the request handler expects to validate.

## 9. Comparison with Commonly Confused Measures

| Mechanism | How Is the Token Stored/Checked? | Key Difference to Remember |
|---|---|---|
| **Synchronizer token (server-side session)** | Server stores expected token per session; form/header submits it back to match that exact session. | Requires server-side state or a session-indexed token store. |
| **Double-submit cookie** | Client sends token via both **cookie and form/header**; server matches per design, with stronger variants signing/binding to session. | Must guard against cookie injection and unbound tokens; **not the same** as storing canonical tokens in a server session. |
| **SameSite cookie** | Browser restricts sending cookies depending on site/navigation context. | Supplementary defense layer; does not replace CSRF token verification in all situations. |
| **Origin/Referer checking** | Server verifies request source via headers. | Useful as defense-in-depth or in suitable models; must handle missing headers and proxies. |
| **CORS** | Controls cross-origin response access and preflight for certain JavaScript requests. | Does not automatically block all cross-site form submissions and is not a synchronizer token. |
| **Content Security Policy (CSP)** | Restricts allowed resource/script sources by policy. | Helps reduce XSS risk; does not directly bind every POST to a CSRF token. |

**Important note for Spring Security:** `CookieCsrfTokenRepository` is a popular option for certain SPAs that need to read tokens from cookies, yet it belongs to the **cookie-based token model** and is not identical to `HttpSessionCsrfTokenRepository`/`WebSessionServerCsrfTokenRepository`. When a requirement calls for a "session-bound synchronizer token pattern", clearly identify which repository is actually configured.

## 10. Practicing and Testing the Synchronizer Token Pattern

Test only against authorized applications/environments and endpoints that actually pass through the security filter chain. You can start with a `POST /profile/email` form.

### 10.1. Expected Behavior Matrix

| Case | Session Cookie | Submitted CSRF Token | Expected Outcome |
|---|---|---|---|
| Valid form | Session A | Valid token for A | Passes CSRF check; still requires authentication/authorization/validation. |
| Missing token | Session A | None | Rejected (usually `403`). |
| Wrong token | Session A | Non-matching random string | Rejected (usually `403`). |
| Token from another session | Session A | Valid token for B | Rejected: session mismatch. |
| Expired session | Old cookie | Old token | Must not execute operation under expired session. |
| Data-reading GET | May have session | No token | By default does not require a token, **provided GET does not modify state**. |
| XSS executing in target origin | Victim session | Can read/use valid token | Synchronizer tokens **do not replace** XSS protection. |

Exact HTTP responses may vary depending on authentication entry points, failure handlers, or business requirements. Do not infer causes from `403` alone.

### 10.2. Testing Servlet with Spring Security Test

With `MockMvc` configured to apply security filters and a POST controller returning a redirect as shown earlier:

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
class CsrfServletTests {

    @Autowired
    MockMvc mvc;

    @Test
    void rejectPostWithoutToken() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void rejectPostWithInvalidToken() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void allowValidTokenThroughCsrfCheck() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "new@example.test"))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

`with(csrf())` is a Spring Security Test helper that creates a request carrying a valid token without manually extracting a token from HTML like a real browser. The final test assumes a valid controller redirects on completion. Adjust assertions accordingly when other business or authorization checks apply.

To verify **token-to-session binding**, add integration tests covering the flow of loading forms in sessions A and B and swapping their tokens; a single `csrf()` call alone is insufficient to prove there is no shared-token flaw.

### 10.3. Testing WebFlux with WebTestClient

With `WebTestClient` configured with Spring Security test configurers, you can illustrate:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@SpringBootTest
class CsrfWebFluxTests {

    @Autowired
    ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient
            .bindToApplicationContext(context)
            .apply(SecurityMockServerConfigurers.springSecurity())
            .build();
    }

    @Test
    void rejectPostWithoutToken() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .bodyValue("email=new@example.test")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void tokenAllowsRequestPastCsrfFilter() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/profile/email")
            .bodyValue("email=new@example.test")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
~~~

The last example assumes the WebFlux application exposes the matching endpoint and redirects when valid; if the endpoint accepts JSON/forms or returns another status, adjust `Content-Type`, body, and assertions. These tests illustrate **wiring security test support** on reactive stacks; they do not replace testing tokens across two real `WebSession` instances.

### 10.4. Testing Real Flows in the Browser

In addition to unit/integration tests, use DevTools to verify:

1. Open the valid form, inspect the rendered field/token, and confirm the session cookie is sent to the application.
2. Submit the form properly, verifying the request carries the CSRF field/header and achieves the expected business result.
3. Remove or alter the token and resubmit, confirming the server does not update data.
4. Log out, log back in, or let the session expire; try submitting an old form and observe how the application guides refreshing the token.
5. Test two independent sessions. Session A's token must not be valid when the request carries session B's cookie.
6. In cross-site scenarios, verify **whether the cookie is actually sent by the browser** under `SameSite`/third-party policies rather than simulating with an HTTP client that can forcibly inject any `Cookie` header.

## 11. Diagnosing Implementation Failures

| Symptom | Causes to Check | Resolution |
|---|---|---|
| GET form succeeds, POST returns `403` | Form missing token, wrong field/header name, token belongs to wrong session, or handler decoding mismatch. | Inspect rendered HTML, actual request, repository, and request handler. |
| Fails only after login | Old token cleared/rotated upon authentication. | Reissue/refresh tokens for forms/SPAs after login. |
| Fails only after some time | Session expired, stale form, or session store lost state. | Refresh form/token; review timeouts and session persistence. |
| Intermittent failures after adding nodes | One node cannot read sessions/tokens created on another node. | Check session affinity or shared session store. |
| Token looks different on every GET | Token is masked on render to mitigate BREACH; canonical token has not necessarily changed. | Verify through standard handler flow rather than eyeballing HTML strings. |
| Only SPA frontend fails | Missing header token, unrefreshed token, browser omitting cookies, or misaligned CORS/`credentials` config. | Separately inspect cookies, token, headers, and preflight responses. |
| Disabling CSRF makes request work | May confirm missing/wrong token, or configuration may be overly broad. | Identify root cause and scope; avoid disabling globally just to bypass the error. |

If a specific endpoint must be exempted from CSRF (for example, a webhook authenticated via its own signature without relying on browser cookies), justify it from **that endpoint's authentication mechanism and threat model**, and configure a narrowly scoped exclusion. Do not conclude that all REST APIs are exempt from CSRF.

## 12. Self-Check Questions

**Question 1.** Alice has session A and Bob has session B. The server accepts a token Bob obtained from a form in session B when Alice sends session A's cookie. What is the issue?

**Answer:** The token is not verified against **the exact session**; the synchronizer token pattern is misimplemented. Each session must have its own expected token and the server must look it up by the request's session.

**Question 2.** A user opens two form tabs. The token in HTML changes across two loads, yet both forms succeed. Does that prove the server uses per-request canonical tokens?

**Answer:** No. Spring Security can use **masking** for the token representation in responses; the canonical token stored per session stays the same.

**Question 3.** An API stores a JWT in an `HttpOnly` cookie and stores no server-side session. Is a default session-based synchronizer token suitable?

**Answer:** A JWT in a cookie is still an automatically sent browser credential and can enable CSRF. However, a synchronizer token **requires server-side session-bound state**, so a truly stateless API needs another suitable defense strategy or a designed store for expected tokens. You must not conclude the API is safe merely because it uses JWTs.

**Question 4.** Why does a GET form not require a CSRF token by default, and where is the risk?

**Answer:** Spring Security treats GET as a safe method by default. If a GET actually deletes data, the endpoint design violates this assumption; it must be fixed so state-changing actions use an appropriate method and receive CSRF protection.

## Conclusion

The **Synchronizer Token Pattern** protects state-changing requests using an unpredictable token **stored and verified against the user's session**. A browser can automatically send session cookies, yet an external website ordinarily cannot read tokens issued inside legitimate pages to attach them to forms or headers. The server must match the request's token against the expected token of **the exact current session** and reject missing, invalid, or mismatched requests.

On Spring Security **Servlet**, this model typically relies on `CsrfFilter` and `HttpSessionCsrfTokenRepository`; on **Reactive/WebFlux**, the corresponding components are `CsrfWebFilter` and `WebSessionServerCsrfTokenRepository`. Correct configuration also requires managing token lifecycles across authentication, session expiration, multi-tab/multi-node setups, and request handlers protecting token representations. This is one layer within comprehensive HTTP defense, complemented by session controls, cookies, CORS, security headers, CSP, HSTS, and safe endpoint design.
