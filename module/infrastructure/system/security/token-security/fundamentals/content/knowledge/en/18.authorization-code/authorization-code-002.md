# Client ID and redirect URI

In the **OAuth 2.0 Authorization Code Flow**, the Authorization Server (AS) needs to know **which application is requesting authorization** and **where it is permitted to send the authorization response**. Two core protocol fields are `client_id` and `redirect_uri`:

- **`client_id`** is an identifier issued by the AS for a registered OAuth client; **it is not a password or proof of client authentication**.
- **`redirect_uri`** is the URI to which the AS is allowed to redirect the browser when returning an authorization code (or an appropriate authorization error); the URI must belong to the **registered values for that specific client**.

Suppose client `invoice-web` has registered `https://app.example.test/oauth2/callback`. If an attacker changes `redirect_uri` to `https://attacker.invalid/receive-code` and the AS still redirects there, the authorization code can be intercepted. Registering and strictly validating redirect URIs mitigates this risk, but **does not replace PKCE, state, client authentication, and single-use code checks**.

This lesson belongs to the **Authorization Code** chapter of the **Security Token Security Fundamentals** module. We place these two parameters within the OAuth 2.0/OIDC trust model and token lifecycle, while distinguishing the client's callback from the **audience of a JWT/opaque access token**, scopes, and actual permissions on the Resource Server.

## 1. Identifying the OAuth roles accurately

| Role | In the example | What to trust |
|---|---|---|
| **Resource Owner** | User An | Authentication session and grant/consent at the AS |
| **OAuth Client** | Invoice app `invoice-web` | `client_id`, redirect URIs, client type, grants, and client authentication policy |
| **Authorization Server** | `https://auth.example.test` | Client registry, issuer, authorization codes, and token endpoint |
| **Resource Server** | Invoice API | Access token with `aud=invoice-api`, scope, and resource permissions |
| **User Agent** | An's browser | Redirects from client to AS, then returns to callback with code/state |

Do not treat `client_id` as a user. `client_id=invoice-web` **identifies the application**, whereas `sub=user:an`, if present in a token per profile, **describes the subject** authenticated/authorized by the AS. One client can serve many users.

Similarly, the callback URI belongs to the client and **is not the Resource Server address**. The access token issued by the AS may be intended for the Invoice API even though the browser returns to `https://app.example.test/oauth2/callback`.

## 2. Client ID is a public identifier

An illustrative client registration:

~~~json
{
  "client_id": "invoice-web",
  "client_type": "public",
  "redirect_uris": [
    "https://app.example.test/oauth2/callback"
  ],
  "allowed_grants": ["authorization_code"]
}
~~~

The JSON above **is not a mandatory registration schema for every AS**; the keys merely illustrate the concepts. In practice, an AS may manage redirect URIs, client authentication methods, grants, scopes, consent, keys/JWKS, and per-client policies.

`client_id` typically travels through the front channel, appears in authorization request URLs, and is observable in the browser, so it **cannot be a secret**.

| OAuth client type | Can it keep a shared secret hidden from the user? | How to protect |
|---|---|---|
| **Confidential backend/BFF** | Possibly, if secret or private key is kept server-side | Client authentication at token endpoint + PKCE per profile |
| **Pure JavaScript SPA** | No | Authorization Code + PKCE; never embed client secrets in source |
| **Native mobile/desktop app** | Cannot assume secrets embedded in binaries remain confidential | PKCE, native-style redirects, and appropriate session/key protection |
| **Service-to-service workload** | Can use workload credentials | Client authentication, grant/resource/scope policy; typically no browser redirect needed with `client_credentials` |

An attacker knowing `client_id` does not mean they will be issued a token. The AS must verify **client registration, grant, that the authorization code was issued to that exact client, redirect URI, PKCE, and client authentication if the client is confidential**.

**Rule:** `client_id` only helps the AS locate the right configuration to enforce policy. Never use a self-declared `client_id` as proof of the identity of the HTTP request sender.

## 3. Redirect URI is the callback address, not the token audience

The authorization endpoint might return:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth2/callback?code=<redacted-code>&state=<state>
Cache-Control: no-store
~~~

The browser follows the redirect to the client callback. The client verifies the transaction/`state` and then exchanges the code at the **AS token endpoint**. In a standard Authorization Code Flow, the access token and refresh token (if issued) come from the **token response**, not stuffed into the callback URL.

### Three addresses that must not be conflated

~~~text
Authorization endpoint:
  https://auth.example.test/authorize

Client redirect URI:
  https://app.example.test/oauth2/callback

Resource API:
  https://api.example.test/invoices
  token audience = invoice-api
~~~

The redirect URI specifies where to receive the **authorization response**; the token endpoint specifies where to **exchange the authorization code**; the Resource Server is where the **access token is accepted** within its granted audience and permissions.

### Redirect URI components

~~~text
https://app.example.test:443/oauth2/callback?channel=web
 scheme | hostname       |port| path         |query
~~~

