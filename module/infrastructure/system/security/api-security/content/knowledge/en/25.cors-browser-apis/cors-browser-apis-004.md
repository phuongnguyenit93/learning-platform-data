# CSRF with Cookie-Based APIs

Cookie-based APIs commonly use session cookies or access tokens stored in cookies to identify users. Browsers automatically send matching cookies based on domain, path, expiration, and `SameSite` policy when a request is made. This convenient behavior also introduces a risk: a malicious web page can cause the victim's browser to send a request to an API where the victim is logged in, even though the victim did not intentionally perform that action.

This is the basis of **Cross-Site Request Forgery (CSRF)**. An attacker abuses an existing logged-in state in the browser to trigger actions such as changing an email address, creating a transaction, updating an address, or altering configuration. The API may receive a valid cookie and mistake the request for an action initiated by the user.

For cookie-based APIs, every state-changing operation must be protected with one or more control layers: CSRF tokens, `SameSite` cookies, `Origin`/`Referer` validation, Fetch Metadata, and properly configured CORS. None of these layers replaces authentication, authorization, or business validation. CORS primarily determines whether JavaScript on another origin may read the response; it does not prevent all cross-site requests from being sent to the server.

## 1. How does CSRF happen?

Suppose a user logs into `https://bank.example.com`. The server issues a session cookie `SESSION`, and the browser stores that cookie. When the user opens an untrusted page at `https://evil.example`, that page can create a form that sends a request to the bank.

If the browser sends the session cookie with the request and the API lacks CSRF defense, the server may see a valid session and execute the action. The attacker usually does not need to read the response; triggering the side effect is enough.

```mermaid
sequenceDiagram
    participant U as User's Browser
    participant B as bank.example.com
    participant E as evil.example
    U->>B: Log in
    B-->>U: Set-Cookie: SESSION=...; HttpOnly
    U->>E: Open untrusted page
    E-->>U: HTML containing form submitting POST to bank.example.com
    U->>B: POST /transfer + automatic SESSION cookie
    B->>B: Verify session but lack CSRF defense
    B-->>U: Execute transfer
```

Common conditions for CSRF to succeed:

- The user has an active login session or valid authentication cookie.
- The browser automatically sends the cookie to the target API.
- The attacker can cause the browser to send a matching request, for example via an HTML form, navigation, or script.
- The server cannot verify whether the request originated from a legitimate interaction with the application.
- The action can be executed without additional proof such as a CSRF token or transaction confirmation.

CSRF is not the same as stealing a cookie. A cookie can still be protected by `HttpOnly` and `Secure`, yet the browser will still automatically send the cookie with requests. `HttpOnly` prevents JavaScript from reading the cookie; it does not stop the browser from attaching the cookie to requests.

## 2. Why are cookie-based APIs vulnerable to CSRF?

With session cookies, browsers automatically attach credentials according to cookie rules. The server often cannot tell whether a request was sent by the main application or triggered by another page.

For example, a malicious form can send a simple request:

```html
<form action="https://bank.example.com/profile/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.net">
  <button type="submit">Continue</button>
</form>
```

If the endpoint accepts `application/x-www-form-urlencoded`, the cookie is sent, and the server does not check a CSRF token, the action can occur. Certain requests using `multipart/form-data` or `text/plain` can also be sent from a form without a CORS preflight.

Cookie-based JWTs or refresh tokens carry a similar risk. Being a JWT, having a valid signature, or being stored in a cookie does not make requests automatically safe against CSRF. If the browser automatically sends a cookie containing credentials, the server still needs to verify request intent.

### 2.1. Comparing cookies with Bearer tokens in the Authorization header

| Credential delivery | Browser behavior | CSRF risk |
| --- | --- | --- |
| Session cookie | Browser automatically sends matching cookies | Subject to CSRF risk; requires appropriate defenses. |
| JWT in a cookie | Browser automatically sends cookie | Still has CSRF risk like a session cookie. |
| Bearer token in `Authorization` header explicitly attached by JavaScript | Browser does not automatically add token just because the request targets that domain | Reduces classic CSRF risk; must protect token from XSS and control CORS. |
| Refresh token in cookie, access token in memory | Refresh endpoint receives cookie automatically | Refresh endpoint still needs CSRF defense. |

Do not move tokens into `localStorage` just to avoid CSRF while ignoring XSS risk. Injected JavaScript can read tokens in `localStorage`; `HttpOnly` cookies restrict direct credential reading, though they still require CSRF protection.

