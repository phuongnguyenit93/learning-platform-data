# Identifying State-Changing Endpoints and Calling Client Types

> **Chapter:** CSRF Protection Scope  
> **Context:** Spring Security HTTP Protection — accurately identifying requests that require CSRF protection before configuring, testing, or exempting them for Servlet and Reactive stacks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Inventory endpoints capable of changing application state, including endpoints that do not follow familiar REST naming conventions.
2. Distinguish between **HTTP method**, **actual endpoint behavior**, **client type**, and **credential transmission mechanism** when assessing CSRF risk.
3. Decide which endpoints require CSRF checks, which can be exempted under specific conditions, and which cases require API redesign.
4. Apply this classification to Spring MVC/Servlet and Spring WebFlux/Reactive, then verify it through tests with and without a CSRF token.

Key takeaway: **CSRF occurs when an attacker-controlled page can cause a victim's browser to send a request carrying credentials automatically attached by the browser**, thereby performing an action the victim did not intentionally initiate. Therefore, looking solely at the URL, HTTP method, or an "REST API" label is not enough to determine protection scope.

## 2. Identifying Actual Endpoint Behavior

### 2.1. What Does "State-Changing" Include?

A request must be reviewed if it can create, modify, or delete data, or trigger an action with lasting effects:

- Creating orders, transferring funds, updating profiles, changing passwords, or modifying access permissions.
- Logging in, logging out, altering sessions, linking accounts, or confirming transactions.
- Sending emails, launching background jobs, requesting data exports, or recording terms acceptance.
- Executing a GraphQL **mutation**, invoking a data-modifying RPC, or sending commands via a generic endpoint like `POST /actions`.

Distinguish between **technical data recording** and **sensitive actions**: logging access or incrementing an observability counter does not automatically mean every GET request must use a CSRF token. However, if a GET triggers a meaningful side effect on a user's data, account, or resources, that is a design flaw that must be fixed. For each endpoint, inspect the handler code, async tasks, emitted events, and calls to downstream systems; the controller name may not reflect all side effects.

### 2.2. HTTP Method Conventions and Spring Security Defaults

According to HTTP semantics:

| Method | Expected Semantics | Initial CSRF Assessment |
|---|---|---|
| `GET`, `HEAD` | Read resources; produce no intentional state-changing effects | Spring Security does not require a CSRF token by default |
| `OPTIONS`, `TRACE` | Communication capability/diagnostics; not used to mutate data | Does not require a CSRF token by default |
| `POST` | Create data, submit commands, log in, mutations, etc. | Requires a CSRF token by default |
| `PUT`, `PATCH` | Replace or update data | Requires a CSRF token by default |
| `DELETE` | Delete resources or terminate sessions | Requires a CSRF token by default |

In the default CSRF configuration, Spring Security protects HTTP methods **other than** `GET`, `HEAD`, `TRACE`, and `OPTIONS`. This is a method-based rule, **not** a mechanism that automatically analyzes the actual side effects of a controller.

Two important consequences:

- `GET /orders/42/cancel` that cancels an order is an unsafe endpoint even though it uses GET. You should not "fix" it by forcing a token onto GET while keeping the same design; instead, switch to an appropriate POST/DELETE, enforce authorization checks, and keep GET read-only.
- `POST /reports/search` may only query data, yet under the default matcher it is still CSRF-protected. You should not blanket-exempt POST requests just because some endpoints are read-only; clarify why POST is used and audit the entire authentication mechanism.

**Do not equate "idempotent" with "safe against CSRF."** PUT or DELETE may be idempotent in their repeated outcome, yet they still change state and require protection when the browser automatically sends credentials.

## 3. Classifying Clients and Credentials

To determine CSRF risk, the most valuable question is: **Will the browser automatically attach valid credentials when an untrusted origin causes the request to be made?**

