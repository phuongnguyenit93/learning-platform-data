# Protecting Forms Against CSRF

## Objectives

In an MVC web application, browsers normally send login session cookies automatically alongside requests to the server. While convenient, this introduces a risk: another website can cause the browser to send a request to an application where the user is already logged in, even when the user did not intentionally perform that action. This situation leads to Cross-Site Request Forgery (CSRF).

CSRF protection helps the server determine whether a state-changing request carries valid proof from the application itself. For MVC applications using sessions and cookies, a common safeguard is a CSRF token attached to forms or headers and verified by the server before processing.

This lesson covers the attack mechanism, token usage, integrating Spring Security with HTML forms and frontend JavaScript, the role of the `SameSite` cookie attribute, request origin checks, API and webhook exceptions, and testing strategies.

After studying this lesson, learners can:

- Explain CSRF and the conditions required for an attack to succeed.
- Identify state-changing requests that require protection.
- Design CSRF token flows for HTML forms and AJAX requests.
- Configure Spring Security to protect state-changing endpoints.
- Distinguish CSRF tokens, session cookies, CORS, and XSS.
- Use `SameSite`, `Origin`, and Fetch Metadata as defense-in-depth layers.
- Define narrow exceptions for APIs or webhooks without disabling protection application-wide.
- Test requests with missing, invalid, and valid tokens.

## 1. What Is CSRF?

Cross-Site Request Forgery is an attack in which an attacker causes a user's browser to send a request to an application where the user is already logged in. The browser may automatically attach session cookies or credentials stored under automatic-submission rules. The server sees a request with a valid session and can mistake it for an intentional user action.

The attacker does not necessarily need to read the response. Simply causing the browser to send a request with side effects is enough to cause harm.

### An Illustrative Scenario

Suppose a user is logged into a bank at `bank.example`. The browser holds a session cookie for that domain. The user opens another page controlled by an attacker. That page contains a form that automatically submits to the bank:

    <form action="https://bank.example/transfers" method="post">
        <input type="hidden" name="recipient" value="attacker">
        <input type="hidden" name="amount" value="1000000">
    </form>
    <script>
        document.forms[0].submit();
    </script>

When the browser submits the form, it can attach the session cookie for `bank.example`. If the server checks only the login cookie without CSRF protection, the request may be processed as a legitimate money transfer.

The attacking page usually cannot read the response due to the same-origin policy, yet that does not prevent the browser from sending the request nor does it stop the server from executing side effects.

### Typical Conditions for CSRF

A CSRF attack typically requires these conditions:

1. The user is authenticated with the target application.
2. The browser automatically sends credentials, usually a session cookie.
3. The application accepts state-changing requests without verifying valid origin or intent.
4. The attacker has a way to make the browser issue a matching request, such as an HTML form or a simple request.

A CSRF token adds a secret value that external sites cannot deduce to forge a valid request. The server processes the operation only after verifying the token successfully.

## 2. Why Isn't a Login Cookie Enough?

A session cookie proves the request belongs to an authenticated session. It does not prove the user intentionally clicked a button or submitted a form on the legitimate UI.

Browsers manage cookies by domain, path, expiry, and security attributes. When a request matches cookie rules, the browser can attach the cookie automatically without external-page JavaScript needing to read its value.

Consequently, the server needs additional proof tied to the UI or application session. The CSRF token fills this role.

### A CSRF Token Is Not a Login Token

| Type | Purpose | Usage |
|---|---|---|
| Session cookie / access credential | Identifies an authenticated session or identity | Browser sends it per authentication rules |
| CSRF token | Proves a state-changing request carries a valid token from the application | Form or JavaScript sends an extra token; server verifies |

Do not use CSRF tokens in place of authentication or authorization. Possessing a valid token does not mean a user is authorized to modify a resource. The server must still authenticate and enforce permissions per use case.

### CSRF Can Affect Many Operations

Any state-changing operation must be considered, such as:

- Transferring money or creating payments.
- Changing email, password, or profile information.
- Creating, updating, or deleting data.
- Changing permissions, roles, or configuration.
- Subscribing, unsubscribing, or confirming transactions.
- Logging out or logging in via a flow that affects session state.

