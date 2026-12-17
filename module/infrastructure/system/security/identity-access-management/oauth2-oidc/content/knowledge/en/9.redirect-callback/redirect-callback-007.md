# Application Return URLs and Allowlist Validation

In OAuth 2.0 and OpenID Connect (OIDC), the **redirect URI** is the address to which the Authorization Server (AS) is permitted to redirect the browser after processing a sign-in or authorization request. The response-receiving endpoint at the application is commonly called the **callback endpoint**. This is a critical security boundary: if the AS sends an authorization code or error information to an address controlled by an attacker, the attacker can steal the code, manipulate the login transaction, or direct the user to a spoofed page.

Therefore, the client must register redirect URIs with the AS, and the AS must validate the URI in every authorization request under strict rules. The client must also validate the callback upon receiving a response: verify `state`, handle code/error properly, use PKCE to exchange the code, and validate the OIDC result before creating a session. An allowlist is not just a list of domains; it is a policy defining the exact URIs where a client is permitted to receive responses.

This content applies to OAuth/OIDC in general, including web applications, SPAs, mobile apps, and services. Each application type receives callbacks differently, yet all must bind responses to the right client, right transaction, and right registered destination.

## 1. Redirect URI and Callback Endpoint

The **Redirect URI** is the target address the client sends in an authorization request via the `redirect_uri` parameter. The AS checks this URI against the URIs registered for `client_id`. After the user signs in and handles consent, the AS redirects the user-agent back to that valid URI with an authorization code or error details.

The **Callback endpoint** is the client-side route or handler that receives the response. Examples:

```text
https://portal.example.org/oidc/callback
https://portal.example.org/login/return
https://mobile.example.org/auth/complete
```

The addresses above are illustrative only. A callback can be a web route handled by a backend, a page in an SPA, or a mobile app URI forwarded to the app by the operating system. The callback need not be a user-visible page; it may simply process transaction data and navigate the user to an appropriate screen.

The Redirect URI serves two related roles:

- **Response delivery target:** the AS sends the code or error only to an address verified for the client.
- **Authorization code binding:** the AS binds the code to the client and redirect URI in the transaction; when exchanging the code at the token endpoint, the client must supply the exact redirect URI per OAuth rules.

The AS must verify the redirect URI before issuing a code. The client must verify the response belongs to a pending transaction. Both sides enforce controls to prevent responses from being misdirected or misbound.

## 2. Why Register and Allowlist Redirect URIs?

If an AS accepts any URI sent by a client, an attacker can initiate an authorization request with a redirect URI pointing to their own website. After the user signs in, the AS may send the authorization code to that website. The attacker can then attempt to exchange the code for tokens if other bindings do not stop them.

Common risks include:

- **Authorization code interception:** the code is sent to an unintended domain or application.
- **Open redirect:** a valid application endpoint forwards the user to an arbitrary URL, defeating the initial allowlist.
- **Phishing:** the user is sent to a page with a spoofed interface after login or consent.
- **Login CSRF / session swapping:** a login response belonging to another account or transaction is attached to the current user's session.
- **OAuth mix-up:** the client misidentifies which authorization server sent a response when supporting multiple issuers/providers.
- **Token leakage:** codes or tokens appear in URLs, browser history, referrers, proxy logs, or analytics.

Allowlisting reduces the risk of sending responses to unapproved destinations. It must be combined with `state`, PKCE, HTTPS, issuer validation, and ID token verification; no single measure replaces all remaining controls.

## 3. Safe Redirect URI Registration

When creating a client registration, pre-define callback URIs per environment and application type. For instance, production and staging should use separate URIs so production codes cannot be redirected to a test environment.

| Application Type | Redirect URI Example | Controls Needed |
|---|---|---|
| Backend web app | `https://portal.example.org/oidc/callback` | HTTPS, exact hostname/path, callback on an organization-controlled domain |
| SPA | `https://app.example.org/auth/callback` | Exact origin/path, avoid sharing callback with routes that perform arbitrary redirects |
| Mobile app with universal/app link | `https://app.example.org/mobile/callback` | Associate domain with app via OS verification mechanism |
| Mobile app with custom scheme | `com.example.learning:/oauth2redirect` | App-controlled scheme, assess risk of other apps registering the same scheme |
| Native app with loopback | `http://127.0.0.1:{port}/callback` | Device-local loopback only; allow dynamic port per native app guidelines |

Examples are illustrative URI forms. Each provider may enforce its own registration rules; check the AS documentation and OAuth for Native Apps guidance.

### Exact Matching

For web clients, the redirect URI in a request must match a registered URI exactly, according to OAuth and provider matching rules. Do not match hostname alone while ignoring path, scheme, or port. For example, if registered:

```text
https://portal.example.org/oidc/callback
```

