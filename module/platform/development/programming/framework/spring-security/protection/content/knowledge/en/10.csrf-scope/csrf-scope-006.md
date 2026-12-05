# Distinguishing `permitAll` from Disabling CSRF Checks

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security on Servlet and Reactive, covering CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions.  
> **Key Idea:** `permitAll` is an **authorization** decision. CSRF checking is a **request protection** decision. These two decisions are independent, so public requests can still be required to submit a CSRF token.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Clearly distinguish `authorizeHttpRequests(...permitAll())` or `authorizeExchange(...permitAll())` from `csrf(...ignoringRequestMatchers(...))`, `requireCsrfProtectionMatcher(...)`, and `csrf.disable()`.
2. Explain why a POST to an endpoint open to unauthenticated users can still return `403 Forbidden` due to CSRF.
3. Design registration forms, login forms, public actions, and webhooks without accidentally stripping browser CSRF layers.
4. Properly configure and test the separation between authorization and CSRF on both Spring MVC/Servlet and Spring WebFlux/Reactive.
5. Diagnose 401s, 403s, login redirects, and failed CORS preflights by identifying the actual rejecting component.
6. Avoid using `web.ignoring()`, `/public/**`, or `csrf.disable()` as temporary workarounds when clients fail to send tokens.

## 2. Why Does `permitAll` Not Mean "Bypass Security"?

Spring Security processes requests through a **security filter chain**. Within that chain, individual filters serve distinct duties—such as CSRF, authentication, authorization, security headers, and security context management.

In Servlet, `AuthorizationFilter` enforces access rules declared via `authorizeHttpRequests`. In WebFlux, equivalent components operate inside `SecurityWebFilterChain`. Configuring `permitAll` means the request is allowed past the **authorization step** without requiring logged-in authorities; it does not tell other filters to stand down.

Example:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/register").permitAll()
    .anyRequest().authenticated()
);
```

`POST /register` is **public in terms of access control**: visitors without an account must be able to submit a registration request. Yet if CSRF is enabled and the request uses POST, `CsrfFilter` can still reject it for a missing or invalid CSRF token. That is intended behavior, not a contradiction.

Ask two independent questions:

- **Authorization:** Is the current principal allowed to invoke the endpoint? `permitAll` answers "yes" at the authorization step, even when unauthenticated.
- **CSRF:** For this request, does Spring Security require a token proving the request came from a legitimate flow? If yes, a missing or invalid token still rejects the request.

### 2.1. Processing Flow Diagram

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Handled by a security chain?"}
    B --> C{"Is CSRF enabled and does matcher require token?"}
    C -- "No" --> F["Proceed through other checks"]
    C -- "Yes" --> D{"Is CSRF token valid?"}
    D -- "No" --> E["Rejected by CSRF, typically HTTP 403"]
    D -- "Yes" --> F
    F --> G{"Does authorization rule match permitAll?"}
    G -- "Yes" --> H["Passes authorization step"]
    G -- "No" --> I{"Authenticated and authorized?"}
    I -- "No" --> J["401 / 403 / redirect per configuration"]
    I -- "Yes" --> H
    H --> K["Controller/handler and business rules"]
```

This diagram is a conceptual decision model. Exact ordering and responses depend on configured filters and entry points; for example, CORS or the HTTP firewall may reject requests ahead of these steps. In a typical Servlet filter chain, `CsrfFilter` runs and can block requests before `AuthorizationFilter` evaluates `permitAll`.

**Never infer that a request matching `permitAll` skips `CsrfFilter` or `CsrfWebFilter`.**

## 3. Four Mechanisms Commonly Confused

| Configuration | Effect on Authorization | Effect on CSRF | When to Use |
|---|---|---|---|
| `permitAll()` | Allows request past authorization check | **Does not change** matcher, token repository, or CSRF filter | Registration pages, login, public resources, webhook entry points |
| Servlet `csrf.ignoringRequestMatchers(exactMatcher)` | **Does not change** access permissions | Excludes matching requests from token checks | Signed webhooks or bearer-only APIs with proven auth contracts |
| `csrf.requireCsrfProtectionMatcher(custom)` | **Does not change** access permissions | **Replaces** the rule deciding which requests require a token | Special scope needs backed by comprehensive tests |
| `csrf.disable()` | **Does not grant** access by itself | Disables CSRF mechanism for **that chain** | Isolated chains strictly accepting machine-to-machine/bearer credentials, never browser cookies |

