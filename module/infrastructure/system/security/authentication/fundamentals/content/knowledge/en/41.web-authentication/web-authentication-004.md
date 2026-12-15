# Redirect flow — Browser redirection flows in web authentication

> **Chapter:** Web Authentication  
> **Topic:** Redirect flow  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module covering identity authentication principles from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity federation, and account recovery. This lesson explains how browsers move users between an application (Relying Party/client) and an identity provider/Authorization Server, focusing on OpenID Connect Authorization Code Flow with PKCE, callbacks, `state`, `nonce`, redirect URIs, code exchange, session management, and preventing redirect flaws.

## 1. What is a redirect flow?

A **redirect flow** is how a web application directs a user's browser to an authentication system or identity provider so the user can sign in there, and then returns the user to the application via a registered callback URL.

For example, Mai opens a learning portal. Rather than handling Mai's password directly, the portal redirects her browser to an Identity Provider (IdP). After Mai signs in and completes MFA, the IdP redirects her browser back to the portal's callback with an authorization code and a `state` value. The portal's backend verifies the transaction, exchanges the code for tokens over a server-to-server channel, validates the ID Token, and creates a dedicated session for Mai.

Redirection is solely a browser navigation mechanism. It does not prove identity on its own, nor does it mean the application can trust arbitrary data returned by the browser. Authentication evidence must be verified according to the protocol and bound to the right transaction, client, issuer, and session.

### Learning objectives

After this lesson, learners can:

1. Describe the roles of the Browser, Relying Party/client, Identity Provider, and callback endpoint.
2. Explain the Authorization Code Flow in OpenID Connect.
3. Distinguish authorization codes, ID Tokens, Access Tokens, and session cookies.
4. Design exact redirect URIs and protect callbacks.
5. Use `state`, `nonce`, and PKCE for their intended purposes.
6. Verify ID Tokens and bind results to the right issuer/client/browser transaction.
7. Prevent open redirects, login CSRF, authorization response injection, and mix-up attacks.
8. Handle cookie `SameSite`, response modes, reverse proxies, and session fixation.
9. Distinguish front-channel redirects from back-channel token exchanges and logout.
10. Test success, error, timeout, replay, and misconfiguration scenarios.

## 2. Roles in redirect-based authentication

| Component | Role | Example |
| --- | --- | --- |
| **User Agent / Browser** | Navigates between RP and IdP; maintains browser state via cookies | Mai's browser |
| **Relying Party (RP) / OAuth Client** | Application seeking to authenticate the user | Learning portal |
| **OpenID Provider (OP) / Identity Provider** | Authenticates the user and issues OIDC results | School IdP |
| **Authorization Server (AS)** | Validates requests and issues authorization codes/tokens | May be the same system as the OP |
| **Callback endpoint** | Receives authorization responses at the RP | `/auth/callback` |
| **Token endpoint** | Accepts codes and client proof from backend to exchange for tokens | `/oauth2/token` |

In OpenID Connect, the OP authenticates users and issues ID Tokens. The OAuth Authorization Server issues access tokens allowing clients to access resources. Many platforms combine OP and AS into one system, but the RP must still understand the purpose of each token.

## 3. When to use a redirect flow?

Redirect-based login fits when:
- An application wants to delegate authentication to a centralized IdP;
- Users require SSO across multiple applications;
- The IdP supports MFA, passkeys, federation, or login policies;
- The application wants to avoid collecting and storing user passwords;
- The client can process callbacks and protect transaction state.

Examples:
- Enterprise applications redirecting browsers to a corporate IdP;
- Learning portals signing in with school accounts;
- SaaS applications using OIDC for customer logins;
- Internal apps supporting multiple IdPs per tenant.

Never use a redirect flow to transmit access tokens in URLs. Never treat a redirect back to a callback as proof of authentication. Applications must validate responses and create sessions only after verification succeeds.

## 4. OIDC Authorization Code Flow with PKCE

For web applications with a backend, the standard pattern is OpenID Connect Authorization Code Flow. The client initiates a request to the authorization endpoint, the browser navigates the user to the OP, the OP returns an authorization code to the callback, and the backend exchanges the code at the token endpoint.

