# CSRF and authentication

## 1. What is CSRF?

**Cross-Site Request Forgery (CSRF)** is an attack that causes a victim's browser to send an unintended request to a website where the victim is currently logged in. Because the browser may automatically attach session cookies or other credentials, the server sees a request that appears to come from a valid session and executes the action on the victim's behalf.

For example, a user is logged in to a banking site. An attacker lures them to another web page containing a form that automatically submits a money-transfer request to the bank. The browser may attach the bank's session cookie to the request. If the bank checks only the cookie without verifying whether the request originated from a legitimate flow, the transaction can succeed.

CSRF does not necessarily require stealing passwords or reading responses. Attackers typically exploit **ambient authority**: the browser automatically carries credentials along with requests based on cookie domain, path, and `SameSite` policy. The server receives valid credentials but does not know whether the user intentionally triggered that action.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, CSRF connects authentication, session cookies, the browser security model, OAuth/OIDC, API authorization, and trust boundaries. CSRF protection requires verifying request origin and interaction intent, especially for state-changing operations.

After this lesson, learners can:

- Explain why cookie authentication creates a CSRF attack surface.
- Distinguish CSRF from XSS, CORS, and authentication bypass.
- Identify the conditions required for CSRF to succeed.
- Apply the synchronizer token and signed double-submit cookie patterns.
- Combine `SameSite`, `Origin`/`Referer`, and Fetch Metadata.
- Protect login, logout, and state-changing actions.
- Understand the distinct roles of OAuth `state`, OIDC `nonce`, and PKCE.
- Distinguish session cookies from bearer tokens explicitly attached to headers by clients.
- Test CSRF across forms, `fetch`, iframes, subdomains, and WebSockets.

## 2. Why is CSRF related to authentication?

Authentication verifies which principal a credential or session belongs to. When a user signs in, the server normally generates a session ID and sends it to the browser as a cookie. On subsequent requests, the browser automatically sends the cookie to the matching domain.

This creates a convenient feature that carries risk: the receiving website may not be able to distinguish a request intentionally initiated by the user from one triggered by another site via the browser.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Attacker Site
    participant S as Logged-in Website
    U->>B: Log in to Website
    B->>S: POST /login
    S-->>B: Set-Cookie: session
    U->>B: Open Attacker Site
    A-->>B: Form submits POST to Website
    B->>S: POST /transfer + session cookie
    S->>S: Verify session
    Note over S: Without CSRF defense,<br/>request may be treated as valid
    S-->>B: Execute action
~~~

A server can verify the session cookie completely correctly and still be vulnerable to CSRF. The cookie proves that the browser holds a session, not that the user actively initiated that specific request.

### 2.1. Ambient authority

Ambient authority is authority automatically carried by the browser when accessing an origin or domain. A session cookie is a common example. Certain built-in browser authentication mechanisms or credentials can also be sent automatically under specific conditions.

CSRF occurs when:
- The victim holds a valid session or credential.
- The browser automatically attaches the credential to requests to the target website.
- The attacker has a way to cause the browser to issue a request to a state-changing endpoint.
- The server fails to adequately verify that the request originated from a legitimate flow.
- The action can complete without appropriate independent confirmation.

The attacker does not need to read the response. Sending the request and triggering the side effect can already be enough to cause damage.

### 2.2. HTML form example

A malicious page might contain a form that submits a cross-site request:

~~~html
<form action="https://bank.example.test/transfer" method="POST">
  <input type="hidden" name="destination" value="attacker-account">
  <input type="hidden" name="amount" value="5000000">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

This snippet illustrates the mechanism. If the browser sends the session cookie and the server lacks anti-CSRF protections, the request may be processed as an action of the logged-in user.

### 2.3. Same-Origin Policy does not automatically block CSRF

The Same-Origin Policy (SOP) primarily restricts scripts in one origin from reading data from another origin. It does not prohibit all cross-origin requests. HTML forms, images, navigations, and certain simple requests can still be sent.

Therefore, an attacker's inability to read the response does not mean they cannot make the server execute an action. CSRF defenses must validate requests on the server.

## 3. Conditions and attack surface

Not every endpoint is equally vulnerable to CSRF. Risk depends on how the browser sends credentials and how the server processes requests.

| Condition | Example |
| --- | --- |
| Credentials sent automatically | Session cookies, SSO cookies, or browser-managed HTTP authentication |
| Endpoint has side effects | Money transfer, email change, API key creation, permission change |
| Request can be initiated cross-site | Form POST, navigation, iframe, or simple requests |
| Server does not verify request origin/intent | Checking only the session cookie |
| No bound token or challenge | Request lacks a valid CSRF token |
| Browser sends cookie in that context | `SameSite` policy permits sending the cookie |