## 3. Distinguishing CSRF from CORS and XSS

These three issues are often confused:

| Mechanism | Core problem | Typical controls |
| --- | --- | --- |
| CSRF | Another page triggers requests using credentials automatically sent by the browser | CSRF tokens, SameSite, Origin validation, Fetch Metadata. |
| CORS | Whether the browser lets JavaScript on another origin read the response | Origin, method, header, and credential policy allowlists. |
| XSS | Attacker runs JavaScript inside a trusted origin | Output encoding, sanitization, CSP, avoiding DOM injection, and controlling dependencies. |

### 3.1. Why is CORS not CSRF protection?

CORS is a browser-enforced mechanism that controls whether a script at one origin can read a cross-origin response. For simple requests such as a form POST, the browser can send the request to the server and only block JavaScript from reading the response. If the server executes side effects before the response is blocked by the browser, CSRF still succeeds.

For non-simple requests, the browser typically sends an `OPTIONS` preflight first. If the preflight is rejected, the browser does not send the actual request. However, an attacker can still use forms or simple requests to trigger certain operations. Therefore, do not rely on preflight as the sole CSRF layer.

### 3.2. XSS can bypass many CSRF defenses

If an attacker can run JavaScript inside the application's legitimate origin, that script can read any CSRF token the application is allowed to read, send requests with valid headers, and use the victim's session. Thus, CSRF tokens do not replace XSS prevention. Both layers must be protected.

## 4. SameSite cookies

The `SameSite` attribute instructs the browser to restrict sending cookies in certain cross-site contexts. It is an important risk-reduction layer, though the concepts of *site* and *origin* must be clearly understood.

- **Origin** consists of scheme, host, and port, for example `https://app.example.com:443`.
- **Site** is generally determined by scheme and registrable domain (eTLD+1), for example `https://app.example.com` and `https://api.example.com` can be same-site even though they are different origins.

Therefore, a compromised or untrusted subdomain can still be same-site with the API. `SameSite` does not replace exact origin checks or CSRF tokens in systems with multiple subdomains.

### 4.1. SameSite values

| Value | General behavior | When to consider |
| --- | --- | --- |
| `Strict` | Restricts cookies in cross-site navigations/requests | Suitable when high restriction is needed and it does not break login flows or external navigation. |
| `Lax` | Allows cookies on certain safe top-level navigations, typically GET; restricts many other cross-site requests | Common balanced choice for session cookies. |
| `None` | Allows cookies in cross-site contexts if supported by the browser and the cookie has `Secure` | Use only when cross-site cookies are genuinely needed, such as certain separate-site frontend/API architectures or integrations. |

Modern browsers typically default closer to `Lax` when the attribute is omitted, but do not rely on inconsistent defaults. Set the value explicitly and test across supported browsers and flows. `SameSite=None` requires `Secure`; cross-site cookies may also be restricted by browser third-party cookie blocking policies.

### 4.2. Session cookie example

```http
Set-Cookie: __Host-SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires the cookie to have `Secure`, `Path=/`, and no `Domain` attribute, scoping the cookie to the issuing host. If the application requires a broader domain scope, this prefix cannot be used and cookie injection risks from subdomains must be evaluated.

Other principles:

- Use HTTPS and `Secure` for session cookies.
- Use `HttpOnly` so JavaScript cannot read session credentials.
- Set `SameSite` explicitly according to the business flow.
- Limit `Domain`; prefer host-only cookies when possible.
- Set `Path` as needed, but do not treat `Path` as a security boundary.
- Rotate session IDs after login, permission changes, or privilege escalation.
- Invalidate sessions server-side on logout or session revocation.

`SameSite=Strict` can break callbacks from identity providers, verification links, or navigations from external websites. `Lax` is often more convenient for top-level GET navigations, yet never allow GET to modify data. OAuth/OIDC flows should be designed and tested separately rather than loosening all cookies just to make one callback work.

## 5. CSRF tokens with the Synchronizer Token Pattern

The Synchronizer Token Pattern uses a random server-generated token bound to the session. Legitimate applications retrieve the token from the server and send it back in a header or request body on state-changing operations. A malicious page on another origin cannot read the token due to the Same-Origin Policy, making it difficult to forge valid requests.

Basic flow:

1. The user logs in and receives a session cookie.
2. The server generates an unpredictable CSRF token linked to the current session.
3. The application retrieves the token via HTML, a meta tag, or a protected bootstrap endpoint.
4. On state-changing requests, the application sends the token in a custom header such as `X-CSRF-TOKEN`.
5. The server compares the received token with the token bound to the session and rejects the request if missing or invalid.

```mermaid
sequenceDiagram
    participant A as Browser / legitimate application
    participant S as API server
    A->>S: GET /csrf-token + session cookie
    S-->>A: Session-bound CSRF token
    A->>S: POST /profile + cookie + X-CSRF-TOKEN
    S->>S: Validate session and CSRF token
    alt Valid token
        S-->>A: Execute action
    else Missing or invalid token
        S-->>A: 403 Forbidden
    end