PKCE adds a verifier/challenge pair to bind the authorization code to the initiating client transaction. Even though confidential web clients can authenticate using client credentials at the token endpoint, PKCE should still be used under current best practices.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Web App / RP
    participant OP as OpenID Provider
    B->>RP: GET /login
    RP->>RP: Generate state, nonce, code_verifier
    RP->>RP: Compute code_challenge = S256(code_verifier)
    RP-->>B: Redirect to authorization endpoint
    B->>OP: Authorization request
    OP->>OP: Authenticate user and enforce MFA/policy
    OP-->>B: Redirect callback with code + state
    B->>RP: GET /auth/callback?code=...&state=...
    RP->>RP: Validate state and transaction
    RP->>OP: POST token endpoint + code + code_verifier
    OP->>OP: Validate code, client, redirect_uri, PKCE
    OP-->>RP: ID Token + Access Token
    RP->>RP: Verify ID Token and nonce
    RP->>RP: Create new session
    RP-->>B: Set-Cookie + redirect to internal page
~~~

Key points:
- The browser carries only the authorization code over the front channel;
- The code is exchanged for tokens over the back channel;
- The ID Token confirms authentication results per OIDC;
- The Access Token is intended for resource servers;
- The RP creates its own application session cookie after verification;
- `code`, `state`, `nonce`, and the PKCE verifier must be bound to the specific transaction.

## 5. Step 1: initiating the login transaction

When a user initiates login, the RP creates a new transaction. The transaction should contain:
- A random, unpredictable, single-use `state`;
- A random `nonce` when using OIDC;
- A PKCE `code_verifier` and `code_challenge`;
- The selected issuer/OP;
- The expected `client_id` and `redirect_uri`;
- Browser/session binding;
- Creation timestamp and expiry;
- A validated internal return path;
- Response mode and required policy parameters.

The transaction is stored server-side or in an appropriate integrity-protected mechanism. Do not store the PKCE verifier, `nonce`, or `state` where untrusted JavaScript can read them if secrecy is required by the architecture. Never use a static `state` across all users.

Each login attempt needs its own transaction. This supports multiple tabs, multiple IdPs, and prevents responses from one login attempt from being bound to another.

## 6. State: binding responses to browser transactions

**State** is a value generated by the RP prior to redirection and returned in the authorization response. The RP compares the received `state` against the pending transaction.

`State` helps:
- Prevent login CSRF/authorization response injection;
- Match callbacks with initiated login attempts;
- Stop attackers from crafting responses and forcing victim browsers to submit them to the callback;
- Carry a correlation reference to the server-side transaction.

`State` should:
- Be sufficiently random and unpredictable;
- Have a short expiry;
- Be single-use;
- Be bound to the initiating browser/session;
- Be verified prior to processing codes or errors;
- Contain no sensitive data or arbitrary URLs.

Do not treat `state` as proof of authentication. A matching `state` only proves the callback belongs to an initiated transaction; the RP must still exchange the code and verify the tokens.

### State and return URLs

Never embed an arbitrary URL in `state` and redirect users there after login. If a return path is needed, store an internal path in the server-side transaction or validate strictly against an allowlist. `State` should be an opaque random reference or an integrity-protected value by design.

## 7. Nonce: binding ID Tokens to authentication requests

In OIDC, **nonce** is a value sent by the RP in the authorization request and embedded by the OP inside the ID Token. The RP verifies that the `nonce` in the ID Token matches the stored `nonce` for that transaction.

`Nonce` prevents replay or misbinding an ID Token to a different authentication request. It differs from `state`:
- `state` is returned in the authorization response to link the callback to the browser transaction;
- `nonce` resides inside the ID Token to link the token to the OIDC request.

Both `state` and `nonce` can be random values, but they do not substitute for one another. With OIDC, RPs must send and verify `nonce` according to the chosen profile.

## 8. PKCE: binding authorization codes to client transactions

PKCE (Proof Key for Code Exchange) uses:
- **code_verifier:** a random string generated and retained by the client;
- **code_challenge:** a derived value sent in the authorization request;
- **code_challenge_method:** should use `S256`.

