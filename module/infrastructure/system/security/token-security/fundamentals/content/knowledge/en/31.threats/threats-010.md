# Phishing Redirect

A user receives a link saying “Sign in with SSO to confirm your session”. The link starts with a familiar application domain, redirects through an endpoint with a `next` parameter, and lands on a fake login page. In another scenario, an attacker tries to make the **Authorization Server (AS)** send the **authorization code** to a callback that does not belong to the OAuth client. Both exploit **trust in redirects**, but their attack conditions and defenses differ.

In **OAuth 2.0**, browser redirects are legitimate functionality: the AS authenticates the user, handles consent, and delivers the authorization response to the **redirect URI registered for the client**. In **OpenID Connect (OIDC)**, the client also verifies the ID token before establishing a login session. If a redirect does not properly bind **client identity, origin, callback URI, transaction state, and issuer**, an attacker can craft phishing links, steer users to fake pages, leak codes, swap sessions, or trick users into granting scopes to another application. **Reading an authorization code does not automatically yield an access token** if the AS enforces PKCE/client/redirect URI binding properly; however, it remains a risk that must be addressed.

This article belongs to the **Threats** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: trust models and the lifecycle of JWT/opaque tokens, access/refresh tokens, and OAuth 2.0/OIDC; issuance steps, claim validation, scope, audience, storage, revocation, and protection against token theft or replay. **Scope of this article:** identifying and defending against *phishing redirects* and related redirect vulnerabilities, not building fake pages for account takeover.

> **Rule:** A URL containing a familiar domain **does not prove the final destination is safe**. Perform exact redirect URI matching at the AS, process callbacks per single-use session and transaction, do not allow arbitrary `next`/`returnUrl` values; combine **PKCE, `state`, `nonce`, and issuer validation** according to each mechanism's exact role.

## 1. Learning Objectives

After this article, you can:

1. Explain redirects in the Authorization Code Flow + PKCE, and the roles of the AS, client/BFF, browser, and Resource Server.
2. Distinguish **phishing login**, **consent phishing**, **redirect URI manipulation**, **open redirector**, **authorization response leakage**, **login CSRF**, and **AS mix-up**.
3. State the risks of `redirect_uri`, `next`, `returnUrl`, `continue`, and deep links.
4. Design **exact matching redirect URI** validation tied to client registration; avoid prefix/suffix/substring validation.
5. Explain why PKCE S256, client authentication, `state`, OIDC `nonce`, issuer binding, and HTTPS **complement each other**.
6. Protect callbacks, code exchange, and browser navigation; avoid recording codes/tokens in history, `Referer`, logs, and analytics.
7. Evaluate BFF, SPA, native app, verified app link, loopback redirect, and reverse proxy channels.
8. Distinguish authorization codes, access tokens, ID tokens, refresh tokens, and JWT/opaque formats; understand audience/scope, revocation, and DPoP/mTLS.
9. Review Java/Spring Security examples for return URL allowlists and server-side OAuth transaction validation.
10. Build a test matrix, detection signals, and incident response for phishing redirects.

## 2. Legitimate Redirects in OAuth 2.0/OIDC

### 2.1. Authorization Code Flow + PKCE

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User Browser
    participant C as OAuth Client or BFF
    participant AS as Trusted Authorization Server
    participant RS as Resource Server
    U->>C: Open protected page
    C->>C: Create state and code_verifier; nonce if OIDC
    C-->>U: Navigate to trusted AS authorize endpoint
    U->>AS: client_id, registered redirect_uri, code_challenge, state
    AS->>AS: Check client, redirect URI, authenticate, consent/scope policy
    AS-->>U: Redirect to registered client callback with code and state
    U->>C: Callback code and state
    C->>C: Validate state against browser transaction; consume once
    C->>AS: POST token: code, redirect_uri, code_verifier, client auth if needed
    AS-->>C: Access token; optional ID/refresh tokens by profile
    C->>C: Validate issuer, OIDC ID token nonce/audience, establish session
    C->>RS: Access token for allowed audience/scope
    RS-->>C: Resource after token and object authorization
~~~

The AS may reuse an existing SSO/consent state, so it does not necessarily show a login form every time. However, **redirect registration**, OAuth transaction binding, and client/issuer validation remain mandatory.

### 2.2. Trust Boundaries

| Party | What is trusted | What is not automatically trusted |
|---|---|---|
| Browser | Enforces navigation and cookie origin rules. | Links from email/chat/QR, other tabs, or browser extensions. |
| OAuth client | Trusted AS config, registered client ID/callback, user session. | Arbitrary `next`/`returnUrl` URLs supplied by a request. |
| AS | Client registration/redirect URI, grant and consent state. | A callback accepted merely because it contains the string `example.com`. |
| Resource Server | Trusted issuer/AS introspection, token validation. | ID tokens, authorization codes, or tokens with the wrong `aud`. |
| User | Authenticated SSO origin/RP and clearly understood consent UI. | Logos, email headers, or shortened URLs. |

### 2.3. Code vs. Access Token

The Authorization Code Flow returns a **code** on the front channel, and the token endpoint exchanges that code for an access token:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/login/oauth2/code/company?code=EXAMPLE_CODE&state=EXAMPLE_STATE
Cache-Control: no-store
~~~

The code must be **short-lived, single-use, and bound to the client/redirect URI and PKCE**. A leaked code does not automatically exchange for an access token if bindings are enforced properly, yet it remains a serious indicator of redirect or telemetry exposure and can be chained with other vulnerabilities.

### 2.4. OIDC Login vs. API Authorization

An OIDC client must verify the ID token: `iss`, `aud`, `exp`, `nonce` per transaction/profile, and subject. Do not send an ID token in place of an access token to an RS. Access tokens (JWT/opaque) must be validated by the RS for the expected issuer, audience, scope, expiration, and current object/tenant permissions.

## 3. Classification of Redirect Threats

| Type | Vulnerability / Mechanism | Possible Consequences | Primary Defense |
|---|---|---|---|
| **Fake login page** | Browser navigates to a fake AS origin. | Password/MFA phishing. | Origin awareness, passkeys/WebAuthn, safe URL handling. |
| **Malicious consent** | Attacker's app uses the **real AS** to request scopes. | User grants permissions to an untrusted client. | Client governance, consent clarity, scope minimization. |
| **Redirect URI manipulation** | AS allows a callback outside registration. | Front-channel code/token sent to the wrong host. | Exact redirect URI comparison. |
| **Client-side open redirector** | `/redirect?next=...` redirects to an arbitrary site. | Phishing link starts at a real host; possible leakage. | Strict relative return allowlist and safe callbacks. |
| **Login CSRF / session swapping** | Callback lacks transaction-bound `state`. | Victim is bound to an unwanted session/account. | Random `state`, session binding, one-time consumption. |
| **Authorization code interception** | Code leaks via app/link/log/deep link. | Attacker attempts to exchange the code for tokens. | PKCE S256, client auth, short-lived single-use codes. |
| **Authorization server mix-up** | Client confuses issuer/token endpoint. | Code may be sent to the wrong AS. | Issuer binding / RFC 9207 and trusted configuration. |
| **Referer / history leakage** | Callback leaves code/token in the URL. | Third-party logs/analytics receive credentials. | Callback hygiene, Referrer-Policy, `no-store`, redaction. |
| **Native URI interception** | Custom scheme/deep link intercepted by another app. | Unauthorized app receives the redirect response. | RFC 8252, verified app links, PKCE. |
| **Subdomain takeover** | Legacy callback hostname is no longer controlled. | Attacker receives redirects on a registered domain. | Domain inventory, ownership validation, removing stale URIs. |

Do not equate **a user opening a fake website** with **an OAuth code having been stolen**: a phishing site can succeed even when the AS implements standard OAuth. Conversely, an open redirect is a technical vulnerability even if nobody enters a password.

## 4. Scenario A — Redirecting to a Fake Login Page

### 4.1. The Final Destination Is What Matters

A user clicks a link from an “SSO expired” message. The initial page is `app.example.com`, but `/go?next=...` leads to a different origin displaying a fake login UI.

~~~text
Expected identity provider:
  https://login.example.com

Untrusted destination:
  https://signin-example.security-check.invalid
~~~

These are illustrative addresses. You must verify the **final origin in the browser** and the configured SSO policy, not just part of a URL in an email or the HTTPS padlock icon: HTTPS on a fake domain **does not certify it as the organization's AS**.

### 4.2. Open Redirects Make Phishing Links Look Deceptively Trustworthy

~~~text
https://app.example.com/leave?next=https://signin-example.security-check.invalid
~~~

If the `/leave` endpoint returns an HTTP 302 to an arbitrary `next`, the link starts on a real host but ends on the attacker's page. **Never choose an external URL directly from `next`**. HTTPS or cookies on the initial host do not make the destination site trustworthy.

### 4.3. MFA and Passkeys

Passkeys/WebAuthn bind cryptographic proofs to the RP ID/origin and can mitigate phishing on fake domains. Traditional OTP/MFA can still be phished or relayed in certain scenarios. Combine **origin checks, passkeys, blocking arbitrary redirects, consent governance, and incident handling**, rather than claiming “having MFA eliminates phishing”.

### 4.4. Compromised Users Can Impact Tokens

A leaked password can let an attacker initiate a real login and obtain access/refresh tokens. Consent phishing with a malicious OAuth client can produce **valid tokens for the attacker's client** without stealing a password. You must review grants/sessions and revoke tokens/consents, rather than mechanically resetting the password alone.

## 5. Scenario B — The AS Accepts an Invalid `redirect_uri`

### 5.1. Suspicious Authorization Request

