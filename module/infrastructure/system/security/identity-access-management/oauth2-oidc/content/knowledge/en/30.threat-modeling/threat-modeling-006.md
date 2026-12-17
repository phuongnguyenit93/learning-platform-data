# XSS, CSRF, and Client Takeover

In an OAuth 2.0/OpenID Connect (OIDC) system, browsers, native apps, backends, authorization servers (ASes), and resource servers (RSes) exchange many high-value items: authorization codes, access tokens, refresh tokens, ID tokens, session cookies, client credentials, and signing keys. XSS, CSRF, and client takeover target different boundaries yet can combine to hijack sessions, steal tokens, or execute actions on behalf of users.

**XSS** occurs when untrusted content executes as code within the application's origin. **CSRF** causes the browser to send unintended requests carrying automatically attached credentials, typically session cookies. **Client takeover** is a scenario where an attacker gains control over a client or its credentials/integration points—such as redirect URIs, secrets, private keys, application code, or the device running the app. Defenses must match each threat; PKCE does not fix XSS, CSP does not by itself prevent CSRF, and CORS does not replace CSRF tokens.

## 1. Identifying Assets, Actors, and Trust Boundaries

Before choosing controls, identify what holds value and where it is stored or processed.

| Asset | Value to an Attacker | Common Locations |
|---|---|---|
| Authorization code | Can be exchanged for tokens if required bindings are absent. | Redirect URI/callback, browser history, logs, or network traces. |
| Access token | Accesses APIs within the granted audience and scopes. | Application memory, request headers, token caches. |
| Refresh token | Obtains new access tokens over a longer timeframe. | Backend secret store, device secure storage, or runtime if managed directly by the client. |
| ID token | Contains authentication info and identity claims for the OIDC client. | OIDC client/session bootstrap. |
| Session cookie | Maintains the user session, automatically sent by browsers per cookie policy. | Browser cookie jar. |
| Client secret/private key | Impersonates a confidential client or signs assertions/requests. | Backend, secret manager, KMS/HSM; may be accidentally embedded in bundles/binaries. |
| Redirect URI and client registration | Controls where authorization responses are sent. | AS and client configuration. |
| Accounts and business privileges | Data, funds, profiles, and sensitive operations. | Application and resource servers. |

Actors to consider include legitimate users, malicious websites, phishers, injected JavaScript, malicious browser extensions, compromised devices, compromised dependencies/build pipelines in the software supply chain, and individuals authorized to register or configure OAuth clients.

Key trust boundaries:

- Browsers and external web content must never be trusted like a backend.
- JavaScript running in the same origin can manipulate the DOM and issue requests as the application; tokens readable by JavaScript cannot be considered safe against XSS.
- The AS trusts only client registrations, redirect URIs, and credentials governed through registration processes.
- An RS trusts tokens only after verifying issuer, audience, expiration, token type, scopes, and required bindings.
- Backends trust identity headers forwarded by trusted gateways/proxies only when network boundaries guarantee external clients cannot spoof them.

## 2. XSS: Untrusted Code Running in the Application Origin

Cross-Site Scripting (XSS) occurs when an application inserts untrusted data into HTML, JavaScript, URLs, or the DOM in a way that causes the browser to execute it. Attackers can inject code through user input, URL parameters, API payloads, templates, Markdown/HTML content, or compromised dependencies.

Common forms:

- **Stored XSS:** payload is persisted in the system and later executes when other users open the page.
- **Reflected XSS:** payload from a request is reflected into the response and executed.
- **DOM-based XSS:** client-side JavaScript passes untrusted data into dangerous sinks such as `innerHTML`, `document.write`, `eval`, or executable URLs.

Unsafe example:

```javascript
// Data from users or APIs is untrusted.
const name = new URLSearchParams(location.search).get("name");
document.querySelector("#welcome").innerHTML = `Hello ${name}`;
```

If `name` contains malicious HTML/JavaScript, the browser can execute the payload in the application's origin. A safer approach is placing data into a text node:

```javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#welcome").textContent = `Hello ${name}`;
```

When formatted HTML must be rendered, use a proven sanitizer with a minimal element/attribute allowlist. Never write custom regex filters. Avoid code-execution sinks or parsing HTML from untrusted data.

## 3. How Does XSS Affect OAuth/OIDC?

XSS can hijack operations within the client's origin. Impact depends on where tokens are stored, frontend/backend architecture, and session privileges.

