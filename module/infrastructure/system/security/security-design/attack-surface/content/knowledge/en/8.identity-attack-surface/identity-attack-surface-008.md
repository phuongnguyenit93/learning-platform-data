# OAuth callback: receiving authentication and authorization responses

An **OAuth callback** is the endpoint or URI an application registers to receive responses from an authorization server after a user completes or denies a grant step. In the Authorization Code flow, the browser redirects from the authorization server back to the callback URI with an authorization code and a state value; the application exchanges the code for tokens via the token endpoint. When using OpenID Connect (OIDC), the callback is also part of the login flow, and the application must verify the ID token according to OIDC rules.

The callback is a critical entry point in the identity attack surface. It receives browser-delivered data after a flow crossing multiple trust boundaries: the application, browser, identity provider, and potentially session management systems. If an application mishandles state, redirect URIs, authorization codes, or tokens, attackers can attempt to bind sessions to the wrong user, hijack account links, expose codes, or redirect users to unintended destinations.

OAuth 2.0 is an authorization framework; OAuth itself does not define end-user authentication. When an application needs user sign-in, OpenID Connect is typically layered atop OAuth 2.0. Distinguish between an access token used to call resource servers and an ID token providing OIDC authentication details. Never treat these two token types as interchangeable.

## Where does the callback sit in the OAuth flow?

In the Authorization Code flow, the application directs the user to the authorization endpoint of an identity provider or authorization server. After the user logs in and grants consent (if required), the authorization server redirects the browser back to the registered redirect URI. The callback receives the response, verifies correlation with the initiated transaction, and exchanges the code for tokens via a server-side connection or client flow suited to the application type.

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as Client Application
    participant AS as Authorization Server
    participant T as Token Endpoint
    U->>C: Open login feature
    C->>C: Generate state, PKCE verifier, and nonce if using OIDC
    C-->>U: Redirect to authorization endpoint
    U->>AS: Authorization request
    AS->>U: Login and consent
    AS-->>U: Redirect to callback with code and state
    U->>C: Send request to callback
    C->>C: Validate state and pending transaction
    C->>T: Exchange code with verifier and appropriate client auth
    T-->>C: Token response
    C->>C: Verify token / nonce per OIDC if applicable
    C->>C: Create new application session
    C-->>U: Redirect to defined internal page
~~~

Steps vary by client type:

- **Server-side web application (confidential client):** the server holds client credentials, receives the callback, and exchanges the code on the backend. Client secrets must be protected in a secret manager or suitable secrets mechanism.
- **SPA application (public client):** cannot securely store a client secret in browser-executed code. Must use Authorization Code with PKCE and configure SPA redirect URIs per the authorization server's guidance.
- **Mobile application (public client):** typically uses PKCE and suitable redirect URIs such as verified app links/universal links or registered custom schemes. Protect the binding between the callback and the intended receiving app.

Do not use the Implicit flow for new applications. For modern flows, Authorization Code with PKCE is the standard choice for both public and confidential clients.

## Components to inventory around the callback

A callback is more than a single path. Inventory every component that affects receiving and processing responses.

| Component | Example | Questions to answer |
|---|---|---|
| Client application | Web app, SPA, mobile app, desktop app | Which category does the app belong to? Who owns and operates it? |
| Redirect URI | https://app.example.com/auth/callback | Which exact URIs are registered? Are environments separated? |
| Authorization endpoint | Endpoint starting the grant flow | Which issuer is trusted? Does the client use the exact endpoint? |
| Callback route | Route receiving code, state, or error | Is the route intentionally exposed and accepting only valid responses? |
| Token endpoint | Endpoint exchanging code for tokens | How are TLS, client auth, and PKCE handled? |
| State transaction | Pending login transaction record | How is state generated, bound to the browser, and made single-use? |
| PKCE verifier | Temporary transaction secret | Where is the verifier stored, how long does it live, and is it excluded from logs? |
| OIDC nonce | Value binding ID token to login request | Is the nonce validated inside the ID token? |
| Session store | Cookies, session database, or token session | How are new sessions created and revoked? |
| Post-login destination | Page the user reaches after callback | Are destinations constrained to prevent open redirects? |
| Audit and telemetry | Login logs, callback errors, token exchange | Can we trace events without logging codes, tokens, or secrets? |