Two other mechanisms also require clear understanding:

- `authenticated()`, `hasRole(...)`, or `hasAuthority(...)` **do not replace CSRF**. A victim's browser can automatically attach authentication cookies; a CSRF request can still pass authentication and authorization.
- `web.ignoring()` or configurations bypassing **the entire Spring Security filter chain** differ from `permitAll`. Bypassing the chain skips other Spring Security filters such as CSRF and security headers on that path. For public content that still benefits from protection layers, prefer granting access via `permitAll` inside the chain.

### 3.1. Distinguishing "Public" from "Safe Against CSRF"

A public endpoint can mutate state:

- `POST /register` creates an account.
- `POST /login` creates or alters a login session.
- `POST /newsletter/subscribe` records a mailing-list subscription.
- `POST /contact/send` sends an email or creates a support ticket.
- `POST /password/reset/request` triggers a password-reset email.
- `POST /integrations/payment-events` receives partner events.

Not requiring a user to log in **does not answer** whether an endpoint should enforce CSRF. For browser forms, keep CSRF; for signed server-to-server webhooks that use no browser credentials, exempt CSRF on the exact method/route and enforce signature verification.

CSRF is not an anti-spam, anti-bot, automated-signup, or general API-abuse mechanism. Public forms often also require rate limiting, CAPTCHAs where appropriate, email verification, and business controls. These layers complement each other.

## 4. Default CSRF Rules and Matcher Scope

In typical web setups with CSRF enabled, Spring Security by default **does not require** a CSRF token for `GET`, `HEAD`, `TRACE`, and `OPTIONS`; remaining methods like `POST`, `PUT`, `PATCH`, and `DELETE` require a valid token unless exempted.

| Request | Possible Authorization | CSRF Under Default Matcher |
|---|---|---|
| `GET /register` | `permitAll` | No token required |
| `POST /register` | `permitAll` | **Token required** |
| `GET /login` | `permitAll` | No token required |
| `POST /login` | `permitAll` | **Token required** |
| `GET /public/articles` | `permitAll` | No token required |
| `POST /public/feedback` | `permitAll` | **Token required** |
| `POST /api/orders` | `authenticated` | **Token required** unless exempted |
| `POST /integrations/payment-events` | `permitAll` at authorization step | **Token required** unless exemption declared |
| `OPTIONS /api/orders` | May require CORS handling | No CSRF required by default method rule |

Note: **GET must be designed as a safe operation**, producing no business state changes. If `GET /users/42/deactivate` deactivates an account, that is a design bug to fix using an appropriate method. Never treat GET's lack of CSRF requirement as an excuse to expose sensitive actions over GET.

## 5. Servlet Example: Public Registration Form Still Needs CSRF

Suppose a Spring MVC application exposes:

- `GET /register`: displays the form, accessible to unauthenticated visitors.
- `POST /register`: accepts registration, open to unauthenticated visitors yet requiring a CSRF token.
- `POST /account/email`: updates email using a logged-in session, requiring both authority and CSRF.
- `GET /public/articles`: reads public content.

Configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/register").permitAll()
                .requestMatchers(HttpMethod.POST, "/register").permitAll()
                .requestMatchers(HttpMethod.GET, "/public/articles").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        // Do not disable CSRF and do not exempt /register.
        return http.build();
    }
}
```

**Outcome:** `POST /register` does not need a logged-in principal for authorization, yet it must submit a valid CSRF token. `POST /account/email` needs a valid session, proper business permissions, and a CSRF token. This example omits role-specific rules; `authenticated()` only guarantees login.

### 5.1. Issuing CSRF Tokens to Public Forms

An unauthenticated form can still obtain a CSRF token. In server-rendered Spring MVC apps, Spring Security exposes `CsrfToken` so views can render a hidden field; with proper Thymeleaf integration, POST forms typically get the hidden token input injected automatically. Equivalently:

```html
<form method="post" action="/register">
  <input type="hidden"
         name="_csrf"
         value="SERVER_RENDERED_TOKEN_VALUE">
  <input type="email" name="email" required>
  <button type="submit">Register</button>