~~~http
GET /authorize?response_type=code&client_id=shop-bff&redirect_uri=https%3A%2F%2Fattacker.invalid%2Foauth%2Fcallback&scope=orders%3Aread&state=EXAMPLE_STATE&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

The AS must compare `redirect_uri` against the registration for the **exact `client_id`**. If the URI differs, **do not issue a code/token** and do not redirect errors to the unvalidated URI. Display the error on an AS-controlled page or via a safe error mechanism.

### 5.2. Exact Matching Instead of Prefix/Contains

Example registration:

~~~text
client_id: shop-bff
allowed callback:
  https://app.example.com/login/oauth2/code/company
~~~

Do not accept addresses that merely “look similar”:

~~~text
https://app.example.com.attacker.invalid/callback
https://app.example.com@attacker.invalid/callback
https://app.example.com/callback?next=https://attacker.invalid
https://app.example.com.evil.invalid/path
~~~

`startsWith("https://app.example.com")`, `endsWith("example.com")`, or `contains("example.com")` is insufficient. The OAuth Security BCP requires **exact string matching against registered redirect URIs**, with specific exceptions for native app loopback ports per RFC 8252. Do not relax this via wildcards/open registration or by “roughly canonicalizing” and accepting.

### 5.3. The Token Endpoint Must Bind the Code

An authorization code is bound to the **client, redirect URI, and PKCE challenge**. The token endpoint validates single-use/expiry of the code, client authentication if applicable, `redirect_uri` per protocol, and `code_verifier`. This reduces the chance that a leaked code can be exchanged for tokens by another client or redirect. However, do not treat PKCE as an excuse to allow arbitrary `redirect_uri` values.

### 5.4. Registration and Domain Ownership

The process for registering/modifying redirect URIs must be protected by administrative privileges, approval/auditing when needed, and ownership verification for permitted hosts. When retiring an app/subdomain or changing domains, revoke stale callbacks; **subdomain takeover** of a registered redirect URI can cause the AS to send codes to an attacker-controlled host.

## 6. Scenario C — Open Redirect at the Client's Callback or Route

### 6.1. A Valid Callback Alone Is Not Enough

The AS is configured accurately:

~~~text
https://app.example.com/oauth/callback
~~~

The client processes the code, then reads `next`/`returnUrl` from the query string, a cookie, unprotected session state, or the request body and returns an external `Location`. Here an attacker can abuse the **legitimate client domain as an intermediate phishing hop**, or exploit the code's presence in the URL if the callback leaks via `Referer`/logs/analytics.

### 6.2. Tricky URL Values

~~~text
/redirect?next=https://attacker.invalid
/redirect?next=//attacker.invalid
/redirect?next=%2F%2Fattacker.invalid
/redirect?next=\attacker.invalid
/redirect?next=/safe%0d%0aLocation:%20https://attacker.invalid
~~~

These illustrate parser/canonicalization/HTTP header handling bug classes, **not payloads to test against external websites**. A rule that “only checks whether the path starts with `/`” still fails on `//`, backslashes, and encoded separators. Use server-owned route IDs or **strict normalized relative paths**; never pass raw user input into `Location`.

### 6.3. Ordered Secure Callback Handling

1. Verify `state` belongs to the pending session/transaction, within TTL, and consume it once.
2. Verify the return path stored server-side after **relative path validation**.
3. Exchange the code with the AS using the proper client/redirect URI/PKCE.
4. For OIDC, validate `iss`, `aud`, `nonce`, and `exp` on the ID token; establish a secure session.
5. Do not forward `code`, `state`, access/refresh tokens, or ID tokens into the next URL.
6. Redirect to a validated **internal route**, such as `/orders`.

~~~http
HTTP/1.1 303 See Other
Location: /orders
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

### 6.4. `state` Is Not an External Return URL

Use a random `state` as a lookup key to a server-side authorization transaction bound to the browser session, issuer/client configuration, nonce/PKCE, and a **safe internal return route**. If any URL data is placed inside `state`, it must be tamper-protected and destination-validated; **never read `state` and blindly redirect**. Session binding, TTL, and one-time consumption prevent login CSRF/replay.

### 6.5. Preventing Browser and Log Leakage

