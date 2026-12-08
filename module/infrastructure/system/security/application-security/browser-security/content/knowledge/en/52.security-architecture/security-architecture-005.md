# Identity provider in web application architecture

An Identity Provider (IdP) is a system responsible for authenticating identities and issuing authentication proof to trusted applications. Instead of each application managing passwords, MFA, login sessions, and account recovery workflows independently, an organization can use a shared IdP so users sign in once and access multiple applications under controlled policies.

In the browser, an IdP typically participates in navigation flows between the application and the authentication domain. The application redirects the user to the IdP, the IdP authenticates the user, and then returns the result to a registered callback. These redirects create trust boundaries across multiple origins, cookies, tokens, and applications. Misconfiguring redirect URIs, incomplete token verification, insecure token storage, or flawed logout handling can compromise accounts even when the IdP itself functions normally.

In the browser security module, the IdP must be understood alongside the Same-Origin Policy, cookies, CORS, CSRF, CSP, and session protection mechanisms. This lesson focuses on federated identity architecture for web applications using OpenID Connect (OIDC), OAuth 2.0, and SAML 2.0, while distinguishing the IdP's authentication role from API access authorization.

After this lesson, you can:

- Distinguish between Identity Provider, Relying Party, OAuth client, and Resource Server.
- Explain the OIDC Authorization Code with PKCE login flow and SAML SSO flow.
- Verify state, nonce, redirect URI, ID tokens, access tokens, and signatures.
- Choose an appropriate SPA, Backend for Frontend (BFF), or server-rendered model.
- Design secure cookies, callbacks, logout, and session management across multiple origins.
- Operate metadata, signing keys, JWKS, rotation, MFA, and provisioning.
- Test common federation flaws without exposing authentication credentials.

## 1. IdP and components in an identity system

An IdP manages or federates user identities, performs authentication according to policy, and supplies identity assertions to applications. An IdP may support passwords, passkeys, MFA, enterprise login, federation with external providers, and account recovery workflows.

Key roles:

| Component | Role | Example responsibilities |
|---|---|---|
| Identity Provider (IdP) | Authenticates identities and issues assertions/tokens | User verification, MFA, IdP session management |
| Relying Party (RP) | Application trusting authentication results from the IdP | Validates ID token or SAML assertion, creates app session |
| OAuth Client | Application requesting resource access permissions | Sends authorization requests and exchanges authorization codes |
| Resource Server | API protecting resources | Verifies access tokens, scopes, and access permissions |
| User Agent | Browser or user-controlled application | Navigates, stores cookies, handles callbacks |
| Authorization Server | Component issuing OAuth 2.0 authorization grants and tokens | Issues authorization codes/access tokens |
| Directory / Identity Store | Stores or links identity profiles | Accounts, groups, attributes, and user status |

One product may combine the IdP and Authorization Server on the same platform, yet the concepts remain distinct. OIDC adds an identity authentication layer on top of OAuth 2.0; OAuth 2.0 itself is an authorization framework, not a login protocol.

### 1.1. The IdP is not the application

An application must not infer identity merely because the browser returned to the callback. The callback is only the endpoint receiving the result. The RP must validate the result per protocol, verify signatures and required claims, and only then create an application session.

Similarly, successful IdP authentication does not automatically grant access to all resources. The Resource Server must still verify access tokens, audience, scopes, tenant, and business permissions. A user may sign in successfully yet lack permission to view a profile or perform a specific transaction.

### 1.2. Federation and Single Sign-On

Federation allows one system to accept identities authenticated by another system based on a trust relationship and shared protocols. Single Sign-On (SSO) is the experience of signing in once to access multiple applications within permitted session and policy bounds.

SSO does not mean all applications share the same cookie. A cookie for `id.example.test` is not automatically sent to `app.example.test`; browsers isolate cookies by domain, path, Secure, SameSite, and other rules. SSO typically works by redirecting to the IdP, where the browser already holds an IdP session, and returning to each RP with a fresh authentication result.

## 2. Commonly used protocols

### 2.1. OpenID Connect