then the following URIs must be treated as different:

```text
http://portal.example.org/oidc/callback
https://portal.example.org/other/callback
https://portal.example.org:8443/oidc/callback
https://portal.example.org.evil.example/oidc/callback
```

Do not use broad wildcards like `https://*.example.org/*` for deployment convenience. Subdomains can be hijacked, delegated to third parties, or protected at different levels. If multiple callbacks are genuinely required, register each URI explicitly and manage ownership of the corresponding domains.

### Scheme, Host, Port, Path, and Query

A URI must be evaluated across all components:

- **Scheme:** web callbacks must use HTTPS in production. Never downgrade to HTTP due to certificate or configuration issues.
- **Host:** must be an approved hostname controlled by the organization/client.
- **Port:** must be controlled; never accept arbitrary ports for web callbacks.
- **Path:** must point to the exact callback handler, not a general-purpose redirect route.
- **Query:** avoid letting user-controlled parameters turn the callback into an open redirect; if the provider supports static queries in registration, match them strictly per provider rules.
- **Fragment:** OAuth redirect URIs should not contain fragments; fragments are not sent as part of an HTTP request to the server and can cause confusion across components.
- **Userinfo:** do not use `https://user@host/...` forms; the userinfo component can mislead users or URI parsers about the actual destination.

Do not normalize URIs in ways that loosen comparison. Differences in percent-encoding, dots, slashes, path casing, default ports, IDN/punycode, or `@` signs can produce inconsistent interpretations across proxies, frameworks, browsers, and the AS. Use vetted URI libraries and follow OAuth/provider rules; never write custom substring or naive regex comparisons.

## 4. Redirect URI Validation at the Authorization Server

The AS decides whether a response may be redirected to a URI. Safe sequence:

1. Identify the client from `client_id`.
2. Retrieve the list of registered redirect URIs for that exact client.
3. Verify the client is active and permitted to use the requested response type/grant.
4. Compare the request's `redirect_uri` against a registered URI using exact rules.
5. If mismatched, halt the request; do not redirect errors to an unverified URI.
6. If valid, bind the authorization code to the client, redirect URI, PKCE challenge, and transaction attributes.
7. When redirecting the response, use only the verified URI—never take another URL from an arbitrary parameter.

The AS must never accept a redirect URI merely because it shares a root domain or contains a registered hostname string. For example, `portal.example.org.attacker.test` is not a subdomain of `portal.example.org`. Checking `endsWith("example.org")` is also unsafe without proper hostname boundary parsing.

### Omitting `redirect_uri`

OAuth 2.0 defines rules where `redirect_uri` may be omitted in certain cases when only one URI is registered; however, in modern client design, explicitly send the URI and require the AS to validate it. This clarifies the transaction destination, helps the client exchange codes consistently, and reduces risk from configuration discrepancies.

If a client has multiple redirect URIs, never let the AS pick one based on untrusted data. The URI must be explicitly specified and verified for every authorization request.

## 5. Authorization Request and Callback Response

Example authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile%20courses.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

After authentication and consent handling, the AS may redirect back to the callback with a code:

```http
HTTP/1.1 302 Found
Location: https://portal.example.org/oidc/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
```

Or when the user denies or the AS cannot process the request, the response may contain an error:

```text
https://portal.example.org/oidc/callback?error=access_denied&state=RANDOM_STATE
```

All values above are illustrative. In practice, the client must properly encode URIs and queries, never concatenating unvalidated strings. The AS redirects the code/error only after validating the redirect URI.

### Callbacks Must Validate State

Upon receiving a callback, the client must not trust `code` or `error` simply because they appear in the query. The client must:

1. Identify the pending transaction using the returned `state`.
2. Compare state exactly with the value stored for that request.
3. Verify the transaction is unexpired, unconsumed, and belongs to the right client/issuer.
4. If `error` is present, handle the error per protocol and do not attempt to exchange a code.
5. If code is present, send the code with the PKCE verifier to the token endpoint over HTTPS.
6. Verify the ID token if using OIDC; establish an application session only after all checks succeed.

Callbacks missing state or with mismatched state must be rejected. Never use static state, never share a single global state across tabs, and never skip validation to “fix login issues.”

### Do Not Process Callbacks Multiple Times

Callbacks can be reloaded, resent by browser retries, or replayed by an attacker. An authorization code is single-use, and the transaction must be safely marked as consumed. In multi-instance applications, fetching/marking the transaction must prevent two instances from processing the same callback concurrently.

After the callback completes, the application should purge temporary transaction data and redirect the user to a clean URL. Do not retain codes in the session longer than necessary and do not log full callback URLs in access logs.

## 6. Open Redirects and Defenses