A callback URL containing a code can enter reverse-proxy logs, APM, analytics, browser history, third-party resources, or `Referer`. Use server-side callbacks, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`/appropriate header policies, do not embed third-party resources on the callback page, consume the code quickly, redirect to a clean URL, and **allowlist log fields** instead of logging raw URLs/bodies/headers.

## 7. Login CSRF and Session Swapping via Callback

### 7.1. Not Every Attack Needs to Steal a Token

**Login CSRF** can force a victim's browser to complete a login session **that the browser did not intentionally initiate**, for instance binding the victim's session to an attacker's account. This is a failure of **binding between the authorization request, browser session, and callback**, distinct from stealing an access token or tricking someone into typing a password on a fake page.

~~~text
Legitimate flow:
  Browser session S1 creates OAuth transaction T1 with state ST1
  Callback containing state ST1 is accepted only by S1 / T1

Vulnerable flow:
  Client accepts callback with any state or without matching transaction
  An unrelated authorization response may be bound to victim browser
~~~

### 7.2. What Does `state` Protect?

`state` is typically an **unpredictable random value generated per authorization transaction**. The client stores it in a server-side session/transaction store or uses an equivalent mechanism ensuring integrity and session binding. The callback must:

- Require the exact state issued by the client for that browser/transaction.
- Enforce one-time consumption and expiration; a repeated callback must not create a second login.
- Bind it to the selected issuer, client registration, redirect URI, PKCE verifier, OIDC nonce, and return path.
- Never use an attacker-supplied state to determine the post-login redirect destination.
- Never log `state` alongside `code` in logs, tickets, analytics, or third-party resources.

### 7.3. `state` Is Not User Authentication

A valid state **does not prove the code was issued by the right AS**, does not prove the user logged in successfully, and does not check scopes/audience. It only correlates the response with the client-side transaction. In a multi-AS client, `state` must be bound to the issuer/endpoint to prevent mix-up.

### 7.4. OIDC `nonce` Has a Distinct Role

`nonce` is included by the client in the authentication request and verified in the ID token per the OIDC profile, binding the ID token to the request and preventing ID token replay/substitution. **`state` protects request–response correlation/CSRF, `nonce` binds the ID token, and PKCE binds the authorization code to the verifier**. None of these replace exact redirect URI matching or API authorization.

### 7.5. Multiple Tabs, Session Fixation, and Races

Each tab/authorization attempt needs its own transaction. Do not store a single global `lastState` or `lastCodeVerifier` where tab A overwrites tab B. After login, a BFF needs session fixation defenses—typically rotating the session ID, using appropriate `HttpOnly`, `Secure`, and `SameSite` cookies, and enforcing CSRF controls.

## 8. PKCE and Authorization Code Interception

### 8.1. PKCE S256 per RFC 7636

If a code is read on the front channel, **Proof Key for Code Exchange** requires the party exchanging the code at the token endpoint to prove knowledge of the previously generated `code_verifier`.

~~~text
Per transaction:
  code_verifier = high entropy random value
  code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
  code_challenge_method = S256

Authorization request:
  code_challenge; code_challenge_method=S256

Token request:
  code; original code_verifier

AS:
  Compare derived challenge to stored challenge for that code
~~~

The code verifier must follow the spec's entropy and encoding rules and must not be logged. **Never use `plain` when S256 is available**; configure the AS to verify PKCE with authorization codes according to policy/BCP.

### 8.2. PKCE Does Not Legitimize a Wrong Redirect

If the AS sends a code to an attacker's host, PKCE may make the code **harder to redeem**, but the browser was still sent to the wrong origin, where the attacker can further phish the user or combine XSS/compromise to steal the verifier. The root cause remains **the AS allowing a redirect URI outside registration**. Block it at the AS; never invoke PKCE to relax validation.

### 8.3. Confidential Client Authentication Is an Additional Layer

A BFF/confidential client can authenticate at the token endpoint using a client secret, `private_key_jwt`, or mTLS. That proves **client identity**, whereas PKCE proves **the transaction's code verifier**; neither replaces the other. SPA/native public clients **cannot protect a static client secret** the way a backend can.

### 8.4. The Token Endpoint Must Bind the Code

- Enforce short TTL and single-use on the code.
- Bind the code to the exact `client_id` and redirect URI per protocol.
- Verify the PKCE `code_verifier`/`code_challenge`.
- Enforce client authentication when applicable.
- Never accept GET or log raw codes/PKCE verifiers.
- Issue scopes/audience from the approved grant/consent, not from callback query parameters.

**Note:** PKCE does not stop users from typing their passwords into a phishing site, nor does it stop XSS running inside the app origin from exercising the app's permissions. Consent phishing on the real AS can also still occur.

## 9. Authorization Server Mix-Up and Issuer Binding

### 9.1. Multi-AS Clients Need Originator Binding

An application supports login from two identity providers/Authorization Servers. If the callback handler picks the token endpoint using a query parameter or URL prefix instead of the initiated transaction, a code from AS-A could accidentally be sent to AS-B. This is the **authorization server mix-up** class of vulnerabilities.

~~~text
Transaction T1:
  selected AS = https://login-a.example.com
  expected token endpoint = AS-A/token
  registered client = Client-A
  state = ST1

Unsafe callback:
  chooses token endpoint using untrusted issuer query
~~~

### 9.2. Server-Owned Issuer Configuration

When starting an authorization request, the client stores the selected issuer, authorization/token endpoints, client ID, callback, PKCE verifier, and state from trusted configuration. The callback must validate against that exact transaction, **never letting user-controlled query parameters choose the token endpoint**.

### 9.3. RFC 9207 and OIDC Validation

- **RFC 9207** defines issuer identification in the OAuth authorization response so clients can detect mix-up when supported.
- **OIDC** requires verifying `iss` in the ID token matches the selected OP, alongside `aud` and `nonce` per profile.
- **RFC 8414 / OIDC Discovery** provides issuer metadata/endpoints; retrieve them only from trusted/validated sources.
- A valid `state` **is not enough** if the transaction does not bind the issuer and endpoint.

### 9.4. Warning About URLs in Token Headers

A client/RS must never take `jku`/`x5u`/`kid` from an attacker-supplied JWT to arbitrarily fetch JWKS or select a new issuer. AS mix-up happens before or during the authorization response, whereas JWT key confusion occurs during token validation; **both require trusted configuration**.

## 10. Consent Phishing: Even a Real Authorization Server Can Be Abused

### 10.1. An Attacker's App Can Obtain Valid Tokens

In consent phishing, the user is genuinely redirected to the **real AS** and authenticates on the legitimate domain. However, the OAuth client requesting the grant is an **untrusted application** or spoofs the name/branding of a legitimate app; the user fails to recognize the risk of the permissions while granting consent.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant M as Untrusted OAuth Client
    participant AS as Real Authorization Server
    participant RS as Resource Server
    M-->>U: Link requesting OAuth authorization
    U->>AS: Visit true AS endpoint for client M
    AS->>AS: Authenticate, show requesting client and scopes
    U->>AS: Gives consent without recognizing risk
    AS-->>U: Redirect to registered callback of client M
    U->>M: Authorization response for M
    M->>AS: Token request with valid client/PKCE
    AS-->>M: Token within approved grant
    M->>RS: Calls API using granted token
~~~

In this case, **exact callback matching and PKCE may both pass**. The flaw is that **the user was tricked into granting permissions to an attacker's client**. Fixing `state` or redirect URIs alone will not solve this.

### 10.2. Risks in Consent Screens

- Can client display names/logos be spoofed?
- Are publisher and redirect domains verified?
- Are scopes broader than the task requires?
- Is `offline_access`/refresh token requested, and why?
- Is admin approval or verified-app status required for sensitive permissions?
- Do users know how to view and revoke previously granted consents?

### 10.3. Defenses at the AS / Organization Level

- Restrict third-party app consent and sensitive scopes per policy.
- Review/verify client identity, redirect domain ownership, and publisher status.
- Enforce least-privilege scopes and resource indicators/audience restrictions.
- Present clear publisher, client, and permission details in the consent UI.
- Audit registration, consent, token issuance, and refresh token grants.
- Provide rapid grant and token revocation when a deceptive application is detected.

### 10.4. Remediation Is More Than Changing Passwords

A malicious OAuth client may hold **validly issued access/refresh tokens**. You must revoke grants/refresh token families, disable the client if authorized, and audit resource access and sessions per incident policy. Changing a user's password **does not automatically** revoke all existing OAuth grants.

## 11. Authorization Code and Token Leakage via URLs, Logs, and Referer

### 11.1. The Front Channel Is Not a Strictly Confidential Channel

The Authorization Code Flow passes the code through the browser. Depending on configuration, callback URLs can end up in:

~~~text
browser history, screenshots, shared URLs
reverse proxy/load balancer access logs
application request logs and exception traces
APM telemetry and URL analytics
third-party images, scripts or outbound Referer
support tickets and diagnostic captures
~~~

Modern browsers enforce certain Referrer policies, but do not rely solely on browser defaults. **Never embed third-party scripts/images on the callback page before the code is consumed and the URL is scrubbed.**

### 11.2. Impact Differs by Credential Type

| Leakage | Impact | Defense |
|---|---|---|
| Authorization code | Attacker may attempt redemption, still constrained by client/PKCE/redirect binding. | PKCE S256, short TTL, single-use code, no logging. |
| Bearer access token (JWT/opaque/JWE) | Attacker can replay it while still valid/active. | TLS, storage hygiene, TTL/aud/scope, revocation, sender binding. |
| Refresh token | Can mint new access tokens under the grant. | AS-only usage, rotation/reuse detection, family revocation. |
| OIDC ID token | Exposes identity claims or risks client misuse. | Nonce/issuer/audience/time/purpose validation. |
| PKCE verifier | If obtained together with the code, defeats the PKCE layer. | Keep isolated in server/client transaction, never log. |
| Client secret/private key | Enables impersonating the OAuth client per policy. | Secret Manager/KMS, strong client auth, rotation. |

A signed JWT (JWS) has a payload readable via Base64URL decoding—signing is not encryption. An opaque token hides claims in the string yet remains a bearer credential. **A JWE can also be replayed verbatim as ciphertext if not sender-bound.**

### 11.3. Callback Hygiene

- Set `Cache-Control: no-store` and `Referrer-Policy: no-referrer`/appropriate CSP.
- Exclude third-party tracking from callbacks.
- Exchange the code promptly via the trusted token endpoint; never forward the code in a `next` URL.
- Never place access/refresh/ID tokens in subsequent redirect URLs.
- Redirect to a clean internal route after creating the session.
- Redact query strings, `Authorization`/`Cookie` headers, and token endpoint bodies in proxies/APM/logs.
- Emit structured events with route templates, statuses, and internal transaction refs—no raw codes/states/tokens.

~~~json
{
  "event": "oauth.callback.completed",
  "route": "/login/oauth2/code/{registrationId}",
  "trusted_registration": "company",
  "transaction_ref": "internal-tx-18",
  "result": "STATE_AND_ISSUER_VERIFIED"
}
~~~

### 11.4. Form POST Response Mode Does Not Waive Validation

OIDC `form_post` response mode (when supported by the profile) delivers the response via an HTML form POST instead of query parameters, reducing certain URL leaks. However, request bodies can still be logged, and **`state`/PKCE/issuer/nonce/cookie/session validation** remains mandatory. Select the response mode based on the AS/client contract rather than treating POST as automatically secure.

## 12. Redirects in BFFs, SPAs, and Native Applications

### 12.1. BFF / Confidential Client

A BFF receives the code over an HTTPS callback, exchanges it server-to-server, and keeps access/refresh tokens on the server. The browser holds an `HttpOnly`, `Secure`, appropriately configured `SameSite` session cookie alongside CSRF and session fixation controls. The BFF requires a **trusted external URL, state/PKCE/nonce transaction binding, session ID rotation, and a safe internal return route**. An `HttpOnly` cookie does not stop a user from being lured to an external phishing site.

### 12.2. SPA / Public Browser Client

An SPA uses Authorization Code + PKCE and **must never embed a client secret** in frontend code. Client-side callbacks must account for third-party JS, XSS, browser storage, clean URLs, and state/nonce checks. PKCE does not stop malicious scripts already executing within the app origin from exercising the app's permissions. When feasible, prefer a BFF to keep access/refresh tokens out of JavaScript.

### 12.3. Native Apps and RFC 8252

Native apps should use an **external system browser** rather than an embedded WebView for OAuth authorization. Supported redirect types per registration/platform may include:

~~~text
Loopback redirect with dynamically chosen port:
  http://127.0.0.1:{port}/oauth2redirect/app
  http://[::1]:{port}/oauth2redirect/app

Claimed HTTPS / verified app link:
  https://mobile.example.com/oauth2redirect/app

Private-use URI scheme:
  com.example.shop:/oauth2redirect/app
~~~

The **RFC 8252 loopback exception** permits dynamic ports under specific conditions, not arbitrary wildcards for any host/path. The client must bind the loopback listener properly, consume the code once, and use PKCE S256.

### 12.4. URI Interception and Deep Links

Custom schemes can be claimed/registered by other apps depending on the OS. Verified app links/claimed HTTPS bind a domain to an app when platform-supported, but association files, intent filters, and fallback browser behavior must be tested. PKCE reduces the risk of redeeming an intercepted code, without eliminating all phishing or session mix-up risks. Messaging apps and link previews may inspect URLs, so avoid intermediate redirects containing codes or tokens.

## 13. Reverse Proxies, CDNs, and Callback Origin Spoofing

### 13.1. Host Header Injection

A BFF behind an ingress may construct its callback URL from HTTP `Host`, `X-Forwarded-Host`, or `X-Forwarded-Proto`. If the proxy fails to **drop/overwrite headers from untrusted callers**, an attacker can influence the external origin the app thinks it uses, causing callback/redirect confusion.

Never build OAuth redirect URIs from untrusted caller values. Use a **trusted external base URL** from deployment configuration or trust forwarded headers only from **authenticated/controlled proxies**.

~~~yaml
# Policy minh họa, không phải Spring properties tự hoạt động.
oauth:
  external-base-url: https://app.example.com
  redirect-path: /login/oauth2/code/company
  reject-unrecognized-host: true
  trust-forwarded-headers-only-from-controlled-proxies: true
~~~

### 13.2. Subdomain Takeover

~~~text
Registered:
  https://old-login.example.com/oauth/callback

Later:
  DNS/CNAME remains but hosting ownership expires

Risk:
  The registered redirect endpoint may be controlled by another party
~~~

Exact AS redirect matching is insufficient if the endpoint at that exact URI **no longer belongs to the organization**. Maintain a domain/redirect inventory, monitor CNAME ownership, remove stale registrations, and audit changes.

### 13.3. Reverse-Proxy Logs and Redirects

Do not log raw `?code=...&state=...` callback queries in access logs. Pay attention to HTTP 302/303 cache headers, and avoid casually using 301 permanent redirects for callbacks. CDNs/middleware must never cache authorization responses in shared caches or misroute codes to a different origin.

### 13.4. Exact URI Matching Fails When the Callback Itself Is Weak

Even when the AS only trusts `https://app.example.com/oauth/callback`, that endpoint can still suffer from XSS, open redirects, host takeover, or unsafe forwarding. **AS registration + client callback implementation + domain lifecycle + browser/session policies** must all be secure together.