</form>
```

The value in this snippet is a **placeholder** that must be server-rendered from a valid token bound to the request/session context. Never hard-code a shared CSRF token across all visitors.

If the client is an SPA submitting JSON, provide a mechanism to issue the token and send it in a custom header matching your `CsrfTokenRepository` and active request handler. On Spring Security versions using deferred tokens and BREACH protection, do not assume copying a cookie value into a header works across every configuration; test the actual token retrieval and submission flow.

### 5.2. Why Does POST Login Also Need CSRF Consideration?

`POST /login` is normally open to unauthenticated users yet **creates a login session**. Login CSRF can force a victim to sign into an attacker-controlled account, causing them to inadvertently save data or act under the wrong account.

When CSRF is enabled, Spring Security's standard form login enforces token checks appropriately. Never disable CSRF on `/login` merely because authorization is `permitAll` or because the request starts anonymous.

Similarly, logout should use an appropriate state-changing method—typically POST with a CSRF token. Do not use GET-based logout as a way to bypass CSRF checks.

## 6. Servlet Example: Webhooks Need Both `permitAll` and a CSRF Exemption

Suppose a payment provider sends `POST /integrations/payment-events` with an HMAC signature. The request has no user session, no CSRF token, and needs to reach the application's signature-verification logic.

If you write only:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/integrations/payment-events")
        .permitAll()
    .anyRequest().authenticated()
);
```

default CSRF **still requires a token for POST** and may return 403 before the controller ever verifies the signature. To accept partner-server webhooks, you must make **two separate decisions**:

1. Permit POST on the exact route at authorization so it can reach the signature check.
2. Exempt CSRF tokens **only for POST on that exact route** because the request is authenticated by its own signature rather than session cookies.

Servlet configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
SecurityFilterChain webhookAndBrowserChain(HttpSecurity http)
        throws Exception {

    RequestMatcher paymentWebhookPost = request ->
        "POST".equals(request.getMethod())
            && "/integrations/payment-events"
                .equals(request.getServletPath());

    http
        .csrf(csrf -> csrf
            .ignoringRequestMatchers(paymentWebhookPost))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(paymentWebhookPost).permitAll()
            .requestMatchers(HttpMethod.GET, "/register").permitAll()
            .requestMatchers(HttpMethod.POST, "/register").permitAll()
            .anyRequest().authenticated());

    return http.build();
}
```

Although `paymentWebhookPost` is passed to **both** places, each has a distinct effect: one waives CSRF token validation, while the other permits reaching the handler to verify the signature. In apps with custom context paths or servlet mappings, use a compatible matcher and test real `getServletPath()` values.

**Mandatory:** the webhook handler must verify the signature per the partner contract, timestamp, replay protection, tenant, and idempotency **before writing any data**. `permitAll` plus a CSRF exemption is not a webhook authentication mechanism.

Do not use:

```java
// Wrong if session-based web APIs under /api or public forms exist:
http.csrf(csrf -> csrf.ignoringRequestMatchers("/**"));