OIDC is an authentication layer built on OAuth 2.0. OIDC defines the ID token and endpoints/claims so an RP knows which issuer authenticated the user. The ID token is typically a JWT signed by the IdP.

Main components:

- **Issuer (`iss`):** identifier of the IdP issuing the token.
- **Subject (`sub`):** user identifier scoped to the issuer.
- **Audience (`aud`):** client or RP for which the ID token is intended.
- **Expiration (`exp`):** timestamp when the token expires.
- **Issued At (`iat`):** timestamp when the token was issued.
- **Nonce:** value binding an authorization request to an ID token to reduce replay/mix-up risks in OIDC flows.
- **Authorization Code:** short-lived code exchanged for tokens at the token endpoint.
- **Access Token:** credential used to access a Resource Server per granted audience/scope.
- **Refresh Token:** credential used to obtain new access tokens if the client is permitted and policy supports it.

The ID token is for the RP to verify the login event and identity. The access token is for the Resource Server. Never send an ID token to an API as if it were an access token, and never use an access token to replace ID token validation in the login callback.

### 2.2. OAuth 2.0

OAuth 2.0 lets a client obtain scoped access to resources on behalf of a resource owner or via a defined grant. An access token represents granted permissions; it does not necessarily prove who is holding the token in a login-session sense.

An API must verify tokens by issuer, audience/resource, expiration, scopes/roles, and dedicated policies. Never accept a token merely because it looks like a JWT or has a valid signature; a valid signature from a different issuer or for a different audience does not make the token valid for the API.

### 2.3. SAML 2.0

SAML 2.0 is commonly used in enterprise SSO. The IdP issues a SAML Response containing a signed assertion; the browser posts the response to the Service Provider's (SP) Assertion Consumer Service (ACS), typically via HTTP-POST binding.

The SP must verify the signature against trusted metadata/keys, issuer, audience, recipient, destination, validity window, `InResponseTo`, and replay protection. XML parsing must use a vetted SAML library; never write a custom parser or check XML signatures by searching strings in the document.

### 2.4. Choosing a protocol

| Need | Common choice | Control points |
|---|---|---|
| New web application needing login and APIs | OIDC Authorization Code + PKCE | Token validation, redirect URI, session, API audience |
| SPA calling APIs | OIDC Code + PKCE; consider BFF | Token exposure, XSS, refresh tokens, and cookies/CSRF |
| Existing enterprise SSO integration | SAML 2.0 or OIDC per mutual support | Metadata, signing keys, assertion replay, and clock skew |
| Delegated API access | OAuth 2.0 | Scopes, audience, token lifetime, and API authorization |
| Internal services or workloads | OAuth client credentials or workload identity mechanisms | Do not use interactive user flows for service identity |

Do not choose a protocol merely because an IdP product name supports it. Evaluate client type, secret protection capability, session storage location, API architecture, and ecosystem support.

## 3. OIDC Authorization Code with PKCE flow

For new web applications, the Authorization Code Flow with PKCE is the standard choice. PKCE binds the authorization code to a client-generated `code_verifier`, reducing the risk of someone else exchanging an intercepted or stolen code.

Overview flow:

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant RP as Web App (RP)
    participant IdP as Identity Provider
    participant API as Resource Server
    U->>RP: Open page requiring login
    RP->>RP: Generate state, nonce, code_verifier
    RP->>U: Redirect to authorization endpoint
    U->>IdP: Authorization request + challenge
    IdP->>U: Authentication, MFA, and consent if needed
    IdP->>U: Redirect callback with authorization code + state
    U->>RP: Send code and state to callback
    RP->>RP: Validate state and login transaction
    RP->>IdP: Token request + code_verifier
    IdP->>RP: ID token and access token
    RP->>RP: Verify ID token, create session
    RP->>U: Set-Cookie application session
    RP->>API: Call API with access token (if architecture requires)
    API->>API: Verify access token and permissions
    API->>RP: Return resource
