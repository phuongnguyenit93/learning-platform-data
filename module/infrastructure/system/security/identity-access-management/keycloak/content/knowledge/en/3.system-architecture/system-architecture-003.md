# Login Flow via Redirect and Callback

## 1. Why Must an Application Redirect the User?

When using Keycloak as a centralized identity platform, the application delegates authentication to a dedicated system. The application needs to know who the user is and whether they are permitted to proceed; Keycloak is responsible for executing the login process, MFA, identity provider federation, and SSO session management.

In browser-based login flows, the application generally does not collect passwords itself and forward them to Keycloak. Instead, the application redirects the browser to Keycloak. After completing authentication or when an error occurs, Keycloak sends the browser back to an application address known as the **redirect URI** or **callback URL**.

A common misconception is treating the callback as a direct notification from the Keycloak server. In a standard redirect flow, **the browser is the party sending the request to the callback** after receiving the redirect instruction. Therefore, every parameter on the callback must be validated as untrusted input. Seeing `code` in the callback URL does not prove the user was legitimately authenticated.

This lesson uses OpenID Connect, abbreviated as OIDC, with Authorization Code Flow combined with PKCE as the primary flow. The principles apply to web applications, backend-for-frontend applications, SPAs, and multi-tenant systems, regardless of language or framework.

## 2. Components and Trust Boundaries

Suppose a learning platform has the following addresses:

| Component | Example | Responsibility |
|---|---|---|
| Application | `https://learn.example.vn` | Serves content and makes access control decisions |
| Callback | `https://learn.example.vn/auth/callback` | Receives login results and completes the transaction |
| Keycloak realm | `https://sso.example.vn/realms/learning` | Issues identities for clients belonging to the realm |
| OIDC client | `learning-web` | Represents the application in Keycloak configuration |
| Browser | Learner's device | Navigates pages, carries cookies, and follows redirects |

The realm path above is an example of a common Keycloak exposure layout; actual systems may use a different base path. Applications must use the configured issuer and corresponding OIDC metadata rather than guessing addresses from browser-supplied parameters.

A realm can contain multiple clients. Each client has its own configuration for redirect URIs, client authentication method, access scopes, and allowed flows. `client_id` is the client's public identifier, not a secret.

The flow involves two types of exchanges:

- **Front-channel:** passes through the browser, such as requests to the authorization endpoint and redirects back to the callback. URLs may appear in browser history, proxy logs, or tracking tools.
- **Back-channel:** the application or OIDC handler communicates directly with the token endpoint. For a web application with a backend, this is a connection from the backend to Keycloak.

In an SPA, code running in the browser may call the token endpoint itself. This is still a direct token exchange, but there is no separate backend to hold secrets. Do not infer that every exchange with the token endpoint happens on an application server.

## 3. The Complete Round-Trip

```mermaid
sequenceDiagram
    autonumber
    actor U as Learner
    participant B as Browser
    participant A as Application / backend
    participant K as Keycloak
    U->>B: Open lesson requiring login
    B->>A: GET /courses/42
    A->>A: Create transaction: state, nonce, PKCE
    A-->>B: Redirect to authorization endpoint
    B->>K: OIDC login request
    K->>K: Check SSO session and perform required authentication
    K-->>B: Redirect callback?code=...&state=...
    B->>A: GET /auth/callback?code=...&state=...
    A->>A: Match transaction and state
    A->>K: Exchange code, send code_verifier
    K-->>A: ID token, access token, and possibly refresh token
    A->>A: Validate tokens and establish application session
    A-->>B: Set-Cookie session; redirect to destination page
    B->>A: GET /courses/42 with application session cookie
    A-->>B: Return authorized content
```

The diagram illustrates a web application with a backend. In this model, the browser passes through Keycloak, while tokens can be kept completely on the backend. The browser only needs the application's session cookie.

Steps do not necessarily appear as interactive screens. If Keycloak already has an appropriate SSO session, the user may return to the application without re-entering a password. Conversely, Keycloak may require MFA, mandatory profile updates, or login via another identity provider before returning a result.

## 4. Initialization Step: Creating a Login Transaction

When no valid application session exists, the application creates a short-lived transaction before redirecting. The transaction must be bound to the browser initiating login and have a sufficiently short lifetime to reduce replay risk.