Conceptual example:

~~~text
code_verifier  = high-entropy-random-string
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
method         = S256
~~~

When exchanging the code at the token endpoint, the client sends `code_verifier`. The OP recomputes the challenge and compares it against the value stored with the authorization code. An attacker who intercepts only the authorization code without the verifier cannot exchange it for tokens.

Do not use `plain` if `S256` is supported. Never send `code_verifier` in browser redirects. For backend web applications, keep the verifier server-side bound to the transaction.

## 9. Redirect URIs: exact registration

The redirect URI specifies where the OP is permitted to deliver authorization responses. Clients must pre-register permitted callback URIs. The AS/OP must compare them using exact OAuth/OIDC matching rules and avoid broad wildcards.

Example registered callback:

~~~text
https://portal.example.edu/oidc/callback
~~~

Reject:
- Arbitrary URLs supplied by clients in query parameters;
- URLs with lookalike hostnames;
- Wildcards across entire subdomains without an explicit threat model;
- Callbacks to third-party domains;
- Open redirect endpoints capable of forwarding to attacker hosts;
- Redirect URIs constructed from untrusted `Host` headers.

The `redirect_uri` must remain consistent between authorization requests and token requests as required by the AS. Do not normalize by guessing or stripping ports, paths, or queries.

### Development environments

Localhost callbacks and native app loopback redirects follow profile-specific rules. Never add development callbacks to production allowlists unless necessary. Separate client registrations by environment.

## 10. Authorization requests: required parameters

An OIDC Authorization Code request typically contains:
- `response_type=code`;
- `client_id`;
- `redirect_uri`;
- `scope` including `openid`;
- `state`;
- `nonce`;
- `code_challenge`;
- `code_challenge_method=S256`;
- `response_mode` if specified by the client;
- `max_age` or `acr_values` when policy requires and the OP supports them.

Illustrative example:

~~~http
GET /authorize?
 response_type=code&
 client_id=learning-portal&
 redirect_uri=https%3A%2F%2Fportal.example.edu%2Foidc%2Fcallback&
 scope=openid%20profile&
 state=RANDOM_STATE&
 nonce=RANDOM_NONCE&
 code_challenge=BASE64URL_S256_VALUE&
 code_challenge_method=S256
Host: id.example.edu
~~~

In practice, URLs must be properly encoded and sent to verified authorization endpoints. Never place secrets, PKCE verifiers, or access tokens in authorization URLs.

## 11. Browser redirects and the front channel

Because authorization requests and responses pass through the browser, this path is called the front channel. Browsers navigate across origins and can expose URLs through:
- Browser history;
- Reverse proxy/access logs;
- Analytics;
- `Referer` headers;
- Screenshots or browser extensions;
- URL telemetry/monitoring tools;
- Copy/paste or support captures.

An authorization code is short-lived, single-use, and bound to client/redirect URI/PKCE. Even so, codes should not linger in URLs or logs.

Controls:
- Callbacks should carry minimal data;
- Never put access tokens or refresh tokens in URLs;
- Do not load third-party analytics or scripts before the callback is processed and the URL is cleaned;
- Apply an appropriate `Referrer-Policy`, such as `no-referrer` on callbacks;
- Redact query strings in ingress/application logs;
- After handling the callback, redirect to a clean internal URL;
- Enforce short lifetimes and single-use semantics on codes.

## 12. How should the callback endpoint process requests?

The callback is a critical trust boundary. The backend should process it in a controlled sequence:

1. Select the initialized issuer/OP transaction.
2. Verify the expected HTTP method and response mode.
3. Read `state` and locate the corresponding transaction.
4. Confirm the transaction is not expired, not yet consumed, and bound to the browser/session.
5. If the response contains an error, handle it per transaction and display a safe message.
6. If a code is present, validate it is non-empty and perform server-to-server token exchange.
7. Send proper client authentication, `redirect_uri`, and PKCE verifier.
8. Validate the token response and ID Token.
9. Verify `nonce` and required claims.
10. Map `issuer` + `subject` to an internal account per policy.
11. Check account active status, tenant, and login policies.
12. Issue a new session ID and delete/consume the transaction.
13. Redirect the browser to the validated internal return path.