```

Detailed steps:

1. The RP generates a random `state`, random `nonce`, and a PKCE `code_verifier`/`code_challenge` pair.
2. The RP stores transaction data in a session or short-lived temporary store bound to the browser session.
3. The browser navigates to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, `scope=openid ...`, `state`, `nonce`, `code_challenge`, and `code_challenge_method=S256`.
4. The IdP authenticates the user per policy, potentially requiring MFA or consent.
5. The IdP redirects the browser back to the registered redirect URI with an authorization code and state.
6. The RP verifies `state` matches a pending, unused transaction.
7. The RP sends the code and `code_verifier` to the token endpoint over TLS; confidential clients authenticate using their registered method.
8. The RP verifies the ID token and creates a new application session.
9. The RP redirects the user to a validated internal destination page.

### 3.1. PKCE

`code_verifier` is a random string with sufficient entropy. `code_challenge` for method S256 is the Base64URL encoding of the SHA-256 hash of the verifier.

```javascript
const randomBytes = crypto.getRandomValues(new Uint8Array(32));
const codeVerifier = base64UrlEncode(randomBytes);

const digest = await crypto.subtle.digest(
  "SHA-256",
  new TextEncoder().encode(codeVerifier)
);
const codeChallenge = base64UrlEncode(new Uint8Array(digest));
```

Here `base64UrlEncode` is a helper that strips `=` padding and replaces `+` with `-` and `/` with `_`. This example only illustrates value generation; in real applications, prefer vetted OIDC libraries and platform crypto APIs.

PKCE does not replace `state`, redirect URI validation, or ID token verification. Each authorization request needs its own verifier; never reuse verifiers across login attempts.

### 3.2. State and CSRF protection

`state` links the callback to the login transaction initiated by the RP. The RP must verify that the returned value matches the pending transaction exactly, is still valid, and has not been used. Do not merely check that state is present.

If state is stored in a cookie or session, bind the cookie to the callback flow and consider SameSite per response mode. State should have high entropy and contain no sensitive data or unvalidated target URLs.

### 3.3. Nonce

`nonce` binds the received ID token to the authorization request. When the RP sends a nonce, it must verify that the `nonce` claim in the ID token matches the exact value stored for the transaction. Nonce does not replace state: state protects the callback transaction binding, whereas nonce helps detect ID token replay or mix-up from another transaction. The RP must also verify `iss` to ensure the token came from the configured issuer.

## 4. Verifying ID tokens and access tokens

Never trust a token merely because it came back from a callback or decoded cleanly as a JWT. Decoding a payload does not verify a signature. The RP must use an appropriate OIDC/JWT library, trusted metadata, and allowlisted algorithms.

### 4.1. Checking ID tokens

At minimum, the RP must verify:

- Valid signature using the configured issuer's key and an allowlisted algorithm.
- `iss` matches the expected issuer exactly.
- `aud` contains the RP's client ID.
- If `aud` has multiple values, check `azp` per OIDC rules when applicable.
- `exp` is not expired and `iat` is reasonable; apply small, bounded clock skew.
- `nonce` matches the authorization request if the request sent a nonce.
- `sub` is present and used as a stable identifier scoped to the issuer.
- `auth_time`, `acr`, `amr` if the application requires specific authentication levels or freshness.

If the RP calls the UserInfo endpoint, the `sub` claim in the UserInfo response must match `sub` in the ID token. Do not mix attributes from a UserInfo response that does not match the current login session's subject.

Do not use email as the sole unique identifier without handling issuer, email verification status, and address changes properly. The `(iss, sub)` pair is typically the stable federated identifier for an RP.

### 4.2. Checking access tokens at the Resource Server

The Resource Server must verify tokens per the issuer's profile:

- Valid signature or appropriate introspection mechanism.
- Exact issuer and audience/resource server.
- `exp`, `nbf` if present, and valid issuance time.
- Scopes, roles, or authorization details required for the endpoint.
- Tenant, subject, and object constraints per application policy.

If the access token is an opaque token, the API can use introspection or an issuer-supported verification mechanism. Never assume all access tokens are JWTs.

### 4.3. JWKS and key rotation

OIDC discovery metadata typically provides `jwks_uri`, from which the RP fetches public keys to verify signatures. Cache JWKS to avoid calling the IdP on every request, yet support refreshing when encountering an unknown `kid` and per rotation policy.

When the IdP rotates signing keys, there should be an overlap period: the new public key is published before tokens are signed with the new key; the old key is retained long enough to verify still-valid tokens. The RP must refresh JWKS in a controlled manner, avoiding continuous fetches triggered by arbitrary `kid` values to prevent DoS. If a signature cannot be verified, reject the token instead of ignoring the error.

## 5. Secure redirect URIs and callbacks

The redirect URI is a critical trust boundary. If the IdP sends an authorization code or assertion to an attacker-controlled URL, accounts can be hijacked or credentials leaked.

Principles:

- Register exact redirect URIs per client and environment.
- Match exact scheme, host, port, and path; avoid broad wildcards.
- Use HTTPS only for production endpoints.
- Never pass codes/tokens through open redirects or arbitrary URL forwarders.
- Never use redirect URIs controlled by arbitrary query parameters.
- Callbacks must process codes once, check state, and remove sensitive parameters from the URL after handling.
- Set an appropriate `Referrer-Policy` so authorization codes in callback URLs are not leaked to other origins via Referer.

Example callback configuration:

```text
https://app.example.test/oidc/callback
```

Do not register `https://*.example.test/*` if the IdP or client lacks strict binding. A compromised subdomain could become a receiver of authorization codes if wildcards are overly broad.