// Also wrong on a chain handling browser sessions:
http.csrf(csrf -> csrf.disable());
```

### 6.1. Behavior Matrix for the Example

| Request | Authorization | CSRF | What Still Must Be Checked |
|---|---|---|---|
| `GET /register`, anonymous | `permitAll` | Not required | Render page |
| `POST /register`, anonymous, no token | `permitAll` | **Blocked** | Do not create account |
| `POST /register`, anonymous, valid token | `permitAll` | Passes CSRF | Validate payload, abuse controls |
| `POST /integrations/payment-events`, no token | `permitAll` | **Exempt** | Verify signature, replay, business rules |
| Same webhook, invalid signature | `permitAll` | Exempt | **Rejected by verifier** |
| `PUT /integrations/payment-events`, no token | Misses POST permitAll rule | **Not exempt** | Subject to default CSRF/authorization |
| `POST /integrations/payment-events/test`, no token | Misses POST permitAll rule | **Not exempt** | Different route |
| `POST /account/email`, valid session, no token | `authenticated` | **Blocked** | Do not change email |

The essential point is that the same request can **pass authorization yet fail CSRF**, or **be CSRF-exempt yet fail authentication/authorization or business validation**.

## 7. Reactive WebFlux: `permitAll` and `CsrfWebFilter` Are Also Independent

In Spring WebFlux, `authorizeExchange(...permitAll())` permits access at the authorization step without turning off `CsrfWebFilter`. Even when `POST /register` is public, the default CSRF matcher still requires a token.

### 7.1. WebFlux: Public Access, CSRF Retained

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserWebFlux(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/register").permitAll()
            .anyExchange().authenticated())
        // Do not disable CSRF; keep WebFlux default.
        .build();
}
```

Result: anonymous `GET /register` renders the form; anonymous `POST /register` without a token typically returns 403 due to CSRF. In WebFlux, tokens can be exposed via `Mono<CsrfToken>` on the exchange/model depending on your view and repository setup; verify the form or SPA actually retrieves and submits a valid token.

### 7.2. WebFlux: Exact-Route CSRF-Exempt Webhook

In Reactive, use `ServerWebExchangeMatcher` to replace the CSRF requirement rule with "unsafe method **and not the webhook POST**."

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

@Bean
SecurityWebFilterChain mixedWebFlux(ServerHttpSecurity http) {

    ServerWebExchangeMatcher requireCsrf = exchange -> {
        HttpMethod method = exchange.getRequest().getMethod();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean safeMethod =
            method == HttpMethod.GET
                || method == HttpMethod.HEAD
                || method == HttpMethod.TRACE
                || method == HttpMethod.OPTIONS;

        boolean paymentWebhookPost =
            method == HttpMethod.POST
                && "/integrations/payment-events".equals(path);

        return !safeMethod && !paymentWebhookPost
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    return http
        .csrf(csrf -> csrf
            .requireCsrfProtectionMatcher(requireCsrf))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/register").permitAll()
            .pathMatchers(
                HttpMethod.POST, "/integrations/payment-events").permitAll()
            .anyExchange().authenticated())
        .build();
}
```

In this example:

- `POST /register` still requires a CSRF token despite `permitAll`.
- `POST /integrations/payment-events` skips the token, yet must verify signature and replay rules in webhook logic.
- `PUT /integrations/payment-events` still requires a CSRF token because it misses the exemption.
- Other endpoints using sessions/`WebSession` remain CSRF-protected.

Do not copy Servlet's `ignoringRequestMatchers` API onto WebFlux assuming identical DSLs. WebFlux's `requireCsrfProtectionMatcher` **replaces the default CSRF requirement rule**, so the code explicitly preserves the safe-method set; forgetting this would accidentally exempt other POSTs.

## 8. `permitAll`, `authenticated`, and `web.ignoring()`: Which Fits Public Resources?

### 8.1. `permitAll` Fits Public Paths That Still Traverse the Security Chain

Suitable for `GET /register`, `GET /assets/site.css`, or public GET documents. While requiring no login to read, those responses still benefit from Spring Security's security headers policy.

Servlet example:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(
        HttpMethod.GET, "/assets/**", "/register").permitAll()
    .anyRequest().authenticated());
```

Do not use `web.ignoring()` as a blanket rule for all public URLs, since it skips all other Spring Security filters. Even for static resources, bypassing the entire chain should only be chosen after understanding the impact on security headers, CORS, and deployment policies.

### 8.2. `authenticated` Is Not CSRF Protection