| Client Type and Authentication Method | How Are Credentials Sent? | Common Decision |
|---|---|---|
| Server-rendered pages, HTML forms, session-based login | Browser automatically attaches the session cookie when cookie policy allows | **Requires CSRF** for state-changing operations |
| SPA calling backend/BFF using session or access token stored in a cookie | Browser handles cookies automatically | **Requires CSRF**; SPAs typically transmit the token via a request header |
| Browser using HTTP Basic/Digest cached and resent by the user agent | Browser may automatically send credentials | **Has CSRF risk**; must not be exempted by default |
| SPA attaching a bearer token in `Authorization` via application code | Only when client code explicitly adds the header; typical attackers cannot read the token | May not need CSRF **if** the endpoint accepts only this authentication scheme and has no other auto-sent cookies/credentials |
| Mobile/native applications using bearer tokens | Application builds requests/headers explicitly | Browser-style CSRF generally does not apply; still requires authentication, authorization, and token protection |
| Backend-to-backend calls using OAuth2 client credentials, mTLS, or signing keys | Server explicitly attaches credentials | Usually does not need CSRF; must authenticate the calling machine and enforce authorization |
| Third-party webhooks, e.g., payment gateways | External server sends signed requests | Can be exempted from CSRF **on the exact endpoint** after implementing signature, freshness, and replay checks |
| Hybrid endpoints: web session cookie **and** mobile bearer on the same URL | Varies by request; sometimes includes auto-sent credentials | **Do not** exempt based on an "API" label; analyze every authentication path and security chain selection |

Two concepts must be kept distinct:

- **A cookie containing a JWT is still a cookie.** Even if the backend is "stateless" in the sense of storing no server-side session, if the browser automatically sends a cookie containing a JWT and the server uses it for authentication, the endpoint still carries CSRF risk.
- **A bearer token in a header is not automatically safe in every respect.** It can mitigate CSRF under the mechanism above, but XSS, token leakage, misconfigured CORS, and broken authorization remain distinct risks. Where the token is stored also requires its own security evaluation.

With `fetch`, the `credentials` option affects whether cookies are sent in requests from the **legitimate page**. However, you must not infer that using `credentials: "omit"` in one API call prevents a malicious page from initiating a different request. You must evaluate cookies, origins, SameSite policies, server configuration, and all actual call paths.

### 3.1. What Can an Attack Request Look Like?

Suppose a user has logged into `bank.example` with a session cookie and the server accepts:

```http
POST /transfers HTTP/1.1
Host: bank.example
Cookie: SESSION=<victim's cookie>
Content-Type: application/x-www-form-urlencoded

to=attacker&amount=1000000
```

A malicious page can trick the browser into submitting a POST form to this endpoint. The attacker **does not need to read** the response to cause the side effect. Whether the browser actually attaches the cookie also depends on SameSite, domain, navigation context, and related policies; those defense layers are important, but they cannot substitute for properly identifying endpoints.

If the backend requires a CSRF token bound to a valid session/context, a malicious page cannot simply fabricate a valid value to complete the request. The token must be transmitted via an appropriate mechanism (typically a hidden form input or a custom header in an SPA).

## 4. Inventorying Endpoints: URLs Are Not Granular Enough

The unit to inventory is the **combination of method + route + side effect + client + authentication path**. One route can have multiple methods; the same endpoint can be called by multiple client types.

Illustrative table for an e-commerce platform:

| Endpoint | Side Effect | Client & Auth | CSRF and Notes |
|---|---|---|---|
| `GET /products` | Look up products | Browser, mobile, public | No token required by default; must not allow data modification |
| `POST /orders` | Create an order | SPA/BFF, session cookie | Requires CSRF token and order creation authorization check |
| `PATCH /account/email` | Change email | Browser, session cookie | Requires token; may require user re-authentication |
| `POST /login` | Create login session | Form in browser | Must consider **login CSRF**, even though no prior login session exists |
| `POST /logout` | Terminate session | Form/browser, session cookie | Protect logout operation; avoid GET-based logout |
| `POST /api/orders` | Create an order | Mobile, bearer header **only** | Can exempt CSRF on a separate API/chain if it does not accept cookies |
| `POST /webhooks/payments` | Update payment status | Payment gateway server, signed request | Conditional exemption; must verify signature, timestamp/replay, and business validity |
| `POST /graphql` | Query **or** mutation | Browser session cookie | If the same route handles mutations, treat as potentially state-changing; default matcher protects POST |
| `GET /reports/run?notify=true` | Run job and send email | Browser, session cookie | **Design flaw:** move action to a protected POST; keep GET read/status-only |
| `POST /events` | Record public event | Unauthenticated browser | Consider spam, quotas, and caller origin; CSRF does not replace abuse controls |