### 5.1. Controlling return URLs

After login, the application may need to return to the page the user was viewing. Store a validated relative internal path in the state/session transaction. Never accept arbitrary absolute URLs such as `https://attacker.example/` or protocol-relative forms like `//attacker.example/`.

If multiple domains must be supported, use an exact origin allowlist and validate after parsing the URL; never merely check whether a string contains a valid domain name.

### 5.2. Callbacks and browser history

An authorization code in a callback URL is short-lived and single-use, yet remains sensitive data. After handling it, redirect to a clean URL to remove the code from the address bar and current browser history. Do not log callback queries, do not send full URLs to analytics, and do not load third-party resources before stripping sensitive parameters.

## 6. Cookies and application sessions across multiple origins

IdP and RP usually reside on two different origins. IdP cookies belong to the IdP scope; RP cookies belong to the application scope. Browsers do not let RP JavaScript read HttpOnly IdP cookies, and RPs should not attempt to share session cookies across domains.

Example application session cookie:

```http
Set-Cookie: __Host-app_session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes to consider:

| Attribute | Role |
|---|---|
| `Secure` | Sends cookie only over HTTPS under browser-specified conditions |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` |
| `SameSite` | Controls cookies in same-site/cross-site contexts, helping reduce CSRF |
| `Path=/` | Scopes path to the entire application; required for the `__Host-` prefix |
| No `Domain` | Keeps cookie host-only and satisfies the `__Host-` prefix |

`SameSite=Lax` usually fits RP session cookies in many top-level GET callback flows. When using OIDC `response_mode=form_post`, the callback is a cross-site POST; transaction cookies may not be sent with Lax. Design separate transaction correlation and use `SameSite=None; Secure` only when genuinely needed, paired with CSRF protection and browser compatibility testing. Do not weaken SameSite across all session cookies just to make callbacks work.

### 6.1. Issuing a new session after login

After verifying the assertion/token, the RP should issue a new session ID and invalidate the pre-login session ID to prevent session fixation. Sessions should be stored server-side or in a trusted session system; the cookie carries only an opaque, unpredictable value.

Do not place ID tokens, access tokens, or refresh tokens directly into JavaScript-readable cookies. If using cookies containing tokens, clearly understand size limits, CSRF, rotation, revocation, and how the Resource Server receives tokens. The BFF model generally simplifies keeping tokens on the server.

## 7. SPA, BFF, and server-rendered applications

Client architecture determines where tokens live and how the browser sends requests.

### 7.1. SPA as a public client

JavaScript running in the browser cannot keep a client secret confidential. SPAs must be registered as public clients and use Authorization Code + PKCE. Never embed client secrets in bundles, build environment variables, or source maps.