A conceptual record may have the structure:

```text
LoginTransaction {
  state: hard-to-guess random value,
  nonce: independent random value,
  code_verifier: short-lived secret used for PKCE,
  redirect_uri: https://learn.example.vn/auth/callback,
  expected_issuer: https://sso.example.vn/realms/learning,
  expected_client_id: learning-web,
  return_path: /courses/42,
  created_at: creation timestamp,
  expires_at: expiration timestamp,
  consumed: false
}
```

On a backend, the record usually lives in a server-side session or transaction store. The browser holds a correlation cookie or session identifier so the backend can retrieve the right transaction. If using a cookie containing transaction data, protect its integrity and confidentiality appropriately for its contents; do not place `code_verifier` in data readable by external parties.

### Three Distinct Values: state, nonce, and PKCE

| Value | What does it bind? | Where is it verified? |
|---|---|---|
| `state` | Initial request to callback and browser context | Application compares when receiving callback |
| `nonce` | OIDC request to the issued ID token | Application compares `nonce` claim in ID token when nonce was sent |
| PKCE | Code request to the party authorized to exchange the code | Keycloak verifies `code_verifier` at the token endpoint |

`state` helps protect against login transaction forgery, including login CSRF, but only works when checked against the initiated context. Receiving an arbitrary `state` string and trusting it is not sufficient.

`nonce` does not replace `state`. Nor does PKCE eliminate the need for callback transaction management. These mechanisms solve different bindings; applications should use a trusted OIDC library to implement them rather than assembling partial protocol logic manually.

For PKCE using the `S256` method:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

`code_verifier` is randomly generated per PKCE requirements, kept by the party handling the transaction, and sent only when exchanging the code. The authorization request carries `code_challenge`, not `code_verifier`. When using Base64URL for PKCE, omit `=` padding.

### Where to Store the Destination Page?

The post-login destination page should be stored inside the transaction as a validated internal path, such as `/courses/42`. Do not accept a parameter like `returnUrl=https://unknown.example` and redirect unconditionally after login. That turns the application into an open redirect and can aid phishing.

`state` can serve as a transaction lookup key. If context must be encoded into `state` itself, protect it against tampering, enforce expiration, and bind it to the browser; signing data alone does not automatically provide confidentiality or prevent replay.

## 5. Redirect Step to the Authorization Endpoint

The application obtains the authorization endpoint from the OIDC metadata of a trusted issuer. An illustrative request, wrapped across lines for readability:

```http
GET /realms/learning/protocol/openid-connect/auth
    ?client_id=learning-web
    &response_type=code
    &scope=openid%20profile
    &redirect_uri=https%3A%2F%2Flearn.example.vn%2Fauth%2Fcallback
    &state=RANDOM_STATE
    &nonce=RANDOM_NONCE
    &code_challenge=PKCE_CHALLENGE
    &code_challenge_method=S256
Host: sso.example.vn
```

In actual HTTP, the request target sits on one line and values are properly URL-encoded.

Parameters directly meaningful to flow design:

- `response_type=code` requests an authorization code.
- `scope` includes `openid` to request OIDC authentication. Additional scopes must serve specific data needs.
- `redirect_uri` specifies where to return the result and must match the client's allowed redirect URI configuration.
- `state`, `nonce`, and PKCE parameters are generated per transaction.
- `client_id` enables Keycloak to select the right client and apply corresponding policies.

Do not include a client secret in the authorization URL. The browser is not a place for client secrets, even if the application serves only internal users.

### Redirect URI and Web Origins Are Two Different Configurations

Allowed redirect URIs determine whether Keycloak may return results to a given address. Web Origins/CORS configuration determines which browser origins may read certain Keycloak responses when called via JavaScript. Adding an origin to CORS does not validate a callback; adding a callback does not solve CORS for an SPA.

In production environments, prefer explicit callback lists. Avoid broad wildcards and do not mix development callbacks with production callbacks without clear justification. Account for scheme, hostname, port, path, and the matching rules supported by the system; do not rely on the assumption that all URL variants are equivalent.

`https://learn.example.vn/auth/callback` and `http://learn.example.vn/auth/callback` are not the same security destination. Likewise, an internal container hostname cannot substitute for the public hostname used by browsers.