| Scenario | Potential Impact |
|---|---|
| Access token stored in `localStorage` or `sessionStorage` | XSS scripts can read and exfiltrate the token to an attacker's server. |
| Refresh token accessible from JavaScript | Attacker can maintain access by minting new tokens. |
| Token kept solely in memory | XSS can still read variables, hook functions, or call APIs while the payload runs. |
| `HttpOnly` session cookie | JavaScript cannot read the cookie value directly, yet XSS can still send same-origin requests using the user's session and read responses allowed by the app. |
| BFF holds tokens server-side | Extracting raw tokens is harder for XSS, yet it can still perform actions via BFF endpoints while the browser has a session. |
| OAuth callback page loads third-party scripts | Compromised scripts can observe the URL, authorization code, or data before the app processes/cleans the URL. |

`HttpOnly` reduces cookie theft via JavaScript, yet it does not render XSS harmless. Payloads can still alter page content, read displayed data, execute actions on the user's behalf, and call endpoints within the session's permissions.

PKCE protects an authorization code from being redeemed by another party lacking `code_verifier`; it does not stop XSS running inside the client from reading the verifier or calling the token endpoint within that application session. `state` and OIDC `nonce` are also not XSS cures.

### Prefer a BFF Architecture Where Appropriate

For web applications, a Backend for Frontend (BFF) can retain access tokens and refresh tokens on the backend. The browser holds only a securely configured session cookie. The BFF calls downstream APIs and never returns raw tokens to JavaScript.

This architecture reduces the impact of direct token reading, yet still requires CSRF protection because the browser attaches cookies automatically. If XSS occurs, scripts can still invoke the BFF on the user's behalf. Consequently, a BFF must combine XSS controls, CSRF protection, per-action authorization, and response data minimization.

## 4. Layered XSS Defenses

### Context-Aware Input and Output Handling

- Prefer text rendering APIs over HTML (`textContent`, auto-escaping templates).
- Encode data for its exact output context: HTML text, attributes, URLs, JavaScript, and CSS do not share one encoding scheme.
- If rich-text HTML is needed, use an allowlist-based sanitizer and keep it updated.
- Never concatenate untrusted data into scripts, event handlers, CSS, or executable URL schemes.
- Avoid `eval`, `Function`, `document.write`, `innerHTML` with untrusted data, and templating configurations with auto-escaping disabled.

### Content Security Policy (CSP)