If an SPA holds access tokens in memory, tokens can still be read by XSS malware while the page is running. `localStorage` and `sessionStorage` exist within the JavaScript origin scope and can be read by XSS; long-lived refresh tokens should not be stored there. CSP, Trusted Types, output encoding, and dependency security remain essential.

### 7.2. Backend for Frontend (BFF)

A BFF is a backend co-serving the browser, keeping access/refresh tokens server-side and issuing an HttpOnly session cookie to the browser. The browser calls the BFF with the session cookie; the BFF calls APIs with access tokens.

```mermaid
flowchart LR
    B[Browser] -->|Session cookie| F[BFF]
    F -->|Access token| A[Resource API]
    B <-->|OIDC redirect| I[Identity Provider]
    F <-->|Code exchange / token| I
```

Advantages:

- Tokens do not appear in the JavaScript runtime or browser storage.
- The BFF can manage refresh tokens, token rotation, and server-side logout.
- The browser only needs an HttpOnly session cookie.

Risks to control:

- Session cookies are automatically sent by the browser, so the BFF must have CSRF protection.
- CORS and origins must be restricted if the BFF/API use different origins.
- The BFF becomes a sensitive component requiring hardening, rate limiting, logging, and HA.
- Never return tokens from the BFF to the client via debug endpoints or unnecessary responses.

### 7.3. Server-rendered web apps

Server-rendered applications can typically use a confidential client to exchange codes on the backend, keep tokens on the server, and issue a session cookie. Client secrets must be stored in a secret manager or secure configuration system with rotation and access restrictions. Never send secrets to the browser.

### 7.4. Choosing an architecture

| Model | Where tokens live | Browser session | Main risk |
|---|---|---|---|
| Pure SPA | May live in memory; avoid persistent browser storage for refresh tokens | Not necessarily a server session | XSS can steal active tokens |
| SPA + BFF | Server holds tokens | HttpOnly cookie | CSRF and BFF security |
| Server-rendered | Server holds tokens | HttpOnly cookie | Secret management and session security |

For applications handling sensitive data or requiring long-lived refresh tokens, BFF/server-side sessions generally shrink the token surface in the browser. The final choice depends on operational capability and product requirements.

## 8. CORS, CSRF, and origin boundaries

OIDC redirects often cross multiple origins, yet redirects do not merge origins into the same origin. The Same-Origin Policy continues to apply. JavaScript on the RP cannot read IdP page content, IdP cookies, or arbitrary responses from the IdP unless an explicit sharing mechanism is configured.

### 8.1. CORS is not authentication

CORS determines which origin's JavaScript is allowed to read cross-origin responses. It does not authenticate users, grant API permissions, or stop all cross-site requests from being sent. Resource Servers must verify access tokens and authorization independently.

If the RP calls an API on a different origin, permit only required origins. With credentials, never use `Access-Control-Allow-Origin: *` alongside `Access-Control-Allow-Credentials: true`; return a specific origin and configure cookies appropriately.

### 8.2. CSRF in cookie-based applications

Session cookies are automatically attached by the browser per cookie rules. Therefore, state-changing endpoints must have appropriate CSRF protection: synchronizer tokens, properly designed double-submit cookies, Origin/Referer checks or Fetch Metadata, and architecture-appropriate controls.

OIDC `state` protects the login flow callback; it does not automatically protect every POST in the application after login. BFFs require CSRF tokens or equivalent defenses for state-changing operations.

### 8.3. Login CSRF and account linking

Attackers may try to force a victim into logging into an attacker-controlled account or mistakenly linking an identity to the current account. The RP must bind callbacks to browser-initiated transactions, verify state/nonce, and require re-authentication or explicit confirmation when linking a new IdP account.

Do not automatically link accounts solely because emails from two issuers match. Check issuer, subject, `email_verified` status per IdP contract, and account ownership policies. Identity linking is a sensitive operation requiring auditing.

## 9. MFA, passkeys, and authentication assurance levels