An application may register multiple callback URIs across development, staging, production, or multiple clients. Every URI requires a clear purpose and owner. Avoid sharing production callbacks with test environments if doing so blurs boundaries across clients, data, and sessions.

## Role of the redirect URI

The redirect URI is the address to which the authorization server is permitted to redirect the browser after processing the request. The authorization server must match the received URI against registered URIs using exact platform and specification rules. Loose matching, overly broad wildcards, or letting clients specify arbitrary destinations can cause authorization responses to be delivered to unintended places.

Principles to verify:

- Register specific redirect URIs specifying scheme, hostname, port, and path; avoid wildcards unless strictly necessary.
- Require HTTPS for web callbacks in real environments, excluding specified loopback cases for native apps.
- Never accept an arbitrary callback URL from a query parameter and send the authorization response there.
- Separate redirect URIs per client and environment where needed; avoid sharing one URI across systems with differing trust levels.
- Govern modifications to the redirect URI list in the identity provider's control plane.
- When retiring an app or environment, remove obsolete callback URIs and revoke associated credentials.

Redirect URI validation at the authorization server does not make the app safe against all post-login navigation flaws. The app must still validate return URL or internal destination parameters. Allowing redirects to user-controlled addresses turns the callback into a link in an open redirect chain.

## State: binding the callback to the app-initiated transaction

The **state** value is generated by the client before redirecting the user to the authorization server and sent in the authorization request. The authorization server echoes this value in the authorization response. The application compares the returned state against the pending transaction it initiated.

State prevents request forgery and binds the response to the browser session that started the login flow. A common implementation generates an unpredictable, short-lived, single-use random value; stores the transaction record server-side or in secure browser-bound storage; and verifies and consumes the record upon callback arrival.

Points to watch:

- State must be generated using an appropriate cryptographic RNG.
- Never use static, sequential, or predictable values.
- State must bind to a specific browser session or transaction.
- Match state strictly before processing codes or error responses.
- Reject missing, mismatched, expired, or already-used state.
- Delete or mark consumed transactions to prevent replay.
- Never put sensitive data directly inside state; if context is needed, use a random reference ID pointing to server-side data.

Merely checking that a state parameter exists is insufficient. The returned value must match a previously created, unconsumed transaction.

## PKCE: protecting the authorization code

**Proof Key for Code Exchange (PKCE)** adds proof that the client exchanging the code is the exact client that initiated the authorization request. The client generates a random code verifier, derives a code challenge from the verifier, and sends the challenge in the authorization request. When redeeming the code at the token endpoint, the client sends the verifier; the authorization server checks that the verifier matches the stored challenge.

With the S256 method, the code challenge is computed by SHA-256 hashing the verifier and Base64URL-encoding without padding. Do not use the `plain` method when S256 is supported.

PKCE is especially vital for public clients because they cannot hold client secrets safely. PKCE also provides valuable defense-in-depth for confidential clients. However, PKCE does not replace state, redirect URI validation, token validation, or session checks.

Items to inventory:

- Does the client generate a fresh verifier per transaction?
- Does the verifier have sufficient randomness and stay within transaction lifetime?
- Does the challenge method enforce S256?
- Is the verifier protected from logs, analytics, URLs, and untrusted scripts?
- Does the authorization server require PKCE for eligible clients?
- Is the code bound to the client, redirect URI, and PKCE transaction?

## Nonce and OpenID Connect validation

When using OIDC, the client can send a **nonce** in the authentication request. The authorization server embeds that nonce in the ID token; the client compares the received value against its generated nonce to bind the ID token to the login transaction. Nonce mitigates ID token replay in other contexts.

Upon receiving an ID token, the client must validate per OIDC, including:

- Token signature against trusted issuer keys and accepted algorithms.
- Issuer (`iss`) matches the configured trusted issuer.
- Audience (`aud`) includes the app's client ID; validate `azp` when applicable, especially with multiple audiences.
- Expiration (`exp`) and relevant timing conditions.
- Nonce matches the transaction's nonce if sent.
- Required claims and extra rules per flow type or app requirements.

Never merely decode a JWT and trust its payload. Decoding does not verify the signature. Nor should access tokens be used as proof of user login when OIDC identity verification is required. Access tokens are issued for resource servers to inspect and must be handled per audience, scope, and format defined by the authorization server.

For plain OAuth 2.0 without OIDC, there is no OIDC ID token or nonce. Clients must still validate state, PKCE, and authorization response conditions; tokens are used per resource server rules and purpose.