In OAuth 2.0, a redirect endpoint URI **must not contain a fragment**. A URI may contain a registered static query; the AS must preserve those checked URI parameters when appending the authorization response. For public web callbacks, prefer **HTTPS, a specific host/path, and do not rely on dynamic query parameters to decide where to forward**.

## 4. Per-client redirect URI validation and exact matching

Suppose the AS registry has:

~~~text
Client invoice-web:
  https://app.example.test/oauth2/callback
  https://app.example.test/oauth2/secondary-callback

Client payroll-web:
  https://payroll.example.test/oauth2/callback
~~~

A request with `client_id=invoice-web` **may only** use redirect URIs registered for `invoice-web`. A URI belonging to `payroll-web` cannot be substituted, even if both applications belong to the same company.

Per **RFC 9700 (OAuth 2.0 Security BCP)**, the AS must perform **exact string matching** of the redirect URI against the registered value, except for the **port of native app loopback redirect URIs** per RFC 8252. Do not use wildcards, prefix matching, or approximate matching to broaden the code destination.

| Registered | In authorization request | Exact match result |
|---|---|---|
| `https://app.example.test/oauth2/callback` | Identical | **Valid** if other conditions pass |
| URI above | `https://app.example.test/oauth2/callback/` | **Reject**: trailing `/` differs |
| URI above | `http://app.example.test/oauth2/callback` | **Reject**: scheme differs |
| URI above | `https://app.example.test.evil.invalid/oauth2/callback` | **Reject**: host differs |
| URI above | `https://app.example.test:8443/oauth2/callback` | **Reject**: port differs |
| URI above | `https://app.example.test/OAuth2/callback` | **Reject**: path characters differ |
| URI above | `https://app.example.test/oauth2/callback?next=https://evil.invalid` | **Reject** if that query is not in registration |

Do not assume two "similar" URIs are equivalent after normalization, stripping `/`, multi-pass `%` decoding, or writing custom regexes. The client and AS must agree on the exact registered URI, valid representation, and exceptions per profile. Many implementations have been exploited via prefix/suffix matching or differing path normalization.

### Unsafe matching patterns

~~~text
UNSAFE:
  redirect_uri.startsWith("https://app.example.test")
  redirect_uri.contains("app.example.test")
  redirect_uri.endsWith("example.test/callback")
  allow "https://*.example.test/*"
~~~

**Do not accept such patterns** in place of an exact URI allowlist. A poorly controlled subdomain, a lookalike domain, or a callback with an open redirect can become a leak point for authorization codes.

## 5. End-to-end Authorization Code + PKCE flow

Two channels must be distinguished:

- **Front channel:** the browser moves from the client to the AS and returns to the callback carrying `code` and `state`.
- **Token request:** the client presents the code along with the verifier and client authentication (if applicable) to the **right AS** token endpoint.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant B as Browser
    participant C as Client invoice-web
    participant AS as Authorization Server
    participant API as Invoice API
    U->>B: Open application
    B->>C: Start OAuth connection
    C->>C: Generate state + PKCE verifier/challenge
    C-->>B: Redirect to authorization endpoint
    B->>AS: client_id + redirect_uri + state + code_challenge
    AS->>AS: Check client registry and exact redirect URI
    AS->>U: Authentication/consent per policy
    U-->>AS: Complete interaction
    AS-->>B: Checked redirect URI + code + state
    B->>C: Callback containing code and state
    C->>C: Check state/transaction and issuer if applicable
    C->>AS: POST /token: code + redirect_uri + verifier + client proof
    AS->>AS: Verify unused code, client/redirect/PKCE
    AS-->>C: Access token, ID/refresh token if issued
    C->>API: Authorization: Bearer access token
    API->>API: Verify issuer, aud, exp, scope, and resource permissions
    API-->>C: Response per permissions
~~~

In a **public SPA client**, the callback and code exchange may be executed by the browser when the AS supports token endpoint CORS; in a **BFF/backend**, the code exchange happens server-side. Regardless of model, the browser receiving a code does not by itself prove the client is authorized to exchange the code for tokens.

## 6. Authorization request: understanding each parameter

Illustrative browser authorization request:

~~~http
GET /authorize?response_type=code&client_id=invoice-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth2%2Fcallback&scope=openid%20invoice%3Aread&state=<random-state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

`scope=openid` is used to illustrate when the client also performs **OIDC**; for OAuth-only without OIDC, the scope might simply be `invoice:read` per AS policy.

| Parameter | Function | What to check? |
|---|---|---|
| `response_type=code` | Requests Authorization Code Flow | AS only supports registered grant/response types |
| `client_id` | Selects client registry | Do not treat as a password |
| `redirect_uri` | Callback receiving authorization response | Exact match with client's registered URI |
| `scope` | Permissions client requests | AS restricts per grant/consent/resource policy |
| `state` | Binds response to client-side transaction | Unpredictable, session-bound, and single-use check |
| `code_challenge` | Cryptographic commitment for verifier | Stored bound to the authorization code |
| `code_challenge_method=S256` | Uses SHA-256 per PKCE | Do not silently downgrade to `plain` outside policy |
| `nonce` (if OIDC profile uses it) | Binds ID token to authentication request | Verify per OIDC; does not replace `state`/PKCE |