Financial operations are not the only ones needing protection. Even minor state changes can cause harm when triggered unintentionally.

## 3. Core Principle: GET Must Not Change State

HTTP defines several methods with safe semantics, commonly including GET, HEAD, and OPTIONS. Requests using these methods should not instruct the server to perform business state changes.

Never create endpoints like:

    GET /account/delete
    GET /orders/42/cancel
    GET /transfer?to=attacker&amount=1000000

These URLs can be hit by browsers, crawlers, prefetchers, preview bots, or users simply opening a link. If GET produces side effects, the application creates an extra CSRF surface and breaks HTTP caching/tooling semantics.

Use POST, PUT, PATCH, or DELETE for state-changing operations and protect them with CSRF tokens when using automatic credential mechanisms like cookies. Using an unsafe method does not stop CSRF by itself; it clearly identifies which requests require token verification.

| Intent | Typical Method | CSRF Token Needed with Session Cookie? |
|---|---|---|
| View list or details | GET | No |
| Create resource | POST | Yes |
| Full update | PUT | Yes |
| Partial update | PATCH | Yes |
| Delete resource | DELETE | Yes |
| Render confirmation form | GET | No, if read-only |
| Confirm operation | POST | Yes |

If a GET endpoint genuinely modifies data, redesign the endpoint's semantics before looking for ways to attach a token to it.

## 4. How Does a CSRF Token Work?

A common implementation is the Synchronizer Token Pattern. The server generates an unpredictable token and binds it to the user's session or server-side state. The UI receives the token via an HTML form or a secure bootstrap mechanism. When submitting a state-changing request, the client sends the token back. The server compares the received token against the expected token and rejects the request if it is missing or invalid.

    User opens form
          |
          v
    Browser GET /profile/edit
          |
          v
    Server generates / retrieves CSRF token
          |
          v
    HTML form contains hidden token
          |
          v
    User submits form
          |
          | POST + session cookie + CSRF token
          v
    CSRF filter verifies token
          |
          +---- valid token ----> Controller / Use Case
          |
          +---- missing/invalid -> 403 Forbidden

The token provides additional proof that external sites normally cannot obtain due to the same-origin policy. An outside site can cause the browser to send cookies, but it cannot read legitimate page content to extract the token embedded in forms or bootstrap requests.

### Requirements for Tokens

A CSRF token should:

- Be unpredictable and generated using a cryptographically secure random source.
- Be bound to the appropriate session or security context.
- Be verified on the server before executing side effects.
- Not be treated as an authentication credential or access permission.
- Never appear in URLs, logs, analytics, or shared links.
- Have its lifecycle managed consistently on login, logout, or session rotation.

In most applications, use the security framework's built-in mechanism instead of generating tokens and writing filters yourself. Frameworks already handle storage, comparison, rotation, and request integration details.

### Per-Session vs. Per-Request Tokens

Some implementations keep a token stable across a session; others rotate tokens per request or per flow. Per-session tokens usually work more smoothly across multiple tabs and concurrent open forms. Constantly rotating tokens can break older forms or parallel actions unless compatibility handling is built in.

Do not impose a one-time token policy unless the application has a clear requirement for it. Follow framework behavior and test multi-tab usage, stale forms, re-login, and logout.

## 5. Two Common Token Implementation Patterns

### Synchronizer Token Pattern

The server stores the token in the session or a session-bound state store. When rendering a form, the server embeds the token in a hidden input. Upon receiving POST/PUT/PATCH/DELETE, the filter reads the token from the request and compares it with the session's token.

Advantages:

- The server controls the token and its lifecycle.
- Fits server-side session MVC applications naturally.
- The token does not need to reside in a cookie readable by JavaScript.

Limitations:

- Requires managing sessions or corresponding server state.
- Frontend JavaScript needs a way to obtain and send the token in headers.
- Requires handling tokens when sessions are created or rotated.

### Double Submit Cookie Pattern

The server sets a cookie containing the CSRF token. The client sends the same value back in a header or form field. The server verifies that the two values match. A stronger variant signs the token or binds it to the session to prevent attackers from planting arbitrary cookies.

Advantages:

- Can fit certain frontends that do not use server-side sessions.
- The server can validate tokens from cookie and request without storing separate per-session tokens.