## Issuer verification and preventing authorization server mix-up

Applications may support multiple identity providers or authorization servers. If the callback fails to identify which authorization server initiated the transaction, a response can be misdirected to the client or token endpoint of a different issuer. This risk is commonly called authorization server mix-up.

To reduce risk:

- Store the issuer and endpoint configuration with the transaction when starting the flow.
- Accept responses only from the issuer selected for that transaction.
- Use issuer identification mechanisms in authorization responses if supported by the authorization server, per applicable specifications.
- Use distinct redirect URIs per issuer when architecture and specs require.
- Never choose a token endpoint based on unverified callback data.
- Verify issuer inside the ID token when using OIDC.

Never let a browser-sent parameter arbitrarily dictate where the app sends an authorization code. Token exchange must use endpoints resolved from trusted configuration and the initiated transaction.

## Handling authorization codes and token responses

The authorization code is a temporary credential exchanged for tokens. Codes are typically short-lived, single-use, and bound to the client and redirect URI per the authorization server's implementation. Even though a code is not an access token, exposing it creates risk if another party can complete the token exchange.

When processing the callback:

1. Locate the pending transaction and validate state.
2. Verify the response comes from the expected issuer and redirect URI.
3. If the response contains an error, handle it under the valid transaction without assuming login succeeded.
4. If the response contains a code, exchange it at the token endpoint using the PKCE verifier and client authentication appropriate to the client type.
5. Inspect the token response and verify the ID token if using OIDC.
6. Only after verification succeeds, create the logged-in application session.
7. Mark the transaction consumed and purge temporary data.

Token endpoints must be called over TLS. Confidential clients must protect client secrets or equivalent client authentication credentials. Public clients must never embed static client secrets in user-distributed apps. Never send codes or tokens to analytics services, unintended redirect URLs, or logs.

## Common risks at OAuth callbacks

| Risk | Cause | Required control |
|---|---|---|
| Login CSRF | Callback accepts responses unbound to a transaction initiated by the current browser | Random state bound to browser transaction and single-use validation |
| Authorization code injection | Code from another transaction or client is injected into the callback | State, PKCE, client/redirect binding, and issuer validation |
| PKCE downgrade or missing PKCE | Client skips challenge or accepts mismatched verifier | Mandate PKCE for public clients, enforce S256, and test negative cases |
| Open redirect | Return URL parameter lets users redirect to untrusted domains | Permit only internal routes or verified destination allowlists |
| Redirect URI mismatch | Overly broad registered callback or app uses a URI differing from transaction | Exact redirect URI matching and isolation per client/environment |
| Authorization server mix-up | Response from another issuer processed under current transaction | Bind issuer to transaction; validate issuer response/ID token |
| Token or code leakage | Code, token, state, or verifier appears in logs, history, referrers, or telemetry | Redaction, minimizing URL retention, Referrer-Policy, and minimal callback handling |
| Replay | Already-processed callback or code resubmitted | Single-use codes, single-use transaction state, anti-replay, and idempotent handling |
| Session fixation | App retains same session ID before and after login | Generate/rotate session ID upon successful authentication |
| Faulty account linking | App links external account without verifying subject and intent | Re-authenticate current account, validate issuer/subject, and require confirmation |
| Weak error handling | Error response leaks info or gets treated as successful login | Validate state, handle errors separately, minimal messages, and safe logging |

Not every callback bug is independently exploitable. Evaluate how the app stores transactions, client type, authorization server mechanics, active sessions, and accessible assets.

## Designing an OAuth callback inventory record

Callbacks should have dedicated records in the identity inventory or link to application/client records.

| Field | Information to record |
|---|---|
| Callback ID | Stable identifier of the callback |
| Client ID | OAuth/OIDC client identifier; never record client secrets |
| Application owner | Accountable business and technical teams |
| Client type | Confidential web, SPA, native/mobile, or other |
| Issuer | Trusted authorization server/IdP |
| Authorization endpoint | Endpoint initiating authorization requests |
| Token endpoint | Endpoint exchanging codes for tokens |
| Redirect URI | Exact registered URI per environment |
| Flow and response mode | Authorization Code, PKCE, OIDC; query or form_post if applicable |
| State handling | Random source, transaction store, TTL, and single-use rules |
| PKCE | Challenge method, verifier storage, and enforcement policy |
| OIDC nonce | How nonce is generated, stored, and verified |
| Token validation | Signature, issuer, audience, expiry, nonce, and claims |
| Session handling | Creation, rotation, cookies, logout, and revocation |
| Post-login destination | Rules governing allowed destinations after callback |
| Logging | Events, redaction, retention, and access controls |
| Lifecycle | Active, migration, deprecated, or retired |
| Last verified | Timestamp and evidence of verification |