Never create a session merely because the callback carries a code or `state`. If any critical check fails, reject the request and log an audit reason code.

## 13. Exchanging the authorization code at the token endpoint

The backend sends the code to the token endpoint over TLS. For confidential web clients, the backend typically authenticates using its registered method, such as `private_key_jwt`, a client secret, or mTLS. It also sends:
- `grant_type=authorization_code`;
- The received `code`;
- The matching `redirect_uri`;
- The `code_verifier`;
- Configured client authentication.

The token endpoint verifies that the code:
- Was issued to the right client;
- Has not expired;
- Has not already been used;
- Matches the `redirect_uri`;
- Matches the PKCE challenge;
- Satisfies client authentication if required.

Codes are single-use credentials. If the token exchange times out, the client must not assume the code can still be exchanged; handle the ambiguous state per protocol and start a new flow if the code was consumed.

## 14. Verifying the ID Token after redirect

The RP must validate the ID Token per OIDC, minimally checking:
- Signature using keys of the trusted issuer;
- Issuer (`iss`) matching the chosen OP;
- Audience (`aud`) containing `client_id`;
- `azp` if applicable under multi-audience rules;
- `exp` not expired;
- Reasonable `iat`;
- `nonce` matching the transaction;
- `auth_time` if the RP requested `max_age` or enforces freshness policies;
- Additional claims per policy.

Never merely decode the JWT. Never fetch JWKS from arbitrary URLs provided inside token headers. Discovery/JWKS must be tied to configured and verified issuers. An ID Token confirms authentication to the client; never use it instead of an Access Token to invoke APIs.

## 15. Issuer binding and mix-up attacks

If an RP supports multiple OPs, callbacks must be bound to the exact issuer chosen when login started. Otherwise, an attacker can cause confusion, tricking the RP into sending codes or tokens to the wrong token endpoint.

Defenses:
- Store the selected issuer/OP in the server-side transaction;
- Use dedicated redirect URIs per issuer when appropriate;
- Check the issuer identifier (`iss`) in the authorization response if supported by the profile;
- Verify `iss` inside the ID Token;
- Exchange codes solely at the selected issuer's token endpoint;
- Never infer the issuer from unverified callback parameters;
- Check audience and client binding.

This mitigates authorization server mix-up attacks. RPs must bind both authorization responses and token responses to the right OP. Never pick a token endpoint from URLs submitted in a browser callback.

## 16. Open redirects and redirect chaining

An open redirect happens when an endpoint accepts a user/attacker-controlled destination URL and redirects the browser there. In login flows, open redirects can:
- Leak codes or errors to attacker domains;
- Trick users into believing they are on a trusted website;
- Form redirect chains that bypass callback validation;
- Expose tokens or data in URLs;
- Facilitate phishing and OAuth authorization response theft.

Defenses:
- Register only static redirect URIs;
- Avoid broad wildcards and pattern matching;
- Avoid generic callbacks taking arbitrary `next` parameters;
- For return paths, use internal route identifiers or an allowlist;
- Reject URLs with disallowed schemes/hosts;
- Exclude open redirects on the RP domain from login chains;
- Test encoded URLs, double encoding, userinfo syntax, and hostname suffixes.

Bad example: a callback receives `next=https://attacker.invalid` and redirects there after processing the code. Good example: the callback retrieves a `returnRouteId` stored in the transaction and maps it to an internal route.

## 17. Login CSRF and authorization response injection

Login CSRF happens when an attacker forces a victim's browser to log in to the RP using the attacker's account or binds an authentication result into the victim's session. This can trick the victim into working inside someone else's account or associating private data with the wrong account.

Defenses:
- Generate a random `state` per transaction;
- Bind `state` to the browser session that initiated login;
- Consume `state` once;
- Use `nonce` and verify ID Tokens;
- Use PKCE;
- Reject unsolicited authorization responses unless the specific profile permits them;
- Rotate session IDs after login;
- Verify issuer/client/redirect URI;
- Protect callbacks against forged requests and replay.