Switching `permitAll` to `authenticated` on a session-based endpoint **does not prevent CSRF**. A malicious website can cause a logged-in user's browser to send a request carrying valid cookies. The "logged-in" authorization check passes, so `CsrfFilter` must still block it if the CSRF token is missing.

For instance, `POST /account/email` needs **all three**: authentication, permission to edit the account, and a CSRF token. Sensitive actions may additionally require re-authentication or MFA.

### 8.3. `permitAll` Does Not Verify Webhook Signatures

Letting `POST /integrations/payment-events` past authorization only gives the handler a chance to check the signature. If the handler accepts JSON and updates payment state without verifying the sender, the setup is **insecure** whether CSRF is enabled or disabled.

A properly designed webhook enforces exact route/method, raw-body signature verification per partner contract, timestamps, replay protection, idempotency, and merchant/tenant/order validation.

### 8.4. `csrf.disable()` Is Only Justifiable on Isolated Chains

A dedicated `/api/m2m/**` chain accepting **only** bearer headers or mTLS with no session/cookie fallback may not need CSRF. Disabling CSRF solely for that chain is then a sound decision. The browser chain retains CSRF.

Never equate "stateless" with "no CSRF": a JWT carried in a cookie and used by the server for authentication is still a browser-auto-sent credential, even without `HttpSession`.

## 9. Why Does a `permitAll` Endpoint Still Return 403?

When a public POST returns 403, ask **which component produced the response** rather than reading `permitAll` and assuming configuration is broken.

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Anonymous `POST /register` returns 403, `GET /register` works | Missing or invalid CSRF token | Compare POST with no token / bad token / valid token |
| `POST /register` with valid token still returns 403 | Another auth rule, handler/service, or custom filter | Check request matching and 403 source |
| `POST /integrations/payment-events` returns 403 | Missing CSRF exemption or verifier/authorization rejection | Check method/path matcher and filter logs |
| Bearer mobile API returns CSRF error | Request entered browser chain or missed exemption | Check `securityMatcher`, chain order, and post-proxy path |
| Request gets 302 redirect to login | Entered form-login chain or missing authentication | Check chain selection, entry point, and path |
| OPTIONS preflight rejected | Misconfigured CORS or authentication | Check origin, method, headers, and CORS before auth |
| POST to special path blocked | HTTP firewall or URL normalization | Check `StrictHttpFirewall` and actual path |
| 403 even with CSRF token sent | Token from different session, stale token, wrong header, authorization | Compare token repository, session, request handler, and authorization |

A `403` status alone **is not enough** to prove a CSRF error. Spring Security can deny requests due to missing authorities, firewall rules, or custom filters.

### 9.1. CORS and CSRF Are Different Mechanisms

CORS determines whether scripts on another origin can read responses or send certain preflighted requests. A cross-site HTML form can submit a request without needing to read the response, so CORS never replaces CSRF.

Preflights are typically `OPTIONS`, carry no user credentials, and require no CSRF token by default. Permitting `OPTIONS` with `permitAll` does not emit valid CORS headers on its own. Configure CORS with actual origins, methods, headers, and credentials, typically executing CORS ahead of credential-requiring security layers.

### 9.2. Cookies, SameSite, and Security Headers

`SameSite=Lax` or `Strict` cookies reduce certain cross-site cookie transmissions, yet "same-site" does not mean "same-origin"; subdomains, navigation contexts, and application design still matter.

`HttpOnly` stops JS from reading cookies directly, but browsers still attach them automatically. `Secure` and HSTS enforce HTTPS usage; CSP reduces certain unwanted script execution risks; the HTTP firewall blocks malformed URLs. None of these turns `permitAll` into a CSRF exemption or replaces CSRF tokens on session-backed endpoints.

## 10. Testing Servlet: Public POST and CSRF Are Two Separate Decisions

Assume tests wire Spring Security into `MockMvc`, `GET /register` returns 200, and `POST /register` returns 201 on valid input. `spring-security-test` provides `csrf()`.

### 10.1. Anonymous POST Is Still Blocked Without CSRF

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void anonymousCanOpenRegistrationForm() throws Exception {
    mockMvc.perform(get("/register"))
        .andExpect(status().isOk());
}