Never store access tokens, refresh tokens, ID tokens, authorization codes, client secrets, PKCE verifiers, or private keys in the inventory. Store only metadata, policies, and references to appropriate secrets management systems.

## Process to inventory and verify OAuth callbacks

### 1. Define application and issuer scope

List apps, environments, client IDs, issuers, tenants, and used callback URIs. Distinguish server-side web apps, SPAs, mobile apps, and partner integrations. Confirm IdP configuration admin rights and accountable app teams.

### 2. Collect registration configuration

Cross-check redirect URI lists, grant types, response types, client authentication, PKCE requirements, scopes, consent, and discovery endpoints. Pull data from authoritative IdP admin sources and app configs. Record collection date and environment.

### 3. Trace transactions from start to callback

Identify where state, PKCE verifier, and nonce are generated; how they are stored; TTLs; how they bind to browser sessions; and behavior when users open multiple tabs or concurrent transactions. Ensure each transaction keeps isolated data without overwriting others.

### 4. Check redirect and issuer binding

Verify the URI sent in authorization requests matches registered URIs and transaction records exactly. Check which issuer initiated the transaction and which token endpoint will be called. Confirm post-login destination parameters enforce appropriate constraints.

### 5. Check state, PKCE, and nonce

Verify state is validated before processing responses; codes cannot be exchanged with mismatched verifiers; ID token nonce matches the transaction; and consumed values cannot be reused. Test missing, invalid, expired, replayed, or cross-browser-transaction responses.

### 6. Check tokens and sessions

For OIDC, verify signature, issuer, audience, expiry, nonce, and required claims. Verify the app creates a session only after all required steps succeed, rotates the old session ID, and sets cookies per policy. Review logout, session timeouts, and privilege updates.

### 7. Check logs, errors, and redirects

Ensure logs contain no codes, tokens, verifiers, client secrets, or unneeded user data. Verify `access_denied`, `invalid_request`, and token exchange errors are handled safely. Verify the callback cannot become an open redirect or leak info via error pages.

### 8. Confirm with owner and update inventory

Document findings, evidence, client, issuer, environment, callback URI, impact level, owner, and remediation deadline. Confirm obsolete callbacks or retired environments are removed from the IdP and app. Update the inventory after every configuration change.

## Example: OIDC login for a customer portal

A customer portal uses the OIDC Authorization Code flow. When a user clicks login, the app generates a random state, PKCE verifier, and nonce. The app redirects the browser to the configured issuer's authorization endpoint. After login, the IdP redirects to the registered callback with a code and state.

The app checks that state matches an active pending transaction and has not been used. The backend exchanges the code at the token endpoint using the PKCE verifier and confidential client authentication. Upon receiving the token response, the app validates the ID token signature, issuer, audience, expiry, and nonce. Only when all steps pass does the app issue a new session and redirect the user to an internally defined account page.

| Step | Data or decision | Control |
|---|---|---|
| Initiation | Client ID, issuer, redirect URI, state, challenge, nonce | Issuer and redirect URI from trusted config; fresh state/verifier/nonce per transaction |
| Authorization response | Code, state, or error | State must match transaction; verify issuer per supported mechanism |
| Token exchange | Code, verifier, and client auth | TLS, valid verifier, unused code, and exact issuer endpoint |
| OIDC validation | ID token | Signature, `iss`, `aud`, `exp`, nonce, and required claims |
| Session creation | Verified principal | Rotate session ID, protective cookies, and appropriate session store |
| Navigation | Post-login destination | Internal route or allowlisted destination; reject arbitrary URLs |

If the callback receives a mismatched state, the app rejects the transaction and does not exchange the code. If token exchange fails or the ID token is invalid, the app creates no session. Logs capture transaction ID, issuer, client, outcome, and generic error code; never authorization codes, tokens, or verifiers.

## Scoped testing of OAuth callbacks