### State protects the link between request and callback

The client generates an unguessable random `state` and stores it alongside the **pending transaction/session** and parameters such as client, issuer, redirect URI, and verifier. When the browser returns, the client must compare it, check the TTL, and **consume it once**. If `state` is missing/wrong or no pending transaction exists, **reject** without trying to exchange the code to see if it works.

Do not place access tokens, refresh tokens, passwords, or unnecessary sensitive data in `state`. If you want to return to a specific app page after login, store a trusted internal path in the transaction rather than putting an open URL to any domain.

### PKCE S256: extra protection for the authorization code

~~~text
Client creates:
  verifier = high-entropy random string for a single transaction
  challenge = BASE64URL(SHA256(ASCII(verifier))), no padding

Front channel:
  code_challenge=<challenge>
  code_challenge_method=S256

Token request:
  code_verifier=<verifier>

AS:
  only issues tokens if verifier matches challenge bound to code
~~~

PKCE mitigates code interception/code injection and does not make `client_id` a secret. `code_verifier` must be protected in the transaction and **never placed in the front-channel authorization URL**. The Authorization Server must enforce algorithms/lengths per RFC 7636 and bind the verifier to the exact issued code.

## 7. Callback with wrong redirect URI: error handling at the AS

If a request has:

~~~text
client_id    = invoice-web
redirect_uri = https://attacker.invalid/receive-code
~~~

and the URI is not in `invoice-web`'s registry, the AS must **reject the authorization request at the AS**; **do not** redirect to that URI to report the error. Doing so could send codes or authorization details to an untrusted origin.

If the client/redirect URI is valid but the user denies consent, the AS may send an OAuth error back to the **verified callback**, for example:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth2/callback?error=access_denied&state=<state>
~~~

The client must still verify `state` and avoid logging codes/tokens/sensitive queries. Auth errors must not leak credentials or lists of users/sessions.

### A valid callback can still be an open redirector

A registered URI `https://app.example.test/oauth2/callback` may be allowed by the AS, but if the application after the callback reads an attacker-controlled parameter to return `302 Location: https://attacker.invalid/` and forwards the code/state, secrets can leak.

**Protect the callback:** dedicated endpoint; no arbitrary off-origin redirect parameters; process and strip queries containing codes before navigating elsewhere; maintain appropriate `Referrer-Policy`, caching, and logging; allow only allowlisted internal navigation. **Exact redirect matching does not replace open-redirect controls at the client.**

## 8. Token endpoint must bind the code to client and redirect URI

Illustrative code exchange request for a **public client**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<redacted-code>&
client_id=invoice-web&
redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth2%2Fcallback&
code_verifier=<redacted-verifier>
~~~

For a confidential client, the AS also requires **client authentication** per registration, such as `client_secret_basic`, `private_key_jwt`, or mTLS; sending `client_id` alone is insufficient.

| Check at AS | Trusted data | On failure |
|---|---|---|
| Code issued by AS, unexpired | Token/grant store | Reject grant |
| Code never used before | Atomic single-use state | Reject replay |
| Code issued to the right client | Client binding saved at authorize | Reject cross-client |
| Redirect URI matches authorization transaction | URI checked and bound with code by AS | Reject |
| PKCE verifier matches challenge | Challenge bound to code | Reject |
| Grant and client still permitted | Registry, policy, user consent | Do not issue tokens beyond rights |
| Requested scope/resource valid | Approved authorization grant | Do not self-elevate scope/audience |

Per **RFC 6749**, if the client included `redirect_uri` in the authorization request, it must send the **exact same value** in the token request, and the AS must verify the match. In modern designs, bind the redirect URI to the code, send the explicit URI per profile, and never infer it from a backend hostname.

**A code can only be exchanged once.** If two AS replicas receive the same code, the consumption state transition must be atomic so two branches of tokens are never issued. If the response is lost after the code is consumed, the client typically must start a new authorization transaction; do not allow a "grace period for codes" just to make retries convenient.

## 9. Redirect URIs for web, SPA, BFF, and native apps

No single redirect URI type fits every execution environment. Client architecture dictates secret-keeping capability, callback handling, and protocol exceptions.

| Architecture | Typical Redirect URI | Security notes |
|---|---|---|
| **Web backend/confidential client** | `https://app.example.test/login/oauth2/code/provider` | HTTPS, client authentication, state/CSRF, PKCE, session cookie |
| **SPA public client** | `https://app.example.test/oauth2/callback` | Authorization Code + PKCE S256; do not embed client secrets; token endpoint CORS if JS must call it |
| **BFF** | `https://app.example.test/bff/oauth2/callback` | Code exchange and access/refresh tokens kept server-side; browser uses protected session cookie |
| **Native app with app-claimed HTTPS** | HTTPS URI bound to a domain verified by the OS for the app | OS must verify association; still use PKCE |
| **Native app with private-use scheme** | `com.example.app:/oauth2redirect` | Other apps may claim the scheme; PKCE and state are critical |
| **Native app with loopback redirect** | `http://127.0.0.1:54872/callback` | Loopback address only; dynamic port per RFC 8252, never open wildcards for web |