For login, CSRF can force a victim to log into an **attacker-controlled account** (login CSRF), causing them to inadvertently record data or perform transactions on the wrong account. Thus, the rule "not logged in yet means no CSRF needed" is incorrect.

For SSO callbacks (OAuth2/OIDC/SAML), the confirmation flow typically relies on protocol-level protections such as `state`, `nonce`, signatures, and request/response binding. Do not exempt a callback merely because it comes from an identity provider; understand the exact protection mechanism of each protocol flow.

### 4.1. Inventory Template for Code Reviews

| Field | Question to Answer |
|---|---|
| Method + route | Which combinations are actually exposed by the app, gateway, or router? |
| Actual effect | Does it create/modify/delete data, run a job, or produce side effects? |
| Client | HTML form, SPA, native app, CLI, webhook, or backend? |
| Authentication | Session cookie, JWT cookie, Basic, Bearer header, mTLS, signature? |
| Auto-attachment | Can the browser automatically send credentials when a request originates from another page? |
| Existing defenses | CSRF token, SameSite cookie, Origin/Referer check, signature verification, OAuth state, etc.? |
| Decision | Keep default protection, change HTTP method, split security chains, or apply conditional exemption? |
| Test evidence | No token: what happens? Valid token: what happens? Do legitimate clients still work? |

Sources to audit include Spring MVC `@RequestMapping`/`@PostMapping`/`@PutMapping`/`@PatchMapping`/`@DeleteMapping`, WebFlux annotated controllers and functional routers, HTML forms, `fetch`/Axios client calls, Swagger/OpenAPI specs, reverse proxy/API gateway routes, and indirectly triggered tasks. Cross-check declarations against actual execution flows; pay special attention to "hidden" endpoints such as password changes, MFA setup, email changes, admin actions, and logout.

## 5. CSRF Evaluation Decision Flow

```mermaid
flowchart TD
    A["A specific method + endpoint"] --> B{"Does it change state or cause sensitive effects?"}
    B -- "No" --> C["Keep safe HTTP semantics; review other risks"]
    B -- "Yes" --> D{"Using GET/HEAD/OPTIONS/TRACE?"}
    D -- "Yes" --> E["Redesign method/route to an appropriate unsafe operation"]
    D -- "No" --> F{"Can the endpoint be called from a browser?"}
    E --> F
    F -- "Yes" --> G{"Any auth path via cookie, Basic, or auto-sent credentials?"}
    G -- "Yes" --> H["Protect with CSRF; test tokens and sessions"]
    G -- "No" --> I["Verify explicit token/header-only auth; test with no cookie fallback"]
    F -- "No" --> J["Verify machine-client protections: signature, bearer, mTLS, replay"]
    I --> K["If exempted, scope strictly by route/method/security chain"]
    J --> K
    H --> L["Run actual tests and update the inventory table"]
    K --> L
```

If a single route accepts both session cookies and bearer tokens, the handling must remain consistent across **all** requests hitting that route. A bearer-based path that is safer against CSRF does not eliminate the cookie-based path on the same route. You should separate endpoints or security chains by authentication model; if applying a custom CSRF matcher, verify thoroughly that no cookie-authenticated branch is left unprotected.

## 6. Connecting to Spring Security Configuration

### 6.1. Servlet: `CsrfFilter` and `SecurityFilterChain`

In the Servlet stack, Spring Security uses `CsrfFilter` within the security filter chain. When CSRF is enabled (the default in standard web configurations), a token is required for unsafe methods. The token is typically bound to the session via `HttpSessionCsrfTokenRepository`; SPA applications may choose `CookieCsrfTokenRepository` or another token distribution strategy suited to their architecture.