```

### 5.1. Requirements for CSRF tokens

- Generate with a cryptographic random number generator with sufficient entropy (for example, at least 128 bits of randomness).
- Bind to the authenticated session or security context.
- Must not be derivable from user ID, timestamp, email, or predictable values.
- Do not place the token in URLs/query strings, as it can leak into history, logs, analytics, and `Referer`.
- Do not write tokens to application logs or telemetry.
- Validate the token on the server for every state-changing operation requiring protection.
- Rotate or invalidate the token when the session is regenerated, on login, logout, or privilege changes per design.
- Do not accept a token from a different session.

Tokens can be per-session or per-request. Per-session is simpler to implement and fits many applications; per-request reduces the replay window but complicates parallel tabs, retries, and back/forward navigation. Choose the model based on the threat model and framework support.

### 5.2. Passing the token via a custom header

With an SPA, the application can retrieve the token from a same-origin endpoint and send it in a header:

```http
POST /api/profile/email HTTP/1.1
Host: api.example.com
Cookie: __Host-SESSION=opaque-session-id
X-CSRF-TOKEN: random-session-bound-token
Content-Type: application/json

{"email":"new-address@example.net"}
```

A custom header typically causes cross-origin requests to require a CORS preflight, though that is only an additional layer. The server must still validate the token; never accept a request merely because the `X-CSRF-TOKEN` header is present if its value is invalid.

Do not allow arbitrary CORS origins to read the CSRF-token-issuing endpoint. This endpoint needs the same authentication/session policy and must not be publicly cached. If using a CDN or reverse proxy, ensure tokens are never shared across users.

## 6. Double Submit Cookie Pattern

Double Submit Cookie is a common option for stateless APIs or SPAs when the server does not store CSRF tokens in a session. The server sets a cookie containing the token; the application reads that cookie and sends the same value in a custom header or body. The server checks that the cookie value and request value match.

Example:

```http
Set-Cookie: XSRF-TOKEN=random-csrf-value; Path=/; Secure; SameSite=Lax
```

The application reads the `XSRF-TOKEN` cookie and sends:

```http
POST /api/orders HTTP/1.1
Cookie: __Host-SESSION=opaque-session-id; XSRF-TOKEN=random-csrf-value
X-XSRF-TOKEN: random-csrf-value
Content-Type: application/json
```

The session cookie should still be `HttpOnly`. The cookie holding the CSRF token may need to be readable by JavaScript, so `HttpOnly` is not set on this token cookie; the token is not a login credential, yet it still requires protection against leakage and injection.

### 6.1. Avoid unsigned double-submit

A naive implementation that only compares the cookie and header can be attacked if an attacker has the ability to set cookies for the target domain, for example via an untrusted subdomain, cookie injection, or another vulnerability. The attacker can force the browser to send a value they know in both places.

Prefer **signed double-submit**: the token is HMAC-signed with a server-side secret and bound to a session identifier or equivalent binding value. The server verifies the signature and binding while also comparing the token in the cookie with the token in the header. Use constant-time comparison for sensitive MACs/tokens when supported by the library.

Do not use the session ID as the CSRF token; do not make the session cookie readable by JavaScript just to build double-submit. The CSRF token must have its own distinct purpose and lifecycle.

## 7. Validating Origin and Referer

The server can inspect the request's `Origin` to identify the page initiating the request. For state-changing operations, compare the origin against the application's exact allowlist.

Valid origin example:

```text
https://app.example.com
https://admin.example.com
```

Do not use substring checks such as `endsWith("example.com")` or `contains("example.com")`, because hosts like `evil-example.com` or `example.com.attacker.net` can falsely pass. Compare scheme, hostname, and port using normalized origins.

### 7.1. Handling missing or null Origin

Some requests lack `Origin`, or have `Origin: null` depending on sandbox, file URL, and client contexts. For browser-facing cookie APIs, reject `null` origins unless there is a clearly verified use case. If `Origin` is absent, `Referer` can serve as a fallback signal after safely parsing the URL and comparing the exact origin; if both are missing, require a valid CSRF token or reject according to policy.

Do not trust `Origin`/`Referer` as authentication. Non-browser clients can set headers freely; these checks target browser-based CSRF, while the API still requires normal authentication and authorization.

### 7.2. Reverse proxies and original scheme/host

If TLS terminates at a proxy, the backend may see an internal scheme of HTTP. Only use `Forwarded` or `X-Forwarded-*` from trusted, properly configured proxies; strip values sent directly by external clients. Compare origins against canonical configuration, and do not construct allowlists from unverified `Host` headers.

## 8. Fetch Metadata headers

Modern browsers send headers describing the fetch context, for example:

- `Sec-Fetch-Site`: `same-origin`, `same-site`, `cross-site`, or `none`.
- `Sec-Fetch-Mode`: `navigate`, `cors`, `no-cors`, `same-origin`.
- `Sec-Fetch-Dest`: target type such as `document`, `image`, `empty`.

The server can use `Sec-Fetch-Site: cross-site` to block state-changing requests coming from other sites, except on explicitly permitted routes. For instance, `GET` navigations may require a distinct policy, whereas `POST`, `PUT`, `PATCH`, and `DELETE` should normally not be accepted from a cross-site context without reason.

Fetch Metadata is a supplementary signal. An untrusted subdomain can still be `same-site`; older or non-browser clients may omit the headers; and these headers do not replace CSRF tokens. Combine them with `Origin` validation, `SameSite`, and tokens according to the threat model.

## 9. Do not mutate state via GET or HEAD

HTTP `GET` and `HEAD` are defined as safe methods. Browsers, crawlers, link previews, prefetchers, and caching systems can send these requests automatically. If `GET /api/account/delete` or `GET /api/transfer/confirm` mutates data, the system can be triggered unintentionally and is easily exposed to CSRF.

Rules:

- Use `GET`/`HEAD` only to read representations or metadata.
- Use `POST`, `PUT`, `PATCH`, or `DELETE` for state-changing actions per contract.
- Do not let query parameters such as `?confirm=true` turn `GET` into a command.
- Do not execute business side effects inside redirects or image/link endpoints.
- Ensure health checks, previews, and crawlers cannot trigger actions.

Changing the method to `POST` does not automatically solve CSRF; `POST` still requires tokens or corresponding defenses.

## 10. Configuring CORS when APIs use cookies

If the frontend and API have different origins, the browser needs a CORS policy for JavaScript to read responses. When using cookies cross-origin, the frontend must send requests with credentials and the server must allow the specific origin along with credentials.

Example CORS response:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH, DELETE
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN
Vary: Origin
```