### 9.1. Web redirects: HTTPS and exact URIs

Do not register overly broad callbacks:

~~~text
UNSAFE FOR PUBLIC WEB:
  http://app.example.test/oauth2/callback
  https://*.example.test/*
  https://app.example.test/redirect?next=*

SAFER:
  https://app.example.test/oauth2/callback
~~~

The AS checks each client's registered URIs. An SPA running on a different origin from the Invoice API can still use a callback on the **SPA's** origin; do not switch it to the API hostname just because the API receives the bearer access token. Token endpoint CORS is a separate concern from redirect URI validation.

### 9.2. BFF and server-side token-holding callbacks

In the Backend For Frontend model, the browser goes to the AS and returns to the BFF callback. The BFF checks `state` and exchanges the code over a server-to-server connection, receives access/refresh tokens, and only returns a **session cookie** to the browser.

- Tokens must be stored securely server-side; refresh tokens should have rotation/reuse detection if issued.
- Session cookies should use appropriate `Secure`, `HttpOnly`, and `SameSite` attributes.
- Cookie-authenticated endpoints must have **CSRF** and XSS protections.
- The BFF must still check issuer, PKCE, redirect URI, and appropriate client authentication; "same server" is no excuse to skip checks.

If the BFF and browser share an origin, the browser does not need CORS to call the BFF, but **Same-Origin Policy does not replace CSRF/XSS defenses** and does not determine authorization at the Resource Server.

### 9.3. Native app loopback: the dynamic port exception

Per **RFC 8252**, a native app may open an HTTP listener on the **loopback** address and pick an unused port at runtime:

~~~text
Registration per native loopback policy:
  http://127.0.0.1/callback

Authorization request at runtime:
  redirect_uri=http://127.0.0.1:54872/callback
~~~

This illustrates the **dynamic port** exception: the AS must allow port changes when applied to native loopback redirects while still checking **scheme, loopback host/IP, and path** against registration/profile. Do not expand this exception to `http://*`, wildcard paths, arbitrary hostnames, or public HTTP redirects for web apps.

RFC 8252 prefers IP literal loopback addresses like `127.0.0.1` or `[::1]` over the name `localhost` due to resolution/implementation risks. The listener binds only to the loopback interface. Do not assume no other app can compete to receive the code over loopback, so **PKCE** is an essential defense layer.

### 9.4. App-claimed HTTPS and private-use schemes

Native apps may use app-claimed HTTPS URIs when the OS associates the domain with the app through valid configuration, or private-use schemes such as `com.example.app:/oauth2redirect`. Private schemes can be registered by other apps to intercept callbacks; app-claimed HTTPS generally provides stronger ownership verification when properly configured. **Both still require PKCE** and transactions bound to the right client/issuer/state.

## 10. Proxies, forwarded headers, and constructing callback URIs

In a system behind a reverse proxy, a backend sometimes builds its redirect URI from the incoming request:

~~~text
scheme = X-Forwarded-Proto
host   = X-Forwarded-Host
path   = /login/oauth2/code/provider
~~~

`X-Forwarded-*` headers can help a backend recognize its public URL, but **they are untrusted if internet clients can set them directly**. If an app uses unchecked values to generate a redirect URI, an attacker can perform host-header/forwarded-header poisoning.

~~~http
GET /login HTTP/1.1
Host: app.example.test
X-Forwarded-Host: attacker.invalid
X-Forwarded-Proto: https
~~~

An unchecked backend might construct `https://attacker.invalid/login/oauth2/code/provider`. The AS **must reject it** because it is unregistered, but the client bug must still be fixed to avoid open redirects, broken URLs, or token/callback leaks elsewhere.

**Remediation:**

1. Configure a fixed, reviewed **public base URL** or redirect URI per environment.
2. If forwarded headers are required, accept them only from **trusted proxies**; the proxy must strip caller-supplied headers and set normalized values itself.
3. Ensure the redirect URI **after template expansion** matches the AS registration.
4. Do not let untrusted `provider`, `host`, or `next` query parameters dictate the issuer/redirect.
5. Do not use internal pod/container URLs to replace public redirect URIs simply because the backend sees that hostname.

**Proxy rewrites do not automatically alter `client_id`, `redirect_uri`, or `aud`.** Those values belong to the separate contracts of the client registry, OAuth transaction, and access token.

## 11. OAuth mix-up, code injection, and callback CSRF

### 11.1. OAuth mix-up: a response from AS A is treated as coming from AS B