Operations that commonly need protection:
- Changing password, email, phone number, or recovery methods.
- Adding/removing passkeys, MFA factors, or security keys.
- Creating/revoking API keys.
- Modifying roles, permissions, or memberships.
- Initiating transactions, payments, or transfers.
- Changing addresses, personal data, or security settings.
- Logging out one session or all sessions.

Read-only endpoints also warrant review if a request causes secondary state changes, such as marking items read, consuming tokens, or recording security-relevant actions.

## 4. How do CSRF, XSS, and CORS differ?

These three concepts are frequently confused:

| Concept | Core issue | Typical capability |
| --- | --- | --- |
| **CSRF** | Browser sends an unintended request with automatic credentials | Triggers actions under the victim's session |
| **XSS** | Attacker runs scripts inside a trusted origin | Reads CSRF tokens, manipulates the DOM, and sends requests as the app |
| **CORS** | Server declares which origins the browser allows to read cross-origin responses | Controls JavaScript's ability to read responses |

XSS can defeat many CSRF defenses because a script executing in the legitimate origin can read CSRF tokens and craft valid requests. Consequently, CSRF tokens do not replace XSS prevention.

Nor is CORS an authentication mechanism. A simple form request can still be dispatched even if the browser blocks the attacker from reading the response. CORS preflights can stop certain non-simple JavaScript requests if the server disallows the origin, but CORS alone should not be relied upon to protect all endpoints.

## 5. Synchronizer token pattern

The **synchronizer token pattern** is a common CSRF defense for applications using server-side sessions. The server creates a random token bound to the session, embeds or provides it to legitimate pages/forms, and requires the client to send it back on state-changing requests.

Procedure:

1. The user signs in and establishes a session.
2. The server generates an unpredictable CSRF token bound to the session.
3. The server renders the token into forms or exposes it to the frontend via a same-origin response.
4. The client submits the token in a hidden field or custom request header.
5. The server retrieves the expected token from the session and compares it against the request token.
6. If missing or mismatched, reject the request before executing any side effect.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Application Server
    B->>S: GET /settings (session cookie)
    S->>S: Resolve session and CSRF token
    S-->>B: HTML/JSON with CSRF token
    B->>S: POST /settings + cookie + CSRF token
    S->>S: Verify session
    S->>S: Compare CSRF token against session
    alt Valid token
        S->>S: Validate and apply change
        S-->>B: Success
    else Wrong or missing token
        S-->>B: Reject request
    end
~~~

### 5.1. Token requirements

A CSRF token should:
- Be generated using a CSPRNG.
- Not be guessable or derivable from a session ID, user ID, or timestamp.
- Be bound to a specific session or security context.
- Be validated on the server side.
- Never be accepted when missing or invalid.
- Never appear in URLs, access logs, or analytics.
- Be protected from leakage via XSS, referrers, or third-party scripts.

Tokens can be stable for the lifetime of the session or rotated per request/transaction. Per-request tokens can shrink reuse windows, though they can cause issues with multiple tabs, back buttons, and parallel requests. Choose consistent, well-tested semantics.

### 5.2. The token is not a login credential

A CSRF token does not prove user identity and does not replace the session cookie. It is supplemental proof that the request was created within the application context that issued the token.

Do not use CSRF tokens as access tokens, API keys, or proof of authorization. Users with valid sessions still require authorization checks on resources and actions.

### 5.3. Passing tokens in forms or headers

For HTML forms, tokens can live in hidden fields. For SPAs, the frontend typically fetches the token via a same-origin response and sends it in a custom header such as `X-CSRF-Token`.

Never put tokens in query strings because URLs can end up in browser history, proxy logs, analytics, or `Referer` headers. Never expose the token to untrusted origins via CORS.

## 6. Double-submit cookie pattern

The double-submit cookie pattern uses two representations of the same token:
- One stored by the browser in a cookie.
- One sent back by the client in the request body or a custom header.

The server compares both values. Attackers on another origin normally cannot read the cookie due to SOP to copy the token into a header or body. However, naive implementations can be vulnerable to cookie injection if an attacker controls a subdomain or can set a cookie with the same name.

### 6.1. Signed double-submit

A stronger variant binds the token to the session or a server-held secret. For instance, the token can consist of a random nonce and a MAC computed over the nonce and session binding. The server verifies the MAC and binding rather than merely comparing two strings.

Avoid naive double-submit if the threat model includes untrusted subdomains or broad cookie scopes. Cookie domains and prefixes must be designed to minimize sibling-subdomain overwrites.

### 6.2. When to use synchronizer vs. double-submit?