An open redirect is an application endpoint that accepts a destination URL from a request and redirects the user there without strict validation. A callback URI may be accurately allowlisted yet remain dangerous if the callback itself performs arbitrary redirects.

Example of an unsafe design:

```text
https://portal.example.org/oidc/callback?code=...&state=...&next=https://attacker.example
```

If the callback processes the code and then redirects the browser to an unvalidated `next` value, the user can be sent to a spoofed website. If codes or tokens are appended to the subsequent URL, sensitive data can also leak.

### Controlling Target URLs After Callback

- Prefer a fixed internal route after login.
- If returning to a user-selected page is required, save a validated internal route in the transaction prior to redirecting to the AS.
- Allow only internal relative paths following explicit rules; reject absolute URLs, scheme-relative (`//host`), backslashes, userinfo, and encodings that alter parsing.
- Never use `Host` or `X-Forwarded-Host` unverified by a trusted proxy to construct callback URLs.
- Never read `next`, `returnUrl`, `continue`, or `redirect` from the callback and redirect directly.
- If target domains must be allowlisted, parse the URI into components and match the exact hostname against a managed list; never use substring checks.
- Do not forward queries containing `code`, `state`, tokens, or internal errors to another URL.

A safe pattern is storing the internal target route in the server-side transaction before starting OAuth, then having the callback read only that route from the verified transaction and navigate to a valid internal route. Never trust a `next` value returned freely in the callback.

## 7. Allowlists in Multi-Tenant and Multi-Environment Systems

A SaaS system may serve multiple tenants, each with its own domain or IdP. Tenants should not be allowed to enter arbitrary callback URIs and use them immediately. Registering redirect URIs requires domain ownership verification, HTTPS checks, and change management.

A process may include:

1. Tenant declares the domain and callback path to use.
2. System verifies domain control via DNS, file challenge, or approved administrative process.
3. Verify the callback uses HTTPS, has no open redirect, and contains no dangerous paths.
4. Bind the URI to the exact tenant and client registration; never use a shared list allowing one tenant to receive another tenant's codes.
5. Record the requester, verification timestamp, configuration version, and approver.
6. When domain/path changes, re-verify and roll over in phases.

Development, staging, and production should have separate client registrations/redirect URIs. Do not put staging callbacks in production clients just for testing convenience. If dynamic preview environments require domains, use a bounded temporary registration mechanism with domain verification and auto-expiration; avoid broad wildcards on shared domains.

## 8. Redirect URIs by Application Type

### Backend Web Apps

Backend web apps typically use an HTTPS callback on an organization-controlled domain. The backend receives the code, validates state, retrieves the PKCE verifier, and exchanges the code at the token endpoint. After verifying the ID token, the backend creates an application session using secure cookies.

The callback route should be minimal: parse OAuth parameters, load no third-party scripts, render no content that could contain the code, and forward no queries to analytics. The backend must enforce request size limits, validate methods/content types if the provider supports different response modes, and protect the callback from CSRF per OAuth/OIDC mechanisms.

### SPA

An SPA can receive callbacks on an HTTPS route belonging to its registered origin. Because browser JavaScript can access URLs and application memory, minimize third-party scripts, use PKCE, state, and nonce, process the code quickly, and strip queries from the address bar via safe internal navigation.

If the architecture uses a Backend for Frontend (BFF), the callback can point to the backend; the backend handles the code and keeps tokens. The browser only maintains a cookie-based session with the BFF. CORS does not replace redirect URI allowlisting and does not validate callbacks.

### Mobile Apps

Native apps typically use an external user-agent/system browser and a redirect URI forwarded back to the app by the OS. Common options include:

- **Claimed HTTPS links:** verified universal links/app links binding a domain to a specific app.
- **Private-use URI scheme:** app-specific scheme; must evaluate the risk of other apps registering the same scheme.
- **Loopback redirect:** native app opens a local listener on the loopback interface and receives callbacks on a dynamic port per OAuth for Native Apps guidance.

Mobile apps must use Authorization Code + PKCE. Never embed a client secret in the installable package. With custom schemes, if multiple apps can register the same scheme, the code risks interception by another app; PKCE protects the code from being exchanged if the other app lacks the verifier. Claimed HTTPS links and loopback have distinct protection properties; choose based on platform and standard guidance.

### Background Services

The Client Credentials flow normally has no redirect URI because there is no interactive user and no authorization endpoint needed. The service sends token requests directly to the AS using its client identity. If a service acts as an OIDC client authenticating users, it will need redirects/callbacks matching the web or user-agent architecture used.

Do not register dummy redirect URIs just to make Client Credentials work. Configure endpoints only when the actual grant/flow requires redirects.

## 9. Redirect URIs and OAuth Mix-Up in Multi-Issuer Systems