## 14. Java: Using Route IDs Instead of Arbitrary Return URLs

### 14.1. Server-Side Mapping

A reliable way to eliminate URL parser bugs is to **never let callers specify arbitrary destinations**. The app accepts only allowlisted route IDs:

~~~java
import java.util.Map;
import java.util.Optional;

public final class SafeReturnRoutes {
    private static final Map<String, String> ROUTES = Map.of(
        "home", "/",
        "orders", "/orders",
        "settings", "/settings",
        "help", "/help"
    );

    private SafeReturnRoutes() {}

    public static String resolve(String requestedRouteId) {
        return Optional.ofNullable(ROUTES.get(requestedRouteId))
            .orElse("/");
    }
}
~~~

`requestedRouteId=https://attacker.invalid` or `//attacker.invalid` is not a key in the map and falls back to `/`. The app **never reflects raw input** into `Location`. For dynamic URLs like `/orders/{id}`, use a route builder and enforce authorization on the ID; never concatenate strings arbitrarily into paths.

### 14.2. Binding the Route to the OAuth Transaction

~~~text
Before navigating to AS:
    routeId = validateRequestRouteId()
    safeReturnPath = SafeReturnRoutes.resolve(routeId)
    create server-side transaction:
      stateRandom, pkceVerifier, oidcNonce,
      trustedIssuer, clientRegistration, registeredRedirectUri,
      browserSessionRef, safeReturnPath, expiresAt, consumed=false

On callback:
    transaction = lookupAndConsume(state, browserSessionRef)
    verify expected issuer/client/callback context
    redeem code with correct PKCE, redirectUri and client auth
    validate token response and OIDC ID token as required
    establish rotated application session
    HTTP 303 Location: transaction.safeReturnPath
~~~

Do not read `request.query.next`/`returnUrl` during the callback. The transaction needs TTL, session binding, one-time consumption, and integrity protection. `state` serves as an opaque random lookup key; never use it as an external redirect URL.

### 14.3. When External Navigation Is Genuinely Required

If the business truly requires an external URL, enforce **approved destinations/origins** with review, consistent URI parsing and canonicalization, and checks on scheme/host/userinfo/port/IDNA/trailing-dot/encoding/fragment per policy. Checking only whether a URL “startsWith the company domain” is insufficient. Whenever external URLs are unnecessary, **return route IDs** are simpler and safer.

## 15. Spring Security OAuth2 Login: Callbacks and Success Redirects

### 15.1. Client Registration with a Fixed Callback

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          company:
            client-id: shop-bff
            client-secret: INJECT_FROM_SECRET_MANAGER
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          company:
            issuer-uri: https://login.example.com
~~~

This is an illustrative configuration for a **confidential web client** and contains no real secrets. `client-secret` is only a placeholder and must be injected from a secret provider/deployment. `issuer-uri` configures a trusted OP/AS and must never be taken from callback queries.

**Warning:** `{baseUrl}` may be constructed by the framework from the incoming HTTP request/reverse proxy. If the proxy trusts `Host`, `Forwarded`, or `X-Forwarded-Host` from public clients, an attacker can influence the callback URL. Configure a trusted external origin and proper proxy header policies; verify the **generated redirect URL** matches registration.