`State` must be validated before token exchange. If `state` mismatches, do not process the code or create a session.

## 18. Response modes: query and form_post

OIDC supports different response modes depending on the OP/client:
- **query:** `code` and `state` are returned in the callback query string, typically via `GET`;
- **form_post:** the browser submits an HTML form `POST` to the callback with parameters in the body;
- Other modes only when explicitly supported by the profile and application.

Do not use URL fragments to transmit tokens in modern web apps without a clear, secure justification and profile. Browsers do not transmit fragments in standard HTTP requests to servers, so a backend callback cannot process them like query parameters.

### SameSite cookies and form_post

With cross-site `POST` callbacks, `SameSite=Lax` cookies are normally omitted unlike top-level `GET` navigations. If a callback relies on a cookie to look up a browser transaction, `form_post` can drop the correlation cookie.

Requirements:
- Select a response mode suited to the architecture;
- If cross-site cookies are needed, configure `SameSite=None; Secure` only when truly required and assess CSRF;
- Still verify `state` and transactions;
- Never weaken CSRF controls merely to make a callback succeed;
- Test across target browsers and real cookie policies.

`SameSite` is a defense-in-depth layer, not a substitute for `state`, `nonce`, or PKCE.

## 19. Session fixation and post-login session creation

An attacker may try to make a victim use a pre-known session ID. If the RP reuses the same session ID before and after login, the attacker can take over the session once the victim authenticates.

After successful authentication:
- Generate a new session ID using a CSPRNG;
- Rotate or invalidate any pre-auth session ID;
- Attach the principal only after verifying the ID Token;
- Delete the consumed transaction state;
- Set `Secure`, `HttpOnly`, and appropriate `SameSite` cookie attributes;
- Enforce idle and absolute timeouts;
- Never place session IDs in URLs;
- Avoid sharing session cookies across broad domains needlessly.

Never create an authenticated session before callback validation and token verification finish.

## 20. Return paths and post-login navigation

Applications often return users to the page they were visiting before login. Return paths must be stored without creating open redirects.

Secure design:
- Store internal relative paths in the server-side transaction;
- Reject external schemes, authorities, or network-path references;
- Canonicalize paths using a URL parser;
- Disallow encoded slashes or double encoding bypassing route policies;
- Redirect only after the session has been successfully created;
- Fall back to a safe default page if the return path is invalid.

Never pull an unvalidated return URL from a query parameter and place it directly into a `Location` header. Test URL encoding and path traversal.

## 21. Error responses and timeouts

Redirect flows have multiple potential failure points:
- The user cancels login;
- The OP denies access or the account fails policy;
- `state` is invalid or expired;
- Callback lacks a code;
- Token endpoint times out;
- Code was already consumed;
- ID Token fails issuer/audience/nonce checks;
- JWKS endpoint is unavailable;
- Session store errors.

Handling:
- Show concise user messages without exposing verifier internals;
- Log internal reason codes and correlation IDs;
- Do not retry code exchanges endlessly;
- Do not create a session when the token exchange outcome is indeterminate;
- If a transaction expires or fails verification, initiate a fresh login flow;
- Never redirect errors to arbitrary URLs;
- Never log codes, tokens, secrets, or full callback URLs.

If the token endpoint already consumed the code yet the response was lost, the code may already be used. Starting a new transaction is generally safer than blindly replaying an old code.

## 22. Front-channel redirects vs. back-channel exchanges

These two channels have distinct characteristics:

| Channel | Data/activity | Risks and controls |
| --- | --- | --- |
| Front channel | Browser redirects, authorization requests/responses, code, and `state` | URL/log/history leakage; exact redirect URI; `state`; short-lived codes |
| Back channel | RP backend exchanges code for tokens over TLS | Client authentication, PKCE verifier, TLS, issuer/token endpoint binding |
| Resource call | RP or backend calls APIs using access tokens | Audience, scope, expiry, sender constraints, and authorization |
| Logout notification | OP/RP coordinate session termination | Verify logout tokens/requests, issuer, audience, session mapping |

Never transmit access tokens or refresh tokens via front-channel redirects. Token exchanges should occur directly between the client backend and the token endpoint.