## 6. Keycloak Handles Login and SSO Sessions

Upon receiving a valid authorization request, Keycloak identifies the realm, client, and authentication flow to execute. Common outcomes include:

1. No SSO session exists: displays the login page or forwards to a selected identity provider.
2. A qualifying SSO session exists: proceeds without re-prompting credentials.
3. A session exists, but an additional authentication level is needed: executes MFA or required steps per configuration.
4. The account has a required action: prompts completion before finishing login.
5. The user cancels or fails policy requirements: returns a protocol error when returning to the callback is safe.

A silent login request with `prompt=none` does not guarantee success. If no suitable session exists or interaction is required, the application must handle the resulting error appropriately. Browser anti-tracking measures and iframe cookie restrictions also affect background SSO checks; core flows should not depend completely on third-party cookies.

If a client requires user re-authentication, parameters such as `prompt` or `max_age` must be used according to policy and library capabilities. The absence of a password screen is not proof that Keycloak bypassed authentication; the user may be reusing a valid SSO session.

### When Keycloak Brokers Another Identity Provider

The flow can extend into:

```text
Application → Keycloak → Identity Provider → Keycloak → Application
```

At least two callbacks with distinct responsibilities exist:

- The external identity provider's callback returns to Keycloak so Keycloak completes the identity brokering step.
- The client's callback returns to the application so the application completes the OIDC transaction with Keycloak.

The application still validates the issuer as the Keycloak realm it trusts. Do not take an upstream provider's authorization code to exchange directly at Keycloak, and do not configure the application's callback in the slot reserved for the identity broker callback.

## 7. Callback: The Starting Point for Result Verification

After successful authentication, Keycloak directs the browser to the callback, for example:

```http
HTTP/1.1 302 Found
Location: https://learn.example.vn/auth/callback?code=ONE_TIME_CODE&state=RANDOM_STATE
```

The browser then issues the request to the application. The authorization code is sensitive, short-lived, and single-use. It is not an access token and must not be placed in `Authorization: Bearer` to call APIs.

A proper callback performs checks in a clear order:

1. Parse and normalize input per protocol; reject ambiguous structures, missing required fields, or invalid outcomes.
2. Locate the login transaction via the designed correlation mechanism.
3. Verify the transaction is unexpired, unused, and bound to the current browser context.
4. Compare `state` against the stored value using an appropriate library comparison mechanism.
5. Handle error results if present. Proceed to token exchange only when the callback represents a valid successful result.
6. Use the issuer, client, redirect URI, and PKCE verifier from the stored transaction to exchange the code.
7. Validate tokens before establishing the application login session.

Error callbacks must also be correlated with an initiated request; do not skip all state checks simply because `error` is present. For requests lacking a valid transaction, the application displays a safe message and allows restarting login, rather than trusting an identity or triggering an infinite redirect loop.

Do not read `issuer`, `token_endpoint`, `client_id`, or `redirect_uri` arbitrarily from callback query parameters and use them directly. In systems supporting multiple realms or multiple providers, the trusted choice stored at initialization must govern where the code is exchanged and where tokens are verified. If the response includes a supported issuer parameter, the library must also check it against the expected issuer.

### Preventing Replay and Handling Concurrent Callbacks

A transaction must enforce single consumption or atomic state transition so two concurrent callback requests cannot use the same record. If the user clicks reload on the callback or opens the same URL in another tab, the application must not treat it as a new login.

Do not automatically retry exchanging the same code after an uncertain timeout. The token endpoint may already have consumed the code even though the application did not receive the response. If the transaction cannot be recovered by design, sending the user to restart login is safer and clearer than unbounded code-exchange retries.

## 8. Exchanging the Code and Verifying Tokens

For a client with a backend, the backend sends a direct HTTPS request to the token endpoint:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.vn
Content-Type: application/x-www-form-urlencoded

 grant_type=authorization_code
 &client_id=learning-web
 &code=ONE_TIME_CODE
 &redirect_uri=https%3A%2F%2Flearn.example.vn%2Fauth%2Fcallback
 &code_verifier=ORIGINAL_PKCE_VERIFIER