Do not use `Access-Control-Allow-Origin: *` together with `Access-Control-Allow-Credentials: true`; browsers reject this configuration for credentialed responses. Do not reflect arbitrary `Origin` values without checking the allowlist. `Vary: Origin` helps caches distinguish responses by origin when response headers depend on the origin.

On the browser side, the request may need `credentials: "include"`:

```javascript
const response = await fetch("https://api.example.com/api/profile", {
  method: "PATCH",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ displayName: "New name" })
});
```

`credentials: "include"` instructs the browser to send credentials cross-origin when cookie policies allow. It does not bypass `SameSite`, third-party cookie restrictions, or server-side CSRF validation. The CORS allowlist only allows permitted origins to read responses; the server must still validate the CSRF token and authorization.

### 10.1. Same-site, different origin

For example, frontend `https://app.example.com` and API `https://api.example.com` have different origins and thus require CORS, yet they can be same-site. A `SameSite=Lax` cookie may be sent on qualifying requests between the two subdomains; that does not mean every subdomain is trustworthy. Use a specific origin allowlist, tokens, and host-only cookies if the architecture permits.

If the frontend and API are on different sites, cookies generally need `SameSite=None; Secure`, and browsers may apply third-party cookie policies. Before choosing this architecture, consider a BFF or same-site deployment to reduce reliance on third-party cookies.

## 11. Spring Security for cookie-based APIs

Spring Security enables CSRF protection by default for many web configurations. Do not disable CSRF simply because endpoints return JSON or because the API is called via AJAX. If browsers authenticate with cookies, state-changing requests remain vulnerable to CSRF.

### 11.1. Session cookies with synchronizer tokens