| Criterion | Synchronizer token | Signed double-submit |
| --- | --- | --- |
| Token storage | Server binds token to session | Token can self-verify via MAC/session binding |
| Session store dependency | Yes | Can reduce need to store separate tokens |
| SPA | Can return token via same-origin endpoint | Can read CSRF cookie and echo it back |
| Cookie injection | Less reliant on a CSRF cookie | Requires anti-cookie-injection and binding |
| Complexity | Requires server-side token management | Requires sound signature/binding design |

Choose based on session architecture, scalability, threat model, and framework support. Use maintained CSRF middleware when available instead of implementing custom cryptography.

## 7. SameSite cookies

The `SameSite` attribute controls when the browser sends a cookie in cross-site requests. It is an important defense layer because it reduces automatic attachment of session cookies to certain requests originating from other sites.

| Value | General behavior | Notes |
| --- | --- | --- |
| **Strict** | Restricts sending cookies in almost all cross-site contexts | Can break return navigation from IdPs or external links |
| **Lax** | Allows cookies on certain safe top-level navigations, typically GET; restricts many cross-site subrequests and POSTs | Suits many standard web session cookies, though specific flows must be tested |
| **None** | Permits cookies in cross-site contexts per browser policy | Must include `Secure`; enable only when architecture truly requires it |

`SameSite` is a risk-mitigation layer and should not be the sole protection for every application. Browser behavior can vary by version and context; test on target browsers.

### 7.1. Same-site is not same-origin

An origin comprises scheme, host, and port. A site is typically based on scheme and registrable domain. Two subdomains with different origins can still be considered same-site.

For example, `app.example.test` and `evil.example.test` can be distinct origins yet the same site. If an untrusted subdomain can drive the browser or set broad domain cookies, `SameSite` alone is insufficient. `Origin` checks, CSRF tokens, and strict cookie scoping are needed.

### 7.2. Session cookie configuration

A session cookie should generally carry appropriate attributes such as:
- **Secure:** send only over HTTPS.
- **HttpOnly:** JavaScript cannot directly read the session cookie.
- **SameSite=Lax** or **Strict** depending on flows.
- Host-only cookies where possible; avoid unnecessarily broad `Domain` attributes.
- Appropriate `Path`.
- Random session ID with no personal data.
- Rotation after login and privilege changes.

The **`__Host-`** prefix helps bind cookies to the host: it requires `Secure`, `Path=/`, and no `Domain`. This is a useful option for session cookies when compatible with the architecture.

`HttpOnly` protects cookies from direct JavaScript reads, but **does not prevent CSRF**: the browser still sends the cookie per cookie rules when a request qualifies.

### 7.3. SameSite=None and SSO

Some federated or embedded application flows require cookies in cross-site contexts. When using `SameSite=None; Secure`, supplement it with CSRF tokens, `Origin` validation, and appropriate controls. Do not downgrade `SameSite` on all cookies just to make one SSO flow work.

OIDC `form_post` response mode may submit responses from the IdP to the RP via a cross-site POST; `Lax` cookies might not be sent in that context. Designs should deliberately manage correlation state and cookies per profile rather than disabling CSRF defenses.

## 8. Origin and Referer validation

Browsers usually send an `Origin` header on many cross-origin or security-sensitive requests. `Referer` may carry the initiating page's URL, depending on `Referrer-Policy` and browser rules.

Servers can enforce that state-changing requests come only from exact configured origins.

### 8.1. Origin check

- Compare scheme, host, and port against an exact allowlist.
- Never use substring checks like `endsWith("example.test")` without proper hostname parsing.
- Do not trust a self-declared `Origin` from non-browser clients as a credential.
- Handle missing or `null` headers per policy.
- Do not permit wildcard origins for sensitive actions.
- Validate proxy/forwarded hosts under trusted configurations; never build an allowlist dynamically from an arbitrary request host header.

For example, `https://app.example.test.attacker.invalid` is not a valid origin simply because the string contains `app.example.test`.

### 8.2. Referer fallback

Some requests or privacy settings omit `Origin`. `Referer` can serve as an extra signal or fallback, provided its origin is parsed and matched strictly. If both headers are missing on a sensitive endpoint, reject per policy or require another defense.

Do not require the full `Referer` path to match; the objective is typically origin verification. Also avoid logging full `Referer` URLs if they might contain sensitive data.

### 8.3. Origin checks do not replace tokens

Origin validation helps identify the initiating page within a browser context. It does not authenticate users, replace sessions, or prove resource authorization. A same-origin request can still be triggered by XSS or malicious scripts running inside a valid origin.

Combine `Origin` checks with CSRF tokens and XSS prevention.

## 9. Fetch Metadata headers