When a client supports multiple authorization servers, one callback might receive responses from multiple issuers. If the client does not know which AS sent the response, a **mix-up attack** can occur: the client sends the code to the wrong issuer's token endpoint or associates tokens with the wrong trust configuration.

Mitigations include:

- Bind the selected issuer to each login transaction and store it alongside state, nonce, and PKCE verifier.
- Use dedicated redirect URIs per issuer when architecture/provider allows.
- When supported, inspect the `iss` parameter in the authorization response per RFC 9207 and compare it with the selected issuer.
- Exchange the code at the token endpoint of the exact issuer that initiated the transaction.
- Verify `iss` in the ID token and use that exact issuer's JWKS.
- Never take an issuer from an unverified token and use it to select keys or fetch metadata.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server A
    participant B as Authorization Server B
    C->>C: Create transaction binding issuer A, state, nonce, PKCE
    C->>A: Authorization request
    A-->>C: Callback with code, state, and issuer (if supported)
    C->>C: Verify state and issuer match A
    C->>A: Exchange code at A's token endpoint
    A-->>C: Token issued by A
    Note over C,B: Do not send A's code to token endpoint B
```

## 10. Common Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Allowlisting domain only, ignoring path/port/scheme | Code may reach an unintended callback | Perform full redirect URI matching per OAuth/provider rules |
| Using broad wildcards | Untrusted subdomains or paths may receive codes | Register specific URIs and verify domain control |
| Allowing redirects based on unvalidated `next` | Open redirect and phishing | Store validated internal route in the transaction |
| Building callback from Host header | Host header injection or wrong callback | Use fixed registered URIs; trust proxy headers only from trusted proxies |
| Using HTTP in production | Code can be intercepted or altered in transit | Use HTTPS and verify TLS |
| Omitting state checks | Forged callbacks or misbound transactions | Random state, stored per transaction and matched exactly |
| Omitting PKCE | Code interceptor can try exchanging code for tokens | Authorization Code + PKCE S256 |
| Callback loads third-party analytics/scripts | Code/state can leak via URL or referrer | Minimal callback page, redaction, and proper `Referrer-Policy` |
| Allowing callbacks not belonging to tenant | Code can reach the wrong app/tenant | Separate allowlists per client/tenant with domain verification |
| Not distinguishing issuers | OAuth mix-up and sending code to wrong AS | Bind issuer to transaction, validate response/ID token |
| Putting code in subsequent URLs after callback | Code leaks to other websites or logs | Process code at callback then redirect to clean URL |

## 11. Redirect/Callback Implementation Checklist

- Does each client have an explicit, owner-approved list of redirect URIs?
- Do production, staging, and development have separate clients/URIs?
- Do web callbacks use HTTPS with controlled hostnames/paths/ports?
- Does the AS match full URIs and reject mismatched URIs prior to redirecting?
- Are broad wildcards or callbacks on uncontrolled subdomains avoided?
- Do URIs contain no fragments or userinfo, and queries create no arbitrary redirects?
- Does the callback verify state and ensure the transaction is unexpired and unconsumed?
- Is the authorization code exchanged once using the PKCE verifier at the right token endpoint?
- Is the ID token verified for signature, issuer, audience, expiration, and nonce?
- Does the callback avoid recording codes/tokens in logs, analytics, browser referrers, or subsequent URLs?
- Are duplicate callbacks, AS errors, user denials, and concurrent login tabs handled?
- Do multi-issuer systems defend against OAuth mix-up and bind the exact issuer to transactions?
- Do mobile apps use external user-agents, PKCE, and platform-appropriate redirect URIs?
- Does Client Credentials avoid unnecessary redirect URI configuration?
- Does the process for adding/modifying/removing redirect URIs include auditing, domain verification, and rollback?

## 12. Standard References

- **OAuth 2.0 – RFC 6749:** redirect URI rules, authorization endpoint, callbacks, and Authorization Code Grant.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** guidance on redirect URIs, open redirects, code interception, and OAuth mix-up.
- **Proof Key for Code Exchange – RFC 7636:** PKCE binding authorization codes to clients.
- **OAuth 2.0 for Native Apps – RFC 8252:** redirect URIs, external user-agents, claimed HTTPS, and loopback for native apps.
- **OAuth 2.0 Authorization Server Issuer Identification – RFC 9207:** issuer parameter in authorization responses to mitigate mix-up risk.
- **OpenID Connect Core 1.0:** authorization requests, callbacks, ID tokens, and login result verification.

The Redirect URI is part of the OAuth/OIDC trust boundary. When the AS redirects only to exact registered URIs, the callback verifies state and PKCE, the client binds responses to the proper issuer, and the application avoids creating post-callback open redirects, authorization codes and sign-in results stay within their intended flow.