## 23. Reverse proxies and external callback URLs

Applications behind a reverse proxy might receive internal traffic over HTTP while browsers connect over HTTPS. If the app constructs `redirect_uri` from client-controllable `Host` or `X-Forwarded-Proto` headers, an attacker can trick the RP into pointing callbacks to a spoofed domain.

Controls:
- Configure a fixed external/public base URL per environment;
- Trust forwarded headers only from authenticated proxies;
- Have proxies strip client-supplied forwarded headers before setting their own;
- Allowlist `Host` at ingress;
- Register exact redirect URIs at the OP;
- Validate callback URIs across production/staging;
- Never dynamically add new hosts to allowlists upon redirect errors.

The redirect URI is a trust boundary configuration. Never assemble it from untrusted request headers.

## 24. Multi-application SSO and IdPs

In SSO, each RP has its own client registration, redirect URI, client ID, and policy. Users may already hold an active OP session, allowing subsequent logins to return quickly without re-entering passwords.

However:
- The OP session differs from each RP session;
- Logging out of an RP does not necessarily log out of the OP;
- An ID Token issued for client A must not be accepted by client B;
- Redirect URIs and audiences must be isolated per client;
- Each RP independently verifies tokens and manages its own session;
- Tenant/issuer mappings must be explicit if an RP serves multiple organizations.

Do not share callbacks or session cookies across separate applications merely to simplify SSO. Use proper federation protocols and per-client registrations.

## 25. SAML HTTP Redirect binding: similar navigation, different protocol

SAML Web SSO can also rely on browser redirects:
1. The Service Provider (SP) builds an `AuthnRequest`.
2. The browser redirects to the Identity Provider.
3. The IdP authenticates the user.
4. The IdP returns a SAML Response to the Assertion Consumer Service (ACS), commonly via HTTP POST binding in many deployments.
5. The SP verifies the signature, issuer, audience, destination, recipient, time window, `InResponseTo`, and replay status.
6. The SP establishes a local session.

SAML Redirect binding has its own encoding/DEFLATE and signature rules. Do not mechanically apply OIDC `state`/`nonce`/PKCE rules to SAML. Use a maintained SAML library and verify full XML signatures, canonicalization, and assertion conditions.

SAML responses/assertions are also authentication evidence; the browser merely transports them. The SP must never trust a response solely because the browser arrived at the ACS.

## 26. Logging, telemetry, and protecting callback data

Safe to log:
- Correlation ID and opaque transaction reference;
- Client ID and selected issuer;
- Redirect URI identifier/config version;
- Response mode;
- Outcome of `state`/`nonce`/PKCE validation;
- Token exchange outcome;
- Reason codes for issuer/audience/expiry mismatches;
- Session creation result;
- Processing latency and dependency errors.

Do not log:
- Authorization codes;
- Access tokens, refresh tokens, or raw ID Tokens;
- Client secrets/private keys;
- PKCE `code_verifier`;
- Session cookies;
- Full callback URLs containing codes/`state`;
- Unnecessary personal data.

Callback responses should set an appropriate `Referrer-Policy`, avoid third-party scripts, and scrub the URL after processing. Log redaction must be configured across CDN, proxy, APM, and application layers—not at a single tier.

## 27. Pseudocode for initiating a redirect transaction

Conceptual Java example:

~~~java
RedirectResponse beginLogin(BrowserRequest request) {
    String state = randomUrlSafeValue(32);
    String nonce = randomUrlSafeValue(32);
    String verifier = pkce.createVerifier();
    String challenge = pkce.s256Challenge(verifier);

    String issuer = issuerPolicy.selectTrustedIssuer(request.tenant());
    String redirectUri = clientConfig.callbackUriFor(issuer);

    LoginTransaction tx = new LoginTransaction(
        state,
        nonce,
        verifier,
        issuer,
        redirectUri,
        browserBinding(request),
        safeInternalReturnPath(request),
        clock.instant().plusSeconds(300));

    transactionStore.save(tx);

    return oidcClient.authorizationRedirect(
        issuer,
        redirectUri,
        state,
        nonce,
        challenge,
        "S256");
}
~~~