A client supporting multiple Identity Providers/ASs can confuse **issuer/token endpoints** if it does not bind authorization requests and callbacks to the right issuer. Random `state` alone is **not enough** if the client stores incorrect mappings or picks a token endpoint from untrusted input.

**Defenses:**

- Each pending transaction stores `expectedIssuer`, client registration, redirect URI, PKCE verifier, and state.
- Use **RFC 9207 Authorization Server Issuer Identification** when supported by the AS: check `iss` in the authorization response against the saved issuer.
- In OIDC, verify the ID token's issuer and audience per profile; do not treat ID token checks alone as a complete solution for every mix-up variant.
- Never send a code to a token endpoint solely based on a caller-supplied `provider`/`iss` query parameter.
- Distinct redirect URIs per provider can be used if architecture requires, but transaction binding must still be checked.

### 11.2. Code injection: a code from another transaction

An attacker may try to inject a different authorization code into the victim's callback. If the client does not check state/transaction or the AS does not check PKCE, the client may attach an unintended login/authorization session.

~~~text
Pending transaction T1:
  client_id       = invoice-web
  expected_issuer = https://auth.example.test
  redirect_uri    = https://app.example.test/oauth2/callback
  state           = random-S1
  code_verifier   = secret-V1
  expires_at      = short deadline

Callback:
  state must equal S1, belonging to the right session
  issuer/AS must match transaction
  T1 must be unexpired and not yet consumed

Token endpoint:
  code must belong to saved client and redirect URI
  code_verifier must match code's challenge
  code must never have been exchanged previously
~~~

**Do not attempt to exchange a code when the callback lacks `state` or has no pending transaction.** A secure callback validates all conditions before sending a token request and does not expose sensitive details to external callers.

### 11.3. State differs from nonce

`state` is commonly used to bind a callback to a client-initiated OAuth request and defend against login CSRF. With OpenID Connect, `nonce` binds the ID token to the authentication request and prevents replay per profile. Do not use `nonce` instead of PKCE, do not use `state` instead of ID token signature/issuer/audience checks, and do not treat a short, predictable `state` as sufficient protection.

### 11.4. Login and consent UI

The AS must protect login/consent against clickjacking and UI redressing per browser security policies. Clients should not embed the AS login page in an iframe contrary to design; normal authorization flows rely on the user-agent navigating to the trusted AS. UI controls supplement client/redirect validation rather than replacing it.

## 12. Relating JWT, opaque tokens, scope, audience, and OIDC ID tokens

Once a code is validly exchanged, the AS issues tokens depending on the grant and profile. The access token format **does not change the role of `client_id`/`redirect_uri` in the Authorization Code Flow**.

| Field / object | What does it mean? | What does it NOT guarantee by itself? |
|---|---|---|
| `client_id` | Registered client | The current HTTP sender is the genuine client |
| `redirect_uri` | Where the client may receive the authorization response | Which Resource Server accepts the access token |
| Authorization `code` | Short-lived value exchanged for tokens when bindings hold | Direct permission to call APIs |
| `code_verifier` | PKCE proof of the transaction | Authority to elevate scope/audience |
| `state` | Binds callback to pending transaction | Token signature verification |
| `scope` | Requested/granted permissions per policy | Access to every record |
| Access token `aud` | Intended Resource Server for the token | That the caller holding the token is the real subject |
| `iss` | Trusted issuer of the token | That the token is unexpired or has sufficient permissions |
| Access token `sub` | Subject per token profile | That the device sending the token belongs to the subject |

Illustrative **JWT access token** payload (unsigned):

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "client_id": "invoice-web",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

**The Invoice API** must verify signature/issuer, audience, timestamps, type/profile, scope, and **permissions on each individual invoice**. A stolen bearer access token can still be used at the intended API for its remaining lifetime; exact redirect URI validation by the AS does not prevent all subsequent token theft.

With an **opaque access token**, the Resource Server can use AS introspection to verify `active` and context per contract. Not being able to decode the token at the client does not replace scope/audience/owner checks.

An **OIDC ID token** is for the client/relying party, typically with `aud` set to the client ID; **it is not an access token to send to the Invoice API**. If the AS issues a refresh token, it comes from the token endpoint and is protected per client and grant, **never placed in a callback URL**. Refresh rotation, reuse detection, and revocation remain part of the token lifecycle after code exchange.

## 13. Java/Spring: client configuration and transaction binding

### 13.1. Spring Security OAuth2 Client

Illustrative configuration for a **confidential web app/BFF** using Spring Security 6.x:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          invoice-provider:
            client-id: invoice-web
            client-secret: "<load-from-secret-manager>"
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "https://app.example.test/login/oauth2/code/invoice-provider"
            scope:
              - openid
              - invoice:read
        provider:
          invoice-provider:
            issuer-uri: "https://auth.example.test"
~~~

This is only a **structural example**, not a complete production configuration:

- The `client-secret` placeholder must be resolved securely at runtime; **never commit plaintext secrets to Git**.
- The AS must have exact registrations for `client_id=invoice-web` and `https://app.example.test/login/oauth2/code/invoice-provider`.
- `issuer-uri` must be a verified trusted issuer, not decided by the frontend.
- Client authentication/PKCE/cookie/session/CSRF must be configured per framework and profile.
- Behind a proxy, verify trusted forwarded headers and the public base URL.

Spring OAuth2 Client also commonly supports the template `{baseUrl}/login/oauth2/code/{registrationId}`. **The URI after expansion** must match the registration at the AS. Do not use `registrationId` as proof of issuer or access token audience.

### 13.2. Java 17: checking the callback before code exchange

Illustrative code demonstrating client-side responsibilities, **not native Spring API classes**:

~~~java
final class AuthorizationCallbackHandler {
    private final PendingTransactionStore transactions;
    private final OAuthTokenClient tokens;

    AuthorizationCallbackHandler(
            PendingTransactionStore transactions,
            OAuthTokenClient tokens) {
        this.transactions = transactions;
        this.tokens = tokens;
    }

    TokenResponse handle(
            String browserSessionId,
            String returnedState,
            String authorizationCode,
            String returnedIssuer) {

        PendingOAuthTransaction tx =
            transactions.consumeOnce(browserSessionId, returnedState);
        if (tx == null || tx.isExpired()) {
            throw new InvalidOAuthCallbackException();
        }

        // Assumes the AS uses RFC 9207 to emit an iss response parameter.
        // Other ASs need appropriate mix-up defenses per profile.
        if (!tx.expectedIssuer().equals(returnedIssuer)) {
            throw new InvalidOAuthCallbackException();
        }

        // Obtain token endpoint and client config from trusted
        // registration; do not infer from callback query/Host.
        return tokens.exchangeAuthorizationCode(
            tx.clientRegistrationId(),
            authorizationCode,
            tx.registeredRedirectUri(),
            tx.codeVerifier());
    }
}
~~~

`PendingOAuthTransaction`, `OAuthTokenClient`, `TokenResponse`, and the exception are **illustrative application types**. In a real system, you must also handle authorization error responses, client authentication, OIDC nonce/ID token checks, session authorization, cookie protection, HTTPS transport, and token storage. `consumeOnce` must be genuinely atomic and check the transaction against the **right session**, never accepting another user's transaction.

Do not treat `returnedIssuer` in the query as sufficient proof without binding it to the expected AS, verifying token endpoint metadata, and performing related protocol checks. Do not reimplement all of OAuth yourself when a well-maintained framework is available.

### 13.3. Invariants at the Authorization Server

~~~text
onAuthorize(request):
    client = registry.find(request.client_id)
    if not client:
        reject locally; never redirect to untrusted URI

    expectedRedirect = validateRegisteredRedirectUri(
        client, request.redirect_uri)
    if not expectedRedirect:
        reject locally; never redirect to supplied URI

    validate response_type/grant, PKCE challenge and parameters
    authenticate user and apply consent

    code = issueShortLivedSingleUseCode(
        clientId=client.id,
        redirectUri=expectedRedirect,
        pkceChallenge=request.code_challenge,
        subject=authenticatedSubject,
        grantedScopes=approvedScopes
    )
    redirect browser to expectedRedirect with code and state

onToken(request):
    authenticate/bind client as required by registration
    validate and atomically consume code (unexpired and unused)
    verify stored clientId and exact redirectUri binding
    verify PKCE verifier against challenge
    only grant scopes/resources authorized at authorize step
    issue access token and optional ID/refresh token
~~~

This is pseudocode illustrating **controls and order of responsibilities**, not a production transaction. **Atomic code consumption** must be designed across multiple AS instances to prevent issuing tokens twice or issuing tokens beyond authorized permissions under race conditions or exceptions.

## 14. Common implementation mistakes

| Mistake | Risk | How to fix? |
|---|---|---|
| Treating `client_id` as a password | Attacker copies ID from URL/source | Separate public ID from client authentication/PKCE |
| Redirect allowlist uses `https://*.example.test/*` | Untrusted subdomain/path receives code | Exact redirect URI per client |
| Matching host with `contains`/`startsWith` | Spoofed/lookalike host accepted | Exact URI check, no substring matching |
| Checking only a shared domain across clients | Client A uses Client B's callback | Registry/binding per exact `client_id` |
| Callback accepts `next=` to any host | Open redirect and code/state leakage | Dedicated callback, trusted internal navigation only |
| Allowing HTTP web callbacks in production | Code exposed to network eavesdropping | HTTPS, only profile-supported native loopback exceptions |
| Redirecting errors to an unverified URI | Leaks authorization data to attacker | AS rejects locally at the AS |
| Skipping PKCE because client ID exists | Code interception/injection | PKCE S256, bind verifier to the exact code |
| Skipping state/transaction correlation | Login CSRF/mix-up/callback injection | Unpredictable state, session-bound, single-use |
| Code not bound to client | Cross-client code substitution | Bind code to client registration |
| Token endpoint skips checking redirect URI | Token issuance on wrong context code | Match against authorization transaction per spec |
| Code exchanged twice under race condition | Attacker and client both obtain tokens | Atomic single-use authorization code |
| SPA/mobile embeds client secret | Secret easily extracted from code/binary | Public client + PKCE, never treat embedded secret as confidential |
| Selecting issuer from `provider` query | OAuth mix-up, sending code to wrong AS | Transaction issuer binding, check RFC 9207 when available |
| Confusing redirect URI with `aud` | Using token at wrong Resource Server | RS verifies audience separately; callback does not define `aud` |
| Logging raw callback queries | Code leaks into APM, browser history, tickets | Redaction, referrer/cache policy, early URL cleanup |
| Using CORS instead of redirect validation | Browser CORS does not protect all redirects | AS checks URI, CORS only controls browser reads |