Modern browsers can send headers such as:
- **Sec-Fetch-Site:** the request's site relationship, such as `same-origin`, `same-site`, `cross-site`, or `none`.
- **Sec-Fetch-Mode:** the request mode.
- **Sec-Fetch-Dest:** destination context, e.g., `document`, `image`, or `empty`.
- **Sec-Fetch-User:** indicates user-activated navigation in certain cases.

Servers can use Fetch Metadata to reject unwanted cross-site requests, particularly on state-changing endpoints.

Conceptual policy example:

~~~text
if request.method changes_state:
    if Sec-Fetch-Site == "cross-site":
        reject unless an explicitly reviewed flow requires it
~~~

This is an illustrative policy only. Some legitimate flows—like IdP or payment provider callbacks—are cross-site. Allowlist specific endpoints/flows, verify state/tokens, and avoid granting application-wide exemptions.

Fetch Metadata is an extra defense layer. Do not assume all clients send these headers; non-browser clients might omit them. Never allow requests missing these headers through automatically if an endpoint requires other CSRF protections.

## 10. CORS, preflight, and custom request headers

CORS controls whether JavaScript on another origin can read responses. For non-simple requests, browsers normally issue a preflight `OPTIONS` request before the actual request. A custom header like `X-CSRF-Token` can trigger a preflight.

This is helpful when:
- APIs require a custom header for state-changing actions.
- The CORS allowlist permits only trusted origins.
- The server rejects requests missing the required header.
- The server does not approve preflights for malicious origins.

Still, CORS is not a complete CSRF defense:
- HTML forms can still send certain simple requests.
- Simple requests can be dispatched even when attackers cannot read responses.
- `Access-Control-Allow-Origin: *` or arbitrary `Origin` reflection broadens read access.
- `Access-Control-Allow-Credentials: true` paired with flawed origin validation can leak data.
- CORS does not protect non-browser endpoints.

Do not rely on `Content-Type: application/json` as the sole safeguard. If an endpoint still accepts `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` for the same action, an attacker can use a form. Validate content types on the server and enforce CSRF token/origin policies.

## 11. Protecting HTTP methods and state-changing endpoints

`GET`, `HEAD`, and `OPTIONS` are expected to be safe methods under HTTP semantics. Never perform state-changing business actions over `GET`.

Never create endpoints like:
- `GET /logout` to destroy a session.
- `GET /change-email?email=...`
- `GET /delete-account?id=...`
- `GET /transfer?...`

Use `POST`, `PUT`, `PATCH`, or `DELETE` according to API semantics, and apply CSRF protections to requests with side effects when browsers send credentials automatically.

Changing the HTTP method does not prevent CSRF on its own. Forms can submit `POST`; tokens, origin checks, `SameSite`, and appropriate policies are still needed.

### 11.1. Idempotency is not a CSRF defense

Idempotency prevents duplicate side effects during retries. It does not prove the user intentionally submitted the request. A CSRF request bearing a valid idempotency key can still execute the action once.

### 11.2. Confirmation dialogs are not enough

A confirmation dialog can improve UX, but it provides no security assurance if an attacker can submit the request directly and bypass the dialog. For high-risk actions, require server-verified step-up or transaction confirmation bound to transaction details.

## 12. Login CSRF

CSRF does not happen only after a user signs in. **Login CSRF** forces a victim's browser to sign in to an attacker-controlled account.

Example:
1. The attacker signs in to the website using their own account.
2. The attacker crafts or sends a prepared login request.
3. The victim visits a malicious page that triggers the browser to submit that request to the login endpoint.
4. The victim's browser receives a session for the attacker's account.
5. The victim enters personal data or creates content inside that account.
6. The attacker logs back in and accesses the data stored in their account.

Controls:
- CSRF tokens on login forms.
- `Origin`/`Referer` validation.
- Appropriate Fetch Metadata checks.
- Session rotation after authentication.
- For federation, bind responses to authorization requests.
- Never blindly accept caller-supplied account or identity contexts.

The login endpoint is itself a session-state-changing endpoint and must be protected.

## 13. Logout CSRF and account management operations

Logout CSRF can force a victim's browser to log out unexpectedly. While the impact may merely be disruption, in some flows it can cause confusion or facilitate other attacks.

Use `POST` or another state-changing method with CSRF protection for logout. Never use `GET` to terminate a session. If logout is initiated by an IdP or SSO, follow the protocol and validate logout requests/tokens per profile.

Higher-sensitivity operations require stronger controls:
- Adding or removing passkeys/MFA.
- Changing recovery email/phone.
- Changing passwords.
- Creating or revoking API keys.
- Changing payment destinations.
- Changing roles, permissions, or tenant memberships.

For these actions, a CSRF token is one layer; reauthentication, step-up, notifications, and transaction binding may also be required.

## 14. OAuth 2.0 and OpenID Connect: state, nonce, and PKCE