CSP restricts the sources of scripts, objects, and resources the browser may load or execute. A baseline policy might look like:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; upgrade-insecure-requests
```

This is an example to tailor per application. Nonces must be random and unique per response; never reuse a static nonce. Avoid adding `'unsafe-inline'` or `'unsafe-eval'` without an evaluated justification. Deploying CSP in report-only mode first helps identify blocked resources before enabling enforcement.

CSP is a mitigation layer, not a replacement for encoding/sanitization. If an attacker can extract a nonce or abuse legitimate allowlisted scripts, XSS can still happen.

### Trusted Types and Script Surface Reduction

Trusted Types can require sensitive DOM sinks to accept data only through defined policies, helping detect or block certain DOM XSS vectors. Combine this with minimal dependencies, third-party script governance, Subresource Integrity (SRI) where appropriate, frontend change reviews, and dependency scanning.

Never place tokens or secrets in the DOM, data attributes, URL fragments, analytics events, or crash reports. Keep the OAuth callback as minimal as possible: process the necessary code/`state`, clean the URL, and avoid loading third-party scripts prior to handling the response.

## 5. CSRF: Unintended Requests Using Automatically Sent Credentials

Cross-Site Request Forgery (CSRF) occurs when a browser sends a request to an application carrying automatically attached credentials—typically a session cookie—while the user did not intend that action. A malicious page can trigger a form POST, navigation, or other request to a logged-in application.

Example: a user is logged into `bank.example`. Another site contains a form submitting a POST to an endpoint that changes the statement delivery address. If the browser attaches the session cookie and the server lacks CSRF protection, the action may execute without the user's knowledge.

CSRF differs from XSS:

| Characteristic | XSS | CSRF |
|---|---|---|
| Attack code location | Runs inside the affected application's origin. | Typically triggered from a different origin. |
| Primary capability | Reads/writes the DOM and sends requests within the application's context. | Causes the browser to send requests carrying automatic credentials. |
| Can read responses? | Usually can read same-origin data accessible to scripts. | Same-Origin Policy generally blocks cross-origin response reading, yet the request is still sent. |
| Primary mitigations | Output encoding, sanitizers, CSP, Trusted Types, script reduction. | CSRF tokens, `SameSite` cookies, `Origin`/`Referer` validation, method controls, and custom headers. |

Do not treat CORS as a CSRF defense. CORS mainly governs whether JavaScript on another origin can read responses or issue certain request types; forms and navigations can still dispatch many state-changing requests. Same-Origin Policy likewise does not stop all cross-site requests from being sent.

## 6. CSRF in OAuth/OIDC: Login CSRF, Callbacks, and App Sessions

OAuth/OIDC has multiple points requiring requests to be bound to client-initiated transactions:

- **Authorization response callback:** an attacker may try to feed an authorization response/code from another transaction into the victim's browser. The client uses a random `state` bound to the browser/session and verifies it strictly once.
- **PKCE:** binds the code to the client-generated `code_verifier`; an intercepted code cannot easily be redeemed by another client. PKCE does not replace policy-compliant `state`/callback verification.
- **OIDC `nonce`:** links the ID token to the Authentication Request; the client matches `nonce` in the ID token when a `nonce` was sent.
- **Login CSRF/account confusion:** if the client fails to tie the callback to an initiated transaction, an attacker can log the victim into an attacker-controlled account or bind the wrong identity.
- **State-changing endpoints:** operations such as account linking, changing email, changing password, creating API keys, or payments need dedicated CSRF protection if relying on session cookies.

`state` must have high entropy, a short lifetime, be bound to the transaction, and be consumed once. Never use a static `state` or a `state` consisting solely of a user-entered redirect URL. When using `state` to reference server-side data, store only a random identifier and validate destination values against an allowlist.

PKCE `S256` is mandatory for public clients per the OAuth Security BCP and recommended for other clients. PKCE does not by itself prove the user intentionally clicked logout or performed a business action; application endpoints still require appropriate CSRF protections.

## 7. CSRF Protection for Cookie-Based Applications

When browsers use session cookies, state-changing operations require CSRF defenses. Common layered controls include:

### Synchronizer Token or Double-Submit Token

- The server generates an unpredictable CSRF token bound to the session and requires the client to send it in a form or custom header.
- The server verifies that the token matches the session before executing the action.
- With double-submit cookies, the cookie token and header/body value must be securely bound; consider signed tokens or session binding to prevent cookie injection.
- Never place CSRF tokens in URLs or logs; tokens do not replace authentication/authorization.

Example request using a custom header:

```http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: __Host-session=SESSION_VALUE
Content-Type: application/json
X-CSRF-Token: RANDOM_SESSION_BOUND_TOKEN