For server-rendered applications, CSRF tokens managed by Spring Security can be included in forms/headers. Basic configuration example:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .csrf(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated()
        );

    return http.build();
}
```

With forms rendered by Spring MVC/Thymeleaf, Spring Security integration can automatically add a hidden CSRF input when appropriate form tags are used. If building HTML manually or sending AJAX, retrieve the token and send it back under the parameter/header name configured by the application. Do not assume all JSON requests automatically carry a token.

### 11.2. SPAs using CookieCsrfTokenRepository

For SPAs, `CookieCsrfTokenRepository` can store the CSRF token in the `XSRF-TOKEN` cookie and receive it via the `X-XSRF-TOKEN` header. The CSRF cookie needs to be readable by JavaScript, while the session cookie should remain `HttpOnly`.

```java
@Bean
SecurityFilterChain spaSecurity(HttpSecurity http) throws Exception {
    CookieCsrfTokenRepository repository =
        CookieCsrfTokenRepository.withHttpOnlyFalse();

    http
        .csrf(csrf -> csrf
            .csrfTokenRepository(repository)
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated()
        );

    return http.build();
}
```

This is a skeleton configuration. Configure the CORS allowlist separately, verify how the SPA obtains the token after a session is created, and test behavior for your exact Spring Security version. Some versions use deferred tokens and BREACH protection/XOR request handlers; an SPA may require a custom handler to process plain-text cookie tokens properly. Do not copy handler configurations from another version without testing.

When using a cookie repository, ensure the first response after authentication or a bootstrap endpoint actually issues the CSRF cookie for the SPA to read. Upon logout or session rotation, old tokens must be invalidated for the new session. Never expose the CSRF-token endpoint to untrusted origins via CORS.

### 11.3. Do not mechanically disable CSRF via a stateless flag

`SessionCreationPolicy.STATELESS` does not by itself prove there is no CSRF. If the browser still sends JWTs or refresh tokens in cookies, requests still carry automatic credentials. Consider omitting CSRF for a filter chain only when authentication genuinely relies on credentials the browser does not automatically send (such as a bearer token explicitly attached in the `Authorization` header) and there is no cookie auth or cookie refresh endpoint within that scope.

If the application serves multiple client types, separate `SecurityFilterChain` beans by path/host and authentication mechanism. Ensure matchers do not let cookie-based routes fall into a chain where CSRF is disabled.

## 12. Special flows requiring evaluation

### 12.1. Login CSRF

An attacker can force the victim's browser to log into an account controlled by the attacker. The victim might then enter personal data or payment details into the attacker's account. Login endpoints also need CSRF protection using tokens, Origin validation, or an appropriate mechanism.

### 12.2. Logout CSRF

A logout request triggered from another site can log users out unexpectedly. This is usually less severe than transferring funds or changing an email, yet it still degrades experience and can be used in attack chains. Do not use `GET` for logout; protect the logout endpoint with CSRF policy.

### 12.3. OAuth/OIDC callbacks

In the authorization code flow, use a random `state` bound to the login session to prevent login CSRF and callback injection. PKCE protects the authorization code from being intercepted and used by another client, but it does not replace `state` in defending the authorization response against CSRF. Cookie `SameSite` behavior must be tested with redirects from the identity provider; a dedicated short-lived transaction/state cookie may be needed rather than relaxing the global session cookie.

### 12.4. WebSockets and upgraded protocols

Browsers can send cookies during a WebSocket handshake. CORS does not protect WebSockets under the same mechanism as normal CORS fetch requests. The server must authenticate the handshake, validate `Origin` against an allowlist, and apply authorization to messages/actions. Do not trust `Origin` alone as authentication; for sensitive actions, require tokens or an anti-CSRF mechanism aligned with the WebSocket design.

## 13. Testing CSRF for cookie-based APIs

Tests must run in a real browser or browser automation with at least two distinct origins. Controller unit tests typically do not fully reproduce automatic browser cookie transmission, `SameSite`, and CORS.

| Scenario | Request/context | Expected result |
| --- | --- | --- |
| Valid request | Same-origin request with valid session and CSRF token | Executes operation per authorization. |
| Missing token | Valid cookie but no CSRF token | `403`; no side effects. |
| Invalid token | Token does not match session or invalid signature | `403`; no side effects. |
| Token from another session | Using a token from another user/session | `403`. |
| Cross-site form POST | Form from malicious origin sends cookie if browser policy allows | Blocked by SameSite or CSRF/Origin defense; no side effects. |
| Cross-site simple request | `text/plain` or form content type | Server does not execute action when CSRF defense is absent. |
| Untrusted origin | `Origin` outside allowlist | Rejects state-changing operation. |
| Null origin | Unsupported sandbox/file context | Rejected per policy. |
| Cross-site Fetch Metadata | `Sec-Fetch-Site: cross-site` on POST/PATCH/DELETE | Blocked except for defined exceptions. |
| Untrusted same-site subdomain | Request from controlled subdomain | Origin/token defense still blocks it. |
| CORS wildcard | Arbitrary origin with credentials | Configuration rejected in review/tests; origin not reflected. |
| Session rotation | Login or privilege change | Old session ID and CSRF token no longer valid per policy. |
| Login CSRF | Cross-site login submission | Does not bind victim into attacker-controlled account. |
| Logout CSRF | Cross-site GET/POST to logout | GET does not log out; POST without token is rejected. |
| OAuth callback | Missing, invalid, or reused state | Callback is rejected. |
| WebSocket origin | Handshake from unknown origin with cookie | Rejected; WebSocket session not opened. |

### 13.1. Verify side effects, not just status codes

For requests rejected due to CSRF, verify the database did not change, no order was created, no email was sent, no transfer was issued, no address was updated, and no message/event was emitted. An API returning `403` after already executing a side effect is still a critical flaw.

Also check redirects, retries, and asynchronous processing. A CSRF request can enqueue a command before validation completes if middleware/service ordering is wrong.

### 13.2. Browser automation example

Two origins can be set up in a test environment, such as `https://app.test` and `https://attacker.test`. Log into the app, open the attacker page, and attempt to submit a form to a sensitive endpoint. Verify whether the cookie is sent per `SameSite` policy, that the request is rejected at the proper layer, and that server state remains unchanged. Do not use production data or real credentials for testing.