## 15. Client ID and redirect URI test matrix

Assumptions:

~~~text
Issuer:       https://auth.example.test
Client ID:    invoice-web
Registered:   https://app.example.test/oauth2/callback
Flow:         Authorization Code + PKCE S256
Resource:     invoice-api, scope invoice:read
~~~

| Scenario | Input/condition | Expected result |
|---|---|---|
| **Happy path** | Valid ID, exact redirect, valid state/PKCE | AS issues code; exchanged once for tokens within grant |
| **Unknown Client ID** | `client_id=unknown` | AS rejects, does not redirect to caller-supplied URI |
| **Known Client ID** | Attacker copies ID to another browser | No token issuance privilege merely from knowing ID |
| **Another client's redirect** | invoice-web + payroll-web's URI | AS rejects |
| **Spoofed hostname** | `https://app.example.test.evil.invalid/oauth2/callback` | AS rejects |
| **Different scheme** | `http://app.example.test/oauth2/callback` | AS rejects web callback |
| **Path differs by one character** | `/oauth2/callback/` instead of `/oauth2/callback` | AS rejects under exact matching |
| **Extra query** | `?next=https://evil.invalid` | Reject if that URI is not registered |
| **Fragment** | `https://app.example.test/cb#token` | AS rejects invalid redirect URI |
| **Wildcard host/path** | `https://*.example.test/*` | Registry/policy rejects unsafe wildcards |
| **Open redirect** | Callback forwards to unknown site | Code/token not leaked via redirect |
| **Wrong state** | Callback has state not belonging to session | Client rejects |
| **Reused state** | Replay of already-processed callback | Client rejects |
| **Wrong code verifier** | Verifier does not match challenge | AS does not issue tokens |
| **PKCE downgrade** | `code_challenge_method=plain` when policy requires S256 | AS rejects |
| **Expired code** | Exchanged after TTL | AS rejects |
| **Code replay** | Two replicas exchange same code | At most one succeeds |
| **Client A's code at B** | Code from invoice-web exchanged by client B | AS rejects |
| **Wrong redirect in token request** | Code bound to old callback, token request uses another URI | AS rejects |
| **Wrong client secret** | Confidential client fails credential proof | AS returns auth error, no tokens issued |
| **Native loopback port** | Loopback URI with right host/path, dynamic port per RFC 8252 | AS accepts under port exception, no other wildcards |
| **Wrong OIDC ID token** | Using ID token as access token | RS rejects wrong token purpose |
| **Wrong JWT audience** | `aud=profile-api` calling Invoice API | RS rejects even if prior callback was valid |
| **Wrong scope/tenant** | Has `invoice:read` but invoice belongs to another user | RS rejects data permission |
| **Issuer mix-up** | Response from AS A handled as AS B | Client detects and rejects |
| **Spoofed forwarded header** | `X-Forwarded-Host: attacker.invalid` | Client does not build untrusted redirect |
| **Code appears in logs** | Callback query recorded in APM/proxy | Redact, protect tokens/secrets |

## 16. Case study: one company, two clients

The AS manages:

~~~text
Invoice Web:
  client_id = invoice-web
  redirect_uri = https://app.example.test/oauth2/callback

Payroll Portal:
  client_id = payroll-web
  redirect_uri = https://payroll.example.test/oauth2/callback

Authorization Server:
  issuer = https://auth.example.test
  PKCE S256 required for both clients per policy
~~~

User An starts the authorization flow from Invoice Web. An attacker modifies the request to:

~~~text
response_type=code
client_id=invoice-web
redirect_uri=https://payroll.example.test/oauth2/callback
scope=invoice:read
state=<attacker-chosen-state>
code_challenge=<attacker-challenge>
code_challenge_method=S256
~~~

**Question 1: May the AS redirect the code to Payroll Portal because it belongs to the same company?**

**No.** `payroll-web`'s URI does not belong to `invoice-web`'s registry. The AS must reject the authorization request without redirecting the code/error to the invalid URI.

**Question 2: What if the attacker also changes `client_id` to `payroll-web`?**