@Test
void anonymousCannotPostRegistrationWithoutCsrf() throws Exception {
    mockMvc.perform(post("/register")
            .param("email", "alice@example.test"))
        .andExpect(status().isForbidden());
}

@Test
void anonymousCanPostRegistrationWithCsrf() throws Exception {
    mockMvc.perform(post("/register")
            .with(csrf())
            .param("email", "alice@example.test"))
        .andExpect(status().isCreated());
}

@Test
void anonymousCannotPostRegistrationWithInvalidCsrf() throws Exception {
    mockMvc.perform(post("/register")
            .with(csrf().useInvalidToken())
            .param("email", "alice@example.test"))
        .andExpect(status().isForbidden());
}
```

These tests assume the controller accepts the input and returns 201. If your app requires additional fields or returns 200/204, adjust the fixture accordingly. Ensure tests pass through the real security filter chain; calling the controller directly proves nothing about CSRF.

**Meaning:** `permitAll` lets unauthenticated users pass authorization; only requests with a valid token reach account-creation logic. Testing only 403 without a valid-token positive test fails to rule out handler or authorization bugs.

### 10.2. Testing Webhook Exemptions in Both Directions

For `POST /integrations/payment-events`:

1. Send a request **without a CSRF token** but with a valid webhook signature, fresh timestamp, and new event; it must reach processing logic.
2. Send an invalid signature or a body modified after signing; it must be rejected by the verifier with no state changes.
3. Send `PUT` to the same path or `POST` to a lookalike path; neither may fall under the CSRF exemption.
4. Send `POST /register` without a token; it must still be blocked by CSRF. This catches overly broad exemptions.

To make webhook tests meaningful, don't only assert 2xx/4xx status codes. Explicitly verify that signature validation ran and business services executed only when valid.

## 11. Testing Reactive with `WebTestClient`

Assume `WebTestClient` is wired with Spring Security filters and `POST /register` returns 201 when valid.

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import org.springframework.http.MediaType;

@Test
void reactiveAnonymousPostWithoutCsrfIsRejected() {
    webTestClient.post().uri("/register")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .bodyValue("email=alice%40example.test")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveAnonymousPostWithCsrfCanProceed() {
    webTestClient.mutateWith(csrf())
        .post().uri("/register")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .bodyValue("email=alice%40example.test")
        .exchange()
        .expectStatus().isCreated();
}
```

In real apps, set `Content-Type` and body matching what the handler expects; this example merely demonstrates adding/omitting the CSRF token. Real protection tests with `WebTestClient` must include the actual `SecurityWebFilterChain`; otherwise results prove nothing about how `permitAll` and `CsrfWebFilter` interact.

WebFlux webhook tests must cover the same set: exact-route POST without a token but with a valid signature proceeds, bad signatures are rejected, PUT or lookalike POST paths are not exempted, and `POST /register` still requires CSRF.

## 12. Common Misconceptions

**"`permitAll` means the endpoint is unprotected."** False. It only permits passing authorization; CSRF, security headers, CORS, and other filters in the chain still apply.

**"Any unauthenticated POST needs no CSRF."** False. Registration and login forms are examples of public actions that still need CSRF. Whether tokens are needed and how they are issued depends on the client and credential model.

**"Webhook got 403, so just add `permitAll`."** Not enough. A webhook POST is still checked by the default CSRF matcher. If the webhook uses independent non-browser verification, add a narrow CSRF exemption alongside a signature verifier.

**"A CSRF exemption means the webhook is safe."** False. Dropping CSRF tokens without verifying signatures, timestamps, replays, and event permissions leaves the endpoint open to spoofing.

**"`authenticated` already blocks CSRF."** False. A victim's browser automatically attaches session cookies to requests from malicious sites; CSRF tokens additionally verify legitimate flow origin.

**"Disable CSRF because AJAX forms get 403."** Wrong fix if AJAX uses session cookies. Fix token issuance/submission or matcher config rather than dropping protection.