## 14. Logging and monitoring

Record CSRF failures by route template, method, decision, reason code, normalized origin, `Sec-Fetch-Site`, pseudonymous client/session reference, and correlation ID. Never log session cookies, CSRF tokens, or access tokens.

Monitor:

- Rate of state-changing requests missing or carrying invalid CSRF tokens.
- Out-of-allowlist origins and `Sec-Fetch-Site: cross-site` on sensitive routes.
- Sudden spikes in CSRF failures after frontend, cookie, or reverse proxy changes.
- Session cookies being sent in unexpected cross-site flows.
- CORS preflight failures and credential errors due to misconfiguration.
- Login/logout CSRF patterns and OAuth callbacks with invalid state.

Some requests missing tokens may come from legacy frontends or broken client integrations. Distinguish compatibility bugs from attack behavior; do not automatically whitelist a broad origin just to reduce alert volume.

## 15. Checklist for protecting cookie-based APIs against CSRF

- [ ] Identify all credentials browsers send automatically, including session cookies, JWT cookies, and refresh token cookies.
- [ ] Never use `GET`/`HEAD` to modify state.
- [ ] Enable CSRF protection on all state-changing cookie-auth endpoints.
- [ ] Use synchronizer tokens or signed double-submit suited to the architecture.
- [ ] Tokens have high entropy, are session-bound, and are never placed in URLs or logs.
- [ ] Session cookies have explicit `Secure`, `HttpOnly`, `SameSite`, and narrow domain scope.
- [ ] Use host-only cookies or the `__Host-` prefix when the architecture allows.
- [ ] Validate `Origin` strictly; handle `Referer` fallback and `null` per policy.
- [ ] Use Fetch Metadata as a supplementary layer, not a replacement for tokens.
- [ ] CORS allowlists only necessary origins; never reflect arbitrary origins or use wildcards with credentials.
- [ ] Understand `SameSite` applies by site, not origin; assess subdomain risks.
- [ ] Do not disable CSRF simply because the API returns JSON or sets a stateless session policy.
- [ ] Check login, logout, OAuth callbacks, refresh tokens, and WebSocket handshakes.
- [ ] Test in a browser with cross-site form/simple requests and verify zero side effects.
- [ ] Log reason codes without logging cookies, tokens, or CSRF secrets.

CSRF on cookie-based APIs stems from browsers automatically sending credentials with requests. When session cookies are configured with an appropriate `SameSite` attribute, state-changing operations require CSRF tokens, origins are validated, and CORS is properly restricted, the API can distinguish legitimate application requests from requests triggered by another site. These layers must be tested in real browsers and combined with server-side authorization and business controls.