OAuth/OIDC have dedicated mechanisms to bind authorization responses to initial requests. Never conflate them into a single generic token because each protects a different part of the flow.

| Mechanism | Primary role | Binding |
| --- | --- | --- |
| **state** | Correlates authorization response with initiating request and prevents CSRF in redirect flows | Random value bound to browser/client transaction |
| **nonce** | Binds ID token to authentication request and reduces replay/injection | Nonce sent in request, checked inside ID token |
| **PKCE** | Binds authorization code to the client instance that generated the code verifier | Code challenge in request, verifier at token exchange |
| **redirect_uri** | Restricts where authorization responses can be delivered | Exact registered URI per profile |

### 14.1. State

The client generates an unpredictable random `state`, stores it bound to the browser/session transaction, and sends it in the authorization request. When the callback returns, the client compares the received `state` with the stored value. If missing or mismatched, reject the response.

Never use a static `state` across logins. Never accept a callback-supplied `state` without comparing it against the originating transaction. Avoid placing personal data or secrets in `state`; use an opaque random value referencing server-side state.

### 14.2. Nonce

In OIDC, `nonce` is sent in the Authentication Request and must match the `nonce` claim in the ID Token when required by the flow. It binds the ID Token to a specific request and mitigates certain replay and token-injection attacks.

`nonce` does not replace `state` in all flows and does not replace PKCE. Clients must also verify signatures, issuer, audience, expiry, and other OIDC claims per profile.

### 14.3. PKCE

PKCE generates a random secret `code_verifier` and sends a `code_challenge` in the authorization request. When exchanging the authorization code for tokens, the client presents the verifier. The authorization server validates the matching verifier.

PKCE prevents authorization code interception and, in modern configurations, contributes to CSRF mitigation when implemented strictly per profile. Still, clients must manage transaction/correlation state and follow current OAuth/OIDC security guidance. Do not arbitrarily drop `state` or `nonce` simply because PKCE is enabled without evaluating the flow and library.

### 14.4. SameSite cookies in callbacks

OIDC callbacks can be top-level `GET` or cross-site `POST` depending on the response mode. `SameSite=Lax` generally works with safe top-level navigations, yet may omit cookies on cross-site `POST` callbacks such as `form_post`.

Clients must design transaction correlation so callbacks remain securely verifiable. Purpose-built temporary cookies, server-side state, and token binding can be used; any `SameSite` exceptions must be narrowly scoped, `Secure`, and short-lived. Never disable CSRF validation on callbacks.

## 15. APIs using bearer tokens in the Authorization header

CSRF generally applies less to APIs where JavaScript explicitly attaches a bearer token to the `Authorization` header, because browsers do not automatically attach such headers to cross-site requests like session cookies.

However, this depends on how tokens are stored and transmitted:
- If an access token is stored in a cookie, requests can still be vulnerable to CSRF.
- If a token resides in `localStorage`/`sessionStorage`, XSS can read and steal it.
- If a token resides in memory, XSS can still drive the app or call APIs within the current context.
- If an API falls back to cookies, CSRF risk still exists.
- If the browser automatically sends HTTP authentication or client certificates, ambient credential behavior must be evaluated.

Never conclude "using JWT means no CSRF." JWT is a format; the critical question is whether credentials are sent automatically by the browser and where the server accepts them.

### 15.1. SPAs and session cookies

An SPA using session cookies still needs CSRF protection. A common pattern is:
1. The server issues an `HttpOnly`, `Secure`, and appropriately scoped `SameSite` session cookie.
2. The server provides a CSRF token via a same-origin endpoint.
3. The SPA holds the token in memory and sends a custom header on state-changing requests.
4. The server validates the token, session, and `Origin`/Fetch Metadata.
5. CORS permits only strictly required origins.

Do not allow arbitrary origins to read the CSRF token endpoint. Do not set a broader session cookie `Domain` than needed.

### 15.2. Backend-for-Frontend

A Backend-for-Frontend (BFF) can hold access/refresh tokens on the server and use an `HttpOnly` session cookie with the browser. This keeps OAuth tokens out of JavaScript, but because the browser still sends the session cookie automatically, state-changing BFF endpoints still require CSRF defenses.

## 16. WebSockets and other browser protocols

A WebSocket handshake starts with an HTTP request, and browsers can attach session cookies. A malicious page can attempt to open a WebSocket to another server while the browser carries the victim's cookies.

Servers should validate:
- Exact `Origin` against an allowlist.
- Valid authentication/session.
- Authorization for the channel/topic/resource.
- CSRF-like origin restrictions prior to upgrade.
- Rate limits and connection caps.
- Avoiding query parameters for credentials where they could leak into logs.

Origin checks matter because browser JavaScript cannot arbitrarily forge `Origin`. However, non-browser clients can set arbitrary headers; real authentication is still required.