Limitations:

- The token cookie may need to be read by JavaScript, so `HttpOnly` cannot be set on that CSRF cookie.
- Requires defending against cookie injection and ensuring proper token validation.
- Configuration must align with the framework and how the frontend sends headers.

Do not confuse a CSRF token cookie with the session cookie. The session cookie must still be protected with `HttpOnly`, `Secure`, and appropriate `SameSite`. If a CSRF cookie must be readable by JavaScript, configure only the CSRF cookie that way; never make the session cookie readable by JavaScript.

## 6. Protecting HTML Forms in Spring MVC and Spring Security

Spring Security provides CSRF protection for servlet applications and enables it by default in standard web configurations. The CSRF filter validates tokens on unsafe requests before they reach the Controller.

Example configuration keeping CSRF protection explicit:

    @Configuration
    @EnableWebSecurity
    public class SecurityConfig {

        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http)
                throws Exception {

            return http
                    .authorizeHttpRequests(auth -> auth
                            .requestMatchers("/login", "/assets/**").permitAll()
                            .anyRequest().authenticated())
                    .csrf(Customizer.withDefaults())
                    .build();
        }
    }

`Customizer.withDefaults()` keeps the default CSRF configuration. In standard servlet setups, Spring Security uses a session-backed token repository. Never call `csrf(csrf -> csrf.disable())` just to get a POST form working; verify whether the form sends the token.

### Adding the Token to Forms

When Spring MVC, Spring Security, and the template engine are integrated properly, the framework can automatically inject hidden CSRF inputs into unsafe forms. Verify the actual HTML rendered in the browser and the behavior of your framework version.

If you need to declare the token explicitly in Thymeleaf, use the `_csrf` request attribute:

    <form th:action="@{/profile}"
          th:object="${profileForm}"
          method="post">

        <input type="hidden"
               th:name="${_csrf.parameterName}"
               th:value="${_csrf.token}">

        <label for="displayName">Display name</label>
        <input id="displayName"
               type="text"
               th:field="*{displayName}">

        <button type="submit">Save changes</button>
    </form>

`_csrf.parameterName` is the parameter name expected by the server; `_csrf.token` is the token issued for the request/session by the framework. Use the exact attributes provided by Spring Security rather than inventing custom parameter names or values.

With JSP or other template engines, accessing the token may differ. What matters is that the hidden input renders inside the form and the request sends back the matching name and value.

### Login Forms Also Need Consideration

CSRF does not apply only after a user logs in. Login CSRF can trick a victim into logging into an attacker-controlled account and accidentally saving private data into that account. Preserve protection on login flows per Spring Security configuration and check tokens on custom login forms.

Logout is also a session-state-changing operation. Use POST for logout and keep CSRF protection enabled. Do not create a GET link to log out.

### When the Token Is Missing or Invalid

Spring Security typically rejects requests lacking a valid token with `403 Forbidden`. Controllers and Application Services do not execute for requests rejected by the filter. Users may need to reload the form to obtain a fresh token or log in again if their session expired.

Never expose the expected token or received token value in error messages or logs.

## 7. Sending Tokens from JavaScript or SPAs

A JavaScript frontend may send state-changing requests via `fetch` or HTTP libraries. When using session cookies, the browser still sends cookies automatically, so requests must include the CSRF token in a header per server contract.

One setup uses Spring Security's `CookieCsrfTokenRepository`:

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().authenticated())
                .csrf(csrf -> csrf
                        .csrfTokenRepository(
                                CookieCsrfTokenRepository.withHttpOnlyFalse()))
                .build();
    }

This configuration uses the `XSRF-TOKEN` cookie so the frontend can read the token and send it back via the `X-XSRF-TOKEN` header per repository defaults. `withHttpOnlyFalse()` applies to the CSRF cookie so JavaScript can read it; never apply it to the session cookie.

Example request:

    const response = await fetch("/api/profile", {
      method: "PATCH",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-XSRF-TOKEN": csrfToken
      },
      body: JSON.stringify({
        displayName: "Lan Nguyen"
      })
    });

In this example, `csrfToken` must be read from the cookie or a bootstrap mechanism designed by the application. Never hardcode tokens into JavaScript, take tokens from URLs, or store them in publicly shared locations.