The IdP may enforce MFA or passkeys. The RP needs to know what authentication level was achieved if the application requires strong verification, such as changing security settings or high-value transactions.

OIDC provides relevant claims:

- `acr`: Authentication Context Class Reference, describing the authentication context/level per agreement between RP and IdP.
- `amr`: Authentication Methods References, describing methods used, if provided by the IdP.
- `auth_time`: timestamp when the user was authenticated, useful for freshness checks.

The RP must clearly define accepted `acr` values and map them to IdP policies. Do not assume all IdPs use identical `acr` values or always emit `amr`.

For sensitive operations, require re-authentication or step-up authentication. Verify `auth_time` and `acr` levels per contract rather than relying solely on the user holding an SSO session.

Passkeys/WebAuthn resist phishing better than passwords and traditional OTPs when properly implemented. The IdP must still protect registration, recovery, adding authenticators, and device revocation workflows. RPs should obtain authentication results via verified federation protocols rather than inferring passkey usage from browser UI.

## 10. Logout and session termination

Logging out of an RP application, logging out of the IdP, and terminating all SSO sessions are distinct actions.

- **RP local logout:** clears the session cookie and invalidates the server-side session.
- **OIDC RP-Initiated Logout:** RP redirects to the IdP's end-session endpoint, optionally sending `id_token_hint` and `post_logout_redirect_uri` as supported by the IdP.
- **Front-channel logout:** IdP notifies RPs via browser/front-channel per supported mechanisms; depends on cookies and browser policies.
- **Back-channel logout:** IdP sends a logout token directly to the RP's backend endpoint; RP validates the token and terminates corresponding sessions.
- **SAML Single Logout:** exchanges LogoutRequest/LogoutResponse between SP and IdP per federation config.

Never assume deleting an RP cookie ends the IdP session. The user can be signed right back in upon returning to the application because the IdP session remains active. Conversely, IdP logout does not necessarily clear all local RP sessions if the RP does not receive and process logout notifications.

Logout tokens or requests must verify issuer, audience, expiration, signature, and replay protection per protocol. RPs should support local logout even when the IdP is temporarily unreachable, while clearly handling unfinished federation logout state.

## 11. SAML SSO: validating assertions securely

In SAML Web Browser SSO, the browser typically transmits a SAML Response from the IdP to the SP's ACS. Assertions may contain NameID, attributes, Conditions, AudienceRestriction, SubjectConfirmation, and signatures.

The SP must verify:

- Valid signature over the exact assertion/response element per supported profile.
- Signing certificate comes from authenticated and trusted metadata.
- Issuer matches the configured IdP.
- AudienceRestriction contains the expected SP entity ID.
- Recipient and Destination match the expected ACS/endpoint.
- `NotBefore`/`NotOnOrAfter` are valid within bounded clock skew.
- `InResponseTo` matches a pending AuthnRequest when using SP-initiated SSO.
- Assertion ID/Response ID has not been used previously for replay protection.
- NameID and attributes are mapped per policy without over-granting privileges.

XML Signature Wrapping is a critical vulnerability class when parsers or applications verify one node yet read another node afterward. Use a vetted SAML library, configure the parser against XXE, and follow implementation profiles; never process XML with regex or pick assertions by arbitrary position.

SAML metadata can contain entity IDs, SSO endpoints, ACS URLs, bindings, and signing/encryption certificates. Verify metadata sources, protect update workflows, and plan certificate rollovers before old keys expire.

## 12. Discovery, metadata, and IdP configuration

OIDC Discovery lets an RP retrieve metadata from a configured issuer, typically at `/.well-known/openid-configuration`. Metadata can provide authorization endpoints, token endpoints, userinfo endpoints, JWKS URIs, supported scopes, response types, and signing algorithms.