This pseudocode is illustrative only. Production requires:
- A CSPRNG for `state`, `nonce`, and verifier;
- Transaction storage with expiry and consume-once guarantees;
- Secure browser binding;
- Issuer selection from trusted configuration;
- Redirect URIs never constructed from `Host` headers;
- Protection against concurrent transactions and session fixation;
- No logging of verifiers or full authorization URLs.

## 28. Pseudocode for handling callbacks

~~~java
LoginResult handleCallback(BrowserRequest request) {
    String state = request.requireState();
    LoginTransaction tx =
        transactionStore.requirePendingForBrowser(state, request);

    transactionStore.requireNotExpired(tx);
    transactionStore.requireExpectedIssuer(tx);

    if (request.hasAuthorizationError()) {
        transactionStore.consumeOnce(tx.id());
        return LoginResult.failed(genericLoginMessage());
    }

    String code = request.requireAuthorizationCode();

    TokenResponse tokens = oidcClient.exchangeCode(
        tx.issuer(),
        code,
        tx.redirectUri(),
        tx.pkceVerifier());

    VerifiedIdToken idToken =
        idTokenVerifier.verify(tokens.idToken(), tx.issuer(), tx.clientId());

    require(idToken.nonce().equals(tx.nonce()));
    accountPolicy.requireActive(idToken.issuer(), idToken.subject());

    transactionStore.consumeOnce(tx.id());
    BrowserSession newSession =
        sessionService.createNewSession(idToken.principal());

    return LoginResult.authenticated(
        newSession, tx.safeInternalReturnPath());
}
~~~

This is conceptual pseudocode. Concurrency races when two callbacks use the same `state`/code must be handled; transaction consumption and code exchange need clear semantics. Token exchange timeouts can yield ambiguous outcomes. Never create a session before token/ID Token verification completes.

## 29. Testing redirect flows

| Test case | Expected result |
| --- | --- |
| Normal login | Browser returns to callback; code exchanged for tokens; ID Token verified; new session created. |
| Missing `state` | Callback rejected. |
| Wrong `state` | Callback rejected before token exchange. |
| Reused `state` | Replay callback rejected. |
| Expired `state` | Transaction rejected; fresh login required. |
| Callback from different browser | Browser binding mismatch; rejected. |
| Wrong `nonce` in ID Token | RP rejects ID Token. |
| Wrong PKCE verifier | Token endpoint rejects code exchange. |
| PKCE challenge using `plain` outside policy | Client/OP configuration test fails. |
| Unregistered redirect URI | OP rejects authorization request. |
| Mismatched redirect URI at token exchange | Token endpoint rejects per contract. |
| Reused authorization code | OP rejects second use. |
| Expired authorization code | Token endpoint rejects. |
| Response issuer mismatches transaction | RP rejects and does not send code to wrong token endpoint. |
| Wrong ID Token issuer | RP rejects. |
| Wrong ID Token audience | RP rejects. |
| Expired ID Token | RP rejects. |
| Invalid ID Token signature | RP rejects. |
| ID Token missing `nonce` when required by policy | RP rejects. |
| Open redirect via return URL | RP rejects URL outside allowlist. |
| Spoofed `Host`/`X-Forwarded-Host` | Does not alter trusted redirect URI. |
| Login CSRF | `state`/browser binding prevents response injection. |
| Session fixation | Session ID rotated after authentication. |
| `form_post` callback with `SameSite=Lax` | Flow does not rely on unsent cookies; tests detect misconfiguration. |
| OP timeout before authorization response | No session created; new flow allowed. |
| Token endpoint timeout after code exchange | Does not blindly replay code; handles ambiguous outcome. |
| JWKS key rotation | RP refreshes keys from trusted issuer and verifies valid tokens. |
| Callback query logging | Codes/`state`/tokens redacted from logs. |
| Browser Back/refresh on callback | One-time callback does not create a second session. |
| Multi-tab login | Independent transaction states; responses not cross-bound. |
| Two IdPs supported concurrently | Issuer/client/redirect binding prevents mix-up. |
| SAML response with wrong `InResponseTo`/audience | SP rejects assertion. |