Other protocols such as WebRTC signaling, event streams, or browser-based RPC must also be evaluated for automatic credential attachment and cross-site request initiation.

## 17. XSS can bypass CSRF defenses

CSRF tokens protect against requests forged from another origin. If an attacker executes JavaScript within the application's origin via XSS, that script can:
- Read CSRF tokens from the DOM or responses accessible to the legitimate app.
- Send requests with custom headers.
- Leverage session cookies without needing to read `HttpOnly` cookies.
- Alter UI elements or trick users into confirming actions.
- Perform actions permitted by the current session.

Therefore:
- Apply context-aware output encoding.
- Sanitize untrusted HTML.
- Deploy an appropriate CSP.
- Restrict third-party scripts.
- Avoid `unsafe-inline` and `eval` wherever possible.
- Use Trusted Types where appropriate.
- Secure dependencies and templates.
- Never place CSRF tokens where third-party scripts can read them.

`HttpOnly` mitigates cookie theft via JavaScript, yet cannot stop XSS scripts from issuing requests under the active session. CSRF and XSS defenses must be deployed together.

## 18. Frameworks and middleware

Web frameworks commonly ship CSRF middleware, though it must be enabled and configured properly. Never assume every route is automatically protected.

During integration:
- Identify which routes rely on cookie/session authentication.
- Enable CSRF middleware for all appropriate unsafe methods.
- Review forms, AJAX calls, multipart uploads, and API routes.
- Configure cookie `SameSite`/`Secure`/`HttpOnly` attributes.
- Define narrow endpoint exemptions for webhooks or callbacks verified via separate mechanisms.
- Never exempt all `/api/*` routes merely because "API" appears in the path.
- Test middleware behind reverse proxies and across subdomains.
- Check CSRF token rotation after login, logout, and session renewal.

Server-to-server webhooks do not use browser cookies and typically authenticate via signatures, yet they require their own verifier; an exemption must never mean an unverified public endpoint.

### 18.1. Avoid overly broad exemptions

Certain endpoints require legitimate cross-site `POST` requests, such as payment or identity provider callbacks. You should:
- Verify protocol signatures/state/assertions.
- Restrict routes and HTTP methods.
- Check issuer/audience/transaction.
- Enforce replay protection.
- Record audits.
- Never extend exemptions to unrelated endpoints.

## 19. Logging, monitoring, and response

CSRF events can point to suspicious forms or origins, token mismatches, incompatible cookie policies, or active XSS exploitation.

Log:
- Endpoint and HTTP method.
- Sensitivity-reduced `Origin`/`Sec-Fetch-Site`.
- CSRF validation result/reason code.
- Pseudonymized session reference.
- Tenant/client and correlation ID.
- Timestamp and outcome.
- Token mismatch rates by browser/version.

Never log CSRF tokens, session cookies, `Authorization` headers, or sensitive bodies. `Referer` can carry query strings and sensitive data; store only the origin or minimal needed details.

Upon detecting CSRF:
1. Identify affected endpoints and executed side effects.
2. Inspect impacted sessions and accounts.
3. Revoke sessions or credentials if compromise is indicated.
4. Reverse transactions under business recovery policies where feasible.
5. Fix token/`Origin`/`SameSite` policies.
6. Investigate potential XSS, subdomain takeover, and cookie injection.
7. Notify users/owners per incident policy.
8. Add regression tests.

## 20. Threat model and common pitfalls

| Threat/Pitfall | Consequence | Control |
| --- | --- | --- |
| **Checking only session cookies** | Forged CSRF requests are accepted as valid | CSRF tokens and origin/context checks |
| **State-changing GET** | Links or images can trigger side effects | Unsafe HTTP methods and CSRF validation |
| **Unbound CSRF tokens** | Tokens can be reused across accounts/sessions | Synchronizer tokens or signed binding |
| **Unsigned double-submit** | Cookie injection via subdomain can bypass checks | Signed double-submit and host-only cookies |
| **SameSite=None without Secure** | Cross-site cookies rejected by browsers or weakly configured | `SameSite=None; Secure` only when required |
| **Assuming SameSite is sufficient** | Same-site subdomains or special flows retain risk | Tokens, `Origin`, and Fetch Metadata |
| **CORS wildcard/reflected origin** | Untrusted origins read responses or abuse credentials | Exact allowlists and strict credential policies |
| **Origin substring check** | Spoofed origins containing the valid domain pass | Parse and match exact scheme/host/port |
| **Unchecked login CSRF** | Victim's browser forced into attacker's account | Login CSRF tokens and transaction correlation |
| **Logout via GET** | Attackers force users to log out | `POST` with CSRF protection |
| **Unchecked OIDC state** | Callbacks can be bound to wrong transactions | Random `state` with server-side correlation |
| **Conflating state, nonce, and PKCE** | Missing a protocol protection layer | Implement each mechanism's exact semantics |
| **XSS** | Same-origin scripts read tokens and issue requests | XSS prevention, CSP, and dependency security |
| **Overly broad cookie Domain** | Untrusted subdomains can affect cookies | Host-only/`__Host-` cookies when suitable |
| **Broad CSRF middleware exemptions** | Sensitive routes left unprotected | Per-endpoint exemptions with dedicated verifiers |
| **Cookie-based BFF without CSRF** | Browser sends session cookies automatically | CSRF tokens and origin checks |
| **WebSocket lacking Origin checks** | Browsers can open unintended connections | Origin allowlist and session authorization |
| **Logging tokens/sessions** | Credentials or sessions exposed | Redaction and access control |