### 15.2. OAuth Login Success Handler That Rejects External `next`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebLoginSecurity {
    @Bean
    SecurityFilterChain webLogin(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/error", "/public/**").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(login -> login
                .successHandler((request, response, authentication) -> {
                    response.setHeader("Cache-Control", "no-store");
                    response.setHeader("Referrer-Policy", "no-referrer");
                    response.sendRedirect(request.getContextPath() + "/app");
                }))
            .build();
    }
}
~~~

This handler redirects only to the internal path `/app` and does not reflect `request.getParameter("next")`. The snippet does not replace version-specific Spring configuration for state/PKCE/nonce/issuer validation, CSRF, BFF session store, and logout. Always verify the exact security filters and token/OIDC flow profile.

### 15.3. Anti-Pattern to Avoid

~~~java
// KHONG AN TOAN: attacker can control nextUrl.
response.sendRedirect(request.getParameter("nextUrl"));
~~~

When returning users to a pre-login page, store an allowlisted **route ID** in the server-side transaction; the callback uses the safe return path from the transaction instead of reading `nextUrl` directly.

### 15.4. Do Not Assume PKCE Is Enabled by Default

Spring libraries provide state management and PKCE support, but **do not claim S256 is enabled in every confidential-client setup**. Verify that authorization requests include `code_challenge_method=S256` and token exchanges supply the matching verifier; the AS must reject missing/invalid verifiers per policy. If customizing the authorization request resolver or login handler, re-test request binding and failure scenarios.

### 15.5. What the Framework Will Not Do for You

- Restrict registered clients/redirect URIs at the AS.
- Validate trusted issuer/provider metadata and key sources.
- Harden external base URLs and proxy headers.
- Enforce per-transaction state/nonce/PKCE and anti-session-fixation.
- Enforce return path allowlists in custom handlers.
- Validate OAuth token audience/scope and object-level authorization in APIs.
- Redact secrets/queries from logs and perform incident monitoring.

## 16. Authorization Server: Redirect URI Policy

### 16.1. AS Handling of Authorization Requests

~~~text
Input:
    client_id, redirect_uri, response_type=code,
    requested scope/resource,
    state, code_challenge, code_challenge_method

AS:
    lookup trusted client registration
    check permitted grant and response type
    compare registered redirect_uri exactly
    validate PKCE challenge and requested grants
    authenticate user; check consent if needed
    issue short-lived code bound to client, redirect and PKCE
~~~

If the redirect URI is invalid, **do not return an authorization code or redirect an OAuth error to that URI**. Use AS-controlled error handling.

### 16.2. Java Illustration of Exact-Match for Web HTTPS Callbacks

~~~java
import java.net.URI;
import java.util.Set;

public final class RegisteredWebRedirect {
    private RegisteredWebRedirect() {}

    public static boolean permitted(
            String requested,
            Set<String> registeredUris) {

        if (requested == null || registeredUris == null
                || !registeredUris.contains(requested)) {
            return false;
        }

        try {
            URI uri = URI.create(requested);
            return "https".equals(uri.getScheme())
                && uri.getHost() != null
                && uri.getUserInfo() == null
                && uri.getFragment() == null;
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }
}
~~~

This illustrates a **policy specific to HTTPS web callbacks**, not a complete OAuth AS implementation. Native loopback port exceptions and custom schemes must follow RFC 8252 and separate checks. Prefer a maintained standard AS framework instead of hand-rolling all validation, redirection, and token endpoint logic.

### 16.3. What Prefix Comparisons Miss

- Hostnames like `app.example.com.attacker.invalid`.
- Userinfo like `app.example.com@attacker.invalid`.
- Paths like `/callback-open-redirect` resembling `/callback`.
- Query `next` parameters pointing externally.
- Percent-encoding, backslashes, IDNA Unicode/trailing dots, ports, or inconsistent path normalization.
- Callbacks with fragments (registered OAuth redirect URIs should not contain fragments).

**Exact registered URI string matching** per the OAuth Security BCP eliminates this confusion class. When the RFC 8252 loopback port exception is required, implement narrow, explicit checks instead of generic wildcards.

### 16.4. JAR/PAR Are Complementary Layers, Not Substitutes for Registration

**PAR (RFC 9126)** and **JAR (RFC 9101)** protect authorization requests at the profile level against tampering and parameter injection. However:

- They do not waive redirect URI/client registration validation.
- They do not stop consent phishing if an attacker's client is permitted to request grants.
- They do not replace `state`, PKCE, issuer identification, or OIDC `nonce`.
- They require client authentication, key custody/alg allowlists, and profile interoperability.

### 16.5. Protecting Callback Registration Changes

Updates to allowed redirect URIs should require appropriate roles, domain ownership verification, change auditing, and restrictions against wildcards or untrusted third-party domains. When retiring an old domain, delete the callback registration. **An exact-match redirect URI whose domain suffers a takeover remains an attack target.**

## 17. Connecting Phishing Redirects to Token Security

### 17.1. Different Redirect Failures Have Different Impacts

| Incident Occurred | Assets at Risk | Required Verification and Response |
|---|---|---|
| User enters password/MFA on a fake AS. | Credentials, SSO session. | Auth events, reset/recovery, revoke sessions/tokens as needed. |
| AS redirects code to an invalid callback. | Authorization code / front-channel data. | Client/redirect/PKCE binding, code usage, AS configuration. |
| Client-side open redirect after callback. | User lured to phishing site; code/URL may leak. | Callback/return route logs and referrer policy. |
| Consent granted to a malicious OAuth app. | Valid access/refresh tokens held by attacker's client. | Revoke grant/client, review scopes and resource access. |
| ID token accepted from the wrong issuer. | Account/session confusion. | `iss`, `aud`, `nonce`, transaction binding. |
| Access token logged at callback. | JWT/opaque/JWE bearer credential. | Redact logs, revoke token, check sender binding and blast radius. |

### 17.2. JWT, Opaque, and JWE Do Not Automatically Make Redirects Safe

- **Signed JWT (JWS):** the signature proves integrity and signer within a trusted key context; **it does not hide claims**. If captured, a Bearer JWT can be replayed while unexpired unless sender-bound.
- **Opaque access token:** a reference credential requiring AS/introspection; does not expose claims in the string, yet an attacker can replay the raw token while `active=true`.
- **JWE:** ciphertext hides the payload from parties without the decryption key, yet **replaying the raw JWE Bearer token** may suffice to call an RS; successful decryption does not replace issuer/authorization checks.
- **Refresh token:** used at the token endpoint, never sent to an RS; if granted to or stolen by an attacker's client, it can mint new access tokens. Requires revocation/family rotation and client binding.
- **OIDC ID token:** used for client identity validation, with `aud` typically set to the client ID; never send it in place of an access token to APIs.

### 17.3. Valid Tokens Issued to the Wrong Party Remain a Risk

In consent phishing, the real AS issues **standards-compliant access tokens** to the attacker's client under the grant the user unwittingly approved. Signature, issuer, `aud`, and `exp` may all be valid. Therefore, **checking only the JWT signature at the RS cannot distinguish “genuine consent obtained via deception”**. Defense requires client verification, scope minimization, consent policy, and revocation capability.

### 17.4. Audience/Scope and Business Authorization

Even after a successful login, the RS must verify:

~~~text
token.issuer matches configured AS
token.audience includes this resource
token.expiration and nbf valid
token.type is access-token (not ID/refresh/code)
token.scope permits requested operation
principal/tenant/object authorization still holds
sender-constrained proof valid if required
~~~

For opaque tokens, the RS uses authenticated introspection and contract metadata; for JWTs, it verifies signatures/claims using trusted issuer keys. If a confused client sends an Orders token to Payments, **`aud=orders-api` must cause Payments to reject it**, rather than trusting it simply because login occurred.

### 17.5. DPoP/mTLS Mitigates Replay, Not Phishing Origins

**DPoP (RFC 9449)** and **mTLS-bound tokens (RFC 8705)** reduce the value of a **single stolen token string**. However:

- If an attacker controls the holder private key or executes within the same browser origin/process, misuse may still be possible.
- Login phishing via a fake domain is not automatically prevented by token binding.
- Consent phishing can issue tokens bound to **the malicious client's own key**.
- The RS must verify `cnf` binding and the DPoP proof/mTLS certificate, not just introspection `active=true`.
- Redirect registration and state/issuer checks remain independent prerequisites.

### 17.6. Targeted Revocation Based on What Was Compromised

- Stolen access token → revoke/deny the token or rely on appropriate TTL, investigate usage.
- Leaked refresh token → revoke the family/grant and handle reuse detection.
- Consent phishing → revoke the app grant/scopes, and potentially the client registration.
- Leaked AS private signing key → emergency key trust cutoff/reissue across all RSs.
- User password phished → account/session recovery and review of grants/tokens.

Do not **rotate the JWT signing key** as a knee-jerk response to every redirect incident; it carries a large blast radius and does not revoke refresh families or opaque access tokens.

## 18. Observing and Detecting Phishing Redirects

### 18.1. High-Value Events

~~~text
OAUTH_AUTHORIZE_REQUEST_RECEIVED
OAUTH_REDIRECT_URI_REJECTED
OAUTH_CLIENT_REGISTRATION_CHANGED
OAUTH_AUTHORIZATION_CODE_ISSUED
OAUTH_TOKEN_EXCHANGE_DENIED
OAUTH_PKCE_VERIFIER_MISMATCH
OAUTH_STATE_MISMATCH_OR_REPLAY
OIDC_NONCE_OR_ISSUER_MISMATCH
OAUTH_CONSENT_GRANTED
OAUTH_SUSPICIOUS_SCOPE_REQUEST
OAUTH_LOGIN_CALLBACK_SUCCESS_OR_FAILURE
OAUTH_RETURN_DESTINATION_REJECTED
OAUTH_TOKEN_OR_GRANT_REVOKED
PROXY_UNTRUSTED_FORWARDED_HEADER_REJECTED
~~~

Not all of these are built-in Spring/AS event names; this is an **illustrative telemetry taxonomy**. Never expose raw codes, states, PKCE verifiers, client secrets, access/refresh tokens, or raw authorization URLs.

### 18.2. Illustrative Structured Event

~~~json
{
  "event": "oauth.redirect_uri.rejected",
  "occurred_at": "2026-11-23T03:30:00Z",
  "issuer_ref": "company-login",
  "client_ref": "shop-bff",
  "attempt_ref": "auth-tx-opaque-32",
  "reason_code": "UNREGISTERED_REDIRECT_URI",
  "redirect_destination_category": "EXTERNAL_UNREGISTERED",
  "result": "DENIED"
}
~~~

`attempt_ref` must be an internal correlation ID with TTL/retention; never put full `redirect_uri` values containing secrets/queries into metric labels. If rejected URIs must be preserved for forensics, store them in **restricted, redacted logs** with size limits and privacy/security review; never print them verbatim in exceptions returned to users.

### 18.3. Detection Signals

| Signal | Why it matters | Cross-check before concluding |
|---|---|---|
| High redirect URI rejections per client. | Possible attempts to bypass URI registration. | Client rollout/config bug vs. anomalous traffic? |
| Increasing login callback `state` mismatches. | Login CSRF/session swapping, blocked cookies, or races. | SameSite/proxy changes, parallel tab flows. |
| Spike in PKCE mismatch / code reuse. | Code interception, replay, or client bug. | SDK deployment, device/native callback issues. |
| Issuer mismatches on multi-AS client. | Mix-up/misrouting or attack. | Trusted AS metadata, callback mapping. |
| Client requests consent for many sensitive scopes. | Possible malicious OAuth client. | Approved app status, user tasks, admin policy. |
| Callback domain registration changed. | New redirect host could be hijacked/spoofed. | Change ID, ownership/DNS validation. |
| Open redirect requests targeting `next`. | Phishing link using legitimate domain as a hop. | Gateway log categories, known integrations. |
| Tokens issued to unfamiliar clients. | Consent phishing / malicious registration. | Client review, allowed scopes, grants. |
| New login sessions following phishing URLs. | Credentials may have been exposed. | Authentication source/risk signals, affected users. |
| Access/refresh token leakage in logs. | Replay / long-lived session abuse. | Canaries, redaction testing, and log access audits. |

### 18.4. Avoiding High Cardinality and PII in Metrics

~~~text
oauth_authorization_redirect_reject_total{issuer,client_group,reason}
oauth_login_state_mismatch_total{issuer,registration}
oauth_token_exchange_denied_total{issuer,reason}
oauth_consent_grant_total{issuer,scope_risk_tier}
oauth_callback_latency_seconds{registration,result}
oauth_open_redirect_denied_total{route}
oauth_redirect_domain_change_total{environment,result}
~~~

Never use attacker URLs, user emails, raw `state`, codes, tokens, or custom `redirect_uri` strings as labels. Real investigations can use access-controlled masked/hardened logs kept separate from public dashboards.

### 18.5. Attributing Actors to the Correct Layer

- AS `redirect_uri` rejection → provider/service and declared `client_id`; **does not identify the attacking user**.
- Client callback mismatch → browser session/internal tx; user may not be authenticated yet.
- Consent event → authenticated user, granted client, and scopes approved per policy.
- RS denied access → verified resource/client/subject context.
- Phishing email/report → reporting source may be unverified; do not treat external claims/URLs as trusted facts.

**Auditing supports investigation; it does not replace authorization enforcement.** Alerting mechanisms should account for false positives and require approval before automatically disabling clients or revoking grants.

## 19. Defense-in-Depth by Control Layer

| Layer | Mandatory checks | Impact if missing |
|---|---|---|
| **Client registration** | Registration permissions, trusted redirect URIs / domain ownership. | Callbacks redirected to attacker host. |
| **AS authorization endpoint** | Exact URI, grant type, PKCE challenge, scope/resource/consent. | Code issued to an untrusted destination. |
| **Browser / user awareness** | Trusted login origin, clear consent client/scopes, phishing-resistant login. | User logs in / consents on fake site/app. |
| **Client callback** | State/session/issuer binding, one-time consumption, safe route return. | Login CSRF / open redirect. |
| **Token endpoint** | Code client/redirect/PKCE binding, client authentication. | Leaked code exchanged for tokens. |
| **OIDC validation** | ID token `iss`/`aud`/`exp`/`nonce`. | Session confused with another issuer/user. |
| **Resource Server** | Token issuer/audience/scope/purpose, tenant/object policy. | Cross-service / cross-tenant misuse. |
| **Transport / proxy** | HTTPS, trusted forwarded headers, cookie policy, logging. | Host poisoning / leakage / tampering. |
| **Token lifecycle** | TTL, refresh family, grant/token revocation, sender binding if required. | Compromised tokens continue to be replayed. |
| **Security operations** | Telemetry, allowlisting/redaction, anomaly response. | Phishing/redirect incidents go undetected. |

### 19.1. The `next` Parameter Is Not an OAuth Security Standard

`next`, `continue`, and `returnUrl` are typically application-level convenience parameters. **Do not offload AS redirect URI security policy onto “trusting the client's `next` parameter”.** They must be pre-allowlisted and must not trigger external navigation outside business policy.

### 19.2. Browser Navigation Is a Data Boundary

A `Location` response moves the browser off-origin; any code/token/PII accidentally embedded in the URL travels with it. For APIs or UIs, use internal route IDs, controlled external links, and never embed credentials in redirect destinations. Returning `302 Found` does not mean the AS or browser verified the target site is safe.

## 20. Test Matrix for Phishing Redirects and Token Safety

### 20.1. Test Fixtures and Boundaries

~~~text
Trusted AS:
  https://login.test.example
Trusted web client:
  client_id = shop-bff
  registered redirect = https://shop.test.example/login/oauth2/code/company
Test user:
  user-test-742
Test scope and audience:
  scope = orders:read
  audience = orders-api
Other AS:
  https://login-other.test.example
Untrusted destination:
  https://landing.attacker.invalid

Data:
  random per-flow state, nonce, S256 code_verifier
  dummy OAuth codes and test tokens only
~~~

Use a **test AS, test client registration, test keys, and synthetic users**; never copy production codes, tokens, client secrets, or user credentials into fixtures.

### 20.2. Redirect URI Matching at the AS

| Test Case | Action | Expected Result |
|---|---|---|
| Exact redirect URI | `shop-bff` uses the exact registered callback. | Authorization request proceeds per grant/consent policy. |
| Attacker callback host | Replace `redirect_uri` with an unregistered host. | AS rejects and does not issue a code to that URI. |
| Host prefix trick | `shop.test.example.attacker.invalid`. | Reject. |
| Userinfo trick | `shop.test.example@attacker.invalid`. | Reject. |
| Prefix path | `/login/oauth2/code/company-extra`. | Reject unless exact-registered. |
| Extra query redirect | Correct path with unregistered `next` query added. | Reject per exact-match policy. |
| Fragment | Registered/requested URI contains `#token`. | Reject per web redirect registration/profile. |
| HTTP downgrade | `http://shop.test.example/callback` outside policy. | Reject; native loopback exception handled separately. |
| Unicode/trailing-dot host | Lookalike hostname or trailing dot. | Do not canonicalize/normalize into matching registered URI. |
| Percent-encoded host/path ambiguity | URI uses different encoding than registration. | Reject if not exact; no lenient parsing. |
| Wildcard callback | Attempt `https://*.test.example`. | Disallow wildcards for web clients. |
| Invalid redirect error | AS receives invalid URI. | AS-controlled error; **do not redirect error to attacker**. |
| Stale callback domain | Old domain no longer owned by organization. | Registration review/removal; prevent AS code issuance. |
| Loopback dynamic port | Native RFC 8252 client changes port legitimately. | Accept narrow defined exception while checking host/path/client. |
| Native arbitrary callback | Port/host/path outside profile. | Reject. |
| Client A callback for Client B | Swap client ID or URI. | Reject mismatched client–redirect association. |

### 20.3. Client and Callback Open Redirects

| Test Case | Input / Scenario | Result |
|---|---|---|
| Known Route ID | `routeId=orders`. | Internal redirect to `/orders`. |
| External URL | `routeId=https://attacker.invalid`. | Fall back to safe path or reject; no external redirect. |
| Protocol-relative | `next=//attacker.invalid`. | Do not produce off-domain `Location`. |
| Encoded protocol-relative | `next=%2F%2Fattacker.invalid`. | Do not produce external redirect. |
| Backslash/encoded separators | `next=\attacker.invalid`. | Cannot bypass URI policy. |
| CRLF/header injection | Encoded newline in `next`. | No header injection; request rejected/sanitized. |
| Unsafe return path in `state` | Tampered state metadata. | Invalid state/integrity check; safe controlled error. |
| External redirect before code exchange | Handler receives attacker query. | Never forward code/state/PII. |
| Missing state | Callback contains only code. | Reject; no login. |
| Wrong browser session | State belongs to another session. | Reject. |
| Reused state | Callback replayed after consumption. | Reject second attempt; no new session created. |
| Expired state | Callback arrives after TTL. | Reject; start new auth flow. |
| Parallel tabs | Two concurrent auth transactions. | State/PKCE/nonce do not overwrite each other. |
| Clean success redirect | Successful login. | HTTP 303 to internal route without code/token. |
| Third-party callback resources | Callback page tries loading analytics. | No code/token leaked via Referer; ideally no third-party resources on callback. |
| Browser URL/log leakage | Inspect AS/proxy/app/APM logs. | No raw code/state/token/PKCE verifier present. |

### 20.4. PKCE, Token Endpoint, and Client Authentication

| Test Case | Condition | Result |
|---|---|---|
| Valid S256 | Code matches verifier. | Redeemed once; tokens issued per grant. |
| Wrong verifier | Different verifier sent. | Token endpoint rejects. |
| Missing verifier | PKCE-required client omits verifier. | Reject. |
| Verifier reused from other transaction | Tab A code with Tab B verifier. | Reject. |
| Authorization code used twice | Second redemption attempt. | Reject; audit code reuse. |
| Expired code | Token request after TTL. | Reject. |
| Client mismatch | Client A's code redeemed by Client B. | Reject. |
| Redirect mismatch | Code bound to callback A, token request uses callback B. | Reject per protocol. |
| Confidential auth missing | Client requiring auth omits credentials. | Reject. |
| Public client secret in SPA | Bundle contains hardcoded secret. | Security review/test fails. |
| Untrusted token endpoint | Client callback takes token URL from query. | Ignored; use trusted registered endpoint. |
| Unsafe scope upgrade | Token request asks for ungranted scope. | Do not issue unauthorized scope. |

### 20.5. OIDC Issuer, Nonce, and Session Protection

| Test Case | Condition | Result |
|---|---|---|
| Valid issuer | ID token `iss` matches selected OP. | Proceed with remaining claim validations. |
| Wrong issuer | ID token from another AS. | Reject. |
| Wrong audience | ID token `aud` lacks valid client ID. | Reject. |
| Wrong nonce | ID token `nonce` mismatches transaction. | Reject per OIDC profile. |
| Missing nonce | Authentication request required nonce. | Reject token when absent. |
| Expired ID token | `exp` in the past. | Reject. |
| AS mix-up response | Response issuer mismatches stored AS. | Reject; do not send code to wrong endpoint. |
| AS token endpoint injection | Callback has `issuer=https://attacker.invalid`. | Ignore/reject input; enforce trusted AS binding. |
| Session fixation | Pre-login session ID retained after login. | Rotate session per policy; prevent fixation. |
| Login CSRF | Callback from attacker transaction in victim browser. | State/browser binding rejects. |

### 20.6. Consent Phishing and Resource Authorization

| Test Case | Condition | Result |
|---|---|---|
| Unverified client requests sensitive scopes | Client lacks admin approval. | AS denies or requires approval per policy. |
| Spoofed client name/logo | Registration mimics legitimate publisher. | Verification/review catches it; never trust display name alone. |
| Disallowed `offline_access` | Malicious client requests refresh capability. | Deny outside consent/client permissions. |
| User revokes consent | Grant is revoked. | Refresh/token issuance blocked per policy. |
| Stolen access token | Bearer replayed. | Revocation/sender binding/TTL limits exposure; RS always validates. |
| ID token sent to Orders API | Wrong token purpose/audience. | Reject. |
| Access token wrong audience | `aud=payments-api` calling Orders. | Reject. |
| Access token missing scope | `orders:write` calling read endpoint (or vice versa). | Reject. |
| Valid scope, wrong tenant | User Beta reading User Alpha's Order. | Object-level ACL rejects. |
| DPoP-bound token missing proof | No proof or wrong `ath`/key. | Reject. |
| mTLS-bound token wrong cert | Peer cert mismatches `cnf`. | Reject. |
| Refresh token sent to RS | Client sends refresh token as Bearer. | Reject; never introspect as access credential. |

### 20.7. Proxy, Deployment, and Monitoring

| Test Case | Input / Incident | Result |
|---|---|---|
| Forged `Host` | Public request specifies attacker host. | External callback still uses trusted config or rejects. |
| Forged `X-Forwarded-Host` | Public request sets forwarded host. | Proxy strips/overwrites; BFF ignores untrusted value. |
| TLS termination | Forged `X-Forwarded-Proto=http`. | No insecure callback generated; cookies follow policy. |
| Callback domain DNS takeover | Registered domain ownership lapses. | Inventory/monitoring alerts; registration removed. |
| Redirect registration change | Operator modifies host. | RBAC, approval/audit, and domain ownership review enforced. |
| Rejected URI storm | Surge of unregistered callbacks. | Alert/rate-limit; logs contain no secrets. |
| Client consent anomaly | New client accumulates sensitive grants. | Alert; triage publisher/approval. |
| Unexpected PKCE failure spike | Verifier failures post-deploy. | Detection distinguishes bug vs. interception. |
| Safe incident logging | Token/code appears in HTTP header/query. | Redaction/secret scanner fails if raw values appear. |
| Cross-origin callback script | Third-party script executes on callback. | Security tests detect and block risky resources. |

### 20.8. Pseudocode Testing Critical Bindings

~~~text
test "authorization server rejects unregistered redirect":
    registered = "https://shop.test.example/login/oauth2/code/company"
    attackerUri = "https://landing.attacker.invalid/callback"

    response = testAS.authorize(
        clientId="shop-bff",
        redirectUri=attackerUri,
        pkceChallenge=testChallenge,
        state=testState
    )
    assert response.didNotIssueAuthorizationCode()
    assert response.didNotRedirectTo(attackerUri)

test "callback consumes exact state and keeps user on app":
    tx = client.startLogin(browserSession="S1", returnRouteId="orders")
    callback = testAS.issueTestCode(tx)
    response = client.handleCallback(
        session="S1",
        code=callback.code,
        state=tx.state
    )
    assert response.redirectLocation == "/orders"
    assert response.redirectLocation not contains callback.code
    assert client.rejectsRepeatedCallback(tx.state)

test "wrong browser session cannot consume callback":
    tx = client.startLogin(browserSession="S1", returnRouteId="orders")
    assert client.rejectsCallback(
        browserSession="S2",
        state=tx.state,
        code=testCode
    )

test "audience and object ACL survive valid OAuth login":
    token = AS.issueToken(client="shop-bff", audience="orders-api",
                          scope="orders:read", sub="user-beta")
    assert ordersRS.rejectsReadOfAnphaTenantOrder(token)
    assert paymentsRS.rejects(token)
~~~

**Pseudocode is not meant to be executed verbatim.** Integration tests must use test AS/client/RS deployments, test keys, and dummy tokens; never use production codes/tokens, and never send test payloads to unauthorized systems.

## 21. Incident Response: When a Phishing Redirect Occurs

### 21.1. Classify Properly Before Acting

The SOC receives a report of an “SSO session expired” link starting from the application's domain and ending on a different login domain. Around the same time, the AS logs multiple `redirect_uri` rejections and a few consent grants for new clients.

**There is insufficient evidence to conclude that every user lost their password or that the attacker exchanged every code for tokens.** Investigation must distinguish:

- **Fake login page:** users may have entered passwords/MFA on a spoofed site.
- **Open redirect at client:** legitimate host acting as a phishing relay hop.
- **AS redirect URI vulnerability:** authorization codes may have been sent to the wrong host.
- **OAuth consent phishing:** the real AS granted permissions to a malicious client.
- **Callback leak:** codes/tokens exposed in logs/Referer/browser.
- **Login CSRF / AS mix-up:** callbacks bound to the wrong transaction or issuer.

A campaign can combine multiple techniques; evaluate evidence sources and blast radius separately.

### 21.2. Defensive Playbook

1. **Triage:** collect incident ID, redacted URL patterns, timestamps, reports, and sources needing verification; never advise users to reopen the phishing URL or submit passwords.
2. **Verify source/destination:** inspect trusted AS/client origins, final browser origin, DNS ownership, and the redirect chain using authorized investigative tools/environments.
3. **Inspect the AS:** client registrations, allowed redirect URIs, changes, exact-match rejections, code issuances, and token exchange outcomes.
4. **Inspect the callback:** `state`/PKCE/nonce/issuer failures, `returnUrl`/`next` redirects, Host/Forwarded handling, and redacted proxy logs.
5. **Quantify impact:** which users clicked, authenticated, granted consent, which codes were issued/exchanged, which access/refresh tokens were issued, and which API resources were accessed.
6. **Contain redirects:** block open redirect routes, remove unowned callback hosts, tighten safe return routes, and disable malicious links/domains per policy.
7. **Contain OAuth grants:** revoke consents/grants/refresh families/tokens where evidenced; disable/unregister malicious clients as appropriate.
8. **Account recovery:** for users who submitted credentials, handle password/MFA/passkey recovery, revoke sessions, and review login/token usage.
9. **Inspect Resource Servers:** audience/scope/tenant checks, sender-binding enforcement, suspicious access, and token revocation propagation.
10. **Preserve evidence:** retain provider audits, AS/client logs, DNS/client-registration history, and affected-grant IDs in RBAC/retention-controlled storage.
11. **Remediate root causes:** exact-match registration, state/PKCE/nonce/issuer checks, route ID allowlists, trusted proxies, and consent governance.
12. **Post-incident:** add negative tests, log redaction checks, attack-surface inventory, and time-to-detect/time-to-revoke metrics.

### 21.3. Blast Radius by Exposed Asset Type

| Evidence | Blast Radius | Commonly Considered Actions |
|---|---|---|
| User entered password on fake AS. | Account/login sessions, grants. | Account recovery, revoke active sessions, audit authentication. |
| Code redirected to unregistered host. | Authorization transaction/client, code lifetime. | Fix AS config, invalidate transaction, check PKCE/client auth/code redemption. |
| Access token appeared in proxy log. | Token's audience/scope/TTL, log readers. | Redact, restrict logs, revoke token per incident policy. |
| Refresh token compromised. | Token family/grant, future access tokens. | Revoke family, reuse detection, client binding. |
| Malicious client gained consent. | Client's approved scopes/grants, possibly offline access. | Revoke grants/client, review API access. |
| AS private signing key leaked. | Every RS trusting that key could accept forged tokens. | Emergency trust cutoff/key replacement, reissue. |
| Callback hostname suffered takeover. | All client registrations pointing to that host. | Remove callbacks, recover domain, review issuance. |

### 21.4. A Leaked Code Does Not Automatically Mean Tokens Were Redeemed

A code can reach an untrusted host yet still **fail redemption** if PKCE/client authentication/code/redirect binding is enforced. Rely on token endpoint results, code consumption records, AS grants, and logs to confirm whether tokens were issued. Never dismiss a leaked code as “harmless”, since attackers can still chain phishing or secondary vulnerabilities.

### 21.5. Safe Evidence Handling

Prefer **event IDs and internal references** over raw credentials:

- Accepted/rejected AS authorization requests and registration changes.
- Code issuance/consumption status, **without raw codes**.
- `state`/PKCE/issuer/nonce failure categories, **without raw verifiers/nonces**.
- Scrubbed callback/proxy access events with query/token values redacted.
- OAuth client consents and scope/resource grants.
- Token/grant revocation events and API access/authorization decisions.
- DNS/certificate/domain ownership history and owner/change records.

Original evidence may contain sensitive data: store it in restricted storage, audit forensic access, and maintain chain of custody per policy. Never paste authorization URLs containing codes/tokens into public tickets or emails.

### 21.6. Never Disable Protections to Fix an Outage

If a deployment causes widespread `state` or PKCE failures, **never disable them** just to make login “work again”. Roll back to a trusted configuration/callback, fix `SameSite` cookies/proxies/transaction races, and re-test. If an issuer signing key is genuinely compromised, execute an emergency cutoff instead of keeping the compromised key out of fear of 401 responses.

## 22. Case Studies and Answers

### 22.1. Link Starting With a Real Host

An email contains the URL `https://app.example.com/leave?next=https://signin-example.security-check.invalid`. A user trusts it because it begins with `app.example.com`.

**Answer:** The `/leave` endpoint may be an open redirector. Evaluate the **final destination**, not merely the intermediate host. The app should use a route ID/internal path allowlist and handle phishing origins per policy.

### 22.2. Callback Host Matches Only as a Prefix

A client registered `https://app.example.com/oauth/callback`, and a request supplies `https://app.example.com.attacker.invalid/oauth/callback`.

**Answer:** The AS must reject it: the hostname does not match registration. `startsWith` and `contains` are insufficient. Never issue a code or redirect an OAuth error to an invalid URL; show an AS-controlled error page.

### 22.3. Client Accepts a Code Without Checking `state`

An application receives a callback `code` and exchanges it for tokens even though the browser/session never created a corresponding transaction.

**Answer:** This introduces login CSRF/session swapping risk. `state` must be random, bound to the session/transaction, expiring, and single-use. PKCE/nonce/issuer are complementary layers and do not replace `state`.

### 22.4. Does PKCE Stop Login Phishing?

An SPA uses `code_challenge_method=S256`, but a user enters their password on a fake SSO site.

**Answer:** PKCE prevents exchanging an intercepted authorization code without the verifier; it does not prevent users from submitting passwords to a fake origin. You need trusted login origins, phishing-resistant MFA/passkeys where appropriate, and phishing-redirect controls.

### 22.5. Code A With Verifier B

The token endpoint receives an authorization code from transaction A alongside a `code_verifier` belonging to transaction B.

**Answer:** The AS must reject it. PKCE binds the verifier to the exact code/challenge; this is an essential negative test alongside single-use code, expiry, and client/redirect URI binding.

### 22.6. Valid `state`, Wrong Issuer

A multi-AS client receives a valid state, but a callback query parameter steers the client to choose a token endpoint different from the initiated AS.

**Answer:** This is an AS mix-up vulnerability. `state` must bind the trusted issuer/client registration/token endpoint; verify issuer identification (RFC 9207) and OIDC ID token `iss`/`aud`/`nonce` per profile. Never trust query parameters to pick an issuer.

### 22.7. Real AS Issues Tokens to a Deceptive Client

A newly registered client named “Company HR Official” requests `files.read`, `profile.read`, and `offline_access`; a user clicks consent on the real AS.

**Answer:** This is likely consent phishing. Exact redirect URIs and PKCE both hold. You need publisher/client verification, admin consent/high-risk scope policies, grant/refresh token reviews, and revocation of malicious grants/clients when needed.

### 22.8. `next=//attacker.invalid`

An application accepts any `next` beginning with `/` assuming it is a relative path.

**Answer:** `//attacker.invalid` can be interpreted by browsers as a network-path reference leading off-origin. Only allow server-owned route IDs → internal paths or strict normalization/allowlists tested against encoding and backslashes.

### 22.9. Analytics Receives Code from Callback

A callback page loads third-party analytics before processing `code`, transmitting the pageview URL.

**Answer:** This is credential exposure. Remove third-party resources from callbacks, enforce `no-store`/referrer policies, use server-side exchange when appropriate, redirect to clean URLs, redact logs, and investigate code redemption/token issuance.

### 22.10. Native Loopback Port Changes

A native app uses `http://127.0.0.1:54123/oauth2redirect/app` today and a different port tomorrow.

**Answer:** RFC 8252 includes an exception for **dynamic loopback ports** under native app profile constraints. Still verify the exact client, loopback host/path, `state`, and PKCE; never apply wildcard exceptions to web callbacks.

### 22.11. Reverse Proxy Trusts `X-Forwarded-Host` from Public Requests

A BFF derives `{baseUrl}` for its callback from a header supplied by the caller.

**Answer:** Host-header / callback-origin injection risk. The proxy must strip/overwrite untrusted headers, the app must use a trusted external base URL and exact registered callback, and negative tests should check forged `Host`/`Forwarded` headers.

### 22.12. Valid Signature, Wrong Audience

A JWT access token with `aud=orders-api` is sent to the Payments API, which checks only the signature.

**Answer:** Payments must reject it: `aud` is not intended for that resource. Enforce `iss`, `aud`, `exp`, scope, token purpose, and tenant/object authorization. Redirect security does not replace resource policy.

### 22.13. Does JWE Stop an Attacker from Replaying a Token?

An attacker copies an encrypted JWT Bearer token from proxy logs without holding the private decryption key and replays the raw token.

**Answer:** No. Bearer ciphertext can still be accepted by an RS while valid. Use TLS/redaction, TTL/audience limits, revocation, and profile-appropriate sender binding (DPoP/mTLS). Encryption hides claims; it does not prove sender possession.

### 22.14. Does Clearing Cookies on Logout Revoke Refresh Tokens?

A BFF clears session cookies after a phishing alert, while the refresh token family remains active at the AS.

**Answer:** Not by default. Session cookies, access tokens, refresh tokens/grants, and consents have separate lifecycles. Revoke families/grants upon risk; rotating the issuer's JWT signing key does not revoke refresh state either.

### 22.15. Can `form_post` Replace `state`?

A client enables OIDC `response_mode=form_post` and drops session-bound `state` validation.

**Answer:** Incorrect. POST reduces some URL leakage, yet the callback still requires transaction binding, PKCE, nonce/issuer validation, and cookie/CSRF protections.

### 22.16. Code Leaked, Redemption Denied by AS

Investigation finds the AS redirected a code to an unregistered host, while the token endpoint rejected every request lacking the valid PKCE verifier.

**Answer:** Do not claim the attacker obtained an access token without issuance evidence; however, the AS still has a **redirect URI vulnerability** and the landing page may be phishing users. Classify the root cause, fix registration, audit code/client bindings, and follow up on user reports.

## 23. Phishing Redirect Prevention Checklist

### 23.1. Authorization Server and Client Registration

- [ ] Trusted AS/OP issuers and client registrations are managed separately per environment.
- [ ] AS enforces **exact registered redirect URI** matching per OAuth Security BCP; no prefix, substring, or wildcard matching for web callbacks.
- [ ] Native loopback dynamic-port exceptions adhere strictly to RFC 8252 without opening wildcard hosts/paths.
- [ ] Web redirect URIs use HTTPS without fragments; callback domains remain under organizational control.
- [ ] Invalid redirect URIs are rejected **without redirecting OAuth errors or codes** to those URIs.
- [ ] Authorization codes are bound to client, redirect URI, PKCE, and grant, and are short-lived/single-use.
- [ ] Authorization Code Flow uses PKCE S256 per security policy; the token endpoint rejects missing/wrong verifiers.
- [ ] Client authentication matches registration; confidential secrets are never embedded in SPAs/mobile apps.
- [ ] Scopes, resources, and consent are validated by the AS before issuing codes/tokens.
- [ ] Modifying registered redirect URIs requires RBAC, domain ownership verification, auditing, and stale-URI cleanup.
- [ ] PAR/JAR are evaluated when the profile requires request integrity, without replacing redirect registration or state/PKCE.

### 23.2. Client Callback, Transaction, and Browser

- [ ] Every authorization attempt generates a dedicated random `state`, bound to browser session/transaction, with TTL and one-time consumption.
- [ ] Missing, reused, or mismatched `state` causes callback rejection without silently creating a session.
- [ ] Parallel login tabs never share a single global `lastState`/`lastCodeVerifier`.
- [ ] OIDC `nonce` is verified inside the ID token alongside `iss`/`aud`/`exp` per profile.
- [ ] Multi-AS transactions bind issuer/token endpoint/client registration and verify issuer per RFC 9207 when applicable.
- [ ] Callbacks never accept issuer, token endpoint, or redirect URI from untrusted query parameters.
- [ ] Callbacks use server-side code exchange where appropriate and never redirect externally before handling code/state.
- [ ] Return destinations rely on a **route ID / internal path allowlist** rather than reflecting raw `next`/`returnUrl`.
- [ ] `//host`, encoded slashes, backslashes, URL parser ambiguities, and CRLF/header injections are validated/rejected.
- [ ] Safe return paths stored in `state`/transactions are protected for integrity and session binding.
- [ ] Post-login navigation performs a clean internal redirect without placing codes/states/access/refresh tokens in `Location`.
- [ ] Session rotation/fixation defenses, `HttpOnly`/`Secure`/`SameSite` cookies, and CSRF controls are tested.
- [ ] Callbacks enforce `no-store`/appropriate referrer policies and avoid third-party resources/analytics.
- [ ] Gateways/proxies/APM do not log raw codes, states, verifiers, `Authorization`, `Cookie`, or token responses.

### 23.3. Infrastructure, SPAs/Native Apps, and API Authorization

- [ ] External base URLs use trusted deployment config instead of untrusted `Host`/`Forwarded` headers.
- [ ] Proxies strip/overwrite forwarded headers from public callers; HTTPS termination and cookies are verified.
- [ ] No callbacks remain pointed at unowned subdomains or dangling CNAMEs.
- [ ] Native apps use external user agents, PKCE, and claimed HTTPS/app links where supported by the platform.
- [ ] Custom URI schemes are threat-modeled for interception; link associations/intent filters are tested.
- [ ] SPAs/mobile apps contain no client secrets; XSS/browser storage risks are assessed; use BFFs where appropriate.
- [ ] OAuth client display names, publishers, scopes, and consent permissions undergo risk-based review.
- [ ] `offline_access`/refresh token grants are not auto-approved for untrusted clients.
- [ ] Mechanisms exist to revoke consents, clients, grants, and refresh families when malicious apps are detected.
- [ ] Resource Servers verify issuer, audience, expiry, scope, token purpose, and tenant/object policies after issuance.
- [ ] OIDC ID tokens, authorization codes, and refresh tokens are never accepted in place of access tokens at an RS.
- [ ] DPoP/mTLS token binding is verified by the RS when enabled, without treating it as a substitute for redirect controls.

### 23.4. Testing and Operations

- [ ] Negative tests cover redirect URIs: prefix hosts, userinfo, wrong paths/queries, fragments, HTTP downgrades, Unicode, native exceptions.
- [ ] Negative tests cover open redirects: arbitrary external URLs, protocol-relative paths, encoded separators, unsafe `state` returns.
- [ ] Tests cover `state`/PKCE/nonce/issuer: missing, wrong, reused, expired, cross-session, and parallel tabs.
- [ ] Tests cover forged `Host`/`Forwarded` headers and client registration/domain ownership changes.
- [ ] Tests cover consent phishing policies, high-risk scopes, malicious/renamed clients, and grant revocation.
- [ ] Tests cover callback log/referrer leakage, token theft/replay, audience/scope/tenant/ACL, and token purpose.
- [ ] Monitoring tracks invalid redirect URIs, unusual consents, state/PKCE/issuer mismatches, and callback DNS changes.
- [ ] SOC/on-call maintains a playbook distinguishing fake logins, open redirects, code-only leaks, malicious consent, and signing-key compromise.
- [ ] Investigation evidence is retained under RBAC/retention rules without pasting raw credentials into tickets/chats.
- [ ] Never disable state/PKCE/issuer checks or accept invalid redirects as a workaround for temporary login errors.

**Key takeaway:** A *phishing redirect* can involve spoofed links hopping through a real domain, a client-side open redirect, an AS accepting an invalid callback, or consent phishing on the **real AS**. Effective defense requires **exact redirect registration, session-bound `state`, PKCE S256, OIDC `nonce`, trusted issuers, consent governance, credential-clean callbacks, and token lifecycle controls**. Assess impact based on the exact compromised asset—**authorization code, access token, refresh token, account credentials, or issuer key**—rather than conflating them.

## 24. Standards and References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles, authorization endpoint, redirect URI, authorization code, and token endpoint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** exact redirect matching, PKCE, front-channel risks, mix-up, and token replay.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** S256, code challenge/verifier, and code interception defense.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user agents, loopback ports, claimed HTTPS, and private-use URI schemes.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer parameter in authorization responses and mix-up defense.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** trusted issuer/endpoint metadata.
- **RFC 9126 — OAuth 2.0 Pushed Authorization Requests (PAR):** request parameter integrity/hardening per profile.
- **RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR):** authenticated/protected request objects.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience restrictions during token requests.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants, distinct from session logout.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque/reference token state and authorized Resource Server validation.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer credential protection, replay, and HTTP error behavior.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** issuer/audience/scope/purpose validation.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/key trust, token substitution/algorithm confusion.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `nbf`, and claims.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS sender binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof signatures, `ath`/`htu`/`htm`, and replay checks.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation and audience-specific/downstream tokens.
- **OpenID Connect Core 1.0:** Authorization Code Flow, ID token issuer/audience/nonce, login/session binding.
- **OpenID Connect Discovery 1.0:** trusted OP configuration and issuer metadata.
- **NIST SP 800-63B — Digital Identity Guidelines: Authentication and Lifecycle Management:** phishing-resistant authentication controls.
- **OWASP Unvalidated Redirects and Forwards Cheat Sheet:** safe redirects, destination allowlists, and open redirect prevention.
- **OWASP OAuth 2.0 Cheat Sheet:** OAuth client/AS checks, PKCE, redirects, and token lifecycle.
- **OWASP CSRF Prevention Cheat Sheet:** session binding and CSRF defense.
- **OWASP Authentication Cheat Sheet / Session Management Cheat Sheet:** secure login, phishing resistance, session fixation, and cookies.
- **OWASP JSON Web Token Cheat Sheet:** JWT token purpose, validation, storage, and replay risks.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** object/tenant authorization that must never be skipped after token validation.
- **Spring Security Reference — OAuth2 Login/OAuth2 Client:** client registration, authorization request handling, callbacks, and success handlers.
- **Spring Security Reference — OAuth2 Resource Server JWT/Opaque Token:** issuer/JWKS/introspection, scope/audience policies.
- **Spring Authorization Server Reference:** redirect URI registration, token issuance, grants, and OAuth/OIDC configuration.