## 30. Case study exercise

A learning portal supports two IdPs: a school IdP and a partner IdP. Both share a single callback. The backend receives `state` without storing a server-side transaction; it only checks that `state` is non-empty. After callback, the app exchanges the code using a token endpoint pulled from an `issuer` parameter in the query string. The return URL comes from a browser-supplied `next` parameter. The app omits PKCE and does not validate `nonce` inside the ID Token.

**Analysis prompts:**

1. Why is checking only that `state` exists insufficient?
2. How do you bind the callback to the browser transaction and the right IdP?
3. Why must you never select a token endpoint from a query string parameter?
4. How should PKCE and `nonce` be implemented?
5. Which redirect URI and ID Token claims must be validated?
6. How could the return URL create an open redirect?
7. If the token endpoint times out after consuming the code, how should it be handled?
8. How do you guarantee a new session is created only after all checks pass?

**Analysis guidance:** Store `state`, `nonce`, PKCE verifier, issuer, redirect URI, browser binding, and return path in a server-side transaction with expiry and single-use enforcement. Exchange codes solely at the selected issuer's token endpoint obtained from trusted configuration. Use PKCE `S256`; validate `state`, `nonce`, signature, `iss`, `aud`, `exp`, and policy-required claims. Enforce exact registered redirect URIs. Restrict return paths to validated internal routes. If token exchange outcome is indeterminate, do not blindly replay the code; start a fresh flow per policy. Rotate the session ID and issue an authenticated session only after all checks succeed.

## 31. Review checklist

- [ ] Redirect is treated strictly as navigation, never as proof of authentication.
- [ ] OIDC Authorization Code Flow with PKCE `S256` is used for browser login per best practices.
- [ ] `state` is random, time-bounded, single-use, and bound to browser/session.
- [ ] `nonce` is sent and verified inside the ID Token.
- [ ] PKCE verifier stays server-side and never traverses the front channel.
- [ ] Redirect URIs are exact-registered and consistent during code exchange.
- [ ] Callbacks bind to the right issuer, client, and transaction.
- [ ] Token endpoints come from trusted issuer configurations.
- [ ] Authorization codes are short-lived, single-use, and never logged.
- [ ] ID Tokens have signature, `iss`, `aud`, `exp`, `iat`, and `nonce` verified.
- [ ] ID Tokens are never used in place of Access Tokens.
- [ ] Open redirects and arbitrary return URLs are eliminated.
- [ ] Login CSRF, response injection, and mix-up attacks are controlled.
- [ ] Response modes and `SameSite` cookies are tested in real browsers.
- [ ] Session IDs are rotated after authentication.
- [ ] Authenticated sessions are created only after token/ID Token validation.
- [ ] Reverse proxy headers do not dictate public redirect URIs.
- [ ] Callback URLs/queries are redacted; no codes/tokens/verifiers are logged.
- [ ] Front channel carries only code/`state`; token exchange occurs over back channel.
- [ ] Multi-tab, retry, timeout, replay, and JWKS rotation are tested.
- [ ] SAML, if used, is validated per the SAML profile without mechanically applying OIDC rules.

## 32. Key takeaways

**Redirect flows send the browser to an IdP to authenticate and return it to the RP via a registered callback.** In OIDC Authorization Code Flow, the browser carries the authorization code and `state`; the backend exchanges the code at the token endpoint using the PKCE verifier, validates the ID Token and `nonce`, and then creates a new session. Redirect URIs, issuers, clients, browser transactions, and sessions must be tightly bound.

`state`, `nonce`, and PKCE serve distinct roles: `state` links the callback to the transaction/browser; `nonce` links the ID Token to the authentication request; PKCE binds the authorization code to the client transaction. Never pass access tokens via redirects, never trust callbacks simply because a code is present, and never allow open redirects or proxy headers to dictate callback targets.

During reviews, ask: **Who initiated the transaction? Is the callback bound to the right browser and issuer? Are redirect URIs registered strictly? Are `state`, `nonce`, and PKCE verified individually? Does token exchange run over the back channel? Is the ID Token validated before creating a session? Can the return URL send users or authorization responses to an external domain?**