## 21. Example: changing a recovery email

A logged-in user wants to change their recovery email. This is sensitive because the new email can become an account-takeover channel.

A secure flow could be:

1. The browser loads the form with a session cookie.
2. The server issues a CSRF token bound to the session.
3. The user enters the new email address.
4. The browser sends a `POST` with the cookie, CSRF token, and `Origin`.
5. The server checks session, CSRF token, `Origin`, and account state.
6. The server triggers reauthentication/step-up per risk policy.
7. The server creates a pending change and sends verification to the new email.
8. The server sends a notification to the old verified channel.
9. Only after the new email is verified and policy completes does the recovery contact switch.
10. Auditing logs the actor, timestamp, and outcome without logging tokens or secrets.

~~~mermaid
flowchart TD
    A[User opens security settings] --> B[Server issues session-bound CSRF token]
    B --> C[User enters new email]
    C --> D[POST + cookie + token + Origin]
    D --> E{Session, token, and origin valid?}
    E -- No --> X[Reject]
    E -- Yes --> F[Reauthentication / step-up]
    F --> G{Assurance met?}
    G -- No --> X
    G -- Yes --> H[Create pending email change]
    H --> I[Verify new email and notify old channel]
    I --> J[Complete per policy and audit]
~~~

If an attacker can only trick the browser into sending a `POST` without knowing the CSRF token, the request is rejected. If the attacker has XSS in the origin, the token can be read or abused; thus this example still depends on XSS prevention.

## 22. Testing CSRF and authentication

| Test case | Expected result |
| --- | --- |
| State-changing POST without CSRF token | Rejected |
| Invalid token or token from another session | Rejected |
| Valid token for same session | Proceeds to authentication/authorization |
| GET endpoint modifying data | Does not exist or produces no side effects |
| Cross-site form POST with cookie | Blocked by token/origin/SameSite policy |
| Cross-site simple request | Causes no side effects even though response is unreadable |
| Suffix-spoofed Origin | Rejected |
| Missing Origin on sensitive endpoint | Handled per strict policy |
| Referer fallback from different origin | Rejected |
| `Sec-Fetch-Site` cross-site | Blocked or passes only narrow reviewed exemption |
| `SameSite=Lax` with top-level GET | Flow works without creating side effects |
| `SameSite=Strict` with external links | UX/callbacks verified per design |
| `SameSite=None` | Works only with `Secure` and additional CSRF defenses |
| Untrusted subdomain | Cannot overwrite session cookie or forge CSRF tokens |
| Login CSRF | Cannot force browser into attacker's account |
| Logout CSRF | Cross-site request cannot force unauthorized logout |
| OIDC state mismatch | Callback rejected |
| OIDC nonce mismatch | ID token rejected |
| Wrong PKCE verifier | Token exchange fails |
| BFF cookie session | Unsafe requests still require CSRF tokens |
| Bearer token only in `Authorization` header | Verified no cookie fallback/ambient credentials |
| XSS simulation | Confirms XSS can bypass CSRF and requires separate defense |
| WebSocket from unknown origin | Handshake rejected |
| Cross-site webhook | Accepted only after signature/event verification |
| CSRF token in URL/logs | Absent |
| Audit inspection | Reason codes present without raw cookies/tokens |

### 22.1. Testing in real browsers

CSRF depends on browser cookie behavior. Test on supported browsers and versions covering:
- `SameSite` defaults.
- Top-level navigations and cross-site POSTs.
- Iframes and third-party cookie restrictions.
- Redirects from IdPs/payment providers.
- Same-site but cross-origin subdomains.
- Cookie prefixes and `Domain`/`Path`.
- Browser privacy modes.
- SPA `fetch` credentials and CORS preflights.

Never rely solely on `curl` tests because `curl` does not accurately emulate automatic browser cookie attachment and Same-Origin Policy enforcement.