Testing must use approved apps, IdPs, clients, accounts, and environments. Prefer test tenants or accounts. Never test by hijacking others' accounts, harvesting real tokens, or redirecting authorization responses to out-of-scope systems.

Appropriate test cases include:

- Callback missing state, invalid state, expired state, or already-used state.
- Callback receiving a code with no matching transaction.
- Mismatched or missing PKCE verifier in PKCE-mandated flows.
- Redirect URI mismatching registered URIs.
- Response arriving from an issuer not belonging to the transaction.
- ID token with bad signature, issuer, audience, expiry, or nonce in test environments.
- Authorization server returning an error response; app creates no session.
- User running multiple concurrent login transactions across browser tabs.
- Callback resubmitted after transaction completion.
- Return destination parameter containing a URL outside the allowlist.
- Whether session ID rotates before and after login per policy.
- Logs, analytics, and error pages free of codes, tokens, verifiers, or secrets.

Record expected results, actual results, minimal evidence, scope, and constraints. Confirmed findings must link to client, issuer, callback URI, app version, and assets reachable by the session.

## Maintaining callbacks across the application lifecycle

OAuth callbacks change when apps add environments, change domains, switch IdPs, alter client types, or migrate grant flows. Update inventory when:

- Adding or removing redirect URIs.
- Changing issuer, authorization endpoint, or token endpoint.
- Migrating from implicit or legacy flows to Authorization Code with PKCE.
- Changing client authentication, scopes, consent, or token validation.
- Updating session cookies, domains, callback routes, or post-login destinations.
- Mobile apps changing custom schemes or verified app/universal links.
- Retiring apps, tenants, environments, or partner integrations.

Every redirect URI or client policy change needs review and approval. When retiring an app, revoke credentials, refresh tokens, and active grants per procedure; remove old callback URIs; delete unused routes; and verify no consumers still depend on them.

Useful metrics include count of clients with verified callbacks, percentage of web callbacks enforcing HTTPS, percentage of public clients enforcing PKCE, count of wildcard or ownerless redirect URIs, count of unused yet registered clients, state/nonce error counts, config-related callback failures, and time to remove obsolete callback URIs.

## Common pitfalls

- **OAuth is a login protocol.** OAuth 2.0 is primarily an authorization framework; OIDC adds the user authentication layer.
- **Callbacks are just redirect pages.** They are endpoints receiving grant responses requiring transaction, issuer, code, and token validation.
- **Checking state existence is enough.** State must match the random value stored for the browser's transaction and be single-use.
- **PKCE replaces state.** PKCE protects the authorization code; state binds the response to the transaction and prevents CSRF. The two serve complementary purposes.
- **Client secrets can live in SPAs or mobile apps.** Public apps cannot keep static secrets safe; use PKCE and public client configuration.
- **Decoding a JWT verifies the token.** You must check signature, issuer, audience, expiration, nonce, and claims per spec.
- **Access tokens and ID tokens are identical.** They serve different purposes and audiences.
- **Wildcard redirect URIs simplify setup.** Broad wildcards raise the risk of responses going to unintended destinations.
- **User-supplied return URLs are safe for post-login navigation.** Permit only internal routes or verified destinations to prevent open redirects.
- **A successful callback means a safe session.** You must rotate session IDs, set proper cookies, and protect post-login sessions.
- **Logging full callback requests helps debugging.** Codes, tokens, states, and verifiers become leaked secrets if logged.

## Self-check

1. How do OAuth 2.0 and OIDC differ in purpose? When must an application validate an ID token?
2. Which transaction does `state` bind the callback to, and why must it be single-use?
3. How does PKCE protect the authorization code? Why do public clients require PKCE?
4. Where is `nonce` used in OIDC, and what value must it be verified against?
5. Why must redirect URIs be registered and strictly matched?
6. Which checks are required before creating a session after a callback?
7. Why must codes, tokens, or PKCE verifiers never be stored in logs?

## Conclusion

The OAuth callback is an entry point receiving authorization responses that can lead to session creation or access grants. Secure management requires inventorying clients, issuers, redirect URIs, transaction state, PKCE, nonce, token endpoints, sessions, and post-login redirects. State, PKCE, issuer/redirect validation, and OIDC token validation address distinct risks and must work together. When callbacks are tested within scope, logs are protected, and configurations stay updated across the application lifecycle, organizations reduce the risk of response forgery, code leakage, faulty account linking, and session takeover.