**"`web.ignoring` is the same as `permitAll`."** False. `web.ignoring` bypasses the Spring Security filter chain altogether; `permitAll` keeps requests inside the chain.

**"OPTIONS must be exempted from CSRF for CORS to work."** OPTIONS is already in the default safe-method group needing no token. CORS must be configured separately; `permitAll` alone does not emit CORS headers.

## 13. Comprehensive Scenario Exercise

An e-commerce app has:

- `GET /register`: displays form for unauthenticated visitors.
- `POST /register`: creates an account.
- `POST /login`: logs in using a session cookie.
- `POST /api/web/orders`: browser session creates an order.
- `POST /integrations/payment-events`: payment server sends HMAC-signed webhook.
- `POST /api/m2m/orders`: mobile sends bearer token in `Authorization`.

The development team writes:

```java
http
    .csrf(csrf -> csrf.disable())
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/register", "/login", "/integrations/**")
            .permitAll()
        .anyRequest().authenticated());
```

**Question:** What risks exist in this configuration and how should it be fixed?

**Analysis:**

1. `permitAll` grants access to pages/forms, but does not require disabling CSRF. `POST /register` and `POST /login` should keep browser-flow CSRF protection.
2. `POST /api/web/orders` uses session cookies and mutates state, so disabling CSRF chain-wide is dangerous.
3. `POST /integrations/payment-events` can combine authorization `permitAll` to reach the verifier with an **exact method/path** CSRF exemption. An HMAC, timestamp, anti-replay, and idempotency verifier must reject forged events.
4. `POST /api/m2m/orders` can skip CSRF only if the server authenticates strictly via bearer headers with zero cookie/session fallback. Split a dedicated bearer-only security chain.
5. Add tests for public POSTs with missing/invalid/valid tokens, browser orders with/without tokens, webhooks with valid/invalid signatures, and cookie-only rejections on mobile endpoints.

A proper fix keeps **CSRF enabled on the browser chain**, adding only a narrow exemption for the verified webhook. The M2M bearer-only branch should have its own chain and authentication contract if exempted from CSRF. Every request still requires appropriate authentication/authorization for business operations.

## 14. Review Checklist

- [ ] **Authorization** and **CSRF protection** are clearly separated in endpoint design.
- [ ] `permitAll` is never assumed to bypass `CsrfFilter`/`CsrfWebFilter`.
- [ ] Public browser POSTs (registration, login, forms) evaluate CSRF appropriately for their model.
- [ ] Default CSRF still protects POST/PUT/PATCH/DELETE in the browser-session chain.
- [ ] For webhooks, `permitAll` only opens the path to the verifier; CSRF exemption is narrow and signature checks are mandatory.
- [ ] For bearer-only APIs, absence of cookie fallback is proven before disabling CSRF on a dedicated chain.
- [ ] `/public/**` or `/api/**` are never used as uninventoried default exemptions.
- [ ] `web.ignoring()` is not substituted for `permitAll` when Spring Security filters and headers must remain active.
- [ ] Security chain matchers and CSRF matchers are evaluated independently with exact methods and routes.
- [ ] Servlet uses proper `HttpSecurity`/`RequestMatcher`; Reactive uses `ServerHttpSecurity`/`ServerWebExchangeMatcher`.
- [ ] Tests cover anonymous POSTs with missing/invalid/valid CSRF tokens, plus webhooks with and without valid signatures.
- [ ] Tests prove routes outside exemptions remain protected by CSRF.
- [ ] 401, 403, login redirects, and CORS preflights are distinguished via logs/filter traces.
- [ ] CORS, SameSite, CSP, HSTS, HTTP firewall, and sessions are reviewed in their respective roles.

**Remember:** **`permitAll` means only "allowed past the authorization step."** It does not mean "exempted from CSRF checks." Keep tokens for browser forms; combine appropriate authorization with exact CSRF exemptions for independently verified webhooks; and isolate authentication boundaries and tests for bearer-only APIs. This principle holds consistently across both Servlet and Reactive stacks.