## 23. Review checklist

| Question | Sign of good design |
| --- | --- |
| Does the API use ambient credentials? | Cookies/HTTP auth are clearly identified |
| Do unsafe methods have CSRF protection? | `POST`/`PUT`/`PATCH`/`DELETE` are validated |
| Is GET genuinely safe? | Causes no business state modifications |
| Are tokens bound to sessions? | Random, server-verified, and unpredictable |
| Is double-submit protected against injection? | Signed/session-bound if used |
| Are cookies properly configured? | `Secure`, `HttpOnly`, `SameSite`, and host-only |
| Are Origin/Referer matched strictly? | Scheme, host, port, and clear fallback |
| Is Fetch Metadata used appropriately? | Cross-site unsafe requests are controlled |
| Is CORS tightly allowlisted? | No wildcards or arbitrary origin reflection |
| Are login/logout protected? | CSRF defenses and flow correlation present |
| Do OAuth/OIDC have state/nonce/PKCE? | Semantics of each mechanism verified |
| Does the BFF have CSRF defenses? | Session cookies are not left unprotected |
| Are bearer tokens truly non-ambient? | Not stored in cookies or accepted via fallback |
| Are XSS defenses adequate? | CSP, output encoding, and dependency review |
| Do WebSockets check Origin? | Origin allowlist and authorization enforced |
| Are exemptions narrow? | Webhooks/IdP callbacks have dedicated verifiers |
| Are audits free of secrets? | No tokens, cookies, or CSRF values logged |
| Are real browser tests included? | Forms, iframes, redirects, subdomains, and `SameSite` |

### Self-check scenarios

**Scenario 1:** A user signs in legitimately and the browser sends the session cookie in a request. Is that enough proof to conclude the user intentionally initiated the request?

**Answer:** No. The cookie proves the browser holds a session; CSRF tokens and origin/context checks help verify the request came from a legitimate flow.

**Scenario 2:** An attacker cannot read the response due to the Same-Origin Policy. Can they still cause CSRF?

**Answer:** Yes. Forms or simple requests can still be sent and trigger side effects even if the attacker cannot read the response.

**Scenario 3:** A session cookie has `HttpOnly`. Is CSRF prevented?

**Answer:** No. `HttpOnly` prevents JavaScript from reading the cookie; the browser still attaches the cookie automatically per cookie policy.

**Scenario 4:** The application uses `SameSite=Lax`. Can CSRF tokens be dropped from all endpoints?

**Answer:** No. `SameSite` is a defense layer; top-level navigations, same-site subdomains, and special flows still need evaluation. Sensitive endpoints should have token/origin defenses.

**Scenario 5:** An API permits CORS only from the official frontend. Can CSRF tokens be omitted for cookie sessions?

**Answer:** No. CORS primarily governs reading responses; simple form requests can still be sent. Cookie-authenticated unsafe endpoints require CSRF defenses.

**Scenario 6:** An SPA puts bearer tokens in the `Authorization` header and sends no cookies. Is CSRF risk the same as with session cookies?

**Answer:** Usually lower because browsers do not automatically attach bearer token headers to cross-site requests. However, if tokens reside in cookies or the API allows cookie fallback, CSRF still applies; XSS remains a major risk.

**Scenario 7:** An OIDC flow already uses PKCE. Can `state` and `nonce` checks be skipped without reviewing the profile?

**Answer:** No. PKCE, `state`, and `nonce` have distinct semantics. Follow the flow, libraries, and current OAuth/OIDC guidance; do not arbitrarily skip correlation or ID token binding checks.

**Scenario 8:** A same-site subdomain is controlled by an attacker. Does `SameSite` completely protect the session cookie?

**Answer:** No. Same-site differs from same-origin. Host-only cookies, tokens, `Origin` validation, and subdomain controls are required.

## 24. Key takeaways

**CSRF exploits browsers' automatic attachment of credentials to trick servers into executing unintended requests under a valid session.** Session cookies verify logged-in state, not user intent per action. Defense requires session-bound CSRF tokens or signed double-submit, appropriate `SameSite`, `Origin`/`Referer` validation, and Fetch Metadata for unsafe requests.

Neither CORS nor the Same-Origin Policy blocks all cross-site requests; nor does `HttpOnly` prevent browsers from sending cookies. Login, logout, account recovery, and credential changes must all be protected. In OAuth/OIDC, `state`, `nonce`, and PKCE serve separate purposes and must be verified per protocol. Bearer tokens explicitly sent by clients in the `Authorization` header generally reduce CSRF risk when no ambient cookies exist, yet still require protection against XSS and token theft. Combine CSRF defenses with XSS prevention, authentication assurance, authorization, and real-browser testing to keep trust boundaries intact.