**Keep defaults first; exempt an endpoint only with concrete justification.** The example below illustrates a machine-called POST webhook that does not use browser cookies and already has valid signature verification implemented by the application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    RequestMatcher paymentWebhook = request ->
        "POST".equals(request.getMethod())
            && "/webhooks/payments".equals(request.getServletPath());

    http.csrf(csrf -> csrf
        .ignoringRequestMatchers(paymentWebhook)
    );

    // Authentication/authorization rules and webhook signature verification
    // must still be implemented separately.
    return http.build();
}
```

Meaning of this snippet: only POST requests to the webhook path bypass CSRF; this **does not** automatically permit the request or treat it as authenticated. Matching `getServletPath()` assumes the servlet receives the URL exactly as shown; with custom context paths, servlet mappings, or reverse proxies, verify the actual routed path. Depending on how multiple `SecurityFilterChain` beans are structured and your Spring Security version, select the appropriate matcher and test chain ordering.

For server-rendered pages, integrate views/forms to submit the token along with POST requests. For SPAs using session cookies, the backend needs a way to issue/read the CSRF token and the client must send it back via a header. When using `CookieCsrfTokenRepository`, choose token handling compatible with the request handler and BREACH protection mechanism in your running Spring Security version; do not assume simply copying the cookie into a header works for every configuration.

**Do not use** global `csrf.disable()` just because the application has `/api/**` paths. APIs called from a browser and authenticated via cookies remain vulnerable to CSRF.

### 6.2. Reactive: `CsrfWebFilter` and `SecurityWebFilterChain`

In WebFlux, the corresponding component is `CsrfWebFilter` inside `SecurityWebFilterChain`, using an asynchronous CSRF token mechanism. The default repository is typically based on `WebSessionServerCsrfTokenRepository`. The principles for identifying endpoints **remain unchanged**:

- `RouterFunction`, annotated WebFlux controllers, and WebSocket/streaming routes must be inventoried by their actual behavior.
- POST/PUT/PATCH/DELETE requests using web session cookies must be protected and supplied with an appropriate token.
- Machine-to-machine call paths can be exempted with a dedicated matcher if they authenticate independently without carrying session cookies.
- Skipping CSRF in a `SecurityWebFilterChain` must be evaluated by `securityMatcher`/filter chain scope, not by a "Reactive API" label.

For WebSockets, the GET handshake has distinct characteristics: the default HTTP CSRF matcher is not sufficient to protect post-connection operations. You must check Origin, authenticate the connection, and apply protections specific to the messaging technology in use (for instance, protecting STOMP/SockJS connections that use session cookies). Flag this separately in the inventory rather than lumping it together with read-only GETs.

## 7. Testing the Identified Scope

For a state-changing endpoint using session cookies, run at least three scenarios: an authenticated request **without** a token, a request with an **invalid** token, and a request with a **valid** token. The typical expected result is **403 Forbidden** for the first two cases and business-logic handling for the last; the application may have other filters or authentication requirements affecting the final outcome. Explicitly supply a user/session in tests to avoid getting a 401 or login redirect and mistaking it for working CSRF protection.

### 7.1. Servlet with MockMvc

Example using `spring-security-test` and an order creation endpoint returning 2xx when input is valid:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void rejectsOrderCreationWithoutCsrfToken() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice")))
        .andExpect(status().isForbidden());
}

@Test
void acceptsValidCsrfTokenForOrderCreation() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice"))
            .with(csrf()))
        .andExpect(status().is2xxSuccessful());
}

@Test
void rejectsInvalidCsrfToken() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Depending on your system, pass the request body, user authorities, and business constraints so the 2xx test is meaningful. Also verify that read-only GETs work normally without a CSRF token, and that any endpoint previously performing side effects via GET has been corrected to the proper method.

### 7.2. Reactive with WebTestClient

With Spring Security's WebFlux test fixtures, you can test the same semantics:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactivePostRequiresCsrfToken() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactivePostAcceptsCsrfToken() {
    webTestClient.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().is2xxSuccessful();
}
```

Tests for both stacks must pass through the actual security filter chain rather than invoking the controller/service directly. If the test setup bypasses the filters, the results do not prove that CSRF protection is enforced.

### 7.3. Test Matrix to Prevent Accidental Exemptions

| Scenario | Expected Outcome to Verify |
|---|---|
| Browser session, state-changing POST, no token | Blocked by CSRF |
| Browser session, POST, wrong token or wrong context | Blocked |
| Browser session, POST, valid token | Proceeds to authentication, authorization, and business logic |
| Browser session, read-only GET, no token | Not rejected solely for missing token |
| Mobile/backend bearer-only, POST to dedicated API | Works via bearer auth; does not depend on CSRF token **if intentionally exempted** |
| Validly signed webhook, POST to dedicated endpoint | Not blocked by CSRF; must pass signature verification and replay checks |
| Webhook with invalid signature or replayed request | Rejected by webhook protection mechanism |
| Browser request with cookie sent to supposedly bearer-only endpoint | Cookie is not accepted as a credential; creates no CSRF shortcut |
| Mixed route or multiple methods on the same URL | Matcher covers the right methods and misses no auto-auth path |

In particular, when testing a "cookie-less API" case, intentionally send a valid session cookie along with the request. If the backend still authenticates via the cookie, the exemption criteria are not met.

## 8. Common Misconceptions and How to Diagnose Them

**"The API returns JSON, so there's no CSRF."** Response format does not determine risk. An SPA calling a JSON API with a session cookie is a classic case that requires protection.

**"CORS already blocks unknown sites, so no token is needed."** CORS primarily controls whether scripts from another origin can read responses and whether certain requests require preflight. Cross-site HTML forms or simple requests can be sent without reading the response. CORS does not replace CSRF protection.

**"Having SameSite=Lax/Strict is enough."** SameSite reduces how often cookies accompany cross-site requests, but the "site" boundary differs from "origin," and navigation flows, subdomains, compatibility, and application design must be considered. Treat SameSite as a defense-in-depth layer.

**"POST requires login and permission checks, so it's fine."** The victim's own credentials allow an attack request to pass authentication and authorization. CSRF additionally verifies that the request originated from a legitimate application flow.

**"Adding @CrossOrigin or enabling credentials is enough."** Permissive CORS can make things worse, while strict CORS still cannot substitute for CSRF evaluation.

**"All /api/** endpoints are stateless."** Stateful vs. stateless is not a sufficient criterion. Verify whether the backend actually accepts a session cookie or JWT cookie and whether the browser sends it automatically.

**"Getting 403 definitely means CSRF."** A 403 can also come from authorization, firewall rules, other policies, or custom filters. Inspect Spring Security logs, filter/chain order, method/route, token repository, header name, session, and request handler mechanism. In tests, compare the same user/permissions with a missing, invalid, and valid token to isolate the cause.

## 9. Scenario Exercise

A system has four flows:

1. A web UI at `shop.example` sends `POST /api/orders` using a `SESSION` cookie.
2. An Android app sends `POST /api/orders` using a bearer token in the `Authorization` header.
3. A payment gateway sends `POST /integrations/payment-callback` with a request signature.
4. An admin page currently uses `GET /admin/users/42/deactivate` to deactivate an account.

**Question:** Can you configure `csrf.disable()` for all endpoints starting with `/api`? How should each flow be handled?

**Answer Analysis:**

- **Flow 1:** Cannot be exempted merely because of `/api`; the session cookie is sent automatically by the browser, so the order-creation POST requires a CSRF token.
- **Flow 2:** Can use a separate bearer-only API/chain and be exempted from CSRF if cookie-based authentication is genuinely absent, while still enforcing bearer token authentication and authorization.
- **Flow 3:** Exempt only the specific callback and verify the signature, request freshness, transaction ID, and idempotency/duplicate-processing rules.
- **Flow 4:** Change to an appropriate POST/PATCH, require a CSRF token if admins log in via cookies, and enforce admin authorization. Do not keep state-changing actions on GET.

Further discussion: If the server in Flow 2 has a filter that falls back to the session cookie when no bearer token is present, the exemption becomes unsafe. You must remove that fallback or redesign the security chain before concluding the endpoint needs no CSRF protection.

## 10. Scoping Completion Checklist

- [ ] Every endpoint has a **method + route + behavior** record; forms, GraphQL, RPC, callbacks, and implicit endpoints are included.
- [ ] Any state-changing operations over GET/HEAD/OPTIONS/TRACE have been redesigned.
- [ ] Every client is documented by how it **actually sends credentials**; session cookies, JWT cookies, Basic auth, and bearer headers are all checked.
- [ ] Every endpoint where the browser may automatically send credentials has a CSRF token plan or an explicitly evaluated equivalent defense.
- [ ] Every exemption is scoped to the exact endpoints/chains and has alternative authentication and authorization controls.
- [ ] Tests exist for missing tokens, invalid tokens, valid tokens, and anti-cookie-fallback checks on bearer-only paths.
- [ ] Servlet `CsrfFilter` or Reactive `CsrfWebFilter` is actually present in the chain handling the requests.

**Remember:** Decide CSRF scope based on **request side effects and how credentials are attached**, then choose matchers, token repositories, and tests. "Enabling or disabling CSRF" is merely an implementation step after establishing an accurate endpoint and client map.