{"email":"new@example.com"}
```

### Cookie Attributes

Example session cookie:

```http
Set-Cookie: __Host-session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: transmitted only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite=Lax` or `Strict`: reduces automatic cookie transmission on certain cross-site requests; choose based on actual login and navigation flows.
- `__Host-` prefix: requires `Secure`, `Path=/`, and no `Domain`, scoping the cookie to the exact host.

`SameSite` is an additional defense layer and does not always replace CSRF tokens. OAuth/OIDC flows redirecting from the OP back to the RP may need correlation cookies transmitted on top-level navigation; `SameSite` selection must be tested against the response mode and target browsers. Never downgrade the primary session cookie to `SameSite=None` solely to make callbacks work without evaluating the associated risks.

### Checking `Origin` and `Referer`

For state-changing browser requests, servers can validate `Origin`—and `Referer` where needed—against the application's exact origin. Reject untrusted origins and handle missing headers carefully per policy. This is a supplementary layer; do not replace CSRF tokens when the architecture requires tokens.

Never use GET for state-changing actions like logout, account deletion, funds transfers, or identity linking. Use appropriate HTTP methods, CSRF tokens, and reconfirmation for sensitive actions.

## 8. Client Takeover and Common Attack Paths

Client takeover occurs when an attacker controls a client, its credentials, or configurations that cause the AS to mistakenly trust an application. Common paths:

| Weakness | Impact | Mitigations |
|---|---|---|
| Overly broad redirect URI or open redirect | Authorization codes/responses diverted to attacker endpoints. | Register exact redirect URIs; eliminate open redirects; avoid broad wildcards. |
| Leaked client secret | Attacker impersonates a confidential client at the token endpoint. | Secret manager, least privilege, rotation, audit; never embed secrets in SPAs/mobile apps. |
| Compromised assertion signing private key | Attacker forges client assertions or Request Objects. | KMS/HSM, restrict signing access, key rotation, revocation, and monitoring. |
| Compromised dependency/build pipeline | Malicious code shipped legitimately inside the application. | Pin dependencies, reviews, provenance, artifact signing, CI isolation, and pipeline access governance. |
| Compromised user device | Tokens or sessions extracted from memory/storage or actions performed as the user. | Secure storage, short token lifetimes, sender constraints, device detection, and revocation capabilities. |
| Malicious browser extension | Reads page contents or acts on sessions depending on extension permissions. | Minimize client-side sensitive data, BFF, device management guidance, and enterprise extension controls. |
| Hijacked client registration | Attacker alters redirect URIs, JWKS, or client metadata. | Approval workflows, MFA, audit, least privilege, and change alerts. |
| Token replay | Stolen bearer tokens reused in another environment. | Short-lived access tokens, DPoP/mTLS where suitable, introspection/revocation, and anomaly monitoring. |

### Public Clients Cannot Hold Shared Secrets

SPAs, mobile apps, and widely distributed desktop apps are public clients. Users can inspect JavaScript bundles, binaries, memory, or devices; thus, shared secrets embedded in the app are not confidential credentials. Use Authorization Code + PKCE, exact registered redirect URIs, and appropriate token storage. If tokens must be kept out of JavaScript, consider a BFF.

Confidential clients running on backends can use `client_secret_basic`, `private_key_jwt`, or mTLS depending on operational capabilities. Secrets/private keys must have rotation, revocation, and auditing. Never reuse one credential across multiple clients or environments.

## 9. Protecting Tokens, Callbacks, and Sessions Post-Incident

### Reducing the Value of Stolen Tokens

- Access tokens have short lifetimes and narrow audiences; grant only necessary scopes.
- Refresh tokens are protected in backend/secure storage; public clients apply rotation with reuse detection or sender constraints per profile/policy.
- DPoP or certificate-bound tokens can bind tokens to the client's key/certificate.
- Never pass tokens via query strings; use headers or profile-defined mechanisms.
- Never log tokens, authorization codes, client secrets, CSRF tokens, or private keys.
- Remove tokens from callback URLs and navigation history as soon as possible; use minimal callback pages without third-party scripts.

### Session Management and Logout

Local logout must invalidate the server-side session ID, clear cookies, and purge client-stored tokens per policy. If ending the SSO session at the OP is required, use RP-Initiated Logout and validate `id_token_hint`, `post_logout_redirect_uri`, and `state`. If tokens/grants must be revoked, call the revocation endpoint or mechanism supported by the AS; logout does not automatically invalidate all access tokens immediately.

### When XSS or Client Takeover Is Suspected

1. Isolate the affected component and halt releases of suspected builds/dependencies.
2. Identify potentially exposed clients, issuers, audiences, user sessions, and tokens.
3. Revoke compromised client credentials or keys; rotate affected keys and secrets.
4. Revoke refresh tokens/grants or sessions per AS capabilities; invalidate local sessions and force reauthentication where needed.
5. Assess how long issued access tokens remain valid; use introspection/denylists or appropriate RS controls.
6. Audit logs to detect anomalous token exchanges, API calls, account linkings, or privilege changes.
7. Remediate the XSS/CSRF root cause, deploy CSP and dependency controls; restore service only after verifying fixes.
8. Notify and assist users if data or accounts were affected.

Never simply delete tokens from the browser and consider the incident closed. Evaluate tokens at the AS, RP sessions, client credentials, and API access at the RS.

## 10. Threat Modeling Across the OAuth/OIDC Flow

STRIDE (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege) or an equivalent methodology can be used to review every step in the flow:

| Stage | Assets/Threats | Verification Questions |
|---|---|---|
| Client registration | Client takeover, redirect hijack | Who can register/modify redirect URIs, JWKS, and credentials? Are audit/MFA/approvals enforced? |
| Authorization request | CSRF, request tampering, login confusion | Are `state`, PKCE, `nonce`, and JAR/PAR used and properly verified? |
| OP login/consent | Phishing, clickjacking, consent confusion | Can the user clearly identify the client, scopes, and resources? |
| Redirect callback | Code interception, open redirect, XSS | Is URI matching exact? Does the callback have third-party scripts? Are `state`/verifier validated? |
| Token endpoint | Client impersonation, code replay | Are client authentication, PKCE, single-use code enforcement, and TLS correct? |
| Token storage | Token theft, device compromise | Where do tokens reside, who can read them, and how do rotation/revocation work? |
| API request | Replay, confused deputy, privilege escalation | Are issuer/audience/scope/sender constraints and resource policies verified? |
| Logout/revocation | Session fixation, stale sessions | Are local sessions, OP sessions, refresh grants, and access tokens handled separately? |

Trust boundary diagram:

```mermaid
flowchart LR
    B[Browser / Native Client] -->|Authorization request| OP[OpenID Provider / Authorization Server]
    OP -->|Code / ID token response| B
    B -->|Session cookie or access token| APP[Application / BFF]
    APP -->|Access token| RS[Resource Server]
    OP -->|JWKS / introspection / revocation| RS
    X[Untrusted Web Content / Attacker] -. XSS / CSRF .-> B
    X -. phishing / malicious redirect .-> OP
    X -. stolen token replay .-> RS