### Notes on Modern Spring Security

Recent Spring Security versions may use deferred tokens and BREACH protection that encodes tokens when exposed via request attributes. When building an SPA, configure `CsrfTokenRequestHandler` and token-refresh flows according to your exact version's documentation. The cookie repository may hold the raw token value while values exposed to forms/request attributes are masked for response protection.

After login or logout, tokens may be rotated or cleared along with the session. The SPA must fetch a fresh token before the next state-changing request. Test the real flow instead of assuming an old cookie token remains valid.

### Never Send Tokens in URLs

Avoid patterns like:

    POST /api/profile?csrfToken=secret-value

URLs can appear in browser history, access logs, proxy logs, analytics, `Referer` headers, or monitoring systems. Keep tokens in hidden form fields or headers per framework conventions.

## 8. SameSite Cookies as a Defense-in-Depth Layer

The `SameSite` attribute controls when browsers send cookies in cross-site request contexts.

| Value | General Behavior | Impact |
|---|---|---|
| `Strict` | Cookie sent only in same-site contexts | Strongly curtails cookie sending on cross-site navigations, but can affect external links |
| `Lax` | Cookie sent in some same-site contexts and safe top-level navigations | Usually balances usability and protection; does not replace CSRF tokens |
| `None` | Allows sending cookies cross-site | Requires `Secure` in modern browsers and demands careful CSRF handling |

Session cookies should be configured with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes:

- `Secure`: sends the cookie over HTTPS only.
- `HttpOnly`: prevents JavaScript from reading the cookie directly.
- `SameSite`: restricts cookies in certain cross-site requests.

### Why Doesn't SameSite Replace Tokens?

`SameSite` is a helpful layer, yet it should not be the sole safeguard for critical operations:

- `SameSite=None` may be required for certain integrations or embedded flows.
- Certain top-level navigation scenarios still send cookies under `Lax`.
- Applications may span multiple subdomains or sites sharing a registrable domain across distinct origins.
- Cookie behavior depends on browser implementations and deployment setups.
- CSRF tokens let the server verify requests against an explicit contract.

Use `SameSite` as defense in depth while keeping tokens for state-changing requests authenticated by cookies.

### Site and Origin Are Not the Same

An origin is typically defined by scheme, host, and port. A site uses the registrable domain plus scheme according to browser rules. Two subdomains can have different origins yet belong to the same site. This distinction matters when designing cookies, CORS, and multi-host frontend/backend flows.

Never assume two URLs with different origins are always cross-site, or that two subdomains in the same organization share the same trust level.

## 9. Checking Origin, Referer, and Fetch Metadata

Beyond tokens, the server can inspect headers describing the request source.

### Origin

The `Origin` header indicates which origin initiated the request in situations where browsers include it. The server can compare it against an allowlist of permitted origins. Compare normalized origins including scheme, host, and port; avoid substring checks like `endsWith("example.com")`, which can mistakenly accept spoofed domains.

### Referer

The `Referer` header can supply the source page's URL. It may be stripped by `Referrer-Policy` or browser privacy rules, so do not require it to be present in every case.

### Fetch Metadata

Headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` describe the browser's fetch context. For instance, `Sec-Fetch-Site: cross-site` helps the server identify requests originating from another site.

You can reject state-changing requests clearly marked cross-site when the application has no legitimate flow needing them. Define clear fallbacks and rules for clients that do not emit these headers.

### Using These Checks as Complementary Layers

A defense policy may include:

1. Requiring CSRF tokens on state-changing requests using session cookies.
2. Checking `Origin` against an allowlist when present.
3. Using `Referer` as a supplementary signal where appropriate.
4. Inspecting Fetch Metadata to block unwanted cross-site requests.
5. Configuring `SameSite` on session cookies.

Do not rely solely on `Referer` or Fetch Metadata instead of tokens when an application can use tokens. Source headers improve anomaly detection but have presence and compatibility limits.

## 10. How Does CSRF Differ from CORS and XSS?

These three concepts are often confused because all involve browsers and cross-origin requests, yet they solve different problems.

| Mechanism | Primary Question | Role |
|---|---|---|
| CSRF protection | Does a state-changing request carry valid proof from the application? | Prevents another site from abusing auto-sent credentials |
| CORS | Which origin's JavaScript may read a cross-origin response? | Controls response access from scripts on other origins |
| XSS protection | Can untrusted content execute scripts inside the application's origin? | Prevents attackers from running scripts with the page's privileges |

### CORS Does Not Replace CSRF Protection

CORS primarily governs whether JavaScript on another origin may read a response. An HTML form can submit certain cross-origin requests without needing permission to read the response. Consequently, CORS configuration alone does not prevent a malicious form from posting to the server.

Preflight checks block some non-simple JavaScript requests, but should not be relied upon as a general CSRF defense.

### XSS Can Bypass CSRF Tokens

If an attacker already executes JavaScript inside the valid origin via XSS, the script can read tokens from the DOM or fetch tokens from a valid endpoint and submit requests. Therefore, CSRF tokens do not replace output encoding, Content Security Policy, or other XSS defenses.

### Multiple Protection Layers Are Needed

Applications using session cookies should combine:

- CSRF tokens for state-changing requests.
- Appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes.
- Output encoding and CSP to reduce XSS risks.
- A tailored CORS allowlist for legitimate cross-origin APIs.
- Authentication and authorization for every use case.

Each mechanism addresses a distinct slice of risk.

## 11. JSON APIs and Non-Cookie Authentication

Not every API faces the same CSRF risk. Examine how the browser transmits credentials.

### Bearer Tokens Actively Attached to Headers by JavaScript

If a client stores an access token somewhere not automatically sent with requests and explicitly attaches:

    Authorization: Bearer <access-token>

then external sites generally cannot force the browser to attach an arbitrary `Authorization` header. Classic cookie-based CSRF risk drops substantially.

However, token storage can introduce XSS or token-theft risks. Evaluate the entire authentication model rather than concluding no JSON API ever needs CSRF defense.

### Tokens Stored in Cookies

If an access token or session token is stored in a cookie and sent automatically by the browser, the API remains exposed to CSRF even if responses are JSON. JSON format does not protect an endpoint automatically.

### HTTP Basic or Auto-Sent Credentials

If the browser automatically attaches credentials such as Basic Authentication or cookies, evaluate CSRF just like any auto-sent credential mechanism. Do not judge based solely on whether the API lacks HTML forms.

### Deciding Based on Authentication Mechanism

| Authentication Mechanism | Typical CSRF Risk | Approach |
|---|---|---|
| Session cookie | Yes, because browser auto-sends cookies | Enable CSRF tokens for state-changing requests |
| Access token in cookie | Yes, because browser auto-sends cookies | Apply corresponding CSRF protection |
| Bearer token attached by JS to `Authorization` header | Lower for classic CSRF | Protect token from XSS, manage CORS and authorization |
| HTTP Basic auto-sent by browser | Potentially exposed | Assess CSRF and configure appropriately |
| Signed server-to-server webhook | Typically does not use browser session cookies | Verify signature, timestamp, and replay protection |

Never disable CSRF just because an endpoint starts with `/api` or accepts JSON. Determine whether credentials are sent automatically by the browser.

## 12. Webhooks and Endpoints Exempt from CSRF

An external system's webhook typically has no user session cookie. It may authenticate via HMAC signature, mTLS, or another server-to-server mechanism. In that case, the webhook endpoint may need exemption from CSRF token checks because the sender cannot obtain a token from an application form.

Exemptions must be narrowly scoped and paired with genuine webhook verification:

- Verify signatures over the raw request body per provider documentation.
- Validate timestamps or nonces to mitigate replay.
- Use constant-time signature comparisons from appropriate libraries.
- Check event IDs to handle duplicate messages idempotently.
- Limit body size and request rate.
- Never trust headers or payloads merely because a URL is labeled as a webhook.

Illustrative configuration:

    http
        .csrf(csrf -> csrf
            .ignoringRequestMatchers("/webhooks/provider/**"));

Apply this exemption only when the endpoint uses webhook authentication independent of browser cookies. If a webhook endpoint can also be invoked using a user's session cookie, re-evaluate the risk.

Do not exempt all of `/api/**` just to avoid `403` errors. An application may simultaneously serve SPA APIs using session cookies and server-to-server APIs. Protection scope must match each endpoint's authentication mechanism.

## 13. Token Lifecycle Across Login, Logout, and Multiple Tabs

CSRF tokens are bound to a session or security context. When authentication state changes, tokens may need refreshing or clearing to avoid reusing values from an old session.

Scenarios to handle:

- A user logs in successfully and the session ID rotates.
- A user logs out and the session is destroyed.
- A session expires while a form remains open.
- A user opens multiple tabs with forms rendered at different times.
- An SPA retains an old CSRF cookie after authentication state changes.
- A multi-instance server deployment shares session/token state.

Use the framework's session management and CSRF integration to handle rotation. If implementing custom mechanisms, explicitly define token lifetimes, invalidation triggers, and behavior for open forms.

### Stale Forms After Session Expiration

A user may open a form, leave it idle, and submit it later. Once the session expires, the token is invalid and the server rejects the request. The UI should clearly indicate the session expired and prompt the user to log in again or reload the form. Never disable CSRF just so stale forms can submit.

### Never Log Tokens

CSRF tokens are per-session secrets. Never log hidden inputs, request parameters, or token headers. When troubleshooting `403` errors, record the error type, request ID, and missing/invalid status if provided by the framework; never log token values.

## 14. Testing CSRF in Spring Security

Tests should verify valid requests as well as requests missing tokens or carrying invalid tokens. With Spring Security Test, use the `csrf()` `RequestPostProcessor` in `MockMvc`.

Valid request example:

    mockMvc.perform(post("/profile")
            .with(csrf())
            .param("displayName", "Lan"))
        .andExpect(status().is3xxRedirection());

Request missing token:

    mockMvc.perform(post("/profile")
            .param("displayName", "Lan"))
        .andExpect(status().isForbidden());

Request with invalid token:

    mockMvc.perform(post("/profile")
            .with(csrf().useInvalidToken())
            .param("displayName", "Lan"))
        .andExpect(status().isForbidden());

Tokens can also be tested via headers for frontend flows:

    mockMvc.perform(patch("/api/profile")
            .with(csrf().asHeader())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "displayName": "Lan"
                }
                """))
        .andExpect(status().isOk());

These examples assume the test configures the Spring Security filter chain—for example, via `springSecurity()` in `MockMvc` setup—and the real endpoint returns the expected status. Add the `spring-security-test` dependency matching the project's Spring Security version.

### Testing Rendered Forms

Beyond `MockMvc` request tests, inspect the actual HTML:

- POST forms contain a hidden input carrying the CSRF token.
- The input name matches the parameter name expected by the framework.
- The token value is non-empty.
- Read-only GET forms do not need to submit a token.
- Other state-changing forms also include tokens.
- Tokens never appear in URLs or log output.

If the template engine automatically adds tokens, tests should confirm that integration rather than adding a duplicate hidden input.

### Testing Session Flows

Integration tests should cover:

- Logging in and submitting a form with the new token.
- Logging out via POST with a token.
- Rejecting or prompting re-authentication on requests after session expiration per policy.
- Rejecting old tokens after session rotation outside policy.
- SPAs fetching a new token after login/logout.
- CSRF-exempt webhook endpoints still enforcing valid signatures.
- Cookie-session API endpoints still rejecting requests without tokens.

Do not check only that a POST request succeeds. The goal is proving filters reject requests lacking valid CSRF proof before the use case runs.

## 15. Handling CSRF Errors Safely and Gracefully

When a token is missing, invalid, or expired, Spring Security normally returns `403 Forbidden`. This originates from the security layer before the Controller, not from form validation, and should never be turned into a success response.

For HTML apps, display a concise error page:

- "Your session has expired or the form is no longer valid."
- "Please reload the page and try again."
- If needed, prompt the user to sign in again.

For APIs, return a stable error code such as `CSRF_TOKEN_INVALID` or a generic security code per contract. Never expose the expected token, received token, or session details.

### Distinguishing 401 and 403

- `401 Unauthorized` typically indicates the request lacks valid authentication.
- `403 Forbidden` typically indicates the request was recognized or disallowed, including rejected CSRF tokens.

In practice, Spring Security may configure authentication entry points and access denied handlers differently. Verify responses against your application's actual configuration rather than assuming all security errors share one status code.

### Avoid Exposing Detailed Reasons Externally

There is no need to reveal which token value was expected or what token the session holds. Users only need to know to reload the form or sign in again. Diagnostic logs can record the exception type and request ID internally without storing tokens.

## 16. Common Mistakes

### Disabling CSRF to Fix 403 Errors

This removes protection from every endpoint in that configuration scope. Check hidden inputs, headers, token lifecycles, and filter chains before altering configuration.

### Protecting HTML Forms While Forgetting APIs

APIs using session cookies are equally exposed to CSRF. Evaluate risk by how the browser sends credentials, not by URL prefix or media type.

### Using GET for State-Changing Operations

GET can be triggered by links, prefetching, or crawlers. Use proper HTTP methods and protect state-changing requests.

### Treating CORS as a CSRF Defense

CORS mainly limits cross-origin response reads. HTML forms can still issue certain cross-origin requests. Cookie-authenticated requests still require CSRF tokens.

### Putting Tokens in URLs

Tokens can leak via browser history, logs, and `Referer` headers. Use hidden inputs or headers.

### Allowing JavaScript to Read Session Cookies

Session cookies should carry `HttpOnly`. If an SPA needs to read a CSRF token from a cookie, configure only the CSRF cookie to be readable by JavaScript.

### Using SameSite as the Sole Defense

`SameSite` helps, yet it does not replace tokens in apps with sensitive operations or diverse client flows.

### Exempting All APIs from CSRF

Exempt only endpoints with clear justification and authentication independent of browser cookies. `/api` is not proof an endpoint is immune to CSRF.

### Failing to Test Missing-Token Requests

A test proving a tokenized request succeeds is not enough. Verify missing and invalid tokens are rejected and the use case is not invoked.

## 17. Workflow for Protecting an MVC Form

When creating a form or state-changing endpoint, follow this sequence:

1. List operations with side effects and ensure none use GET.
2. Identify the authentication mechanism: session cookie, cookie-stored token, bearer header, or server-to-server.
3. Keep CSRF protection enabled for requests with auto-sent credentials.
4. Use the framework's token repository and filters.
5. Ensure HTML forms emit hidden tokens or frontends attach headers per contract.
6. Configure session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite`.
7. Add `Origin`/Fetch Metadata checks as complementary layers when appropriate.
8. Exempt only non-cookie endpoints with dedicated authentication such as webhook signatures.
9. Design user-friendly `403` responses without leaking tokens.
10. Test valid, missing, invalid, and expired tokens, login/logout, multiple tabs, and exempted endpoints.

## 18. Pre-Release Form Checklist

- All state-changing operations use appropriate HTTP methods.
- GET, HEAD, and OPTIONS do not alter business state.
- CSRF protection is enabled for endpoints using session cookies.
- Forms include hidden tokens or verified automatic integration.
- AJAX/SPA requests send tokens in headers per convention.
- Session cookies have appropriate `Secure`, `HttpOnly`, and `SameSite`.
- Tokens never appear in URLs, logs, or analytics.
- Login, logout, and session rotation handle tokens properly.
- CORS is not treated as a substitute for CSRF protection.
- API endpoints are evaluated based on their real authentication mechanisms.
- Webhook exemptions enforce signatures or independent auth and stay narrowly scoped.
- Missing or invalid tokens are rejected before the use case executes.
- Error messages never disclose tokens or session internals.

## Conclusion

CSRF exploits the browser's automatic transmission of cookies or credentials to trigger unintended actions in an application. For MVC apps using session cookies, CSRF tokens serve as supplementary proof on state-changing requests. The server verifies the token before allowing Controllers and use cases to run.

In Spring MVC, Spring Security provides filters and token repositories to protect forms and API requests. HTML forms send tokens via hidden inputs; JavaScript frontends can attach tokens in headers under appropriate configuration. `SameSite`, `Origin`, and Fetch Metadata strengthen defense in depth, while CORS and XSS protections address separate concerns. Maintaining clear boundaries, keeping exemptions narrow, and testing missing/invalid tokens lets applications protect state-changing operations while preserving a clear user experience.