Partial metadata example:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/authorize",
  "token_endpoint": "https://id.example.test/token",
  "jwks_uri": "https://id.example.test/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"]
}
```

Metadata must be fetched from a configured issuer and the `issuer` field verified for an exact match. Never let users pass an arbitrary issuer into the application for automatic discovery; this can create SSRF or trust a rogue IdP.

Configurations to manage:

- Issuer and tenant/realm.
- Client ID and client type (public/confidential).
- Redirect URIs and post-logout redirect URIs.
- Allowed grant/response types and PKCE methods.
- Scopes, claims, and group/role mappings.
- Permitted token signing/encryption algorithms.
- JWKS refresh and key rotation.
- Token/session lifetimes, MFA, and re-authentication policies.
- Required CORS and browser-facing endpoints.

Do not enable grant types or response modes merely because a library supports them. Disable unnecessary legacy flows such as implicit flow or resource owner password credentials per modern OAuth security guidance.

## 13. Account management and provisioning

The IdP is often the primary identity source, yet account lifecycles must stay synchronized with applications. Events include account creation, group changes, account locking, offboarding, account deletion, and attribute updates.

SCIM or other provisioning mechanisms can sync users/groups from the IdP to the application. When provisioning:

- Verify the provisioning client's source and permissions.
- Limit scopes and write permissions.
- Handle idempotency and retries to avoid duplicate records.
- Have clear disable/deprovision rules.
- Audit role/group changes and their initiator.
- Never grant elevated privileges based solely on user-editable attributes.

Successful login does not mean an account is still authorized to use the application. The RP should check local account status, tenant, policy, and appropriate business permissions; disable events should invalidate sessions/tokens within system capabilities.

## 14. Monitoring and operating an IdP

The IdP is a critical component. An IdP outage can block users from signing into multiple applications, while a federation misconfiguration may affect a single RP or tenant.

Operational metrics to track:

| Metric | Meaning |
|---|---|
| Authorization success/failure rate | Rate of completed or failed authorization requests |
| Login success rate | Login success rate by IdP, tenant, and client |
| Token endpoint error rate | Code exchange, refresh token, or client authentication errors |
| MFA challenge failures | MFA step failures or rejections |
| Callback validation failures | Invalid state, nonce, issuer, audience, or signatures |
| JWKS refresh failures | RP unable to fetch new signing keys |
| Federation latency | Time from redirect to callback and token exchange |
| Logout completion | Rate of sessions terminated per requested flow |
| Provisioning lag | Sync delay for users/groups/disables |

Never write authorization codes, ID tokens, access tokens, refresh tokens, assertions, cookies, or passwords to logs. Use random correlation IDs containing no identity data with bounded retention; restrict access to authentication logs.

### 14.1. Alerts

Set up alerts for:

- Sharp increases in login failures over baseline.
- Token endpoint or discovery/JWKS endpoint errors.
- Abnormal spikes in callback validation failures.
- Expiring signing keys or failed key rotations.
- Sudden increases in MFA failures or account lockouts.
- Delayed disable provisioning.
- IdP latency exceeding thresholds impacting logins.

Distinguish user input errors, legitimate policy denials, browser/network errors, and IdP infrastructure faults. Do not automatically lock accounts solely over a few failed callbacks or requests that could be caused by network issues.

## 15. Security testing IdP integrations

Test on staging tenants and test accounts. Do not attempt token replay, assertion tampering, or redirect manipulation against external systems without authorization.

### Exercise A: Testing OIDC Authorization Code + PKCE

1. Create a test RP client with an exact redirect URI.
2. Initiate an authorization request with state, nonce, and PKCE S256.
3. Verify the IdP redirects back to the exact URI.
4. Test callbacks with wrong state or expired transactions in the test environment.
5. Exchange the code with the right verifier and verify the ID token.
6. Confirm a code cannot be exchanged a second time.

Expected result: the RP rejects invalid state, invalid nonce, reused codes, or tokens with invalid issuer/audience.

### Exercise B: Testing cookies and callbacks

1. Observe IdP cookies and RP cookies across both origins.
2. Verify the RP session cookie has Secure, HttpOnly, SameSite, and appropriate scope.
3. Test GET and `form_post` callbacks if the application supports both.
4. Confirm correlation cookies/sessions remain functional without relaxing policies across all cookies.
5. Verify session IDs rotate after login.

Expected result: the browser sends the right cookies in each flow and the callback rejects uninitiated transactions.

### Exercise C: Testing token validation

With test tokens, verify cases for wrong issuer, wrong audience, expired token, wrong nonce, invalid signature, and nonexistent `kid`. The RP/API must reject tokens per contract and never fall back to skipping verification.

Expected result: ID tokens are accepted only by the RP, and access tokens are accepted only by the Resource Server per audience/scope.

### Exercise D: Testing logout and provisioning

1. Log in to the test RP and establish a session.
2. Perform local logout and verify the session cookie no longer works.
3. Test RP-initiated logout if supported by the IdP.
4. Disable the user in the test IdP or emit a provisioning event.
5. Verify the RP handles account/session status per policy.

Expected result: clear distinction between local logout, IdP logout, and deprovisioning; old sessions do not remain active outside policy.

## 16. Common architectural mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Using OAuth as a login protocol without OIDC | Lacks a complete identity authentication contract | Use OIDC or a standardized authentication profile |
| Using implicit flow for new SPAs | Tokens travel via front-channel, increasing exposure risk | Authorization Code + PKCE |
| Omitting state checks | Login CSRF or callback injection | Bind state to browser transaction |
| Omitting nonce checks | ID token replay/mix-up | Store and verify nonce |
| Wildcard redirect URI/open redirect | Codes/assertions can be diverted to untrusted origins | Exact redirect allowlist and return URL validation |
| Trusting JWTs merely because decoding succeeds | Accepting forged tokens or wrong-audience tokens | Verify signature, issuer, audience, expiration, and claims |
| Using ID tokens to call APIs | Wrong token purpose and audience | Use access tokens scoped for Resource Server |
| Storing refresh tokens in localStorage | XSS can steal long-lived tokens | BFF or appropriate token lifecycle design |
| Callback cookies incompatible with SameSite | Callback loses correlation/session | Design around response mode and CSRF protection |
| Treating CORS as authorization | APIs can still be called by untrusted clients | Server-side authentication and authorization |
| Ignoring federated logout | IdP or RP sessions remain active unexpectedly | Explicitly define local, front/back-channel, and IdP logout |
| Trusting email to auto-link accounts | Identity mis-linking or account takeover | Use issuer + subject and confirmation workflows |
| Custom SAML parsers | XML signature wrapping, XXE, and replay | Vetted SAML libraries and full validation |

## 17. Identity Provider architecture checklist

- [ ] Issuer, tenant, and IdP metadata configured from trusted sources.
- [ ] RP/client registered accurately as public or confidential.
- [ ] OIDC Authorization Code + PKCE used for browser-based public clients.
- [ ] Redirect URIs and post-logout redirect URIs match an exact allowlist.
- [ ] State, nonce, and PKCE verifier generated randomly, stored securely, and single-use.
- [ ] ID token verified for signature, issuer, audience, expiration, and nonce.
- [ ] Access token verified by Resource Server for audience, scope, and permissions.
- [ ] JWKS cache/refresh and signing key rotation planned.
- [ ] Session cookies have Secure, HttpOnly, SameSite, and proper scope.
- [ ] Session ID rotates after login; callback strips codes from URLs.
- [ ] BFF/APIs have CSRF protection and CORS allowlists if needed.
- [ ] Tokens and assertions never appear in logs, analytics, or insecure browser storage.
- [ ] MFA/step-up and account linking have explicit policies.
- [ ] Logout, deprovisioning, and session revocation have defined behaviors.
- [ ] SAML assertions (if used) are fully validated with replay protection.
- [ ] Monitoring tracks login, token, callback, key rotation, and provisioning metrics.
- [ ] Tests cover browser callbacks, token validation, cookies, and logout.

An IdP provides a shared authentication point, yet every RP must still validate federation results and protect its own application sessions. Secure architecture combines standard protocols, exact redirect URIs, PKCE/state/nonce, token verification, properly scoped cookies, CSRF protection, and key/metadata operational processes. When these boundaries are clearly designed, SSO improves the sign-in experience while preserving identity and access integrity.