```

For each arrow, identify the transmitted credentials, transport protection, verifying party, replay boundary, log exposure, and failure behavior. Do not review endpoints in isolation; review browsers, extensions, pipelines, secret managers, gateways, and client registration operations as well.

## 11. Security Testing and Monitoring Signals

Minimum tests:

- Test stored/reflected/DOM XSS across all rendered data fields; verify context encoding, CSP, and Trusted Types as designed.
- Confirm CSP disallows arbitrary inline scripts; nonces rotate per response and do not leak unnecessarily.
- Test cross-origin CSRF against state-changing endpoints; confirm missing/invalid CSRF tokens are rejected.
- Verify `SameSite`, `Secure`, `HttpOnly`, `__Host-`, and OAuth callbacks across target browsers.
- Test OAuth callback replay, missing/invalid/replayed `state`, codes from different transactions, and wrong PKCE verifiers.
- Test lookalike redirect URIs, wildcards, open redirects, and unauthorized client registration changes.
- Confirm public clients contain no shared secrets; inspect shipped bundles/binaries and source maps.
- Verify tokens never appear in URLs, logs, traces, analytics, crash reports, or command history.
- Test refresh token rotation/reuse detection, DPoP/mTLS binding, and token revocation per policy.
- Exercise incident response playbooks for compromised secrets/private keys, software supply chain dependencies, or client registrations.

Useful monitoring signals include CSP violation reports, CSRF failures, callback `state` mismatches, rejected redirect URIs, client authentication failures, refresh token reuse, tokens used from anomalous IPs/devices, client registration changes, unexpected key rotations, and unusual API activity. Logs should record only event codes, client ID, issuer, request ID, and minimal metadata; never log bearer tokens or credentials.

## 12. Implementation Checklist

Before promoting an OAuth/OIDC application to production, confirm:

1. A threat model documents assets, actors, trust boundaries, and data flows.
2. All untrusted data is context-encoded; rich-text HTML uses a sanitizer; dangerous DOM sinks are avoided.
3. CSP enforces appropriate nonces/hashes without arbitrary `unsafe-inline`/`unsafe-eval`; consider Trusted Types and SRI.
4. Tokens are kept inaccessible to untrusted JavaScript wherever possible; consider a BFF for web apps.
5. Session cookies carry `Secure`, `HttpOnly`, appropriate `SameSite`, and tight host/path scoping.
6. State-changing endpoints enforce CSRF tokens and/or `Origin` validation; never rely solely on CORS.
7. Authorization callbacks validate transaction-bound `state`; PKCE `S256` is applied; OIDC `nonce` is verified when used.
8. Redirect URIs are exact with no open redirects; client registrations are protected with MFA, approvals, and auditing.
9. Public clients contain no shared client secrets; confidential credentials are stored and rotated securely.
10. Access/refresh tokens have appropriate lifetimes, audiences, scopes, and storage; rotation/reuse detection, revocation, or sender constraints match risk.
11. Local logout, OP SSO logout, and token revocation are handled distinctly.
12. XSS, CSRF, login CSRF, callback replay, client takeover tests, and incident response playbooks are in place.

XSS, CSRF, and client takeover can all enable attackers to act under a user's or application's identity. XSS seizes execution capability within the origin; CSRF exploits credentials automatically attached by the browser; client takeover targets client configuration, keys, secrets, or running code. Effective protection requires defense in depth: preventing code injection, blocking forged requests, binding authorization responses with `state`/PKCE/`nonce`, protecting credentials, and enforcing authorization at the resource server. No single OAuth extension replaces all of these layers.