```

The body above is wrapped across multiple lines for readability; an actual form body must be properly encoded. For clients capable of holding a secret, the request must also use the configured client authentication method, such as HTTP Basic with a client secret or another appropriate client authentication method. Do not interpret an abbreviated example as allowing confidential clients to skip authentication.

A public client such as an SPA has no secret it can safely keep in source code distributed to the browser. It uses a public client configuration and PKCE; embedding a client secret in JavaScript does not make it a confidential client. For confidential clients, PKCE adds transaction binding and does not replace client authentication.

Keycloak verifies constraints such as whether the code is valid, unused, belongs to the right client, matches the redirect URI, and matches the PKCE verifier. A code obtained for another client or transaction must be rejected.

### Distinguishing Token Types

| Output | Role | What NOT to use it for |
|---|---|---|
| ID token | Provides OIDC authentication result to the client | Substituting for an access token when calling APIs |
| Access token | Accesses resources per granted audience and permissions | Proof of login by merely decoding the payload |
| Refresh token, if issued | Requests new tokens per session policy | Placing in URLs or recording in logs |

Receiving a JWT-shaped string is not enough. For an ID token, the OIDC library must validate at least the signature with trusted keys, allowed algorithms, issuer, audience/client, expiration, and related requirements. When multiple audiences exist or an `azp` claim is present, apply the corresponding OIDC rules. If a nonce was sent, the nonce claim must match. If authentication freshness was requested via `max_age`, the result must also be verified appropriately, including authentication timestamp information when required by the protocol.

The application should obtain metadata and public key sets from the configured issuer. Do not trust a key URL supplied by the token itself to fetch keys arbitrarily. Key caches must support key rotation; validating tokens does not mean hardcoding a manually copied key forever.

For access tokens, the receiving API must independently check acceptance criteria for that resource, including audience and required permissions. The fact that the web application just logged in successfully does not prove every API must accept its token.

## 9. Creating the Application Session and Cleaning the URL

Only after verification succeeds should the backend create or upgrade the application session. If reusing a pre-login session mechanism, rotate the session identifier across the authentication boundary to mitigate session fixation.

An illustrative response:

```http
HTTP/1.1 303 See Other
Set-Cookie: app_session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Location: /courses/42
```

`app_session` should be a hard-to-guess identifier. In a backend-managed session model, the cookie does not need to contain the access token or refresh token. The backend stores needed data in an appropriate store and uses tokens when calling resources on the user's behalf.

Redirecting immediately to a clean URL reduces how long code and state remain in the address bar and prevents reloading the callback from accidentally replaying the code. The callback should not load analytics scripts, ad pixels, or third-party resources before completing processing. Appropriate referrer policies and log masking reduce login parameter leakage; `Cache-Control: no-store` does not retroactively erase URL records already captured in proxies or history.

### Two Distinct Session Domains

| Session | Where managed | Meaning |
|---|---|---|
| Keycloak SSO session | Keycloak and cookies on Keycloak domain | Enables recognizing the user upon returning to Keycloak |
| Application session | Application and cookies on application domain | Grants access to the application after callback completes |

Keycloak does not set internal session cookies on behalf of an application on a domain outside Keycloak's control. Nor does the application need to read Keycloak's SSO cookie to know the user is logged in; it completes the OIDC protocol and creates its own session.

A user may still have an SSO session while the application session has expired. When the application initiates login again, Keycloak may return a result very quickly. Conversely, if the SSO session ends, the application must apply its designed session, token refresh, and logout policies; do not assume deleting one cookie immediately terminates all related sessions.

Logging in also does not mean permission to read all data. Applications and APIs must still verify roles, groups, scopes, or required attributes per the authorization model. A user who logs in successfully but lacks permissions should receive an appropriate denial rather than being sent back into a login loop.

## 10. Cookies, SameSite, and Subtle Failures

A callback can only be verified if the application can still locate the original transaction. A common cause of missing-state errors is the correlation cookie not being sent with the callback request.

For a callback that is a top-level GET navigation from another site, `SameSite=Lax` is usually appropriate for the correlation cookie. `SameSite=Strict` can prevent the cookie from being sent on the return navigation from Keycloak if the two belong to different sites. The browser's concept of site is not identical to origin; two different hostnames do not automatically imply every case is cross-site.

If a POST response mode is chosen or part of the flow runs inside an iframe, cookie transmission rules differ from top-level GET navigations. Cookies must be evaluated for the exact architecture; when `SameSite=None` is required, modern browsers require `Secure`. Third-party cookie restrictions can still affect flows even when cookie attributes are valid.

Beyond SameSite, verify domain, path, HTTPS, expiration, and whether cookies are overwritten across applications. For example, a correlation cookie with `Path=/login` will not be sent to `/auth/callback`.

Do not fix cookie failures by disabling state checks or allowing callbacks without transactions. Fix the mechanism that stores and transmits correlation data.

### Two Login Tabs

If only a single `current_state` variable is stored for the whole session, a second tab can overwrite the first tab's transaction. When the first tab returns, state no longer matches even though the user acted legitimately.

A better design keeps multiple short-lived transactions, each with its own identifier, expiration, and consumption status. Bound both quantity and lifetime to avoid unbounded accumulation.

## 11. Differences Between Web Backends, SPAs, and Native Apps

| Architecture | Who handles callback and exchanges code? | Key design considerations |
|---|---|---|
| Web with backend or BFF | Backend receives callback and calls token endpoint | Keeps tokens server-side, protects cookies and session store |
| SPA handling OIDC directly | OIDC code in the browser | Public client, PKCE, proper CORS, and XSS risk reduction |
| Native application | App receives callback via platform mechanisms | System browser, PKCE, and platform-appropriate redirect URIs |

A BFF is a backend serving the UI that holds tokens on behalf of the browser. This keeps tokens out of JavaScript code, but still requires CSRF protection for cookie-based operations and securing the application session.

For direct SPAs, the PKCE verifier and temporary state must survive across the navigation to complete the callback. Storage choices must balance flow recovery against malicious code risks within the origin. Data in `localStorage` or `sessionStorage` can be read by JavaScript running in the same origin; `sessionStorage` is not an XSS-proof secret vault. Do not store long-lived tokens merely for page-reload convenience.

For native apps, prefer the system browser and OS-supported redirects rather than collecting passwords inside an arbitrary embedded webview. Redirects via custom schemes, verified links, or loopback have distinct threat models and rules; use a platform-appropriate OIDC library.

## 12. Callbacks in Multi-Node and Multi-Tenant Systems

### Multi-Node Applications

Suppose the login initiation request hits node A, while the callback is load-balanced to node B. If `state`, nonce, and the PKCE verifier live only in node A's RAM, node B will report a missing transaction.

Architectural options include a shared transaction store or an appropriately protected state storage mechanism. Sticky sessions may keep both requests on the same node under normal conditions, but they do not fully solve node crashes, rolling deployments, or memory loss. The design must specify behavior when a transaction is no longer available.

Also separate two issues: the application callback needs to locate the application's transaction; the Keycloak cluster needs to maintain Keycloak's own authentication state. Fixing the application session store does not automatically fix state errors on Keycloak's side, and vice versa.

### Multi-Tenant Applications

Tenants may use different clients within one realm or separate realms. Either way, the login transaction must record the expected tenant, issuer, client, and corresponding callback.

Do not use `tenant=...` on the callback as the sole source of truth. Someone can alter that parameter. The backend must retrieve the context bound at initiation and check whether the returned identity is valid for the requested tenant.

User identifiers should account for issuer alongside `sub`, such as the `(issuer, subject)` pair. Do not assume the same email across two realms always refers to the same internal account.

### Reverse Proxies and Public Addresses

A proxy may terminate TLS and forward HTTP into the internal network. If the application builds callbacks using the internal scheme or host, it may send an incorrect `redirect_uri`, causing mismatch errors or sending browsers to unreachable addresses.

Applications and Keycloak must know the true public URL. Forwarded headers should only be trusted when arriving from identified proxies; do not construct security-sensitive URLs from untrusted external `Host` or forwarded headers. Using explicitly configured callbacks is usually easier to control than deriving them dynamically from every request.

## 13. Relation to SAML: Same Return Step, Different Messages

Keycloak also supports SAML login. When an application acts as a SAML Service Provider, the endpoint receiving the response is commonly called the Assertion Consumer Service, abbreviated ACS.

```text
Service Provider → Keycloak: SAML authentication request
Keycloak → Browser → Service Provider ACS: SAML response
Service Provider: validate response and establish application session
```

In a common SAML flow, the browser delivers `SAMLResponse` via HTTP POST to the ACS. The application must validate the message/assertion per trust configuration, including signature per used profile, issuer, audience, destination/recipient, timestamps, and replay prevention. For SP-initiated flows, match the response against the corresponding request via `InResponseTo` per SAML rules. IdP-initiated flows carry separate conditions and risks; do not assume omitting correlation is safe by default for all configurations.

`RelayState` carries return context, but is not proof of authentication and must not become an open redirect. POST callbacks also mean correlation cookies and SameSite settings must be evaluated differently than OIDC's common GET callbacks.

Do not mix the two protocols: a SAMLResponse is not an authorization code; the ACS does not call the OIDC token endpoint to exchange it for tokens. The commonality lies in the browser transporting the result and the application validating it before creating a session.

## 14. Diagnosing the Flow by Symptoms

| Symptom | Where to check first |
|---|---|
| Keycloak reports invalid redirect URI | Selected client, registered callbacks, public URL, and encoding |
| Password entered, but callback reports missing state | Correlation cookie, transaction store, path/domain, multiple tabs, or expiration |
| Token endpoint returns `invalid_grant` | Used/expired code, redirect URI, PKCE verifier, or transaction mismatch |
| Token endpoint returns client auth error | Authentication method, client identifier, and corresponding secret/key |
| Fails only in multi-node deployments | Whether transactions are shared, routing, TTL, and rolling node replacements |
| Loop between application and Keycloak | Application session not saved/sent, or callback errors converted into infinite login restarts |
| Login succeeds, but API returns 403 | Audience, resource permissions, and authorization policy |
| Wrong tenant returned | How tenant, issuer, and client are bound inside the transaction |

If the initial `redirect_uri` is not accepted by Keycloak, Keycloak should not redirect the error back to that untrusted address. Thus the error may appear directly at Keycloak rather than reaching the callback. Distinguish this case from authentication errors returned to a valid callback.

Logs should record controlled error codes, the failing step, selected client/tenant, and an internal correlation ID. Do not log full callback URLs, authorization codes, tokens, client secrets, or PKCE verifiers. When using browser network tools to investigate, protect captured data as sensitive information.

A practical check can follow four questions:

1. Did the application issue the authorization request to the right issuer and client?
2. Did the browser reach the right callback with the proper correlation mechanism?
3. Did the callback handler exchange the code and validate the result successfully?
4. Was the application session established and sent on the request to the destination page?

Pinpointing the exact failing step avoids changing redirect, CORS, and cookie settings blindly all at once.

## 15. Design-Level Callback Handling Example

The following pseudocode illustrates responsibility boundaries and does not replace an OIDC library:

```text
function handleCallback(request):
    tx = transactionStore.findForBrowser(request)
    require tx exists and tx is not expired
    require callbackState(request) matches tx.state
    require transactionStore.claimOnce(tx.id)

    if request contains an OIDC error:
        recordSanitizedFailure(tx, request.error)
        return renderLoginFailureWithRestart()

    require exactly one valid authorization code

    tokens = oidcClientFor(tx.expectedIssuer).exchangeCode(
        code = request.code,
        client = tx.expectedClient,
        redirectUri = tx.redirectUri,
        codeVerifier = tx.codeVerifier
    )

    identity = validateOidcResult(
        tokens = tokens,
        expectedIssuer = tx.expectedIssuer,
        expectedClient = tx.expectedClient,
        expectedNonce = tx.nonce
    )

    require identity is acceptable for tx.tenant
    session = createAuthenticatedSessionWithNewId(identity, tokens)
    transactionStore.finishAndRemoveSensitiveData(tx.id)

    return setSessionCookieAndRedirect(session, tx.safeReturnPath)
```

`findForBrowser` is not merely looking up a record by a caller-supplied state; it implies binding to the correlation mechanism saved at initiation. `claimOnce` represents an atomic operation preventing concurrent processing. When token exchange or verification fails, the application must terminate or invalidate the transaction as designed and allow restarting, without creating a partial session.

The critical invariant of the entire flow is: **create an application session only after tying the initiation request, callback, token result, and expected issuer/client into the same valid transaction**. Redirecting guides the user through the identity system; post-callback verification steps turn that result into a trustworthy application session.