The AS evaluates `payroll-web`'s grant/URI; **this does not turn the request into a valid flow for Invoice Web**. The client receiving the callback must check the pending transaction, state, issuer, and PKCE; knowing a client ID does not give the attacker authority to exchange the code.

**Question 3: The attacker steals the authorization code from browser history. Can they exchange it?**

**Not necessarily.** If the AS validates PKCE properly, the attacker also needs the verifier; a confidential client also needs authentication. Codes are short-lived, client/redirect-bound, and single-use. However, code leakage is still an incident to prevent; do not treat PKCE as an excuse to log codes.

**Question 4: The callback is registered, but has an open redirect `next=` to an attacker's site. What is the issue?**

The application can leak the code/state via the post-callback redirect, especially if URI checking is loose. Use a dedicated callback, process the code before navigating, and allow only validated internal navigation paths.

**Question 5: The code is exchanged for an access token with `aud=invoice-api`. Can that token call the Payroll API?**

**No**, if the Payroll API validates audience properly. The redirect URI only determines where the client receives the code; the access token's `aud` determines the intended resource server.

**Question 6: What if `redirect_uri` in the token request differs from the URI stored by the AS when issuing the code?**

The AS must reject per the redirect URI binding of the authorization transaction. A code cannot be switched to another callback after issuance.

**Question 7: A native app has loopback callback `http://127.0.0.1:54872/cb`. Must the AS enforce a fixed port?**

No. RFC 8252 specifies a dynamic port exception for native app loopback redirect URIs, while the loopback host, path, and other parts must still be checked per policy. This exception does not apply to public web HTTP callbacks.

## 17. Authorization Code implementation checklist for client ID and redirect URI

1. **Clear client registration:** Does the AS have `client_id`, client type, grants, redirect URIs, authentication method, and trusted issuer?
2. **Do not treat client ID as a secret:** Public clients use PKCE; confidential clients authenticate server-side, not just by sending the ID?
3. **Per-client redirect URIs:** No shared wildcard/allowlist across all clients?
4. **Exact matching:** Does the AS compare exact registered URIs; native loopback exception limited to port per profile?
5. **Invalid redirect handling:** Does the AS reject locally without sending codes or errors to unverified URIs?
6. **Callback free of open redirects:** No arbitrary `next`, no forwarding codes/tokens to foreign origins, and referrer/cache/logging policies in place?
7. **PKCE S256:** Proper challenge, high-entropy verifier stored bound to transaction, and downgrade protection?
8. **State and issuer binding:** Callback tied to the right browser session/client/AS, unpredictable single-use state, mix-up defense per profile?
9. **Single-use code:** Short TTL, bound to client/redirect/PKCE, atomic consumption across multiple AS instances?
10. **Correct token request:** Verify client authentication, `redirect_uri`, code, verifier, scope, and resource policy?
11. **SPA/native do not store fake secrets:** Choose environment-appropriate flow/redirect URI, never copy client secrets into frontend code?
12. **Trusted proxies:** Public URL/forwarded headers configured safely, not trusting caller-supplied `Host`?
13. **Do not confuse callback with `aud`:** Resource Server still checks `iss`, `aud`, `exp`, `scope`, token profile, tenant/owner?
14. **Protect tokens after code exchange:** Short-lived access tokens, protected/rotated/revoked refresh tokens if issued, no tokens in URLs/logs?
15. **Negative testing:** Wrong client, redirect off by one character, code replay, bad state/PKCE, mix-up, open redirect, native loopback, and wrong-audience JWT?

**Remember:** **`client_id` answers "which registered OAuth client is requesting authorization?", while `redirect_uri` answers "where is the AS permitted to return the authorization response for that exact client?"**. `client_id` is a **public identifier**, not a password; `redirect_uri` must be **registered and exact-matched**, never arbitrary wildcards or substrings. An authorization code may only be exchanged for tokens after **matching client, matching redirect transaction, valid PKCE verifier, and unused code**. Finally, the Resource Server must still verify issuer, audience, scope, timestamps, and per-resource permissions.

### Standards and references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client identifier, redirect endpoint, and authorization code grant.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** `code_verifier`, `code_challenge`, and `S256`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** redirect URI exact matching, PKCE, and modern OAuth protections.
- **RFC 8252 — OAuth 2.0 for Native Apps:** app-claimed HTTPS, private-use URI schemes, and loopback redirects/dynamic ports.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** `iss` in authorization responses for mix-up prevention.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** issuer and endpoint metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience when requesting tokens.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access tokens, claims, and token purpose.
- **RFC 7519 — JSON Web Token (JWT):** claims `iss`, `sub`, `aud`, `exp`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** context and status of opaque/reference access tokens.
- **OpenID Connect Core 1.0:** ID tokens, issuer, audience, nonce, and redirect URIs in OIDC.
- **OWASP OAuth 2.0 Cheat Sheet:** PKCE, redirect URI, state, code interception, and client integration protections.
